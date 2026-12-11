"""Layout gates: whitespace (section boundaries, canyons), clipped text, and the silent font fallback.

No `import verify`.
"""
from __future__ import annotations

import importlib
import itertools
import math
import os
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from PIL import Image

import vitae.fill as measure_fill
from vitae.core.base import Band, Box, WordBox
from vitae.core.env import importable
from vitae.core.level import Finding, Level
from vitae.core.pixels import colour_counts, far_in_any_channel, gray_pixels
from vitae.verify.columns import column_gutters
from vitae.verify.fonts import classify_font_fallback, font_sources, requested_families
from vitae.verify.page import (
    BOUNDARY_RATIO,
    FURNITURE_SCALE,
    ColumnScan,
    boundary_ink,
    furniture_ink,
    hang_rule_bands,
    heading_marker_bands,
    inline_rule_bands,
    near_boundary,
)
from vitae.verify.pdf import pdfium_doc

# ---------- whitespace structure: section boundaries + canyons ----------

# BOUNDARY_RATIO, the boundary locator, lives in verify_page.py with its calibration. SEPARATION_CEILING is the
# other end of the same measurement, and it is a SMOKE ALARM, not a grade. Whitespace is
# the WEAK separator: piling it on is what an agent does when the boundary does
# not read and it has no device to reach for, and the page that carries no
# device at all AND a gap unlike anything the roster produces is the
# « séparateurs, pas des espaces vides » defect this catches.
# It cannot be calibrated between populations, because there is only one: the
# device-less pages run 2.38 2.56 2.86 2.86 3.29 3.57 3.86 4.00 4.17 5.00,
# continuously, and the roster's highest page of any kind is margin-index at
# 5.14 (a deliberately device-less family, which core.md says legitimately
# owes a HIGH ratio — failing it for that would contradict the rule it serves).
# So the ceiling is placed ABOVE the entire roster and BELOW the no-boundary-
# system pages the test suite draws (6.77 for one lone flourish, 7.92 for none at
# all). 5.0 kept the corpus green only by an exact tie (humanist-quiet/resume
# measures 5.00), which is not a calibration.
SEPARATION_CEILING = 6.0
# DEVICE_QUORUM: a device is a REPEATED element, and one mark on the page is an ornament,
# typically the flourish under the name. Two families passed the ink check on
# exactly that — `gutter-rail` on its header bar, `engraved-card` on the 56pt
# rule under the name — with nothing at any section boundary below.
# Known limit: a flat count, not a per-boundary tally; a page carrying a single
# section boundary (the tail of a 2-pager) would read as ornament-only. No such
# page exists in the corpus — the thinnest is page 2 of swiss-grid's 2-pager
# with 5 — so a per-boundary pairing is not worth its code yet.
DEVICE_QUORUM = 2
# The message start of a declared whitespace-only boundary (cv.py prints it as INFO).
WHITESPACE_ONLY_NOTE = "boundary declared whitespace-only"
# Internal white runs are judged as fractions of page height, never pixels (references/design/core.md § Invariants &
# Page-fill tuning loop): >5% of page height (~1.4 cm on US Letter) is a canyon anywhere; >3.5% (~1.0 cm) inside
# a section is a hole unless it is a section boundary (a run >= BOUNDARY_RATIO x the median run).
CANYON = 0.035          # a hole this tall (fraction of page height) is a defect
BOUNDARY_CEILING = 0.05  # …unless it is a section boundary, which may run this tall

