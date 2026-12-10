"""`Parser.parse_intermixed_args` with "--": the same command line gives the same Namespace on every Python.

The expectations are literals, so the same file passes on 3.11 (the override reads "--" itself there) and on 3.12+ (argparse
does): run it under both interpreters. After "--" everything is a positional, matched together with those before it, and the
options between positionals are still read."""

import pytest
from vitae import fill, icons, palette, variation
from vitae.core.cliargs import Parser
from vitae.design import cli as design_cli
from vitae.verify import cli as verify_cli
from vitae.verify import guide, letter
from vitae.verify.academic import cli as academic_cli

HELP = "help"   # -h printed, exit 0
BUILDERS = {"verify": verify_cli.build_parser, "fill": fill.build_parser, "icons": icons.build_parser, "letter": letter.build_parser,
            "guide": guide.build_parser, "academic": academic_cli.build_parser, "palette": palette.build_parser,
            "design": design_cli.build_parser, "variation": variation.build_parser}

# (parser, argv, the dests that differ from the parser's defaults | HELP | the text of the usage error, exit 2). A parser with
# no positional has nothing to take what follows "--": an error on every Python, and 3.12+ leaves the options before it in the message.
CASES: list[tuple[str, list[str], dict[str, object] | str]] = [
    ("verify", ["cv.typ", "--json", "2", "--"], {"typ": "cv.typ", "pages": "2", "json": True}),
    ("verify", ["cv.typ", "2", "--json", "--", "80"], {"typ": "cv.typ", "pages": "2", "fill_min": "80", "json": True}),
    ("verify", ["cv.typ", "2", "--json", "80"], {"typ": "cv.typ", "pages": "2", "fill_min": "80", "json": True}),
    ("verify", ["--json", "--", "-h"], {"typ": "-h", "json": True}),
    ("verify", ["--", "cv.typ", "2"], {"typ": "cv.typ", "pages": "2"}),
    ("verify", ["cv.typ", "--", "2", "--json"], {"typ": "cv.typ", "pages": "2", "fill_min": "--json"}),
    ("verify", ["--facts", "f.txt", "cv.typ", "--", "2"], {"typ": "cv.typ", "pages": "2", "facts": "f.txt"}),
    ("verify", ["cv.typ", "2", "-h", "--"], HELP),
    ("verify", ["--"], {}),
    ("verify", ["cv.typ", "2", "--", "80", "90", "1", "2", "3"], "unrecognized arguments: 3"),
    ("verify", ["--bogus", "--", "cv.typ"], "unrecognized arguments: --bogus"),
    ("fill", ["a.png", "--", "-b.png"], {"paths": ["a.png", "-b.png"]}),
    ("fill", ["--", "-h"], {"paths": ["-h"]}),
    ("fill", ["a.png", "-h", "--"], HELP),
    ("fill", ["a.png", "--"], {"paths": ["a.png"]}),
    ("fill", ["--"], "the following arguments are required: page.png"),
    ("icons", ["--", "-h"], {"folder": "-h"}),
    ("icons", ["x", "--"], {"folder": "x"}),
    ("icons", ["x", "--", "y"], "unrecognized arguments: y"),
    ("icons", ["--"], "the following arguments are required: folder"),
    ("letter", ["a.typ", "--", "E", "-J"], {"typ": "a.typ", "employer": "E", "job_title": "-J"}),
    ("letter", ["a.typ", "E", "--", "J"], {"typ": "a.typ", "employer": "E", "job_title": "J"}),
    ("letter", ["a.typ", "E", "--"], "the following arguments are required: JOB_TITLE"),
    ("guide", ["--", "-h"], {"typ": "-h"}),
    ("academic", ["--doctor", "--", "-x.typ"], {"doctor": True, "paths": ["-x.typ"]}),
    ("academic", ["a.typ", "--rebuild", "--", "b.toml"], {"rebuild": True, "paths": ["a.typ", "b.toml"]}),
    ("academic", ["--"], {"paths": []}),
    ("palette", ["--typst", "--"], "unrecognized arguments: --"),
    ("palette", ["--", "-h"], "unrecognized arguments: -- -h"),
    ("design", ["--json", "--"], "unrecognized arguments: --json --"),
    ("design", ["--", "x"], "unrecognized arguments: -- x"),
    ("variation", ["--seed", "N", "--"], "unrecognized arguments: --"),
    ("variation", ["--", "--seed", "N"], "the following arguments are required: --seed"),
]


def _defaults(ap: Parser) -> dict[str, object]:
    return {a.dest: ap.get_default(a.dest) for a in ap._actions if a.dest != "help"}


@pytest.mark.parametrize(("name", "argv", "want"), CASES, ids=[f"{n}:{' '.join(a)}" for n, a, _ in CASES])
def test_dashdash_gives_the_same_namespace_on_every_python(name, argv, want, capsys):
    ap = BUILDERS[name]()
    if isinstance(want, dict):
        ns = ap.parse_intermixed_args(argv)
        assert vars(ns) == {**_defaults(ap), **want}
        return
    with pytest.raises(SystemExit) as stop:
        ap.parse_intermixed_args(argv)
    out = capsys.readouterr()
    if want == HELP:
        assert stop.value.code == 0 and "usage:" in out.out
    else:
        assert stop.value.code == 2, out.err
        assert want in out.err.replace("\n", " ")


def test_the_parser_is_left_as_it_was_after_a_dashdash_parse():
    """nargs, defaults and `required` are switched off during the parse and restored, error or not."""
    ap = verify_cli.build_parser()
    before = [(a.nargs, a.default, a.required) for a in ap._actions]
    ap.parse_intermixed_args(["cv.typ", "--json", "2", "--"])
    with pytest.raises(SystemExit):
        ap.parse_intermixed_args(["cv.typ", "--", "1", "2", "3", "4", "5", "6", "7"])
    assert [(a.nargs, a.default, a.required) for a in ap._actions] == before
