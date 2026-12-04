# AGENT: do not read this file — run it. Its printed output is the instruction.
# Usage: python3 scripts/pick_design.py --name "<candidate>" --field <field> --market <market> --init <cv folder>
# (Reading it wastes context: a small model read a sibling script 3 times and never wrote the CV.)
"""Pick the design family and its secondary parameters for one candidate.

Deterministic: the same candidate always gets the same look, so the 1-page,
2-page and translated versions of one CV never drift apart. Nothing random,
nothing to remember between sessions.

Usage:
    python3 scripts/pick_design.py --name "Firstname Lastname" \
        --field software --market north-america \
        [--career early|mid|senior] [--photo] [--conservative] \
        [--audacity sober|expressive|bold] [--creative] [--offline] [--band] \
        [--emit-typ] [--init <cv folder> [--force]]
    python3 scripts/pick_design.py --list        # families, registers, gamuts

    --career        early (DEFAULT) → the pool leans MODERN. mid → modern +
                    neutral. senior → neutral + classic. Derive it from the
                    fact sheet: years of experience, whether this is a first
                    job, the seniority of the titles. NEVER from age or any
                    demographic datum — the skill does not ask for age and
                    does not infer from it.
    --field         also weights the pool through DOMAIN_REGISTER below:
                    creative fields lean expressive, conservative fields lean
                    sober. An unknown field leaves the pool full.
    --photo         the market/employer expects a photo in the header (keeps
                    only families whose header has a right-hand slot).
    --conservative  regulated / traditional target market — drops the loud
                    families and caps the audacity dial at sober.
    --audacity      colour dial, see scripts/gen_palette.py. Default sober.
                    Raise it ONLY on the explicit request of the candidate or
                    user, never by inference. A conservative target market caps
                    it back down; a market never raises it.
    --creative      unlock the `creative` register (avant-poster, gutter-rail,
                    hard-edge).
                    Those families are NEVER in the default pool: they need
                    either a --field whose DOMAIN_REGISTER is creative, or this
                    flag, i.e. an explicit request from the candidate or user —
                    never an inference. --conservative drops them regardless.
                    gutter-rail carries a SECOND lock: its ruled gutter is a
                    code gutter, so it also needs a TECHNICAL --field
                    (GUTTER_RAIL_DOMAIN below). The creative unlock alone never
                    draws it for a non-technical trade.
    --band          OPT-IN, never by default or by inference: a solid text-free
                    accent strip (8mm) down the left page edge, in the page
                    background (it never enters the text flow). Eligible: the
                    sober families with free margins; color-band, margin-index
                    and the creative families ignore it with a notice. It never
                    changes the draw.
    --offline       sandbox with no network to fetch missing fonts: filter the
                    eligible pool to families that already have at least one
                    locally installed face in every font role (display, body,
                    and mono where declared).
    --init FOLDER   the ONE-COMMAND start: prints the report, then writes
                    FOLDER/lib.typ + icons.typ (byte copies) and FOLDER/cv.typ
                    (the drawn family's worked file with the drawn palette,
                    fonts, leading, mark kit substituted). Refuses to overwrite
                    an existing cv.typ unless --force. Its printed next steps
                    are the instruction: scripts are run, never read.
    --emit-typ      print a ready-to-paste Typst PREAMBLE for the drawn recipe
                    (tokens, fonts, page/text/par) — never the devices: the
                    heading device, skills block, accent roles and header
                    composition stay in references/design/families/<name>.md, because they ARE
                    the recipe and the whole anti-clone system.

Fourteen families, and every profile draws from at least MIN_POOL = 5 of them
(so two candidates of the same profile collide at worst 1 time in 5).
Secondary parameters, drawn from the same hash: accent (plus its paired duotone
hue B where the family has one), list marker, section-label variant, the
family's own VARIANT where it declares one, and the font pair from the family's
own typographic pool. FONTS below is the single
source of truth for typography — references/design/draw-rules.md describes the registers and the
vetting checklist and does NOT repeat the lists (a second list drifts).

The recipes themselves (heading device, skills block, accent role, icons,
verified leading/spacing) live in references/design/families/<name>.md. This
script only decides WHICH one; that file says how to build it.

Only name+field enter the hash: the same person keeps their look when the CV
is retargeted, unless a flag changes which families are eligible.

The draw is deterministic: same name+field, same family, until the roster or
the pool sizes change (a family reshuffle then is accepted, not a regression).
"""
from __future__ import annotations

import argparse
import re
import sys

from vitae.core import proc
from vitae.core.cliargs import Parser
from vitae.design.args import add_audacity_arg
from vitae.design.emit import emit_typ
from vitae.design.init import init_folder
from vitae.design.pick import PickRequest, pick
from vitae.design.report import report
from vitae.design.tables import CAREER, FAMILIES, FONTS, band_ok, is_audacity


def _lang(value: str) -> str:
    if not re.fullmatch(r"[a-z]{2,3}", value):
        raise argparse.ArgumentTypeError(
            f"must be a lowercase ISO 639 language code (2-3 letters) like fr, en, de (got {value!r})")
    return value


