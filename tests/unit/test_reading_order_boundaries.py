"""The reading-order measure on tiny in-memory extractions: where a heading is searched from, which lines are judged,
the boundaries of a section, and the exact FAIL text. No PDF."""

from __future__ import annotations

from vitae.verify.reading_order import ReadingOrder, measure, reading_order_defect

CAUSE = (
    " — cause: a multi-column text layout (sidebar, side rail) or a heading hung beside its body, re-sorted "
    "geometrically by extractors; fix: one column, each title above its body, side content as a section of its own "
    "(references/ats.md)"
)


def test_the_fail_text_is_exact_with_three_samples_cut_at_fifty_characters_and_the_swapped_headings() -> None:
    long = "x" * 60
    got = ReadingOrder(
        moved=[("A", long), ("B", "y"), ("C", "z"), ("D", "w")], swapped=["S1", "S2"], judged=3, unlocated=[]
    )
    assert reading_order_defect(got, "default") == (
        "reading order: 4 line(s) read outside their own section in pdftotext's default mode "
        f'("{"x" * 50}" (A); "y" (B); "z" (C)) and section headings out of order in default mode (S1, S2)' + CAUSE
    )


def test_the_fail_text_with_only_swapped_headings_or_only_moved_lines() -> None:
    assert reading_order_defect(ReadingOrder(moved=[], swapped=["S"], judged=2, unlocated=[]), "-layout") == (
        "reading order: section headings out of order in -layout mode (S)" + CAUSE
    )
    got = ReadingOrder(moved=[("A", "a"), ("B", "b")], swapped=[], judged=2, unlocated=[])
    assert reading_order_defect(got, "-layout") == (
        "reading order: 2 line(s) read outside their own section in pdftotext's -layout mode "
        '("a" (A); "b" (B))' + CAUSE
    )
    assert reading_order_defect(ReadingOrder(moved=[("A", "a")], swapped=[], judged=2, unlocated=[]), "default") is None


def test_a_form_feed_between_pages_ends_the_line() -> None:
    raw = "Ada\nExperience\nBuilt\nLed\nSkills\nPython\n"
    text = "Ada\nExperience\nBuilt\nLed\fSkills\nPython\n"
    got = measure(raw, text, ["Experience", "Skills"])
    assert got == ReadingOrder(moved=[], swapped=[], judged=2, unlocated=[])


def test_a_heading_on_the_first_row_is_found_in_both_extractions() -> None:
    text = "Experience\nBuilt\nSkills\nPython"
    assert measure(text, text, ["Experience", "Skills"]) == ReadingOrder(moved=[], swapped=[], judged=2, unlocated=[])


def test_consecutive_headings_are_both_found() -> None:
    text = "Ada\nExperience\nSkills\nPython\n"
    assert measure(text, text, ["Experience", "Skills"]) == ReadingOrder(moved=[], swapped=[], judged=2, unlocated=[])


def test_a_raw_row_with_a_double_space_is_one_cell_not_a_heading() -> None:
    raw = "Ada\nExperience\nBuilt  Skills\nreal line\nSkills\nPython\n"
    assert measure(raw, raw, ["Experience", "Skills"]) == ReadingOrder(moved=[], swapped=[], judged=2, unlocated=[])


def test_each_heading_is_searched_after_the_previous_one_in_the_raw_order() -> None:
    raw = "Skills\nExperience\nBuilt\nSkills\nPython\n"
    got = measure(raw, raw, ["Experience", "Skills"])
    # the raw Skills is the second one (after Experience); only the lines between the headings count as Experience's
    assert got.moved == [("Experience", "Built")]
    assert got.swapped == ["Skills"]


