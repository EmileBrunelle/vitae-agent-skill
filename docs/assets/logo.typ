// vitae wordmark for the README. Build from the repo root:
//   typst compile --format svg docs/assets/logo.typ docs/assets/logo.svg
#set page(width: 640pt, height: 200pt, margin: 0pt, fill: rgb("#1E2A38"))
#place(center + horizon, dy: -14pt,
  text(font: "Libertinus Serif", size: 132pt, fill: rgb("#F6F1E7"), tracking: 2pt)[vitae])
#place(center + top, dy: 150pt,
  rect(width: 300pt, height: 6pt, fill: rgb("#D9824B"), radius: 1pt))
