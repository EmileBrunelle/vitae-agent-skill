"""Contract: once `set-accent-role` is called, a part OUTSIDE the role is in ink (the body colour) even where the family
styles it with an accent colour: dates (`date-st: accent`) and list markers (`list-marker(.., accent / accent2)`), as the
docs say ("rules and bullets in ink" under `text`). A part INSIDE the role is in the accent. Pixel checks on two families'
own resume.typ. Also: lib's `entry` records `meta-style` and `accent-role` even at the family default (so a late setter is
visible as mixed values), and `set-gutter-width` refuses a non-length."""
from __future__ import annotations

import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool
from PIL import Image
from test_document_axes_precedence import IMPORT, MAGENTA, magenta_in_dates
from vitae.verify.pdf import word_boxes

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and pdf_tool("pdftoppm")), reason="typst CLI + poppler needed")

# keyline-corporate: date accent, bullets dark; color-band: dates accent, bullets accent2 (a duotone family)
FAMILIES = ("keyline-corporate", "color-band")
# role -> (dates in the accent?, bullets in the accent?)
ROLES = {"decor": (False, True), "text": (False, False), "name-dates": (True, False)}


def compile_family(tmp: Path, family: str, line: str) -> Path:
    shutil.copytree(ROOT / "templates", tmp / "templates", ignore=shutil.ignore_patterns("academic"), dirs_exist_ok=True)
    src = tmp / "templates" / "families" / family / "resume.typ"
    text = src.read_text(encoding="utf-8")
    assert text.count(IMPORT) == 1
    src.write_text(text.replace(IMPORT, IMPORT + line), encoding="utf-8")
    pdf = tmp / "o.pdf"
    subprocess.run(["typst", "compile", "--root", str(tmp), str(src), str(pdf)], check=True, capture_output=True, text=True)
    return pdf


def _page_png(tmp: Path, pdf: Path) -> Image.Image:
    for f in tmp.glob("pg*.png"):
        f.unlink()
    subprocess.run(["pdftoppm", "-r", "144", "-f", "1", "-l", "1", "-png", str(pdf), str(tmp / "pg")], check=True)
    return Image.open(next(tmp.glob("pg*.png"))).convert("RGB")


def _dominant(im: Image.Image, boxes: list[tuple[int, int, int, int]]) -> tuple[int, int, int] | None:
    """The most common exact non-white colour inside `boxes` (pixel coordinates), None when there is no ink."""
    seen: Counter[tuple[int, int, int]] = Counter()
    for x0, y0, x1, y1 in boxes:
        for x in range(max(x0, 0), min(x1, im.width)):
            for y in range(max(y0, 0), min(y1, im.height)):
                px = im.getpixel((x, y))
                if isinstance(px, tuple) and sum(px) < 3 * 235:
                    seen[(px[0], px[1], px[2])] += 1
    return seen.most_common(1)[0][0] if seen else None


def body_ink(tmp: Path, pdf: Path) -> tuple[int, int, int] | None:
    """The body ink: the dominant colour of the words below the header (a header band has its own colour)."""
    im = _page_png(tmp, pdf)
    ws = (word_boxes(str(pdf), with_text=True) or [[]])[0]
    return _dominant(im, [(int(w[0][0] * 2), int(w[0][1] * 2), int(w[0][2] * 2) + 1, int(w[0][3] * 2) + 1) for w in ws
                          if "YYYY" not in w[1] and w[0][1] * 2 > im.height * 0.3])


def date_ink(tmp: Path, pdf: Path) -> tuple[int, int, int] | None:
    im = _page_png(tmp, pdf)
    ws = (word_boxes(str(pdf), with_text=True) or [[]])[0]
    return _dominant(im, [(int(w[0][0] * 2), int(w[0][1] * 2), int(w[0][2] * 2) + 1, int(w[0][3] * 2) + 1) for w in ws if "YYYY" in w[1]])


def bullet_ink(tmp: Path, family: str, pdf: Path) -> tuple[int, int, int] | None:
    """The marker colour: the dominant colour of a 5 x 8 pt box on every <vitae-bullet> (text starts further right)."""
    src = tmp / "templates" / "families" / family / "resume.typ"
    out = subprocess.run(["typst", "query", "--root", str(tmp), str(src), "<vitae-bullet>", "--field", "value"],
                         check=True, capture_output=True, text=True).stdout
    marks = [m for m in json.loads(out) if m["page"] == 1]
    assert marks
    im = _page_png(tmp, pdf)
    return _dominant(im, [(int(m["x"] * 2), int((m["y"] - 8) * 2), int(m["x"] * 2) + 10, int(m["y"] * 2) + 4) for m in marks])


