# Contributing to vitae

Thanks for helping. This project is bilingual (English and French).

## Layout

The skill itself is `skills/vitae/` (`SKILL.md`, `references/`, `scripts/`, `templates/`, `assets/`, `LICENSE`, `SECURITY.md`): that folder, and only that folder, is what installers copy to users. It must stay self-contained (nothing in it may read a path outside it). Everything else at the root (`tests/`, `docs/`, `evals/`, the READMEs, `CHANGELOG.md`, the lint and CI config) is for contributors and is never shipped. `skills/vitae/LICENSE` and `skills/vitae/SECURITY.md` are copies of the root files (unit tests check they are byte-identical); there is no root `SKILL.md` and no symlink. Paths below are relative to `skills/vitae/` unless they start with `tests/`, `docs/` or `evals/`.

### Tree

Routers are the per-file index: `SKILL.md`, `references/regional.md` and `references/certifications/rules.md` list the files they load, so this tree does not.

```
SKILL.md                      # entry point: non-negotiable rules + one skeleton per step (<= 13000 B, gated)
references/                   # loaded on demand, never all at once
  regional.md                 #   router for regional/<region>/ (per-market depth, loaded for the target market)
  certifications/rules.md     #   router for professional-certification files
  steps/                      #   step bodies 0-8, read when the step starts
  fields/                     #   field packs (software-dev, trades, academic CV genre)
  design/core.md, family-common.md, fonts-colour-icons.md, draw-rules.md, separation-gate.md, families/   #   shared design rules, drawing rules, gate internals; one recipe per design family (14)
  *.md                        #   topic notes: ats, fonts, icons, known-traps, reviews, typst-primer, ...
templates/                    # Typst starting points
  resume.typ, lib.typ         #   annotated template + shared verified mechanics (hand-off is these two files)
  letter.typ                  #   cover-letter gabarit (checked by scripts/verify_letter.py)
  icons.typ                   #   EMPTY fallback, committed; a harvest writes the CV folder's copy, never this one
  academic/                   #   academic-CV gabarit (no design draw) + its data-file example
  families/<family>/          #   reference implementation of each family: resume.typ, resume-pair-b.typ
                              #   import ../../lib.typ (no copies); compile from the repo root:
                              #   typst compile --root . templates/families/<family>/resume.typ
    swiss-grid/resume-2page.typ #   the worked 2-page sample
scripts/                      # Python; the code is the package vitae/, the files below are thin entry points
  pick_design.py              #   deterministic design draw (family, fonts, labels, markers); --emit-typ prints the preamble
  verify.py                   #   gate + doctor + --tune
  verify_academic.py, verify_letter.py, verify_guide.py  #   entry points of the academic, letter and guide gates
  vitae/                      #   the package: core/, design/, verify/ (gates), fill, icons, palette; dependencies declared inline (PEP 723)
  measure_fill.py              #   ink-coverage measurement
  gen_palette.py              #   contrast-validated palettes
  harvest_icons.py            #   fetches icon paths into the CV folder's icons.typ at build time
tests/                        # integration/ (gate suite), unit/, backend_equiv.py, fixtures
docs/                         # sources.md, models.md (tested agents and models), extractors.md (PDF extractor behaviour)
(root) docs/assets/            # README example images, badges, family previews
```


