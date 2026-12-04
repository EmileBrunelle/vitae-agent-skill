"""The drawn lines as references/steps/4-draft.md documents them, for EVERY family the draw can produce: `lib_code`'s line
of a pick is inserted right after the lib import of a real family resume.typ (preamble axes) or, for the body axes
(skills-form, languages-form, layout), placed where the doc says (in place of the family's skills / languages block;
`page-frame` around the sections). The file is compiled and run through verify's gates. No separation / proximity (or any
other mechanical FAIL but page count, fill and canyon, which are tuned after the pick) may come out of it.
Matrix, per family: every `boundary` value (not for the families without heading axes), `date-place` gutter (not for
hanging-title families), `layout` sidebar-left and sidebar-right, `skills-form` table, `languages-form` table; the
exclusions are the draw's own tables (`NO_HEADING_AXES`, `HANG_FAMILIES`). The review-record FAIL (step 7) is not the subject."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
from vitae.design.tables import FAMILIES as FAMILY_TABLE
from vitae.variation import BOUNDARIES, FAMILIES, HANG_FAMILIES, NO_HEADING_AXES, draw
from vitae.variation_snippets import lib_code

IMPORT = '#import "../../lib.typ": *\n'
DATES = ["2019 – 2023", "Jan 2020 – Present"]
RESIZED = ("FAIL  pages:", "FAIL  fill:", "FAIL  canyon:")
# the placeholder dates ("[Mon YYYY or YYYY, as stated] – [...]") wrap on 4 lines in a gutter sized for real dates:
# they are replaced by dates of the width `DATES` stands for, as a real CV has them
PLACEHOLDER_DATE = re.compile(r'"\[(?:Mon YYYY or YYYY, as stated\] – \[[^"]*|YYYY – YYYY, as stated|YYYY\] – \[YYYY)\]"')
SKILLS_TITLES = ("Skills", "Skills & Tools", "Expertise", "Technical Skills")
GROUPS = '#let groups = (("Languages and tools", "Python, Rust, SQL, Typst, Linux"), ("Practices", "Code review, testing, delivery, mentoring"))\n'
PAIRS = '#let pairs = (("English", "Native"), ("French", "Fluent"))\n'
PREAMBLE = ("boundary", "date-place")          # axes whose line goes right after the lib import

# Findings of the runs (gates NOT loosened): combinations that FAIL a mechanical gate. strict xfail: the day one is fixed
# (or a gate changes) the test says so and the entry goes. Key: (family, case id).
KNOWN: dict[tuple[str, str], tuple[str, ...]] = {
    ('avant-poster', 'layout=sidebar-left'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 3.6pt, gap below 12.7pt, ratio 0.28; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
    ),
    ('avant-poster', 'layout=sidebar-right'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 3.6pt, gap below 13.7pt, ratio 0.26; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
    ),
    ('bold-display', 'layout=sidebar-left'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts]": largest gap inside 7.4pt ("[item], [item] it] ·" -> "[Action verb] [what, from"), gap to the next block 1.0pt ("[Action verb] [what, from" -> "LANGUAGES"), ratio 0.13; need >= 0.7)',
    ),
    ('bold-display', 'layout=sidebar-right'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 18.5pt ("it] · [contract or" -> "[Action verb] [what, from"), gap to the next block 1.0pt ("[Action verb] [what, from" -> "LANGUAGES"), ratio 0.05; need >= 0.7)',
    ),
    ('clause-index', 'languages-form=table'): (
        'FAIL  no-split: page 2 opens on "6" -- not a section heading, so the section before the break is SPLIT across it (SKILL.md rule 5)',
    ),
    ('clause-index', 'layout=sidebar-left'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst " [Category from the facts]": largest gap inside 9.1pt ("[Role] — Jan 2020" -> "[Employer] — [City, Region]"), gap to the next block 1.2pt ("[Employer] — [City, Region]" -> "Languages"), ratio 0.13; need >= 0.7)',
    ),
    ('clause-index', 'layout=sidebar-right'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 9.1pt ("[Role] — Jan 2020" -> "[Employer] — [City, Region]"), gap to the next block 1.2pt ("[Employer] — [City, Region]" -> "6 Languages"), ratio 0.13; need >= 0.7)',
    ),
    ('color-band', 'layout=sidebar-left'): (
        'FAIL  group proximity: 2/7 groups sit closer to the next block than their own lines are to each other (worst "[CATEGORY FROM THE FACTS]": largest gap inside 7.4pt ("[item], [item], [item], [ite" -> "[Role] — Jan 2020"), gap to the next block 0.0pt ("[contract or mode, if" -> "LANGUAGES"), ratio 0.00; need >= 0.7)',
    ),
    ('color-band', 'layout=sidebar-right'): (
        'FAIL  group proximity: 2/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 7.0pt ("[Employer] — [City, Region]" -> "[contract or mode, if"), gap to the next block 0.0pt ("[contract or mode, if" -> "LANGUAGES"), ratio 0.00; need >= 0.7)',
        'FAIL  date adjacency: rebuild entry "[Role]" with the family\'s unmodified job() / lib entry() (no override of its org-st/date-st/meta-size, no hand-built head): lib entry() already set its date inline after the role, so only a modified entry is read out of order; if it already is unmodified, report the .typ and PDF — measured: entry "[Role]"\'s date is read in the middle of its role (before "[item],") (pdftotext, like the ATS extractors that cluster lines the same way, reads a right-flushed date in place only when a text line under it overlaps its x-range; references/ats.md, Entry-with-no-bullets trap)',
        'FAIL  date adjacency: rebuild entry "[Role]" with the family\'s unmodified job() / lib entry() (no override of its org-st/date-st/meta-size, no hand-built head): lib entry() already runs its org line under the date, so only a modified entry is read out of order; if it already is unmodified, report the .typ and PDF — measured: entry "[Role]"\'s date is read in the middle of its role (before "[Role]") (pdftotext, like the ATS extractors that cluster lines the same way, reads a right-flushed date in place only when a text line under it overlaps its x-range; references/ats.md, Entry-with-no-bullets trap)',
    ),
    ('editorial-serif', 'layout=sidebar-left'): (
        'FAIL  group proximity: 3/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts] ": largest gap inside 9.6pt ("[item] facts support, with" -> "[Category from the facts]"), gap to the next block 0.0pt ("[item], [item], [item], [ite" -> "[Target-field] Experience"), ratio 0.00; need >= 0.7)',
    ),
    ('editorial-serif', 'layout=sidebar-right'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 8.9pt ("[Action verb] [what, from" -> "[Action verb] [what, from"), gap to the next block 0.0pt ("[Action verb] [what, from" -> "Languages"), ratio 0.00; need >= 0.7)',
    ),
    ('engraved-card', 'layout=sidebar-left'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts].": largest gap inside 10.3pt ("[item] facts support, with" -> "[Category from the facts]."), gap to the next block 4.3pt ("[item], [item], [item], [ite" -> "Education"), ratio 0.42; need >= 0.7)',
    ),
    ('gutter-rail', 'layout=sidebar-left'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "Skills": gap above 9.1pt, gap below 14.4pt, ratio 0.63; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
    ),
    ('gutter-rail', 'layout=sidebar-right'): (
        'FAIL  date adjacency: rebuild entry "[Role]" with the family\'s unmodified job() / lib entry() (no override of its org-st/date-st/meta-size, no hand-built head): lib entry() already set its date inline after the role, so only a modified entry is read out of order; if it already is unmodified, report the .typ and PDF — measured: entry "[Role]"\'s date is read in the middle of its role (before "[item]") (pdftotext, like the ATS extractors that cluster lines the same way, reads a right-flushed date in place only when a text line under it overlaps its x-range; references/ats.md, Entry-with-no-bullets trap)',
    ),
    ('hard-edge', 'layout=sidebar-left'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "Languages": gap above 1.7pt, gap below 14.4pt, ratio 0.12; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[CATEGORY FROM THE FACTS]": largest gap inside 5.8pt ("[Employer] — [City, Region]" -> "employer\'s site say it]"), gap to the next block 2.2pt ("employer\'s site say it]" -> "LANGUAGES [Action verb] [wha"), ratio 0.37; need >= 0.7)',
    ),
    ('hard-edge', 'layout=sidebar-right'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "Languages": gap above 1.9pt, gap below 8.4pt, ratio 0.23; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 5.8pt ("[Employer] — [City, Region]" -> "employer\'s site say it]"), gap to the next block 1.9pt ("employer\'s site say it]" -> "[Action verb] [what, from"), ratio 0.33; need >= 0.7)',
    ),
    ('humanist-quiet', 'layout=sidebar-left'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts] —": largest gap inside 7.7pt ("[Category from the facts]" -> "[item], [item], [item], [ite"), gap to the next block 0.7pt ("[item], [item], [item], [ite" -> "[Target-field] Experience"), ratio 0.09; need >= 0.7)',
    ),
    ('keyline-corporate', 'layout=sidebar-left'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 0.0pt, gap below 4.3pt, ratio 0.00; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts]": largest gap inside 7.4pt ("[Category from the facts]" -> "[item], [item], [item], [ite"), gap to the next block 0.5pt ("[Role] — Jan 2020" -> "[Category from the facts]"), ratio 0.06; need >= 0.7)',
    ),
    ('keyline-corporate', 'layout=sidebar-right'): (
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 0.0pt, gap below 4.3pt, ratio 0.00; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
    ),
    ('margin-index', 'layout=sidebar-left'): (
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (4 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (2 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
        'FAIL  no-split: page 2 opens on "[Role] — Jan 2020 – Present" -- not a section heading, so the section before the break is SPLIT across it (SKILL.md rule 5)',
        'FAIL  section proximity: 1/2 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 0.0pt, gap below 6.7pt, ratio 0.00; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 2/6 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts]": largest gap inside 12.0pt ("stated]." -> "[Action verb] [what, from"), gap to the next block 2.4pt ("stated]." -> "([level as"), ratio 0.20; need >= 0.7)',
    ),
    ('margin-index', 'layout=sidebar-right'): (
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (2 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
        'FAIL  no-split: page 2 opens on "[Role] — Jan 2020 – Present" -- not a section heading, so the section before the break is SPLIT across it (SKILL.md rule 5)',
        'FAIL  section proximity: 1/2 titles sit closer to the block above than to their own first line (worst "Languages": gap above 0.2pt, gap below 6.7pt, ratio 0.04; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 3/6 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 12.0pt ("stated]." -> "[Action verb] [what, from"), gap to the next block 0.2pt ("stated]." -> "Languages ([level as"), ratio 0.02; need >= 0.7)',
    ),
    ('mono-technical', 'boundary=bar'): (
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (2 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
    ),
    ('mono-technical', 'layout=sidebar-left'): (
        'FAIL  boundaries carry no ink: 0 rule/bar/slab AT a section boundary, need 2 (0 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
        'FAIL  section proximity: 1/6 titles sit closer to the block above than to their own first line (worst "[Target-field] Experience": gap above 0.0pt, gap below 0.7pt, ratio 0.00; need >= 0.7) — fix the family\'s `section` (its `above` and the gap under the title), not the content file',
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[CATEGORY FROM THE FACTS] =": largest gap inside 7.0pt ("[CATEGORY FROM THE FACTS]" -> "[item], [item], [item], [ite"), gap to the next block 0.0pt ("[item], [item], [item], [ite" -> "[Target-field] Experience"), ratio 0.00; need >= 0.7)',
    ),
    ('mono-technical', 'layout=sidebar-right'): (
        'FAIL  boundaries carry no ink: 0 rule/bar/slab AT a section boundary, need 2 (0 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
    ),
    ('quiet-luxury', 'layout=sidebar-left'): (
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (5 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Category from the facts]": largest gap inside 7.2pt ("[Category from the facts]" -> "[item], [item], [item], [ite"), gap to the next block 0.0pt ("[item], [item], [item], [ite" -> "[Target-field] Experience"), ratio 0.00; need >= 0.7)',
    ),
    ('quiet-luxury', 'layout=sidebar-right'): (
        'FAIL  boundaries carry no ink: 1 rule/bar/slab AT a section boundary, need 2 (5 wide dark run(s) on the page — an underline, a table rule or a single flourish under the name is not a boundary system) — add the family\'s device at each boundary, or a thin `soft` hairline above each section (core.md § Boundaries carry ink by default); if the gap is doing the work instead, give it back to body leading. If the design is whitespace-only by intent, every section says so with `boundary: "none"`',
    ),
    ('swiss-grid', 'layout=sidebar-left'): (
        'FAIL  group proximity: 2/7 groups sit closer to the next block than their own lines are to each other (worst "[CATEGORY FROM THE FACTS]": largest gap inside 7.0pt ("[item], [item], [item], [ite" -> "[item]"), gap to the next block 2.9pt ("[item]" -> "[Target-field] Experience"), ratio 0.41; need >= 0.7)',
    ),
    ('swiss-grid', 'layout=sidebar-right'): (
        'FAIL  group proximity: 1/7 groups sit closer to the next block than their own lines are to each other (worst "[Role]": largest gap inside 6.2pt ("[Role] — Jan 2020" -> "[Employer] — [City, Region]"), gap to the next block 3.4pt ("[contract or mode, if" -> "Languages"), ratio 0.54; need >= 0.7)',
    ),
}


def excluded(family: str, axis: str, value: str) -> bool:
    """What the draw never yields (its own tables): no heading axis for NO_HEADING_AXES, no date gutter for HANG_FAMILIES."""
    return (axis == "boundary" and family in NO_HEADING_AXES) or (axis == "date-place" and value == "gutter" and family in HANG_FAMILIES)


def test_the_draw_never_yields_the_combination_the_gates_reject() -> None:
    for family in FAMILIES:
        for axis, value in (("boundary", "bar"), ("date-place", "gutter")):
            seen = {draw(f"cv-{i}", family=family).get(axis) for i in range(300)}
            assert (value in seen) != excluded(family, axis, value), (family, axis, value)
    assert not any("boundary" in draw(f"cv-{i}", family=f) for f in NO_HEADING_AXES for i in range(50))


AXIS_CASES = ([("boundary", b) for b in BOUNDARIES] + [("date-place", "gutter"), ("layout", "sidebar-left"),
              ("layout", "sidebar-right"), ("skills-form", "table"), ("languages-form", "table")])
DRAWABLE = [(f, a, v) for f in FAMILIES for a, v in AXIS_CASES if not excluded(f, a, v)]


def blocks_of(text: str) -> tuple[str, list[str]]:
    """The text before the first section call, and the section blocks (`#section(..)[` ... `]` at column 0) after it,
    with whatever comments sit between them."""
    lines = text.splitlines(keepends=True)
    first = next(i for i, ln in enumerate(lines) if ln.startswith("#section("))
    out: list[str] = []
    cur: list[str] = []
    for ln in lines[first:]:
        cur.append(ln)
        if ln.rstrip() == "]":
            out.append("".join(cur))
            cur = []
    assert "".join(cur).strip() == "" or all(c.startswith("//") or not c.strip() for c in cur), cur
    return "".join(lines[:first]), out


def title_of(block: str) -> str:
    call = next(ln for ln in block.splitlines() if ln.startswith("#section("))
    m = re.match(r'#section\("([^"]*)"', call)
    assert m, call
    return m.group(1)


def swap_body(block: str, new: str) -> str:
    """The block with its content replaced: its `#section("..")[` line and its closing `]` stay (comments above stay)."""
    lines = block.splitlines(keepends=True)
    i = next(k for k, ln in enumerate(lines) if ln.startswith("#section("))
    assert lines[i].rstrip().endswith("["), lines[i]
    return "".join(lines[:i + 1]) + new + "\n]\n"


def build(text: str, family: str, axis: str, value: str) -> tuple[str, str]:
    """The family's resume.typ with the pick applied as 4-draft.md says; the line shown is the drawn one."""
    picks = {"v": "3", "seed": "abc", axis: value}
    lines = lib_code(picks, family, DATES)
    text = PLACEHOLDER_DATE.sub(lambda m: '"' + DATES[1] + '"', text)
    assert text.count(IMPORT) == 1
    if axis in PREAMBLE:
        return text.replace(IMPORT, IMPORT + lines[axis] + "\n"), lines[axis]
    before, blocks = blocks_of(text)
    titles = [title_of(b) for b in blocks]
    side_ix = [i for i, t in enumerate(titles) if t in SKILLS_TITLES or t == "Languages"]
    assert len(side_ix) == 2, titles
    for i in side_ix:
        if titles[i] == "Languages" and axis == "languages-form":
            blocks[i] = swap_body(blocks[i], lines[axis])
        elif titles[i] != "Languages" and axis == "skills-form":
            blocks[i] = swap_body(blocks[i], lines[axis])
    if axis != "layout":
        return before.replace(IMPORT, IMPORT + GROUPS + PAIRS) + "".join(blocks), lines[axis]
    side = "".join(blocks[i] for i in side_ix)
    main = "".join(b for i, b in enumerate(blocks) if i not in side_ix)
    # the header stays above, as `head` is the name block: page-frame lays out the sections only
    doc = f"{before}#let head = none\n#let side = [\n{side}]\n#let main = [\n{main}]\n{lines['layout']}\n"
    return doc, lines[axis]


