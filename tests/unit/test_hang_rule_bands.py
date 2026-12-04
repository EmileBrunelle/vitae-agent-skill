"""vitae.verify.page.hang_rule_bands: a short rule under a hanging section title is a boundary device.

The page is synthetic (90 ppi raster, word boxes in points as pdftotext gives them): a hanging title at left whose
rule sits under it in the title column, the body text beside it filling the same rows, so no white run touches the rule.
"""
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from vitae.core.base import Box
from vitae.verify import page

W, H, OFF = 900, 1200, 24           # px; OFF = the 2% crop offset bands() reports in
SC = page.FURNITURE_SCALE
RULE_Y, RULE_X = 300, (100, 250)    # a 150 px (16.7% of the page) rule under the title
TITLE: Box = (80.0, 228.0, 140.0, 238.0)      # pt: left edge on the rule's, ends well before it
BAND = (RULE_Y - OFF, RULE_Y - OFF)
WHITE = [(200, 260)]                # a tall white run just above the title's top (285 px - OFF = 261)


@pytest.fixture
def png(tmp_path: Path) -> str:
    im = Image.new("L", (W, H), 255)
    ImageDraw.Draw(im).line((RULE_X[0], RULE_Y, RULE_X[1], RULE_Y), fill=100, width=1)
    p = tmp_path / "p.png"
    im.save(p)
    return str(p)


def bands(png: str, boxes: list[Box], white: list[tuple[int, int]] = WHITE) -> list[tuple[int, int]]:
    return page.hang_rule_bands(png, boxes, [BAND], white, med=10.0)


def test_rule_under_a_title_at_a_boundary_counts(png: str) -> None:
    assert bands(png, [TITLE]) == [BAND]


def test_underline_ending_with_its_words_is_not_a_device(png: str) -> None:
    wide: Box = (80.0, 228.0, RULE_X[1] / SC, 238.0)         # the text runs as far as the rule: an underline
    assert bands(png, [wide]) == []


def test_title_inside_a_section_is_not_at_a_boundary(png: str) -> None:
    assert bands(png, [TITLE], white=[(0, 5)]) == []


def test_rule_through_text_is_not_a_device(png: str) -> None:
    through: Box = (80.0, 236.0, 140.0, RULE_Y / SC + 3)      # a word box on the rule's own row
    assert bands(png, [through]) == []


def test_no_title_above_is_not_a_device(png: str) -> None:
    assert bands(png, [(80.0, 100.0, 140.0, 110.0)]) == []


def test_without_boxes_nothing_is_found(png: str) -> None:
    assert page.hang_rule_bands(png, None, [BAND], WHITE, med=10.0) == []
