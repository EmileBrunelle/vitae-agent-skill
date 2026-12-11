"""Page measurement helpers, separated from the gates that use them.

Pixels and boxes in, numbers and bands out: ink bands outside the word boxes, which of them
sit at a section boundary, the colour-fill and icon candidates cut from a page raster, the
x-height band of a text line, relative luminance. Nothing here prints a finding, renders a PDF
or reads module state; verify.py owns the gates and the rendering, and imports these names
explicitly. The thresholds that locate a boundary live here with their calibration, for the
same reason: a value moved without its measurements would be tuned blind. This module never imports verify, and
holds no module state beyond constants and the sRGB lookup table.
"""
from __future__ import annotations

import bisect
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from vitae.core.base import Band, Box
from vitae.core.pixels import colour_counts, far_in_luma, threshold_lut

# BOUNDARY_RATIO is a LOCATOR, not a grade. It answers "is this white run tall
# enough to be a section boundary rather than a line gap", which is all that
# `boundary_ink` and the hole check need from it, and it is the only job the
# number survives.
#
# It used to also FAIL a page whose tallest run fell under it. That is gone,
# measured out on 2026-09-13 over the 30 rendered pages of the 29-deliverable
# corpus, with the current instrument (scripts/measure_fill.py, `gaps`):
#
#   max-gap / median-gap, all 30 pages, sorted:
#     1.89 2.00 2.00 2.12 2.15 2.21 2.27 2.31 2.38 2.40 2.56 2.62 2.73 2.78
#     2.86 2.86 2.90 3.00 3.25 3.29 3.50 3.57 3.60 3.60 3.86 4.00 4.17 5.00
#     5.14 5.14
#
# One continuum, no void anywhere: the widest step in the whole range is 0.83
# (4.17 → 5.00) and the rest are 0.01-0.4. A floor placed in it is a curve
# fitted to the corpus, which is exactly what 2.0 was — it sat one hundredth
# under two deliverables and failed a third at 1.89.
#
# Two further measurements say the statistic is not measuring separation at
# all, so no value would have worked:
#   * A synthetic page whose section gap EQUALS its line gap — no section
#     separation whatsoever — scores 2.69, above 10 of the 30 real pages,
#     which do separate. The ranking is inverted, not merely noisy.
#   * `max` is one run and `median` is a small set of quantized small
#     integers, so the ratio is noise at ±0.3: excluding the header block at
#     8 / 10 / 12 / 15% of the text span moves swiss-grid/resume through
#     1.70, 1.89, 2.00, 1.78 non-monotonically, and the 12% cut stacks five
#     deliverables on exactly 2.00. Taking the mean of the top 5 runs instead
#     of the max smooths it and still yields a continuum (1.64 … 4.91).
# Same conclusion as d7f67da reached for page-wide ink: the number is a
# prefilter, the verdict comes from LOCATION (boundary_ink), and the white
# ratio is reported, never failed.
BOUNDARY_RATIO = 2.0


# Rows whose longest dark run OUTSIDE every word box reaches this share of
# page width are furniture (a tick, a side bar) rather than a word's own
# ink. Measured plateau, not a fitted curve: the signal is identical from
# 0.01 to 0.03; below 0.005 contact icons and list bullets start appearing as
# "devices". The old detector's RULE_FLOOR needed to be 0.04 to separate a
# device from RAW TEXT on the same scan; this floor only has to separate a
# device from the residue text leaves after its own word boxes are
# subtracted, which is a much smaller gap to clear.
FURNITURE_FLOOR = 0.02
FURNITURE_PPI = 90                       # raster resolution of the furniture scan (matches render_pngs' 90 ppi fill scan)
FURNITURE_SCALE = FURNITURE_PPI / 72.0   # pdftotext boxes are in PDF points
FURNITURE_PAD = 1.0                      # pt padding so antialiasing at a
                                         # glyph's edge doesn't read as ink


def furniture_ink(png: str, boxes: Sequence[Box] | None) -> list[Band]:
    """Ink bands (start, end) that fall OUTSIDE every word box on the page.

    The word boxes are blanked out of a dark-pixel mask, so a dark run can never cross or
    start inside one; each row's longest uncovered dark run is then its longest non-zero stretch.
    """
    if not boxes:
        return []
    im = Image.open(png).convert("L")
    w, h = im.size
    # <200 luma on 0..255: catches pale `soft` hairlines (luma ~180) while ignoring paper (255)
    mask = im.point(threshold_lut(200))
    draw = ImageDraw.Draw(mask)
    sc = FURNITURE_SCALE
    for x0, y0, x1, y1 in boxes:
        ya = max(0, int((y0 - FURNITURE_PAD) * sc))
        yb = min(h - 1, int((y1 + FURNITURE_PAD) * sc))
        xa = max(0, int((x0 - FURNITURE_PAD) * sc))
        xb = min(w, int((x1 + FURNITURE_PAD) * sc) + 1)
        if ya <= yb and xa < xb:
            draw.rectangle((xa, ya, xb - 1, yb), fill=0)
    data = mask.tobytes()
    rows = [max(map(len, data[y * w:(y + 1) * w].split(b"\x00"))) / w for y in range(h)]
    bands: list[tuple[int, int]] = []
    cur: list[int] | None = None
    for y, r in enumerate(rows):
        if r >= FURNITURE_FLOOR:
            cur = [y, y] if cur is None else [cur[0], y]
        elif cur:
            bands.append((cur[0], cur[1]))
            cur = None
    if cur:
        bands.append((cur[0], cur[1]))
    return bands


