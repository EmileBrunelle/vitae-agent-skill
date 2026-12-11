"""The Typst a vary v4 pick turns into: one lib.typ call per drawn axis (never code copied from another family), so every
pick goes through lib's own `entry`, `section`, `list-marker`, `skills`, `languages`, `page-frame` and verify measures it.

`lib_code` is the code alone (compiled by the tests); `snippets` adds where to put each line."""
from __future__ import annotations

import math
import re
from collections.abc import Sequence

from vitae.design.font_classes import FACE_CLASS
from vitae.design.fonts import installed_face
from vitae.design.tables import FONTS, MARGIN_FILL
from vitae.palette import DUOTONE

DISPLAY_FACES = frozenset(n for pool in FONTS.values() for n, _ in pool["display"])
BODY_FACES = frozenset(n for pool in FONTS.values() for n, _ in pool["body"])

RULE_PT: dict[str, str] = {"hairline": "0.4pt", "medium": "0.9pt", "heavy": "1.6pt"}
SKILLS_GAP_EM: dict[str, str] = {"tight": "0.18em", "open": "0.4em"}
# date-style -> (weight, style, ink) of `set-date-style(..)`: "muted" = lib's muted grey, "body" = the body / role ink,
# "accent" = the accent colour (hue B on a duotone family).
DATE_STYLE_PARTS: dict[str, tuple[str, str, str]] = {
    "bold-muted": ("bold", "normal", "muted"), "regular-muted": ("regular", "normal", "muted"),
    "regular-body": ("regular", "normal", "body"), "bold-accent": ("bold", "normal", "accent"),
    "italic-muted": ("regular", "italic", "muted"),
}
# specline -> (weight, ink) of the `specline(items, st: ..)` style; none draws no line.
SPECLINE_PARTS: dict[str, tuple[str, str]] = {"accent": ("bold", "accent"), "muted": ("regular", "muted"),
                                              "plain": ("regular", "body")}

# Axes whose snippet is a plain `#let` the builder uses by hand (no lib primitive): labelled `hand-written`, not `lib.typ`.
HAND_LETS = frozenset({"heading-weight", "rule-weight", "name-weight", "name-case", "specline"})

# Faces of the same class listed behind a drawn face (the family file's own tuple is replaced), at most this many.
MATES = 2

# date gutter sizing (entry(date-place: "gutter")): the date text is set at about 9 pt bold; a bold glyph is about
# 0.62 em wide on average and the widest words ("September", "septiembre") are mostly wide letters, so a word of n
# characters needs 0.62 * 9 * n pt; the gutter adds a small right/left breathing room. A date wraps BETWEEN words, never
# inside one, so the longest WORD sets the width.
DATE_PT = 9.0
GLYPH_EM = 0.62
GUTTER_PAD_PT = 6.0
GUTTER_MIN_CM = 2.6    # lib's own gutter-width default
GUTTER_MAX_CM = 5.0
ASSUMED_LONGEST_WORD = 12   # no CV text given: "aujourd'hui" is 11, "septiembre" 10; one more of margin
PT_PER_CM = 72.0 / 2.54


def longest_word(dates: Sequence[str]) -> int:
    """Characters in the longest whitespace-separated word of the date strings (0 for none)."""
    return max((len(w) for d in dates for w in d.split()), default=0)


def gutter_width_cm(dates: Sequence[str]) -> float:
    """The `gutter-width` (cm, to 0.1) that holds the longest word of `dates` on one line, within [2.6, 5.0]. No date
    word given: sized for ASSUMED_LONGEST_WORD characters."""
    n = longest_word(dates) or ASSUMED_LONGEST_WORD
    cm = (n * GLYPH_EM * DATE_PT + GUTTER_PAD_PT) / PT_PER_CM
    return min(GUTTER_MAX_CM, max(GUTTER_MIN_CM, math.ceil(cm * 10) / 10))