# Families whose boundary device is real but of a KIND neither the row scans nor the heading-marker finder see
# (page.heading_marker_bands finds a mark LEFT of each heading, so mono-technical's squares are measured and no longer
# listed): they are exempt from the DEVICE_QUORUM
# FAIL only, for the gallery's own pages AND for a CV whose FAMILY line names one (a declared whitespace-only look; an
# undeclared CV on another base still needs the device). Measured 2026-09-13; each is a device
# nature, not a tuning miss:
DEVICELESS = {
    "humanist-quiet",   # no ink at all, by doctrine (core.md: pure gap)
    "clause-index",     # the device is a numeral — text, not furniture; stays exempt although the default
                        # section-rule="inline" now draws a hairline, because section-rule="none" is still valid
    "gutter-rail",      # the bar is VERTICAL and runs beside every line, not at the headings: never a row band, and
                        # the marker finder rejects a mark that repeats at entry level (measured 2026-12-03)
    # Same instrument limit, NOT a missing device. Its
    # `section()` emits a 4.4pt accent lozenge above every title, so every
    # boundary carries one. Measured 2026-09-13 on the render: six marks of
    # 13x13px, 1.0% of a 1275px page, dead centre, at y=263 466 617 976 1148
    # 1446 — one per section, each directly above its centred title. The only
    # WIDE run on the page (9%, y=164) is the 56pt letterhead rule under the
    # name, which is not the section device at all. The floor cannot come down
    # to meet a 1% mark: the same scan reports dozens of 0.1-0.5% specks from
    # glyph fragments and punctuation, so 1% sits inside the noise.
    "engraved-card",
}


_FLAT_DELTA = 40   # RGB delta under which a glyph does not show against the box's modal colour


def _flat_box(box: Image.Image) -> bool:
    """True when no pixel of the RGB `box` differs from its modal colour by `_FLAT_DELTA` or more on any channel.
    Pillow does the counting, the difference and the threshold in C: the same test as scanning every pixel in Python."""
    base = max(colour_counts(box, box.width * box.height))[1]
    return far_in_any_channel(box, base, _FLAT_DELTA).getbbox() is None


def check_text_clip(png: str, boxes: Sequence[WordBox] | None) -> list[str]:
    """List of FAIL messages for text a filled region hides or cuts (a header
    band shorter than its own text; white-on-colour text that runs past the
    band onto white paper). Text parsers still read such a line, so no other
    gate sees it. `boxes` is this page's [((x0,y0,x1,y1), word)] list
    (`word_boxes(pdf, with_text=True)`). Two signals:

    1. CUT: a word whose box straddles a fill edge. The background just left AND
       just right of the box must both step by a large luminance jump at the same
       row, strictly inside the middle half of the box. A step counts only if it
       PERSISTS (flat for 3px on each side): a hairline rule flanking the word
       (grid(1fr, auto, 1fr) with `line`) is a stroke, not a fill, and is not flat.
    2. HIDDEN: a word whose box holds a single flat colour — text colour ~ the
       background under it (white text left on white paper past a short band).
    """
    if not boxes:
        return []
    im = Image.open(png).convert("RGB")
    lum = im.convert("L")
    w, h = im.size
    px = gray_pixels(lum)
    s = FURNITURE_SCALE
    found: list[tuple[str, int, str]] = []   # (kind, line-row, word) — folded into one FAIL per line below

    def column_edges(x: float, ya: int, yb: int) -> list[int]:
        x = min(max(int(x), 0), w - 1)
        edges: list[int] = []
        # 3px above and 3px below at 90 ppi (~2.4pt each): a filled band is flat (spread <=30 luma) on both
        # sides and steps by >60 luma across its edge; a 1-2px hairline rule is not flat over 3px.
        for y in range(max(ya, 3), min(yb, h - 3) + 1):
            above = [px[x, y - k] for k in (3, 2, 1)]
            below = [px[x, y + k] for k in (0, 1, 2)]
            if max(above) - min(above) > 30 or max(below) - min(below) > 30:
                continue   # not flat on both sides: a stroke / glyph edge, not a fill
            if abs(sum(above) / 3 - sum(below) / 3) > 60:
                edges.append(y)
        return edges

    for (x0, y0, x1, y1), word in boxes:
        ya, yb = max(int(y0 * s), 0), min(int(y1 * s), h - 1)
        xa, xb = max(int(x0 * s), 0), min(int(x1 * s), w - 1)
        if yb - ya < 6 or xb - xa < 3 or len(word) < 2:
            continue   # lone punctuation sits between neighbours' glyph edges: noise
        # <40 RGB delta across the whole word box: no visible glyph contrast against the box modal colour
        if _flat_box(im.crop((xa, ya, xb + 1, yb + 1))):
            found.append(("hidden", ya, word))
            continue
        lo, hi = ya + (yb - ya) * 0.25, yb - (yb - ya) * 0.25
        left = [y for y in column_edges(x0 * s - 2, ya, yb) if lo <= y <= hi]
        right = [y for y in column_edges(x1 * s + 2, ya, yb) if lo <= y <= hi]
        if any(abs(a - b) <= 2 for a in left for b in right):
            found.append(("cut", ya, word))
    out: list[str] = []
    for kind in ("cut", "hidden"):
        lines: list[tuple[int, list[str]]] = []   # words of one kind, grouped by text line (rows within 4px)
        for _, row, word in sorted(f for f in found if f[0] == kind):
            if lines and row - lines[-1][0] <= 4:
                lines[-1][1].append(word)
            else:
                lines.append((row, [word]))
        for row, words in lines:
            first = " ".join(words[:4]) + (" …" if len(words) > 4 else "")
            if kind == "cut":
                out.append(f'text line at y~{row / s:.0f}pt ({len(words)} word(s): "{first}") is cut by '
                           "the edge of a filled region (header band / bar shorter than its "
                           "content?) — grow the container with its text (lib.typ masthead), "
                           "never a fixed height")
            else:
                out.append(f'text line at y~{row / s:.0f}pt ({len(words)} word(s): "{first}") is '
                           "indistinguishable from its background (clipped band, white-on-white "
                           "or too pale) — it extracts fine but a reader cannot see it")
    return out


