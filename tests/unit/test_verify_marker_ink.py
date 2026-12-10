"""vitae.verify.marker_ink: a bulleted item whose marker zone has no ink is a FAIL, with the cause and the fix."""
import dataclasses
import shutil

import pytest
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


@pytest.mark.typst
def test_markers_with_ink_pass_even_on_a_font_the_table_lacks(tmp_path):
    for kind in ("dot", "square"):
        assert _marker_ink(_ctx(tmp_path, "Libertinus Serif", f'list-marker("{kind}", black)')) == []


@pytest.mark.typst
def test_markers_removed_fail_with_cause_and_fix(tmp_path):
    out = _marker_ink(_ctx(tmp_path, "Libertinus Serif", "bullet-marked(box(width: 4pt))"))
    assert [lvl for lvl, _ in out] == [Level.FAIL]
    msg = out[0][1]
    assert "2 of 2 list item(s) have no marker ink" in msg and "Cause:" in msg and "Fix:" in msg


@pytest.mark.typst
def test_marker_in_the_page_colour_fails(tmp_path):
    out = _marker_ink(_ctx(tmp_path, "Geist", 'list-marker("dot", white)'))
    assert [lvl for lvl, _ in out] == [Level.FAIL]


@pytest.mark.typst
def test_pypdf_fallback_downgrades_to_warn(tmp_path):
    ctx = dataclasses.replace(_ctx(tmp_path, "Geist", "bullet-marked(box(width: 4pt))"), backend="pypdf")
    assert [lvl for lvl, _ in _marker_ink(ctx)] == [Level.WARN]


@pytest.mark.typst
def test_no_lib_marks_is_silent(tmp_path):
    assert _marker_ink(dataclasses.replace(_ctx(tmp_path, "Geist", "[•]"), marks=None)) == []


def test_gate_is_registered_and_needs_the_query():
    assert "marker-ink" in [g.name for g in LAYOUT_GATES]


@pytest.mark.typst
def test_ink_gates_share_one_raster_per_page(tmp_path, monkeypatch):
    """The proximity gate and this one read the same 300 dpi page: one render per page, and a rebuilt PDF is re-rendered."""
    from vitae.verify.groups import ink
    ctx = _ctx(tmp_path, "Libertinus Serif", 'list-marker("dot", black)')
    ink._shared.clear()
    calls: list[int] = []
    real = ink._render_page
    monkeypatch.setattr(ink, "_render_page", lambda pdf, page: calls.append(page) or real(pdf, page))
    first = ink.render_page(ctx.pdf, 1)
    assert _marker_ink(ctx) == [] and ink.render_page(ctx.pdf, 1) is first
    assert calls == [1]
    (tmp_path / "b").mkdir()
    other = _ctx(tmp_path / "b", "Geist", 'list-marker("square", black)')
    shutil.copy(other.pdf, ctx.pdf)   # same path, new bytes
    assert ink.render_page(ctx.pdf, 1) is not first
    assert calls == [1, 1]
    for p in range(2, 6):   # the cache is bounded: the first page is dropped after more than _SHARED_PAGES others
        ink.render_page(ctx.pdf, p)
    assert len(ink._shared) <= ink._SHARED_PAGES


@pytest.mark.typst
def test_raster_key_sees_a_same_size_same_mtime_rebuild_and_a_backend_switch(tmp_path, monkeypatch):
    """A coarse-mtime filesystem keeps size and mtime across a rebuild; the key still changes with content and backend."""
    import os
    from pathlib import Path

    from vitae.verify.groups import ink
    a = _ctx(tmp_path, "Libertinus Serif", 'list-marker("dot", black)')
    pdf = a.pdf
    ink._shared.clear()
    first = ink.render_page(pdf, 1)
    st = os.stat(pdf)
    data = Path(pdf).read_bytes()
    flipped = bytearray(data)
    flipped[len(flipped) // 2 if len(data) <= ink._FINGERPRINT_B * 2 else 100] ^= 0xFF   # same size, other content
    with open(pdf, "wb") as f:
        f.write(flipped)
    os.utime(pdf, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert os.stat(pdf).st_size == st.st_size and os.stat(pdf).st_mtime_ns == st.st_mtime_ns
    real_stat = os.stat
    monkeypatch.setattr(ink.os, "stat", lambda p: st if p == pdf else real_stat(p))   # ctime frozen too: only content differs
    calls: list[int] = []
    monkeypatch.setattr(ink, "_render_page", lambda p, page: calls.append(page) or first)
    ink.render_page(pdf, 1)
    assert calls == [1]
    ink.render_page(pdf, 1)
    assert calls == [1]                                   # same file again: hit
    current = ink.pdf_backend()
    other = "pypdf" if current == "pdfium" else "pdfium"  # a switch to the backend NOT in use (pdfium is the pure-python one)
    monkeypatch.setattr(ink, "pdf_backend", lambda: other)
    ink.render_page(pdf, 1)
    assert calls == [1, 1]                                # backend switch: miss
    monkeypatch.undo()
    monkeypatch.setattr(ink, "_render_page", lambda p, page: calls.append(page) or first)
    ink.render_page(pdf, 1)
    before = len(calls)
    ink.render_page(pdf, 1)
    assert len(calls) == before                           # real stat again: hit
    os.utime(pdf, ns=(st.st_atime_ns, st.st_mtime_ns + 1))
    os.utime(pdf, ns=(st.st_atime_ns, st.st_mtime_ns))     # same size, mtime and bytes, but ctime moved
    ink.render_page(pdf, 1)
    assert len(calls) == before + 1


def _tie_zone(top, bottom, inside):
    """A page where the marker zone's border is half `top` (first row), half `bottom` (last row): a dead tie."""
    from PIL import Image
    from vitae.verify.marker_ink import _K, _X_AFTER, _X_BEFORE, _Y_ABOVE, _Y_BELOW
    x, y = 20.0, 30.0
    box = (int((x - _X_BEFORE) * _K), int((y - _Y_ABOVE) * _K), int((x + _X_AFTER) * _K) + 1, int((y + _Y_BELOW) * _K) + 1)
    im = Image.new("L", (box[2] + 5, box[3] + 5), inside)
    for px in range(box[0], box[2]):
        im.putpixel((px, box[1]), top)
        im.putpixel((px, box[3] - 1), bottom)
    return im, x, y


def test_border_tie_takes_the_first_tone_met_so_the_verdict_is_deterministic():
    """A zone whose border is half one tone, half another has no dominant background: the first tone met (the top row)
    is it. Tones 100 / 160 sit exactly INK_DELTA apart, the inside 40 is ink against 160 only."""
    from vitae.verify.marker_ink import _has_ink
    assert _has_ink(*_tie_zone(100, 160, 40)) is False   # background 100: 40 is within INK_DELTA of it
    assert _has_ink(*_tie_zone(160, 100, 40)) is True    # background 160: 40 is ink
