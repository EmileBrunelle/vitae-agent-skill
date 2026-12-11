"""--tune: bisect `#set par(leading:, spacing:)` to the largest rhythm that holds the page count
(it reads pdf / env / base only; `tune` returns the exit code with the footer the CLI prints last).
"""
from __future__ import annotations

import dataclasses
import os
import re
import shlex
import signal
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from types import FrameType

import vitae.fill as measure_fill
from vitae.core.base import (
    BODY_SIZE_MAX,
    BODY_SIZE_ROOM,
    BODY_SIZE_STEP,
    FOOTER_TUNE,
    FOOTER_TUNE_NOPAR,
    FOOTER_TUNE_UNDER,
    FOOTER_TUNE_WIDE,
    HEADING_BODY_RATIO,
    LEADING_WARN,
    LOWERED_FILL_FLOOR,
    MARGIN_HEADING_FAMILIES,
)
from vitae.core.env import PdfBackend, preflight
from vitae.design.tables import FAMILIES
from vitae.verify.groups.section_gap import SECTION_BELOW_MAX_EM
from vitae.verify.pdf import compile_or_messages, compile_pdf, count_pages, family_from_path, render_pngs
from vitae.verify.typst import (
    doc_body_size,
    doc_par_list,
    heading_size,
    list_rules,
    par_scope,
    read_par,
    read_rhythm,
    rhythm_unparsed,
    scale_list_spacing,
    write_body_size,
    write_par,
    write_rhythm,
)

# ---------- auto-tuner: the fill loop, run by bisection instead of by hand ----------

# Why a bisection is valid: raising `leading` pushes every line further down, so the last ink
# row rises monotonically with it, until the last unbreakable section no longer fits and the
# page count jumps. The leading values that keep the expected page count therefore form an
# interval [lo, L*], and the best fill is at its top end. So: bisect for L*, then check the
# fill it produces.
#
# `spacing` moves WITH `leading`, keeping the family's own delta between the two: that delta
# is part of the recipe (a family with a wide paragraph spacing relative to its leading has a
# different rhythm, not just a different density), and tuning them independently would
# silently redesign the family. The explicit `#set list(spacing:)` scales by the same factor as
# the leading (new leading / original leading), so the family's leading / list-spacing ratio, the
# prose-vs-bullet rhythm, survives the tune; a file with no explicit list spacing is left alone.
#
# FILL ORDER on an under-full page (owner, 2026-11-28): thin facts must not be hidden behind stretched
# spacing. (1) A missing fact is the agent's job and the message says so first. (2) The body type size
# grows, but only inside the family's declared range (`body_size_range`): its `page.body` recipe + BODY_SIZE_ROOM,
# never above BODY_SIZE_MAX. (3) The section rule goes ABOVE the title (`rule_above_phase`: owner rule, the rule is on the
# title's line, and above it only to fill), for a file that draws its rule inline without a device of its own.
# (4) Only then the spacing / leading above, within the caps. (5) Past the caps
# the tuner restores the file and names the fill it could reach, as the lowered target to propose.
#
# If the fill at L* is still under the target, no leading value reaches it: that is the
# anti-filler clause (SKILL.md rule 5) speaking, the content does not honestly fill that
# pagination. The tuner says so instead of inventing a value; the fix is the section gap,
# real content, or a different page count.


def _with_rhythm(text: str, leading: float, spacing: float) -> str:
    """text with par leading/spacing set and the list spacing scaled by leading / original leading.

    Read and write target the `#set par` rule the gate measures (the last column-0 one); with several
    par rules only the list spacings after it are scaled (see par_scope)."""
    par = read_par(text)
    out = write_par(text, leading, spacing)
    if not par or par[0] <= 0:
        return out
    return _hold_par_over_list(_hold_list_gap(text, scale_list_spacing(out, leading / par[0], par_scope(text))))


def _with_gap_scale(text: str, rhythm: float) -> str:
    """text with `#let rhythm` set to `rhythm` and the gaps outside the family's pt constants scaled
    with it: par spacing = spacing x rhythm / current rhythm, numeric list spacing likewise. Leading is
    untouched. `text` must carry the rhythm line; a text without one comes back unchanged."""
    par, cur = read_par(text), read_rhythm(text)
    if par is None or not cur or cur <= 0:
        return text
    factor = rhythm / cur
    out = write_par(write_rhythm(text, rhythm), par[0], par[1] * factor)
    out = scale_list_spacing(out, factor, par_scope(text))
    return _hold_section_below(text, _hold_par_over_list(_hold_list_gap(text, out)), cur, rhythm)


