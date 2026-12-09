# What `scripts/vary.py` emits (vary v4)

v4 draws no device borrowed from another family: every axis is one `lib.typ` call, and lib reports it as `<vitae-axis>` metadata so `verify` compares the `// VARIATION:` banner with what the document really applied. Run `vary.py`, paste each printed line where its note says, keep the banner on line 2. The family's own look (its `section` body, header, palette) stays; the picks only change the primitives below. `heading-case` and `contact-sep` are manual lib options, never drawn.

**Precedence.** An axis set at document level (`set-accent-role`, `set-date-place`, `set-contact-style`, `set-meta-style`, `set-gutter-width`) wins over the styles a family wrapper passes (its explicit `date-st`, `stroke`, `title-st`, `org-st`, `note-st`), whether the call sits before or after the wrappers: these setters are state-backed (`set-boundary` too: the family wrappers pass `boundary: auto`). Put them before the first `section` / `entry`: state affects only later content. A `boundary:` passed to one `section(...)` call stays a per-section override. Drop a wrapper's explicit style only when it should not follow the pick.

A value that is lib's default (`boundary` family, `meta-style` family, `contact-layout` line, `layout` single, `margins` family, `entry-order` role-first, `org-style` family, `bullet` family) is not drawn and not reported. `gutter-rail` gets no `boundary`. `margin-index` (a wide left index margin, section rules in it) never draws `date-place` `gutter` (index margin plus gutter squeeze the body into overflow). `--conservative` removes `boundary` band, `org-style` caps and the condensed-display heading class. `contact-layout` is drawn only for families whose header is `header-two-row` (clause-index, editorial-serif, keyline-corporate, swiss-grid) and needs `contact` to be an array of `contact(..)` items.

## accent-role

`#set-accent-role("<value>", accent: accent)` (`accent2` for `name-dates` on a duotone family). `decor`: accent on rules, bullets, labels. `text`: accent on the name and headings, rules and bullets in ink. `name-dates`: accent on the name and the dates only.

## boundary

`#set-boundary("<value>")`. `family` (the family's own), `rule-above`, `rule-below`, `bar` (short bar above the title), `band` (tinted block behind the title), `tick` (left tick), `none`.

## meta-style

`#set-meta-style("<value>")`: look of the org/note line. `family`, `muted` (grey), `italic`, `plain`.

## languages-form

`#languages(pairs, form: "<value>")`, `pairs` = (language, level). `inline` (one run, dot-separated), `lines` (one per line), `table` (language | level), `in-skills` (no separate block: the call becomes `languages(pairs, form: "in-skills", label: "Languages")` as one more group of `skills`).

## skills-form

`#skills(groups, form: "<value>")`, `groups` = (label, items). `grid` (hanging labels), `run` (items only, dot-separated), `table` (one group per row, small bold label), `inline-label` (`Label: items`), `list` (one item per line), `marked-grid` (3 columns with the list marker).

## heading-face

`#let dispf = ("<face>", "<same-class face>", ..dispf)` extends the family's own `dispf` tuple (its coverage faces stay behind). The face is drawn by CLASS first (see `heading-class`), then among the installed display faces of that class: two faces of one class (Chivo, Familjen Grotesk, Geist) read as the same face. No metadata.

## contact-style

`#set-contact-style("<value>")`: `icons` or `text`.

## contact-layout

`header-two-row(name, title, contact, contact-layout: "<value>")`: `line` (default, not drawn), `stacked-right` (one item per line, right-aligned beside the name), `two-lines` (items over two left-aligned lines under the title).

## layout

`#page-frame(layout: "<value>", head: head, side: side, main: main)`: `single` (the only value drawn, so never reported). The `sidebar-left` / `sidebar-right` values of `page-frame` are no longer offered: a text sidebar fails the reading-order gate (the extractors re-sort the columns into the experience section; `references/ats.md`). An old banner naming one gets a WARN from verify. `margins:` is passed through `page-frame` only when a layout was drawn, else `margins-axis`.

## margins

`#set page(margin: page-margins("<value>"))`, plus `#margins-axis("<value>")` when no `page-frame` records it. `family` (default, not drawn), `narrow` 1.4 cm all round, `regular` 2 cm, `wide` 2.6 cm sides / 1.8 cm top and bottom, `asym` 3.4 cm left / 1.6 cm right.

## date-place

`#set-date-place("<value>")`: `right` (flush right, the lib default), `inline` (after the role), `above` (own small line above the entry), `gutter` (dates in a left column; right-aligned, long dates wrap between words). `gutter` also emits `#set-gutter-width(<n>cm)`, sized from the longest word of the `--date "<text>"` strings given (repeatable; none: a 12-character word is assumed), within 2.6 to 5.0 cm.

## body-face

`#let bodyf = ("<face>", "<same-class face>", ..bodyf)` extends the family's own `bodyf` tuple (its coverage faces stay behind), before its `#set text(font: bodyf, ..)`. Drawn like the heading face: a body class among `text-serif`, `classic-serif`, `humanist`, `grotesque`, `geometric`, never the class of the family's own first body face, then an installed body-pool face of it; absent when none is installed. Drawn before the heading class. No metadata.

## accent-hue

`gen_palette.py --family <family> --seed "<candidate full name>" --hue <degrees> --audacity <as pick_design.py> --typst`: hue A of the palette. Banner value `<bin>:<degrees>`; bins `red` (350 to 4), `green` (100 to 150), `teal` (162 to 190), `blue` (200 to 225), `indigo` (232 to 255), `violet` (262 to 290), `plum` (298 to 335); the muddy 40 to 70 band is never drawn. Saturation and lightness stay drawn within the dial. No metadata.

## entry-order

`#set-entry-order("<value>")`: `role-first` (default, not drawn), `org-first` (employer line before the role).

## org-style

`#set-org-style("<value>")`: look of the employer line. `family` (default, not drawn), `italic`, `caps` (not under `--conservative`; `smallcaps` is not offered: most installed faces have no real small caps).

## bullet

`#show: set-bullet.with("<value>", ink: "<bullet-ink>", accent: accent)` (`accent2` on a duotone family; `accent:` only when the ink is `accent`), a top-level show rule after the family's own `#set list(marker: ..)`. `family` (default, not drawn), `dash`, `dot`, `square`, `bar`, `mid`, `circle` (a ring).

## bullet-ink

Ink of the `bullet` marker: `accent`, `text` or `muted`. Drawn only when `bullet` is not `family`; part of the `bullet` line, no line of its own.

## heading-class

Typographic class of `heading-face`, drawn first among the classes with an installed face: `geometric`, `grotesque`, `humanist`, `condensed-display`, `text-serif`, `classic-serif` (never `mono`, the register of mono-technical and hard-edge), minus the class of the family's own display face and the class of the body face (the family's own, or `body-face` when drawn). A builder who keeps the family's heading class is the collision this axis removes. `--conservative` also drops `condensed-display`. A class (body or heading) is a candidate only with at least 2 installed faces in its pool. Informational: no line of its own.
