// vitae: pages=1 fill=70-99
// FAMILY: bespoke
// vitae template — fill the data, keep the system.
// Design rules: references/design/core.md · ATS rules: references/ats.md
// Verify after EVERY edit: python3 scripts/verify.py cv.typ 1 94 96

// ---------- Shared mechanics (templates/lib.typ) ----------
// The verified MECHANICS live in lib.typ and are imported, never re-typed:
// the entry emission order that keeps a date from floating to the end of the
// extraction, the one-paragraph skills row, the unbreakable mark+value box,
// the platform marks as inline SVG, the single-ROW alignment grid, the palette
// derivation. Each one is a verified answer to a trap in references/ats.md, and
// re-implementing one per CV is how a fixed trap comes back.
//
// The DEVICES below — the heading device, the header composition, the skills
// shape, the accent role — are deliberately NOT in the lib: they belong to the
// design FAMILY the recipe draws (references/design/families/<family>.md).
// What this template ships is a placeholder that belongs to no family, and
// shipping it as-is is the defect the whole system exists to prevent.
//
// HAND-OFF IS TWO FILES: this .typ and lib.typ beside it. Typst has no bundler.
#import "lib.typ": *
// vertical rhythm: 1.000 as designed; a tuner stretches every pt gap through it
#let rhythm = 1.000

// ---------- Tokens ----------
#let accent = rgb("#1f5f6b")        // one accent, ≥4.5:1 on white, survives B&W
// The harmonised mini-palette: an accent never travels alone, and the grays are
// biased toward its hue (a pure neutral gray beside a warm accent reads as a
// mismatch). `soft` is decorative only — never set text in it.
#let pal = derive(accent)
#let soft = pal.soft
#let muted = pal.ink
#let dark = pal.dark

#let ic-col = muted        // the family decides this colour (fonts-colour-icons.md)
#let mk = marks(ic-col)    // email · LinkedIn · GitHub · site; any listed mark may replace the site's (fonts-colour-icons.md)

// Paper: "us-letter" (Canada/USA) or "a4" (most of the rest) — see regional.md
#set page(paper: "us-letter", margin: (x: 1.5cm, top: 1.2cm, bottom: 1.2cm))
#set page(..wd-page) if workday
// lang drives hyphenation/smart quotes: "en", "fr", "de"…
// PDF/UA-1 needs a document title: the person's name. Fill it once here; the header below reuses it.
#let doc-name = "Noémie Bergeron-Lavoie"
#set document(title: doc-name, author: doc-name)
#set text(font: ("Carlito", "Noto Sans", "Liberation Sans"), size: 10.5pt,
  lang: "en", fill: dark, hyphenate: false)
// Primary fill-tuning knobs ↓ (±0.01-0.03em steps)
#set par(justify: false, leading: 0.573em, spacing: 0.743em)

// ---------- Primitives ----------
// One unbreakable block per section: never split across pages (lib.typ's `section`).
// The rule sits ON the title's line (rule: "inline", the default of core.md § Where the section rule sits); `--tune`
// moves it above the title when the page is thin. `airy: true` = roomier rhythm for sparse pages of a multi-page version.
#let lib-section = section
#let section(t, body, airy: false, boundary: auto, heading-case: "normal", heading-place: "above") = lib-section(t, body,
  rule: "inline", above: if airy { 19pt } else { 16pt }, below: 5pt, rhythm: rhythm, accent: accent,
  stroke: 0.7pt + luma(180),   // single thin hairline
  mark: box(width: 4pt, height: 9pt, fill: accent),   // accent tick (vector: emits no text)
  title-st: it => text(font: ("Montserrat", "Noto Sans", "Liberation Sans"), size: 12.5pt, weight: "bold", fill: accent, upper(it)),
  boundary: boundary, heading-case: heading-case, heading-place: heading-place)

// Bold role + bold muted dates right; accent org + muted descriptor below.
// The MECHANIC (grid, emission order role -> date -> org line, sticky) is
// lib.typ's `entry`; the styling passed in is what a family owns. Whether the
// organization, the dates or neither carries the accent is the family's call.
// EDUCATION USES THIS SAME HELPER — one date convention per document.
#let job(role, org, dates, note, expected: false) = entry(role, org, dates, note, expected: expected,
  org-st: it => text(fill: accent, weight: "semibold", it),
  date-st: it => text(size: 9pt, fill: muted, weight: "bold", it),
  note-st: it => text(fill: muted, it),
  below: 4pt, rhythm: rhythm)

