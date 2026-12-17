"""`verify.py --docx-gates cv.docx`: the text gates and the structural facts on a Word file vitae did not build. Every
fixture is a minimal OOXML zip built here (no binary committed). The structure is read in-process; the CLI cases run the
real script (exit code, text and --json)."""
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest
from _paths import ROOT
from vitae.core.level import Finding, Level
from vitae.verify.docx import docx_gates, read_docx
from vitae.verify.docx_xml import DocxError
from vitae.verify.gates import make_context

pytestmark = pytest.mark.markdown   # the placeholder gate and --json read the real templates and SKILL.md

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"')


def _p(text: str) -> str:
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def _doc(body: str, sect: str = "") -> str:
    return f'<w:document {NS}><w:body>{body}<w:sectPr>{sect}</w:sectPr></w:body></w:document>'


CLEAN = _p("Jane Doe") + _p("Analyst at Acme, 2019 to 2022. Built the reporting pipeline in Python.")


def _docx(tmp_path: Path, body: str = CLEAN, *, sect: str = "", parts: dict[str, str | bytes] | None = None) -> str:
    path = tmp_path / "cv.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", _doc(body, sect))
        for name, data in (parts or {}).items():
            z.writestr(name, data)
    return str(path)


def _findings(path: str) -> dict[str, list[Finding]]:
    d = read_docx(path)
    ctx = make_context("", "", d.text, "", "pdfium", can_query=False)
    return {g.name: g.check(ctx) for g in docx_gates(d) if g.applies(ctx)}


def _levels(path: str, gate: str) -> set[Level]:
    return {lvl for lvl, _ in _findings(path)[gate]}


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "verify.py"), *args], capture_output=True, text=True,
                          check=False, timeout=120)


def test_clean_docx_has_no_structural_warning(tmp_path):
    """Plain paragraphs: every structural gate is OK or INFO. Mutation: a detector that fires on the empty case."""
    found = _findings(_docx(tmp_path))
    assert not [(n, m) for n, fs in found.items() for lvl, m in fs if lvl in (Level.WARN, Level.FAIL)]


def test_body_text_is_read_in_order(tmp_path):
    assert read_docx(_docx(tmp_path)).text.splitlines()[0] == "Jane Doe"


def test_multi_row_table_warns_with_where_cause_and_fix(tmp_path):
    """Mutation: not counting w:tbl (no WARN), or dropping the row count from the where."""
    row = "<w:tr><w:tc>" + _p("Skills") + "</w:tc><w:tc>" + _p("Python") + "</w:tc></w:tr>"
    found = _findings(_docx(tmp_path, f"<w:tbl>{row}{row}</w:tbl>"))["docx-tables"]
    assert [lvl for lvl, _ in found] == [Level.WARN]
    msg = found[0][1]
    assert "2 rows x 2 columns" in msg and 'starting "Skills"' in msg and "cause:" in msg and "fix:" in msg and "ats.md" in msg


def test_single_row_table_is_info_not_warn(tmp_path):
    """ats.md: a one-row alignment grid is safe. Mutation: warning on every table."""
    tbl = "<w:tbl><w:tr><w:tc>" + _p("Analyst") + "</w:tc><w:tc>" + _p("2019") + "</w:tc></w:tr></w:tbl>"
    assert _levels(_docx(tmp_path, tbl), "docx-tables") == {Level.INFO}


def test_nested_table_is_counted(tmp_path):
    inner = "<w:tbl><w:tr><w:tc>" + _p("b") + "</w:tc></w:tr></w:tbl>"
    outer = f"<w:tbl><w:tr><w:tc>{inner}<w:p/></w:tc></w:tr><w:tr><w:tc>{_p('c')}</w:tc></w:tr></w:tbl>"
    d = read_docx(_docx(tmp_path, outer))
    assert [t[3] for t in d.tables] == [0, 1]
    assert "2 tables in the body, 1 nested" in _findings(_docx(tmp_path, outer))["docx-tables"][0][1]


