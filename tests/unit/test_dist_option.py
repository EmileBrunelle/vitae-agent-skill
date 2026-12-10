"""The repo-root conftest.py schedules `-n` runs with `worksteal` but never overrides a `--dist` the command line names.
Each case runs a real pytest in a scratch dir holding a copy of that conftest and a header hook that prints the
controller's dist."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = "\n\ndef pytest_report_header(config):\n    return f'DIST={config.option.dist}'\n"


def _dist(tmp_path: Path, *args: str, addopts: str | None = None) -> str:
    (tmp_path / "conftest.py").write_text((ROOT / "conftest.py").read_text() + HOOK)
    (tmp_path / "test_a.py").write_text("def test_a():\n    pass\n")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    if addopts is not None:
        env["PYTEST_ADDOPTS"] = addopts
    r = subprocess.run([sys.executable, "-I", "-m", "pytest", "-p", "no:cacheprovider", *args],
                       cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    return next(line for line in r.stdout.splitlines() if line.startswith("DIST=")).removeprefix("DIST=")


@pytest.mark.typst
@pytest.mark.parametrize(("args", "expected"), [
    (["-n", "2"], "worksteal"),
    (["-n", "2", "--dist", "load"], "load"),
    (["-n", "2", "--dist=load"], "load"),
    (["-n", "2", "--dist", "loadfile"], "loadfile"),
    (["-n", "2", "--dist=worksteal"], "worksteal"),
    ([], "no"),
])
def test_an_explicit_dist_is_kept_and_the_default_is_worksteal(tmp_path: Path, args: list[str], expected: str) -> None:
    pytest.importorskip("xdist")
    assert _dist(tmp_path, *args) == expected


@pytest.mark.typst
@pytest.mark.parametrize(("addopts", "expected"), [
    ("--dist load", "load"),
    ("--dist=loadfile", "loadfile"),
    ("--tb=short --dist load", "load"),
    ("--tb=short", "worksteal"),
])
def test_an_explicit_dist_in_pytest_addopts_is_kept(tmp_path: Path, addopts: str, expected: str) -> None:
    pytest.importorskip("xdist")
    assert _dist(tmp_path, "-n", "2", addopts=addopts) == expected
