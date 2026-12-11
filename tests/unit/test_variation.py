"""vitae.variation (vary v5): the draw is deterministic, never borrows a device, keeps to lib's own axes, respects the
family and compatibility rules, re-hashes the heading face among the installed faces, and different seeds differ on
several axes. The picks are compiled through lib.typ and compared with the `<vitae-axis>` metadata it emits."""
import itertools
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest
import typst
from _paths import ROOT
from hypothesis import given
from hypothesis import strategies as st
from vitae import variation
from vitae.core.level import Level
from vitae.design.font_classes import FACE_CLASS, FONT_CLASSES, display_class
from vitae.design.tables import FONTS
from vitae.palette import DUOTONE
from vitae.variation import (
    AXES,
    BODY_CLASSES,
    BODY_FACES,
    CONSERVATIVE_HEADING_DROP,
    DATE_STYLES,
    DISPLAY_FACES,
    FAMILIES,
    HUE_BINS,
    INDEX_MARGIN_FAMILIES,
    MARGIN_DROP,
    NO_HEADER_AXES,
    NO_HEADING_AXES,
    OPTIONS,
    RULE_WEIGHTS,
    SIGNATURE_BOUNDARY,
    SIGNATURE_BOUNDARY_OWNER,
    SILENT,
    SPECLINE_FAMILIES,
    TWO_ROW_FAMILIES,
    banner,
    body_class_of,
    class_faces,
    differing_axes,
    draw,
    drawn_axes,
    normalise,
    parse_banner,
)
from vitae.variation_snippets import (
    ASSUMED_LONGEST_WORD,
    GUTTER_MAX_CM,
    GUTTER_MIN_CM,
    RULE_PT,
    gutter_width_cm,
    lib_code,
    snippets,
)
from vitae.verify.groups import typst_values
from vitae.verify.variation import check_variation

NAMES = [f"Prenom{i} Nom{i * i % 97}" for i in range(200)]
ALL_FACES = sorted(DISPLAY_FACES | BODY_FACES)
HAVE = {f for k, f in enumerate(ALL_FACES) if k % 3 == 0} | {f"{ALL_FACES[1]} 16pt"} | {"Unrelated Face"}
FULL = set(ALL_FACES)   # every pool face installed


def test_same_input_same_banner_and_shape() -> None:
    a = draw("Marie Curie", family="swiss-grid", have=HAVE)
    assert a == draw("Marie Curie", family="swiss-grid", have=HAVE)
    b = banner(a)
    assert a["v"] == "5" and len(a["seed"]) == 12 and b.startswith("// VARIATION: v=5 seed=") and b.count("\n") == 0
    assert len(AXES) == 28 and len(set(AXES)) == 28
    assert AXES[:11] == ("accent-role", "boundary", "meta-style", "languages-form", "skills-form", "heading-face",
                         "contact-style", "contact-layout", "layout", "margins", "date-place")   # order is load-bearing


@pytest.mark.parametrize("variant", ["  marie   CURIE ", "MARIE\tcurie", "Marie Curie\n", "marie curie"])
def test_whitespace_and_case_variants_are_the_same_candidate(variant: str) -> None:
    assert draw(variant, family="swiss-grid") == draw("Marie Curie", family="swiss-grid")


def test_nfc_variants_are_the_same_candidate() -> None:
    composed, decomposed = "Zo\u00e9 Andr\u00e9", "Zoe\u0301 Andre\u0301"
    assert composed != decomposed and normalise(composed) == normalise(decomposed)
    assert draw(composed, family="swiss-grid") == draw(decomposed, family="swiss-grid")
    assert normalise("ÉCOLÉ") == "écolé"   # composed, not decomposed


def test_salt_and_family_change_the_picks() -> None:
    base = draw("Marie Curie", family="swiss-grid")
    assert draw("Marie Curie", salt="x", family="swiss-grid") == draw("Marie Curie", salt=" X ", family="swiss-grid")
    assert any(draw("Marie Curie", salt=s, family="swiss-grid") != base for s in "abcdefgh")
    assert len({draw("Marie Curie", family=f)["seed"] for f in FAMILIES}) == 14   # family is part of the seed
    with pytest.raises(ValueError, match="unknown family"):
        draw("x", family="nope")


def test_family_tables_match_the_templates() -> None:
    fam_dir = ROOT / "templates" / "families"
    roster = {p.name for p in fam_dir.iterdir() if p.is_dir()}
    assert set(FAMILIES) == roster
    sources = {f: (fam_dir / f / "resume.typ").read_text(encoding="utf-8") for f in roster}
    assert {f for f, s in sources.items() if "header-two-row(" in s} == TWO_ROW_FAMILIES
    assert {f for f, s in sources.items() if "boundary:" not in s} == NO_HEADING_AXES == {"gutter-rail"}
    assert {f for f, s in sources.items() if "#let MW = " in s} == INDEX_MARGIN_FAMILIES == {"margin-index"}


def test_index_margin_families_never_draw_a_date_gutter_and_the_others_still_do() -> None:
    for family in FAMILIES:
        places = {draw(n, family=family, have=HAVE).get("date-place") for n in NAMES}
        assert ("gutter" in places) == (family not in INDEX_MARGIN_FAMILIES), family
        assert places - {"gutter"} >= {"inline", "above"}, family   # the other values stay drawable


