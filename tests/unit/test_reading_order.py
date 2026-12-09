"""The reading-order measure on hand-written extractions: sections contiguous or not, no PDF involved."""
from __future__ import annotations

import pytest
from vitae.verify.reading_order import check_reading_order, measure

TITLES = ["Experience", "Skills", "Education"]
RAW = ("Ada Lovelace\nEngineer\nExperience\nBuilt engines at Acme\nLed the analytical team\nSkills\nPython\nRust\nGo\n"
       "Education\nMaster of Arts, Oxford\n")


def test_a_contiguous_extraction_has_no_defect() -> None:
    assert check_reading_order(RAW, RAW, TITLES) is None
    got = measure(RAW, RAW, TITLES)
    assert got is not None and got.moved == [] and got.swapped == []


def test_a_sidebar_re_sorted_into_the_experience_section_is_a_defect() -> None:
    default = ("Ada Lovelace\nEngineer\nExperience\nBuilt engines at Acme\nRust\nSkills\nPython\nGo\n"
               "Led the analytical team\nEducation\nMaster of Arts, Oxford\n")
    msg = check_reading_order(RAW, default, TITLES)
    assert msg is not None and "reading order" in msg and "multi-column" in msg and "one column" in msg
    got = measure(RAW, default, TITLES)
    assert got is not None and ("Experience", "ledtheanalyticalteam") in got.moved and ("Skills", "rust") in got.moved


def test_headings_out_of_order_are_a_defect_even_with_few_lines() -> None:
    default = "Ada Lovelace\nSkills\nExperience\nEducation\nPython\n"
    got = measure(RAW, default, TITLES)
    assert got is not None and got.swapped == ["Skills"]
    assert check_reading_order(RAW, default, TITLES) is not None


def test_one_stray_line_is_not_a_defect() -> None:
    default = RAW.replace("Rust\nGo\nEducation\nMaster of Arts, Oxford\n", "Go\nEducation\nMaster of Arts, Oxford\nRust\n")
    assert check_reading_order(RAW, default, TITLES) is None


def test_header_lines_before_the_first_heading_are_not_a_section() -> None:
    default = "Engineer\nAda Lovelace\n" + RAW.split("Engineer\n", 1)[1]
    assert check_reading_order(RAW, default, TITLES) is None


def test_a_numbered_or_split_heading_is_found_and_a_missing_one_is_not_judged() -> None:
    raw = RAW.replace("Experience", "1 Experience").replace("Skills", "[Field]\nSkills")
    assert check_reading_order(raw, raw, TITLES) is None
    assert measure(RAW, RAW, [*TITLES, "Languages"]) is None
    assert measure(RAW, RAW, ["Experience"]) is None


@pytest.mark.parametrize("repeat", ["Python", "Go"])
def test_a_line_repeated_in_the_document_is_not_distinctive(repeat: str) -> None:
    raw = RAW.replace("Led the analytical team", repeat)
    default = raw.replace("Python\nRust\nGo\n", "Rust\n").replace("Education", "Python\nGo\nEducation")
    assert check_reading_order(raw, default, TITLES) is None
