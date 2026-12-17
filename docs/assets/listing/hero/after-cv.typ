// vitae: pages=1 fill=94-96
// VARIATION: v=4 seed=5fe209acf3b1 accent-role=text boundary=rule-inline meta-style=italic languages-form=inline skills-form=inline-label heading-face=P052 contact-style=icons date-place=meta body-face=PT_Sans accent-hue=teal:177 bullet=square bullet-ink=accent heading-class=classic-serif header-style=centered date-style=bold-muted heading-weight=regular name-weight=bold name-case=as-is specline=plain
// FAMILY: bold-display — geometric display, heavy weight contrast
// ---------- Shared mechanics (templates/lib.typ) ----------
// Devices below stay this family's own; only the verified MECHANICS come from
// the lib (entry emission order, extraction-safe skills row, unbreakable
// mark+value box, platform marks, generic icon sets).
#import "lib.typ": *
// vertical rhythm: 1.000 as designed; a tuner stretches every pt gap through it
#let rhythm = 0.919
#let accent = rgb("#214a48")    // hue A — the name, and nothing else
#let accent2 = rgb("#3e2325")   // hue B — heading underlines, markers, icons
// DUOTONE family (core.md § Duotone): the pair is validated together
// (complementary) — never mix hue A of one row with hue B of another.
// Coordinated palette: two accents + derived roles.
// soft = same hue lightened, for decorative hairlines only (never text).
// ink  = metadata gray biased 15% toward the accent hue (a pure neutral gray
//        next to a warm accent reads as a mismatch). dark = body ink, 8% biased.
#let soft = rgb("#aea5a5")
#let ink = rgb("#565c5c")
#let muted = ink
#let dark = rgb("#1a1d1d")
#set-accent-role("text", accent: accent)
#set-boundary("rule-inline")
#set-meta-style("italic")
#set-contact-style("icons")
#set-date-place("meta")
#set-date-style(weight: "bold", style: "normal", ink: "muted")
#let heading-weight = "regular"
#let name-weight = "bold"
#let name-case(it) = it
#let specline-st = it => text(weight: "regular", it)
#let bodyf = ("Adwaita Sans", "Noto Sans")
#let dispf = ("URW Gothic", "Space Grotesk", "Noto Sans")
#let dispf = ("P052", "C059", "Libertinus Serif", ..dispf)
#let bodyf = ("PT Sans", "Cantarell", "Fira Sans", ..bodyf)

// Solid icon style: filled, angular — matches this family's heavy register.
#let ic-col = accent2
#let ic = icons-solid(ic-col)
#let mk = marks(ic-col, kit: "bootstrap")
#let ic = gate-icons(ic, mk)   // drawn icons follow marks' all-or-nothing

#set page(paper: "a4", margin: (x: 1.5cm, top: 1.2cm, bottom: 1.2cm))
#set page(..wd-page) if workday
// opt-in accent band (pick_design.py --band flips this): a text-free strip in the
// left margin, drawn in the page background (lib.typ accent-band)
#let band = false
#set page(background: accent-band(accent)) if band
// PDF/UA-1 needs a document title: the person's name. Fill it once here; the header below reuses it.
#let doc-name = "Orlaith Brennan"
#set document(title: doc-name, author: doc-name)
#set text(font: bodyf, size: 11pt, lang: "en", region: "ie", fill: dark, hyphenate: false)
#set par(justify: false, leading: 0.671em, spacing: 0.832em)

// device: oversized dark title over a heavy accent underline as wide as the title
#let lib-section = section   // lib.typ: placement, case, hang, rhythm, axes; this family has no own device (rule on the title line)
#let section(t, body, airy: false, boundary: auto, heading-case: "normal", heading-place: "above") = {
  lib-section(t, body,
    above: if airy { 21.5pt } else { 14pt }, below: 6pt, stroke: 0.5pt + soft, rhythm: rhythm, accent: accent2,
    title-st: it => text(font: dispf, size: 13pt, weight: heading-weight, fill: dark, upper(it)),
    boundary: boundary, heading-case: heading-case, heading-place: heading-place)
}

#let job(role, org, dates, note, expected: false) = entry(role, org, dates, note, expected: expected,
  date-st: it => text(size: 9pt, fill: muted, weight: "bold", it),
  note-st: it => text(fill: muted, it), rhythm: rhythm)

// skills: bold label, wide gap, items — no separator punctuation at all
#let skill(cat, items) = srow(box[#text(weight: "bold")[#cat]#h(12pt)], items)

