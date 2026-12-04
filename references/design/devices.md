# What `scripts/vary.py` emits (vary v3)

v3 draws no device borrowed from another family: every axis is one `lib.typ` call, and lib reports it as `<vitae-axis>` metadata so `verify` compares the `// VARIATION:` banner with what the document really applied. Run `vary.py`, paste each printed line where its note says, keep the banner on line 2. The family's own look (its `section` body, header, palette) stays; the picks only change the primitives below. `heading-case`, `contact-sep` and `entry-order` are manual lib options, never drawn.

**Precedence.** An axis set at document level (`set-accent-role`, `set-date-place`, `set-contact-style`, `set-meta-style`, `set-gutter-width`) wins over the styles a family wrapper passes (its explicit `date-st`, `stroke`, `title-st`, `org-st`, `note-st`), whether the call sits before or after the wrappers: these setters are state-backed (`set-boundary` too: the family wrappers pass `boundary: auto`). Put them before the first `section` / `entry`: state affects only later content. A `boundary:` passed to one `section(...)` call stays a per-section override. Drop a wrapper's explicit style only when it should not follow the pick.

A value that is lib's default (`boundary` family, `meta-style` family, `contact-layout` line, `layout` single, `margins` family) is not drawn and not reported. `gutter-rail` gets no `boundary`. `margin-index` (titles hang in the margin) never draws `date-place` `gutter` (hang column plus gutter squeeze the body into overflow) nor `layout` `sidebar-*` (two rails, body about half width, overflow mid-section). `--conservative` removes `boundary` band and both sidebars. `contact-layout` is drawn only for families whose header is `header-two-row` (clause-index, editorial-serif, keyline-corporate, swiss-grid) and needs `contact` to be an array of `contact(..)` items.

## accent-role

`#set-accent-role("<value>", accent: accent)` (`accent2` for `name-dates` on a duotone family). `decor`: accent on rules, bullets, labels. `text`: accent on the name and headings, rules and bullets in ink. `name-dates`: accent on the name and the dates only.

## boundary

`#set-boundary("<value>")`. `family` (the family's own), `rule-above`, `rule-below`, `bar` (short bar above the title), `band` (tinted block behind the title), `tick` (left tick), `none`.

## meta-style

`#set-meta-style("<value>")`: look of the org/note line. `family`, `muted` (grey), `italic`, `plain`.

## languages-form

`#languages(pairs, form: "<value>")`, `pairs` = (language, level). `inline` (one run, dot-separated), `lines` (one per line), `table` (language | level), `in-skills` (no separate block: the call becomes `languages(pairs, form: "in-skills", label: "Languages")` as one more group of `skills`).

## skills-form

`#skills(groups, form: "<value>")`, `groups` = (label, items). `grid` (hanging labels), `run` (items only, dot-separated), `table` (one group per row, small bold label), `inline-label` (`Label: items`), `list` (one item per line), `marked-grid` (3 columns with the list marker; dropped in a sidebar layout).

## heading-face

`#let dispf = ("<face>", dispf).flatten()`: an installed display face from another family's pool (never monospaced), the family's own chain kept as fallback. No metadata.

## contact-style

`#set-contact-style("<value>")`: `icons` or `text`.

## contact-layout

`header-two-row(name, title, contact, contact-layout: "<value>")`: `line` (default, not drawn), `stacked-right` (one item per line, right-aligned beside the name), `two-lines` (items over two left-aligned lines under the title).

## layout

`#page-frame(layout: "<value>", head: head, side: side, main: main)`: `single` (default, not drawn), `sidebar-left` or `sidebar-right`; `head` = name block, `side` = skills, languages, contact, `main` = experience, education (content). Reading order follows the layout. Passes `margins:` too when drawn.

## margins

`#set page(margin: page-margins("<value>"))`, plus `#margins-axis("<value>")` when no `page-frame` records it. `family` (default, not drawn), `narrow` 1.4 cm all round, `regular` 2 cm, `wide` 2.6 cm sides / 1.8 cm top and bottom, `asym` 3.4 cm left / 1.6 cm right.

## date-place

`#set-date-place("<value>")`: `right` (flush right, the lib default), `inline` (after the role), `above` (own small line above the entry), `gutter` (dates in a left column; right-aligned, long dates wrap between words). `gutter` also emits `#set-gutter-width(<n>cm)`, sized from the longest word of the `--date "<text>"` strings given (repeatable; none: a 12-character word is assumed), within 2.6 to 5.0 cm.
