// FAMILY: margin-index — classic marginalia (book typography, Bringhurst school)
// ---------- Shared mechanics (templates/lib.typ) ----------
// Devices below stay this family's own; only the verified MECHANICS come from
// the lib (entry emission order, extraction-safe skills row, unbreakable
// mark+value box, platform marks, generic icon sets).
#import "../../lib.typ": *
// vertical rhythm: 1.000 as designed; a tuner stretches every pt gap through it
#let rhythm = 1.000
#let accent = rgb("#4a2f10")
#let pal = derive(accent)
#let soft = pal.soft
#let ink = pal.ink
#let muted = ink
#let dark = pal.dark
#let bodyf = ("STIX Two Text", "Libertinus Serif", "Noto Serif", "Liberation Serif")
#let dispf = bodyf

// this family carries no generic icons by principle — the
// platform marks are identifiers, not ornament (fonts-colour-icons.md).
#let ic-col = ink
#let mk = marks(ic-col)

// the wide left margin (MW + MG beside the 1.5cm page edge) is the family's index column: it holds the section rules, and
// nothing else, so the content keeps the 15.5cm measure
#let MW = 2.5cm
#let MG = 12pt
#set page(paper: "us-letter", margin: (left: 1.5cm + 2.5cm + 12pt, right: 1.5cm, top: 1.2cm, bottom: 1.2cm))   // = 1.5cm + MW + MG
#set page(..wd-page) if workday
// PDF/UA-1 needs a document title: the person's name. Fill it once here; the header below reuses it.
#let doc-name = "Firstname Lastname"
#set document(title: doc-name, author: doc-name)
#set text(font: bodyf, size: 11pt, lang: "en", fill: dark, hyphenate: false,
  number-type: "old-style", number-width: "proportional")
#set par(justify: false, leading: 0.695em, spacing: 0.895em)

// device: the title sits ABOVE its content (a title hanging beside its first line is read AFTER that line by
// pdftotext: reading-order gate); a short accent rule in the left margin column, level with the title, marks each section.
#let lib-section = section   // lib.typ: placement, case, rhythm, axes; this family keeps its device
#let section(t, body, airy: false, boundary: auto, heading-case: "normal", heading-place: "above") = {
  let above = if airy { 27pt } else { 22pt }
  let title-st = it => text(size: 12.7pt, weight: "bold", fill: accent, it)
  if workday {
    // parse copy: title ABOVE the body, so the extraction order stays heading → body
    // (a margin column wraps the title and is read before the header contacts)
    block(breakable: false, above: above * rhythm, below: 0pt)[
      #title-st(t)
      #v(3pt * rhythm)
      #body
    ]
  } else {
    lib-section(t, body, above: above, below: 3pt, rhythm: rhythm, accent: accent, title-st: title-st,
      boundary: boundary, heading-case: heading-case, heading-place: heading-place, hang-width: MW, hang-gap: MG,
      device: (title, acc, h) => {
        place(left + top, dx: -(MW + MG), dy: 6pt, box(width: MW, line(length: 100%, stroke: 1pt + acc)))
        title-st(title)
      })
  }
}

// dates right-flush; the institution/descriptor line under the entry is what
// keeps the date anchored in the extraction (ats.md, orphaned-date trap)
#let job(role, org, dates, note, expected: false) = entry(role, org, dates, note, expected: expected,
  date-st: it => text(size: 9pt, fill: muted, weight: "bold", it),
  note-st: it => text(fill: muted, it), rhythm: rhythm)

// skills: italic run-in label, no separator glyph at all — the italic/roman
// jump does the separating (nobody else uses italic as the skills device)
#let skill(cat, items) = srow(text(style: "italic")[#cat], items)

#set list(marker: list-marker("emdash", accent), indent: 9pt, spacing: 0.865em, body-indent: 6pt)

