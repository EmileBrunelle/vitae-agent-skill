"""heading_marker_bands in column mode with <vitae-sec> titles: the decoration twin check reads every mark (a square on each
entry is no heading system), a sidebar title is no title of the body column, and the title-to-line reach is bounded."""
import math
import statistics
from pathlib import Path

from PIL import Image, ImageDraw
from vitae import fill as measure_fill
from vitae.verify.page import FURNITURE_SCALE, ColumnScan, heading_marker_bands

W, H = 1275, 1650
SC = FURNITURE_SCALE
Box = tuple[float, float, float, float]


def _raster(tmp: Path, sections: int, entry_marks: bool, box_h: int = 8) -> tuple[str, list[Box], list[tuple[int, int]], float, list[int]]:
    """A header text row, then `sections` blocks: 45 px extra white run, a marked heading row, 2 text rows, then (when
    `entry_marks`) an entry row after 10 extra px carrying the same mark, 2 more rows; without, 3 text rows. Returns (png, boxes, white, median run, heading row tops in px)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    tops: list[int] = []

    def row(y: int, mark: bool) -> None:
        for x in range(150, 1100, 60):
            d.rectangle([x, y, x + 44, y + 8], fill=30)
            boxes.append((x / SC, y / SC, (x + 44) / SC, (y + box_h) / SC))
        if mark:
            d.rectangle([132, y, 135, y + 8], fill=20)

    y = 96
    row(y, False)
    for _ in range(sections):
        y += 45
        tops.append(y)
        for i in range(6):
            if i == 3 and entry_marks:
                y += 10
            row(y, i == 0 or (entry_marks and i == 3))
            y += 22
    path = str(tmp / "p.png")
    im.save(path)
    _, white, _ink = measure_fill.bands(path)
    return path, boxes, white, statistics.median(b - a for a, b in white), tops


def test_square_on_every_heading_and_every_entry_is_decoration(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=True)
    scan = ColumnScan([t / SC for t in tops])
    assert heading_marker_bands(png, boxes, white, med, column=scan) == []


def test_square_on_headings_only_still_counts(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    scan = ColumnScan([t / SC for t in tops])
    assert len(heading_marker_bands(png, boxes, white, med, column=scan)) == 4


def test_sidebar_title_is_not_a_title_of_the_body_column(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    body = (150 / SC, 1100 / SC)
    sidebar_x = [20.0] * 4                                  # every title sits left of the body span
    assert heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys, body, sidebar_x)) == []
    body_x = [200.0] * 4
    assert len(heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys, body, body_x))) == 4


def test_title_without_x_whose_nearest_line_has_no_word_in_the_column_is_dropped(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    elsewhere = ColumnScan(ys, (1200 / SC, 1260 / SC))     # the words of those lines are all outside this span
    assert heading_marker_bands(png, boxes, white, med, column=elsewhere) == []
    here = ColumnScan(ys, (150 / SC, 1100 / SC))
    assert len(heading_marker_bands(png, boxes, white, med, column=here)) == 4


def _bands_with_xs(tmp: Path, xs: list[float]) -> list[tuple[int, int]]:
    png, boxes, white, med, tops = _raster(tmp, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    return heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys, (150 / SC, 1100 / SC), xs))


def test_a_title_at_either_edge_of_the_column_span_belongs_to_it_and_one_pixel_beyond_does_not(tmp_path: Path) -> None:
    for edge in (150, 1100):
        assert len(_bands_with_xs(tmp_path, [edge / SC] * 4)) == 4
    for beyond in (149, 1101):
        assert _bands_with_xs(tmp_path, [beyond / SC] * 4) == []


def test_each_title_is_judged_by_its_own_x_and_only_its_own_heading_goes(tmp_path: Path) -> None:
    every = _bands_with_xs(tmp_path, [200.0] * 4)
    assert len(every) == 4
    for k in range(1, 4):                                         # not the first: its gap is under the tier (it follows the header)
        xs = [200.0] * 4
        xs[k] = 20.0                                              # the k-th title is a sidebar title
        assert _bands_with_xs(tmp_path, xs) == [b for i, b in enumerate(every) if i != k]


def test_title_without_x_is_judged_by_the_words_of_its_own_line_inside_the_column(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    first_word = 150 + 44 / 2                                     # the words of a row are 44 px wide, from x = 150
    inside = ColumnScan(ys, (first_word / SC, 1100 / SC))        # the first word's centre is on the edge: it counts
    assert len(heading_marker_bands(png, boxes, white, med, column=inside)) == 4
    outside = ColumnScan(ys, ((first_word + 1) / SC, 1100 / SC))
    assert len(heading_marker_bands(png, boxes, white, med, column=outside)) == 4   # the other words of the line are inside
    right = ColumnScan(ys, (150 / SC, (first_word - 1) / SC))
    assert heading_marker_bands(png, boxes, white, med, column=right) == []         # no word centre left of the first one's
    # only the heading rows lose their words inside the span: the rows around them still have some, and do not count
    narrow = [b for b in boxes if not any(t - 4 <= b[1] * SC <= t + 4 for t in tops) or b[0] * SC < 151]
    span = ColumnScan(ys, (180 / SC, 1100 / SC))                  # the first word (centre 172) is left of it
    assert heading_marker_bands(png, narrow, white, med, column=span) == []
    assert len(heading_marker_bands(png, boxes, white, med, column=span)) == 4


def _at(px: float) -> float:
    """The point value whose pixel position (x SC) is exactly `px`: boundary cases must not hang on a rounding error."""
    f = px / SC
    for _ in range(8):
        if f * SC == px:
            return f
        f = math.nextafter(f, math.inf if f * SC < px else -math.inf)
    raise AssertionError(px)


def _line_keys(boxes: list[Box], tops: list[int]) -> list[tuple[int, int]]:
    """(key, line height) in px of each heading row, as the scan computes them from its first word box."""
    firsts = [next(b for b in boxes if abs(b[1] * SC - t) < 2) for t in tops]
    return [(int(b[1] * SC), int(b[3] * SC) - int(b[1] * SC)) for b in firsts]


def test_a_title_near_no_heading_does_not_stop_the_titles_after_it(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    assert len(heading_marker_bands(png, boxes, white, med, column=ColumnScan([0.0, *ys]))) == 4


def _lone_first_words(boxes: list[Box], tops: list[int], rows: range) -> list[Box]:
    """`boxes` where the heading rows in `rows` keep their first word only (centre 172 px)."""
    gone = [t for i, t in enumerate(tops) if i in rows]
    return [b for b in boxes if not any(abs(b[1] * SC - t) < 2 for t in gone) or b[0] * SC < 151]


def test_a_title_without_x_is_dropped_alone_when_its_line_has_no_word_in_the_column(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    every = heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys, (180 / SC, 1100 / SC)))
    assert len(every) == 4
    narrow = _lone_first_words(boxes, tops, range(1, 2))          # the second heading's line has only its first word
    got = heading_marker_bands(png, narrow, white, med, column=ColumnScan(ys, (180 / SC, 1100 / SC)))
    assert got == [b for i, b in enumerate(every) if i != 1]


def test_a_word_centre_on_either_edge_of_the_span_is_inside_it(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    ys = [t / SC for t in tops]
    lone = _lone_first_words(boxes, tops, range(4))
    first = next(b for b in lone if b[0] * SC < 151)
    centre = (first[0] + first[2]) / 2                           # the same words, the same arithmetic as the scan's
    assert len(heading_marker_bands(png, lone, white, med, column=ColumnScan(ys, (centre, centre)))) == 4
    for span in ((_at(centre * SC + 0.5), 1100 / SC), (0.0, _at(centre * SC - 0.5))):
        assert heading_marker_bands(png, lone, white, med, column=ColumnScan(ys, span)) == []


def test_a_word_on_a_neighbouring_row_is_not_a_word_of_the_titles_line(tmp_path: Path) -> None:
    """The words of the line count when their tops lie within half a line height (9 px lines: 4, not 4.5) of its key."""
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False, box_h=9)
    ys = [t / SC for t in tops]
    keys = _line_keys(boxes, tops)
    assert {lh for _, lh in keys} == {9}
    right = (1120 / SC, 1300 / SC)                              # right of every word of the rows: only a decoy is inside
    for dy, counted in ((0, True), (3, True), (4, True), (4.5, False), (5, False), (-4, True), (-5, False)):
        decoys = [(1130 / SC, _at(k + dy), 1174 / SC, _at(k + dy + 9)) for k, _ in keys]
        got = heading_marker_bands(png, [*boxes, *decoys], white, med, column=ColumnScan(ys, right))
        assert (len(got) == 4) is counted, dy


# The mark of a section title is emitted BEFORE its block (above-spacing, rule, gap), so it sits ABOVE the heading words.
# Measured on Liberation Sans / Serif 9-12 pt, default section: (font size pt, offset pt of the words below the mark,
# smallest line box px at 90 ppi) -- the offset is 1.60-1.82 line heights.
MEASURED = [("Sans", 9, 14.4, 10), ("Sans", 10, 15.6, 11), ("Sans", 11, 16.8, 12), ("Sans", 12, 17.9, 14),
            ("Serif", 9, 14.6, 10), ("Serif", 10, 15.8, 11), ("Serif", 11, 17.0, 12), ("Serif", 12, 18.1, 13)]


def _below_marks(tops: list[int], px: float) -> list[float]:
    """Title y (pt) of marks `px` pixels above the heading rows (negative: below them)."""
    return [(t - px) / SC for t in tops]


def test_measured_default_section_marks_above_the_heading_match_it(tmp_path: Path) -> None:
    for font, size, off_pt, lh in MEASURED:
        png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False, box_h=lh)
        ys = _below_marks(tops, off_pt * SC)
        assert off_pt * SC / lh > 1.5, (font, size)                  # beyond the old 1.5 line height reach
        none = heading_marker_bands(png, boxes, white, med, column=ColumnScan())   # the raster alone decides
        assert len(none) == 4
        assert heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys)) == none, (font, size)
        side = ColumnScan(ys, (150 / SC, 1100 / SC), [200.0] * 4)   # sidebar layout: the body column's own titles
        assert heading_marker_bands(png, boxes, white, med, column=side) == none, (font, size)


def _pairs_raster(tmp: Path, pairs: int = 4) -> tuple[str, list[Box], list[tuple[int, int]], float, list[int], list[int]]:
    """`pairs` blocks, each: an UNMARKED candidate line A (17 px of white above it: boundary-tall, but under the top tier),
    a marked heading B 30 px below A (22 px of white above it: the top tier), then 3 plain rows. Rows are 8 px ink in
    10 px word boxes. Returns (png, boxes, white, median run, tops of A, tops of B)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    a_tops: list[int] = []
    b_tops: list[int] = []

    def row(y: int, mark: bool) -> None:
        for x in range(150, 1100, 60):
            d.rectangle([x, y, x + 44, y + 8], fill=30)
            boxes.append((x / SC, y / SC, (x + 44) / SC, (y + 10) / SC))
        if mark:
            d.rectangle([132, y, 135, y + 8], fill=20)

    y = 96
    row(y, False)
    for _ in range(pairs):
        y += 8 + 17
        a_tops.append(y)
        row(y, False)
        y += 8 + 22
        b_tops.append(y)
        row(y, True)
        for _ in range(3):
            y += 22
            row(y, False)
    path = str(tmp / "pairs.png")
    im.save(path)
    _, white, _ink = measure_fill.bands(path)
    return path, boxes, white, statistics.median(b - a for a, b in white), a_tops, b_tops


