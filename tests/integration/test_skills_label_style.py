"""skills(label-style:, label-gap:): label looks per form, default unchanged, ATS linearity kept, geometry of the gap."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("typst", "pdftotext")),
                                reason="typst CLI / poppler missing")

HEAD = ('#import "lib.typ": *\n#set page(paper: "a4", margin: 2cm)\n#set text(size: 10pt, lang: "en")\n')
GROUPS = '(("Languages", ("Python", "Rust")), ("Tools", ("Git", "Docker")))'


def _build(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    (tmp_path / "cv.typ").write_text(HEAD + body, encoding="utf-8")
    return subprocess.run(["typst", "compile", str(tmp_path / "cv.typ"), str(tmp_path / "cv.pdf")],
                          capture_output=True, text=True, check=False)


def _text(tmp_path: Path, args: str) -> str:
    r = _build(tmp_path, f"#skills({GROUPS}{args})")
    assert r.returncode == 0, r.stderr
    return subprocess.run(["pdftotext", str(tmp_path / "cv.pdf"), "-"], check=True, capture_output=True, text=True).stdout


def _words(tmp_path: Path) -> dict[str, float]:
    html = subprocess.run(["pdftotext", "-bbox", str(tmp_path / "cv.pdf"), "-"], check=True, capture_output=True,
                          text=True).stdout
    return {w: float(y) for y, w in re.findall(r'<word xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">([^<]*)</word>', html)}


FORMS = ["grid", "inline-label", "table", "marked-grid"]


@pytest.mark.parametrize("form", FORMS)
def test_default_equals_explicit_bold(tmp_path: Path, form: str) -> None:
    a = _text(tmp_path, f', form: "{form}"')
    b = _text(tmp_path, f', form: "{form}", label-style: "bold", label-gap: 0.18em')
    assert a == b
    assert "Languages" in a and "Python, Rust" in a


@pytest.mark.parametrize("form", FORMS)
def test_caps_is_uppercase_real_text_with_items_unchanged(tmp_path: Path, form: str) -> None:
    t = _text(tmp_path, f', form: "{form}", label-style: "caps"')
    assert "LANGUAGES" in t and "TOOLS" in t
    assert "Languages" not in t
    assert "Python, Rust" in t and "Git, Docker" in t      # items on their own, untouched


@pytest.mark.parametrize("style", ["accent", "muted"])
@pytest.mark.parametrize("form", FORMS)
def test_accent_and_muted_keep_text_identical(tmp_path: Path, form: str, style: str) -> None:
    acc = ', accent: rgb("#c0392b")' if style == "accent" else ""
    assert _text(tmp_path, f', form: "{form}", label-style: "{style}"{acc}') == _text(tmp_path, f', form: "{form}"')


def _svg(tmp_path: Path, body: str) -> str:
    r = _build(tmp_path, body)
    assert r.returncode == 0, r.stderr
    subprocess.run(["typst", "compile", "--format", "svg", str(tmp_path / "cv.typ"), str(tmp_path / "cv.svg")], check=True)
    return (tmp_path / "cv.svg").read_text().lower()


@pytest.mark.parametrize("form", FORMS)
def test_accent_param_colours_label_without_any_role(tmp_path: Path, form: str) -> None:
    assert "#c0392b" in _svg(tmp_path, f'#skills({GROUPS}, form: "{form}", label-style: "accent", accent: rgb("#c0392b"))')
    assert "#c0392b" not in _svg(tmp_path, f'#skills({GROUPS}, form: "{form}", accent: rgb("#c0392b"))')


def test_accent_without_any_accent_is_an_error_not_plain_bold(tmp_path: Path) -> None:
    r = _build(tmp_path, f'#skills({GROUPS}, label-style: "accent")')
    assert r.returncode != 0 and "needs an accent" in r.stderr


def test_accent_uses_role_accent_and_muted_is_grey(tmp_path: Path) -> None:
    # colour evidence: rasterise and look for a red-dominant pixel (accent) / none (muted, bold)
    def has_red(style: str, pre: str) -> bool:
        _build(tmp_path, f'{pre}#skills({GROUPS}, label-style: "{style}")')
        subprocess.run(["typst", "compile", "--format", "svg", str(tmp_path / "cv.typ"), str(tmp_path / "cv.svg")], check=True)
        return "#c0392b" in (tmp_path / "cv.svg").read_text().lower()
    role = '#set-accent-role("decor", accent: rgb("#c0392b"))\n'
    assert has_red("accent", role)
    assert not has_red("bold", role)
    assert not has_red("muted", role)
    # muted: grey ink #6e6e6e (luma 110), not the body black
    _build(tmp_path, f'#skills({GROUPS}, label-style: "muted")')
    subprocess.run(["typst", "compile", "--format", "svg", str(tmp_path / "cv.typ"), str(tmp_path / "cv.svg")], check=True)
    assert "#6e6e6e" in (tmp_path / "cv.svg").read_text().lower()


@pytest.mark.parametrize("bad", ["fancy", "Bold", ""])
def test_unknown_label_style_panics(tmp_path: Path, bad: str) -> None:
    r = _build(tmp_path, f'#skills({GROUPS}, label-style: "{bad}")')
    assert r.returncode != 0
    assert "label-style must be one of" in r.stderr


def test_label_gap_moves_items_down(tmp_path: Path) -> None:
    def item_y(gap: str) -> tuple[float, float]:
        _text(tmp_path, f', label-gap: {gap}')
        w = _words(tmp_path)
        return w["Python,"], w["Git,"]
    (t1, t2), (w1, w2) = item_y("0.18em"), item_y("1em")
    assert abs((w1 - t1) - 8.2) < 0.3        # (1em - 0.18em) at 10pt
    assert abs((w2 - t2) - 16.4) < 0.5       # second group shifts twice as much (two wider gaps above it)
    # label-gap has no effect on the inline-label form
    a = _text(tmp_path, ', form: "inline-label"')
    b = _text(tmp_path, ', form: "inline-label", label-gap: 2em')
    assert a == b


@pytest.mark.parametrize("form", ["run", "list"])
def test_run_and_list_keep_every_group_label(tmp_path: Path, form: str) -> None:
    t = _text(tmp_path, f', form: "{form}"')
    assert "Languages" in t and "Tools" in t
    assert "Python" in t and "Docker" in t
    caps = _text(tmp_path, f', form: "{form}", label-style: "caps"')
    assert "LANGUAGES" in caps and "TOOLS" in caps


@pytest.mark.parametrize("form", ["run", "list"])
def test_run_and_list_unlabelled_group_has_no_label(tmp_path: Path, form: str) -> None:
    r = _build(tmp_path, f'#skills(((none, ("Solo",)), ("Tools", ("Git",))), form: "{form}")')
    assert r.returncode == 0, r.stderr
    t = subprocess.run(["pdftotext", str(tmp_path / "cv.pdf"), "-"], check=True, capture_output=True, text=True).stdout
    assert "Solo" in t and "Tools" in t and "none" not in t


def test_list_form_label_never_stranded_from_first_item(tmp_path: Path) -> None:
    """form "list": at a page break the "Label:" line moves with its first item instead of ending the page alone."""
    # A4 minus 2 cm margins leaves ~753 pt; filling all but ~one line leaves room for the label, not for label + item.
    for fill in range(700, 760, 4):
        r = _build(tmp_path, f'#v({fill}pt)\n#skills((("Languages", ("Python", "Rust")),), form: "list")')
        assert r.returncode == 0, r.stderr
        pages = subprocess.run(["pdftotext", str(tmp_path / "cv.pdf"), "-"], check=True, capture_output=True,
                               text=True).stdout.split("\f")
        label_pages = [i for i, p in enumerate(pages) if "Languages:" in p]
        item_pages = [i for i, p in enumerate(pages) if "Python" in p]
        assert label_pages == item_pages, f"label stranded from its first item at fill={fill}pt"
