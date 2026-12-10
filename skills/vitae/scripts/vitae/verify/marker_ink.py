"""vitae.verify.marker_ink: a list item whose marker zone carries no ink.

lib.typ's list marker is a drawn shape, not a character, so a marker that measured to zero size (a font without the
sample glyph, a fill equal to the page colour, a hand-drawn `bullet-marked` box with no shape) leaves the item with no
visible marker and no text to show for it either: the extraction cannot tell. Positions and pixels only, no wording:
each <vitae-bullet> mark gives the page and the x/y where the marker starts (the baseline of its line); the marker
zone is the few points right of x and just above y, which hold the drawn shape and none of the item's text (the
text starts a body-indent further right). The page is rasterised once; ink is a pixel that differs from the zone's
own border tone by more than INK_DELTA, so a marker on a filled band is judged against the band."""
from __future__ import annotations

import statistics
from collections.abc import Callable
from itertools import groupby

from PIL import Image

from vitae.core.base import HeadMark, Mark, is_placed
from vitae.core.level import Finding, Level
from vitae.verify.groups.ink import render_page
from vitae.verify.page import INK_DELTA, INK_DPI

_K = INK_DPI / 72.0
_X_BEFORE, _X_AFTER = 0.5, 4.0      # pt left / right of the mark's x
_Y_ABOVE, _Y_BELOW = 9.0, 1.5       # pt above / below the mark's y (its baseline)
_SHOW = 3                           # positions named in the message


def _has_ink(im: Image.Image, x: float, y: float) -> bool:
    box = (max(int((x - _X_BEFORE) * _K), 0), max(int((y - _Y_ABOVE) * _K), 0),
           min(int((x + _X_AFTER) * _K) + 1, im.width), min(int((y + _Y_BELOW) * _K) + 1, im.height))
    if box[2] <= box[0] or box[3] <= box[1]:
        return True   # off the raster: not this gate's finding
    zone = im.crop(box).convert("L")
    w, h = zone.size
    data = zone.tobytes()
    border = list(data[:w]) + list(data[(h - 1) * w:])
    bg = statistics.mode(border)
    return any(abs(v - bg) > INK_DELTA for v in data)


def check_marker_ink(marks: list[Mark] | None, pdf: str, *, fail: Callable[[str], Finding]) -> list[Finding]:
    """FAIL when a bullet's marker zone has no ink (one finding, the count and the first positions); nothing when
    there are no lib bullet marks (the runts gate already says so)."""
    if not marks:
        return []
    placed: list[HeadMark] = [m for m in marks if is_placed(m) and m.get("kind") == "bullet"]
    missing: list[tuple[int, float, float]] = []
    for page, group in groupby(sorted(placed, key=lambda m: m["page"]), key=lambda m: m["page"]):
        im = render_page(pdf, page)
        if im is None:
            return [(Level.WARN, "bullet marker ink not measured: the page could not be rendered")]
        missing += [(page, m["x"], m["y"]) for m in group if not _has_ink(im, m["x"], m["y"])]
    if not missing:
        return []
    where = ", ".join(f"page {p} ({x:.0f}, {y:.0f}) pt" for p, x, y in missing[:_SHOW])
    more = f" and {len(missing) - _SHOW} more" if len(missing) > _SHOW else ""
    return [fail(f"{len(missing)} of {len(placed)} list item(s) have no marker ink: {where}{more} — the item reads as "
                 "plain text. Cause: the marker measured to zero size (the body font lacks the glyph the marker was "
                 "sized from, or a hand-made marker draws nothing) or its fill is the page colour. Fix: draw the list "
                 "through lib `list-marker` (sized from the font's x-height when the font is not calibrated) and give "
                 "it a fill that contrasts with the page")]