@pytest.mark.sweep
def test_vary_never_draws_a_layout_over_every_family_and_500_seeds() -> None:
    """The sidebar layouts break pdftotext's reading order (the reading-order gate): `layout` stays in AXES, silent."""
    assert "layout" in AXES and "layout" not in OPTIONS
    for family in (*FAMILIES, None):
        for i in range(500):
            for salt in ("", "s"):
                assert "layout" not in draw(f"seed-{i}", salt, family=family, have=HAVE), (family, i)
                assert "layout" not in draw(f"seed-{i}", salt, family=family, conservative=True, have=HAVE), (family, i)


NO_OWN_LINE = {"heading-class", "bullet-ink", "skills-label", "skills-gap"}   # carried by heading-face / bullet / skills-form
FREE_VALUED = {"heading-face", "body-face", "heading-class", "accent-hue", "date-style", "heading-weight", "rule-weight", "name-weight", "name-case", "specline", "skills-label", "skills-gap"}   # values outside OPTIONS: faces, classes, hue pick


@pytest.mark.parametrize("conservative", [False, True])
def test_picks_are_lib_vocabulary_and_silent_defaults_are_absent(conservative: bool) -> None:
    for family in (None, *FAMILIES):
        for n in NAMES[:60]:
            p = draw(n, family=family, conservative=conservative, have=HAVE)
            axes = drawn_axes(p)
            assert set(p) == {"v", "seed", *axes}, "no borrowed axis (header, heading, bullet, hue, date-style) is drawn"
            for axis, value in axes.items():
                assert (axis in OPTIONS and value in OPTIONS[axis]) or axis in FREE_VALUED, (axis, value)
                assert SILENT.get(axis) != value, (axis, value)   # the banner omits lib's silent default
            assert {"accent-role", "languages-form", "skills-form", "contact-style", "date-place"} <= set(axes)


def test_axes_not_drawn_stay_manual_lib_options() -> None:
    for banned in ("heading-case", "contact-sep", "header", "heading", "hue", "body"):
        assert banned not in AXES
        assert all(banned not in draw(n, have=HAVE) for n in NAMES[:30])


def test_gutter_rail_gets_no_heading_axis_and_only_two_row_families_a_contact_layout() -> None:
    for family in FAMILIES:
        picks = [draw(n, family=family, have=HAVE) for n in NAMES]
        assert any("boundary" in p for p in picks) == (family not in NO_HEADING_AXES), family
        assert any("contact-layout" in p for p in picks) == (family in TWO_ROW_FAMILIES), family
        assert all("heading-case" not in p and "heading-place" not in p for p in picks)


def test_conservative_exclusions() -> None:
    for family in FAMILIES:
        for n in NAMES[:80]:
            c = draw(n, family=family, conservative=True, have=HAVE)
            assert c.get("boundary") != "band"
    loud = [draw(n, family="color-band", have=HAVE) for n in NAMES]
    assert "band" in {p.get("boundary") for p in loud}


@pytest.mark.sweep
@pytest.mark.parametrize("family", [None, "swiss-grid", "gutter-rail"])
def test_spread_every_value_appears_and_none_exceeds_twice_its_share(family: str | None) -> None:
    picks = [draw(f"Prenom{i} Nom{i * i % 997}", family=family, have=HAVE) for i in range(1200)]
    for axis in ("accent-role", "languages-form", "contact-style", "date-place", "margins", "meta-style", "entry-order", "org-style", "bullet") + (
            ("boundary",) if family != "gutter-rail" else ()):
        counts = Counter(p.get(axis, SILENT.get(axis)) for p in picks)
        offered = set(OPTIONS[axis]) - (MARGIN_DROP.get(family or "", frozenset()) if axis == "margins" else frozenset())
        if axis == "boundary":
            offered -= {b for b, owner in SIGNATURE_BOUNDARY_OWNER.items() if owner != family}
        assert set(counts) == offered, (family, axis, counts)   # silent values count as "absent"
        assert max(counts.values()) <= 2 * len(picks) / len(counts), (family, axis, counts)
    skills = Counter(p["skills-form"] for p in picks)
    assert set(skills) == set(OPTIONS["skills-form"]) and max(skills.values()) <= 2 * len(picks) / len(skills)


def _classes(family: str | None, seed: str, conservative: bool = False) -> tuple[str | None, str | None]:
    p = draw(seed, family=family, conservative=conservative, have=FULL)
    return p.get("heading-class"), (FACE_CLASS[p["body-face"]] if "body-face" in p else None)


def test_the_heading_class_is_never_the_family_display_class_nor_the_body_class() -> None:
    """The anti-collision rule, over all 14 families and many seeds: builders keep the family's heading class otherwise."""
    for family in FAMILIES:
        own_head, own_body = display_class(family), body_class_of(family)
        for n in NAMES[:120]:
            p = draw(n, family=family, have=FULL)
            head, body = p["heading-class"], FACE_CLASS[p["body-face"]]
            assert head != own_head and head != body, (family, n, head, body)
            assert FACE_CLASS[p["heading-face"]] == head
            assert body != own_body and body in BODY_CLASSES, (family, n, body)


def test_a_signature_boundary_never_comes_with_that_familys_heading_class() -> None:
    """conv10 p1 / conv11 p4: bar + a text-serif (Caladea) heading drew editorial-serif 3/3 on two other bases."""
    seen_bar = 0
    for family in (None, *FAMILIES):
        for n in NAMES[:150]:
            p = draw(n, family=family, have=FULL)
            sig = SIGNATURE_BOUNDARY.get(p.get("boundary", ""))
            if sig is not None:
                seen_bar += 1
                assert p.get("heading-class") != display_class(sig), (family, n, p)
    assert seen_bar > 50   # the rule was exercised, not vacuous
    # the heading class is still drawn from the other classes: text-serif stays reachable without a bar
    assert any(draw(n, have=FULL).get("heading-class") == "text-serif" for n in NAMES)


