// "Before" side of the README hero: a deliberately ordinary, Word-style two-column
// résumé (shaded sidebar, skill bars, default margins) for the fictional Camille Gauthier.
#let side = rgb("#dce6f2")
// the shaded sidebar runs the full page height, as in a Word sidebar template
#set page(paper: "a4", margin: (x: 1.5cm, y: 1.5cm),
  background: if sys.inputs.at("sidebar", default: "1") == "0" { none } else { place(top + left, rect(width: 1.5cm + 5.4cm, height: 100%, fill: side, stroke: none)) })
#set text(font: "Liberation Sans", size: 10.5pt, lang: "fr", region: "ca")
#set par(leading: 0.6em)
#let navy = rgb("#1f3864")
#let bar(p) = box(width: 100%, height: 6pt, fill: white, stroke: 0.5pt + navy)[#box(width: p * 100%, height: 100%, fill: navy)]
#let sec(t) = block(above: 1em, below: 0.4em, text(fill: navy, weight: "bold", size: 12pt, upper(t)) + v(-0.55em) + line(length: 100%, stroke: 1pt + navy))
#let job(title, org, dates, ..items) = block(below: 0.9em)[
  #text(weight: "bold")[#title] #h(1fr) #text(style: "italic")[#dates] \
  #text(style: "italic")[#org]
  #list(..items.pos())
]
#table(columns: (5.4cm, 1fr), stroke: none, inset: 0pt, column-gutter: 0pt,
  table.cell(inset: 0.4cm)[
    #align(center)[#text(size: 20pt, weight: "bold", fill: navy)[Camille Gauthier]]
    #v(0.6em)
    #text(weight: "bold", fill: navy)[COORDONNÉES]
    #line(length: 100%, stroke: 0.5pt + navy)
    #text(size: 9pt)[
    Laval (Québec) \
    450 555-0173 \
    camille.gauthier\@example.com \
    linkedin.com/in/example-cgauthier
    ]
    #v(0.8em)
    #text(weight: "bold", fill: navy)[COMPÉTENCES]
    #line(length: 100%, stroke: 0.5pt + navy)
    Surveillance environnementale #bar(0.9)
    Endotoxines (LAL) #bar(0.85)
    Charge microbienne #bar(0.85)
    Tests de stérilité #bar(0.7)
    Documentation BPF #bar(0.8)
    LIMS #bar(0.75)
    Excel / Minitab #bar(0.65)
    #v(0.8em)
    #text(weight: "bold", fill: navy)[LANGUES]
    #line(length: 100%, stroke: 0.5pt + navy)
    Français #bar(1.0)
    Anglais #bar(0.8)
    #v(0.8em)
    #text(weight: "bold", fill: navy)[CENTRES D’INTÉRÊT]
    #line(length: 100%, stroke: 0.5pt + navy)
    Entraîneuse, équipe de hockey mineur (moins de 12 ans), Laval
  ],
  pad(left: 0.6cm)[
    #text(size: 13pt, fill: navy, weight: "bold")[Analyste en microbiologie CQ]
    #sec("Profil")
    Analyste en microbiologie CQ avec 3 ans d’expérience en fabrication biopharmaceutique (2 ans sur un site de substance active et un stage de 8 mois), surveillance environnementale de salles blanches et essais d’endotoxines et de charge microbienne selon les BPF. Collabore avec l’AQ aux enquêtes sur les écarts.
    #sec("Expérience professionnelle")
    #job("Analyste en microbiologie CQ", "Laboratoires Mont-Laurier inc., Laval", "janv. 2023 – présent",
      [Effectuer la surveillance environnementale courante (boîtes de sédimentation, boîtes de contact, échantillonnage actif de l’air) dans 4 salles blanches de grade B et C, environ 120 échantillons par semaine.],
      [Réaliser les essais d’endotoxines bactériennes (LAL) et de charge microbienne sur des échantillons en cours de fabrication et d’eau pour préparations injectables, avec des résultats libérés dans le délai cible de 48 heures.],
      [Enquêter avec l’AQ sur 15 dépassements du seuil d’action environnemental; rédiger la section microbiologie de chaque rapport d’écart et le résumé des tendances.],
      [Soutenir 1 inspection BPF de Santé Canada en retrouvant les registres de surveillance environnementale des salles blanches.],
      [Migrer le rapport mensuel de tendances environnementales vers un gabarit Excel, réduisant sa préparation de 2 jours à 1.],
      [Former 3 nouveaux analystes à la technique aseptique et à la saisie des échantillons dans le LIMS.])
    #job("Stage, laboratoire de microbiologie", "Dispositifs médicaux Boréal inc., Saint-Laurent", "juill. 2020 – févr. 2021",
      [Effectuer, sous supervision, des essais de charge microbienne et de stérilité sur plus de 200 lots de dispositifs stérilisés.],
      [Tenir le registre d’identification microbienne du laboratoire et mis à jour 12 procédures opératoires normalisées à la version en vigueur.],
      [Soutenir la validation d’un nouveau calendrier de surveillance des salles blanches en prélevant et ensemençant 6 semaines d’échantillons de référence.],
      [Présenter les résultats de l’échantillonnage de référence à l’équipe AQ à la fin du stage.])
    #sec("Formation")
    #text(weight: "bold")[Baccalauréat en microbiologie] #h(1fr) #text(style: "italic")[2018 – 2022] \
    #text(style: "italic")[Université de Sherbrooke] \
    Régime coopératif. Cours pertinents : microbiologie médicale, microbiologie pharmaceutique, biostatistique.
    #sec("Formations et certifications")
    - Rappel annuel des BPF (2025)
    - Formation sur la maîtrise de la contamination (2024)
    - Qualification à l’habillage aseptique (2023; requalification aux 6 mois)
  ])
