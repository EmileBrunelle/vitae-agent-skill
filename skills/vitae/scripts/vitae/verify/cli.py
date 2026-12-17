# CLI module behind scripts/verify.py. Run the script rather than reading this file to save context.
# Usage: python3 scripts/verify.py <cv.typ> PAGES [FILL_MIN FILL_MAX]
#        python3 scripts/verify.py --tune <cv.typ> PAGES FILL_MIN FILL_MAX
"""One-command gate for the MECHANICAL subset of SKILL.md step 6 (any platform with Python 3: Linux, macOS,
Windows). Exits non-zero if any check fails. Left to do by hand: the visual PNG inspection, recomputing the
accent's contrast, the date-order check, and re-diffing bullets against the fact sheet.

Usage:
    verify.py cv.typ EXPECTED_PAGES [FILL_MIN FILL_MAX] [--facts facts.md] [--allow-placeholders] [--rebuild]
    verify.py --all DIR [--allow-placeholders] [--rebuild]
    verify.py --tune cv.typ PAGES FILL_MIN FILL_MAX [LEADING_LO LEADING_HI] [--allow-placeholders]
    verify.py --doctor

    e.g. verify.py cv.typ 1 94 96
         verify.py --tune cv.typ 1 94 96

--gates (the new gates alone on a compiled PDF), --render (one PNG per page) and --text (the text the gates read)
are agent-facing helpers. `build_parser` is the one argparse parser of every mode (`verify.py -h` prints it); a usage error,
an unknown argument or an option that does not apply to the mode is exit 2, never 1 (which means "the gate failed").

Gate order for one CV (`check_cv`; every line is printed as OK, WARN, FAIL or INFO, and the exit code is 1 if any
was a FAIL): dependency preflight, lib.typ integrity, compile, page count, then per rendered page the fill, the
text-clip gate and the whitespace structure; template-default markers; the checks on the extracted text (spaced
capitals, orphaned dates, no section split across a page break, --facts coverage of years and numbers,
bullet characters, template placeholders left in the text); last, the gates that need `typst query` (hidden text, font fallback,
group proximity, date adjacency, forced line breaks and `~`, duplicate names).
When all of those pass, the step-7 review record (`review.md` beside the CV, vitae/verify/review_record.py) is checked; the
--allow-placeholders runs of the shipped templates, --gates and --rebuild skip it. --rebuild is for the candidate's own
rebuild.py after re-tailoring the .typ (the edit makes the record stale); it says so on the verdict line, and the agent's
final verify never uses it.

Design principle (scope): the scripts know no language and no country. They make only objective checks: what a PDF, a
Typst render, a number or a declared value says on its own. No word list is kept, none is extended, and a check that
needed one is removed. What a script cannot know comes from an explicit declaration by the user or the model (a TOML
key, a tagged mark in cv.typ) or is left to the model (references/steps/6-verify.md). So there is no INFO or WARN that
talks about a language: a script never guesses one, and never FAILs because of one.

The helpers live in sibling modules under vitae/verify/ and vitae/core/, imported by name where they are used.

--all checks EVERY deliverable in a directory instead of the one file just edited. This exists because of a real
regression: a padding tweak was verified on the 2-page CV while it silently pushed the 1-page CV onto two pages
("T'as fait ça en voulant modifier le padding"). The deliverables share lib.typ, so touching it invalidates the
whole family, not the file in hand.

Each .typ declares its own expectations in a header comment, so there is no manifest to keep in sync with the files:

    // vitae: pages=1 fill=94-96

A file without that line is still checked: its page count comes from its name (`[-_]2p`, `[-_]2page(s)`,
optionally with a space, e.g. `_2p`, `-2page`, `-2pages`, is two pages; anything else is one) and its fill is
reported instead of gated. Not one .typ in this repo carries the header, so demanding it made `--all` return 30
UNCHECKED and exit 1 on its own corpus.

--tune runs the page-fill loop BY BISECTION instead of by hand: it moves the `#set par(leading:, spacing:)`
declaration (keeping the family's own delta between the two) to the largest rhythm that still holds the expected
page count, writes the winning values into the file, and reports whether the resulting fill lands in the target. It
replaces the compile-measure-adjust loop an agent would otherwise run a dozen times per family. On an UNDER-full page it first grows the body size, only inside the family's declared range (recipe + 0.5pt, at most
11pt). It tunes NOTHING else: the section gap, the margins and the other type sizes are recipe decisions. When no value in range reaches the
target, it says so rather than inventing one: that is the anti-filler clause (SKILL.md rule 5), and the fix is the
section gap, real content, or a different page count. But check the RANGE first: the default search is 0.80-1.30x
the current leading, and a font swap can need a bigger move than that. Pass LEADING_LO/LEADING_HI and re-run before
you touch a device: one family's second font pair looked unreachable, got its section gap cut by 6pt to compensate,
and landed with its boundary sitting exactly on the separation floor; a wider search range was the real fix.

--doctor runs only the dependency preflight (no cv.typ required), exit 0 if everything needed is present (a pip-only
fallback is printed as DEGRADED, with the skipped checks and install routes, and still exits 0 because compiling and
page counting work), 1 otherwise. It replaces the old check_env.sh / check_env.ps1 doctors.

Exit codes: 0 PASS, 1 FAIL (or missing dependency with no fallback), 2 usage error.

Prefers native tools (typst CLI, poppler pdfinfo/pdftotext) but falls back automatically to their Python
equivalents when only those are installed: the `typst` Python package (compiles via its API, no CLI needed),
`pypdfium2` (text, word boxes, raster) and `pypdf` (page count and indicative-only text extraction; see
references/ats.md for the caveat). There is no functional --install flag: that meant fetching a binary over HTTPS
with no checksum verification; the install commands are printed instead and the user chooses.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import NoReturn

from vitae.core import limits, proc, profiling
from vitae.core.base import FOOTER_GATE, HIDDEN_PPI, DetailRow
from vitae.core.cliargs import Parser
from vitae.core.env import pdf_backend, preflight
from vitae.verify.cv import ALLOW_REFUSED, PageTarget, check_all, check_cv, placeholders_allowed, refuse_academic
from vitae.verify.docx import DOCX_GATES_NOTE, docx_gates, read_docx
from vitae.verify.docx_xml import DocxError
from vitae.verify.foreign import PDF_GATES, PDF_GATES_NOTE
from vitae.verify.gates import LAYOUT_GATES, PYPDF_NOTE, make_context
from vitae.verify.pdf import extract_text, pdf_unreadable, render_crops, render_pages
from vitae.verify.registry import run_gates, run_gates_tally
from vitae.verify.source import fill_args_ok
from vitae.verify.tune import FillTarget, LeadingBounds, tune


class _Parser(Parser):
    """The one parser of verify.py. A usage error is exit 2 (never 1, which means "the gate failed"); a limit error from a
    `type=` validator is the single `verify.py: error: ...` line of `limits.fail`, without the usage."""

    def error(self, message: str) -> NoReturn:
        if limits.is_limit_error(message):
            limits.fail(message)
        super().error(message)


# the mode flags, and per mode the other options it accepts: anything else given is a usage error, not ignored
_MODES = ("all", "gates", "pdf_gates", "docx_gates", "render", "text", "doctor", "tune")
_ACCEPTS: dict[str, frozenset[str]] = {
    "gate": frozenset({"typ", "pages", "fill_min", "fill_max", "facts", "allow_placeholders", "rebuild", "json"}),
    "all": frozenset({"allow_placeholders", "rebuild", "json"}),
    "gates": frozenset({"root", "json"}),
    "pdf_gates": frozenset({"json"}),
    "docx_gates": frozenset({"json"}),
    "render": frozenset({"out", "ppi", "crops", "json"}),
    "text": frozenset({"json"}),
    "doctor": frozenset({"json"}),
    "tune": frozenset({"typ", "pages", "fill_min", "fill_max", "lo", "hi", "allow_placeholders", "json"}),
}
_FLAG = {"typ": "cv.typ", "pages": "PAGES", "fill_min": "FILL_MIN", "fill_max": "FILL_MAX", "lo": "LEADING_LO", "hi": "LEADING_HI"}


def build_parser() -> Parser:
    ap = _Parser(description="One-command gate for the mechanical subset of the CV checks: cv.typ EXPECTED_PAGES [FILL_MIN FILL_MAX] "
                             "(the default mode), or one of the modes below. Exit 0 PASS, 1 gate FAIL, 2 usage error.",
                 epilog="a positional starting with '-' needs '--' before it", allow_abbrev=False)
    ap.add_argument("typ", nargs="?", help="the CV source")
    ap.add_argument("pages", nargs="?", type=limits.digits_in(limits.PAGES_MIN, limits.PAGES_MAX),
                    help="the expected page count (--tune: the page count to keep)")
    ap.add_argument("fill_min", nargs="?", type=limits.digits_in(limits.FILL_MIN_PCT, limits.FILL_MAX_PCT),
                    help="page fill target, lower bound in percent")
    ap.add_argument("fill_max", nargs="?", type=limits.digits_in(limits.FILL_MIN_PCT, limits.FILL_MAX_PCT),
                    help="page fill target, upper bound in percent")
    ap.add_argument("lo", nargs="?", type=limits.number_text_in(limits.LEADING_MIN, limits.LEADING_MAX),
                    help="--tune: lower bound of the leading search (a pair with LEADING_HI)")
    ap.add_argument("hi", nargs="?", type=limits.number_text_in(limits.LEADING_MIN, limits.LEADING_MAX),
                    help="--tune: upper bound of the leading search")
    ap.add_argument("--facts", metavar="facts.md", help="WARN on every year, numeric month+year and number in the CV absent from the facts file")
    ap.add_argument("--allow-placeholders", action="store_true",
                    help="skip the template-placeholder gate; for the shipped templates themselves, never a real CV")
    ap.add_argument("--rebuild", action="store_true",
                    help="skip ONLY the review-record check, for the candidate's rebuild.py; never the agent's final verify")
    ap.add_argument("--json", action="store_true",
                    help="ONE JSON object on stdout, diagnostics on stderr; only the one-file gate and --doctor")
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument("--all", metavar="DIR", help="check every deliverable .typ in DIR")
    modes.add_argument("--gates", nargs=2, metavar=("cv.typ", "cv.pdf"),
                       help="the typst-query layout gates only, on a compiled PDF")
    modes.add_argument("--pdf-gates", metavar="cv.pdf",
                       help="the extraction gates that need no source, on a PDF vitae did not build (an existing CV to evaluate)")
    modes.add_argument("--docx-gates", metavar="cv.docx",
                       help="the text checks and the structural facts (tables, text boxes, header text, columns, images, fonts) "
                            "on a Word file vitae did not build (an existing CV to evaluate)")
    modes.add_argument("--render", metavar="cv.pdf", help="one PNG per page, <stem>-p<N>.png")
    modes.add_argument("--text", metavar="cv.pdf", help="print the text the gates read")
    modes.add_argument("--doctor", action="store_true", help="diagnose the dependencies, read-only")
    modes.add_argument("--tune", action="store_true",
                       help="bisect `#let rhythm` (all block gaps) before leading to the page-fill target: "
                            "cv.typ PAGES FILL_MIN FILL_MAX [LEADING_LO LEADING_HI]")
    ap.add_argument("--root", metavar="DIR", help="--gates: typst root when the CV imports the repo's templates")
    ap.add_argument("--out", metavar="DIR", help="--render: output folder (default: a new temp folder)")
    ap.add_argument("--ppi", type=limits.int_in(limits.PPI_MIN, limits.PPI_MAX), default=HIDDEN_PPI,
                    help=f"--render: resolution, default {HIDDEN_PPI}")
    ap.add_argument("--crops", action="store_true", help="--render: also 300 ppi crops of the fills and icons")
    ap.add_argument("--profile", action="store_true", help="maintainers: cProfile around the run, top functions on stderr")
    return ap


def _mode(ns: argparse.Namespace) -> str:
    return next((m for m in _MODES if getattr(ns, m)), "gate")


def _checked(ap: argparse.ArgumentParser, ns: argparse.Namespace) -> str:
    """The mode of a parsed command line, after the checks a parser cannot make: what that mode requires, and that
    nothing it does not use was given."""
    mode, defaults = _mode(ns), ap.parse_intermixed_args([])
    for dest in vars(ns):
        if dest in _MODES or dest == "profile" or dest in _ACCEPTS[mode] or getattr(ns, dest) == getattr(defaults, dest):
            continue
        flag = f"--{dest.replace('_', '-')}" if dest not in _FLAG else f"the argument {getattr(ns, dest)!r}"
        ap.error(f"{flag} does not apply to {'the one-file gate' if mode == 'gate' else '--' + mode}")
    need = ("typ", "pages") if mode == "gate" else ("typ", "pages", "fill_min", "fill_max") if mode == "tune" else ()
    for dest in need:
        if getattr(ns, dest) is None:
            ap.error("expected " + " ".join(_FLAG[d] for d in need))
    return mode


def parse_args(argv: list[str]) -> tuple[argparse.Namespace, str]:
    """The namespace and the mode of a command line; -h/--help and every usage error exit here (argparse)."""
    ap = build_parser()
    ns = ap.parse_intermixed_args(argv)
    return ns, _checked(ap, ns)


def main() -> tuple[int, str | None]:
    """Parse the command line (one parser, `build_parser`) and run the mode.

    Every mode ends in sys.exit, except the gate modes, which return (exit code, footer): the footer is the NEXT
    line `run_cli` prints last on a non-zero exit, None until the mode's preflight passed. Under --json the run is
    wrapped by `jsonout.run_json`, which turns it into one JSON object."""
    argv = sys.argv[1:]
    if "--json" in argv and not {"-h", "--help"} & set(argv):   # -h is the usage, never a JSON object
        from vitae.verify.jsonout import run_json
        return run_json([a for a in argv if a != "--json"], _dispatch)
    return _dispatch(argv)


def _dispatch(argv: list[str]) -> tuple[int, str | None]:
    """`main` on an explicit command line, without the --json wrapper."""
    return _run(*parse_args(argv))


def _docx_gates(path: str) -> tuple[int, None]:
    limits.check_size(path, limits.MAX_DOCX_BYTES)
    if not os.path.isfile(path):
        sys.exit(f"FAIL  --docx-gates: cannot read {path}")
    try:
        docx = read_docx(path)
    except DocxError as e:
        sys.exit(f"FAIL  --docx-gates: {e}")
    print(DOCX_GATES_NOTE)
    fails, warns = run_gates_tally(docx_gates(docx), make_context("", "", docx.text, "", "pdfium", can_query=False))
    if not fails:
        print("PASS  the text checks found no defect (mechanical checks only)" if not warns else
              f"PASS with {warns} warning(s): read them (mechanical checks only; a WARN is a fact about the file, not a verified ATS failure)")
    return int(fails > 0), None


def _run(ns: argparse.Namespace, mode: str) -> tuple[int, str | None]:
    if mode == "all":
        sys.exit(check_all(ns.all, ns.allow_placeholders, ns.rebuild))
    if mode == "gates":
        # the typst-query gates only, on an already compiled PDF (the test fixtures import ../../templates, so they need the repo as root)
        typ, pdf = ns.gates
        rows: list[DetailRow] = []
        backend = pdf_backend()
        limits.check_size(typ, limits.MAX_TYP_BYTES)
        limits.check_size(pdf, limits.MAX_PDF_BYTES)
        refuse_academic(typ)
        src = Path(typ).read_text(encoding="utf-8")
        rc = run_gates(LAYOUT_GATES, make_context(typ, pdf, extract_text(pdf, backend), src, backend,
                                                  root=ns.root, detail=rows))
        print("DETAIL " + json.dumps(rows))
        return rc, FOOTER_GATE
    if mode == "docx_gates":
        return _docx_gates(ns.docx_gates)
    if mode in ("render", "text", "pdf_gates"):
        # agent-facing look/read helpers, so no instruction has to name pdftoppm or pdftotext
        pdf = {"render": ns.render, "text": ns.text, "pdf_gates": ns.pdf_gates}[mode]
        flag = "--" + mode.replace("_", "-")
        limits.check_size(pdf, limits.MAX_PDF_BYTES)
        if not os.path.isfile(pdf):
            sys.exit(f"FAIL  {flag}: cannot read {pdf}")
        if pdf_unreadable(pdf):
            sys.exit(f"FAIL  {flag}: {pdf} is not a readable PDF (corrupt or not a PDF)")
        if mode == "pdf_gates":
            backend = pdf_backend()
            if backend is None:
                sys.exit("FAIL  --pdf-gates: no PDF reader (install poppler-utils, or `pip install pypdfium2`)")
            print(PDF_GATES_NOTE)
            if backend == "pypdf":     # the extraction gates below downgrade to WARN: say why once, as the full gate does
                print(PYPDF_NOTE)
            fails, warns = run_gates_tally(PDF_GATES, make_context("", pdf, extract_text(pdf, backend), "", backend,
                                                                   can_query=False))
            rc = int(fails > 0)
            if not rc:
                print("PASS  the extraction checks found no defect (mechanical checks only)" if not warns else
                      f"PASS with {warns} warning(s): read them (mechanical checks only; a WARN is not a clean bill)")
            return rc, None
        if mode == "text":
            backend = pdf_backend()
            if backend is None:
                sys.exit("FAIL  --text: no PDF reader (install poppler-utils, or `pip install pypdfium2`)")
            sys.stdout.write(extract_text(pdf, backend))
            sys.exit(0)
        out_dir = ns.out or tempfile.mkdtemp(prefix="vitae-render-")
        pngs = render_pages(pdf, out_dir, ns.ppi)
        if not pngs:
            sys.exit("FAIL  --render: no rasterizer (`pip install pypdfium2`, or install poppler-utils for pdftoppm)")
        print("\n".join(pngs))
        if ns.crops:
            crops, notes = render_crops(pdf, out_dir)
            if crops:
                print("\n".join(crops))
            for note in notes:
                print(note, file=sys.stderr)
        sys.exit(0)
    if mode == "doctor":     # dependency preflight only; no cv.typ, no footer
        sys.exit(0 if preflight().ok else 1)

    limits.check_size(ns.typ, limits.MAX_TYP_BYTES)
    if mode == "tune":
        refuse_academic(ns.typ)
        if not fill_args_ok(ns.pages, ns.fill_min, ns.fill_max):
            sys.exit(1)
        # LO alone is ignored: the bounds come as a pair or not at all
        bounds = ((float(ns.lo), float(ns.hi)) if ns.hi is not None else (None, None))
        # the placeholder gate is not part of --tune; the flag is only carried into the follow-up commands it prints
        if ns.allow_placeholders and not placeholders_allowed(ns.typ):
            print(ALLOW_REFUSED)
            sys.exit(1)
        return tune(ns.typ, FillTarget(int(ns.pages), int(ns.fill_min), int(ns.fill_max)),
                    LeadingBounds(lo=bounds[0], hi=bounds[1]), allow_placeholders=ns.allow_placeholders)

    # the one-file gate
    if ns.facts is not None:
        limits.check_size(ns.facts, limits.MAX_FACTS_BYTES)
    return check_cv(ns.typ, PageTarget(ns.pages, ns.fill_min, ns.fill_max), facts=ns.facts,
                    allow_placeholders=ns.allow_placeholders, rebuild=ns.rebuild)


def run_cli() -> None:
    """Entry point: run main(), and on a non-zero exit print the mode's footer last, so the
    next step is the final thing a reader sees. Exit codes are passed through unchanged."""
    rc, footer = proc.guarded(lambda: profiling.run(main, profiling.take_flag()))
    if footer and rc != 0:
        print(footer, flush=True)
    sys.exit(rc)
