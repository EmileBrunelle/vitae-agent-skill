"""The variation line: INFO or WARN, never FAIL (a single CV has no measurable defect).

Reads the `// VARIATION:` banner `vary` writes (anywhere in the file) and, when lib.typ emitted `<vitae-axis>` metadata,
compares each banner value with what the document applied; a mismatch is a WARN carrying the snippet that fixes it.
"""
from __future__ import annotations

from vitae.core.level import Finding, Level
from vitae.core.narrow import is_object_dict
from vitae.variation import BANNER_PREFIX, parse_banner, snippets

# axes lib.typ reports through <vitae-axis> metadata, with the value that is the lib default (no metadata needed).
# date-color is not here: the colour lives in the family's date-st, which lib.typ never sees.
CHECKED_DEFAULTS: dict[str, str] = {"date-place": "right", "contact-style": "icons", "contact-align": "right"}
_FULL_DEFAULTS: dict[str, str] = {**CHECKED_DEFAULTS, "date-color": "accent"}


def applied_axes(values: list[object]) -> dict[str, set[str]]:
    """The values each axis was applied with, from the `<vitae-axis>` metadata values (malformed items are skipped)."""
    out: dict[str, set[str]] = {}
    for v in values:
        if is_object_dict(v):
            axis, value = v.get("axis"), v.get("value")
            if isinstance(axis, str) and isinstance(value, str):
                out.setdefault(axis, set()).add(value)
    return out


def check_variation(src: str, axis_values: list[object] | None = None) -> list[Finding]:
    """`axis_values`: the `<vitae-axis>` metadata values of the compiled source (None: not queried or unavailable)."""
    picks = parse_banner(src)
    if picks is None:
        return [(Level.INFO, "no VARIATION banner (run `vary` so different candidates do not share defaults)")]
    body = " ".join(f"{k}={v}" for k, v in picks.items())
    out: list[Finding] = [(Level.INFO, f"{BANNER_PREFIX.removeprefix('// ')} {body}")]
    if axis_values is None:
        return out
    applied = applied_axes(axis_values)
    if not applied:
        return [*out, (Level.INFO, "lib.typ predates variation metadata; copy the current one (the banner is not checked)")]
    fixes = snippets({**_FULL_DEFAULTS, **picks})
    for axis, default in CHECKED_DEFAULTS.items():
        want = picks.get(axis)
        if want is None:
            continue
        got = applied.get(axis)
        if got is not None and len(got) > 1:
            out.append((Level.WARN, f"variation: mixed {axis} values ({', '.join(sorted(got))}); one value per CV, "
                        f"banner says {want}; apply: {fixes[axis]}"))
            continue
        if got is None and want == default:
            continue   # nothing reported and the banner names the default: consistent
        if got is None or want not in got:
            shown = ", ".join(sorted(got)) if got else "none"
            out.append((Level.WARN, f"variation: banner says {axis}={want}, document applied {shown}; apply: {fixes[axis]}"))
    return out
