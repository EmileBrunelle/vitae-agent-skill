"""Command-line options of the integration suite (tests/integration); they live here because pytest only reads
`pytest_addoption` from conftests it loads at start-up, and a run of `pytest tests` must accept them too."""
import os
import shlex
from collections.abc import Sequence

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("vitae", "vitae integration suite")
    group.addoption("--vitae-out", default=None, metavar="DIR",
                    help="keep the template PDFs/PNGs in DIR/pdf and every check's log in DIR/log (default: a temp dir)")
    group.addoption("--quick", action="store_true", default=False,
                    help="integration suite: first 3 templates only, no spacing fixtures (`--quick`)")


def _dist_given(args: Sequence[str]) -> bool:
    """True when the command line or `PYTEST_ADDOPTS` names `--dist` itself (`--dist load`, `--dist=load`): an explicit
    choice is kept."""
    words = [*shlex.split(os.environ.get("PYTEST_ADDOPTS", "")), *args]
    return any(a == "--dist" or a.startswith("--dist=") for a in words)


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """With pytest-xdist and `-n`, schedule with `worksteal` (idle workers steal queued tests, which removes the tail
    imbalance of the default `load`). `--dist` is an xdist-only option, so it cannot live in `addopts`: a run with
    `-p no:xdist` or without the plugin would die on it."""
    if config.pluginmanager.hasplugin("xdist") and getattr(config.option, "numprocesses", None) \
            and getattr(config.option, "dist", "no") in ("no", "load") and not _dist_given(config.invocation_params.args):
        config.option.dist = "worksteal"
