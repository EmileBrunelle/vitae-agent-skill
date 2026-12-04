#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 19.5pt * rhythm } else { 14.5pt * rhythm }, below: 0pt)[
  #line(length: 100%, stroke: 2.5pt + accent)
  #v(4pt * rhythm)
  #text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#t]
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