def _blocks(picks: dict[str, str]) -> dict[str, str]:
    """skills-form and languages-form: the body blocks (in-skills folds the languages into the skills call)."""
    out: dict[str, str] = {}
    folded = picks.get("languages-form") == "in-skills"
    if "languages-form" in picks:
        out["languages-form"] = ("// languages-form=in-skills: the languages ride in the skills block (skills-form)"
                                 if folded else f'#languages(pairs, form: "{picks["languages-form"]}")')
    if "skills-form" in picks:
        groups = '(..groups, languages(pairs, form: "in-skills", label: "Languages"))' if folded else "groups"
        extra = ""
        if "skills-label" in picks:
            extra += f', label-style: "{picks["skills-label"]}"'
            if picks["skills-label"] == "accent":   # lib panics on label-style accent without an accent
                extra += ", accent: accent"
        if "skills-gap" in picks:
            extra += f', label-gap: {SKILLS_GAP_EM[picks["skills-gap"]]}'
        out["skills-form"] = f'#skills({groups}, form: "{picks["skills-form"]}"{extra})'
    return out


def _page(picks: dict[str, str]) -> dict[str, str]:
    """layout and margins: page-frame reports both when a layout was drawn, else `margins-axis` reports the margins."""
    out: dict[str, str] = {}
    framed = "layout" in picks
    if framed:
        margins = f', margins: "{picks["margins"]}"' if "margins" in picks else ""
        out["layout"] = f'#page-frame(layout: "{picks["layout"]}", head: head, side: side, main: main{margins})'
    if "margins" in picks:
        kind = picks["margins"]
        out["margins"] = (f'#set page(margin: page-margins("{kind}"))' if framed
                          else f'#set page(margin: page-margins("{kind}")); #margins-axis("{kind}")')
    return out


def _chain(face: str, pool: frozenset[str], family_tuple: str, have: set[str] | None) -> str:
    """The Typst tuple: the drawn face, up to MATES installed faces of its class from the SAME pool (body faces for a
    body face, display faces for a heading face: never a display-only cut in a body chain), then the family's own tuple
    (`..bodyf` / `..dispf`) so its script-coverage faces (Cyrillic, Greek, Vietnamese) stay behind. Without the installed
    set there are no mates."""
    base = re.sub(r" \d+pt$", "", face)   # the optical-size name Typst reports ("Newsreader 16pt")
    cls = FACE_CLASS.get(base)
    mates: list[str] = []
    if have is not None and cls is not None:
        mates = sorted({got for m in pool if m != base and FACE_CLASS.get(m) == cls
                        and (got := installed_face(m, have)) is not None})[:MATES]
    return "(" + ", ".join(f'"{f}"' for f in (face, *mates)) + f", ..{family_tuple})"


def _style_code(picks: dict[str, str], family: str | None, have: set[str] | None) -> dict[str, str]:
    """The lines of the v4 axes that are Typst: heading-face, body-face, entry-order, org-style, bullet (with its ink)."""
    out: dict[str, str] = {}
    if "heading-face" in picks:
        out["heading-face"] = f'#let dispf = {_chain(picks["heading-face"], DISPLAY_FACES, "dispf", have)}'
    if "body-face" in picks:
        out["body-face"] = f'#let bodyf = {_chain(picks["body-face"], BODY_FACES, "bodyf", have)}'
    if "entry-order" in picks:
        out["entry-order"] = f'#set-entry-order("{picks["entry-order"]}")'
    if "org-style" in picks:
        out["org-style"] = f'#set-org-style("{picks["org-style"]}")'
    if "entry-sep" in picks:
        out["entry-sep"] = f'#set-entry-sep("{picks["entry-sep"]}")'
    if "header-style" in picks:
        hs = picks["header-style"]
        acc = "" if hs in ("plain", "centered") else ", accent: accent"
        out["header-style"] = f'#header-frame(style: "{hs}"{acc})[...]'
    if picks.get("bullet", "family") != "family":   # family: the family's own marker, nothing to apply
        ink = picks.get("bullet-ink", "accent")
        hue = "accent2" if family in DUOTONE else "accent"   # a duotone family's markers belong to hue B
        out["bullet"] = f'#show: set-bullet.with("{picks["bullet"]}", ink: "{ink}"' + (f", accent: {hue})" if ink == "accent" else ")")
    return out


