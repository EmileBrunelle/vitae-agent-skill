"""lib.typ variation axes: `entry(date-place:)`, `contact-style` (`header-two-row` and `set-contact-style`),
`header-two-row(contact-align:)`, `section(rule: "inline", mark:)`. Defaults are unchanged (an explicit default equals the
omitted argument). Measured on compiled PDFs (`pdftotext -bbox`), never read off the source."""

import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest
import typst
from _paths import ROOT
from PIL import Image
from vitae.core.base import DetailRow

pytestmark = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="poppler not installed")

_STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)  # fixed creation date: byte comparisons are exact
Box = tuple[float, float, float, float]  # xMin, yMin, xMax, yMax
HEAD = '#import "lib.typ": *\n#set text(size: 10pt)\n#set page(width: 12cm, height: auto, margin: 1cm)\n'
ICON = "#let ic = icons-line(black)\n"


def _compile(tmp_path: Path, body: str) -> Path:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(HEAD + ICON + body, encoding="utf-8")
    pdf = typ.with_suffix(".pdf")
    typst.compile(str(typ), output=str(pdf), timestamp=_STAMP)
    return pdf


def _words(tmp_path: Path, body: str) -> dict[str, Box]:
    pdf = _compile(tmp_path, body)
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return {
        m.group(5): (float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)))
        for m in re.finditer(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', xml)
    }


def _raw(tmp_path: Path, body: str) -> str:
    pdf = _compile(tmp_path, body)
    return subprocess.run(["pdftotext", "-raw", str(pdf), "-"], capture_output=True, text=True, check=True).stdout


def _normalised(tmp_path: Path, body: str) -> bytes:
    return _compile(tmp_path, body).read_bytes()


NOTE = "Lorem ipsum dolor sit amet consectetur adipiscing"  # one line that runs under the date: auto right-flushes
ENTRY = '#entry("Developer", "Acme", "Jan 2023 – Present", [%s]%s)\n'
HEADER = (
    "#header-two-row([#text(size: 20pt)[NAMEWORD]], [SUBTITLE], "
    "text(size: 9pt)[#contact-rows(1)#contact(ic.pin)[CITYWORD] #contact-sep(8pt) #contact(ic.tel)[PHONEWORD]]%s)\n"
)


# --- entry(date-place:) -------------------------------------------------------------------------------------------
@pytest.mark.typst
def test_date_place_inline_puts_the_date_on_the_head_line_after_the_role(tmp_path):
    w = _words(tmp_path, ENTRY % (NOTE, ', date-place: "inline"'))
    assert abs(w["Developer"][3] - w["Jan"][3]) < 3.0, "date shares the role (head) line"
    assert w["Acme"][1] > w["Developer"][3] - 1, "org is on its own line below"
    assert w["Present"][2] < 340 / 2 + 60, "no right-flush column"
    assert w["Developer"][2] < w["Jan"][0]


@pytest.mark.typst
def test_date_place_inline_keeps_the_reading_order_role_date_org(tmp_path):
    txt = _raw(tmp_path, ENTRY % (NOTE, ', date-place: "inline"'))
    assert txt.index("Developer") < txt.index("Jan") < txt.index("Present") < txt.index("Acme") < txt.index("Lorem")


@pytest.mark.typst
def test_date_place_inline_passes_the_real_date_adjacency_gate(tmp_path):
    """verify's gate reads the lib markers and pdftotext order: an employer line emitted before its date FAILs."""
    from vitae.verify.groups import check_date_adjacency

    body = "".join(
        f'#entry("Role {i}", "Employer {i}", "Jan 202{i} – Dec 202{i}", [{NOTE}], date-place: "inline")\n' for i in range(3)
    )
    pdf = _compile(tmp_path, body)
    stats: dict[str, int] = {}
    warns: list[str] = []
    fails = check_date_adjacency(str(tmp_path / "t.typ"), str(pdf), root=str(tmp_path), warns=warns, stats=stats)
    assert stats["measured"] == 3, (stats, warns)
    assert fails == [], fails


@pytest.mark.typst
def test_date_place_right_is_the_default_and_right_flushes(tmp_path):
    omitted = _words(tmp_path, ENTRY % (NOTE, ""))
    assert omitted["Present"][2] > 340 - 28.35 - 5
    assert _normalised(tmp_path, ENTRY % (NOTE, "")) == _normalised(tmp_path, ENTRY % (NOTE, ', date-place: "right"'))


