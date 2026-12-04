"""The drawn lines as references/steps/4-draft.md documents them: `lib_code`'s line of a pick is inserted right after the
lib import of a real family resume.typ, which is compiled and run through verify's gates. No separation / proximity (or
any other mechanical FAIL but page count, fill and canyon, which are tuned after the pick) may come out of it: `boundary` (every value) and `date-place` gutter (with `set-gutter-width`),
on color-band (a device family) and margin-index (a hang family). The review-record FAIL (step 7) is not the subject."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
from vitae.design.tables import FAMILIES as FAMILY_TABLE
from vitae.variation import BOUNDARIES, draw
from vitae.variation_snippets import lib_code

IMPORT = '#import "../../lib.typ": *\n'
FAMILIES = ("color-band", "margin-index")
DATES = ["2019 – 2023", "Jan 2020 – Present"]
RESIZED = ("FAIL  pages:", "FAIL  fill:", "FAIL  canyon:")
# the placeholder dates ("[Mon YYYY or YYYY, as stated] – [...]") wrap on 4 lines in a gutter sized for real dates:
# they are replaced by dates of the width `DATES` stands for, as a real CV has them
PLACEHOLDER_DATE = re.compile(r'"\[(?:Mon YYYY or YYYY, as stated\] – \[[^"]*|YYYY – YYYY, as stated|YYYY\] – \[YYYY)\]"')
CASES = [("boundary", b) for b in BOUNDARIES] + [("date-place", "gutter")]


# Findings of the first run (gates NOT loosened): these combinations FAIL a mechanical gate. strict xfail: the day one is
# fixed (or a gate changes) the test says so and the entry goes.
KNOWN = {
    ("margin-index", "boundary", "rule-below"): "boundaries carry no ink: 1 rule at a section boundary, need 2 (rule-below under the hanging heading)",
}


# margin-index (hanging titles) + a date gutter squeezes the body twice: overflow, section split, proximity 0.63. vary never draws it.
NOT_DRAWABLE = {("margin-index", "date-place", "gutter")}


def test_the_draw_never_yields_the_combination_the_gates_reject() -> None:
    for family, axis, value in NOT_DRAWABLE:
        assert all(draw(f"cv-{i}", family=family).get(axis) != value for i in range(300)), (family, axis, value)
        assert any(draw(f"cv-{i}", family="color-band").get(axis) == value for i in range(300))   # still drawable elsewhere


DRAWABLE = [(f, a, v) for f in FAMILIES for a, v in CASES if (f, a, v) not in NOT_DRAWABLE]


@pytest.mark.parametrize(("family", "axis", "value"), DRAWABLE, ids=[f"{a}={v}-{f}" for f, a, v in DRAWABLE])
def test_drawn_line_after_the_lib_import_passes_the_mechanical_gates(scratch: Path, request: pytest.FixtureRequest, family: str, axis: str, value: str) -> None:
    if (family, axis, value) in KNOWN:
        request.applymarker(pytest.mark.xfail(strict=True, reason=KNOWN[family, axis, value]))
    fam = scratch / "templates" / "families" / family
    text = (fam / "resume.typ").read_text(encoding="utf-8")
    assert text.count(IMPORT) == 1
    line = lib_code({"v": "3", "seed": "abc", axis: value}, family, DATES)[axis]
    src = fam / f"drawn-{axis}-{value}.typ"          # beside the family file: the same ../../lib.typ, under templates/
    text = PLACEHOLDER_DATE.sub(lambda m: '"' + DATES[1] + '"', text)
    src.write_text(text.replace(IMPORT, IMPORT + line + "\n"), encoding="utf-8")
    lo, hi = FAMILY_TABLE[family]["page"]["fill"].split("-")
    v = subprocess.run([sys.executable, "-I", "scripts/verify.py", str(src.relative_to(scratch)), "1", lo, hi,
                        "--allow-placeholders"], cwd=scratch, capture_output=True, text=True, check=False, timeout=600)
    out = v.stdout + v.stderr
    # page count, fill and canyon depend on the content length and are tuned after the pick (step 5); what a pick must
    # never cause is a broken separation / proximity / overlap / extraction
    fails = [ln for ln in out.splitlines() if ln.startswith("FAIL") and not ln.startswith(RESIZED)]
    assert not fails, f"{family} {axis}={value} ({line}):\n" + "\n".join(fails) + "\n--- tail ---\n" + out[-2000:]
