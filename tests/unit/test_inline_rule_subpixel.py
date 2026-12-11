"""inline_rule_bands: a hairline at a fractional pixel position (split over two rows, each too faint alone) is still found."""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from vitae.verify.page import inline_rule_bands

W, H = 765, 990   # US Letter at 90 ppi, the gate's scan


def page(tmp: Path, rows: dict[int, int]) -> str:
    """A white page with a heading word box at the left of the rule rows; `rows` = {pixel row: darkness under paper}."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    for y, dark in rows.items():
        d.line((150, y, 700, y), fill=255 - dark)
    out = tmp / "p.png"
    im.save(out)
    return str(out)


BOXES = [(43.2, 100.0, 80.0, 112.0)]   # pt (x0, y0, x1, y1): the heading text, left of the rule, rows 125-140 px
WHITE = [(0, 100)]                     # a tall white run above the heading (crop frame)


@pytest.mark.parametrize("rows", [{132: 24}, {132: 12, 133: 12}, {132: 15, 133: 9}, {132: 9, 133: 15}, {132: 40, 133: 40}])
def test_rule_at_any_subpixel_position_is_found(tmp_path: Path, rows: dict[int, int]) -> None:
    assert len(inline_rule_bands(page(tmp_path, rows), BOXES, ([], WHITE), 10.0)) == 1


def test_a_rule_too_faint_even_summed_is_not_found(tmp_path: Path) -> None:
    assert inline_rule_bands(page(tmp_path, {132: 6, 133: 6}), BOXES, ([], WHITE), 10.0) == []


def test_a_rule_without_a_heading_at_its_left_is_not_found(tmp_path: Path) -> None:
    assert inline_rule_bands(page(tmp_path, {132: 12, 133: 12}), [(500.0, 100.0, 520.0, 112.0)], ([], WHITE), 10.0) == []
