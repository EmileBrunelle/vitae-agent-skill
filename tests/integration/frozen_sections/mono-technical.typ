#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 32pt * rhythm } else { 27pt * rhythm }, below: 0pt)[
  #box(width: 8pt, height: 8pt, fill: accent, baseline: 0pt)
  #box(width: 3pt, height: 8pt, fill: accent2, baseline: 0pt)
  #h(5pt)
  #text(font: dispf, size: 12.3pt, weight: "bold", fill: dark)[#t]
  #v(10pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
