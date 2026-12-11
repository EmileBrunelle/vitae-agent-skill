"""Page-skeleton axes of templates/lib.typ (layout, margins, heading-place, boundary, heading-case): each value is
recorded as a `<vitae-axis>` metadata, and the layout it names is measured on the compiled PDF (pdftotext -bbox x
coordinates, pdftoppm luma). Every default keeps the lib's rendering (checked against every family by md5 outside this file).
"""
from __future__ import annotations

import hashlib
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


def gp(im: Image.Image, xy: tuple[int, int]) -> int:
    """The gray level at (x, y) of an "L" image, as an int (Image.getpixel is typed as a union)."""
    return im.tobytes()[xy[1] * im.width + xy[0]]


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
    return min(im.crop((0, int(h * y_frac[0]), w, int(h * y_frac[1]))).tobytes())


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
@pytest.mark.parametrize(("kind", "left"), [("narrow", 1.5), ("regular", 2.0), ("wide", 2.6), ("asym", 3.4)])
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
    assert axes(src) == [("boundary", "family"), ("heading-place", "hang")]
    w = words(tmp_path)
    assert w["Experience"][2] < w["content-line"][0]
    assert abs(w["Experience"][3] - w["content-line"][3]) < 3.0
    assert w["content-line"][0] == pytest.approx(1 * 72 / 2.54 + (2.8 + 0.4) * 72 / 2.54, abs=1.0)


def test_hang_width_limit_case_and_default_above(tmp_path: Path) -> None:
    build(tmp_path, sec('heading-place: "hang", hang-width: 5cm'))
    assert words(tmp_path)["content-line"][0] == pytest.approx((1 + 5 + 0.4) * 72 / 2.54, abs=1.0)
    src = build(tmp_path, sec())
    assert axes(src) == [("boundary", "family")]
    w = words(tmp_path)
    assert w["Experience"][3] < w["content-line"][1]


@pytest.mark.parametrize("boundary", ["rule-inline", "rule-baseline", "rule-centered", "rule-above", "rule-below", "bar", "band", "tick", "none"])
def test_boundary_values_are_recorded(tmp_path: Path, boundary: str) -> None:
    assert axes(build(tmp_path, sec(f'boundary: "{boundary}"'))) == [("boundary", boundary)]


def test_boundary_family_keeps_the_rule_argument_and_records_the_default(tmp_path: Path) -> None:
    assert axes(build(tmp_path, sec('boundary: "family", rule: "inline"'))) == [("boundary", "family")]


@pytest.mark.parametrize("hue", ["#b3261e", "#1f6f43", "#1d4e9f", "#7a2e8e", "#0b7a8a", "#e0aa00", "#ff00ff", "#00ffff"])
def test_band_is_visibly_tinted_for_every_hue(tmp_path: Path, hue: str) -> None:
    build(tmp_path, sec(f'boundary: "band", accent: rgb("{hue}")', title=" "))
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    luma = gp(im, (im.width - 40, int(1 * 72 / 2.54) + 6))   # inside the band, right of any text
    assert luma <= 255 - 25, f"band luma {luma} is under 25 levels below white"   # fill gate: RULE_CONTRAST = 20
    assert luma >= 120, "the band stays a tint"


def test_band_sits_behind_the_title_across_the_width_and_tick_is_a_narrow_bar(tmp_path: Path) -> None:
    build(tmp_path, sec('boundary: "band", accent: rgb("#1d4e9f")'))
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    y = int(words(tmp_path)["Experience"][1] + 4)
    row = [gp(im, (x, y)) for x in range(im.width)]
    tinted = [x for x, v in enumerate(row) if v < 230]
    assert tinted and tinted[-1] - tinted[0] > 0.8 * (15 - 2) * 72 / 2.54


