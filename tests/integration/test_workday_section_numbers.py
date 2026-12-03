"""Workday copy (`--input workday=1`): clause-index draws no section or skill number, so the text layer has no
standalone number line ("2" then "Experience"); the normal copy keeps its numbers."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import typst
from harness import ROOT
from vitae.core.env import pdf_backend
from vitae.verify.pdf import extract_text

FAMILY = ROOT / "templates/families/clause-index"


def text_of(tmp_path: Path, name: str, workday: bool) -> str:
    src = (FAMILY / name).read_text(encoding="utf-8").replace('"../../', '"')
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    (tmp_path / "ci.typ").write_text(src, encoding="utf-8")
    pdf = tmp_path / f"ci-{workday}.pdf"
    typst.compile(str(tmp_path / "ci.typ"), output=str(pdf), format="pdf", sys_inputs={"workday": "1"} if workday else {})
    return extract_text(str(pdf), pdf_backend())


@pytest.mark.parametrize("name", ["resume.typ", "resume-pair-b.typ"])
def test_workday_copy_has_no_number_line(toolchain: str, tmp_path: Path, name: str) -> None:
    got = text_of(tmp_path, name, True)
    assert "Experience" in got and "Skills & Tools" in got, got
    assert not re.search(r"^\s*\d+(\.\d+)?\s*$", got, re.MULTILINE), got
    assert not re.search(r"^\s*\d+\.\d+\b", got, re.MULTILINE), got


def test_normal_copy_keeps_the_numbers(toolchain: str, tmp_path: Path) -> None:
    got = text_of(tmp_path, "resume.typ", False)
    assert re.search(r"^\s*2\s*$", got, re.MULTILINE) and re.search(r"2\.1", got), got
