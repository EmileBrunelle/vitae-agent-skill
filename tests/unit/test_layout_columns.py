"""Two-column pages: a boundary device in ONE column is found by scanning each column alone, a page whose columns carry
none still FAILS, and a single-column page is read as before. PIL-built rasters, word boxes in PDF points, no typst."""

import pytest
from PIL import Image, ImageDraw
from vitae.core.base import Box
from vitae.verify.layout import _column_spans, check_whitespace
from vitae.verify.page import FURNITURE_SCALE

W, H = 1275, 1650
GAP = 45


def column(d: ImageDraw.ImageDraw, boxes: list[Box], x0: int, x1: int, y: int, rows: int, mark: bool) -> None:
    """4 sections of `rows` text rows from x0 to x1; a 4x8 solid bar left of each heading when `mark`."""
    for _ in range(4):
        y += GAP
        for i in range(rows):
            for x in range(x0, x1, 60):
                d.rectangle([x, y, x + 44, y + 8], fill=30)
                boxes.append((x / FURNITURE_SCALE, y / FURNITURE_SCALE, (x + 44) / FURNITURE_SCALE, (y + 8) / FURNITURE_SCALE))
            if mark and i == 0:
                d.rectangle([x0 - 18, y, x0 - 15, y + 8], fill=20)
            y += 22


def page(tmp_path, left: bool, right: bool, single: bool = False):
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes: list[Box] = []
    if single:
        column(d, boxes, 150, 1100, 200, 6, left)
    else:
        column(d, boxes, 150, 420, 200, 6, left)       # rows of the two columns do not line up: no full-width
        column(d, boxes, 600, 1100, 233, 5, right)     # white row at a boundary of either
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


@pytest.mark.parametrize(("left", "right"), [(True, False), (False, True), (True, True)])
def test_a_device_in_one_column_or_both_is_a_boundary_device(tmp_path, left, right):
    failed, msgs = verdict(tmp_path, left=left, right=right)
    assert not failed and any("boundary devices:" in m for m in msgs)


def test_two_columns_without_any_device_still_fail(tmp_path):
    failed, msgs = verdict(tmp_path, left=False, right=False)
    assert failed and any("boundaries carry no ink" in m for m in msgs)


def test_single_column_page_is_unchanged(tmp_path):
    failed, _ = verdict(tmp_path, left=False, right=False, single=True)
    assert failed
    failed, msgs = verdict(tmp_path, left=True, right=False, single=True)
    assert not failed and any("boundary devices:" in m for m in msgs)
