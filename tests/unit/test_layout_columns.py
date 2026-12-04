"""Two-column pages: the BODY column is scanned alone (a device that only another column's rows hide is found), but only its
own devices count: bare body boundaries FAIL whatever a sidebar or a full-width header rule carries, and a single-column
page is read as before. One column model serves layout and proximity (verify/columns.py). PIL-built rasters, word boxes in
PDF points, no typst."""

import pytest
from PIL import Image, ImageDraw
from vitae.core.base import Box, HeadMark, Word
from vitae.verify.columns import column_starts, gutters
from vitae.verify.groups.proximity import measure_groups
from vitae.verify.layout import _column_spans, _crosses_gutter, check_whitespace
from vitae.verify.page import FURNITURE_SCALE

W, H = 1275, 1650
GAP = 45


def column(d: ImageDraw.ImageDraw, boxes: list[Box], x0: int, x1: int, y: int, rows: int, mark: bool, marked: int = 4) -> None:
    """4 sections of `rows` text rows from x0 to x1; a 4x8 solid bar left of the heading of the first `marked` when `mark`."""
    for sec in range(4):
        y += GAP
        for i in range(rows):
            # words of uneven width and an uneven start: word spaces never line up from one row to the next, as in text
            for k, x in enumerate(range(x0 + (i * 23) % 40, x1 - 50, 60)):
                x1w = x + 30 + (i * 7 + k * 11) % 20
                d.rectangle([x, y, x1w, y + 8], fill=30)
                boxes.append((x / FURNITURE_SCALE, y / FURNITURE_SCALE, x1w / FURNITURE_SCALE, (y + 8) / FURNITURE_SCALE))
            if mark and i == 0 and sec < marked:
                d.rectangle([x0 - 18, y, x0 - 15, y + 8], fill=20)
            y += 22


def page(tmp_path, left: bool, right: bool, single: bool = False, rules: tuple[int, ...] = (), body_marks: int = 4):
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    if single:
        column(d, boxes, 150, 1100, 200, 6, left)
    else:
        column(d, boxes, 150, 420, 200, 6, left)       # rows of the two columns do not line up: no full-width
        column(d, boxes, 600, 1100, 233, 5, right, body_marks)     # white row at a boundary of either
    for y in rules:                                   # a full-width rule (header rule, section rule) across both columns
        d.rectangle([150, y, 1100, y + 2], fill=20)
    path = str(tmp_path / "p.png")
    im.save(path)
    return path, boxes


def verdict(tmp_path, **kw):
    png, bx = page(tmp_path, **kw)
    r = list(check_whitespace(png, boxes=bx))
    return any(f for f, _ in r), [m for _, m in r]


def test_the_gutter_splits_a_two_column_page_and_not_a_single_column_one(tmp_path):
    _, bx = page(tmp_path, True, True)
    assert len(_column_spans(bx, W)) == 2          # one cut, in the gutter
    _, bx = page(tmp_path, True, True, single=True)
    assert _column_spans(bx, W) == [(0, W)]


def test_a_device_in_the_body_column_is_a_boundary_device(tmp_path):
    # the body is the column with the most words (the right one); a sidebar beside it may carry devices or none
    for left in (False, True):
        failed, msgs = verdict(tmp_path, left=left, right=True)
        assert not failed and any("boundary devices:" in m for m in msgs)


def test_devices_only_in_the_sidebar_do_not_save_bare_body_boundaries(tmp_path):
    failed, msgs = verdict(tmp_path, left=True, right=False)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_a_full_width_rule_counts_once_not_once_per_column(tmp_path):
    # ONE rule across both columns, in the white rows between their sections, was found once per column scanned (2 =
    # the quorum) with no device in either; it is no device of the body, and the bare boundaries still fail
    failed, msgs = verdict(tmp_path, left=False, right=False, rules=(405,))
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_two_columns_without_any_device_still_fail(tmp_path):
    failed, msgs = verdict(tmp_path, left=False, right=False)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_single_column_page_is_unchanged(tmp_path):
    failed, _ = verdict(tmp_path, left=False, right=False, single=True)
    assert failed
    failed, msgs = verdict(tmp_path, left=True, right=False, single=True)
    assert not failed and any("boundary devices:" in m for m in msgs)


