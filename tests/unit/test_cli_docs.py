"""The docs and the parsers agree: every command a doc shows parses (3), and every option is shown somewhere (4).

Nothing is run: each command line goes to its CLI's `build_parser()` and, for verify.py, to the checks its main() makes
after parsing. A doc that shows an option that does not exist, or the wrong number of arguments, fails with file:line."""
import pytest
from _cli_registry import CLIS, Cli, valid_value
from _doc_commands import DocCommand, all_commands
from vitae.core.cliargs import ArgSpec

COMMANDS = all_commands()
BY_SCRIPT = {c.script.removesuffix(".py"): c for c in CLIS}

# options no doc shows as a command, with the reason (4): an option listed here needs no mention; a new one without a mention fails
INTERNAL: dict[tuple[str, str], str] = {
    ("verify", "--profile"): "maintainers only: documented in CONTRIBUTING.md, not in the agent-facing docs",
    ("harvest_icons", "--print-pins"): "maintainers only: regenerates the PINNED table in icons.py, noted in a comment there",
}


def _valid(by_flag: dict[str, ArgSpec], argv: list[str]) -> list[str]:
    """The command with a placeholder given where its option takes a value, as that option accepts one (`--hue <degrees>`),
    and a fragment such as `verify.py --render` completed: the doc names the option, the value is not the point."""
    out: list[str] = []
    for i, word in enumerate(argv):
        spec = by_flag.get(argv[i - 1]) if i else None
        out.append(valid_value(spec) if word == "dummy" and spec is not None and spec.max_values == 1 else word)
    last = by_flag.get(argv[-1]) if argv else None
    return out + [valid_value(last)] * last.max_values if last is not None and last.max_values > 0 else out


def _refusal(cli: Cli, command: DocCommand, capsys: pytest.CaptureFixture[str]) -> str | None:
    ap = cli.build_parser()
    by_flag = {f: s for s in ap.specs() for f in s.flags}
    argv = _valid(by_flag, list(command.argv))
    try:
        ns = ap.parse_intermixed_args(argv)
        if any(not a.startswith("-") for a in command.argv):      # a bare `--tune` is a mention; a command has its arguments
            cli.after_parse(ap, ns)
    except SystemExit:
        return capsys.readouterr().err.strip().splitlines()[-1]
    return None


def test_docs_were_found():
    assert {c.script for c in COMMANDS} == set(BY_SCRIPT), "a script that no doc shows a command for"
    assert len(COMMANDS) > 50


def test_every_documented_command_parses(capsys):
    """(3) the options and the number of arguments each doc shows are the ones the parser has."""
    bad = [f"{c.where}: {c.script}.py {' '.join(c.argv)}  ->  {why}\n    doc: {c.text}"
           for c in COMMANDS if (why := _refusal(BY_SCRIPT[c.script], c, capsys))]
    assert not bad, "\n" + "\n".join(bad)


def _documented(cli: Cli) -> set[str]:
    script = cli.script.removesuffix(".py")
    return {a.split("=")[0] for c in COMMANDS if c.script == script for a in c.argv if a.startswith("-")}


def test_every_option_is_documented_or_internal():
    """(4) every option of every parser is in a documented command, or in INTERNAL with its reason."""
    missing = [f"{c.script}: {flag}" for c in CLIS for s in c.build_parser().specs() if not s.positional for flag in s.flags
               if flag not in _documented(c) and (c.script.removesuffix(".py"), flag) not in INTERNAL]
    assert not missing, "undocumented options (document each in a doc command, or add to INTERNAL with a reason): " + ", ".join(missing)


def test_internal_is_not_stale():
    live = {(c.script.removesuffix(".py"), f) for c in CLIS for s in c.build_parser().specs() for f in s.flags}
    assert set(INTERNAL) <= live, set(INTERNAL) - live
    assert not [k for k in INTERNAL if k[1] in _documented(BY_SCRIPT[k[0]])], "documented now: drop it from INTERNAL"