def boundary_ink(white: list[Band], ink: list[Band], med: float, credit_top: bool = True) -> list[Band]:
    """The ink bands that sit AT a section boundary, not just anywhere.

    "Longest dark run on the page" cannot tell a rule from an underline: a
    `#show link: underline` on the contact line scores 21.8% of page width and
    a two-column table rule 86.4%, both wider than three of the corpus's real
    devices, while those devices sit at 5.65-7.61%. The clusters overlap
    INVERTED, so no threshold can separate them. Location can: there is no text
    inside a boundary, so ink found there is furniture by construction.

    A device at a boundary shows up four ways, all covered by the same sum:
    it caps the gap (white above it, text below), it sits under the gap, it
    SPLITS the gap in two, or it lies WHOLLY INSIDE it — the last one because
    the two scans read different thresholds: `keyline-corporate`'s 0.6pt `soft`
    hairline is too pale to count as dark for the white scan, so its rows stay
    inside the white run while still spanning 100% of the measure. So walk out
    from the band through whatever white touches or contains it, and ask whether
    that span reads as a boundary by the BOUNDARY_RATIO the white scan already
    uses. A thick band clears it on its own thickness, which is right: a
    knockout slab IS the boundary.

    One more case: a section that opens a PAGE. `measure_fill.bands` trims to the
    first ink row, so a bar at the very top has no white run above it, and its
    span was only its own thickness plus the gap below -- a page-2 bar read as
    no boundary. When no white run starts at or before the band and no other ink
    band lies above, the margin above it is the white above it. The quorum is
    unchanged: a page without ink bands still yields none. `credit_top` False (page 1) withholds that credit: the
    topmost ink of page 1 is the header, and a decorative rule right above the name is not a section boundary.
    """
    def span(a: int, b: int) -> int:
        up = next((a - x for x, y in white if x <= a <= y), 0)
        if credit_top and up == 0 and not any(x <= a for x, _ in white) and all(a <= c for c, _ in ink):
            up = a      # nothing above: the topmost ink on the page, so the crop's top margin is the white above it
        dn = next((y - b for x, y in white if x <= b <= y), 0)
        return up + (b - a) + dn

    return [(a, b) for a, b in ink if span(a, b) >= BOUNDARY_RATIO * med]


# How tall a white run must be, in median gaps, to count as the BOUNDARY a
# furniture band sits at. BOUNDARY_RATIO (2.0) cannot be reused here: it
# grades a SPAN (white above + band + white below), and a band typeset on the
# heading's own line only ever touches the white ABOVE it — the heading text
# is below, so the run under it is an ordinary line gap or nothing.
# Measured 2026-09-13 over the 14 families' `resume.typ`: tallest white run
# within `med` of each furniture band, in med units, two clusters —
#   AT a boundary (color-band, editorial-serif, engraved-card, margin-index,
#     quiet-luxury, swiss-grid, avant-poster): 1.54 1.60 1.73 1.73 1.73 1.73
#     1.73 1.73 1.86 1.86 2.00 …(11 more)… 2.86 3.00 3.14 3.29 4.71 4.86 5.14
#   inside a section (hard-edge's and avant-poster's link underlines): 0.00
#     0.00 0.40
# A void from 0.40 to 1.54 with nothing in it; 1.2 sits inside it, far from
# both edges. The proximity tolerance is `med` itself — one line height, what
# separates a band on the heading line from the gap above it.
BOUNDARY_ADJACENT = 1.2


def near_boundary(band: Band, white: list[Band], med: float) -> bool:
    """True when a FURNITURE band sits AT a section boundary.

    `boundary_ink`'s `span` cannot be reused here, and applying it would
    delete every band this detector exists to find: a tick or side bar
    typeset ON the heading's own line is not INSIDE any white run — the row
    carries text — so `up` and `dn` are both 0 and the span collapses to the
    band's own thickness. Furniture needs PROXIMITY, not containment: the
    band counts when it touches, or comes within one median gap of, a white
    run tall enough to be a boundary rather than a line gap.

    Without this the union was position-blind on the furniture half: a page
    with NO device at all but four underlined links mid-section satisfied
    DEVICE_QUORUM while the message claimed the bands sat "AT a section
    boundary".
    """
    a, b = band
    for x, y in white:
        near = y >= a - med and x <= b + med
        if near and (y - x) >= BOUNDARY_ADJACENT * med:
            return True
    return False


# An INLINE heading rule (heading text, then a thin rule filling the rest of the heading's own line, centred on the
# x-height) is a boundary device that neither locator above can place: the rule sits mid-line, so no white run contains
# it (`boundary_ink`), and it lies a cap-height below the line's top, more than one median gap from the white run above
# the heading (`near_boundary`), and a pale `soft` rule is below `furniture_ink`'s luma cut-off. It is found from the
# line instead: the ink band lies inside a text line's vertical extent, its dark run starts to the RIGHT of every word
# box of that line (an underline runs under words, a table rule through them) and is at least INLINE_RULE_MIN of the page
# wide (a tick or a bullet is not), and the line's TOP is at a boundary (a tall white run above it). Mid-section, a
# line has no tall white run above it, so a link underline or a body-text row never qualifies.
INLINE_RULE_MIN = 0.10
# Scanned as ONE column of a multi-column page, the rule beside a heading is fixed-size and a column is narrow: the page-wide
# 10 % is out of reach for it. Column mode takes a flat 5 % of the PAGE: quiet-luxury's 34 pt heading rule (42.5 px at
# FURNITURE_PPI 90) is 5.6 % of its US-Letter page (765 px) and 8.3 % of its 511 px body in a sidebar layout, so a share of
# the column (8 %) sat at its very edge and refused it on any wider body. Every other condition holds.
INLINE_COLUMN_MIN = 0.05
INLINE_RULE_CONTRAST = 20   # darkness under the paper (summed over two adjacent rows) that counts as rule ink, as fill.RULE_CONTRAST
# Kept FLAT and deliberately low, even in a wide body: at 5 % of the page a ~31 pt dash (a short ornament, no heading rule) passes
# in a body wider than quiet-luxury's. That is accepted: a false FAIL on a quiet-luxury-like wide body is worse than a short dash
# passing (a FAIL needs a measured defect, not a guess at what a rule "should" measure).