def _ink(ink: str) -> str:
    """The Typst fill of a hand-written style: the accent, lib's muted grey, or none."""
    if ink == "accent":
        return ", fill: accent"
    return ", fill: luma(110)" if ink == "muted" else ""


def _date_style_code(style: str, family: str | None) -> str:
    """`set-date-style(..)` for a date-style pick: the accent ink is the colour itself (hue B on a duotone family), so it
    holds whether or not an accent role carries one."""
    weight, kind, ink = DATE_STYLE_PARTS[style]
    shown = ("accent2" if family in DUOTONE else "accent") if ink == "accent" else f'"{ink}"'
    return f'#set-date-style(weight: "{weight}", style: "{kind}", ink: {shown})'


def _hand_code(picks: dict[str, str], family: str | None) -> dict[str, str]:
    """The `#let` lines of the axes the builder copies by hand (no lib primitive reports them)."""
    out: dict[str, str] = {}
    if "heading-weight" in picks:
        out["heading-weight"] = f'#let heading-weight = "{picks["heading-weight"]}"'
    if "rule-weight" in picks:
        out["rule-weight"] = f'#let rule-weight = {RULE_PT[picks["rule-weight"]]}'
    if "name-weight" in picks:
        out["name-weight"] = f'#let name-weight = "{picks["name-weight"]}"'
    if "name-case" in picks:
        out["name-case"] = f'#let name-case(it) = {"upper(it)" if picks["name-case"] == "caps" else "it"}'
    if "specline" in picks:
        if picks["specline"] == "none":
            out["specline"] = "// specline=none: no keyword line under the name"
        else:
            weight, ink = SPECLINE_PARTS[picks["specline"]]
            out["specline"] = f'#let specline-st = it => text(weight: "{weight}"{_ink(ink)}, it)'
    return out


def lib_code(picks: dict[str, str], family: str | None = None, dates: Sequence[str] = (),
             have: set[str] | None = None) -> dict[str, str]:
    """axis -> the Typst line that applies its pick, for every drawn axis of `picks`. On a duotone family the dates (and
    markers) belong to hue B: the `name-dates` accent role takes `accent2`, every other role `accent`."""
    out: dict[str, str] = {}
    if "accent-role" in picks:
        role = picks["accent-role"]
        hue = "accent2" if family in DUOTONE and role == "name-dates" else "accent"
        out["accent-role"] = f'#set-accent-role("{role}", accent: {hue})'
    if "boundary" in picks:
        out["boundary"] = f'#set-boundary("{picks["boundary"]}")'
    if "meta-style" in picks:
        out["meta-style"] = f'#set-meta-style("{picks["meta-style"]}")'
    out |= _style_code(picks, family, have)
    if "contact-style" in picks:
        out["contact-style"] = f'#set-contact-style("{picks["contact-style"]}")'
    if "contact-layout" in picks:
        out["contact-layout"] = f'header-two-row(name, title, contact, contact-layout: "{picks["contact-layout"]}")'
    if "date-place" in picks:
        place = picks["date-place"]
        out["date-place"] = (f'#set-date-place("gutter"); #set-gutter-width({gutter_width_cm(dates):.1f}cm)'
                             if place == "gutter" else f'#set-date-place("{place}")')
    if "date-style" in picks:
        out["date-style"] = _date_style_code(picks["date-style"], family)
    return out | _hand_code(picks, family) | _blocks(picks) | _page(picks)


