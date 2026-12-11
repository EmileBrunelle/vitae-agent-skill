"""verify/variation: every banner axis against the `<vitae-axis>` metadata lib.typ reports. INFO or WARN, never FAIL."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from _paths import ROOT
from vitae.core.level import Level
from vitae.verify.gates import LAYOUT_GATES, make_context
from vitae.verify.groups import typst_values
from vitae.verify.variation import check_variation, declares_boundary_none, pages_hint

V2 = ("// VARIATION: v=2 seed=0123456789ab header=centred heading=tick bullet=circle hue=teal display=Lora body=Carlito "
      "date-style=bold-ink contact-style=text\n")
V1 = "// VARIATION: seed=abc date-place=inline date-color=ink contact-style=text contact-align=left\n"


def _meta(*pairs: tuple[str, str]) -> list[object]:
    return [{"axis": a, "value": v} for a, v in pairs]


def _levels(res: list[tuple[Level, str]]) -> list[Level]:
    return [lvl for lvl, _ in res]


def _warns(res: list[tuple[Level, str]]) -> list[str]:
    return [m for lvl, m in res if lvl is Level.WARN]


def test_no_banner_is_info_and_never_reads_the_metadata() -> None:
    (lvl, msg), = check_variation("#set page()\n", _meta(("bullet", "dot")))
    assert lvl is Level.INFO and "no VARIATION banner" in msg and "`vary`" in msg


def test_a_v1_banner_is_info_asking_for_a_rerun_even_when_the_values_differ() -> None:
    (lvl, msg), = check_variation(V1, _meta(("contact-style", "icons"), ("bullet", "dot")))
    assert lvl is Level.INFO and msg == "VARIATION banner is v1: re-run vary.py (v5)"


def test_the_banner_is_found_anywhere_in_the_file() -> None:
    res = check_variation("a\nb\nc\nd\ne\nf\n" + V2, None)
    assert _levels(res) == [Level.INFO] and "bullet=circle" in res[0][1]


def test_a_matching_v2_banner_is_info_only() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle")))
    assert _levels(res) == [Level.INFO]


def test_v1_and_family_code_axes_are_not_compared() -> None:
    # v1 axes and family-code axes (header, heading, hue...) in the metadata are ignored, whatever they say
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle"), ("date-place", "inline"),
                                    ("contact-align", "left"), ("heading", "slab")))
    assert _levels(res) == [Level.INFO]


def test_a_bullet_mismatch_warns_with_the_fixing_snippet() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "dot")))
    (w,) = _warns(res)
    assert "bullet=circle" in w and "applied dot" in w and 'set-bullet.with("circle", ink: "accent", accent: accent)' in w
    assert Level.FAIL not in _levels(res)


def test_a_duotone_family_banner_makes_the_bullet_fix_use_hue_b() -> None:
    for family, hue in (("color-band", "accent2"), ("hard-edge", "accent2"), ("swiss-grid", "accent")):
        src = f"// vitae: pages=1\n// FAMILY: {family}\n" + V2
        (w,) = _warns(check_variation(src, _meta(("contact-style", "text"), ("bullet", "dot"))))
        assert f'set-bullet.with("circle", ink: "accent", accent: {hue})' in w, (family, w)
    (w,) = _warns(check_variation(V2, _meta(("contact-style", "text"), ("bullet", "dot"))))   # no FAMILY banner
    assert 'set-bullet.with("circle", ink: "accent", accent: accent)' in w
    far = "\n".join(["a"] * 5) + "\n// FAMILY: color-band\n" + V2   # the banner is read from the first lines only
    (w,) = _warns(check_variation(far, _meta(("contact-style", "text"), ("bullet", "dot"))))
    assert 'set-bullet.with("circle", ink: "accent", accent: accent)' in w


def test_a_contact_style_mismatch_warns_with_the_fixing_snippet() -> None:
    res = check_variation(V2, _meta(("contact-style", "icons"), ("bullet", "circle")))
    (w,) = _warns(res)
    assert "contact-style=text" in w and "applied icons" in w and '#set-contact-style("text")' in w


def test_mixed_bullet_kinds_warn_even_when_the_banner_kind_is_among_them() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle"), ("bullet", "dot")))
    (w,) = _warns(res)
    assert "mixed bullet values (circle, dot)" in w and 'set-bullet.with("circle"' in w
    assert Level.FAIL not in _levels(res)


def test_mixed_contact_styles_warn() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("contact-style", "icons"), ("bullet", "circle")))
    assert _warns(res)[0].startswith("variation: mixed contact-style values (icons, text)")


def test_both_axes_wrong_give_two_warnings() -> None:
    assert len(_warns(check_variation(V2, _meta(("contact-style", "icons"), ("bullet", "dash"))))) == 2


def test_absent_axis_is_judged_against_the_lib_default() -> None:
    # contact-style=icons is the default: nothing reported is consistent; text is not
    icons = V2.replace("contact-style=text", "contact-style=icons")
    assert _levels(check_variation(icons, _meta(("bullet", "circle")))) == [Level.INFO]
    (w,) = _warns(check_variation(V2, _meta(("bullet", "circle"))))
    assert "contact-style=text" in w and "applied none" in w


def test_a_document_that_never_calls_list_marker_warns_on_the_bullet() -> None:
    # bullet has no default: metadata for another axis but none for bullet means the family's own marker is in use
    (w,) = _warns(check_variation(V2, _meta(("contact-style", "text"))))
    assert "bullet=circle" in w and "applied none" in w


def test_metadata_absent_from_an_old_lib_is_info_and_not_checked() -> None:
    junk: list[object] = [{"junk": 1}, 3, "x"]
    for values in ([], junk):
        res = check_variation(V2, values)
        assert _levels(res) == [Level.INFO, Level.INFO] and "predates variation metadata" in res[1][1]
    assert _levels(check_variation(V2, None)) == [Level.INFO]


def test_the_gate_is_registered() -> None:
    assert "variation" in [g.name for g in LAYOUT_GATES]


def _write(tmp_path: Path, body: str) -> Path:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(V2 + '#import "lib.typ": *\n' + body, encoding="utf-8")
    return typ


LIST = '#set list(marker: list-marker("%s", black))\n- A\n- B\n'


@pytest.mark.typst
def test_verify_reads_the_applied_axes_from_a_compiled_document(tmp_path: Path) -> None:
    typ = _write(tmp_path, '#set-contact-style("text")\n' + LIST % "circle")
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    if not values:
        pytest.skip("typst query unavailable")
    assert _levels(check_variation(typ.read_text(encoding="utf-8"), values)) == [Level.INFO]
    wrong = _write(tmp_path, '#set-contact-style("text")\n' + LIST % "bar")
    res = check_variation(wrong.read_text(encoding="utf-8"), typst_values(str(wrong), "<vitae-axis>", str(tmp_path)))
    assert len(_warns(res)) == 1 and "applied bar" in _warns(res)[0]


@pytest.mark.typst
def test_make_context_reads_the_bullet_axis_in_the_batched_query(tmp_path: Path) -> None:
    """The <vitae-axis> values ride the marks query (no extra `typst query` spawn)."""
    typ = _write(tmp_path, LIST % "circle")
    ctx = make_context(str(typ), "", "", typ.read_text(encoding="utf-8"), None, root=str(tmp_path))
    if ctx.axis_values is None:
        pytest.skip("typst query unavailable")
    assert {"axis": "bullet", "value": "circle"} in ctx.axis_values
    assert ctx.mark_notes == ()


def _boundary(*values: str) -> list[object]:
    return [{"axis": "boundary", "value": v} for v in values]


@pytest.mark.parametrize("values, declared", [
    (_boundary("none"), True),                          # every section says none
    (_boundary("none", "rule-below"), False),           # one none among others: the others should carry ink
    (_boundary("none", "family"), False),               # a section left at the family default is not whitespace-only
    (_boundary("family"), False),
    ([], False),                                        # nothing recorded declares nothing
    ([{"axis": "bullet", "value": "none"}], False),     # only the boundary axis counts
])
def test_boundary_none_is_declared_only_when_it_covers_the_document(values: list[object], declared: bool) -> None:
    assert declares_boundary_none(values) is declared


def _v3(**axes: str) -> str:
    return "// VARIATION: v=4 seed=0123456789ab " + " ".join(f"{k}={v}" for k, v in axes.items()) + "\n"


# axis, banner value, a different applied value
AXIS_CASES = [
    ("accent-role", "text", "decor"), ("boundary", "rule-inline", "family"), ("meta-style", "muted", "italic"),
    ("languages-form", "table", "inline"), ("skills-form", "run", "grid"), ("contact-style", "text", "icons"),
    ("contact-layout", "two-lines", "stacked-right"),
    ("margins", "wide", "narrow"), ("date-place", "inline", "above"), ("entry-order", "org-first", "role-first"),
    ("org-style", "italic", "caps"),
]


@pytest.mark.parametrize(("axis", "want", "other"), AXIS_CASES)
def test_every_banner_axis_matches_mismatches_and_absence(axis: str, want: str, other: str) -> None:
    src = _v3(**{axis: want})
    assert _levels(check_variation(src, _meta((axis, want), ("bullet", "dot")))) == [Level.INFO]      # match
    (w,) = _warns(check_variation(src, _meta((axis, other), ("bullet", "dot"))))                        # mismatch
    assert f"banner says {axis}={want}" in w and f"applied {other}" in w and "likely cause:" in w and "apply: " in w
    (w,) = _warns(check_variation(src, _meta(("bullet", "dot"))))                                      # absent
    assert f"banner says {axis}={want}" in w and "applied none" in w
    (w,) = _warns(check_variation(src, _meta((axis, want), (axis, other))))                            # mixed
    assert f"mixed {axis} values" in w
    assert Level.FAIL not in _levels(check_variation(src, _meta((axis, other))))


@pytest.mark.parametrize(("axis", "default"), [("boundary", "family"), ("contact-layout", "line"),
                                               ("layout", "single"), ("margins", "family"), ("contact-style", "icons")])
def test_a_banner_naming_the_silent_default_matches_absent_metadata(axis: str, default: str) -> None:
    assert _levels(check_variation(_v3(**{axis: default}), _meta(("bullet", "dot")))) == [Level.INFO]


def test_omitted_banner_axes_are_not_reported_whatever_the_metadata_says() -> None:
    # the banner omits every silent-default axis; lib records boundary=family for each section, and manual options exist
    res = check_variation(_v3(), _meta(("boundary", "family"), ("boundary", "bar"), ("meta-style", "muted"),
                                                             ("margins", "wide"), ("heading-case", "upper")))
    assert _levels(res) == [Level.INFO]


def test_boundary_family_on_every_section_is_consistent_with_an_omitted_boundary() -> None:
    assert _levels(check_variation(_v3(), _meta(("boundary", "family"), ("boundary", "family")))) == [Level.INFO]


def test_a_boundary_mismatch_names_the_call_order_and_the_section_override() -> None:
    (w,) = _warns(check_variation(_v3(boundary="bar"), _meta(("boundary", "family"))))
    assert "applied family" in w and "before it" in w and "boundary:" in w and "wrapper" not in w


def test_heading_face_has_no_metadata_and_is_skipped() -> None:
    src = _v3(**{"heading-face": "Newsreader_16pt"})
    assert _levels(check_variation(src, _meta(("heading-face", "Lora"), ("bullet", "dot")))) == [Level.INFO]
    assert _levels(check_variation(src, _meta(("bullet", "dot")))) == [Level.INFO]


def test_several_banner_axes_warn_independently_and_matches_stay_silent() -> None:
    src = _v3(boundary="bar", margins="wide", **{"accent-role": "text"})
    res = check_variation(src, _meta(("boundary", "bar"), ("margins", "narrow"), ("accent-role", "decor")))
    assert sorted(w.split("banner says ")[1].split(",")[0] for w in _warns(res)) == ["accent-role=text", "margins=wide"]


@pytest.mark.parametrize("side", ["sidebar-left", "sidebar-right"])
def test_an_old_banner_with_a_sidebar_layout_is_one_warn_saying_it_is_no_longer_offered(side: str) -> None:
    """vary no longer draws the sidebars (reading-order gate): a banner that still names one parses, and says so."""
    res = check_variation(_v3(layout=side), _meta(("layout", side), ("bullet", "dot")))
    (w,) = _warns(res)
    assert side in w and "no longer offered" in w and "reading order" in w and "same seed" in w and "--salt" not in w
    assert _levels(res).count(Level.INFO) == 1                        # the VARIATION: line still prints
    assert _warns(check_variation(_v3(layout="single"), _meta(("layout", "single")))) == []


@pytest.mark.typst
def test_a_real_vary_snippet_compiled_through_lib_gives_no_warn_and_an_altered_one_does(tmp_path: Path) -> None:
    from test_variation import HAVE, build_cv
    from vitae.variation import banner, draw
    picks = draw("Marie Curie", family=None, have=HAVE)
    assert "boundary" in picks and picks["boundary"] != "family"   # a non-default boundary is drawn: the check bites
    src = banner(picks) + "\n" + build_cv(picks, None)
    typ = tmp_path / "v.typ"
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ.write_text(src, encoding="utf-8")
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    if not values:
        pytest.skip("typst query unavailable")
    assert _warns(check_variation(src, values)) == []
    other = "tick" if picks["boundary"] != "tick" else "bar"
    altered = src.replace(f'#set-boundary("{picks["boundary"]}")', f'#set-boundary("{other}")')
    assert altered != src
    bad = typ.with_name("bad.typ")
    bad.write_text(altered, encoding="utf-8")
    res = check_variation(altered, typst_values(str(bad), "<vitae-axis>", str(tmp_path)))
    assert any(f"boundary={picks['boundary']}" in w and f"applied {other}" in w for w in _warns(res))


@pytest.mark.parametrize("axis", ["meta-style", "date-place"])
def test_setter_axes_do_not_blame_the_call_order(axis: str) -> None:
    # document-level setters are state-backed: only a missing call can explain a mismatch
    want, other = ("muted", "italic") if axis == "meta-style" else ("inline", "above")
    (w,) = _warns(check_variation(_v3(**{axis: want}), _meta((axis, other))))
    assert "not pasted" in w and "placed after" not in w and "captured" not in w


def test_meta_style_family_recorded_by_every_entry_matches_and_a_late_setter_is_mixed() -> None:
    src = _v3(**{"meta-style": "family"})
    assert _levels(check_variation(src, _meta(("meta-style", "family"), ("bullet", "dot")))) == [Level.INFO]
    (w,) = _warns(check_variation(src, _meta(("meta-style", "family"), ("meta-style", "muted"), ("bullet", "dot"))))
    assert "mixed meta-style values (family, muted)" in w
    (w,) = _warns(check_variation(src, _meta(("bullet", "dot"))))      # no entry reported: the family default is not assumed
    assert "applied none" in w


def test_the_in_skills_fix_is_the_real_languages_call_not_a_comment() -> None:
    (w,) = _warns(check_variation(_v3(**{"languages-form": "in-skills"}), _meta(("languages-form", "inline"))))
    fix = w.split("apply: ")[1]
    assert fix.startswith('languages(pairs, form: "in-skills", label: "Languages")') and not fix.startswith("//")


def test_the_gutter_fix_does_not_claim_a_missing_date_flag() -> None:
    (w,) = _warns(check_variation(_v3(**{"date-place": "gutter"}), _meta(("date-place", "inline"))))
    assert "set-gutter-width(" in w and "--date" not in w and "assumed" not in w


@pytest.mark.typst
@pytest.mark.parametrize("place", ["right", "inline", "above", "gutter"])
def test_sidebar_right_keeps_the_drawn_date_place_in_the_metadata(tmp_path: Path, place: str) -> None:
    """`entry` sets a right-flushed date inline under sidebar-right, but `date-place: "right"` IS the adaptive
    right-flush/inline rule, so the recorded axis stays the drawn value: banner == metadata, no WARN."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(f'// VARIATION: v=2 seed=0123456789ab date-place={place}\n#import "lib.typ": *\n'
                   f'#set-date-place("{place}")\n#page-frame(layout: "sidebar-right", side: [Side], '
                   'main: [#entry("Developer", "Acme Corp", "Jan 2023 – Present", [Lorem ipsum dolor sit amet])])\n',
                   encoding="utf-8")
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    if not values:
        pytest.skip("typst query unavailable")
    assert {"axis": "date-place", "value": place} in values
    assert _warns(check_variation(typ.read_text(encoding="utf-8"), values)) == []


