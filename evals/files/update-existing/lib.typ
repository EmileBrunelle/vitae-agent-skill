// vitae — shared MECHANICS. Import with `#import "lib.typ": *`.
//
// WHAT BELONGS HERE and what does not is the whole point of this file:
//
//   MECHANICS live here — the constructs whose *correctness* was verified once
//   and must never be re-derived: the emission order that keeps a date from
//   floating to the end of the extraction, the one-paragraph skills row, the
//   unbreakable mark+value box, the platform marks (fetched into
//   `icons.typ` at build time by scripts/harvest_icons.py), the
//   single-ROW alignment grid. Each one is a verified answer to a trap in
//   references/ats.md. Re-implementing one per family is how a fixed trap
//   comes back.
//
//   DEVICES DO NOT live here — section heading devices, header composition,
//   glyphs, colour roles, the *shape* of the skills row, the fonts. Those are
//   the property of each design family (references/design/families/<id>.md). Mutualising them rebuilds the attractor this whole system
//   exists to break: every CV out of the skill would look like the same CV.
//   A primitive here therefore never chooses a colour, a size or a face — it
//   takes them as parameters, or takes already-styled content.
//
// The hand-off is TWO files: the .typ and this lib.typ beside it (Typst has no
// bundler). Ship both, or inline this file into the .typ before delivering.

// ---------------------------------------------------------------- geometry
// hrow — the single-ROW alignment grid. Safe for extraction (references/ats.md:
// the ban is on multi-ROW data grids). Used by `entry` and by single-row header blocks. The
// swiss-grid / editorial-serif / keyline-corporate / clause-index headers are NOT hrow: they use `header-two-row`
// (default: a name row, then title | contact, so no contact line shares a y-band with the name).
#let hrow(a, b, cols: (1fr, auto), gutter: 14pt,
          align-cells: (left + bottom, right + bottom),
          above: auto, below: auto) = block(above: above, below: below,
  grid(columns: cols, column-gutter: gutter, align: align-cells, a, b))

// contact-style — how contact items render. "icons" (DEFAULT): `contact(mark, value)` keeps its mark. "text": the mark is
// dropped and `contact-sep` is " · " (no icon, no gap hack). Set once per document with `set-contact-style("text")` or
// through `header-two-row(contact-style: "text")`; every `contact` after it follows. `contact-sep(gap)` is the family's
// gap between items in icons mode (an `h(gap)`) and " · " in text mode.
//
// `note-axis` records a variation axis that is really in effect as `#metadata((axis: name, value: v)) <vitae-axis>`
// (once per document per value; no visible content), so verify reads `typst query <file> "<vitae-axis>" --field value`
// instead of parsing Typst.
#let axes-seen = state("vitae-axes-seen", ())
#let note-axis(axis, value) = context {
  let k = axis + "=" + value
  if k not in axes-seen.get() {
    axes-seen.update(a => a + (k,))
    [#metadata((axis: axis, value: value)) <vitae-axis>]
  }
}
// date-place — the document-level default of `entry(date-place:)`: "right" (DEFAULT) or "inline". Set once with
// `set-date-place("inline")`; an explicit `entry(date-place:)` still overrides it for that entry.
#let date-place-state = state("date-place", "right")
// set by `page-frame(layout: "sidebar-right")`: a main column beside a right sidebar never right-flushes an entry's date (see `entry`)
#let sidebar-right-state = state("sidebar-right", false)
// set by `page-frame` with a sidebar layout: narrow columns wrap their rows (see `srow`)
#let narrow-columns-state = state("narrow-columns", false)
#let set-date-place(value) = {
  assert(value in ("right", "inline", "meta", "above", "gutter"),
    message: "date-place must be \"right\", \"inline\", \"meta\", \"above\" or \"gutter\"")
  date-place-state.update(value)
}
// accent-role — WHICH parts of the document carry the accent colour. Opt-in: until `set-accent-role` is called, every
// helper keeps its own default colour (nothing changes). Roles: "decor" (accent on rules, bullets and labels),
// "text" (accent on the name and the headings; rules and bullets in the ink colour), "name-dates" (accent only on the
// name and the dates). `accent` is the accent colour, `ink` the colour of every other part (auto: the body colour).
// `accent-on(part)` (call it inside a `context`) is the colour of `part` in ("name", "heading", "rule", "bullet",
// "date", "label"); the lib helpers that colour those parts (section, entry dates, list-marker, srow, name-fill) use it
// when the caller passes no explicit colour. Recorded as the `accent-role` axis.
#let accent-role-state = state("accent-role", (used: false, role: "decor", accent: none, ink: auto))
#let accent-roles = (decor: ("rule", "bullet", "label"), text: ("name", "heading"), name-dates: ("name", "date"))
#let accent-parts = ("name", "heading", "rule", "bullet", "date", "label")
#let set-accent-role(role, accent: none, ink: auto) = {
  assert(role in accent-roles.keys(), message: "accent-role must be \"decor\", \"text\" or \"name-dates\"")
  accent-role-state.update((used: true, role: role, accent: accent, ink: ink))
  note-axis("accent-role", role)
}
#let accent-on(part) = {
  assert(part in accent-parts, message: "accent-on: part must be one of " + accent-parts.join(", "))
  let s = accent-role-state.get()
  if part in accent-roles.at(s.role) and s.accent != none { s.accent } else if s.ink != auto { s.ink } else { text.fill }
}
// the colour a helper uses for `part` when the caller gave none: the role's, once `set-accent-role` was called, else none
// (the helper keeps its own default). Call inside a `context`.
#let accent-auto(part) = if accent-role-state.get().used { accent-on(part) } else { none }
// the colour a DOCUMENT-LEVEL accent role forces on `part`, or none. Inside the role: the accent (the ink when no accent was
// given). Outside it: the ink when one was given, else the body colour once the role carries an accent, so a family's
// accent-coloured date / bullet / rule / heading goes to ink exactly like the lib's own parts. A style a family passes
// (`date-st`, `title-st`, `stroke`, the `list-marker` fill) is recoloured with it: the axis set for the whole document wins
// over the family's explicit styles, wherever the setter sits relative to the family's wrappers. Call inside a `context`.
#let accent-force(part) = {
  let s = accent-role-state.get()
  if not s.used { none }
  else if part in accent-roles.at(s.role) { if s.accent != none { s.accent } else if s.ink != auto { s.ink } else { none } }
  else if s.ink != auto { s.ink } else if s.accent != none { text.fill } else { none }
}
// `st` (a style function) with `part`'s forced colour laid INSIDE it: the innermost fill wins over the style's own
#let force-colour(st, part) = { let c = accent-force(part); if c == none { st } else { it => st(text(fill: c, it)) } }
// date-style — document-level weight / style / ink of the entry dates (state, every part auto = no change). It overrides ONLY
// the properties it is given, laid INSIDE the family's date-st and the accent role's force-colour (like `force-colour`, so
// the innermost wins): the family's font and size stay. ink: "muted" (the grey of `meta-style: "muted"`), "body" (the accent
// role's ink when it has one, else the body colour), "accent" (the accent role's accent; none given: the family's own date
// colour stays) or a colour. Recorded as the `date-style` axis when the triple is one of `date-styles`.
#let date-styles = (bold-muted: ("bold", "normal", "muted"), regular-muted: ("regular", "normal", "muted"),
                    regular-body: ("regular", "normal", "body"), bold-accent: ("bold", "normal", "accent"),
                    italic-muted: ("regular", "italic", "muted"))
#let date-style-state = state("date-style", (weight: auto, style: auto, ink: auto))
#let set-date-style(weight: auto, style: auto, ink: auto) = {
  assert(style in (auto, "normal", "italic"), message: "date-style style must be \"normal\" or \"italic\"")
  assert(ink == auto or type(ink) == color or ink in ("muted", "body", "accent"),
    message: "date-style ink must be \"muted\", \"body\", \"accent\" or a colour")
  date-style-state.update((weight: weight, style: style, ink: ink))
  let kind = if type(ink) == color { "accent" } else { ink }
  for (name, parts) in date-styles { if parts == (weight, style, kind) { note-axis("date-style", name) } }
}
// `st` (a date style function) with the document's `date-style` laid inside it. Call inside a `context`.
#let date-style-apply(st) = {
  let s = date-style-state.get()
  let role = accent-role-state.get()
  let fill = if s.ink == "muted" { luma(110) }
    else if s.ink == "body" { if role.ink != auto { role.ink } else { text.fill } }
    else if s.ink == "accent" { if role.accent != none { role.accent } else { none } }
    else if s.ink == auto { none } else { s.ink }
  let args = (:)
  if s.weight != auto { args.weight = s.weight }
  if s.style != auto { args.style = s.style }
  if fill != none { args.fill = fill }
  if args.len() == 0 { st } else { it => st(text(..args, it)) }
}
// meta-style / gutter-width — document-level defaults of `entry(meta-style:, gutter-width:)`, like `date-place`.
// `set-meta-style` also wins over the org-st / note-st a family wrapper passes (an explicit `entry(meta-style:)` does not).
#let meta-styles = ("family", "muted", "italic", "plain")
#let meta-style-state = state("meta-style", "family")
#let set-meta-style(value) = {
  assert(value in meta-styles, message: "meta-style must be \"family\", \"muted\", \"italic\" or \"plain\"")
  meta-style-state.update(value)
}
// set-boundary — document-level default of `section(boundary:)` (state, default "family"). Every setter above and this one
// can sit anywhere BEFORE the first section / entry: state only affects content laid out after the update. A `boundary:`
// passed to `section` (a family wrapper's default is `auto`) stays a per-section override.
// "rule-inline" (the rule on the title's own line) is the normal rule; "rule-baseline" is the same rule sitting ON the
// title's baseline (rule-inline's variant, RenderCV-like); "rule-centered" centres the title with a rule on each side;
// "rule-above" is the fill lever; "rule-below" (under
// the title, which separates it from its own section) is kept only for an explicit user request: it is ACCEPTED, but
// verify WARNs unless the call says `requested: true` (`set-boundary("rule-below", requested: true)`; the family wrappers
// do not forward a `requested:` of their own to `section`).
#let section-boundaries = ("family", "rule-inline", "rule-baseline", "rule-centered", "rule-above", "rule-below", "bar", "band", "tick", "none")
#let boundary-state = state("boundary", "family")
#let boundary-requested-state = state("boundary-requested", false)
#let set-boundary(value, requested: false) = {
  assert(value in section-boundaries, message: "boundary is one of " + section-boundaries.join(", "))
  boundary-state.update(value)
  boundary-requested-state.update(requested)
}
// entry-order — document-level default of `entry(entry-order:)`: "role-first" (DEFAULT) or "org-first". An explicit
// `entry(entry-order:)` still wins. Reported as the `entry-order` axis once set (the entry reports it when not role-first).
#let entry-orders = ("role-first", "org-first")
#let entry-order-state = state("entry-order", "role-first")
#let set-entry-order(value) = {
  assert(value in entry-orders, message: "entry-order must be \"role-first\" or \"org-first\"")
  entry-order-state.update(value)
  note-axis("entry-order", value)
}
// org-style — how the employer line of `entry` looks: "family" (DEFAULT: the family's own org-st), "italic"
// or "caps" (`upper` with light tracking). The style wraps the family's org-st, so its weight and size
// stay; the text is still real letters for extraction. Recorded as the `org-style` axis.
#let org-styles = ("family", "italic", "caps")
#let org-style-state = state("org-style", "family")
#let set-org-style(value) = {
  assert(value in org-styles, message: "org-style must be \"family\", \"italic\" or \"caps\"")
  org-style-state.update(value)
  note-axis("org-style", value)
}
// entry-sep — separator inside `entry` (between org and note, and before an inline / meta date), `employer`, and
// `languages(form: "lines")`: "em" (DEFAULT: " — "), "pipe" (" | "), "dot" (" · "), "paren" (", " between org and
// note; inline/meta dates in parentheses "(…)"; languages lines with colon).
#let entry-seps = ("em", "pipe", "dot", "paren")
#let entry-sep-state = state("entry-sep", "em")
#let set-entry-sep(value) = {
  assert(value in entry-seps, message: "entry-sep must be \"em\", \"pipe\", \"dot\" or \"paren\"")
  entry-sep-state.update(value)
  note-axis("entry-sep", value)
}
// header-frame — wraps a CV header block with a drawn header treatment so headers do not converge on the same
// top accent bar. Styles: "plain" (clean unframed block), "top-rule" (weighted top accent rule), "bottom-rule"
// (bottom accent rule), "left-bar" (vertical accent bar on the left), "tinted" (soft 9% accent tint behind the
// header, contrast >= 4.8:1 even on 6:1 accents), "centered" (centred axis). ATS-safe (pure visual framing,
// no text emitted). Recorded as the `header-style` axis.
#let header-styles = ("plain", "top-rule", "bottom-rule", "left-bar", "tinted", "centered")
#let header-frame(body, style: "plain", accent: auto, below: 8pt, rhythm: 1.0) = {
  assert(style in header-styles, message: "header-frame: style must be one of " + header-styles.join(", "))
  context {
    let acc = if accent != auto { accent } else {
      let c = accent-auto("rule")
      if c != none { c } else { luma(60) }
    }
    let note = note-axis("header-style", style)
    if style == "top-rule" {
      block(width: 100%, above: 0pt, below: below * rhythm, stroke: (top: 2pt + acc), inset: (top: 6pt))[#note#body]
    } else if style == "bottom-rule" {
      block(width: 100%, above: 0pt, below: below * rhythm, stroke: (bottom: 1.2pt + acc), inset: (bottom: 6pt))[#note#body]
    } else if style == "left-bar" {
      block(width: 100%, above: 0pt, below: below * rhythm, stroke: (left: 3pt + acc), inset: (left: 9pt, y: 2pt))[#note#body]
    } else if style == "tinted" {
      let bg = color.mix((white, 91%), (rgb(acc), 9%), space: rgb)
      let brd = color.mix((white, 65%), (rgb(acc), 35%), space: rgb)
      block(width: 100%, above: 0pt, below: below * rhythm, fill: bg, stroke: (bottom: 0.5pt + brd), inset: (x: 8pt, y: 6pt))[#note#body]
    } else if style == "centered" {
      block(width: 100%, above: 0pt, below: below * rhythm, align(center)[#note#body])
    } else {
      block(width: 100%, above: 0pt, below: below * rhythm)[#note#body]
    }
  }
}
#let label-width-state = state("label-width", auto)
#let set-label-width(value) = {
  assert(value == auto or type(value) == length and value >= 0.8cm and value <= 3cm,
    message: "set-label-width: auto or a length between 0.8cm and 3cm")
  label-width-state.update(value)
}
#let gutter-width-state = state("gutter-width", 2.6cm)
#let set-gutter-width(value) = {
  assert(type(value) in (length, relative, ratio), message: "set-gutter-width: the width is a length, a relative or a ratio (2.6cm, 18 %)")
  gutter-width-state.update(value)
}
// name-fill — the document name in the colour its accent role gives it (a family sets size and face around it).
#let name-fill(body) = context { let c = accent-auto("name"); if c == none { body } else { text(fill: c, body) } }
// contact-sep-style — the glyph between header contact items: "dot" (DEFAULT: today's rendering: a gap in icons mode,
// " · " in text mode), "pipe" (" | ") or "space" (a 1.2em gap, no glyph).
#let contact-sep-style-state = state("contact-sep-style", "dot")
#let contact-style-state = state("contact-style", "icons")
#let set-contact-style(style) = {
  assert(style in ("icons", "text"), message: "contact-style must be \"icons\" or \"text\"")
  contact-style-state.update(style)
  note-axis("contact-style", style)
}
// `mid`: a mark set between the two gaps in icons mode (a drawn marker, a quad space); text mode respects an
// explicit text `mid` (e.g. `[|]`) and otherwise uses " | " when `entry-sep` is "pipe" or " · ".
#let set-contact-sep-style(style) = {
  assert(style in ("dot", "pipe", "space"), message: "contact-sep must be \"dot\", \"pipe\" or \"space\"")
  contact-sep-style-state.update(style)
  note-axis("contact-sep", style)
}
#let _sep-has-text(c) = {
  if c == none { return false }
  if type(c) == str { return c.trim() != "" }
  if c == [ ] { return false }
  if c.has("text") { return type(c.text) == str and c.text.trim() != "" }
  if c.has("body") { return _sep-has-text(c.body) }
  if c.has("child") { return _sep-has-text(c.child) }
  if c.has("children") { return c.children.any(_sep-has-text) }
  false
}
#let contact-sep(gap, mid: none) = context {
  let k = contact-sep-style-state.get()
  if k == "pipe" [ | ] else if k == "space" { h(1.2em) }
  else if contact-style-state.get() == "text" {
    if _sep-has-text(mid) { h(gap); mid; h(gap) }
    else if entry-sep-state.get() == "pipe" [ | ]
    else [ · ]
  } else if mid == none { h(gap) } else { h(gap); mid; h(gap) }
}

