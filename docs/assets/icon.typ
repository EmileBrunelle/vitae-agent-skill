// vitae square icon. Build from the repo root:
//   typst compile --format svg docs/assets/icon.typ docs/assets/icon.svg   (registries that take a logo)
//   typst compile --format png --ppi 144 docs/assets/icon.typ skills/vitae/assets/icon.png   (plugin manifests, 1024 px)
#set page(width: 512pt, height: 512pt, margin: 0pt, fill: rgb("#1E2A38"))
#place(center + horizon, dy: -78pt,
  text(font: "Libertinus Serif", size: 470pt, fill: rgb("#F6F1E7"))[v])
#place(left + top, dx: 106pt, dy: 372pt,
  rect(width: 300pt, height: 16pt, fill: rgb("#D9824B"), radius: 2pt))
