"""vitae.verify.softhyphen: soft hyphens (U+00AD) in the PDF text layer.

With `hyphenate: true` Typst writes a soft hyphen at each hyphenated line end. `pdftotext` (default mode) re-joins the
word, but `-layout` and the parsers that do not dehyphenate return the fragments ("conversa\\xad" + "tions"), so a keyword
split that way no longer matches. The check reads the extraction as the parser gives it, before any re-joining, and
counts the soft hyphens: no word list, any language. pdfium returns the same line-end mark as U+FFFE, counted too.
"""
from __future__ import annotations

import re

from vitae.core.level import Finding, Level
from vitae.core.typst_source import strip_typst_comments

SOFT_HYPHEN = "\u00ad"
PDFIUM_HYPHEN = "\ufffe"   # what pypdfium2 returns at a hyphenated line end (pdfium's hyphen marker; a Unicode noncharacter)
MARKERS = (SOFT_HYPHEN, PDFIUM_HYPHEN)
MAX_EXAMPLES = 3
_FRAGMENT = re.compile(r"\S*[\u00ad\ufffe]\S*")
_SOURCE_SHY = re.compile(r"sym\.(?:shy|hyph\.soft)|-\?|\u00ad|\\u\{0*ad\}", re.IGNORECASE)


def source_has_soft_hyphens(src: str) -> bool:
    """True when the Typst source (comments stripped) writes a soft hyphen itself: `-?`, `sym.hyph.soft`, `\\u{ad}` or a literal U+00AD (a hint: not parsed, so a `-?` in a string still counts)."""
    return _SOURCE_SHY.search(strip_typst_comments(src)) is not None


def check_soft_hyphens(text: str, src: str = "") -> list[Finding]:
    """FAIL with the count, up to three fragments, the cause and the fix when `text` holds a soft hyphen (U+00AD, or
    pdfium's U+FFFE); else one OK line. `src` is the CV's Typst source: when it writes soft hyphens itself the cause
    names them, otherwise it is `hyphenate: true`."""
    count = sum(text.count(m) for m in MARKERS)
    if not count:
        return [(Level.OK, "soft hyphens: none in the PDF text layer")]
    seen: list[str] = []
    for frag in _FRAGMENT.findall(text):
        shown = frag.replace(SOFT_HYPHEN, "\\xad").replace(PDFIUM_HYPHEN, "\\xad")
        if shown not in seen:
            seen.append(shown)
    sample = ", ".join(f'"{f}"' for f in seen[:MAX_EXAMPLES])
    written = "`-?`, `sym.hyph.soft`, `\\u{ad}`, U+00AD"
    if source_has_soft_hyphens(src):
        why = (f"cause: the source seems to write soft hyphens itself ({written}); parsers that don't dehyphenate split these "
               f"words; fix: remove them from the source or its included files; if `hyphenate: true` is set, set it to "
               f"`hyphenate: false` in `#set text(...)`")
    else:
        why = ("cause: hyphenation is on: parsers that don't dehyphenate split these words; fix: set `hyphenate: false` in "
               f"`#set text(...)`, or remove soft hyphens ({written}) written in the source or its included files")
    return [(Level.FAIL, f"soft hyphens: {count} in the PDF text layer ({sample}) — {why}")]
