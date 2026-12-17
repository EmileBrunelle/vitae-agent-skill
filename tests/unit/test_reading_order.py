"""The reading-order measure on hand-written extractions: sections contiguous or not, no PDF involved."""
from __future__ import annotations

import pytest
from vitae.verify.reading_order import ReadingOrder, measure, reading_order_defect, reading_order_warning

TITLES = ["Experience", "Skills", "Education"]
RAW = ("Ada Lovelace\nEngineer\nExperience\nBuilt engines at Acme\nLed the analytical team\nSkills\nPython\nRust\nGo\n"
       "Education\nMaster of Arts, Oxford\n")


def defect(raw: str, text: str, titles: list[str] = TITLES, layout: bool = False) -> str | None:
    return reading_order_defect(measure(raw, text, titles, layout), "-layout" if layout else "default")


def test_a_contiguous_extraction_has_no_defect() -> None:
    assert defect(RAW, RAW) is None
    got = measure(RAW, RAW, TITLES)
    assert got.moved == [] and got.swapped == [] and got.judged == 3 and got.unlocated == []


def test_a_sidebar_re_sorted_into_the_experience_section_is_a_defect_quoted_as_extracted() -> None:
    default = ("Ada Lovelace\nEngineer\nExperience\nBuilt engines at Acme\nRust\nSkills\nPython\nGo\n"
               "Led  the analytical team\nEducation\nMaster of Arts, Oxford\n")
    msg = defect(RAW, default)
    assert msg is not None and "reading order" in msg and "one column" in msg
    assert "multi-column text layout (sidebar, side rail)" in msg and "heading hung beside its body" in msg
    got = measure(RAW, default, TITLES)
    assert ("Experience", "Led the analytical team") in got.moved and ("Skills", "Rust") in got.moved
    assert '"Led the analytical team" (Experience)' in msg   # the original line, not the squashed one


def test_headings_out_of_order_are_a_defect_even_with_few_lines() -> None:
    default = "Ada Lovelace\nSkills\nExperience\nEducation\nPython\n"
    assert measure(RAW, default, TITLES).swapped == ["Skills"]
    assert defect(RAW, default) is not None


def test_one_stray_line_is_not_a_defect() -> None:
    default = RAW.replace("Rust\nGo\nEducation\nMaster of Arts, Oxford\n", "Go\nEducation\nMaster of Arts, Oxford\nRust\n")
    assert defect(RAW, default) is None


def test_one_stray_line_is_a_warning_naming_the_line_the_heading_it_lands_under_the_cause_and_the_fix() -> None:
    default = RAW.replace("Rust\nGo\nEducation\nMaster of Arts, Oxford\n", "Go\nEducation\nMaster of Arts, Oxford\nRust\n")
    got = measure(RAW, default, TITLES)
    assert reading_order_warning(got, "default") == (
        "reading order: 1 line read outside its own section in pdftotext's default mode "
        '("Rust" belongs to Skills but reads under "Education") — cause: a wide glyph-less gap (a drawn separator or a '
        "large gap between two items of one line) splits the line for geometric extractors; fix: put a real text "
        "separator (· or •) between the items or narrow the gap (references/ats.md)"
    )


def test_a_stray_line_before_the_first_heading_is_said_to_read_before_it() -> None:
    default = "Rust\n" + RAW.replace("Rust\n", "")
    msg = reading_order_warning(measure(RAW, default, TITLES), "-layout")
    assert msg is not None and 'belongs to Skills but reads before the first heading' in msg and "-layout mode" in msg


def test_no_warning_without_exactly_one_stray_line() -> None:
    assert reading_order_warning(measure(RAW, RAW, TITLES), "default") is None   # none
    two = RAW.replace("Rust\nGo\nEducation\nMaster of Arts, Oxford\n", "Education\nMaster of Arts, Oxford\nRust\nGo\n")
    assert defect(RAW, two) is not None and reading_order_warning(measure(RAW, two, TITLES), "default") is None   # FAIL instead
    swapped = measure(RAW, "Ada Lovelace\nSkills\nExperience\nEducation\nPython\n", TITLES)
    assert reading_order_warning(swapped, "default") is None   # headings out of order: a FAIL, never a WARN