# the family's `lib-section(... below: Npt, rhythm: rhythm ...)`: `below` is scaled by the rhythm inside lib.typ
_SECTION_BELOW = re.compile(r"(\bbelow:\s*)([0-9]+(?:\.[0-9]+)?|\.[0-9]+)(pt\s*,\s*rhythm:\s*rhythm\b)")


def _hold_section_below(before: str, after: str, cur: float, rhythm: float) -> str:
    """`after` with each section `below: Npt` lowered so that N x rhythm stays within what the title may keep above its
    first line (SECTION_BELOW_MAX_EM x the body size), or within what `before` already had when that was wider: a
    stretched rhythm grows the gap ABOVE a title and the gaps between entries, never the one under it (a title
    floating between two blocks is the section-gap WARN). Only a numeric `below` followed by `rhythm: rhythm` is
    read; the text is returned as is when it sets no explicit body size or the rhythm does not grow."""
    size = doc_body_size(before)
    if size is None or rhythm <= cur:
        return after
    cap = SECTION_BELOW_MAX_EM * size
    old, new = list(_SECTION_BELOW.finditer(before)), list(_SECTION_BELOW.finditer(after))
    if len(old) != len(new):
        return after
    out = after
    for b, a in reversed(list(zip(old, new, strict=True))):
        nominal = float(b.group(2))
        limit = max(cap, nominal * cur)             # never wider than the cap, nor than the file already is
        if nominal * rhythm <= limit:
            continue
        held = int(limit / rhythm * 1000) / 1000    # rounded down: the product stays within the limit
        out = f"{out[:a.start(2)]}{held:g}{out[a.end(2):]}"
    return out


# core.md: the list-item gap (list spacing less leading) stays at least this wide, so bullets do not
# read as one paragraph. A shrinking rhythm scales the list spacing but not the leading, which eats it.
LIST_GAP_FLOOR = 0.16   # em


def _hold_list_gap(before: str, after: str) -> str:
    """`after` with each explicit list spacing raised to the leading in effect for that rule + the gap floor when
    scaling pushed (list spacing - leading) under it. A rule that already sat under the floor in `before` keeps its
    own gap (never worse than `before`); no explicit numeric list spacing leaves `after` alone. Per rule, so several
    list rules each answer to their own leading. Deterministic, 3 decimals."""
    old, new = list_rules(before), list_rules(after)
    if len(old) != len(new):
        return after
    out = after
    for b, a in reversed(list(zip(old, new, strict=True))):
        if b.leading is None or a.leading is None or a.spacing_em <= 0:
            continue
        floor = min(LIST_GAP_FLOOR, b.spacing_em - b.leading)
        if a.spacing_em - a.leading >= floor:
            continue
        # +0.0005 so the 3-decimal rounding cannot land under the floor
        target_em = a.leading + floor + 0.0005
        value = target_em * (a.size if a.unit == "pt" else 1.0)
        out = f"{out[:a.start]}{value:.3f}{out[a.end:]}"
    return out


def _hold_par_over_list(text: str) -> str:
    """`text` with the paragraph spacing raised to the list item spacing when the list gap floor (_hold_list_gap) pushed
    the item gap above it: the bullets of one group must not sit farther apart than separate blocks (core.md, the
    gate's list-gap WARN). Only an explicit numeric list spacing counts; the text is returned as is otherwise."""
    par, lsp = read_par(text), doc_par_list(text)[1]
    if par is None or not lsp or lsp <= par[1]:
        return text
    return write_par(text, par[0], lsp)


_SET_BOUNDARY_INLINE = re.compile(r'(#set-boundary\(\s*")rule-(?:inline|baseline|centered)(")')
_SET_BOUNDARY_CALL = re.compile(r"^\s*#set-boundary\(", re.MULTILINE)
_RULE_INLINE_ARG = re.compile(r'(\brule:\s*")inline(")')
_BANNER_BOUNDARY_INLINE = re.compile(r"^(\s*//\s*VARIATION:.*?\bboundary=)rule-(?:inline|baseline|centered)\b", re.MULTILINE)


