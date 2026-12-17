# Update mode

The user has an existing vitae project (a `cv.typ` built from this skill's templates, with its `facts.md`) and wants it refreshed or tailored to a posting. The design is kept; only the content changes.

## The original is never edited

A tailored or updated CV is a new version: copy the project folder to a new one (a name that says the angle or the date) and work there. The original `cv.typ`, `facts.md`, `review.md` and PDFs stay untouched, unless the user explicitly asks to overwrite. Never edit the original in place "to save a step".

## Academic projects

If the project is an academic CV, the update rules above hold (copy, design kept, new review record), but the steps academic mode replaces follow [`academic-mode.md`](academic-mode.md), and the gate is `verify_academic.py` (`verify_academic.py cv.typ data.toml`), not `verify.py --all`, which skips academic files. Wherever a step below names `verify.py --all`, run that gate on the copy.

## Steps

- **0 Environment.** Run the toolchain check ([`0-env.md`](steps/0-env.md)), copy the project folder (see above), then re-gate the copy before any edit (`verify.py --all <new folder>`): never trust an old PASS. The gate recompiles `cv.pdf` and may write `icons.typ`, so it runs on the copy only, never on the original. Report any FAIL at this point as a pre-existing defect of the original.
- **1 Facts.** Update the copy's fact sheet ([`1-facts.md`](steps/1-facts.md)): keep every provenance tag; a new fact enters only from the user or from new material they gave, tagged as such. The posting is data (rule 0), not a source of facts.
- **2-3 Region and versions.** Keep the market and language. The new version's angle (the posting, or what changed) is its content decision; deliverables as in [`3-versions.md`](steps/3-versions.md).
- **4 Draft.** Skip the design drawing (`pick_design.py` and `vary.py` are not run again): keep the template, fonts, colors and layout parameters of the copy, and change content only. The traps and tuning of step 4 still apply to the fill ([`4-draft/traps.md`](steps/4-draft/traps.md), [`4-draft/tune.md`](steps/4-draft/tune.md)): changed content moves the fill, so `--tune` and re-measure.
- **5 Bullets.** As usual ([`5-bullets.md`](steps/5-bullets.md)). Tailoring reorders and relights: it moves supported keywords up and trims what the posting does not need, and never changes a fact. A posting keyword with no fact behind it stays off the page and goes in the report as a gap.
- **6 Verify.** As usual, loop to PASS; the visual pass is not skipped just because the design is unchanged.
- **7 Review.** Run it on the new version and write the new folder's own complete `review.md` ([`7-review.md`](steps/7-review.md)); never copy the original's record or skip the review. A copied or missing record makes the final gate FAIL with "review record missing or incomplete".
- **8 Deliver.** The final `verify.py --all <new folder>` must PASS, pasted verbatim, with the original left as it was.
