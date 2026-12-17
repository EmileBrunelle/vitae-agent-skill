"""vitae.verify.docx_xml: the untrusted-input half of `--docx-gates` (docx.py): bounded zip reads, a parser-level DOCTYPE
refusal, relationship resolution, and iterative (no recursion limit) walks over WordprocessingML."""
from __future__ import annotations

import lzma
import posixpath
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Iterator
from urllib.parse import unquote
from xml.parsers import expat

MAX_UNCOMPRESSED = 50 * 1024 * 1024     # sum of ZipInfo.file_size over the archive
MAX_PART = 16 * 1024 * 1024             # one XML part, measured on the bytes actually read
MAX_PARTS = 5000                        # archive members
# Element nesting refused above this. Measured on 18 real Word files (every word/*.xml): deepest 17 (tables, sdt, drawings).
# Nested tables add 3 levels each, a text box ~12: 256 leaves a wide margin and bounds the walks (which re-read subtrees).
MAX_XML_DEPTH = 256

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
SKIP_BODY = {MC + "Fallback", W + "txbxContent"}    # the Fallback repeats the Choice; a text box is reported on its own
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
WRAPPERS = {W + "sdt", W + "sdtContent", W + "customXml", W + "smartTag", MC + "AlternateContent", MC + "Choice"}
# a damaged compressed stream or an unsupported method: every way zipfile/zlib/lzma/bz2 reports a bad member
ZIP_ERRORS = (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError, zlib.error, lzma.LZMAError, ValueError)


class DocxError(Exception):
    """The file cannot be read as a .docx: the message is the whole diagnosis."""


def walk(elem: ET.Element, skip: set[str]) -> Iterator[ET.Element]:
    """Every descendant of `elem` in document order, minus the `skip` subtrees; an explicit stack, so depth is no limit."""
    stack = [iter(elem)]
    while stack:
        for child in stack[-1]:
            if child.tag not in skip:
                yield child
                stack.append(iter(child))
                break
        else:
            stack.pop()


def outer(elem: ET.Element, tag: str, skip: set[str]) -> Iterator[ET.Element]:
    """The `tag` elements under `elem`, not descending into one found."""
    stack = [iter(elem)]
    while stack:
        for child in stack[-1]:
            if child.tag in skip:
                continue
            if child.tag == tag:
                yield child
            else:
                stack.append(iter(child))
                break
        else:
            stack.pop()


def via(elem: ET.Element, tag: str) -> list[ET.Element]:
    """The `tag` children of `elem`, also those held in a w:sdt, w:customXml, ... wrapper; never inside another table, row
    or cell, so a table's own rows are not mixed with a nested table's."""
    out: list[ET.Element] = []
    stack = [iter(elem)]
    while stack:
        for child in stack[-1]:
            if child.tag == tag:
                out.append(child)
            elif child.tag in WRAPPERS:
                stack.append(iter(child))
                break
        else:
            stack.pop()
    return out


def para(p: ET.Element, skip: set[str]) -> str:
    out: list[str] = []
    for e in walk(p, skip):
        if e.tag == W + "t":
            out.append(e.text or "")
        elif e.tag in (W + "tab", W + "br", W + "cr"):
            out.append(" ")
        elif e.tag == W + "softHyphen":
            out.append("\u00ad")
        elif e.tag == W + "noBreakHyphen":
            out.append("-")
    return "".join(out)


def text_of(root: ET.Element, skip: set[str]) -> str:
    return "\n".join(para(p, skip) for p in walk(root, skip) if p.tag == W + "p")


def gist(text: str) -> str:
    flat = " ".join(text.split())
    return f'"{flat[:40]}…"' if len(flat) > 40 else f'"{flat}"'


def first_text(elem: ET.Element) -> str:
    for p in walk(elem, SKIP_BODY):
        if p.tag == W + "p" and (t := para(p, SKIP_BODY).strip()):
            return t
    return ""


def int_attr(value: str | None) -> int | None:
    """An attribute as an int, None when it is absent or not a number (a superscript digit, an overlong run of digits)."""
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def refuse_dtd(name: str, data: bytes) -> None:
    """Expat itself reports a DOCTYPE or an entity declaration (whatever the encoding or what precedes it): refused before any
    entity can be expanded. A real .docx has neither."""
    def bad(*_args: object) -> None:
        raise DocxError(f"{name} declares a DOCTYPE or an entity (never in a real .docx): refused")

    depth = 0

    def start(*_args: object) -> None:
        nonlocal depth
        depth += 1
        if depth > MAX_XML_DEPTH:
            raise DocxError(f"{name}: element nesting deeper than {MAX_XML_DEPTH} (a real Word file stays under 40): refused")

    def end(_tag: str) -> None:
        nonlocal depth
        depth -= 1

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = bad
    parser.EntityDeclHandler = bad
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    try:
        parser.Parse(data, True)
    except expat.ExpatError as e:
        raise DocxError(f"{name} is not well-formed XML ({e})") from e


def read_part(zf: zipfile.ZipFile, name: str) -> ET.Element:
    with zf.open(name) as fh:
        data = fh.read(MAX_PART + 1)
    if len(data) > MAX_PART:
        raise DocxError(f"{name} is larger than {MAX_PART // 2**20} MiB once decompressed: refused")
    refuse_dtd(name, data)
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise DocxError(f"{name} is not well-formed XML ({e})") from e


def resolve(base: str, target: str) -> str:
    """A relationship target as a zip member name: relative to `base` (the part's folder), or from the root when it starts
    with "/"; a target climbing out of the zip root is refused. A Target is a URI: percent-decoded first."""
    target = unquote(target)
    path = posixpath.normpath(target[1:] if target.startswith("/") else posixpath.join(base, target))
    if path == ".." or path.startswith(("../", "/")):
        raise DocxError(f"relationship target {target!r} leaves the package: refused")
    return path


def targets(zf: zipfile.ZipFile, names: set[str], rels: str, base: str, kinds: tuple[str, ...]) -> list[str]:
    """The internal targets of the relationships in `rels` whose Type ends with one of `kinds`, in file order."""
    out: list[str] = []
    for rel in read_part(zf, rels).iter(REL):
        if rel.get("TargetMode") != "External" and (rel.get("Type") or "").endswith(kinds) and (t := rel.get("Target")):
            if (name := resolve(base, t)) in names and name not in out:
                out.append(name)
    return out