def with_rule_above(text: str) -> str | None:
    """`text` with its section rule moved from the title's line to above the title, None when it cannot be (no inline rule
    to move, or a family device of its own, which this never changes). A drawn `#set-boundary("rule-inline")` becomes
    "rule-above" (and the VARIATION banner with it, so the variation gate still agrees); a file without a `device:` and
    without any `#set-boundary(...)` call (which would override `rule:`, so the move would change nothing) that passes
    `rule: "inline"` to its section call gets `rule: "above"`."""
    if _SET_BOUNDARY_INLINE.search(text):
        out = _SET_BOUNDARY_INLINE.sub(r"\g<1>rule-above\g<2>", text)
        return _BANNER_BOUNDARY_INLINE.sub(r"\g<1>rule-above", out)
    if "device:" not in text and not _SET_BOUNDARY_CALL.search(text) and _RULE_INLINE_ARG.search(text):
        return _RULE_INLINE_ARG.sub(r"\g<1>above\g<2>", text)
    return None


def _read(typ: str) -> str:
    """The CV text with its line endings untouched (CRLF stays CRLF)."""
    with open(typ, encoding="utf-8", newline="") as f:
        return f.read()


def _write(typ: str, text: str) -> None:
    """Write `text` to `typ` byte for byte: no newline translation, so a restore is exact."""
    with open(typ, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def _probe_text(typ: str, candidate: str, expected: int,
                backend: PdfBackend) -> tuple[bool, int | None]:
    """Write `candidate` to `typ`, compile it; return (pages_ok, fill_pct or None).

    Rewrites `typ` in place on every call: the caller restores the original text."""
    _write(typ, candidate)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "t.pdf")
        ok, _ = compile_pdf(typ, pdf)
        if not ok:
            return False, None
        if count_pages(pdf, backend) != str(expected):
            return False, None
        pngs = render_pngs(typ, tmp)
        if not pngs:
            return False, None
        m = re.search(r"to (\d+)%", measure_fill.measure(pngs[-1]))
        return True, (int(m.group(1)) if m else None)


def _measure_text(typ: str, candidate: str, backend: PdfBackend) -> tuple[int | None, int | None]:
    """(page count, last page's fill pct) of `candidate`, None for what could not be measured: the diagnosis
    of a failed search, never a probe of it. Rewrites `typ` in place: the caller restores the original text."""
    _write(typ, candidate)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "t.pdf")
        if not compile_pdf(typ, pdf)[0]:
            return None, None
        counted = count_pages(pdf, backend)
        pages = int(counted) if counted is not None and counted.isdigit() else None
        pngs = render_pngs(typ, tmp)
        m = re.search(r"to (\d+)%", measure_fill.measure(pngs[-1])) if pngs else None
        return pages, (int(m.group(1)) if m else None)


def _original_compile_failure(typ: str) -> list[str]:
    """The messages (printed after `FAIL  `) when the CV as it stands does not compile, [] when it does: every probe of the
    tuner would fail the same way, which reads as "page count off" and hides the real cause."""
    with tempfile.TemporaryDirectory() as tmp:
        return compile_or_messages(typ, os.path.join(tmp, "t.pdf"))[1]


def _probe(typ: str, text: str, leading: float, spacing: float, expected: int,
           backend: PdfBackend) -> tuple[bool, int | None]:
    """Compile at (leading, spacing); return (pages_ok, fill_pct or None)."""
    return _probe_text(typ, _with_rhythm(text, leading, spacing), expected, backend)


# UPWARD CAP. An under-filled page means a fact is missing, not whitespace to inflate. The
# shipped templates use body leading well under LEADING_WARN and paragraph spacing up to 1.075em; the tuner
# never goes above LEADING_WARN (the gate's own double-spacing WARN threshold, so a tuned file
# never trips it) or SPACING_CAP (the shipped maximum plus 15%, CHANGELOG) whatever range the
# caller passes. The downward (over-full) search is not capped.
SPACING_CAP = 1.24     # em; largest shipped paragraph spacing 1.075 x 1.15


