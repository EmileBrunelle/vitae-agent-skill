"""The variation line: INFO or WARN, never FAIL (a single CV has no measurable defect).

Reads the `// VARIATION:` banner `vary` writes (anywhere in the file) and, when lib.typ emitted `<vitae-axis>` metadata,
compares EVERY banner axis lib.typ reports (CHECKED_DEFAULTS) with what the document applied; a mismatch is a WARN
carrying the lib call that fixes it and the likely causes. The face, class and hue axes (heading-face, heading-class,
body-face, accent-hue) have no metadata, and this check sees the source only, never the PDF: they are skipped (the PDF
font check is `check_font_fallback`). Metadata axes absent from the
banner are not reported (manual lib options are legitimate), and an axis the banner omits is at lib's silent default.
Family code (header, heading, hue, faces, date style of a v2 banner) is judged by review and the gallery gate, not here.
The family (`// FAMILY:` banner) only picks the marker colour of the bullet fix snippet.
"""
from __future__ import annotations

from vitae.core.level import Finding, Level
from vitae.core.narrow import is_object_dict
from vitae.variation import OPTIONS, parse_banner
from vitae.variation_snippets import snippets
from vitae.verify.pdf import banner_from_text

# Axes lib.typ reports through <vitae-axis> metadata; the value is what a document that applies nothing is at (nothing
# reported, nothing to add): the banner naming it is consistent with absent metadata. None: no default, the document must
# call the primitive (bullet: `list-marker`; accent-role, meta-style, skills-form, languages-form, date-place: their setter / call;
# lib's `entry` records meta-style and accent-role even at the family default, so a late setter shows as mixed values).
# boundary is recorded for every section by lib ("family" included), so absent there only means no section at all.
CHECKED_DEFAULTS: dict[str, str | None] = {
    "contact-style": "icons", "bullet": None, "boundary": "family", "meta-style": None, "contact-layout": "line",
    "layout": "single", "margins": "family", "accent-role": None, "skills-form": None, "languages-form": None,
    "date-place": None, "entry-order": "role-first", "org-style": "family", "bullet-ink": None,
    "entry-sep": "em", "header-style": None, "date-style": None,
}

# Likely causes of a mismatch, per axis: where the banner's call goes (variation_snippets._WHERE says it in full).
CAUSES: dict[str, str] = {
    "boundary": "snippet not pasted, or placed after the first section (put it before it), or a section passing its own `boundary:`",
    "meta-style": "snippet not pasted (a document-level setter wins over the family's wrappers, wherever it sits)",
    "date-place": "snippet not pasted (a document-level setter wins over the family's wrappers, wherever it sits)",
    "entry-sep": "snippet not pasted (put `#set-entry-sep(..)` after the lib import, before the first entry)",
    "date-style": "snippet not pasted (put `#set-date-style(..)` after the lib import, before the first entry)",
    "header-style": "header block not wrapped in `#header-frame(style: ..)[..]`",
}
DEFAULT_CAUSE = "snippet not pasted, or the family's own code overriding it (see where the fix says it goes)"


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


RULE_BELOW_WARN = ("variation: rule under the title (boundary rule-below) without a declared user request: use rule-inline "
                   "(default) or rule-above (fill lever); keep rule-below only on the user's request (declare "
                   "`set-boundary(\"rule-below\", requested: true)`)")


def undeclared_rule_below(values: list[object]) -> bool:
    """True when a section drew `rule-below` and no section declared the user's request for it (`boundary-requested`)."""
    applied = applied_axes(values)
    return "rule-below" in applied.get("boundary", set()) and "true" not in applied.get("boundary-requested", set())


