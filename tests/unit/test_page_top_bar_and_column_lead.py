"""Two gates that credited too much: a page-1 header rule counted as a section bar at the top of the page, and the
column-layout exemption of the topmost marked line counted that line as a heading marker."""
import statistics
from pathlib import Path

from PIL import Image, ImageDraw
from vitae import fill as measure_fill
from vitae.verify.page import FURNITURE_SCALE, ColumnScan, boundary_ink, heading_marker_bands

W, H = 1275, 1650


def _raster(tmp: Path, rule_at: int | None, gaps: list[int], marks: list[bool]):
    """A header text line at y=96 (a rule at `rule_at` above it when given), then one section per entry of `gaps`
    (white run before its heading line, 6 text rows, a 4x8 bar left of the heading when `marks[s]`)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[float, float, float, float]] = []

    def row(y: int) -> None:
        for x in range(150, 1100, 60):
            d.rectangle([x, y, x + 44, y + 8], fill=30)
            boxes.append((x / FURNITURE_SCALE, y / FURNITURE_SCALE, (x + 44) / FURNITURE_SCALE, (y + 8) / FURNITURE_SCALE))

    if rule_at is not None:
        d.rectangle([150, rule_at, 1100, rule_at + 3], fill=20)
    row(96)
    y = 96
    for gap, marked in zip(gaps, marks, strict=True):
        y += gap
        for i in range(6):
            row(y)
            if marked and i == 0:
                d.rectangle([132, y, 135, y + 8], fill=20)
            y += 22
    path = str(tmp / "p.png")
    im.save(path)
    _, white, ink = measure_fill.bands(path)
    return path, boxes, white, ink, statistics.median(b - a for a, b in white)


def test_page_one_header_rule_is_not_a_top_bar(tmp_path: Path) -> None:
    _, _, white, ink, med = _raster(tmp_path, 90, [45, 45, 45], [False] * 3)
    top = min(ink)
    assert top in boundary_ink(white, ink, med)                    # page 2+: the margin above it is credited
    assert top not in boundary_ink(white, ink, med, credit_top=False)   # page 1: the header rule is not a boundary


def test_real_top_bar_on_a_later_page_still_counts() -> None:
    assert boundary_ink([(31, 45)], [(27, 31)], med=12.0, credit_top=True) == [(27, 31)]
    assert boundary_ink([(31, 45)], [(27, 31)], med=12.0, credit_top=False) == []


def test_marked_line_below_the_first_heading_is_not_exempt(tmp_path: Path) -> None:
    # the first heading is unmarked; the highest MARKED line is a lower-tier decorative bullet, then one real heading
    png, boxes, white, _, med = _raster(tmp_path, None, [60, 10, 45], [False, True, True])
    assert heading_marker_bands(png, boxes, white, med, column=ColumnScan()) == []


def test_real_lead_heading_in_a_column_still_counts(tmp_path: Path) -> None:
    png, boxes, white, _, med = _raster(tmp_path, None, [30, 45, 45], [True] * 3)
    assert len(heading_marker_bands(png, boxes, white, med, column=ColumnScan())) >= 2


def _title_y(png: str, boxes: list[tuple[float, float, float, float]], n: int) -> float:
    """pt of the n-th line (0-based) of the raster that carries a heading mark: tops of the marked rows, in reading order."""
    im = Image.open(png).convert("L")
    px = im.tobytes()
    rows = [y for y in range(im.height) if px[y * im.width + 133] < 100]
    tops = [y for i, y in enumerate(rows) if i == 0 or y - rows[i - 1] > 1]
    return tops[n] / FURNITURE_SCALE


def test_decorative_bullet_first_in_a_column_is_no_lead_heading(tmp_path: Path) -> None:
    # a bullet is the first marked line, then ONE real heading: with titles, only the real one is a heading -> no system
    png, boxes, white, _, med = _raster(tmp_path, None, [30, 45, 45], [True, False, True])
    assert len(heading_marker_bands(png, boxes, white, med, column=ColumnScan())) >= 2           # raster alone: the hole
    assert heading_marker_bands(png, boxes, white, med, column=ColumnScan([_title_y(png, boxes, 1)])) == []


def test_column_with_two_real_headings_passes_with_titles(tmp_path: Path) -> None:
    png, boxes, white, _, med = _raster(tmp_path, None, [30, 45, 45], [True] * 3)
    titles = [_title_y(png, boxes, 0), _title_y(png, boxes, 1)]
    assert len(heading_marker_bands(png, boxes, white, med, column=ColumnScan(titles))) == 2


def test_no_title_metadata_keeps_the_raster_verdict(tmp_path: Path) -> None:
    png, boxes, white, _, med = _raster(tmp_path, None, [30, 45, 45], [True] * 3)
    assert heading_marker_bands(png, boxes, white, med, column=ColumnScan(None)) \
        == heading_marker_bands(png, boxes, white, med, column=ColumnScan())
