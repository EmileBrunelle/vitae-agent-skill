"""Contract: `set-boundary(value)` is a state-backed document setter. Placed before or after the family's own wrappers
(but before the first section) it reaches every section of a family that delegates to lib: the `boundary` axis reports the
value and the page changes. A `boundary:` passed to one `section(...)` call stays a per-section override; an invalid value
asserts. Checked on color-band (device family) and margin-index (hang family)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT

pytestmark = pytest.mark.skipif(not shutil.which("typst"), reason="typst CLI needed")

IMPORT = '#import "../../lib.typ": *\n'
WRAPPERS = "#let section = wd-section(section)\n"
FAMILIES = ("color-band", "margin-index")


def build(tmp: Path, family: str, line: str, where: str, sections: str = "") -> tuple[Path, str]:
    """Write the family's resume.typ with `line` inserted early (after the lib import) or late (after the wrappers),
    and `sections` appended; returns (the .typ, the root)."""
    shutil.copytree(ROOT / "templates", tmp / "templates", ignore=shutil.ignore_patterns("academic"), dirs_exist_ok=True)
    src = tmp / "templates" / "families" / family / "resume.typ"
    text = src.read_text(encoding="utf-8")
    anchor = IMPORT if where == "early" else WRAPPERS
    assert text.count(anchor) == 1
    src.write_text(text.replace(anchor, anchor + line), encoding="utf-8")
    if sections:
        src.write_text(src.read_text(encoding="utf-8") + sections, encoding="utf-8")
    return src, str(tmp)


def compile_png(tmp: Path, src: Path) -> bytes:
    out = tmp / "p.png"
    subprocess.run(["typst", "compile", "--root", str(tmp), "--format", "png", "--ppi", "60", "--pages", "1",
                    str(src), str(out)], check=True, capture_output=True, text=True)
    return out.read_bytes()


def boundaries(tmp: Path, src: Path) -> set[str]:
    out = subprocess.run(["typst", "query", "--root", str(tmp), str(src), "<vitae-axis>", "--field", "value"],
                         check=True, capture_output=True, text=True).stdout
    return {d["value"] for d in json.loads(out) if d["axis"] == "boundary"}


@pytest.mark.parametrize("where", ["early", "late"])
@pytest.mark.parametrize("family", FAMILIES)
def test_set_boundary_reaches_every_section_wherever_it_sits_before_the_first_one(tmp_path: Path, family: str, where: str) -> None:
    base_src, _ = build(tmp_path / "base", family, "", where)
    set_src, _ = build(tmp_path / "set", family, '#set-boundary("none")\n', where)
    assert boundaries(tmp_path / "base", base_src) == {"family"}
    assert boundaries(tmp_path / "set", set_src) == {"none"}                      # every section took the pick
    assert compile_png(tmp_path / "set", set_src) != compile_png(tmp_path / "base", base_src)   # band / rule gone


def test_color_band_band_pick_changes_the_render_from_the_family_device(tmp_path: Path) -> None:
    base_src, _ = build(tmp_path / "a", "color-band", "", "late")
    rule_src, _ = build(tmp_path / "b", "color-band", '#set-boundary("rule-below")\n', "late")
    assert boundaries(tmp_path / "b", rule_src) == {"rule-below"}
    assert compile_png(tmp_path / "b", rule_src) != compile_png(tmp_path / "a", base_src)


@pytest.mark.parametrize("family", FAMILIES)
def test_an_explicit_section_boundary_stays_a_per_section_override(tmp_path: Path, family: str) -> None:
    src, _ = build(tmp_path / "x", family, '#set-boundary("none")\n', "early",
                   '\n#section("Override", boundary: "family")[x]\n')
    assert boundaries(tmp_path / "x", src) == {"none", "family"}


def test_an_invalid_boundary_value_asserts(tmp_path: Path) -> None:
    src, _ = build(tmp_path / "bad", "color-band", '#set-boundary("wavy")\n', "early")
    res = subprocess.run(["typst", "compile", "--root", str(tmp_path / "bad"), str(src), str(tmp_path / "o.pdf")],
                         capture_output=True, text=True, check=False)
    assert res.returncode != 0 and "boundary is one of" in res.stderr