def inline_rule_bands(png: str, boxes: Sequence[Box] | None, bands: tuple[list[Band], list[Band]], med: float,
                      column: bool = False) -> list[Band]:
    """The ink bands (crop frame, as `fill.bands` reports them) that are an inline heading rule at a boundary.
    `bands`: (the ink bands, the white runs); `column`: `png` is one column of a multi-column page."""
    white = bands[1]
    if not boxes:
        return []
    im = Image.open(png).convert("L")
    w, h = im.size
    x0, x1 = int(w * .06), int(w * .94)
    off = int(h * 0.02)
    paper = max(range(256), key=im.crop((x0, off, x1, int(h * .97))).histogram().__getitem__)
    sc = FURNITURE_SCALE
    # A hairline thinner than a pixel, or one that straddles two pixel rows, is split into two faint rows that may each stay
    # under the contrast cut-off: add each row's darkness to the one below it (a rule of any sub-pixel position then adds
    # back to its full darkness), and read that.
    dark = ImageChops.subtract(Image.new("L", im.size, paper), im)
    summed = ImageChops.add(dark, ImageChops.offset(dark, 0, 1))
    soft = summed.point(threshold_lut(INLINE_RULE_CONTRAST, below=False))
    min_wide = (INLINE_COLUMN_MIN if column else INLINE_RULE_MIN) * w
    cand: list[Band] = []
    cur: list[int] | None = None
    for y in range(off, int(h * .97)):
        wide = max(map(len, soft.crop((x0, y, x1, y + 1)).tobytes().split(b"\x00")), default=0) >= min_wide
        if wide:
            cur = [y, y] if cur is None else [cur[0], y]
        elif cur:
            cand.append((cur[0] - off, cur[1] - off)); cur = None
    if cur:
        cand.append((cur[0] - off, cur[1] - off))
    out: list[Band] = []
    for a, b in cand:
        ym = off + (a + b) // 2
        row = soft.crop((x0, ym, x1, ym + 1)).tobytes()
        runs = [m.span() for m in re.finditer(rb"\xff+", row)]
        if not runs:
            continue
        line = [bx for bx in boxes if bx[1] * sc <= ym <= bx[3] * sc]
        pad = FURNITURE_PAD * sc
        left: list[Box] = []
        # longest run first; a centred heading (rule, title, rule) has the title only to the left of its RIGHT rule
        for rs, re_ in sorted(((r0 + x0, r1 + x0) for r0, r1 in runs), key=lambda r: r[0] - r[1]):
            if re_ - rs < min_wide:
                break
            left = [bx for bx in line if bx[2] * sc <= rs + pad]
            if left and not any(bx[0] * sc < re_ and bx[2] * sc > rs + pad for bx in line):
                break
            left = []
        if not left:
            continue
        top = int(min(bx[1] for bx in left) * sc) - off
        if near_boundary((top, top), white, med):
            out.append((a, b))
    return out


# A RULE UNDER A HANGING TITLE (hang families: the section title sits in the left margin, its body beside it) is a short
# rule in the title column only. The body text beside it fills the same rows, so no white run touches the rule and
# `boundary_ink` sees no gap around it: found from the title instead. The ink band is at least HANG_RULE_MIN of the page
# wide, no word box is on its row, the title line(s) sit just above it (within HANG_RULE_REACH median gaps) over the same
# columns, the rule starts at the title's left edge and runs PAST the end of the title text (an underline ends with its
# words), and the title's top is at a boundary (a tall white run above it).
HANG_RULE_MIN = 0.05
HANG_RULE_REACH = 3.0


def hang_rule_bands(png: str, boxes: Sequence[Box] | None, ink: list[Band], white: list[Band],
                    med: float) -> list[Band]:
    """The `ink` bands (crop frame) that are a rule under a hanging section title at a boundary."""
    if not boxes or not ink:
        return []
    im = Image.open(png).convert("L")
    w, h = im.size
    x0, x1 = int(w * .06), int(w * .94)
    off = int(h * 0.02)
    paper = max(range(256), key=im.crop((x0, off, x1, int(h * .97))).histogram().__getitem__)
    sc = FURNITURE_SCALE
    pad = FURNITURE_PAD * sc
    out: list[Band] = []
    for a, b in ink:
        ym = off + (a + b) // 2
        row = im.crop((x0, ym, x1, ym + 1)).point(threshold_lut(paper - 20)).tobytes()
        runs = [m.span() for m in re.finditer(rb"\xff+", row)]
        if not runs:
            continue
        rs, re_ = max(runs, key=lambda r: r[1] - r[0])
        rs, re_ = rs + x0, re_ + x0
        if re_ - rs < HANG_RULE_MIN * w:
            continue
        cols = [bx for bx in boxes if bx[0] * sc < re_ and bx[2] * sc > rs]
        if any(bx[1] * sc <= ym <= bx[3] * sc for bx in cols):
            continue
        title = [bx for bx in cols if ym - HANG_RULE_REACH * med <= bx[3] * sc <= ym]
        if not title or min(bx[0] for bx in title) * sc < rs - pad or max(bx[2] for bx in title) * sc > re_ - pad:
            continue
        top = int(min(bx[1] for bx in title) * sc) - off
        if near_boundary((top, top), white, med):
            out.append((a, b))
    return out


