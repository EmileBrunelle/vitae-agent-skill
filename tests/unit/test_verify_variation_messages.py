"""verify/variation: the exact findings and fix lines, built from in-memory banners and metadata (no Typst)."""

from __future__ import annotations

import pytest
from vitae.core.level import Level
from vitae.verify.variation import CAUSES, DEFAULT_CAUSE, applied_axes, check_variation, pages_hint

BULLET_WHERE = "a top-level show rule AFTER the family's own `#set list(marker: ..)`, before the body (list indent and spacing stay)"
BULLET_CAUSE = "snippet not pasted, or the family's own code overriding it (see where the fix says it goes)"


def _meta(*pairs: tuple[str, str]) -> list[object]:
    return [{"axis": a, "value": v} for a, v in pairs]


def _banner(body: str, family: str | None = None) -> str:
    head = f"// FAMILY: {family}\n" if family else ""
    return f"{head}// VARIATION: {body}\n"


def test_the_info_line_lists_every_pick_in_order_separated_by_a_space() -> None:
    res = check_variation(_banner("v=4 seed=x bullet=dash bullet-ink=body"), None)
    assert res == [(Level.INFO, "VARIATION: v=4 seed=x bullet=dash bullet-ink=body")]


def test_no_banner_and_v1_messages_are_exact() -> None:
    assert check_variation("#set page()\n", None) == [
        (Level.INFO, "no VARIATION banner (run `vary` so different candidates do not share defaults)")
    ]
    assert check_variation("// VARIATION: seed=x\n", None) == [
        (Level.INFO, "VARIATION banner is v1: re-run vary.py (v5)")
    ]


@pytest.mark.parametrize("version", ["2", "3", "4", "5"])
def test_banner_versions_two_to_five_are_read(version: str) -> None:
    assert check_variation(_banner(f"v={version} seed=x"), None) == [(Level.INFO, f"VARIATION: v={version} seed=x")]


def test_v6_is_not_a_known_banner() -> None:
    assert check_variation(_banner("v=6 seed=x"), None) == [(Level.INFO, "VARIATION banner is v1: re-run vary.py (v5)")]


def test_a_sidebar_layout_warns_with_the_exact_text_and_a_single_layout_does_not() -> None:
    res = check_variation(_banner("v=4 seed=x layout=sidebar-left"), None)
    assert res[1] == (
        Level.WARN,
        "variation: layout=sidebar-left is no longer offered by vary: a text sidebar breaks the ATS reading order "
        "(reading-order gate): re-run vary.py with the same seed and build a single column",
    )
    assert len(check_variation(_banner("v=4 seed=x layout=single"), None)) == 1
    assert len(check_variation(_banner("v=4 seed=x"), None)) == 1


def test_missing_metadata_is_the_exact_info_and_stops_there() -> None:
    res = check_variation(_banner("v=4 seed=x bullet=dot"), _meta())
    assert res == [
        (Level.INFO, "VARIATION: v=4 seed=x bullet=dot"),
        (Level.INFO, "lib.typ predates variation metadata; copy the current one (the banner is not checked)"),
    ]


def test_metadata_items_missing_a_string_axis_or_value_are_skipped() -> None:
    items: list[object] = [{"axis": "a"}, {"value": "x"}, {"axis": 1, "value": "x"}, {"axis": "b", "value": 2}, "text"]
    assert applied_axes(items) == {}
    assert applied_axes([*items, {"axis": "bullet", "value": "dot"}, {"axis": "bullet", "value": "dash"}]) == {
        "bullet": {"dot", "dash"}
    }
    # only malformed items: the metadata counts as absent
    res = check_variation(_banner("v=4 seed=x bullet=dot"), items)
    assert res[-1] == (
        Level.INFO,
        "lib.typ predates variation metadata; copy the current one (the banner is not checked)",
    )


