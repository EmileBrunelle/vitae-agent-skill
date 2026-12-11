"""Per-candidate draw of the DIRECTION of the personalisation pass (`scripts/vary.py`, vary v4).

Measured 2026-12-03: six agents given the same family and the same candidate converged on the same personalisation.
v2 drew a theme and borrowed header/heading "devices" from other families (references/design/devices.md); v3 draws only
lib.typ primitives, each of which reports itself as `(axis: <name>, value: <v>)<vitae-axis>` metadata, so the banner can
be compared with what the document really applied. The axes (the ones the convergence judges cited): accent-role,
boundary (section boundary), meta-style, languages-form, skills-form, heading-face, contact-style, contact-layout,
layout, margins, date-place. v4 adds what a hand oracle showed separates résumés of different families: body-face and
heading-face (each drawn by typographic CLASS first, then a face of it: two grotesques read as one face), accent-hue (a
named hue bin, then a degree: `gen_palette.py --hue`), entry-order, org-style, bullet and its ink. heading-case and
contact-sep stay manual lib options (never drawn).

Each pick is the sha256 digest of the normalised candidate name, salt and family, modulo the number of options left
after the family and compatibility rules. An axis whose chosen value is lib's silent default (boundary family,
meta-style family, contact-layout line, layout single, margins family) is left out of the picks: lib reports nothing for
it, so the banner must not either. The result is deterministic for a given seed (and, for the face, the installed set).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import unicodedata
from collections.abc import Sequence
from typing import TypeVar

from vitae.core.cliargs import Parser
from vitae.design.font_classes import FACE_CLASS, FONT_CLASSES, FontClass, display_class
from vitae.design.fonts import fonts_available, installed_face
from vitae.design.tables import FONTS
from vitae.variation_snippets import BODY_FACES as BODY_FACES  # re-exported: the face pools of the draws
from vitae.variation_snippets import DISPLAY_FACES as DISPLAY_FACES
from vitae.variation_snippets import snippets as snippets  # re-exported: the snippets of the picks

VERSION = 5
T = TypeVar("T")

# Axis order is fixed: the byte index of each axis in the digest depends on it.
# New axes are appended; never reorder. AXES are the emitted ones (banner order); EXTRA_SLOTS are digest slots of the
# second draw an axis needs (a class, then a face of it; a hue bin, then a degree) and are never emitted.
AXES: tuple[str, ...] = ("accent-role", "boundary", "meta-style", "languages-form", "skills-form", "heading-face",
                         "contact-style", "contact-layout", "layout", "margins", "date-place", "body-face", "accent-hue",
                         "entry-order", "org-style", "bullet", "bullet-ink", "heading-class", "entry-sep", "header-style",
                         "date-style", "heading-weight", "rule-weight", "name-weight", "name-case", "specline",
                         "skills-label", "skills-gap")
EXTRA_SLOTS: tuple[str, ...] = ("body-class", "hue-degree")
SLOTS: tuple[str, ...] = (*AXES[:18], *EXTRA_SLOTS, *AXES[18:])

# Options per axis, lib.typ's own vocabulary. A value in SILENT is lib's default: lib reports nothing for it.
ACCENT_ROLES = ("decor", "text", "name-dates")
# Every value lib.typ accepts for `set-boundary`; the DRAWN ones are BOUNDARY_WEIGHT's keys. Decided by the owner: the normal
# rule sits ON the title's line (rule-inline, the most probable draw: it keeps the most room for useful text); rule-above is the
# fill lever (references/steps/ tune), never drawn at random; rule-below (under the title, which separates it from its own
# section) only on the user's explicit request, never drawn.
BOUNDARIES = ("family", "rule-inline", "rule-baseline", "rule-centered", "rule-above", "rule-below", "bar", "band", "tick", "none")
# Draw weight of each drawn boundary (a value is repeated that many times in the pool): rule-inline 4 of 11 (~36%);
# rule-baseline (the inline rule ON the baseline) and rule-centered (title centred, a rule each side) 1 each.
BOUNDARY_WEIGHT: dict[str, int] = {"family": 1, "rule-inline": 4, "rule-baseline": 1, "rule-centered": 1, "bar": 1, "band": 1, "tick": 1, "none": 1}
META_STYLES = ("family", "muted", "italic", "plain")
LANGUAGES_FORMS = ("inline", "lines", "table", "in-skills")
SKILLS_FORMS = ("grid", "run", "table", "inline-label", "list", "marked-grid")
CONTACT_STYLES = ("icons", "text")
CONTACT_LAYOUTS = ("line", "stacked-right", "two-lines")
# The sidebar layouts are no longer offered: a text sidebar interleaves into the experience section in pdftotext (the
# reading-order gate). `layout` keeps its AXES slot (order is load-bearing) but is never drawn: always lib's default.
LAYOUTS = ("single",)
MARGINS = ("family", "narrow", "regular", "wide", "asym")
# "right" is no longer drawn: on real employer names without long descriptors it silently collapses to "inline",
# giving Role — Date on 50% of CVs. "meta" places the date on line 2 with org/location (ATS-safe, distinct).
DATE_PLACES = ("meta", "inline", "above", "gutter")
ENTRY_ORDERS = ("role-first", "org-first")
ORG_STYLES = ("family", "italic", "caps")
# "mid" dropped: visually identical to "dot" at 110 dpi (stays valid in lib.typ for shipped templates).
BULLETS = ("family", "dash", "dot", "square", "bar", "circle")
BULLET_INKS = ("accent", "text", "muted")
ENTRY_SEPS = ("em", "pipe", "dot", "paren")
HEADER_STYLES = ("plain", "top-rule", "bottom-rule", "left-bar", "tinted", "centered")
# Axes below are hand-written values: each is always emitted when drawn and never sits in SILENT. date-style is a lib
# setter (`set-date-style`, reported as `<vitae-axis>` metadata, verify compares it); the others are plain `#let`s the builder
# uses where the snippet's note says (no metadata).
# date-style: the accent role name-dates means the dates carry the accent, so that role only draws bold-accent (a muted date
# there would contradict the role the banner also names).
DATE_STYLES = ("bold-muted", "regular-muted", "regular-body", "bold-accent", "italic-muted")
HEADING_WEIGHTS = ("bold", "semibold", "regular")
RULE_WEIGHTS = ("hairline", "medium", "heavy")
# rule-weight is drawn only when the drawn boundary draws a line (family-own rules are not touched).
RULE_BOUNDARIES = frozenset({"rule-inline", "rule-baseline", "rule-centered", "rule-above"})
NAME_WEIGHTS = ("bold", "regular", "light")
NAME_CASES = ("as-is", "caps")
SPECLINES = ("none", "accent", "muted", "plain")
SKILLS_LABELS = ("bold", "caps", "accent", "muted")
SKILLS_GAPS = ("tight", "open")
# specline is drawn only for families whose resume.typ calls `specline(` (a test checks this against the templates).
SPECLINE_FAMILIES = frozenset({"bold-display", "clause-index"})
SKILLS_LABEL_FORMS = frozenset({"grid", "inline-label", "table", "marked-grid"})
SKILLS_GAP_FORMS = frozenset({"grid"})
SILENT: dict[str, str] = {"boundary": "family", "meta-style": "family", "contact-layout": "line", "layout": "single",
                          "margins": "family", "entry-order": "role-first", "org-style": "family", "bullet": "family",
                          "entry-sep": "em"}
OPTIONS: dict[str, tuple[str, ...]] = {
    "accent-role": ACCENT_ROLES, "boundary": tuple(BOUNDARY_WEIGHT), "meta-style": META_STYLES, "languages-form": LANGUAGES_FORMS,
    "skills-form": SKILLS_FORMS, "contact-style": CONTACT_STYLES, "contact-layout": CONTACT_LAYOUTS,
    "margins": MARGINS, "date-place": DATE_PLACES, "entry-order": ENTRY_ORDERS, "org-style": ORG_STYLES,
    "bullet": BULLETS, "bullet-ink": BULLET_INKS, "entry-sep": ENTRY_SEPS, "header-style": HEADER_STYLES,
    "date-style": DATE_STYLES, "heading-weight": HEADING_WEIGHTS, "rule-weight": RULE_WEIGHTS,
    "name-weight": NAME_WEIGHTS, "name-case": NAME_CASES, "specline": SPECLINES,
    "skills-label": SKILLS_LABELS, "skills-gap": SKILLS_GAPS,
}

# Accent hue bins (degrees, inclusive, mod 360): none in palette's brown band (10-35) nor within 12 degrees of the 40-70
# veto (orange renders brown and ochre olive at the sober dial, so neither is a bin).
HUE_BINS: dict[str, tuple[int, int]] = {
    "red": (350, 364), "green": (100, 150), "teal": (162, 190),
    "blue": (200, 225), "indigo": (232, 255), "violet": (262, 290), "plum": (298, 335),
}

# Body classes a body-face draw may take (the classes a running text is set in).
BODY_CLASSES: tuple[FontClass, ...] = ("text-serif", "classic-serif", "humanist", "grotesque", "geometric")

# What the conservative-market flag forbids (the loud devices), per axis.
CONSERVATIVE_DROP: dict[str, frozenset[str]] = {
    "boundary": frozenset({"band"}),
    "org-style": frozenset({"caps"}),
    "header-style": frozenset({"tinted"}),
    "name-weight": frozenset({"light"}),
}
# ... and the heading classes it forbids (condensed display headings are loud).
CONSERVATIVE_HEADING_DROP: frozenset[FontClass] = frozenset({"condensed-display"})
# Never a heading class: mono is the register of mono-technical / hard-edge, and reads as costume elsewhere.
HEADING_NEVER: frozenset[FontClass] = frozenset({"mono"})
# A boundary that, with a family's own display class, IS that family's signature: drawn together they read as that
# gallery family whatever the base (measured: bar + Caladea headings drew editorial-serif 3/3 on a keyline-corporate base,
# conv10 p1, and on a clause-index base, conv11 p4). When the boundary is drawn, that family's display class is shut.
SIGNATURE_BOUNDARY: dict[str, str] = {"bar": "editorial-serif"}
# A boundary that is ONE family's signature on any base: drawn on another family the gallery judge reads it as that family
# (measured: band on other bases read as color-band, 3/3 FAIL, conv12). Only the owner draws it. (Not "bar": it is
# restricted through the heading class above, and stays drawable elsewhere.)
SIGNATURE_BOUNDARY_OWNER: dict[str, str] = {"band": "color-band"}
# languages-form values prominent enough for a CV where languages are an asset (`--languages-asset`): table and in-skills
# are the quietest forms.
PROMINENT_LANGUAGES_FORMS = ("inline", "lines")
# A class is a candidate (body or heading) only with this many installed faces in its pool: a one-face class would take a
# whole class share for that single face.
MIN_CLASS_FACES = 2

FAMILIES = ("avant-poster", "bold-display", "clause-index", "color-band", "editorial-serif", "engraved-card",
            "gutter-rail", "hard-edge", "humanist-quiet", "keyline-corporate", "margin-index", "mono-technical",
            "quiet-luxury", "swiss-grid")
# gutter-rail's rail wraps title and body and does not delegate to lib section(): no heading axis (boundary) for it.
NO_HEADING_AXES = frozenset({"gutter-rail"})
# Families whose header IS their signature masthead / statusline / monogram: header-style is never drawn for them.
NO_HEADER_AXES = frozenset({"avant-poster", "color-band", "gutter-rail", "hard-edge"})
# Families whose page has a wide left index margin (margin-index: 2.5cm + 12pt of the page margin, section rules in it):
# a date gutter would narrow the body twice (index margin + gutter), and a drawn `margins` would replace the margin the
# rules stand in: neither `date-place` "gutter" nor `margins` is ever drawn for them.
INDEX_MARGIN_FAMILIES = frozenset({"margin-index"})
# Families whose section titles sit in or beside a margin column (margin-index: rules in the index margin; gutter-rail's
# rail): a title centred between two rules would fight that column, so `rule-centered` is never drawn for them.
NO_CENTERED_RULE_FAMILIES = frozenset({"margin-index", "gutter-rail"})
# `margins` values a family's page cannot take: the narrower measure wraps its one-row contact line onto two rows (the
# contact-line gate; measured with the drawn-lines matrix). A draw never offers a value that breaks a gate.
MARGIN_DROP: dict[str, frozenset[str]] = {
    "hard-edge": frozenset({"wide", "asym"}), "gutter-rail": frozenset({"wide"}), "mono-technical": frozenset({"wide", "asym"}),
}
# The families whose header is lib's header-two-row, the only one that takes `contact-layout`.
TWO_ROW_FAMILIES = frozenset({"clause-index", "editorial-serif", "keyline-corporate", "swiss-grid"})

BANNER_PREFIX = "// VARIATION:"
BANNER_RE = re.compile(r"^\s*//\s*VARIATION:\s*(?P<body>.*)$", re.MULTILINE)
GUIDANCE = ("These picks are the direction of the personalisation pass: apply them with the lib.typ calls shown, do not "
            "re-choose them; everything else stays free.")


def normalise(text: str) -> str:
    """NFC, casefold, runs of whitespace collapsed to one space, ends trimmed."""
    t = unicodedata.normalize("NFC", text.casefold())
    return " ".join(t.split())


def class_faces(pool: frozenset[str], cls: FontClass, have: set[str] | None) -> list[str]:
    """The faces of `pool` in class `cls`, sorted. `have` (the names Typst reports): only the installed ones, under the
    name Typst reports ("Newsreader 16pt"); None: none is known, the pool names unverified."""
    names = sorted(n for n in pool if FACE_CLASS.get(n) == cls)
    if have is None:
        return names
    return sorted({got for n in names if (got := installed_face(n, have)) is not None})


def body_class_of(family: str | None) -> FontClass | None:
    """Class of the family's own body face (the first face of its body pool); None without a family."""
    return FACE_CLASS[FONTS[family]["body"][0][0]] if family is not None else None