@pytest.mark.typst
def test_date_place_inline_with_no_date_changes_nothing(tmp_path):
    body = '#entry("Developer", "Acme", "", [%s]%s)\n'
    assert _normalised(tmp_path, body % (NOTE, "")) == _normalised(tmp_path, body % (NOTE, ', date-place: "inline"'))


@pytest.mark.typst
def test_date_place_rejects_unknown_values(tmp_path):
    with pytest.raises(Exception, match="date-place must be"):
        _words(tmp_path, ENTRY % (NOTE, ', date-place: "left"'))


@pytest.mark.typst
def test_date_st_accepts_a_fill(tmp_path):
    body = ENTRY % (NOTE, ', date-st: it => text(fill: red, weight: "bold", it)')
    assert _words(tmp_path, body)["Present"][2] > 340 - 28.35 - 5
    assert _normalised(tmp_path, body) != _normalised(tmp_path, ENTRY % (NOTE, ""))


# --- contact-style ------------------------------------------------------------------------------------------------
@pytest.mark.typst
def test_contact_style_text_drops_the_icons_and_separates_with_a_dot(tmp_path):
    icons = _words(tmp_path, HEADER % "")
    text = _words(tmp_path, HEADER % ', contact-style: "text"')
    # the block is right-aligned: without the two icons it is narrower, so its first value starts further right
    assert text["CITYWORD"][0] > icons["CITYWORD"][0] + 8
    assert abs(text["PHONEWORD"][2] - icons["PHONEWORD"][2]) < 0.5
    assert "·" in text and "·" not in icons
    assert text["CITYWORD"][2] < text["·"][0] < text["PHONEWORD"][0]


@pytest.mark.typst
def test_set_contact_style_text_applies_to_contacts_outside_a_header(tmp_path):
    items = "#contact(ic.pin)[CITYWORD] #contact-sep(8pt) #contact(ic.tel)[PHONEWORD]\n"
    assert "·" not in _words(tmp_path, items)
    text = _words(tmp_path, '#set-contact-style("text")\n' + items)
    assert text["CITYWORD"][2] < text["·"][0] < text["PHONEWORD"][0]


@pytest.mark.typst
def test_contact_style_icons_is_the_default(tmp_path):
    assert _normalised(tmp_path, HEADER % "") == _normalised(tmp_path, HEADER % ', contact-style: "icons"')


@pytest.mark.typst
def test_contact_style_rejects_unknown_values(tmp_path):
    with pytest.raises(Exception, match="contact-style must be"):
        _words(tmp_path, HEADER % ', contact-style: "emoji"')


# --- header-two-row(contact-align:) -------------------------------------------------------------------------------
@pytest.mark.typst
def test_contact_align_left_puts_the_contact_row_under_the_title_at_the_left_margin(tmp_path):
    right = _words(tmp_path, HEADER % "")
    left = _words(tmp_path, HEADER % ', contact-align: "left"')
    assert right["PHONEWORD"][2] > 340 - 28.35 - 5, "default: contact flush right"
    assert left["PHONEWORD"][2] < 340 / 2, "left: contact stays on the left half"
    assert left["CITYWORD"][1] > left["SUBTITLE"][3] - 1, "contact row is under the title"
    assert right["CITYWORD"][1] < right["SUBTITLE"][3] + 1, "default: contact shares the title's row"


@pytest.mark.typst
def test_contact_align_keeps_the_reading_order_name_title_contact(tmp_path):
    txt = _raw(tmp_path, HEADER % ', contact-align: "left"')
    assert txt.index("NAMEWORD") < txt.index("SUBTITLE") < txt.index("CITYWORD")


@pytest.mark.typst
def test_contact_align_right_is_the_default(tmp_path):
    assert _normalised(tmp_path, HEADER % "") == _normalised(tmp_path, HEADER % ', contact-align: "right"')


@pytest.mark.typst
def test_contact_align_left_rejects_the_bottom_layout_and_unknown_values(tmp_path):
    with pytest.raises(Exception, match="needs align"):
        _words(tmp_path, HEADER % ', contact-align: "left", align: "bottom"')
    with pytest.raises(Exception, match="contact-align must be"):
        _words(tmp_path, HEADER % ', contact-align: "centre"')