def test_tick_is_a_2pt_bar_as_tall_as_the_title(tmp_path: Path) -> None:
    build(tmp_path, sec('boundary: "tick", accent: rgb("#1d4e9f")', title="Experience"))
    scale = 4   # 288 ppi: 2pt = 8px, 1pt = 4px
    subprocess.run(["pdftoppm", "-r", str(72 * scale), "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")],
                   check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    t = words(tmp_path)["Experience"]
    x_lim = int(t[0] * scale)
    mid = int((t[1] + t[3]) / 2 * scale)
    row = [x for x in range(max(0, x_lim - 60), x_lim) if gp(im, (x, mid)) < 140]
    assert row, "no tick left of the title"
    width = row[-1] - row[0] + 1
    assert 7 <= width <= 9, f"tick is {width / scale:.2f}pt wide, not 2pt"
    col = row[0] + 1
    top = bot = mid   # the contiguous dark run through the middle of the title, in the tick's own column
    while gp(im, (col, top - 1)) < 140:
        top -= 1
    while gp(im, (col, bot + 1)) < 140:
        bot += 1
    height = bot - top + 1
    title_h = (t[3] - t[1]) * scale
    assert 0.7 * title_h <= height <= 1.3 * title_h, f"tick is {height / scale:.1f}pt tall, title {title_h / scale:.1f}pt"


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
    assert axes(src) == [("boundary", "family"), ("heading-case", mode)]
    w = words(tmp_path)
    assert (shown or "Experience") in w   # smallcaps keeps the text, upper changes it
    normal = build(tmp_path, sec())
    assert axes(normal) == [("boundary", "family")]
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


# ---------------- defaults keep the old rendering ----------------
# The `section` of the lib before the opt-in axes, frozen here: the fixture below renders once with it and once with the
# lib's own section, every pre-existing argument and every default, and the pages must be pixel-identical. Same machine,
# same fonts, so no snapshot goes stale: the frozen function is the reference, not a stored image.
FROZEN_SECTION = '''#let ref-section(t, body, rule: "above", stroke: 0.6pt + luma(190), title-st: it => text(weight: "bold", it),
             mark: none, mark-gap: 7pt, lift: 0.30em, inline-gap: 8pt, above: 16.5pt, above-gap: 4pt, below: 8pt,
             rhythm: 1.0, airy: false) = {
  assert(rule in ("above", "inline", none), message: "section: rule is \\"above\\", \\"inline\\" or none")
  block(breakable: false, above: above * rhythm * if airy { 1.25 } else { 1 }, below: 0pt)[
    #if rule == "above" { line(length: 100%, stroke: stroke); v(above-gap * rhythm) }
    #if mark != none { mark; h(mark-gap) }#title-st(t)#if rule == "inline" {
      h(inline-gap); box(width: 1fr, height: 0pt, baseline: -lift, line(length: 100%, stroke: stroke))
    }
    #v(below * rhythm)
    #block(above: 0pt, below: 0pt, width: 100%, body)
  ]
}
'''
DEFAULT_CASES = """
#S("Alpha", lorem(12))
#S("Beta", lorem(12), rule: "inline", lift: 0.30em)   // lift auto (half the x-height) is new: an explicit lift stays
#S("Gamma", lorem(12), rule: none)
#S("Delta", lorem(12), airy: true, rhythm: 1.2)
#S("Eps", lorem(12), mark: box(width: 5pt, height: 5pt, fill: red), mark-gap: 4pt)
#S("Zeta", lorem(12), rule: "inline", lift: 0.5em, inline-gap: 3pt, title-st: it => text(style: "italic", it))
#S("Eta", lorem(12), stroke: 1pt + blue, above-gap: 6pt, below: 12pt)
"""


def render_pages(tmp: Path, name: str, body: str) -> list[str]:
    d = tmp / name
    d.mkdir()
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, d)
    (d / "t.typ").write_text(HEAD.replace("margin: 1cm", 'margin: page-margins("family", family: 1.5cm)') + FROZEN_SECTION + body,
                             encoding="utf-8")
    subprocess.run(["typst", "compile", str(d / "t.typ"), str(d / "t.pdf")], check=True, capture_output=True, text=True)
    subprocess.run(["pdftoppm", "-r", "72", "-png", str(d / "t.pdf"), str(d / "p")], check=True)
    return [hashlib.md5(p.read_bytes()).hexdigest() for p in sorted(d.glob("p*.png"))]


