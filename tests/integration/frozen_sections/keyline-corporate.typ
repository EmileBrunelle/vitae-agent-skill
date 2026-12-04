#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 20.5pt * rhythm } else { 16.5pt * rhythm }, below: 0pt)[
  #block(above: 0pt, below: 5pt * rhythm)[#line(length: 100%, stroke: 0.6pt + soft)]
  #box(inset: (left: 11pt), stroke: (left: 4pt + accent))[
    #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#t]
  ]
  #v(11.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
