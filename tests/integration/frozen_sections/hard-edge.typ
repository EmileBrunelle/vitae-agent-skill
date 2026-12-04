#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 26.5pt * rhythm } else { 21.5pt * rhythm }, below: 0pt)[
  #box(fill: dark, inset: (x: 6pt, y: 2.5pt),
    text(font: dispf, size: 12.1pt, weight: "bold", fill: white)[#upper(t)])
  #v(12.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
