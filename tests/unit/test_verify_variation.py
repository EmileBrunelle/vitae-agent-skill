"""verify/variation: the banner (v2) against the two axes lib.typ reports (contact-style, bullet). INFO or WARN, never FAIL."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from _paths import ROOT
from vitae.core.level import Level
from vitae.verify.gates import LAYOUT_GATES, make_context
from vitae.verify.groups import typst_values
from vitae.verify.variation import check_variation, declares_boundary_none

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
    assert lvl is Level.INFO and msg == "VARIATION banner is v1: re-run vary.py (v3)"


def test_the_banner_is_found_anywhere_in_the_file() -> None:
    res = check_variation("a\nb\nc\nd\ne\nf\n" + V2, None)
    assert _levels(res) == [Level.INFO] and "bullet=circle" in res[0][1]


def test_a_matching_v2_banner_is_info_only() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle")))
    assert _levels(res) == [Level.INFO]


def test_only_contact_style_and_bullet_are_compared() -> None:
    # v1 axes and family-code axes in the metadata are ignored, whatever they say
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle"), ("date-place", "inline"),
                                    ("contact-align", "left"), ("heading", "slab")))
    assert _levels(res) == [Level.INFO]


def test_a_bullet_mismatch_warns_with_the_fixing_snippet() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "dot")))
    (w,) = _warns(res)
    assert "bullet=circle" in w and "applied dot" in w and 'list-marker("circle", accent)' in w
    assert Level.FAIL not in _levels(res)


def test_a_duotone_family_banner_makes_the_bullet_fix_use_hue_b() -> None:
    for family, hue in (("color-band", "accent2"), ("hard-edge", "accent2"), ("swiss-grid", "accent")):
        src = f"// vitae: pages=1\n// FAMILY: {family}\n" + V2
        (w,) = _warns(check_variation(src, _meta(("contact-style", "text"), ("bullet", "dot"))))
        assert f'list-marker("circle", {hue}))' in w, (family, w)
    (w,) = _warns(check_variation(V2, _meta(("contact-style", "text"), ("bullet", "dot"))))   # no FAMILY banner
    assert 'list-marker("circle", accent))' in w
    far = "\n".join(["a"] * 5) + "\n// FAMILY: color-band\n" + V2   # the banner is read from the first lines only
    (w,) = _warns(check_variation(far, _meta(("contact-style", "text"), ("bullet", "dot"))))
    assert 'list-marker("circle", accent))' in w


def test_a_contact_style_mismatch_warns_with_the_fixing_snippet() -> None:
    res = check_variation(V2, _meta(("contact-style", "icons"), ("bullet", "circle")))
    (w,) = _warns(res)
    assert "contact-style=text" in w and "applied icons" in w and '#set-contact-style("text")' in w


def test_mixed_bullet_kinds_warn_even_when_the_banner_kind_is_among_them() -> None:
    res = check_variation(V2, _meta(("contact-style", "text"), ("bullet", "circle"), ("bullet", "dot")))
    (w,) = _warns(res)
    assert "mixed bullet values (circle, dot)" in w and 'list-marker("circle"' in w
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


def test_verify_reads_the_applied_axes_from_a_compiled_document(tmp_path: Path) -> None:
    typ = _write(tmp_path, '#set-contact-style("text")\n' + LIST % "circle")
    values = typst_values(str(typ), "<vitae-axis>", str(tmp_path))
    if not values:
        pytest.skip("typst query unavailable")
    assert _levels(check_variation(typ.read_text(encoding="utf-8"), values)) == [Level.INFO]
    wrong = _write(tmp_path, '#set-contact-style("text")\n' + LIST % "bar")
    res = check_variation(wrong.read_text(encoding="utf-8"), typst_values(str(wrong), "<vitae-axis>", str(tmp_path)))
    assert len(_warns(res)) == 1 and "applied bar" in _warns(res)[0]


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
