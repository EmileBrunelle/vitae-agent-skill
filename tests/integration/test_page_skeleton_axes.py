"""Page-skeleton axes of templates/lib.typ (layout, margins, heading-place, boundary, heading-case): each value is
recorded as a `<vitae-axis>` metadata, and the layout it names is measured on the compiled PDF (pdftotext -bbox x
coordinates, pdftoppm luma). Every default keeps the lib's rendering (checked against every family by md5 outside this file).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool
from PIL import Image

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and pdf_tool("pdftotext") and pdf_tool("pdftoppm")),
                                reason="typst CLI + poppler needed")

HEAD = '#import "lib.typ": *\n#set page(width: 15cm, height: 12cm, margin: 1cm)\n#set text(size: 10pt)\n'
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')


def build(tmp: Path, body: str) -> Path:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp)
    src = tmp / "t.typ"
    src.write_text(HEAD + body, encoding="utf-8")
    subprocess.run(["typst", "compile", str(src), str(tmp / "t.pdf")], check=True, capture_output=True, text=True)
    return src


def axes(src: Path) -> list[tuple[str, str]]:
    out = subprocess.run(["typst", "query", str(src), "<vitae-axis>", "--field", "value"], check=True,
                         capture_output=True, text=True).stdout
    return [(d["axis"], d["value"]) for d in json.loads(out)]


def words(tmp: Path) -> dict[str, tuple[float, float, float, float]]:
    html = subprocess.run(["pdftotext", "-bbox", str(tmp / "t.pdf"), "-"], check=True, capture_output=True,
                          text=True).stdout
    return {m[5]: (float(m[1]), float(m[2]), float(m[3]), float(m[4])) for m in WORD.finditer(html)}


def reading_order(tmp: Path) -> list[str]:
    return subprocess.run(["pdftotext", str(tmp / "t.pdf"), "-"], check=True, capture_output=True,
                          text=True).stdout.split()


def min_luma(tmp: Path, y_frac: tuple[float, float] = (0.0, 1.0)) -> int:
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp / "t.pdf"), str(tmp / "p")], check=True)
    im = Image.open(tmp / "p.png").convert("L")
    w, h = im.size
    lo, _ = im.crop((0, int(h * y_frac[0]), w, int(h * y_frac[1]))).getextrema()
    return lo


# ---------------- layout ----------------
SIDE = "side-a side-b side-c"
MAIN = "main-a main-b main-c"


def frame(layout: str, extra: str = "") -> str:
    return f'#page-frame(layout: "{layout}", side: [{SIDE}], main: [{MAIN}]{extra})'


@pytest.mark.parametrize("layout", ["sidebar-left", "sidebar-right"])
def test_two_column_layout_places_the_sidebar_and_keeps_columns_contiguous(tmp_path: Path, layout: str) -> None:
    src = build(tmp_path, frame(layout))
    assert axes(src) == [("layout", layout)]
    w = words(tmp_path)
    assert (w["side-a"][0] < w["main-a"][0]) == (layout == "sidebar-left")
    assert (w["side-c"][2] < w["main-a"][0]) == (layout == "sidebar-left")
    order = reading_order(tmp_path)
    s0, m0 = order.index("side-a"), order.index("main-a")
    assert order[s0:s0 + 3] == SIDE.split() and order[m0:m0 + 3] == MAIN.split()
    assert (s0 < m0) == (layout == "sidebar-left")


def test_single_layout_is_the_main_column_and_records_nothing(tmp_path: Path) -> None:
    src = build(tmp_path, frame("single", ', head: [name-block]'))
    assert axes(src) == []
    w = words(tmp_path)
    assert "side-a" not in w and w["name-block"][1] < w["main-a"][1]


def test_head_above_spans_the_columns_and_head_in_side_sits_in_the_sidebar(tmp_path: Path) -> None:
    build(tmp_path, frame("sidebar-right", ', head: [name-block]'))
    w = words(tmp_path)
    assert w["name-block"][1] < min(w["side-a"][1], w["main-a"][1])
    build(tmp_path, frame("sidebar-right", ', head: [name-block], head-in: "side"'))
    w = words(tmp_path)
    assert w["name-block"][0] > w["main-a"][0] and w["name-block"][1] < w["side-a"][1]
    assert abs(w["main-a"][1] - w["name-block"][1]) < 1.0


def test_side_width_and_gutter_limit_cases(tmp_path: Path) -> None:
    build(tmp_path, frame("sidebar-left", ', side-width: 5cm, gutter: 1cm'))
    w = words(tmp_path)
    assert w["main-a"][0] - w["side-a"][0] == pytest.approx(6 * 72 / 2.54, abs=1.0)


def test_unknown_layout_is_refused(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        build(tmp_path, frame("sidebar-top"))


# ---------------- margins ----------------
@pytest.mark.parametrize(("kind", "left"), [("narrow", 1.4), ("regular", 2.0), ("wide", 2.6), ("asym", 3.4)])
def test_margins_kinds_set_the_page_margin_and_are_recorded(tmp_path: Path, kind: str, left: float) -> None:
    src = build(tmp_path, f'#set page(margin: page-margins("{kind}"))\n#margins-axis("{kind}")\nhello world')
    assert axes(src) == [("margins", kind)]
    assert words(tmp_path)["hello"][0] == pytest.approx(left * 72 / 2.54, abs=1.0)


def test_margins_asym_and_wide_vertical_and_right(tmp_path: Path) -> None:
    pm = 'page-margins("asym")'
    build(tmp_path, f'#set page(margin: {pm})\n#align(right + top)[right-word]')
    w = words(tmp_path)["right-word"]
    assert 15 * 72 / 2.54 - w[2] == pytest.approx(1.6 * 72 / 2.54, abs=1.0)
    assert w[1] == pytest.approx(1.6 * 72 / 2.54, abs=4.0)


def test_margins_family_returns_the_family_value_and_records_nothing(tmp_path: Path) -> None:
    src = build(tmp_path, '#set page(margin: page-margins("family", family: 3cm))\n#margins-axis("family")\nhello')
    assert axes(src) == []
    assert words(tmp_path)["hello"][0] == pytest.approx(3 * 72 / 2.54, abs=1.0)


def test_page_frame_margins_option_records_the_axis(tmp_path: Path) -> None:
    assert axes(build(tmp_path, '#page-frame(margins: "wide", main: [x])')) == [("margins", "wide")]


def test_unknown_margins_kind_is_refused(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        build(tmp_path, '#set page(margin: page-margins("huge"))\nx')


# ---------------- section: heading-place, boundary, heading-case ----------------
def sec(opts: str = "", title: str = "Experience") -> str:
    return f'#section("{title}", [content-line one two three], {opts})'


def test_hang_puts_the_title_left_of_the_content_and_level_with_its_first_line(tmp_path: Path) -> None:
    src = build(tmp_path, sec('heading-place: "hang"'))
    assert axes(src) == [("heading-place", "hang")]
    w = words(tmp_path)
    assert w["Experience"][2] < w["content-line"][0]
    assert abs(w["Experience"][3] - w["content-line"][3]) < 3.0
    assert w["content-line"][0] == pytest.approx(1 * 72 / 2.54 + (2.8 + 0.4) * 72 / 2.54, abs=1.0)


def test_hang_width_limit_case_and_default_above(tmp_path: Path) -> None:
    build(tmp_path, sec('heading-place: "hang", hang-width: 5cm'))
    assert words(tmp_path)["content-line"][0] == pytest.approx((1 + 5 + 0.4) * 72 / 2.54, abs=1.0)
    src = build(tmp_path, sec())
    assert axes(src) == []
    w = words(tmp_path)
    assert w["Experience"][3] < w["content-line"][1]


@pytest.mark.parametrize("boundary", ["rule-above", "rule-below", "bar", "band", "tick", "none"])
def test_boundary_values_are_recorded(tmp_path: Path, boundary: str) -> None:
    assert axes(build(tmp_path, sec(f'boundary: "{boundary}"'))) == [("boundary", boundary)]


def test_boundary_family_keeps_the_rule_argument_and_records_nothing(tmp_path: Path) -> None:
    assert axes(build(tmp_path, sec('boundary: "family", rule: "inline"'))) == []


@pytest.mark.parametrize("hue", ["#b3261e", "#1f6f43", "#1d4e9f", "#7a2e8e", "#0b7a8a", "#e0aa00", "#ff00ff", "#00ffff"])
def test_band_is_visibly_tinted_for_every_hue(tmp_path: Path, hue: str) -> None:
    build(tmp_path, sec(f'boundary: "band", accent: rgb("{hue}")', title=" "))
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    luma = im.getpixel((im.width - 40, int(1 * 72 / 2.54) + 6))   # inside the band, right of any text
    assert luma <= 255 - 25, f"band luma {luma} is under 25 levels below white"   # fill gate: RULE_CONTRAST = 20
    assert luma >= 120, "the band stays a tint"


def test_band_sits_behind_the_title_across_the_width_and_tick_is_a_narrow_bar(tmp_path: Path) -> None:
    build(tmp_path, sec('boundary: "band", accent: rgb("#1d4e9f")'))
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    y = int(words(tmp_path)["Experience"][1] + 4)
    row = [im.getpixel((x, y)) for x in range(im.width)]
    tinted = [x for x, v in enumerate(row) if v < 230]
    assert tinted and tinted[-1] - tinted[0] > 0.8 * (15 - 2) * 72 / 2.54
    build(tmp_path, sec('boundary: "tick", accent: rgb("#1d4e9f")'))
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    t = words(tmp_path)["Experience"]
    xs = [x for x in range(im.width) if im.getpixel((x, int((t[1] + t[3]) / 2))) < 120 and x < t[0]]
    assert xs and xs[-1] - xs[0] <= 3 and t[0] - xs[-1] <= 10


def test_bar_sits_above_and_rule_below_under_the_title(tmp_path: Path) -> None:
    build(tmp_path, sec('boundary: "none"'))
    base = words(tmp_path)["Experience"][1]
    build(tmp_path, sec('boundary: "bar", accent: rgb("#1d4e9f")'))
    assert words(tmp_path)["Experience"][1] > base + 3
    build(tmp_path, sec('boundary: "rule-below"'))
    w = words(tmp_path)
    assert w["Experience"][1] == pytest.approx(base, abs=0.5) and w["content-line"][1] > w["Experience"][3]
    assert min_luma(tmp_path) < 255 - 20


@pytest.mark.parametrize(("mode", "shown"), [("smallcaps", None), ("upper", "EXPERIENCE")])
def test_heading_case(tmp_path: Path, mode: str, shown: str | None) -> None:
    src = build(tmp_path, sec(f'heading-case: "{mode}"'))
    assert axes(src) == [("heading-case", mode)]
    w = words(tmp_path)
    assert (shown or "Experience") in w   # smallcaps keeps the text, upper changes it
    normal = build(tmp_path, sec())
    assert axes(normal) == []
    assert "Experience" in words(tmp_path)


def test_heading_case_tracking_widens_upper(tmp_path: Path) -> None:
    build(tmp_path, sec('heading-case: "upper"'))
    wu = words(tmp_path)["EXPERIENCE"]
    build(tmp_path, '#section("EXPERIENCE", [content-line], heading-case: "normal")')
    wn = words(tmp_path)["EXPERIENCE"]
    assert (wu[2] - wu[0]) > (wn[2] - wn[0]) + 3


def test_unknown_option_values_are_refused(tmp_path: Path) -> None:
    for opt in ('boundary: "wavy"', 'heading-case: "lower"', 'heading-place: "below"'):
        with pytest.raises(subprocess.CalledProcessError):
            build(tmp_path, sec(opt))