# --- section(rule: "inline", mark:) -------------------------------------------------------------------------------
@pytest.mark.typst
def test_section_inline_rule_works_with_a_mark(tmp_path):
    body = '#section("HEADINGWORD", [BODYWORD], rule: "inline", mark: text("MARKWORD"))\n'
    w = _words(tmp_path, body)
    assert abs(w["MARKWORD"][1] - w["HEADINGWORD"][1]) < 1.0 and w["MARKWORD"][2] < w["HEADINGWORD"][0]
    assert w["BODYWORD"][1] > w["HEADINGWORD"][3] - 1
    plain = _words(tmp_path, '#section("HEADINGWORD", [BODYWORD], rule: "inline")\n')
    assert w["HEADINGWORD"][0] > plain["HEADINGWORD"][0] + 5, "the mark pushes the heading right"


# --- <vitae-axis> metadata ----------------------------------------------------------------------------------------
def _axes(tmp_path: Path, body: str) -> list[tuple[str, str]]:
    _compile(tmp_path, body)
    out = subprocess.run(
        ["typst", "query", "--root", str(tmp_path), str(tmp_path / "t.typ"), "<vitae-axis>", "--field", "value"],
        capture_output=True, text=True, check=True,
    ).stdout
    import json

    # every `entry` also reports the family defaults of meta-style / accent-role (tests/integration/test_accent_role_outside_parts.py)
    return sorted((d["axis"], d["value"]) for d in json.loads(out) if d["value"] != "family")


@pytest.mark.typst
def test_axis_metadata_reports_what_was_applied_once_per_value(tmp_path):
    body = (HEADER % ', contact-style: "text", contact-align: "left"') + (ENTRY % (NOTE, ', date-place: "inline"')) * 2
    assert _axes(tmp_path, body) == [
        ("contact-align", "left"), ("contact-style", "text"), ("date-place", "inline"),
    ]


@pytest.mark.typst
def test_axis_metadata_includes_defaults_and_header_always_resets_style(tmp_path):
    assert _axes(tmp_path, (HEADER % "") + ENTRY % (NOTE, "")) == [
        ("contact-align", "right"), ("contact-style", "icons"), ("date-place", "right"),
    ]
    # a header after set-contact-style("text") with the default (auto) param leaves the state alone
    body = '#set-contact-style("text")\n' + HEADER % ""
    assert ("contact-style", "text") in _axes(tmp_path, body)
    assert "·" in _words(tmp_path, body)
    # an explicit "icons" still resets it
    explicit = '#set-contact-style("text")\n' + HEADER % ', contact-style: "icons"'
    assert ("contact-style", "icons") in _axes(tmp_path, explicit)
    assert "·" not in _words(tmp_path, explicit)


@pytest.mark.typst
def test_header_contact_style_auto_equals_the_default_and_the_state_holds(tmp_path):
    assert _normalised(tmp_path, HEADER % "") == _normalised(tmp_path, HEADER % ", contact-style: auto")
    items = HEADER % ""
    assert _normalised(tmp_path, '#set-contact-style("text")\n' + items) == _normalised(
        tmp_path, HEADER % ', contact-style: "text"')


# --- set-date-place (document state) --------------------------------------------------------------------------------
TWO = ENTRY % (NOTE, "") + ENTRY.replace("Developer", "Analyst").replace("Acme", "Initech") % (NOTE, "")


@pytest.mark.typst
def test_set_date_place_inline_applies_to_every_entry(tmp_path):
    two_inline = (ENTRY % (NOTE, ', date-place: "inline"')
                  + ENTRY.replace("Developer", "Analyst").replace("Acme", "Initech") % (NOTE, ', date-place: "inline"'))
    stated = _normalised(tmp_path, '#set-date-place("inline")\n' + TWO)
    assert stated == _normalised(tmp_path, two_inline)
    assert stated != _normalised(tmp_path, TWO), "the state changes the layout"
    w = _words(tmp_path, '#set-date-place("inline")\n' + TWO)
    assert w["Present"][2] < 340 / 2 + 60, "no right-flush column"