// header-two-row — the two-zone header of swiss-grid / editorial-serif / keyline-corporate / clause-index.
// `align` picks the layout (ATS tradeoff, references/design/core.md):
//   "top" (DEFAULT, ATS-safe): the name on its OWN row (spanning both columns), then title left | contact block right.
//     The contact block never shares a y-band with the name (OCR, y-sorting and grid extractors merge lines that do).
//   "bottom": name + title stacked on the left, contact block on the right, both bottom-aligned, so the contact
//     block's last line sits on the title's baseline and its top rises beside the name (about 11-21 pt of header
//     height saved). The contact block then SHARES y-bands with the name: use it only when verify's name-line
//     check (`pdftotext -layout`) is clean.
// NAME -> TITLE GAP: pdf.js (and pdf-parse 2.x) ends a line only when the next one, starting further left, drops by
// more than half the previous font size; a tighter title extracts glued to the name ("Lastname[Target"). So the gap
// under the name is never under NAME_GAP_MIN (5pt), nor under 0.53 x the name's font size less the 7pt a 10.5pt
// title's capitals add (which takes over from about 23pt up). The size comes from `name-font-size`, below. A title under
// 10pt would need a wider `row-gutter`. A `row-gutter` that is not a plain length (2%, an array) is used as given.
// Reading order in the content stream stays name, title, contact in both. The contact column takes the block's
// natural width up to `cap` of the measure, so a long contact list wraps inside its column and never crushes the
// title; the block declares its rows with `contact-rows(n)`, and the contact-line gate FAILs when it wraps past them.
//   contact-align: "right" (DEFAULT) the contact block in the right column; "left": the contact block on its own row
//     UNDER the title, left-aligned (emission order unchanged: name, title, contact). Only with align "top".
//   contact-style: auto (DEFAULT: leave the document state alone, so a `#set-contact-style("text")` before the header holds),
//   "icons" or "text": sets the state (items lose their mark in text, `contact-sep` is " · "); see `contact-style` above.
#let contact-rows(n) = [#metadata((kind: "contact-rows", rows: n)) <vitae-contact-rows>]
#let NAME_GAP_MIN = 5pt
// The font size of the name, whatever its face (needs a context): its height with each line exactly 1em tall, over its
// number of lines, which is read from how much the height grows with the leading. Several sizes give their mean; a photo,
// an empty box or a grid in the name is left out. A leading set inside a two-line name hides its lines and widens the gap.
#let name-font-size(name) = {
  let height(lead) = measure({
    set text(top-edge: 1em, bottom-edge: "baseline")
    set par(leading: lead, spacing: lead)
    set block(spacing: lead)
    show image: none
    show box: it => it.body
    show grid: none
    show stack: it => it.children.filter(c => type(c) == content).join(linebreak())
    name
  }).height
  let bare = height(0pt)
  bare / (1 + calc.round((height(100pt) - bare) / 100pt))
}
#let header-two-row-body(name, title, contact, row-gutter, cap, gutter, align, contact-align, layout-kind: "line", items: ()) = layout(size => {
  let under-name = row-gutter
  let rows = row-gutter
  if type(row-gutter) == length {
    under-name = calc.max(row-gutter.to-absolute(), NAME_GAP_MIN, 0.53 * name-font-size(name) - 7pt)
    rows = (under-name, row-gutter)
  }
  if layout-kind == "stacked-right" {
    // one item per line, right-aligned, in a column beside the name (and title); emission order name, title, contact
    let stack = [#contact-rows(items.len())#std.align(right, items.join(linebreak()))]
    let w = calc.min(measure(items.join(linebreak())).width, size.width * cap)
    return grid(columns: (1fr, w), column-gutter: gutter, align: (left + top, right + top),
      { set par(spacing: 0pt); name; v(under-name); title }, stack)
  }
  if layout-kind == "two-lines" {
    // the items split over two left-aligned lines (the first holds the extra one when the count is odd), under the title
    let k = calc.div-euclid(items.len() + 1, 2)
    let sep = contact-sep(gutter)
    let two = [#contact-rows(2)#items.slice(0, k).join(sep) \ #items.slice(k).join(sep)]
    return grid(columns: 1fr, row-gutter: rows, align: left + top, name, title, two)
  }
  let w = calc.min(measure(contact).width, size.width * cap)
  if contact-align == "left" {
    grid(columns: 1fr, row-gutter: rows, align: left + top, name, title, contact)
  } else if align == "bottom" {
    // ONE row, two cells, both bottom-aligned: the left cell stacks name then title (the title is its last line), the
    // right cell is the contact block. Emission order stays name, title, contact (a rowspan would emit the contact
    // before the title). A contact block taller than the left column pulls the title down onto its last line.
    grid(columns: (1fr, w), column-gutter: gutter, align: (left + bottom, right + bottom),
      {
        set par(spacing: 0pt)
        name
        v(under-name)
        title
      },
      contact)
  } else {
    assert(align == "top", message: "header-two-row: align must be \"top\" or \"bottom\"")
    grid(columns: (1fr, w), column-gutter: gutter, row-gutter: under-name, align: (left + top, right + top),
      grid.cell(colspan: 2, name), title, contact)
  }
})

// contact-sep-style: auto (DEFAULT: the document state, "dot") or "dot" / "pipe" / "space" — the glyph between contact
//   items (see `contact-sep-style` above); sets the state like `contact-style`.
// contact-layout: "line" (DEFAULT: `contact` is the finished block, as today), "stacked-right" (one item per line,
//   right-aligned, in a column beside the name) or "two-lines" (the items over two left-aligned lines under the title).
//   The last two need `contact` to be an ARRAY of `contact(..)` items (they are joined with `contact-sep`); each item
//   stays one unbreakable box, so it extracts whole, on its own run. With an array and "line", the items are joined
//   with `contact-sep` on one line.
#let header-two-row(name, title, contact, row-gutter: 6pt, cap: 55%, gutter: 14pt, align: "top",
                    contact-align: "right", contact-style: auto, contact-sep-style: auto, contact-layout: "line") = {
  assert(contact-align in ("right", "left"), message: "header-two-row: contact-align must be \"right\" or \"left\"")
  assert(contact-align == "right" or align == "top", message: "header-two-row: contact-align \"left\" needs align \"top\"")
  assert(contact-style == auto or contact-style in ("icons", "text"),
    message: "header-two-row: contact-style must be auto, \"icons\" or \"text\"")
  assert(contact-sep-style == auto or contact-sep-style in ("dot", "pipe", "space"),
    message: "header-two-row: contact-sep-style must be auto, \"dot\", \"pipe\" or \"space\"")
  assert(contact-layout in ("line", "stacked-right", "two-lines"),
    message: "header-two-row: contact-layout must be \"line\", \"stacked-right\" or \"two-lines\"")
  assert(contact-layout == "line" or type(contact) == array,
    message: "header-two-row: contact-layout \"stacked-right\" / \"two-lines\" needs `contact` as an array of items")
  assert(contact-layout == "line" or (contact-align == "right" and align == "top"),
    message: "header-two-row: contact-layout \"stacked-right\" / \"two-lines\" sets its own alignment (leave contact-align and align at their defaults)")
  // auto: the state is left alone, but the style in effect is still recorded (<vitae-axis>)
  if contact-style != auto { set-contact-style(contact-style) } else { context note-axis("contact-style", contact-style-state.get()) }
  if contact-sep-style != auto { set-contact-sep-style(contact-sep-style) }
  assert(contact-layout == "line" or contact.len() > 0, message: "header-two-row: no contact items")
  note-axis("contact-align", contact-align)
  if contact-layout != "line" { note-axis("contact-layout", contact-layout) }
  let items = if type(contact) == array { contact } else { () }
  let blk = if type(contact) == array and contact-layout == "line" { context contact.join(contact-sep(gutter)) } else { contact }
  header-two-row-body(name, title, blk, row-gutter, cap, gutter, align, contact-align, layout-kind: contact-layout, items: items)
}

// photo — a header photo, cropped to a box. Vector/raster image, emits no
// text. Only families whose header has a right-hand cell take one, and only
// where the target market expects one (references/regional.md).
// PDF/UA-1 wants every image either described or marked decorative: `alt: none` (default) marks the photo a
// layout artifact; pass `alt: [the description]` to have it read out.
#let photo(path, w: 2.6cm, radius: 0pt, alt: none) = box(clip: true, radius: radius,
  if alt == none { pdf.artifact(kind: "layout", image(path, width: w)) } else { image(path, width: w, alt: alt) })

// nb — an unbreakable mark+value pair. The `~` is the non-breaking space: the
// mark can never be orphaned at a line end, and the box keeps the pair from
// being split. Every icon/logo beside a contact value goes through this.
// A mark of `none` (its data could not be fetched; `marks` then drops ALL of them) drops the mark AND the
// nbsp, leaving the value alone — no stray leading space.
// `ghost`: see gate-icons below (a drawn icon switched off, height kept).
#let ghost = "ghost"
// `nb` is the general mark+value primitive (Languages, skills, any inline pair). It is NOT tagged.
// `contact` is `nb` for a header contact item: it also tags <vitae-contact> (page, x, y of its start;
// pure metadata, no layout effect) so verify.py can count the rows the contact block really occupies.
// A family that designs more than one row (a column, a two-line block) says so with `contact-rows(n)`;
// without it the block is declared to be ONE row, and an item that wraps onto another line is a FAIL.
// Every contact item (city and phone included) goes through `contact`; nothing else does.
// The mark sits in a zero-size box on the item's BASELINE (a box's bottom edge rests on it), so its y is
// the baseline whatever the height of the icon or glyph beside it.
#let contact-mark = box(width: 0pt, height: 0pt, context [#metadata((kind: "contact", text: "", page: here().position().page,
  x: here().position().x.pt(), y: here().position().y.pt())) <vitae-contact>])
#let nb-item(tag, mark, value) = {
  if mark == none { box[#tag#value] }
  else if mark == ghost { box[#tag#box(width: 0pt, height: 7.4pt, baseline: 1.4pt)#value] }
  else { box[#tag#mark~#value] }
}
#let nb(mark, value) = nb-item([], mark, value)
#let contact(mark, value) = context nb-item(contact-mark, if contact-style-state.get() == "text" { none } else { mark }, value)

// ------------------------------------------------------------ workday mode
// `typst compile --input workday=1 resume.typ` builds the PARSE-ONLY copy for
// Workday's "Autofill with résumé" button (references/workday.md): every
// `entry` stacked one field per line, the Profile/Summary section omitted, no
// city in education descriptors. The default build (flag absent) is
// byte-for-byte the normal CV. Upload this copy to autofill, fix the remaining
// fields by hand, then replace the attachment with the real CV before submitting.
#let workday = sys.inputs.at("workday", default: "0") == "1"
// Name of the section being laid out (kept only in workday mode) so `entry`
// can tell experience from education and volunteering.
#let wd-section-name = state("wd-section-name", "")
// Section titles are matched after normalisation (lowercase, accents stripped,
// "&"/"et"/"und"/... kept as listed words, spaces collapsed) against the lists
// below: EN, FR, DE, ES, IT, PT. A title not in a list is handled with a
// template-level override, comma lists on the command line:
//     --input workday-omit="my profile title"   (sections dropped)
//     --input workday-edu="my education title"  (education: city stripped)
//     --input workday-keep="my projects title"  (volunteer/projects: plain entry)
// Override values are normalised the same way and ADD to the built-in lists.
#let wd-plain(c) = if type(c) == str { c } else if type(c) == content {
  if c.has("text") { c.text } else if c.has("children") {
    c.children.map(wd-plain).join()
  } else if c.has("body") { wd-plain(c.body) } else if c.has("child") { wd-plain(c.child)   // styled: text(..)[..], a set/show rule
  } else if c == [ ] { " " } else { "" }
} else { "" }
#let wd-norm(t) = {
  let s = lower(wd-plain(t))
  for (a, b) in (("àáâãä", "a"), ("èéêë", "e"), ("ìíîï", "i"), ("òóôõö", "o"),
                 ("ùúûü", "u"), ("ç", "c"), ("ñ", "n"), ("ß", "ss"), ("œ", "oe")) {
    for ch in a.clusters() { s = s.replace(ch, b) }
  }
  s = s.replace(regex("\\s+"), " ").trim()
  // A section number the source prints before the title ("1 Profil", "2.1. Summary", "01 — Profile", "II. Profil")
  // is not part of the name: the lists below hold bare titles.
  s.replace(regex("^(\\d{1,2}(\\.\\d{1,2})*[.):]?|[ivx]{1,4}[.)])(\\s*\\p{Pd})?\\s+"), "").trim()
}
#let wd-over(key) = sys.inputs.at(key, default: "").split(",").map(wd-norm).filter(x => x != "")
#let wd-omit = ("profile", "summary", "professional summary", "career summary",
  "about", "about me", "profil", "profil professionnel", "sommaire", "resume",
  "resume de carriere", "a propos", "kurzprofil", "profil", "berufsprofil",
  "zusammenfassung", "ueber mich", "perfil", "perfil profesional", "resumen",
  "sobre mi", "profilo", "profilo professionale", "riepilogo", "chi sono",
  "resumo", "perfil profissional", "sobre mim",
  "objective", "career objective", "professional objective", "personal statement",
  "executive summary", "professional profile", "personal profile", "career profile",
  "objectif", "objectif de carriere", "objectif professionnel", "profil de carriere",
  "berufsziel", "karriereziel", "objetivo", "objetivo profesional", "objetivo de carrera",
  "obiettivo", "obiettivo professionale", "obiettivo di carriera",
  "objetivo de carreira", "objetivo profissional") + wd-over("workday-omit")
#let wd-edu-names = ("education", "education & training", "education and training",
  "academic background", "formation", "formation et etudes", "etudes", "education",
  "scolarite", "formation academique", "ausbildung", "studium", "bildung",
  "akademische ausbildung", "formacion", "formacion academica", "educacion",
  "estudios", "formazione", "istruzione", "istruzione e formazione", "studi",
  "formacao", "formacao academica", "educacao", "ensino") + wd-over("workday-edu")
// Compound titles ("Education & Certifications", "Education et formation",
// "Formation et certifications") are matched too: the normalised title CONTAINS
// one of these stems as a whole word (word-boundary regex), so "Educational
// outreach" or "Reformation" do not match.
#let wd-edu-stems = ("education", "formation", "etudes", "scolarite", "ausbildung",
  "studium", "bildung", "formacion", "educacion", "formacao", "educacao", "formazione",
  "istruzione", "academic background")
