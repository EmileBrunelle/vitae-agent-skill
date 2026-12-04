"""Two-column pages: the BODY column is scanned alone (a device that only another column's rows hide is found), but only its
own devices count: bare body boundaries FAIL whatever a sidebar or a full-width header rule carries, and a single-column
page is read as before. One column model serves layout and proximity (verify/columns.py). PIL-built rasters, word boxes in
PDF points, no typst."""

import random

import pytest
from PIL import Image, ImageDraw
from vitae.core.base import Box, HeadMark, Word
from vitae.verify.columns import column_gutters, column_starts, gutters
from vitae.verify.cv import _head_xs
from vitae.verify.groups.proximity import measure_groups
from vitae.verify.layout import PageFacts, _column_spans, _column_union, _crosses_gutter, _crossings, check_whitespace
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
    strips = [(100, 300)]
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
    r = list(check_whitespace(png_path, boxes=boxes, facts=PageFacts(head_xs=None if head_xs is None else tuple(head_xs))))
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


@pytest.mark.parametrize("kind", ["dashed", "under_header_line"])
def test_a_dashed_rule_and_a_rule_under_a_header_line_cross_the_gutter(tmp_path, kind):
    # dashed: a 1 px gap every 100 px (1 %) in a 3 px rule; under_header_line: a solid rule whose rows all lie in the word box of
    # a header line spanning both columns. Neither is a device of the body column, so the bare page still fails
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 150, 420, y0=100, rows=5)
    _flow(d, boxes, 600, 1100, y0=140, seed=2)
    for y in (405, 700, 1000):
        d.rectangle([150, y, 1100, y + 2], fill=20)
        if kind == "dashed":
            for x in range(200, 1100, 100):
                d.rectangle([x, y, x, y + 2], fill=255)
        else:
            boxes.append((150 / FURNITURE_SCALE, (y - 12) / FURNITURE_SCALE, 1100 / FURNITURE_SCALE, (y + 3) / FURNITURE_SCALE))
    im.save(tmp_path / "p.png")
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_crossing_is_measured_from_the_paper_in_both_directions():
    im = Image.new("L", (400, 100), 30)                          # a dark ground, a light rule across the gutter
    ImageDraw.Draw(im).rectangle([20, 10, 380, 12], fill=200)
    assert _crosses_gutter(im, (10, 12), [(100, 300)], 30)
    assert not _crosses_gutter(im, (40, 48), [(100, 300)], 30)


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


# --- review of 747ca4a..60e6211: the head marks may be unknown, the column rule floor, one crossing rule ----------------


def test_a_wide_body_keeps_the_flat_five_percent_inline_rule_floor(tmp_path):
    # a body 870 px wide (68 % of the page): a 68 px rule after each heading is 5.3 % of the page and 7.8 % of the body. An
    # 8 %-of-the-column floor (70 px) refused it, a stricter gate than the flat 5 % of the page it replaced
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 100, 250, word=(14, 30), y0=100, rows=5)
    _flow(d, boxes, 330, 1200, dash=68, y0=140, seed=2, head_h=40)
    im.save(tmp_path / "p.png")
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes, head_xs=[100 / FURNITURE_SCALE, 330 / FURNITURE_SCALE])
    assert not failed and any("boundary devices:" in m for m in msgs)


def _date_gutter_page(tmp_path):
    im, d = _canvas()
    boxes: list[Box] = []
    _flow(d, boxes, 250, 430, word=(14, 30))
    _flow(d, boxes, 444, 1100, dash=100, seed=2, head_h=40)
    im.save(tmp_path / "p.png")
    return str(tmp_path / "p.png"), boxes


def test_unknown_head_marks_never_cut_a_narrow_gutter(tmp_path):
    # no `typst query` (head marks unknown): a narrow date gutter is no column (the pre-lot rule, never looser), so the
    # body's dashes (column floor) do not count and the page fails as the one-column page it is
    png, boxes = _date_gutter_page(tmp_path)
    assert len(gutters(boxes)) == 1
    assert column_gutters(boxes, None) == column_gutters(boxes, []) == []
    failed, msgs = _verdict(png, boxes, head_xs=None)
    assert failed and any("boundaries carry no ink" in m for m in msgs)
    r = list(check_whitespace(png, boxes=boxes))                 # the default facts: marks unknown
    assert any(f for f, _ in r)
    # with heads on both sides the same gutter cuts and the page passes
    failed, _ = _verdict(png, boxes, head_xs=[250 / FURNITURE_SCALE, 444 / FURNITURE_SCALE])
    assert not failed
    # verify reads "unknown" from a missing query only, not from a page without marks
    assert _head_xs(None, 1) is None
    assert _head_xs([HeadMark(text="A", page=2, x=50.0, y=100.0, kind="entry")], 1) == ()