def test_text_box_text_is_counted_once_and_kept_out_of_body(tmp_path):
    """The mc:Fallback repeats the Choice and must not double the count. Mutation: not skipping Fallback (count doubles),
    or leaving text-box paragraphs in the body text."""
    box = f"<w:txbxContent>{_p('Contact: 5145550199')}</w:txbxContent>"
    body = CLEAN + (f"<w:p><w:r><mc:AlternateContent><mc:Choice>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
                    "</mc:AlternateContent></w:r></w:p>")
    path = _docx(tmp_path, body)
    d = read_docx(path)
    assert [c for _, c in d.textboxes] == [len("Contact:5145550199")]
    assert "5145550199" not in d.text
    assert [lvl for lvl, _ in _findings(path)["docx-text-boxes"]] == [Level.WARN]


def test_header_with_email_warns_and_plain_footer_is_info(tmp_path):
    """Mutation: dropping the contact regex (WARN becomes INFO), or not reading footer parts."""
    hdr = f"<w:hdr {NS}>{_p('jane@mail.test')}</w:hdr>"
    ftr = f"<w:ftr {NS}>{_p('Page one')}</w:ftr>"
    found = _findings(_docx(tmp_path, parts={"word/header1.xml": hdr, "word/footer1.xml": ftr}))["docx-headers"]
    assert {(lvl, m.split(":")[0]) for lvl, m in found} == {(Level.WARN, "word/header1.xml"), (Level.INFO, "word/footer1.xml")}


def test_empty_header_is_not_reported(tmp_path):
    hdr = f"<w:hdr {NS}><w:p/></w:hdr>"
    assert _levels(_docx(tmp_path, parts={"word/header1.xml": hdr}), "docx-headers") == {Level.OK}


def test_two_columns_warn_one_column_does_not(tmp_path):
    """Mutation: testing w:num >= 1 (fires on the single column), or ignoring w:num."""
    assert _levels(_docx(tmp_path, sect='<w:cols w:num="2"/>'), "docx-columns") == {Level.WARN}
    assert _levels(_docx(tmp_path, sect='<w:cols w:num="1"/>'), "docx-columns") == {Level.OK}


def test_images_are_counted(tmp_path):
    path = _docx(tmp_path, parts={"word/media/image1.png": b"x", "word/media/image2.jpg": b"y"})
    assert read_docx(path).images == 2
    assert "2 images" in _findings(path)["docx-images"][0][1]


def test_fonts_named_and_embedded(tmp_path):
    body = '<w:p><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/></w:rPr><w:t>x</w:t></w:r></w:p>'
    table = f'<w:fonts {NS}><w:font w:name="Calibri"/><w:font w:name="Garamond"/></w:fonts>'
    d = read_docx(_docx(tmp_path, body, parts={"word/fontTable.xml": table, "word/fonts/font1.odttf": b"z"}))
    assert d.fonts == ("Calibri", "Garamond") and d.embedded == ("word/fonts/font1.odttf",)
    assert read_docx(_docx(tmp_path, body)).embedded == ()


def test_text_gates_fire_on_body_text(tmp_path):
    """Placeholder and soft hyphen in the body: FAIL from the reused gates. Mutation: dropping either gate from the set."""
    path = _docx(tmp_path, _p("Jane Doe") + _p("Firstname Lastname responsible for internation\u00adalization"))
    found = _findings(path)
    assert Level.FAIL in {lvl for lvl, _ in found["placeholders"]}
    assert {lvl for lvl, _ in found["soft-hyphens"]} == {Level.WARN}      # optional hyphens: a WARN, never a FAIL
    assert "Ctrl+-" in found["soft-hyphens"][0][1] and "hyphenation off" not in found["soft-hyphens"][0][1]


def test_w_soft_hyphen_element_is_read(tmp_path):
    body = "<w:p><w:r><w:t>inter</w:t><w:softHyphen/><w:t>national</w:t></w:r></w:p>"
    assert "\u00ad" in read_docx(_docx(tmp_path, body)).text


def test_empty_body_fails_extraction(tmp_path):
    assert Level.FAIL in {lvl for lvl, _ in _findings(_docx(tmp_path, ""))["extraction-empty"]}


