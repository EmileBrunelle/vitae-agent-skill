#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 19pt * rhythm } else { 14pt * rhythm }, below: 0pt)[
  #block(width: 100%, fill: accent, inset: (x: 6pt, y: 2.5pt))[
    #text(font: dispf, size: 12.1pt, weight: "bold", fill: white)[#upper(t)]
  ]
  #v(8.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
