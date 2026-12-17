## 6. bold-display — geometric display, heavy contrast · register: modern

Avant-Garde-lineage display type: oversized geometric caps, big weight jumps, colour spent on the name.

- **Heading device**: 13pt UPPERCASE `dark` display title, then a **2.5pt accent rule on the title's own line**, from the title to the right margin (an 8pt `box` gap, not `h()`: the device's height argument is named `h`; then `box(width: 1fr, height: 0pt, baseline: -3.9pt, line(length: 100%, stroke: 2.5pt + accent))`: lifted to the middle of the caps). The heavy rule is the family's identity; it sits beside the title, never under it (the rule rule of core.md: inline by default).
- **Skills block**: bold title-case label, a 12pt gap, then the items — no colon, no dash, no punctuation; weight and space do the separating.
- **Accent role** (DUOTONE, see fonts-colour-icons.md § Duotone): hue **A** is spent on the name (29pt) and nothing else; hue **B** carries the heading rules, the list markers and the icons. Everything else `dark`/`ink`.
- **Icons**: **solid** style, hue **B**, on the contact lines — platform marks in hue B too.
- **Header**: oversized accent name left, role line below, contacts on two left-aligned lines with wide `#h(9pt)` gaps instead of separators.
- **Type**: a geometric display face for the name over a neutral sans body. With URW Gothic, `weight: "bold"` maps to URW Gothic Demi — verified rendering, not a fallback. Pool: `pick_design.py` FONTS `bold-display`.
- **Accents** (complementary harmony). Validated A→B pairs (hue B = the opposite hue, one notch calmer, contrast in brackets), never mixed across rows: `#8c3b00` rust → `#105a90` steel (7.3) · `#0e6862` teal → `#72191f` oxblood (11.2) · `#3b3486` indigo → `#7d3312` sienna (8.9 — olive `#4e512a` was dropped, its hue 65° sits inside the muddy band) · `#b3261e` red → `#1a6265` petrol (7.1).
- **Verified**: leading `0.502em`, spacing `0.582em`, list spacing `0.672em` (item gap above leading, 2026-11-26 rhythm fix), section `above` 16.5pt (21.5pt airy), 6pt after the title (2.3:1) → 1 page, fill 96%, white-run ratio 5.00 (2.5% of page height). Its heavy inline rule carries the boundary, which is why it clears the floor on so little white. Default labels: Profile / Expertise.
- Markets: tech, product, design-adjacent, startups. Not for conservative markets. Photo: no.
