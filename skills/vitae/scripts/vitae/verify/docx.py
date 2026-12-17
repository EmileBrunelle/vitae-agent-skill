"""vitae.verify.docx: `verify.py --docx-gates cv.docx`, the objective checks on a Word file vitae did not build.

Stdlib only (zipfile + ElementTree). The file is untrusted: the compressed size is capped by the caller (limits), the
uncompressed sum and each part read here are capped below, a DOCTYPE is refused (OOXML never has one), and every
failure is a DocxError, one clean line. Two kinds of lines:
- the text gates `--pdf-gates` runs (reused from foreign.py, not copied) on the body text read from word/document.xml;
- structural facts (tables, text boxes, header/footer text, columns, images, fonts), each with where it is. They are
  facts about the file, never a measured ATS failure: WARN or INFO only, citing references/ats.md where it states the rule.
Page count and fill need a rendering and are reported as not checked.
"""
from __future__ import annotations

import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from vitae.core.context import VerifyContext
from vitae.core.level import Finding, Level
from vitae.verify.docx_xml import (
    MAX_PARTS,
    MAX_UNCOMPRESSED,
    MC,
    SKIP_BODY,
    ZIP_ERRORS,
    DocxError,
    W,
    first_text,
    gist,
    int_attr,
    outer,
    para,
    read_part,
    targets,
    text_of,
    via,
    walk,
)
from vitae.verify.foreign import _BY_NAME, _retold
from vitae.verify.registry import FnGate

_HEADER_FOOTER = re.compile(r"word/(?:header|footer)\d*\.xml")
_CONTACT = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+\.[\w.-]+|https?://\S+|www\.\S+|(?:linkedin|github)\.com\S*")
_PHONE = re.compile(r"(?<!\d)\+?\d[\d ().-]{7,}\d(?!\d)")
_DATE = r"(?:\d{1,2}[./-]\d{1,2}[./-])?(?:19|20)\d{2}(?:[./-]\d{1,2}[./-]\d{1,2})?"
_DATES = re.compile(rf"{_DATE}(?:\s*[-–/]\s*{_DATE})*")     # a date, or a range of dates: not a phone number
PHONE_MIN_DIGITS = 9
# no-break and thin spaces (French phone numbers), then the dash family, read as the ASCII characters the regexes know
_PUNCT = {**dict.fromkeys(map(ord, "\u00a0\u202f\u2007\u2009"), " "), **dict.fromkeys([*range(0x2010, 0x2014), 0x2212], "-")}
_SCAN_MAX = 100_000        # characters of one header/footer searched for contact details (bounds the regex work)
CELL_MAX_CHARS = 60        # a one-row table is an alignment grid (role | date) only if every cell is ONE paragraph of at most this
STRICT_NS = "http://purl.oclc.org/ooxml/"
_ATS = "references/ats.md"

DOCX_GATES_NOTE = ("INFO  --docx-gates: text checks on word/document.xml plus structural facts about the file, no source: "
                   "section, reading-order, fact and layout-mark gates are not run, so an absent FAIL is not a verdict on the CV")
NOT_CHECKED = ("INFO  not checked: page count and page fill need a rendering (Word or LibreOffice), which this mode does not do; "
               "render the file to a PDF and run --pdf-gates and --render on it")


@dataclass(frozen=True)
class Docx:
    text: str                                  # body paragraphs in order, text boxes and header/footer excluded
    tables: tuple[tuple[str, int, int, int, bool], ...]   # (where, rows, cols, depth, grid: every cell one short paragraph)
    textboxes: tuple[tuple[str, int], ...]     # (where, characters)
    headers: tuple[tuple[str, str], ...]       # (part name, text) for every non-empty header/footer
    columns: tuple[tuple[int, int], ...]       # (section number, columns) where columns > 1
    images: int
    fonts: tuple[str, ...]                     # named in w:rFonts (document, styles) and fontTable
    embedded: tuple[str, ...]                  # word/fonts/* members
    tracked: tuple[tuple[str, int], ...] = ()  # (text, spacing in twentieths of a point) of runs with positive character spacing


def _tables(root: ET.Element) -> Iterator[tuple[str, int, int, int, bool]]:
    fallback = {MC + "Fallback"}
    stack = [(t, 0) for t in reversed(list(outer(root, W + "tbl", fallback)))]
    while stack:
        tbl, depth = stack.pop()
        rows = via(tbl, W + "tr")
        cells = [c for r in rows for c in via(r, W + "tc")]
        grid = all(not any(True for _ in outer(c, W + "tbl", fallback))
                   and len([q for q in via(c, W + "p") if para(q, SKIP_BODY).strip()]) <= 1
                   and len(text_of(c, SKIP_BODY).strip()) <= CELL_MAX_CHARS for c in cells)
        yield (f"starting {gist(first_text(tbl))}", len(rows), max((len(via(r, W + "tc")) for r in rows), default=0), depth, grid)
        stack.extend((t, depth + 1) for t in reversed(list(outer(tbl, W + "tbl", fallback))))


