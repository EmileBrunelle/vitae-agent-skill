"""core.md: section headings are at least HEADING_BODY_RATIO x the body size. The heading is read from the template's
`#let section(`, the body from the family's declared `page.body`, so the recipe cannot contradict the rule that
the gate's WARN and the tuner's size cap rely on."""
import re

import pytest
from _paths import ROOT
from vitae.core.base import HEADING_BODY_RATIO, MARGIN_HEADING_FAMILIES
from vitae.design.tables import FAMILIES
from vitae.verify.typst import heading_size

TEMPLATES = sorted((ROOT / "templates" / "families").glob("*/*.typ"))


def test_every_family_template_was_found():
    assert len({p.parent.name for p in TEMPLATES}) == 14


@pytest.mark.parametrize("path", [p for p in TEMPLATES if p.parent.name not in MARGIN_HEADING_FAMILIES], ids=lambda p: f"{p.parent.name}/{p.name}")
def test_heading_is_at_least_1_15_times_the_body(path):
    text = path.read_text(encoding="utf-8")
    heading, body = heading_size(text), float(FAMILIES[path.parent.name]["page"]["body"].removesuffix("pt"))
    assert heading is not None
    assert heading / body >= HEADING_BODY_RATIO - 1e-9, f"{heading}pt heading over {body}pt body"


def test_the_exemption_is_declared_only_for_families_in_the_table():
    assert MARGIN_HEADING_FAMILIES <= set(FAMILIES)


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_the_recipe_page_margin_is_the_one_the_family_file_sets(family: str) -> None:
    """`pick_design --init` notes a mismatch and `--emit-typ` writes the recipe's margin: both must be the template's."""
    margin = FAMILIES[family]["page"]["margin"]
    src = (ROOT / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8")
    if (mx := re.search(r"^#let mx = (\S+)", src, re.MULTILINE)) is not None:   # avant-poster names its side margin
        src = src.replace("x: mx,", f"x: {mx.group(1)},")
    assert f"({margin})" in src or margin in src, f"{family}: recipe margin {margin!r} is not in resume.typ"