def test_faces_are_installed_faces_of_the_drawn_class_only() -> None:
    for family in (None, "swiss-grid", "bold-display", "mono-technical"):
        for n in NAMES[:80]:
            p = draw(n, family=family, have=HAVE)
            for axis in ("heading-face", "body-face"):
                if axis in p:
                    assert p[axis] in HAVE and p[axis] != "Unrelated Face", (family, n, axis)
    two = class_faces(BODY_FACES, "grotesque", None)[:2]
    only = {f"{f} 16pt" for f in two}   # installed under the optical-size name: that name is emitted
    got = {draw(n, have=only)["body-face"] for n in NAMES[:30]}
    assert got and got <= only


def test_no_installed_face_means_no_face_axes_and_unknown_means_the_pools() -> None:
    p = draw("Marie Curie", family="swiss-grid", have={"Nonexistent Face"})
    assert not {"heading-face", "body-face", "heading-class"} & set(p)
    assert not {"heading-face", "body-face"} & set(snippets(p, "swiss-grid"))
    q = draw("Marie Curie", family="swiss-grid", have=None)
    assert q["heading-face"] in DISPLAY_FACES and q["body-face"] in BODY_FACES   # nothing to check against


def test_mono_is_never_a_heading_class_and_conservative_drops_condensed_and_caps() -> None:
    picks = [draw(n, family="swiss-grid", have=FULL) for n in NAMES]
    assert "mono" not in {p["heading-class"] for p in picks} and "condensed-display" in {p["heading-class"] for p in picks}
    cons = [draw(n, family="swiss-grid", conservative=True, have=FULL) for n in NAMES]
    assert not {p["heading-class"] for p in cons} & CONSERVATIVE_HEADING_DROP
    assert "caps" not in {p.get("org-style") for p in cons} and "caps" in {p.get("org-style") for p in picks}
    assert {"family", "italic", "caps"} == set(OPTIONS["org-style"])   # smallcaps is a no-op on most installed faces


def test_a_class_needs_two_installed_faces_in_its_pool() -> None:
    only_big = {"Big Shoulders Display"}   # condensed-display: one installed face
    for n in NAMES[:40]:
        assert "heading-face" not in draw(n, family="swiss-grid", have=only_big)
    two = {"Big Shoulders Display", "Fira Sans Condensed"}
    assert {draw(n, family="swiss-grid", have=two)["heading-class"] for n in NAMES[:40]} == {"condensed-display"}
    one_serif = {"Newsreader"}   # a single text-serif body face: the class is not a body candidate
    assert all("body-face" not in draw(n, family="swiss-grid", have=one_serif) for n in NAMES[:40])


def test_every_hue_bin_avoids_the_brown_band_and_the_veto_margin() -> None:
    from vitae.palette import BROWN_HUE, EXCLUDE_HUE
    for name, (lo, hi) in HUE_BINS.items():
        for deg in range(lo, hi + 1):
            h = deg % 360
            assert not BROWN_HUE[0] - 5 <= h <= BROWN_HUE[1] + 5, (name, h)   # 5 degrees clear of the brown band
            assert not EXCLUDE_HUE[0] - 12 <= h <= EXCLUDE_HUE[1] + 12, (name, h)
    assert not {"orange", "ochre"} & set(HUE_BINS)


def test_face_chains_keep_the_family_coverage_and_stay_in_their_pool() -> None:
    for family in FAMILIES:
        for n in NAMES[:30]:
            p = draw(n, family=family, have=FULL)
            sn = lib_code(p, family, have=FULL)
            for axis, tup, pool in (("body-face", "bodyf", BODY_FACES), ("heading-face", "dispf", DISPLAY_FACES)):
                if axis not in p:
                    continue
                line = sn[axis]
                assert line.startswith(f"#let {tup} = (") and line.endswith(f", ..{tup})"), line
                faces = re.findall(r'"([^"]+)"', line)
                assert faces[0] == p[axis] and 1 <= len(faces) <= 3, line
                assert all(re.sub(r" \d+pt$", "", f) in pool for f in faces), (axis, line)   # no display-only face in a body chain


def test_classes_and_hue_bins_are_all_drawn_over_500_seeds() -> None:
    picks = [draw(f"Prenom{i} Nom{i * i % 997}", family="keyline-corporate", have=FULL) for i in range(500)]
    heads = Counter(p["heading-class"] for p in picks)
    assert set(heads) == set(FONT_CLASSES) - {display_class("keyline-corporate"), "mono"}
    assert set(Counter(FACE_CLASS[p["body-face"]] for p in picks)) == set(BODY_CLASSES) - {body_class_of("keyline-corporate")}
    bins = Counter(p["accent-hue"].split(":")[0] for p in picks)
    assert set(bins) == set(HUE_BINS), bins
    for p in picks:
        name, deg = p["accent-hue"].split(":")
        lo, hi = HUE_BINS[name]
        assert (int(deg) - lo) % 360 <= hi - lo and not 40 <= int(deg) <= 70, p["accent-hue"]
    assert max(heads.values()) <= 2.5 * len(picks) / len(heads)
    assert set(Counter(p.get("bullet", "family") for p in picks)) == set(OPTIONS["bullet"])


def test_bullet_ink_only_with_a_drawn_bullet_and_every_ink_appears() -> None:
    picks = [draw(f"Prenom{i}", have=FULL) for i in range(400)]
    assert all(("bullet-ink" in p) == ("bullet" in p) for p in picks)
    assert {p["bullet-ink"] for p in picks if "bullet-ink" in p} == set(OPTIONS["bullet-ink"])


