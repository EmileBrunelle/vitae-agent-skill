"""verify*.py CLI: --help/-h print usage on stdout and exit 0 (also with --json); a bad invocation prints it on stderr, exit 2."""
import subprocess
import sys

import pytest
from _paths import ROOT

SCRIPTS = ["verify.py", "verify_academic.py", "verify_letter.py", "verify_guide.py"]


def run(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args], capture_output=True, text=True, check=False)


@pytest.mark.typst
@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_prints_usage_and_exits_zero(script, flag):
    r = run(script, flag)
    assert r.returncode == 0 and r.stdout.startswith("usage:") and r.stderr == ""


@pytest.mark.typst
def test_help_with_json_prints_usage_not_a_json_error():
    r = run("verify.py", "--json", "--help")
    assert r.returncode == 0 and r.stdout.startswith("usage:") and r.stderr == ""


@pytest.mark.typst
@pytest.mark.parametrize("script", SCRIPTS)
def test_bad_invocation_is_usage_error_on_stderr(script):
    r = run(script)
    assert r.returncode == 2 and r.stderr.startswith("usage:") and r.stdout == ""


# -h / --help anywhere before a literal "--" is help; after it, a positional
POSITIONAL_ARGS = {
    "verify.py": ["x.typ"],
    "verify_academic.py": ["x.typ", "x.toml"],
    "verify_letter.py": ["x.typ", "Acme"],
    "verify_guide.py": [],
}


@pytest.mark.typst
@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("flag", ["--help", "-h"])
@pytest.mark.parametrize("place", ["first", "middle", "last"])
def test_help_anywhere_before_double_dash(script, flag, place, tmp_path):
    pos = POSITIONAL_ARGS[script] or ["x.typ"]
    args = {"first": [flag, *pos], "middle": [pos[0], flag, *pos[1:], "extra"], "last": [*pos, flag]}[place]
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args],
                       capture_output=True, text=True, check=False, cwd=tmp_path)
    assert r.returncode == 0 and r.stdout.startswith("usage:") and r.stderr == ""


@pytest.mark.typst
@pytest.mark.parametrize("script", SCRIPTS)
def test_help_after_double_dash_is_a_positional(script, tmp_path):
    pos = POSITIONAL_ARGS[script]
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *pos, "--", "-h"],
                       capture_output=True, text=True, check=False, cwd=tmp_path)
    assert not r.stdout.startswith("usage:")
    assert "usage:" not in r.stdout


@pytest.mark.typst
def test_letter_help_last_does_not_run_the_gate(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_letter.py"), "x.typ", "Acme", "-h"],
                       capture_output=True, text=True, check=False, cwd=tmp_path)
    assert r.returncode == 0 and r.stdout.startswith("usage:") and "FAIL" not in r.stdout + r.stderr


@pytest.mark.typst
@pytest.mark.parametrize("script", ["measure_fill.py", "harvest_icons.py", "pick_design.py", "vary.py", "gen_palette.py", *SCRIPTS])
def test_every_cli_prints_usage_on_stdout_for_help(script):
    r = run(script, "-h")
    assert r.returncode == 0 and r.stdout.startswith("usage:") and r.stderr == ""
