# Font provenance and installation

`scripts/pick_design.py` is the single source of truth for **which** faces each design family may draw (its `FONTS` table). This file answers the other question: when the script prints a face with provenance **`GF`**, where does it come from, what is its licence, and how do you install it.

Provenance in `pick_design.py` takes exactly two forms:

| Provenance | Meaning |
|---|---|
| `upstream: <source>` | from the named publisher or repository (see *Upstream sources* below), not from Google Fonts: download it and install it with Route 1 |
| `GF (...)` | on Google Fonts: download it (routes below) and install it with Route 1 |

A face already installed on the system (any OS) is seen by `typst fonts` and needs no download: run `typst fonts` first, and download only what it does not list.

Every face in every pool is under the **SIL Open Font License 1.1 (OFL)** except where the table says otherwise. OFL permits redistribution and embedding in a PDF without attribution in the document, which is why the pools are restricted to it: a CV is a file you hand to strangers, and a font you cannot legally embed is a font that will be substituted on their machine.

**None of these files are vendored in this repository.** The skill ships recipes, not binaries. That keeps the repo small and the licences unambiguous.

## The two installation routes

### Route 1 — install into the user font directory (persistent, recommended)

Once per machine. Every Typst run then sees the face, with no flags, and so does every other application.

```sh
# Linux / BSD
mkdir -p ~/.local/share/fonts/vitae
cp /path/to/downloaded/*.ttf ~/.local/share/fonts/vitae/
fc-cache -f                      # rebuild the fontconfig cache

# macOS
cp /path/to/downloaded/*.ttf ~/Library/Fonts/

# Windows (per-user, no admin needed)
#   copy the .ttf files into %LOCALAPPDATA%\Microsoft\Windows\Fonts
```

Verify — this is the check that matters, because Typst matches on the family name that `typst fonts` reports and nothing else:

```sh
typst fonts | grep -i "geist"
```

If the family does not appear, Typst will silently fall back to the next entry in the family's pool. A missing font is only a *warning* in Typst, never an error, so an unverified install shows up as a CV in the wrong typeface rather than as a failure. `scripts/verify.py` surfaces the compile warning, but `typst fonts` is the direct answer.

### Route 2 — `TYPST_FONT_PATHS`, no installation

Useful in CI, in a container, or when you do not want to touch the user profile. Keep the files anywhere and point Typst at the directory with the environment variable `TYPST_FONT_PATHS` (colon-separated on Unix, semicolon on Windows):

```sh
export TYPST_FONT_PATHS=$PWD/fonts
```

The scripts honour it on both typst routes (typst-py, which they use first, and the `typst` CLI, the fallback): they pass it to typst-py as `font_paths`, and the CLI reads it itself. `--font-path` is only for typing `typst compile --font-path ./fonts --pdf-standard a-2a,ua-1 cv.typ cv.pdf` yourself.

Caveat: the variable is *additive* to the system fonts, and it lives in one shell session. Anything started from another shell will not see those faces. Route 1 is the one that survives.

## Downloading from Google Fonts

Two equivalent ways, both giving the same OFL files:

- Web: Google Fonts, the family's specimen page → *Get font* → *Download all*. The zip contains the static instances and/or a variable build.
- Git, for all of them at once: clone the Google Fonts repository (`google/fonts`, shallow) then take `ofl/<familyname>/` (lowercased, no spaces).

Variable fonts are fine and are what Google now ships for most families — a single `Family[wght].ttf` covers every weight the recipes ask for. Note that a variable build sometimes reports a different family name than the specimen page suggests: `Bricolage Grotesque` installs as **`Bricolage Grotesque 96pt`**, and that longer string is what has to appear in the `#let dispf = (...)` tuple. Always trust `typst fonts` over the download page.

## When the Google Fonts host is filtered — npm `@fontsource`

Sandboxed web agents sometimes cannot reach `fonts.google.com` or `fonts.gstatic.com`. The same OFL families are published on npm as `@fontsource/<family>` (lowercase, hyphenated: `@fontsource/sora`). This route worked in a Claude Code Web run; it is not part of the test suite.

1. Fetch the package pinned and verified. The family is only known at run time, so resolve the exact version once (`npm view @fontsource/<family> version`, or `dist-tags.latest` in the registry JSON at `registry.npmjs.org/@fontsource/<family>`), and the integrity of that version (`npm view @fontsource/<family>@<version> dist.integrity`, or `versions[<version>].dist.integrity`: `sha512-<base64>`). Then only `npm pack @fontsource/<family>@<version>`; npm checks the tarball against the registry integrity itself. If npm is blocked, download `versions[<version>].dist.tarball` with Python `urllib`, compute `base64(sha512(bytes))` and compare it to `dist.integrity` BEFORE extracting; refuse on mismatch. Never fetch an unpinned name or a bare `latest`. Record `// FONTS-SRC: @fontsource/<family>@<version> <integrity>` in the `cv.typ` banner on its own line after the `// vitae` header, `// VARIATION:` and `// FAMILY:` lines (line 4 or later, never between them); a rebuild refetches that exact version and stops if the integrity differs.
2. Take the weights the recipe needs from `package/files/`: `<family>-latin-<weight>-normal.woff2`, and ONLY the `*-latin-*` files, never `*-latin-ext-*`. @fontsource splits each family into per-script subsets (`latin`, `latin-ext`, `cyrillic`, …); a `latin-ext` file carries the same family name but no basic Latin glyphs, so once installed it shadows the real `latin` file and Typst draws the body in its bundled Libertinus Serif WITHOUT any warning (Claude Code web run 23). If the CV needs letters beyond Latin-1 (Polish, Czech, Romanian, Turkish…), the subset route cannot serve it: use the Google Fonts route above, or merge the subsets into one font file first. Check the file names in the package rather than trusting this list.
3. Convert with fonttools (the `woff` extra brings brotli): `uv run --with 'fonttools[woff]' python3 -c "from fontTools.ttLib import TTFont; f=TTFont('x.woff2'); f.flavor=None; f.save('x.ttf')"`; without uv, `pip install 'fonttools[woff]'` then the same `python3 -c`.
4. Install the `.ttf` files with Route 1 or Route 2, then confirm with `typst fonts` that the family name is the one the recipe uses.
5. Prove that the body is drawn in the family you installed: `pdffonts cv.pdf` (poppler) must list only families that `cv.typ` asks for, no `LibertinusSerif` unless it is requested. `scripts/verify.py` runs the same check on every compile (the `font fallback` line, per character, needs pypdfium2) and FAILs when letters are drawn in an unrequested family.

