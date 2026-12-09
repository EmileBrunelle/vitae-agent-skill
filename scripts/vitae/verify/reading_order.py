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
from dataclasses import dataclass

from vitae.core import proc

MIN_MISPLACED = 2   # one stray line can be an extractor quirk of a wrapped line; two is a re-sorted column
MIN_LAYOUT_LINE = 8   # shorter lines are found by chance inside a -layout row


@dataclass(frozen=True)
class ReadingOrder:
    """The measured defect of one extraction: `moved` section lines read outside their section (section title, the
    line as extracted), `swapped` headings out of order; `judged` is how many sections could be located in both
    extractions, `unlocated` the titles that could not."""
    moved: list[tuple[str, str]]
    swapped: list[str]
    judged: int
    unlocated: list[str]


def raw_text(pdf: str) -> str:
    """The content-stream-order extraction of `pdf` (poppler)."""
    return proc.run(["pdftotext", "-raw", pdf, "-"], proc.POPPLER_S).stdout


def layout_text(pdf: str) -> str:
    """The physical-layout extraction of `pdf` (poppler `-layout`: columns side by side on one row)."""
    return proc.run(["pdftotext", "-layout", pdf, "-"], proc.POPPLER_S).stdout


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
    moved: list[tuple[str, str]] = []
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
            if at and not any(lo < i < hi for i in at):
                moved.append((titles[k], tr[at[0]].original))
    return ReadingOrder(sorted(set(moved), key=lambda m: m[1]), swapped, len(judged), unlocated)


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