def test_a_title_found_only_as_the_start_of_a_row_is_searched_after_the_previous_one() -> None:
    raw = "Skills overview\nExperience\nBuilt\nSkills: Python\nGo\n"
    got = measure(raw, "Ada\n" + raw, ["Experience", "Skills"])
    assert got.judged == 2 and got.unlocated == []
    only_prefix = "Experience\nBuilt\nSkills: Python\nGo\n"
    assert measure(only_prefix, only_prefix, ["Experience", "Skills"]) == ReadingOrder(
        moved=[], swapped=[], judged=2, unlocated=[]
    )


def test_a_heading_missing_from_one_extraction_only_is_not_judged() -> None:
    raw = "Ada\nExperience\nBuilt\nSkills\nPython\n"
    no_skills = "Ada\nExperience\nBuilt\nPython\n"
    assert measure(raw, no_skills, ["Experience", "Skills"]) == ReadingOrder(
        moved=[], swapped=[], judged=1, unlocated=["Skills"]
    )
    assert measure(no_skills, raw, ["Experience", "Skills"]) == ReadingOrder(
        moved=[], swapped=[], judged=1, unlocated=["Skills"]
    )


def test_two_headings_on_one_layout_row_are_not_swapped() -> None:
    raw = "Ada\nExperience\nBuilt engines at Acme\nSkills\nPython and Rust\n"
    layout = "Ada\nExperience      Skills\nBuilt engines at Acme      Python and Rust\n"
    assert measure(raw, layout, ["Experience", "Skills"], layout=True).swapped == []


def test_a_line_beside_its_own_heading_in_layout_mode_is_read_outside_the_section() -> None:
    raw = "Ada\nExperience\nBuilt engines at Acme\nLed the analytical team\nSkills\nPython and Rust\n"
    layout = "Ada\nExperience      Built engines at Acme\nLed the analytical team\nSkills\nPython and Rust\n"
    got = measure(raw, layout, ["Experience", "Skills"], layout=True)
    assert got.moved == [("Experience", "Experience Built engines at Acme")]


def test_a_layout_line_of_eight_characters_is_judged_and_seven_is_not() -> None:
    def moved(line: str) -> list[tuple[str, str]]:
        raw = f"Ada\nExperience\n{line}\nSkills\nPython and Rust\n"
        layout = f"Ada\nExperience\nSkills\nPython and Rust   {line}\n"
        return measure(raw, layout, ["Experience", "Skills"], layout=True).moved

    assert moved("Pythonic") == [("Experience", "Python and Rust Pythonic")]
    assert moved("Python!") == []


def test_blank_and_heading_like_lines_are_never_judged_and_the_next_line_still_is() -> None:
    raw = "Ada\nExperience\nBuilt\n\nSkill\nLed the team\nSkills\nPython"
    text = "Ada\nExperience\nBuilt\nSkills\nPython\nSkill\nLed the team\n"
    got = measure(raw, text, ["Experience", "Skills"])
    assert got.moved == [("Experience", "Led the team")]


def test_a_line_repeated_in_the_document_is_never_judged_even_when_every_copy_is_out_of_place() -> None:
    raw = "Ada\nExperience\nBuilt\nRust\nEducation\nMaster\nRust\n"
    text = "Ada\nExperience\nBuilt\nEducation\nMaster\nRust\nRust\n"
    assert measure(raw, text, ["Experience", "Education"]).moved == []


def test_a_default_line_is_compared_whole_not_as_a_part_of_another_row() -> None:
    raw = "Ada\nExperience\nBuilt\nRust\nEducation\nMaster\n"
    text = "Ada\nExperience\nBuilt\nEducation\nMaster\nTrusty\n"
    assert measure(raw, text, ["Experience", "Education"]).moved == []


def test_moved_lines_are_sorted_by_the_line_not_by_the_section() -> None:
    raw = "Ada\nExperience\nZed\nSkills\nAlpha\nEducation\nMaster\n"
    text = "Ada\nExperience\nSkills\nEducation\nMaster\nAlpha\nZed\n"
    got = measure(raw, text, ["Experience", "Skills", "Education"])
    assert got.moved == [("Skills", "Alpha"), ("Experience", "Zed")]
