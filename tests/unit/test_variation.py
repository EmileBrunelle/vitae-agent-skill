"""vitae.variation: the per-candidate draw is deterministic, independent per axis, spread over every option, stable
under spelling variants of the name, bounded by the per-family table; the verify line is INFO, or WARN on a mismatch."""
import json
import re
import shutil
from pathlib import Path

import pytest
from vitae import variation
from vitae.core.level import Level
from vitae.variation import AXES, FAMILY_AXES, banner, draw, normalise, parse_banner, snippets
from vitae.verify.gates import LAYOUT_GATES, make_context
from vitae.verify.groups import typst_values
from vitae.verify.variation import check_variation

pytestmark = pytest.mark.markdown   # reads the family docs

ROOT = Path(__file__).resolve().parents[2]
NAMES = [f"Candidat{chr(65 + i % 26)}{i} Nom{chr(90 - i % 26)}{i * 7}" for i in range(50)]


def test_same_seed_same_picks() -> None:
    assert draw("Marie Curie") == draw("Marie Curie")
    assert set(draw("Marie Curie")) == {"seed", *AXES}
    assert all(draw("Marie Curie")[a] in AXES[a] for a in AXES)


def test_every_option_of_every_axis_appears_and_seeds_differ() -> None:
    picks = [draw(n, family="keyline-corporate") for n in NAMES]   # a family that honours every axis
    for axis, options in AXES.items():
        assert {p[axis] for p in picks} == set(options), axis
    assert len({p["seed"] for p in picks}) == 50
    assert len({tuple(p[a] for a in AXES) for p in picks}) > 10


def test_axes_are_independent() -> None:
    picks = [draw(n) for n in NAMES]
    seen = {(p["date-place"], p["contact-style"]) for p in picks}
    assert len(seen) == 4   # every pair of two binary axes occurs: no axis is a function of another


@pytest.mark.parametrize("variant", ["  marie   CURIE ", "MARIE\tcurie", "Marie Curie\n"])
def test_whitespace_and_case_variants_are_the_same_candidate(variant: str) -> None:
    assert draw(variant) == draw("Marie Curie")


def test_nfc_variants_are_the_same_candidate() -> None:
    assert draw("Zoé André") == draw("Zoé André")
    assert normalise("Émile") == normalise("Émile")


def test_salt_changes_picks() -> None:
    base = draw("Marie Curie")
    salted = [draw("Marie Curie", salt=s) for s in "abcdefgh"]
    assert all(s["seed"] != base["seed"] for s in salted)
    assert any(s != base for s in salted)
    assert draw("Marie Curie", salt="x") == draw("Marie Curie", salt=" X ")


def test_family_table_covers_the_roster_and_respects_every_cell() -> None:
    roster = {p.name for p in (ROOT / "templates" / "families").iterdir() if p.is_dir()}
    assert set(FAMILY_AXES) == roster and len(roster) == 14
    for family, cells in FAMILY_AXES.items():
        assert set(cells) == set(AXES), family
        for axis, options in cells.items():
            assert options and set(options) <= set(AXES[axis]) | {"accent2"}, (family, axis)
        for n in NAMES:
            p = draw(n, family=family)
            assert all(p[a] in cells[a] for a in AXES), (family, n)
        for axis, options in cells.items():   # every allowed value is reachable, a one-value cell never moves
            assert {draw(n, family=family)[axis] for n in NAMES} == set(options), (family, axis)


