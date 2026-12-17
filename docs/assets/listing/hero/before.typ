// "Before" side of the README hero: a deliberately ordinary, Word-style two-column
// résumé (shaded sidebar, skill bars, default margins) for the fictional Orlaith Brennan.
#let side = rgb("#dce6f2")
// the shaded sidebar runs the full page height, as in a Word sidebar template
#set page(paper: "a4", margin: (x: 1.5cm, y: 1.5cm),
  background: if sys.inputs.at("sidebar", default: "1") == "0" { none } else { place(top + left, rect(width: 1.5cm + 5.4cm, height: 100%, fill: side, stroke: none)) })
#set text(font: "Liberation Sans", size: 10.5pt)
#set par(leading: 0.6em)
#let navy = rgb("#1f3864")
#let bar(p) = box(width: 100%, height: 6pt, fill: white, stroke: 0.5pt + navy)[#box(width: p * 100%, height: 100%, fill: navy)]
#let sec(t) = block(above: 1em, below: 0.4em, text(fill: navy, weight: "bold", size: 12pt, upper(t)) + v(-0.55em) + line(length: 100%, stroke: 1pt + navy))
#let job(title, org, dates, ..items) = block(below: 0.9em)[
  #text(weight: "bold")[#title] #h(1fr) #text(style: "italic")[#dates] \
  #text(style: "italic")[#org]
  #list(..items.pos())
]
#table(columns: (5.4cm, 1fr), stroke: none, inset: 0pt, column-gutter: 0pt,
  table.cell(inset: 0.4cm)[
    #align(center)[#text(size: 20pt, weight: "bold", fill: navy)[Orlaith Brennan]]
    #v(0.6em)
    #text(weight: "bold", fill: navy)[CONTACT]
    #line(length: 100%, stroke: 0.5pt + navy)
    #text(size: 9pt)[
    Cork, Ireland \
    +353 86 555 0173 \
    orlaith.brennan\@example.com \
    linkedin.com/in/example-obrennan
    ]
    #v(0.8em)
    #text(weight: "bold", fill: navy)[SKILLS]
    #line(length: 100%, stroke: 0.5pt + navy)
    Environmental monitoring #bar(0.9)
    Endotoxin (LAL) #bar(0.85)
    Bioburden testing #bar(0.85)
    Sterility testing #bar(0.7)
    GMP/GDP documentation #bar(0.8)
    LIMS #bar(0.75)
    Excel / Minitab #bar(0.65)
    #v(0.8em)
    #text(weight: "bold", fill: navy)[LANGUAGES]
    #line(length: 100%, stroke: 0.5pt + navy)
    English #bar(1.0)
    Irish #bar(0.5)
    #v(0.8em)
    #text(weight: "bold", fill: navy)[INTERESTS]
    #line(length: 100%, stroke: 0.5pt + navy)
    Coach, under-12 camogie team, local GAA club
  ],
  pad(left: 0.6cm)[
    #text(size: 13pt, fill: navy, weight: "bold")[QC Microbiology Analyst]
    #sec("Summary")
    QC microbiology analyst with 3 years in biopharmaceutical manufacturing (2 years at a drug-substance site plus an 8-month placement), cleanroom environmental monitoring and endotoxin and bioburden testing under GMP. Works with QA on deviation investigations.
    #sec("Experience")
    #job("QC Microbiology Analyst", "Corrib Biologics Ltd, Little Island, Cork", "Jan 2023 – Present",
      [Perform routine environmental monitoring (settle plates, contact plates, active air sampling) across 4 Grade B and Grade C cleanroom suites, about 120 samples per week.],
      [Run bacterial endotoxin (LAL) and bioburden testing on in-process and water-for-injection samples, releasing results within the 48-hour turnaround target.],
      [Investigated 15 environmental action-level excursions with QA, writing the microbiology section of each deviation report and the trend summary.],
      [Supported 1 HPRA GMP inspection by retrieving environmental monitoring records for the cleanroom suites.],
      [Moved the monthly environmental trend report to an Excel template, cutting its preparation from 2 days to 1.],
      [Trained 3 new analysts on aseptic technique and LIMS sample entry.])
    #job("Industrial Placement, Microbiology Laboratory", "Lakeland Medical Devices Ltd, Carrigtwohill, Cork", "Jul 2020 – Feb 2021",
      [Carried out bioburden and sterility testing on 200+ sterilised device lots under supervision.],
      [Maintained the laboratory's microbial identification log and updated 12 standard operating procedures to the current revision.],
      [Supported the validation of a new cleanroom monitoring schedule by collecting and plating 6 weeks of baseline samples.],
      [Presented the baseline sampling results to the QA team at the end of the placement.])
    #sec("Education")
    #text(weight: "bold")[BSc (Hons) Biosciences] #h(1fr) #text(style: "italic")[2018 – 2022] \
    #text(style: "italic")[University College Cork] \
    Upper Second Class Honours (2:1). Relevant modules: Medical Microbiology, Pharmaceutical Microbiology, Biostatistics.
    #sec("Training & Certifications")
    - GMP annual refresher (2025)
    - Contamination control short course (2024)
    - Aseptic gowning qualification (2023; requalified every 6 months)
  ])
