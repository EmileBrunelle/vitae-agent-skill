"""Every optional argument of every CLI, parse-only (nothing runs): where it may sit, what it rejects, what it excludes.

The arguments are read from the parsers themselves (`Parser.specs()`), the one registration, so a renamed or added
option is tested without touching this file."""
import json
import os
from pathlib import Path

import pytest
from _cli_registry import CLIS, Cli, valid_value
from vitae.core.cliargs import ArgSpec

NOT_A_VALUES = ("not-a-value!", "999999")      # text, then a number past every range
NOT_A_CHOICE = "not-a-choice"


def _positionals(cli: Cli) -> list[str]:
    return [t for s in cli.build_parser().specs() if s.positional for t in [valid_value(s)] * max(s.min_values, 1)]


def _required(cli: Cli, skip: str = "") -> list[str]:
    """The options the parser makes mandatory (vary.py --seed), so the one under test is the only thing that varies."""
    return [t for s in cli.build_parser().specs() if s.required and s.dest != skip for t in _given(s)]


def _given(spec: ArgSpec) -> list[str]:
    return [spec.flags[0], *[valid_value(spec)] * spec.max_values] if spec.max_values > 0 else [spec.flags[0]]


def _cases(pick) -> list[object]:
    return [pytest.param(c, s, id=f"{c.script}:{s.name}") for c in CLIS for s in c.build_parser().specs() if pick(s)]


def _error(cli: Cli, argv: list[str], capsys: pytest.CaptureFixture[str]) -> str:
    """The stderr of a command line the parser must refuse with exit 2."""
    with pytest.raises(SystemExit) as stop:
        cli.build_parser().parse_intermixed_args(argv)
    assert stop.value.code == 2, argv
    return capsys.readouterr().err


@pytest.mark.parametrize(("cli", "spec"), _cases(lambda s: not s.positional))
@pytest.mark.parametrize("where", ["before", "after", "between"])
def test_optional_is_accepted_around_the_positionals(cli, spec, where):
    """(a) before, after and between the positionals (parse_intermixed_args), with the values it takes."""
    ap, pos, opt = cli.build_parser(), _positionals(cli), _given(spec)
    argv = {"before": opt + pos, "after": pos + opt, "between": pos[:1] + opt + pos[1:]}[where] + _required(cli, spec.dest)
    ns = ap.parse_intermixed_args(argv)
    assert getattr(ns, spec.dest) is not None


@pytest.mark.parametrize("cli", [pytest.param(c, id=c.script) for c in CLIS])
@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help_is_accepted_before_and_after_the_positionals(cli, flag, capsys):
    for argv in ([flag, *_positionals(cli)], [*_positionals(cli), flag]):
        with pytest.raises(SystemExit) as stop:
            cli.build_parser().parse_intermixed_args(argv)
        assert stop.value.code == 0 and "usage:" in capsys.readouterr().out


@pytest.mark.parametrize(("cli", "spec"), _cases(lambda s: s.choices or s.typed))
def test_an_invalid_value_exits_2_naming_the_argument(cli, spec, capsys):
    """(b) a value outside choices=, or one its type= refuses, is exit 2 with the argument on stderr."""
    bad = NOT_A_CHOICE if spec.choices else next((v for v in NOT_A_VALUES if not spec.accepts(v)), None)
    assert bad, f"{spec.name}: its type= accepts {NOT_A_VALUES}, so it validates nothing"
    pos = _positionals(cli) + _required(cli, spec.dest)
    if spec.positional:
        i = [s.dest for s in cli.build_parser().specs() if s.positional].index(spec.dest)
        argv = [*pos[:i], bad, *pos[i + 1:]]
    else:
        argv = [spec.flags[0], bad, *pos]
    err = _error(cli, argv, capsys)
    assert (spec.flags[0] if spec.flags else spec.metavar or spec.dest) in err


@pytest.mark.parametrize(("cli", "spec"), _cases(lambda s: s.flags and s.min_values > 0))
def test_a_value_option_without_its_value_exits_2_and_swallows_no_option(cli, spec, capsys):
    """(c) `--opt` last, or followed by another option: exit 2 naming it; the next option is not taken as its value."""
    flag = spec.flags[0]
    assert flag in _error(cli, [*_positionals(cli), *_required(cli, spec.dest), flag], capsys)
    others = [s for s in cli.build_parser().specs() if s.is_flag and s.dest != spec.dest]
    for other in others:
        assert flag in _error(cli, [flag, other.flags[0]], capsys), other.flags[0]


def _pairs() -> list[object]:
    out = []
    for cli in CLIS:
        grouped = [s for s in cli.build_parser().specs() if s.group is not None]
        for i, a in enumerate(grouped):
            out += [pytest.param(cli, a, b, id=f"{cli.script}:{a.name}+{b.name}") for b in grouped[i + 1:] if b.group == a.group]
    return out


@pytest.mark.parametrize(("cli", "a", "b"), _pairs())
def test_mutually_exclusive_options_together_exit_2(cli, a, b, capsys):
    """(d) every pair inside one mutually exclusive group, both orders."""
    for first, second in ((a, b), (b, a)):
        assert "not allowed with" in _error(cli, _given(first) + _given(second), capsys)


SNAPSHOT = Path(__file__).with_name("cli_arguments.json")


def _table() -> dict[str, list[dict[str, object]]]:
    return {c.script: [{"dest": s.dest, "flags": list(s.flags), "metavar": s.metavar, "values": [s.min_values, s.max_values],
                        "choices": list(s.choices), "typed": s.typed, "required": s.required, "group": s.group}
                       for s in c.build_parser().specs()] for c in CLIS}


def test_the_arguments_are_the_recorded_ones():
    """The tests above follow whatever the parsers register, so a renamed option, or a dropped `choices=`/`type=`, would
    still pass them: this pins what each CLI accepts. Regenerate with UPDATE_SNAPSHOT=1 after an INTENDED change."""
    if os.environ.get("UPDATE_SNAPSHOT"):
        SNAPSHOT.write_text(json.dumps(_table(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    assert _table() == json.loads(SNAPSHOT.read_text(encoding="utf-8"))
