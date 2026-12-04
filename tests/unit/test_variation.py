"""vitae.variation (vary v2): the draw is deterministic, stable under spelling variants, never returns the family's own
value, honours the conservative and compatibility rules, never runs out of options and spreads over every value."""
import json
from collections import Counter
from pathlib import Path

import pytest
from vitae import variation
from vitae.variation import (
    AXES,
    BULLETS,
    CENTRED_HEADINGS,
    CONTACT_STYLES,
    DATE_STYLES,
    FAMILY_BASE,
    HEADERS,
    HEADINGS,
    HUES,
    banner,
    draw,
    normalise,
    parse_banner,
    snippets,
)

ROOT = Path(__file__).resolve().parents[2]
FAMILIES = sorted(FAMILY_BASE)
NAMES = [f"Prenom{i} Nom{i * i % 97}" for i in range(200)]
HAVE = {"Nimbus Sans", "Liberation Sans", "Source Sans 3", "Libertinus Serif", "Noto Serif", "Source Serif 4", "PT Sans",
        "Fira Sans", "Public Sans", "Spectral", "Work Sans", "Alegreya", "Crimson Pro", "Open Sans", "Noto Sans"}


def test_same_input_same_banner_and_shape() -> None:
    a = draw("Marie Curie", family="swiss-grid")
    assert a == draw("Marie Curie", family="swiss-grid")
    assert banner(a) == banner(draw("Marie Curie", family="swiss-grid"))
    assert a["v"] == "2" and len(a["seed"]) == 12
    assert {"header", "heading", "bullet", "hue", "display", "body", "date-style", "contact-style"} <= set(a)
    assert AXES[0] == "header" and AXES[-1] == "contact-style" and len(AXES) == 9
    assert banner(a).startswith("// VARIATION: v=2 seed=") and banner(a).count("\n") == 0


@pytest.mark.parametrize("variant", ["  marie   CURIE ", "MARIE\tcurie", "Marie Curie\n", "marie curie"])
def test_whitespace_and_case_variants_are_the_same_candidate(variant: str) -> None:
    assert draw(variant, family="swiss-grid") == draw("Marie Curie", family="swiss-grid")


def test_nfc_variants_are_the_same_candidate() -> None:
    composed, decomposed = "Zoé André", "Zoé André"
    assert composed != decomposed and normalise(composed) == normalise(decomposed)
    assert draw(composed, family="swiss-grid") == draw(decomposed, family="swiss-grid")


def test_salt_and_family_change_the_picks() -> None:
    base = draw("Marie Curie", family="swiss-grid")
    assert draw("Marie Curie", salt="x", family="swiss-grid") == draw("Marie Curie", salt=" X ", family="swiss-grid")
    assert any(draw("Marie Curie", salt=s, family="swiss-grid") != base for s in "abcdefgh")
    assert len({draw("Marie Curie", family=f)["seed"] for f in FAMILIES}) == 14   # family is part of the seed


def test_family_table_covers_the_roster() -> None:
    roster = {p.name for p in (ROOT / "templates" / "families").iterdir() if p.is_dir()}
    assert set(FAMILY_BASE) == roster and len(roster) == 14
    for base in FAMILY_BASE.values():
        assert base["header"] in HEADERS and base["bullet"] in BULLETS and base["date-style"] in DATE_STYLES
        assert base["heading"] is None or base["heading"] in HEADINGS


@pytest.mark.parametrize("conservative", [False, True])
def test_family_own_value_is_never_drawn_and_set_is_never_empty(conservative: bool) -> None:
    for family, base in FAMILY_BASE.items():
        for n in NAMES[:60]:
            p = draw(n, family=family, conservative=conservative)   # an empty option set would assert here
            for axis in ("header", "heading", "bullet", "date-style"):
                assert base[axis] is None or p[axis] != base[axis], (family, axis)


def test_family_own_fonts_are_never_drawn() -> None:
    for family, pool in variation.FONTS.items():
        own_d, own_b = {n for n, _ in pool["display"]}, {n for n, _ in pool["body"]}
        for n in NAMES[:40]:
            p = draw(n, family=family, have=HAVE)
            assert p["display"] not in own_d and p["body"] not in own_b, family


def test_conservative_exclusions() -> None:
    for family in FAMILIES:
        for n in NAMES[:60]:
            p = draw(n, family=family, conservative=True)
            assert p["heading"] not in ("slab", "band") and p["header"] != "masthead" and p["hue"] != "magenta"
    loud = {draw(n, family="swiss-grid")["heading"] for n in NAMES}
    assert {"slab", "band"} <= loud   # the exclusion is the flag's doing, not a table accident
    assert "masthead" in {draw(n, family="swiss-grid")["header"] for n in NAMES}
    assert "magenta" in {draw(n, family="swiss-grid")["hue"] for n in NAMES}


def test_compatibility_rules() -> None:
    for family in FAMILIES:
        for n in NAMES[:80]:
            p = draw(n, family=family)
            if p["header"] != "centred":
                assert p["heading"] not in ("tick", "lozenge"), (family, n)
            if p["header"] == "masthead":
                assert p["heading"] != "band"
            if p["header"] == "centred":
                assert p["heading"] in CENTRED_HEADINGS
    seen = {(draw(n, family="swiss-grid")["header"], draw(n, family="swiss-grid")["heading"]) for n in NAMES}
    assert any(h == "centred" for h, _ in seen) and any(h == "masthead" for h, _ in seen)


