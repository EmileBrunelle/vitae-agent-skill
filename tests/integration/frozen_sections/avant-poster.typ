#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 23.5pt * rhythm } else { 18.5pt * rhythm }, below: 0pt)[
  #box(width: 100%, height: 13pt)[
    #place(horizon + left, dx: -mx,
      rect(width: mx + 30pt, height: 5pt, fill: accent))
    #place(horizon + left, dx: 38pt,
      text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#upper(t)])
  ]
  #v(10pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
