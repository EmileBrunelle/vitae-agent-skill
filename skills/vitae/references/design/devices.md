# What `scripts/vary.py` emits (vary v5)

v5 draws no device borrowed from another family: every axis is one `lib.typ` call, and lib reports it as `<vitae-axis>` metadata so `verify` compares the `// VARIATION:` banner with what the document really applied. Run `vary.py`, paste each printed line where its note says, keep the banner on line 2. The family's own look (its `section` body, header, palette) stays; the picks only change the primitives below. `heading-case` and `contact-sep` are manual lib options, never drawn.

**Precedence.** An axis set at document level (`set-accent-role`, `set-date-place`, `set-contact-style`, `set-meta-style`, `set-gutter-width`) wins over the styles a family wrapper passes (its explicit `date-st`, `stroke`, `title-st`, `org-st`, `note-st`), whether the call sits before or after the wrappers: these setters are state-backed (`set-boundary` too: the family wrappers pass `boundary: auto`). Put them before the first `section` / `entry`: state affects only later content. A `boundary:` passed to one `section(...)` call stays a per-section override. Drop a wrapper's explicit style only when it should not follow the pick.

A value that is lib's default (`boundary` family, `meta-style` family, `contact-layout` line, `layout` single, `margins` family, `entry-order` role-first, `org-style` family, `bullet` family, `entry-sep` em) is not drawn and not reported. `gutter-rail` gets no `boundary`. `avant-poster`, `color-band`, `gutter-rail` and `hard-edge` keep their own signature header (no `header-style`). `margin-index` (a wide left index margin, section rules in it) never draws `date-place` `gutter` (index margin plus gutter squeeze the body into overflow). `--conservative` removes `boundary` band, `org-style` caps, `header-style` tinted and the condensed-display heading class. `--no-languages` omits `languages-form` on monolingual home-market CVs with no Languages section; `--languages-asset` (languages are a selling point) draws it among `inline` and `lines` only. `boundary` `band` is color-band's signature: drawn for that family only. `contact-layout` is drawn only for families whose header is `header-two-row` (clause-index, editorial-serif, keyline-corporate, swiss-grid) and needs `contact` to be an array of `contact(..)` items.

## accent-role

`#set-accent-role("<value>", accent: accent)` (`accent2` for `name-dates` on a duotone family). `decor`: accent on rules, bullets, labels. `text`: accent on the name and headings, rules and bullets in ink. `name-dates`: accent on the name and the dates only. Under `decor` every section rule takes the accent: an explicit `stroke` paint (for example `soft`) is discarded, so a light-coloured rule needs another role or a lighter accent.

## boundary

