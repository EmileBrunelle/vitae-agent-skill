"""Column-mode heading marker scan on a REAL default-section document (templates/lib.typ `section`, a mark before each title).

The section emits its <vitae-sec> mark before the block (above-spacing, rule, gap), so the mark sits 1.6-1.8 line heights
above the heading words, past the old "nearest line within 1.5 line heights" reach: the column scan found no title and 0
bands, where the raster alone finds them all. The Liberation faces (tests/fetch_fonts.sh) are the measured ones: the offset is 1.60-1.82 line heights at 9-12 pt; a machine without
them skips (Typst's embedded faces have a taller line box, hence a smaller ratio, under the old reach)."""
import json
import shutil
import statistics
import tempfile
from pathlib import Path

import pytest
import typst
from _paths import ROOT
from PIL import Image
from vitae import fill as measure_fill
from vitae.core.env import pdf_backend
from vitae.verify import layout, page
from vitae.verify import pdf as vpdf

SC = page.FURNITURE_SCALE

SECTIONS = '''
#let section = wd-section(section.with(mark: box(width: 5pt, height: 5pt, fill: rgb("#286983"), baseline: 0pt)))
#let sects(names) = for n in names [
  #section(n)[
    *Role title* #h(1fr) 2020 -- 2024 \\
    Some company, City \\
    #list([Built a thing that served many users and cut latency by thirty percent across the platform.],
          [Led a small team of engineers through a migration of the billing stack without downtime.])
    *Another role* #h(1fr) 2016 -- 2020 \\
    #list([Shipped features weekly and wrote the documentation that new hires still read today.])
  ]
]
'''
SINGLE = '#align(left)[#text(size: 1.8em, weight: "bold")[Jane Doe] \\ Engineer]\n#sects(("Profile","Experience","Education","Skills"))\n'
SIDE = '''#page-frame(layout: "sidebar-left", side-width: 30%, gutter: 0.9cm,
  head: [#text(size: 1.8em, weight: "bold")[Jane Doe] \\ Engineer],
  side: sects(("Contact","Skills")),
  main: sects(("Profile","Experience","Education")))
'''


def _scan(tmp: Path, font: str, size: int, body: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]], float]:
    """(bands of the column scan, bands of the raster alone, smallest mark-to-heading offset in line heights)."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp / f)
    src = ('#import "lib.typ": *\n#set page(paper: "us-letter", margin: 1.8cm)\n'
           f'#set text(font: "{font}", size: {size}pt)\n#set par(leading: 0.55em)\n{SECTIONS}{body}')
    typ, pdf = tmp / "cv.typ", tmp / "cv.pdf"
    typ.write_text(src, encoding="utf-8")
    typst.compile(str(typ), output=str(pdf))
    secs = json.loads(typst.query(str(typ), "<vitae-sec>", field="value"))
    wboxes = vpdf.word_boxes(str(pdf), True)
    assert wboxes
    boxes = [b for b, _ in wboxes[0]]
    png = vpdf.render_pages(str(pdf), tempfile.mkdtemp(dir=tmp), page.FURNITURE_PPI)[0]
    im = Image.open(png).convert("L")
    spans = layout._column_spans(boxes, im.size[0], None)
    cols = [(a, b, [q for q in boxes if a <= (q[0] + q[2]) / 2 * SC < b]) for a, b in spans]
    x0, x1, mine = max((c for c in cols if c[2]), key=lambda c: max(q[2] for q in c[2]) - min(q[0] for q in c[2]))
    paper = max(range(256), key=im.histogram().__getitem__)
    col = Image.new("L", im.size, paper)
    col.paste(im.crop((x0, 0, x1, im.size[1])), (x0, 0))
    cpng = str(tmp / "col.png")
    col.save(cpng)
    _h, white, _ink = measure_fill.bands(cpng)
    med = statistics.median(b - a for a, b in white)
    scan = page.ColumnScan([s["y"] for s in secs], (x0 / SC, x1 / SC), [s["x"] for s in secs])
    offsets = []
    for s in secs:
        first = s["text"].split()[0]
        head = min((b for b, w in wboxes[0] if w == first and abs(b[0] - s["x"]) < 60 and b[1] >= s["y"] - 1), key=lambda b: b[1] - s["y"])
        offsets.append((head[1] - s["y"]) / (head[3] - head[1]))
    return (page.heading_marker_bands(cpng, mine, white, med, scan),
            page.heading_marker_bands(cpng, mine, white, med, page.ColumnScan()), min(offsets))


@pytest.mark.typst
@pytest.mark.parametrize("font", ["Liberation Sans", "Liberation Serif"])
@pytest.mark.parametrize("size", [9, 12])
@pytest.mark.parametrize("body, count", [(SINGLE, 4), (SIDE, 2)], ids=["single", "sidebar"])
def test_default_section_marks_match_their_headings_in_column_mode(tmp_path, font, size, body, count):
    if font.lower() not in {f.lower() for f in typst.Fonts(include_system_fonts=True).families()}:
        pytest.skip(f"{font} is not visible to Typst")
    scanned, alone, offset = _scan(tmp_path, font, size, body)
    assert len(alone) == count
    # The mark sits above its heading words, past the old reach of 1.5 line heights. The unit is the word box's height, which
    # pdfium (no poppler) reports taller than pdftotext: the same layout reads 1.46 there, so the bound is poppler's only.
    if pdf_backend() == "poppler":
        assert offset > 1.5, offset
    assert page.MARKER_TITLE_TOL < offset < page.MARKER_TITLE_BELOW, offset
    assert scanned == alone