def test_the_pools_classify_every_drawn_face() -> None:
    assert {n for n in DISPLAY_FACES | BODY_FACES if n not in FACE_CLASS} <= {
        "Noto Naskh Arabic", "Noto Sans Arabic", "Noto Sans Devanagari", "Noto Sans Hebrew", "Noto Sans Thai"}
    for cls in BODY_CLASSES:
        assert class_faces(BODY_FACES, cls, None), cls
    assert FONTS and class_faces(DISPLAY_FACES, "mono", None)


def test_banner_lists_every_drawn_axis_and_roundtrips() -> None:
    for family in (None, "swiss-grid", "gutter-rail"):
        for n in NAMES[:30]:
            p = draw(n, family=family, have=HAVE)
            line = banner(p)
            got = parse_banner("a\nb\nc\nd\ne\nf\n" + line + "\n#import")   # anywhere, not only the first lines
            assert got is not None and got == p
            assert [k for k in got if k not in ("v", "seed")] == list(drawn_axes(p))   # AXES order, nothing else
    v1 = "// VARIATION: seed=abc date-place=inline contact-style=text\n"
    parsed = parse_banner("// FAMILY: x\n" + v1)
    assert parsed is not None and parsed["v"] == "1" and parsed["date-place"] == "inline"
    assert parse_banner("// vitae\n#set page()\n") is None


def _differing(a: str, b: str, family: str | None, conservative: bool) -> int:
    return differing_axes(draw(a, family=family, conservative=conservative, have=HAVE),
                          draw(b, family=family, conservative=conservative, have=HAVE))


@pytest.mark.sweep
@given(seeds=st.lists(st.text(min_size=1, max_size=24).filter(lambda s: normalise(s) != ""), min_size=12, max_size=12,
                      unique_by=normalise),
       family=st.sampled_from([None, *FAMILIES]), conservative=st.booleans())
def test_anti_collision_different_seeds_differ_on_several_axes(seeds: list[str], family: str | None,
                                                                 conservative: bool) -> None:
    """Measured over 300 names x 4 family/flag settings (44,850 pairs each): the mean is 6.0-8.2 differing axes of 11
    (the lowest, gutter-rail with the conservative flag, drops its heading axis, contact layout, sidebars and bands).
    The mean over the 66 pairs of 12 seeds has a standard deviation near 0.25, so a floor of 5 is four standard
    deviations under the lowest mean: it only fails if the draw stops spreading. No pair may be identical (the lowest
    pair ever seen differs on 1 axis)."""
    counts = [_differing(a, b, family, conservative) for a, b in itertools.combinations(seeds, 2)]
    assert min(counts) >= 1
    assert sum(counts) / len(counts) >= 5.0


@pytest.mark.sweep
@pytest.mark.parametrize("family", FAMILIES)
def test_anti_collision_close_pairs_are_rare(family: str) -> None:
    ps = [draw(n, family=family, have=HAVE) for n in NAMES[:150]]
    counts = [differing_axes(a, b) for a, b in itertools.combinations(ps, 2)]
    assert min(counts) >= 1
    assert sum(1 for c in counts if c <= 3) / len(counts) <= 0.03, family   # measured at most 1% on the default flag
    assert sum(counts) / len(counts) >= 6.0, family


def test_gutter_width_follows_the_longest_date_word_within_bounds() -> None:
    assert gutter_width_cm(["Jan 2023 – Present"]) == GUTTER_MIN_CM   # short words: lib's own default
    assert gutter_width_cm(["Septiembre 2023 – actualidad"]) == GUTTER_MIN_CM   # 10 characters fit lib's default
    assert gutter_width_cm(["Anschliessend 2023"]) > GUTTER_MIN_CM
    widths = [gutter_width_cm(["x" * n]) for n in range(1, 60)]
    assert widths == sorted(widths) and widths[-1] == GUTTER_MAX_CM and widths[0] == GUTTER_MIN_CM
    assert gutter_width_cm([]) == gutter_width_cm(["x" * ASSUMED_LONGEST_WORD])   # no CV text: the declared assumption
    assert gutter_width_cm(["a b c", "Dezember 2023 bis heute"]) == gutter_width_cm(["Dezember"])
    assert all(abs(w * 10 - round(w * 10)) < 1e-9 for w in widths)   # one decimal of a cm


def test_gutter_snippet_carries_the_sized_width_and_says_where_it_came_from() -> None:
    p = {"v": "4", "seed": "abc", "date-place": "gutter"}
    long = snippets(p, None, ["Anschliessend-September 2023"])["date-place"]
    assert f"set-gutter-width({gutter_width_cm(['Anschliessend-September']):.1f}cm)" in long and "23-character" in long
    none = snippets(p)["date-place"]
    assert f"{gutter_width_cm([]):.1f}cm" in none and "assumed: no --date given" in none
    assert "gutter-width" not in snippets({**p, "date-place": "inline"})["date-place"]


# ---- compiled through lib.typ

HEAD = '#import "lib.typ": *\n#set text(size: 9pt)\n#set page(width: 15cm, height: auto, margin: 1cm)\n'
PRELUDE = ('#let accent = rgb("#1f3a5f")\n#let accent2 = rgb("#502d66")\n#let dispf = ("Liberation Sans",)\n#let bodyf = ("Liberation Sans",)\n'
           '#let ic = icons-line(black)\n#let name = [NAMEWORD]\n#let title = [TITLEWORD]\n'
           '#let contact = (contact(ic.pin)[CITYWORD], contact(ic.tel)[PHONEWORD])\n'
           '#let groups = (("Tools", ("alpha", "beta", "gamma")), ("Fields", ("delta", "epsilon")))\n'
           '#let pairs = (("English", "C1"), ("Francais", "B2"))\n'
           '#let dates = "%s"\n')