@pytest.mark.parametrize("make, expect", [
    (lambda p: p.write_bytes(b"not a zip"), "not a zip archive"),
    (lambda p: zipfile.ZipFile(p, "w").writestr("word/other.xml", "x"), "no word/document.xml"),
    (lambda p: zipfile.ZipFile(p, "w").writestr("word/document.xml", "<w:document"), "not well-formed"),
    (lambda p: zipfile.ZipFile(p, "w").writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'), "DOCTYPE"),
], ids=["not-zip", "no-document", "malformed", "doctype"])
def test_unreadable_docx_is_a_clean_error(tmp_path, make, expect):
    """Exit 1, one FAIL line on stderr, no traceback. Mutation: letting the parse error escape (traceback, exit 1 too, so the
    message is asserted)."""
    f = tmp_path / "bad.docx"
    make(f)
    r = _run("--docx-gates", str(f))
    assert r.returncode == 1 and expect in r.stderr and "Traceback" not in r.stderr and r.stdout == ""


def test_oversize_uncompressed_is_refused(tmp_path, monkeypatch):
    """The cap reads ZipInfo.file_size, so a zip bomb is refused before any part is decompressed."""
    path = _docx(tmp_path, parts={"word/media/big.bin": b"0" * 4096})
    monkeypatch.setattr("vitae.verify.docx.MAX_UNCOMPRESSED", 1000)
    with pytest.raises(DocxError, match="uncompressed: refused"):
        read_docx(path)


def test_oversize_part_is_refused_on_bytes_read(tmp_path, monkeypatch):
    monkeypatch.setattr("vitae.verify.docx_xml.MAX_PART", 100)
    with pytest.raises(DocxError, match="once decompressed"):
        read_docx(_docx(tmp_path, _p("x" * 500)))


def test_cli_table_and_header_email(tmp_path):
    row = "<w:tr><w:tc>" + _p("Skills") + "</w:tc><w:tc>" + _p("Python") + "</w:tc></w:tr>"
    hdr = f"<w:hdr {NS}>{_p('jane@mail.test')}</w:hdr>"
    path = _docx(tmp_path, CLEAN + f"<w:tbl>{row}{row}</w:tbl>", parts={"word/header1.xml": hdr})
    r = _run("--docx-gates", path)
    assert r.returncode == 0, r.stderr
    assert "WARN  tables:" in r.stdout and "WARN  word/header1.xml" in r.stdout
    assert "not checked: page count and page fill" in r.stdout and "PASS with 2 warning(s)" in r.stdout


def test_cli_json_and_fail_exit(tmp_path):
    r = _run("--docx-gates", _docx(tmp_path, _p("Jane") + _p("Firstname Lastname")), "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 1 and out["verdict"] == "FAIL" and out["file"].endswith("cv.docx")
    assert {"placeholders", "docx-tables"} <= {c["check"] for c in out["checks"]}


def test_cli_rejects_other_options(tmp_path):
    assert _run("--docx-gates", _docx(tmp_path), "--ppi", "50").returncode == 2


def _cells(*cells: str) -> str:
    return "<w:tbl><w:tr>" + "".join(f"<w:tc>{c}</w:tc>" for c in cells) + "</w:tr></w:tbl>"


def test_one_row_sidebar_table_warns(tmp_path):
    """A one-row table whose cell holds several paragraphs, or long text, is a sidebar (ats.md). Mutation: ignoring the grid flag."""
    several = _cells(_p("Skills") + _p("Python") + _p("SQL"), _p("Experience"))
    long = _cells(_p("x" * 200), _p("Experience"))
    for body in (several, long):
        found = _findings(_docx(tmp_path, body))["docx-tables"]
        assert [lvl for lvl, _ in found] == [Level.WARN] and "sidebar" in found[0][1] and "fix:" in found[0][1]


def test_one_row_short_cells_table_stays_info(tmp_path):
    assert _levels(_docx(tmp_path, _cells(_p("Analyst, Acme"), _p("2019 - 2022"))), "docx-tables") == {Level.INFO}


def test_strict_open_xml_is_a_clean_error(tmp_path):
    """Strict OOXML uses other namespaces: say so instead of reporting an empty extraction. Mutation: removing the check."""
    strict = '<w:document xmlns:w="http://purl.oclc.org/ooxml/wordprocessingml/main"><w:body><w:p><w:r><w:t>x</w:t></w:r></w:p></w:body></w:document>'
    f = tmp_path / "strict.docx"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("word/document.xml", strict)
    with pytest.raises(DocxError, match="Strict Open XML is not supported"):
        read_docx(str(f))
    r = _run("--docx-gates", str(f))
    assert r.returncode == 1 and "Strict Open XML" in r.stderr and "extraction empty" not in r.stdout


def test_contact_regex_is_linear_on_a_long_header(tmp_path):
    """500 000 letters in a header: no quadratic scan. Mutation: dropping the lookbehind and the cap (minutes)."""
    hdr = f"<w:hdr {NS}>{_p('a' * 500_000)}</w:hdr>"
    path = _docx(tmp_path, parts={"word/header1.xml": hdr})
    t = time.perf_counter()
    found = _findings(path)["docx-headers"]
    assert time.perf_counter() - t < 1 and [lvl for lvl, _ in found] == [Level.INFO]


def test_dtd_refused_whatever_the_encoding_or_prefix(tmp_path):
    """The refusal is the parser's, not a byte search. Mutation: the old `b"<!DOCTYPE" in data[:4096]` test passes neither."""
    entity = '<!DOCTYPE d [<!ENTITY a "b">]><w:document xmlns:w="x"><w:body/></w:document>'
    cases = {
        "utf16": ('<?xml version="1.0" encoding="UTF-16"?>' + entity).encode("utf-16"),
        "long-comment": ("<!--" + "x" * 5000 + "-->" + entity).encode(),
    }
    for name, data in cases.items():
        f = tmp_path / f"{name}.docx"
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("word/document.xml", data)
        with pytest.raises(DocxError, match="DOCTYPE"):
            read_docx(str(f))


def _zip_with(path: Path, files: dict[str, str | bytes], compression: int = zipfile.ZIP_DEFLATED) -> str:
    with zipfile.ZipFile(path, "w", compression) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return str(path)


def test_corrupt_compressed_data_is_a_clean_error(tmp_path):
    """A valid central directory over a damaged deflate stream: DocxError, no zlib.error traceback, --json a clean object.
    Mutation: removing zlib.error from ZIP_ERRORS."""
    f = Path(_zip_with(tmp_path / "bad.docx", {"word/document.xml": _doc(_p("hello world " * 400))}))
    raw = bytearray(f.read_bytes())
    start = 30 + len("word/document.xml")          # first byte of the stream: make it an invalid block type
    raw[start] = 0xFF
    f.write_bytes(bytes(raw))
    with pytest.raises(DocxError, match="corrupt"):
        read_docx(str(f))
    r = _run("--docx-gates", str(f), "--json")
    assert r.returncode == 2 and "Traceback" not in r.stderr and json.loads(r.stdout)["verdict"] == "ERROR"


def test_unsupported_compression_is_a_clean_error(tmp_path):
    f = Path(_zip_with(tmp_path / "m.docx", {"word/document.xml": _doc(CLEAN)}, zipfile.ZIP_STORED))
    mutated = bytearray(f.read_bytes())
    mutated[8:10] = (99).to_bytes(2, "little")     # local header: unknown method 99
    cd = mutated.rfind(b"PK\x01\x02")
    mutated[cd + 10:cd + 12] = (99).to_bytes(2, "little")
    f.write_bytes(bytes(mutated))
    with pytest.raises(DocxError):
        read_docx(str(f))


def test_nesting_under_the_cap_completes_quickly(tmp_path):
    """Runs 200 deep and tables 60 deep (3 levels each), both under MAX_XML_DEPTH: a result in under a second.
    Mutation: raising the cap (or removing it) lets the 4000-deep test below run the quadratic walks."""
    body = "<w:p>" + "<w:r>" * 200 + "<w:t>deep</w:t>" + "</w:r>" * 200 + "</w:p>"
    tbl = "<w:tbl><w:tr><w:tc>" * 60 + _p("x") + "</w:tc></w:tr></w:tbl>" * 60
    path = _docx(tmp_path, body + tbl)
    t = time.perf_counter()
    d = read_docx(path)
    assert time.perf_counter() - t < 1 and "deep" in d.text and len(d.tables) == 60


@pytest.mark.parametrize("inner, outer", [("<w:p>" * 4000, "</w:p>" * 4000), ("<w:r>" * 300, "</w:r>" * 300)], ids=["p-4000", "run-300"])
def test_nesting_over_the_cap_is_a_clean_error(tmp_path, inner, outer):
    t = time.perf_counter()
    with pytest.raises(DocxError, match="nesting deeper than 256"):
        read_docx(_docx(tmp_path, inner + "<w:t>x</w:t>" + outer))
    assert time.perf_counter() - t < 1


def test_rows_inside_sdt_are_counted(tmp_path):
    """w:tbl/w:sdt/w:sdtContent/w:tr: three rows, a multi-row WARN, not a one-row INFO. Mutation: findall on direct children."""
    row = "<w:tr><w:tc>" + _p("a") + "</w:tc></w:tr>"
    body = f"<w:tbl><w:sdt><w:sdtContent>{row}{row}{row}</w:sdtContent></w:sdt></w:tbl>"
    path = _docx(tmp_path, body)
    assert read_docx(path).tables[0][1] == 3
    assert [lvl for lvl, _ in _findings(path)["docx-tables"]] == [Level.WARN]


def test_paragraphs_inside_sdt_cell_make_it_not_a_grid(tmp_path):
    cell = "<w:sdt><w:sdtContent>" + _p("one") + _p("two") + "</w:sdtContent></w:sdt>"
    assert _levels(_docx(tmp_path, _cells(cell, _p("x"))), "docx-tables") == {Level.WARN}


def test_main_part_is_resolved_from_rels(tmp_path):
    """The main part is word/document2.xml; its header comes from its own rels (absolute and relative targets).
    Mutation: reading word/document.xml by name."""
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    ot = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    root = f'<Relationships xmlns="{pkg}"><Relationship Id="r1" Type="{ot}/officeDocument" Target="/word/document2.xml"/></Relationships>'
    rels = (f'<Relationships xmlns="{pkg}"><Relationship Id="h" Type="{ot}/header" Target="hdr/h9.xml"/>'
            f'<Relationship Id="f" Type="{ot}/footer" Target="/word/f1.xml"/></Relationships>')
    f = _zip_with(tmp_path / "m.docx", {
        "_rels/.rels": root, "word/document2.xml": _doc(_p("Main part text")), "word/_rels/document2.xml.rels": rels,
        "word/hdr/h9.xml": f"<w:hdr {NS}>{_p('jane@mail.test')}</w:hdr>", "word/f1.xml": f"<w:ftr {NS}>{_p('Page')}</w:ftr>",
        "word/header7.xml": f"<w:hdr {NS}>{_p('unreferenced')}</w:hdr>"})
    d = read_docx(f)
    assert d.text == "Main part text" and [n for n, _ in d.headers] == ["word/hdr/h9.xml", "word/f1.xml"]


def test_rels_target_leaving_the_package_is_refused(tmp_path):
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    root = f'<Relationships xmlns="{pkg}"><Relationship Id="r" Type="x/officeDocument" Target="../../etc/doc.xml"/></Relationships>'
    with pytest.raises(DocxError, match="leaves the package"):
        read_docx(_zip_with(tmp_path / "e.docx", {"_rels/.rels": root, "word/document.xml": _doc(CLEAN)}))


def test_run_letter_spacing_warns_and_paragraph_spacing_does_not(tmp_path):
    """Mutation: reading w:pPr/w:spacing as character spacing (the second case would warn), or ignoring rPr/spacing."""
    run = '<w:p><w:r><w:rPr><w:spacing w:val="60"/></w:rPr><w:t>EDUCATION</w:t></w:r></w:p>'
    para = '<w:p><w:pPr><w:spacing w:before="240" w:after="120" w:val="60"/></w:pPr><w:r><w:t>EDUCATION</w:t></w:r></w:p>'
    found = _findings(_docx(tmp_path, run))["docx-letter-spacing"]
    assert [lvl for lvl, _ in found] == [Level.WARN]
    assert '"EDUCATION" (+3 pt)' in found[0][1] and "letterspacing" in found[0][1] and "Normal" in found[0][1]
    assert _levels(_docx(tmp_path, para), "docx-letter-spacing") == {Level.OK}


def test_style_letter_spacing_is_followed(tmp_path):
    """A character style and a paragraph style with spacing, used in the body; an unused one is not reported."""
    styles = (f'<w:styles {NS}><w:style w:styleId="Wide"><w:rPr><w:spacing w:val="40"/></w:rPr></w:style>'
              '<w:style w:styleId="Head"><w:rPr><w:spacing w:val="20"/></w:rPr></w:style>'
              '<w:style w:styleId="Unused"><w:rPr><w:spacing w:val="90"/></w:rPr></w:style></w:styles>')
    body = ('<w:p><w:r><w:rPr><w:rStyle w:val="Wide"/></w:rPr><w:t>SKILLS</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:pStyle w:val="Head"/></w:pPr><w:r><w:t>EXPERIENCE</w:t></w:r></w:p>' + _p("plain"))
    d = read_docx(_docx(tmp_path, body, parts={"word/styles.xml": styles}))
    assert sorted(d.tracked) == [("EXPERIENCE", 20), ("SKILLS", 40)]


def test_negative_spacing_is_not_letter_tracking(tmp_path):
    run = '<w:p><w:r><w:rPr><w:spacing w:val="-10"/></w:rPr><w:t>CONDENSED</w:t></w:r></w:p>'
    assert read_docx(_docx(tmp_path, run)).tracked == ()


def test_percent_encoded_rels_target_is_decoded(tmp_path):
    """Relationship Targets are URIs: "header%201.xml" is the member "word/header 1.xml". Mutation: no unquote (header lost)."""
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    ot = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    root = f'<Relationships xmlns="{pkg}"><Relationship Id="r" Type="{ot}/officeDocument" Target="word/document.xml"/></Relationships>'
    rels = (f'<Relationships xmlns="{pkg}"><Relationship Id="h" Type="{ot}/header" Target="header%201.xml"/>'
            f'<Relationship Id="x" Type="{ot}/header" Target="http://x.test/h.xml" TargetMode="External"/></Relationships>')
    f = _zip_with(tmp_path / "u.docx", {"_rels/.rels": root, "word/document.xml": _doc(CLEAN), "word/_rels/document.xml.rels": rels,
                                        "word/header 1.xml": f"<w:hdr {NS}>{_p('jane@mail.test')}</w:hdr>"})
    found = _findings(f)["docx-headers"]
    assert [(lvl, m.split(":")[0]) for lvl, m in found] == [(Level.WARN, "word/header 1.xml")]


def _styled(tmp_path, styles: str, body: str, default: str = "") -> str:
    xml = f'<w:styles {NS}>{default}{styles}</w:styles>'
    return _docx(tmp_path, body, parts={"word/styles.xml": xml})


def _sty(sid: str, spacing: int | None = None, based: str | None = None, kind: str = "paragraph") -> str:
    rpr = "" if spacing is None else f'<w:rPr><w:spacing w:val="{spacing}"/></w:rPr>'
    b = "" if based is None else f'<w:basedOn w:val="{based}"/>'
    return f'<w:style w:type="{kind}" w:styleId="{sid}">{b}{rpr}</w:style>'


def _pst(sid: str, run_rpr: str = "", text: str = "HEADING") -> str:
    return f'<w:p><w:pPr><w:pStyle w:val="{sid}"/></w:pPr><w:r>{run_rpr}<w:t>{text}</w:t></w:r></w:p>'


def test_based_on_chain_is_followed_and_cycles_terminate(tmp_path):
    """C basedOn B (spacing 40): WARN. A <-> B cycle with no spacing: terminates, OK. Mutation: no basedOn walk, or no visited set (hang)."""
    chain = _sty("B", 40) + _sty("C", None, "B")
    assert read_docx(_styled(tmp_path, chain, _pst("C"))).tracked == (("HEADING", 40),)
    cycle = _sty("A", None, "B") + _sty("B", None, "A")
    assert read_docx(_styled(tmp_path, cycle, _pst("A"))).tracked == ()
    char = _sty("W1", 20, None, "character") + _sty("W2", None, "W1", "character")
    assert read_docx(_styled(tmp_path, char, _pst("Normal", '<w:rPr><w:rStyle w:val="W2"/></w:rPr>'))).tracked == (("HEADING", 20),)


def test_run_override_beats_paragraph_style(tmp_path):
    """pStyle B (40) with run spacing 0: Normal. Without the override: WARN. Mutation: skipping the run loop / truthy test."""
    styles = _sty("B", 40)
    off = _pst("B", '<w:rPr><w:spacing w:val="0"/></w:rPr>')
    neg = _pst("B", '<w:rPr><w:spacing w:val="-5"/></w:rPr>')
    assert read_docx(_styled(tmp_path, styles, off + neg)).tracked == ()
    assert read_docx(_styled(tmp_path, styles, _pst("B"))).tracked == (("HEADING", 40),)


def test_character_style_beats_paragraph_style(tmp_path):
    styles = _sty("B", 40) + _sty("Zero", 0, None, "character")
    body = _pst("B", '<w:rPr><w:rStyle w:val="Zero"/></w:rPr>')
    assert read_docx(_styled(tmp_path, styles, body)).tracked == ()


def test_doc_defaults_and_default_paragraph_style_apply(tmp_path):
    """docDefaults spacing 20 with no override: WARN; the default paragraph style (w:default) is used when no pStyle.
    Mutation: ignoring rPrDefault."""
    dd = '<w:docDefaults><w:rPrDefault><w:rPr><w:spacing w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults>'
    assert read_docx(_styled(tmp_path, "", _p("plain"), dd)).tracked == (("plain", 20),)
    assert read_docx(_styled(tmp_path, "", _p("plain") + _pst("Z", '<w:rPr><w:spacing w:val="0"/></w:rPr>'), dd)).tracked == (("plain", 20),)
    normal = '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:rPr><w:spacing w:val="30"/></w:rPr></w:style>'
    assert read_docx(_styled(tmp_path, normal, _p("plain"), dd)).tracked == (("plain", 30),)


def test_superscript_digit_columns_value_is_skipped(tmp_path):
    """w:num="\u00b2" passes str.isdigit() but not int(): no traceback. Mutation: back to isdigit()+int()."""
    assert read_docx(_docx(tmp_path, sect='<w:cols w:num="\u00b2"/>')).columns == ()
    run = '<w:p><w:r><w:rPr><w:spacing w:val="\u00b2"/></w:rPr><w:t>X</w:t></w:r></w:p>'
    assert read_docx(_docx(tmp_path, run)).tracked == ()


@pytest.mark.parametrize("text, warns", [("2019-2023", False), ("12.03.2024", False), ("2024-12-17", False),
                                         ("01.02.2020 - 03.04.2021", False), ("514-555-0199", True), ("+33 6 12 34 56 78", True),
                                         ("(514) 555-2019", True), ("12 34 56 78", False), ("+1\u00a0514\u00a0555\u00a00199", True), ("06\u202f12\u202f34\u202f56\u202f78", True),
                                         ("514\u2013555\u20130199", True), ("2019\u20132023", False), ("Ref 123-456-78", False)])
def test_header_dates_are_not_phone_numbers(tmp_path, text, warns):
    """Mutation: dropping the digit count (dates warn) or the date-range exclusion."""
    hdr = f"<w:hdr {NS}>{_p('Resume ' + text)}</w:hdr>"
    lvl = {lvl for lvl, _ in _findings(_docx(tmp_path, parts={"word/header1.xml": hdr}))["docx-headers"]}
    assert lvl == ({Level.WARN} if warns else {Level.INFO})


def test_json_banner_of_a_docx_with_a_warning_has_summary(tmp_path):
    """Mutation: the banner without "mechanical checks" (--json drops `summary`)."""
    r = _run("--docx-gates", _docx(tmp_path, sect='<w:cols w:num="2"/>'), "--json")
    out = json.loads(r.stdout)
    assert out["verdict"] == "PASS" and out["summary"].startswith("PASS with 1 warning")
