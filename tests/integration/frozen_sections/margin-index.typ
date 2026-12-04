#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 36pt * rhythm } else { 31pt * rhythm }, below: 0pt)[
  #if workday [
    // parse copy: title ABOVE the body, so the extraction order stays heading → body
    // (a margin column wraps the title and is read before the header contacts)
    #text(size: 10.5pt, weight: "bold", fill: accent)[#t]
    #v(3pt * rhythm)
    #body
  ] else [
  #grid(columns: (2.5cm, 1fr), column-gutter: 12pt, align: (right + top, left + top),
    [#line(length: 100%, stroke: 1pt + accent)
     #v(3pt * rhythm)
     #text(size: 10.5pt, weight: "bold", fill: accent)[#t]],
    body,
  )
  ]
]
