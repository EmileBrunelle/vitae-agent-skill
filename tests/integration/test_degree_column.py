"""Degree label column of lib.typ: entry(label: ...). Placement measured on word boxes, metadata through `typst query`."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from harness import ROOT
from vitae.core.base import WordBox
from vitae.verify.groups import (
    ENTRY_MARKS,
    HEADING_SELECTOR,
    check_date_adjacency,
    typst_marks_and_contact,
    typst_query,
)
from vitae.verify.pdf import typst_compile, word_boxes

CONTEXT = ENTRY_MARKS + ".or(<vitae-sec>).or(" + HEADING_SELECTOR + ")"
HEAD = ('#import "lib.typ": *\n#set page(width: 14cm, height: 9cm, margin: 1.5cm)\n#set text(size: 10pt)\n')
PHD = ('entry("Doctor of Philosophy, Physics", "Princeton University with a Very Long Institution Name for Wrapping Tests",'
       ' "2015 – 2019", "Princeton, NJ", sep: [ · ], entry-order: "org-first", label: "PhD",'
       ' body: list[Thesis on spin glasses][Teaching award])')
BS = 'entry("Bachelor of Science, Computer Engineering", "McGill University", "2011 – 2015", "Montreal", sep: [ · ], label: "BS")'
MSC = 'entry("Master of Science, Robotics", "ETH Zurich", "2019 – 2021", none, label: "MSc", body: list[Deans honour list])'
PLAIN = 'entry("Bachelor of Science, Computer Engineering", "McGill University", "2011 – 2015", "Montreal", sep: [ · ])'


def build(tmp: Path, body: str) -> tuple[Path, bool, str]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp)
    src = tmp / "t.typ"
    src.write_text(HEAD + body, encoding="utf-8")
    ok, err = typst_compile(str(src), str(tmp / "t.pdf"))
    return src, ok, err


def left(ws: list[WordBox], text: str) -> float:
    return next(w for w in ws if w[1].startswith(text))[0][0]


def top(ws: list[WordBox], text: str) -> float:
    return next(w for w in ws if w[1].startswith(text))[0][1]


@pytest.fixture(scope="module")
def doc(toolchain: str, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[WordBox]]:
    tmp = tmp_path_factory.mktemp("degcol")
    src, ok, err = build(tmp, f"#{{ {PHD}; {MSC}; {BS}; set-label-width(2cm); {BS} }}")
    assert ok and "converge" not in err, err
    words = word_boxes(str(tmp / "t.pdf"), with_text=True)
    assert words is not None
    return src, words[0]


def test_label_precedes_the_institution_on_its_line(doc: tuple[Path, list[WordBox]]) -> None:
    _src, ws = doc
    assert left(ws, "PhD") < left(ws, "Princeton")
    assert abs(top(ws, "PhD") - top(ws, "Princeton")) < 3   # same line: the extractor reads "PhD Princeton ..."


def test_lines_and_bullets_share_the_institution_column(doc: tuple[Path, list[WordBox]]) -> None:
    _src, ws = doc
    x = left(ws, "Princeton")
    assert abs(left(ws, "Doctor") - x) < 0.5
    bullet = min(w[0][0] for w in ws if abs(w[0][1] - top(ws, "Thesis")) < 3)
    assert abs(bullet - x) < 0.5
    assert max(w[0][2] for w in ws if abs(w[0][1] - top(ws, "Wrapping")) < 3) <= 14 * 28.3465 - 1.5 * 28.3465 + 0.5   # wraps inside the page column


def test_bullets_of_a_role_first_entry_line_up_under_its_lines(doc: tuple[Path, list[WordBox]]) -> None:
    _src, ws = doc
    bullet = min(w[0][0] for w in ws if abs(w[0][1] - top(ws, "Deans")) < 3)
    assert abs(bullet - left(ws, "Master")) < 0.5


def test_entries_without_a_label_are_unchanged(toolchain: str, tmp_path: Path) -> None:
    _src, ok, err = build(tmp_path, f"#{{ {PLAIN} }}")
    assert ok, err
    ws = word_boxes(str(tmp_path / "t.pdf"), with_text=True)
    assert ws is not None and abs(left(ws[0], "Bachelor") - 1.5 * 28.3465) < 0.5


def test_entry_metadata_is_still_emitted_and_dates_pass(doc: tuple[Path, list[WordBox]]) -> None:
    src, _ws = doc
    marks = typst_query(str(src), ENTRY_MARKS)
    assert marks is not None
    kinds = [m.get("kind") for m in marks]
    assert kinds.count("entry") == 4 and kinds.count("date") == 4
    warns: list[str] = []
    words = word_boxes(str(src.parent / "t.pdf"), with_text=True)
    assert words is not None
    assert check_date_adjacency("", "", marks=marks, warns=warns, words=words, stats={}) == []


@pytest.mark.parametrize("place", ["date-place: \"gutter\"", ""])
def test_label_with_date_gutter_is_refused(toolchain: str, tmp_path: Path, place: str) -> None:
    pre = "set-date-place(\"gutter\"); " if not place else ""
    body = f'#{{ {pre}entry("R", "O", "2015 – 2019", none, label: "BS"{", " + place if place else ""}) }}'
    _src, ok, err = build(tmp_path, body)
    assert not ok and "two left columns" in err


def test_auto_width_is_the_widest_label_of_the_document(toolchain: str, tmp_path: Path) -> None:
    short = 'entry("R", "O", "2015 – 2019", none, label: "BS")'
    longer = 'entry("R", "O", "2015 – 2019", none, label: "Doctorate")'
    _src, ok, err = build(tmp_path, f"#{{ {short}; {longer} }}")
    assert ok and "converge" not in err, err
    ws = word_boxes(str(tmp_path / "t.pdf"), with_text=True)
    assert ws is not None
    xs = [w[0][0] for w in ws[0] if w[1] == "O"]
    assert len(xs) == 2 and abs(xs[0] - xs[1]) < 0.5            # both institutions on one column
    gap = xs[0] - max(w[0][2] for w in ws[0] if w[1].startswith("Doctorate"))
    assert 4 < gap < 9                                          # 0.6em of 10pt text, not a fixed 1.6cm


def test_bullets_outside_body_fail_verify(doc: tuple[Path, list[WordBox]], tmp_path: Path, toolchain: str) -> None:
    from vitae.verify.groups.degree_label import check_label_bullets
    src, _ws = doc
    marks = typst_query(str(src), ENTRY_MARKS)
    assert marks is not None
    assert check_label_bullets(marks) == []
    wrong = f'#{{ {PHD.replace("body: list[Thesis on spin glasses][Teaching award]", "")}; list[Stray bullet] }}'
    wsrc, ok, err = build(tmp_path, "#set list(marker: bullet-marked[•])\n" + wrong)
    assert ok, err
    bad = check_label_bullets(typst_query(str(wsrc), ENTRY_MARKS))
    assert len(bad) == 1 and "body:" in bad[0] and 'degree label "PhD"' in bad[0]
    good = f'#{{ {PHD} }}'
    gsrc, ok, err = build(tmp_path, "#set list(marker: bullet-marked[•])\n" + good)
    assert ok, err
    assert check_label_bullets(typst_query(str(gsrc), ENTRY_MARKS)) == []


def test_native_heading_ends_the_labelled_entry(toolchain: str, tmp_path: Path) -> None:
    from vitae.verify.groups.degree_label import check_label_bullets
    src, ok, err = build(tmp_path, "#set list(marker: bullet-marked[•])\n= Education\n#" + BS + "\n= Awards\n#list[Award]")
    assert ok, err
    marks, _note, _contact = typst_marks_and_contact(str(src), CONTEXT, None)
    assert marks is not None and any(m.get("kind") == "heading" for m in marks)
    assert check_label_bullets(marks) == []


def test_label_width_is_range_checked(toolchain: str, tmp_path: Path) -> None:
    _src, ok, err = build(tmp_path, '#entry("R", "O", "2015 – 2019", none, label: "BS", label-width: 5cm)')
    assert not ok and "0.8cm and 3cm" in err


def _gate(tmp: Path, body: str) -> list[tuple[object, str]]:
    """The real gate path: make_context (the filtered ctx.marks other gates read) then the `degree-label` gate."""
    from vitae.verify.gates import _degree_label, make_context
    from vitae.verify.pdf import extract_text
    src, ok, err = build(tmp, "#set list(marker: bullet-marked[•])\n" + body)
    assert ok, err
    pdf = str(tmp / "t.pdf")
    ctx = make_context(str(src), pdf, extract_text(pdf, "pdfium"), src.read_text(encoding="utf-8"), "pdfium", can_query=True)
    assert ctx.marks is not None
    return list(_degree_label(ctx))


def test_gate_path_native_heading_no_fail(toolchain: str, tmp_path: Path) -> None:
    assert _gate(tmp_path, "= Education\n#" + BS + "\n= Awards\n#list[Award]") == []


def test_gate_path_section_no_fail(toolchain: str, tmp_path: Path) -> None:
    assert _gate(tmp_path, f'#section("Education", [#{BS}])\n#section("Awards", [#list[Award]])') == []


def test_gate_path_stray_bullet_fails_with_label(toolchain: str, tmp_path: Path) -> None:
    out = _gate(tmp_path, f'#section("Education", [#{PHD.split(", body")[0]})\n#list[Stray]])')
    assert len(out) == 1 and 'degree label "PhD"' in out[0][1]