def _contact_like(text: str) -> bool:
    """An email, link or phone number. A phone candidate needs PHONE_MIN_DIGITS digits and must not be a date or year range
    (candidates over 40 characters are runs of digits and separators, never a number)."""
    text = text.translate(_PUNCT)
    if _CONTACT.search(text):
        return True
    return any(len(g := m.group()) <= 40 and sum(c.isdecimal() for c in g) >= PHONE_MIN_DIGITS and not _DATES.fullmatch(g)
               for m in _PHONE.finditer(text))


def _spacing(rpr: ET.Element | None) -> int | None:
    """The character spacing a w:rPr sets, in twentieths of a point: None when it sets none; 0 or negative IS a setting."""
    sp = None if rpr is None else rpr.find(W + "spacing")
    return None if sp is None else int_attr(sp.get(W + "val"))


_CHAIN_MAX = 50     # w:basedOn hops followed before giving up (a cycle is caught earlier, by the visited set)


@dataclass(frozen=True)
class _Styles:
    own: dict[str, int | None]        # styleId -> spacing set by the style itself
    parent: dict[str, str]            # styleId -> basedOn
    default_para: str                 # the default paragraph style ("" when none)
    defaults: int | None              # w:docDefaults/w:rPrDefault

    def chain(self, sid: str | None) -> int | None:
        """The spacing `sid` sets or inherits through w:basedOn (nearest wins); None when none does."""
        seen: set[str] = set()
        while sid and sid not in seen and len(seen) < _CHAIN_MAX:
            seen.add(sid)
            if (v := self.own.get(sid)) is not None:
                return v
            sid = self.parent.get(sid)
        return None


def _styles(roots: list[ET.Element]) -> _Styles:
    own: dict[str, int | None] = {}
    parent: dict[str, str] = {}
    default_para, defaults = "", None
    for root in roots:
        for st in root.iter(W + "style"):
            if not (sid := st.get(W + "styleId")):
                continue
            own[sid] = _spacing(st.find(W + "rPr"))
            if (b := st.find(W + "basedOn")) is not None and (bv := b.get(W + "val")):
                parent[sid] = bv
            if st.get(W + "type") == "paragraph" and st.get(W + "default") in ("1", "true"):
                default_para = sid
        for rd in root.iter(W + "rPrDefault"):
            defaults = _spacing(rd.find(W + "rPr"))
    return _Styles(own, parent, default_para, defaults)


def _val(parent: ET.Element | None, tag: str) -> str | None:
    e = None if parent is None else parent.find(W + tag)
    return None if e is None else e.get(W + "val")


def _tracked(doc: ET.Element, roots: list[ET.Element]) -> tuple[tuple[str, int], ...]:
    """Text whose effective character spacing is above Normal, per paragraph. Per run, the first setting wins: the run's own
    w:rPr/w:spacing (an explicit 0 or negative value is Normal), its character style, the paragraph style (each followed
    through w:basedOn), then w:docDefaults. w:pPr/w:spacing (space before/after) is another thing."""
    st = _styles(roots)
    out: list[tuple[str, int]] = []
    for p in walk(doc, {MC + "Fallback"}):
        if p.tag != W + "p":
            continue
        pv = st.chain(_val(p.find(W + "pPr"), "pStyle") or st.default_para)
        texts: list[str] = []
        first = 0
        for r in walk(p, SKIP_BODY):
            if r.tag != W + "r":
                continue
            rpr = r.find(W + "rPr")
            v = _spacing(rpr)
            for cand in (() if v is not None else (st.chain(_val(rpr, "rStyle")), pv, st.defaults)):
                if cand is not None:
                    v = cand
                    break
            if v and v > 0 and (t := para(r, SKIP_BODY)).strip():
                texts.append(t)
                first = first or v
        if texts:
            out.append(("".join(texts).strip(), first))
    return tuple(out)


