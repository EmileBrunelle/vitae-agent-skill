#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 27pt * rhythm } else { 22pt * rhythm }, below: 0pt)[
  #clause.step()
  #sub.update(1)   // display() reads the value BEFORE this row’s step, so 1-based
  // Workday copy (references/workday.md): the parser copy prints no section number (it came out as a lone "2" line)
  #let num = if workday { none } else { text(size: 12.5pt, weight: "bold", fill: accent, number-type: "lining",
    number-width: "tabular")[#context clause.display()] }
  #let ttl = text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#t]
  #if section-rule == "inline" [
    #grid(columns: (20pt, auto, 1fr), column-gutter: 0pt, align: (left + bottom, left + bottom, left + horizon),
      num, ttl, pad(left: 8pt, move(dy: 0.7pt, line(length: 100%, stroke: 1pt + accent))))
    #v(14pt * rhythm)
  ] else if section-rule == "under" [
    #grid(columns: (20pt, 1fr), column-gutter: 0pt, align: (left + bottom, left + bottom), num, ttl)
    #v(3pt * rhythm)
    #block(above: 0pt, below: 0pt)[#line(length: 100%, stroke: 1pt + accent)]
    #v(11pt * rhythm)
  ] else if section-rule == "under-short" [
    #box(stroke: (bottom: 1.5pt + accent), inset: (bottom: 3pt, right: 6pt))[#grid(columns: (20pt, auto), column-gutter: 0pt, align: (left + bottom, left + bottom), num, ttl)]
    #v(10.98pt * rhythm)
  ] else [
    #grid(columns: (20pt, 1fr), column-gutter: 0pt, align: (left + bottom, left + bottom), num, ttl)
    #v(14pt * rhythm)
  ]
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