DOC = ('#let head = %s\n#let side = [#section("Skills", [%s%s])]\n'
       '#let main = [#section("Experience", [#entry("Developer", "Acme", dates, [Lorem ipsum dolor sit amet consectetur])#list[A bullet point]])]\n'
       '%s\n')


def build_cv(picks: dict[str, str], family: str | None, date: str = "Jan 2023 – Present") -> str:
    """A document applying the picks through `lib_code`: the preamble lines (those that must precede the wrappers),
    then the head, skills, languages and entry calls, laid out by `page-frame` when a layout was drawn."""
    code = lib_code(picks, family, [date])
    pre = [c for a, c in code.items() if a in ("accent-role", "meta-style", "date-place", "boundary", "contact-style",
                                               "heading-face", "body-face", "margins", "entry-order", "org-style", "entry-sep", "bullet",
                                               "date-style", "heading-weight", "rule-weight", "name-weight", "name-case", "specline")]
    head = code.get("contact-layout", "header-two-row(name, title, contact)")
    if "header-style" in code:
        head = code["header-style"].removeprefix("#").replace("[...]", f"[#{head}]")
    skills = code.get("skills-form", "#skills(groups)")
    langs = code.get("languages-form", '#languages(pairs)') if not skills.count("in-skills") else ""
    if langs.startswith("//"):
        langs = ""
    frame = code.get("layout", "#head\n#main\n#side")
    return HEAD + PRELUDE % date + "\n".join(pre) + "\n" + DOC % (head, skills, langs, frame)


def metadata_of(tmp_path: Path, src: str) -> set[tuple[str, str]]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "v.typ"
    typ.write_text(src, encoding="utf-8")
    typst.compile(str(typ), output=str(tmp_path / "v.pdf"))
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    assert values is not None, "typst query unavailable"
    return {(str(v["axis"]), str(v["value"])) for v in values if isinstance(v, dict)}


COMPILE_CASES = [(n, f) for n in ("Marie Curie", "Ada Lovelace", "Zoé André", "Émile B", "Kurt Gödel", "Hypatia")
                 for f in (None, "swiss-grid", "color-band")]


@pytest.mark.typst
@pytest.mark.parametrize(("seed", "family"), COMPILE_CASES)
def test_the_banner_axes_are_exactly_what_lib_reports(tmp_path: Path, seed: str, family: str | None) -> None:
    """Every drawn axis that lib reports compiles through lib's own primitives and appears in the metadata with the very
    value the banner carries (heading-face has no metadata)."""
    picks = draw(seed, family=family, have=HAVE)
    got = metadata_of(tmp_path, build_cv(picks, family))
    for axis, value in drawn_axes(picks).items():
        if axis not in FREE_VALUED | {"bullet-ink"}:
            assert (axis, value) in got, (axis, value, sorted(got))
    # lib now reports boundary=family for every section; the banner omits an axis at its silent default (SILENT), so that
    # entry is the default on the lib side and must not count as an undrawn axis.
    # `entry` likewise reports the family defaults of meta-style and accent-role (the value "family").
    defaults = {("boundary", SILENT["boundary"]), ("meta-style", SILENT["meta-style"]), ("accent-role", "family")}
    reported = {(a, v) for a, v in got if (a, v) not in defaults}
    assert {a for a, _ in reported} - {"contact-style", "contact-align", "contact-sep", "bullet"} <= set(drawn_axes(picks)) | {"date-place", "entry-order"}


@pytest.mark.typst
def test_sidebar_and_margins_are_reported_by_page_frame(tmp_path: Path) -> None:
    p = {"v": "4", "seed": "abc", "layout": "sidebar-left", "margins": "wide", "skills-form": "list"}
    assert {("layout", "sidebar-left"), ("margins", "wide"), ("skills-form", "list")} <= metadata_of(tmp_path, build_cv(p, None))
    q = {"v": "4", "seed": "abc", "margins": "asym", "languages-form": "in-skills", "skills-form": "run"}
    got = metadata_of(tmp_path, build_cv(q, None))
    assert {("margins", "asym"), ("languages-form", "in-skills"), ("skills-form", "run")} <= got


def _word_boxes(tmp_path: Path, src: str) -> dict[str, tuple[float, float]]:
    pdf = tmp_path / "v.pdf"
    typ = tmp_path / "v.typ"
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ.write_text(src, encoding="utf-8")
    typst.compile(str(typ), output=str(pdf))
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return {m.group(3): (float(m.group(1)), float(m.group(2)))
            for m in re.finditer(r'xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</word>', xml)}


@pytest.mark.typst
@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="poppler not installed")
@pytest.mark.parametrize("date", ["Septiembre 2023 – actualidad", "Anschliessend-September 2023 – heute", "Jan 2023 – Present"])
def test_no_date_word_overflows_the_sized_gutter(tmp_path: Path, date: str) -> None:
    picks = {"v": "4", "seed": "abc", "date-place": "gutter"}
    width_pt = gutter_width_cm([date]) * 72 / 2.54
    boxes = _word_boxes(tmp_path, build_cv(picks, None, date))
    for word in date.split():
        if word in boxes:
            x0, x1 = boxes[word]
            assert x1 - x0 <= width_pt, (word, x1 - x0, width_pt)
    assert all(w in boxes or w == "–" for w in date.split()), boxes.keys()


