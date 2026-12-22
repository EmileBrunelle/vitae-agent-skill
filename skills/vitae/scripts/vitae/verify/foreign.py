"""vitae.verify.foreign: the gates `verify.py --pdf-gates` runs on a PDF vitae did not build (no .typ, no lib marks).

Only what the PDF says on its own: the extraction is empty, letterspaced, holds soft hyphens or a placeholder, a date
stands alone at a page foot, a link is cut at a line end, text is invisible. Measured on Word-like, LaTeX-like and two-column PDFs (clean: no FAIL)
and on one with planted defects (all caught). Left out, with the reason:
- no-split, reading-order, native-headings, facts-coverage, summary-figures, expected-past: they read the source's section
  marks, facts or review record (no-split FAILed every clean PDF for want of them);
- bullet-chars: every PDF exports its list markers as "•", so it fired on every clean PDF.
The orphaned date is a WARN here (a last line such as "Graduated 2016" is legitimate), and so is the cut link (a foreign
layout gives less to judge it by); the others keep their level.
"""
from __future__ import annotations

from vitae.core.context import VerifyContext
from vitae.core.level import Finding, Level
from vitae.verify.gates import GATES
from vitae.verify.registry import FnGate

PDF_GATES_NOTE = ("INFO  --pdf-gates: PDF text checks only, no source: section, reading-order, fact and layout-mark gates "
                  "are not run, so an absent FAIL is not a verdict on the whole CV")
_PYPDF = " — pypdf extraction is indicative; confirm with pdftotext before believing it"
_BY_NAME = {g.name: g for g in GATES}


def _retold(name: str, *, warn: bool = False, cause: str | None = None) -> FnGate:
    """The gate `name`, with its FAIL lowered to WARN (`warn`) and its vitae-source advice replaced by `cause`."""
    base = _BY_NAME[name]

    def run(ctx: VerifyContext) -> list[Finding]:
        out: list[Finding] = []
        for lvl, text in base.run(ctx):
            msg = text.partition(" — ")[0] + " — " + cause + (_PYPDF if _PYPDF in text else "") if cause and lvl != Level.OK else text
            out.append((Level.WARN if warn and lvl == Level.FAIL else lvl, msg))
        return out

    return FnGate(name, run, base.when)


PDF_GATES: tuple[FnGate, ...] = (
    _BY_NAME["extraction-empty"],
    _BY_NAME["letterspacing"],
    _retold("orphaned-date", warn=True, cause="a date alone at the foot of a page is read by an ATS as belonging to no entry; "
                                              "keep it with its entry, or ignore this if the line is not a date"),
    _retold("soft-hyphens", cause="the PDF was written with automatic hyphenation; parsers that don't dehyphenate split these "
                                  "words; fix: turn hyphenation off in the editor and export again"),
    _BY_NAME["placeholders"],
    _retold("broken-link", warn=True),
    _BY_NAME["hidden-text"],
)
