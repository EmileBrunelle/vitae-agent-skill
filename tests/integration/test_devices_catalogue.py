"""references/design/devices.md: every heading and header value has an anchored section whose Typst snippet compiles
in a real CV (humanist-quiet's file with the section definition or the header block swapped) and passes the
separation, boundary-device and proximity gates. Review-record and fill verdicts are out of scope for a fixture."""
from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from harness import ROOT, CheckResult

HEADINGS = ("keyline", "underline", "slab", "band", "kicker", "rule-above", "rule-inline", "mark-square", "mark-dot",
            "tick", "lozenge")
HEADERS = ("left-stacked", "two-row-right", "two-row-left", "centred", "masthead", "contacts-first")
IGNORED = ("review", "fill", "pages:")   # review record, page fill and page count (a heading taller than humanist-quiet's may spill to 2 pages): not the device

DEVICES = (ROOT / "references" / "design" / "devices.md").read_text(encoding="utf-8")
# humanist-quiet's `section` is the thin wrapper over lib's: the alias line up to the first blank line
SECTION_DEF = re.compile(r"^#let lib-section = section.*?\n(?=\n)", re.DOTALL | re.MULTILINE)
HEADER_BLOCK = re.compile(r"^// header:.*?(?=^// ---------- Profile)", re.DOTALL | re.MULTILINE)
HD_LETS = ('#let hd-title = [Target title — Degree]\n'
           '#let hd-contact = [#contact(none)[City, Region] #contact-sep(10pt) #contact(none)[(555) 555-0100] '
           '#contact-sep(10pt) #contact(none)[me\\@example.com]]\n')


def snippet(anchor: str) -> str:
    m = re.search(rf"^## {re.escape(anchor)}\n.*?^```typ\n(.*?)^```", DEVICES, re.DOTALL | re.MULTILINE)
    assert m, f"devices.md has no `## {anchor}` section with a typ snippet"
    return m.group(1)


def device_failures(r: CheckResult) -> list[str]:
    return [ln for ln in r.output.splitlines() if ln.startswith("FAIL") and not any(w in ln.lower() for w in IGNORED)]


@pytest.fixture(scope="module")
def build(scratch: Path, log_dir: Path) -> Callable[[str, str], CheckResult]:
    from harness import run_check
    fam = scratch / "templates" / "families" / "humanist-quiet"
    base = (fam / "resume.typ").read_text(encoding="utf-8")
    assert len(SECTION_DEF.findall(base)) == 1 and len(HEADER_BLOCK.findall(base)) == 1, "humanist-quiet changed shape"

    def _build(kind: str, value: str) -> CheckResult:
        code = snippet(f"{kind}-{value}")
        if kind == "heading":
            src = SECTION_DEF.sub(lambda _: code, base, count=1)
        else:
            src = HEADER_BLOCK.sub(lambda _: HD_LETS + code + "\n", base, count=1)
        typ = fam / f"_dev-{kind}-{value}.typ"
        typ.write_text(src, encoding="utf-8")
        return run_check(f"devices/{kind}-{value}", [sys.executable, "-I", "scripts/verify.py", typ.relative_to(scratch),
                         1, 85, 99, "--allow-placeholders"], scratch, None, log_dir)
    return _build


@pytest.mark.markdown   # reads a .md and compiles nothing: docs.yml (no typst CLI, no fonts) runs this one only
def test_catalogue_names_exactly_the_axis_values() -> None:
    found = re.findall(r"^## ((?:heading|header)-[a-z-]+)$", DEVICES, re.MULTILINE)
    assert sorted(found) == sorted([f"heading-{v}" for v in HEADINGS] + [f"header-{v}" for v in HEADERS])


@pytest.mark.parametrize("value", HEADINGS)
def test_heading_snippet_compiles_and_separates(build: Callable[[str, str], CheckResult], value: str) -> None:
    r = build("heading", value)
    assert "FAIL compile" not in r.output and r.rc != 124, r.tail(25)
    assert not device_failures(r), "\n".join(device_failures(r))


@pytest.mark.parametrize("value", HEADERS)
def test_header_snippet_compiles_and_separates(build: Callable[[str, str], CheckResult], value: str) -> None:
    r = build("header", value)
    assert "FAIL compile" not in r.output and r.rc != 124, r.tail(25)
    assert not device_failures(r), "\n".join(device_failures(r))