class _Digest:
    """The 4-byte slots of one candidate's digest (SLOTS order) and the options left after the conservative flag."""

    def __init__(self, seed: str, salt: str, family: str | None, conservative: bool) -> None:
        key = "\0".join((normalise(seed), normalise(salt), family or "")).encode("utf-8")
        d1 = hashlib.sha256(key).digest()
        self.seed12 = d1.hex()[:12]
        self.conservative = conservative
        blocks = [d1]   # every slot takes 4 bytes; sha256 blocks are chained (a fixed count, no open loop) to cover them all
        for n in range(1, math.ceil(4 * len(SLOTS) / 32)):
            blocks.append(hashlib.sha256(blocks[-1] + bytes([n])).digest())
        self.material = b"".join(blocks)

    def take(self, axis: str, left: Sequence[T]) -> T:
        assert left, f"empty draw set for axis {axis}"
        i = SLOTS.index(axis)
        return left[int.from_bytes(self.material[4 * i:4 * i + 4], "big") % len(left)]

    def options(self, axis: str) -> list[str]:
        left = list(OPTIONS[axis])
        if self.conservative:
            left = [o for o in left if o not in CONSERVATIVE_DROP.get(axis, ())]
        return left


def _faces(d: _Digest, family: str | None, have: set[str] | None, boundary: str | None = None) -> dict[str, str]:
    """body-face, then heading-class and heading-face: each a class first, then a face of it among the installed ones.
    The body is drawn BEFORE the heading, whose class must differ from the body's and from the family's own display
    class (builders keep the family's heading class otherwise), and from the display class of the family whose
    signature the drawn `boundary` completes (SIGNATURE_BOUNDARY)."""
    picks: dict[str, str] = {}
    own_body = body_class_of(family)
    body_classes = [c for c in BODY_CLASSES if c != own_body and len(class_faces(BODY_FACES, c, have)) >= MIN_CLASS_FACES]
    body = own_body
    if body_classes:
        drawn_body = d.take("body-class", body_classes)
        body = drawn_body
        picks["body-face"] = d.take("body-face", class_faces(BODY_FACES, drawn_body, have))
    shut = {c for c in (body, display_class(family) if family is not None else None) if c is not None}
    shut |= HEADING_NEVER | (CONSERVATIVE_HEADING_DROP if d.conservative else frozenset())
    if boundary in SIGNATURE_BOUNDARY:
        shut.add(display_class(SIGNATURE_BOUNDARY[boundary]))
    head_classes = [c for c in FONT_CLASSES if c not in shut and len(class_faces(DISPLAY_FACES, c, have)) >= MIN_CLASS_FACES]
    if head_classes:
        head = d.take("heading-class", head_classes)
        picks["heading-class"] = head
        picks["heading-face"] = d.take("heading-face", class_faces(DISPLAY_FACES, head, have))
    return picks


