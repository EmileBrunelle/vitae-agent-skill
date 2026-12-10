"""Two gates that read a multi-column or whitespace-separated CV wrongly, end to end on a compiled PDF: the section
proximity gate in a body-left / sidebar-right page, and the boundary-ink gate on a page whose sections are separated by
whitespace alone (declared with `<vitae-axis>` metadata, or by a deviceless FAMILY line)."""
from __future__ import annotations

from pathlib import Path

import pytest
from vitae.core import env
from vitae.core.base import DetailRow, Mark
from vitae.verify.groups import PROX_FAIL, check_group_proximity
from vitae.verify.groups.query import typst_values
from vitae.verify.layout import WHITESPACE_ONLY_NOTE, PageFacts, check_whitespace
from vitae.verify.pdf import render_pngs, typst_compile, word_boxes
from vitae.verify.variation import declares_boundary_none

HEAD = '#set page(width: 400pt, height: 300pt, margin: 20pt)\n#set text(font: "Liberation Sans", size: 10pt)\n'
DECLARE = '#metadata((axis: "boundary", value: "none"))<vitae-axis>\n'


@pytest.fixture
def liberation() -> None:
    if "Liberation Sans" not in (env.typst_fonts() or []):
        pytest.skip("Liberation Sans not visible to Typst")


def compile_doc(tmp_path: Path, src: str) -> tuple[Path, Path]:
    typ, pdf = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(src, encoding="utf-8")
    assert typst_compile(str(typ), str(pdf))[0]
    return typ, pdf


def section_ratio(tmp_path: Path, columns: bool, above: int = 16) -> float:
    """Gap above / gap below the title "Profile": the last body line has a taller sidebar line on its baseline."""
    side = "#text(size: 16pt)[Skills]\n" if columns else ""
    body = f"*Role One*\n\n#v({above}pt)\n*Profile*\n\nFirst item\n\nSecond item"
    layout = (f"#grid(columns: (230pt, 1fr), column-gutter: 30pt, [{body}], [{side}Python \\ Rust])" if columns
              else body)
    typ, pdf = compile_doc(tmp_path, HEAD + layout + "\n\n#v(60pt)\n*Skill*\n\nSomething\n")
    wb = word_boxes(str(pdf), with_text=True)
    assert wb is not None
    page = [(b[0], b[1], b[2], b[3], w) for b, w in wb[0]]
    word = {w: p for p in page for w in [p[4]]}
    heads: list[Mark] = [{"kind": "entry", "text": "Role One", "org": "", "page": 1, "x": word["Role"][0], "y": word["Role"][1]}]
    if columns:
        heads.append({"kind": "entry", "text": "Skills", "org": "", "page": 1, "x": word["Skills"][0], "y": word["Skills"][1]})
    secs: list[Mark] = [{"text": "Profile", "page": 1, "y": word["Profile"][1]}]
    detail: list[DetailRow] = []
    check_group_proximity(str(typ), str(pdf), heads=heads, secs=secs, pages=[page], detail=detail)
    return next(r for r in detail if r["kind"] == "sec")["ratio"]


def test_a_sidebar_line_does_not_become_the_block_above_a_body_title(tmp_path: Path, liberation: None) -> None:
    """The same body with and without a taller sidebar line on its last line's baseline: one ratio, not a FAIL."""
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    alone = section_ratio(tmp_path / "one", columns=False)
    beside = section_ratio(tmp_path / "two", columns=True)
    assert alone >= PROX_FAIL
    assert beside == pytest.approx(alone, abs=0.01), (beside, alone)


def test_a_title_really_too_close_in_a_two_column_page_still_fails(tmp_path: Path, liberation: None) -> None:
    assert section_ratio(tmp_path, columns=True, above=-8) < PROX_FAIL


