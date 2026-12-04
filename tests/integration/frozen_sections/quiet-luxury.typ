#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 31pt * rhythm } else { 26pt * rhythm }, below: 0pt)[
  #text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#t]
  #h(7pt)
  #box(baseline: -3pt, line(length: 34pt, stroke: 2pt + accent))
  #v(9pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
