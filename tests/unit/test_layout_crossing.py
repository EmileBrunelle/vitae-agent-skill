"""The crossing test of the layout gate at its edges (verify/layout.py, CROSSING): the x-range a row must be ink over
(the gutter, CROSS_REACH_PT into each neighbour's words, clamped to those words less CROSS_EDGE_PT and to the raster), and
the one row that decides (every pixel of it ink, never a row through a word box, never a row past the raster). PIL
rasters at FURNITURE_PPI; word boxes in points."""

from PIL import Image, ImageDraw
from vitae.core.base import Box
from vitae.verify.layout import _crosses_gutter, _crossings
from vitae.verify.page import FURNITURE_SCALE

SC = FURNITURE_SCALE            # 1.25 px a point: the values below are exact


def _col(x0: float, x1: float) -> list[Box]:
    """Two words of a column whose extent is x0-x1 pt, low on the page (a y is never an x)."""
    return [(x0, 600.0, x0 + 5, 610.0), (x1 - 5, 620.0, x1, 900.0)]


def test_the_range_reaches_thirty_points_into_wide_neighbours():
    # gutter 300-312 pt = 375-390 px; 30 pt = 37.5 px each side
    assert SC == 1.25
    assert _crossings([(0, 380, _col(100, 300)), (380, 900, _col(312, 500))], [(300.0, 312.0)], 1000) == [(337, 427)]


def test_the_range_stops_two_points_inside_a_narrower_neighbour_s_words():
    # left words from 290 pt (362.5 px, + 2.5 px), right words to 320 pt (400 px, - 2.5 px)
    assert _crossings([(0, 380, _col(290, 300)), (380, 900, _col(312, 320))], [(300.0, 312.0)], 1000) == [(365, 397)]


def test_a_neighbour_without_words_gives_the_full_reach():
    assert _crossings([(0, 380, []), (380, 900, [])], [(300.0, 312.0)], 1000) == [(337, 427)]


def test_the_range_never_leaves_the_raster():
    # words off the raster on both sides: the range is cut to pixel 0 and pixel w - 1
    assert _crossings([(0, 20, _col(-50, 10)), (20, 50, _col(22, 500))], [(10.0, 22.0)], 50) == [(0, 49)]


def _raster(ink: tuple[int, int, int, int], w: int = 100, h: int = 40, luma: int = 20) -> Image.Image:
    im = Image.new("L", (w, h), 255)
    ImageDraw.Draw(im).rectangle(list(ink), fill=luma)
    return im


def test_every_pixel_of_the_range_must_be_ink():
    im = _raster((1, 10, 98, 11))                   # pixel 0 and pixel 99 stay paper
    assert not _crosses_gutter(im, (10, 11), [(0, 99)], 255)
    assert not _crosses_gutter(im, (10, 11), [(1, 99)], 255)
    assert _crosses_gutter(im, (10, 11), [(1, 98)], 255)
    assert _crosses_gutter(im, (10, 11), [(5, 5)], 255)                   # a one-pixel range is still a range


def test_ink_is_more_than_rule_contrast_from_the_paper():
    assert not _crosses_gutter(_raster((0, 10, 99, 11), luma=235), (10, 11), [(0, 99)], 255)   # exactly 20: paper
    assert _crosses_gutter(_raster((0, 10, 99, 11), luma=234), (10, 11), [(0, 99)], 255)


def test_one_row_decides_alone():
    im = _raster((0, 10, 99, 10))                   # a one-pixel rule, paper on the row under it
    assert _crosses_gutter(im, (10, 10), [(0, 99)], 255)
    assert not _crosses_gutter(im, (8, 9), [(0, 99)], 255)
    assert not _crosses_gutter(im, (11, 12), [(0, 99)], 255)


def test_rows_at_the_raster_s_edges():
    assert _crosses_gutter(_raster((0, 0, 99, 0)), (0, 0), [(0, 99)], 255)        # the first row is a row
    assert _crosses_gutter(_raster((0, 39, 99, 39)), (38, 45), [(0, 99)], 255)    # the last one too
    # past the last row is no row (PIL pads a crop with black, which would read as ink)
    assert not _crosses_gutter(Image.new("L", (100, 40), 255), (37, 45), [(0, 99)], 255)


def test_an_empty_range_is_skipped_not_the_end():
    assert _crosses_gutter(_raster((0, 10, 99, 11)), (10, 11), [(50, 40), (0, 99)], 255)


def test_a_row_through_a_word_box_in_the_range_is_text():
    im = _raster((0, 10, 99, 12))                   # rows 10-12 ink end to end
    on = [(0.0, 8.0, 20.0, 8.8)]                    # a word on rows 10-11 (8 pt = 10 px, 8.8 pt = 11 px)
    assert _crosses_gutter(im, (10, 12), [(0, 99)], 255, on)                    # row 12 is free of words
    assert not _crosses_gutter(im, (10, 11), [(0, 99)], 255, on)
    top = [(0.0, 9.6, 20.0, 12.0)]                  # a word box starting exactly on row 12
    assert not _crosses_gutter(im, (12, 12), [(0, 99)], 255, top)
    bottom = [(0.0, 4.0, 20.0, 9.6)]                # ... and one ending exactly on it
    assert not _crosses_gutter(im, (12, 12), [(0, 99)], 255, bottom)


def test_only_words_in_the_range_make_text():
    im = _raster((0, 10, 99, 12))
    assert _crosses_gutter(im, (10, 12), [(20, 60)], 255, [(56.0, 8.0, 70.0, 9.6)])     # right of 60 px
    assert _crosses_gutter(im, (10, 12), [(20, 60)], 255, [(0.0, 8.0, 15.0, 9.6)])      # left of 20 px
    assert not _crosses_gutter(im, (10, 12), [(20, 60)], 255, [(48.0, 8.0, 70.0, 9.6)])  # starting on 60 px
    assert not _crosses_gutter(im, (10, 12), [(20, 60)], 255, [(0.0, 8.0, 16.0, 9.6)])   # ending on 20 px
