"""vitae.verify.softhyphen: a soft hyphen (U+00AD) in the PDF text layer is a FAIL with count, fragments, cause and fix.

The PDFs are tiny Typst documents compiled with the `typst` package; the same source with `hyphenate: false` is the control."""
import shutil

import pytest
import typst
from vitae.core.level import Level
from vitae.verify import pdf
from vitae.verify.gates import EXTRACTION_GATES, _soft_hyphens, make_context
from vitae.verify.softhyphen import check_soft_hyphens

WORDS = "conversations internationalization responsibilities misunderstanding extraordinarily " * 6


def _ctx(tmp_path, hyphenate, backend):
    src = (f'#set page(width: 120pt, height: 400pt, margin: 10pt)\n#set text(font: "Liberation Sans", size: 11pt, lang: "en", '
           f"hyphenate: {hyphenate})\n{WORDS}\n")
    typ, out = tmp_path / "cv.typ", tmp_path / "cv.pdf"
    typ.write_text(src, encoding="utf-8")
    typst.compile(str(typ), output=str(out))
    return make_context(str(typ), str(out), pdf.extract_text(str(out), backend), src, backend, can_query=False)


needs_poppler = pytest.mark.skipif(not shutil.which("pdftotext"), reason="poppler needed")


@pytest.mark.typst
@needs_poppler
def test_hyphenation_on_fails_with_count_examples_cause_and_fix(tmp_path):
    (lvl, msg), = _soft_hyphens(_ctx(tmp_path, "true", "poppler"))
    assert lvl == Level.FAIL
    count = int(msg.split("soft hyphens: ")[1].split(" ")[0])
    assert count >= 1
    assert "\\xad" in msg and "hyphenation is on" in msg and "hyphenate: false" in msg
    assert msg.count('"') <= 2 * 3   # at most 3 example fragments


@pytest.mark.typst
@needs_poppler
def test_hyphenation_off_is_ok(tmp_path):
    assert _soft_hyphens(_ctx(tmp_path, "false", "poppler")) == [(Level.OK, "soft hyphens: none in the PDF text layer (hyphenation off)")]


def test_examples_are_capped_distinct_and_language_agnostic():
    text = "conversa­\ntions conversa­\ntions Über­set­zung ça­va déve­lop­pe"
    (lvl, msg), = check_soft_hyphens(text)
    assert lvl == Level.FAIL and "7 in the PDF text layer" in msg
    assert msg.count('"conversa\\xad"') == 1 and msg.count('"') // 2 == 3


def test_the_gate_runs_with_the_extraction_gates():
    assert "soft-hyphens" in [g.name for g in EXTRACTION_GATES]