# Columns of a multi-column page. A boundary row is white only where ALL columns are blank, so the full-page row scan
# misses a rule, bar or marker of one column. The columns come from the shared model (verify/columns.py: the gutters of
# the word boxes, computed once per page, the same one the proximity gate reads). The BODY column (the WIDEST one, by its
# words' extent: a dense sidebar has the most words but is no body) is then scanned alone, on a copy of the raster with
# everything outside it painted as paper (same size, so every threshold keeps its absolute meaning). Only the body's own
# devices count: two devices in a sidebar are no boundary system when every body boundary is bare, and a band that runs
# across a gutter (a full-width header rule, `_crosses_gutter`) belongs to no column, so it is no device of the body.
COLUMN_MIN_ROWS = 6       # a column needs this many white runs to be judged, as a whole page does


def _column_spans(boxes: Sequence[Box], w: int, head_xs: Sequence[float] | None = None) -> list[tuple[int, int]]:
    """Pixel x-ranges of the page's text columns (one range for a single-column page), cut in the middle of each gutter
    of the shared model: a narrow gutter (a date column) cuts only with head marks on both sides (`head_xs`; None:
    unknown, only the wide gutters cut)."""
    sc = FURNITURE_SCALE
    edges = [0, *(int((a + b) / 2 * sc) for a, b in column_gutters(boxes, head_xs)), w]
    return list(itertools.pairwise(edges))


# CROSSING. A band runs across a gutter (a rule or slab over the columns) when ONE pixel row of it is ink, all but
# CROSS_INK_SHARE's gap (a dashed or ornamented rule has a few paper pixels), from inside the left neighbour's words, through the whole gutter, into the right neighbour's words: CROSS_REACH_PT into
# each, or that neighbour's whole word extent when it is narrower (less CROSS_EDGE_PT: a rule drawn to the text edge stops
# a hair inside the word boxes), never past the raster. One row, because a rule is a few rows tall and every row of it is
# (nearly) solid, while the rows of a text line each have letter and word spaces well past that share (the union of a
# line's rows has none). Into
# both neighbours' words, because a mark sitting in the gutter (a numbered pastille, a margin-index bar) or a sidebar's
# tinted slab that stops at the gutter's edge reaches at most one of them. Ink is further than RULE_CONTRAST from the
# paper, either way (the test that found the band). Rows through word boxes are NOT skipped: a thin rule tucked under a
# header line is a rule whatever the word boxes say, and a text row never reaches the share. Wide and narrow gutters alike.
CROSS_REACH_PT = 30.0
CROSS_INK_SHARE = 0.98          # the share of a row's pixels over the range that must be ink
CROSS_EDGE_PT = 2.0
Crossing = tuple[int, int]      # the pixel x-range a crossing row is ink over, end to end (both ends included)