def test_bullet_ink_is_compared_and_the_fix_carries_the_banner_ink() -> None:
    src = "// VARIATION: v=4 seed=0123456789ab bullet=dash bullet-ink=muted\n"
    ok = _meta(("bullet", "dash"), ("bullet-ink", "muted"))
    assert _warns(check_variation(src, ok)) == []
    (w,) = _warns(check_variation(src, _meta(("bullet", "dash"), ("bullet-ink", "text"))))
    assert "bullet-ink=muted" in w and "applied text" in w and 'set-bullet.with("dash", ink: "muted")' in w


def test_a_skills_form_mismatch_fix_carries_the_banner_labels_and_folded_languages() -> None:
    banner = ("// VARIATION: v=4 seed=abc skills-form=grid skills-label=caps skills-gap=open languages-form=in-skills\n")
    warn, = [m for m in _warns(check_variation(banner, _meta(("skills-form", "run")))) if "banner says skills-form" in m]
    assert 'label-style: "caps"' in warn and "label-gap: 0.4em" in warn and "in-skills" in warn


def test_a_date_style_mismatch_warns_with_set_date_style_and_a_matching_one_is_silent() -> None:
    banner = "// VARIATION: v=4 seed=abc date-style=regular-muted\n"
    warns = _warns(check_variation(banner, _meta(("date-place", "right"), ("date-style", "bold-muted"))))
    assert len(warns) == 1 and '#set-date-style(weight: "regular", style: "normal", ink: "muted")' in warns[0]
    assert not _warns(check_variation(banner, _meta(("date-style", "regular-muted"))))


