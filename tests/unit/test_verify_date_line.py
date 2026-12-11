"""Entry date line gate: an inline date sits on the head's row or on the first line under the head, within 2pt;
a meta line wrapped before the date fails. Synthetic marks and word boxes (no compilation), plus one compiled CV."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from _marks import revised
from _paths import ROOT
from vitae.core.base import Mark, WordBox
from vitae.verify.groups import check_date_line

H = Mark(kind="entry", text="BSc Biosciences", page=1, x=10.0, y=0.0, dated=True, anchor=True)
D = Mark(kind="date", text="2018", page=1, x=180.0, y=14.0, w=30.0, h=6.3, inline=True)


def WB(x0: float, y0: float, x1: float, y1: float, t: str) -> WordBox:
    return ((x0, y0, x1, y1), t)


# centres: head words 5, meta line 1 at 19, meta line 2 at 33
HEAD1 = WB(10, 0, 40, 10, "BSc")
HEAD2 = WB(42, 0, 100, 10, "Biosciences")
META1 = [WB(10, 14, 60, 24, "College"), WB(62, 14, 100, 24, "Cork")]
DATE_ON_1 = WB(180, 14, 210, 24, "2018")
META2 = WB(10, 28, 60, 38, "rotation")
DATE_ON_2 = WB(180, 28, 210, 38, "2018")


def run(words: list[WordBox], marks: list[Mark] | None = None) -> tuple[list[str], list[str], dict[str, int]]:
    warns: list[str] = []
    stats: dict[str, int] = {}
    fails = check_date_line("", "", marks=marks or [H, D], words=[words], warns=warns, stats=stats)
    return fails, warns, stats


def test_date_on_the_first_line_under_the_head_passes():
    fails, warns, stats = run([HEAD1, HEAD2, *META1, DATE_ON_1])
    assert (fails, warns, stats) == ([], [], {"measured": 1, "unmeasured": 0})


def test_meta_line_wrapped_to_two_lines_with_the_date_on_the_second_fails():
    (msg,), _, _ = run([HEAD1, HEAD2, *META1, META2, DATE_ON_2], [H, revised(D, y=28.0)])
    assert 'meta line of "BSc Biosciences" wraps to 2 lines; the date ends line 2' in msg
    assert "shorten the note, move it to a bullet, or put the date on its own line (date-inline: false)" in msg


def test_three_wrapped_lines_are_counted():
    meta3 = WB(10, 42, 60, 52, "more")
    (msg,), _, _ = run([HEAD1, HEAD2, *META1, META2, meta3, WB(180, 42, 210, 52, "2018")], [H, revised(D, y=42.0)])
    assert "wraps to 3 lines; the date ends line 3" in msg


@pytest.mark.parametrize(("dy", "ok"), [(1.9, True), (2.1, False)])
def test_the_two_point_limit_on_the_line_under_the_head(dy: float, ok: bool):
    date = WB(180, 14 + dy, 210, 24 + dy, "2018")
    fails, _, stats = run([HEAD1, HEAD2, *META1, date])
    assert stats["measured"] == 1
    assert (fails == []) is ok
    if not ok:
        assert "2.1pt off the line under its head" in fails[0]


def test_date_on_the_heads_own_row_passes():
    fails, _, stats = run([HEAD1, HEAD2, WB(110, 0, 140, 10, "2018"), *META1], [H, revised(D, x=110.0, y=0.0)])
    assert (fails, stats["measured"]) == ([], 1)


def test_a_role_wrapped_onto_two_lines_keeps_the_date_on_the_first_line_under_it():
    h = revised(H, text="Senior Biosciences Analyst")
    words = [
        WB(10, 0, 50, 10, "Senior"),
        WB(52, 0, 100, 10, "Biosciences"),
        WB(10, 14, 60, 24, "Analyst"),
        WB(10, 28, 60, 38, "College"),
        WB(180, 28, 210, 38, "2018"),
    ]
    fails, _, stats = run(words, [h, revised(D, y=28.0)])
    assert (fails, stats["measured"]) == ([], 1)


def test_date_alone_on_the_line_under_the_head_passes():
    fails, _, _ = run([HEAD1, HEAD2, DATE_ON_1], [H, D])
    assert fails == []


def test_a_right_flushed_date_is_not_concerned():
    fails, warns, stats = run([HEAD1, HEAD2, *META1, META2, DATE_ON_2], [H, revised(D, y=28.0, inline=False)])
    assert (fails, warns, stats) == ([], [], {"measured": 0, "unmeasured": 0})


def test_an_undated_entry_is_not_concerned():
    fails, _, stats = run([HEAD1, HEAD2, *META1, META2], [revised(H, dated=False), D])
    assert (fails, stats["measured"]) == ([], 0)


def test_an_entry_whose_words_cannot_be_found_is_a_note_not_a_failure():
    fails, warns, stats = run([HEAD1, HEAD2])  # no word under the date marker
    assert fails == [] and "date words not found" in warns[0]
    assert stats == {"measured": 0, "unmeasured": 1}


def test_a_date_on_another_page_than_its_head_is_a_note_not_a_failure():
    fails, warns, stats = run([HEAD1, HEAD2, *META1, DATE_ON_1], [H, revised(D, page=2)])
    assert fails == [] and "not measurable" in warns[0] and stats["unmeasured"] == 1


def test_missing_word_positions_are_a_note(monkeypatch: pytest.MonkeyPatch):
    from vitae.verify.groups import date_line

    monkeypatch.setattr(date_line, "word_boxes", lambda pdf, with_text=False: None)
    warns: list[str] = []
    assert check_date_line("", "x.pdf", marks=[H, D], warns=warns) == []
    assert warns


@pytest.mark.typst
@pytest.mark.skipif(not all(shutil.which(t) for t in ("typst", "pdftotext")), reason="typst CLI / poppler missing")
@pytest.mark.parametrize(
    ("note", "wraps"),
    [
        ("Cork, Ireland", False),
        (
            "Cork, Ireland · Final-year project: biofilm formation by environmental isolates on stainless steel under "
            "routine disinfectant rotation and a second long clause",
            True,
        ),
    ],
)
def test_compiled_meta_entry_wraps_or_not(tmp_path: Path, note: str, wraps: bool):
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ, pdf = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(
        '#import "lib.typ": *\n#set page(width: 12cm, height: auto, margin: 1cm)\n#set text(size: 10pt)\n'
        '#set-date-place("meta")\n'
        f'#entry("BSc Biosciences", "University College Cork", "2018 – 2022", "{note}")\n',
        encoding="utf-8",
    )
    subprocess.run(["typst", "compile", str(typ), str(pdf)], check=True, capture_output=True, text=True)
    stats: dict[str, int] = {}
    fails = check_date_line(str(typ), str(pdf), stats=stats)
    assert stats["measured"] == 1
    assert bool(fails) is wraps