def test_duotone_role_that_colours_dates_uses_hue_b_and_the_rest_hue_a() -> None:
    for family in FAMILIES:
        for role in ("decor", "text", "name-dates"):
            line = lib_code({"v": "4", "seed": "x", "accent-role": role}, family)["accent-role"]
            hue = "accent2" if family in DUOTONE and role == "name-dates" else "accent"
            assert line == f'#set-accent-role("{role}", accent: {hue})', (family, role)
    assert "accent2" not in lib_code({"v": "4", "seed": "x", "accent-role": "name-dates"}, None)["accent-role"]


def _date_colour(tmp_path: Path, family: str | None, role: str) -> str | None:
    """The colour lib gives `accent-on("date")` once the drawn accent-role line ran (None: not queried)."""
    src = build_cv({"v": "4", "seed": "x", "accent-role": role}, family)
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "d.typ"
    typ.write_text(src + '#context [#metadata(accent-on("date").to-hex()) <dc>]\n', encoding="utf-8")
    got = typst_values(str(typ), "<dc>", str(tmp_path))
    return str(got[0]) if got else None


@pytest.mark.typst
def test_duotone_dates_take_hue_b_through_lib(tmp_path: Path) -> None:
    """Defect (d): on a duotone family the dates are hue B (accent2 #502d66), not the band hue A (accent #1f3a5f)."""
    assert _date_colour(tmp_path, "color-band", "name-dates") == "#502d66"
    assert _date_colour(tmp_path, "swiss-grid", "name-dates") == "#1f3a5f"   # monochrome: the one accent
    assert _date_colour(tmp_path, "color-band", "text") != "#502d66"   # the role does not colour the dates


def test_every_snippet_line_is_lib_code_with_a_placement_note() -> None:
    for family in (None, *FAMILIES):
        for n in NAMES[:40]:
            p = draw(n, family=family, have=HAVE)
            sn = snippets(p, family)
            assert set(sn) == set(drawn_axes(p)) - NO_OWN_LINE
            for axis, line in sn.items():
                code, _, note = line.partition("   // ")
                assert code.strip() and note.strip(), (axis, line)
                assert "devices" not in line.replace("; not Typst", "") and ("gen_palette" in line) == (axis == "accent-hue")
            assert "dispf" not in "".join(sn) or "heading-face" in sn


@pytest.mark.typst
def test_cli_text_json_and_unknown_family(capsys: pytest.CaptureFixture[str]) -> None:
    variation.main(["--seed", "Marie Curie", "--family", "clause-index", "--conservative", "--date", "Septiembre 2023"])
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("// VARIATION: v=5 seed=") and out[-1].startswith("These picks are the direction")
    assert len(out) == 2 + len(parse_banner(out[0]) or {}) - 2 - len(NO_OWN_LINE & set(parse_banner(out[0]) or {}))
    variation.main(["--seed", "Marie Curie", "--json", "--family", "clause-index"])
    data = json.loads(capsys.readouterr().out)
    assert data["v"] == "5" and set(data["snippets"]) == set(drawn_axes(data)) - NO_OWN_LINE and data["guidance"]
    with pytest.raises(SystemExit) as e:
        variation.main(["--seed", "x", "--family", "nope"])
    assert e.value.code == 2


HAND_AXES = frozenset({"date-style", "heading-weight", "rule-weight", "name-weight", "name-case", "specline",
                       "skills-label", "skills-gap"})
EVERY_VALUE = [(axis, value) for axis, values in OPTIONS.items() for value in values]


@pytest.mark.typst
@pytest.mark.parametrize(("axis", "value"), EVERY_VALUE, ids=[f"{a}={v}" for a, v in EVERY_VALUE])
def test_every_drawable_value_compiles_through_lib_and_is_reported(tmp_path: Path, axis: str, value: str) -> None:
    """Deterministic and never skipped (typst-py compiles and queries): the `lib_code` line of EVERY value of EVERY drawn
    axis is compiled through templates/lib.typ, so a renamed or mistyped setter fails, whatever the seed would draw.
    The value then comes back in the `<vitae-axis>` metadata (the axes that carry no value there are only compiled)."""
    picks = {"v": "4", "seed": "abc", axis: value} | ({"skills-form": "run"} if value == "in-skills" else {})
    if axis == "bullet-ink":   # the ink rides in the bullet line
        picks["bullet"] = "dash"
        assert f'ink: "{value}"' in lib_code(picks, None)["bullet"]
        axis = "bullet"
        value = "dash"
    else:
        assert axis in lib_code(picks, None, ["Jan 2023 – Present"]) or value == SILENT.get(axis) or axis in NO_OWN_LINE
    if axis in HAND_AXES - {"date-style"}:   # no lib primitive reports these: compiled in their context, nothing to query
        picks |= {"skills-form": "grid", "boundary": "rule-above"} if axis in ("skills-label", "skills-gap", "rule-weight") else {}
        code = lib_code(picks, None)
        assert {"skills-label": "label-style", "skills-gap": "label-gap"}.get(axis, "") in code.get("skills-form", "") or axis not in NO_OWN_LINE
        metadata_of(tmp_path, build_cv(picks, None))
        return
    got = metadata_of(tmp_path, build_cv(picks, None))
    if SILENT.get(axis) != value or axis in ("boundary", "meta-style"):   # a lib default of page-frame / the header reports nothing
        assert (axis, value) in got, (axis, value, sorted(got))


# ---- hand-written axes (date-style, heading-weight, rule-weight, header composition, skills labels)

HEADER_HAND = ("name-weight", "name-case", "specline")
LABEL_FORMS = {"grid", "inline-label", "table", "marked-grid"}
WIDE = [f"Prenom{i} Nom{i * i % 997}" for i in range(1500)]