# A HEADING MARKER is a compact non-text mark (a solid bar in the gutter, a filled numbered pastille, a square) typeset
# immediately LEFT of a section heading's first glyph, on the heading's own line. No row scan can see it: it is far
# narrower than RULE_FLOOR and FURNITURE_FLOOR (a 3.5pt bar is ~0.6% of the page width), yet repeated at every section
# it IS ink at every boundary. It is found from the heading: a word box whose line top is at a boundary (the same
# `near_boundary` test the inline rule uses, no language word list), an ink blob in the window to its left that no word
# box accounts for (a glyph or a bullet is covered by its own box; a pastille's digit is smaller than the pastille),
# overlapping the line vertically, within MARKER_GAP line heights of the first glyph, and of consistent size
# (MARKER_SIZE_TOL) at MARKER_MIN_REPEAT headings or more: one mark is the flourish under the name, not a system.
MARKER_GAP = 2.0          # line heights between the mark and the heading's first glyph, at most
MARKER_MAX_W = 0.04       # share of page width: wider than this is a rule or a block, not a marker
MARKER_MAX_H = 2.5        # line heights: taller than this is a column rule, not a marker
MARKER_MIN = 0.1          # line heights: both sides at least this long; a hairline is a glyph's edge, not a marker
MARKER_COVER = 0.7        # share of the blob inside one word box above which it is a glyph of that word
MARKER_SIZE_TOL = 0.2     # sizes of the marks of one system agree within this share (and 1 px)
MARKER_MIN_REPEAT = 2     # headings carrying a mark of the same size
# SECTION level: a line whose top follows a boundary gap is a section heading only when that gap is in the top tier of
# the page (MARKER_TIER x the tallest such gap): the first line of an entry after extra entry spacing is near a
# boundary too, and a dot or a square before each entry is list decoration. A marker system must mark at least
# MARKER_COVERAGE of the top-tier lines, and a geometry that ALSO repeats at lower-tier lines is decoration, not a
# boundary system.
MARKER_TIER = 0.8
MARKER_COVERAGE = 2 / 3
MARKER_CAP = 120          # more unaccounted marks than this on a page is a pattern or a figure, not a heading system
MARKER_ROW = 32           # px rows of the word-box index
# A section title's mark (<vitae-sec>) is emitted BEFORE its block (templates/lib.typ `section`: above 16.5 pt, the rule 0.6 pt,
# above-gap 4 pt = 21.1 pt), so it sits ABOVE the heading words: 1.60-1.82 line heights at 9-12 pt, measured. A title belongs to
# the FIRST candidate heading line at or below its mark, MARKER_TITLE_TOL line heights of rounding above it allowed (so it never
# takes the line of the next title, which is that title's first candidate). MARKER_TITLE_BELOW bounds the downward search: the mark cannot lie farther above the heading than the
# whole above geometry, 21.1 pt, and the heading's line box is ~0.98 em, so 21.1 pt / 8.5 pt (an 8.7 pt heading, the smallest
# one) = 2.5 line heights (measured 1.60-1.82); a title whose heading is not a marked candidate must not steal a farther line.
MARKER_TITLE_TOL = 0.5    # line heights a heading line may start above its title's mark
MARKER_TITLE_BELOW = 2.5  # line heights a heading line may start below its title's mark, at most


def _boundary_gap(band: Band, white: list[Band], ends: list[int], med: float) -> int:
    """Height of the tallest boundary-tall white run that ENDS at the top of `band` (from one median gap above it to its
    end): the gap a heading follows. `near_boundary` also accepts a run BELOW the band, which would make the last line
    of a section a candidate heading. `ends` is the ascending run ends of `white`: a bisection, not a scan."""
    a, b = band
    i = bisect.bisect_left(ends, a - med)
    out = 0
    while i < len(ends) and ends[i] <= b + med:
        out = max(out, ends[i] - white[i][0]) if ends[i] - white[i][0] >= BOUNDARY_ADJACENT * med else out
        i += 1
    return out


@dataclass(frozen=True)
class ColumnScan:
    """The scan is of ONE column of a multi-column page. `titles`: the y (pt, page frame) of the page's section titles,
    from the CV's own <vitae-sec> marks; None when the CV carries no such marks (hand-built).
    `x_span`: the scanned column's x extent (pt, page frame). `title_xs`: the x (pt) of each title, parallel to `titles`, when
    the marks carry it. A title of another column (a sidebar title) must not be matched to a line of this one: with `title_xs`
    a title whose x lies outside `x_span` is dropped. Without `title_xs` every title counts: the lines come from the scanned
    column's own words, so a test of the words inside `x_span` could never drop a title (its line has such words by construction)."""
    titles: Sequence[float] | None = None
    x_span: tuple[float, float] | None = None
    title_xs: Sequence[float] | None = None