@pytest.mark.typst
def test_set_date_place_explicit_entry_argument_overrides_the_state(tmp_path):
    body = '#set-date-place("inline")\n' + ENTRY % (NOTE, ', date-place: "right"')
    assert _normalised(tmp_path, body) == _normalised(tmp_path, ENTRY % (NOTE, ""))
    body = '#set-date-place("right")\n' + ENTRY % (NOTE, ', date-place: "inline"')
    assert _normalised(tmp_path, body) == _normalised(tmp_path, ENTRY % (NOTE, ', date-place: "inline"'))


@pytest.mark.typst
def test_date_place_auto_is_the_default_and_reads_the_state(tmp_path):
    assert _normalised(tmp_path, ENTRY % (NOTE, ", date-place: auto")) == _normalised(tmp_path, ENTRY % (NOTE, ""))
    assert _axes(tmp_path, '#set-date-place("inline")\n' + ENTRY % (NOTE, "")) == [("date-place", "inline")]


@pytest.mark.typst
def test_date_place_axis_metadata_reflects_mixed_use(tmp_path):
    body = (ENTRY % (NOTE, "")) + '#set-date-place("inline")\n' + (ENTRY % (NOTE, "")) * 2 \
        + ENTRY % (NOTE, ', date-place: "right"')
    assert _axes(tmp_path, body) == [("date-place", "inline"), ("date-place", "right")]


@pytest.mark.typst
def test_set_date_place_rejects_unknown_values(tmp_path):
    with pytest.raises(Exception, match="date-place must be"):
        _words(tmp_path, '#set-date-place("left")\n' + ENTRY % (NOTE, ""))


# --- the shipped swiss-grid with a left-aligned contact row passes the section-proximity gate --------------------------
@pytest.mark.typst
def test_swiss_grid_left_contact_row_section_proximity_measures_the_true_line_above(tmp_path):
    from vitae.verify.groups.proximity import check_group_proximity

    src = (ROOT / "templates" / "families" / "swiss-grid" / "resume.typ").read_text(encoding="utf-8")
    assert "#header-two-row(" in src
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text(
        src.replace('"../../lib.typ"', '"lib.typ"').replace("../../icons.typ", "icons.typ")
        .replace("#header-two-row(", '#header-two-row(contact-align: "left", align: "top", '),
        encoding="utf-8",
    )
    pdf = typ.with_suffix(".pdf")
    typst.compile(str(typ), output=str(pdf), timestamp=_STAMP)
    detail: list[DetailRow] = []
    findings = check_group_proximity(str(typ), str(pdf), root=str(tmp_path), detail=detail)
    profile = [d for d in detail if d["kind"] == "sec" and d["text"] == "Profile"]
    assert len(profile) == 1 and profile[0]["before"] > 12.0, profile       # was 6.0: the contact line's own gap
    assert not any(level.name == "FAIL" for level, _ in findings), findings


# --- list-marker: kinds circle and bar, and the `bullet` axis --------------------------------------------------------
def _list(kind: str, items: int = 2) -> str:
    rows = "".join(f"- ITEM{i}\n" for i in range(items))
    return f'#set list(marker: list-marker("{kind}", black), indent: 0pt, body-indent: 6pt)\n{rows}'


@pytest.mark.typst
@pytest.mark.parametrize("kind", ["dash", "emdash", "dot", "square", "mid", "circle", "bar"])
def test_list_marker_reports_its_kind_once_as_the_bullet_axis(tmp_path, kind):
    assert _axes(tmp_path, _list(kind, items=3)) == [("bullet", kind)]


@pytest.mark.typst
def test_list_marker_kinds_are_drawn_distinct_shapes_that_emit_no_text(tmp_path):
    pdfs = {k: _normalised(tmp_path, _list(k)) for k in ("dot", "circle", "bar", "square")}
    assert len(set(pdfs.values())) == 4, "each kind paints its own shape"
    for k in ("circle", "bar"):
        assert _raw(tmp_path, _list(k)).split() == ["ITEM0", "ITEM1"], "a drawn marker adds no text to the extraction"