def body_size_range(typ: str, text: str) -> tuple[float, float] | None:
    """(recipe size, largest size) in pt the tuner may give the body of `typ`, None when no range is declared.

    The recipe size is the family's `page.body` (design/tables.py, found through the `// FAMILY:` banner); the
    largest is recipe + BODY_SIZE_ROOM, capped at BODY_SIZE_MAX and at the file's smallest heading size /
    HEADING_BODY_RATIO (core.md: headings >= 1.15x the body; not for MARGIN_HEADING_FAMILIES). None when the family is unknown, the text sets no
    explicit body size, the heading size cannot be read (non-exempt family), or the cap leaves no room above the recipe:
    nothing declared, nothing grown."""
    family = family_from_path(typ)
    fam = FAMILIES.get(family) if family else None
    if fam is None or doc_body_size(text) is None:
        return None
    recipe = float(fam["page"]["body"].removesuffix("pt"))
    top = min(recipe + BODY_SIZE_ROOM, BODY_SIZE_MAX)
    if family not in MARGIN_HEADING_FAMILIES:
        heading = heading_size(text)
        if heading is None:
            return None             # the ratio cannot be checked (size in em, no section device): no size step
        top = min(top, heading / HEADING_BODY_RATIO)
    return (recipe, top) if top > recipe + 1e-9 else None


@dataclass(frozen=True)
class SizeStep:
    """Outcome of the body-size step: the text to continue from (the input text when no step was taken),
    the size and the fill it gave, and whether that fill already lands in the target window."""
    text: str
    size: float | None
    fill: int | None
    won: bool
    tried: float | None = None   # the largest size probed, kept or not (None: no size was probed)


def _size_phase(typ: str, original: str, target: FillTarget, backend: PdfBackend) -> SizeStep:
    """Step 2 of the fill order: while the page is under `fmin` at the family's neutral rhythm, grow the body size by
    BODY_SIZE_STEP up to body_size_range's largest. Stops at the first size that is in the window (won), that
    overshoots `fmax` or that breaks the page count (the previous size is kept). The neutral base is the file with
    its rhythm brought down to 1.000 when it was stretched above it, so air the file already carries does not
    hide that the page is thin. A page already in range, or over-full, at the base takes no step."""
    base = original
    cur = read_rhythm(original)
    if cur is not None and cur > 1.0:
        base = _with_gap_scale(original, 1.0)
    rng = body_size_range(typ, original)
    size = doc_body_size(original)
    if rng is None or size is None:
        return SizeStep(original, None, None, False)
    ok, fill = _probe_text(typ, base, target.pages, backend)
    if not ok or fill is None or fill >= target.fmin:
        return SizeStep(original, None, None, False)
    best = SizeStep(original, None, None, False)
    tried: float | None = None
    k = 1
    while size + k * BODY_SIZE_STEP <= rng[1] + 1e-9:
        s = round(size + k * BODY_SIZE_STEP, 2)
        text = write_body_size(base, s)
        tried = s
        ok, fill = _probe_text(typ, text, target.pages, backend)
        print("  body size {:g}pt -> {}".format(s, (f"fill {fill}%") if ok else "page count off"))
        if not ok or fill is None or fill > target.fmax:
            break
        best = SizeStep(text, s, fill, fill >= target.fmin, s)
        if best.won:
            break
        k += 1
    return dataclasses.replace(best, tried=tried)


def _rule_above_phase(typ: str, work: str, target: FillTarget, backend: PdfBackend) -> tuple[str, int | None, bool]:
    """Step 3 of the fill order: while the page is still under `fmin` (and the body is at its bound), move the section rule
    from the title's line to above it. Returns (text to continue from, its fill, whether the fill is in the window): `work`
    unchanged when the page is not under `fmin`, the rule cannot move, the page count breaks or the fill overshoots `fmax`."""
    moved = with_rule_above(work)
    if moved is None:
        return work, None, False
    ok, fill = _probe_text(typ, work, target.pages, backend)
    if not ok or fill is None or fill >= target.fmin:
        return work, None, False
    ok, fill = _probe_text(typ, moved, target.pages, backend)
    print("  section rule above the title -> {}".format((f"fill {fill}%") if ok else "page count off"))
    if not ok or fill is None or fill > target.fmax:
        return work, None, False
    return moved, fill, fill >= target.fmin


def _size_note(size: float | None) -> str:
    """The OK-line fragment naming a body size the size step set ('' when it took none)."""
    return "" if size is None else f" / body size {size:g}pt"


