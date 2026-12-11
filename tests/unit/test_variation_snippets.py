"""variation_snippets on exact outputs, no Typst: the line each pick turns into, the note that follows it, the bounds."""

from __future__ import annotations

import math

import pytest
from vitae.variation_snippets import (
    ASSUMED_LONGEST_WORD,
    DATE_PT,
    GLYPH_EM,
    GUTTER_MAX_CM,
    GUTTER_MIN_CM,
    GUTTER_PAD_PT,
    PT_PER_CM,
    _blocks,
    _chain,
    _date_style_code,
    _hand_code,
    _ink,
    _page,
    _style_code,
    gutter_width_cm,
    hue_degrees,
    lib_code,
    longest_word,
    snippets,
)

BODY_HAVE = {"Karla", "Adwaita Sans", "IBM Plex Sans", "Liberation Sans", "Archivo"}


def test_longest_word_counts_words_not_dates_and_is_zero_for_none() -> None:
    assert longest_word([]) == 0
    assert longest_word(["", "  "]) == 0
    assert longest_word(["Sept 2020 - present"]) == 7
    assert longest_word(["ab cd", "abc"]) == 3
    assert longest_word(["x"]) == 1


def _sized_cm(n: int) -> float:
    """The width that holds an n-character date word, from the module's own constants, before the bounds."""
    return math.ceil((n * GLYPH_EM * DATE_PT + GUTTER_PAD_PT) / PT_PER_CM * 10) / 10


def test_gutter_width_is_assumed_for_no_word_and_clamped() -> None:
    assumed = min(GUTTER_MAX_CM, max(GUTTER_MIN_CM, _sized_cm(ASSUMED_LONGEST_WORD)))
    assert gutter_width_cm([]) == assumed
    assert gutter_width_cm(["", " "]) == assumed  # no word: the assumed length, not zero
    assert gutter_width_cm(["a"]) == GUTTER_MIN_CM  # the lower bound
    assert gutter_width_cm(["a" * (ASSUMED_LONGEST_WORD + 1)]) == _sized_cm(ASSUMED_LONGEST_WORD + 1)
    assert gutter_width_cm(["a" * (ASSUMED_LONGEST_WORD + 2)]) == _sized_cm(ASSUMED_LONGEST_WORD + 2)
    assert GUTTER_MIN_CM < _sized_cm(ASSUMED_LONGEST_WORD + 1) < _sized_cm(ASSUMED_LONGEST_WORD + 2) < GUTTER_MAX_CM
    # the upper bound: the first word length whose size exceeds it is cut, the one before is not
    over = next(n for n in range(1, 200) if _sized_cm(n) > GUTTER_MAX_CM)
    assert gutter_width_cm(["a" * (over - 1)]) == _sized_cm(over - 1)
    assert gutter_width_cm(["a" * over]) == GUTTER_MAX_CM
    assert gutter_width_cm(["a" * 200]) == GUTTER_MAX_CM


def test_hue_degrees_reads_the_number_after_the_last_colon() -> None:
    assert hue_degrees("teal:182") == 182
    assert hue_degrees("a:b:7") == 7


def test_chain_without_installed_set_or_class_has_no_mates() -> None:
    assert _chain("Karla", frozenset({"Karla", "Adwaita Sans"}), "bodyf", None) == '("Karla", ..bodyf)'
    assert _chain("Unknown Face", frozenset({"Karla"}), "bodyf", BODY_HAVE) == '("Unknown Face", ..bodyf)'


def test_chain_takes_at_most_two_sorted_mates_of_the_class_from_the_same_pool() -> None:
    pool = frozenset({"Karla", "Adwaita Sans", "IBM Plex Sans", "Liberation Sans"})
    assert _chain("Karla", pool, "bodyf", BODY_HAVE) == '("Karla", "Adwaita Sans", "IBM Plex Sans", ..bodyf)'
    # a face outside the pool is never a mate, a missing one neither
    assert _chain("Karla", frozenset({"Karla"}), "bodyf", BODY_HAVE) == '("Karla", ..bodyf)'
    assert _chain("Karla", pool, "bodyf", {"Karla", "Liberation Sans"}) == '("Karla", "Liberation Sans", ..bodyf)'


