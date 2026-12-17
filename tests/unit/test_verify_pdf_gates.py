"""`verify.py --pdf-gates cv.pdf`: the extraction gates on a PDF vitae did not build (no .typ source). Each case is one
tiny PDF compiled with the `typst` package, run through the real script (exit code, text and --json)."""
import json
import subprocess
import sys

import pytest
import typst
from _paths import ROOT
from vitae.core.env import pdf_backend

pytestmark = [pytest.mark.typst, pytest.mark.skipif(pdf_backend() != "poppler", reason="the extraction shapes are poppler's")]

BODY = ('#set page(width: 400pt, height: 300pt, margin: 20pt)\n#set text(size: 10pt)\n'
        '= Jane Doe\njane\\@mail.test\n\n*Analyst*, Acme — March 2019 – 2022\n\nBuilt the reporting pipeline in Python.\n\n')


def _pdf(tmp_path, src: str, name: str = "cv") -> str:
    typ = tmp_path / f"{name}.typ"
    typ.write_text(src, encoding="utf-8")
    out = tmp_path / f"{name}.pdf"
    typst.compile(str(typ), output=str(out))
    return str(out)


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "verify.py"), *args], capture_output=True, text=True,
                          check=False, timeout=120)


def test_clean_pdf_without_source_passes(tmp_path):
    """A plain CV with no lib marks and no sections declared is no FAIL: the source-reading gates must not run.
    Mutation: adding no-split (or any gate that needs a <vitae-sec> mark) to the list fails it with exit 1."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS" in r.stdout and not [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL")]


def test_letterspaced_heading_fails(tmp_path):
    """Tracked capitals extract as "E D U C AT I O N": FAIL, exit 1. Mutation: dropping the letterspacing gate."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY + "#text(tracking: 0.5em)[EDUCATION]\n"))
    assert r.returncode == 1
    assert "FAIL  spaced-out text" in r.stdout


def test_soft_hyphens_fail_with_cause_that_is_not_typst_advice(tmp_path):
    """Hyphenation writes U+00AD at the line end: FAIL, and the fix is not `hyphenate: false` (that is Typst source
    advice, of no use on a PDF from another tool). Mutation: dropping the soft-hyphens gate (rc 0) or its `cause`."""
    src = ('#set page(width: 90pt, height: 200pt, margin: 5pt)\n#set text(size: 10pt, lang: "en", hyphenate: true)\n'
           "Responsible for internationalization, telecommunications and characterization.\n")
    r = _run("--pdf-gates", _pdf(tmp_path, src))
    assert r.returncode == 1
    assert "FAIL  soft hyphens" in r.stdout and "hyphenate: false" not in r.stdout and "editor" in r.stdout


def test_date_alone_at_page_foot_is_a_warning_only(tmp_path):
    """A short last line ending in a year is a WARN (it can be legitimate content): exit 0 and the PASS line.
    Mutation: leaving the vitae FAIL level (exit 1)."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY + "#v(1fr)\nMarch 2019 – 2022\n#pagebreak()\nSecond page\n"))
    assert r.returncode == 0, r.stdout
    assert "WARN  orphaned date" in r.stdout and "PASS" in r.stdout


def test_invisible_text_fails(tmp_path):
    """White text on the white page is read by an ATS and not by a person: FAIL. Mutation: dropping hidden-text."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY + "#text(fill: white)[Kubernetes Terraform leadership expert synergy]\n"))
    assert r.returncode == 1
    assert "FAIL  hidden text" in r.stdout


def test_template_placeholder_fails(tmp_path):
    """A shipped sample left in the text is a FAIL, so a leftover from a template reads as one. Mutation: dropping placeholders."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY + "Firstname Lastname\n"))
    assert r.returncode == 1
    assert "template placeholder" in r.stdout


def test_pdf_without_text_layer_fails(tmp_path):
    """A page with no text (a scan) extracts to nothing: FAIL. Mutation: dropping extraction-empty (exit 0)."""
    r = _run("--pdf-gates", _pdf(tmp_path, "#set page(width: 100pt, height: 100pt)\n#rect(width: 50pt, height: 50pt, fill: black)\n"))
    assert r.returncode == 1
    assert "extraction empty" in r.stdout


def test_json_object(tmp_path):
    """--json: one object, verdict and exit code agree, the checks carry the gate names, `file` is the PDF.
    Mutation: reading ns.typ only (file null) or an unsupported-mode error (exit 2)."""
    pdf = _pdf(tmp_path, BODY + "#text(tracking: 0.5em)[EDUCATION]\n")
    r = _run("--pdf-gates", pdf, "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 1 and out["exit_code"] == 1 and out["verdict"] == "FAIL" and out["file"] == pdf
    assert {c["check"] for c in out["checks"]} >= {"letterspacing", "soft-hyphens"}


@pytest.mark.parametrize("extra", [["cv.typ"], ["--root", "x"], ["--ppi", "50"], ["--facts", "f.txt"], ["--text", "a.pdf"]])
def test_options_of_other_modes_are_usage_errors(tmp_path, extra):
    """Exit 2 for an argument the mode does not use, never a silent ignore. Mutation: adding it to the accepted set."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY), *extra)
    assert r.returncode == 2, r.stdout + r.stderr


