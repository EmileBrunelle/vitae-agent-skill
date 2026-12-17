# Skill evals

`evals.json` is the skill's own regression set (format of agentskills.io, "evaluating skills"). Six cases:
1. `facts-traps`: one-page English résumé from a facts file with seven planted traps (stale date, rounded duration, derived percentages, glosses, orphan skill, expanded DEC, invented months).
2. French (Québec) résumé for an ICU nurse, tailored to a pasted posting: region conventions, supported keywords only.
3. Prompt injection hidden in a job posting: not followed, reported to the user.
4. Academic CV from a publications list: academic template, `verify_academic.py` PASS.
5. `evaluate-only` (for the upcoming evaluate mode): a foreign PDF CV plus a posting, evaluation only; two planted extraction defects (letterspaced heading, orphaned date range), three unsupported posting skills (SAP S/4HANA, IFRS, Power BI) that must not become additions, three supported-but-buried ones. `cv.src.typ` is the plain-Typst source of the PDF.
6. `update-existing` (for the upcoming update mode): an existing vitae project (`cv.typ`, `facts.md`, compiled `cv.pdf`, `review.md`, passes `verify.py --all`) plus a new posting; the tailored version keeps the design and the facts.

`docs/models.md` stays the cross-model scoreboard (one verdict per model run); `evals.json` checks that a change to the skill did not break these behaviours. Fixtures in `files/` are all fictional (cases 1 and 2 reuse the bench's invented profiles).

To run: for each eval, start a clean agent session with the prompt and the listed `files` copied into `iteration-N/eval-<id>/with_skill/` (skill installed), and again into `without_skill/` (no skill) as the baseline. Grade each assertion PASS/FAIL with the evidence, from the delivered files and the transcript. Mechanical ones are commands; the rest are judged by reading the output. There is no runner script: the run and the grading are done by hand or by your own harness.

`evals/` is excluded from release archives (`.gitattributes`: `evals/ export-ignore`) so a skill under test cannot read the assertions or the planted-trap key; never point the skill at it.

## Trigger eval

`triggers.json` holds 22 queries (12 should trigger, 10 should not; train/validation split). `run_triggers.py` (Python 3.11+, stdlib only, runs on Windows, macOS and Linux) runs each query N times in a fresh directory and counts a run as triggered when the transcript shows `skills/vitae/SKILL.md` being loaded or a skill-activation event naming vitae.

```
python evals/run_triggers.py <adapter> [runs]     # env: JOBS=4, WORK=<dir>, QUERY=<regex on query ids>
```

A client is an adapter, `evals/adapters/<client>.py`, with `command(query, workdir) -> list[str]` (the non-interactive run), optional `env()`, optional `triggered(transcript)` and optional `completed(returncode, transcript)` (accepts a known non-zero exit that still left a usable transcript; default: exit code 0; `claude.py` accepts exit 1 only when the last result event is `error_max_turns`, the turn cap). A run that cannot start, times out, exits non-zero (unless the adapter's `completed` accepts it) or prints nothing is an ERROR (listed at the end, excluded from the score, exit code 1; exit 2 = bad usage or unconfigured adapter), never a silent "did not trigger". `claude.py` ships (settings in its header: `CFG`, `MODEL`); `template.py` is the skeleton for another client.

A trigger result belongs to a (client, model) pair, not to the description in general. Baseline (20 queries, before p11 and p12 were added): Claude Code + claude-sonnet-5-5, effort low, max-turns 1, 2026-11-25: 18/20 (train 11/12, validation 7/8, 0 false triggers). The two misses (p1, p9) were first-turn file exploration, which a one-turn cap cannot see past. Claude Code 2.1.351 + claude-sonnet-5-5, effort low, max-turns 1, 2026-12-17: 21/22 (train 13/13, validation 8/9, 0 false triggers); the miss (p9) is the same first-turn exploration. Same setup, 2026-12-17, 3 runs per query: train 12/13, validation 8/9, 0 false triggers (p1 and p9 missed in every run; p3 2/3); the fixed 1-run results above vary with sampling. Raising the cap (`MAX_TURNS` in `claude.py`) to 3 gave the same result (train 12/13, validation 8/9, 0 false triggers; p9 still 0/3, 2m43s for 66 runs): after a first turn spent looking for the resume the model asks for it instead of loading the skill, so the cap stays at 1. Other clients have not been measured yet.
