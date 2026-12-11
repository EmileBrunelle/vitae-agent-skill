#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 20pt * rhythm } else { 16.8pt * rhythm }, below: 0pt)[
  #line(length: 46pt, stroke: 3.5pt + accent)
  #v(3pt * rhythm)
  #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#t]
  #v(8pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