def test_hand_written_axes_are_drawn_within_their_sets_and_deterministic() -> None:
    for family in (None, "swiss-grid", "hard-edge", "gutter-rail"):
        for n in WIDE[:150]:
            p = draw(n, family=family, have=HAVE)
            assert p == draw(n, family=family, have=HAVE)
            for axis in HAND_AXES & set(p):
                assert p[axis] in OPTIONS[axis], (axis, p[axis])
            assert "date-style" in p


def test_rule_weight_only_with_a_rule_drawing_boundary() -> None:
    seen: set[str] = set()
    for n in WIDE[:600]:
        p = draw(n, family=None, have=HAVE)
        assert ("rule-weight" in p) == (p.get("boundary") in ("rule-above", "rule-below")), p
        seen |= {p["boundary"]} if "rule-weight" in p else set()
    assert seen == {"rule-above", "rule-below"}
    assert all("rule-weight" not in draw(n, family="gutter-rail", have=HAVE) for n in WIDE[:200])


def test_skills_label_and_gap_follow_the_skills_form() -> None:
    forms: dict[str, set[bool]] = {}
    for n in WIDE[:600]:
        p = draw(n, have=HAVE)
        assert ("skills-label" in p) == (p["skills-form"] in LABEL_FORMS), p
        assert ("skills-gap" in p) == (p["skills-form"] == "grid"), p
        forms.setdefault(p["skills-form"], set()).add("skills-label" in p)
    assert set(forms) == set(OPTIONS["skills-form"])


def test_light_name_never_under_conservative_and_header_axes_absent_for_signature_headers() -> None:
    for n in WIDE[:400]:
        assert draw(n, conservative=True, have=HAVE).get("name-weight") != "light"
    assert "light" in {draw(n, have=HAVE).get("name-weight") for n in WIDE[:400]}
    for family in NO_HEADER_AXES:
        for n in WIDE[:100]:
            p = draw(n, family=family, have=HAVE)
            assert not set(HEADER_HAND) & set(p), (family, p)
    assert all(set(HEADER_HAND) - {"specline"} <= set(draw(n, family="swiss-grid", have=HAVE)) for n in WIDE[:100])
    assert all(set(HEADER_HAND) <= set(draw(n, family="bold-display", have=HAVE)) for n in WIDE[:100])


def test_name_dates_role_only_draws_the_accent_date_style() -> None:
    for n in WIDE[:600]:
        p = draw(n, have=HAVE)
        if p["accent-role"] == "name-dates":
            assert p["date-style"] == "bold-accent"


@pytest.mark.sweep
@pytest.mark.parametrize("axis", sorted(HAND_AXES))
def test_no_value_of_a_hand_written_axis_exceeds_60_percent(axis: str) -> None:
    family = "bold-display" if axis == "specline" else None   # drawn only for families with a keyword line
    drawn = [p[axis] for n in WIDE if axis in (p := draw(n, family=family, have=HAVE))]
    counts = Counter(drawn)
    assert set(counts) == set(OPTIONS[axis]), (axis, counts)
    assert max(counts.values()) <= 0.6 * len(drawn), (axis, counts)


def test_hand_snippets_are_the_ready_to_paste_lets() -> None:
    p = {"v": "4", "seed": "x", "date-style": "italic-muted", "heading-weight": "semibold", "rule-weight": "heavy",
         "name-weight": "light", "name-case": "caps", "specline": "accent", "skills-form": "grid",
         "skills-label": "caps", "skills-gap": "open"}
    c = lib_code(p, None)
    assert c["date-style"] == '#set-date-style(weight: "regular", style: "italic", ink: "muted")'
    assert c["heading-weight"] == '#let heading-weight = "semibold"' and c["rule-weight"] == "#let rule-weight = 1.6pt"
    assert c["name-weight"] == '#let name-weight = "light"' and c["name-case"] == "#let name-case(it) = upper(it)"
    assert c["specline"] == '#let specline-st = it => text(weight: "bold", fill: accent, it)'
    assert c["skills-form"] == '#skills(groups, form: "grid", label-style: "caps", label-gap: 0.4em)'
    acc = lib_code({**p, "skills-label": "accent"}, None)["skills-form"]
    assert acc == '#skills(groups, form: "grid", label-style: "accent", accent: accent, label-gap: 0.4em)'
    assert "accent:" not in c["skills-form"]
    assert "ink: accent2" in lib_code({**p, "date-style": "bold-accent"}, "color-band")["date-style"]
    assert "ink: accent)" in lib_code({**p, "date-style": "bold-accent"}, None)["date-style"]
    sn = snippets(p, None)
    assert "// lib.typ; once, after the lib import" in sn["date-style"] and "// hand-written;" in sn["heading-weight"]
    assert "// lib.typ;" in sn["skills-form"] and "// hand-written;" in sn["specline"]
    assert "no keyword line" in lib_code({**p, "specline": "none"}, None)["specline"]


def test_verify_accepts_a_banner_with_the_new_axes_and_old_banners() -> None:
    new = ("// VARIATION: v=4 seed=abc date-place=inline date-style=bold-accent heading-weight=semibold rule-weight=medium "
           "name-weight=regular name-case=caps specline=muted skills-label=caps skills-gap=tight\n")
    out = check_variation("// vitae\n" + new + "#set page()\n", [])
    assert [lv for lv, _ in out] == [Level.INFO] * len(out) and "date-style=bold-accent" in out[0][1]
    parsed = parse_banner(new)
    assert parsed is not None and parsed["specline"] == "muted"
    old = check_variation("// vitae\n// VARIATION: v=4 seed=abc date-place=inline\n", [])
    assert all(lv is Level.INFO for lv, _ in old)