def test_chain_strips_the_optical_size_and_emits_the_installed_mate_name() -> None:
    pool = frozenset({"Newsreader", "Caladea", "Alegreya"})
    have = {"Newsreader 16pt", "Caladea 12pt"}
    assert _chain("Newsreader 16pt", pool, "dispf", have) == '("Newsreader 16pt", "Caladea 12pt", ..dispf)'


def test_style_code_lines_are_exact() -> None:
    picks = {"entry-order": "date-first", "org-style": "italic", "entry-sep": "bar"}
    assert _style_code(picks, None, None) == {
        "entry-order": '#set-entry-order("date-first")',
        "org-style": '#set-org-style("italic")',
        "entry-sep": '#set-entry-sep("bar")',
    }
    assert _style_code({}, None, None) == {}


def test_style_code_faces_use_their_pool_and_the_family_tuple() -> None:
    out = _style_code({"heading-face": "Archivo", "body-face": "Karla"}, None, None)
    assert out == {"heading-face": '#let dispf = ("Archivo", ..dispf)', "body-face": '#let bodyf = ("Karla", ..bodyf)'}
    have = {"Karla", "Adwaita Sans"}
    assert (
        _style_code({"body-face": "Karla"}, None, have)["body-face"]
        == '#let bodyf = ("Karla", "Adwaita Sans", ..bodyf)'
    )


@pytest.mark.parametrize(("style", "accent"), [("plain", ""), ("centered", ""), ("banded", ", accent: accent")])
def test_header_style_passes_an_accent_unless_plain_or_centered(style: str, accent: str) -> None:
    assert (
        _style_code({"header-style": style}, None, None)["header-style"]
        == f'#header-frame(style: "{style}"{accent})[...]'
    )


def test_bullet_line_by_ink_and_family() -> None:
    assert "bullet" not in _style_code({"bullet": "family"}, None, None)
    assert "bullet" not in _style_code({}, None, None)
    assert (
        _style_code({"bullet": "dot"}, None, None)["bullet"]
        == '#show: set-bullet.with("dot", ink: "accent", accent: accent)'
    )
    assert (
        _style_code({"bullet": "dot"}, "color-band", None)["bullet"]
        == '#show: set-bullet.with("dot", ink: "accent", accent: accent2)'
    )
    assert (
        _style_code({"bullet": "dash", "bullet-ink": "body"}, "color-band", None)["bullet"]
        == '#show: set-bullet.with("dash", ink: "body")'
    )


def test_ink_fills() -> None:
    assert _ink("accent") == ", fill: accent"
    assert _ink("muted") == ", fill: luma(110)"
    assert _ink("body") == ""


def test_date_style_code_by_ink() -> None:
    assert _date_style_code("bold-muted", None) == '#set-date-style(weight: "bold", style: "normal", ink: "muted")'
    assert _date_style_code("italic-muted", None) == '#set-date-style(weight: "regular", style: "italic", ink: "muted")'
    assert _date_style_code("regular-body", None) == '#set-date-style(weight: "regular", style: "normal", ink: "body")'
    assert _date_style_code("bold-accent", None) == '#set-date-style(weight: "bold", style: "normal", ink: accent)'
    assert (
        _date_style_code("bold-accent", "color-band")
        == '#set-date-style(weight: "bold", style: "normal", ink: accent2)'
    )
    assert _date_style_code("bold-muted", "color-band").endswith('ink: "muted")')


def test_hand_code_lines_are_exact() -> None:
    picks = {"heading-weight": "bold", "rule-weight": "medium", "name-weight": "light", "name-case": "caps"}
    assert _hand_code(picks, None) == {
        "heading-weight": '#let heading-weight = "bold"',
        "rule-weight": "#let rule-weight = 0.9pt",
        "name-weight": '#let name-weight = "light"',
        "name-case": "#let name-case(it) = upper(it)",
    }
    assert _hand_code({"name-case": "as-is"}, None)["name-case"] == "#let name-case(it) = it"
    assert _hand_code({"rule-weight": "hairline"}, None)["rule-weight"] == "#let rule-weight = 0.4pt"
    assert _hand_code({"rule-weight": "heavy"}, None)["rule-weight"] == "#let rule-weight = 1.6pt"
    assert _hand_code({}, None) == {}