def read_docx(path: str) -> Docx:
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e:
        raise DocxError(f"{path} is not a readable .docx (not a zip archive: {e})") from e
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_PARTS or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
            raise DocxError(f"{path} holds more than {MAX_PARTS} parts or {MAX_UNCOMPRESSED // 2**20} MiB uncompressed: refused")
        names = {i.filename for i in infos}
        try:
            mains = targets(zf, names, "_rels/.rels", "", ("/officeDocument",)) if "_rels/.rels" in names else ["word/document.xml"]
            if not mains or mains[0] not in names:
                raise DocxError(f"{path} has no word/document.xml (not a Word document)")
            main = mains[0]
            doc = read_part(zf, main)
            if doc.tag != W + "document":
                if doc.tag.startswith("{" + STRICT_NS):
                    raise DocxError("Strict Open XML is not supported: in Word, save as Word Document (.docx), not Strict Open XML")
                raise DocxError(f"{main} is not a WordprocessingML document")
            base = posixpath.dirname(main)
            rels = posixpath.join(base, "_rels", posixpath.basename(main) + ".rels")
            parts = (targets(zf, names, rels, base, ("/header", "/footer")) if rels in names
                     else sorted(n for n in names if _HEADER_FOOTER.fullmatch(n)))
            texts = [(n, " ".join(text_of(read_part(zf, n), {MC + "Fallback"}).split())) for n in parts]
            headers = [(n, t) for n, t in texts if t]
            sname = posixpath.join(base, "styles.xml")
            styles = [read_part(zf, sname)] if sname in names else []
            tname = posixpath.join(base, "fontTable.xml")
            table = read_part(zf, tname) if tname in names else None
        except ZIP_ERRORS as err:
            raise DocxError(f"{path} is corrupt, encrypted or uses an unsupported compression ({type(err).__name__}: {err})") from err
    fonts: list[str] = []
    for root in [doc, *styles]:
        for rf in root.iter(W + "rFonts"):
            fonts += [v for k, v in rf.attrib.items() if k in (W + "ascii", W + "hAnsi", W + "cs", W + "eastAsia")]
    if table is not None:
        fonts += [f.get(W + "name") or "" for f in table.iter(W + "font")]
    sects = list(doc.iter(W + "cols"))
    return Docx(
        text=text_of(doc, SKIP_BODY),
        tables=tuple(_tables(doc)),
        textboxes=tuple((f"near {gist(first_text(t))}", len("".join(text_of(t, {MC + 'Fallback'}).split())))
                        for t in outer(doc, W + "txbxContent", {MC + "Fallback"})),
        headers=tuple(headers),
        columns=tuple((i, n) for i, c in enumerate(sects, 1) if (n := int_attr(c.get(W + "num"))) is not None and n > 1),
        images=sum(n.startswith("word/media/") and not n.endswith("/") for n in names),
        fonts=tuple(dict.fromkeys(f for f in fonts if f)),
        embedded=tuple(sorted(n for n in names if n.startswith("word/fonts/") and not n.endswith("/"))),
        tracked=_tracked(doc, styles),
    )


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _tables_gate(d: Docx) -> list[Finding]:
    if not d.tables:
        return [(Level.OK, "tables: none in the body")]
    nested = sum(t[3] > 0 for t in d.tables)
    where = "; ".join(f"table {i} {w}: {_plural(r, 'row')} x {_plural(c, 'column')}{' (nested)' if dep else ''}" for i, (w, r, c, dep, _g) in enumerate(d.tables[:6], 1))
    more = f" (+{len(d.tables) - 6} more)" if len(d.tables) > 6 else ""
    if all(r <= 1 and g for _, r, _, _, g in d.tables):   # one-row alignment grids of short cells are safe (ats.md)
        return [(Level.INFO, f"tables: {_plural(len(d.tables), 'single-row table')}, {nested} nested — {where}{more}; a one-row alignment grid reads in order")]
    if all(r <= 1 for _, r, _, _, _ in d.tables):
        return [(Level.WARN, f"tables: {_plural(len(d.tables), 'one-row table')} whose cells hold several paragraphs or more than "
                             f"{CELL_MAX_CHARS} characters — {where}{more}. cause: that is a sidebar layout, and text sidebars scramble the "
                             f"reading order ({_ATS}); fix: put the content in one column of plain paragraphs, keep a table only for a "
                             f"one-row alignment (role | date)")]
    return [(Level.WARN, f"tables: {_plural(len(d.tables), 'table')} in the body, {nested} nested — {where}{more}. cause: a parser reads cells "
                         f"column by column or row by row depending on the tool, and a multi-row grid orphans labels from their values "
                         f"({_ATS}); fix: write the content as plain paragraphs, keep a table only for one row (role | date)")]


def _textboxes_gate(d: Docx) -> list[Finding]:
    if not d.textboxes:
        return [(Level.OK, "text boxes: none")]
    chars = sum(c for _, c in d.textboxes)
    where = "; ".join(f"{w}: {c} characters" for w, c in d.textboxes[:6])
    return [(Level.WARN, f"text boxes: {_plural(len(d.textboxes), 'text box')} holding {chars} characters, left out of the body text "
                         f"read above — {where}. cause: many parsers skip text boxes or read them out of order; fix: move that text "
                         f"into the body flow")]


