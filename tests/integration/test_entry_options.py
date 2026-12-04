"""Opt-in entry / header options of lib.typ: date-place above | gutter, entry-order, meta-style, accent-role, contact-sep,
contact-layout. Each is measured on a real layout (word boxes, `typst query`, pixels); the defaults' no-regression is a
render comparison of the families, done by hand when lib.typ changes.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool
from vitae.core.base import Mark, WordBox
from vitae.verify.groups import ENTRY_MARKS, check_date_adjacency, typst_query
from vitae.verify.pdf import typst_compile, word_boxes

HEAD = ('#import "lib.typ": *\n#set page(width: 14cm, height: 9cm, margin: 1.5cm)\n#set text(size: 10pt)\n'
        '#let job(..a) = entry("Backend Developer", "Acme Corp", "2019 – 2023", "Montreal", sep: [ · ], ..a)\n')
ITEMS = ('(contact(none)[Montreal, QC], contact(none)[(555) 555-0100], contact(none)[me\\@example.com],'
         ' contact(none)[example.com/in/me])')
CASES = {
    "gutter": 'job(date-place: "gutter", body: list[Shipped it])',
    "above": 'job(date-place: "above")',
    "org-first": 'job(entry-order: "org-first")',
    "org-first-right": 'entry("Senior Backend Platform Engineering Lead Staff Architect", "Acme Corp", "2019 – 2023", "Montreal",'
                       ' entry-order: "org-first", sep: [ · ])',
    "org-first-inline": 'job(entry-order: "org-first", date-place: "inline")',
    "org-first-gutter": 'job(entry-order: "org-first", date-place: "gutter")',
    "org-first-above": 'job(entry-order: "org-first", date-place: "above")',
    "default": 'job()',
    # limit cases: a date range longer than its gutter / than the line, an org line as wide as the line
    "gutter-narrow": 'entry("Backend Developer", "Acme Corp", "September 2019 – December 2023 (expected)", "Montreal",'
                     ' date-place: "gutter", gutter-width: 1.8cm, body: list[Shipped it])',
    "above-long": 'entry("Backend Developer", "Acme Corp", "September 2019 – December 2023, then a very long note on the dates'
                  ' that cannot fit on one line of this page at all", "Montreal", date-place: "above")',
    "org-first-long": 'entry("Backend Developer", "A Very Long Employer Name Incorporated of North America", "2019 – 2023",'
                      ' "Montreal, Quebec, Canada, a city with a very long descriptor", entry-order: "org-first", sep: [ · ])',
    "meta-none": 'entry("Backend Developer", "", "2019 – 2023", none, meta-style: "italic", entry-order: "org-first")',
    "undated-gutter": 'entry("Backend Developer", "Acme Corp", "", none, date-place: "gutter")',
    "meta-italic": 'job(meta-style: "italic")',
    "meta-muted": 'job(meta-style: "muted")',
    "meta-plain": 'job(meta-style: "plain")',
    "sep-pipe": f'header-two-row([N], [T], {ITEMS}, contact-sep-style: "pipe", contact-style: "text")',
    "sep-space": f'header-two-row([N], [T], {ITEMS}, contact-sep-style: "space", contact-style: "text")',
    "sep-dot": f'header-two-row([N], [T], {ITEMS}, contact-style: "text", contact-sep-style: "dot")',
    "stacked": f'header-two-row([Firstname Lastname], [Title], {ITEMS}, contact-layout: "stacked-right")',
    "two-lines": f'header-two-row([Firstname Lastname], [Title], {ITEMS}, contact-layout: "two-lines")',
    "stacked-one": 'header-two-row([Firstname Lastname], [Title], (contact(none)[me\\@example.com],), contact-layout: "stacked-right")',
    "role-sec": ('set-accent-role("text", accent: rgb("#ff0000"), ink: rgb("#000000")); section("HEADING", [body]); '
                 'job(); name-fill[NAME]'),
    "role-dates": ('set-accent-role("name-dates", accent: rgb("#ff0000"), ink: rgb("#000000")); section("HEADING", [body]); '
                   'job(); name-fill[NAME]'),
    "role-decor": ('set-accent-role("decor", accent: rgb("#ff0000"), ink: rgb("#000000")); section("HEADING", [body]); job()'),
}
NAMES = list(CASES)


@dataclass(frozen=True)
class Doc:
    """The compiled test document: one page per case of CASES."""
    pdf: str
    tmp: Path
    all_words: list[list[WordBox]]
    all_marks: list[Mark]
    axes: list[object]

    def __call__(self, name: str) -> tuple[list[WordBox], list[Mark], list[object]]:
        i = NAMES.index(name) + 1
        return self.all_words[i - 1], [m for m in self.all_marks if m.get("page") == i], self.axes


@pytest.fixture(scope="module")
def doc(toolchain: str, tmp_path_factory: pytest.TempPathFactory) -> Doc:
    tmp = tmp_path_factory.mktemp("entryopt")
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp)
    src = tmp / "t.typ"
    src.write_text(HEAD + "\n#pagebreak()\n".join(f"#{{ {CASES[n]} }}" for n in NAMES), encoding="utf-8")
    ok, err = typst_compile(str(src), str(tmp / "t.pdf"))
    assert ok and "converge" not in err, err
    words = word_boxes(str(tmp / "t.pdf"), with_text=True)
    marks = typst_query(str(src), ENTRY_MARKS)
    assert words is not None and marks is not None and len(words) == len(NAMES)
    q = subprocess.run(["typst", "query", str(src), "<vitae-axis>", "--field", "value", "--root", str(tmp)],
                       capture_output=True, text=True, check=False) if shutil.which("typst") else None
    axes: list[object] = json.loads(q.stdout) if q is not None and q.returncode == 0 else []
    return Doc(str(tmp / "t.pdf"), tmp, words, marks, axes)


def word(ws: list[WordBox], text: str) -> WordBox:
    return next(w for w in ws if w[1].startswith(text))


def line_of(ws: list[WordBox], text: str) -> str:
    """The words on the line of the first word starting with `text`, left to right."""
    w = word(ws, text)
    yc = (w[0][1] + w[0][3]) / 2
    row = sorted((x for x in ws if abs((x[0][1] + x[0][3]) / 2 - yc) < 3), key=lambda x: x[0][0])
    return " ".join(x[1] for x in row)


def overlap(a: WordBox, b: WordBox) -> bool:
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = a[0], b[0]
    return ax0 < bx1 - 0.5 and bx0 < ax1 - 0.5 and ay0 < by1 - 0.5 and by0 < ay1 - 0.5


def no_overlap(ws: list[WordBox]) -> bool:
    return not any(overlap(a, b) for i, a in enumerate(ws) for b in ws[i + 1:])


def adjacency(name: str, doc: Doc) -> tuple[list[str], list[str], dict[str, int]]:
    _ws, marks, _ = doc(name)
    warns: list[str] = []
    st: dict[str, int] = {}
    fails = check_date_adjacency("", "", marks=marks, warns=warns, words=doc.all_words, stats=st)
    return fails, warns, st


# ------------------------------------------------------------------ axes
@pytest.mark.parametrize("name, axis, value", [
    ("gutter", "date-place", "gutter"), ("above", "date-place", "above"), ("org-first", "entry-order", "org-first"),
    ("meta-italic", "meta-style", "italic"), ("meta-muted", "meta-style", "muted"), ("meta-plain", "meta-style", "plain"),
    ("sep-pipe", "contact-sep", "pipe"), ("sep-space", "contact-sep", "space"), ("stacked", "contact-layout", "stacked-right"),
    ("two-lines", "contact-layout", "two-lines"), ("role-sec", "accent-role", "text"), ("role-dates", "accent-role", "name-dates"),
])
def test_axis_metadata_is_emitted(doc: Doc, name: str, axis: str, value: str) -> None:
    if not shutil.which("typst"):
        pytest.skip("typst CLI needed for the raw query")
    seen = [a for a in doc(name)[2] if isinstance(a, dict) and a.get("axis") == axis]
    assert {"axis": axis, "value": value} in seen


def test_defaults_emit_no_new_axis(doc: Doc) -> None:
    if not shutil.which("typst"):
        pytest.skip("typst CLI needed for the raw query")
    """A `job()` with no option emits only the date-place axis: the new axes are opt-in."""
    if not shutil.which("typst"):
        pytest.skip("typst CLI needed for the raw query")
    tmp: Path = doc.tmp
    src = tmp / "d.typ"
    src.write_text(HEAD + "#job()\n", encoding="utf-8")
    out = subprocess.run(["typst", "query", str(src), "<vitae-axis>", "--field", "value", "--root", str(tmp)],
                         capture_output=True, text=True, check=True).stdout
    # meta-style / accent-role at the family default ("family") are reported by every entry, to expose a late setter
    assert {a["axis"] for a in json.loads(out) if a["value"] != "family"} == {"date-place"}


# ------------------------------------------------------------- date-place
def test_gutter_date_is_left_of_the_role(doc: Doc) -> None:
    ws = doc("gutter")[0]
    assert word(ws, "2019")[0][0] < word(ws, "Backend")[0][0]
    assert word(ws, "Acme")[0][0] == pytest.approx(word(ws, "Backend")[0][0], abs=0.5)      # org in the right column too
    assert word(ws, "Shipped")[0][0] > word(ws, "2019")[0][2]                                # so is the body
    assert line_of(ws, "Backend") == "2019 – 2023 Backend Developer"                          # same line, date read first


def test_above_date_is_above_the_role(doc: Doc) -> None:
    ws = doc("above")[0]
    assert word(ws, "2019")[0][3] < word(ws, "Backend")[0][1]
    assert word(ws, "2019")[0][0] == pytest.approx(word(ws, "Backend")[0][0], abs=0.5)
    assert line_of(ws, "2019") == "2019 – 2023"       # letter-spaced, yet the extraction keeps the words whole


@pytest.mark.parametrize("name", ["gutter", "above", "org-first", "org-first-right", "org-first-inline", "org-first-gutter", "org-first-above", "gutter-narrow",
                                  "above-long", "org-first-long", "meta-none", "undated-gutter", "default"])
def test_date_adjacency_is_measured_for_the_new_layouts(doc: Doc, name: str) -> None:
    fails, warns, st = adjacency(name, doc)
    assert not fails and not warns, " ".join([*fails, *warns])
    assert st["measured"] == (0 if name == "undated-gutter" else 1) and st["unmeasured"] == 0


def test_date_adjacency_still_fails_a_real_trap(doc: Doc) -> None:
    """Guards the gate, not the layouts: a date emitted after its entry's org line (marks swapped) is still a FAIL."""
    marks = doc("default")[1]
    swapped = sorted(marks, key=lambda m: (m.get("kind") == "date", ))
    assert check_date_adjacency("", "", marks=swapped, warns=[], words=doc.all_words)


