// vitae: pages=1 fill=94-96
// VARIATION: v=4 seed=5fe209acf3b1 accent-role=text boundary=rule-inline meta-style=italic languages-form=inline skills-form=inline-label heading-face=P052 contact-style=icons date-place=meta body-face=PT_Sans accent-hue=teal:177 bullet=square bullet-ink=accent heading-class=classic-serif header-style=centered date-style=bold-muted heading-weight=regular name-weight=bold name-case=as-is specline=plain
// FAMILY: bold-display — geometric display, heavy weight contrast
// ---------- Shared mechanics (templates/lib.typ) ----------
// Devices below stay this family's own; only the verified MECHANICS come from
// the lib (entry emission order, extraction-safe skills row, unbreakable
// mark+value box, platform marks, generic icon sets).
#import "lib.typ": *
// vertical rhythm: 1.000 as designed; a tuner stretches every pt gap through it
#let rhythm = 0.919
#let accent = rgb("#214a48")    // hue A — the name, and nothing else
#let accent2 = rgb("#3e2325")   // hue B — heading underlines, markers, icons
// DUOTONE family (core.md § Duotone): the pair is validated together
// (complementary) — never mix hue A of one row with hue B of another.
// Coordinated palette: two accents + derived roles.
// soft = same hue lightened, for decorative hairlines only (never text).
// ink  = metadata gray biased 15% toward the accent hue (a pure neutral gray
//        next to a warm accent reads as a mismatch). dark = body ink, 8% biased.
#let soft = rgb("#aea5a5")
#let ink = rgb("#565c5c")
#let muted = ink
#let dark = rgb("#1a1d1d")
#set-accent-role("text", accent: accent)
#set-boundary("rule-inline")
#set-meta-style("italic")
#set-contact-style("icons")
#set-date-place("meta")
#set-date-style(weight: "bold", style: "normal", ink: "muted")
#let heading-weight = "regular"
#let name-weight = "bold"
#let name-case(it) = it
#let specline-st = it => text(weight: "regular", it)
#let bodyf = ("Adwaita Sans", "Noto Sans")
#let dispf = ("URW Gothic", "Space Grotesk", "Noto Sans")
#let dispf = ("P052", "C059", "Libertinus Serif", ..dispf)
#let bodyf = ("PT Sans", "Cantarell", "Fira Sans", ..bodyf)

// Solid icon style: filled, angular — matches this family's heavy register.
#let ic-col = accent2
#let ic = icons-solid(ic-col)
#let mk = marks(ic-col, kit: "bootstrap")
#let ic = gate-icons(ic, mk)   // drawn icons follow marks' all-or-nothing

#set page(paper: "a4", margin: (x: 1.5cm, top: 1.2cm, bottom: 1.2cm))
#set page(..wd-page) if workday
// opt-in accent band (pick_design.py --band flips this): a text-free strip in the
// left margin, drawn in the page background (lib.typ accent-band)
#let band = false
#set page(background: accent-band(accent)) if band
// PDF/UA-1 needs a document title: the person's name. Fill it once here; the header below reuses it.
#let doc-name = "Camille Gauthier"
#set document(title: doc-name, author: doc-name)
#set text(font: bodyf, size: 11pt, lang: "fr", region: "ca", fill: dark, hyphenate: false)
#set par(justify: false, leading: 0.671em, spacing: 0.832em)

// device: oversized dark title over a heavy accent underline as wide as the title
#let lib-section = section   // lib.typ: placement, case, hang, rhythm, axes; this family has no own device (rule on the title line)
#let section(t, body, airy: false, boundary: auto, heading-case: "normal", heading-place: "above") = {
  lib-section(t, body,
    above: if airy { 21.5pt } else { 14pt }, below: 6pt, stroke: 0.5pt + soft, rhythm: rhythm, accent: accent2,
    title-st: it => text(font: dispf, size: 13pt, weight: heading-weight, fill: dark, upper(it)),
    boundary: boundary, heading-case: heading-case, heading-place: heading-place)
}

#let job(role, org, dates, note, expected: false) = entry(role, org, dates, note, expected: expected,
  date-st: it => text(size: 9pt, fill: muted, weight: "bold", it),
  note-st: it => text(fill: muted, it), rhythm: rhythm)

// skills: bold label, wide gap, items — no separator punctuation at all
#let skill(cat, items) = srow(box[#text(weight: "bold")[#cat]#h(12pt)], items)

#set list(marker: list-marker("square", accent2, bold: true), indent: 10pt,
  spacing: 0.832em, body-indent: 6pt)
