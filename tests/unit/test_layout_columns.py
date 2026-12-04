"""Two-column pages: the BODY column is scanned alone (a device that only another column's rows hide is found), but only its
own devices count: bare body boundaries FAIL whatever a sidebar or a full-width header rule carries, and a single-column
page is read as before. One column model serves layout and proximity (verify/columns.py). PIL-built rasters, word boxes in
PDF points, no typst."""

import random

import pytest
from PIL import Image, ImageDraw
from vitae.core.base import Box, HeadMark, Word
from vitae.verify.columns import column_gutters, column_starts, gutters
from vitae.verify.groups.proximity import measure_groups
from vitae.verify.layout import PageFacts, _column_spans, _crosses_gutter, check_whitespace
from vitae.verify.page import FURNITURE_SCALE

W, H = 1275, 1650
GAP = 45


def column(d: ImageDraw.ImageDraw, boxes: list[Box], x0: int, x1: int, y: int, rows: int, mark: bool, marked: int = 4,
           step: int = 60, size: int = 30, jitter: int = 20) -> None:
    """4 sections of `rows` text rows from x0 to x1 (words `step` apart, `size` + up to `jitter` wide); a 4x8 solid bar left of the heading of the first `marked` when `mark`."""
    for sec in range(4):
        y += GAP
        for i in range(rows):
            # words of uneven width and an uneven start: word spaces never line up from one row to the next, as in text
            for k, x in enumerate(range(x0 + (i * 23) % 40, x1 - 50, step)):
                x1w = x + size + (i * 7 + k * 11) % jitter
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
    assert (len(_column_spans(boxes, 1275, [60.0, 330.0])) == 2) is seen    # layout scans the columns the same cuts make
    assert len(_column_spans(boxes, 1275, [60.0])) == 1             # ... and a date gutter (heads on one side) is no column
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
    strips = [(150, 250, 0.9)]
    assert _crosses_gutter(im, (10, 12), strips, 255)
    assert not _crosses_gutter(im, (40, 48), strips, 255)
    assert not _crosses_gutter(im, (60, 70), strips, 255)   # nothing there


# --- review findings: one column model for layout, the body column, pale rules, rule floors, pastilles -------------------


def _flow(d: ImageDraw.ImageDraw, boxes: list[Box], x0: int, x1: int, word: tuple[int, int] = (30, 48),
          gap: tuple[int, int] = (4, 8), dash: int = 0, mark: tuple[int, int] | None = None, y0: int = 150, rows: int = 8,
          seed: int = 1, head_h: int = 8, pitch: int = 22) -> None:
    """4 sections in one justified column (px, from x0 to x1): a short heading line (3 words, `head_h` tall), then `rows` text
    rows of random words (width within `word`, the spaces `gap` px before justifying: about four fifths of a row is ink).
    `dash`: a rule of that length on the heading line's middle, after its words. `mark` (x offset from x0, width): a solid
    mark left of the heading."""
    rng = random.Random(seed)

    def put(xa: int, xb: int, y: int, h: int = 8) -> None:
        d.rectangle([xa, y, xb, y + h], fill=30)
        boxes.append((xa / FURNITURE_SCALE, y / FURNITURE_SCALE, xb / FURNITURE_SCALE, (y + h) / FURNITURE_SCALE))

    def row(y: int) -> None:
        widths: list[int] = []
        used = 0
        while True:
            w = rng.randint(*word)
            if used + w + (gap[0] if widths else 0) > x1 - x0:
                break
            widths.append(w)
            used += w + (gap[0] if len(widths) > 1 else 0)
        spare = x1 - x0 - sum(widths)                           # justified: the spaces share what is left
        x = x0
        for i, w in enumerate(widths):
            put(x, x + w, y)
            x += w + spare // (len(widths) - 1) + (1 if i < spare % (len(widths) - 1) else 0)

    y = y0
    for _ in range(4):
        y += 60
        for k in range(3):                                       # the heading line
            put(x0 + k * 50, x0 + k * 50 + 40, y, head_h)
        if dash:
            d.rectangle([x0 + 160, y + head_h // 2, x0 + 160 + dash, y + head_h // 2 + 1], fill=20)
        if mark:
            d.rectangle([x0 + mark[0], y - 2, x0 + mark[0] + mark[1], y + head_h + 2], fill=20)
        y += head_h + 14
        for _ in range(rows):
            row(y)
            y += pitch


def _verdict(png_path, boxes, head_xs=()):
    r = list(check_whitespace(png_path, boxes=boxes, facts=PageFacts(head_xs=tuple(head_xs))))
    return any(f for f, _ in r), [m for _, m in r]


def _canvas():
    im = Image.new("L", (W, H), 255)
    return im, ImageDraw.Draw(im)


def test_a_date_gutter_is_no_column_for_the_layout_gate(tmp_path):
    # one column with a 12 pt date gutter (heads only on the body side) and a 24 pt dash after each heading: the dashes are
    # under the page's inline-rule floor and were counted by the looser column scan; now the page is one column and fails
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 250, 430, word=(14, 30))                       # the date column
    _flow(d, boxes, 444, 1100, dash=100, seed=2, head_h=40)                  # the body, 14 px = 11 pt right of it
    im.save(tmp_path / "p.png")
    assert gutters(boxes)                                         # the words do show a narrow gutter ...
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes, head_xs=[444 / FURNITURE_SCALE])
    assert failed and any("boundaries carry no ink" in m for m in msgs)
    # ... and with heads on BOTH sides it is a real column, judged by the column rules as before
    date = (430 / FURNITURE_SCALE, 444 / FURNITURE_SCALE)
    assert date in column_gutters(boxes, [250 / FURNITURE_SCALE, 444 / FURNITURE_SCALE])
    assert date not in column_gutters(boxes, [444 / FURNITURE_SCALE])