def _text_boxes(lefts: list[tuple[float, float]], rows: int = 30) -> list[Box]:
    """Word boxes (pt) of columns spanning `lefts` ((x0, x1) each), words of uneven width, space never aligned row to row."""
    boxes: list[Box] = []
    for r in range(rows):
        for x0, x1 in lefts:
            x = x0                                              # left-aligned columns
            k = 0
            while x + 4 < x1:                                  # justified: every row ends at the column's edge
                w = min(18 + (r * 5 + k * 7) % 22, x1 - x)
                boxes.append((x, 100.0 + r * 12, x + w, 108.0 + r * 12))
                x += w + 3 + (r * 3 + k) % 4
                k += 1
    return boxes


@pytest.mark.parametrize(("gap", "seen"), [(12.0, True), (10.0, True), (5.0, False)])
def test_a_narrow_gutter_is_one_model_for_layout_and_proximity(gap, seen):
    boxes = _text_boxes([(60.0, 250.0), (250.0 + gap, 560.0)])
    assert bool(gutters(boxes)) is seen
    assert (len(_column_spans(boxes, 1275)) == 2) is seen          # layout scans the columns the gutters cut
    # proximity reads the same gutters: a narrow one is a column when heads sit on both sides of it ...
    # (a head x far off the words' edge: the edges come from the words when a gutter cuts, from the heads when none does)
    assert (column_starts(boxes, [60.0, 330.0])[1] != 330.0) is seen
    # ... and is no column when only one side has heads (a date gutter), a wide one always is (a sidebar without heads)
    assert len(column_starts(boxes, [60.0])) == 1
    assert len(column_starts(_text_boxes([(60.0, 250.0), (290.0, 560.0)]), [60.0])) == 2


def test_word_spaces_of_a_one_column_page_are_no_gutter():
    assert gutters(_text_boxes([(60.0, 560.0)])) == []


def test_a_sparse_page_falls_back_on_the_head_marks():
    boxes = [(60.0, 100.0, 90.0, 108.0)] * 5
    assert column_starts(boxes, [60.0, 62.0, 380.0]) == [60.0, 380.0]


def _entry_words(sidebar: bool) -> list[Word]:
    words: list[Word] = []
    for r in range(9):                                            # body column: two entries, 3 lines each after the head
        y = 100.0 + 12 * r + (12 if r > 3 else 0)
        for k, x in enumerate((50.0, 90.0, 140.0, 190.0)):
            words.append((x, y, x + 30, y + 8, "RoleA" if (r, k) == (0, 0) else "RoleB" if (r, k) == (5, 0) else "lorem"))
    if sidebar:                                                   # a sidebar on the right, NO head marks, other line pitch
        words.extend((x + (r * 7) % 9, 98.0 + 7.5 * r, x + 30, 104.0 + 7.5 * r, "side")
                     for r in range(22) for x in (400.0, 450.0, 500.0))
    return words


def test_a_sidebar_without_head_marks_is_a_column_for_proximity():
    heads = [HeadMark(text="RoleA", page=1, x=50.0, y=100.0, kind="entry"),
             HeadMark(text="RoleB", page=1, x=50.0, y=160.0, kind="entry")]
    alone = measure_groups(heads, [], [_entry_words(False)])
    beside = measure_groups(heads, [], [_entry_words(True)])
    assert alone[0] and beside == alone                           # the sidebar's lines never merge into the body's


def test_a_band_with_ink_across_a_gutter_belongs_to_no_column():
    im = Image.new("L", (400, 100), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([20, 10, 380, 12], fill=20)                 # a rule across the whole page, gutter included
    d.rectangle([180, 40, 183, 48], fill=20)                # a marker bar at the gutter's edge only
    strips = [(150, 250)]
    assert _crosses_gutter(im, (10, 12), strips, 255)
    assert not _crosses_gutter(im, (40, 48), strips, 255)
    assert not _crosses_gutter(im, (60, 70), strips, 255)   # nothing there