_WHERE = {
    "accent-role": "once, after the palette lets (the role also recolours the family's own date-st / stroke / title-st)",
    "boundary": "once, after the lib import, before the first section (also replaces the family's own heading device)",
    "meta-style": "once, after the lib import (also restyles the family's own org-st / note-st)",
    "languages-form": "in the body, in place of the family's languages block (`pairs` = (language, level) pairs)",
    "skills-form": "in the body, in place of the family's skills rows (`groups` = (label, items) pairs)",
    "heading-face": "right after the family's own `#let dispf`, which it extends (drawn face, same-class fallbacks, then the "
                    "family's own chain: its script-coverage faces stay)",
    "body-face": "right after the family's own `#let bodyf`, before the `#set text(font: bodyf, ..)`; it extends the family's "
                 "chain (coverage faces stay); a family that aliases `dispf = bodyf` keeps the alias unless heading-face says otherwise",
    "entry-order": "once, after the lib import (the family's own `entry(..)` calls follow it)",
    "org-style": "once, after the lib import (wraps the family's org-st: weight and size stay)",
    "entry-sep": "once, after the lib import (separator inside entry(), employer(), languages(lines) and text contact-sep)",
    "header-style": "wrap the header block in place of the family's outer header `#block(..)[..]` (do not add an extra top bar or rule)",
    "bullet": "a top-level show rule AFTER the family's own `#set list(marker: ..)`, before the body (list indent and spacing stay)",
    "accent-hue": "the palette call with `--hue` (replaces the drawn hue A; saturation and lightness stay drawn); not Typst",
    "contact-style": "once, after the imports, before the header",
    "contact-layout": "the family's header call (header-two-row); `contact` must be an ARRAY of `contact(..)` items",
    "layout": "the body: `head`, `side` (skills, languages, contact) and `main` (experience, education) as content",
    "margins": "after the family's `#set page`",
    "date-place": "once, after the lib import",
    "date-style": "once, after the lib import: lib lays the weight / style / ink over the family's own date-st (font and size "
                  "stay) and over an accent role's date colour; with accent-role name-dates only bold-accent is drawn",
    "heading-weight": "after the lib import; set `weight: heading-weight` in the family's own title-st (face and size stay)",
    "rule-weight": "after the lib import; the thickness of the section rule: `stroke: rule-weight + <the rule colour>` "
                   "(only drawn with a rule-inline / rule-baseline / rule-centered / rule-above boundary)",
    "name-weight": "after the lib import; `weight: name-weight` on the name in the header (replaces its weight)",
    "name-case": "after the lib import; set the name in the header as `name-case(name)`",
    "specline": "the keyword line under the name: `specline(items, st: specline-st)` (lib.typ specline; none: omit the line)",
}


def hue_degrees(pick: str) -> int:
    """The degree of an `accent-hue` pick (`teal:182`)."""
    return int(pick.rsplit(":", 1)[1])


def snippets(picks: dict[str, str], family: str | None = None, dates: Sequence[str] = (),
             no_dates_note: str = " (assumed: no --date given)", have: set[str] | None = None) -> dict[str, str]:
    """Where and how to apply each drawn axis, one line per axis: the exact Typst, then where it goes. `no_dates_note`
    follows the gutter size when `dates` is empty (the caller says why the size is a default)."""
    code = lib_code(picks, family, dates, have)
    out = {axis: f"{c}   // {'hand-written' if axis in HAND_LETS else 'lib.typ'}; {_WHERE[axis]}" for axis, c in code.items()}
    if "accent-hue" in picks:
        fam = f" --family {family}" if family else " --family <family>"
        out["accent-hue"] = (f'gen_palette.py{fam} --seed "<candidate full name>" --hue {hue_degrees(picks["accent-hue"])} '
                             f'--audacity <same value as pick_design.py> '
                             f'--typst   // {picks["accent-hue"].split(":")[0]} hue A: {_WHERE["accent-hue"]}')
    if "date-place" in out and picks["date-place"] == "gutter":
        out["date-place"] += (f"; gutter-width sized for a {longest_word(dates) or ASSUMED_LONGEST_WORD}-character "
                              f"longest date word{'' if dates else no_dates_note}")
    if "margins" in out and picks["margins"] in MARGIN_FILL and picks["margins"] != "narrow":
        lo, hi = MARGIN_FILL[picks["margins"]]
        out["margins"] += f" (bottom margin adjusts verify fill target to {lo}-{hi}%)"
    return out
