"""The <vitae-sec> marks of lib.typ, end to end on compiled documents: the x of a sidebar title keeps it from naming a
line of the body column, and a section pushed to the next page carries its mark with it."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from harness import ROOT
from vitae.core import env
from vitae.core.base import SecMark, is_sec_placed
from vitae.verify import cv
from vitae.verify.groups import typst_query
from vitae.verify.layout import PageFacts, _column_union
from vitae.verify.pdf import render_pngs, typst_compile, word_boxes

FONT = '#set text(font: "Liberation Sans", size: 10pt)\n'
# A body column (left) whose lines each carry a small square left of the text (a list decoration, no heading mark) and
# a sidebar (right) whose three section titles sit level with three of the four body lines.
SIDEBAR = ('#import "lib.typ": *\n#set page(width: 400pt, height: 520pt, margin: 20pt)\n' + FONT
           + '#let section = wd-section((t, body, airy: false) => block[#strong(t) \\ #body])\n'
           '#let item(t) = [#box(rect(width: 4pt, height: 4pt, fill: black)) #h(6pt) #t \\ Plain follow-up line of the body column'
           ' \\ Another plain follow-up line]\n'
           '#grid(columns: (250pt, 1fr), column-gutter: 40pt,\n'
           '  [Body column header line with several ordinary words in it], [Sidebar head],\n'
           '  [#v(30pt)#item[First decorative line of the body]], [#v(30pt)#section("Skills")[Python]],\n'
           '  [#v(30pt)#item[Second decorative line of the body]], [#v(30pt)#section("Languages")[French]],\n'
           '  [#v(30pt)#item[Third decorative line of the body]], [#v(30pt)#section("Interests")[Chess]],\n'
           '  [#v(30pt)#item[Fourth decorative line of the body]], [],\n)\n')
# The first section leaves the last ~25 pt of the 701 pt page body free: "Second" (a heading and two lines) does not fit and starts page 2.
PUSHED = ('#import "lib.typ": *\n#set page(paper: "us-letter", margin: 1.6cm)\n' + FONT
          + '#let section = wd-section(section)\n'
          '#section("First")[#v(660pt)]\n'
          '#section("Second")[Body of the second section. #parbreak() More text.]\n')


@pytest.fixture(autouse=True)
def liberation() -> None:
    if "Liberation Sans" not in (env.typst_fonts() or []):
        pytest.skip("Liberation Sans not visible to Typst")


def compile_doc(tmp_path: Path, src: str) -> tuple[Path, Path]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    typ, pdf = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(src, encoding="utf-8")
    ok, err = typst_compile(str(typ), str(pdf))
    assert ok, err
    return typ, pdf


def test_a_sidebar_title_is_matched_to_no_line_of_the_body_column(tmp_path: Path) -> None:
    typ, pdf = compile_doc(tmp_path, SIDEBAR)
    secs = typst_query(str(typ), "<vitae-sec>")
    assert secs is not None and [s["text"] for s in secs] == ["Skills", "Languages", "Interests"]
    pngs = render_pngs(str(typ), str(tmp_path))
    pages = word_boxes(str(pdf))
    assert pngs and pages
    with_x = PageFacts(title_ys=cv._title_ys(secs, 1), title_xs=cv._title_xs(secs, 1))
    assert with_x.title_xs is not None and min(with_x.title_xs) > 250
    assert _column_union(pngs[0], pages[0], [], with_x) == []
    # The same marks from an older lib (no x): each sidebar title names the body line level with it, and the squares
    # of those lines read as heading markers: the control that the squares are real marks and only the x keeps them out.
    without_x = PageFacts(title_ys=with_x.title_ys)
    assert len(_column_union(pngs[0], pages[0], [], without_x)) == 3


def test_title_xs_are_read_only_when_every_mark_of_the_page_carries_one() -> None:
    marks: list[SecMark] = [{"text": "A", "page": 1, "y": 10.0, "x": 5.0}, {"text": "B", "page": 1, "y": 40.0},
                            {"text": "C", "page": 2, "y": 9.0, "x": 7.0}]
    assert cv._title_ys(marks, 1) == (10.0, 40.0)
    assert cv._title_xs(marks, 1) is None            # B has none: parallel to the ys or nothing
    assert cv._title_xs(marks, 2) == (7.0,)
    assert cv._title_xs(None, 1) is None and cv._title_xs([], 1) is None


def test_a_section_pushed_to_the_next_page_keeps_its_mark_beside_its_heading(tmp_path: Path) -> None:
    typ, pdf = compile_doc(tmp_path, PUSHED)
    marks = typst_query(str(typ), "<vitae-sec>")
    assert marks is not None
    secs: list[SecMark] = [m for m in marks if is_sec_placed(m)]
    assert [s["text"] for s in secs] == ["First", "Second"]
    pages = word_boxes(str(pdf), with_text=True)
    assert pages is not None and len(pages) == 2
    offsets: list[float] = []
    for sec in secs:                                           # mark to heading's first word, on the mark's own page
        box = next(b for b, w in pages[sec["page"] - 1] if w == sec["text"])
        offsets.append(box[1] - sec["y"])
    assert secs[1]["page"] == 2 and not any(w == "Second" for _, w in pages[0])
    assert offsets[0] > 0 and offsets[1] == pytest.approx(offsets[0], abs=0.5)   # as far from its heading as when it fits