#let wd-keep-names = ("volunteer", "volunteering", "volunteer experience",
  "involvement", "community involvement", "community", "benevolat", "implications",
  "implication", "engagement", "engagements", "implication communautaire",
  "ehrenamt", "ehrenamtliches engagement", "voluntariado", "volontariato",
  "volunteer work", "volunteering experience", "leadership", "leadership & involvement",
  "leadership and involvement", "benevole", "engagement benevole",
  "engagement communautaire", "benevolat et implication") + wd-over("workday-keep")
// Projects have no Workday field: the section is DROPPED from the parse copy
// (measured: otherwise swallowed into the last job's description). A title
// given to `workday-keep` is exempt from the drop and laid out as plain entries.
#let wd-projects = ("projects", "selected projects", "projets", "projets personnels",
  "projekte", "proyectos", "progetti", "projetos", "personal projects")
#let wd-keeps(sec) = wd-norm(sec) in wd-keep-names
#let wd-is-edu(sec) = {
  let n = wd-norm(sec)
  n in wd-edu-names or wd-edu-stems.any(k => n.contains(regex("(^|[^a-z])" + k + "($|[^a-z])")))
}
// A placeholder education descriptor starts with a city ("City · ..."): drop
// that first segment (Workday reads a city-only descriptor as a phantom school)
// ONLY when it has a place shape: letters/spaces/.'-, optionally ", Region" or
// " (Region)", at most 40 chars, no digits. "GPA 3.8 · Dean's list" is kept.
// Limit: a one-word non-place first segment ("Honours · 2019") is
// indistinguishable from a city and is dropped.
#let wd-place = regex("^[\\p{L} .'-]+(, [\\p{L} .'-]+| \\([^)]+\\))$")
#let wd-nocity(note) = if type(note) == str and note.contains(" · ") {
  let parts = note.split(" · ")
  let first = parts.first()
  if first.len() <= 40 and first.contains(wd-place) { parts.slice(1).join(" · ") } else { note }
} else { note }
// Page pinning for the parse copy (measured on a real tenant, references/workday.md):
//  - Workday copies each job description as the PHYSICAL PDF lines, so the page is
//    40cm wide and sections are laid out across all of it: every bullet is one line.
//  - The header must stay at Letter content width, or its right-hand contact column
//    moves AFTER the experience in the reading order. So the page gets an extra
//    right margin of (40cm - Letter width) and `wd-section` lets each section
//    overflow it (width: 100% + wd-extra).
//  - Workday DROPS THE LAST LINE OF EACH PAGE: one page of free height (height: auto).
// Families apply it with ONE line right after their `#set page(...)`:
//     #set page(..wd-page) if workday
// (`set` inside `if {}` is block-scoped in Typst, so it must be the `if` suffix form.)
// Assumes a US-Letter family (21.59cm). The right margin is the family's own side
// margin x plus the extra width: a family whose x is not 1.5cm uses
//     #set page(..wd-page-x(2.0cm)) if workday
// (same x as its own page margin; avant-poster passes its `mx`).
#let wd-extra = 40cm - 21.59cm
#let wd-page-x(x) = (width: 40cm, height: auto, margin: (right: wd-extra + x))
#let wd-page = wd-page-x(1.5cm)
// Opt-in accent band: a solid, text-free vertical strip down the LEFT page edge,
// full page height. Use it as `#set page(background: accent-band(accent)) if band`.
// It lives in the page background, outside the text flow, and carries no text, so
// extraction (default and -layout) is identical with and without it. Not checked at
// compile time: `width` (8mm) + 4mm clearance = 12mm of left margin is required; the
// eligible families all have >= 15mm, and pick_design.py --band gates the family list.
#let accent-band(c, width: 8mm) = place(left + top,
  rect(width: width, height: 100%, fill: c, stroke: none))
// Verification markers — PURE METADATA, no layout effect. `head-mark` tags an
// entry head / skill label and `sec-mark` a section title with their page and
// position; scripts/verify.py reads them with `typst query` (<vitae-head>,
// <vitae-sec>) to measure grouping (head -> sub-lines vs sub-lines -> next
// block), date adjacency and duplicate names. They never move a line.
// `part-mark` tags the two other cells of an `entry` (<vitae-part>): the date
// cell ("date") and the line under the head ("org": org and/or descriptor),
// each with its page, the x/y where its first glyph starts and the measured
// size of the cell content. verify.py finds the date's words in the PDF BY
// POSITION from it (never by guessing what a date looks like) and checks the
// order pdftotext reads them in. An entry head carries `dated`: false when
// the entry was given no date, so "no date marker" is told apart from "a lib
// without part markers".
#let head-plain(c) = if type(c) == str { c } else if c == [ ] { " " } else if c.has("text") { c.text } else if c.has("body") { head-plain(c.body) } else if c.has("child") { head-plain(c.child) } else if c.has("children") { c.children.map(head-plain).join("") } else { "" }
// `expected: true` or `expected: "YYYY-MM"` (entry only) declares a date that is an expected / planned one (a degree
// not yet earned): the mark then carries `expected` (as given) and the date text as `dates`; verify.py compares them
// with today (the year for `true`, the month for "YYYY-MM").
#let head-mark(kind, label, org: none, dated: none, expected: false, dates: none, first: none) = context [#metadata((
  kind: kind, text: head-plain(label), org: if org == none { "" } else { head-plain(org) },
  page: here().position().page, x: here().position().x.pt(), y: here().position().y.pt())
  + if dated == none { (:) } else { (dated: dated, anchor: true) }
  + if expected != false and expected != none { (expected: expected, dates: if dates == none { "" } else { head-plain(dates) }) } else { (:) }
  + if first != none { (first: head-plain(first)) } else { (:) }) <vitae-head>]
#let part-mark(kind, c, extra: (:)) = context {
  let p = here().position()
  let m = measure(c)
  [#metadata((kind: kind, text: head-plain(c), page: p.page, x: p.x.pt(), y: p.y.pt(),
    w: m.width.pt(), h: m.height.pt()) + extra) <vitae-part>]
}
// The separator content as given, minus its outer spaces (sequence ends or
// plain-text padding); styling and non-text content (a box, a glyph) are kept.
#let trim-sep(c) = {
  if c == none { return none }
  if type(c) == str { return c.trim() }
  let blank(k) = k == [ ] or (k.has("text") and type(k.text) == str and k.text.trim() == "")
  let kids = if c.has("children") { c.children } else { (c,) }
  while kids.len() > 0 and blank(kids.first()) { kids = kids.slice(1) }
  while kids.len() > 0 and blank(kids.last()) { kids = kids.slice(0, -1) }
  if kids.len() == 0 { none } else { kids.join() }
}
#let has-text(c) = { let t = if c == none { none } else { head-plain(c) }; type(t) == str and t.trim() != "" }
// `page-margin(k, odd)` — the resolved margin `k` ("left", "right", "top" or "bottom") of the page in force at the
// call (call it inside a `context`): auto -> Typst's 2.5/21 x shorter side; ratios against the page size;
// inside/outside by page parity (`odd`: the page number is odd). workday: a continuous page (height auto) is as tall as wide.
#let page-margin(k, odd) = {
  // `page.width`/`page.height` stay as set under `flipped: true`: swap them to the page as laid out. A side set to
  // auto takes the other's value (both auto: A4's width), so the ratio arithmetic below never meets `auto`.
  let (sw, sh) = if page.flipped { (page.height, page.width) } else { (page.width, page.height) }
  let pw = if sw == auto { if sh == auto { 210mm } else { sh } } else { sw }
  let ph = if sh == auto { pw } else { sh }
  let dflt() = 2.5 / 21 * calc.min(pw, ph)
  let res(v, full) = if v == auto { dflt() }
    else if type(v) == ratio { v * full }
    else if type(v) == relative { v.length.to-absolute() + v.ratio * full }
    else { v.to-absolute() }
  let m = page.margin
  let full = if k in ("top", "bottom") { ph } else { pw }
  if type(m) != dictionary { return res(m, full) }
  let alt = if k == "left" { if odd { "inside" } else { "outside" } }
    else if k == "right" { if odd { "outside" } else { "inside" } } else { none }
  let ax = if k in ("left", "right") { "x" } else { "y" }
  for key in (k, alt, ax, "rest") {
    if key != none and key in m { return res(m.at(key), full) }
  }
  dflt()
}
// `bullet-marked` tags a list marker (<vitae-bullet>): the page, the x/y where the
// bullet starts and `bottom`, the y of the content bottom of that page (page height minus its bottom margin; absent on a
// continuous page), which tells verify.py where a bullet may go on at the next page. verify.py finds each bullet's lines by position from it, to FAIL a
// wrapped bullet whose last line is a few characters alone. `list-marker` carries it (only for
// `#set list(marker: ..)`); a family drawing its own list marker wraps it: `marker: bullet-marked(box(..))`.
// `drawn-marker` itself is untagged: it is also the inline separator dot of contact lines. A separator BETWEEN two items
// of a line that is followed by more text is a real glyph (`languages` inline: "•" with 0.5em either side), not a drawn
// shape: poppler's default `pdftotext` (geometric block sort) cuts a line at a glyph-less gap wider than about 0.35em
// and reads the right-hand piece after the next heading; a glyph in the gap keeps it one line up to 0.7em either side.
#let bullet-marked(c) = [#context [#metadata((text: "", kind: "bullet",
  page: here().position().page, x: here().position().x.pt(), y: here().position().y.pt())
  + if page.width == auto or page.height == auto { (:) } else {
    let ph = if page.flipped { page.width } else { page.height }
    (bottom: (ph - page-margin("bottom", calc.odd(here().page()))).pt()) }) <vitae-bullet>]#c]
// `summary: true` (a `section` argument, see wd-section) declares the section as the summary / profile: the mark
// then carries `summary`, and verify.py WARNs a figure of it repeated in a bullet.
#let sec-mark(t, summary: false) = context [#metadata((
  text: head-plain(t), page: here().position().page, x: here().position().x.pt(), y: here().position().y.pt())
  + if summary { (summary: true) } else { (:) }) <vitae-sec>]

// ONE emitter per title: lib `section()` itself emits `sec-mark` (so a CV is measured however its family wraps
// `section`), unless the title came through `wd-section`, which already emitted it (it reads `summary:`) and says so
// in `sec-marked` while its `f` runs. A family that draws its own `section` (no lib `section()` inside) is marked by
// `wd-section` alone.
#let sec-marked = state("sec-marked", false)

// Wrap a family's own `section` so workday mode drops the Profile/Summary and
// records the section name. Call once, right after the family defines `section`:
//     #let section = wd-section(section)
// Identity when the flag is absent.
// `summary: true` is read here, so no family's `section` needs to know it.
#let wd-section(f) = if not workday {
  (t, body, summary: false, ..args) => {
    sec-mark(t, summary: summary); sec-marked.update(true); f(t, body, ..args); sec-marked.update(false)
  }
} else {
  (t, body, summary: false, ..args) => if wd-norm(t) in wd-omit or (wd-norm(t) in wd-projects and wd-norm(t) not in wd-keep-names) { none } else {
    wd-section-name.update(t)
    block(width: 100% + wd-extra, f(t, body, ..args))
  }
}