def _region(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z]{2}", value):
        raise argparse.ArgumentTypeError(f"must be two letters like CA (got {value!r})")
    return value.lower()


def main() -> None:
    """Entry point: a tool timeout (typst fonts) is `FAIL  ...` exit 1, never an \"unverified\" draw."""
    proc.guarded(_main)


def build_parser() -> Parser:
    ap = Parser(add_help=True, description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--name", help="the candidate's name (seeds the draw)")
    ap.add_argument("--field", help="the candidate's field or job family")
    ap.add_argument("--market", default="unspecified", help="the target market (default unspecified)")
    ap.add_argument("--career", default="early", choices=sorted(CAREER), help="career stage (default early)")
    add_audacity_arg(ap)
    ap.add_argument("--photo", action="store_true", help="the CV carries a photo: only photo-capable families")
    ap.add_argument("--conservative", action="store_true", help="regulated / traditional market: only conservative families")
    ap.add_argument("--creative", action="store_true",
                    help="unlock the creative-register families (explicit "
                         "request only — never inferred)")
    ap.add_argument("--band", action="store_true",
                    help="opt-in: a text-free accent band (8mm, the family's "
                         "accent) down the left page edge, drawn in the page "
                         "background. Ignored with a notice for families that "
                         "have their own band/rail/margin furniture or are "
                         "creative. Never part of the draw")
    ap.add_argument("--emit-typ", action="store_true",
                    help="print a paste-ready Typst preamble for the recipe")
    ap.add_argument("--init", metavar="FOLDER",
                    help="write a compiling starting point into FOLDER: "
                         "lib.typ + icons.typ (byte copies) and cv.typ = the "
                         "drawn family's worked file with the drawn recipe's "
                         "palette/fonts/leading substituted")
    ap.add_argument("--force", action="store_true",
                    help="with --init: overwrite an existing cv.typ")
    ap.add_argument("--list", action="store_true", help="list every family and exit")
    ap.add_argument("--offline", action="store_true",
                    help="restrict the eligible pool to families whose font "
                         "roles all have at least one locally installed face")
    ap.add_argument("--no-font-check", action="store_true",
                    help="skip the local `typst fonts` availability check")
    ap.add_argument("--lang", default="en", metavar="CODE", type=_lang,
                    help="language of the CV, ISO 639 code (fr, en, de, fil...) — "
                         "emitted as Typst `lang:` (default en)")
    ap.add_argument("--region", metavar="CC", type=_region,
                    help="optional ISO 3166-1 alpha-2 region (CA, CH...) — "
                         "emitted as Typst `region:` only when given")
    return ap


def _main() -> None:
    ap = build_parser()
    a = ap.parse_intermixed_args()
    if a.list:
        for f in sorted(FAMILIES):
            d = FAMILIES[f]
            print("{:<18} {:<8} photo={!s:<5} cons={!s:<5} duotone={!s:<5} spec={!s:<5} "
                  "icons={}".format(f, d["register"], d["photo_ok"], d["conservative_ok"],
                                    "accents2" in d, d["spec"], d["icons"]))
            print("{:>18}   gabarit margin ({}), body {}, fill {}%".format(
                "", d["page"]["margin"], d["page"]["body"], d["page"]["fill"]))
            print("{:>18}   order   {}".format("", " → ".join(d["order"])))
            print("{:>18}   accents {}".format("", " ".join(d["accents"])))
            if "accents2" in d:
                print("{:>18}   hue B   {}  (paired by index)".format("", " ".join(d["accents2"])))
            print("{:>18}   labels  {}".format("", d["labels"]))
            print("{:>18}   type    {}".format("", FONTS[f]["register"]))
            for role, pool in (("display", FONTS[f]["display"]), ("mono", FONTS[f].get("mono")),
                               ("body", FONTS[f]["body"])):
                if pool is not None:
                    print("{:>18}   {:<8}{}".format("", role, ", ".join(
                        "{} [{}]".format(*nv) for nv in pool)))
    elif a.name and a.field:
        audacity: str = a.audacity
        if not is_audacity(audacity):
            ap.error(f"invalid --audacity {audacity!r}")
        p = pick(PickRequest(name=a.name, field=a.field, career=a.career, photo=a.photo,
                             conservative=a.conservative, audacity=audacity,
                             check_fonts=not a.no_font_check, creative=a.creative,
                             offline=a.offline))
        band = a.band
        if band and not band_ok(p.family):
            band = False
            sys.stderr.write(f"note: --band ignored: {p.family} has its own band/rail/"
                             "margin furniture or is creative-register\n")
        if a.init:
            print(report(p, a.market))
            print()
            init_folder(p, a.init, a.force, a.lang, a.region, band)
        else:
            print(emit_typ(p, a.market, a.lang, a.region, band) if a.emit_typ
                  else report(p, a.market))
    else:
        sys.exit(__doc__)