def test_a_line_cut_into_pieces_with_one_read_after_a_later_heading_is_a_warning_never_a_fail() -> None:
    raw = "Ada\nLanguages\nEnglish (Native) Irish (Leaving Cert. level)\nInterests\nCoach of a team\n"
    cut = "Ada\nLanguages\nEnglish (Native)\nInterests\nCoach of a team\n\nIrish (Leaving Cert. level)\n"
    got = measure(raw, cut, ["Languages", "Interests"])
    assert got.moved == [] and defect(raw, cut, ["Languages", "Interests"]) is None
    assert got.split == [("Languages", "Irish (Leaving Cert. level)", "Interests")]
    msg = reading_order_warning(got, "default")
    assert msg is not None and '"Irish (Leaving Cert. level)" belongs to Languages but reads under "Interests"' in msg
    assert "glyph-less gap" in msg and "real text separator" in msg
    assert reading_order_warning(measure(raw, raw, ["Languages", "Interests"]), "default") is None   # whole line, in place


def test_a_line_cut_into_pieces_all_inside_its_section_is_not_a_defect() -> None:
    raw = "Ada\nLanguages\nEnglish (Native) Irish (Leaving Cert. level)\nInterests\nCoach of a team\n"
    cut = "Ada\nLanguages\nEnglish (Native)\nIrish (Leaving Cert. level)\nInterests\nCoach of a team\n"
    got = measure(raw, cut, ["Languages", "Interests"])
    assert got.split == [] and reading_order_warning(got, "default") is None


def test_header_lines_before_the_first_heading_are_not_a_section() -> None:
    assert defect(RAW, "Engineer\nAda Lovelace\n" + RAW.split("Engineer\n", 1)[1]) is None


def test_a_numbered_or_split_heading_is_found() -> None:
    raw = RAW.replace("Experience", "1 Experience").replace("Skills", "[Field]\nSkills")
    assert defect(raw, raw) is None
    assert measure(raw, raw, TITLES).judged == 3


def test_a_heading_not_located_is_not_judged_and_none_located_is_reported() -> None:
    got = measure(RAW, RAW, [*TITLES, "Languages"])
    assert got.judged == 3 and got.unlocated == ["Languages"]
    assert measure(RAW, RAW, ["Nothing", "Nowhere"]) == ReadingOrder([], [], 0, ["Nothing", "Nowhere"])


@pytest.mark.parametrize("repeat", ["Python", "Go"])
def test_a_line_repeated_in_the_document_is_not_distinctive(repeat: str) -> None:
    raw = RAW.replace("Led the analytical team", repeat)
    default = raw.replace("Python\nRust\nGo\n", "Rust\n").replace("Education", "Python\nGo\nEducation")
    assert defect(raw, default) is None


LAYOUT_OK = ("Ada Lovelace\n\nExperience\n  Built engines at Acme              20 19\n  Led the analytical team\n\n"
             "Skills\n  Python Rust Go\n\nEducation\n  Master of Arts, Oxford\n")


def test_a_single_column_layout_extraction_passes() -> None:
    assert defect(RAW, LAYOUT_OK, layout=True) is None


def test_a_left_sidebar_in_layout_mode_is_a_defect_by_its_headings_order() -> None:
    raw = ("Ada\nSkills\nPython and Rust together\nExperience\nBuilt engines at Acme\nLed the analytical team\n"
           "Education\nMaster of Arts, Oxford\n")
    rows = ("Ada\nSkills                    Experience\nPython and Rust together     Built engines at Acme\n"
            "Education                  Led the analytical team\nMaster of Arts, Oxford\n")
    assert defect(raw, rows, ["Skills", "Experience", "Education"], layout=True) is not None


def test_a_right_sidebar_in_layout_mode_fails() -> None:
    raw = "Ada\nExperience\nBuilt engines at Acme\nLed the analytical team\nSkills\nPython and Rust together\nEducation\nMaster of Arts, Oxford\n"
    rows = ("Ada\nExperience                 Skills\nBuilt engines at Acme       Python and Rust together\n"
            "Led the analytical team\nEducation\nMaster of Arts, Oxford\n")
    assert defect(raw, rows, ["Experience", "Skills", "Education"], layout=True) is not None