// section — the section block: heading, optional rule, then the body, all in ONE unbreakable block (the section is never
// split across pages, and the heading is never left alone at a page bottom). A family either defines its own `section`
// or builds on this one: `#let section = wd-section(section.with(...))`. It never chooses a colour, size or face:
// `title-st` styles the heading, `stroke` is the rule's stroke (e.g. `0.6pt + soft`), `mark` is an optional leading
// inline device already styled by the caller (any small glyph or drawn box; the library prescribes no shape).
//   rule: "above"  a full-width rule ABOVE the heading (the boundary device of most families); `above-gap` sits between
//                  rule and heading. The default.
//         "inline" NO rule above: heading, then a thin rule filling the REST of the heading's own line, centred on the
//                  text's x-height middle (`lift`: a length above the baseline; DEFAULT auto = half the x-height of `title-st`). Saves the rule line's height; verify counts
//                  a rule that starts on the heading line to the right of the text as the boundary device.
//         none     no rule (whitespace only; verify FAILs a page with no device at all).
//
// Opt-in page-skeleton axes of `section` (each DEFAULT keeps the rendering above exactly; a non-default value is recorded
// with `note-axis`):
//   boundary:      auto (DEFAULT: the document state, `set-boundary`, itself "family") | "family" (whatever `rule` says) |
//                  "rule-inline" (the rule on the title's own line, as `rule: "inline"`) |
//                  "rule-baseline" (that rule, its bottom edge ON the title's baseline, no lift) |
//                  "rule-centered" (title centred, a rule each side, both centred on the x-height; not with `hang`) | "rule-above" |
//                  "rule-below" (hairline under the title: only on the user's explicit request, `requested: true`) |
//                  "bar" (short thick accent bar above the title) | "band" (full-width tinted rectangle behind the title) |
//                  "tick" (vertical accent bar, ~2pt, at the left of the title, as tall as it) | "none" (whitespace only).
//                  `accent` is the colour of bar/band/tick (default: the colour of `stroke`).
//   heading-case:  "normal" (DEFAULT) | "smallcaps" | "upper" (both tracked).
//   heading-place: "above" (DEFAULT) | "hang": the title sits in a left column `hang-width` wide, level with the first line
//                  of the body, which is to its right. Gap/rhythm handling is unchanged (`above`, `rhythm`, `airy`).
//                  CAVEAT: pdftotext reads a hung title after the first line of its body, so a hung heading fails verify's
//                  reading-order gate; the option stays for a document that accepts that, no shipped family uses it.
//
// `device` — the ONE extension point for a family's own boundary mark (keyline, kicker, slab, lozenge, clause number,
// gutter rail...): a function `(title, accent, height) => content` that returns the whole heading, title included.
//   title   the heading text, only case-transformed (`heading-case`): the device styles it (face, size, colour) itself.
//   accent  the colour `accent` resolves to (the `accent` argument, else the colour of `stroke`).
//   height  the measured height of the heading as `title-st` would set it (a length).
// With `boundary: "family"` (the state default) the device is what is drawn, and `rule`, `mark`, `title-st` are ignored; with any
// other `boundary` the drawn boundary REPLACES the device and the title is set with `title-st`, so give a `title-st`
// that reads on the page (never the reversed-out style a band or slab device uses). The lib keeps placement, case,
// hang, rhythm (`above`, `below`, `rhythm`) and the axis metadata. `hang-default: true` says the family's own heading
// already hangs: `heading-place: "hang"` is then not recorded as an axis.
#let heading-cases = ("normal", "smallcaps", "upper")
#let heading-places = ("above", "hang")
#let case-heading(t, mode) = {
  if mode == "upper" { text(tracking: 0.08em, upper(t)) }
  else if mode == "smallcaps" { text(tracking: 0.04em, smallcaps(t)) } else { t }
}
// band-fill — `accent` at about 15% over white, raised when the accent is light so the band stays at least 30 luma levels
// under white (the fill gate's RULE_CONTRAST is 20); mixed in sRGB so the luma drop is exactly share * (255 - luma(accent)).
#let band-fill(accent) = {
  let c = rgb(accent).components(alpha: false).map(x => x / 100%)
  let y = 0.299 * c.at(0) + 0.587 * c.at(1) + 0.114 * c.at(2)
  let share = calc.min(1.0, calc.max(0.15, 30 / 255 / calc.max(1 - y, 0.01)))
  color.mix((white, (1 - share) * 100%), (rgb(accent), share * 100%), space: rgb)
}
#let section(t, body, rule: "above", stroke: auto, title-st: auto,
             mark: none, mark-gap: 7pt, lift: auto, inline-gap: 8pt, above: 16.5pt, above-gap: 4pt, below: 8pt,
             rhythm: 1.0, airy: false, boundary: auto, heading-case: "normal", heading-place: "above",
             hang-width: 2.8cm, hang-gap: 0.4cm, accent: auto, device: none, hang-default: false, summary: false, requested: false) = {
  assert(rule in ("above", "inline", none), message: "section: rule is \"above\", \"inline\" or none")
  assert(boundary == auto or boundary in section-boundaries, message: "section: boundary is auto or one of " + section-boundaries.join(", "))
  assert(heading-case in heading-cases, message: "section: heading-case is \"normal\", \"smallcaps\" or \"upper\"")
  assert(heading-place in heading-places, message: "section: heading-place is \"above\" or \"hang\"")
  // the verification mark (see `sec-marked`): emitted here unless `wd-section` already did
  context if not sec-marked.get() { sec-mark(t, summary: summary) }
  context {
    let requested = requested or (boundary in (auto, "rule-below") and boundary-requested-state.get())
    let boundary = if boundary == auto { boundary-state.get() } else { boundary }
    // stroke / title-st auto: the lib default, or the colour the accent role gives the rule / heading (`set-accent-role`);
    // the device and the bar / band / tick take the role's rule colour once `set-accent-role` was called
    let role = accent-role-state.get().used
    let stroke = if stroke != auto {
      let c = accent-force("rule")
      if c == none or stroke == none { stroke } else {
        let s0 = std.stroke(stroke); std.stroke(paint: c, thickness: s0.thickness, cap: s0.cap, join: s0.join, dash: s0.dash) }
    } else {
      let c = accent-auto("rule"); if c == none { 0.6pt + luma(190) } else { 0.6pt + c } }
    let title-st = if title-st != auto { force-colour(title-st, "heading") } else {
      let c = accent-auto("heading"); if c == none { it => text(weight: "bold", it) } else { it => text(weight: "bold", fill: c, it) } }
    let hang = heading-place == "hang"
    // the rule that is really drawn: `boundary` overrides `rule` unless it is "family"; "inline" cannot hang
    let dev = device != none and boundary == "family"
    let r = if dev { none } else if boundary == "family" { rule } else if boundary == "rule-above" { "above" } else if boundary == "rule-inline" { "inline" }
      else if boundary == "rule-baseline" { "baseline" } else if boundary == "rule-centered" { "centered" } else { none }
    if hang and r in ("inline", "baseline", "centered") { r = none }
    // the role wins over `accent:` (families always pass their own as a default, so `accent:` is only the pre-role
    // fallback); with neither, the stroke's paint (none stroke: black, nothing is drawn with it unless a bar / band asks)
    let acc = if role { accent-on("rule") } else if accent != auto { accent } else {
      let pt = if stroke == none { auto } else { std.stroke(stroke).paint }
      if pt == auto { black } else { pt }
    }
    // a none stroke draws no rule (`line` itself rejects none)
    let hr = if stroke == none { none } else { line(length: 100%, stroke: stroke) }
    // lift auto: the rule is centred on the x-height middle of the title face (half its x-height), whatever the face
    let lift = if lift != auto { lift } else {
      measure(title-st(text(top-edge: "x-height", bottom-edge: "baseline")[x])).height / 2 }
    // rule-baseline: the rule's bottom edge on the baseline (the line is centred on its own axis, so raise it by half its weight)
    let th = if stroke == none { 0pt } else { let t = std.stroke(stroke).thickness; if t == auto { 1pt } else { t } }
    let ttl = { if mark != none { mark; h(mark-gap) }; title-st(case-heading(t, heading-case)) }
    let boxed = if dev {
        device(case-heading(t, heading-case), acc, measure(title-st(case-heading(t, heading-case))).height)
      } else if boundary == "band" { block(width: 100%, fill: band-fill(acc), inset: (x: 4pt, y: 3pt), ttl) }
      else if boundary == "tick" { block(stroke: (left: 2pt + acc), inset: (left: 6pt, y: 1pt), ttl) } else { ttl }
    let note = {
      note-axis("boundary", boundary)   // every section, "family" included: verify reads whether a declared "none" covers them all
      if boundary == "rule-below" and requested { note-axis("boundary-requested", "true") }
      if heading-case != "normal" { note-axis("heading-case", heading-case) }
      if hang and not hang-default { note-axis("heading-place", "hang") }
    }
    let ab = above * rhythm * if airy { 1.25 } else { 1 }
    if hang {
      block(breakable: false, above: ab, below: 0pt)[
        #note
        #if r == "above" { hr; v(above-gap * rhythm) }
        #if boundary == "bar" { rect(width: 1.2cm, height: 3pt, fill: acc, stroke: none); v(above-gap * rhythm) }
        #grid(columns: (hang-width, 1fr), column-gutter: hang-gap, align: top,
              { boxed; if boundary == "rule-below" { v(2pt * rhythm); hr } },
              block(above: 0pt, below: 0pt, width: 100%, body))
      ]
    } else {
      block(breakable: false, above: ab, below: 0pt)[
        #note
        #if r == "above" { hr; v(above-gap * rhythm) }
        #if boundary == "bar" { rect(width: 1.2cm, height: 3pt, fill: acc, stroke: none); v(above-gap * rhythm) }
        #if r == "centered" {
          // a title that wraps, or leaves under ~2em of rule on a side, draws the inline rule instead (no stubs)
          layout(size => if measure(boxed).width + 2 * (inline-gap + 2em.to-absolute()) > size.width {
            boxed; h(inline-gap); box(width: 1fr, height: 0pt, baseline: -lift, hr)
          } else {
            box(width: 1fr, height: 0pt, baseline: -lift, hr); h(inline-gap); boxed; h(inline-gap); box(width: 1fr, height: 0pt, baseline: -lift, hr)
          })
        } else {
          boxed
          if r == "inline" { h(inline-gap); box(width: 1fr, height: 0pt, baseline: -lift, hr) }
          if r == "baseline" { h(inline-gap); box(width: 1fr, height: 0pt, baseline: -th / 2, hr) }
        }
        #if boundary == "rule-below" { v(2pt * rhythm); hr }
        #v(below * rhythm)
        #block(above: 0pt, below: 0pt, width: 100%, body)
      ]
    }
  }
}

// page-margins — the page margin dictionary for `#set page(margin: page-margins("wide"))`.
//   "family" (DEFAULT) returns `family` (the family's own margin, any value `margin:` takes) and records nothing;
//   "narrow" 1.5cm left/right, 1.2cm top/bottom (matches core.md >= 1.5cm horizontal / >= 1.2cm vertical) |
//   "regular" 2cm | "wide" 2.6cm left/right, 1.8cm top/bottom |
//   "asym" left 3.4cm, right 1.6cm, top/bottom 1.6cm.
// The axis is recorded by `margins-axis(kind)` (content: place it once in the body) or by `page-frame(margins:)`.
#let page-margin-kinds = ("family", "narrow", "regular", "wide", "asym")
#let page-margins(kind, family: 2cm) = {
  assert(kind in page-margin-kinds, message: "margins is one of " + page-margin-kinds.join(", "))
  if kind == "narrow" { (left: 1.5cm, right: 1.5cm, top: 1.2cm, bottom: 1.2cm) }
  else if kind == "regular" { (left: 2cm, right: 2cm, top: 2cm, bottom: 2cm) }
  else if kind == "wide" { (left: 2.6cm, right: 2.6cm, top: 1.8cm, bottom: 1.8cm) }
  else if kind == "asym" { (left: 3.4cm, right: 1.6cm, top: 1.6cm, bottom: 1.6cm) }
  else { family }
}
#let margins-axis(kind) = if kind != "family" { note-axis("margins", kind) }

// page-frame — lays the page body out as one column or two.
//   layout: "single" (DEFAULT: just `head` then `main`) | "sidebar-left" | "sidebar-right": `side` goes in a column
//           `side-width` wide (a ratio or a length) on that side, `main` in the rest, `gutter` between them. Emission
//           (reading) order follows the layout: the sidebar first when it is on the left, last when on the right, each
//           column contiguous.
//   head:   the name block. `head-in: "above"` (DEFAULT) spans both columns above them; "side" puts it at the top of the
//           sidebar column (single layout: always above).
//   margins: recorded with `margins-axis` (the page margin itself is set by the caller with `page-margins`).
// Text sidebars (the sidebar-* layouts) fail verify's reading-order gate (default and -layout modes): extractors re-sort the columns; vary no longer draws them.
#let page-layouts = ("single", "sidebar-left", "sidebar-right")
#let page-frame(layout: "single", side-width: 30%, gutter: 0.9cm, side: none, main: none, head: none,
                head-in: "above", head-gap: 0pt, margins: "family") = {
  assert(layout in page-layouts, message: "layout is one of " + page-layouts.join(", "))
  assert(head-in in ("above", "side"), message: "head-in is \"above\" or \"side\"")
  margins-axis(margins)
  if layout != "single" { note-axis("layout", layout) }
  // measured: with the sidebar on the right, pdftotext (plain) reads a right-flushed date of the main column apart from
  // its role (after the bullets), though the org line runs under it; `entry` then sets every date inline
  if layout == "sidebar-right" { sidebar-right-state.update(true) }
  // measured: a column this narrow wraps its skills rows, so the gap between two rows must exceed the gap between the
  // wrapped lines of one row (`srow`)
  if layout != "single" { narrow-columns-state.update(true) }
  let in-side = layout != "single" and head-in == "side"
  if head != none and not in-side { block(above: 0pt, below: head-gap, width: 100%, head) }
  if layout == "single" { main } else {
    let s = if in-side { { block(above: 0pt, below: head-gap, width: 100%, head); side } } else { side }
    let sw = side-width
    // a block's leading spacing is dropped at the top of a grid cell, so the first section of each column would lose the
    // gap above it that every section has in a single column: the grid itself keeps 1.4em under the head (the larger
    // of that and the head's own `below` applies)
    block(above: 1.4em, below: 0pt, width: 100%, if layout == "sidebar-left" {
      grid(columns: (sw, 1fr), column-gutter: gutter, align: top, s, main)
    } else {
      grid(columns: (1fr, sw), column-gutter: gutter, align: top, main, s)
    })
  }
}

// Workday recognises an in-progress job ONLY when its end is the English word
// "Present" (references/workday.md rule 6): any localised word ("présent",
// "aujourd'hui", "actualidad"...) leaves Location empty, never ticks "I
// currently work here" and invents an end date. A trailing present-type word
// in a STRING date run is rewritten to "Present"; content is left untouched.
#let wd-present-re = regex("(?i)\\b(?:present|current|now|présent|aujourd['’]hui|à ce jour|en cours|actualidad|presente|atual|atualidade|oggi|heute|derzeit)$")
// French « févr. » is not recognised (Workday falls back to January); the full
// « février » is (references/workday.md rule 9).
#let wd-present(d) = if type(d) == str { d.trim().replace(wd-present-re, "Present").replace(regex("(?i)\bfévr\."), "février") } else { d }

// entry-clr / entry-above — the two measured quantities `entry` and `employer-role` share (both need a
// `context`): `entry-clr` is the smallest role-baseline -> org-line-top distance at which the role row's
// descender box and the org line's ascender box do not touch; `entry-above` is the gap ABOVE an entry
// (`above` as given, else the formula below, never scaled by `rhythm` here: the caller scales an explicit one).
#let entry-clr(role-st, date-st, org-st, meta-size) = {
  let ht(c) = measure(c).height
  let dsc(st) = ht(st(text(top-edge: "baseline", bottom-edge: "descender")[gy]))
  let o(t) = ht(text(size: meta-size, org-st(text(top-edge: t, bottom-edge: "baseline")[Hd])))
  calc.max(dsc(role-st), dsc(date-st)) + o("ascender") - o("cap-height")
}
#let entry-above(above, clr, gap, lift, grp: 0pt) = {
  // The list-item gap (`#set list(spacing:)`, the leading when unset): the entry gap is at least 1.25x it
  // (+0.1em), so line leading < item gap < entry gap holds (the gate wants the entry gap >= 1.2x the
  // largest gap inside an entry). `grp`: the extra gap a `grp-gap` adds inside a role (the largest gap inside
  // it is then the list gap + `grp`), so a role boundary still clears 1.2x it.
  let li-gap = (if list.spacing == auto { par.leading.to-absolute() } else { list.spacing.to-absolute() }) + grp
  if above != auto { above } else {
    calc.max(1.4 * par.leading.to-absolute(), clr + gap.to-absolute() + lift.to-absolute(),
             1.25 * li-gap + 0.1em.to-absolute())
  }
}

