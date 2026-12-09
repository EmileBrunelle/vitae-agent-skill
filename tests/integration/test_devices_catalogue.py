"""references/design/devices.md: one `## <axis>` section per vary v4 axis, naming every value `vary` can draw and the
lib call `lib_code` emits for it (the compiled Typst of each pick is covered by tests/unit/test_variation.py)."""
from __future__ import annotations

import re

import pytest
from harness import ROOT
from vitae.variation import AXES, OPTIONS
from vitae.variation_snippets import lib_code

DEVICES = (ROOT / "references" / "design" / "devices.md").read_text(encoding="utf-8")


def section(axis: str) -> str:
    m = re.search(rf"^## {re.escape(axis)}\n(.*?)(?=^## |\Z)", DEVICES, re.DOTALL | re.MULTILINE)
    assert m, f"devices.md has no `## {axis}` section"
    return m.group(1)


@pytest.mark.markdown
def test_catalogue_names_exactly_the_axes() -> None:
    assert re.findall(r"^## ([a-z-]+)$", DEVICES, re.MULTILINE) == list(AXES)


@pytest.mark.markdown
@pytest.mark.parametrize("axis", [a for a in AXES if a in OPTIONS])
def test_every_drawable_value_is_named(axis: str) -> None:
    body = section(axis)
    missing = [v for v in OPTIONS[axis] if not re.search(rf"`{re.escape(v)}`|\"{re.escape(v)}\"", body)]
    assert not missing, f"`## {axis}` does not name {missing}"


@pytest.mark.markdown
@pytest.mark.parametrize("axis", AXES)
def test_the_documented_call_is_the_emitted_one(axis: str) -> None:
    """The call's head (up to the first quoted value) is the one `lib_code` emits."""
    sample = {"accent-role": "decor", "boundary": "bar", "meta-style": "muted", "languages-form": "lines",
              "skills-form": "run", "heading-face": "Fraunces", "contact-style": "text", "contact-layout": "two-lines",
              "layout": "sidebar-left", "margins": "wide", "date-place": "inline", "body-face": "Open Sans",
              "entry-order": "org-first", "org-style": "italic", "bullet": "dash"}.get(axis)
    if sample is None:   # accent-hue (a palette flag), bullet-ink (part of the bullet line), heading-class: no Typst of their own
        pytest.skip(f"{axis} has no lib_code line")
    emitted = lib_code({axis: sample})[axis]
    faces = {"heading-face": "#let dispf = (", "body-face": "#let bodyf = ("}
    head = faces.get(axis) or re.sub(r'"[^"]*"', '"<value>"', emitted, count=1).split("<value>")[0]
    assert head in section(axis), (axis, head)