def test_unreadable_inputs_are_refused(tmp_path):
    """A missing file and a non-PDF are a FAIL line (exit 1) before any gate runs, as for --text.
    Mutation: dropping the readability check (a traceback instead)."""
    assert _run("--pdf-gates", str(tmp_path / "nope.pdf")).returncode == 1
    junk = tmp_path / "junk.pdf"
    junk.write_text("not a pdf", encoding="utf-8")
    r = _run("--pdf-gates", str(junk))
    assert r.returncode == 1 and "not a readable PDF" in r.stdout + r.stderr


def _banner(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if ln.startswith("PASS")]


def test_clean_run_keeps_the_plain_pass_banner(tmp_path):
    """0 WARN: the banner is the plain "found no defect" line, no warning count.
    Mutation: always printing the "with N warning(s)" form (or "with 0 warning(s)")."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY))
    assert _banner(r.stdout) == ["PASS  the extraction checks found no defect (mechanical checks only)"]
    assert "WARN" not in r.stdout


def test_warnings_are_counted_in_the_pass_banner(tmp_path):
    """One WARN (orphaned date), no FAIL: exit stays 0 but the banner no longer says "found no defect" and counts the
    warning, in text and in --json `summary`. Mutation: keeping the unconditional "found no defect" line, or counting
    every printed line instead of the WARNs."""
    pdf = _pdf(tmp_path, BODY + "#v(1fr)\nMarch 2019 – 2022\n#pagebreak()\nSecond page\n")
    r = _run("--pdf-gates", pdf)
    assert r.returncode == 0
    assert r.stdout.count("\nWARN") + r.stdout.startswith("WARN") == 1
    (line,) = _banner(r.stdout)
    assert line.startswith("PASS with 1 warning(s): read them") and "found no defect" not in r.stdout
    out = json.loads(_run("--pdf-gates", pdf, "--json").stdout)
    assert out["verdict"] == "PASS" and out["exit_code"] == 0 and out["summary"] == line


def test_fail_prints_no_pass_banner(tmp_path):
    """A FAIL next to a WARN prints no PASS banner at all. Mutation: printing the banner when warns > 0 regardless of fails."""
    pdf = _pdf(tmp_path, BODY + "#text(tracking: 0.5em)[EDUCATION]\n#v(1fr)\nMarch 2019 – 2022\n#pagebreak()\nSecond page\n")
    r = _run("--pdf-gates", pdf)
    assert r.returncode == 1 and not _banner(r.stdout)


def test_pypdf_backend_prints_the_indicative_note_and_a_warned_banner(tmp_path, monkeypatch, capsys):
    """On the pypdf fallback an image-only PDF (empty extraction) gives the up-front indicative-extraction note, a WARN
    (not FAIL) and a banner that is not "found no defect"; exit 0. Mutation: omitting the note, leaving the clean banner
    after a WARN, or letting the empty extraction FAIL on pypdf."""
    from vitae.verify import cli
    from vitae.verify.gates import PYPDF_NOTE
    monkeypatch.setattr(cli, "pdf_backend", lambda: "pypdf")
    monkeypatch.setattr(cli, "extract_text", lambda _pdf, _backend: "")
    monkeypatch.setattr(sys, "argv", ["verify.py", "--pdf-gates", _pdf(tmp_path, BODY)])
    rc, _ = cli.main()
    lines = capsys.readouterr().out.splitlines()
    assert rc == 0
    assert lines.count(PYPDF_NOTE) == 1 and lines.index(PYPDF_NOTE) == 1   # right after the INFO note, before any gate line
    assert any(ln.startswith("WARN  extraction") for ln in lines)
    assert next(ln for ln in lines if ln.startswith("PASS")).startswith("PASS with ")
    assert "found no defect" not in "\n".join(lines)


def test_poppler_backend_prints_no_pypdf_note(tmp_path):
    """The note is for pypdf only. Mutation: printing it on every backend."""
    r = _run("--pdf-gates", _pdf(tmp_path, BODY))
    assert "pypdf" not in r.stdout
