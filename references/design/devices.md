# Heading and header devices

Portable Typst for every value `scripts/vary.py` draws on the `heading` and `header` axes. Paste the snippet IN PLACE OF the family's own `#let section(t, body, airy: false) = ...` definition (heading; the `section.with(...)` snippets build on lib's `section`, which the family's own definition would shadow, so delete it) or header block (header). Every snippet uses only names each `cv.typ` preamble defines: `accent`, `dark`, `soft`, `ink`, `dispf`, `rhythm` (plus `doc-name` and lib's `contact`, `contact-sep`, `contact-rows`, `masthead`, `header-two-row`). Heading snippets define `section(t, body, airy: false)`, the signature `wd-section` and the rest of the file expect. Each was compiled in a real CV and passes the separation and proximity gates (`tests/integration/test_devices_catalogue.py`). The device, not the numbers, is the contract: change sizes, weights and colour jobs freely, keep the boundary mark.

Header snippets take `hd-title` (the title line, content) and `hd-contact` (the contact line: `#contact(..)[..]` items joined by `contact-sep`). Move the cv's existing title and contact content into those two `#let`s. Contact marks stay a free choice (`mk.*`, `ic.*` or `none`).

Compatibility: `tick` and `lozenge` are centred devices, draw them under a `centred` header; `band` never under `masthead` (two bands stacked); a `centred` header takes `tick`, `lozenge`, `rule-above`, `kicker` or `underline`. Conservative markets: no `slab`, `band`, `masthead`.

## Headings

## heading-keyline

Hairline across the page, then the title with a thick accent bar on its left (keyline-corporate).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 20.5pt * rhythm } else { 16.5pt * rhythm }, below: 0pt)[
  #block(above: 0pt, below: 5pt * rhythm)[#line(length: 100%, stroke: 0.6pt + soft)]
  #box(inset: (left: 11pt), stroke: (left: 4pt + accent))[
    #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#t]
  ]
  #v(11.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-underline

Uppercase title with a heavy rule under its own width only (bold-display).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 21.5pt * rhythm } else { 16.5pt * rhythm }, below: 0pt)[
  #box(inset: (bottom: 3pt), stroke: (bottom: 2.5pt + accent))[
    #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#upper(t)]
  ]
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-slab

Uppercase white title knocked out of a solid dark slab as wide as the text (hard-edge).

```typ
#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 26.5pt * rhythm } else { 21.5pt * rhythm }, below: 0pt)[
  #box(fill: dark, inset: (x: 6pt, y: 2.5pt),
    text(font: dispf, size: 12.1pt, weight: "bold", fill: white)[#upper(t)])
  #v(12.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-band

Full-width accent band, white uppercase title inside (color-band).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 19pt * rhythm } else { 14pt * rhythm }, below: 0pt)[
  #block(width: 100%, fill: accent, inset: (x: 6pt, y: 2.5pt))[
    #text(font: dispf, size: 12.1pt, weight: "bold", fill: white)[#upper(t)]
  ]
  #v(8.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-kicker

Short thick accent dash above the title (editorial-serif).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 20pt * rhythm } else { 15pt * rhythm }, below: 0pt)[
  #line(length: 46pt, stroke: 3.5pt + accent)
  #v(3pt * rhythm)
  #text(font: dispf, size: 13pt, weight: "bold", fill: dark)[#t]
  #v(8pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-rule-above

Heavy full-width accent rule over the title (swiss-grid).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 19.5pt * rhythm } else { 14.5pt * rhythm }, below: 0pt)[
  #line(length: 100%, stroke: 2.5pt + accent)
  #v(4pt * rhythm)
  #text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#t]
  #v(10.5pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-rule-inline

Title, then a rule filling the rest of its own line; nothing above (lib `section(rule: "inline")`; clause-index adds numbers, not needed here).

```typ
#let section = section.with(rule: "inline", stroke: 1pt + accent, above: 16.5pt, below: 9pt, rhythm: rhythm,
  title-st: it => text(font: dispf, size: 12.5pt, weight: "bold", fill: dark, it))
