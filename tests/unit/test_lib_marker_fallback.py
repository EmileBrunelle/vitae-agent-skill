"""lib.typ list-marker on a font absent from the calibrated `marker-ink` table still draws a visible, sized marker.

Measured on compiled PDFs (a raster of the marker zone), never read off the source. A font that lacks the sample glyph
of a kind (Libertinus Serif has no ▪) used to measure a zero top bound and so drew a zero-size shape."""

import shutil
from pathlib import Path

import pypdfium2
import pytest
import typst
from _paths import ROOT

SCALE = 8  # px per pt
INSTALLED = {f.lower() for f in typst.Fonts(include_system_fonts=True).families()}
# installed faces that no marker-ink key names (checked below), plus Libertinus for `square`, which the table lacks
OUTSIDE = ["Geist", "Montserrat", "Fira Sans", "Chivo", "Hanken Grotesk", "Instrument Sans", "Caladea"]


def _doc(tmp_path: Path, font: str, kind: str) -> tuple[Path, float]:
    """Compile a one-item list; return the PDF and the font's x-height in pt (queried from the same compile)."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "m.typ"
    typ.write_text(
        '#import "lib.typ": *\n#set page(width: 200pt, height: 50pt, margin: 10pt)\n'
        f'#set text(font: "{font}", size: 12pt)\n'
        f'#set list(marker: list-marker("{kind}", black), indent: 0pt, body-indent: 12pt)\n'
        '#context [#metadata(measure(text(top-edge: "x-height", bottom-edge: "baseline", "x")).height.pt()) <xh>]\n'
        "-\n",
        encoding="utf-8")
    pdf = tmp_path / "m.pdf"
    typst.compile(str(typ), output=str(pdf))
    xh = float(typst.query(str(typ), "<xh>", field="value", one=True))
    return pdf, xh


def _ink_box(pdf: Path) -> tuple[float, float] | None:
    """(width, height) in pt of the ink on the page, None when the page is blank."""
    img = pypdfium2.PdfDocument(str(pdf))[0].render(scale=SCALE, grayscale=True).to_pil()
    box = img.point(lambda v: 255 if v < 128 else 0).getbbox()
    return None if box is None else ((box[2] - box[0]) / SCALE, (box[3] - box[1]) / SCALE)


@pytest.mark.typst
def test_square_on_libertinus_draws_ink(tmp_path):
    """The reproduction: Libertinus Serif has no ▪ and no `square` key, and the marker used to vanish."""
    pdf, _ = _doc(tmp_path, "Libertinus Serif", "square")
    assert _ink_box(pdf) is not None, "list-marker drew no ink"


@pytest.mark.typst
@pytest.mark.parametrize("kind", ["dot", "square"])
@pytest.mark.parametrize("font", [f for f in OUTSIDE if f.lower() in INSTALLED])
def test_marker_ink_exists_and_is_sized_to_x_height(tmp_path, font, kind):
    pdf, xh = _doc(tmp_path, font, kind)
    ink = _ink_box(pdf)
    assert ink is not None, f"{font}/{kind}: no ink"
    w, h = ink
    assert 0.3 * xh <= h <= 1.1 * xh and 0.3 * xh <= w <= 1.1 * xh, f"{font}/{kind}: ink {w:.2f}x{h:.2f}pt, x-height {xh:.2f}pt"


def test_enough_fonts_outside_the_table():
    assert sum(f.lower() in INSTALLED for f in OUTSIDE) >= 3


@pytest.mark.typst
@pytest.mark.parametrize("kind", ["dash", "emdash", "dot", "square", "mid", "circle", "bar"])
@pytest.mark.parametrize("font", ["Libertinus Serif", "Geist", "Caladea"])
def test_every_kind_draws_ink_on_every_font(tmp_path, font, kind):
    pdf, _ = _doc(tmp_path, font, kind)
    assert _ink_box(pdf) is not None, f"{font}/{kind}: no ink"