def test_gutter_limit_long_date_wraps_without_overlap(doc: Doc) -> None:
    ws = doc("gutter-narrow")[0]
    date = [w for w in ws if w[1] in ("September", "2019", "–", "December", "2023", "(expected)")]
    assert len({round((w[0][1] + w[0][3]) / 2) for w in date}) >= 2          # wrapped over several lines
    role_x0 = word(ws, "Backend")[0][0]
    assert max(w[0][2] for w in date) <= role_x0 + 0.5                         # inside the gutter
    assert no_overlap(ws)


def test_above_limit_long_date_wraps_above_the_role(doc: Doc) -> None:
    ws = doc("above-long")[0]
    date_bottom = max(w[0][3] for w in ws if w[0][3] < word(ws, "Backend")[0][1] + 1 and w[1] != "Backend")
    assert date_bottom <= word(ws, "Backend")[0][1] + 0.5 and no_overlap(ws)


def test_undated_gutter_keeps_the_role(doc: Doc) -> None:
    ws = doc("undated-gutter")[0]
    assert word(ws, "Backend")[0][0] > word(ws, "Acme")[0][0] - 0.5 and no_overlap(ws)


# ------------------------------------------------------------ entry-order
def test_org_first_reads_org_before_role(doc: Doc) -> None:
    ws = doc("org-first")[0]
    order = [w[1] for w in ws]
    assert order.index("Acme") < order.index("Backend")
    assert word(ws, "Acme")[0][3] < word(ws, "Backend")[0][1]
    assert line_of(ws, "Acme") == "Acme Corp · Montreal · 2019 – 2023"      # a short role never reaches under the date: inline