def _crossings(cols: Sequence[tuple[int, int, Sequence[Box]]], cuts: Sequence[tuple[float, float]], w: int) -> list[Crossing]:
    """The pixel x-range each gutter's crossing row must be ink over: gutter `cuts[i]` lies between `cols[i]` and
    `cols[i + 1]` ((x0 px, x1 px, the words)); the range is clamped to those words and to the raster's `w`."""
    sc = FURNITURE_SCALE
    reach, edge = CROSS_REACH_PT * sc, CROSS_EDGE_PT * sc
    out: list[Crossing] = []
    for (_, _, left), (_, _, right), (a, z) in zip(cols[:-1], cols[1:], cuts, strict=True):
        ga, gz = a * sc, z * sc
        xl = max(ga - reach, min(b[0] for b in left) * sc + edge) if left else ga - reach
        xr = min(gz + reach, max(b[2] for b in right) * sc - edge) if right else gz + reach
        out.append((max(0, int(min(ga, xl))), min(w - 1, int(max(gz, xr)))))
    return out


def _crosses_gutter(im: Image.Image, band: Band, crossings: Sequence[Crossing], paper: int) -> bool:
    """True when one row of `band` (image rows, both ends included) is at least CROSS_INK_SHARE ink over a crossing
    range: a rule or slab running across the columns (see CROSSING). Only the raster is read: a range past its edge is
    cut to it."""
    w, h = im.size
    for start, end in crossings:
        x0, x1 = max(0, start), min(w - 1, end)
        if x1 < x0:
            continue
        width = x1 - x0 + 1
        room = width - math.ceil(CROSS_INK_SHARE * width)    # paper pixels a crossing row may hold (ink >= share * width)
        for y in range(max(0, band[0]), min(h - 1, band[1]) + 1):
            row = im.crop((x0, y, x1 + 1, y + 1)).tobytes()
            gaps = 0
            for p in row:
                if abs(p - paper) <= measure_fill.RULE_CONTRAST:
                    gaps += 1
                    if gaps > room:
                        break
            else:
                return True
    return False


def _words_extent(col: tuple[float, float, list[Box]]) -> float:
    """The horizontal extent of a column's words (the widest column is the body)."""
    words = col[2]
    return max(b[2] for b in words) - min(b[0] for b in words)


def _column_union(path: str, boxes: Sequence[Box] | None, page_union: list[Band],
                  facts: PageFacts) -> list[Band]:
    """The devices of the body column when the page has several, else `page_union`. The body is the WIDEST column (its
    words' extent): a dense sidebar has the most boxes but is no body."""
    if not boxes:
        return page_union
    im = Image.open(path).convert("L")
    cuts = column_gutters(boxes, facts.head_xs)
    spans = _column_spans(boxes, im.size[0], facts.head_xs)
    if len(spans) < 2:
        return page_union
    import statistics
    paper = max(range(256), key=im.histogram().__getitem__)
    sc = FURNITURE_SCALE
    cols = [(x0, x1, [bx for bx in boxes if x0 <= (bx[0] + bx[2]) / 2 * sc < x1]) for x0, x1 in spans]
    bodies = [c for c in cols if c[2]]
    if not bodies:                      # no word falls in any column (boxes off the raster): nothing to scan
        return page_union
    x0, x1, mine = max(bodies, key=_words_extent)
    crossings = _crossings(cols, cuts, im.size[0])
    # A narrow gutter inside the body (a label column) cuts the body's span, but a section title at the body's own left edge is
    # no title of another column: only a WIDE gutter (a sidebar) keeps a title out, so a title may lie back to the previous one.
    wide = [int((a + b) / 2 * sc) for a, b in column_gutters(boxes, None)]
    reach = max((m for m in wide if m <= x0), default=0)
    col = Image.new("L", im.size, paper)
    col.paste(im.crop((x0, 0, x1, im.size[1])), (x0, 0))
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "col.png")
        col.save(png)
        scan = measure_fill.bands(png)
        runs = [b - a for a, b in scan[1]]
        if len(runs) < COLUMN_MIN_ROWS:
            return page_union
        med = statistics.median(runs)
        if med <= 0:
            return page_union
        off = int(scan[0] * 0.02)       # the bands are in the crop's frame (see _boundary_union)
        out = [b for b in _boundary_union(png, mine, scan, med,
                                          BoundaryScan(column=True, first_page=facts.first_page, titles=facts.title_ys,
                                                       title_xs=facts.title_xs, x_span=(reach / sc, x1 / sc)))
               if not _crosses_gutter(im, (b[0] + off, b[1] + off), crossings, paper)]
    return out if len(out) > len(page_union) else page_union


