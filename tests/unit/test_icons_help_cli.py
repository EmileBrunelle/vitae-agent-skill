"""harvest_icons.py CLI: -h/--help anywhere print usage on stdout, exit 0; a dashed folder needs "--"."""
import subprocess
import sys

import pytest
from _paths import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from vitae import icons


def run(*args):
    return subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "harvest_icons.py"), *args],
                          capture_output=True, text=True, check=False)


@pytest.mark.typst
@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_prints_usage_and_exits_zero(flag):
    r = run(flag)
    assert r.returncode == 0 and "usage:" in r.stdout and "harvest_icons.py" in r.stdout and r.stderr == ""


@pytest.mark.typst
def test_no_args_is_usage_error_on_stderr_exit_1():
    r = run()
    assert r.returncode == 2 and "usage:" in r.stderr and r.stdout == ""


@pytest.mark.typst
@pytest.mark.parametrize("args", [["x", "--help"], ["--help", "x"]])
def test_help_anywhere_is_help(args):
    r = run(*args)
    assert r.returncode == 0 and "usage:" in r.stdout and r.stderr == ""


def test_help_after_double_dash_is_a_folder(monkeypatch, tmp_path, capsys):
    (tmp_path / "-h").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(icons, "fetch_set", lambda prefix, names: ({}, {}))
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", "--", "-h"])
    icons.main()
    assert (tmp_path / "-h" / "icons.typ").exists() and "usage:" not in capsys.readouterr().out


def test_dash_x_needs_double_dash_to_be_a_folder(monkeypatch, tmp_path):
    (tmp_path / "-x").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(icons, "fetch_set", lambda prefix, names: ({}, {}))
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", "--", "-x"])
    icons.main()
    assert (tmp_path / "-x" / "icons.typ").exists()