def test_specline_lines() -> None:
    assert _hand_code({"specline": "none"}, None) == {"specline": "// specline=none: no keyword line under the name"}
    assert (
        _hand_code({"specline": "accent"}, None)["specline"]
        == '#let specline-st = it => text(weight: "bold", fill: accent, it)'
    )
    assert (
        _hand_code({"specline": "muted"}, None)["specline"]
        == '#let specline-st = it => text(weight: "regular", fill: luma(110), it)'
    )
    assert _hand_code({"specline": "plain"}, None)["specline"] == '#let specline-st = it => text(weight: "regular", it)'


def test_blocks_exact() -> None:
    assert _blocks({}) == {}
    assert _blocks({"languages-form": "bars"}) == {"languages-form": '#languages(pairs, form: "bars")'}
    assert _blocks({"skills-form": "chips"}) == {"skills-form": '#skills(groups, form: "chips")'}
    folded = _blocks({"languages-form": "in-skills", "skills-form": "chips"})
    assert (
        folded["languages-form"] == "// languages-form=in-skills: the languages ride in the skills block (skills-form)"
    )
    assert folded["skills-form"] == (
        '#skills((..groups, languages(pairs, form: "in-skills", label: "Languages")), form: "chips")'
    )
    assert "languages-form" not in _blocks({"skills-form": "chips"})
    assert "skills-form" not in _blocks({"languages-form": "bars"})


def test_skills_label_and_gap_arguments() -> None:
    assert _blocks({"skills-form": "chips", "skills-label": "accent"})["skills-form"] == (
        '#skills(groups, form: "chips", label-style: "accent", accent: accent)'
    )
    assert _blocks({"skills-form": "chips", "skills-label": "bold"})["skills-form"] == (
        '#skills(groups, form: "chips", label-style: "bold")'
    )
    assert _blocks({"skills-form": "chips", "skills-gap": "tight"})["skills-form"] == (
        '#skills(groups, form: "chips", label-gap: 0.18em)'
    )
    assert _blocks({"skills-form": "chips", "skills-label": "bold", "skills-gap": "open"})["skills-form"] == (
        '#skills(groups, form: "chips", label-style: "bold", label-gap: 0.4em)'
    )
    # a label or gap alone, without a skills form, draws nothing
    assert _blocks({"skills-label": "bold", "skills-gap": "open"}) == {}


def test_page_exact() -> None:
    assert _page({}) == {}
    assert _page({"layout": "single"}) == {
        "layout": '#page-frame(layout: "single", head: head, side: side, main: main)'
    }
    framed = _page({"layout": "single", "margins": "wide"})
    assert framed == {
        "layout": '#page-frame(layout: "single", head: head, side: side, main: main, margins: "wide")',
        "margins": '#set page(margin: page-margins("wide"))',
    }
    assert _page({"margins": "wide"}) == {"margins": '#set page(margin: page-margins("wide")); #margins-axis("wide")'}


def test_lib_code_exact_lines() -> None:
    picks = {
        "accent-role": "rules",
        "boundary": "rule-above",
        "meta-style": "muted",
        "contact-style": "icons",
        "contact-layout": "split",
        "date-place": "above",
        "date-style": "bold-muted",
    }
    assert lib_code(picks) == {
        "accent-role": '#set-accent-role("rules", accent: accent)',
        "boundary": '#set-boundary("rule-above")',
        "meta-style": '#set-meta-style("muted")',
        "contact-style": '#set-contact-style("icons")',
        "contact-layout": 'header-two-row(name, title, contact, contact-layout: "split")',
        "date-place": '#set-date-place("above")',
        "date-style": '#set-date-style(weight: "bold", style: "normal", ink: "muted")',
    }
    assert lib_code({}) == {}


