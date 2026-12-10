"""lib.typ's `skills()` and `languages()` blocks: each form reports its axis and reads ROW-WISE in pdftotext.

A multi-column form that extracts column-wise ("Français / Anglais / langue maternelle / courant") separates a label
or language from its own items or level, which is what an ATS keyword filter and a recruiter's copy-paste both break on.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("typst", "pdftotext")),
                                reason="typst CLI / poppler missing")

HEAD = ('#import "lib.typ": *\n#set page(width: 14cm, height: auto, margin: 1cm)\n'
        '#set text(size: 10pt, lang: "{lang}")\n')
GROUPS = ('(("Langages", ("Python", "SQL", "Rust")), ("Outils", ("Git", "Docker", "Typst", "Linux")), '
          '("Cloud", ("AWS", "GCP")))')
LANGS = '(("Français", "langue maternelle"), ("Anglais", "courant"), ("Espagnol", "notions"))'


def render(tmp_path: Path, body: str, lang: str = "fr") -> tuple[list[str], list[dict[str, str]]]:
    """(the non-blank pdftotext lines, the <vitae-axis> values) of `body` compiled against the real lib."""
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    typ = tmp_path / "cv.typ"
    typ.write_text(HEAD.format(lang=lang) + body, encoding="utf-8")
    pdf = tmp_path / "cv.pdf"
    subprocess.run(["typst", "compile", str(typ), str(pdf)], check=True, capture_output=True, text=True)
    txt = subprocess.run(["pdftotext", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    q = subprocess.run(["typst", "query", str(typ), "<vitae-axis>", "--field", "value"],
                       check=True, capture_output=True, text=True).stdout
    return [ln.strip() for ln in txt.splitlines() if ln.strip()], json.loads(q)


def order(lines: list[str], *needles: str) -> None:
    """The needles appear in the extraction in this order (line breaks inside a row do not matter: the sequence does)."""
    text = " ".join(lines)
    pos = 0
    for n in needles:
        i = text.find(n, pos)
        assert i >= 0, f"{n!r} not found after offset {pos} in {text!r}"
        pos = i + len(n)


@pytest.mark.parametrize("form", ["grid", "run", "table", "inline-label", "list", "marked-grid"])
def test_skills_form_reports_its_axis(tmp_path: Path, form: str) -> None:
    _, axes = render(tmp_path, f'#skills({GROUPS}, form: "{form}")')
    assert {"axis": "skills-form", "value": form} in axes


@pytest.mark.parametrize("form", ["inline", "lines", "table"])
def test_languages_form_reports_its_axis(tmp_path: Path, form: str) -> None:
    _, axes = render(tmp_path, f'#languages({LANGS}, form: "{form}")')
    assert {"axis": "languages-form", "value": form} in axes


def test_languages_in_skills_returns_a_group_and_reports_its_axis(tmp_path: Path) -> None:
    lines, axes = render(tmp_path, f'#skills((("Tech", ("Git",)), languages({LANGS}, form: "in-skills", label: "Langues")))')
    assert {"axis": "languages-form", "value": "in-skills"} in axes
    order(lines, "Tech", "Langues", "Français (langue maternelle)")
    # emits nothing visible by itself: the call alone leaves an empty page
    lines, _ = render(tmp_path, f'#let g = languages({LANGS}, form: "in-skills")')
    assert lines == []


def test_skills_grid_reads_each_label_with_its_items(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#skills({GROUPS}, form: "grid")')
    order(lines, "Langages", "Python, SQL, Rust", "Outils", "Git, Docker, Typst, Linux", "Cloud", "AWS, GCP")
    assert "•" not in "".join(lines)


def test_skills_table_reads_each_label_before_its_own_items(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#skills({GROUPS}, form: "table")')
    order(lines, "Langages", "Python", "SQL", "Rust", "Outils", "Git", "Docker", "Typst", "Linux", "Cloud", "AWS", "GCP")


def test_skills_table_without_labels_keeps_item_order(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, '#skills(((none, ("a1", "b2", "c3", "d4", "e5")),), form: "table")')
    order(lines, "a1", "b2", "c3", "d4", "e5")


def _extractions(tmp_path: Path) -> dict[str, str]:
    """The text of cv.pdf (last `render`) read by every extractor available, whitespace-collapsed."""
    pdf = tmp_path / "cv.pdf"
    out = {m: " ".join(subprocess.run(["pdftotext", *flag, str(pdf), "-"], check=True, capture_output=True,
                                      text=True).stdout.split())
           for m, flag in (("pdftotext", []), ("pdftotext -layout", ["-layout"]))}
    try:
        from pypdf import PdfReader
    except ImportError:   # optional extractor
        return out
    out["pypdf"] = " ".join(" ".join(pg.extract_text() or "" for pg in PdfReader(pdf).pages).split())
    return out


def test_skills_table_is_one_group_per_row_for_every_extractor(tmp_path: Path) -> None:
    """Five groups: each label is immediately followed by its own comma-separated items, whatever the extractor."""
    groups = [(f"Lab{i}", [f"it{i}a", f"it{i}b", f"it{i}c"]) for i in range(5)]
    src = ", ".join(f'("{g}", ({", ".join(chr(34) + x + chr(34) for x in it)}))' for g, it in groups)
    render(tmp_path, f'#skills(({src}), form: "table")', lang="en")
    for name, text in _extractions(tmp_path).items():
        expected = " ".join(f"{g}: {', '.join(it)}" for g, it in groups)
        assert expected in text, f"{name}: {text!r}"


def test_skills_table_unequal_labels_and_in_skills_languages_never_split_columns(tmp_path: Path) -> None:
    """Regression (conv10 p5): unequal label widths stay row-wise in pdftotext, and languages(in-skills) keep commas."""
    src = ('#skills((("Consenting & Reporting", ("RMA consenting", "AEE reporting")), '
           '("Spatial", ("QGIS", "R")), '
           'languages((("English", "native"), ("Spanish", "conversational"), ("Māori", "basic")), '
           'form: "in-skills", label: "Languages")), form: "table")')
    render(tmp_path, src, lang="en")
    for name, text in _extractions(tmp_path).items():
        assert "Consenting & Reporting: RMA consenting, AEE reporting" in text, f"{name}: {text!r}"
        assert "Spatial: QGIS, R" in text, f"{name}: {text!r}"
        assert "Languages: English (native), Spanish (conversational), Māori (basic)" in text, f"{name}: {text!r}"


def test_skills_table_long_group_wraps_without_mixing_groups(tmp_path: Path) -> None:
    long = ", ".join(f'"item{i}word"' for i in range(40))
    render(tmp_path, f'#skills((("Big", ({long})), ("Next", ("n1", "n2"))), form: "table")', lang="en")
    for name, text in _extractions(tmp_path).items():
        assert re.search(r"Big:( item\d+word,)+ item\d+word Next: n1, n2", text), f"{name}: {text!r}"


def test_skills_table_unlabelled_keeps_group_order(tmp_path: Path) -> None:
    render(tmp_path, '#skills(((none, ("a1", "b2")), (none, ("c3", "d4"))), form: "table")')
    for name, text in _extractions(tmp_path).items():
        assert "a1, b2 c3, d4" in text, f"{name}: {text!r}"


def test_a_lone_string_is_one_item_not_its_characters(tmp_path: Path) -> None:
    for form in ("grid", "run", "table", "inline-label", "list", "marked-grid"):
        lines, _ = render(tmp_path, f'#skills((("L", "Python"), ("M", [Rust])), form: "{form}")')
        text = " ".join(lines)
        assert "Python" in text and "Rust" in text, (form, lines)


def test_a_language_given_as_a_bare_string_is_a_name_without_level(tmp_path: Path) -> None:
    for form in ("inline", "lines", "table"):
        lines, _ = render(tmp_path, f'#languages(("English", ("French", "B2")), form: "{form}")')
        text = " ".join(lines)
        assert "English" in text and "(n)" not in text and "E (" not in text, (form, lines)
        assert "French" in text and "B2" in text
    lines, _ = render(tmp_path, '#languages("English")')
    assert lines == ["English"]


def test_skills_run_separates_groups_and_items_without_dangling_middots(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#skills({GROUPS}, form: "run")')
    # every group's label runs in before its items (French colon rule), groups separated by semicolons
    assert re.fullmatch(
        r"Langages\s: Python, SQL, Rust; Outils\s: Git, Docker, Typst, Linux; Cloud\s: AWS, GCP", " ".join(lines)), lines


def test_skills_inline_label_uses_the_french_colon_rule(tmp_path: Path) -> None:
    fr, _ = render(tmp_path, f'#skills({GROUPS}, form: "inline-label")')
    assert re.fullmatch(r"Langages\s: Python, SQL, Rust", fr[0]), fr[0]   # French: a space before the colon (no-break in the source)
    en, _ = render(tmp_path, f'#skills({GROUPS}, form: "inline-label")', lang="en")
    assert en[0] == "Langages: Python, SQL, Rust"


def test_skills_list_is_one_item_per_line_without_markers(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#skills({GROUPS}, form: "list")')
    labels = [i for i, ln in enumerate(lines) if re.fullmatch(r"(Langages|Outils|Cloud)\s:", ln)]
    assert [lines[i][:-1].strip() for i in labels] == ["Langages", "Outils", "Cloud"]
    assert [ln for ln in lines if ln not in {lines[i] for i in labels}] == [
        "Python", "SQL", "Rust", "Git", "Docker", "Typst", "Linux", "AWS", "GCP"]


def test_skills_marked_grid_has_a_marker_per_group_in_row_order(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#skills({GROUPS}, form: "marked-grid")', lang="en")
    marked = [ln for ln in lines if ln.startswith("•")]
    assert [m.lstrip("• ") for m in marked] == [
        "Langages: Python, SQL, Rust", "Outils: Git, Docker, Typst, Linux", "Cloud: AWS, GCP",
    ]


def test_skills_marked_grid_long_item_wraps_inside_its_cell(tmp_path: Path) -> None:
    long = "Distributed systems design review facilitation and incident postmortem writing"
    lines, _ = render(tmp_path, f'#skills(((none, ("Alpha", "{long}", "Omega", "Beta")),), form: "marked-grid")')
    text = " ".join(lines)
    # the long item's words stay in order (wrapped inside its own column), and the neighbours keep theirs
    words = [w for w in re.split(r"\s+", text) if w and w != "•"]
    assert words[0] == "Alpha"
    idx = [words.index(w) for w in long.split()]
    assert idx == sorted(idx)
    assert words.index("Omega") > idx[-1] or words.index("Omega") < idx[0]
    assert words.index("Beta") > words.index("Alpha")


def test_languages_inline_is_one_line_with_dots(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#languages({LANGS})')
    order(lines, "Français (langue maternelle)", "Anglais (courant)", "Espagnol (notions)")
    assert len(lines) <= 3


def test_languages_lines_one_per_line(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#languages({LANGS}, form: "lines")')
    assert lines == ["Français — langue maternelle", "Anglais — courant", "Espagnol — notions"]


def test_languages_table_reads_each_language_then_its_level(tmp_path: Path) -> None:
    lines, _ = render(tmp_path, f'#languages({LANGS}, form: "table")')
    order(lines, "Français", "langue maternelle", "Anglais", "courant", "Espagnol", "notions")


def test_empty_inputs_render_nothing_and_do_not_fail(tmp_path: Path) -> None:
    for form in ("grid", "run", "table", "inline-label", "list", "marked-grid"):
        lines, axes = render(tmp_path, f'#skills(((none, ()), ("Vide", ())), form: "{form}")')
        assert lines == [] and {"axis": "skills-form", "value": form} in axes
    for form in ("inline", "lines", "table"):
        assert render(tmp_path, f"#languages((), form: \"{form}\")")[0] == []


def test_one_group_only(tmp_path: Path) -> None:
    for form in ("grid", "table", "inline-label"):
        lines, _ = render(tmp_path, f'#skills((("Seul", ("x1", "x2")),), form: "{form}")')
        order(lines, "Seul", "x1", "x2")


def test_unknown_form_is_refused(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        render(tmp_path, f'#skills({GROUPS}, form: "nope")')
