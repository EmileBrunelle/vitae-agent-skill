"""vitae.variation: the per-candidate draw is deterministic, independent per axis, spread over every option, stable
under spelling variants of the name, pinned where a family owns an axis; the verify line is INFO only."""
import json

import pytest
from vitae import variation
from vitae.core.level import Level
from vitae.variation import AXES, PINS, banner, draw, normalise, parse_banner
from vitae.verify.gates import LAYOUT_GATES
from vitae.verify.variation import check_variation

NAMES = [f"Candidat{chr(65 + i % 26)}{i} Nom{chr(90 - i % 26)}{i * 7}" for i in range(50)]


def test_same_seed_same_picks() -> None:
    assert draw("Marie Curie") == draw("Marie Curie")
    assert set(draw("Marie Curie")) == {"seed", *AXES}
    assert all(draw("Marie Curie")[a] in AXES[a] for a in AXES)


def test_every_option_of_every_axis_appears_and_seeds_differ() -> None:
    picks = [draw(n) for n in NAMES]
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


def test_pinned_axis_never_varies() -> None:
    for family, pins in PINS.items():
        for n in NAMES:
            p = draw(n, family=family)
            assert all(p[a] == v for a, v in pins.items())
        free = {a for a in AXES if a not in pins}
        assert all({draw(n, family=family)[a] for n in NAMES} == set(AXES[a]) for a in free)
    assert PINS["keyline-corporate"]["heading-rule"] == "above"


def test_unpinned_family_draws_like_no_family_and_unknown_family_errors() -> None:
    assert draw("Marie Curie", family="swiss-grid") == draw("Marie Curie")
    with pytest.raises(ValueError, match="unknown family"):
        draw("Marie Curie", family="nope")


def test_banner_roundtrip_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    picks = draw("Marie Curie")
    b = banner(picks)
    assert b.startswith("// VARIATION: seed=") and len(picks["seed"]) == 12
    assert parse_banner("// FAMILY: x\n" + b + "\n#import") == picks
    variation.main(["--seed", "Marie Curie"])
    assert capsys.readouterr().out.strip() == b
    variation.main(["--seed", "Marie Curie", "--json", "--family", "clause-index"])
    assert json.loads(capsys.readouterr().out)["heading-rule"] == "inline"
    with pytest.raises(SystemExit):
        variation.main(["--seed", "x", "--family", "nope"])


def test_verify_line_present_and_absent() -> None:
    b = banner(draw("Marie Curie"))
    (lvl, msg), = check_variation("// FAMILY: swiss-grid\n" + b + "\n")
    assert lvl is Level.INFO and msg == b.removeprefix("// ")
    (lvl, msg), = check_variation("// FAMILY: swiss-grid\n#set page()\n")
    assert lvl is Level.INFO and "no VARIATION banner" in msg and "`vary`" in msg
    (lvl, _), = check_variation("a\nb\nc\nd\ne\n" + b)   # beyond the header lines: not a banner
    assert "no VARIATION banner" in _
    assert "variation" in [g.name for g in LAYOUT_GATES]