def _fix(axis: str, want: str, family: str | None = None, picks: dict[str, str] | None = None) -> str:
    if axis in ("bullet", "bullet-ink"):
        # one line for both: the kind and the ink of the banner (a banner without an ink, v2/v3, is the accent)
        banner_picks = picks or {}
        kind = want if axis == "bullet" else banner_picks.get("bullet", "dot")
        ink = want if axis == "bullet-ink" else banner_picks.get("bullet-ink", "accent")
        return snippets({"v": "4", "seed": "", "bullet": kind, "bullet-ink": ink}, family)["bullet"]
    if axis == "contact-style":
        return f'#set-contact-style("{want}")   // once, after the imports, before the header'
    if axis == "languages-form" and want == "in-skills":
        # the folded languages are a group of the skills call, not a block of their own: the real call, ready to paste there
        return ('languages(pairs, form: "in-skills", label: "Languages")   // lib.typ; one more group of the skills call: '
                '#skills((..groups, <this>), form: ...)')
    # a verify user never passed `vary` flags: the gutter size is a default, not "no --date given"
    # the skills call carries the labels (and the folded languages) of the banner: one line, so the fix carries them all
    extra = {k: v for k, v in (picks or {}).items() if axis == "skills-form" and k in ("skills-label", "skills-gap", "languages-form")}
    return snippets({"v": "4", "seed": "", axis: want, **extra}, family,
                    no_dates_note=" (default size; widen it if a date wraps)")[axis]


def _cause(axis: str) -> str:
    return CAUSES.get(axis, DEFAULT_CAUSE)


def check_variation(src: str, axis_values: list[object] | None = None) -> list[Finding]:
    """`axis_values`: the `<vitae-axis>` metadata values of the compiled source (None: not queried or unavailable)."""
    picks = parse_banner(src)
    below = [(Level.WARN, RULE_BELOW_WARN)] if axis_values is not None and undeclared_rule_below(axis_values) else []
    if picks is None:
        return [*below, (Level.INFO, "no VARIATION banner (run `vary` so different candidates do not share defaults)")]
    if picks.get("v") not in ("2", "3", "4", "5"):
        return [*below, (Level.INFO, "VARIATION banner is v1: re-run vary.py (v5)")]
    family = banner_from_text(src)
    out: list[Finding] = [(Level.INFO, "VARIATION: " + " ".join(f"{k}={v}" for k, v in picks.items())), *below]
    if picks.get("layout", "single").startswith("sidebar"):
        out.append((Level.WARN, f"variation: layout={picks['layout']} is no longer offered by vary: a text sidebar breaks the "
                                "ATS reading order (reading-order gate): re-run vary.py with the same seed and build a single column"))
    if axis_values is None:
        return out
    applied = applied_axes(axis_values)
    if not applied:
        return [*out, (Level.INFO, "lib.typ predates variation metadata; copy the current one (the banner is not checked)")]
    for axis, default in CHECKED_DEFAULTS.items():
        want = picks.get(axis)
        if want is None or (axis == "date-style" and want not in OPTIONS["date-style"]):
            continue   # (a v2 banner's date-style named the family's own code: judged by review, not compared)
        got = applied.get(axis)
        fix, cause = _fix(axis, want, family, picks), _cause(axis)
        if got is not None and len(got) > 1:
            out.append((Level.WARN, f"variation: mixed {axis} values ({', '.join(sorted(got))}); one value per CV, "
                        f"banner says {want}; apply: {fix}; likely cause: {cause}"))
        elif got is None and want == default:
            continue   # nothing reported and the banner names the default: consistent
        elif got is None or want not in got:
            shown = ", ".join(sorted(got)) if got else "none"
            out.append((Level.WARN, f"variation: banner says {axis}={want}, document applied {shown}; "
                        f"apply: {fix}; likely cause: {cause}"))
    return out


PAGES_HINT_ENTRIES = 5


def pages_hint(src: str, pages: str | None, expected: str) -> str | None:
    """The NEXT hint for a too-long page-count FAIL (pages > expected) when the banner declares date-place=above (one extra line per entry), else None."""
    if pages is None or not (pages.isdigit() and expected.isdigit() and int(pages) > int(expected)):
        return None
    picks = parse_banner(src)
    if picks is None or picks.get("date-place") != "above":
        return None
    return (f"date-place=above costs one line per entry: past ~{PAGES_HINT_ENTRIES} entries on a 1-page target, redraw "
            "(vary.py --salt) or set another date-place instead of hand-tuning")