def _ink_pixels(tmp_path: Path, kind: str) -> Image.Image:
    """The 600 dpi render (grey) of the single drawn marker; the page carries no text."""
    pdf = _compile(tmp_path, f'#set list(marker: list-marker("{kind}", black))\n- #hide[x]\n')
    png = tmp_path / f"{kind}.png"
    subprocess.run(["pdftoppm", "-r", "600", "-gray", "-singlefile", "-png", str(pdf), str(png.with_suffix(""))], check=True)
    return Image.open(png).convert("L")


def _ink_bbox(tmp_path: Path, kind: str) -> tuple[int, int, int, int]:
    img = _ink_pixels(tmp_path, kind)
    bbox = img.point([255 if v < 128 else 0 for v in range(256)]).getbbox()
    assert bbox is not None, "the marker painted nothing"
    return bbox


def _ink_box(tmp_path: Path, kind: str) -> tuple[int, int]:
    """Width and height in pixels (600 dpi) of the ink of the single drawn marker (no text on the page)."""
    bbox = _ink_bbox(tmp_path, kind)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


@pytest.mark.typst
def test_list_marker_bar_is_tall_and_thin_and_circle_is_round(tmp_path):
    bw, bh = _ink_box(tmp_path, "bar")
    cw, ch = _ink_box(tmp_path, "circle")
    assert bh > 2.5 * bw, (bw, bh)
    assert abs(cw - ch) <= 2 and cw > bw, (cw, ch)