def test_pins_match_the_families_own_files() -> None:
    for family, cells in FAMILY_AXES.items():
        src = (ROOT / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8")
        date_st = re.search(r"date-st:.*", src)
        assert date_st is not None, family
        assert ("accent2" in date_st.group(0)) == (cells["date-color"] == ("accent2",)), family
        assert (src.count("header-two-row") > 0) == ("left" in cells["contact-align"]), family


# Accent role of each family doc (references/design/families/<f>.md, line 7): where the doc forbids coloured dates or
# spends the accent elsewhere the date colour is pinned to ink; only keyline-corporate allows accent dates.
DATE_COLOR = {
    "avant-poster": ("accent2",), "color-band": ("accent2",), "gutter-rail": ("accent2",), "hard-edge": ("accent2",),
    "mono-technical": ("accent2",), "keyline-corporate": ("accent", "ink"),
    **dict.fromkeys(("bold-display", "clause-index", "editorial-serif", "engraved-card", "humanist-quiet",
                     "margin-index", "quiet-luxury", "swiss-grid"), ("ink",)),
}


def test_date_color_per_family_follows_the_family_doc() -> None:
    assert {f: c["date-color"] for f, c in FAMILY_AXES.items()} == DATE_COLOR
    for family, allowed in DATE_COLOR.items():
        doc = (ROOT / "references" / "design" / "families" / f"{family}.md").read_text(encoding="utf-8")
        role = next(line for line in doc.splitlines() if line.startswith("- **Accent role**"))
        if "accent" in allowed:
            assert "dates" in role and "by default" in role, family   # the doc says accent dates are allowed
        elif allowed == ("ink",):   # the doc forbids coloured dates or says the accent budget is spent elsewhere
            assert any(k in role for k in ("stay", "No coloured text", "Everything else", "whole budget")), family


def test_unknown_or_absent_family_is_conservative_and_unknown_errors() -> None:
    for n in NAMES:
        p = draw(n)
        assert p["contact-align"] == "right"
        assert p["date-color"] in ("accent", "ink")
    assert {draw(n)["date-place"] for n in NAMES} == {"right", "inline"}
    assert {draw(n)["contact-style"] for n in NAMES} == {"icons", "text"}
    with pytest.raises(ValueError, match="unknown family"):
        draw("Marie Curie", family="nope")


def test_removed_axes_are_gone() -> None:
    assert "heading-rule" not in AXES and "heading-mark" not in AXES and "muted" not in AXES["date-color"]


def test_snippet_for_every_axis_and_pick() -> None:
    for family in (None, *FAMILY_AXES):
        for n in NAMES[:20]:
            p = draw(n, family=family)
            sn = snippets(p, family)
            assert set(sn) == set(AXES)
            assert all(v.strip() for v in sn.values())
    base = {"seed": "x", "date-place": "inline", "date-color": "ink", "contact-style": "text", "contact-align": "left"}
    sn = snippets(base, "swiss-grid")
    assert sn["date-place"].startswith('#set-date-place("inline")') and "date-place:" not in sn["date-place"].split("//")[0].replace("set-date-place", "")
    free = snippets(base)["date-color"]   # no family: the date-st override
    assert 'fill: ink' in free and 'weight: "bold"' in free
    assert sn["contact-style"].startswith('#set-contact-style("text")')
    assert sn["contact-align"].startswith('contact-align: "left", align: "top"')
    assert snippets(base, "quiet-luxury")["contact-style"] == sn["contact-style"] == snippets(base)["contact-style"]
    assert "nothing to add" in snippets(base, "swiss-grid")["date-color"] and "date-st" in snippets(base)["date-color"]
    assert 'fill: accent,' in snippets({**base, "date-color": "accent"})["date-color"]
    assert "accent2" in snippets({**base, "date-color": "accent2"}, "hard-edge")["date-color"]
    assert snippets({**base, "date-place": "right"})["date-place"].startswith("//")


def test_banner_roundtrip_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    picks = draw("Marie Curie")
    b = banner(picks)
    assert b.startswith("// VARIATION: seed=") and len(picks["seed"]) == 12
    assert parse_banner("// FAMILY: x\n" + b + "\n#import") == picks
    assert parse_banner("a\nb\nc\nd\ne\nf\n" + b) == picks   # anywhere, not only the first lines
    variation.main(["--seed", "Marie Curie"])
    out = capsys.readouterr().out.splitlines()
    assert out[0] == b and len(out) == 1 + len(AXES) and all(line.strip() for line in out[1:])
    variation.main(["--seed", "Marie Curie", "--json", "--family", "clause-index"])
    data = json.loads(capsys.readouterr().out)
    assert set(data["snippets"]) == set(AXES) and data["seed"] == picks["seed"]
    with pytest.raises(SystemExit):
        variation.main(["--seed", "x", "--family", "nope"])


def _meta(**kv: str) -> list[object]:
    return [{"axis": a, "value": v} for a, v in kv.items()]


BANNER = "// VARIATION: seed=abc date-place=inline date-color=ink contact-style=text contact-align=left\n"


def test_verify_line_present_and_absent() -> None:
    b = banner(draw("Marie Curie"))
    (lvl, msg), = check_variation("// FAMILY: swiss-grid\n" + b + "\n")
    assert lvl is Level.INFO and msg == b.removeprefix("// ")
    (lvl, msg), = check_variation("// FAMILY: swiss-grid\n#set page()\n", _meta(**{"date-place": "right"}))
    assert lvl is Level.INFO and "no VARIATION banner" in msg and "`vary`" in msg
    (lvl, msg), = check_variation("a\nb\nc\nd\ne\nf\n" + b + "\n")   # banner anywhere
    assert lvl is Level.INFO and "VARIATION: seed=" in msg
    assert "variation" in [g.name for g in LAYOUT_GATES]


def test_verify_match_is_info_only() -> None:
    res = check_variation(BANNER, _meta(**{"date-place": "inline", "contact-style": "text", "contact-align": "left"}))
    assert [lvl for lvl, _ in res] == [Level.INFO]


def test_verify_mismatch_warns_with_axis_values_and_snippet() -> None:
    res = check_variation(BANNER, _meta(**{"date-place": "right", "contact-style": "text", "contact-align": "left"}))
    warns = [m for lvl, m in res if lvl is Level.WARN]
    assert len(warns) == 1
    assert "date-place" in warns[0] and "inline" in warns[0] and "right" in warns[0] and '#set-date-place("inline")' in warns[0]
    assert all(lvl is not Level.FAIL for lvl, _ in res)


def test_verify_mixed_values_warn_even_when_the_banner_value_is_among_them() -> None:
    # two entries, one inline: mixed, so WARN naming both values and the fix, never FAIL
    res = check_variation(BANNER, [
        *_meta(**{"contact-style": "text", "contact-align": "left"}),
        {"axis": "date-place", "value": "right"}, {"axis": "date-place", "value": "inline"}])
    warns = [m for lvl, m in res if lvl is Level.WARN]
    assert len(warns) == 1 and "mixed date-place values (inline, right)" in warns[0] and "#set-date-place" in warns[0]
    assert all(lvl is not Level.FAIL for lvl, _ in res)
    mixed = check_variation(BANNER, [*_meta(**{"date-place": "inline", "contact-align": "left"}),
                                     {"axis": "contact-style", "value": "icons"}, {"axis": "contact-style", "value": "text"}])
    assert next(m for lvl, m in mixed if lvl is Level.WARN).startswith("variation: mixed contact-style values")


def test_verify_missing_axis_depends_on_default() -> None:
    # axis without metadata, banner names a non-default value: WARN; names the default: fine
    res = check_variation(BANNER, _meta(**{"date-place": "inline"}))
    assert sorted(m.split()[3] for lvl, m in res if lvl is Level.WARN) == ["contact-align=left,", "contact-style=text,"]
    dflt = "// VARIATION: seed=a date-place=right contact-style=icons contact-align=right date-color=ink\n"
    assert [lvl for lvl, _ in check_variation(dflt, _meta(**{"date-place": "right"}))] == [Level.INFO]


def test_verify_no_metadata_is_info_and_unqueryable_is_silent() -> None:
    res = check_variation(BANNER, [])
    assert [lvl for lvl, _ in res] == [Level.INFO, Level.INFO] and "predates variation metadata" in res[1][1]
    assert check_variation(BANNER, [{"junk": 1}, 3, "x"])[1][1].startswith("lib.typ predates")
    assert [lvl for lvl, _ in check_variation(BANNER, None)] == [Level.INFO]


def test_verify_reads_metadata_from_a_compiled_document(tmp_path: Path) -> None:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(BANNER + '#import "lib.typ": *\n#entry("Role", "Org", "2020", none, date-place: "inline")\n', encoding="utf-8")
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    if not values:
        pytest.skip("lib.typ does not emit <vitae-axis> metadata yet")
    res = check_variation(typ.read_text(encoding="utf-8"), values)
    assert any(lvl is Level.WARN and "contact-style" in m for lvl, m in res) or all(lvl is Level.INFO for lvl, _ in res)
    ok = BANNER.replace("contact-style=text", "contact-style=icons").replace("contact-align=left", "contact-align=right")
    assert [lvl for lvl, _ in check_variation(ok, values)] == [Level.INFO]
    bad = ok.replace("date-place=inline", "date-place=right")
    assert any(lvl is Level.WARN and "date-place" in m for lvl, m in check_variation(bad, values))


def test_make_context_reads_axis_metadata_in_the_batched_query(tmp_path: Path) -> None:
    """The <vitae-axis> values ride the marks query (no extra `typst query` spawn); the other marks stay clean."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(BANNER + '#import "lib.typ": *\n#entry("Role", "Org", "2020", none, date-place: "inline")\n', encoding="utf-8")
    ctx = make_context(str(typ), "", "", typ.read_text(encoding="utf-8"), None, root=str(tmp_path))
    if ctx.axis_values is None:
        pytest.skip("typst query unavailable")
    assert {"axis": "date-place", "value": "inline"} in ctx.axis_values
    assert ctx.mark_notes == ()
