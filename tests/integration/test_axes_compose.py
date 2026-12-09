"""Integration probe: the opt-in axes of the v3 branches (page frame, margins, family section boundary + heading case,
entry date-place gutter + entry-order, accent-role, skills / languages tables) composed in ONE CV. It compiles, reports
every axis through `typst query <vitae-axis>`, and passes verify's mechanical gates; the only FAILs allowed are the
step-7 review ones (the adversarial review the agent does by hand, which a script run cannot satisfy)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from harness import ROOT, pdf_tool

pytestmark = pytest.mark.skipif(not (shutil.which("typst") and pdf_tool("pdftotext") and pdf_tool("pdftoppm")),
                                reason="typst CLI + poppler needed")

EXPECTED_AXES = {
    ("layout", "sidebar-left"), ("margins", "asym"), ("boundary", "band"), ("heading-case", "upper"),
    ("date-place", "gutter"), ("entry-order", "org-first"), ("accent-role", "text"),
    ("skills-form", "table"), ("languages-form", "table"),
}

CV = r'''#import "lib.typ": *
#let accent = rgb("#33475b")
#let lib-section = section
// a family-style wrapper: delegates to the lib section, keeps its own device, exposes the opt-in axes
#let section = wd-section((t, body, boundary: "family", heading-case: "normal") => lib-section(t, body, above: 16.5pt, below: 8pt,
  accent: accent, title-st: it => text(weight: "bold", size: 12pt, it), boundary: boundary, heading-case: heading-case,
  device: (title, acc, h) => box(inset: (left: 8pt), stroke: (left: 3pt + acc), text(weight: "bold", size: 12pt, fill: acc, title))))
#set page(paper: "us-letter", margin: page-margins("asym"))
#set document(title: "Alex Tremblay", author: "Alex Tremblay")
#set text(font: ("Liberation Sans",), size: 10pt, lang: "en")
#set par(justify: false, leading: 0.55em, spacing: 0.62em)
#set list(marker: list-marker("dash", accent), indent: 8pt, body-indent: 5pt)
#set-accent-role("text", accent: accent)
#let job(role, org, dates, note, ..b) = entry(role, org, dates, note, date-place: "gutter", entry-order: "org-first",
  sep: [ · ], gutter-width: 2.4cm, ..b)

#page-frame(layout: "sidebar-left", side-width: 32%, gutter: 0.8cm, margins: "asym",
  head: [#text(size: 22pt, weight: "bold")[Alex Tremblay] \ Backend developer],
  side: [
    #section("Skills", boundary: "band", heading-case: "upper")[
      #skills((("Backend", ("Python", "Go", "SQL")), ("Cloud", ("AWS", "Docker", "Terraform")),
               ("Tools", ("Git", "Linux", "CI"))), form: "table")
    ]
    #section("Languages", boundary: "band", heading-case: "upper")[
      #languages((("English", "Native"), ("French", "Fluent")), form: "table")
    ]
  ],
  main: [
    #section("Experience", boundary: "band", heading-case: "upper")[
      #job("Backend Developer", "Acme Corp", "2019 – 2023", "Montreal", body: list[Built a billing service][Cut latency 40%])
      #job("Software Developer", "Globex", "2016 – 2019", "Toronto", body: list[Shipped an importer][Mentored two juniors])
    ]
    #section("Education", boundary: "band", heading-case: "upper")[
      #job("BSc Computer Science", "Example University", "2012 – 2016", "Montreal")
    ]
  ])
'''


def test_axes_compose_in_one_cv(tmp_path: Path) -> None:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    src = tmp_path / "cv.typ"
    src.write_text(CV, encoding="utf-8")
    q = subprocess.run(["typst", "query", str(src), "<vitae-axis>", "--field", "value"], capture_output=True, text=True,
                       check=False)
    assert q.returncode == 0, q.stderr
    seen = {(d["axis"], d["value"]) for d in json.loads(q.stdout)}
    assert EXPECTED_AXES <= seen, f"missing axes: {sorted(EXPECTED_AXES - seen)}"

    v = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "verify.py"), str(src), "1", "0", "100"], cwd=ROOT, capture_output=True, text=True, check=False, timeout=300)
    out = v.stdout + v.stderr
    fails = [ln for ln in out.splitlines() if ln.startswith("FAIL")]
    review = [ln for ln in fails if "step 7" in ln.lower() or "review" in ln.lower()]
    ro = [ln for ln in fails if ln.startswith("FAIL  reading order:")]
    # a text sidebar is not offered any more: the reading-order gate must FAIL this CV (a free regression test of the gate)
    assert ro, "the sidebar-left CV must FAIL the reading-order gate:\n" + out[-3000:]
    other = [ln for ln in fails if ln not in review and ln not in ro]
    assert not other, "mechanical gate FAIL:\n" + "\n".join(other) + "\n--- output ---\n" + out[-3000:]
