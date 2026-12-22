"""The broken-link gate: a URL or email cut at one of its own hyphens at a line end.

`pdftotext` (and every parser that dehyphenates) joins the two lines and DROPS the hyphen, so the extracted link is
wrong. The text no longer shows it, so the gate reads positioned words: poppler gives the two halves as two words,
the first ending in "-"; pdfium joins them itself and marks the cut with U+FFFE (or U+0002).
"""
from __future__ import annotations

import re

from vitae.core.base import WordBox
from vitae.core.context import VerifyContext
from vitae.core.level import Finding, Level
from vitae.verify.pdf import BboxPages, bbox_pages

_JOINT = "\ufffe\x02"
_EDGES = "()[]{}<>«»\"'“”‘’,;:!?|•·"
# a bare domain is taken for one only with a common ending: "Vue.js/Nuxt-ready" and "U.S.-based" are words
_TLD = ("com|org|net|io|dev|app|ca|fr|me|ai|co|uk|de|ch|be|edu|gov|info|tech|xyz|eu|us|es|it|nl|pt|jp|in|au|nz|br|mx|"
        "se|no|dk|fi|pl|cz|at|ie|qc|site|online|design|studio|page|blog")
_LINK_RE = re.compile(
    r"(?:https?://|www\.)\S+"                                        # a written-out URL
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}"                   # an email
    rf"|(?:[A-Za-z0-9-]+\.)+(?:{_TLD})(?:/\S*)?",                     # a bare domain, with or without a path
)


_LABEL_RE = re.compile(r"[^\W\d_]+:(?!//)")   # a label or scheme set against the address: "LinkedIn:", "mailto:"


def _address(token: str) -> str:
    """The token without the punctuation around it and without a label glued before it."""
    bare = token.strip(_EDGES)
    label = _LABEL_RE.match(bare)
    return bare[label.end() if label else 0:].rstrip("./")


def _continues(word: WordBox, nxt: WordBox) -> bool:
    """`nxt` starts the line right under `word`: lower by at least half a line, no further than one line below, and
    starting before `word` ends (further right is another column; centred and right-aligned lines start anywhere before)."""
    (_, y0, x1, y1), (nx0, ny0, _, ny1) = word[0], nxt[0]
    height = min(y1 - y0, ny1 - ny0)
    return y0 + 0.5 * height <= ny0 <= y1 + height and nx0 < x1


def broken_links(pages: BboxPages) -> list[str]:
    """The links, each as written (hyphens kept), that a line end cuts at one of their hyphens, in page order."""
    found: list[str] = []
    for _, _, words in pages:
        heights = sorted(box[3] - box[1] for box, _ in words)
        # a word pdfium joined spans its two lines; far taller than a line, the two halves are not a wrap
        limit = 3 * heights[(len(heights) - 1) // 2] if heights else 0.0
        i = 0
        while i < len(words):
            box, text = words[i]
            cut = any(c in text for c in _JOINT) and box[3] - box[1] <= limit
            token = text.translate({ord(c): "-" for c in _JOINT})
            while token.endswith("-") and i + 1 < len(words) and _continues((box, token), words[i + 1]):
                i += 1
                box, text = words[i]
                cut = True
                token += text.translate({ord(c): "-" for c in _JOINT})
            address = _address(token)
            if cut and _LINK_RE.fullmatch(address):
                found.append(address)
            i += 1
    return found


def check_broken_link(ctx: VerifyContext) -> list[Finding]:
    """FAIL per link cut at a line end; silent when there is none."""
    pages = bbox_pages(ctx.pdf)
    if pages is None:
        return [(Level.WARN, "broken link not checked: needs word positions (poppler pdftotext or pypdfium2)")]
    return [(Level.FAIL, f'link cut at a line end: "{link}" wraps at its own hyphen, which text extraction drops, so the '
                         "extracted address is wrong — shorten it (for example without a tracking suffix) or give it "
                         "its own full-width row")
            for link in broken_links(pages)]