// ---------------------------------------------------------------- entries
// entry — the ONE experience/education entry mechanic, and the only place the
// emission order is decided:
//
//     role (left)  →  date (right, same grid ROW)  →  org + descriptor line
//
// Both verified conditions of the orphaned-date trap live in that order
// (references/ats.md): (a) a line of text comes AFTER the date in the emission
// order — the org/descriptor line below; (b) the caller passes a date run as
// WIDE as the others on the page ("2015 – 2019", never a bare "2019"). Never
// reorder the three, and never un-align a date to fix an extraction problem:
// one date convention per document.
//
// EDUCATION USES THIS SAME HELPER. A separate education shape is what put one
// date mid-line while every other date was flush right; that workaround is
// retired.
//
// Styling is injected as `it => …` functions so the family owns every visual
// decision (which element carries the accent, the sizes, the faces) while the
// order and the grid stay here. Defaults reproduce the neutral entry.
#let entry(role, org, dates, note,
           role-st: it => text(size: 11pt, weight: "bold", it),
           date-st: auto,
           org-st: auto,
           note-st: auto,
           sep: auto, meta-size: 9pt, gap: 1.5pt,
           above: auto, lift: 0.1em, below: 5.5pt, rhythm: 1.0, expected: false,
           // date-inline: true forces the inline date (one consistent date style per document; inline is the extractor-safe form)
           date-inline: false,
           // date-place: auto (DEFAULT: the document state, `set-date-place`, itself "right" by default), "right" (the
           // automatic right-flush / inline rule below), "inline" (date on the HEAD line after the role), or "meta"
           // (date on LINE 2 with org/location: ATS-safe, never collapses to Role — Date).
           date-place: auto,
           // OPT-IN LAYOUTS (every default below is today's rendering):
           // date-place "above": the date range on its own small line ABOVE the first line;
           // date-place "gutter": the dates in a left column of `gutter-width`, right-aligned, the lines and `body` in the
           // right column (a long date wraps inside the gutter). Reading order: date, then the lines.
           // entry-order "org-first": the org/employer line (with the date, when date-place is right or inline) first,
           // the role in the second line. role-first is the default.
           // meta-style: how the org/note line looks when the caller passes no org-st / note-st: "family" (DEFAULT: the
           // lib's own), "muted" (grey), "italic" (body colour, italic) or "plain" (body colour, roman).
           // body: content set after the lines (in the right column with "gutter"); none = the caller sets it after.
           // label: a short degree label (BS, MSc, PhD, DEC...) in a left column of `label-width` (auto: `set-label-width`, else the
           // widest label of the document + 0.6em, 0.8 to 3 cm),
           // the lines and `body` in the right column, so the second row and the bullets line up under the institution. The
           // label is emitted BEFORE the lines (an extractor reads "PhD Princeton University"); the full degree name stays in
           // the role / org text. Put the bullets in `body:` to indent them. Not combinable with date-place "gutter" (two
           // left columns): asserted. `label-st`: `it => ...`, default 9pt bold.
           entry-order: auto, meta-style: auto, gutter-width: auto, body: none,
           label: none, label-width: auto, label-st: auto) = context {
  assert(label == none or date-place != "gutter" and (date-place != auto or date-place-state.get() != "gutter"),
    message: "entry: label (degree column) cannot be combined with date-place \"gutter\": two left columns")
  assert(label == none or type(label) in (str, content), message: "entry: label is a short string or content")
  assert(label-width == auto or type(label-width) == length and label-width >= 0.8cm and label-width <= 3cm,
    message: "entry: label-width is auto or a length between 0.8cm and 3cm")
  assert(date-place == auto or date-place in ("right", "inline", "meta", "above", "gutter"),
    message: "entry: date-place must be auto, \"right\", \"inline\", \"meta\", \"above\" or \"gutter\"")
  assert(entry-order == auto or entry-order in entry-orders, message: "entry: entry-order must be auto, \"role-first\" or \"org-first\"")
  let entry-order = if entry-order == auto { entry-order-state.get() } else { entry-order }
  let es = entry-sep-state.get()
  let paren-date = sep == auto and es == "paren"
  let sep = if sep != auto { sep } else if es == "pipe" [ | ] else if es == "dot" [ · ] else if es == "paren" [, ] else [ — ]
  assert(meta-style == auto or meta-style in meta-styles,
    message: "entry: meta-style must be \"family\", \"muted\", \"italic\" or \"plain\"")
  // auto: the document state (`set-meta-style`), which then also recolours / restyles the family's org-st / note-st
  let meta-doc = meta-style == auto and meta-style-state.get() != "family"
  let meta-style = if meta-style == auto { meta-style-state.get() } else { meta-style }
  let gutter-width = if gutter-width == auto { gutter-width-state.get() } else { gutter-width }
  let date-place = if date-place == auto { date-place-state.get() } else { date-place }
  // style defaults: the lib's own, the accent role's date colour (once `set-accent-role` was called), `meta-style`'s grey /
  // italic / roman for the org and note lines; a function the caller passes always wins
  let date-st = if date-st != auto { force-colour(date-st, "date") } else {
    let c = accent-auto("date")
    if c == none { it => text(size: 9pt, weight: "bold", it) } else { it => text(size: 9pt, weight: "bold", fill: c, it) } }
  let date-st = date-style-apply(date-st)
  let meta(weight) = if meta-style == "muted" { it => text(weight: weight, fill: luma(110), it) }
    else if meta-style == "italic" { it => text(weight: weight, style: "italic", it) }
    else { it => text(weight: weight, style: "normal", it) }
  let meta-wrap(st) = if not meta-doc { st } else if meta-style == "muted" { it => st(text(fill: luma(110), it)) }
    else if meta-style == "italic" { it => st(text(style: "italic", it)) } else { it => st(text(style: "normal", it)) }
  let org-st = if org-st != auto { meta-wrap(org-st) } else if meta-style == "family" { it => text(weight: "semibold", it) } else { meta("semibold") }
  let note-st = if note-st != auto { meta-wrap(note-st) } else if meta-style == "family" { it => it } else { meta("regular") }
  let org-st = {
    let os = org-style-state.get()
    if os == "family" { org-st } else if os == "italic" { it => org-st(text(style: "italic", it)) }
    else { it => org-st(text(tracking: 0.04em, upper(it))) }
  }
  // `rhythm` (the family's `#let rhythm`) stretches the inter-block gaps of the entry (`above`,
  // `below`); `gap` and `lift` are font clearances inside it and stay as given.
  let below = below * rhythm
  let above = if above == auto { auto } else { above * rhythm }
  // In-head spacing, measured from the faces in use (no ambient block spacing:
  // the head row is wrapped so `par.spacing` never lands between role and org).
  // `clr` is the smallest role-baseline -> org-line-top distance at which the
  // role row's descender box and the org line's ascender box (what pdftotext
  // boxes) do not touch; `gap` is the clearance kept on top of it. Both
  // reading-order conditions depend on that box gap staying > 0.
  let clr = entry-clr(role-st, date-st, org-st, meta-size)
  // Gap ABOVE the entry (to the previous entry's last line): at least 1.4x the
  // body leading (the gap between two wrapped lines inside the entry; a clearly
  // larger step than the bullet pitch, still below the section gap), at
  // least the role -> org distance plus `lift` (the previous entry's last line
  // usually has descenders, the role line usually none), so the head never
  // sits closer to the previous entry than to its own org line.
  // The list-item gap (`#set list(spacing:)`, the leading when unset): the entry gap is at least 1.25x it
  // (+0.1em), so line leading < item gap < entry gap holds, with the entry still reading as one unit
  // (the gate wants the entry gap >= 1.2x the largest gap inside an entry) when a family opens its
  // item gap above its leading.
  let ab = entry-above(above, clr, gap, lift)
  // with a label the whole entry sits in the right cell: the outer block carries the gaps, the inner blocks none
  let (ab-in, below-in) = if label != none { (0pt, 0pt) } else { (ab, below) }
  let dated = has-text(dates)
  let note = if type(note) in (str, content) or note == none { note } else [#note]   // an int / length note is content, as before
  let date-inline = date-inline or date-place == "inline"
  let line = [#org-st(org)#if has-text(note) [#note-st([#if has-text(org) [#sep]#note])]]
  let has-line = has-text(org) or has-text(note)
  // DATE ANCHOR. pdftotext — and the ATS extractors that cluster lines the
  // same way — reads a right-flushed date in place only when a text line set
  // under it overlaps its x-range; otherwise the date is a column of its own,
  // emitted after the org line, the next entry, or at the very end of the
  // page (references/ats.md, Entry-with-no-bullets trap). The one line that
  // reliably anchors it is the entry's own org/descriptor line running under
  // the date (measured: bullets that reach under it still let a short org
  // line be read first). So the decision is LOCAL to the entry: unless that
  // line is one line that runs under the date (see the test below), the date is set INLINE after
  // the role, on the role line — one line, which every extractor reads in
  // order; the separator stays on the role line and the date is one box, so a
  // wrap never opens a line with the separator. Inputs are natural widths
  // (`measure`) and the column width (`layout`), never a position: the answer
  // does not depend on the page, the layout converges, each entry is O(1).
  let anchored = dated
  let sc = trim-sep(sep)
  let date-disp = if paren-date [(#date-st(dates))] else { date-st(dates) }
  let date-mark(inline) = part-mark("date", if inline { date-disp } else { date-st(dates) }, extra: if inline { (inline: true) } else { (:) })
  // the inline separator and date never make the role line taller than the
  // role alone: their line box is cut to the role's own height above baseline
  let ascent = measure(role-st(text(bottom-edge: "baseline")[H])).height
  let head(inline) = grid(columns: (1fr, auto), align: (left + bottom, right + bottom),
    if inline [#head-mark("entry", role, org: org, dated: dated, expected: expected, dates: dates)#role-st(role)#text(top-edge: ascent,
      bottom-edge: "baseline")[#if paren-date [ #box[#date-mark(true)#date-disp]] else [#if sc != none [~#sc] #box[#date-mark(true)#date-st(dates)]]]]
    else [#head-mark("entry", role, org: org, dated: dated, expected: expected, dates: dates)#role-st(role)],
    if inline { [] } else if dated [#date-mark(false)#date-st(dates)] else { date-st(dates) })
  let plain = block(above: ab-in, below: below-in, sticky: true)[
    #block(spacing: 0pt, if not anchored { head(false) } else { layout(size => context {
      // right-flushed only when, measured: the role fits its cell on ONE line
      // (a wrapped role sets the date beside its LAST line), and the org line
      // is ONE line (no wrap: its first line is all of it) that runs under the
      // date. Anything else — no line, a short line, a line that wraps (its
      // first line may stop short of the date), a wrapping role — goes inline.
      let dw = measure(date-st(dates)).width
      let lw = if has-line { measure(text(size: meta-size, line)).width } else { 0pt }
      let right = not date-inline and not sidebar-right-state.get() and (measure(role-st(role)).width <= size.width - dw
        and lw >= size.width - dw + 0.5pt and lw <= size.width)
      head(not right)
    }) })
    #v(clr + gap)
    #text(size: meta-size)[#if has-line { part-mark("org", line) }#line]
  ]
  note-axis("date-place", date-place)
  // the accent role in force HERE (where the entry is coloured), "family" before any `set-accent-role`: an entry set before a
  // late setter and one after it report different values, which verify's mixed-values branch turns into a WARN
  note-axis("accent-role", if accent-role-state.get().used { accent-role-state.get().role } else { "family" })
  if entry-order != "role-first" { note-axis("entry-order", entry-order) }
  note-axis("meta-style", meta-style)
  // The opt-in layouts. The date's mark is flagged `inline` (verify then reads the date by position, whatever the
  // column) and the entry's head mark comes FIRST, in the first cell, so the date is emitted before every line of text.
  // org-first and meta emit no `org` mark (there is no org line below a right-flushed date to anchor).
  let alt = date-place in ("above", "gutter", "meta") or (entry-order == "org-first" and has-line)
  let alt-block = {
    let org-first = entry-order == "org-first" and has-line
    let first-txt = if date-place == "above" and dated { dates } else if org-first { org } else { none }
    let hm = head-mark("entry", role, org: org, dated: dated, expected: expected, dates: dates, first: first-txt)
    let date-c = date-st(dates)
    let dm = if dated { part-mark("date", date-c, extra: (inline: true)) } else { [] }
    let dm-disp = if dated { part-mark("date", date-disp, extra: (inline: true)) } else { [] }
    let inline-date-frag = if not dated { [] }
      else if paren-date [ #box[#dm-disp#date-disp]]
      else [#if sc != none [#note-st([~#sc])] #box[#dm#date-c]]
    // gutter: the date's mark spans the whole gutter cell (placed at its left edge), so a date wrapped over several
    // lines is measured as one box and never reaches into the right column
    let dm-gutter = if dated { part-mark("date", box(width: gutter-width, date-c), extra: (inline: true)) } else { [] }
    let org-line = text(size: meta-size, line)
    let org-mk = if org-first or date-place == "meta" { [] } else { part-mark("org", line) }
    let role-line = role-st(role)
    let first = if org-first { org-line } else { role-line }
    let second = if org-first { role-line } else { [#org-mk#org-line] }
    let between = v(clr + gap)
    // par.spacing 0pt: the family's `par.spacing` (0.63em) must not land between role and org (the plain entry's head is a
    // grid, never a paragraph break), or the lines of one entry sit farther apart than the gap to the next entry.
    let lines = if not has-line { role-line } else { { set par(spacing: 0pt); [#first#between#second] } }
    if date-place == "gutter" {
      // baseline of the date on the first line's baseline (the first line is the role, or the org line when org-first)
      let cap(st) = measure(st(text(bottom-edge: "baseline")[H])).height
      let dy = if org-first { measure(text(size: meta-size, bottom-edge: "baseline")[H]).height } else { cap(role-st) } - cap(date-st)
      block(above: ab-in, below: below-in, sticky: true,
        grid(columns: (gutter-width, 1fr), column-gutter: 10pt, align: (right + top, left + top),
          [#hm#place(top + left, dm-gutter)#move(dy: if dy > 0pt { dy } else { 0pt }, date-c)],
          { lines; if body != none { body } }))
    } else if date-place == "above" {
      block(above: ab-in, below: below-in, sticky: true)[
        #{ set par(spacing: 0pt); hm; if dated [#dm#text(size: meta-size, date-c)#between]; lines }
        #if body != none { body }
      ]
    } else if date-place == "meta" {
      // meta: line 1 is role (or org when org-first), line 2 is org/location + date (or role + date when org-first).
      // Strictly linear, ATS-safe, never collapses to `Role — Date`.
      block(above: ab-in, below: below-in, sticky: true)[
        #{
          set par(spacing: 0pt)
          if org-first {
            [#hm#org-line#between#role-line#text(top-edge: ascent, bottom-edge: "baseline")[#inline-date-frag]]
          } else {
            [#hm#role-line#if has-line or dated {
              between
              if has-line [#org-line#text(size: meta-size)[#inline-date-frag]]
              else [#text(size: meta-size)[#box[#dm#date-c]]]
            }]
          }
        }
        #if body != none { body }
      ]
    } else {
      // org-first, date right or inline: the org line (+ note) and the date share the FIRST line. Right-flushed only
      // when measured to stay in reading order (the DATE ANCHOR rule above): the org line fits left of the date AND the
      // role line below runs under it; anything else sets the date inline after the org line.
      let inline-row = [#hm#org-line#if dated [#text(size: meta-size)[#inline-date-frag]]]
      let right-row = grid(columns: (1fr, auto), align: (left + bottom, right + bottom), [#hm#org-line], [#dm#date-c])
      block(above: ab-in, below: below-in, sticky: true)[
        #{
          set par(spacing: 0pt)
          if date-place == "inline" or not dated { inline-row } else { layout(size => context {
            let dw = measure(date-c).width
            let lw = measure(org-line).width
            let rw = measure(role-line).width
            if not sidebar-right-state.get() and lw + dw + 8pt <= size.width and rw >= size.width - dw + 0.5pt and rw <= size.width { right-row } else { inline-row }
          }) }
          between
          role-line
        }
        #if body != none { body }
      ]
    }
  }
  let labelled(inner) = {
    let lst = if label-st == auto { it => text(size: 9pt, weight: "bold", it) } else { label-st }
    let ltxt = head-plain(label)
    // auto width: the widest label of the whole document (each labelled entry emits its text as <vitae-degree-label>, read
    // back here) plus 0.6em, within 0.8 to 3 cm; the column holds the gap, so every labelled entry aligns
    let lw = {
      let w = label-width-state.get()
      let w = if label-width != auto { label-width } else { w }
      if w != auto { w } else {
        let all = query(<vitae-degree-label>).map(m => m.value) + (ltxt,)
        calc.min(3cm, calc.max(0.8cm, calc.max(..all.map(t => measure(lst(t)).width)) + 0.6em.to-absolute()))
      }
    }
    let cap(st) = measure(st(text(bottom-edge: "baseline")[H])).height
    let first-cap = if entry-order == "org-first" and has-line { measure(text(size: meta-size, bottom-edge: "baseline")[H]).height } else { cap(role-st) }
    let dy = first-cap - cap(lst)
    block(above: ab, below: below, sticky: true,
      grid(columns: (lw, 1fr), column-gutter: 0pt, align: (left + top, left + top),
        [#metadata(ltxt) <vitae-degree-label>#part-mark("label", box(width: lw), extra: (colw: lw.pt(), ltxt: ltxt))#move(dy: if dy > 0pt { dy } else { 0pt }, lst(label))],
        { inner; if body != none and not alt { body } }))
  }
  if not workday { if label != none { labelled(if alt { alt-block } else { plain }) } else if alt { alt-block } else if body != none { plain; body } else { plain } } else {
    // Workday parse-only copy: one field per line, Employer / Title / Dates
    // (education: School / Degree / Dates), then the descriptor line.
    // Volunteer/involvement/projects sections keep the plain entry.
    let sec = wd-section-name.get()
    if wd-keeps(sec) { plain; body } else {
      let note = if note != none and wd-is-edu(sec) { wd-nocity(note) } else { note }
      block(above: ab-in, below: below-in, sticky: true)[
        #par[#org-st(org)#linebreak()#role-st(role)#linebreak()#date-st(wd-present(dates))]
        #if note != none [
          #v(gap)
          #text(size: meta-size)[#note-st(note)]
        ]
      ]
      body
    }
  }
}

// employer — a multi-role employer: ONE employer line (name, place), then the roles
// stacked under it, indented. Use it when the same employer had 2+ roles or terms
// (promotion, co-op then full-time); a single role stays a plain `entry`.
//
//     #employer("Acme Corp", "Springfield, ST", rhythm: rhythm)[
//       #employer-role("Developer", "Full-time", "2022 – 2024", none, rhythm: rhythm)[
//         - Built the thing
//       ]
//       #employer-role("Developer Intern", "Co-op", "2021", none, rhythm: rhythm)[
//         - Built a smaller thing
//       ]
//     ]
//
// The employer line is `sticky` (never left alone at a page bottom) and is a plain
// line of text before the first role's date, so the reading order stays
// employer -> role -> date. Styling is injected like `entry`'s: `name-st` / `place-st`
// are `it => …` functions; the defaults are neutral: the name is 12pt bold, one step above the
// roles' 11pt bold, so the employer reads as the level above them.
#let employer(name, place, body, name-st: it => text(size: 12pt, weight: "bold", it),
              place-st: it => it, sep: auto, above: auto, below: 5pt, indent: 8pt, rhythm: 1.0) = context {
  let es = entry-sep-state.get()
  let sep = if sep != auto { sep } else if es == "pipe" [ | ] else if es == "dot" [ · ] else if es == "paren" [, ] else [ — ]
  // `above`: the gap over the employer line when it follows earlier content (an employer boundary reads
  // stronger than a role boundary, which reads stronger than a bullet gap): by default one step (1.35x)
  // over the role gap `employer-role` computes (grp-gap headroom included), scaled by `rhythm`; an explicit
  // one is scaled too. `below` stays tight: the line is glued to its first role.
  let ab = if above == auto { 1.35 * entry-above(auto, entry-clr(it => text(size: 11pt, weight: "bold", it),
    it => text(size: 9pt, weight: "bold", it), it => text(weight: "semibold", it), 9pt), 1.5pt, 0.1em,
    grp: 0.3em.to-absolute()) * rhythm } else { above * rhythm }
  block(above: ab, below: below * rhythm, sticky: true)[#head-mark("employer", name)#name-st(name)#if has-text(place) [#place-st([#sep#place])]]
  // the roles sit in one block: the first role's `above` is dropped at its start (it keeps the tight `below`
  // gap under the employer line), every later role's `above` is the regular entry gap
  block(above: 0pt, below: 0pt, width: 100%, pad(left: indent, body))
}

// employer-role — one role under an `employer`: an `entry` (title, employment type in the org
// slot, dates, optional descriptor) followed by its bullets, UNBREAKABLE as a unit
// like every entry (the section holds it whole; the gate counts a split as a FAIL).
// `kind` is the employment type ("Co-op", "Full-time", "Part-time"). Styling and the
// remaining parameters pass straight to `entry` (`role-st`, `date-st`, `org-st`,
// `note-st`, `rhythm`…). The gap above the role is the block's own `above` (the same value `entry`
// computes: Typst drops the `above` of a block's first child, so it cannot live inside the unbreakable
// block); `above:` overrides it, scaled by `rhythm` like `entry`'s. The first role under an `employer`
// loses it (start of the employer's block) and keeps the employer's tight `below`.
#let employer-role(title, kind, dates, note, body, above: auto, rhythm: 1.0, ..args) = context {
  let named = args.named()
  let g(k, d) = named.at(k, default: d)
  let clr = entry-clr(g("role-st", it => text(size: 11pt, weight: "bold", it)),
                      g("date-st", it => text(size: 9pt, weight: "bold", it)),
                      g("org-st", it => text(weight: "semibold", it)), g("meta-size", 9pt))
  let ab = entry-above(if above == auto { auto } else { above * rhythm }, clr, g("gap", 1.5pt), g("lift", 0.1em),
                       grp: 0.3em.to-absolute())
  block(breakable: false, above: ab, below: 0pt, width: 100%)[
    #entry(title, kind, dates, note, above: 0pt, rhythm: rhythm, ..args)
    #body
  ]
}

// grp / grp-gap — a run-in label for a group of bullets under one role, for a long
// role (about 6+ bullets over distinct areas) that should read as groups. The label
// opens the group's FIRST bullet; `grp-gap()` goes between groups, as a `v(..)` between
// list runs (it never splits a list, so the markers and spacing stay the list's own):
//
//     - #grp[Notifications] Restarted a stalled project
//     - Implemented alerts for orders
//     #grp-gap(rhythm: rhythm)
//     - #grp[Tools] Built an internal tool
//
// `sep` closes the label ("·", ":"); `st` styles it (default bold); `grp-gap`'s `gap` is scaled by `rhythm`
// (pass the family's `rhythm`).
#let grp(label, sep: none, st: it => text(weight: "bold", it)) = st([#label#if sep != none [~#sep]])
#let grp-gap(gap: 0.2em, rhythm: 1.0) = v(gap * rhythm)

// srow — the extraction-safe skills row: ONE paragraph per category, the label
// immediately followed by its items in the emission order. Verified failure
// modes this exists to avoid (references/ats.md): a multi-row grid extracts
// column-by-column and orphans every label; a fixed-width `#box` label column
// fuses label with values when the label fills it and wraps-then-interleaves
// when it doesn't; one `box(fill: …)` per item (the "chip" look) makes every
// box its own text cluster and the items interleave across rows.
//
// `label` is ALREADY-STYLED content — the shape of the row is the family's
// second clone marker and is never decided here. The three mechanical variants:
//   default        run-in: label and items on one flowing paragraph
//   brk: true      two-line: label alone on its line, items under it
//   hang: <len>    wrapped lines align under the label (bulleted rows)
// `above`/`below` given => the row becomes a block (needed for the two-line
// shape); left at `none` it stays a bare row: block spacing, with the gap ABOVE it
// max(par.spacing, 1.4 x leading) so wrapped rows stay visibly apart (verify: PROX_HIER).
#let srow(label, items, hang: 0pt, brk: false, brk-gap: none, above: none, lift: 0pt,
          below: none, label-fill: none) = {
  // label-fill: none (DEFAULT: the label is the family's already-styled content) or auto: the colour the accent role
  // gives a label (`set-accent-role`); the label text, and so the emission, is unchanged
  let label0 = label
  let label = if label-fill == auto { context { let c = accent-auto("label"); if c == none { label } else { text(fill: c, label) } } } else { label }
  let row = if brk and brk-gap != none {
    // two-line row set as two lines of one block: the label line sits
    // `brk-gap` over its items (tighter than the leading), so the label reads
    // as the head of ITS items, not as the tail of the row above. Same
    // emission order as the one-paragraph form: label, then items.
    block[#set par(spacing: 0pt); #par[#head-mark("skill", label0)#label]#v(brk-gap)#par(hanging-indent: hang, items)]
  } else {
    let body = if brk { [#head-mark("skill", label0)#label \ #items] } else { [#head-mark("skill", label0)#label #items] }
    par(hanging-indent: hang, body)
  }
  if above == none and below == none {
    // bare row: the gap to the row above is the paragraph spacing, but never under 1.4x the
    // leading, so a category whose items wrap keeps its rows visibly apart (verify: PROX_HIER)
    context block(above: calc.max(par.spacing.to-absolute(), 1.4 * par.leading.to-absolute()),
      below: par.spacing.to-absolute(), row)
  } else if above == auto {
    // `auto`: the gap to the row above is the body leading (+ `lift`), so a
    // row's own wrapped lines never sit farther apart than two rows do.
    context block(above: if narrow-columns-state.get() { calc.max(par.leading.to-absolute() + lift.to-absolute(), 2.2 * par.leading.to-absolute()) } else { par.leading.to-absolute() + lift },
      below: if below == none { auto } else { below }, row)
  } else {
    block(above: if above == none { auto } else { above },
          below: if below == none { auto } else { below }, row)
  }
}

// specline — the SPECIALITIES LINE: the mastered skills the facts support, set under the
// name/title in the header, before the profile. Two independent real CVs
// converged on this device; what it buys is that the 30-second scan gets the
// skills before it gets the prose, and retailoring per application becomes one
// line to edit.
//
// It is a FAMILY TRAIT, never universal — a device on all thirteen families is
// a new fingerprint for the tool, which is the opposite of the point. Only the
// families whose recipe declares it carry one, and each styles it its own way
// (case, separator, colour).
//
// It is CONTENT, not decoration: SKILL.md rule 2 applies to every item on it —
// a skill on the specialities line with no experience bullet behind it is
// keyword stuffing in the most prominent position on the page.
//
// The mechanics: emitted linearly, NO `tracking` (letterspacing extracts as
// "N E X T" and breaks the line for a keyword filter), and each item boxed so
// it can never be split across a line end. A separator run that WRAPS can
// scatter in extraction (references/ats.md) — keep it to one line: a handful of short
// items, verified in the extraction at the gate.
#let specline(items, sep: [ · ], st: it => it) = st(items
  .map(i => box[#i])
  .join(sep))

// chip — a PAINTED chip: a tint drawn BEHIND a run of text that stays inside
// the paragraph's own text flow. This is the extraction-safe way to get the
// tinted-pill look, and the difference from the banned version is the whole
// point:
//
//   box(fill: …) per item  →  every box becomes its own text cluster.
//     Reproduced on a dense real page (mono-technical's skills block):
//       LANGUAGES = Python / TypeScript SQL JavaScript Bash /
//       BACKEND & DATA = Django / FRONTEND = React / PostgreSQL REST APIs …
//     — labels torn from their values, items interleaved across rows. BANNED.
//
//   highlight(fill: …) per item  →  the tint is painted behind the SAME run,
//     no new box, one cluster. Same page, same density, same chips:
//       LANGUAGES = Python, TypeScript, SQL, JavaScript, Bash
//       BACKEND & DATA = Django, PostgreSQL, REST APIs, message queues
//     — byte-identical to the plain linear row. VERIFIED SAFE.
//
// Two conditions come with the proof:
//  (a) keep the SEPARATORS OUTSIDE the tint (`.map(chip).join([, ])`). Without
//      them the words still extract, but the item boundaries are gone and a
//      keyword filter reads one long run.
//  (b) a chipped multi-word token that WRAPS still splits ("… CI/CD: GitHub" /
//      "Actions)") — the ordinary wrap rule, so wrap fragile tokens in
//      `#box[…]` exactly as anywhere else.
//
// It is a CREATIVE-register device, not a default: a chipped skills block is
// loud, and a family that already has a strong heading device does not need it.
// `radius` is a passthrough, not a design decision: a family that paints a RUN
// of segments needs one corner value for all of them at once (gutter-rail's
// square/pill variant is exactly that value), and the alternative — hand-rolling
// `highlight` inside the family — is how the banned `box(fill:)` gets
// reintroduced later by whoever next widens that gap.
#let chip(body, fill: none, extent: 2.5pt, radius: 0pt) = highlight(
  fill: fill, extent: extent, radius: radius, body)

// earlyline — the condensed "Early career" line: one role per line, no
// bullets, for the roles past the detailed decade of a long career. Harvested
// as a real convention (it protects the reader's attention budget rather than
// decorating). The mechanic that matters: the ROLE comes first and the years
// come last IN THE SAME PARAGRAPH, so there is always text before the date and
// the orphaned-date trap cannot fire — unlike a bullet-less grid entry.
// Workday mode: stacked School / Degree / Dates, then the descriptor without its
// city; `org` is read as "School — City · descriptor" (the placeholder shape).
#let earlyline(role, org, years, sep: [ · ], year-st: it => it) = if workday and type(org) == str {
  let parts = org.split(" — ")
  let rest = wd-nocity(parts.slice(1).join(" — "))
  par[#parts.at(0)#linebreak()#text(weight: "semibold")[#role]#linebreak()#year-st(wd-present(years))#if rest != "" [#linebreak()#rest]]
} else { par[
  #text(weight: "semibold")[#role]#sep#org#sep#year-st(years)] }

// runhead — the running head for page 2+: the candidate's name and the page
// number, repeated at the top of the page. Harvested from academic-CV
// convention. It goes in the FLOW, immediately after the `#pagebreak()`, and
// NEVER in a page `header:` field — many parsers skip the header/footer
// regions entirely, so anything load-bearing put there is a bug, not a device.
#let runhead(name, n, total, st: it => text(size: 8.5pt, it), rhythm: 1.0) = block(
  above: 0pt, below: 10pt * rhythm,
  st[#name #h(1fr) #n / #total])

// ------------------------------------------------------- generic icons
// Contact icons drawn from Typst primitives — no external files, and they emit
// NO text (verified in every family's extraction). Two styles, each belonging
// to a family's register; a family may also carry NONE, which is itself the
// style choice (references/design/fonts-colour-icons.md § Contact icons). Both take the colour as
// a parameter: the icon colour is part of the family's accent budget.
//
// `icons-line(c)` — 0.9pt stroke, rounded. Returns (pin, tel, mail, web).
#let icons-line(c) = {
  let s = 0.9pt + c
  (
    pin: box(baseline: 1.4pt, width: 6pt, height: 7.4pt)[
      #place(top + center, circle(radius: 2.5pt, stroke: s))
      #place(bottom + center, polygon(fill: c, (0pt, 0pt), (3.6pt, 0pt), (1.8pt, 3pt)))],
    tel: box(baseline: 1.4pt, width: 6pt, height: 7.4pt)[
      #place(horizon + center, rect(width: 4.4pt, height: 7.4pt, radius: 1.2pt, stroke: s))
      #place(bottom + center, dy: -0.9pt, line(length: 2pt, stroke: 0.8pt + c))],
    mail: box(baseline: 1.4pt, width: 8pt, height: 7.4pt)[
      #place(horizon + center, rect(width: 8pt, height: 5.8pt, radius: 0.6pt, stroke: s))
      #place(horizon + center, dy: -1.1pt, polygon(stroke: s, (0pt, 0pt), (4pt, 2.6pt), (8pt, 0pt)))],
    web: box(baseline: 1.4pt, width: 7.4pt, height: 7.4pt)[
      #place(horizon + center, circle(radius: 3.6pt, stroke: s))
      #place(horizon + center, line(length: 7.2pt, stroke: 0.8pt + c))
      #place(horizon + center, ellipse(width: 3.4pt, height: 7.2pt, stroke: 0.8pt + c))],
  )
}

// `icons-solid(c, bg: …)` — filled, angular. `bg` is the knockout colour the
// inner detail is cut in: `white` on a white page, the band colour when the
// icons sit reversed out inside a filled band.
#let icons-solid(c, bg: white) = (
  pin: box(baseline: 1.4pt, width: 6pt, height: 7.4pt)[
    #place(top + center, circle(radius: 2.6pt, fill: c))
    #place(bottom + center, polygon(fill: c, (0pt, 0pt), (4pt, 0pt), (2pt, 3.4pt)))],
  tel: box(baseline: 1.4pt, width: 6pt, height: 7.4pt)[
    #place(horizon + center, rect(width: 4.6pt, height: 7.6pt, fill: c))
    #place(bottom + center, dy: -1pt, rect(width: 2.4pt, height: 0.9pt, fill: bg))],
  mail: box(baseline: 1.4pt, width: 8pt, height: 7.4pt)[
    #place(horizon + center, rect(width: 8pt, height: 6pt, fill: c))
    #place(horizon + center, dy: -1.2pt, polygon(stroke: 1pt + bg, (0pt, 0pt), (4pt, 2.8pt), (8pt, 0pt)))],
  web: box(baseline: 1.4pt, width: 7.6pt, height: 7.4pt)[
    #place(horizon + center, circle(radius: 3.7pt, fill: c))
    #place(horizon + center, line(length: 7.4pt, stroke: 0.9pt + bg))
    #place(horizon + center, ellipse(width: 3.6pt, height: 7.4pt, stroke: 0.9pt + bg))],
)

// ------------------------------------------------------- platform marks
// Real brand/platform marks. THE PATH DATA IS NOT IN THIS REPO: it is
// third-party artwork, so the skill ships the address, not the drawing.
// `scripts/harvest_icons.py <folder>` fetches it from the Iconify API into a
// generated `icons.typ` beside this file, at the moment a CV is built — run it
// before `typst compile`. A Typst import resolves against the importing file,
// so `icons.typ` must sit next to THIS file wherever it was copied; nothing
// else has to know where the CV folder lives, and moving that folder is safe.
//
// The generator always writes the file, even when the network fails — then
// with empty strings. Empty body => `pmark` draws nothing => the contact line
// keeps the URL it already carries in plain text (the profile or portfolio
// address from the facts), and the CV stays valid and ATS-readable. Typst has no
// "if this file exists", which is exactly why the file is unconditional.
//
// The marks are vector and emit NO text (verified at the gate in every family)
// and the colour stays a PARAMETER rather than baked into a file. A platform
// logo is a functional identifier of a contact channel, not ornament, so EVERY
// family carries these — including the three that carry no generic pin/phone
// icon by principle.
//
// Never an icon FONT: an icon typeface leaks private-use codepoints into the
// extraction. Never emoji, never clipart.
//
// `pmark` scales by `height` only, so every mark renders at the same height
// regardless of its own viewBox — no per-family rescaling when swapping kits.
//
// A mark at h: 7pt inside a 9pt line adds ~1pt of line height. On a page
// already at 96% fill that is enough to push the last unbreakable section over
// (measured) — re-run the fill loop after adding or resizing them.
#import "icons.typ": *

// pmark — wraps a harvested INNER SVG body (may hold several elements) in an
// SVG of its viewBox and colours it by substituting currentColor.
#let pmark(body, vb, c, h: 7pt) = if body == "" { none } else {
  box(baseline: 0.5pt, pdf.artifact(kind: "layout", image(   // decorative: PDF/UA-1 wants it an artifact or described
    bytes("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"" + vb
      + "\">" + body.replace("currentColor", c.to-hex()) + "</svg>"),
    format: "svg", height: h)))
}

// One call per family: `#let mk = marks(ic-col)` then `nb(mk.web, [..])`.
// The email/phone/pin/website glyphs come in three kits so the small marks
// stop being a shared fingerprint of the tool; pick_design.py draws one per
// candidate. Brand marks (li, gh, behance, dribbble, artstation, instagram,
// vimeo, youtube, soundcloud, medium, substack, orcid, scholar, gitlab,
// stackoverflow, x, bluesky, mastodon, threads, bandcamp, spotify,
// applemusic, flickr, researchgate, academia, huggingface, etsy, twitch,
// kick, patreon) stay the same in every kit — a brand logo is a functional identifier,
// not a style. The author picks the mark by the platform of the
// link in the facts (`contact(mk.behance)[..]`); nothing guesses it from a URL.
//
// ALL-OR-NOTHING: the contact line shows either every generic mark of the kit
// or none. A partial harvest (one Iconify set unreachable, a sandbox with no
// network that still has some data) would otherwise leave icons on some items
// and not others, which reads as broken. If ANY of the four generic marks
// (mail, web, phone, pin) has empty data, `marks` returns `none` for those four
// and the line is plain text. When the four generic marks are complete, a
// brand mark whose harvest is empty falls back to the web mark (globe):
// it is never `none`, so a failed brand-mark harvest erases nothing and
// never mixes iconified and bare items. harvest_icons.py prints the matching WARN.
#let marks(c, h: 7pt, kit: "tabler") = {
  let sets = if kit == "phosphor" {
    (mail: (ph-envelope_simple_fill-body, ph-envelope_simple_fill-vb),
     web: (ph-globe_fill-body, ph-globe_fill-vb),
     phone: (ph-phone_fill-body, ph-phone_fill-vb),
     pin: (ph-map_pin_fill-body, ph-map_pin_fill-vb))
  } else if kit == "bootstrap" {
    (mail: (bi-envelope_fill-body, bi-envelope_fill-vb),
     web: (bi-globe-body, bi-globe-vb),
     phone: (bi-telephone_fill-body, bi-telephone_fill-vb),
     pin: (bi-geo_alt_fill-body, bi-geo_alt_fill-vb))
  } else {
    (mail: (mail-body, mail-vb), web: (web-body, web-vb),
     phone: (phone-body, phone-vb), pin: (pin-body, pin-vb))
  }
  let complete = sets.values().all(d => d.at(0) != "")
  let web = sets.web
  sets.insert("li", if li-body != "" { (li-body, li-vb) } else { web })
  sets.insert("gh", if gh-body != "" { (gh-body, gh-vb) } else { web })
  sets.insert("behance", if behance-body != "" { (behance-body, behance-vb) } else { web })
  sets.insert("dribbble", if dribbble-body != "" { (dribbble-body, dribbble-vb) } else { web })
  sets.insert("artstation", if artstation-body != "" { (artstation-body, artstation-vb) } else { web })
  sets.insert("instagram", if instagram-body != "" { (instagram-body, instagram-vb) } else { web })
  sets.insert("vimeo", if vimeo-body != "" { (vimeo-body, vimeo-vb) } else { web })
  sets.insert("youtube", if youtube-body != "" { (youtube-body, youtube-vb) } else { web })
  sets.insert("soundcloud", if soundcloud-body != "" { (soundcloud-body, soundcloud-vb) } else { web })
  sets.insert("medium", if medium-body != "" { (medium-body, medium-vb) } else { web })
  sets.insert("substack", if substack-body != "" { (substack-body, substack-vb) } else { web })
  sets.insert("orcid", if orcid-body != "" { (orcid-body, orcid-vb) } else { web })
  sets.insert("scholar", if scholar-body != "" { (scholar-body, scholar-vb) } else { web })
  sets.insert("gitlab", if gitlab-body != "" { (gitlab-body, gitlab-vb) } else { web })
  sets.insert("stackoverflow", if stackoverflow-body != "" { (stackoverflow-body, stackoverflow-vb) } else { web })
  sets.insert("x", if x-body != "" { (x-body, x-vb) } else { web })
  sets.insert("bluesky", if bluesky-body != "" { (bluesky-body, bluesky-vb) } else { web })
  sets.insert("mastodon", if mastodon-body != "" { (mastodon-body, mastodon-vb) } else { web })
  sets.insert("threads", if threads-body != "" { (threads-body, threads-vb) } else { web })
  sets.insert("bandcamp", if bandcamp-body != "" { (bandcamp-body, bandcamp-vb) } else { web })
  sets.insert("spotify", if spotify-body != "" { (spotify-body, spotify-vb) } else { web })
  sets.insert("applemusic", if applemusic-body != "" { (applemusic-body, applemusic-vb) } else { web })
  sets.insert("flickr", if flickr-body != "" { (flickr-body, flickr-vb) } else { web })
  sets.insert("researchgate", if researchgate-body != "" { (researchgate-body, researchgate-vb) } else { web })
  sets.insert("academia", if academia-body != "" { (academia-body, academia-vb) } else { web })
  sets.insert("huggingface", if huggingface-body != "" { (huggingface-body, huggingface-vb) } else { web })
  sets.insert("etsy", if etsy-body != "" { (etsy-body, etsy-vb) } else { web })
  sets.insert("twitch", if twitch-body != "" { (twitch-body, twitch-vb) } else { web })
  sets.insert("kick", if kick-body != "" { (kick-body, kick-vb) } else { web })
  sets.insert("patreon", if patreon-body != "" { (patreon-body, patreon-vb) } else { web })
  let out = (:)
  for (k, d) in sets {
    out.insert(k, if complete { pmark(d.at(0), d.at(1), c, h: h) } else { none })
  }
  out
}

// The drawn generic icons (`icons-line` / `icons-solid`: pin, tel, mail, web)
// follow the SAME all-or-nothing rule as `marks`: a contact row with a drawn pin
// and phone but no mail mark (harvest blocked) is a mixed row.
// `#let ic = gate-icons(ic, mk)` right after `mk` turns every drawn icon into
// `ghost` when the marks were not all harvested; `nb(ghost, v)` is then plain
// text carrying an invisible zero-width strut as tall as the drawn icon, so the
// line heights (and the family's calibrated page fill) are the same in both states.
#let gate-icons(ic, mk) = if mk.mail == none {
  ic.keys().map(k => (k, ghost)).to-dict()
} else { ic }

// ------------------------------------------------------- palette derivation
// The harmonised mini-palette: an accent never travels alone. A pure neutral
// gray beside a warm accent reads as a mismatch, so the grays are biased
// toward the accent hue — 15% is enough to harmonise and invisible as "a
// colour". Contrast of every derived role was validated across the curated
// gamuts (ink 6.5-7.1:1 on white, dark 16.7-17.2:1).
// `soft` is DECORATIVE ONLY: never set text in it.
// scripts/gen_palette.py generates and validates palettes beyond the gamuts.
#let derive(accent) = (
  soft: color.mix((accent, 40%), (white, 60%)),
  ink: color.mix((luma(95), 85%), (accent, 15%)),
  dark: color.mix((luma(25), 92%), (accent, 8%)),
)

// ----------------------------------------------------------- list markers
// A list marker is DRAWN (vector shape), never a character. A character
// marker (–, —, •, ▪, ·) lands in the ATS's extracted text: measured on the
// Banque Nationale portal it came out alone on its own line above the bullet's
// text, and Eightfold printed it literally. An icon font is no escape (its
// glyphs are private-use characters). The width is measured from the glyph the
// shape replaces, so indent, body-indent and line breaks are unchanged.
// fill: a colour, or `auto` for the surrounding text colour. Inline separators
// (Languages / contact lines) use kind "dot" too: a separator character wrapping
// to the start of a line is what the verify.py WARN reads as a bullet.
// kind: "dash" (–) · "emdash" (—) · "dot" (•) · "square" (▪) · "mid" (·).
//
// Calibration: the shape is fitted to the INK of the glyph it replaces, not to
// its advance box. Every one of these glyphs is horizontally centred in its
// advance, and its ink TOP is measured here ("bounds" text edge); Typst cannot
// measure the ink bottom or horizontal ink, so the ink size (width, height, in
// em) comes from `marker-ink` (family names lowercased, as Typst
// reports them), measured per family from the rendered glyph at 1200 dpi. A family not listed falls back to proportions typical of the kind.
#let marker-ink = (
  "adwaita sans|b|square": (0.291em, 0.291em), "nimbus sans|b|square": (0.257em, 0.263em),
  "liberation sans|b|square": (0.251em, 0.251em),
  "noto sans|b|dot": (0.286em, 0.314em), "red hat text|b|dot": (0.240em, 0.246em),
  "adwaita sans|r|dot": (0.314em, 0.314em), "noto sans|r|dot": (0.229em, 0.251em),
  "red hat text|r|dot": (0.206em, 0.206em), "open sans|r|dot": (0.217em, 0.246em),
  "cantarell|r|dot": (0.263em, 0.263em), "liberation sans|r|dot": (0.274em, 0.274em),
  "libertinus serif|r|dot": (0.235em, 0.229em), "stix two text|r|dot": (0.240em, 0.251em),
  "nimbus sans|r|dot": (0.251em, 0.251em), "carlito|r|dot": (0.354em, 0.354em),
  "public sans|r|mid": (0.114em, 0.114em), "pt sans|r|mid": (0.120em, 0.120em),
  "c059|r|mid": (0.131em, 0.126em), "p052|r|mid": (0.120em, 0.120em),
  "cantarell|r|mid": (0.131em, 0.131em),
  "noto sans|r|mid": (0.126em, 0.137em), "adwaita sans|r|mid": (0.131em, 0.131em),
  "public sans|b|dash": (0.480em, 0.109em), "pt sans|b|dash": (0.446em, 0.120em),
  "noto sans|b|dash": (0.429em, 0.120em), "cantarell|b|dash": (0.526em, 0.109em),
  "carlito|b|dash": (0.354em, 0.091em), "open sans|r|dash": (0.423em, 0.080em),
  "noto sans|r|dash": (0.423em, 0.080em), "c059|r|dash": (0.560em, 0.063em),
  "p052|r|dash": (0.503em, 0.063em), "liberation sans|r|dash": (0.560em, 0.074em),
  "libertinus serif|r|emdash": (0.671em, 0.055em), "stix two text|r|emdash": (0.949em, 0.060em),
)
#let drawn-marker(kind, fill, bold: false, tag: false) = context {
  let sample = (dash: "–", emdash: "—", dot: "•", square: "▪", mid: "·", circle: "•", bar: "•").at(kind)
  let wt = if bold { "bold" } else { "regular" }
  let w = measure(text(weight: wt, sample)).width
  let asc = measure(text(weight: wt, top-edge: "bounds", bottom-edge: "baseline", sample)).height
  // A font without the sample glyph (Libertinus Serif has no ▪) has no top bound of its own: Typst measures the glyph
  // from a fallback face, or finds none and answers 0pt. Every proportion of the fallback below hangs on `asc` and `w`,
  // so a degenerate `asc` (under a third of the font's x-height, which no real glyph top is) is replaced by the
  // x-height, measured from the font's own metrics, and `w` by the width of "x": the marker is still drawn, sized to
  // the face. A font that has the glyph keeps the measure above, so the calibrated families are unchanged.
  let xh = measure(text(weight: wt, top-edge: "x-height", bottom-edge: "baseline", "x")).height
  let degenerate = asc < xh * 0.33
  let asc = if degenerate { xh } else { asc }
  let w = if degenerate { measure(text(weight: wt, "x")).width } else { w }
  let fam = text.font.first()
  if type(fam) == dictionary { fam = fam.name }
  let key = lower(fam) + "|" + if bold { "b" } else { "r" } + "|" + kind
  let fallback = (
    dash: (w * 0.9, 0.09em), emdash: (w * 0.9, 0.09em),
    dot: (asc * 0.55, asc * 0.57), square: (asc * 0.64, asc * 0.64), mid: (asc * 0.3, asc * 0.32),
    circle: (0.34em, 0.34em), bar: (0.15em, 0.54em),
  ).at(kind)
  let (iw, ih) = marker-ink.at(key, default: fallback)
  let (iw, ih) = (iw.to-absolute(), ih.to-absolute())
  // a list marker (tag) takes the document accent role's bullet colour over the family's explicit fill
  let fill = if fill != auto { if tag { let c = accent-force("bullet"); if c == none { fill } else { c } } else { fill } }
    else { let c = accent-auto("bullet"); if c == none { text.fill } else { c } }
  // circle and bar are centred on the ink centre of the reference glyph "•": its top is `asc` (top bound) and its
  // ink height is the measured `dot` entry (Typst cannot measure a bottom bound above the baseline); the other kinds
  // keep their top-aligned ink.
  let ink = marker-ink.at(lower(fam) + "|" + if bold { "b" } else { "r" } + "|dot", default: (0pt, asc * 0.57)).at(1).to-absolute()
  let dy = if kind == "circle" or kind == "bar" { -asc + (ink - ih) / 2 } else { -asc }
  let shape = if kind == "dot" or kind == "mid" { ellipse(width: iw, height: ih, fill: fill, stroke: none) }
    else if kind == "circle" {   // a ring (stroke, no fill) so that it differs from dot; the stroke stays inside iw x ih
      let t = calc.min(iw, ih) * 0.2
      move(dx: t / 2, dy: t / 2, ellipse(width: iw - t, height: ih - t, fill: none, stroke: t + fill))
    } else { rect(width: iw, height: ih, fill: fill, stroke: none) }
  let m = box(width: w, height: 0pt, place(top + left, dx: (w - iw) / 2, dy: dy, shape))
  if tag { [#note-axis("bullet", kind)#bullet-marked(m)] } else { m }
}
// set-bullet — a show rule placed AFTER a family's own `#set list(marker: ..)`: `#show: set-bullet.with("square", ink: "accent")`.
// `ink`: "accent" (`accent:` when given, else the accent role's accent, else the body colour), "text" or "muted" (grey).
// The marker is a `list-marker`, so it reports the `bullet` axis; the family's list indent / spacing stay.
#let bullet-inks = ("accent", "text", "muted")
#let set-bullet(kind, ink: "accent", accent: none, bold: false, body) = {
  assert(kind in ("dash", "emdash", "dot", "square", "mid", "circle", "bar"),
    message: "set-bullet: kind must be dash, emdash, dot, square, mid, circle or bar")
  assert(ink in bullet-inks, message: "set-bullet: ink must be \"accent\", \"text\" or \"muted\"")
  set list(marker: context {
    let c = if ink == "accent" { if accent != none { accent } else if accent-role-state.get().accent != none { accent-role-state.get().accent } else { text.fill } }
      else if ink == "muted" { luma(110) } else { text.fill }
    [#note-axis("bullet-ink", ink)#drawn-marker(kind, c, bold: bold, tag: true)]
  })
  body
}
// The list marker (kinds dash, emdash, dot, square, mid, circle, bar), also reported as the `bullet` variation axis: a drawn marker tagged <vitae-bullet>. Only `#set list(marker: list-marker(..))` uses it.
#let list-marker(kind, fill, bold: false) = drawn-marker(kind, fill, bold: bold, tag: true)

// ------------------------------------------------------------ skills / languages blocks
// `skills(groups, form:)` and `languages(pairs, form:)` are the shared skills and languages blocks. `groups` is an array of
// (label, items) pairs (label `none` = unlabelled; items an array of content/strings). Each form also reports itself as the
// `skills-form` / `languages-form` variation axis (<vitae-axis>). ATS: every multi-column form reads ROW-WISE in
// pdftotext (a label then its own items, a language then its level): a row is ONE paragraph (a label box of fixed width,
// then the items hanging under it), never two grid cells, so extraction cannot go column-wise. Label punctuation follows
// the document language (`text.lang`): French " :" with a non-breaking space, otherwise ":".
#let label-colon = context if text.lang == "fr" { [\u{a0}:] } else { [:] }
#let current-marker = context {
  let m = list.marker
  if type(m) == array { m.first() } else if type(m) == function { m(0) } else { m }
}
// Input normalisation, once at entry: a lone string/content is ONE item (not iterated per character), a language
// given as a bare string is a name without level. Chosen over asserting because a one-item string is unambiguous and
// the CV author's intent is clear; anything else (a dictionary, a number) still fails loudly in the helpers.
#let _as-items(x) = if type(x) == array { x } else { (x,) }
#let _as-pair(p) = if type(p) == array { p } else { (p, none) }
#let _join-items(items, sep) = {
  items.map(i => box[#i]).join(sep)
}
#let _skills-forms = ("grid", "run", "table", "inline-label", "list", "marked-grid")
#let _skills-label-styles = ("bold", "caps", "accent", "muted")
// `label-style` of a skills label: "bold" (strong), "caps" (regular weight, upper-case, tracked, 0.85em, or `scale` when a form already shrinks the label), "accent" (bold in the
// accent role's accent colour; `accent:` or the role must supply one, else it panics) or "muted" (regular weight, grey meta ink).
// The label stays real text (caps via `upper`, which pdftotext reads back as the upper-cased words).
#let _skills-label(style, body, accent: none, scale: 1em) = {
  if style == "bold" { text(size: scale, strong(body)) }
  else if style == "caps" { text(size: if scale == 1em { 0.85em } else { scale }, tracking: 0.06em, upper(body)) }
  else if style == "muted" { text(size: scale, fill: luma(110), body) }
  else { context {
    // the lib holds no accent of its own (a family's accent is a local `#let`): `accent:` wins, then the accent role's.
    // Never a silent plain bold: no accent at all is an error.
    let a = if accent != none { accent } else { accent-role-state.get().accent }
    assert(a != none, message: "skills label-style \"accent\" needs an accent: pass accent: or call set-accent-role(..., accent:)")
    text(size: scale, weight: "bold", fill: a, body)
  } }
}
// `label-gap`: the grid form's label-to-items gap (the other forms have no stacked label).
#let skills(groups, form: "grid", label-style: "bold", label-gap: 0.18em, accent: none) = {
  assert(form in _skills-forms, message: "skills form must be one of " + _skills-forms.join(", "))
  assert(label-style in _skills-label-styles, message: "skills label-style must be one of " + _skills-label-styles.join(", "))
  let groups = _as-items(groups).map(g => (g.at(0), _as-items(g.at(1)))).filter(g => g.at(1).len() > 0)
  let body = if groups.len() == 0 { none }
  else if form == "grid" {
    // stacked two-line groups (label on its own tight line above comma-separated items): no fixed-width label box,
    // so unequal label widths never create a vertical whitespace gutter that pdftotext splits into columns.
    for (i, g) in groups.enumerate() {
      block(above: if i == 0 { 0pt } else { 0.55em }, below: 0pt)[
        #set par(spacing: 0pt)
        #if g.at(0) != none [#par[#_skills-label(label-style, g.at(0), accent: accent)]#v(label-gap)]
        #par[#_join-items(g.at(1), [, ])]
      ]
    }
  } else if form == "run" {
    // comma within a group, semicolon between groups: never leaves dangling trailing middots at wrapped line ends
    // each group's label runs in before its items (a labelled group is never reduced to bare items)
    par(groups.map(g => [#if g.at(0) != none [#_skills-label(label-style, [#g.at(0)#label-colon], accent: accent) ]#_join-items(g.at(1), [, ])]).join([; ]))
  } else if form == "inline-label" {
    for g in groups {
      par[#if g.at(0) != none [#_skills-label(label-style, [#g.at(0)#label-colon], accent: accent) ]#_join-items(g.at(1), [, ])]
    }
  } else if form == "list" {
    // one item per line; a labelled group gets its label on a line of its own above its items
    for g in groups {
      // `sticky` keeps the label with the next line (never stranded alone at a page/column break); the block
      // spacing is the paragraph spacing, so the normal flow is unchanged
      if g.at(0) != none { context block(sticky: true, above: par.spacing, below: par.spacing, _skills-label(label-style, [#g.at(0)#label-colon], accent: accent)) }
      for i in g.at(1) { par(i) }
    }
  } else if form == "table" {
    // ruled linear rows (small bold label + comma-separated items, hairline between rows): strictly single-flow
    // so unequal label widths never split columns in pdftotext and `languages(form: "in-skills")` keeps punctuation.
    for (i, g) in groups.enumerate() {
      let sep-stroke = if i < groups.len() - 1 { (bottom: 0.4pt + luma(210)) } else { none }
      block(width: 100%, above: 0pt, below: 0pt, stroke: sep-stroke, inset: (y: 2.5pt))[
        #par[#if g.at(0) != none [#_skills-label(label-style, [#g.at(0)#label-colon], accent: accent, scale: 0.85em) ]#_join-items(g.at(1), [, ])]
      ]
    }
  } else {   // marked-grid: marked linear rows (one marked row per labelled group, or per item when unlabelled)
    for g in groups {
      if g.at(0) != none {
        par(hanging-indent: 1em, [#box(width: 1em, current-marker)#_skills-label(label-style, [#g.at(0)#label-colon], accent: accent) #_join-items(g.at(1), [, ])])
      } else {
        for i in g.at(1) {
          par(hanging-indent: 1em, [#box(width: 1em, current-marker)#i])
        }
      }
    }
  }
  [#note-axis("skills-form", form)#body]
}

#let _lang-item(p) = if p.len() < 2 or p.at(1) == none { p.at(0) } else { [#p.at(0) (#p.at(1))] }
// Items of one line joined by a separator glyph glued to the item before it by two no-break spaces (U+00A0, about 0.55em
// in all) and followed by a breakable gap: a wrapped line can end on the glyph, never start with it. Not a box around the
// item (a box wider than the column wraps INSIDE and strands the glyph on a line of its own, measured over widths 50-140 pt),
// not a word joiner (U+2060 extracts as an invisible character).
#let _glue-sep(items, glue, gap) = items.enumerate().map(((i, it)) => if i < items.len() - 1 { [#it#glue#gap] } else { it }).join()
#let _languages-forms = ("inline", "lines", "table", "in-skills")
#let languages(pairs, form: "inline", label: none) = {
  assert(form in _languages-forms, message: "languages form must be one of " + _languages-forms.join(", "))
  let pairs = if type(pairs) == array { pairs.map(_as-pair) } else { (_as-pair(pairs),) }
  if form == "in-skills" {
    let items = pairs.map(_lang-item)
    // the axis note rides on the first item (no visible content); nothing to carry it when there is no language
    if items.len() > 0 { items.at(0) = [#note-axis("languages-form", form)#items.at(0)] }
    (label, items)
  } else if form == "inline" {
    [#note-axis("languages-form", form)#_glue-sep(pairs.map(_lang-item), [#sym.space.nobreak#sym.space.nobreak#text("•")], [#h(0.5em)])]
  } else if form == "lines" {
    [#note-axis("languages-form", form)#context {
      let es = entry-sep-state.get()
      let lsep = if es == "pipe" [ | ] else if es == "dot" [ · ] else if es == "paren" [#label-colon ] else [ — ]
      for p in pairs {
        par[#p.at(0)#if p.len() > 1 and p.at(1) != none [#lsep#p.at(1)]]
      }
    }]
  } else {   // table: ruled linear rows (bold language + colon + level), never splits unequal names into columns
    [#note-axis("languages-form", form)#for (i, p) in pairs.enumerate() {
      let sep-stroke = if i < pairs.len() - 1 { (bottom: 0.4pt + luma(210)) } else { none }
      block(width: 100%, above: 0pt, below: 0pt, stroke: sep-stroke, inset: (y: 2pt))[
        #par[#strong(p.at(0))#if p.len() > 1 and p.at(1) != none [#label-colon #p.at(1)]]
      ]
    }]
  }
}

// masthead — full-bleed header band that GROWS with its content. A fixed-height
// `place(rect(height: ..))` behind a flow block clips the last contact line as
// soon as the header gets taller (a longer contact row, a tuned leading, a font
// swap). Here the fill belongs to the block itself, so band and text can never
// disagree. The page's own margins are resolved from the page (auto -> Typst's
// 2.5/21 x shorter side; ratios against the page size; inside/outside by page
// parity) and bled over by `outset`, so the band reaches to the paper
// edge whatever `#set page(margin: ..)` the family declares. `bottom` is the
// padding under the last line's baseline INSIDE the band (`8pt` clears descenders
// even when the last contact line wraps and carries no `baseline: 1.4pt` icon
// strut); `gap` is the space between the band and what follows (the larger of it
// and the next block's own `above`). Both are explicit, so ambient
// `set block(spacing: ..)` does not change them.
#let masthead(fill, body, bottom: 8pt, gap: 8pt, rhythm: 1.0) = context {
  let odd = calc.odd(here().page())
  let side(k) = page-margin(k, odd)
  let ml = side("left")
  let mr = side("right")
  let mt = side("top")
  // `outset` paints the fill into the margins WITHOUT touching the layout, so the
  // band's flow height is exactly text + bottom + gap (no negative-pad arithmetic).
  block(width: 100%, above: 0pt, below: gap * rhythm, fill: fill,
    outset: (left: ml, right: mr, top: mt), inset: (bottom: bottom), body)
}
