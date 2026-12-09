#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 27pt * rhythm } else { 22pt * rhythm }, below: 0pt)[
  #if workday [
    // parse copy: title ABOVE the body, so the extraction order stays heading → body
    #text(size: 12.7pt, weight: "bold", fill: accent)[#t]
    #v(3pt * rhythm)
    #body
  ] else [
  // the title above its content; a short accent rule in the left index margin beside it (a vector, no text)
  #place(left + top, dx: -(MW + MG), dy: 6pt, box(width: MW, line(length: 100%, stroke: 1pt + accent)))
  #text(size: 12.7pt, weight: "bold", fill: accent)[#t]
  #v(3pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
  ]
]