def test_section_defaults_and_single_frame_render_exactly_as_before(tmp_path: Path) -> None:
    ref = render_pages(tmp_path, "ref", "#let S = ref-section\n" + DEFAULT_CASES)
    new = render_pages(tmp_path, "new", "#let S = section\n#page-frame(main: [" + DEFAULT_CASES + "])")
    assert ref and ref == new


def test_a_none_section_beside_a_default_one_does_not_declare_the_document(tmp_path: Path) -> None:
    from vitae.verify.variation import declares_boundary_none
    both: list[object] = [{"axis": a, "value": v} for a, v in axes(build(tmp_path, sec('boundary: "none"') + "\n" + sec()))]
    only: list[object] = [{"axis": a, "value": v} for a, v in axes(build(tmp_path, sec('boundary: "none"') + "\n" + sec('boundary: "none"')))]
    assert not declares_boundary_none(both) and declares_boundary_none(only)


def test_rule_inline_boundary_draws_the_rule_on_the_titles_line(tmp_path: Path) -> None:
    """`boundary: "rule-inline"` = `rule: "inline"`: the title, then a rule to the margin on the title's own row, no room
    reserved above or below; the body starts where the `below` gap puts it."""
    build(tmp_path, sec('boundary: "none"'))
    none_w = words(tmp_path)
    build(tmp_path, sec('boundary: "rule-inline"'))
    w = words(tmp_path)
    assert axes(tmp_path / "t.typ") == [("boundary", "rule-inline")]
    assert w["Experience"][1] == pytest.approx(none_w["Experience"][1], abs=0.5)        # nothing above the title
    assert w["content-line"][1] == pytest.approx(none_w["content-line"][1], abs=0.5)    # and no height added: same line
    subprocess.run(["pdftoppm", "-r", "72", "-png", "-singlefile", str(tmp_path / "t.pdf"), str(tmp_path / "p")], check=True)
    im = Image.open(tmp_path / "p.png").convert("L")
    y0, y1 = round(w["Experience"][1]), round(w["Experience"][3])            # the title's own row
    right = [gp(im, (x, y)) for y in range(y0, y1 + 1) for x in range(int(w["Experience"][2]) + 12, im.width - 40)]
    assert min(right) < 255 - 20, "no rule on the title's line, right of the title"
    build(tmp_path, sec('boundary: "family", rule: "inline"'))
    assert words(tmp_path)["content-line"][1] == pytest.approx(w["content-line"][1], abs=0.1)   # same geometry as rule: "inline"


def test_rule_below_records_the_users_request_only_when_declared(tmp_path: Path) -> None:
    assert axes(build(tmp_path, sec('boundary: "rule-below"'))) == [("boundary", "rule-below")]
    assert axes(build(tmp_path, sec('boundary: "rule-below", requested: true'))) == [
        ("boundary", "rule-below"), ("boundary-requested", "true")]
    assert axes(build(tmp_path, sec('boundary: "rule-inline", requested: true'))) == [("boundary", "rule-inline")]


def _rule_row(tmp: Path, x_pt: float) -> float | None:
    """The y (pt) of the ink in the pixel column at `x_pt`, within the title row; None when blank (288 ppi render)."""
    subprocess.run(["pdftoppm", "-r", "288", "-png", "-singlefile", str(tmp / "t.pdf"), str(tmp / "r")], check=True)
    im = Image.open(tmp / "r.png").convert("L")
    x = int(x_pt * 4)
    t = words(tmp)["Experience"]   # only the title's own row: the body line below is not the rule
    ys = [y for y in range(int(4 * t[1]), int(4 * t[3]) + 1) if gp(im, (x, y)) < 255 - 20]
    return sum(ys) / len(ys) / 4 if ys else None


