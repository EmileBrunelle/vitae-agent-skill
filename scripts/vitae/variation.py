"""Per-candidate draw of the DIRECTION of the personalisation pass (`scripts/vary.py`, vary v3).

Measured 2026-12-03: six agents given the same family and the same candidate converged on the same personalisation.
v2 drew a theme and borrowed header/heading "devices" from other families (references/design/devices.md); v3 draws only
lib.typ primitives, each of which reports itself as `(axis: <name>, value: <v>)<vitae-axis>` metadata, so the banner can
be compared with what the document really applied. The axes (the ones the convergence judges cited): accent-role,
boundary (section boundary), meta-style, languages-form, skills-form, heading-face, contact-style, contact-layout,
layout, margins, date-place. heading-case, contact-sep and entry-order stay manual lib options (never drawn).

Each pick is the sha256 digest of the normalised candidate name, salt and family, modulo the number of options left
after the family and compatibility rules. An axis whose chosen value is lib's silent default (boundary family,
meta-style family, contact-layout line, layout single, margins family) is left out of the picks: lib reports nothing for
it, so the banner must not either. The result is deterministic for a given seed (and, for the face, the installed set).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections.abc import Sequence

from vitae.core.cliargs import Parser
from vitae.design.fonts import fonts_available, installed_face
from vitae.design.tables import FONTS
from vitae.variation_snippets import snippets as snippets  # re-exported: the snippets of the picks

VERSION = 3

# Axis order is fixed: the byte index of each axis in the digest depends on it.
AXES: tuple[str, ...] = ("accent-role", "boundary", "meta-style", "languages-form", "skills-form", "heading-face",
                         "contact-style", "contact-layout", "layout", "margins", "date-place")

# Options per axis, lib.typ's own vocabulary. A value in SILENT is lib's default: lib reports nothing for it.
ACCENT_ROLES = ("decor", "text", "name-dates")
BOUNDARIES = ("family", "rule-above", "rule-below", "bar", "band", "tick", "none")
META_STYLES = ("family", "muted", "italic", "plain")
LANGUAGES_FORMS = ("inline", "lines", "table", "in-skills")
SKILLS_FORMS = ("grid", "run", "table", "inline-label", "list", "marked-grid")
CONTACT_STYLES = ("icons", "text")
CONTACT_LAYOUTS = ("line", "stacked-right", "two-lines")
LAYOUTS = ("single", "sidebar-left", "sidebar-right")
MARGINS = ("family", "narrow", "regular", "wide", "asym")
DATE_PLACES = ("right", "inline", "above", "gutter")
SILENT: dict[str, str] = {"boundary": "family", "meta-style": "family", "contact-layout": "line", "layout": "single",
                          "margins": "family"}
OPTIONS: dict[str, tuple[str, ...]] = {
    "accent-role": ACCENT_ROLES, "boundary": BOUNDARIES, "meta-style": META_STYLES, "languages-form": LANGUAGES_FORMS,
    "skills-form": SKILLS_FORMS, "contact-style": CONTACT_STYLES, "contact-layout": CONTACT_LAYOUTS, "layout": LAYOUTS,
    "margins": MARGINS, "date-place": DATE_PLACES,
}

# What the conservative-market flag forbids (the loud devices), per axis.
CONSERVATIVE_DROP: dict[str, frozenset[str]] = {
    "boundary": frozenset({"band"}), "layout": frozenset({"sidebar-left", "sidebar-right"}),
}
# The 3-column marked grid is too cramped in a sidebar column (table is one group per row: fine).
SIDEBAR_SKILLS_DROP = frozenset({"marked-grid"})

FAMILIES = ("avant-poster", "bold-display", "clause-index", "color-band", "editorial-serif", "engraved-card",
            "gutter-rail", "hard-edge", "humanist-quiet", "keyline-corporate", "margin-index", "mono-technical",
            "quiet-luxury", "swiss-grid")
# gutter-rail's rail wraps title and body and does not delegate to lib section(): no heading axis (boundary) for it.
NO_HEADING_AXES = frozenset({"gutter-rail"})
# Families whose section titles hang in the left margin (heading-place "hang" by default): a date gutter or a sidebar
# layout would narrow the body twice (hang column + gutter, or two rails), so neither `date-place` "gutter" nor `layout`
# sidebar-* is ever drawn for them.
HANG_FAMILIES = frozenset({"margin-index"})
# The families whose header is lib's header-two-row, the only one that takes `contact-layout`.
TWO_ROW_FAMILIES = frozenset({"clause-index", "editorial-serif", "keyline-corporate", "swiss-grid"})

# Heading faces: every family's display pool, minus the drawing family's own, minus monospaced faces (a register of
# their own: mono-technical, hard-edge), drawn among the INSTALLED ones.
_MONO = frozenset({"Adwaita Mono", "IBM Plex Mono", "JetBrains Mono", "Source Code Pro"})

BANNER_PREFIX = "// VARIATION:"
BANNER_RE = re.compile(r"^\s*//\s*VARIATION:\s*(?P<body>.*)$", re.MULTILINE)
GUIDANCE = ("These picks are the direction of the personalisation pass: apply them with the lib.typ calls shown, do not "
            "re-choose them; everything else stays free.")


def normalise(text: str) -> str:
    """NFC, casefold, runs of whitespace collapsed to one space, ends trimmed."""
    t = unicodedata.normalize("NFC", text.casefold())
    return " ".join(t.split())


def heading_faces(family: str | None, have: set[str] | None) -> list[str]:
    """The faces a heading-face draw may take, sorted: every family's display pool minus the family's own and the
    monospaced faces. `have` (the names Typst reports): only the installed ones, under the name Typst reports
    ("Newsreader 16pt"); None: none is known, the pool names unverified. A face that is not installed is never in it."""
    own: set[str] = {n for n, _ in FONTS[family]["display"]} if family is not None else set()
    names = sorted({n for pool in FONTS.values() for n, _ in pool["display"]} - own - _MONO)
    if have is None:
        return names
    return sorted({got for n in names if (got := installed_face(n, have)) is not None})


def draw(seed: str, salt: str = "", family: str | None = None, conservative: bool = False,
         have: set[str] | None = None) -> dict[str, str]:
    """{"v", "seed" (12 hex), then one pick per drawn axis} (axes at lib's silent default are absent). `have` = family
    names installed locally (None: none known). The heading face is re-hashed among the installed faces, so it is
    never one that is not installed; with none installed the axis is absent."""
    if family is not None and family not in FAMILIES:
        raise ValueError(f"unknown family: {family}")
    key = "\0".join((normalise(seed), normalise(salt), family or "")).encode("utf-8")
    d1 = hashlib.sha256(key).digest()
    material = d1 + hashlib.sha256(d1 + b"\1").digest()   # 11 axes x 4 bytes = 44 > 32: a second block extends sha256
    out: dict[str, str] = {"v": str(VERSION), "seed": d1.hex()[:12]}

    def take(axis: str, left: Sequence[str]) -> str:
        assert left, f"empty draw set for axis {axis}"
        i = AXES.index(axis)
        return left[int.from_bytes(material[4 * i:4 * i + 4], "big") % len(left)]

    def options(axis: str) -> list[str]:
        left = list(OPTIONS[axis])
        if conservative:
            left = [o for o in left if o not in CONSERVATIVE_DROP.get(axis, ())]
        return left

    picks: dict[str, str] = {}
    picks["accent-role"] = take("accent-role", options("accent-role"))
    if family not in NO_HEADING_AXES:
        picks["boundary"] = take("boundary", options("boundary"))
    picks["meta-style"] = take("meta-style", options("meta-style"))
    picks["languages-form"] = take("languages-form", options("languages-form"))
    layouts = [o for o in options("layout") if o == "single" or family not in HANG_FAMILIES]
    layout = take("layout", layouts)
    skills = [o for o in options("skills-form") if layout == "single" or o not in SIDEBAR_SKILLS_DROP]
    picks["skills-form"] = take("skills-form", skills)
    faces = heading_faces(family, have)
    if faces:
        picks["heading-face"] = take("heading-face", faces)
    picks["contact-style"] = take("contact-style", options("contact-style"))
    if family in TWO_ROW_FAMILIES:
        picks["contact-layout"] = take("contact-layout", options("contact-layout"))
    picks["layout"] = layout
    picks["margins"] = take("margins", options("margins"))
    places = [o for o in options("date-place") if o != "gutter" or family not in HANG_FAMILIES]
    picks["date-place"] = take("date-place", places)
    for axis in AXES:
        if axis in picks and SILENT.get(axis) != picks[axis]:
            out[axis] = picks[axis]
    return out


def drawn_axes(picks: dict[str, str]) -> dict[str, str]:
    """The axes of `picks` (without `v` and `seed`), in AXES order."""
    return {a: picks[a] for a in AXES if a in picks}


def differing_axes(a: dict[str, str], b: dict[str, str]) -> int:
    """How many axes (of AXES) two draws pick differently; an axis present in one and absent in the other differs."""
    return sum(1 for axis in AXES if a.get(axis) != b.get(axis))


def banner(picks: dict[str, str]) -> str:
    """The `// VARIATION:` line: version, seed, then every drawn axis and its value exactly as lib.typ reports it in
    `<vitae-axis>` metadata (heading-face has no metadata). Spaces in face names become `_`."""
    axes = drawn_axes(picks)
    return BANNER_PREFIX + " " + " ".join(f"{k}={v.replace(' ', '_')}"
                                          for k, v in (("v", picks["v"]), ("seed", picks["seed"]), *axes.items()))


def parse_banner(src: str) -> dict[str, str] | None:
    """The picks of the `// VARIATION:` banner (anywhere in `src`, conventionally line 2 under the `// vitae` header),
    or None when there is none. v2 and v3 banners carry `v=`; a banner without `v` is v1 and reports `v` = "1"."""
    m = BANNER_RE.search(src)
    if m is None:
        return None
    picks = dict(p.split("=", 1) for p in m.group("body").split() if "=" in p)
    picks.setdefault("v", "1")
    for k in ("display", "body", "heading-face"):
        if k in picks:
            picks[k] = picks[k].replace("_", " ")
    return picks


def build_parser() -> Parser:
    ap = Parser(description="Draw the direction of the personalisation pass for one candidate (deterministic).")
    ap.add_argument("--seed", required=True, help="the candidate's full name")
    ap.add_argument("--salt", default="", help="changes every pick (a second look for the same name)")
    ap.add_argument("--family", help="the chosen family: its own faces are never drawn, gutter-rail gets no heading axis")
    ap.add_argument("--conservative", action="store_true", help="regulated / traditional market: no band boundary, no sidebar")
    ap.add_argument("--date", action="append", default=[], metavar="TEXT",
                    help="a date string of the CV (repeatable): sizes the date gutter so no word overflows it "
                         "(absent: a 12-character longest word is assumed)")
    ap.add_argument("--json", action="store_true", help="print JSON (picks and snippets) instead of text")
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_intermixed_args(argv)
    try:
        picks = draw(args.seed, args.salt, args.family, args.conservative, fonts_available())
    except ValueError as e:
        print(f"vary: {e}", file=sys.stderr)
        raise SystemExit(2) from e
    snips = snippets(picks, args.family, args.date)
    if args.json:
        print(json.dumps({**picks, "snippets": snips, "guidance": GUIDANCE}, ensure_ascii=False))
        return
    print(banner(picks))
    for axis, code in snips.items():
        print(f"{axis}={picks[axis]}: {code}")
    print(GUIDANCE)
