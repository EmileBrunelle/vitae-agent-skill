#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 21.5pt * rhythm } else { 16.5pt * rhythm }, below: 0pt)[
  #box(inset: (bottom: 3pt), stroke: (bottom: 2.5pt + accent2))[
    #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#upper(t)]
  ]
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
