"""measure_fill.py CLI: --help/-h print usage and exit 0; no argument is a usage error (stderr, exit 2)."""
import subprocess
import sys

import pytest
from _paths import ROOT

SCRIPT = ROOT / "scripts" / "measure_fill.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


@pytest.mark.typst
@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_prints_usage_and_exits_zero(flag):
    r = run(flag)
    assert r.returncode == 0 and "usage:" in r.stdout and r.stderr == ""


@pytest.mark.typst
def test_no_argument_is_usage_error_on_stderr():
    r = run()
    assert r.returncode == 2 and "usage:" in r.stderr and r.stdout == ""


@pytest.mark.typst
def test_image_path_is_still_measured(tmp_path):
    from PIL import Image
    png = tmp_path / "p.png"
    Image.new("L", (50, 100), 255).save(png)
    r = run(str(png))
    assert r.returncode == 0 and "blank page" in r.stdout


@pytest.mark.typst
def test_help_last_and_after_double_dash(tmp_path):
    base = [sys.executable, str(ROOT / "scripts" / "measure_fill.py")]
    r = subprocess.run([*base, "a.png", "-h"], capture_output=True, text=True, check=False, cwd=tmp_path)
    assert r.returncode == 0 and r.stderr == "" and r.stdout
    r = subprocess.run([*base, "--", "-h"], capture_output=True, text=True, check=False, cwd=tmp_path)
    assert r.returncode != 0 or "-h" in r.stdout + r.stderr