// Linear skill line — NEVER a data grid (ATS extracts grids column-by-column).
// French: use [#cat~:] for the non-breaking space before the colon.
// Markup (*bold*, #box) inside items only works if you pass [content],
// e.g. #skill("[Category]", [\[item\], *\[item\]*]) — a "string" renders it literally.
#let skill(cat, items) = srow(text(weight: "semibold")[#cat:], items)

#set list(marker: list-marker("dash", accent, bold: true), indent: 10pt,
  spacing: 0.743em, body-indent: 6pt)

// ---------- Header ----------
#align(center)[
  #text(font: ("Montserrat", "Noto Sans", "Liberation Sans"),
    size: 23pt, weight: "bold")[#doc-name]
  #v(-2pt)
  #text(size: 11pt, fill: accent, weight: "medium")[Medical Laboratory Technologist — DEC in Medical Laboratory Technology]
  #v(-4pt)
  #text(size: 9.5pt, fill: muted)[
    #contact(none)[Sherbrooke, Québec]
    #contact-sep(5pt, mid: drawn-marker("dot", auto)) #contact(none)[#link("tel:+18195550142")[(819) 555-0142]]
    #contact-sep(5pt, mid: drawn-marker("dot", auto)) #contact-rows(2)#contact(mk.mail)[#link("mailto:noemie.bergeron-lavoie@example.com")[noemie.bergeron-lavoie\@example.com]]
  ]
]

#let section = wd-section(section)

#section("Profile", summary: true)[
Medical laboratory technologist with 7 years in hospital laboratories, 4 of them in hematology and transfusion medicine. Member of the Ordre professionnel des technologistes médicaux du Québec (OPTMQ). Runs a 3-analyzer hematology bench and takes part in method validations.
]

#section("Laboratory Experience")[

#job("Medical Laboratory Technologist, Hematology and Transfusion", "CIUSSS de l'Estrie (fictional)", "Sep 2020 – present",
  "Sherbrooke, Québec · hospital laboratory, 24/7 · full time")
- Runs complete blood counts and coagulation tests on 3 analyzers, about 250 samples per day shift.
- Performs ABO/Rh typing, antibody screens and crossmatches for the transfusion service.
- Took part in the validation of a new coagulation analyzer (precision and correlation studies).
- Performs daily quality control and corrective actions; reviews Levey-Jennings charts weekly.
- Trained 4 new technologists on the hematology bench.

#job("Medical Laboratory Technologist, Biochemistry", "Centre hospitalier Hôtel-Dieu de Granby (fictional)", "Jun 2019 – Aug 2020",
  "Granby, Québec · hospital laboratory · full time")
- Ran routine chemistry and immunoassay panels on 2 analyzers, about 180 samples per shift.
- Handled urgent emergency department requests under a 60-minute turnaround target.
- Maintained analyzers: calibration, reagent changes and scheduled maintenance logs.
]

#section("Other Experience")[
#job("Laboratory Assistant (part-time)", "Clinique de prélèvements Estrie (fictional)", "May 2017 – Aug 2018",
  "Sherbrooke, Québec · during studies")
- Prepared and labelled specimens for transport to the hospital laboratory.
- Entered requisitions in the laboratory information system.
]

#section("Education")[
#job("DEC in Medical Laboratory Technology", "Cégep de Sherbrooke (fictional)", "2016 – 2019",
  "Sherbrooke, Québec · member of the OPTMQ since 2019")
]

#section("Technical Skills")[
#skill("Hematology", "complete blood count, coagulation, blood smear review, manual differential")
#skill("Transfusion", "ABO/Rh typing, antibody screening, crossmatch")
#skill("Quality", "internal quality control, Levey-Jennings charts, method validation, corrective actions")
#skill("Systems", "laboratory information system (LIS), Excel")
]

#section("Languages")[
French (native) #h(8pt)#drawn-marker("dot", accent)#h(8pt) English (working proficiency)
]
