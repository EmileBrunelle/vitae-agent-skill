"""An inline separator between two items of one line keeps the line in reading order in every extractor.

Poppler's default `pdftotext` (geometric block sort, what `verify.py --text` prints) cuts a line at a glyph-less gap
wider than about a third of an em and reads the right-hand piece AFTER the next heading ("Irish (Leaving Cert. level)"
came out under INTERESTS, whenever the lines below are shorter than the line above). A real glyph in the gap keeps the line whole. Each construct that joins two language items on
one line (`languages(form: "inline")` and the hand-written lines of the résumé templates) is compiled, followed by a
heading, and read back with plain `pdftotext`, `-layout` and pypdf: the second item must come before the heading.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT
from pypdf import PdfReader

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and shutil.which("pdftotext")), reason="typst CLI / poppler missing")

TEMPLATES = ROOT / "templates"
LINE = re.compile(r"^\[Language\] \(\[level as stated\]\).*\[Language\]\]? \(\[level as stated\]\)$", re.MULTILINE)
SECOND, HEADING = "Irish (Leaving Cert. level)", "INTERESTS"
TEMPLATE_FILES = sorted(p for p in [TEMPLATES / "resume.typ", *TEMPLATES.glob("families/*/resume*.typ")] if LINE.search(p.read_text("utf-8")))


def compile_pdf(tmp_path: Path, body: str, size: int) -> Path:
    """`body` followed by a heading and a paragraph, against the real lib, at body size `size` pt."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(TEMPLATES / f, tmp_path)
    typ, pdf = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(
        '#import "lib.typ": *\n#let accent = rgb("#214a48")\n#let accent2 = rgb("#3e2325")\n#let ink = rgb("#565c5c")\n'
        f'#set page(width: 21cm, height: 12cm, margin: 2cm)\n#set text(font: "Liberation Sans", size: {size}pt)\n'
        f'{body}\n\n#v(8pt)\n#text(weight: "bold")[{HEADING}]\n\nCoach of a team\n', encoding="utf-8")
    subprocess.run(["typst", "compile", str(typ), str(pdf)], check=True, capture_output=True, text=True)
    return pdf


def assert_second_item_before_heading(pdf: Path) -> None:
    def pdftotext(*mode: str) -> str:
        return subprocess.run(["pdftotext", *mode, str(pdf), "-"], check=True, capture_output=True, text=True).stdout

    readings = {"pdftotext": pdftotext(), "pdftotext -layout": pdftotext("-layout"),
                "pypdf": "\n".join(p.extract_text() for p in PdfReader(pdf).pages)}
    for name, text in readings.items():
        flat = " ".join(text.split())
        assert 0 <= flat.find("Irish") < flat.find(HEADING), f"{name}: {flat!r}"


@pytest.mark.parametrize("size", [9, 10, 11])
def test_languages_inline_keeps_both_items_before_the_next_heading(tmp_path: Path, size: int) -> None:
    body = '#languages((("English", "Native"), ("Irish", "Leaving Cert. level")), form: "inline")'
    assert_second_item_before_heading(compile_pdf(tmp_path, body, size))


@pytest.mark.parametrize("src", TEMPLATE_FILES, ids=lambda p: str(p.relative_to(TEMPLATES)))
def test_a_template_languages_line_keeps_both_items_before_the_next_heading(tmp_path: Path, src: Path) -> None:
    (line,) = LINE.findall(src.read_text("utf-8"))
    body = line
    for old, new in (("[Language]", "[English]"), ("[level as stated]", "[Native]"), ("[Language]", "[Irish]"),
                     ("[level as stated]", "[Leaving Cert. level]")):
        body = body.replace(old, new, 1)
    assert_second_item_before_heading(compile_pdf(tmp_path, body, 10))