## The faces

### Upstream sources

These faces are not taken from Google Fonts. Each comes from its publisher; the CI font set (`tests/fetch_fonts.sh`) fetches exactly these:

| Family | Source |
|---|---|
| Nimbus Sans, URW Gothic, P052, C059, URW Bookman | URW base35 fonts, ArtifexSoftware `urw-base35-fonts` repository |
| Liberation Sans | Liberation Fonts, official 2.1.5 release (TrueType archive) |
| Adwaita Sans, Adwaita Mono | GNOME `adwaita-fonts` repository |
| Cantarell | GNOME Cantarell 0.303.1 (the GNOME version, not the older, taller Google Fonts build) |
| STIX Two Text | STIX Fonts, STIPub `stixfonts` repository |
| DejaVu Sans Mono, Libertinus Serif | embedded in Typst: nothing to download |

Family names below are written **exactly as `typst fonts` reports them** — that string is what goes in a recipe. All OFL 1.1 unless noted.

### Google Fonts faces

These faces come from Google Fonts: download one with the routes above, then install it with Route 1 or Route 2.

| Family | Specimen (`fonts.google.com/specimen/…`) | Foundry / note |
|---|---|---|
| Alegreya | `Alegreya` | Huerta Tipográfica — carries old-style **and** tabular figures, which is why the classic families use it |
| Archivo | `Archivo` | Omnibus-Type |
| Big Shoulders Display | `Big+Shoulders+Display` | condensed poster display; variable `[wght]` |
| Bricolage Grotesque | `Bricolage+Grotesque` | Atelier Triay. Reports as **`Bricolage Grotesque 96pt`**; no italic |
| Chivo | `Chivo` | Omnibus-Type; variable, with italic |
| Crimson Pro | `Crimson+Pro` | book serif |
| DM Sans | `DM+Sans` | Colophon / Deep Mind commission |
| Fira Sans | `Fira+Sans` | Mozilla / Carrois; Fira Sans Condensed ships in the same family |
| Fira Mono | `Fira+Mono` | Mozilla / Carrois |
| IBM Plex Sans | `IBM+Plex+Sans` | IBM |
| IBM Plex Mono | `IBM+Plex+Mono` | IBM |
| Familjen Grotesk | `Familjen+Grotesk` | variable, with italic |
| Geist | `Geist` | Vercel |
| Geist Mono | `Geist+Mono` | Vercel |
| Hanken Grotesk | `Hanken+Grotesk` | variable, with italic |
| Instrument Sans | `Instrument+Sans` | Instrument; variable `[wdth,wght]` |
| JetBrains Mono | `JetBrains+Mono` | **disable ligatures** in a CV — the coding ligatures mangle extraction |
| Karla | `Karla` | |
| Libre Franklin | `Libre+Franklin` | |
| Manrope | `Manrope` | |
| Newsreader | `Newsreader` | Production Type |
| Onest | `Onest` | variable `[wght]` |
| Outfit | `Outfit` | geometric display |
| Piazzolla | `Piazzolla` | |
| PT Serif | `PT+Serif` | ParaType |
| Public Sans | `Public+Sans` | USWDS (US federal design system) |
| Red Hat Mono | `Red+Hat+Mono` | Red Hat |
| Schibsted Grotesk | `Schibsted+Grotesk` | Bakken & Bæck |
| Sora | `Sora` | |
| Source Sans 3 | `Source+Sans+3` | Adobe |
| Source Serif 4 | `Source+Serif+4` | Adobe |
| Space Grotesk | `Space+Grotesk` | the sanctioned display face where Montserrat is banned |
| Spectral | `Spectral` | Production Type |
| Unbounded | `Unbounded` | heavy display |
| Work Sans | `Work+Sans` | |

`Red Hat Display` and `Red Hat Text` (used by `color-band`) belong to the same Google Fonts family group as Red Hat Mono. `Caladea`, `Noto Sans`, `Noto Sans Mono`, `Noto Serif`, `Open Sans`, `PT Sans` and `Vazirmatn` are Google Fonts families too (their `GF` provenance in `pick_design.py`).

## The three families with no system display face

Documented exemption to the pools' "at least one system-set member per role" rule: **avant-poster**, **gutter-rail** and **hard-edge** have no display-pool member among the faces a standard OS font set provides. Their registers — a wonky/heavy grotesque, a ruled technical grotesque, a condensed poster face — have no equivalent there, and substituting a neo-grotesque erases the family. Their *body* pools do carry such a member. If you draw one of these three, installing its display face is not optional; `pick_design.py` names the face and this file says where it comes from.

## Adding a face to a pool

Vet it first — [`references/design/draw-rules.md`](design/draw-rules.md) § Font vetting has the checklist (licence, figure sets, weight coverage, no over-used display defaults, extraction behaviour). Then add it to `FONTS` in `scripts/pick_design.py`, which is the only list; adding it here as well would create a second list that drifts. This file documents *provenance and installation*, never which family may use what.
