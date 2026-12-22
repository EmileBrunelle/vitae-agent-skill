"""The baseline step from the name down to the next line, every family and `header-two-row` layout.

pdf.js (and pdf-parse 2.x) ends a line only when the next one, starting further left, drops by more than half the
previous font size. Under that, a header extracts as "Firstname Lastname[Target title" with no separator.
"""
from __future__ import annotations

import ctypes
import importlib
import shutil
from pathlib import Path

import pytest
import typst
from _paths import ROOT
from vitae.core.pdfium import PdfiumDoc

MIN_STEP_RATIO = 0.53  # pdf.js breaks the line above 0.5 x the name size; the rest is margin
TEMPLATES = ROOT / "templates"
FAMILY_FILES = sorted(p.relative_to(TEMPLATES).as_posix() for p in TEMPLATES.glob("families/*/resume*.typ"))

SNIPPET = r'''#import "lib.typ": *
#set page(width: 16cm, height: auto, margin: 1cm)
#set text(size: 10.5pt)
#header-two-row(
  [#text(size: NAMEpt, weight: "bold")[Firstname Lastname]],
  [#text(size: 10.5pt)[Target title]],
  CONTACT,
  row-gutter: GUTTER, OPTIONS
)
'''


def _step_and_size(pdf: Path) -> tuple[float, float]:
    """(baseline of the name minus baseline of the text emitted after it, font size of the name), in points."""
    raw = importlib.import_module("pypdfium2.raw")
    doc = importlib.import_module("pypdfium2").PdfDocument(str(pdf))
    assert isinstance(doc, PdfiumDoc)
    tp = doc[0].get_textpage()
    text = tp.get_text_range()
    assert len(text) == tp.count_chars(), "a character past the BMP shifts pdfium's indices"
    last = text.lower().index("lastname") + len("lastname") - 1
    after = next(i for i in range(last + 1, len(text)) if text[i].strip())
    x, y = ctypes.c_double(), ctypes.c_double()
    baselines: list[float] = []
    for i in (last, after):
        assert raw.FPDFText_GetCharOrigin(tp, i, ctypes.byref(x), ctypes.byref(y))
        baselines.append(y.value)
    return baselines[0] - baselines[1], float(raw.FPDFText_GetFontSize(tp, last))


def _compile(source: Path, pdf: Path, root: Path) -> tuple[float, float]:
    typst.compile(str(source), output=str(pdf), root=str(root))
    return _step_and_size(pdf)


@pytest.mark.typst
@pytest.mark.parametrize("name", FAMILY_FILES)
def test_every_family_breaks_the_line_after_the_name(tmp_path: Path, name: str) -> None:
    step, size = _compile(TEMPLATES / name, tmp_path / "cv.pdf", TEMPLATES)
    assert size >= 20, "not the name"
    assert step / size >= MIN_STEP_RATIO, f"{name}: {step:.2f}pt under a {size:g}pt name"


def _snippet_step(tmp_path: Path, gutter: str, options: str, name: int = 22, extra: str = "") -> tuple[float, float]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(TEMPLATES / f, tmp_path / f)
    contact = '("a@b.co", "555 0100")' if "contact-layout" in options else "[a\\@b.co]"
    typ = tmp_path / "t.typ"
    typ.write_text(SNIPPET.replace("CONTACT", contact).replace("GUTTER", gutter).replace("OPTIONS", options).replace("NAME", str(name))
                   .replace("[Firstname Lastname]", f"[{extra}Firstname Lastname]"), encoding="utf-8")
    return _compile(typ, tmp_path / "t.pdf", tmp_path)


@pytest.mark.typst
@pytest.mark.parametrize("options", ["", 'align: "bottom"', 'contact-align: "left"', 'contact-layout: "two-lines"',
                                     'contact-layout: "stacked-right"'])
def test_a_tight_row_gutter_still_breaks_the_line_after_the_name(tmp_path: Path, options: str) -> None:
    step, size = _snippet_step(tmp_path, "1pt", options)
    assert step / size >= MIN_STEP_RATIO, f"{options or 'default'}: {step:.2f}pt under a {size:g}pt name"


@pytest.mark.typst
def test_a_row_gutter_above_the_floor_is_used_as_given(tmp_path: Path) -> None:
    wide, _ = _snippet_step(tmp_path, "14pt", "")
    narrow, _ = _snippet_step(tmp_path, "8pt", "")
    assert wide - narrow == pytest.approx(6.0, abs=0.01)


@pytest.mark.typst
@pytest.mark.parametrize("options", ["", 'align: "bottom"', 'contact-layout: "stacked-right"'])
@pytest.mark.parametrize("name", [24, 30, 40])
def test_the_gap_follows_a_larger_name(tmp_path: Path, name: int, options: str) -> None:
    step, size = _snippet_step(tmp_path, "1pt", options, name)
    assert size == pytest.approx(name)
    assert step / size >= 0.52, f"{options or 'default'}: {step:.2f}pt under a {size:g}pt name"


@pytest.mark.typst
@pytest.mark.parametrize("extra", ["Dr \\ ", "Dr\n\n", "#box(width: 1cm, height: 3cm)"], ids=["two-lines", "two-paragraphs", "box"])
@pytest.mark.parametrize("name", [22, 34])
def test_the_gap_follows_the_font_size_not_the_height_of_the_name(tmp_path: Path, name: int, extra: str) -> None:
    plain, _ = _snippet_step(tmp_path, "1pt", "", name)
    assert _snippet_step(tmp_path, "1pt", "", name, extra)[0] == pytest.approx(plain, abs=0.02)


@pytest.mark.typst
@pytest.mark.parametrize(("wrap", "size"), [("box", 40), ("block", 40), ("stack", 40), ("strong", 40), ("heading", 56)])   # a heading is 1.4em
def test_a_wrapped_name_is_measured_too(tmp_path: Path, wrap: str, size: int) -> None:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(TEMPLATES / f, tmp_path / f)
    typ = tmp_path / "w.typ"
    typ.write_text('#import "lib.typ": *\n#set text(size: 40pt)\n'
                   f'#context assert(calc.abs(name-font-size({wrap}[Firstname Lastname]) - {size}pt) < 0.1pt, '
                   f'message: repr(name-font-size({wrap}[Firstname Lastname])))\n', encoding="utf-8")
    typst.compile(str(typ), output=str(tmp_path / "w.pdf"), root=str(tmp_path))


@pytest.mark.typst
@pytest.mark.parametrize("gutter", ["2%", "(8pt,)"])
def test_a_row_gutter_that_is_no_length_is_used_as_given(tmp_path: Path, gutter: str) -> None:
    assert _snippet_step(tmp_path, gutter, 'contact-align: "left"')[0] > 0
