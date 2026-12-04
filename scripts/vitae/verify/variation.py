"""The variation line: INFO or WARN, never FAIL (a single CV has no measurable defect).

Reads the `// VARIATION:` banner `vary` writes (anywhere in the file) and, when lib.typ emitted `<vitae-axis>` metadata,
compares the two axes lib.typ can see (contact-style and bullet) with what the document applied; a mismatch is a WARN
carrying the snippet that fixes it. Every other axis (header, heading, hue, faces, date style) is family code: judged by
review and the gallery gate, not here. The family (`// FAMILY:` banner) only picks the marker colour of the fix snippet.
"""
from __future__ import annotations

from vitae.core.level import Finding, Level
from vitae.core.narrow import is_object_dict
from vitae.palette import DUOTONE
from vitae.variation import parse_banner
from vitae.verify.pdf import banner_from_text

# axes lib.typ reports through <vitae-axis> metadata; the value is the lib default (nothing reported, nothing to add).
# bullet has no default: a document that never calls `list-marker` reports no bullet at all.
CHECKED_DEFAULTS: dict[str, str | None] = {"contact-style": "icons", "bullet": None}


def applied_axes(values: list[object]) -> dict[str, set[str]]:
    """The values each axis was applied with, from the `<vitae-axis>` metadata values (malformed items are skipped)."""
    out: dict[str, set[str]] = {}
    for v in values:
        if is_object_dict(v):
            axis, value = v.get("axis"), v.get("value")
            if isinstance(axis, str) and isinstance(value, str):
                out.setdefault(axis, set()).add(value)
    return out


def declares_boundary_none(values: list[object]) -> bool:
    """True when every recorded `boundary` axis is "none": the whole document is whitespace-only on purpose.

    lib.typ records the boundary of every section (the default, "family", included), so one section with another value
    means some boundary is meant to carry ink and the declaration does not cover the document. A document that records no
    boundary at all (hand-written metadata aside) declares nothing.
    """
    return applied_axes(values).get("boundary") == {"none"}


def _fix(axis: str, want: str, family: str | None = None) -> str:
    if axis == "bullet":
        hue = "accent2" if family in DUOTONE else "accent"   # a duotone family's markers belong to hue B
        return f'#set list(marker: list-marker("{want}", {hue}))   // lib list-marker, in the family colour'
    return f'#set-contact-style("{want}")   // once, after the imports, before the header'


def check_variation(src: str, axis_values: list[object] | None = None) -> list[Finding]:
    """`axis_values`: the `<vitae-axis>` metadata values of the compiled source (None: not queried or unavailable)."""
    picks = parse_banner(src)
    if picks is None:
        return [(Level.INFO, "no VARIATION banner (run `vary` so different candidates do not share defaults)")]
    if picks.get("v") not in ("2", "3"):
        return [(Level.INFO, "VARIATION banner is v1: re-run vary.py (v3)")]
    family = banner_from_text(src)
    out: list[Finding] = [(Level.INFO, "VARIATION: " + " ".join(f"{k}={v}" for k, v in picks.items()))]
    if axis_values is None:
        return out
    applied = applied_axes(axis_values)
    if not applied:
        return [*out, (Level.INFO, "lib.typ predates variation metadata; copy the current one (the banner is not checked)")]
    for axis, default in CHECKED_DEFAULTS.items():
        want = picks.get(axis)
        if want is None:
            continue
        got = applied.get(axis)
        if got is not None and len(got) > 1:
            out.append((Level.WARN, f"variation: mixed {axis} values ({', '.join(sorted(got))}); one value per CV, "
                        f"banner says {want}; apply: {_fix(axis, want, family)}"))
        elif got is None and want == default:
            continue   # nothing reported and the banner names the default: consistent
        elif got is None or want not in got:
            shown = ", ".join(sorted(got)) if got else "none"
            out.append((Level.WARN, f"variation: banner says {axis}={want}, document applied {shown}; apply: {_fix(axis, want, family)}"))
    return out