Note on calibration: the fill targets, section-separation devices and the fourteen-family roster describe industry résumés only. [`templates/academic/`](skills/vitae/templates/academic/) (the academic-CV mode's gabarit) is outside that calibration and has its own gate.

## Language

Issues, PR descriptions and review comments can be written in English or French. Files in the repository ([`SKILL.md`](skills/vitae/SKILL.md), references, code, comments, commit messages) stay in English, except [`README.fr.md`](README.fr.md).

## What helps most

- **Field packs** — like [`references/fields/software-dev.md`](skills/vitae/references/fields/software-dev.md), for other fields (nursing, finance, trades, ...).
- **Regional market files** — every country is verified individually, from a source. Never generalise one candidate's experience to a country.

## Culture: measured, not eyeballed

Every claim must be verifiable, with a source or a command that reproduces it. "It looks fine" is not evidence; a gate that passes is.

## Before opening a PR

Run from the repository root (needs `typst`, `pdftotext`, Python 3 with Pillow, pypdfium2 and pypdf, and the fonts in [`references/fonts.md`](skills/vitae/references/fonts.md)):

1. Everything except spec validation, in one command:
   ```
   python -m pytest -q -n auto tests/integration    # add --quick for 3 templates and no fixtures; drop `-n auto` without pytest-xdist (slower, sequential)
   ```
   It runs the SKILL.md gates, the 29 templates against their fill targets (`pick_design.FAMILIES[f]['page']['fill']`; `swiss-grid/resume-2page.typ` at `2 94 96`), the `--doctor` simulations, the verify behaviour checks and the spacing fixtures with their gates (and that the fixtures match `tests/fixtures/gen.py`), on a scratch copy so the repo stays clean. It needs `pytest` (and `pytest-xdist` for `-n auto`); checks whose tool is missing are skipped with a reason. `--vitae-out DIR` keeps the template PDFs and PNGs in `DIR/pdf` and every check's log in `DIR/log` (default: a temp dir); Parallelism is pytest-xdist's: `-n auto` (or `-n N`), one scratch copy `DIR/work-<worker>` per worker, no `-n` = sequential. Every test must pass. CI runs the same command on every PR and attaches the 29 PDFs and PNGs as an artifact. Ruff, mypy and `tests/unit` are separate steps (`ruff check scripts tests evals`, `python -m mypy`, `python -m pytest -q -n auto tests/unit`).
   Before pushing, run it through `tests/ci_fonts.sh` (`tests/ci_fonts.sh python -m pytest -q -n auto tests/integration`): the host's fonts can differ from CI's (Fedora's Caladea is not Ubuntu's), which moves templates at the edge of the fill window. The script fetches the CI font set once into `~/.cache/vitae-ci-fonts` with `tests/fetch_fonts.sh` (the same script and pins `.github/actions/fonts` runs: pinned upstream sources and checksums, no distro packages) and runs the command in `bwrap` with the host fonts hidden (CI's runner may also expose its own preinstalled system fonts, only `fonts-noto-color-emoji` per the runner image readme, which `ci_fonts.sh` hides along with the rest); it needs `bwrap`, `typst`, `curl`, `git`, `tar`, `xz`, `ar` and `sha256sum`. To change a font pin, edit `tests/fetch_fonts.sh` only; it prints the new `FONTS_DIGEST` to paste on a mismatch. Install the Python dependencies (`pip install --require-hashes -r requirements.lock`, the file CI installs; regenerate it after a pin change in `pyproject.toml` `[dependency-groups] ci` with `uv pip compile --group pyproject.toml:ci --universal --python-version 3.11 --generate-hashes -o requirements.lock`) in a venv (`python -m venv ~/.cache/vitae-venv`), not with `pip install --user`: the gates run `python -I`, which ignores the user site, so a user-site `pypdfium2` makes some checks fail instead of skip.
   `tests/unit/test_skill_spec.py` validates `SKILL.md` against the Agent Skills spec with `skills-ref`, deliberately unpinned (latest spec; CI runs `pip install --upgrade skills-ref` after the hashed install). Upgrade it in local venvs too: `pip install -U skills-ref`.
2. Spec validation (the validator requires the directory name to match the skill name, which `skills/vitae` does):
   ```
   npx skills-ref validate skills/vitae
   ```

### Profiling a gate (local)

`python skills/vitae/scripts/verify.py --profile cv.typ 1 94 96` (and `skills/vitae/scripts/verify_academic.py --profile cv.typ data.toml`) runs the gate under cProfile and prints the 15 functions with the largest cumulative time on stderr after the usual lines; stdout and the exit code are unchanged. Maintainer tool: it is not in the usage text and no step of the skill mentions it.

### Batching verify runs in tests

`tests/integration/test_family_drawn_lines_gate.py` with `tests/integration/verify_batch.py` is the reference pattern: copy it, do not reinvent it.

- **When it pays (measured 2026-12-11).** Only when a case's fixed cost (Python start, imports, font store, preflight, about 0.37 s) is a large share of the case. Drawn-lines gate: -34 % CPU. Measured NO-GO: `test_templates` per family (1.05x wall, 1.2x CPU; Typst compile dominates, start-up is about 20 % of a test) and verify CLI snapshots in-process (at most 1.3x; heavy cases cost the same in-process). Estimate from the real per-case cost, not spawns x a constant; `--durations` sums under contention overstate a module's time.
- **Project rule.** Adopt a batch only at >= 5 % of the leg AND >= 2x on the targeted part, measured with alternating runs and a median.
- **Safety properties** (what the reference implements, all required): each case's section ends with a `CASE OK <rel>` or `CASE FAIL <rel>` verdict line; the test fails, naming the case, on a FAIL line, a truncated section, a missing section, a batch return code outside 0/1 (a signal) or a timeout (naming the last case started); one pytest test per batch unit, no sharing across workers (the root `conftest.py` forces `--dist worksteal`).

### Mutation testing (local, not in CI)

One entry point: `tests/mutation_gate.sh` (bash; WSL on Windows). It needs a Python 3.11 venv with mutmut 3.8.1 (`~/.cache/vitae-mut311`; the script header gives the install line), runs mutmut on a scratch copy of the repo (mutmut only strips a leading `src.`, so the copy gets `src -> skills/vitae/scripts`; the repo itself is untouched), and writes its own mutmut config per module. `MUTATION_GATE_MODULES="skills/vitae/scripts/vitae/verify/letter.py"` picks the module(s); `MUTATION_GATE_KEEP=1` keeps the copy and prints its path, then `cd <kept>/repo && ~/.cache/vitae-mut311/bin/mutmut results | show <mutant> | browse`. The tests that run are the `tests/unit` files that import the module. Survivors are either equivalent mutants (no behaviour change: case-insensitive regex keys, `encoding="UTF-8"`, unread initial values) or test gaps; kill the latter with a behaviour test, never one that mirrors the code. Equivalent survivors seen so far: UTF-8 spelling variants of `encoding=` (`UTF-8`, `UTF-8-SIG`; a dropped `encoding=` is killed by `tests/unit/test_verify_locale.py`, which reads non-ASCII files under `LC_ALL=C -X utf8=0` in a subprocess), case-insensitive regex and field keys, no-op arguments (`split(None)`, `maxsplit`, `ensure_ascii=None`), and initial values that are overwritten before any read, `int.from_bytes` without `byteorder` ("big" is the default since 3.11, the floor), `None` for a falsy flag (`ensure_ascii=None`), a dict `.get(None, default)` where no key is `None`/`""`, and help-string text of argparse options (flag names and defaults are pinned through `parse_args`, prose is not).

Pre-push (local, never in CI): with no module list it runs mutmut on the `skills/vitae/scripts/vitae/` modules changed since the last tag, on a scratch copy with a Python 3.11 venv (`~/.cache/vitae-mut311`; the script header gives the install line), prints the kill rate per module and exits non-zero below `MUTATION_GATE_THRESHOLD` (default 85 %) or when a module stalls past `MUTATION_GATE_TIMEOUT` (mutmut's own timeout counts CPU time, so a mutant blocked at 0 % CPU never trips it). `MUTATION_GATE_MODULES="scripts/vitae/verify/letter.py"` forces the module list. The gate runs pytest with `-m "not typst and not sweep"`: tests marked `sweep` (hundreds of seeds per family, statistical spread) are skipped too, since each draw goes through mutmut's trampoline and the stats phase otherwise takes tens of minutes; CI still runs them. Tests that compile with Typst or spawn a skill script carry `@pytest.mark.typst` (CI still runs them), so a module covered only by such tests shows low kill rates until a pure test covers it.

## Branching

`main` always holds the latest released, tested version: `npx skills add/update` installs the default branch, so anything merged to `main` ships to every user at once. Fork, work on a topic branch, open the PR against `main`. PRs are merged at release time with the version bump and CHANGELOG entry, not one by one. There is no long-lived dev branch.

## Rules for templates

- The repo holds no symlinks (claude.ai rejects zips containing them, and Windows checkouts break them): family templates import the shared files by relative path (`#import "../../lib.typ": *`), so they compile only with `--root` on an ancestor (by hand, from the repo root: `typst compile --root skills/vitae skills/vitae/templates/families/<family>/resume.typ out.pdf`) — `verify.py` adds it for you. `pick_design.py --init` rewrites that import to `"lib.typ"` in the starter it copies out. Never add a symlink.
- A change to `templates/lib.typ` must keep the 29 templates pixel-identical, or the PR must say why not.

Python scripts must type-check with mypy (config in `mypy.ini`, run `python3 -m mypy`) and with pyrefly (config in `[tool.pyrefly]` of `pyproject.toml`, unknown-type rules on, pinned `pyrefly==1.5.3` in CI; run `pyrefly check`), and target Python 3.11 or later: the minimum is the oldest maintained Python (3.11 today; `tomllib` requires it), and `typing_extensions` is for type checking only (imported under `TYPE_CHECKING`, never at run time).

## Reference file format

Applies to `references/regional/**`, `references/certifications/**` and `references/fields/**`, except `*-common.md`, `overview.md` and stubs under 80 words (`tests/unit/test_reference_format.py` checks the mechanical rules).

- H1 is `# <Genre>: <Subject>`; genres: Market, Education, Regulated professions, Health professions, Academic, Outbound, Law, Field pack, Certifications, Foreign workers, Gulf nationalisation, Gulf credentials. Add a genre only if none fits.
- The first paragraph is `Loaded on demand when <trigger>.`, optionally followed by a `Read together with` sentence linking the parent file and at most one scope sentence.
- Market files open with `## At a glance` (bullets in this order when present: Paper, Photo, CV language, Personal data, Length, then others).
- Scope sentences beyond those allowed in the first paragraph go in a `## Scope` section placed right after the first paragraph (after `## At a glance` in Market files, since At a glance must be the first H2).
- Common section names when the topic exists: `## Protected titles`, `## Application package`, `## Personal data and law`; country-specific sections after.
- Every sourced fact carries its S### id, in the form `(Publisher, « Title », consulted YYYY-MM-DD, S###)` or plain S### where the sentence already names publisher, title and date. The date verb is `consulted`, never accessed, retrieved, read or consulté. An optional publication or revision date goes before `consulted`, with no verb: `(Publisher, « Title », 2023-05-26, consulted 2026-11-07, S295)`. A source read only through a Wayback capture uses `snapshot YYYY-MM-DD` in place of `consulted YYYY-MM-DD`. When docs/sources.md records no consulted date for an entry, use `consulted 2026-11-07`, the verification date in its header; an undated source keeps `undated` before it.
- No URLs in `references/` (they live in `docs/sources.md`).
- Naming: a country with several files gets a folder `<country>/` (`market.md`, `education.md`, ...); a country with one file is `<country>.md`.
- Outbound guides (candidates from an origin applying abroad) live in an `outbound/` folder directly under the origin's folder, one file per DESTINATION, no `to-`/`outbound-` prefix (`quebec/outbound/france.md`). The shared file is `common.md`, or `<group>-common.md` when only some files of the folder share it (`india/outbound/europe-common.md`).
- An origin with a single outbound guide uses `<origin>/outbound.md` (`middle-east/near-east/outbound.md`). `test_outbound_naming` enforces the prefix ban and the genre-to-folder rule.
- Confidence: a sourced fact carries its S###; an unsourced fact kept as a warning carries `LOW, unsourced`; an unchecked point carries `not checked`. No HIGH, MEDIUM, unverified, not sourced, bare LOW or LOW confidence.

### Family file format

`references/design/families/*.md` (`tests/unit/test_family_files_format.py` checks it, against `FAMILIES` in `scripts/vitae/design/tables.py`).

- Line 1 is `## N. <stem> — <tagline> · register: <x>`: H2, `N` unique across files, `<stem>` the file stem. An intro line follows.
- Optional free paragraphs led by a bold phrase (`**Locked to software, twice.**`) may follow the intro, before the bullets; they are not label-checked.
- Then one bullet per label, `- **Label**` followed by `:` (or a parenthetical qualifier, then `.` or `:`). Core labels, all required, in this order: Heading device, Skills block, Accent role, Icons, Header, Type, Accents, Verified.
- Optional labels, each in a fixed slot: List marker (after Icons), Family variant (after Header), Section order (after Header and Family variant, before Type), Gabarit (after Accents, before Verified). No other label.
- The last line is the `- Markets:` bullet.

## Where to edit

[`SKILL.md`](skills/vitae/SKILL.md) is a slim entry point and `tests/integration` fails above 13000 bytes. Add or change step detail in `references/steps/N-<slug>.md` (academic mode in [`references/academic-mode.md`](skills/vitae/references/academic-mode.md), traps in [`references/known-traps.md`](skills/vitae/references/known-traps.md)); keep `SKILL.md` to the rules and the per-step skeleton. Every `references/`, `scripts/` or `templates/` path cited must exist (also gated).

- Markdown prose is not hard-wrapped: one paragraph or list item per line.

## Version bump

A user-visible change bumps all together: `version:` in [`SKILL.md`](skills/vitae/SKILL.md), `version` in four manifests ([`skills/vitae/.claude-plugin/plugin.json`](skills/vitae/.claude-plugin/plugin.json), [`.codex-plugin/plugin.json`](.codex-plugin/plugin.json), [`skills/vitae/.cursor-plugin/plugin.json`](skills/vitae/.cursor-plugin/plugin.json) and the root [`plugin.json`](plugin.json), the Agent Plugins one; never in `marketplace.json`; `tests/unit/test_plugin_manifest.py` checks all four), the **Status** line near the top of `README.md` and `README.fr.md` (the badges carry no version; `bash docs/assets/badges/regen.sh` only restyles them), and a [`CHANGELOG.md`](CHANGELOG.md) entry.
