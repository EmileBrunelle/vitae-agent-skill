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
def test_date_place_inline_puts_the_date_on_the_org_line_after_a_separator(tmp_path):
    w = _words(tmp_path, ENTRY % (NOTE, ', date-place: "inline"'))
    assert abs(w["Acme"][1] - w["Present"][1]) < 1.0, "date shares the org line"
    assert w["Developer"][1] < w["Acme"][1] - 5, "role is on its own line above"
    assert w["Present"][2] < 340 / 2 + 60, "no right-flush column"
    assert w["·"][0] > w["Acme"][2] and w["·"][2] < w["Jan"][0]


def test_date_place_inline_keeps_the_reading_order_role_org_date(tmp_path):
    txt = _raw(tmp_path, ENTRY % (NOTE, ', date-place: "inline"'))
    assert txt.index("Developer") < txt.index("Acme") < txt.index("Jan") < txt.index("Present") < txt.index("Lorem")


def test_date_place_right_is_the_default_and_right_flushes(tmp_path):
    omitted = _words(tmp_path, ENTRY % (NOTE, ""))
    assert omitted["Present"][2] > 340 - 28.35 - 5
    assert _normalised(tmp_path, ENTRY % (NOTE, "")) == _normalised(tmp_path, ENTRY % (NOTE, ', date-place: "right"'))


def test_date_place_inline_with_no_date_changes_nothing(tmp_path):
    body = '#entry("Developer", "Acme", "", [%s]%s)\n'
    assert _normalised(tmp_path, body % (NOTE, "")) == _normalised(tmp_path, body % (NOTE, ', date-place: "inline"'))


def test_date_place_rejects_unknown_values(tmp_path):
    with pytest.raises(Exception, match="date-place must be"):
        _words(tmp_path, ENTRY % (NOTE, ', date-place: "left"'))


def test_date_st_accepts_a_fill(tmp_path):
    body = ENTRY % (NOTE, ', date-st: it => text(fill: red, weight: "bold", it)')
    assert _words(tmp_path, body)["Present"][2] > 340 - 28.35 - 5
    assert _normalised(tmp_path, body) != _normalised(tmp_path, ENTRY % (NOTE, ""))


# --- contact-style ------------------------------------------------------------------------------------------------
def test_contact_style_text_drops_the_icons_and_separates_with_a_dot(tmp_path):
    icons = _words(tmp_path, HEADER % "")
    text = _words(tmp_path, HEADER % ', contact-style: "text"')
    # the block is right-aligned: without the two icons it is narrower, so its first value starts further right
    assert text["CITYWORD"][0] > icons["CITYWORD"][0] + 8
    assert abs(text["PHONEWORD"][2] - icons["PHONEWORD"][2]) < 0.5
    assert "·" in text and "·" not in icons
    assert text["CITYWORD"][2] < text["·"][0] < text["PHONEWORD"][0]


def test_contact_style_text_is_the_explicit_form_of_set_contact_style(tmp_path):
    a = _normalised(tmp_path, HEADER % ', contact-style: "text"')
    b = _normalised(tmp_path, '#set-contact-style("text")\n' + HEADER % "")
    assert a == b


def test_contact_style_icons_is_the_default(tmp_path):
    assert _normalised(tmp_path, HEADER % "") == _normalised(tmp_path, HEADER % ', contact-style: "icons"')


def test_contact_style_rejects_unknown_values(tmp_path):
    with pytest.raises(Exception, match="contact-style must be"):
        _words(tmp_path, HEADER % ', contact-style: "emoji"')


# --- header-two-row(contact-align:) -------------------------------------------------------------------------------
def test_contact_align_left_puts_the_contact_row_under_the_title_at_the_left_margin(tmp_path):
    right = _words(tmp_path, HEADER % "")
    left = _words(tmp_path, HEADER % ', contact-align: "left"')
    assert right["PHONEWORD"][2] > 340 - 28.35 - 5, "default: contact flush right"
    assert left["PHONEWORD"][2] < 340 / 2, "left: contact stays on the left half"
    assert left["CITYWORD"][1] > left["SUBTITLE"][3] - 1, "contact row is under the title"
    assert right["CITYWORD"][1] < right["SUBTITLE"][3] + 1, "default: contact shares the title's row"


def test_contact_align_keeps_the_reading_order_name_title_contact(tmp_path):
    txt = _raw(tmp_path, HEADER % ', contact-align: "left"')
    assert txt.index("NAMEWORD") < txt.index("SUBTITLE") < txt.index("CITYWORD")


def test_contact_align_right_is_the_default(tmp_path):
    assert _normalised(tmp_path, HEADER % "") == _normalised(tmp_path, HEADER % ', contact-align: "right"')


def test_contact_align_left_rejects_the_bottom_layout_and_unknown_values(tmp_path):
    with pytest.raises(Exception, match="needs align"):
        _words(tmp_path, HEADER % ', contact-align: "left", align: "bottom"')
    with pytest.raises(Exception, match="contact-align must be"):
        _words(tmp_path, HEADER % ', contact-align: "centre"')


# --- section(rule: "inline", mark:) -------------------------------------------------------------------------------
def test_section_inline_rule_works_with_a_mark(tmp_path):
    body = '#section("HEADINGWORD", [BODYWORD], rule: "inline", mark: text("MARKWORD"))\n'
    w = _words(tmp_path, body)
    assert abs(w["MARKWORD"][1] - w["HEADINGWORD"][1]) < 1.0 and w["MARKWORD"][2] < w["HEADINGWORD"][0]
    assert w["BODYWORD"][1] > w["HEADINGWORD"][3] - 1
    plain = _words(tmp_path, '#section("HEADINGWORD", [BODYWORD], rule: "inline")\n')
    assert w["HEADINGWORD"][0] > plain["HEADINGWORD"][0] + 5, "the mark pushes the heading right"