def left_sidebar_ratio(tmp_path: Path, main_title: bool, above: int = 16) -> float:
    """Left sidebar (x=20) beside a main column (x=150): gap above / below "Profile", a title of the main column or,
    with `main_title` False, of the sidebar; the other column has a taller line on the last line's baseline."""
    mine = f"*Role One*\n\n#v({above}pt)\n*Profile*\n\nFirst item\n\nSecond item"
    other = "#text(size: 16pt)[Skills]\nPython \\ Rust"
    cells = f"[{other}], [{mine}]" if main_title else f"[{mine}], [{other}]"     # sidebar first, always
    cols = "(110pt, 1fr)"
    typ, pdf = compile_doc(tmp_path, HEAD + f"#grid(columns: {cols}, column-gutter: 30pt, {cells})\n"
                           + "\n#v(60pt)\n*Skill*\n\nSomething\n")
    wb = word_boxes(str(pdf), with_text=True)
    assert wb is not None
    page = [(b[0], b[1], b[2], b[3], w) for b, w in wb[0]]
    word = {w: p for p in reversed(page) for w in [p[4]]}   # first occurrence of each text; `page` keeps every word ("item" twice)
    heads: list[Mark] = [{"kind": "entry", "text": t, "org": "", "page": 1, "x": word[t.split()[0]][0],
                          "y": word[t.split()[0]][1]} for t in ("Role One", "Skills")]
    secs: list[Mark] = [{"text": "Profile", "page": 1, "y": word["Profile"][1]}]
    detail: list[DetailRow] = []
    check_group_proximity(str(typ), str(pdf), heads=heads, secs=secs, pages=[page], detail=detail)
    return next(r for r in detail if r["kind"] == "sec")["ratio"]


@pytest.mark.parametrize("main_title", [True, False])
def test_a_title_in_either_column_of_a_left_sidebar_page_ignores_the_other_column(
        tmp_path: Path, liberation: None, main_title: bool) -> None:
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    alone = section_ratio(tmp_path / "one", columns=False)
    assert left_sidebar_ratio(tmp_path / "two", main_title) == pytest.approx(alone, abs=0.01)


@pytest.mark.parametrize("main_title", [True, False])
def test_a_title_really_too_close_in_a_left_sidebar_page_still_fails(
        tmp_path: Path, liberation: None, main_title: bool) -> None:
    assert left_sidebar_ratio(tmp_path, main_title, above=-8) < PROX_FAIL


def whitespace_only_page(tmp_path: Path, declare: bool, family: str | None = None, other: str = "") -> tuple[list[tuple[bool, str]], bool]:
    """check_whitespace on a page whose sections are separated by blank space alone (no rule, bar or mark), as the
    verify command calls it: the declaration is read from the compiled source, the family from its FAMILY line."""
    sections = "\n\n#v(12pt)\n".join(f"*Section {n}*\n\nLine one of {n}\n\nLine two of {n}" for n in range(1, 9))
    typ, pdf = compile_doc(tmp_path, (f"// FAMILY: {family}\n" if family else "") + HEAD.replace("height: 300pt", "height: auto") + (DECLARE if declare else "") + other
                           + "#set par(spacing: 0.5em, leading: 0.5em)\n" + sections + "\n")
    axes = typst_values(str(typ), "<vitae-axis>")
    declared = axes is not None and declares_boundary_none(axes)
    wb = word_boxes(str(pdf), with_text=True)
    assert wb is not None
    pngs = render_pngs(str(typ), str(tmp_path))
    assert pngs
    found = list(check_whitespace(pngs[0], boxes=[b for b, _ in wb[0]], family=family, facts=PageFacts(declared_none=declared)))
    return found, declared


def test_undeclared_whitespace_only_boundaries_fail(tmp_path: Path, liberation: None) -> None:
    found, declared = whitespace_only_page(tmp_path, declare=False)
    assert not declared
    assert any(f and "boundaries carry no ink" in m for f, m in found), found


def test_declared_none_is_info_not_fail(tmp_path: Path, liberation: None) -> None:
    found, declared = whitespace_only_page(tmp_path, declare=True)
    assert declared
    assert not any(f for f, _ in found) and any(m.startswith(WHITESPACE_ONLY_NOTE) for _, m in found), found


def test_a_deviceless_family_line_is_not_a_fail_in_a_cv(tmp_path: Path, liberation: None) -> None:
    found, declared = whitespace_only_page(tmp_path, declare=False, family="humanist-quiet")
    assert not declared
    assert not any(f for f, _ in found) and any(m.startswith(WHITESPACE_ONLY_NOTE) for _, m in found), found


def test_one_none_among_other_boundaries_does_not_silence_the_fail(tmp_path: Path, liberation: None) -> None:
    other = '#metadata((axis: "boundary", value: "rule-below"))<vitae-axis>\n'
    found, declared = whitespace_only_page(tmp_path, declare=True, other=other)
    assert not declared
    assert any(f and "boundaries carry no ink" in m for f, m in found), found
