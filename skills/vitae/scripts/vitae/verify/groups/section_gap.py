"""Section gap: the title -> first line gap of a section against the body size."""
from __future__ import annotations

from collections.abc import Sequence

from vitae.core.base import Measure, SecMeasure
from vitae.core.level import Finding, Level

# Calibrated 2026-12-10 on the gap from a section title to its first line ("after", optical, in em of the body size):
#   the 14 gallery families (templates/families/*/resume.typ as shipped): 0.44-1.53 (clause-index 1.53, hard-edge
#     1.39, avant-poster 1.32); the base template (templates/resume.typ): 1.23-1.71 with a hairline under the title, 0.69 since the
#     rule sits on the title's line (2026-12-10; bold-display 1.05 -> 1.19 for the same move);
#   the conv12/p5-readme witness (`below` 17pt stretched by rhythm 1.297 into 24-32pt, no rule): 2.20-2.95 on every title.
# Against the body's own rhythm (the median head -> org gap) the ranges overlap (base template 3.1x, witness 2.6-3.5x:
# a rule drawn in the gap adds to `after` without loosening the title), so the limit is in em of the body size.
SECTION_GAP_MAX_EM = 1.9   # kept: tune's below cap (SECTION_BELOW_MAX_EM + 0.2-0.35 em) reaches 1.85; the gallery's widest is 1.53
# What --tune may give `below` (em of the body size): after = below + 0.2-0.35em, which keeps after under the limit above.
SECTION_BELOW_MAX_EM = 1.5


def section_gap_finding(rows: Sequence[Measure], body_size: float | None) -> Finding | None:
    """WARN when a title sits further above its first line than the body size allows (the family's `below`, stretched
    by rhythm: a title floating between two blocks); OK when it does not; None when there is no title. A title with no
    usable body size (the text sets none the reader can see) is a WARN "not measured", never silence."""
    sec = [r for r in rows if isinstance(r, SecMeasure)]
    if not sec:
        return None
    if body_size is None or body_size <= 0:
        return (Level.WARN, "section gap not measured: body size unknown (no top-level `#set text(size: ..pt)` the "
                "gate can read)")
    limit = SECTION_GAP_MAX_EM * body_size
    worst = max(sec, key=lambda r: r.after)
    over = [r for r in sec if not r.after <= limit]
    if over:
        return (Level.WARN, f'section gap: {len(over)}/{len(sec)} titles sit too far above their first line (worst '
                f'"{worst.text[:30]}": {worst.after:.1f}pt = {worst.after / body_size:.1f} em of the {body_size:g}pt '
                f'body; aim for <= {SECTION_GAP_MAX_EM} em) — lower `below` in section(), or let --tune scale '
                '`above` rather than `below`')
    return (Level.OK, f'section gap: {len(sec)} titles, gap to the first line <= {SECTION_GAP_MAX_EM} em of the '
            f'{body_size:g}pt body (widest "{worst.text[:30]}": {worst.after:.1f}pt)')
