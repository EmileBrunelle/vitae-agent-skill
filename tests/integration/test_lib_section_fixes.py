"""Review fixes in lib.typ: the Workday parse copy keeps an entry's `body`; `section(stroke: none)` compiles; the hanging
heading's rule-below sits under the title; the accent role wins over a family's own `accent:` (documented contract)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal

import pytest
import typst
from harness import ROOT
from PIL import Image
from vitae.core.env import pdf_backend
from vitae.verify.pdf import extract_text, word_boxes

HEAD = '#import "lib.typ": *\n#set page(width: 14cm, height: 12cm, margin: 1cm)\n#set text(size: 10pt)\n'


def compile_doc(tmp: Path, body: str, inputs: dict[str, str] | None = None, fmt: Literal["pdf", "png"] = "pdf") -> Path:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp)
    src = tmp / "t.typ"
    src.write_text(HEAD + body, encoding="utf-8")
    out = tmp / f"t.{fmt}"
    typst.compile(str(src), output=str(out), format=fmt, sys_inputs=inputs or {}, ppi=144.0 if fmt == "png" else None)
    return out


Rgb = tuple[int, int, int]
RED: Rgb = (255, 0, 0)


def grid(png: Path) -> list[list[Rgb]]:
    """The page as rows of RGB pixels."""
    im = Image.open(png).convert("RGB")
    w, h = im.size
    raw = im.tobytes()
    return [[(raw[i], raw[i + 1], raw[i + 2]) for i in range(y * w * 3, (y + 1) * w * 3, 3)] for y in range(h)]


def red_rows(png: Path, color: Rgb = RED, min_px: int = 0) -> list[float]:
    """y (in pt) of the rows holding a long run of `color` pixels, i.e. drawn horizontal rules."""
    g = grid(png)
    return [y / 2 for y, row in enumerate(g) if row.count(color) > (min_px or len(row) // 3)]


ENTRY = 'entry("Engineer", "Acme", "2020 – 2023", none, date-place: "gutter", body: list[Shipped the billing rewrite])'


@pytest.mark.parametrize("keep", [False, True])
@pytest.mark.parametrize("workday", [False, True])
def test_workday_copy_keeps_entry_body(toolchain: str, tmp_path: Path, workday: bool, keep: bool) -> None:
    """Both Workday branches (Employer/Title/Dates block and the plain entry of a kept section) render the body."""
    sec = "Volunteer" if keep else "Experience"
    src = f'#let section = wd-section((t, body, airy: false) => block[#strong(t) \\ #body])\n#section("{sec}")[#{ENTRY}]\n'
    pdf = compile_doc(tmp_path, src, {"workday": "1"} if workday else {})
    text = extract_text(str(pdf), pdf_backend())
    assert "Shipped the billing rewrite" in text
    assert "Engineer" in text and "Acme" in text


def test_workday_copy_without_body_adds_nothing(toolchain: str, tmp_path: Path) -> None:
    pdf = compile_doc(tmp_path, '#entry("Engineer", "Acme", "2020 – 2023", none)', {"workday": "1"})
    assert "Shipped" not in extract_text(str(pdf), pdf_backend())


def test_section_stroke_none_compiles(toolchain: str, tmp_path: Path) -> None:
    pdf = compile_doc(tmp_path, '#section("HEADING", stroke: none)[BODY]\n#section("OTHER", stroke: none, boundary: "tick")[B2]')
    assert {"HEADING", "BODY", "OTHER", "B2"} <= {w[1] for w in (word_boxes(str(pdf), with_text=True) or [[]])[0]}


def test_section_stroke_none_draws_no_rule(toolchain: str, tmp_path: Path) -> None:
    png = compile_doc(tmp_path, '#section("HEADING", stroke: none, boundary: "rule-above")[BODY]', fmt="png")
    assert not any(sum(1 for p in row if sum(p) < 750) > len(row) // 3 for row in grid(png))


def test_hang_rule_below_sits_under_the_title(toolchain: str, tmp_path: Path) -> None:
    body = ('#section("HEAD", stroke: 1pt + rgb("#ff0000"), boundary: "rule-below", heading-place: "hang")'
            '[LINEA\\ LINEB\\ LINEC\\ LINED\\ LINEE]\n#v(2cm)NEXT')
    pdf = compile_doc(tmp_path, body)
    ws = (word_boxes(str(pdf), with_text=True) or [[]])[0]
    def y(t: str) -> tuple[float, float, float, float]:
        return next(w for w in ws if w[1] == t)[0]
    rows = red_rows(compile_doc(tmp_path, body, fmt="png"), min_px=40)
    assert rows, "no rule drawn"
    rule = rows[0]
    assert y("HEAD")[3] <= rule + 0.5                         # under the title
    assert rule < y("LINEC")[1]                               # not after the whole body
    x_rule = max(y("HEAD")[2], 0)
    assert x_rule < y("LINEA")[0]                             # (title cell is left of the body)


def test_hang_rule_below_is_title_wide(toolchain: str, tmp_path: Path) -> None:
    """Limit: the rule stays inside the title cell (hang-width), it does not run under the body column."""
    body = ('#section("HEAD", stroke: 1pt + rgb("#ff0000"), boundary: "rule-below", heading-place: "hang", hang-width: 2cm, hang-gap: 1cm)'
            '[LINEA\\ LINEB\\ LINEC]')
    png = compile_doc(tmp_path, body, fmt="png")
    y = red_rows(png, min_px=40)[0]
    xs = [x for x, p in enumerate(grid(png)[int(y * 2)]) if p == RED]
    assert max(xs) / 2 <= 28.35 + 2 * 28.35 + 1             # margin 1cm + hang-width 2cm


def test_flat_rule_below_unchanged(toolchain: str, tmp_path: Path) -> None:
    """Non-hang rule-below stays a full-width rule between the title and the body."""
    body = '#section("HEAD", stroke: 1pt + rgb("#ff0000"), boundary: "rule-below")[LINEA\\ LINEB]'
    pdf = compile_doc(tmp_path, body)
    ws = (word_boxes(str(pdf), with_text=True) or [[]])[0]
    rule = red_rows(compile_doc(tmp_path, body, fmt="png"))[0]
    head = next(w for w in ws if w[1] == "HEAD")[0]
    linea = next(w for w in ws if w[1] == "LINEA")[0]
    assert head[3] <= rule <= linea[1]


@pytest.mark.parametrize("explicit", [False, True])
def test_accent_role_wins_over_section_accent(toolchain: str, tmp_path: Path, explicit: bool) -> None:
    """Contract: once `set-accent-role` was called, the role colours bar / band / tick (families always pass their own
    `accent:`, so that is the only way the role can reach the device); without it `accent:` is used as before."""
    sec = '#section("HEAD", boundary: "bar", accent: rgb("#ff0000"))[BODY]'
    role = '#set-accent-role("text", accent: rgb("#0000ff"), ink: rgb("#00ff00"))\n'
    png = compile_doc(tmp_path, (role if explicit else "") + sec, fmt="png")
    colours = {p for row in grid(png) for p in row}
    assert ((0, 255, 0) in colours) == explicit            # the role's ink colour draws the bar
    assert (RED in colours) == (not explicit)


@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize("role,sec", [
    ("decor", '#section("HEAD", stroke: 1pt + rgb("#ff0000"))[BODY]'),
    ("text", '#section("HEAD", title-st: it => text(size: 20pt, fill: rgb("#ff0000"), it))[BODY]'),
])
def test_accent_role_wins_over_section_stroke_and_title_st(toolchain: str, tmp_path: Path, role: str, sec: str,
                                                           explicit: bool) -> None:
    """Contract: a document-level accent role recolours the `stroke` (role decor) and `title-st` (role text) a family
    wrapper passes."""
    line = f'#set-accent-role("{role}", accent: rgb("#0000ff"))\n'
    png = compile_doc(tmp_path, (line if explicit else "") + sec, fmt="png")
    colours = {p for row in grid(png) for p in row}
    assert any(r < 40 and g < 40 and b > 200 for r, g, b in colours) == explicit    # (pdfium rounds channels)
    assert any(r > 200 and g < 40 and b < 40 for r, g, b in colours) == (not explicit)




def test_srow_under_a_sidebar_takes_an_em_lift(toolchain: str, tmp_path: Path) -> None:
    """`srow(lift:)` with an em part used to crash `calc.max` in a narrow (sidebar) column."""
    body = '#page-frame(layout: "sidebar-left", main: [MAIN], side: [#srow("Tools", "alpha, beta", above: auto, lift: 0.2em)])'
    pdf = compile_doc(tmp_path, body)
    assert "alpha," in {w[1] for w in (word_boxes(str(pdf), with_text=True) or [[]])[0]}


def test_set_gutter_width_takes_ratio_and_relative(toolchain: str, tmp_path: Path) -> None:
    entry = '#entry("Engineer", "Acme", "2020 – 2023", none, date-place: "gutter")'
    def left(setter: str) -> float:
        pdf = compile_doc(tmp_path, setter + entry)
        return next(w for w in (word_boxes(str(pdf), with_text=True) or [[]])[0] if w[1] == "Engineer")[0][0]
    default = left("")
    assert left("#set-gutter-width(18%)") != default
    relative = left("#set-gutter-width(2cm + 10%)")      # 2cm + 5 % of this 12 cm column is 2.6cm, the default: 10 % is not
    assert relative != default
    assert left("#set-gutter-width(2cm + 5%)") == default


def test_set_gutter_width_refuses_other_types(toolchain: str, tmp_path: Path) -> None:
    with pytest.raises(Exception, match="set-gutter-width"):
        compile_doc(tmp_path, '#set-gutter-width("wide")\n#entry("E", "A", "2020", none, date-place: "gutter")')