def _under_lines(typ: str, target: FillTarget, best_fill: int, tried: float | None, cap: float, allow: str) -> str:
    """The text printed when the page is still under `fmin` after the size and the spacing steps: the missing fact
    first (the agent's job), what the tuner already stretched, then the lowered target it could reach."""
    stretched = "" if tried is None else f"The tuner tried the body size up to {tried:g}pt (the family's own range). "
    lowered = (f"`verify.py --tune {shlex.quote(typ)} {target.pages} {best_fill} {target.fmax}{allow}` "
               f"(never below {LOWERED_FILL_FLOOR}%)") if best_fill >= LOWERED_FILL_FLOOR else (
        f"none: under {LOWERED_FILL_FLOOR}% a fact is missing, or fewer pages")
    return ("      the page is UNDER-FILLED. 1) A fact is missing, not whitespace: add a real one from the "
            "candidate's facts (a bullet with a measurable result, a project, a certification), or ASK the "
            "candidate for it (a project, a course, an award, more detail on a role); never pad or invent. "
            f"2) {stretched}Body size, rhythm and leading were tried as far as their caps allow "
            f"(leading {cap:.2f}em at most); do not widen the range. "
            "3) Only if the facts are exhausted: fewer pages, or lower the target to the fill reachable "
            f"within the caps ({best_fill}%): {lowered}, and say so to the user.")


# PHASE 1 (files with a `#let rhythm = R` line). The family multiplies every pt gap of its section / entry
# code by `rhythm`, so scaling it (with par spacing and list spacing) stretches ALL inter-block gaps
# together, and the vertical hierarchy survives. Leading stays at its designed value; only when the
# rhythm range cannot reach the target does phase 2 (the leading bisection below) take over, at the
# rhythm bound phase 1 hit.
# RHYTHM_LO = 0.91: the list-rhythm family-ratio WARN (ratio = 1/r, LEADING_FAMILY_RATIO_WARN 1.10) is clean
# on all 14 shipped families from r = 0.909 up (measured 2026-11-26). Higher floors only move the compression
# onto leading (worse readability): the group-proximity WARN on keyline-corporate / clause-index still shows
# at r 0.91-0.93, and also when phase 2 lowers leading on the same over-filled content.
RHYTHM_LO, RHYTHM_HI, RHYTHM_STEP = 0.91, 1.30, 0.005


def _outcome(pages: int | None, fill: int | None) -> str:
    return ("not measured" if pages is None else f"{pages} page(s)") + ("" if fill is None else f", fill {fill}%")


@dataclass
class RhythmLog:
    """What the rhythm search probed, kept so that a failed tune can report it without measuring it again."""
    ends: tuple[float, float] = (0.0, 0.0)
    held: dict[float, int | None] = field(default_factory=dict[float, int | None])      # rhythm -> fill, for the probes that held the page count
    jump: tuple[float, float] | None = None                          # (last holding, first failing) rhythm of the final bracket


def _rhythm_report(typ: str, text: str, expected: int, log: RhythmLog, backend: PdfBackend) -> list[str]:
    """What the rhythm search measured, for a tune that ended without reaching the target: pages and fill at both
    ends of the range (a probe that held the page count is reused, the others are measured once), and, when the
    page count changes between two adjacent rhythms, the pair and the page count on the far side. Only measured
    values are stated; the cause of a jump is offered, not asserted."""
    def at(r: float) -> str:
        if r in log.held:
            return _outcome(expected, log.held[r])
        return _outcome(*_measure_text(typ, _with_gap_scale(text, r), backend))

    lines = ["  measured at the two ends of the rhythm range: " + "; ".join(f"rhythm {r:.3f} -> {at(r)}" for r in log.ends)]
    if log.jump is not None:
        pages, _ = _measure_text(typ, _with_gap_scale(text, log.jump[1]), backend)
        if pages is not None and pages != expected:
            lines.append(f"  page count jumps from {expected} to {pages} between rhythm {log.jump[0]:.3f} and "
                         f"{log.jump[1]:.3f} (content moves as a whole); if a block cannot split, shorten it or "
                         "allow it to split")
    return lines


