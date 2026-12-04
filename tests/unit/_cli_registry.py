"""Every CLI of scripts/: its façade, its parser, and the checks it makes after parsing. The tests below enumerate it."""
import argparse
from collections.abc import Callable
from dataclasses import dataclass

from _paths import SCRIPTS
from vitae import fill, icons, palette, variation
from vitae.core.cliargs import ArgSpec, Parser
from vitae.design import cli as design_cli
from vitae.verify import cli as verify_cli
from vitae.verify import guide, letter
from vitae.verify.academic import cli as academic_cli


@dataclass(frozen=True)
class Cli:
    script: str                                                   # the façade under scripts/
    build_parser: Callable[[], Parser]
    after_parse: Callable[[Parser, argparse.Namespace], object]   # the checks main() makes that a parser cannot


def _nothing(_ap: Parser, _ns: argparse.Namespace) -> None:
    return None


CLIS: tuple[Cli, ...] = (
    Cli("gen_palette.py", palette.build_parser, _nothing),
    Cli("harvest_icons.py", icons.build_parser, _nothing),
    Cli("measure_fill.py", fill.build_parser, _nothing),
    Cli("pick_design.py", design_cli.build_parser, _nothing),
    Cli("vary.py", variation.build_parser, _nothing),
    Cli("verify.py", verify_cli.build_parser, verify_cli._checked),
    Cli("verify_academic.py", academic_cli.build_parser, _nothing),
    Cli("verify_guide.py", guide.build_parser, _nothing),
    Cli("verify_letter.py", letter.build_parser, _nothing),
)


def test_every_facade_is_registered():
    assert sorted(c.script for c in CLIS) == sorted(p.name for p in SCRIPTS.glob("*.py"))


CANDIDATES = ("dummy.typ", "2", "75", "0.5", "fr")    # tried in order for a value the parser's type must accept


def valid_value(spec: ArgSpec) -> str:
    """A value the argument accepts: a choice, else the first candidate its type= takes."""
    for text in (*spec.choices, *CANDIDATES):
        if spec.accepts(text) and (not spec.choices or text in spec.choices):
            return text
    raise AssertionError(f"no candidate value is accepted by {spec.name}: add one to CANDIDATES")