@pytest.mark.parametrize("place, hinted", [("above", True), ("inline", False), ("meta", False)])
def test_pages_hint_only_for_date_place_above(place: str, hinted: bool) -> None:
    hint = pages_hint(f"// vitae\n// VARIATION: v=5 seed=abc date-place={place}\n", "2", "1")
    assert (hint is not None) == hinted
    if hint:
        assert "one line per entry" in hint and "--salt" in hint


def test_pages_hint_absent_without_banner() -> None:
    assert pages_hint("// vitae\n", "2", "1") is None


@pytest.mark.parametrize("pages", ["1", "2", None])
def test_pages_hint_absent_when_the_pdf_is_not_too_long(pages: str | None) -> None:
    assert pages_hint("// vitae\n// VARIATION: v=5 seed=abc date-place=above\n", pages, "2") is None


# ---- rule-below (a rule under the title) needs the user's declared request

def test_rule_below_without_a_declared_request_warns_with_the_fix() -> None:
    res = check_variation(_v3(), _meta(("boundary", "rule-below")))
    (w,) = _warns(res)
    assert "rule-below" in w and "rule-inline" in w and "rule-above" in w and "requested: true" in w
    assert Level.FAIL not in _levels(res)


def test_rule_below_warns_even_without_a_banner() -> None:
    (w,) = _warns(check_variation("#set page()\n", _meta(("boundary", "rule-below"))))
    assert "requested: true" in w


def test_rule_below_with_a_declared_request_is_silent() -> None:
    res = check_variation(_v3(), _meta(("boundary", "rule-below"), ("boundary-requested", "true")))
    assert not _warns(res)


@pytest.mark.parametrize("value", ["rule-inline", "rule-above", "family", "bar", "none"])
def test_the_other_boundaries_need_no_declaration(value: str) -> None:
    assert not _warns(check_variation(_v3(), _meta(("boundary", value))))