# ---- hand-written axes have a real effect (not just a compile)

def _svg(tmp_path: Path, body: str) -> bytes:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "e.typ"
    typ.write_text('#import "lib.typ": *\n#let accent = rgb("#1f3a5f")\n#let accent2 = rgb("#502d66")\n'
                   "#set page(width: 12cm, height: auto, margin: 1cm)\n" + body, encoding="utf-8")
    out = typst.compile(str(typ), root=str(tmp_path), format="svg")
    return out if isinstance(out, bytes) else out[0]


def _fills(svg: bytes) -> set[bytes]:
    return set(re.findall(rb'fill="(#[0-9a-f]{6})"', svg))


DATE_FILL = {"bold-muted": b"#6e6e6e", "regular-muted": b"#6e6e6e", "regular-body": b"#000000", "italic-muted": b"#6e6e6e",
             "bold-accent": b"#1f3a5f"}


@pytest.mark.typst
@pytest.mark.parametrize("role", ["decor", "text"])
def test_date_style_shows_under_an_accent_role_and_every_value_differs(tmp_path: Path, role: str) -> None:
    """Under accent-role decor / text lib recolours the family's date-st with the role's ink: the pick must still win, and
    keep the family's own font size (a 7pt date stays 7pt)."""
    outs: dict[str, bytes] = {}
    for value in DATE_STYLES:
        p = {"v": "4", "seed": "x", "date-style": value}
        body = (f'#set-accent-role("{role}", accent: accent)\n{lib_code(p, None)["date-style"].split("   //")[0]}\n'
                '#entry("Dev", "Acme", "Jan 2023", [x], date-st: it => text(size: 7pt, weight: "bold", it))')
        outs[value] = _svg(tmp_path, body)
        fills = _fills(outs[value])
        assert (DATE_FILL[value] in fills) and (b"#6e6e6e" in fills) == (DATE_FILL[value] == b"#6e6e6e"), (role, value, fills)
    assert len(set(outs.values())) == len(DATE_STYLES), role   # regular-muted and regular-body no longer coincide
    small = _svg(tmp_path, f'#set-accent-role("{role}", accent: accent)\n#set-date-style(weight: "regular")\n'
                 '#entry("Dev", "Acme", "Jan 2023", [x], date-st: it => text(size: 7pt, it))')
    big = _svg(tmp_path, f'#set-accent-role("{role}", accent: accent)\n#set-date-style(weight: "regular")\n'
               '#entry("Dev", "Acme", "Jan 2023", [x], date-st: it => text(size: 12pt, it))')
    assert small != big   # the family's size is kept, not replaced by a hardcoded one


@pytest.mark.typst
def test_date_style_is_reported_as_the_banner_axis(tmp_path: Path) -> None:
    for value in DATE_STYLES:
        p = {"v": "4", "seed": "x", "date-style": value}
        assert ("date-style", value) in metadata_of(tmp_path, build_cv(p, None)), value
    assert ("date-style", "bold-accent") in metadata_of(tmp_path, build_cv({"v": "4", "seed": "x", "date-style": "bold-accent"},
                                                                          "color-band"))


@pytest.mark.typst
@pytest.mark.parametrize("value", RULE_WEIGHTS)
def test_rule_weight_sets_the_drawn_rule_thickness(tmp_path: Path, value: str) -> None:
    code = lib_code({"v": "4", "seed": "x", "rule-weight": value}, None)["rule-weight"].split("   //")[0]
    svg = _svg(tmp_path, code + '\n#section("S", [x], stroke: rule-weight + accent, boundary: "rule-below")')
    assert f'stroke-width="{RULE_PT[value].removesuffix("pt")}"'.encode() in svg


def test_specline_is_drawn_only_for_families_whose_template_calls_it() -> None:
    fams = {f for f in FAMILIES if "specline(" in (ROOT / "templates/families" / f / "resume.typ").read_text(encoding="utf-8")}
    assert SPECLINE_FAMILIES == fams - NO_HEADER_AXES
    for family in (None, *FAMILIES):
        drawn = {"specline" in draw(n, family=family, have=HAVE) for n in WIDE[:80]}
        assert drawn == ({True} if family in SPECLINE_FAMILIES else {False}), family


SEEDS = [f"Candidate {i}" for i in range(300)]


def test_owned_boundary_is_drawn_for_its_owner_only() -> None:
    owned = dict(SIGNATURE_BOUNDARY_OWNER)
    assert owned == {"band": "color-band"}
    for family in (*FAMILIES, None):
        drawn = {draw(s, family=family, have=FULL).get("boundary") for s in SEEDS}
        for boundary, owner in owned.items():
            assert (boundary in drawn) == (family == owner), (family, boundary)


def test_languages_asset_draws_prominent_forms_only() -> None:
    free = {draw(s, family="swiss-grid", have=FULL).get("languages-form") for s in SEEDS}
    assert {"table", "in-skills"} <= free   # without the flag every form stays drawable
    for s in SEEDS:
        for family in ("swiss-grid", "color-band", None):
            assert draw(s, family=family, have=FULL, languages_asset=True).get("languages-form") in ("inline", "lines")


def test_languages_asset_flag_on_the_cli(capsys: pytest.CaptureFixture[str]) -> None:
    for s in SEEDS[:40]:
        variation.main(["--seed", s, "--family", "swiss-grid", "--languages-asset", "--json"])
        assert json.loads(capsys.readouterr().out)["languages-form"] in ("inline", "lines")