def test_a_mark_between_two_lines_belongs_to_the_lower_one(tmp_path: Path) -> None:
    """The mark sits 6 px (0.6 line height, past the half-line tolerance) below the candidate line A and 24 px above the
    marked heading B: the title is the first line at or below it, B -- not A, the nearer one."""
    png, boxes, white, med, a_tops, _b_tops = _pairs_raster(tmp_path)
    scan = ColumnScan([(a + 6) / SC for a in a_tops])
    assert len(heading_marker_bands(png, boxes, white, med, column=scan)) == 4
    unmarked = ColumnScan([(a + 5) / SC for a in a_tops])        # within the half-line tolerance: A is the title's line
    assert heading_marker_bands(png, boxes, white, med, column=unmarked) == []


def test_a_title_with_no_marked_line_within_the_bound_matches_nothing(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)   # lines are 8 px high
    keys = _line_keys(boxes, tops)
    for sign_px, matches in ((2.5 * 8, True), (2.5 * 8 + 0.5, False)):
        ys = [_at(k - sign_px) for k, _ in keys]
        got = heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys))
        assert (len(got) == 4) is matches, sign_px
    # half a line of rounding above the mark is tolerated, more is not
    for dy, matches in ((4.0, True), (4.5, False)):
        ys = [_at(k + dy) for k, _ in keys]
        assert (len(heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys))) == 4) is matches, dy


def test_a_title_whose_line_is_not_a_candidate_does_not_take_the_next_titles_line(tmp_path: Path) -> None:
    """Title 0's own heading line has no word box (not a candidate): the next candidate below its mark is heading 1, the line of
    title 1, far beyond the bound -- so title 0 matches nothing and the three other headings count once each."""
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)
    keys = _line_keys(boxes, tops)
    nobox = [b for b in boxes if abs(b[1] * SC - tops[0]) >= 2]
    ys = [_at(keys[0][0] - 12), _at(keys[1][0] - 12), _at(keys[2][0] - 12), _at(keys[3][0] - 12)]
    got = heading_marker_bands(png, nobox, white, med, column=ColumnScan(ys))
    full = heading_marker_bands(png, boxes, white, med, column=ColumnScan(ys))
    assert len(full) == 4
    assert len(got) == 3