@pytest.mark.typst
def test_list_marker_circle_is_a_ring_and_dot_is_solid(tmp_path):
    for kind, solid in (("circle", False), ("dot", True)):
        img = _ink_pixels(tmp_path, kind)
        x0, y0, x1, y1 = _ink_bbox(tmp_path, kind)
        centre = img.getpixel(((x0 + x1) // 2, (y0 + y1) // 2))
        assert isinstance(centre, int)
        assert (centre < 128) is solid, kind


@pytest.mark.typst
def test_list_marker_circle_and_bar_sit_on_the_ink_centre_of_the_dot_glyph(tmp_path):
    """Centred on the measured ink centre of the reference glyph, top AND bottom bounds (not baseline to top)."""
    pdf = _compile(tmp_path, "#set list(marker: [•])\n- #hide[x]\n")   # the reference glyph itself
    png = tmp_path / "glyph.png"
    subprocess.run(["pdftoppm", "-r", "600", "-gray", "-singlefile", "-png", str(pdf), str(png.with_suffix(""))], check=True)
    ref = Image.open(png).convert("L").point([255 if v < 128 else 0 for v in range(256)]).getbbox()
    assert ref is not None
    dy0, dy1 = ref[1], ref[3]
    for kind in ("circle", "bar"):
        _, y0, _, y1 = _ink_bbox(tmp_path, kind)
        assert abs((y0 + y1) - (dy0 + dy1)) <= 6, (kind, (y0, y1), (dy0, dy1))   # centres within 3 px = 0.36 pt


@pytest.mark.typst
def test_list_marker_mixed_kinds_report_both_values(tmp_path):
    body = _list("dot", 1) + '#set list(marker: list-marker("bar", black))\n- LAST\n'
    assert _axes(tmp_path, body) == [("bullet", "bar"), ("bullet", "dot")]


@pytest.mark.typst
def test_list_marker_rejects_unknown_kinds(tmp_path):
    with pytest.raises(Exception, match=r"key|kind"):
        _axes(tmp_path, _list("star"))


@pytest.mark.typst
def test_drawn_marker_used_as_an_inline_separator_reports_no_axis(tmp_path):
    assert _axes(tmp_path, '#drawn-marker("dot", black) text\n') == []


# --- entry: empty note, set-entry-order, set-org-style, set-bullet -------------------------------------------------------
@pytest.mark.typst
@pytest.mark.parametrize("note", ['""', '" "', "[ ]"])
def test_entry_with_a_blank_note_emits_no_dangling_separator(tmp_path, note):
    txt = _raw(tmp_path, f'#entry("Developer", "Acme", "2020", {note})\n')
    assert txt.split("\n")[1].strip() == "Acme", "the org line is the org alone (the role line's date dash is unrelated)"


@pytest.mark.typst
def test_entry_with_a_note_still_emits_the_separator(tmp_path):
    assert "Acme — Montreal" in _raw(tmp_path, '#entry("Developer", "Acme", "2020", "Montreal")\n').replace("\n", " ")


E = '#entry("Developer", "Acme", "Jan 2023", "Montreal"%s)\n'


@pytest.mark.typst
def test_set_entry_order_is_the_default_and_an_explicit_argument_wins(tmp_path):
    w = _words(tmp_path, '#set-entry-order("org-first")\n' + E % "")
    assert w["Acme"][1] < w["Developer"][1], "org line first"
    w = _words(tmp_path, '#set-entry-order("org-first")\n' + E % ', entry-order: "role-first"')
    assert w["Acme"][1] > w["Developer"][1]
    assert _axes(tmp_path, '#set-entry-order("org-first")\n' + E % "") == [
        ("accent-role", "family"), ("date-place", "right"), ("entry-order", "org-first"), ("meta-style", "family"),
    ] or ("entry-order", "org-first") in _axes(tmp_path, '#set-entry-order("org-first")\n' + E % "")


@pytest.mark.typst
def test_no_setter_means_no_new_axis_metadata(tmp_path):
    names = {a for a, _ in _axes(tmp_path, E % "")}
    assert not names & {"org-style", "entry-order", "bullet"}


@pytest.mark.typst
@pytest.mark.parametrize("style", ["family", "italic", "caps"])
def test_set_org_style_applies_reports_and_keeps_letters(tmp_path, style):
    body = f'#set-org-style("{style}")\n' + E % ""
    assert ("org-style", style) in _axes(tmp_path, body) or style == "family"  # _axes hides the "family" value
    txt = _raw(tmp_path, body).replace("\n", " ")
    assert ("ACME" if style == "caps" else "Acme") in txt, "the employer is still real letters"
    assert "Developer" in txt


@pytest.mark.typst
def test_set_org_style_variants_render_differently(tmp_path):
    pdfs = {s: _normalised(tmp_path, f'#set-org-style("{s}")\n' + E % "") for s in ("family", "italic", "caps")}
    assert len(set(pdfs.values())) == 3


@pytest.mark.typst
def test_entry_takes_a_number_note_as_before(tmp_path):
    # `#entry("Developer", "Acme", "Jan 2023", 1999)` compiled before org-style existed
    raw = _raw(tmp_path, '#entry("Developer", "Acme", "Jan 2023", 1999)\n')
    assert "Acme" in raw and "1999" in raw


@pytest.mark.typst
def test_entry_takes_a_non_text_content_note(tmp_path):
    raw = _raw(tmp_path, '#entry("Developer", "Acme", "Jan 2023", box(width: 1cm, height: 3pt, fill: red))\n')
    assert "Developer" in raw and "Acme" in raw


@pytest.mark.typst
@pytest.mark.parametrize("call", [
    '#set-org-style("bold")', '#set-org-style("smallcaps")', '#set-entry-order("middle")', '#show: set-bullet.with("star")',
    '#show: set-bullet.with("dot", ink: "red")',
])
def test_invalid_values_panic_with_a_message(tmp_path, call):
    with pytest.raises(RuntimeError, match=r"must be|kind must|ink must"):
        _compile(tmp_path, call + "\n- X\n")


@pytest.mark.typst
@pytest.mark.parametrize("ink", ["accent", "text", "muted"])
def test_set_bullet_overrides_the_family_marker_and_reports_the_axis(tmp_path, ink):
    fam = '#set list(marker: list-marker("dot", black), indent: 0pt)\n'
    body = fam + f'#show: set-bullet.with("square", ink: "{ink}", accent: red)\n- ITEM0\n- ITEM1\n'
    assert _axes(tmp_path, body) == [("bullet", "square"), ("bullet-ink", ink)]
    assert _normalised(tmp_path, body) != _normalised(tmp_path, fam + "- ITEM0\n- ITEM1\n")
    assert _raw(tmp_path, body).split() == ["ITEM0", "ITEM1"]


@pytest.mark.typst
def test_set_bullet_ink_changes_the_colour(tmp_path):
    def pdf(ink: str) -> bytes:
        return _normalised(tmp_path, f'#show: set-bullet.with("square", ink: "{ink}", accent: red)\n- X\n')

    assert len({pdf("accent"), pdf("text"), pdf("muted")}) == 3