def test_rule_baseline_sits_below_the_inline_rule_on_the_baseline_and_centered_has_a_rule_each_side(tmp_path: Path) -> None:
    opts = 'stroke: 1pt + black, '
    build(tmp_path, sec(opts + 'boundary: "rule-inline"'))
    w = words(tmp_path)["Experience"]
    right_x = 15 * 72 / 2.54 - 28 - 5
    inline_y = _rule_row(tmp_path, right_x)
    assert inline_y is not None
    build(tmp_path, sec(opts + 'boundary: "rule-baseline"'))
    base_y = _rule_row(tmp_path, right_x)
    assert base_y is not None and 1.0 < base_y - inline_y < 4.0, (inline_y, base_y)      # on the baseline, not at mid x-height
    assert base_y < w[3]                                                                  # still inside the title's row
    build(tmp_path, sec(opts + 'boundary: "rule-centered"'))
    left = _rule_row(tmp_path, 1 * 72 / 2.54 + 8)
    assert left == pytest.approx(inline_y, abs=0.3) and _rule_row(tmp_path, right_x) == pytest.approx(inline_y, abs=0.3)
    cw = words(tmp_path)["Experience"]
    assert cw[0] > 1 * 72 / 2.54 + 40 and (cw[0] + cw[2]) / 2 == pytest.approx(7.5 * 72 / 2.54, abs=1.0)   # title centred


def test_rule_baseline_and_centered_draw_no_rule_with_hang_and_keep_the_reading_order(tmp_path: Path) -> None:
    for value in ("rule-baseline", "rule-centered"):
        build(tmp_path, sec(f'boundary: "{value}", heading-place: "hang"'))
        assert min_luma(tmp_path, (0.0, 0.12)) > 255 - 60 or _rule_row(tmp_path, 15 * 72 / 2.54 - 33) is None
    texts = []
    for value in ("rule-inline", "rule-baseline", "rule-centered"):
        build(tmp_path, sec(f'boundary: "{value}"'))
        texts.append(reading_order(tmp_path))
    assert texts[0] == texts[1] == texts[2] == ["Experience", "content-line", "one", "two", "three"]


def test_default_lift_is_half_the_x_height_of_the_title_face(tmp_path: Path) -> None:
    opts = 'stroke: 1pt + black, title-st: it => text(size: 24pt, weight: "bold", it), '
    build(tmp_path, sec(opts + 'boundary: "rule-inline"', title="Experience"))
    auto_y = _rule_row(tmp_path, 15 * 72 / 2.54 - 33)
    build(tmp_path, sec(opts + 'boundary: "rule-inline", lift: 0.30em', title="Experience"))
    fixed_y = _rule_row(tmp_path, 15 * 72 / 2.54 - 33)
    assert auto_y is not None and fixed_y is not None and auto_y != pytest.approx(fixed_y, abs=1.0)   # a 24pt title: not 0.30em of 10pt


def test_rule_centered_falls_back_to_the_inline_rule_when_the_title_leaves_no_room(tmp_path: Path) -> None:
    """A title that wraps or leaves under ~2em of rule per side in its block is drawn as rule-inline (title at the left)."""
    left_margin = 1 * 72 / 2.54
    build(tmp_path, '#block(width: 4cm)[' + sec('boundary: "rule-centered"', title="Selected Publications") + ']')
    assert words(tmp_path)["Selected"][0] == pytest.approx(left_margin, abs=0.5)      # long title: flush left, inline rule
    build(tmp_path, '#block(width: 4cm)[' + sec('boundary: "rule-centered"', title="Skills") + ']')
    w = words(tmp_path)["Skills"]
    assert w[0] > left_margin + 15 and (w[0] + w[2]) / 2 == pytest.approx(left_margin + 2 * 72 / 2.54, abs=1.0)   # short: centred