def _rhythm_phase(typ: str, original: str, expected: int, fmax: int,
                  backend: PdfBackend, log: RhythmLog | None = None) -> tuple[float, int | None]:
    """Bisect the rhythm r in [RHYTHM_LO, RHYTHM_HI] (upper bound cut where the par spacing would pass
    SPACING_CAP, never below the current rhythm) for the largest r that holds `expected` pages with fill <= fmax.
    Returns (r, its fill); the fill is None when the floor itself fails the page count or is unmeasured. With
    `log`, what was probed is recorded in it (for _rhythm_report)."""
    par, cur = read_par(original), read_rhythm(original)
    if par is None or not cur or cur <= 0:
        raise ValueError("_rhythm_phase needs a par rule and a rhythm line")
    unit = par[1] / cur                                  # par spacing at rhythm 1
    hi = max(min(RHYTHM_HI, max(SPACING_CAP, par[1]) / unit), cur)    # never below the current rhythm
    lo = min(RHYTHM_LO, cur, hi)                                      # nor the floor above it
    print(f"rhythm phase: searching [{lo:.3f}, {hi:.3f}] with leading fixed at {par[0]:.3f}em")
    log = log if log is not None else RhythmLog()
    log.ends = (lo, hi)
    ok, fill = _probe_text(typ, _with_gap_scale(original, lo), expected, backend)
    if not ok:
        if lo >= cur - 1e-9:
            return cur, None
        # the floor misses the page count (typically too short for it): the rhythm the file already
        # has stays a candidate
        ok, fill = _probe_text(typ, _with_gap_scale(original, cur), expected, backend)
        if not ok:
            return cur, None
        lo = cur
    best, best_fill = lo, fill
    log.held[lo] = fill
    jump: float | None = None                 # the smallest probed rhythm whose page count differs, while it is the upper bound
    while hi - lo > RHYTHM_STEP:
        mid = round((lo + hi) / 2, 3)
        ok, fill = _probe_text(typ, _with_gap_scale(original, mid), expected, backend)
        print("  rhythm {:.3f} -> {}".format(mid, (f"fill {fill}%") if ok else "page count off"))
        if ok and (fill is None or fill <= fmax):
            lo = mid
            log.held[mid] = fill
            if fill is not None:
                best, best_fill = mid, fill
        else:
            hi = mid
            jump = None if ok else mid
            if ok:
                log.held[mid] = fill
    log.jump = None if jump is None else (lo, jump)
    return best, best_fill


@dataclass(frozen=True)
class FillTarget:
    """What --tune aims for: `pages` rendered pages whose last page is filled `fmin`-`fmax` percent."""
    pages: int
    fmin: int
    fmax: int


@dataclass(frozen=True)
class LeadingBounds:
    """The leading search: `lo`..`hi` in em (None = derived from the CV's own leading) and the bisection `step`."""
    lo: float | None = None
    hi: float | None = None
    step: float = 0.005


