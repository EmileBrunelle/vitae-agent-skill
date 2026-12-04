"""vitae.verify.marker_ink: a bulleted item whose marker zone has no ink is a FAIL, with the cause and the fix."""
import dataclasses
import shutil

import typst
from _paths import ROOT
from vitae.core.level import Level
from vitae.verify import pdf
from vitae.verify.gates import LAYOUT_GATES, _marker_ink, make_context

HEAD = '#import "lib.typ": *\n#set page(width: 300pt, height: 120pt, margin: 20pt)\n'


def _ctx(tmp_path, font, marker):
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    src = (HEAD + f'#set text(font: "{font}", size: 11pt)\n#set list(marker: {marker}, indent: 0pt, body-indent: 8pt)\n'
           "- First bullet\n- Second bullet\n")
    typ = tmp_path / "m.typ"
    typ.write_text(src, encoding="utf-8")
    out = tmp_path / "m.pdf"
    typst.compile(str(typ), output=str(out))
    return make_context(str(typ), str(out), pdf.extract_text(str(out), "pdfium"), src, "pdfium", can_query=True)


def test_markers_with_ink_pass_even_on_a_font_the_table_lacks(tmp_path):
    for kind in ("dot", "square"):
        assert _marker_ink(_ctx(tmp_path, "Libertinus Serif", f'list-marker("{kind}", black)')) == []


def test_markers_removed_fail_with_cause_and_fix(tmp_path):
    out = _marker_ink(_ctx(tmp_path, "Libertinus Serif", "bullet-marked(box(width: 4pt))"))
    assert [lvl for lvl, _ in out] == [Level.FAIL]
    msg = out[0][1]
    assert "2 of 2 list item(s) have no marker ink" in msg and "Cause:" in msg and "Fix:" in msg


def test_marker_in_the_page_colour_fails(tmp_path):
    out = _marker_ink(_ctx(tmp_path, "Geist", 'list-marker("dot", white)'))
    assert [lvl for lvl, _ in out] == [Level.FAIL]


def test_pypdf_fallback_downgrades_to_warn(tmp_path):
    ctx = dataclasses.replace(_ctx(tmp_path, "Geist", "bullet-marked(box(width: 4pt))"), backend="pypdf")
    assert [lvl for lvl, _ in _marker_ink(ctx)] == [Level.WARN]


def test_no_lib_marks_is_silent(tmp_path):
    assert _marker_ink(dataclasses.replace(_ctx(tmp_path, "Geist", "[•]"), marks=None)) == []


def test_gate_is_registered_and_needs_the_query():
    assert "marker-ink" in [g.name for g in LAYOUT_GATES]