@dataclass(frozen=True)
class BoundaryScan:
    """What a boundary scan knows about the raster besides its pixels: `column` (it is one column of a multi-column page)
    and `first_page` (the page carries the name, so a band at its top is no section credit)."""
    column: bool = False
    first_page: bool = False
    titles: tuple[float, ...] | None = None  # y (pt) of the page's <vitae-sec> titles; None: the CV has no such marks
    title_xs: tuple[float, ...] | None = None   # x (pt) of each title, parallel to `titles`; None: the marks carry none
    x_span: tuple[float, float] | None = None   # x extent (pt) of the scanned column


@dataclass(frozen=True)
class PageFacts:
    """What the CV says about one page, besides its raster and words: its place in the document, and a declared
    `boundary: none` (whitespace is the separator on purpose)."""
    first_page: bool = False
    declared_none: bool = False
    head_xs: tuple[float, ...] | None = None   # x (pt) of the page's head marks (a date gutter is no column); None: unknown
    title_ys: tuple[float, ...] | None = None   # y (pt) of the page's section titles; None: the CV carries no <vitae-sec> marks
    title_xs: tuple[float, ...] | None = None   # ... and their x, parallel; None when a mark carries none


def _boundary_union(path: str, boxes: Sequence[Box] | None, scan: tuple[int, list[Band], list[Band]], med: float,
                    mode: BoundaryScan = BoundaryScan()) -> list[Band]:
    """The ink bands at a section boundary of one raster (`mode.column`: it is one column of a multi-column page): the row scan plus every device found from word boxes.
    `scan` is what `measure_fill.bands` reports for it: (page height, white runs, ink bands)."""
    h, white, all_ink = scan
    ink = boundary_ink(white, all_ink, med, credit_top=not mode.first_page)
    furniture = furniture_ink(path, boxes)
    # furniture_ink scans the whole PNG; measure_fill.bands reports rows of
    # its CROP, which cuts 2% off the top. EVERY use of a furniture band has
    # to be in the crop's frame — the position test, the dedupe against
    # `ink`, and what lands in `union` — or the two halves of the union are
    # counted in different coordinate systems and the dedupe never fires.
    # Until 2026-09-13 it did not fire: `ink` and `furniture` counted the
    # same band twice on color-band, swiss-grid, margin-index, editorial-serif
    # and engraved-card, inflating every union those families reported.
    off = int(h * 0.02)

    def _overlap(a: Band, b: Band) -> bool:
        # bands are (top, bottom) pixel rows; touching counts as overlapping
        return not (a[1] < b[0] or b[1] < a[0])

    union = list(ink)
    for raw in furniture:
        band = (raw[0] - off, raw[1] - off)
        if near_boundary(band, white, med) and \
                not any(_overlap(band, u) for u in union):
            union.append(band)
    # An inline heading rule (heading text, then a rule to the right margin on the same line) is a boundary device
    # no white-run or proximity test can place: found from the heading line (page.inline_rule_bands).
    # (a rule at a sub-pixel position is one row in the plain scan: the band found from the heading replaces the thinner
    # one it overlaps, so the rule reads as the pixels it really spans)
    for band in inline_rule_bands(path, boxes, (all_ink, white), med, mode.column):
        hit = [i for i, u in enumerate(union) if _overlap(band, u)]
        if not hit:
            union.append(band)
        else:
            u = union[hit[0]]
            union[hit[0]] = (min(u[0], band[0]), max(u[1], band[1]))
    # A short rule under a hanging title shares its rows with the body beside it: found from the title (page.hang_rule_bands).
    for band in hang_rule_bands(path, boxes, all_ink, white, med):
        if not any(_overlap(band, u) for u in union):
            union.append(band)
    # A compact mark left of each heading (a gutter bar, a numbered pastille) is under every row floor and is ink at
    # every boundary all the same: found from the heading line, counted once per heading, repeated or not at all.
    for band in heading_marker_bands(path, boxes, white, med, ColumnScan(mode.titles, mode.x_span, mode.title_xs) if mode.column else None):
        if not any(_overlap(band, u) for u in union):
            union.append(band)
    return union


