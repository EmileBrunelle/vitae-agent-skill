"""lib.typ `entry(date-inline:)`: forces the inline date ("Role · Dates") even where the automatic rule would right-flush it.
Measured on compiled PDFs (`pdftotext -bbox`), never read off the source."""
import re
import shutil
import subprocess

import pytest
import typst
from _paths import ROOT

pytestmark = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="poppler not installed")

PAGE_W, MARGIN = 340.0, 28.35  # 12 cm page, 1 cm margins
# one-line org/note line that runs under the date: the automatic rule right-flushes the date
NOTE = "Lorem ipsum dolor sit amet consectetur adipiscing"
NOTE_SHORT = "Lorem ipsum"  # too short to run under the date: the automatic rule is already inline


def _date_xmax(tmp_path, note, arg):
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "t.typ"
    typ.write_text('#import "lib.typ": *\n#set text(size: 10pt)\n#set page(width: 12cm, height: auto, margin: 1cm)\n'
                   f'#entry("Developer", "Acme Corp", "Jan 2023 – Present", [{note}]{arg})\n', encoding="utf-8")
    pdf = typ.with_suffix(".pdf")
    typst.compile(str(typ), output=str(pdf))
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    m = re.search(r'xMax="([\d.]+)" yMax="[\d.]+">Present</word>', xml)
    assert m, "date not found in the PDF text"
    return float(m.group(1))


@pytest.mark.typst
def test_auto_right_flushes_the_date_under_a_note_line_that_runs_under_it(tmp_path):
    assert _date_xmax(tmp_path, NOTE, "") > PAGE_W - MARGIN - 5


@pytest.mark.typst
def test_date_inline_false_is_the_same_as_the_default(tmp_path):
    assert _date_xmax(tmp_path, NOTE, ", date-inline: false") == _date_xmax(tmp_path, NOTE, "")


@pytest.mark.typst
def test_date_inline_true_sets_the_date_right_after_the_role(tmp_path):
    assert _date_xmax(tmp_path, NOTE, ", date-inline: true") < PAGE_W / 2


@pytest.mark.typst
def test_date_inline_true_matches_what_auto_already_does_for_a_short_note(tmp_path):
    assert _date_xmax(tmp_path, NOTE_SHORT, ", date-inline: true") == _date_xmax(tmp_path, NOTE_SHORT, "")


def _frame_date_xmax(tmp_path, layout):
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "f.typ"
    layout_arg = f', layout: "{layout}"' if layout else ""
    typ.write_text('#import "lib.typ": *\n#set text(size: 10pt)\n#set page(width: 20cm, height: auto, margin: 1cm)\n'
                   f'#page-frame(side: [Side], main: [#entry("Developer", "Acme Corp", "Jan 2023 – Present", [{NOTE} elit sed do])]{layout_arg})\n',
                   encoding="utf-8")
    pdf = typ.with_suffix(".pdf")
    typst.compile(str(typ), output=str(pdf))
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    m = re.search(r'xMax="([\d.]+)" yMax="[\d.]+">Present</word>', xml)
    assert m
    return float(m.group(1))


@pytest.mark.typst
def test_right_sidebar_sets_the_date_inline_where_the_left_sidebar_right_flushes_it(tmp_path):
    left, right = _frame_date_xmax(tmp_path, "sidebar-left"), _frame_date_xmax(tmp_path, "sidebar-right")
    assert left > 20 / 2.54 * 72 - MARGIN - 5        # not touched: flushed to the page's right margin
    assert right < 250                                # inline after the role (flushed beside the sidebar it would end at ~360)
