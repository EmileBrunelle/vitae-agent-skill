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

import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from xml.parsers import expat

from vitae.core.context import VerifyContext
from vitae.core.level import Finding, Level
from vitae.verify.foreign import _BY_NAME, _retold
from vitae.verify.registry import FnGate

MAX_UNCOMPRESSED = 50 * 1024 * 1024     # sum of ZipInfo.file_size over the archive
MAX_PART = 16 * 1024 * 1024             # one XML part, measured on the bytes actually read
MAX_PARTS = 5000                        # archive members

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_SKIP_BODY = {MC + "Fallback", W + "txbxContent"}    # the Fallback repeats the Choice; a text box is reported on its own
_HEADER_FOOTER = re.compile(r"word/(?:header|footer)\d*\.xml")
_CONTACT = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+\.[\w.-]+|https?://\S+|www\.\S+|(?:linkedin|github)\.com\S*|(?<!\d)\+?\d[\d ().-]{7,}\d(?!\d)")
_SCAN_MAX = 100_000        # characters of one header/footer searched for contact details (bounds the regex work)
CELL_MAX_CHARS = 60        # a one-row table is an alignment grid (role | date) only if every cell is ONE paragraph of at most this
STRICT_NS = "http://purl.oclc.org/ooxml/"
_ATS = "references/ats.md"

DOCX_GATES_NOTE = ("INFO  --docx-gates: text checks on word/document.xml plus structural facts about the file, no source: "
                   "section, reading-order, fact and layout-mark gates are not run, so an absent FAIL is not a verdict on the CV")
NOT_CHECKED = ("INFO  not checked: page count and page fill need a rendering (Word or LibreOffice), which this mode does not do; "
               "render the file to a PDF and run --pdf-gates and --render on it")


class DocxError(Exception):
    """The file cannot be read as a .docx: the message is the whole diagnosis."""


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


def _iter(elem: ET.Element, skip: set[str]) -> Iterator[ET.Element]:
    for child in elem:
        if child.tag not in skip:
            yield child
            yield from _iter(child, skip)


def _outer(elem: ET.Element, tag: str, skip: set[str]) -> Iterator[ET.Element]:
    """The `tag` elements under `elem`, not descending into one found."""
    for child in elem:
        if child.tag in skip:
            continue
        if child.tag == tag:
            yield child
        else:
            yield from _outer(child, tag, skip)


def _para(p: ET.Element, skip: set[str]) -> str:
    out: list[str] = []
    for e in _iter(p, skip):
        if e.tag == W + "t":
            out.append(e.text or "")
        elif e.tag in (W + "tab", W + "br", W + "cr"):
            out.append(" ")
        elif e.tag == W + "softHyphen":
            out.append("\u00ad")
        elif e.tag == W + "noBreakHyphen":
            out.append("-")
    return "".join(out)


def _text(root: ET.Element, skip: set[str]) -> str:
    return "\n".join(_para(p, skip) for p in _iter(root, skip) if p.tag == W + "p")


def _gist(text: str) -> str:
    flat = " ".join(text.split())
    return f'"{flat[:40]}…"' if len(flat) > 40 else f'"{flat}"'


def _tables(root: ET.Element, depth: int = 0) -> Iterator[tuple[str, int, int, int, bool]]:
    for tbl in _outer(root, W + "tbl", {MC + "Fallback"}):
        rows = tbl.findall(W + "tr")
        cols = max((len(r.findall(W + "tc")) for r in rows), default=0)
        cells = [c for r in rows for c in r.findall(W + "tc")]
        grid = all(len([q for q in c.findall(W + "p") if _para(q, _SKIP_BODY).strip()]) <= 1 and c.find(W + "tbl") is None
                   and len(_text(c, _SKIP_BODY).strip()) <= CELL_MAX_CHARS for c in cells)
        yield (f"starting {_gist(_text(tbl, _SKIP_BODY))}", len(rows), cols, depth, grid)
        yield from _tables(tbl, depth + 1)


def _refuse_dtd(name: str, data: bytes) -> None:
    """Expat itself reports a DOCTYPE or an entity declaration (whatever the encoding or what precedes it): refused before any
    entity can be expanded. A real .docx has neither."""
    def bad(*_args: object) -> None:
        raise DocxError(f"{name} declares a DOCTYPE or an entity (never in a real .docx): refused")

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = bad
    parser.EntityDeclHandler = bad
    try:
        parser.Parse(data, True)
    except expat.ExpatError as e:
        raise DocxError(f"{name} is not well-formed XML ({e})") from e


def _read(zf: zipfile.ZipFile, name: str) -> ET.Element:
    with zf.open(name) as fh:
        data = fh.read(MAX_PART + 1)
    if len(data) > MAX_PART:
        raise DocxError(f"{name} is larger than {MAX_PART // 2**20} MiB once decompressed: refused")
    _refuse_dtd(name, data)
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise DocxError(f"{name} is not well-formed XML ({e})") from e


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
        if "word/document.xml" not in names:
            raise DocxError(f"{path} has no word/document.xml (not a Word document)")
        try:
            doc = _read(zf, "word/document.xml")
            if doc.tag != W + "document":
                if doc.tag.startswith("{" + STRICT_NS):
                    raise DocxError("Strict Open XML is not supported: in Word, save as Word Document (.docx), not Strict Open XML")
                raise DocxError("word/document.xml is not a WordprocessingML document")
            texts = [(n, " ".join(_text(_read(zf, n), {MC + "Fallback"}).split())) for n in sorted(names) if _HEADER_FOOTER.fullmatch(n)]
            headers = [(n, t) for n, t in texts if t]
            styles = [_read(zf, n) for n in ("word/styles.xml",) if n in names]
            table = _read(zf, "word/fontTable.xml") if "word/fontTable.xml" in names else None
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError) as err:
            raise DocxError(f"{path} is corrupt or encrypted ({err})") from err
    fonts: list[str] = []
    for root in [doc, *styles]:
        for rf in root.iter(W + "rFonts"):
            fonts += [v for k, v in rf.attrib.items() if k in (W + "ascii", W + "hAnsi", W + "cs", W + "eastAsia")]
    if table is not None:
        fonts += [f.get(W + "name") or "" for f in table.iter(W + "font")]
    sects = list(doc.iter(W + "cols"))
    return Docx(
        text=_text(doc, _SKIP_BODY),
        tables=tuple(_tables(doc)),
        textboxes=tuple((f"near {_gist(_text(t, {MC + 'Fallback'}))}", len("".join(_text(t, {MC + 'Fallback'}).split())))
                        for t in _outer(doc, W + "txbxContent", {MC + "Fallback"})),
        headers=tuple(headers),
        columns=tuple((i, int(n)) for i, c in enumerate(sects, 1) if (n := c.get(W + "num", "1")).isdigit() and int(n) > 1),
        images=sum(n.startswith("word/media/") and not n.endswith("/") for n in names),
        fonts=tuple(dict.fromkeys(f for f in fonts if f)),
        embedded=tuple(sorted(n for n in names if n.startswith("word/fonts/") and not n.endswith("/"))),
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
        shown = _gist(text)
        if _CONTACT.search(text[:_SCAN_MAX]):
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
        _fact("docx-images", _images_gate, d), _fact("docx-fonts", _fonts_gate, d),
        _fact("docx-not-checked", _not_checked, d),
    )