def test_the_body_is_the_widest_column_not_the_one_with_most_boxes(tmp_path):
    # a dense sidebar (tag cloud: many small words) carries the only devices; the wide body beside it is bare
    im, d = _canvas()
    boxes: list[Box] = []
    column(d, boxes, 150, 420, 200, 10, True, step=18, size=14, jitter=2)       # the sidebar: a tag cloud, a bar at each heading
    column(d, boxes, 600, 1100, 233, 11, False, step=60, size=40, jitter=9)                              # the body: bare
    im.save(tmp_path / "p.png")
    spans = _column_spans(boxes, W)
    side = sum(1 for b in boxes if b[0] * FURNITURE_SCALE < spans[0][1])
    assert side > len(boxes) - side                               # the sidebar does have the most boxes
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


@pytest.mark.parametrize("luma", [225, 150])
def test_a_pale_full_width_rule_crosses_the_gutter_like_a_dark_one(tmp_path, luma):
    # a rule of luma 225 is a band (more than RULE_CONTRAST from the paper) but was not "ink" for the crossing test
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 150, 420, y0=100, rows=5)
    _flow(d, boxes, 600, 1100, y0=140, seed=2)
    for y in (405, 700, 1000):
        d.rectangle([150, y, 1100, y + 2], fill=luma)
    im.save(tmp_path / "p.png")
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_crossing_is_measured_from_the_paper_in_both_directions():
    im = Image.new("L", (400, 100), 30)                          # a dark ground, a light rule across the gutter
    ImageDraw.Draw(im).rectangle([20, 10, 380, 12], fill=200)
    assert _crosses_gutter(im, (10, 12), [(150, 250, 0.9)], 30)
    assert not _crosses_gutter(im, (40, 48), [(150, 250, 0.9)], 30)


@pytest.mark.parametrize(("dash", "device"), [(30, False), (70, True)])
def test_the_column_inline_rule_floor_scales_with_the_column(tmp_path, dash, device):
    # the body column is 500 px wide (8 % of it: 40 px, under the 5 % page floor of 64 px): a 30 px dash after each heading is
    # a tick, a 70 px one (14 %) a rule. (the page-wide 10 % floor, 127 px, refused the 70 px rule of this column)
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 150, 420, y0=100, rows=5)
    _flow(d, boxes, 600, 1100, dash=dash, y0=140, seed=2, head_h=40)
    im.save(tmp_path / "p.png")
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes)
    assert failed is (not device)
    assert any("boundary devices:" in m for m in msgs) is device


@pytest.mark.parametrize(("dash", "device"), [(51, False), (77, True)])
def test_the_column_inline_rule_floor_never_drops_under_five_percent_of_the_page(tmp_path, dash, device):
    # two columns of 320 px (25 % of the page): 8 % of one is 26 px, so the page floor rules: 4 % of the page (51 px) is a
    # tick, 6 % (77 px) a rule. (a 3 % floor, 38 px, took the 4 % dash for a device)
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 150, 470, dash=dash, y0=100, seed=1, head_h=40)
    _flow(d, boxes, 600, 920, dash=dash, y0=140, seed=2, head_h=40)
    im.save(tmp_path / "p.png")
    heads = [150 / FURNITURE_SCALE, 600 / FURNITURE_SCALE]
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes, head_xs=heads)
    assert failed is (not device)
    assert any("boundary devices:" in m for m in msgs) is device


def test_a_pastille_in_a_narrow_gutter_is_a_device_not_a_crossing_rule(tmp_path):
    # label column | 11 pt gutter | body: a numbered pastille fills the gutter left of each body heading. It touches the whole
    # gutter, so it was dropped as a rule across the columns and the body failed with its markers bare
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 100, 400, y0=100, rows=10)
    gap = 14                                                      # 11 pt
    x0 = 400 + gap
    _flow(d, boxes, x0, 1150, mark=(-gap, gap), y0=140, seed=2)
    im.save(tmp_path / "p.png")
    heads = [100 / FURNITURE_SCALE, x0 / FURNITURE_SCALE]
    assert (400 / FURNITURE_SCALE, x0 / FURNITURE_SCALE) in column_gutters(boxes, heads)       # a narrow gutter, 11 pt
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes, head_xs=heads)
    assert not failed and any("boundary devices:" in m for m in msgs)
