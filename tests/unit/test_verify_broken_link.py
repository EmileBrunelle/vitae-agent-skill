"""The broken-link gate (vitae.verify.brokenlink): a URL or email cut at its own hyphen at a line end.

Compiled PDFs read on both backends, plus hand-placed words for the line-continuation limits.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import typst
import vitae.verify.pdf as vpdf
from vitae.core.context import VerifyContext
from vitae.core.level import Level
from vitae.verify.brokenlink import broken_links, check_broken_link
from vitae.verify.foreign import PDF_GATES
from vitae.verify.gates import GATES

URL = "linkedin.com/in/maelle-fournier-example"
PAGE = '#set page(width: 16cm, height: auto, margin: 1cm)\n#set text(size: 10pt, hyphenate: false)\n'
BACKENDS = ["poppler", "pdfium"]
# a block one point wider than "We built a self-": the line ends at the word's own hyphen
SELF_SERVICE = '#context block(width: measure("We built a self-").width + 1pt)[We built a self-service portal]'


@pytest.fixture(params=BACKENDS)
def backend(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    name = str(request.param)
    if name == "poppler" and shutil.which("pdftotext") is None:
        pytest.skip("pdftotext (poppler) not installed")
    monkeypatch.setattr(vpdf, "pdf_backend", lambda: name)
    return name


def _pdf(tmp_path: Path, body: str) -> Path:
    typ = tmp_path / "t.typ"
    typ.write_text(PAGE + body, encoding="utf-8")
    typst.compile(str(typ), output=str(typ.with_suffix(".pdf")))
    return typ.with_suffix(".pdf")


def _links(tmp_path: Path, body: str) -> list[str]:
    pages = vpdf.bbox_pages(str(_pdf(tmp_path, body)))
    assert pages is not None
    return broken_links(pages)


def _column(width: str, text: str) -> str:
    return f"#block(width: {width})[{text}]\n"


@pytest.mark.typst
@pytest.mark.parametrize("link", [URL, "https://www.example.com/a/very-long-page-name", "marie-alexandrine@exemple-societe.ca",
                                  "maelle-fournier-portfolio.example.com"])
def test_a_link_cut_at_its_own_hyphen_is_reported_as_written(tmp_path: Path, backend: str, link: str) -> None:
    width = {URL: "4.4cm", "marie-alexandrine@exemple-societe.ca": "3.6cm",
             "maelle-fournier-portfolio.example.com": "4cm"}.get(link, "5cm")
    assert _links(tmp_path, _column(width, link.replace("@", "\\@"))) == [link]


@pytest.mark.typst
def test_a_link_cut_in_one_of_two_columns_is_reported(tmp_path: Path, backend: str) -> None:
    side = f"Contact\\ {URL}\\ Gatineau"
    main = "Automation specialist with ten years of practice in self-service tools and more text that wraps. " * 3
    assert _links(tmp_path, f"#grid(columns: (4.4cm, 1fr), column-gutter: 8mm)[{side}][{main}]") == [URL]


@pytest.mark.typst
@pytest.mark.parametrize("side", ["center", "right"])
def test_the_alignment_of_the_column_does_not_matter(tmp_path: Path, backend: str, side: str) -> None:
    assert _links(tmp_path, f"#set align({side})\n" + _column("4.4cm", URL)) == [URL]


@pytest.mark.typst
@pytest.mark.parametrize("label", ["LinkedIn:", "mailto:"])
def test_a_label_set_against_the_address_is_left_out(tmp_path: Path, backend: str, label: str) -> None:
    link = "marie-alexandrine@exemple-societe.ca" if label == "mailto:" else URL
    assert _links(tmp_path, _column("5.2cm", f"{label}{link}".replace("@", "\\@"))) == [link]


@pytest.mark.typst
def test_a_link_that_just_fits_is_silent_and_one_point_less_is_not(tmp_path: Path, backend: str) -> None:
    fits = f'#context block(width: measure("{URL}").width + 0.1pt)[{URL}]'
    assert _links(tmp_path, fits) == []
    assert _links(tmp_path, fits.replace("+ 0.1pt", "- 1pt")) == [URL]


@pytest.mark.typst
@pytest.mark.parametrize("body", [
    _column("10cm", f"See {URL} and more words here."),                      # hyphens in the middle of a line
    SELF_SERVICE,                     # an ordinary hyphenated word
    _column("2.4cm", "From June 2019-August 2021"),                         # a date range
    _column("3.6cm", "Built with Vue.js/Nuxt-ready parts"),                 # a dotted product name
    "github.com/name- is mid-line here",                                    # a trailing hyphen, not at a line end
    "Profile of the candidate\n\ngithub.com/name-\n\n#v(3em)\nSkills and tools",   # a trailing hyphen, next text far below
], ids=["mid-line", "hyphenated-word", "date-range", "product-name", "trailing-mid-line", "trailing-far"])
def test_no_link_is_cut(tmp_path: Path, backend: str, body: str) -> None:
    assert _links(tmp_path, body) == []


@pytest.mark.typst
def test_the_ordinary_word_control_really_wraps_at_its_hyphen(tmp_path: Path, backend: str) -> None:
    pages = vpdf.bbox_pages(str(_pdf(tmp_path, SELF_SERVICE)))
    assert pages is not None
    words = [w for _, w in pages[0][2]]
    assert "self-" in words or "self\ufffeservice" in words or "self\x02service" in words, words


@pytest.mark.parametrize(("dx", "dy", "cut"), [
    (0, 12, True),     # the next line
    (-200, 12, True),  # a paragraph: the next line starts at the left margin
    (0, 4, False),     # the same line
    (0, 24, False),    # a line further down
    (60, 12, True),    # a centred or right-aligned line
    (100, 12, False),  # starts where the word ends: another column
])
def test_only_the_line_right_below_continues_a_cut_word(dx: int, dy: int, cut: bool) -> None:
    words = [((300.0, 100.0, 400.0, 110.0), "linkedin.com/in/maelle-"),
             ((300.0 + dx, 100.0 + dy, 360.0 + dx, 110.0 + dy), "fournier")]
    assert broken_links([(595.0, 842.0, words)]) == (["linkedin.com/in/maelle-fournier"] if cut else [])


def test_a_link_cut_twice_is_joined_whole() -> None:
    words = [((50.0, 100.0 + 12 * i, 150.0, 110.0 + 12 * i), w) for i, w in enumerate(["(example.com/a-", "b-", "c),"])]
    assert broken_links([(595.0, 842.0, words)]) == ["example.com/a-b-c"]


def _ctx(pdf: Path, backend: str) -> VerifyContext:
    assert backend in ("poppler", "pdfium")
    return VerifyContext(typ="", pdf=str(pdf), txt="", src="", backend="poppler" if backend == "poppler" else "pdfium")


@pytest.mark.typst
def test_the_cv_gate_fails_and_pdf_gates_warns_with_the_same_message(tmp_path: Path, backend: str) -> None:
    ctx = _ctx(_pdf(tmp_path, _column("4.4cm", URL)), backend)
    (cv_level, cv_msg), = next(g for g in GATES if g.name == "broken-link").run(ctx)
    (pdf_level, pdf_msg), = next(g for g in PDF_GATES if g.name == "broken-link").run(ctx)
    assert (cv_level, pdf_level) == (Level.FAIL, Level.WARN)
    assert cv_msg == pdf_msg and URL in cv_msg and "full-width row" in cv_msg


def test_without_word_positions_the_gate_says_it_did_not_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vitae.verify.brokenlink.bbox_pages", lambda _: None)
    (level, msg), = check_broken_link(VerifyContext(typ="", pdf="x.pdf", txt="", src="", backend="pypdf"))
    assert level == Level.WARN and "not checked" in msg