#set list(marker: list-marker("square", accent2, bold: true), indent: 10pt,
  spacing: 0.832em, body-indent: 6pt)
#show: set-bullet.with("square", ink: "accent", accent: accent2)

// header: centered
#header-frame(style: "centered")[
  #text(font: dispf, size: 29pt, weight: name-weight, fill: accent)[#name-case(doc-name)]
  #v(0pt)
  #text(size: 11pt, weight: "medium")[QC Microbiology Analyst — BSc (Hons) Biosciences]
  #v(2pt * rhythm)
  #text(font: dispf, size: 8.5pt, weight: "bold", fill: accent2)[#specline(
    ("Environmental monitoring", "Endotoxin (LAL)", "Bioburden", "Sterility testing", "GMP/GDP", "LIMS"),
    st: specline-st,
    sep: [ #box(width: 3pt, height: 3pt, fill: accent2) ])]
  #v(1pt * rhythm)
  #text(size: 9pt, fill: muted)[
    #contact-rows(2)#contact(ic.pin)[Cork, Ireland] #contact-sep(9pt) #contact(ic.tel)[#link("tel:+353865550173")[+353 86 555 0173]]
    #contact-sep(9pt) #contact(mk.mail)[#link("mailto:orlaith.brennan@example.com")[orlaith.brennan\@example.com]] \
    #contact(mk.li)[#link("https://linkedin.com/in/example-obrennan")[linkedin.com/in/example-obrennan]]
  ]
]

#let section = wd-section(section)

#section("Profile", summary: true)[
QC microbiology analyst with 3 years in biopharmaceutical manufacturing: cleanroom environmental monitoring and endotoxin and bioburden testing under GMP.
]

#section("Education")[
#job("BSc (Hons) Biosciences", "University College Cork", "2018 – 2022",
  "Cork, Ireland")
- Final-year project: Pseudomonas biofilms on stainless steel under disinfectant rotation.
]

#section("Experience")[
#job("QC Microbiology Analyst", "Corrib Biologics Ltd", "Jan 2023 – Present",
  "Little Island, Cork · biopharmaceutical drug-substance manufacturing site")
- Monitor 4 Grade B and C cleanroom suites.
- Sample with settle plates, contact plates and active air sampling.
- Handle about 120 routine environmental samples per week.
- Test in-process and water-for-injection samples for bacterial endotoxin (LAL) and bioburden.
- Release results within the 48-hour turnaround target.
- Investigated 15 environmental action-level excursions with QA.
- Wrote the microbiology section of each deviation report and the trend summary.
- Supported 1 HPRA GMP inspection by retrieving environmental monitoring records.
- Moved the monthly trend report to an Excel template, cutting its preparation from 2 days to 1.
- Trained 3 new analysts on aseptic technique and LIMS sample entry.

#job("Industrial Placement, Microbiology Laboratory", "Lakeland Medical Devices Ltd", "Jul 2020 – Feb 2021",
  "Carrigtwohill, Cork · 8-month placement · medical-device manufacturer")
- Carried out bioburden and sterility testing on 200+ sterilised device lots under supervision.
- Maintained the microbial identification log and updated 12 SOPs to the current revision.
- Supported validation of a new cleanroom monitoring schedule, plating 6 weeks of baseline samples.
- Presented the baseline sampling results to the QA team at the end of the placement.
]

#section("Training & Certifications")[
#job("GMP annual refresher", "Corrib Biologics Ltd", "2025", "Cork, Ireland")
#job("Contamination control short course", "Corrib Biologics Ltd", "2024", "Cork, Ireland")
#job("Aseptic gowning qualification", "Corrib Biologics Ltd", "2023", "Cork, Ireland · requalified every 6 months")
]

#section("Laboratory Techniques")[
#skills((
  ("Environmental monitoring", "settle plates, contact plates, active air sampling, trend reporting"),
  ("Compendial and rapid testing", "bacterial endotoxin (LAL), bioburden, sterility testing, microbial identification"),
  ("Quality systems", "GMP/GDP documentation, deviation reports, LIMS"),
  ("Data tools", "Excel trending, Minitab (control charts)"),
    ("Languages", languages((("English", "Native"), ("Irish", "Leaving Cert. level")), form: "inline")),
), form: "inline-label")
]

#section("Interests")[
Coach, under-12 camogie team, local GAA club
]
