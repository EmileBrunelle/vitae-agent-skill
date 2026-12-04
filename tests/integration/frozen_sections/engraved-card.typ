#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 20pt * rhythm } else { 15pt * rhythm }, below: 0pt)[
  // Two separate `align(center)` blocks, not one containing both: inside a
  // single centred block the mark and the title end up centred on their own
  // line boxes and drift apart on short titles (verified — "Languages" landed
  // 150px off the optical centre).
  // 4.4pt inside a 5pt box: `rotate` defaults to `reflow: false`, so the
  // diamond's 6.2pt diagonal overflows the box VISUALLY and costs zero
  // layout. At 3.5pt the mark read as a speck of dust (decorative confetti,
  // draw-rules.md § Anti-AI-slop); at 4.4pt it reads as a lozenge and still stays a mark.
  #align(center, box(width: 5pt, height: 5pt,
    rotate(45deg, rect(width: 4.4pt, height: 4.4pt, fill: accent))))
  #v(2pt * rhythm)
  #align(center, text(font: dispf, size: 12.1pt, weight: "semibold", fill: dark)[#t])
  #v(11pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
