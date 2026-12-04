"""One column model per page, shared by every gate that needs to know where the columns are.

Two detectors used to disagree: the group-proximity gate read head-mark x positions (a sidebar without heads was
invisible to it), the boundary gate read word-box gutters of at least 2.5 % of the page width (a 10-12 pt date gutter or
title hang was invisible to it). The model is now the word boxes' gutters, computed once per page; the head marks
decide only where the words give no gutter (a page too sparse to show one).
"""
from __future__ import annotations

from collections.abc import Sequence

from vitae.core.base import Box

# A wide gutter (a sidebar's, at least WIDE_GUTTER_PT, about 2.5 % of a page) may be crossed by GUTTER_CROSS of the word
# boxes (a full-width header line). A narrow one (a 10 pt date gutter, a 12 pt title hang, down to GUTTER_MIN_PT) is
# told from the word spaces of long lines (which leave 2-3 % of the boxes across any strip that wide on a one-column
# page, measured) only by being almost empty: at most NARROW_CROSS_BOXES boxes (the name line, a title line).
GUTTER_MIN_PT = 8.0
WIDE_GUTTER_PT = 15.0
GUTTER_CROSS = 0.03
NARROW_CROSS_BOXES = 3
_EDGE = 2.0            # a head mark's x and its word's x differ by rounding
MIN_BOXES = 20          # fewer word boxes than this show no column
# head x's within this of each other are one column (the next-block search calls the same 60 pt a column)
HEAD_COLUMN_DX = 60.0


def _strips(delta: dict[float, int], limit: float, min_width: float) -> list[tuple[float, float]]:
    """The x-ranges at least `min_width` wide that at most `limit` boxes cover; `delta`: box count change at each edge."""
    out: list[tuple[float, float]] = []
    run = 0
    start: float | None = None
    for x in sorted(delta):
        run += delta[x]
        if run <= limit:
            start = x if start is None else start
        elif start is not None:
            if x - start >= min_width:
                out.append((start, x))
            start = None
    return out                  # a strip still open at the last edge is the right margin, never a gutter


def gutters(boxes: Sequence[Box]) -> list[tuple[float, float]]:
    """The (start, end) x of each gutter of a page, in points, from its word boxes alone; none for a sparse page."""
    if len(boxes) < MIN_BOXES:
        return []
    delta: dict[float, int] = {}
    for b in boxes:
        delta[b[0]] = delta.get(b[0], 0) + 1
        delta[b[2]] = delta.get(b[2], 0) - 1
    left = min(delta)
    found = sorted(_strips(delta, GUTTER_CROSS * len(boxes), WIDE_GUTTER_PT)
                   + _strips(delta, NARROW_CROSS_BOXES, GUTTER_MIN_PT))
    out: list[tuple[float, float]] = []
    for a, z in found:                  # a narrow strip inside (or touching) a wide one is that same gutter
        if out and a <= out[-1][1]:
            out[-1] = (min(out[-1][0], a), max(out[-1][1], z))
        else:
            out.append((a, z))
    return [g for g in out if g[0] > left]


def head_starts(xs: Sequence[float]) -> list[float]:
    """The left edges of the columns the head x's make: x's within HEAD_COLUMN_DX of each other are one column."""
    out: list[float] = []
    last: float | None = None
    for x in sorted(xs):
        if last is None or x - last > HEAD_COLUMN_DX:
            out.append(x)
        last = x
    return out


def column_gutters(boxes: Sequence[Box], head_xs: Sequence[float] | None) -> list[tuple[float, float]]:
    """The gutters that cut a page into columns. A WIDE gutter always cuts (a sidebar needs no head to be a column). A
    NARROW one (a date gutter, a title hang, a margin index) cuts only with head marks on both sides: an entry's date
    column is part of the entry, not a text flow of its own. `head_xs` None: the head marks are unknown (no `typst
    query`), so only the WIDE gutters cut, as before the head marks were read: never looser than that, or a one-column
    page with a date gutter would get a column's leniencies (an empty sequence: the page has no marks)."""
    found = gutters(boxes)
    return [g for g in found if g[1] - g[0] >= WIDE_GUTTER_PT
            or (head_xs is not None and any(x < g[0] for x in head_xs) and any(x >= g[1] - _EDGE for x in head_xs))]


def column_starts(boxes: Sequence[Box], head_xs: Sequence[float]) -> list[float]:
    """The left edge (pt) of each column of a page: from the gutters of its word boxes (`column_gutters`), else from its
    head marks' x. A box that starts inside a gutter or before it (the full-width name line) is no column's first word."""
    found = column_gutters(boxes, head_xs)
    if not found:
        return head_starts(head_xs)
    out: list[float] = []
    ends = [float("-inf"), *(g[1] for g in found)]
    cuts = [*((a + b) / 2 for a, b in found), float("inf")]
    for end, cut in zip(ends, cuts, strict=True):
        mine = [b[0] for b in boxes if b[0] >= end and (b[0] + b[2]) / 2 < cut]
        if mine:
            out.append(min(mine))
    return out