def test_a_bullet_mismatch_message_is_exact_with_the_banner_kind_and_ink() -> None:
    res = check_variation(
        _banner("v=4 seed=x bullet=dash bullet-ink=body"), _meta(("bullet", "dot"), ("bullet-ink", "body"))
    )
    assert res[1:] == [
        (
            Level.WARN,
            "variation: banner says bullet=dash, document applied dot; "
            f'apply: #show: set-bullet.with("dash", ink: "body")   // lib.typ; {BULLET_WHERE}; likely cause: {BULLET_CAUSE}',
        )
    ]


def test_a_bullet_ink_mismatch_fix_keeps_the_banner_kind() -> None:
    res = check_variation(
        _banner("v=4 seed=x bullet=dash bullet-ink=body"), _meta(("bullet", "dash"), ("bullet-ink", "accent"))
    )
    assert res[1:] == [
        (
            Level.WARN,
            "variation: banner says bullet-ink=body, document applied accent; "
            f'apply: #show: set-bullet.with("dash", ink: "body")   // lib.typ; {BULLET_WHERE}; likely cause: {BULLET_CAUSE}',
        )
    ]


def test_a_banner_without_bullet_ink_fix_is_the_accent_with_the_family_hue() -> None:
    plain = check_variation(_banner("v=4 seed=x bullet=dash"), _meta(("bullet", "dot")))[1][1]
    assert 'apply: #show: set-bullet.with("dash", ink: "accent", accent: accent)   // lib.typ;' in plain
    duo = check_variation(_banner("v=4 seed=x bullet=dash", "color-band"), _meta(("bullet", "dot")))[1][1]
    assert 'set-bullet.with("dash", ink: "accent", accent: accent2)' in duo


def test_a_bullet_ink_mismatch_without_a_bullet_pick_falls_back_to_the_dot() -> None:
    res = check_variation(_banner("v=4 seed=x bullet-ink=body"), _meta(("bullet-ink", "accent")))
    assert 'apply: #show: set-bullet.with("dot", ink: "body")   // lib.typ;' in res[1][1]


def test_a_contact_style_fix_is_the_setter_line() -> None:
    res = check_variation(_banner("v=4 seed=x contact-style=text"), _meta(("contact-style", "icons")))
    assert res[1] == (
        Level.WARN,
        "variation: banner says contact-style=text, document applied icons; "
        'apply: #set-contact-style("text")   // once, after the imports, before the header; '
        f"likely cause: {DEFAULT_CAUSE}",
    )


def test_the_in_skills_fix_is_the_exact_languages_call_and_other_languages_forms_use_the_snippet() -> None:
    res = check_variation(_banner("v=4 seed=x languages-form=in-skills"), _meta(("languages-form", "bars")))
    assert (
        'apply: languages(pairs, form: "in-skills", label: "Languages")   // lib.typ; one more group of the skills call: '
        in res[1][1]
    )
    assert "#skills((..groups, <this>), form: ...); likely cause:" in res[1][1]
    other = check_variation(_banner("v=4 seed=x languages-form=bars"), _meta(("languages-form", "dots")))
    assert 'apply: #languages(pairs, form: "bars")   // lib.typ; in the body' in other[1][1]
    assert "<this>" not in other[1][1]


def test_a_skills_form_fix_carries_only_the_skills_picks() -> None:
    banner = _banner("v=4 seed=x skills-form=chips skills-label=bold skills-gap=open date-place=above entry-sep=bar")
    res = check_variation(banner, _meta(("skills-form", "rows"), ("date-place", "above"), ("entry-sep", "bar")))
    assert [m for _, m in res[1:]] == [
        "variation: banner says skills-form=chips, document applied rows; "
        'apply: #skills(groups, form: "chips", label-style: "bold", label-gap: 0.4em)'
        + "   // lib.typ; in the body, in place of the family's skills rows (`groups` = (label, items) pairs); "
        f"likely cause: {DEFAULT_CAUSE}"
    ]