@pytest.mark.parametrize("role", list(ROLES))
@pytest.mark.parametrize("family", FAMILIES)
def test_parts_follow_the_documented_role(tmp_path: Path, family: str, role: str) -> None:
    base = compile_family(tmp_path / "base", family, "")
    drawn = compile_family(tmp_path / "role", family, f'#set-accent-role("{role}", accent: rgb("#ff00ff"))\n')
    ink = body_ink(tmp_path / "role", drawn)
    dates, bullets = ROLES[role]
    assert date_ink(tmp_path / "base", base) != ink            # the family's own date colour is an accent, not the ink
    assert date_ink(tmp_path / "role", drawn) == (MAGENTA if dates else ink)
    want = MAGENTA if bullets else ink
    assert bullet_ink(tmp_path / "role", family, drawn) == want


@pytest.mark.parametrize("family", FAMILIES)
def test_without_a_role_the_family_keeps_its_own_colours(tmp_path: Path, family: str) -> None:
    pdf = compile_family(tmp_path, family, "")
    assert MAGENTA not in (date_ink(tmp_path, pdf), bullet_ink(tmp_path, family, pdf))
    assert date_ink(tmp_path, pdf) != body_ink(tmp_path, pdf)


def test_an_ink_colour_given_still_wins_outside_the_role(tmp_path: Path) -> None:
    pdf = compile_family(tmp_path, "keyline-corporate", '#set-accent-role("text", accent: rgb("#00ff00"), ink: rgb("#ff00ff"))\n')
    assert magenta_in_dates(pdf) > 0       # the date is outside "text": the ink, magenta here


def axis_pairs(tmp: Path, body: str) -> set[tuple[str, str]]:
    src = tmp / "d.typ"
    src.write_text('#import "templates/lib.typ": *\n' + body, encoding="utf-8")
    shutil.copytree(ROOT / "templates", tmp / "templates", ignore=shutil.ignore_patterns("academic"), dirs_exist_ok=True)
    out = subprocess.run(["typst", "query", "--root", str(tmp), str(src), "<vitae-axis>", "--field", "value"],
                         check=True, capture_output=True, text=True).stdout
    return {(v["axis"], v["value"]) for v in json.loads(out) if isinstance(v, dict)
            and isinstance(v.get("axis"), str) and isinstance(v.get("value"), str)}


def test_entry_records_the_family_default_and_a_late_setter_shows_as_mixed(tmp_path: Path) -> None:
    pairs = axis_pairs(tmp_path, '#entry("A", "B", "2020", "")\n#set-meta-style("muted")\n#set-accent-role("text", accent: red)\n'
                                '#entry("C", "D", "2021", "")\n')
    assert {("meta-style", "family"), ("meta-style", "muted"), ("accent-role", "family"), ("accent-role", "text")} <= pairs


def test_entry_with_no_setter_records_only_the_family_values(tmp_path: Path) -> None:
    pairs = axis_pairs(tmp_path, '#entry("A", "B", "2020", "")\n')
    assert ("meta-style", "family") in pairs and ("accent-role", "family") in pairs
    assert not {v for a, v in pairs if a in ("meta-style", "accent-role")} - {"family"}


def test_set_gutter_width_refuses_a_non_length(tmp_path: Path) -> None:
    (tmp_path / "templates").mkdir()
    shutil.copytree(ROOT / "templates", tmp_path / "templates", ignore=shutil.ignore_patterns("academic"), dirs_exist_ok=True)
    for bad in ("2.6", '"2.6cm"'):
        (tmp_path / "d.typ").write_text(f'#import "templates/lib.typ": *\n#set-gutter-width({bad})\n#entry("A", "B", "2020", "")\n',
                                        encoding="utf-8")
        r = subprocess.run(["typst", "compile", "--root", str(tmp_path), str(tmp_path / "d.typ"), str(tmp_path / "o.pdf")],
                           capture_output=True, text=True, check=False)
        assert r.returncode != 0 and "set-gutter-width: the width is a length" in r.stderr
    (tmp_path / "d.typ").write_text('#import "templates/lib.typ": *\n#set-gutter-width(3cm)\n#entry("A", "B", "2020", "")\n',
                                    encoding="utf-8")
    subprocess.run(["typst", "compile", "--root", str(tmp_path), str(tmp_path / "d.typ"), str(tmp_path / "o.pdf")], check=True)