def _headers_gate(d: Docx) -> list[Finding]:
    if not d.headers:
        return [(Level.OK, "headers and footers: none with text")]
    out: list[Finding] = []
    for name, text in d.headers:
        shown = gist(text)
        if _contact_like(text[:_SCAN_MAX]):
            out.append((Level.WARN, f"{name}: {len(text)} characters {shown} look like contact information (email, phone or link). "
                                    f"cause: many parsers skip header and footer regions entirely, so the contact details are lost "
                                    f"({_ATS}); fix: put the contact line in the body, under the name"))
        else:
            out.append((Level.INFO, f"{name}: {len(text)} characters {shown}, not contact-looking; parsers that skip header and footer regions skip it"))
    return out


def _columns_gate(d: Docx) -> list[Finding]:
    if not d.columns:
        return [(Level.OK, "columns: single-column sections only")]
    where = "; ".join(f"section {i}: {n} columns" for i, n in d.columns)
    return [(Level.WARN, f"columns: {where}. cause: multi-column text extracts column-by-column or interleaved depending on the parser "
                         f"({_ATS}); fix: one column for the whole CV")]


def _spacing_gate(d: Docx) -> list[Finding]:
    if not d.tracked:
        return [(Level.OK, "letter spacing: Normal everywhere")]
    where = "; ".join(f'"{t[:40]}" (+{v / 20:g} pt)' for t, v in d.tracked[:6]) + (f" (+{len(d.tracked) - 6} more)" if len(d.tracked) > 6 else "")
    return [(Level.WARN, f"letter spacing: {_plural(len(d.tracked), 'passage')} with character spacing above Normal — {where}. cause: the text stays "
                         f"unspaced in the file, but a PDF exported from it extracts as spaced letters (see --pdf-gates letterspacing); "
                         f"fix: set character spacing to Normal (Font > Advanced)")]


def _images_gate(d: Docx) -> list[Finding]:
    if not d.images:
        return [(Level.OK, "images: none (word/media is empty)")]
    return [(Level.INFO, f"images: {_plural(d.images, 'image')} in word/media; text inside an image is invisible to a parser, so check by eye "
                         f"that none carries a name, contact line or heading")]


def _fonts_gate(d: Docx) -> list[Finding]:
    names = ", ".join(d.fonts[:8]) + (f" (+{len(d.fonts) - 8} more)" if len(d.fonts) > 8 else "") if d.fonts else "none named (theme fonts)"
    emb = f"{len(d.embedded)} embedded font file(s) in word/fonts" if d.embedded else "none embedded"
    return [(Level.INFO, f"fonts: {names}; {emb}. A font missing on the reader's machine is substituted, which can change line breaks "
                         f"and the page count: embed it or use a common one")]


def _not_checked(d: Docx) -> list[Finding]:
    return [(Level.INFO, NOT_CHECKED.removeprefix("INFO  "))]


def _worded(gate: FnGate) -> FnGate:
    """`gate` with "PDF text layer" read as "document text" (the reused messages were written for a PDF)."""
    def run(ctx: VerifyContext) -> list[Finding]:
        return [(lvl, msg.replace("the PDF text layer", "the document text")) for lvl, msg in gate.run(ctx)]

    return FnGate(gate.name, run, gate.when)


def _fact(name: str, fn: Callable[[Docx], list[Finding]], d: Docx) -> FnGate:
    def run(_ctx: VerifyContext) -> list[Finding]:
        return fn(d)

    return FnGate(name, run)


def docx_gates(d: Docx) -> tuple[FnGate, ...]:
    """The gates `--docx-gates` runs: the text gates `--pdf-gates` runs (reused, not copied; orphaned-date and hidden-text
    need pages and a PDF, so they are not among them), then the structural facts of `d`."""
    return (
        *map(_worded, (_retold("extraction-empty", cause="word/document.xml holds no text outside text boxes (an image-only or empty document)"),
         _BY_NAME["letterspacing"],
         _retold("soft-hyphens", warn=True,
                 cause="the document holds optional (soft) hyphens (w:softHyphen or U+00AD), written only where they were typed; "
                       "parsers that don't dehyphenate split these words; fix: remove the optional hyphens (Ctrl+-)"),
         _BY_NAME["placeholders"])),
        _fact("docx-tables", _tables_gate, d), _fact("docx-text-boxes", _textboxes_gate, d),
        _fact("docx-headers", _headers_gate, d), _fact("docx-columns", _columns_gate, d),
        _fact("docx-letter-spacing", _spacing_gate, d),
        _fact("docx-images", _images_gate, d), _fact("docx-fonts", _fonts_gate, d),
        _fact("docx-not-checked", _not_checked, d),
    )
