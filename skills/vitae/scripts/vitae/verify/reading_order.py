"""Reading-order gate: every section must come out contiguous in pdftotext, in default mode AND in `-layout` mode.

A text sidebar (or any multi-column body, or a heading hung beside its body) is re-sorted geometrically by poppler: side
items land inside the experience section, a heading lands after its first line. The content-stream order (`pdftotext
-raw`) is the order the document was written in, one section after another; the other two modes are what an ATS using
the same sort reads. The check compares each of them with the raw one, without any word list: each line of a section in
the raw order, unique in the document, must sit between its section's heading and the next section's heading, and the
headings must keep their order. Lines before the first heading (the header block) belong to no section and are not
judged. `-layout` rows may hold several columns: a line is looked for inside the row (lines of 8 characters or more) and
a heading is a cell of the row (cells are cut at runs of 2 spaces).
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from vitae.verify.pdf import poppler_text

MIN_MISPLACED = 2   # one stray line can be an extractor quirk of a wrapped line; two is a re-sorted column
MIN_LAYOUT_LINE = 8   # shorter lines are found by chance inside a -layout row


@dataclass(frozen=True)
class ReadingOrder:
    """The measured defect of one extraction: `moved` section lines read outside their section (section title, the
    line as extracted), `swapped` headings out of order; `judged` is how many sections could be located in both
    extractions, `unlocated` the titles that could not. `landed` names, for each moved line (same order), the heading it
    reads under in this extraction (empty before the first heading); informative, not part of the comparison.
    `split` lists (section, piece, heading it reads under) for a line cut into pieces on rows of their own whose piece
    reads outside the section (see `_pieces`): never a FAIL, a WARN naming the cause (`reading_order_warning`)."""
    moved: list[tuple[str, str]]
    swapped: list[str]
    judged: int
    unlocated: list[str]
    landed: list[str] = field(default_factory=list[str], compare=False)
    split: list[tuple[str, str, str]] = field(default_factory=list[tuple[str, str, str]], compare=False)


def raw_text(pdf: str) -> str:
    """The content-stream-order extraction of `pdf` (poppler)."""
    return poppler_text(pdf, "-raw")


def layout_text(pdf: str) -> str:
    """The physical-layout extraction of `pdf` (poppler `-layout`: columns side by side on one row)."""
    return poppler_text(pdf, "-layout")


def _squash(text: str) -> str:
    """Whitespace removed and casefolded: letterspaced or re-spaced text still compares equal."""
    return "".join(text.split()).casefold()


@dataclass(frozen=True)
class _Row:
    original: str       # the line as extracted, whitespace collapsed
    full: str           # squashed
    cells: list[str]    # squashed pieces cut at runs of 2 spaces (one piece for a default / raw line)


def _rows(txt: str, cells: bool) -> list[_Row]:
    out = []
    for ln in txt.replace("\f", "\n").split("\n"):
        pieces = [p for p in re.split(r" {2,}", ln.strip()) if p] if cells else [ln]
        out.append(_Row(" ".join(ln.split()), _squash(ln), [_squash(p) for p in pieces]))
    return out


def _is_heading(rows: Sequence[_Row], i: int, head: str) -> bool:
    """Row `i` holds the heading `head`: as a cell alone, behind a number or marker (no letter before it: "2.1 Skills"),
    or split over this row's last cell and the next row's first ("[Field]" / "Experience")."""
    texts = list(rows[i].cells)
    if i + 1 < len(rows) and rows[i].cells and rows[i + 1].cells:
        texts.append(rows[i].cells[-1] + rows[i + 1].cells[0])
    return any(t.endswith(head) and not any(c.isalpha() for c in t[:len(t) - len(head)]) for t in texts)


def _heading_row(rows: Sequence[_Row], head: str, start: int = 0) -> int | None:
    """First row from `start` where the heading stands alone; failing that, the first row with a cell that STARTS with
    it (a title level with the first body line comes out as the start of that line in the content-stream order)."""
    alone = next((i for i in range(start, len(rows)) if _is_heading(rows, i, head)), None)
    if alone is not None:
        return alone
    return next((i for i in range(start, len(rows)) if any(c.startswith(head) for c in rows[i].cells)), None)


def _raw_rows(rows: Sequence[_Row], heads: Sequence[str]) -> list[int | None]:
    """Row of each heading in the raw order, searched in title order from the previous heading on (None: not found)."""
    found: list[int | None] = []
    start = 0
    for h in heads:
        hit = _heading_row(rows, h, start)
        found.append(hit)
        if hit is not None:
            start = hit + 1
    return found


def _pieces(ln: str, tr: Sequence[_Row]) -> list[int]:
    """Rows of `tr` that, read one after the other, spell the squashed line `ln`: the line as a geometric extractor
    cuts it at a wide glyph-less gap into pieces on rows of their own. Each piece is a row that occurs once in `tr`;
    the longest one that continues `ln` is taken. Empty when no such cover exists or the line is one piece."""
    by_len = sorted((i for i, t in enumerate(tr) if t.full and t.full in ln), key=lambda i: -len(tr[i].full))
    cover: list[int] = []
    pos = 0
    while pos < len(ln):
        nxt = next((i for i in by_len if ln.startswith(tr[i].full, pos) and sum(t.full == tr[i].full for t in tr) == 1), None)
        if nxt is None:
            return []
        cover.append(nxt)
        pos += len(tr[nxt].full)
    return cover if len(cover) > 1 else []


def measure(raw: str, text: str, titles: Sequence[str], layout: bool = False) -> ReadingOrder:
    """The defect of `text` (default or `-layout` extraction) against the raw order; empty when every section located
    in both is contiguous. A section whose heading is not found as its own line in either is not judged."""
    rr, tr = _rows(raw, False), _rows(text, layout)
    heads = [_squash(t) for t in titles]
    raw_at, text_at = _raw_rows(rr, heads), [_heading_row(tr, h) for h in heads]
    judged = [k for k in range(len(titles)) if raw_at[k] is not None and text_at[k] is not None]
    unlocated = [titles[k] for k in range(len(titles)) if k not in judged]
    counts = Counter(r.full for r in rr)
    ends = sorted(r for r in raw_at if r is not None)
    swapped: list[str] = []
    moved: list[tuple[str, str, str]] = []
    split: list[tuple[str, str, str]] = []
    for pos, k in enumerate(judged):
        start = raw_at[k]
        lo = text_at[k]
        assert start is not None and lo is not None
        if pos:
            prev = text_at[judged[pos - 1]]
            if prev is not None and lo < prev:
                swapped.append(titles[k])
        end = next((r for r in ends if r > start), len(rr))
        hi = next((text_at[j] for j in judged[pos + 1:] if text_at[j] is not None), len(tr))
        assert hi is not None
        for r in rr[start + 1:end]:
            ln = r.full
            if not ln or counts[ln] != 1 or any(ln in h for h in heads) or (layout and len(ln) < MIN_LAYOUT_LINE):
                continue
            at = [i for i, t in enumerate(tr) if (ln in t.full if layout else ln == t.full)]
            cut = not at and not layout   # the line is not a row of its own: look for it cut in pieces
            if cut:
                at = [i for i in _pieces(ln, tr) if not lo < i < hi][:1]
            if at and not any(lo < i < hi for i in at):
                above = [(text_at[j], titles[j]) for j in judged if (text_at[j] or 0) < at[0]]
                (split if cut else moved).append((titles[k], tr[at[0]].original, max(above)[1] if above else ""))
    uniq = sorted(set(moved), key=lambda m: m[1])
    return ReadingOrder([(t, ln) for t, ln, _ in uniq], swapped, len(judged), unlocated, [h for _, _, h in uniq],
                        sorted(set(split), key=lambda m: m[1]))


def reading_order_warning(got: ReadingOrder, mode: str) -> str | None:
    """The WARN for a line cut into pieces on rows of their own, one piece read outside its section (`got.split`): it
    names the piece, the heading it lands under, the cause and the fix; None when there is none. A single MOVED line
    (found whole as a row elsewhere) stays silent: it is below MIN_MISPLACED, an extractor quirk, not a cut line."""
    if not got.split:
        return None
    title, ln, under = got.split[0]
    where = f'under "{under}"' if under else "before the first heading"
    n = len(got.split)
    count = "1 line cut in pieces reads partly outside its own section" if n == 1 else f"{n} lines cut in pieces read partly outside their own section"
    more = f" (and {n - 1} more)" if n > 1 else ""
    return (f"reading order: {count} in pdftotext's {mode} mode "
            f'("{ln[:50]}" belongs to {title} but reads {where}){more} — cause: a wide gap on one baseline splits the line '
            "for geometric extractors — a drawn separator or large space between items, or a side column aligned with it; "
            "fix: put a real text separator (· or •) between items of one line; for a column layout, keep the column's "
            "lines off the main text's baselines or use one column (references/ats.md)")


def reading_order_defect(got: ReadingOrder, mode: str) -> str | None:
    """The FAIL message for one extraction mode, or None when its sections are contiguous."""
    if len(got.moved) < MIN_MISPLACED and not got.swapped:
        return None
    parts = []
    if got.moved:
        sample = "; ".join(f'"{ln[:50]}" ({t})' for t, ln in got.moved[:3])
        parts.append(f"{len(got.moved)} line(s) read outside their own section in pdftotext's {mode} mode ({sample})")
    if got.swapped:
        parts.append(f"section headings out of order in {mode} mode (" + ", ".join(got.swapped) + ")")
    return ("reading order: " + " and ".join(parts) + " — cause: a multi-column text layout (sidebar, side rail) or a "
            "heading hung beside its body, re-sorted geometrically by extractors; fix: one column, each title above its "
            "body, side content as a section of its own (references/ats.md)")