def test_org_first_right_flush_only_when_anchored(doc: Doc) -> None:
    ws = doc("org-first-right")[0]
    assert line_of(ws, "Acme") == "Acme Corp · Montreal 2019 – 2023"                  # right-flushed: a role line under the date
    assert word(ws, "2019")[0][0] > word(ws, "Montreal")[0][2] + 20


@pytest.mark.parametrize("name", ["org-first-gutter", "org-first-above"])
def test_org_first_reads_org_before_role_in_every_date_place(doc: Doc, name: str) -> None:
    ws = doc(name)[0]
    assert [w[1] for w in ws].index("Acme") < [w[1] for w in ws].index("Backend")
    assert word(ws, "Acme")[0][3] <= word(ws, "Backend")[0][1] + 0.5
    assert word(ws, "2019")[0][1] <= word(ws, "Acme")[0][1] + 3      # the date is first (above) or beside the org line (gutter)


def test_org_first_inline_keeps_the_line_whole(doc: Doc) -> None:
    assert line_of(doc("org-first-inline")[0], "Acme") == "Acme Corp · Montreal · 2019 – 2023"


def test_org_first_text_extraction_is_whole(doc: Doc) -> None:
    if not pdf_tool("pdftotext") or not shutil.which("pdftotext"):
        pytest.skip("pdftotext needed")
    pdf = doc.pdf
    page = NAMES.index("org-first-inline") + 1
    txt = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), pdf, "-"], capture_output=True, text=True, check=True).stdout
    assert "Acme Corp · Montreal · 2019 – 2023" in txt and txt.index("Acme") < txt.index("Backend")


