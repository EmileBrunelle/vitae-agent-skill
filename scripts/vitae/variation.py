"""Per-candidate draw of the DIRECTION of the personalisation pass (`scripts/vary.py`, vary v2).

Measured 2026-12-03: six agents given the same family and the same candidate converged on the same personalisation
(green or teal accent, left header, square bullets, ink dates). So the draw fixes the direction the pass takes: nine
axes, each drawn from the sha256 of the normalised candidate name, salt and family, from the values left after
dropping the family's own value, the conservative-market exclusions and what the axes already drawn rule out. The
result is deterministic: rebuilding a candidate reproduces its picks. There is no gate on the picks themselves.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata

from vitae.core.cliargs import Parser
from vitae.design.fonts import fonts_available, installed_face
from vitae.design.tables import FONTS, Font
from vitae.palette import DUOTONE

VERSION = 2

# Axis order is fixed: the byte index of each axis in the digest depends on it.
AXES: tuple[str, ...] = ("header", "heading", "bullet", "hue", "display-class", "display-face", "body-face",
                         "date-style", "contact-style")

HEADERS = ("left-stacked", "two-row-right", "two-row-left", "centred", "masthead", "contacts-first")
HEADINGS = ("keyline", "underline", "slab", "band", "kicker", "rule-above", "rule-inline", "mark-square", "mark-dot",
            "tick", "lozenge")
BULLETS = ("dash", "emdash", "dot", "square", "mid", "circle", "bar")
HUES: dict[str, int] = {"red": 355, "rust": 20, "green": 130, "teal": 175, "petrol": 195, "blue": 215, "navy": 230,
                        "indigo": 250, "violet": 275, "plum": 300, "magenta": 330}   # 40-70 degrees is vetoed upstream
DISPLAY_CLASSES = ("serif", "sans")
DATE_STYLES = ("bold-ink", "italic-muted", "regular-muted", "accent-bold")
CONTACT_STYLES = ("icons", "text")

# What the conservative-market flag forbids (the loud devices), per axis.
CONSERVATIVE_DROP: dict[str, frozenset[str]] = {
    "heading": frozenset({"slab", "band"}), "header": frozenset({"masthead"}), "hue": frozenset({"magenta"}),
}
# Heading values that work under a centred header (the others assume a left edge).
CENTRED_HEADINGS = frozenset({"tick", "lozenge", "rule-above", "kicker", "underline"})
CENTRED_ONLY_HEADINGS = frozenset({"tick", "lozenge"})

# The value each family itself uses on the four structural axes (read from templates/families/<f>/resume.typ: the
# header composition, the `section` device, the `list-marker` kind, the `date-st` fill and weight; `muted` is `ink`
# in every family, so a muted bold date is bold-ink, and a date filled with accent or accent2 is accent-bold whatever
# its weight: tests/unit/test_variation.py re-derives the column from the templates). A family's own value is never drawn; humanist-quiet's heading is "none" (whitespace only), so no heading is excluded for it.
FAMILY_BASE: dict[str, dict[str, str | None]] = {
    "avant-poster":      {"header": "masthead",       "heading": "band",        "bullet": "circle", "date-style": "accent-bold"},
    "bold-display":      {"header": "left-stacked",   "heading": "underline",   "bullet": "square", "date-style": "bold-ink"},
    "clause-index":      {"header": "two-row-right",  "heading": "rule-inline", "bullet": "dash",   "date-style": "bold-ink"},
    "color-band":        {"header": "masthead",       "heading": "band",        "bullet": "dot",    "date-style": "accent-bold"},
    "editorial-serif":   {"header": "two-row-right",  "heading": "kicker",      "bullet": "dash",   "date-style": "bold-ink"},
    "engraved-card":     {"header": "centred",        "heading": "lozenge",     "bullet": "dash",   "date-style": "bold-ink"},
    "gutter-rail":       {"header": "contacts-first", "heading": "keyline",     "bullet": "bar",    "date-style": "accent-bold"},
    "hard-edge":         {"header": "left-stacked",   "heading": "slab",        "bullet": "square", "date-style": "accent-bold"},
    "humanist-quiet":    {"header": "left-stacked",   "heading": None,          "bullet": "dash",   "date-style": "bold-ink"},
    "keyline-corporate": {"header": "two-row-right",  "heading": "keyline",     "bullet": "dash",   "date-style": "accent-bold"},
    "margin-index":      {"header": "left-stacked",   "heading": "rule-above",  "bullet": "emdash", "date-style": "bold-ink"},
    "mono-technical":    {"header": "left-stacked",   "heading": "mark-square", "bullet": "square", "date-style": "accent-bold"},
    "quiet-luxury":      {"header": "contacts-first", "heading": "tick",        "bullet": "mid",    "date-style": "bold-ink"},
    "swiss-grid":        {"header": "two-row-right",  "heading": "rule-above",  "bullet": "square", "date-style": "bold-ink"},
}

# Display faces by class. The pools carry no class, so the serif faces are named; everything else is a sans.
# Monospaced faces are a register of their own (mono-technical, hard-edge devices), not a direction: never drawn.
_SERIF = frozenset({"Alegreya", "C059", "Caladea", "Crimson Pro", "Libertinus Serif", "Newsreader", "Noto Serif", "P052",
                    "Piazzolla", "PT Serif", "Source Serif 4", "Spectral", "STIX Two Text", "URW Bookman"})
_MONO = frozenset({"Adwaita Mono", "IBM Plex Mono", "JetBrains Mono", "Source Code Pro"})

BANNER_PREFIX = "// VARIATION:"
BANNER_RE = re.compile(r"^\s*//\s*VARIATION:\s*(?P<body>.*)$", re.MULTILINE)
_BANNER_KEYS = ("v", "seed", "header", "heading", "bullet", "hue", "display", "body", "date-style", "contact-style")
GUIDANCE = ("These picks are the direction of the personalisation pass: apply them, do not re-choose them; "
            "everything else stays free.")


def normalise(text: str) -> str:
    """NFC, casefold, runs of whitespace collapsed to one space, ends trimmed."""
    t = unicodedata.normalize("NFC", text.casefold())
    return " ".join(t.split())


def _pools(role: str) -> dict[str, list[Font]]:
    """family -> its face pool for `role` ("display" or "body")."""
    return {f: p["display"] if role == "display" else p["body"] for f, p in FONTS.items()}


def _faces(role: str, base_family: str | None, display_class: str | None) -> list[str]:
    """The faces a draw may take for `role`: union over every family's pool, minus the base family's own pool, minus
    monospaced faces, of the wanted class. Independent of what is installed: the index is drawn over this list."""
    pools = _pools(role)
    own = {n for n, _ in pools.get(base_family or "", [])}
    names = sorted({n for pool in pools.values() for n, _ in pool} - own - _MONO)
    if display_class is not None:
        names = [n for n in names if (n in _SERIF) == (display_class == "serif")]
    return names


def _installed_pick(names: list[str], idx: int, have: set[str] | None) -> str:
    """The face at `idx` of the full pool, or, when it is not installed, the next installed one in pool order
    (wrapping), under the name Typst reports ("Newsreader 16pt"). `have` None, or nothing installed from the pool:
    the pool name at `idx`."""
    if have is not None:
        for k in range(len(names)):
            found = installed_face(names[(idx + k) % len(names)], have)
            if found is not None:
                return found
    return names[idx]


def draw(seed: str, salt: str = "", family: str | None = None, conservative: bool = False,
         have: set[str] | None = None) -> dict[str, str]:
    """{"v", "seed" (12 hex), then one pick per axis}. `have` = family names installed locally (None: none known).
    Faces: the index is drawn over the full class pool, so the same name and family draw the same face on every machine
    that has it; a drawn face that is not installed gives way to the next installed face in pool order."""
    if family is not None and family not in FAMILY_BASE:
        raise ValueError(f"unknown family: {family}")
    base = FAMILY_BASE[family] if family is not None else {}
    key = "\0".join((normalise(seed), normalise(salt), family or "")).encode("utf-8")
    d1 = hashlib.sha256(key).digest()
    material = d1 + hashlib.sha256(d1 + b"\1").digest()   # 9 axes x 4 bytes = 36 > 32: a second block extends sha256

    out: dict[str, str] = {"v": str(VERSION), "seed": d1.hex()[:12]}

    def take(i: int, left: list[str]) -> str:
        assert left, f"empty draw set for axis {AXES[i]}"
        return left[int.from_bytes(material[4 * i:4 * i + 4], "big") % len(left)]

    def face(i: int, names: list[str]) -> str:
        assert names, f"empty face pool for axis {AXES[i]}"
        return _installed_pick(names, int.from_bytes(material[4 * i:4 * i + 4], "big") % len(names), have)

    def filtered(axis: str, options: list[str]) -> list[str]:
        left = [o for o in options if o != base.get(axis)]
        if conservative:
            left = [o for o in left if o not in CONSERVATIVE_DROP.get(axis, ())]
        return left

    header = take(0, filtered("header", list(HEADERS)))
    headings = filtered("heading", list(HEADINGS))
    if header != "centred":
        headings = [h for h in headings if h not in CENTRED_ONLY_HEADINGS]
    if header == "masthead":
        headings = [h for h in headings if h != "band"]
    if header == "centred":
        headings = [h for h in headings if h in CENTRED_HEADINGS]
    out["header"] = header
    out["heading"] = take(1, headings)
    out["bullet"] = take(2, filtered("bullet", list(BULLETS)))
    out["hue"] = take(3, filtered("hue", list(HUES)))
    cls = take(4, list(DISPLAY_CLASSES))
    out["display-class"] = cls
    out["display"] = face(5, _faces("display", family, cls))
    out["body"] = face(6, _faces("body", family, None))
    out["date-style"] = take(7, filtered("date-style", list(DATE_STYLES)))
    out["contact-style"] = take(8, filtered("contact-style", list(CONTACT_STYLES)))
    return out


def banner(picks: dict[str, str]) -> str:
    """The `// VARIATION:` line; spaces in face names become `_` so that the line splits on whitespace."""
    return BANNER_PREFIX + " " + " ".join(f"{k}={picks[k].replace(' ', '_')}" for k in _BANNER_KEYS if k in picks)


def parse_banner(src: str) -> dict[str, str] | None:
    """The picks of the `// VARIATION:` banner (anywhere in `src`, conventionally line 2 under the `// vitae` header),
    or None when there is none. v2 banners carry `v=2`; a banner without `v` is v1 and reports `v` = "1"."""
    m = BANNER_RE.search(src)
    if m is None:
        return None
    picks = dict(p.split("=", 1) for p in m.group("body").split() if "=" in p)
    picks.setdefault("v", "1")
    for k in ("display", "body"):
        if k in picks:
            picks[k] = picks[k].replace("_", " ")
    return picks


def snippets(picks: dict[str, str], family: str | None = None) -> dict[str, str]:
    """Where and how to apply each pick, one line per axis: exact Typst when lib.typ provides it, else a pointer."""
    fam = family or "<family>"
    header, heading, bullet = picks["header"], picks["heading"], picks["bullet"]
    out: dict[str, str] = {}
    if header in ("two-row-right", "two-row-left"):
        left = header == "two-row-left"
        out["header"] = ('header-two-row(..., contact-align: "left", align: "top")   // lib.typ; "left" requires align "top"'
                         if left else 'header-two-row(..., contact-align: "right")   // lib.typ, the default')
    elif header == "masthead":
        out["header"] = "masthead(accent, rhythm: rhythm)[...]   // lib.typ; the band is the accent fill, reversed-out name"
    else:
        out["header"] = f"references/design/devices.md#header-{header}"
    out["heading"] = (f"references/design/devices.md#heading-{heading}   "
                      "// replaces the body of the family's own `section(t, body, airy: false)`")
    duo = family in DUOTONE   # hue B (accent2) carries the markers and the dates of a duotone family
    out["bullet"] = (f'#set list(marker: list-marker("{bullet}", {"accent2" if duo else "accent"}))'
                     "   // lib.typ; bold: true for a heavier mark")
    out["hue"] = (f"python3 scripts/gen_palette.py --family {fam} --seed {picks['seed']} --hue {HUES[picks['hue']]} --typst"
                  f"   // {picks['hue']}: hue A fixed, S/L stay inside the dial")
    out["display"] = f'#let dispf = "{picks["display"]}"   // display face; keep the family chain ending on an installed face'
    out["body"] = f'#let bodyf = "{picks["body"]}"   // body face'
    out["date-style"] = date_snippet(picks["date-style"], duo)
    out["contact-style"] = ("// contact-style: icons is the default, nothing to add" if picks["contact-style"] == "icons"
                            else '#set-contact-style("text")   // once, after the imports, before the header')
    return out


_DATE_SNIPPET = {
    "bold-ink": 'date-st: it => text(size: 9pt, weight: "bold", fill: ink, it)',
    "italic-muted": 'date-st: it => text(size: 9pt, style: "italic", fill: muted, it)',
    "regular-muted": 'date-st: it => text(size: 9pt, fill: muted, it)',
    "accent-bold": 'date-st: it => text(size: 9pt, weight: "bold", fill: accent, it)',
}


def date_snippet(style: str, duotone: bool) -> str:
    """The `date-st` line for a date style; on a duotone family the accent is hue B (accent2)."""
    return _DATE_SNIPPET[style].replace("fill: accent,", "fill: accent2,") if duotone else _DATE_SNIPPET[style]


def build_parser() -> Parser:
    ap = Parser(description="Draw the direction of the personalisation pass for one candidate (deterministic).")
    ap.add_argument("--seed", required=True, help="the candidate's full name")
    ap.add_argument("--salt", default="", help="changes every pick (a second look for the same name)")
    ap.add_argument("--family", help="the chosen family: its own values are never drawn (absent: no family exclusion)")
    ap.add_argument("--conservative", action="store_true", help="regulated / traditional market: no slab, band, masthead or magenta")
    ap.add_argument("--json", action="store_true", help="print JSON (picks and snippets) instead of text")
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_intermixed_args(argv)
    try:
        picks = draw(args.seed, args.salt, args.family, args.conservative, fonts_available())
    except ValueError as e:
        print(f"vary: {e}", file=sys.stderr)
        raise SystemExit(2) from e
    snips = snippets(picks, args.family)
    if args.json:
        print(json.dumps({**picks, "snippets": snips, "guidance": GUIDANCE}, ensure_ascii=False))
        return
    print(banner(picks))
    for axis, code in snips.items():
        print(f"{axis}={picks[axis]}: {code}")
    print(GUIDANCE)