```

## heading-mark-square

Small accent square before the title; the repeated mark is the boundary device (mono-technical, one hue).

```typ
#let section(t, body, airy: false) = block(breakable: false,
  above: if airy { 32pt * rhythm } else { 27pt * rhythm }, below: 0pt)[
  #box(width: 8pt, height: 8pt, fill: accent, baseline: 0pt)
  #h(5pt)
  #text(font: dispf, size: 12.3pt, weight: "bold", fill: dark)[#t]
  #v(10pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-mark-dot

Round accent dot before the title (lib `section(mark:)`; no family draws it).

```typ
#let section = section.with(rule: none, mark: circle(radius: 3.5pt, fill: accent, stroke: none), mark-gap: 6pt,
  above: 24pt, below: 10pt, rhythm: rhythm,
  title-st: it => text(font: dispf, size: 12.5pt, weight: "bold", fill: dark, it))
```

## heading-tick

Centred title followed by a short thick accent tick on the same line (quiet-luxury, centred).

```typ
#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 31pt * rhythm } else { 26pt * rhythm }, below: 0pt)[
  #align(center)[
    #text(font: dispf, size: 12.5pt, weight: "bold", fill: dark)[#t]
    #h(7pt)
    #box(baseline: -3pt, line(length: 34pt, stroke: 2pt + accent))
  ]
  #v(9pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## heading-lozenge

Small accent lozenge centred above a centred title (engraved-card).

```typ
#let section(t, body, airy: false) = block(width: 100%, breakable: false,
  above: if airy { 20pt * rhythm } else { 15pt * rhythm }, below: 0pt)[
  #align(center, box(width: 5pt, height: 5pt,
    rotate(45deg, rect(width: 4.4pt, height: 4.4pt, fill: accent))))
  #v(2pt * rhythm)
  #align(center, text(font: dispf, size: 12.1pt, weight: "semibold", fill: dark)[#t])
  #v(11pt * rhythm)
  #block(above: 0pt, below: 0pt, width: 100%, body)
]
```

## Headers

Emission order stays name, title, contact in every value: the contact line never comes before the name in the source except in `contacts-first`, which is a deliberate letterhead.

## header-left-stacked

Name, title, contact lines, all left (bold-display, humanist-quiet).

```typ
#block(above: 0pt, below: 12pt * rhythm)[
  #set par(leading: 0.665em, spacing: 0.765em)
  #text(font: dispf, size: 24pt, weight: "bold")[#doc-name]
  #v(-3pt)
  #text(size: 10.5pt)[#hd-title]
  #v(-4pt)
  #text(size: 9pt, fill: ink)[#contact-rows(2)#hd-contact]
]
```

## header-two-row-right

Name row, then title left and a contact block in a right column (keyline-corporate, swiss-grid; lib `header-two-row`).

```typ
#block(above: 0pt, below: 12pt * rhythm)[
  #header-two-row(
    text(font: dispf, size: 24pt, weight: "bold")[#doc-name],
    text(size: 10.5pt, weight: "medium")[#hd-title],
    text(size: 9pt, fill: ink)[#set par(leading: 0.42em); #contact-rows(2)#hd-contact],
    row-gutter: 6pt * rhythm,
  )
]
```

## header-two-row-left

The same grid with the contact block on its own row under the title, left-aligned (`contact-align: "left"`).

```typ
#block(above: 0pt, below: 12pt * rhythm)[
  #header-two-row(
    text(font: dispf, size: 24pt, weight: "bold")[#doc-name],
    text(size: 10.5pt, weight: "medium")[#hd-title],
    text(size: 9pt, fill: ink)[#contact-rows(2)#hd-contact],
    contact-align: "left",
    row-gutter: 6pt * rhythm,
  )
]
```

## header-centred

Centred lockup: name, short hairline, title, contacts (engraved-card). `width: 100%` is load-bearing: without it the block centres on its widest line, not on the page.

```typ
#block(width: 100%, above: 0pt, below: 13pt * rhythm)[
  #align(center)[
    #text(font: dispf, size: 23pt, weight: "bold")[#doc-name]
    #v(3pt * rhythm)
    #line(length: 56pt, stroke: 0.6pt + accent)
    #v(4pt * rhythm)
    #text(size: 11pt, style: "italic")[#hd-title]
    #v(1pt * rhythm)
    #text(size: 9pt, fill: ink)[#hd-contact]
  ]
]
```

## header-masthead

Full-bleed accent band holding name, title and contacts in white, page 1 only (color-band; lib `masthead`). Not with a `band` heading, not in a conservative market.

```typ
#masthead(accent, rhythm: rhythm)[
  #text(font: dispf, size: 24pt, weight: "bold", fill: white)[#doc-name]
  #v(-4pt)
  #text(size: 10.5pt, fill: white, weight: "medium")[#hd-title]
  #v(0pt)
  #text(size: 9pt, fill: white)[#hd-contact]
]
```

## header-contacts-first

Contact line as a letterhead above the name, then the title (quiet-luxury).

```typ
#block(above: 0pt, below: 14pt * rhythm)[
  #text(size: 8.5pt, fill: ink)[#hd-contact]
  #v(3pt * rhythm)
  #text(font: dispf, size: 22pt, weight: "bold")[#doc-name]
  #v(-4pt)
  #text(size: 10.5pt, fill: ink)[#hd-title]
]
```
