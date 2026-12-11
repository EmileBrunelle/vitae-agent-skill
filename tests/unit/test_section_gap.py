"""Section gap and section-proximity coverage, on synthetic marks and words (no compilation): the title -> first line
WARN, the "not measured" WARN that replaces silence, and --tune keeping `below` under the cap while it stretches gaps."""
from pathlib import Path

import pytest
from _paths import SKILL_ROOT
from test_verify_groups import head, line, sec
from vitae.core.base import SecMeasure
from vitae.core.level import Level
from vitae.verify import groups, tune
from vitae.verify.groups.section_gap import SECTION_BELOW_MAX_EM, SECTION_GAP_MAX_EM, section_gap_finding
from vitae.verify.typst import body_size_span, doc_body_size, doc_par_list_size


def row(after: float, text: str = "Experience") -> SecMeasure:
    return SecMeasure(text=text, page=1, before=after, after=after, ratio=1.0)


# ---------------------------------------------------------------- the finding

def test_gallery_gap_passes_and_the_witness_gap_is_caught() -> None:
    # 1.53 em (clause-index, the widest of the 14 gallery families) passes; 2.2 em (the conv12 witness) does not
    clause = section_gap_finding([row(1.53 * 10.5)], 10.5)
    assert clause is not None and clause[0] is Level.OK
    got = section_gap_finding([row(2.2 * 11)], 11.0)
    assert got is not None and got[0] is Level.WARN


def test_the_limit_itself_is_allowed_and_one_point_more_is_not() -> None:
    size = 10.0
    limit = SECTION_GAP_MAX_EM * size
    ok, over = section_gap_finding([row(limit)], size), section_gap_finding([row(limit + 0.5)], size)
    assert ok is not None and ok[0] is Level.OK
    assert over is not None and over[0] is Level.WARN


def test_nan_gap_counts_as_too_wide() -> None:
    got = section_gap_finding([row(float("nan"))], 10.0)
    assert got is not None and got[0] is Level.WARN


def test_message_gives_the_cause_and_the_fix() -> None:
    got = section_gap_finding([row(30.0, "Experience"), row(10.0, "Skills")], 10.0)
    assert got is not None
    assert got[1].startswith("section gap: 1/2 titles")
    assert '"Experience": 30.0pt = 3.0 em of the 10pt body' in got[1]
    assert "lower `below` in section(), or let --tune scale `above` rather than `below`" in got[1]


def test_no_title_gives_no_finding() -> None:
    assert section_gap_finding([], 10.0) is None


@pytest.mark.parametrize("size", [None, 0.0])
def test_unknown_body_size_says_not_measured(size: float | None) -> None:
    got = section_gap_finding([row(30.0)], size)
    assert got is not None and got[0] is Level.WARN
    assert got[1].startswith("section gap not measured: body size unknown")


def test_a_root_assert_before_the_size_does_not_hide_the_body_size(tmp_path: Path) -> None:
    src = '#let k = 1\n#assert(k == 1, message: "k")\n#set text(size: 10.5pt)\n#set par(leading: 0.5em)\nBody\n'
    assert doc_body_size(src) == 10.5 and body_size_span(src) is not None
    assert doc_par_list_size(src)[0] == 0.5
    multi = '#assert(\n  true,\n  message: "x",\n)\n#set text(size: 9pt)\nBody\n'
    assert doc_body_size(multi) == 9.0


def test_real_content_still_ends_the_preamble() -> None:
    assert doc_body_size("#assert(true)\nBody\n#set text(size: 9pt)\n") is None


def test_clause_index_body_size_is_read() -> None:
    text = (SKILL_ROOT / "templates/families/clause-index/resume.typ").read_text(encoding="utf-8")
    assert doc_body_size(text) == 10.5


def test_a_cv_without_a_readable_body_size_warns_through_the_gate(tmp_path: Path) -> None:
    src = _cv(tmp_path, "plain\n")
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0)], secs=[sec("EDU", 50)], pages=[_page(8)])
    assert _levels(out, "section gap not measured: body size unknown") == [Level.WARN]


# ---------------------------------------------------------------- through check_group_proximity

def _cv(tmp_path: Path, source: str) -> str:
    p = tmp_path / "cv.typ"
    p.write_text(source, encoding="utf-8")
    return str(p)


def _levels(out: list[tuple[Level, str]], needle: str) -> list[Level]:
    return [lv for lv, msg in out if needle in msg]


def _page(after: float) -> list:
    """Role, org, bullet, then a title with `after` pt of gap to its first line (title 12pt above the block before)."""
    return [line("Role", 0), line("Org", 12), line("Bullet", 24), line("EDU", 50), line("Item", 60 + after)]


def test_a_wide_title_gap_warns_through_the_gate(tmp_path: Path) -> None:
    src = _cv(tmp_path, "#set text(size: 10pt)\n")
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0)], secs=[sec("EDU", 50)], pages=[_page(30)])
    assert _levels(out, "section gap") == [Level.WARN]


