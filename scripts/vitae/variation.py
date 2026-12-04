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

# axis -> options, in order; the Typst parameter each one feeds is in the comment.
AXES: dict[str, tuple[str, ...]] = {
    "date-place": ("right", "inline"),            # entry(date-place:)
    "date-color": ("accent", "ink", "muted"),     # entry(date-st: fill)
    "contact-style": ("icons", "text"),           # contact-style:
    "contact-align": ("right", "left"),           # header-two-row(contact-align:)
    "heading-rule": ("above", "inline"),          # section(rule:)
    "heading-mark": ("none", "bar", "square"),    # section(mark:)
}

# Axes a family owns as its signature: the draw never touches them. Pins come from
# references/design/families/<name>.md; a family absent here pins nothing.
PINS: dict[str, dict[str, str]] = {
    "keyline-corporate": {"heading-rule": "above"},   # its soft section hairline
    "clause-index": {"heading-rule": "inline"},       # the default `section-rule` hairline fills the heading row
}

BANNER_PREFIX = "// VARIATION:"
BANNER_RE = re.compile(r"^\s*//\s*VARIATION:\s*(?P<body>.*)$", re.MULTILINE)


def normalise(text: str) -> str:
    """NFC, casefold, runs of whitespace collapsed to one space, ends trimmed."""
    t = unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())
    return " ".join(t.split())


def draw(seed: str, salt: str = "", family: str | None = None) -> dict[str, str]:
    """{"seed": 12 hex, then one pick per axis}. Pinned axes of `family` take the family's value."""
    if family is not None and not _known_family(family):
        raise ValueError(f"unknown family: {family}")
    digest = hashlib.sha256((normalise(seed) + "\0" + normalise(salt)).encode("utf-8")).digest()
    pins = PINS.get(family or "", {})
    out: dict[str, str] = {"seed": digest.hex()[:12]}
    for i, (axis, options) in enumerate(AXES.items()):
        idx = int.from_bytes(digest[4 * i:4 * i + 4], "big") % len(options)
        out[axis] = pins.get(axis, options[idx])
    return out


def _known_family(family: str) -> bool:
    from vitae.design.tables import FONTS  # the roster of families
    return family in FONTS


def banner(picks: dict[str, str]) -> str:
    return BANNER_PREFIX + " " + " ".join(f"{k}={v}" for k, v in picks.items())


def parse_banner(src: str, lines: int = 5) -> dict[str, str] | None:
    """The picks of the `// VARIATION:` banner in the first `lines` lines of `src`, or None when there is none."""
    head = "\n".join(src.splitlines()[:lines])
    m = BANNER_RE.search(head)
    if m is None:
        return None
    return dict(p.split("=", 1) for p in m.group("body").split() if "=" in p)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Draw the free design axes for one candidate (deterministic).")
    ap.add_argument("--seed", required=True, help="the candidate's full name")
    ap.add_argument("--salt", default="", help="changes every pick (a second look for the same name)")
    ap.add_argument("--family", help="family whose signature axes stay pinned")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the banner")
    args = ap.parse_args(argv)
    try:
        picks = draw(args.seed, args.salt, args.family)
    except ValueError as e:
        print(f"vary: {e}", file=sys.stderr)
        raise SystemExit(2) from e
    print(json.dumps(picks, ensure_ascii=False) if args.json else banner(picks))
