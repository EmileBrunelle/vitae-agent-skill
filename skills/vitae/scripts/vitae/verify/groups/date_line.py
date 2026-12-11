"""Entry date line: an inline date sits on the head's row or on the FIRST line under the head, never at the end of a
wrapped meta line (the date then drops out of alignment with the other entries). Measured from positions."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from vitae.core.base import HeadMark, Mark, WordBox
from vitae.core.env import pdf_backend
from vitae.verify.groups.dates import (
    ENTRY_MARKS,
    date_word_indices,
    entry_records,
    first_word,
    inline_column_edge,
    y_center,
)
from vitae.verify.groups.query import gnorm, typst_query
from vitae.verify.pdf import boxes_unavailable, word_boxes

ROW_TOL = 2.0  # pt: the date is "on" a line when its centre is within this of the line's centre
LINE_TOL = 3.0  # pt: words whose centres differ by at most this belong to one text line

_ACTION = "shorten the note, move it to a bullet, or put the date on its own line (date-inline: false)"


@dataclass(frozen=True, slots=True)
class _Row:
    """Where the date's line falls among the lines under the head: `index` (0 = first line under the head) and
    `off` (pt from the nearest text line, None when the date has a line of its own)."""

    index: int
    off: float | None


def _head_line_centre(pw: Sequence[WordBox], hi: int, text: str) -> tuple[float, bool]:
    """(centre of the head's LAST line, whether the whole head was matched). The head's text and the PDF words are
    compared as whitespace-free character streams from the head's first word, so a hyphenated wrap ("Biosci-" /
    "ences") or text pdftotext returns in line-sized chunks (unspaced CJK) still matches. A role that wraps keeps its
    date on the first line under the whole head; when the stream breaks before the head's end, the head's last line
    is unknown and the flag is False."""
    target = "".join(gnorm(t) for t in text.split())
    got = ""
    last = hi
    for j in range(hi, len(pw)):
        if got == target:
            break
        g = gnorm(pw[j][1])
        if not g:
            continue  # a bare punctuation word (an en dash, a bullet) carries no characters of the head
        rest = target[len(got) :]
        if rest.startswith(g):
            got += g
            last = j
        elif g.startswith(rest):
            got = target  # a chunk running past the head's end on the same line
            last = j
        else:
            break
    return y_center(pw[last]), bool(target) and got == target


def _line_refs(centres: list[float]) -> list[float]:
    """Mean centre of each text line, from the words' centres."""
    lines: list[list[float]] = []
    for c in sorted(centres):
        if lines and c - lines[-1][0] <= LINE_TOL:
            lines[-1].append(c)
        else:
            lines.append([c])
    return [sum(ln) / len(ln) for ln in lines]


def _date_row(refs: list[float], dl: float) -> _Row | None:
    """The date's row among the text lines `refs` under the head, None when its offset to the nearest line is
    ambiguous (more than ROW_TOL, at most LINE_TOL: neither on that line nor clearly on one of its own)."""
    near = min(range(len(refs)), key=lambda i: abs(refs[i] - dl), default=None)
    if near is not None and abs(refs[near] - dl) <= ROW_TOL:
        return _Row(near, abs(refs[near] - dl))
    if near is not None and abs(refs[near] - dl) <= LINE_TOL:
        return None
    return _Row(sum(1 for r in refs if r < dl), None)


def _check_entry(h: HeadMark, d: HeadMark, pw: list[WordBox], warn: Callable[[str], object]) -> tuple[bool, str | None]:
    """(measured, FAIL message or None) for one dated entry with an inline date."""
    name = f'entry "{(h.get("text") or "")[:40]}"'
    d_end = d["y"] + 4 * max(d.get("h", 0), 6)
    di = date_word_indices(pw, h, d, d_end)
    hi = first_word(pw, h["x"], h["y"], d_end)
    if not di or hi is None:
        warn(f"{name}: {'date' if not di else 'head'} words not found at the marker position")
        return False, None
    hc, matched = _head_line_centre(pw, hi, h.get("text") or "")
    if not matched:
        warn(f"{name}: head not fully matched in the PDF text, date line not measured")
        return False, None
    dl = sum(y_center(pw[i]) for i in di) / len(di)
    edge = inline_column_edge(pw, di, h, d, dl, d["x"] + d.get("w", 0) + 1.5)
    refs = _line_refs(
        [
            y_center(w)
            for i, w in enumerate(pw)
            if i not in di and h["x"] - 1.5 <= w[0][0] < edge and hc + LINE_TOL < y_center(w) <= dl + LINE_TOL
        ]
    )
    row = _date_row(refs, dl)
    if row is None:
        near = min(abs(r - dl) for r in refs)
        warn(
            f"{name}: the date sits {near:.1f}pt off the nearest line under the head "
            f"(between {ROW_TOL:.0f} and {LINE_TOL:.0f}pt): neither clearly on it nor on a line of its own, "
            "date line not measured"
        )
        return False, None
    if row.index == 0:
        return True, None
    n = row.index + 1
    if row.off is None:
        return True, (
            f"{_ACTION} — measured: the date of {name} sits alone on a line {n} lines below the "
            "head's last line, not on the first line under the head"
        )
    return True, (
        f'{_ACTION} — measured: meta line of "{(h.get("text") or "")[:40]}" wraps to {n} lines; '
        f"the date ends line {n}, no longer on the row under the head like the other entries"
    )


def check_date_line(
    typ: str,
    pdf: str,
    marks: list[Mark] | None = None,
    root: str | None = None,
    warns: list[str] | None = None,
    words: list[list[WordBox]] | None = None,
    stats: dict[str, int] | None = None,
) -> list[str]:
    """FAIL messages: the inline date of a dated entry (date after the role or in the meta line) must sit on the
    head's row or on the FIRST line under the head, within 2pt; a meta line wrapped to a second line before the date
    fails; an offset of 2 to 3pt or a head that cannot be matched is a note. `warns` collects "not measured" notes (an entry that could not be located is a note, never a FAIL);
    `stats` receives `measured` / `unmeasured` counts. Date places other than inline (right-flushed, gutter) are
    not concerned."""
    marks = typst_query(typ, ENTRY_MARKS, root) if marks is None else marks
    out: list[str] = []
    warn: Callable[[str], object] = (warns.append) if warns is not None else (lambda m: None)
    st = stats if stats is not None else {}
    st.update(measured=0, unmeasured=0)
    recs = [
        r
        for r in entry_records(marks)
        if r.head.get("dated") and r.date is not None and r.date.get("inline") and r.date["x"] >= r.head["x"] - 1.5
    ]
    if not recs:
        return out
    words = word_boxes(pdf, with_text=True) if words is None else words
    if words is None:
        warn(
            "pdftotext unavailable (word positions needed)"
            if pdf_backend() != "pdfium"
            else f"word positions needed, {boxes_unavailable(pdf)}"
        )
        return out
    for r in recs:
        d = r.date
        if d is None:
            continue
        pg = r.head.get("page") or 1
        if d.get("page") != pg or not 0 < pg <= len(words):
            warn(f'entry "{(r.head.get("text") or "")[:40]}": page {pg} not measurable')
            st["unmeasured"] += 1
            continue
        measured, fail = _check_entry(r.head, d, words[pg - 1], warn)
        st["measured" if measured else "unmeasured"] += 1
        if fail is not None:
            out.append(fail)
    return out
