"""verify.py behaviour snapshot: every mode and the usage-error cases through the real script, stdout / stderr / exit code.

The reference is tests/unit/verify_cli_snapshot.json (regenerate with UPDATE_SNAPSHOT=1 -n0 after an INTENDED change, and
review the diff). The "unk-*" cases (unknown or extra arguments, silently ignored or half-handled before) and the exit-1
usage errors (err-all-none, err-facts-missing, err-gates-one, err-render-none, err-text-none, err-tune-fill, ...)
are the ones the argparse rewrite changes on purpose: unknown arguments and every usage error become exit 2.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from _paths import ROOT
from vitae.core.env import pdf_backend

SNAPSHOT = Path(__file__).with_name("verify_cli_snapshot.json")
T = "{T}"
CV = f"{T}/resume.typ"
PDF = f"{T}/resume.pdf"
CVR = "{ROOT}/templates/resume.typ"   # a template of the skill copy: --allow-placeholders is refused on any other path

# (name, args, needs the template fonts)
CASES: list[tuple[str, list[str], bool]] = [
    # one-file gate
    ("gate-1p", [CVR, "1", "--allow-placeholders"], True),
    ("gate-fill", [CVR, "1", "90", "93", "--allow-placeholders"], True),
    ("gate-flag-first", ["--allow-placeholders", CVR, "1"], True),
    ("gate-facts", [CVR, "1", "--facts", f"{T}/facts.txt", "--allow-placeholders"], True),
    ("gate-rebuild", [CVR, "1", "--rebuild", "--allow-placeholders"], True),
    ("gate-wrong-pages", [CVR, "3", "--allow-placeholders"], True),
    ("gate-json", [CVR, "1", "--allow-placeholders", "--json"], True),
    ("gate-json-first", ["--json", CVR, "1", "--allow-placeholders"], True),
    ("gate-dashdash", ["--allow-placeholders", "--", CVR, "1"], True),
    # other modes
    ("text", ["--text", PDF], False),
    ("pdf-gates", ["--pdf-gates", PDF], False),
    ("pdf-gates-json", ["--pdf-gates", PDF, "--json"], False),
    ("render", ["--render", PDF, "--out", f"{T}/png", "--ppi", "40"], False),
    ("render-crops", ["--render", PDF, "--out", f"{T}/png2", "--ppi", "40", "--crops"], False),
    ("render-tmp", ["--render", PDF, "--ppi", "40"], False),
    ("gates", ["--gates", CV, PDF, "--root", T], False),
    ("gates-noroot", ["--gates", CV, PDF], False),
    ("all", ["--all", f"{T}/only"], True),
    ("all-flags", ["--all", f"{T}/only", "--allow-placeholders", "--rebuild"], True),
    ("tune", ["--tune", f"{T}/tune.typ", "1", "94", "96"], True),
    ("tune-bounds", ["--tune", f"{T}/tune2.typ", "1", "94", "96", "0.5", "1.5"], True),
    ("tune-allow-refused", ["--tune", f"{T}/tune3.typ", "1", "94", "96", "--allow-placeholders"], True),
    ("doctor-json", ["--doctor", "--json"], False),
    # help
    ("help", ["-h"], False),
    ("help-long", ["--help"], False),
    ("help-last", [CV, "1", "-h"], False),
    ("help-json", ["--json", "--help"], False),
    # usage errors
    ("err-none", [], False),
    ("err-no-pages", [CV], False),
    ("err-pages-zero", [CV, "0"], False),
    ("err-pages-word", [CV, "x"], False),
    ("err-pages-huge", [CV, "99999"], False),
    ("err-fill-one", [CV, "1", "90"], False),
    ("err-facts-missing", [CV, "1", "--facts"], False),
    ("err-all-none", ["--all"], False),
    ("err-gates-one", ["--gates", CV], False),
    ("err-render-none", ["--render"], False),
    ("err-render-ppi", ["--render", PDF, "--ppi", "1"], False),
    ("err-render-ppi-word", ["--render", PDF, "--ppi", "x"], False),
    ("err-render-missing", ["--render", f"{T}/nope.pdf"], False),
    ("err-pdf-gates-none", ["--pdf-gates"], False),
    ("err-pdf-gates-missing", ["--pdf-gates", f"{T}/nope.pdf"], False),
    ("err-docx-gates-none", ["--docx-gates"], False),
    ("err-docx-gates-missing", ["--docx-gates", f"{T}/nope.docx"], False),
    ("err-text-none", ["--text"], False),
    ("err-text-missing", ["--text", f"{T}/nope.pdf"], False),
    ("err-tune-few", ["--tune", CV, "1"], False),
    ("err-tune-fill", ["--tune", CV, "1", "96", "94"], False),
    ("err-tune-leading", ["--tune", CV, "1", "94", "96", "99", "100"], False),
    ("err-json-all", ["--json", "--all", T], False),
    ("err-json-none", ["--json"], False),
    ("err-json-pages", ["--json", CV, "0"], False),
    ("err-json-text", ["--json", "--text", PDF], False),
    ("err-missing-typ", [f"{T}/nope.typ", "1"], False),
    # unknown arguments: ignored or errors before the rewrite; all usage errors (exit 2) after it
    ("unk-gate", [CVR, "1", "--bogus", "--allow-placeholders"], False),
    ("unk-gate-extra", [CVR, "1", "90", "93", "7", "--allow-placeholders"], False),
    ("unk-all", ["--all", f"{T}/only", "--bogus"], False),
    ("unk-all-extra", ["--all", f"{T}/only", "extra"], False),
    ("unk-doctor", ["--doctor", "extra"], False),
    ("unk-render", ["--render", PDF, "--bogus"], False),
    ("unk-render-extra", ["--render", PDF, "extra"], False),
    ("unk-pdf-gates-extra", ["--pdf-gates", PDF, "extra"], False),
    ("unk-docx-gates-extra", ["--docx-gates", PDF, "extra"], False),
    ("unk-text-extra", ["--text", PDF, "extra"], False),
    ("unk-gates-extra", ["--gates", CV, PDF, "extra"], False),
    ("unk-tune-extra", ["--tune", CV, "1", "94", "96", "1", "2", "3"], False),
    ("unk-tune-flag", ["--tune", CV, "1", "94", "96", "--bogus"], False),
    ("unk-dash", [CV, "1", "-x"], False),
]


def _scratch(tmp: Path) -> tuple[Path, Path]:
    """(work, skill): `skill` is a throw-away copy of scripts/ + templates/ in tmp, so the gate's PDF never lands in the
    source tree; {ROOT} in the cases and the snapshot stands for it."""
    skill = tmp / "skill"
    shutil.copytree(ROOT / "scripts", skill / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "templates", skill / "templates", ignore=shutil.ignore_patterns("*.pdf", "*.png", "__pycache__"))
    shutil.copy(ROOT / "SKILL.md", skill / "SKILL.md")   # the version the --json output carries
    work = tmp / "w"
    shutil.copytree(ROOT / "templates", work, ignore=shutil.ignore_patterns("*.pdf", "*.png", "__pycache__"))
    gate = subprocess.run([sys.executable, str(skill / "scripts" / "verify.py"), str(skill / "templates" / "resume.typ"), "1",
                           "--allow-placeholders"], capture_output=True, text=True, check=False, cwd=work, timeout=300)
    assert (skill / "templates" / "resume.pdf").exists(), gate.stdout + gate.stderr
    shutil.copy(skill / "templates" / "resume.pdf", work / "resume.pdf")   # the PDF the text / render / gates cases read
    (work / "facts.txt").write_text("Founded in 2020.\n", encoding="utf-8")
    only = work / "only"
    only.mkdir()
    for name in ("resume.typ", "lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / name, only / name)
    shutil.copy(work / "resume.typ", work / "tune.typ")
    shutil.copy(work / "resume.typ", work / "tune2.typ")
    shutil.copy(work / "resume.typ", work / "tune3.typ")
    (only / "lib.typ").write_text((work / "lib.typ").read_text(encoding="utf-8"), encoding="utf-8")
    return work, skill


def _norm(text: str, work: Path, skill: Path) -> str:
    text = text.replace(str(work), T).replace(str(skill), "{ROOT}").replace(str(ROOT), "{ROOT}")
    return re.sub(r"/tmp/vitae-render-\w+|/tmp/[^\s]*vitae-render-\w+", "{RENDER}", text)


DEPENDENCY_VERSION = re.compile(r"\b(Pillow|typst|pikepdf|pypdfium2) \d+(?:\.\d+)+")
TYPST_BACKEND = re.compile(r"(typst \{VERSION}) \((?:CLI|Python API[^)]*)\)")
# The doctor preamble lines about the PDF toolchain (poppler, pypdfium2, pikepdf, the pure-Python notice) exist or not with
# the machine; the pure-python CI job has none of them. What the snapshot protects is the rest of the output.
FONT_FAMILIES = re.compile(r"(may still be substituted, )\d+ families\)")   # the machine's installed fonts (CI fonts: 45)
WHITESPACE = re.compile(r"(?:\s|\\n)+")
USAGE_BLOCK = re.compile(r"usage: .*?(?=(?:\n|\\n)\S+: error: )", re.DOTALL)   # up to the "verify.py: error:" line, in text or in a JSON string
TOOLCHAIN = re.compile(r"^(?:(?:OK|INFO|WARN|FAIL)\s+(?:poppler|pdf:|pikepdf|pypdfium2|\(Python\))|\s+- academic mode still needs poppler)")
TOOLCHAIN_CHECK = re.compile(r"^(?:poppler|pdf:|pikepdf|pypdfium2|\(Python\)|academic mode still needs poppler)")


def _mask(text: str) -> str:
    if text.startswith('{"tool": '):   # --doctor and the gates' --json: the checks list holds the machine's toolchain lines
        doc = json.loads(text)
        if "checks" in doc:
            doc["checks"] = [c for c in doc["checks"] if not TOOLCHAIN_CHECK.match(c["message"])]
            text = json.dumps(doc, ensure_ascii=False) + "\n"
    text = "".join(line for line in text.splitlines(keepends=True) if not TOOLCHAIN.match(line))
    text = FONT_FAMILIES.sub(r"\1{N} families)", text)
    text = TYPST_BACKEND.sub(r"\1", DEPENDENCY_VERSION.sub(r"\1 {VERSION}", text))
    # argparse wraps the `usage:` line at different places on 3.11 and 3.15 (same words, same order): runs of whitespace
    # compare as one space (a wrap inside a JSON string is the two characters `\n`). Only argparse's own text gets this: the
    # usage block of an error, and the whole of a --help; the gate's output keeps its spacing exactly.
    if text.startswith("usage:"):
        return WHITESPACE.sub(" ", text)
    return USAGE_BLOCK.sub(lambda m: WHITESPACE.sub(" ", m.group()), text)


def _deps(out: dict[str, object]) -> dict[str, object]:
    """The environment-dependent parts of what verify prints (the dependency versions, which move with every release, and the
    doctor lines about which PDF tools this machine has: CLI or Python typst, poppler, pypdfium2, pikepdf) are masked on both
    sides; the snapshot keeps what verify prints."""
    return {k: _mask(v) if isinstance(v, str) else v for k, v in out.items()}


# Cases that read a PDF (the gates, --text, --all, --tune): their output holds measurements (line pitch, head gaps, extracted
# text and its order) that pdftotext and pypdfium2 report differently, so without poppler (the pure-python CI job) only their
# exit code is compared. The other cases (usage errors, --help, --doctor) are compared whole, the doctor's tool lines masked.
PDF_READING = frozenset(
    "all all-flags err-fill-one err-missing-typ err-pages-word err-tune-fill gate-1p gate-dashdash gate-facts gate-fill gate-flag-first gate-json gate-json-first gate-rebuild gate-wrong-pages gates gates-noroot pdf-gates pdf-gates-json text tune tune-bounds".split())


def _run(args: list[str], work: Path, skill: Path) -> dict[str, object]:
    argv = [a.replace(T, str(work)).replace("{ROOT}", str(skill)) for a in args]
    env = {**os.environ, "PYTHONHASHSEED": "0", "COLUMNS": "80"}   # argparse wraps its usage text at the terminal width
    r = subprocess.run([sys.executable, str(skill / "scripts" / "verify.py"), *argv], capture_output=True, text=True,
                       check=False, cwd=work, env=env, timeout=300)
    return {"code": r.returncode, "stdout": _norm(r.stdout, work, skill), "stderr": _norm(r.stderr, work, skill)}


@pytest.fixture(scope="module")
def scratch(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    return _scratch(tmp_path_factory.mktemp("snap"))


@pytest.mark.typst
@pytest.mark.parametrize("name, args, fonts", CASES, ids=[c[0] for c in CASES])
def test_verify_cli_snapshot(name, args, fonts, scratch, request):
    if fonts:
        request.getfixturevalue("template_fonts")
    got = _run(args, *scratch)
    if os.environ.get("UPDATE_SNAPSHOT"):
        data = json.loads(SNAPSHOT.read_text(encoding="utf-8")) if SNAPSHOT.exists() else {}
        data[name] = got
        SNAPSHOT.write_text(json.dumps(dict(sorted(data.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    want = json.loads(SNAPSHOT.read_text(encoding="utf-8"))[name]
    if name in PDF_READING and pdf_backend() != "poppler":
        assert got["code"] == want["code"]   # only the exit code: the text, boxes and pixels the gates measure differ by reader
        return
    assert _deps(got) == _deps(want)
