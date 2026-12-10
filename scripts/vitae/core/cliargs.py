"""The parser class of every CLI, and a typed read of the arguments it registered.

Each CLI's `build_parser()` returns a `Parser`; `Parser.specs()` lists what that parser accepts (flags, values taken,
choices, type validation, mutually exclusive group) from the parser itself, so the tests that enumerate every argument
read the one registration and nothing is kept in a second table. Pure stdlib.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TypeVar, overload

_N = TypeVar("_N")


@dataclass(frozen=True)
class ArgSpec:
    """One registered argument. `flags` is empty for a positional; `min_values`/`max_values` count the values it takes
    (flag 0/0, `nargs="+"` 1/-1); `accepts(text)` is False when the `type=` validator rejects the text (always True when
    there is none); `required` is a mandatory option; `group` numbers a mutually exclusive group, None outside one."""

    dest: str
    flags: tuple[str, ...]
    metavar: str
    min_values: int
    max_values: int
    choices: tuple[str, ...]
    typed: bool
    required: bool
    group: int | None
    accepts: Callable[[str], bool]

    @property
    def positional(self) -> bool:
        return not self.flags

    @property
    def name(self) -> str:
        """How argparse names it in an error: the flags joined by "/", else the metavar or dest."""
        return "/".join(self.flags) if self.flags else self.metavar or self.dest

    @property
    def is_flag(self) -> bool:
        return bool(self.flags) and self.max_values == 0


def _count(nargs: int | str | None) -> tuple[int, int]:
    if nargs is None:
        return 1, 1
    if isinstance(nargs, int):
        return nargs, nargs
    return {"?": (0, 1), "*": (0, -1), "+": (1, -1)}.get(nargs, (0, -1))


def _metavar(action: argparse.Action) -> str:
    mv = action.metavar
    return mv if isinstance(mv, str) else " ".join(mv) if mv is not None else ""


def _validator(action: argparse.Action) -> Callable[[str], bool]:
    check = action.type
    if check is None or isinstance(check, str):
        return lambda _text: True

    def accepts(text: str) -> bool:
        try:
            check(text)
        except (argparse.ArgumentTypeError, TypeError, ValueError):
            return False
        return True
    return accepts


class Parser(argparse.ArgumentParser):
    """An ArgumentParser that can list its own arguments."""

    @overload
    def parse_intermixed_args(self, args: Iterable[str] | None = None, namespace: None = None) -> argparse.Namespace: ...
    @overload
    def parse_intermixed_args(self, args: Iterable[str] | None, namespace: _N) -> _N: ...
    @overload
    def parse_intermixed_args(self, *, namespace: _N) -> _N: ...
    def parse_intermixed_args(self, args: Iterable[str] | None = None, namespace: object = None) -> object:
        """argparse's; on Python 3.11 a command line holding "--" is parsed the way 3.12+ does. 3.11's intermixed parsing
        reads the options after "--" as options (`harvest_icons.py -- -h` printed the help instead of taking "-h" as the
        folder; fixed in 3.12). Here the options before "--" are read with the positionals switched off, then everything
        left over, "--" and what follows, is matched against the positionals in one ordinary pass, as 3.12+ does."""
        argv = sys.argv[1:] if args is None else list(args)
        if sys.version_info >= (3, 12) or "--" not in argv:
            return super().parse_intermixed_args(argv, namespace)
        cut = argv.index("--")
        positionals = self._get_positional_actions()
        if any(action.nargs in (argparse.PARSER, argparse.REMAINDER) for action in positionals):
            raise TypeError("parse_intermixed_args: positional arg with nargs=" + str(positionals[0].nargs))
        saved_usage = self.usage
        try:
            if self.usage is None:
                self.usage = self.format_usage()[len("usage: "):]   # the full usage in the errors of the first pass
            ns, rest = self._parse_options_only(argv[:cut], argparse.Namespace() if namespace is None else namespace, positionals)
            ns, extras = self._parse_positionals_only([*rest, *argv[cut:]], ns)
        finally:
            self.usage = saved_usage
        if extras:
            self.error("unrecognized arguments: " + " ".join(extras))
        return ns

    def _parse_options_only(self, argv: list[str], namespace: _N, positionals: list[argparse.Action]) -> tuple[_N, list[str]]:
        """First pass: the positionals are switched off (nargs and default SUPPRESS), then restored."""
        saved = [(a.nargs, a.default) for a in positionals]
        try:
            for action in positionals:
                action.nargs, action.default = argparse.SUPPRESS, argparse.SUPPRESS
            ns, rest = self.parse_known_args(argv, namespace)
        finally:
            for action, (nargs, default) in zip(positionals, saved, strict=True):
                action.nargs, action.default = nargs, default
        for action in positionals:
            if getattr(ns, action.dest, None) == []:
                delattr(ns, action.dest)
        return ns, rest

    def _parse_positionals_only(self, argv: list[str], namespace: _N) -> tuple[_N, list[str]]:
        """Second pass: what the first left, "--" included; an option is no longer mandatory (the first pass read them)."""
        optionals = self._get_optional_actions()
        required = [a.required for a in optionals]
        group_required = [g.required for g in self._mutually_exclusive_groups]
        try:
            for action in optionals:
                action.required = False
            for group in self._mutually_exclusive_groups:
                group.required = False
            return self.parse_known_args(argv, namespace)
        finally:
            for action, was in zip(optionals, required, strict=True):
                action.required = was
            for group, was in zip(self._mutually_exclusive_groups, group_required, strict=True):
                group.required = was

    def specs(self) -> tuple[ArgSpec, ...]:
        """Every argument but -h/--help (argparse's own), in registration order."""
        group_of = {id(action): n for n, group in enumerate(self._mutually_exclusive_groups) for action in group._group_actions}  # noqa: SLF001  argparse has no public API for the members of a mutually exclusive group
        out: list[ArgSpec] = []
        for action in self._actions:
            if action.dest == "help":
                continue
            low, high = _count(action.nargs)
            out.append(ArgSpec(
                dest=action.dest, flags=tuple(action.option_strings),
                metavar=_metavar(action),
                min_values=low, max_values=high,
                choices=tuple(str(c) for c in action.choices) if action.choices is not None else (),
                typed=action.type is not None, required=action.required and bool(action.option_strings), group=group_of.get(id(action)), accepts=_validator(action)))
        return tuple(out)
