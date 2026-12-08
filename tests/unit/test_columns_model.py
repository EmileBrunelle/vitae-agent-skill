"""The shared column model (verify/columns.py) at its edges: where a strip of the word-box sweep starts and ends, how
many boxes may cross a wide or a narrow gutter, how few boxes show no column, which head marks make a narrow gutter a
column, and which word is a column's first. Word boxes in PDF points, no raster."""

from vitae.core.base import Box
from vitae.verify.columns import MIN_BOXES, _strips, column_gutters, column_starts, gutters, head_starts


def _delta(boxes: list[tuple[float, float]]) -> dict[float, int]:
    out: dict[float, int] = {}
    for a, z in boxes:
        out[a] = out.get(a, 0) + 1
        out[z] = out.get(z, 0) - 1
    return out


def test_a_strip_runs_from_the_edge_where_the_count_falls_to_the_limit_to_the_edge_where_it_rises_past_it():
    delta = _delta([(0.0, 10.0), (30.0, 40.0)])
    assert _strips(delta, 0, 15.0) == [(10.0, 30.0)]           # the space between the two boxes; the right margin is none
    assert _strips(delta, 0, 20.0) == [(10.0, 30.0)]           # exactly min_width wide is wide enough
    assert _strips(delta, 0, 20.5) == []


def test_a_strip_keeps_its_first_edge_across_the_boxes_the_limit_allows():
    # two boxes on each side, one box inside the strip: with a limit of 1 the strip runs from 10 to 40, over that box
    delta = _delta([(0.0, 10.0), (0.0, 10.0), (20.0, 25.0), (40.0, 50.0), (40.0, 50.0)])
    assert _strips(delta, 1, 20.0) == [(10.0, 40.0)]
    assert _strips(delta, 0, 10.0) == [(10.0, 20.0), (25.0, 40.0)]


def _two_columns(rows: int, left: tuple[float, float] = (60.0, 250.0), right: tuple[float, float] = (270.0, 560.0),
                 y0: float = 100.0) -> list[Box]:
    """One box per column per row: `left` and `right` ((x0, x1) pt each)."""
    return [(x0, y0 + 12 * r, x1, y0 + 8 + 12 * r) for r in range(rows) for x0, x1 in (left, right)]


def test_min_boxes_is_the_fewest_that_show_a_column():
    boxes = _two_columns(MIN_BOXES // 2)
    assert len(boxes) == MIN_BOXES
    assert gutters(boxes) == [(250.0, 270.0)]
    assert gutters(boxes[:-1]) == []


def test_a_wide_gutter_tolerates_a_share_of_the_boxes_a_narrow_one_does_not():
    # 200 boxes, 5 full-width lines across a 20 pt gutter: 5 <= 3 % of 200, a wide gutter; more than the 3 a narrow allows
    boxes = _two_columns(100) + [(60.0, 50.0 + r, 560.0, 58.0 + r) for r in range(5)]
    assert gutters(boxes) == [(250.0, 270.0)]


def test_a_narrow_strip_around_a_wide_one_is_one_gutter_from_the_narrow_strip_s_start():
    # two date-sized boxes at the left edge of a 40 pt gutter: the wide sweep (at most 1 box of 40) sees 258-290, the
    # narrow one (at most 3 boxes) 250-290; one gutter, 250-290
    boxes = [*_two_columns(19, right=(290.0, 560.0)), (250.0, 90.0, 258.0, 96.0), (250.0, 330.0, 258.0, 336.0)]
    assert gutters(boxes) == [(250.0, 290.0)]


def test_head_x_s_exactly_one_column_apart_are_still_one_column():
    assert head_starts([10.0, 70.0]) == [10.0]
    assert head_starts([10.0, 70.5]) == [10.0, 70.5]


def test_a_gutter_exactly_wide_cuts_without_heads():
    boxes = _two_columns(20, right=(265.0, 560.0))
    assert column_gutters(boxes, []) == [(250.0, 265.0)]


def test_a_narrow_gutter_cuts_only_with_a_head_strictly_left_of_it_and_one_at_its_end():
    boxes = _two_columns(20, right=(262.0, 560.0))
    g = (250.0, 262.0)
    assert column_gutters(boxes, None) == []                  # heads unknown: a narrow gutter never cuts (pre-lot rule)
    assert column_gutters(boxes, [60.0, 262.0]) == [g]
    assert column_gutters(boxes, [60.0, 260.0]) == [g]        # a head mark _EDGE short of the words (rounding)
    assert column_gutters(boxes, [60.0, 259.5]) == []
    assert column_gutters(boxes, [250.0, 262.0]) == []        # at the gutter's start is not left of it
    assert column_gutters(boxes, [261.0]) == []               # the body's heads alone: a date gutter


def test_unknown_heads_cut_wide_gutters_only():
    wide = _two_columns(20, right=(265.0, 560.0))              # exactly WIDE_GUTTER_PT
    assert column_gutters(wide, None) == [(250.0, 265.0)]
    assert column_gutters(_two_columns(20, right=(264.5, 560.0)), None) == []   # half a point short


def test_a_column_starts_at_its_first_word_never_at_a_line_across_the_gutter():
    # rows low on the page (y ~600 pt: a y never stands in for an x), and a name line from 40 pt across the gutter,
    # centred exactly on the cut (260): it is no column's first word
    boxes = [*_two_columns(20, y0=600.0), (40.0, 560.0, 480.0, 570.0)]
    assert column_gutters(boxes, []) == [(250.0, 270.0)]
    assert column_starts(boxes, []) == [60.0, 270.0]