`#set-boundary("<value>")`. `family` (the family's own), `rule-inline` (the rule on the title's line: the normal rule, most probable draw; centred on the title face's x-height), `rule-baseline` (the same rule, bottom edge on the title's baseline), `rule-centered` (title centred, a rule each side; with `heading-place: "hang"` no rule is drawn; a title that leaves under ~2em of rule each side draws `rule-inline` instead; `vary` never draws it for margin-index or gutter-rail), `rule-above` (fill lever, never drawn), `rule-below` (only on the user's explicit request: `requested: true`, never drawn), `bar` (short bar above the title), `band` (tinted block behind the title), `tick` (left tick), `none`.

## meta-style

`#set-meta-style("<value>")`: look of the org/note line. `family`, `muted` (grey), `italic`, `plain`.

## languages-form

`#languages(pairs, form: "<value>")`, `pairs` = (language, level). `inline` (one run, dot-separated), `lines` (one per line), `table` (language | level), `in-skills` (no separate block: the call becomes `languages(pairs, form: "in-skills", label: "Languages")` as one more group of `skills`).

## skills-form

`#skills(groups, form: "<value>")`, `groups` = (label, items). `grid` (stacked two-line groups), `run` (one flowing paragraph: each group's `Label:` run in before its comma-separated items, groups separated by semicolons), `table` (ruled linear rows, small bold label), `inline-label` (`Label: items`), `list` (one item per line, each labelled group's `Label:` on a line above its items), `marked-grid` (marked linear rows with the list marker).
`label-style:` `"bold"` (default) | `"caps"` (regular weight, upper-case, tracked, small) | `"accent"` (bold in `accent:`, else the accent role's accent; error when neither exists) | `"muted"` (regular weight, grey), on every form with a label; unknown values panic.
`label-gap:` (default `0.18em`) the `grid` form's label-to-items gap; other forms ignore it.

## heading-face

`#let dispf = ("<face>", "<same-class face>", ..dispf)` extends the family's own `dispf` tuple (its coverage faces stay behind). The face is drawn by CLASS first (see `heading-class`), then among the installed display faces of that class: two faces of one class (Chivo, Familjen Grotesk, Geist) read as the same face. No metadata.

## contact-style

`#set-contact-style("<value>")`: `icons` or `text`.

## contact-layout

`header-two-row(name, title, contact, contact-layout: "<value>")`: `line` (default, not drawn), `stacked-right` (one item per line, right-aligned beside the name), `two-lines` (items over two left-aligned lines under the title).

## layout

`#page-frame(layout: "<value>", head: head, side: side, main: main)`: `single` (the only value drawn, so never reported). The `sidebar-left` / `sidebar-right` values of `page-frame` are no longer offered: a text sidebar fails the reading-order gate (the extractors re-sort the columns into the experience section; `references/ats.md`). An old banner naming one gets a WARN from verify. `margins:` is passed through `page-frame` only when a layout was drawn, else `margins-axis`.

## margins

`#set page(margin: page-margins("<value>"))`, plus `#margins-axis("<value>")` when no `page-frame` records it. `family` (default, not drawn), `narrow` 1.5 cm sides / 1.2 cm top and bottom (fill 94-96%), `regular` 2 cm all round (fill 91-93%), `wide` 2.6 cm sides / 1.8 cm top and bottom (fill 91-93%), `asym` 3.4 cm left / 1.6 cm right / 1.6 cm top and bottom (fill 92-94%).

## date-place

`#set-date-place("<value>")`: `meta` (line 2 with org/location: ATS-safe, never collapses to `Role — Date`), `inline` (after the role), `above` (own small line above the entry: one extra line per entry, so past ~5 entries on a 1-page target redraw with `--salt` or set another date-place), `gutter` (dates in a left column; right-aligned, long dates wrap between words). `right` stays valid in `lib.typ` as the family default, no longer drawn by `vary`. `gutter` also emits `#set-gutter-width(<n>cm)`, sized from the longest word of the `--date "<text>"` strings given (repeatable; none: a 12-character word is assumed), within 2.6 to 5.0 cm.

## degree-column (manual, not drawn by `vary`)

Use only when Education has 2+ degrees with standard abbreviations (BS, MSc, PhD...); skip it for a single degree or where such abbreviations are not customary: it costs line width on a tight 1-page fit.

`entry(label: "PhD", ...)` on an Education entry: the abbreviation in a narrow left column (auto: the widest label of the whole document + 0.6em, 0.8 to 3 cm, so every labelled entry aligns; `label-width` or `#set-label-width(<len>)` overrides, same bounds, asserted), the lines and `body:` in the right column. Pair it with `entry-order: "org-first"` (school first: `references/ats.md`). Put the bullets in `body:`: they indent under the institution; bullets set after the call stay at the left margin, which `verify` FAILs (`degree-label`: needs the `list-marker` bullet marks). The label is emitted before the institution, so extraction reads `PhD Princeton University, ...` on one line. The full degree name ("Doctor of Philosophy, Physics") stays in the role line: the label is an addition for the eye, never a replacement of the words an ATS matches. A long institution wraps inside its column. `label-st` restyles the label (default 9 pt bold). Not combinable with `date-place` `gutter` (two left columns): `entry` asserts, so never with `#set-date-place("gutter")` either. Families: neither `gutter-rail` nor `margin-index` defaults to `gutter`, but their `job()` wrappers do not forward options (add `..a` to the wrapper and pass it to `entry`), and `margin-index` sets Education with `earlyline`, which has no label: do not draw the column there.

## body-face

`#let bodyf = ("<face>", "<same-class face>", ..bodyf)` extends the family's own `bodyf` tuple (its coverage faces stay behind), before its `#set text(font: bodyf, ..)`. Drawn like the heading face: a body class among `text-serif`, `classic-serif`, `humanist`, `grotesque`, `geometric`, never the class of the family's own first body face, then an installed body-pool face of it; absent when none is installed. Drawn before the heading class. No metadata.

## accent-hue

`gen_palette.py --family <family> --seed "<candidate full name>" --hue <degrees> --audacity <as pick_design.py> --typst`: hue A of the palette. Banner value `<bin>:<degrees>`; bins `red` (350 to 4), `green` (100 to 150), `teal` (162 to 190), `blue` (200 to 225), `indigo` (232 to 255), `violet` (262 to 290), `plum` (298 to 335); the muddy 40 to 70 band is never drawn. Saturation and lightness stay drawn within the dial. No metadata.

## entry-order

`#set-entry-order("<value>")`: `role-first` (default, not drawn), `org-first` (employer line before the role).

## org-style

`#set-org-style("<value>")`: look of the employer line. `family` (default, not drawn), `italic`, `caps` (not under `--conservative`; `smallcaps` is not offered: most installed faces have no real small caps).

## bullet

`#show: set-bullet.with("<value>", ink: "<bullet-ink>", accent: accent)` (`accent2` on a duotone family; `accent:` only when the ink is `accent`), a top-level show rule after the family's own `#set list(marker: ..)`. `family` (default, not drawn), `dash`, `dot`, `square`, `bar`, `circle` (a ring). (`mid` stays valid in `lib.typ` for shipped templates, no longer drawn.)

## bullet-ink

Ink of the `bullet` marker: `accent`, `text` or `muted`. Drawn only when `bullet` is not `family`; part of the `bullet` line, no line of its own.

## heading-class

Typographic class of `heading-face`, drawn first among the classes with an installed face: `geometric`, `grotesque`, `humanist`, `condensed-display`, `text-serif`, `classic-serif` (never `mono`, the register of mono-technical and hard-edge), minus the class of the family's own display face and the class of the body face (the family's own, or `body-face` when drawn). A builder who keeps the family's heading class is the collision this axis removes. `--conservative` also drops `condensed-display`. A class (body or heading) is a candidate only with at least 2 installed faces in its pool. Informational: no line of its own.

## entry-sep

`#set-entry-sep("<value>")`: separator inside `entry()` (between org and note, and before an inline or meta date), `employer()`, `languages(form: "lines")`, and `contact-sep` in text mode (`pipe`). `em` (default, not drawn: ` — `), `pipe` (` | `), `dot` (` · `), `paren` (`, ` between org and note, inline/meta dates in parentheses `(...)`, colon in `languages(lines)`).

## header-style

`#header-frame(style: "<value>", accent: accent)[...]` wraps the header block in place of the family's outer `#block(...)`. `plain` (clean unframed typography), `top-rule` (weighted top accent rule), `bottom-rule` (bottom accent rule), `left-bar` (left vertical accent bar), `tinted` (soft 9% accent tint behind the header; omitted under `--conservative`), `centered` (centred axis; omitted on `header-two-row` and `margin-index`). Omitted on `avant-poster`, `color-band`, `gutter-rail`, and `hard-edge` (which keep their own signature headers).

The next eight axes are drawn from the seed and emitted in the banner. `date-style` is a lib setter that `verify` compares (metadata); heading-weight, rule-weight, name-weight, name-case and specline are plain `#let` snippets (labelled hand-written) with no metadata, so `verify` does not compare them; skills-label and skills-gap ride the `skills(..)` call.

## date-style

`#set-date-style(weight:, style:, ink:)`, once after the lib import: `bold-muted`, `regular-muted`, `regular-body`, `bold-accent`, `italic-muted`. lib lays only the given weight / style / fill inside the family's own `date-st` and the accent role's date colour (innermost wins, like the role's own recolouring), so the family's font and size stay and the pick shows under every accent role. `ink`: `"muted"` (grey), `"body"` (role ink, else body colour), `"accent"` (the role's accent; none given: the family's date colour stays) or a colour (the snippet passes `accent`, `accent2` on a duotone family). Reported as the `date-style` axis. `name-dates` still draws only `bold-accent` (the role means accent dates).

## heading-weight

`#let heading-weight = "<value>"`, used as `weight:` in the family's section title-st: `bold`, `semibold`, `regular`. Not drawn for `gutter-rail`.

## rule-weight

`#let rule-weight = <length>`, the section rule thickness: `hairline` (0.4pt), `medium` (0.9pt), `heavy` (1.6pt). Drawn only with a `rule-inline` / `rule-above` boundary.

## name-weight

`#let name-weight = "<value>"`, weight of the name in the header: `bold`, `regular`, `light` (dropped by `--conservative`). Not drawn for the signature-header families.

## name-case

The name set as `name-case(name)`: `as-is`, `caps` (`upper`). Not drawn for the signature-header families.

## specline

The keyword line under the name, `specline(items, st: specline-st)`: `none` (omit the line), `accent` (bold, accent), `muted` (regular, muted grey), `plain` (regular, body ink). Drawn only for families whose `resume.typ` calls `specline(` and that have no signature header (`bold-display`, `clause-index`; `variation.SPECLINE_FAMILIES`).

## skills-label

`label-style:` of `skills` (`accent` also passes `accent: accent`), carried by the skills-form line: `bold`, `caps`, `accent`, `muted`. Drawn for every form that shows a label: `grid`, `run`, `inline-label`, `table`, `list` and `marked-grid` (every form shows each group's label; only an unlabelled group, label `none`, has none).

## skills-gap

`label-gap:` of `skills`, carried by the skills-form line: `tight` (0.18em), `open` (0.4em). Drawn for the `grid` form only.