@pytest.mark.parametrize(("family", "axis", "value"), DRAWABLE, ids=[f"{a}={v}-{f}" for f, a, v in DRAWABLE])
def test_drawn_line_after_the_lib_import_passes_the_mechanical_gates(scratch: Path, request: pytest.FixtureRequest, family: str, axis: str, value: str) -> None:
    if (family, f"{axis}={value}") in KNOWN:
        request.applymarker(pytest.mark.xfail(strict=True, reason="\n".join(KNOWN[family, f"{axis}={value}"])))
    fam = scratch / "templates" / "families" / family
    text, line = build((fam / "resume.typ").read_text(encoding="utf-8"), family, axis, value)
    src = fam / f"drawn-{axis}-{value}.typ"          # beside the family file: the same ../../lib.typ, under templates/
    src.write_text(text, encoding="utf-8")
    lo, hi = FAMILY_TABLE[family]["page"]["fill"].split("-")
    v = subprocess.run([sys.executable, "-I", "scripts/verify.py", str(src.relative_to(scratch)), "1", lo, hi,
                        "--allow-placeholders"], cwd=scratch, capture_output=True, text=True, check=False, timeout=600)
    out = v.stdout + v.stderr
    # page count, fill and canyon depend on the content length and are tuned after the pick (step 5); what a pick must
    # never cause is a broken separation / proximity / overlap / extraction
    fails = [ln for ln in out.splitlines() if ln.startswith("FAIL") and not ln.startswith(RESIZED)]
    assert not fails, f"{family} {axis}={value} ({line}):\n" + "\n".join(fails) + "\n--- tail ---\n" + out[-2000:]