@pytest.mark.parametrize("family", FAMILIES)
def test_spread_every_allowed_value_appears_and_none_exceeds_twice_its_share(family: str) -> None:
    picks = [draw(n, family=family, have=HAVE) for n in NAMES]
    base = FAMILY_BASE[family]
    for axis, options in (("header", HEADERS), ("bullet", BULLETS), ("hue", tuple(HUES)), ("date-style", DATE_STYLES),
                          ("contact-style", CONTACT_STYLES)):
        allowed = [o for o in options if o != base.get(axis)]
        counts = Counter(p[axis] for p in picks)
        assert set(counts) == set(allowed), (family, axis)
        assert max(counts.values()) <= 2 * len(NAMES) / len(allowed), (family, axis, counts)
    heads = Counter(p["heading"] for p in picks)   # centred-only values depend on the header: appearance only
    reachable = {h for h in HEADINGS if h != base["heading"] and (h not in ("tick", "lozenge") or base["header"] != "centred")}
    assert set(heads) == reachable, family   # tick/lozenge need a centred header, which engraved-card itself owns
    body = Counter(p["body"] for p in picks)
    assert max(body.values()) <= 2 * len(NAMES) / len(body), (family, body)
    for cls in ("serif", "sans"):   # the class is drawn first (half each), then the face within it
        counts = Counter(p["display"] for p in picks if p["display-class"] == cls)
        n_cls = sum(counts.values())
        assert counts and max(counts.values()) <= 2 * n_cls / len(counts), (family, cls, counts)
    assert {p["display-class"] for p in picks} == {"serif", "sans"}


def test_local_font_filter_and_unfiltered_fallback() -> None:
    for n in NAMES[:50]:
        p = draw(n, have={"Spectral", "Alegreya", "Work Sans"})
        assert p["display"] in ("Spectral", "Alegreya", "Work Sans") and p["body"] in ("Spectral", "Alegreya", "Work Sans")
    nothing = draw("Marie Curie", family="swiss-grid", have={"Nonexistent Face"})   # nothing local: unfiltered, not empty
    assert nothing["display"] and nothing["body"]


def test_v1_banner_parses_as_v1_and_v2_roundtrips() -> None:
    v1 = "// VARIATION: seed=abc date-place=inline date-color=ink contact-style=text contact-align=left\n"
    parsed = parse_banner("// FAMILY: x\n" + v1)
    assert parsed is not None and parsed["v"] == "1" and parsed["date-place"] == "inline"
    picks = draw("Marie Curie", family="editorial-serif")
    b = banner(picks)
    got = parse_banner("a\nb\nc\nd\ne\nf\n" + b + "\n#import")   # anywhere, not only the first lines
    assert got is not None and got["v"] == "2"
    assert got == {k: v for k, v in picks.items() if k != "display-class"}
    assert parse_banner("// vitae\n#set page()\n") is None


def test_snippet_for_every_axis_and_value() -> None:
    for family in (None, *FAMILIES):
        for n in NAMES[:30]:
            p = draw(n, family=family)
            sn = snippets(p, family)
            assert set(sn) == {"header", "heading", "bullet", "hue", "display", "body", "date-style", "contact-style"}
            assert all(v.strip() for v in sn.values())
    p = {"header": "two-row-left", "heading": "rule-inline", "bullet": "bar", "hue": "navy", "display": "Spectral",
         "body": "Work Sans", "date-style": "italic-muted", "contact-style": "text", "seed": "abc123"}
    sn = snippets(p, "swiss-grid")
    assert 'contact-align: "left"' in sn["header"] and 'rule: "inline"' in sn["heading"]
    assert 'list-marker("bar"' in sn["bullet"] and "--hue 230" in sn["hue"] and "--family swiss-grid" in sn["hue"]
    assert sn["contact-style"].startswith('#set-contact-style("text")') and 'style: "italic"' in sn["date-style"]
    assert snippets({**p, "header": "centred", "heading": "tick"})["header"].endswith("devices.md#header-centred")
    assert snippets({**p, "heading": "tick"})["heading"].endswith("devices.md#heading-tick")
    assert "masthead(" in snippets({**p, "header": "masthead"})["header"]
    assert snippets({**p, "contact-style": "icons"})["contact-style"].startswith("//")


def test_cli_text_json_and_unknown_family(capsys: pytest.CaptureFixture[str]) -> None:
    variation.main(["--seed", "Marie Curie", "--family", "clause-index", "--conservative"])
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("// VARIATION: v=2 seed=") and len(out) == 1 + 8 + 1
    assert out[-1].startswith("These picks are the direction of the personalisation pass")
    variation.main(["--seed", "Marie Curie", "--json", "--family", "clause-index"])
    data = json.loads(capsys.readouterr().out)
    assert data["v"] == "2" and set(data["snippets"]) >= {"header", "hue"} and data["guidance"]
    with pytest.raises(SystemExit) as e:
        variation.main(["--seed", "x", "--family", "nope"])
    assert e.value.code == 2