#show: set-bullet.with("square", ink: "accent", accent: accent2)

// header: centered
#header-frame(style: "centered")[
  #text(font: dispf, size: 29pt, weight: name-weight, fill: accent)[#name-case(doc-name)]
  #v(0pt)
  #text(size: 11pt, weight: "medium")[Analyste en microbiologie CQ — Baccalauréat en microbiologie]
  #v(2pt * rhythm)
  #text(font: dispf, size: 8.5pt, weight: "bold", fill: accent2)[#specline(
    ("Surveillance environnementale", "Endotoxines (LAL)", "Charge microbienne", "Tests de stérilité", "BPF", "LIMS"),
    st: specline-st,
    sep: [ #box(width: 3pt, height: 3pt, fill: accent2) ])]
  #v(1pt * rhythm)
  #text(size: 9pt, fill: muted)[
    #contact-rows(2)#contact(ic.pin)[Laval (Québec)] #contact-sep(9pt) #contact(ic.tel)[#link("tel:+14505550173")[450 555-0173]]
    #contact-sep(9pt) #contact(mk.mail)[#link("mailto:camille.gauthier@example.com")[camille.gauthier\@example.com]] \
    #contact(mk.li)[#link("https://linkedin.com/in/example-cgauthier")[linkedin.com/in/example-cgauthier]]
  ]
]

#let section = wd-section(section)

#section("Profil", summary: true)[
Analyste en microbiologie CQ avec 3 ans d’expérience en fabrication biopharmaceutique : surveillance environnementale de salles blanches et essais d’endotoxines et de charge microbienne selon les BPF.
]

#section("Formation")[
#job("Baccalauréat en microbiologie", "Université de Sherbrooke", "2018 – 2022",
  "Sherbrooke (Québec) · régime coopératif")
- Projet de dernière année sur les biofilms de Pseudomonas sur acier inoxydable.
]

#section("Expérience professionnelle")[
#job("Analyste en microbiologie CQ", "Laboratoires Mont-Laurier inc.", "janv. 2023 – présent",
  "Laval · site de fabrication biopharmaceutique de substance active")
- Surveiller 4 salles blanches de grade B et C.
- Échantillonner par boîtes de sédimentation, de contact et air actif.
- Traiter environ 120 échantillons environnementaux courants par semaine.
- Tester endotoxines (LAL) et charge microbienne sur échantillons en cours de fabrication et d’eau.
- Libérer les résultats dans le délai cible de 48 heures.
- Enquêter avec l’AQ sur 15 dépassements du seuil d’action environnemental.
- Rédiger la section microbiologie des rapports d’écart et le résumé des tendances.
- Soutenir 1 inspection BPF de Santé Canada : registres retrouvés.
- Migrer le rapport mensuel de tendances vers Excel : préparation de 2 jours à 1.
- Former 3 nouveaux analystes à la technique aseptique et au LIMS.

#job("Stage en industrie, laboratoire de microbiologie", "Dispositifs médicaux Boréal inc.", "juill. 2020 – févr. 2021",
  "Saint-Laurent · stage de 8 mois · fabricant de dispositifs médicaux")
- Effectuer, sous supervision, des essais de charge microbienne et de stérilité sur 200+ lots.
- Tenir le registre d’identification microbienne; mettre à jour 12 PON.
- Soutenir la validation d’un calendrier de surveillance : 6 semaines d’échantillons de référence.
- Présenter les résultats de référence à l’équipe AQ en fin de stage.
]

#section("Formations et certifications")[
#job("Rappel annuel des BPF", "Laboratoires Mont-Laurier inc.", "2025", "Laval")
#job("Formation sur la maîtrise de la contamination", "Laboratoires Mont-Laurier inc.", "2024", "Laval")
#job("Qualification à l’habillage aseptique", "Laboratoires Mont-Laurier inc.", "2023", "Laval · requalification aux 6 mois")
]

#section("Techniques de laboratoire")[
#skills((
  ("Surveillance environnementale", "boîtes de sédimentation et de contact, air actif, rapports de tendances"),
  ("Essais de laboratoire", "endotoxines (LAL), charge microbienne, stérilité, identification"),
  ("Systèmes qualité", "documentation BPF, rapports d’écart, LIMS"),
  ("Outils de données", "suivi des tendances dans Excel, Minitab (cartes de contrôle)"),
    ("Langues", languages((("Français", "langue maternelle"), ("Anglais", "avancé")), form: "inline")),
), form: "inline-label")
]

#section("Centres d’intérêt")[
Entraîneuse, équipe de hockey mineur (moins de 12 ans), Laval
]
