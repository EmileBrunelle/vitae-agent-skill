"""Contract: a document-level axis (`set-accent-role`, `set-meta-style`) wins over the styles a family wrapper passes to
lib's entry() / section() (`date-st`, `note-st`, `org-st`, `title-st`, `stroke`), wherever the setter sits relative to the
wrappers. Per family, on its own resume.typ: the axis is emitted (typst query) AND visible (a pixel colour inside the date's
box, an italic face in the PDF); with no axis the render is unchanged."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool
from PIL import Image
from vitae.verify.pdf import word_boxes

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and pdf_tool("pdftoppm")), reason="typst CLI + poppler needed")

# families whose wrappers pass explicit date-st / note-st (and title-st / stroke) to lib's entry() and section()
FAMILIES = ("swiss-grid", "keyline-corporate", "color-band", "quiet-luxury")
MAGENTA = (255, 0, 255)
IMPORT = '#import "../../lib.typ": *\n'
WRAPPERS = "#let section = wd-section(section)\n"
ROLE = '#set-accent-role("name-dates", accent: rgb("#ff00ff"))\n'
ITALIC = '#set-meta-style("italic")\n'
EARLY, LATE = "early", "late"   # right after the lib import (before the wrappers) / after the family's own wrappers


def build(tmp: Path, family: str, line: str, where: str) -> Path:
    shutil.copytree(ROOT / "templates", tmp / "templates", ignore=shutil.ignore_patterns("academic"), dirs_exist_ok=True)
    src = tmp / "templates" / "families" / family / "resume.typ"
    text = src.read_text(encoding="utf-8")
    anchor = IMPORT if where == EARLY else WRAPPERS
    assert text.count(anchor) == 1, (family, anchor)
    src.write_text(text.replace(anchor, anchor + line), encoding="utf-8")
    pdf = tmp / "o.pdf"
    subprocess.run(["typst", "compile", "--root", str(tmp), str(src), str(pdf)], check=True, capture_output=True, text=True)
    return pdf


def axes(tmp: Path, family: str) -> set[tuple[str, str]]:
    src = tmp / "templates" / "families" / family / "resume.typ"
    out = subprocess.run(["typst", "query", "--root", str(tmp), str(src), "<vitae-axis>", "--field", "value"],
                         check=True, capture_output=True, text=True).stdout
    return {("accent-role" if "name-dates" in v else "meta-style", v) for v in re.findall(r'"(name-dates|italic)"', out)}


def magenta_in_dates(pdf: Path) -> int:
    """Magenta pixels (2x scale) inside the box of every `YYYY` word of page 1 (the template's date placeholders)."""
    subprocess.run(["pdftoppm", "-r", "144", "-f", "1", "-l", "1", "-png", str(pdf), str(pdf.parent / "pg")], check=True)
    im = Image.open(next(pdf.parent.glob("pg*.png"))).convert("RGB")
    ws = (word_boxes(str(pdf), with_text=True) or [[]])[0]
    n = 0
    for box, word in ((w[0], w[1]) for w in ws):
        if "YYYY" in word:
            x0, y0, x1, y1 = (int(c * 2) for c in box)
            n += sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if im.getpixel((x, y)) == MAGENTA)
    return n


def italic_faces(pdf: Path) -> int:
    return len(re.findall(rb"Italic", pdf.read_bytes()))


@pytest.mark.parametrize("where", [EARLY, LATE])
@pytest.mark.parametrize("family", FAMILIES)
def test_accent_role_recolours_the_family_dates(tmp_path: Path, family: str, where: str) -> None:
    base = build(tmp_path / "base", family, "", where)
    drawn = build(tmp_path / "role", family, ROLE, where)
    assert magenta_in_dates(base) == 0
    assert magenta_in_dates(drawn) > 0                       # the role's accent reaches the family's explicit date-st
    assert ("accent-role", "name-dates") in axes(tmp_path / "role", family)


@pytest.mark.parametrize("where", [EARLY, LATE])
@pytest.mark.parametrize("family", FAMILIES)
def test_meta_style_restyles_the_family_note_line(tmp_path: Path, family: str, where: str) -> None:
    base = build(tmp_path / "base", family, "", where)
    drawn = build(tmp_path / "ital", family, ITALIC, where)
    assert italic_faces(drawn) > italic_faces(base)          # the family's note-st / org-st now set italic
    assert ("meta-style", "italic") in axes(tmp_path / "ital", family)
    assert ("meta-style", "italic") not in axes(tmp_path / "base", family)
