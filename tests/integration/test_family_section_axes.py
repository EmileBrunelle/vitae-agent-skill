"""Every family's `section` is a thin wrapper over lib.typ's `section` (its signature mark is lib's `device:`), so the
page-skeleton options reach a CV built on a family. Per family, on its own resume.typ:
  - the default render is pixel-identical (md5 of every page, same machine and fonts) to the family's section as it was
    BEFORE the delegation, frozen in frozen_sections/<family>.typ (the frozen function is the reference: no stored image);
  - `boundary: "none"` + `heading-place: "hang"` through the family's section changes the render and emits both axes.
margin-index's default render was changed on purpose (titles above their content): only the second check applies to it.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and pdf_tool("pdftoppm")), reason="typst CLI + poppler needed")

FROZEN = Path(__file__).parent / "frozen_sections"
FAMILIES = (
    "clause-index",
    "quiet-luxury",
    "mono-technical",
    "margin-index",
    "swiss-grid",
    "humanist-quiet",
    "hard-edge",
    "engraved-card",
    "editorial-serif",
    "color-band",
    "bold-display",
    "avant-poster",
    "keyline-corporate",
)
# the delegated definition: from its alias line up to the first blank line
NEW_DEF = re.compile(r"^#let lib-section = section.*?\n(?=\n)", re.DOTALL | re.MULTILINE)
WD = "#let section = wd-section(section)\n"
# margin-index's section was redrawn on purpose (titles above their content, rule in the margin: reading-order gate), so
# its pre-delegation render is no longer the reference
REDRAWN = {"margin-index"}
HANG = 'heading-place: "hang"'


def compile_family(tmp: Path, name: str, source: str, family: str) -> tuple[Path, list[str]]:
    d = tmp / name
    shutil.copytree(ROOT / "templates", d / "templates", ignore=shutil.ignore_patterns("academic", "families"))
    fam = d / "templates" / "families" / family
    fam.mkdir(parents=True)
    src = fam / "resume.typ"
    src.write_text(source, encoding="utf-8")
    subprocess.run(["typst", "compile", "--root", str(d), str(src), str(d / "o.pdf")], check=True, capture_output=True, text=True)
    subprocess.run(["pdftoppm", "-r", "72", "-png", str(d / "o.pdf"), str(d / "p")], check=True)
    return src, [hashlib.md5(p.read_bytes()).hexdigest() for p in sorted(d.glob("p*.png"))]


def axes(src: Path) -> set[tuple[str, str]]:
    out = subprocess.run(["typst", "query", "--root", str(src.parents[3]), str(src), "<vitae-axis>", "--field", "value"],
                         check=True, capture_output=True, text=True).stdout
    return {(d["axis"], d["value"]) for d in json.loads(out)}


@pytest.mark.parametrize("family", FAMILIES)
def test_family_section_delegates_and_defaults_render_exactly_as_before(tmp_path: Path, family: str) -> None:
    if family in REDRAWN:
        pytest.skip("margin-index was redrawn: titles above their content, a rule in the margin")
    source = (ROOT / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8")
    assert len(NEW_DEF.findall(source)) == 1, "the family's section must be the lib-section wrapper"
    frozen = (FROZEN / f"{family}.typ").read_text(encoding="utf-8")
    _, ref = compile_family(tmp_path, "ref", NEW_DEF.sub(lambda _: frozen.rstrip("\n") + "\n", source, count=1), family)
    _, new = compile_family(tmp_path, "new", source, family)
    assert ref and ref == new


@pytest.mark.parametrize("family", FAMILIES)
def test_family_section_forwards_boundary_and_heading_place(tmp_path: Path, family: str) -> None:
    source = (ROOT / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8")
    assert source.count(WD) == 1
    _, base = compile_family(tmp_path, "base", source, family)
    place = HANG
    opts = f'#let section = section.with(boundary: "none", {place})\n'
    src, pages = compile_family(tmp_path, "opt", source.replace(WD, WD + opts), family)
    assert pages != base, "boundary/heading-place changed nothing: the family's section does not forward them"
    want = {("boundary", "none"), ("heading-place", place.split('"')[1])}
    assert want <= axes(src), f"axes not emitted: {axes(src)}"