def check_whitespace(path: str, boxes: Sequence[Box] | None = None, family: str | None = None,
                     degraded: bool = False, facts: PageFacts = PageFacts()) -> Iterator[tuple[bool, str]]:
    """Yield (is_fail, message) for one rendered page: the whitespace structure between sections.

    Catches a page whose section boundaries carry no ink (whitespace alone is the separator), a
    boundary gap wildly out of proportion to the rest, and white runs tall enough to read as a
    hole. Ratios and devices are WARN/OK text or FAIL as the individual yields below say.

    `boxes` is this page's pdftotext word-box list (from `word_boxes`), used
    to see furniture the old rule/bar scan is blind to (a tick or side bar
    typeset ON a heading's own line — no white row above it). `family` is
    the family named by the CV's FAMILY line; a DEVICELESS one needs no device quorum, and neither does a
    document whose `facts.declared_none` (boundary "none" in its <vitae-axis> metadata): both say
    that whitespace is the separator on purpose, reported as INFO, never FAIL.
    """
    import statistics
    h, white, all_ink = measure_fill.bands(path)
    runs = [b - a for a, b in white]
    if len(runs) < 6:
        return                              # not a text page: nothing to judge
    med = statistics.median(runs)
    top = max(runs)
    if med <= 0:
        return
    ratio = top / med
    union = _boundary_union(path, boxes, (h, white, all_ink), med, BoundaryScan(first_page=facts.first_page))
    if len(union) < DEVICE_QUORUM:
        union = _column_union(path, boxes, union, facts)

    if ratio < BOUNDARY_RATIO:
        yield False, (f"section separation: biggest internal gap {top}px is "
                      f"{ratio:.2f}x the median {med}px — under the "
                      f"{BOUNDARY_RATIO}x a boundary is located by, so the ink "
                      f"check below may see fewer devices than the page "
                      f"carries. REPORTED, NOT FAILED: the ratio does not rank "
                      f"separation (see BOUNDARY_RATIO). Look at the page")
    # The half of the invariant the white scan alone could never check: a boundary carries
    # INK by default (core.md, "Boundaries carry ink by default"). With no device AT A
    # BOUNDARY, whitespace is the whole separator, and a wide boundary on top of that is
    # the failure this gate exists to catch: separators are wanted, not empty space.
    why = ("the document declares boundary \"none\"" if facts.declared_none
           else f"{family} is a device-less family" if family in DEVICELESS else None)
    if len(union) < DEVICE_QUORUM and why is not None:
        # whitespace-only separation, declared: not a defect. Spacing must carry it, and the proximity gates
        # (section title nearer its own text than the block above) keep running on that spacing.
        yield False, (f"{WHITESPACE_ONLY_NOTE} ({why}): {len(union)} ink band(s) at a section boundary, "
                      f"none required; the section-separation proximity checks still apply")
    elif len(union) < DEVICE_QUORUM:
        # A MISSING TOOL IS NOT A DESIGN DEFECT (the design principle: never a FAIL for what
        # Python cannot judge). Without pdftotext the union is the old row scan alone, which
        # is the detector this gate was rewritten to stop trusting: it scores 0 on
        # quiet-luxury and avant-poster, whose devices are real but sit on the heading's own
        # line. So when the boxes are unavailable the quorum is REPORTED, never failed.
        yield (not degraded), (
            f"boundaries carry no ink: {len(union)} rule/bar/slab AT a section "
            f"boundary, need {DEVICE_QUORUM} ({len(all_ink)} wide dark run(s) "
            f"on the page — an underline, a table rule or a single flourish "
            f"under the name is not a boundary system)"
            + (" — NOT MEASURED: pdftotext is unavailable, so devices beside "
               "the heading (ticks, side bars) are invisible to this run. "
               "Install poppler-utils to restore the check"
               if degraded else
               " — add the family's device at each boundary, or a thin `soft` "
               "hairline above each section (core.md § Boundaries carry ink "
               "by default); if the gap is doing the work instead, give it "
               "back to body leading. If the design is whitespace-only by "
               "intent, every section says so with `boundary: \"none\"`"))
    else:
        yield False, (f"boundary devices: {len(union)} ink band(s) at a section "
                      f"boundary, of {len(all_ink)} on the page "
                      f"({', '.join(str(b - a) + 'px' for a, b in union[:6])})")
    if ratio > SEPARATION_CEILING:
        yield False, (f"section separation: biggest gap {top}px = {ratio:.2f}x "
                      f"median {med}px — OVER {SEPARATION_CEILING}x. Legitimate "
                      f"only for a device-less family (whitespace is then the "
                      f"whole boundary). If the boundary carries ink, the gap is "
                      f"compensating for nothing: cut it and give the space back "
                      f"to body leading")
    else:
        yield False, (f"section separation: biggest gap {top}px = {ratio:.2f}x "
                      f"median {med}px")
    for g in sorted(set(runs), reverse=True):
        if g > BOUNDARY_CEILING * h:
            yield True, (f"canyon: {g}px white run = {g / h * 100:.1f}% of page "
                         f"height (max {BOUNDARY_CEILING * 100:.0f}% even at a "
                         f"section boundary) — take the space out of the "
                         f"intra-section rhythm instead")
        elif g > CANYON * h and g < BOUNDARY_RATIO * med:
            yield True, (f"hole: {g}px white run = {g / h * 100:.1f}% of page "
                         f"height inside a section (max {CANYON * 100:.1f}%; only "
                         f"a section boundary may exceed it)")