def test_org_first_limit_long_org_line_does_not_overlap(doc: Doc) -> None:
    ws = doc("org-first-long")[0]
    assert no_overlap(ws) and word(ws, "Very")[0][3] <= word(ws, "Backend")[0][1] + 0.5


def test_org_first_limit_without_an_org_line_falls_back(doc: Doc) -> None:
    ws = doc("meta-none")[0]
    assert [w[1] for w in ws][:1] in (["Backend"], ["2019"]) and no_overlap(ws)


# ------------------------------------------------------------- meta-style
def _styles(doc: Doc, name: str) -> str:
    pdf = doc.pdf
    page = NAMES.index(name) + 1
    return subprocess.run(["pdffonts", "-f", str(page), "-l", str(page), pdf], capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(not shutil.which("pdffonts"), reason="pdffonts needed")
def test_meta_style_changes_the_face(doc: Doc) -> None:
    italic, plain = _styles(doc, "meta-italic"), _styles(doc, "meta-plain")
    assert re.search(r"Italic|Oblique", italic) and not re.search(r"Italic|Oblique", plain)
    assert not re.search(r"Italic|Oblique", _styles(doc, "default"))


def _page_pixels(doc: Doc, name: str) -> tuple[int, bytes]:
    """(width, RGB bytes) of page `name` at 72 dpi: one pixel per point."""
    pdf = doc.pdf
    page = NAMES.index(name) + 1
    raw = subprocess.run(["pdftoppm", "-r", "72", "-f", str(page), "-l", str(page), pdf], capture_output=True, check=True).stdout
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", raw)
    assert m is not None
    return int(m.group(1)), raw[m.end():]


def _ink(doc: Doc, name: str, pred: Callable[[int, int, int], bool],
         box: tuple[float, float, float, float] | None = None) -> int:
    """Pixels of page `name` (within `box`, in points) whose colour satisfies `pred`."""
    w, px = _page_pixels(doc, name)
    n = 0
    for i in range(0, len(px) - 2, 3):
        x, y = (i // 3) % w, (i // 3) // w
        if box is not None and not (box[0] - 1 <= x <= box[2] + 1 and box[1] - 1 <= y <= box[3] + 1):
            continue
        if pred(px[i], px[i + 1], px[i + 2]):
            n += 1
    return n


def red(r: int, g: int, b: int) -> bool:
    return r > 150 and g < 90 and b < 90


def grey(r: int, g: int, b: int) -> bool:
    return abs(r - g) < 6 and abs(g - b) < 6 and 60 < r < 160


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="pdftoppm needed")
def test_muted_is_grey_and_plain_is_not(doc: Doc) -> None:
    # black body text: the muted org / note line takes its dark pixels away, the plain one keeps them
    def black(r: int, g: int, b: int) -> bool:
        return r < 50 and g < 50 and b < 50
    assert _ink(doc, "meta-muted", black) < _ink(doc, "meta-plain", black) * 0.9
    assert _ink(doc, "meta-italic", black) == pytest.approx(_ink(doc, "meta-plain", black), rel=0.1)


# ------------------------------------------------------------ accent-role
def _roles(tmp: Path, body: str) -> list[str]:
    src = tmp / "r.typ"
    src.write_text('#import "lib.typ": *\n#set-accent-role(' + body + ')\n'
                   + "".join(f'#context [#metadata(repr(accent-on("{p}"))) <res>]\n'
                             for p in ("name", "heading", "rule", "bullet", "date", "label")), encoding="utf-8")
    out = subprocess.run(["typst", "query", str(src), "<res>", "--field", "value", "--root", str(tmp)],
                         capture_output=True, text=True, check=True).stdout
    return list(json.loads(out))


@pytest.mark.skipif(not shutil.which("typst"), reason="typst CLI needed")
@pytest.mark.parametrize("role, accented", [("decor", {"rule", "bullet", "label"}), ("text", {"name", "heading"}),
                                           ("name-dates", {"name", "date"})])
def test_accent_on_per_role(doc: Doc, role: str, accented: set[str]) -> None:
    tmp: Path = doc.tmp
    got = _roles(tmp, f'"{role}", accent: rgb("#ff0000"), ink: rgb("#000000")')
    parts = ("name", "heading", "rule", "bullet", "date", "label")
    for p, v in zip(parts, got, strict=True):
        assert ("rgb(\"#ff0000\")" in v) == (p in accented), (role, p, v)
        assert ("rgb(\"#000000\")" in v) == (p not in accented), (role, p, v)


@pytest.mark.skipif(not shutil.which("typst"), reason="typst CLI needed")
def test_accent_on_limits(doc: Doc) -> None:
    tmp: Path = doc.tmp
    # no accent given: every part gets the ink (here the ambient text colour), never a crash
    assert len(set(_roles(tmp, '"text"'))) == 1


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="pdftoppm needed")
@pytest.mark.parametrize("name, red_words, black_words", [
    ("role-sec", ("HEADING", "NAME"), ("2019",)),             # text: heading and name in the accent, the date in the ink
    ("role-dates", ("NAME", "2019"), ("HEADING",)),           # name-dates: name and date in the accent, the heading in the ink
    ("role-decor", (), ("HEADING", "2019")),                  # decor: the text stays ink
])
def test_accent_role_colours_the_lib_helpers(doc: Doc, name: str,
                                             red_words: tuple[str, ...], black_words: tuple[str, ...]) -> None:
    ws = doc(name)[0]
    for t in red_words:
        assert _ink(doc, name, red, word(ws, t)[0]) > 5, (name, t)
    for t in black_words:
        assert _ink(doc, name, red, word(ws, t)[0]) == 0, (name, t)


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="pdftoppm needed")
def test_accent_role_decor_colours_rule_and_bullet_and_default_colours_nothing(doc: Doc) -> None:
    ws = doc("role-decor")[0]
    assert _ink(doc, "role-decor", red, (0.0, 0.0, 1000.0, word(ws, "HEADING")[0][1])) > 50     # the section rule
    assert _ink(doc, "default", red) == 0                                                         # no role set: nothing is coloured
    tmp: Path = doc.tmp
    src = tmp / "m.typ"
    src.write_text(HEAD + '#set text(font: "Liberation Sans")\n#set-accent-role("decor", accent: rgb("#ff0000"))\n#set list(marker: list-marker("square", auto))\n'
                   '- bullet one\n', encoding="utf-8")
    ok, err = typst_compile(str(src))
    assert ok, err
    raw = subprocess.run(["pdftoppm", "-r", "72", str(tmp / "m.pdf")], capture_output=True, check=True).stdout
    mm = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", raw)
    assert mm is not None
    px, w = raw[mm.end():], int(mm.group(1))
    mw = word_boxes(str(tmp / "m.pdf"), with_text=True)
    assert mw is not None
    wm = word(mw[0], "bullet")[0] 
    marker_red = sum(1 for i in range(0, len(px) - 2, 3) if red(px[i], px[i + 1], px[i + 2])
                     and wm[1] - 2 <= (i // 3) // w <= wm[3] + 2 and (i // 3) % w < wm[0])
    assert marker_red >= 4                                                                         # the square marker is the accent


# --------------------------------------------------------- contact options
def test_contact_sep_glyphs(doc: Doc) -> None:
    pipe, dot, space = (" ".join(w[1] for w in doc(n)[0]) for n in ("sep-pipe", "sep-dot", "sep-space"))
    assert "Montreal, QC | (555) 555-0100 | me@example.com | example.com/in/me" in pipe
    assert "|" not in space and "·" not in space and "|" not in dot
    if shutil.which("pdftotext"):      # the word boxes drop a lone "·"; the text extraction keeps it
        page = NAMES.index("sep-dot") + 1
        txt = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), doc.pdf, "-"],
                             capture_output=True, text=True, check=True).stdout
        assert "Montreal, QC · (555) 555-0100 · me@example.com · example.com/in/me" in " ".join(txt.split())
    ws = doc("sep-space")[0]
    gap = word(ws, "(555)")[0][0] - word(ws, "QC")[0][2]
    assert gap == pytest.approx(1.2 * 10, abs=2.5)                                 # 1.2em of the 10pt text


