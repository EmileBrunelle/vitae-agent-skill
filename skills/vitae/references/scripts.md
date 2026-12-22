# Script options

The options `SKILL.md` and the step files do not already show, one line each (`<script> --help` lists all of them). Read this only when a command in a step is not enough.

- `pick_design.py --list`: print every design family with its register, accents, fonts and order, then exit.
- `pick_design.py --name "<candidate>" --field <field> --audacity expressive`: the colour dial (`sober`, `expressive` or `bold`; default `sober`), raised only on the explicit request of the candidate or user.
- `pick_design.py --name "<candidate>" --field <field> --emit-typ`: print a paste-ready Typst preamble for the drawn recipe instead of the report.
- `pick_design.py --name "<candidate>" --field <field> --init <cv folder> --force`: with `--init`, overwrite an existing `cv.typ` (it refuses by default).
- `pick_design.py --name "<candidate>" --field <field> --no-font-check`: skip the local `typst fonts` availability check (tests and sandboxes without Typst).
- `gen_palette.py --family <name> --seed "<candidate name>" [--audacity sober] [--hue <degrees>] [--typst]`: the contrast-validated palette of a family; `--hue` fixes hue A (the `vary.py` draw uses it), `--typst` prints the `#let` block instead of the report.
- `vary.py --seed "<candidate name>" --salt <text>`: a second draw for the same name (any text changes every pick).
- `vary.py --seed "<candidate name>" --date "<a date string of the CV>"` (repeatable): sizes the date gutter (`date-place=gutter`) from the longest date word; without it a 12-character word is assumed.
- `vary.py --seed "<candidate name>" --json`: the picks and snippets as one JSON object instead of text.
- `verify.py cv.typ PAGES --allow-placeholders`: skip the template-placeholder gate; for the shipped templates themselves, never a real CV.
- `verify.py cv.typ PAGES --rebuild`: skip only the review-record check, for a candidate's own `rebuild.py`; never the agent's final run.
- Environment `VITAE_TYPST=cli|api`: force the typst route (default: the Python package first, the CLI on PATH as fallback); a route that is not available is ignored and `--doctor` says so.
- `verify.py --gates cv.typ cv.pdf --root <repo folder>`: the typst-query layout gates alone, on an already compiled PDF; `--root` is the Typst root when the CV imports the repo's templates.
- `verify.py --pdf-gates cv.pdf`: the objective extraction checks alone, on a PDF vitae did not build (no `.typ`; an existing CV to evaluate): empty or scanned text, letterspacing, soft hyphens, template placeholders, a date alone at a page foot (WARN), a URL or email cut at its own hyphen at a line end (WARN here, FAIL in the CV gate: extraction drops the hyphen), text a reader cannot see. The gates that read a source (sections, reading order, facts, layout marks) are not run, so a PASS is not a verdict on the whole CV. `--json` is honoured; exit 0 PASS, 1 FAIL, 2 usage error.
- `verify.py --docx-gates cv.docx`: the same for a Word file (stdlib only, no added dependency): empty text, letterspacing, soft hyphens and template placeholders on the body text, plus structural facts with their location (tables, text boxes, header/footer text with contact details, multi-column sections, letter spacing above Normal, images, fonts and embedding), WARN or INFO only. Page count and fill are reported as not checked. A file that is not a readable .docx (corrupt zip, no `word/document.xml`, malformed XML, DOCTYPE, over 50 MiB uncompressed) exits 1 with one line. `--json` is honoured; exit 0 PASS, 1 FAIL, 2 usage error.
- `verify.py --render cv.pdf --out <dir> --ppi 90 --crops`: one PNG per page at 90 ppi (10 to 600); `--crops` adds 300 ppi crops of the fills and icons.
- `verify_academic.py --doctor`: check the dependencies only, no files needed.
- `verify_academic.py cv.typ data.toml --rebuild`: skip the review-record check, for the candidate's own `rebuild.py`.
- `verify_letter.py letter.typ EMPLOYER "JOB TITLE" --allow-placeholders`: skip the template-sample check (the shipped `templates/letter.typ` only).
