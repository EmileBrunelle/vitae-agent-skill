"""Per-candidate draw over the free design axes (`scripts/vary.py`).

Two candidates must not share the tool's defaults, and rebuilding one candidate must reproduce its picks: each axis
takes its own index from one sha256 of the normalised candidate name (plus an optional salt), so the draw is
deterministic and the axes are independent. There is no gate on the result: a single CV has no measurable defect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata

# axis -> options, in order; the Typst parameter each one feeds is in the comment. Only axes every family can honour
# through the lib.typ parameters live here. Heading rule/mark variation is deferred: each family defines its own
# `section` and its heading device is its signature, so it comes back only if the re-measurement says it is needed.
AXES: dict[str, tuple[str, ...]] = {
    "date-place": ("right", "inline"),            # entry(date-place:)
    "date-color": ("accent", "ink"),              # the fill of entry(date-st:); muted is ink in every family
    "contact-style": ("icons", "text"),           # set-contact-style() / header-two-row(contact-style:)
    "contact-align": ("right", "left"),           # header-two-row(contact-align:)
}

_BOTH_PLACE = AXES["date-place"]
_BOTH_STYLE = AXES["contact-style"]
_DATE_FREE = AXES["date-color"]
_DATE_B = ("accent2",)       # duotone: hue B owns the dates (the family's own date-st fill)
_ALIGN_FREE = AXES["contact-align"]
_ALIGN_PIN = ("right",)      # no header-two-row: contact-align does not apply, never drawn

# The values each family allows per axis, one row per family (templates/families/). A one-value cell is a pin: the draw
# never moves it. date-color "accent2": checked against each family's resume.typ date-st (fill: accent2).
FAMILY_AXES: dict[str, dict[str, tuple[str, ...]]] = {
    "avant-poster":      {"date-place": _BOTH_PLACE, "date-color": _DATE_B,    "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "bold-display":      {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "clause-index":      {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_FREE},
    "color-band":        {"date-place": _BOTH_PLACE, "date-color": _DATE_B,    "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "editorial-serif":   {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_FREE},
    "engraved-card":     {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "gutter-rail":       {"date-place": _BOTH_PLACE, "date-color": _DATE_B,    "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "hard-edge":         {"date-place": _BOTH_PLACE, "date-color": _DATE_B,    "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "humanist-quiet":    {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "keyline-corporate": {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_FREE},
    "margin-index":      {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "mono-technical":    {"date-place": _BOTH_PLACE, "date-color": _DATE_B,    "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "quiet-luxury":      {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN},
    "swiss-grid":        {"date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_FREE},
}

# No (or unknown) family: only what applies to every family.
CONSERVATIVE_AXES: dict[str, tuple[str, ...]] = {
    "date-place": _BOTH_PLACE, "date-color": _DATE_FREE, "contact-style": _BOTH_STYLE, "contact-align": _ALIGN_PIN,
}

BANNER_PREFIX = "// VARIATION:"
BANNER_RE = re.compile(r"^\s*//\s*VARIATION:\s*(?P<body>.*)$", re.MULTILINE)


def normalise(text: str) -> str:
    """NFC, casefold, runs of whitespace collapsed to one space, ends trimmed."""
    t = unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())
    return " ".join(t.split())


def draw(seed: str, salt: str = "", family: str | None = None) -> dict[str, str]:
    """{"seed": 12 hex, then one pick per axis}, each from the values `family` allows (a one-value cell is a pin)."""
    if family is not None and family not in FAMILY_AXES:
        raise ValueError(f"unknown family: {family}")
    allowed = FAMILY_AXES[family] if family is not None else CONSERVATIVE_AXES
    digest = hashlib.sha256((normalise(seed) + "\0" + normalise(salt)).encode("utf-8")).digest()
    out: dict[str, str] = {"seed": digest.hex()[:12]}
    for i, axis in enumerate(AXES):
        options = allowed[axis]
        out[axis] = options[int.from_bytes(digest[4 * i:4 * i + 4], "big") % len(options)]
    return out


def banner(picks: dict[str, str]) -> str:
    return BANNER_PREFIX + " " + " ".join(f"{k}={v}" for k, v in picks.items())


def parse_banner(src: str) -> dict[str, str] | None:
    """The picks of the `// VARIATION:` banner (anywhere in `src`, conventionally line 1), or None when there is none."""
    m = BANNER_RE.search(src)
    if m is None:
        return None
    return dict(p.split("=", 1) for p in m.group("body").split() if "=" in p)


_DATE_ST = '(it) => text(size: 9pt, weight: "bold", fill: {fill}, it)'


def snippets(picks: dict[str, str], family: str | None = None) -> dict[str, str]:
    """The Typst that applies each pick, one short snippet per axis (what `vary` prints under the banner)."""
    two_row = family is None or "left" in FAMILY_AXES[family]["contact-align"]
    out: dict[str, str] = {}
    place = picks["date-place"]
    out["date-place"] = ('date-place: "inline"   // named argument of the family\'s entry/job call' if place == "inline"
                         else "// date-place: right is the default, nothing to add")
    color = picks["date-color"]
    if color == "accent2":
        out["date-color"] = "// date-color: the family's own date-st (fill: accent2), keep it"
    else:
        out["date-color"] = ("date-st: " + _DATE_ST.format(fill="accent" if color == "accent" else "ink")
                             + "   // keep the family's own size and weight, only the fill changes")
    style = picks["contact-style"]
    if style == "icons":
        out["contact-style"] = "// contact-style: icons is the default, nothing to add"
    elif family is not None and not two_row:
        out["contact-style"] = '#set-contact-style("text")   // once, before the header'
    elif family is None:
        out["contact-style"] = ('contact-style: "text"   // header-two-row families; any other family: '
                                '#set-contact-style("text") once, before the header')
    else:
        out["contact-style"] = 'contact-style: "text"   // named argument of header-two-row'
    out["contact-align"] = ('contact-align: "left", align: "top"   // header-two-row; "left" requires align "top"'
                            if picks["contact-align"] == "left"
                            else "// contact-align: right is the default, nothing to add")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Draw the free design axes for one candidate (deterministic).")
    ap.add_argument("--seed", required=True, help="the candidate's full name")
    ap.add_argument("--salt", default="", help="changes every pick (a second look for the same name)")
    ap.add_argument("--family", help="family whose allowed values bound the draw (absent: only axes every family honours)")
    ap.add_argument("--json", action="store_true", help="print JSON (picks and snippets) instead of text")
    args = ap.parse_args(argv)
    try:
        picks = draw(args.seed, args.salt, args.family)
    except ValueError as e:
        print(f"vary: {e}", file=sys.stderr)
        raise SystemExit(2) from e
    snips = snippets(picks, args.family)
    if args.json:
        print(json.dumps({**picks, "snippets": snips}, ensure_ascii=False))
        return
    print(banner(picks))
    for code in snips.values():
        print(code)