def test_a_non_skills_fix_ignores_the_skills_picks() -> None:
    banner = _banner("v=4 seed=x date-place=above skills-label=bold")
    res = check_variation(banner, _meta(("date-place", "inline")))
    assert 'apply: #set-date-place("above")   // lib.typ; once, after the lib import; likely' in res[1][1]


def test_the_gutter_fix_uses_the_family_and_says_the_size_is_a_default() -> None:
    res = check_variation(_banner("v=4 seed=x date-place=gutter", "color-band"), _meta(("date-place", "inline")))
    assert res[1][1].startswith(
        "variation: banner says date-place=gutter, document applied inline; "
        'apply: #set-date-place("gutter"); #set-gutter-width(2.6cm)'
    )
    assert (
        "; gutter-width sized for a 12-character longest date word (default size; widen it if a date wraps); likely cause:"
        in res[1][1]
    )


def test_a_date_style_fix_uses_the_family_hue() -> None:
    res = check_variation(
        _banner("v=4 seed=x date-style=bold-accent", "color-band"), _meta(("date-style", "bold-muted"))
    )
    assert 'apply: #set-date-style(weight: "bold", style: "normal", ink: accent2)   // lib.typ;' in res[1][1]
    plain = check_variation(_banner("v=4 seed=x date-style=bold-accent"), _meta(("date-style", "bold-muted")))
    assert "ink: accent)   // lib.typ;" in plain[1][1]


@pytest.mark.parametrize("axis", sorted(CAUSES))
def test_each_listed_axis_names_its_own_cause_and_the_rest_the_default(axis: str) -> None:
    value = {
        "boundary": "none",
        "meta-style": "muted",
        "date-place": "above",
        "entry-sep": "bar",
        "date-style": "bold-muted",
        "header-style": "plain",
    }[axis]
    res = check_variation(_banner(f"v=4 seed=x {axis}={value}"), _meta((axis, "zzz")))
    assert res[1][1].endswith(f"likely cause: {CAUSES[axis]}")


def test_mixed_values_are_sorted_and_name_the_banner_value() -> None:
    res = check_variation(
        _banner("v=4 seed=x boundary=none"), _meta(("boundary", "family"), ("boundary", "rule-above"))
    )
    msg = res[1][1]
    assert msg.startswith(
        "variation: mixed boundary values (family, rule-above); one value per CV, banner says none; apply: "
    )
    assert msg.endswith(f"likely cause: {CAUSES['boundary']}")


def test_an_absent_axis_at_the_default_is_skipped_and_the_next_axes_are_still_checked() -> None:
    # contact-style comes first in CHECKED_DEFAULTS and is at its default (icons, nothing reported): the bullet after it is judged
    banner = _banner("v=4 seed=x contact-style=icons bullet=dash")
    res = check_variation(banner, _meta(("boundary", "family")))
    assert [lvl for lvl, _ in res] == [Level.INFO, Level.WARN]
    assert res[1][1].startswith("variation: banner says bullet=dash, document applied none; apply: ")


def test_a_mismatch_with_nothing_applied_says_none() -> None:
    res = check_variation(_banner("v=4 seed=x bullet-ink=accent"), _meta(("boundary", "family")))
    assert res[1][1].startswith("variation: banner says bullet-ink=accent, document applied none; apply: ")


def test_applied_values_are_joined_with_a_comma_and_a_space() -> None:
    res = check_variation(_banner("v=4 seed=x bullet=dot"), _meta(("bullet", "dash")))
    assert "document applied dash; apply:" in res[1][1]


def test_the_pages_hint_is_the_exact_sentence() -> None:
    assert pages_hint(_banner("v=4 date-place=above"), "3", "2") == (
        "date-place=above costs one line per entry: past ~5 entries on a 1-page target, redraw "
        "(vary.py --salt) or set another date-place instead of hand-tuning"
    )