def heading_marker_bands(png: str, boxes: Sequence[Box] | None, white: list[Band], med: float,
                         column: ColumnScan | None = None) -> list[Band]:
    """Bands (crop frame, as `fill.bands` reports them) of the marks sitting left of a section heading, repeated.

    `column`: the scan is of ONE column of a multi-column page. Its topmost marked heading follows the page header,
    not a section boundary, so its gap is under the top tier without being list decoration: it is exempt from that
    test only when no top-tier heading line precedes it in the column (a mark below a heading that is the highest
    marked one, a decorative bullet, is judged like every other heading, as on a single-column page).

    `column.titles`: In a column, a first marked line that is a decorative bullet looks on the raster exactly like a real lead heading, so only a
    marked line that is the first candidate line at or below a title's mark (within MARKER_TITLE_BELOW line heights) is a heading in column mode; the others are decoration, counted nowhere. None: the CV carries no such marks (hand-built), the
    raster alone decides."""
    if not boxes:
        return []
    im = Image.open(png).convert("L")
    w, h = im.size
    off = int(h * 0.02)
    paper = max(range(256), key=im.crop((int(w * .06), off, int(w * .94), int(h * .97))).histogram().__getitem__)
    sc = FURNITURE_SCALE
    lut = threshold_lut(paper - 20)
    index: dict[int, list[Box]] = {}
    for bx in boxes:
        for row in range(int((bx[1] - FURNITURE_PAD) * sc) // MARKER_ROW, int((bx[3] + FURNITURE_PAD) * sc) // MARKER_ROW + 1):
            index.setdefault(row, []).append(bx)
    ends = [y for _, y in sorted(white)]
    white = sorted(white)
    lhs: dict[int, int] = {}                           # line key -> its height
    gaps: dict[int, int] = {}                          # line key -> its boundary gap, for the lines that follow one
    found: list[tuple[int, int, int, int, int]] = []   # (x0, y0, x1, y1, line key) px, page frame
    line_tops: list[int] = []                          # tops of the lines already keyed, ascending (boxes arrive in reading order)
    for bx in boxes:
        y0, y1 = int(bx[1] * sc), int(bx[3] * sc)
        lh = y1 - y0
        gap = _boundary_gap((y0 - off, y0 - off + lh // 2), white, ends, med) if lh > 0 else 0   # a word box starts above its ink
        if not gap:
            continue
        i = bisect.bisect_left(line_tops, y0 - lh // 2)
        if i < len(line_tops) and line_tops[i] <= y0 + lh // 2:
            key = line_tops[i]                         # the same line: its words' boxes differ by a few px
        else:
            key = y0
            line_tops.insert(i, y0)
        gaps[key] = max(gaps.get(key, 0), gap)
        lhs[key] = max(lhs.get(key, 0), lh)
        fx = int(bx[0] * sc)
        wx0 = max(0, fx - int((MARKER_GAP + 1) * lh))      # one line height of margin: a mark touching the window edge is cut
        if wx0 >= fx - 1:
            continue
        win = im.crop((wx0, y0, fx, y1 + 1)).point(lut)
        for cx0, cy0, cx1, cy1 in _components(win):
            if cx0 == 0 and wx0 > 0:
                continue                                  # cut by the window: not a whole mark
            mx0, my0, mx1, my1 = wx0 + cx0, y0 + cy0, wx0 + cx1 + 1, y0 + cy1 + 1
            if fx - mx1 > MARKER_GAP * lh or mx1 - mx0 > MARKER_MAX_W * w or my1 - my0 > MARKER_MAX_H * lh \
                    or min(mx1 - mx0, my1 - my0) < max(2.0, MARKER_MIN * lh):
                continue
            area = (mx1 - mx0) * (my1 - my0)
            covered = False
            near = {id(o): o for row in range(my0 // MARKER_ROW, (my1 - 1) // MARKER_ROW + 1) for o in index.get(row, [])}
            for ox0, oy0, ox1, oy1 in near.values():
                ix = min(mx1, (ox1 + FURNITURE_PAD) * sc) - max(mx0, (ox0 - FURNITURE_PAD) * sc)
                iy = min(my1, (oy1 + FURNITURE_PAD) * sc) - max(my0, (oy0 - FURNITURE_PAD) * sc)
                if ix > 0 and iy > 0 and ix * iy >= MARKER_COVER * area:
                    covered = True
                    break
            if not covered:
                found.append((mx0, my0, mx1, my1, key))
    if not found or len(found) > MARKER_CAP:
        return []
    real: set[int] | None = None
    if column is not None and column.titles is not None:
        real = set()
        span = column.x_span
        cands = sorted(gaps)
        tall = max(lhs.values())
        for i, ty in enumerate(column.titles):
            if span is not None and column.title_xs is not None and not span[0] <= column.title_xs[i] <= span[1]:
                continue                                         # a title of another column
            mark = ty * sc
            # the first candidate at or below the mark: the next title's mark never needs a test of its own, the first
            # candidate at or below THAT mark is this same line or a later one
            line = next((k for k in cands[bisect.bisect_left(cands, mark - MARKER_TITLE_TOL * tall):] if k >= mark - MARKER_TITLE_TOL * lhs[k]), None)
            if line is None or line - mark > MARKER_TITLE_BELOW * lhs[line]:
                continue
            real.add(line)
        if not any(m[4] in real for m in found):
            return []
    top = max(gaps.values())
    tier = {k for k, g in gaps.items() if g >= MARKER_TIER * top}

    def same(m: tuple[int, int, int, int, int], n: tuple[int, int, int, int, int]) -> bool:
        return (abs((n[2] - n[0]) - (m[2] - m[0])) <= max(1.0, MARKER_SIZE_TOL * (m[2] - m[0]))
                and abs((n[3] - n[1]) - (m[3] - m[1])) <= max(1.0, MARKER_SIZE_TOL * (m[3] - m[1]))
                and abs(n[0] - m[0]) <= max(2.0, 0.02 * w))

    # A mark on every heading AND every entry is decoration: the twin check reads every mark from the first title on; only the title lines count.
    first = min(n[4] for n in found if real is None or n[4] in real)
    lead = first if column is not None and not any(k < first for k in tier) else None   # exempt only when no tier heading precedes it
    out: list[Band] = []
    for m in found:
        if real is not None and m[4] not in real:
            continue
        like = [n for n in found if same(m, n) and (real is None or n[4] >= first)]   # a mark above the first title (header icon) is no twin
        if any(n[4] not in tier and n[4] != lead for n in like):
            continue                   # the mark (or its twin) is below section level: list decoration
        marked = {n[4] for n in like if real is None or n[4] in real}
        if len(marked) >= MARKER_MIN_REPEAT and len(marked) >= MARKER_COVERAGE * len(tier):
            out.append((m[1] - off, m[3] - off))
    return out


# Tunables of crop_candidates and of the crops cut from its boxes. Sizes ending in `_IN` are inches, pixel counts
# are at CROP_SCAN_PPI. Where a value has no comment of its own, no calibration is recorded for it.
CROP_PPI = 300             # crops are cut from their own 300 ppi render (the page PNGs stay at --ppi)
CROP_SCAN_PPI = 150       # band detection scans the same 150 ppi raster the hidden-text gate uses (verify.py's HIDDEN_PPI)
CROP_DELTA = 24           # a pixel is non-background when any channel differs this much from the page's modal colour
CROP_ERODE = 9            # px at 150 ppi: strokes and glyph ink vanish, a solid aplat survives
CROP_FILL_MIN_IN = (0.5, 0.1)   # smallest aplat worth a look (inches, w x h)
CROP_ICON_MIN_IN = 0.08   # the ink of a mark smaller than this (a bullet dot, a speck) is not a glyph
CROP_ICON_MAX_IN = 0.45   # larger than this and it is a rule or a block, not an icon
CROP_ICON_GAP_IN = 0.01   # ink closer than this to a word box on its line is part of the text (glyph piece); the one no-break
                          # space between a mark and its value is 0.02 in, so a real mark clears it
CROP_ICON_SOLID = 0.85    # ink filling more of its box than this is a solid chip or square bullet, not a drawing...
CROP_ICON_CHIP = 0.97     # ...unless it has text beside it and is not a pure block: a drawn solid mark (a filled mail or phone, the LinkedIn square with its letters knocked out) fills 0.85-0.95 of its box, a bullet square or chip fills all of it
CROP_ICON_TEXT_IN = 0.12  # a mark this close to a word on its line sits beside its value (ranks first when the cap bites)
CROP_ICON_BLOCK = (1.3, 2.0)   # a pure block with text beside it passes when its proportions are neither a square nor a bar (a solid phone)
CROP_ICON_PEER_IN = 0.5   # a mark with another mark this close on its line, no text between, is one of a row (social links)
CROP_ICON_RANK = 10**6    # added to the score of a mark beside its value, so it outranks any loose ink when the cap bites
CROP_REPEAT = 3           # the same shape this many times on a page is a decoration (heading square, divider, bullet), not a mark
CROP_EDGE_SHARE = 0.9     # one colour covering this share of a ring inside the page is the paper, whatever else the page holds
CROP_RING_INSET = (0.02, 0.05)   # the rings sampled besides the one 4 px from the edge, as shares of the short side
CROP_FRAME_FILL = 0.35    # a 'fill' spanning the page whose solid core covers less than this is a frame stroke, not an aplat
CROP_ICON_ASPECT = 3.0    # longer than this many times its short side: a rule or a stem, not an icon
CROP_WHITE_PAPER = 0.2    # white covering this share of the page makes white the background, not the modal colour
CROP_PAD_IN = 0.08        # context around every crop
CROP_CAP = 8              # crops per page; fills first, then icons, both in reading order


_NONZERO_LUT = [0] + [255] * 255     # maps any nonzero L value to 255


def _nonzero(im: Image.Image) -> int:
    """Number of non-zero pixels of an 'L' image."""
    return im.width * im.height - im.histogram()[0]      # histogram bin 0 = the zero pixels


def _components(grid: Image.Image, merge: int = 0) -> list[tuple[int, int, int, int]]:
    """8-connected blobs of the non-zero cells of a small 'L' grid, as (x0, y0, x1, y1) cell
    boxes (inclusive); `merge` cells of dilation first so a glyph's parts read as one blob."""
    if merge:
        grid = grid.filter(ImageFilter.MaxFilter(2 * merge + 1))
    gw, gh = grid.size
    on = grid.point(_NONZERO_LUT).tobytes()
    seen = bytearray(gw * gh)
    boxes: list[tuple[int, int, int, int]] = []
    for start in range(gw * gh):
        if not on[start] or seen[start]:
            continue
        stack, seen[start] = [start], 1
        x0 = x1 = start % gw
        y0 = y1 = start // gw
        while stack:
            i = stack.pop()
            x, y = i % gw, i // gw
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < gw and 0 <= ny < gh and on[ny * gw + nx] and not seen[ny * gw + nx]:
                        seen[ny * gw + nx] = 1
                        stack.append(ny * gw + nx)
        boxes.append((x0, y0, x1, y1))
    return boxes


def crop_candidates(im: Image.Image, words: Sequence[Box] | None) -> list[tuple[str, tuple[int, int, int, int], int]]:
    """[(kind, (x0, y0, x1, y1) px of `im`, score), ...] in reading order: kind 'fill' (a solid colour
    band that text or marks sit on) or 'icon' (a small vector mark outside every word box). The score
    is the ink pixel count (what ranks icons when the per-page cap bites; a fill scores its area; a mark
    beside its value, within CROP_ICON_TEXT_IN of a word on its line, ranks above any other).
    Raster pass on the CROP_SCAN_PPI render: none of the gates keeps regions (the hidden-text gate
    only reads the colour behind each word box), so what is reused is its raster and its word
    boxes; `words` None (no word boxes) skips icons rather than calling every glyph an icon.
    Background: the colour that fills CROP_EDGE_SHARE of the innermost uniform ring (the edge, then 2% and
    5% in: a frame at the page edge does not become the paper, a dark page under a white card keeps its
    own colour), else white when white covers CROP_WHITE_PAPER of the page (a >50%
    sidebar must not become the 'paper'), else the modal colour (a tinted or dark page)."""
    im = im.convert("RGB")
    w, h = im.size
    colours = colour_counts(im, w * h) or [(1, (255, 255, 255))]
    white = sum(n for n, c in colours if min(c) >= 250)
    m = min(4, w // 4, h // 4)          # 4 px inside: poppler leaves a white last row and column on some page sizes
    bg: tuple[int, ...] | None = None
    for raw_inset in sorted({m, round(CROP_RING_INSET[0] * min(w, h)), round(CROP_RING_INSET[1] * min(w, h))}, reverse=True):
        # The paper is what the innermost uniform ring shows: a frame stroked at the page edge colours
        # the outer rings, the paper lies inside it; a dark page keeps its colour under a white card
        # further in than the rings; a sidebar or a header band leaves every ring mixed.
        inset = min(raw_inset, w // 4, h // 4)
        ring: Counter[tuple[int, ...]] = Counter()
        for strip in ((0, inset, w, inset + 1), (0, h - inset - 1, w, h - inset), (inset, 0, inset + 1, h), (w - inset - 1, 0, w - inset, h)):
            for n, c in colour_counts(im.crop(strip), w * h):
                ring[c] += n
        top, top_n = ring.most_common(1)[0]
        if top_n >= CROP_EDGE_SHARE * sum(ring.values()):
            bg = top
            break
    if bg is None:
        if white >= CROP_WHITE_PAPER * w * h:
            bg = (255, 255, 255)        # a >50% sidebar must not become the 'paper'
        else:
            bg = max(colours)[1]
    ink = far_in_luma(im, bg, CROP_DELTA)
    k = CROP_SCAN_PPI
    e = CROP_ERODE // 2
    fills: list[tuple[str, tuple[int, int, int, int], int]] = []
    solid = ink.filter(ImageFilter.MinFilter(CROP_ERODE))
    for x0, y0, x1, y1 in _components(solid.reduce(3).point(threshold_lut(65, below=False))):
        box = (max(0, x0 * 3 - e), max(0, y0 * 3 - e), min(w, x1 * 3 + 3 + e), min(h, y1 * 3 + 3 + e))
        if box[2] - box[0] >= CROP_FILL_MIN_IN[0] * k and box[3] - box[1] >= CROP_FILL_MIN_IN[1] * k:
            area = (box[2] - box[0]) * (box[3] - box[1])
            # >=80% of both page dimensions: page-spanning candidate tested against CROP_FRAME_FILL
            if box[2] - box[0] >= 0.8 * w and box[3] - box[1] >= 0.8 * h and \
                    _nonzero(solid.crop(box)) < CROP_FRAME_FILL * area:
                continue        # a frame stroked around the page, not a fill
            fills.append(("fill", box, area))
    icons: list[tuple[str, tuple[int, int, int, int], int]] = []
    if words is not None:
        rest = ink.copy()
        d = ImageDraw.Draw(rest)
        pt = k / 72.0
        wpx = [(wx0 * pt, wy0 * pt, wx1 * pt, wy1 * pt) for wx0, wy0, wx1, wy1 in words]
        for wx0, wy0, wx1, wy1 in words:
            d.rectangle((int((wx0 - 1) * pt), int((wy0 - 1) * pt), int((wx1 + 1) * pt) + 1, int((wy1 + 1) * pt) + 1), fill=0)
        for _, fb, _ in fills:
            d.rectangle(fb, fill=0)
        # Decorations repeat: the same shape (size, ink) CROP_REPEAT times on a page is a heading square,
        # a divider or a bullet, and goes before the marks are merged (a square above a phone glyph must
        # not fuse with it). A contact mark never repeats: each of pin, phone, mail, web has its own shape.
        parts: list[tuple[tuple[int, int, int, int], int, int, int]] = []
        for x0, y0, x1, y1 in _components(rest.reduce(3)):
            box = (x0 * 3, y0 * 3, min(w, x1 * 3 + 3), min(h, y1 * 3 + 3))
            tight = rest.crop(box).getbbox()
            if tight is not None:
                parts.append((box, tight[2] - tight[0], tight[3] - tight[1],
                              _nonzero(rest.crop(box))))
        for box, tw, th, n in parts:
            twins = sum(1 for _, w2, h2, n2 in parts if abs(w2 - tw) <= 1 and abs(h2 - th) <= 1 and abs(n2 - n) <= 0.15 * max(n, n2))
            if twins >= CROP_REPEAT:
                d.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=0)
        marks: list[tuple[tuple[int, int, int, int], tuple[int, int, int, int], int]] = []
        for x0, y0, x1, y1 in _components(rest.reduce(3), merge=1):
            bw, bh = (x1 - x0 + 1) * 3, (y1 - y0 + 1) * 3
            if not (CROP_ICON_MIN_IN * k <= max(bw, bh) <= CROP_ICON_MAX_IN * k and min(bw, bh) >= CROP_ICON_MIN_IN * k / 2):
                continue
            box = (x0 * 3, y0 * 3, min(w, x1 * 3 + 3), min(h, y1 * 3 + 3))
            tight = rest.crop(box).getbbox()      # the ink itself, without the blob's dilation margin
            if tight is None:
                continue
            n = _nonzero(rest.crop(box))
            ink_box = (box[0] + tight[0], box[1] + tight[1], box[0] + tight[2], box[1] + tight[3])
            marks.append((box, ink_box, n))
        for box, (tx0, ty0, tx1, ty1), n in marks:
            tw, th = tx1 - tx0, ty1 - ty0
            if max(tw, th) < CROP_ICON_MIN_IN * k or max(tw, th) > CROP_ICON_ASPECT * min(tw, th):
                continue        # a speck, a bullet dot, a rule or a stem
            beside = [wx0 - tx1 if wx0 >= tx1 else tx0 - wx1 for wx0, wy0, wx1, wy1 in wpx
                      if wy0 < ty1 and wy1 > ty0 and max(wx0 - tx1, tx0 - wx1, 0) < CROP_ICON_TEXT_IN * k]
            # a row of marks with no text (social links): the neighbours on its line vouch for it, as a word would
            peers = any(o[1] < ty1 and o[3] > ty0 and max(o[0] - tx1, tx0 - o[2], 0) < CROP_ICON_PEER_IN * k
                        for _, o, _ in marks if o != (tx0, ty0, tx1, ty1))
            if n > CROP_ICON_SOLID * tw * th and not ((beside or peers) and (n <= CROP_ICON_CHIP * tw * th or (beside and CROP_ICON_BLOCK[0] * min(tw, th) < max(tw, th) <= CROP_ICON_BLOCK[1] * min(tw, th)))):
                continue        # a solid square or chip (bullet marker, white-on-black letter)
            if any(wy0 < ty1 and wy1 > ty0 and max(wx0 - tx1, tx0 - wx1, 0) < CROP_ICON_GAP_IN * k
                   for wx0, wy0, wx1, wy1 in wpx):
                continue        # touching a word on its line: a glyph piece, not a mark of its own
            icons.append(("icon", box, n + (CROP_ICON_RANK if beside else 0)))
    return sorted(fills + icons, key=lambda b: (b[1][1], b[1][0]))


# Constants of the ink-gap measurement (the x-height band of each text line, in verify.py's page_ink_gap).
INK_DPI = 300           # ~42 px per 10pt line: enough vertical rows to separate x-height from ascenders/descenders
INK_DELTA = 60          # luma delta vs background: ignores faint antialiasing fringe, keeps body/muted/accent ink
RULE_PT = 10.0          # >=10pt (~1em) contiguous horizontal run in one row is a rule/underline/em-dash, not a glyph stem


def row_stats(data: bytes, w: int, r: int, tbl: bytes) -> tuple[int, int]:
    """(ink pixels, longest contiguous ink run) of pixel row r of a w-wide crop."""
    s = data[r * w:(r + 1) * w].translate(tbl)
    n = s.count(b"\x01")
    return n, (max(map(len, s.split(b"\x00"))) if n else 0)


def xheight_band(prof: list[int]) -> tuple[int, int] | None:
    """(top, bottom) row indexes of the dense x-height band of a text line from
    its ink row profile (None when there is no ink; a negative row is a rule row, skipped:
    an em dash is a 10 pt run too, and counting it as an empty row cut a bullet's band in
    two on pdfium's raster, 9 px off poppler's). Ascender, cap-overshoot and
    descender rows are sparse (only the letters that have them), the x-height band
    is dense (every letter), so the band is the stretch of rows that is mostly
    above half the peak density (maximum-sum run of prof - level): a line
    "across our users." with no ascender or descender gets the same band as one
    full of them, which is what makes the measured gap depend on the layout and
    not on the words."""
    nz = sorted(v for v in prof if v > 0)
    if not nz:
        return None
    peak = nz[int(0.9 * (len(nz) - 1))]          # 90th-percentile inked row: one dense serif/underline row cannot set the peak
    lvl = 0.5 * peak                             # half-peak threshold: x-height rows stay above it, sparse ascender/descender rows fall below
    bi: tuple[int, int] | None
    best, cur, start, bi = 0.0, 0.0, 0, None
    for i, v in enumerate(prof):
        if v < 0:
            continue                       # a rule row (an em dash, an underline) neither adds nor costs
        if cur <= 0:
            cur, start = 0.0, i
        cur += v - lvl
        if cur > best:
            best, bi = cur, (start, i)
    return bi
