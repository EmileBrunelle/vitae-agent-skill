#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 21.5pt * rhythm } else { 17.5pt * rhythm }, below: 0pt)[
  #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#upper(t)]#box(width: 8pt)#box(width: 1fr, height: 0pt, baseline: -3.9pt, line(length: 100%, stroke: 2.5pt + accent2))
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