def test_stacked_right_items_are_whole_right_aligned_lines(doc: Doc) -> None:
    ws = doc("stacked")[0]
    rows = {w[1]: line_of(ws, w[1]) for w in ws}
    assert rows["Montreal,"] == "Montreal, QC" or rows["Montreal,"].endswith("Montreal, QC")
    for item in ("(555) 555-0100", "me@example.com", "example.com/in/me", "Montreal, QC"):
        assert any(item in v for v in rows.values()), item
    ys = [word(ws, first)[0][1] for first in ("Montreal,", "(555)", "me@example.com", "example.com/in/me")]
    assert ys == sorted(ys) and len({round(y) for y in ys}) == 4               # one item per line
    xr = [max(w[0][2] for w in ws if abs(w[0][1] - y) < 2) for y in ys]
    assert max(xr) - min(xr) < 1                                                   # right edges aligned
    assert word(ws, "Firstname")[0][0] < min(w[0][0] for w in ws if w[1] in ("me@example.com", "(555)"))
    assert abs(word(ws, "Firstname")[0][1] - ys[0]) < 4                             # beside the name


def test_two_lines_splits_items_over_two_left_lines(doc: Doc) -> None:
    ws = doc("two-lines")[0]
    a, b = line_of(ws, "Montreal,"), line_of(ws, "me@example.com")
    assert "(555) 555-0100" in a and "example.com/in/me" in b and a != b
    assert word(ws, "Montreal,")[0][0] == pytest.approx(word(ws, "me@example.com")[0][0], abs=0.5)   # both left-aligned


def test_contact_layout_limit_single_item(doc: Doc) -> None:
    ws = doc("stacked-one")[0]
    assert line_of(ws, "me@example.com").endswith("me@example.com") and no_overlap(ws)