def _style(d: _Digest) -> dict[str, str]:
    """accent-hue (a bin, then a degree in it), entry-order, org-style, entry-sep, bullet and, for a drawn bullet, its ink."""
    hue_bin = d.take("accent-hue", list(HUE_BINS))
    lo, hi = HUE_BINS[hue_bin]
    picks = {"accent-hue": f"{hue_bin}:{d.take('hue-degree', range(lo, hi + 1)) % 360}",
             "entry-order": d.take("entry-order", d.options("entry-order")),
             "org-style": d.take("org-style", d.options("org-style")),
             "entry-sep": d.take("entry-sep", d.options("entry-sep")),
             "bullet": d.take("bullet", d.options("bullet"))}
    if picks["bullet"] != SILENT["bullet"]:
        picks["bullet-ink"] = d.take("bullet-ink", d.options("bullet-ink"))
    return picks


def _hand_written(d: _Digest, family: str | None, picks: dict[str, str]) -> dict[str, str]:
    """The axes whose values the builder copies by hand (no lib primitive): date-style, heading-weight, rule-weight (only
    with a rule-drawing boundary), the header composition (never for NO_HEADER_AXES families) and the skills labels (by
    skills-form). `picks` holds the accent-role, boundary and skills-form already drawn."""
    out: dict[str, str] = {}
    dates = ["bold-accent"] if picks["accent-role"] == "name-dates" else d.options("date-style")
    out["date-style"] = d.take("date-style", dates)
    if family not in NO_HEADING_AXES:
        out["heading-weight"] = d.take("heading-weight", d.options("heading-weight"))
        if picks.get("boundary") in RULE_BOUNDARIES:
            out["rule-weight"] = d.take("rule-weight", d.options("rule-weight"))
    if family not in NO_HEADER_AXES:
        out["name-weight"] = d.take("name-weight", d.options("name-weight"))
        out["name-case"] = d.take("name-case", d.options("name-case"))
        if family in SPECLINE_FAMILIES:
            out["specline"] = d.take("specline", d.options("specline"))
    form = picks["skills-form"]
    if form in SKILLS_LABEL_FORMS:
        out["skills-label"] = d.take("skills-label", d.options("skills-label"))
    if form in SKILLS_GAP_FORMS:
        out["skills-gap"] = d.take("skills-gap", d.options("skills-gap"))
    return out


