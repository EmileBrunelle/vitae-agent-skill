# Third-party notices

## Icon path data — none redistributed
This repository contains no third-party icon artwork. The contact and
platform marks are fetched from the Iconify API (https://iconify.design)
into a generated templates/icons.typ at the moment a CV is built, by
scripts/harvest_icons.py; that file is not committed. The sets drawn from
(Bootstrap Icons, Tabler Icons, Phosphor: MIT; Simple Icons: CC0)
each remain under
its own licence, restated in the header of the generated file. A licence
covers the drawing, not the trademark.

## Typefaces
No font binaries are distributed with this skill. The font pools in
scripts/pick_design.py name faces that are either packaged by common Linux
distributions or available from Google Fonts under the SIL Open Font
License 1.1. See references/fonts.md for provenance, licences and
installation. Each face remains under its own licence.

## Why nothing third-party ships
None ships here. The contact and platform marks (LinkedIn, GitHub, GitLab, Behance, Dribbble, ArtStation, Instagram, YouTube, Vimeo, SoundCloud, Medium, Substack, ORCID, Google Scholar, X, Bluesky, Mastodon, Threads, Stack Overflow, and more for music, photography, research, data, crafts and streaming; email, phone, pin, website) are path data owned by their icon projects — [Bootstrap Icons](https://github.com/twbs/icons), [Tabler Icons](https://github.com/tabler/tabler-icons), [Phosphor](https://github.com/phosphor-icons/core) (MIT), [Simple Icons](https://github.com/simple-icons/simple-icons) (CC0) — so this repo stores the address, not the drawing: `scripts/harvest_icons.py <cv folder>` fetches them from the [Iconify API](https://iconify.design) into an `icons.typ` **in the deliverable folder**, beside the `lib.typ` copied there, at the moment a CV is built. The [`templates/icons.typ`](skills/vitae/templates/icons.typ) in this repo is the committed fallback with every mark EMPTY, so `#import "icons.typ": *` always resolves — a clone with no network and no script run still compiles. Nothing to vendor, nothing to keep in sync with upstream, and no tag to track. When the API is unreachable the script says so on stderr and writes empty marks: the CV compiles with no icons and its contact URLs in plain text — still valid, still ATS-readable. Note that a licence covers the drawing, never the trademark: using a logo on a CV is nominative use, a separate question from redistributing the path. No font binaries ship either: the pools name faces from their upstream source (Google Fonts or the publisher), mostly under the SIL Open Font License 1.1 — see [`references/fonts.md`](skills/vitae/references/fonts.md) for provenance and installation into your user font folder (check `typst fonts` first).
