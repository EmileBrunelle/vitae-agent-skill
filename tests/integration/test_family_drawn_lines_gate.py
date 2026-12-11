"""The drawn lines as references/steps/4-draft.md documents them, for EVERY family the draw can produce: `lib_code`'s line
of a pick is inserted right after the lib import of a real family resume.typ (preamble axes) or, for the body axes
(skills-form, languages-form), placed where the doc says (in place of the family's skills / languages block). The file is compiled and run through verify's gates. No separation / proximity (or any
other mechanical FAIL but page count, fill and canyon, which are tuned after the pick) may come out of it.
Matrix, per family: every `boundary` value (not for the families without heading axes), `date-place` gutter and every `margins` value (neither for the
index-margin family), `skills-form` table, `languages-form` table; the
exclusions are the draw's own tables (`NO_HEADING_AXES`, `INDEX_MARGIN_FAMILIES`). The review-record FAIL (step 7) is not the subject."""
from __future__ import annotations

import fcntl
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from verify_batch import split_sections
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


def batch_output(scratch: Path, log_dir: Path, run_id: str, family: str) -> str:
    """The output of ONE `verify_batch.py` process over every drawable variant of `family` (the per-process start-up and
    preflight are paid once per family, not once per case). Under xdist the workers share the result through a file in
    the log dir, named after the run (`testrunuid`) so a reused `--vitae-out` never serves a stale one: the first worker
    to ask runs the batch in its own scratch copy under a lock, the others read the file. That keeps the global
    `worksteal` scheduling (no `xdist_group`, which only `loadgroup` honours)."""
    done = log_dir / f"drawn-batch-{run_id}-{family}.log"
    with (log_dir / f"drawn-batch-{run_id}-{family}.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if done.is_file():
            return done.read_text(encoding="utf-8")
        fam = scratch / "templates" / "families" / family
        base = (fam / "resume.typ").read_text(encoding="utf-8")
        files: list[str] = []
        for f, axis, value in DRAWABLE:
            if f == family:
                src = fam / f"drawn-{axis}-{value}.typ"      # beside the family file: the same ../../lib.typ, under templates/
                src.write_text(build(base, family, axis, value)[0], encoding="utf-8")
                files.append(str(src.relative_to(scratch)))
        lo, hi = FAMILY_TABLE[family]["page"]["fill"].split("-")
        v = subprocess.run([sys.executable, "-I", str(BATCH), "scripts", "1", lo, hi, *files], cwd=scratch,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=1800)
        tmp = done.with_suffix(".tmp")
        tmp.write_text(v.stdout, encoding="utf-8")
        tmp.replace(done)
        return v.stdout


@pytest.mark.parametrize(("family", "axis", "value"), DRAWABLE, ids=[f"{a}={v}-{f}" for f, a, v in DRAWABLE])
def test_drawn_line_after_the_lib_import_passes_the_mechanical_gates(scratch: Path, log_dir: Path, request: pytest.FixtureRequest, family: str, axis: str, value: str) -> None:
    if (family, f"{axis}={value}") in KNOWN:
        request.applymarker(pytest.mark.xfail(strict=True, reason="\n".join(KNOWN[family, f"{axis}={value}"])))
    workerinput = getattr(request.config, "workerinput", {})
    run_id = str(workerinput.get("testrunuid", f"main-{os.getpid()}"))
    whole = batch_output(scratch, log_dir, run_id, family)
    name = f"templates/families/{family}/drawn-{axis}-{value}.typ"
    sections = split_sections(whole, [name])
    assert name in sections, f"{family} {axis}={value}: no section in the batch output\n--- tail ---\n{whole[-2000:]}"
    out = sections[name]
    line = build((scratch / "templates" / "families" / family / "resume.typ").read_text(encoding="utf-8"), family, axis, value)[1]
    # page count, fill and canyon depend on the content length and are tuned after the pick (step 5); what a pick must
    # never cause is a broken separation / proximity / overlap / extraction
    fails = [ln for ln in out.splitlines() if ln.startswith("FAIL") and not ln.startswith(RESIZED)]
    assert not fails, f"{family} {axis}={value} ({line}):\n" + "\n".join(fails) + "\n--- tail ---\n" + out[-2000:]