def draw(seed: str, salt: str = "", family: str | None = None, conservative: bool = False,  # noqa: PLR0913 - one flag per CLI option of vary
         have: set[str] | None = None, languages_asset: bool = False) -> dict[str, str]:
    """{"v", "seed" (12 hex), then one pick per drawn axis} (axes at lib's silent default are absent). `have` = family
    names installed locally (None: none known). The body and heading faces are drawn by class, then among the installed
    faces of it, so never one that is not installed; with none installed the axis is absent. A boundary owned by another
    family (SIGNATURE_BOUNDARY_OWNER) is never drawn; `languages_asset` limits languages-form to PROMINENT_LANGUAGES_FORMS."""
    if family is not None and family not in FAMILIES:
        raise ValueError(f"unknown family: {family}")
    d = _Digest(seed, salt, family, conservative)
    take, options = d.take, d.options
    picks: dict[str, str] = {}
    picks["accent-role"] = take("accent-role", options("accent-role"))
    if family not in NO_HEADING_AXES:
        picks["boundary"] = take("boundary", [o for o in options("boundary") if SIGNATURE_BOUNDARY_OWNER.get(o, family) == family
                                              and (o != "rule-centered" or family not in NO_CENTERED_RULE_FAMILIES)
                                              for _ in range(BOUNDARY_WEIGHT[o])])
    picks["meta-style"] = take("meta-style", options("meta-style"))
    forms = [o for o in options("languages-form") if not languages_asset or o in PROMINENT_LANGUAGES_FORMS]
    picks["languages-form"] = take("languages-form", forms)
    picks["skills-form"] = take("skills-form", options("skills-form"))
    picks |= _faces(d, family, have, picks.get("boundary")) | _style(d)
    picks["contact-style"] = take("contact-style", options("contact-style"))
    if family in TWO_ROW_FAMILIES:
        picks["contact-layout"] = take("contact-layout", options("contact-layout"))
    if family not in NO_HEADER_AXES:
        hstyles = [o for o in options("header-style")
                   if o != "centered" or family not in (TWO_ROW_FAMILIES | INDEX_MARGIN_FAMILIES)]
        picks["header-style"] = take("header-style", hstyles)
    margins = [o for o in options("margins") if family not in INDEX_MARGIN_FAMILIES and o not in MARGIN_DROP.get(family or "", ())]
    if margins:
        picks["margins"] = take("margins", margins)
    picks |= _hand_written(d, family, picks)
    places = [o for o in options("date-place") if o != "gutter" or family not in INDEX_MARGIN_FAMILIES]
    picks["date-place"] = take("date-place", places)
    out: dict[str, str] = {"v": str(VERSION), "seed": d.seed12}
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
    `<vitae-axis>` metadata (the face, class and hue axes have none). Spaces in face names become `_`."""
    axes = drawn_axes(picks)
    return BANNER_PREFIX + " " + " ".join(f"{k}={v.replace(' ', '_')}"
                                          for k, v in (("v", picks["v"]), ("seed", picks["seed"]), *axes.items()))


def parse_banner(src: str) -> dict[str, str] | None:
    """The picks of the `// VARIATION:` banner (anywhere in `src`, conventionally line 2 under the `// vitae` header),
    or None when there is none. v2 to v5 banners carry `v=`; a banner without `v` is v1 and reports `v` = "1"."""
    m = BANNER_RE.search(src)
    if m is None:
        return None
    picks = dict(p.split("=", 1) for p in m.group("body").split() if "=" in p)
    picks.setdefault("v", "1")
    for k in ("display", "body", "heading-face", "body-face"):
        if k in picks:
            picks[k] = picks[k].replace("_", " ")
    return picks


def build_parser() -> Parser:
    ap = Parser(description="Draw the direction of the personalisation pass for one candidate (deterministic).")
    ap.add_argument("--seed", required=True, help="the candidate's full name")
    ap.add_argument("--salt", default="", help="changes every pick (a second look for the same name)")
    ap.add_argument("--family", help="the chosen family: its own heading and body classes are never drawn, gutter-rail gets no heading axis")
    ap.add_argument("--conservative", action="store_true", help="regulated / traditional market: no band boundary, no caps employer line, no condensed heading")
    ap.add_argument("--date", action="append", default=[], metavar="TEXT",
                    help="a date string of the CV (repeatable): sizes the date gutter so no word overflows it "
                         "(absent: a 12-character longest word is assumed)")
    ap.add_argument("--no-languages", action="store_true",
                    help="the CV has no Languages section (monolingual home-market CV): omit languages-form from the draw")
    ap.add_argument("--languages-asset", action="store_true",
                    help="languages are an asset of this CV (the posting asks for them, or hospitality, translation, tourism, "
                         "international roles): languages-form is drawn among the prominent forms only (inline, lines)")
    ap.add_argument("--json", action="store_true", help="print JSON (picks and snippets) instead of text")
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_intermixed_args(argv)
    try:
        have = fonts_available()
        picks = draw(args.seed, args.salt, args.family, args.conservative, have, args.languages_asset)
        if args.no_languages:
            picks.pop("languages-form", None)
    except ValueError as e:
        print(f"vary: {e}", file=sys.stderr)
        raise SystemExit(2) from e
    snips = snippets(picks, args.family, args.date, have=have)
    if args.json:
        print(json.dumps(picks | {"snippets": snips, "guidance": GUIDANCE}, ensure_ascii=False))
        return
    print(banner(picks))
    for axis, code in snips.items():
        print(f"{axis}={picks[axis]}: {code}")
    print(GUIDANCE)
