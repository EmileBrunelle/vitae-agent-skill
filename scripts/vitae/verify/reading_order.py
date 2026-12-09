"""Reading-order gate: every section must come out contiguous in pdftotext's default mode.

A text sidebar (or any multi-column body) is re-sorted geometrically by poppler: side items land inside the experience
section, a heading lands inside the first job. The content-stream order (`pdftotext -raw`) is the order the document was
written in, one section after another; the default order is what an ATS using the same sort reads. The check compares
the two without any word list: each line of a section in the raw order, unique in the document, must sit between its
section's heading and the next section's heading in the default order, and the headings must keep their order.
Lines before the first heading (the header block) belong to no section and are not judged.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from vitae.core import proc

MIN_MISPLACED = 2   # one stray line can be an extractor quirk of a wrapped line; two is a re-sorted column


@dataclass(frozen=True)
class ReadingOrder:
    """The measured defect: `moved` section lines read outside their section, `swapped` headings out of order."""
    moved: list[tuple[str, str]]   # (section title, line) in default-mode order
    swapped: list[str]             # titles whose default position breaks the raw order


def raw_text(pdf: str) -> str:
    """The content-stream-order extraction of `pdf` (poppler)."""
    return proc.run(["pdftotext", "-raw", pdf, "-"], proc.POPPLER_S).stdout


def _lines(txt: str) -> list[str]:
    """Each line with its whitespace removed and casefolded: letterspaced or re-spaced text still compares equal."""
    return ["".join(ln.split()).casefold() for ln in txt.replace("\f", "\n").split("\n")]


def _squash(title: str) -> str:
    return "".join(title.split()).casefold()


def _is_heading(lines: Sequence[str], i: int, head: str) -> bool:
    """Line `i` is the heading `head`: the title alone, behind a number or marker (no letter before it: "2.1 Skills"),
    or split over this line and the next ("[Field]" / "Experience")."""
    for text in (lines[i], lines[i] + lines[i + 1] if i + 1 < len(lines) else ""):
        if text.endswith(head) and not any(c.isalpha() for c in text[:len(text) - len(head)]):
            return True
    return False


def _heading_row(lines: Sequence[str], head: str, start: int = 0) -> int | None:
    return next((i for i in range(start, len(lines)) if _is_heading(lines, i, head)), None)


def _heading_rows(lines: Sequence[str], heads: Sequence[str]) -> list[int | None]:
    """Row of each heading, searched in order from the previous heading on (None: not found)."""
    rows: list[int | None] = []
    start = 0
    for h in heads:
        hit = _heading_row(lines, h, start)
        rows.append(hit)
        if hit is not None:
            start = hit + 1
    return rows


def measure(raw: str, default: str, titles: Sequence[str]) -> ReadingOrder | None:
    """None when the sections cannot be located in both extractions (titles drawn as graphics, or merged with other
    text: other gates report those); else the defect found (empty when every section is contiguous)."""
    rl, dl = _lines(raw), _lines(default)
    heads = [_squash(t) for t in titles]
    rrows = _heading_rows(rl, heads)
    drows = [_heading_row(dl, h) for h in heads]
    if len(titles) < 2 or None in rrows or None in drows:
        return None
    raw_at = [r for r in rrows if r is not None]
    def_at = [r for r in drows if r is not None]
    counts = Counter(rl)
    swapped = [t for t, a, b in zip(titles[1:], def_at, def_at[1:], strict=False) if b < a]
    moved: list[tuple[str, str]] = []
    bounds = [*raw_at, len(rl)]
    for k, title in enumerate(titles):
        # the section's own lines: unique in the document, not part of a heading (which may span two lines)
        section = {ln for ln in rl[bounds[k] + 1:bounds[k + 1]]
                   if ln and counts[ln] == 1 and not any(ln in h for h in heads)}
        hi = def_at[k + 1] if k + 1 < len(titles) else len(dl)
        moved += [(title, ln) for i, ln in enumerate(dl) if ln in section and not def_at[k] < i < hi]
    return ReadingOrder(sorted(set(moved), key=lambda m: dl.index(m[1])), swapped)


def check_reading_order(raw: str, default: str, titles: Sequence[str]) -> str | None:
    """The FAIL message, or None when the sections are contiguous (or cannot be located)."""
    got = measure(raw, default, titles)
    if got is None or (len(got.moved) < MIN_MISPLACED and not got.swapped):
        return None
    sample = "; ".join(f'"{ln[:40]}" ({t})' for t, ln in got.moved[:3])
    parts = []
    if got.moved:
        parts.append(f"{len(got.moved)} line(s) read outside their own section in pdftotext's default mode ({sample})")
    if got.swapped:
        parts.append("section headings out of order (" + ", ".join(got.swapped) + ")")
    return ("reading order: " + " and ".join(parts) + " — cause: a multi-column text layout (sidebar, side rail) that "
            "extractors re-sort geometrically; fix: one column, side content as a section of its own (references/ats.md)")
