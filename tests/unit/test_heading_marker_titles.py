"""heading_marker_bands in column mode with <vitae-sec> titles: the decoration twin check reads every mark (a square on each
entry is no heading system), a sidebar title is no title of the body column, and the title-to-line reach is bounded."""
import statistics
from pathlib import Path

from PIL import Image, ImageDraw
from vitae import fill as measure_fill
from vitae.verify.page import FURNITURE_SCALE, ColumnScan, heading_marker_bands

W, H = 1275, 1650
SC = FURNITURE_SCALE
Box = tuple[float, float, float, float]


def _raster(tmp: Path, sections: int, entry_marks: bool) -> tuple[str, list[Box], list[tuple[int, int]], float, list[int]]:
    """A header text row, then `sections` blocks: 45 px extra white run, a marked heading row, 2 text rows, then (when
    `entry_marks`) an entry row after 10 extra px carrying the same mark, 2 more rows; without, 3 text rows. Returns (png, boxes, white, median run, heading row tops in px)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    tops: list[int] = []

    def row(y: int, mark: bool) -> None:
        for x in range(150, 1100, 60):
            d.rectangle([x, y, x + 44, y + 8], fill=30)
            boxes.append((x / SC, y / SC, (x + 44) / SC, (y + 8) / SC))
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


def test_title_reach_is_a_line_height_and_a_half(tmp_path: Path) -> None:
    png, boxes, white, med, tops = _raster(tmp_path, 4, entry_marks=False)   # lines are 8 px high
    near = ColumnScan([(t - 11) / SC for t in tops])          # 1.375 line heights above the heading words
    assert len(heading_marker_bands(png, boxes, white, med, column=near)) == 4
    far = ColumnScan([(t - 13) / SC for t in tops])           # 1.625 line heights
    assert heading_marker_bands(png, boxes, white, med, column=far) == []
