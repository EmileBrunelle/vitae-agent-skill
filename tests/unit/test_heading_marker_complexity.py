"""heading_marker_bands keeps its Python-level work linear in the word boxes (the coverage test reads an index by pixel
row, not every box); the marks are bounded by MARKER_CAP before the pairwise comparison (test_layout_heading_marker)."""
import statistics
from pathlib import Path

import pytest
from _complexity import assert_linear, line_events
from PIL import Image, ImageDraw
from vitae import fill as measure_fill
from vitae.verify import page as page_mod
from vitae.verify.page import FURNITURE_SCALE, heading_marker_bands

W, H = 1275, 1650


def _page(tmp: Path, words: int, marks: int, sections: int = 4) -> tuple[str, list[tuple[float, float, float, float]]]:
    """4 sections after a tall gap; `words` words per body row; `marks` bars at the first line of each section
    repeated (marks per heading, stacked inside the heading's window)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[tuple[float, float, float, float]] = []
    y = 200
    for _ in range(sections):
        y += 45
        for i in range(3):
            for k in range(words):
                x = 150 + (k % 16) * 60
                yy = y + (k // 16) * 0
                d.rectangle([x, yy, x + 44, yy + 8], fill=30)
                boxes.append((x / FURNITURE_SCALE, yy / FURNITURE_SCALE, (x + 44) / FURNITURE_SCALE, (yy + 8) / FURNITURE_SCALE))
            if i == 0:
                for m in range(marks):
                    d.rectangle([132 - 8 * m, y, 135 - 8 * m, y + 8], fill=20)
            y += 22
    path = str(tmp / "c.png")
    im.save(path)
    return path, boxes


def _events(tmp: Path, words: int, marks: int, sections: int = 4) -> int:
    png, boxes = _page(tmp, words, marks, sections)
    _, white, _ = measure_fill.bands(png)
    med = statistics.median(b - a for a, b in white)
    files = frozenset({page_mod.__file__})
    return line_events(files, lambda: heading_marker_bands(png, boxes, white, med))[0]


def test_work_is_linear_in_the_word_boxes(tmp_path: Path) -> None:
    assert_linear(lambda n: _events(tmp_path, n, 1), 4)


def test_work_is_linear_in_the_headings_and_their_marks(tmp_path: Path) -> None:
    # boxes AND marks grow together: a coverage test that read every box per mark would be quadratic here
    assert_linear(lambda n: _events(tmp_path, 16, 3, n), 3, bound=2.7)   # n-1 boundaries: 2, 5, 11


@pytest.mark.parametrize("marks", [1, 3])
def test_marker_page_is_still_found(tmp_path: Path, marks: int) -> None:
    png, boxes = _page(tmp_path, 4, marks)
    _, white, _ = measure_fill.bands(png)
    med = statistics.median(b - a for a, b in white)
    assert heading_marker_bands(png, boxes, white, med)
