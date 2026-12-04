#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 31pt * rhythm } else { 26pt * rhythm }, below: 0pt)[
  #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#t]
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