# Default search bounds [0.80 * l0, max(1.30 * l0, 1.10)] and bisection step 0.005em (~7-8 probes):
# 0.005em changes a 1-page CV's bottom ink row by <0.5% of page height, finer than the 2%-wide fill band.
def _tune(typ: str, target: FillTarget, bounds: LeadingBounds, *,
          allow_placeholders: bool = False) -> tuple[int, str | None]:
    """--tune: bisect `#set par(leading:, spacing:)` in `typ` to the largest rhythm that holds
    `expected` pages, and keep it only if the fill lands in fmin-fmax. Returns (exit code, footer): the
    code is 0 won, 1 no value in range, 2 no par line. With a `#let rhythm` line the rhythm is bisected first
    (leading fixed), the leading only from the rhythm bound that was hit; the footer is the NEXT line the CLI prints last
    on a failure (None when preflight failed). Any failure restores the original file: a
    value that misses the target is worse than the rhythm the family was designed with."""
    expected, fmin, fmax = target.pages, target.fmin, target.fmax
    lo, hi, step = bounds.lo, bounds.hi, bounds.step
    pf = preflight()
    backend = pf.backend
    if not pf.ok:
        return 1, None
    allow = " --allow-placeholders" if allow_placeholders else ""   # carried into the printed follow-up commands
    footer = FOOTER_TUNE
    original = _read(typ)
    cur = read_par(original)
    if cur is None:
        footer = FOOTER_TUNE_NOPAR
        print("FAIL  no `#set par(... leading: Xem, spacing: Yem)` line to tune "
              "— the tuner edits that one declaration and nothing else")
        return 2, footer
    rhy = read_rhythm(original)
    if rhy is not None and rhy <= 0:
        print("FAIL  `#let rhythm = {}` must be positive: the tuner scales every gap by it; "
              "set the family's rhythm (1.000 as shipped) and run it again".format(f"{rhy:g}"))
        return 2, footer
    if rhythm_unparsed(original):
        print("NOTE  the last `#let rhythm` line is not a plain `#let rhythm = <number>`: "
              "tuning leading and spacing only, the rhythm is left alone")
    failure = _original_compile_failure(typ)
    if failure:
        for msg in failure:
            print(f"FAIL  {msg}")
        print("      nothing was tuned: the CV must compile before its spacing can be fitted")
        return 1, None
    try:
        orig_l0, orig_s0 = cur
        grown = _size_phase(typ, original, target, backend)
        size = grown.size
        work = grown.text                      # the text every later phase starts from (`original` unless the size grew)
        if grown.won:
            _write(typ, work)
            print(f"OK    wrote body size {size:g}pt (the family's own range) -> fill {grown.fill}% "
                  f"(target {fmin}-{fmax}%); no spacing stretch added"
                  + (" (the stretched rhythm was reset to 1.000)" if (read_rhythm(original) or 0.0) > 1.0 else ""))
            print(f"      now run the gate itself: verify.py {typ} {expected} {fmin} {fmax}{allow}")
            return 0, footer
        if size is not None:
            cur = read_par(work) or cur
        work, rule_fill, rule_won = _rule_above_phase(typ, work, target, backend)
        rule_note = " / rule above the title" if rule_fill is not None else ""
        if rule_won:
            _write(typ, work)
            print(f"OK    wrote the section rule above the title{_size_note(size)} -> fill {rule_fill}% "
                  f"(target {fmin}-{fmax}%); no spacing stretch added")
            print(f"      now run the gate itself: verify.py {typ} {expected} {fmin} {fmax}{allow}")
            return 0, footer
        r_text = work                         # the text the leading bisection starts from
        best_r: float | None = None
        rlog = RhythmLog()
        if read_rhythm(work) is not None:
            best_r, r_fill = _rhythm_phase(typ, work, expected, fmax, backend, rlog)
            if r_fill is not None and fmin <= r_fill <= fmax:
                _write(typ, _with_gap_scale(work, best_r))
                print(f"OK    wrote rhythm {best_r:.3f} (leading {orig_l0:.3f}em unchanged){_size_note(size)}{rule_note} -> fill {r_fill}% (target {fmin}-{fmax}%)")
                print(f"      now run the gate itself: verify.py {typ} {expected} {fmin} {fmax}{allow}")
                return 0, footer
            r_text = _with_gap_scale(work, best_r)
            print(f"rhythm {best_r:.3f} does not reach the target alone; bisecting leading at that rhythm")
            cur = read_par(r_text)
            if cur is None:
                _write(typ, original)
                return 2, footer
        l0, s0 = cur
        delta = s0 - l0                       # the family's own rhythm, preserved
        lo_arg = lo   # kept to tell, on failure, whether the caller already passed a wide range
        lo = l0 * 0.80 if lo is None else lo
        # The default ceiling is relative, but a family with an already-tight
        # leading gets a range too narrow to ever reach the fill target, so the
        # ceiling never sits below 1.10em (then clamped to the cap below).
        hi = max(l0 * 1.30, 1.10) if hi is None else hi
        hi_arg = hi
        # the cap on leading is the tighter of the two caps once the family's delta is added to
        # the spacing; never below the current leading, so a family already above it is not forced down
        cap = max(min(LEADING_WARN, SPACING_CAP - delta), l0)
        clamped = hi > cap + 1e-9
        if clamped:
            hi = cap
        lo = min(lo, hi)
        print(f"tuning {typ}: leading {l0:.3f}em (spacing {delta:+.3f}em), searching [{lo:.3f}, {hi:.3f}], "
              f"target {expected} pages / fill {fmin}-{fmax}%")
        if clamped:
            print(f"NOTE  upper bound clamped to {cap:.3f}em: the lower of the gate's double-spacing WARN threshold "
                  f"({LEADING_WARN:.2f}em) and the spacing cap ({SPACING_CAP:.2f}em) less this family's spacing offset ({delta:+.3f}em), never below "
                  "the current leading; an under-filled page needs a real fact, not more air")
        ok_lo, fill_lo = _probe(typ, r_text, lo, lo + delta, expected,
                                backend)
        if not ok_lo:
            diag = _rhythm_report(typ, work, expected, rlog, backend) if best_r is not None else []
            _write(typ, original)   # undo the probe
            # the floor failed, so no larger leading can hold the page count either
            print(f"FAIL  even the floor leading {lo:.3f}em does not give {expected} page(s) "
                  f"— either the content is too long for {expected} page(s), or the search range starts "
                  f"too high: try an explicit lower range, e.g. `--tune {typ} {expected} {fmin} {fmax} 0.45 1.0` "
                  "(FILL_MIN FILL_MAX LEAD_LO LEAD_HI)")
            for line in diag:
                print(line)
            return 1, footer
        best, best_fill = lo, fill_lo
        # Fill grows with leading while the page count holds, so the target band is a window
        # of leading values. Bisect on "pages hold AND fill <= fmax": that boundary is the top
        # of the window, so the answer is the largest probe that does not overshoot (also when
        # the page breaks above an fmax-overshooting stretch, where bisecting for the page
        # break alone would step over a narrow window).
        while hi - lo > step:
            mid = (lo + hi) / 2
            ok, fill = _probe(typ, r_text, mid, mid + delta, expected,
                              backend)
            print("  leading {:.3f}em -> {}".format(
                mid, (f"fill {fill}%") if ok else "page count off"))
            if ok and (fill is None or fill <= fmax):
                lo = mid                  # an unmeasured fill still moves the bound...
                if fill is not None:      # ...but never replaces a measured best
                    best, best_fill = mid, fill
            else:
                hi = mid
        won = best_fill is not None and fmin <= best_fill <= fmax
        if not won:
            # A losing value is worse than no value: it silently replaces a rhythm the family was
            # designed with. Put the original back and let the caller decide.
            diag = _rhythm_report(typ, work, expected, rlog, backend) if best_r is not None else []
            _write(typ, original)
            under = best_fill is not None and best_fill < fmin
            print(f"FAIL  best leading {best:.3f}em / spacing {best + delta:.3f}em -> fill {best_fill}% "
                  f"(target {fmin}-{fmax}%); restored the original {orig_l0:.3f}em/{orig_s0:.3f}em")
            for line in diag:
                print(line)
            if under and best_fill is not None:
                footer = FOOTER_TUNE_UNDER
                print(_under_lines(typ, target, best_fill, grown.tried, cap, allow))
            else:
                if lo_arg is not None and lo_arg <= 0.40 and hi_arg >= 1.40:
                    footer = FOOTER_TUNE_WIDE
                print("      no leading in the searched range reaches the target at "
                      f"{expected} page(s). Widen the range by passing the bounds "
                      "positionally after FILL_MAX, e.g.\n"
                      f"        verify.py --tune {typ} {expected} {fmin} {fmax} {max(0.40, l0 * 0.65):.2f} {max(1.40, l0 * 1.60):.2f}{allow}\n"
                      "      or take the space out of the section gap / add real "
                      "content / change the page count (anti-filler clause, "
                      "SKILL.md rule 5).")
            return 1, footer
        _write(typ, _with_rhythm(r_text, best, best + delta))
        print("OK    wrote leading {:.3f}em / spacing {:.3f}em{}{} -> fill {}% "
              "(target {}-{}%)".format(best, best + delta,
                                    "" if best_r is None else f" / rhythm {best_r:.3f}",
                                    _size_note(size) + rule_note,
                                    best_fill, fmin, fmax))
        print(f"      now run the gate itself: verify.py {typ} {expected} {fmin} {fmax}{allow}")
        return 0, footer
    except BaseException:
        # kept broad: restores the file then re-raises, nothing is swallowed (Ctrl-C anywhere after the
        # first probe write, between the phases included, must not leave a half-tuned file behind)
        _write(typ, original)
        raise


class _Terminated(BaseException):
    """Raised by the SIGTERM / SIGHUP handler so the restore path of `_tune` runs (BaseException, like
    KeyboardInterrupt: no `except Exception` in between may swallow it)."""


def tune(typ: str, target: FillTarget, bounds: LeadingBounds | None = None, *,
         allow_placeholders: bool = False) -> tuple[int, str | None]:
    """`_tune` with SIGTERM and SIGHUP (a closed terminal, a `timeout`, a kill) turned into an exception for
    the duration of the call, so the CV is restored as it is on Ctrl-C instead of keeping a probe."""
    def on_signal(signum: int, _frame: object) -> None:
        raise _Terminated(signal.Signals(signum).name)

    saved: list[tuple[signal.Signals, Callable[[int, FrameType | None], object] | int | None]] = []
    try:
        saved.extend((sig, signal.signal(sig, on_signal)) for sig in (signal.SIGTERM, signal.SIGHUP))
    except ValueError:      # not the main thread: no handler can be installed, nothing to restore
        pass
    try:
        return _tune(typ, target, bounds or LeadingBounds(), allow_placeholders=allow_placeholders)
    finally:
        for sig, old in saved:
            signal.signal(sig, old if old is not None else signal.SIG_DFL)