// header: name and role, contacts on one line under it; the margin column stays empty here (extraction keeps the name
// first, and it is the photo slot when a market asks for one)
#block(above: 0pt, below: 13pt * rhythm)[
  #text(font: dispf, size: 23pt, weight: "bold")[#doc-name] \
  #v(-4pt)
  #text(size: 10.5pt, style: "italic")[[Target title, as in the facts or posting] — [Degree, always when stated]] \
  #v(-3pt)
  #text(size: 9pt, fill: muted)[#contact(mk.pin)[\[City, Region\]] #contact-sep(7pt) #contact(mk.phone)[#link("tel:+15555550100")[(555) 555-0100]]
    #contact-sep(7pt) #contact(mk.mail)[#link("mailto:me@example.com")[me\@example.com]] #contact-sep(7pt)
    #contact(mk.web)[\[profile or portfolio — only if in the facts\]]]
]

// ---------- Profile ----------
// Workday mode (--input workday=1): drops Profile/Summary, tracks the section name.
#let section = wd-section(section)
// Profile: only what the facts state (role, field, level, outcome); length follows
// the facts; no trait sentence.

#section("Summary", summary: true)[
[Role and field, as the facts state them.] [Strongest verifiable fact from the facts, with its number if the facts give one.] [One sentence the facts support, with the field's key terms in *bold*.]
]

// ---------- Experience in the target field FIRST ----------
// Roles and bullets: only as many as the facts give; drop a role or section the facts don't support.
#section("[Target-field] Experience")[

#job("[Role]", "[Employer]", "[Mon YYYY or YYYY, as stated] – [Mon YYYY or YYYY, as stated, or present]",
  "[City, Region] · [descriptor, only if the facts or employer's site say it] · [contract or mode, if stated]")
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].

#job("[Role]", "[Employer]", "[Mon YYYY or YYYY, as stated] – [Mon YYYY or YYYY, as stated]",
  "[City, Region] · [descriptor, only if stated] · [contract or mode, if stated]")
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].

#job("[Role]", "[Employer]", "[Mon YYYY or YYYY, as stated] – [Mon YYYY or YYYY, as stated]",
  "[City, Region] · [descriptor, only if stated] · [contract or mode, if stated]")
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
]

// ---------- Off-target roles: separated, honest, never leading ----------
// Roles and bullets: only as many as the facts give; drop a role or section the facts don't support.
#section("Other Experience")[
#job("[Role]", "[Employer]", "[Mon YYYY or YYYY, as stated] – [Mon YYYY or YYYY, as stated]",
  "[City, Region] · [descriptor, only if stated] · [contract or mode, if stated]")
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
- [Action verb] [what, from the facts][, outcome, if stated].
]

// ---------- Education: linear one-line entry, NOT the grid job() shape ----------
// NOTE (this family, 2025-08 audit): the grid entry() orphaned this date to
// the end of the pdftotext extraction once the note was shortened to one
// line (family-common.md § Line integrity fix). Switched to `earlyline` (role,
// org+note, year all in one paragraph) per the known trap in ats.md — a
// bullet-less grid entry can orphan its date; the linear variant can't,
// since there is always text on both sides of the date in the same run.
#section("Education")[
#earlyline("[Credential, as printed]", "[Institution] — [City, Region] · [fact, if any]", "[YYYY – YYYY, as stated]",
  year-st: it => text(size: 9pt, fill: muted, weight: "bold", it))
]

// ---------- Skills: a few rows, one per category the facts support, items as the facts word them (no gloss, no expansion); fewer rows when facts are thin ----------
#section("Expertise")[
#skill("[Category from the facts]", "[item], [item], [item], [item], [item]")
#skill("[Category from the facts]", "[item], [item], [item], [item], [item], [item]")
#skill("[Category from the facts]", "[item], [item], [item], [item]")
]

// ---------- Languages: as the facts state them; "Bilingual" only if two are fluent/native ----------
// Optional section: keep it only per the Languages rule in references/steps/4-draft.md, otherwise delete it.
#section("Languages")[
[Language] ([level as stated])#sym.space.nobreak#sym.space.nobreak#text(fill: accent)[•]#h(0.5em) [Language] ([level as stated])
]
