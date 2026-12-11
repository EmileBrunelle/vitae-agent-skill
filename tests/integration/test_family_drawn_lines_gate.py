"""The drawn lines as references/steps/4-draft.md documents them, for EVERY family the draw can produce: `lib_code`'s line
of a pick is inserted right after the lib import of a real family resume.typ (preamble axes) or, for the body axes
(skills-form, languages-form), placed where the doc says (in place of the family's skills / languages block). The file is compiled and run through verify's gates. No separation / proximity (or any
other mechanical FAIL but page count, fill and canyon, which are tuned after the pick) may come out of it.
Matrix, per family: every `boundary` value (not for the families without heading axes), `date-place` gutter and every `margins` value (neither for the
index-margin family), `skills-form` table, `languages-form` table; the
exclusions are the draw's own tables (`NO_HEADING_AXES`, `INDEX_MARGIN_FAMILIES`). The review-record FAIL (step 7) is not the subject."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
from verify_batch import VERDICT_FAIL, VERDICT_OK, banner, split_sections
from vitae.design.tables import FAMILIES as FAMILY_TABLE
from vitae.variation import BOUNDARIES, FAMILIES, INDEX_MARGIN_FAMILIES, MARGIN_DROP, MARGINS, NO_HEADING_AXES, draw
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
KNOWN: dict[tuple[str, str], tuple[str, ...]] = {}


def excluded(family: str, axis: str, value: str) -> bool:
    """What the draw never yields (its own tables): no heading axis for NO_HEADING_AXES, no date gutter for INDEX_MARGIN_FAMILIES (a wide left index margin)."""
    return ((axis == "boundary" and family in NO_HEADING_AXES)
            or (axis == "date-place" and value == "gutter" and family in INDEX_MARGIN_FAMILIES)
            or (axis == "margins" and (family in INDEX_MARGIN_FAMILIES or value in MARGIN_DROP.get(family, ()))))


def test_the_draw_never_yields_the_combination_the_gates_reject() -> None:
    for family in FAMILIES:
        for axis, value in (("boundary", "bar"), ("date-place", "gutter"), ("margins", "wide")):
            seen = {draw(f"cv-{i}", family=family).get(axis) for i in range(300)}
            assert (value in seen) != excluded(family, axis, value), (family, axis, value)
    assert not any("boundary" in draw(f"cv-{i}", family=f) for f in NO_HEADING_AXES for i in range(50))


def test_every_margins_value_the_draw_emits_is_in_the_gated_matrix() -> None:
    """The matrix below runs every (family, margins value) the draw does not exclude: so exactly the emitted ones."""
    for family in FAMILIES:
        seen = {draw(f"cv-{i}", family=family).get("margins") for i in range(600)} - {None, "family"}
        matrix = {v for f, a, v in DRAWABLE if f == family and a == "margins"}
        assert seen <= matrix, (family, seen - matrix)
        if family not in INDEX_MARGIN_FAMILIES:
            assert matrix <= seen | {"family"}, (family, matrix - seen)


AXIS_CASES = ([("boundary", b) for b in BOUNDARIES] + [("date-place", "gutter"), ("skills-form", "table"), ("languages-form", "table")]
              + [("margins", m) for m in MARGINS if m != "family"])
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
    if axis == "margins":   # after the family's own `#set page(..)`, which would otherwise win
        page = re.search(r"^#set page\(paper:.*\n", text, re.MULTILINE)
        assert page is not None
        return text[:page.end()] + lines[axis] + "\n" + text[page.end():], lines[axis]
    before, blocks = blocks_of(text)
    titles = [title_of(b) for b in blocks]
    side_ix = [i for i, t in enumerate(titles) if t in SKILLS_TITLES or t == "Languages"]
    assert len(side_ix) == 2, titles
    for i in side_ix:
        if titles[i] == "Languages" and axis == "languages-form":
            blocks[i] = swap_body(blocks[i], lines[axis])
        elif titles[i] != "Languages" and axis == "skills-form":
            blocks[i] = swap_body(blocks[i], lines[axis])
    return before.replace(IMPORT, IMPORT + GROUPS + PAIRS) + "".join(blocks), lines[axis]


BATCH = Path(__file__).with_name("verify_batch.py")
DRAWN_FAMILIES = [f for f in FAMILIES if any(d[0] == f for d in DRAWABLE)]


@pytest.mark.parametrize("family", DRAWN_FAMILIES)
def test_drawn_lines_after_the_lib_import_pass_the_mechanical_gates(scratch: Path, family: str) -> None:
    """ONE `verify_batch.py` process over every drawable variant of the family (the per-process start-up and preflight
    are paid once per family, not once per case); the per-case verdicts are collected and every failing case is named
    (axis=value and its drawn line) in the one assertion message. A KNOWN case must still fail (the strict xfail)."""
    fam = scratch / "templates" / "families" / family
    base = (fam / "resume.typ").read_text(encoding="utf-8")
    cases: dict[str, tuple[str, str]] = {}               # file relative to scratch (= banner name) -> (axis=value, drawn line)
    for f, axis, value in DRAWABLE:
        if f == family:
            src = fam / f"drawn-{axis}-{value}.typ"      # beside the family file: the same ../../lib.typ, under templates/
            text, line = build(base, family, axis, value)
            src.write_text(text, encoding="utf-8")
            cases[str(src.relative_to(scratch))] = (f"{axis}={value}", line)
    lo, hi = FAMILY_TABLE[family]["page"]["fill"].split("-")
    try:
        v = subprocess.run([sys.executable, "-I", str(BATCH), "scripts", "1", lo, hi, *cases], cwd=scratch,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=1800)
    except subprocess.TimeoutExpired as e:
        partial = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else e.stdout or ""
        last = [ln for ln in partial.splitlines() if ln.startswith(banner(""))]
        pytest.fail(f"{family}: batch timed out after {e.timeout}s; last case started: {last[-1] if last else 'none'}")
    if v.returncode not in (0, 1):
        last = [ln for ln in v.stdout.splitlines() if ln.startswith(banner(""))]
        pytest.fail(f"{family}: batch died with status {v.returncode} (negative = signal); last case started: "
                    f"{last[-1] if last else 'none'}\n--- tail ---\n{v.stdout[-2000:]}")
    sections = split_sections(v.stdout, list(cases))
    problems: list[str] = []
    for rel, (case, line) in cases.items():
        label = f"{family} {case} ({line})"
        if rel not in sections:
            problems.append(f"{label}: no section in the batch output")
            continue
        body = sections[rel].splitlines()
        if not body or body[-1] not in (VERDICT_OK + rel, VERDICT_FAIL + rel):
            problems.append(f"{label}: section cut short (no verdict line)")
            continue
        # page count, fill and canyon depend on the content length and are tuned after the pick (step 5); what a pick must
        # never cause is a broken separation / proximity / overlap / extraction
        fails = [ln for ln in body if ln.startswith("FAIL") and not ln.startswith(RESIZED)]
        if (family, case) in KNOWN:
            if not fails:
                problems.append(f"{label}: listed in KNOWN but passes")
        elif fails:
            problems.append(f"{label}:\n  " + "\n  ".join(fails))
    assert not problems, "\n".join(problems) + "\n--- tail ---\n" + v.stdout[-2000:]
