"""vitae.verify.softhyphen: soft hyphens (U+00AD) in the PDF text layer.

With `hyphenate: true` Typst writes a soft hyphen at each hyphenated line end. `pdftotext` (default mode) re-joins the
word, but `-layout` and the parsers that do not dehyphenate return the fragments ("conversa\\xad" + "tions"), so a keyword
split that way no longer matches. The check reads the extraction as the parser gives it, before any re-joining, and
counts the soft hyphens: no word list, any language.
"""
from __future__ import annotations

import re

from vitae.core.level import Finding, Level

SOFT_HYPHEN = "\u00ad"
MAX_EXAMPLES = 3


def check_soft_hyphens(text: str) -> list[Finding]:
    """FAIL with the count, up to three fragments, the cause and the fix when `text` holds U+00AD; else one OK line."""
    count = text.count(SOFT_HYPHEN)
    if not count:
        return [(Level.OK, "soft hyphens: none in the PDF text layer (hyphenation off)")]
    seen: list[str] = []
    for frag in re.findall(rf"\S*{SOFT_HYPHEN}\S*", text):
        shown = frag.replace(SOFT_HYPHEN, "\\xad")
        if shown not in seen:
            seen.append(shown)
    sample = ", ".join(f'"{f}"' for f in seen[:MAX_EXAMPLES])
    return [(Level.FAIL, f"soft hyphens: {count} in the PDF text layer ({sample}) — cause: hyphenation is on: parsers that "
                         "don't dehyphenate split these words; fix: set `hyphenate: false` in `#set text(...)`")]