def test_lib_code_accent_role_hue_on_a_duotone_family() -> None:
    assert (
        lib_code({"accent-role": "name-dates"}, "color-band")["accent-role"]
        == '#set-accent-role("name-dates", accent: accent2)'
    )
    assert (
        lib_code({"accent-role": "rules"}, "color-band")["accent-role"] == '#set-accent-role("rules", accent: accent)'
    )
    assert (
        lib_code({"accent-role": "name-dates"}, "classic")["accent-role"]
        == '#set-accent-role("name-dates", accent: accent)'
    )
    assert lib_code({"accent-role": "name-dates"})["accent-role"] == '#set-accent-role("name-dates", accent: accent)'


def test_lib_code_gutter_carries_the_sized_width() -> None:
    assert lib_code({"date-place": "gutter"}, dates=["a" * 13])["date-place"] == (
        '#set-date-place("gutter"); #set-gutter-width(2.8cm)'
    )
    assert lib_code({"date-place": "gutter"})["date-place"] == '#set-date-place("gutter"); #set-gutter-width(2.6cm)'


def test_lib_code_merges_every_group() -> None:
    out = lib_code({"entry-order": "date-first", "heading-weight": "bold", "skills-form": "chips", "margins": "wide"})
    assert list(out) == ["entry-order", "heading-weight", "skills-form", "margins"]


def test_snippets_label_and_where() -> None:
    out = snippets({"boundary": "rule-above", "heading-weight": "bold"})
    assert out["boundary"].startswith('#set-boundary("rule-above")   // lib.typ; once, after the lib import, before')
    assert out["heading-weight"] == (
        '#let heading-weight = "bold"   // hand-written; after the lib import; set `weight: '
        "heading-weight` in the family's own title-st (face and size stay)"
    )


def test_snippets_accent_hue_command() -> None:
    assert snippets({"accent-hue": "teal:182"}, "classic")["accent-hue"] == (
        'gen_palette.py --family classic --seed "<candidate full name>" --hue 182 --audacity <same value as pick_design.py> '
        "--typst   // teal hue A: the palette call with `--hue` (replaces the drawn hue A; saturation and lightness stay "
        "drawn); not Typst"
    )
    assert snippets({"accent-hue": "teal:182"})["accent-hue"].startswith(
        'gen_palette.py --family <family> --seed "<candidate full name>" --hue 182 '
    )


def test_snippets_gutter_note() -> None:
    assert snippets({"date-place": "gutter"})["date-place"].endswith(
        "; gutter-width sized for a 12-character longest date word (assumed: no --date given)"
    )
    assert snippets({"date-place": "gutter"}, no_dates_note="!")["date-place"].endswith("longest date word!")
    out = snippets({"date-place": "gutter"}, dates=["abcdefghij 2020"])["date-place"]
    assert out.endswith("; gutter-width sized for a 10-character longest date word")
    assert "gutter-width sized" not in snippets({"date-place": "above"})["date-place"]


def test_snippets_margin_fill_note() -> None:
    assert snippets({"margins": "wide"})["margins"].endswith(" (bottom margin adjusts verify fill target to 91-93%)")
    assert snippets({"margins": "asym"})["margins"].endswith(" (bottom margin adjusts verify fill target to 92-94%)")
    assert "verify fill target" not in snippets({"margins": "narrow"})["margins"]


def test_family_and_installed_faces_reach_the_style_code_through_lib_code_and_snippets() -> None:
    picks = {"heading-face": "Archivo", "bullet": "dot"}
    have = {"Archivo", "Chivo"}
    for out in (lib_code(picks, "color-band", (), have), snippets(picks, "color-band", (), have=have)):
        assert "accent: accent2" in out["bullet"]
        assert out["heading-face"].startswith('#let dispf = ("Archivo", "Chivo", ..dispf)')
    assert snippets({"bullet": "dot"}, "classic")["bullet"].startswith(
        '#show: set-bullet.with("dot", ink: "accent", accent: accent)'
    )
    assert "accent2" not in snippets({"bullet": "dot"}, "classic")["bullet"]


def test_the_header_style_and_face_of_a_chain_need_the_installed_set_for_mates() -> None:
    assert _style_code({"heading-face": "Archivo"}, None, {"Archivo", "Chivo"})["heading-face"] == (
        '#let dispf = ("Archivo", "Chivo", ..dispf)'
    )
    assert _style_code({"heading-face": "Archivo"}, None, None)["heading-face"] == '#let dispf = ("Archivo", ..dispf)'
