"""The reading-order gate end to end: compile a résumé, extract it with poppler, and let `_reading_order` judge it.

A single column passes; a text sidebar (a grid of a main column and a side column of short single-line items) FAILs;
the conv9/p2 shape (main on the left, sidebar on the right, education beside the side items) FAILs too; a banner of
an old draw is handled by tests/unit/test_verify_variation.py."""
from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from vitae.core.context import VerifyContext
from vitae.core.level import Level
from vitae.verify.gates import _reading_order, make_context
from vitae.verify.pdf import extract_text, typst_compile

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and shutil.which("pdftotext")), reason="typst CLI + poppler needed")

HEAD = '#set page(width: 400pt, height: 420pt, margin: 20pt)\n#set text(font: "Liberation Sans", size: 9pt)\n'
JOBS = "\n\n".join(f"*Role {i}* \\ Acme {i}, 20{10 + i}\n\nShipped the {i}th analytical engine for the whole team and wrote it up" for i in range(4))
SIDE = " \\ ".join(f"Item{i}" for i in range(8))


def section(title: str, body: str) -> str:
    return f"*{title}*\n\n{body}\n\n"


def build(tmp_path: Path, src: str) -> VerifyContext:
    typ, pdf = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(src, encoding="utf-8")
    assert typst_compile(str(typ), str(pdf))[0]
    return make_context(str(typ), str(pdf), extract_text(str(pdf), "poppler"), src, "poppler", can_query=False)


def with_secs(ctx: VerifyContext, titles: list[str]) -> VerifyContext:
    return replace(ctx, secs=[{"text": t} for t in titles])


def levels(ctx: VerifyContext) -> list[Level]:
    return [lvl for lvl, _ in _reading_order(ctx)]


def test_a_single_column_passes(tmp_path: Path) -> None:
    ctx = with_secs(build(tmp_path, HEAD + section("Experience", JOBS) + section("Skills", SIDE) + section("Education", "Master of Arts, Oxford")),
                    ["Experience", "Skills", "Education"])
    assert levels(ctx) == []


def test_a_text_sidebar_fails_with_the_defect_the_cause_and_the_fix(tmp_path: Path) -> None:
    body = (f"#grid(columns: (1fr, 90pt), column-gutter: 14pt, [{section('Experience', JOBS)}], "
            f"[{section('Skills', SIDE)}])\n" + section("Education", "Master of Arts, Oxford"))
    ctx = with_secs(build(tmp_path, HEAD + body), ["Experience", "Skills", "Education"])
    res = _reading_order(ctx)
    assert res and {lvl for lvl, _ in res} == {Level.FAIL}
    msg = res[0][1]
    assert "multi-column" in msg and "one column" in msg and ("outside their own section" in msg or "out of order" in msg)
    assert any("-layout mode" in m for _, m in res)   # the layout extraction is read too


def test_a_left_sidebar_beside_the_education_fails_too(tmp_path: Path) -> None:
    """The conv9/p2 shape: the side column holds the short items, the main column the jobs and the education."""
    main = section("Experience", JOBS) + section("Education", JOBS.replace("Role", "Degree"))
    body = f"#grid(columns: (90pt, 1fr), column-gutter: 14pt, [{section('Skills', SIDE)}], [{main}])\n"
    ctx = with_secs(build(tmp_path, HEAD + body), ["Skills", "Experience", "Education"])
    assert set(levels(ctx)) == {Level.FAIL}


def test_without_poppler_the_gate_warns_that_it_did_not_run(tmp_path: Path) -> None:
    ctx = replace(with_secs(build(tmp_path, HEAD + section("Experience", JOBS) + section("Skills", SIDE)), ["Experience", "Skills"]), backend="pypdf")
    ((lvl, msg),) = _reading_order(ctx)
    assert lvl is Level.WARN and "not checked" in msg and "pypdf" in msg


def test_one_line_split_by_a_glyph_less_gap_is_a_warning_not_a_fail(tmp_path: Path) -> None:
    """A line cut at a wide gap with no glyph in it (a drawn dot, an `h()`) is read by poppler after the next heading:
    one moved line is below the FAIL threshold (it can be an extractor quirk) but the author is told the line, the
    heading it lands under, the cause and the fix. The same line with a real glyph in the gap says nothing."""
    def doc(gap: str) -> VerifyContext:
        langs = f"English (Native) {gap} Irish (Leaving Cert. level)"
        src = HEAD + section("Languages", langs) + "*Interests*\n\nCoach of a team\n"
        return with_secs(build(tmp_path, src), ["Languages", "Interests"])

    res = _reading_order(doc("#h(8pt)"))
    assert res and {lvl for lvl, _ in res} == {Level.WARN}
    assert any('"Irish (Leaving Cert. level)" belongs to Languages but reads under "Interests"' in m and "wide gap on one baseline" in m and "side column aligned with it" in m
               for _, m in res)
    assert _reading_order(doc("#h(0.5em)•#h(0.5em)")) == []


def test_a_second_column_on_the_same_baseline_gets_the_column_wording_and_no_fail(tmp_path: Path) -> None:
    """Two blocks of one line pushed to opposite edges (`h(1fr)`, the shape a side column sharing a baseline takes in
    the content stream) are cut by poppler like a wide separator: the WARN words both causes and says to use one column."""
    src = HEAD + section("Languages", "English (Native) #h(1fr) Irish (Leaving Cert. level)") + "*Interests*\n\nCoach of a team\n"
    res = _reading_order(with_secs(build(tmp_path, src), ["Languages", "Interests"]))
    assert res and {lvl for lvl, _ in res} == {Level.WARN}
    assert any("a side column aligned with it" in m and "use one column" in m for _, m in res)