def _sided(d: ImageDraw.ImageDraw, boxes: list[Box], x0: int, x1: int, y0: int, rows: int) -> None:
    """A narrow column of one word per row, `rows` rows 12 px apart from y0 (a date column)."""
    for r in range(rows):
        y = y0 + r * 12
        xa = x0 + (r * 7) % 6
        d.rectangle([xa, y, x1, y + 8], fill=30)
        boxes.append((xa / FURNITURE_SCALE, y / FURNITURE_SCALE, x1 / FURNITURE_SCALE, (y + 8) / FURNITURE_SCALE))


def test_a_full_width_rule_crosses_a_narrow_gutter_beside_a_column_narrower_than_the_reach(tmp_path):
    # a 24 pt date column, an 11 pt gutter, a bare body, a full-width rule at each boundary: the crossing strip reached a
    # fixed 30 pt into the date column, past its words onto the paper margin, so the rule never "crossed" and counted as a
    # device of the body. The strip stops at the neighbour's words: the rule crosses, the bare body fails
    im, d = _canvas()
    boxes: list[Box] = []
    _sided(d, boxes, 250, 280, 120, 90)
    _flow(d, boxes, 294, 1100, y0=140, seed=2)
    for y in (429, 693, 957):                                       # in the date column's line spaces
        d.rectangle([250, y, 1100, y + 2], fill=20)
    im.save(tmp_path / "p.png")
    heads = [250 / FURNITURE_SCALE, 294 / FURNITURE_SCALE]
    assert len(column_gutters(boxes, heads)) == 1
    failed, msgs = _verdict(str(tmp_path / "p.png"), boxes, head_xs=heads)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_a_tinted_sidebar_slab_that_stops_in_the_gutter_crosses_nothing():
    # a sidebar on a pale slab (230 on 255) that fills 93 % of a 60 px gutter: every band beside it was "inked across the
    # gutter" and dropped. A crossing must reach into the body's words; the slab stops before them
    im = Image.new("L", (1000, 100), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([60, 0, 476, 99], fill=230)                      # the slab: sidebar and gutter up to 476
    d.rectangle([477, 40, 479, 50], fill=20)                     # a marker bar at the body heading, on the paper
    d.rectangle([480, 60, 900, 62], fill=20)                     # a body rule
    d.rectangle([100, 80, 900, 82], fill=20)                     # a full-width rule, over the slab and on into the body
    sc = FURNITURE_SCALE
    left = [(150 / sc, 10 / sc, 420 / sc, 18 / sc)]
    right = [(480 / sc, 10 / sc, 1000 / sc, 18 / sc)]
    crossings = _crossings([(0, 450, left), (450, 1000, right)], [(420 / sc, 480 / sc)], 1000)
    assert not _crosses_gutter(im, (40, 50), crossings, 255)
    assert not _crosses_gutter(im, (60, 62), crossings, 255)
    assert _crosses_gutter(im, (80, 82), crossings, 255)


def test_a_text_line_band_never_crosses_on_the_union_of_its_rows():
    # label text | pastille in an 11 pt gutter | bold heading, on one text line: each row has letter and word spaces but
    # the union of the rows is ink over the whole strip. A rule is unbroken on ONE row
    im = Image.new("L", (600, 40), 255)
    d = ImageDraw.Draw(im)
    for y0, y1, starts in ((10, 15, range(330, 460, 9)), (16, 22, range(334, 460, 9))):    # glyphs 6 px, spaces 3 px,
        for x in starts:                                                                    # staggered from row to row
            d.rectangle([x, y0, x + 5, y1], fill=40)
    d.rectangle([400, 8, 414, 24], fill=20)                                     # the pastille, filling the gutter
    crossings = [(363, 451)]
    assert not _crosses_gutter(im, (8, 24), crossings, 255)
    d.rectangle([330, 30, 470, 31], fill=20)                                    # a rule over the same strip
    assert _crosses_gutter(im, (30, 31), crossings, 255)


def test_no_word_in_any_column_leaves_the_page_reading(tmp_path):
    # word boxes off the raster (left of it and right of it): no column has a word to scan, the page's own union stays
    im = Image.new("L", (400, 400), 255)
    d = ImageDraw.Draw(im)
    for y in range(40, 360, 30):                                  # text-like rows: the column scan has white runs to read
        for x in range(40, 340, 40):
            d.rectangle([x, y, x + 25, y + 8], fill=30)
    im.save(tmp_path / "p.png")
    boxes: list[Box] = [(x, 20.0 + 10 * r, x + 30, 28.0 + 10 * r) for r in range(15) for x in (-200.0, 400.0)]
    assert len(_column_spans(boxes, 400, None)) == 2
    union = [(5, 6)]
    assert _column_union(str(tmp_path / "p.png"), boxes, union, PageFacts()) is union


def test_a_crossing_range_past_the_raster_is_cut_to_it():
    # out of the raster is no pixel at all (PIL pads a crop with black): on a black ground a light rule from the edge is
    # ink to its end, the padding would read as paper and break it
    im = Image.new("L", (100, 20), 0)
    ImageDraw.Draw(im).rectangle([0, 5, 99, 6], fill=255)
    assert _crosses_gutter(im, (5, 6), [(-40, 140)], 0)