# ---------- font actually rendered vs font asked for (the silent Typst fallback) ----------

def pdf_char_fonts(pdf: str) -> list[tuple[str, str]] | None:
    """[(character, PDF font name)] of every non-space character, or None without pypdfium2.

    Only pdfium exposes the font of each character; poppler's pdffonts lists fonts per file,
    which cannot say which characters fell back."""
    if not importable("pypdfium2"):
        return None
    try:
        import ctypes
        raw = importlib.import_module("pypdfium2.raw")
        out: list[tuple[str, str]] = []
        for pg in pdfium_doc(pdf):
            tp = pg.get_textpage()
            if not tp.count_chars():
                continue
            buf = ctypes.create_string_buffer(256)
            flags = ctypes.c_int()
            idx = 0
            for ch in tp.get_text_range():
                # pdfium indexes UTF-16 code units: a character past the BMP takes two
                i, idx = idx, idx + (2 if ord(ch) > 0xFFFF else 1)
                if ch.isspace() or ord(ch) < 0x20:
                    continue
                n = raw.FPDFText_GetFontInfo(tp, i, buf, 256, ctypes.byref(flags))
                out.append((ch, buf.value.decode("latin-1") if n else ""))
        return out
    except (OSError, RuntimeError, ImportError):
        # what pypdfium2 raises for a file it cannot read (PdfiumError is a RuntimeError), or a missing shared
        # library; anything else is a bug in this scan and propagates, never a silent "cannot check"
        return None


def check_font_fallback(typ: str, pdf: str, root: str | None = None) -> list[Finding]:
    """The characters the PDF drew in a family the sources never asked for (Typst's silent font
    fallback). Without pypdfium2 it WARNs and names the manual check; it cannot FAIL blind."""
    chars = pdf_char_fonts(pdf)
    if chars is None:
        return [(Level.WARN, "font fallback NOT checked (needs pypdfium2: pip install pypdfium2); "
                         "by hand: pdffonts cv.pdf, every family listed must be one cv.typ asks for")]
    firsts: set[str] = set()
    req = requested_families(font_sources(typ, root), firsts)
    return classify_font_fallback(chars, req, firsts)
