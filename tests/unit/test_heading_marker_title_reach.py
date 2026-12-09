"""Column-mode heading markers read through `_column_union`: a title whose mark lies left of the body span (a label column
cut off by a NARROW gutter) still names its heading; a sidebar title (WIDE gutter) does not; a non-title mark above the
first title does not veto the heading marks of its size. PIL-built rasters, word boxes in PDF points, no typst."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from vitae.verify.layout import PageFacts, _column_union
from vitae.verify.page import FURNITURE_SCALE

W, H = 1275, 1650
SC = FURNITURE_SCALE
Box = tuple[float, float, float, float]


def _page(tmp: Path, label_right: int, body_left: int, sections: int = 4, header_mark: bool = False, entry_marks: bool = False) -> tuple[str, list[Box], list[float]]:
    """A label box (px x 25..label_right) and a body box (px x body_left..1100) on every row; a header row, then `sections`
    blocks: 45 px of extra white, a heading row with a 4x8 bar left of the body box, 5 more rows. `header_mark`: the header
    gets a second line carrying the same bar. Returns (png, boxes, heading row tops in px)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    tops: list[int] = []

    def row(y: int, mark: bool) -> None:
        for x0, x1 in ((25, label_right), (body_left, 1100)):
            for x in range(x0, x1, 52):                  # words of 44 px in ONE box: no strip of the row is free of boxes
                d.rectangle([x, y, min(x + 44, x1), y + 8], fill=30)
            boxes.append((x0 / SC, y / SC, x1 / SC, (y + 8) / SC))
        if mark:
            d.rectangle([body_left - 6, y, body_left - 3, y + 8], fill=20)

    y = 96
    row(y, False)
    if header_mark:                                      # a second header line (17 px of white above it: under the top tier) with the bar
        y += 8 + 17
        row(y, True)
    for _ in range(sections):
        y += 45
        tops.append(y)
        for i in range(6):
            if i == 3 and entry_marks:
                y += 10                                  # white above the entry line: it is a candidate line
            row(y, i == 0 or (entry_marks and i == 3))
            y += 22
    path = str(tmp / "p.png")
    im.save(path)
    return path, boxes, [t / SC for t in tops]


def _bands(tmp: Path, label_right: int, body_left: int, title_x_px: float, header_mark: bool = False, entry_marks: bool = False) -> list[tuple[int, int]]:
    png, boxes, ys = _page(tmp, label_right, body_left, header_mark=header_mark, entry_marks=entry_marks)
    xs = (title_x_px / SC,) * len(ys)
    facts = PageFacts(head_xs=(25 / SC, body_left / SC), title_ys=tuple(ys), title_xs=xs)
    return _column_union(png, boxes, [], facts)


def test_a_title_left_of_a_narrow_gutter_cut_still_names_its_heading(tmp_path: Path) -> None:
    # labels end at 130 px, the body starts at 145: a 12 pt gutter, cut in the middle only because head marks are on both sides
    assert len(_bands(tmp_path, 130, 145, 25)) == 4


def test_a_title_inside_the_cut_span_counts(tmp_path: Path) -> None:
    assert len(_bands(tmp_path, 130, 145, 200)) == 4


def test_a_same_size_mark_above_the_first_title_does_not_veto_the_headings(tmp_path: Path) -> None:
    # a contact icon / header bullet of the heading marks' size sits on the header row, above every title
    assert len(_bands(tmp_path, 130, 145, 200, header_mark=True)) == 4


def test_a_title_of_a_column_behind_a_wide_gutter_is_dropped_at_its_midpoint(tmp_path: Path) -> None:
    # labels end at 100 px, the body starts at 145: a 36 pt gutter, wide, cut at 122 px. A title at the cut is the body's, one px left is the sidebar's.
    assert len(_bands(tmp_path, 100, 145, 122)) == 4
    assert _bands(tmp_path, 100, 145, 121) == []
    assert _bands(tmp_path, 100, 145, 25) == []


def test_a_same_size_mark_on_every_entry_below_the_first_title_still_vetoes(tmp_path: Path) -> None:
    assert _bands(tmp_path, 130, 145, 200, entry_marks=True) == []
    assert _bands(tmp_path, 130, 145, 200, header_mark=True, entry_marks=True) == []