def test_a_tight_title_gap_does_not_warn(tmp_path: Path) -> None:
    src = _cv(tmp_path, "#set text(size: 10pt)\n")
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0)], secs=[sec("EDU", 50)], pages=[_page(8)])
    assert _levels(out, "section gap") == [Level.OK]


def test_titles_without_a_mark_are_never_silent(tmp_path: Path) -> None:
    src = _cv(tmp_path, '#set text(size: 10pt)\n#section("Education")[x]\n#section("Work")[y]\n')
    words = [line("Role", 0), line("Org", 12), line("Bullet", 24), line("Next", 50), line("Last", 62)]
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0), head("Next", 50)], secs=[], pages=[words])
    assert _levels(out, "section proximity not measured: 2 section title(s) carry no <vitae-sec> mark") == [Level.WARN]


def test_a_document_without_section_calls_has_nothing_to_report(tmp_path: Path) -> None:
    src = _cv(tmp_path, "#set text(size: 10pt)\nplain\n")
    words = [line("Role", 0), line("Org", 12), line("Bullet", 24), line("Next", 50), line("Last", 62)]
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0), head("Next", 50)], secs=[], pages=[words])
    assert _levels(out, "section proximity not measured") == []


def test_marked_titles_with_no_line_around_them_warn(tmp_path: Path) -> None:
    # the title is the last line of the column: nothing below it to measure against
    src = _cv(tmp_path, "#set text(size: 10pt)\n")
    words = [line("Role", 0), line("Org", 12), line("Bullet", 24), line("Next", 50), line("EDU", 80)]
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0), head("Next", 50)], secs=[sec("EDU", 80)],
                                       pages=[words])
    assert _levels(out, "section proximity not measured: 1 of 1 section title(s)") == [Level.WARN]


def test_a_rail_title_beside_the_body_is_by_design_not_a_warning(tmp_path: Path) -> None:
    src = _cv(tmp_path, "#set text(size: 10pt)\n")
    words = [line("Role", 0, x=100), line("Org", 12, x=100), line("Bullet", 24, x=100), line("Next", 50, x=100),
             line("RAIL", 30, x=10, w=30)]
    out = groups.check_group_proximity(src, "", heads=[head("Role", 0, x=100), head("Next", 50, x=100)],
                                       secs=[sec("RAIL", 30, x=10)], pages=[words])
    assert _levels(out, "section proximity not measured") == []


def test_calibration_constants_keep_their_order() -> None:
    # below + ~0.35 em of title offset must still fit under the gap limit, or tune could hand out a WARN
    assert SECTION_BELOW_MAX_EM + 0.35 <= SECTION_GAP_MAX_EM


# ---------------------------------------------------------------- --tune keeps `below` under the cap

SRC = ("#let rhythm = 1.0\n#set text(size: 10pt)\n#set par(leading: 0.6em, spacing: 0.7em)\n"
       "#let section(t, body) = lib-section(t, body,\n  above: 14pt, below: {below}pt, rhythm: rhythm, accent: x)\n")


def _below(text: str) -> float:
    m = tune._SECTION_BELOW.search(text)
    assert m is not None
    return float(m.group(2))


def test_growing_the_rhythm_never_pushes_below_past_the_cap() -> None:
    out = tune._with_gap_scale(SRC.format(below=12), 1.5)
    assert _below(out) * 1.5 <= SECTION_BELOW_MAX_EM * 10 + 1e-9          # 15pt, not 18pt
    assert _below(out) == pytest.approx(10.0)
    assert "rhythm = 1.5" in out and "above: 14pt" in out                 # `above` keeps scaling through the rhythm


def test_a_below_under_the_cap_is_left_alone() -> None:
    out = tune._with_gap_scale(SRC.format(below=8), 1.5)                  # 8 x 1.5 = 12 <= 15
    assert _below(out) == 8.0


def test_a_below_already_past_the_cap_is_never_grown() -> None:
    out = tune._with_gap_scale(SRC.format(below=20), 1.3)                 # designed gap 20pt: it must not become 26pt
    assert _below(out) * 1.3 <= 20.0 + 1e-9
    assert _below(out) * 1.3 > 19.9


def test_shrinking_the_rhythm_keeps_below() -> None:
    assert _below(tune._with_gap_scale(SRC.format(below=12), 0.95)) == 12.0


def test_no_explicit_body_size_leaves_below_alone() -> None:
    src = SRC.format(below=12).replace("#set text(size: 10pt)\n", "")
    assert _below(tune._with_gap_scale(src, 1.5)) == 12.0


@pytest.mark.parametrize("family", ["hard-edge", "bold-display", "engraved-card", "keyline-corporate"])
def test_shipped_families_hold_below_at_the_top_of_the_rhythm_range(family: str) -> None:
    text = (SKILL_ROOT / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8")
    out = tune._with_gap_scale(text, tune.RHYTHM_HI)
    size = tune.doc_body_size(text)
    assert size is not None
    assert _below(out) * tune.RHYTHM_HI <= SECTION_BELOW_MAX_EM * size + 1e-6
