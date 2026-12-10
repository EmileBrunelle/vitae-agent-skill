"""Font classes: every pooled face has exactly one class, the CI font set covers each class, lookups behave."""

import pytest
from _paths import REPO_ROOT, ROOT
from vitae.design.font_classes import (
    FACE_CLASS,
    FONT_CLASSES,
    NON_LATIN,
    FontClass,
    display_class,
    installed_of_class,
)
from vitae.design.tables import FAMILIES, FONTS

CI_FONTS = {n for n in (REPO_ROOT / ".github/actions/fonts/families.txt").read_text(encoding="utf-8").splitlines() if n}
CI_FONTS |= {"DejaVu Sans Mono", "Libertinus Serif"}  # embedded in Typst
POOLED = {n for p in FONTS.values() for pool in (p["display"], p["body"], p.get("mono", [])) for n, _ in pool}
# Classes with fewer than two faces in the CI font set (a heading draw of that class has no alternative there).
THIN_IN_CI = {"condensed-display"}


def test_every_pooled_face_is_classified_or_excluded() -> None:
    missing = POOLED - NON_LATIN - FACE_CLASS.keys()
    assert not missing, f"add a class in font_classes.FACE_CLASS: {sorted(missing)}"


def test_every_ci_face_is_classified_or_excluded() -> None:
    assert not CI_FONTS - NON_LATIN - FACE_CLASS.keys()


def test_non_latin_faces_are_not_classified() -> None:
    assert not NON_LATIN & FACE_CLASS.keys()


def test_each_face_has_one_known_class() -> None:
    # a dict key is unique by construction: a face listed in two groups would silently keep the last one, so the
    # source must not repeat a name across groups
    src = (ROOT / "scripts/vitae/design/font_classes.py").read_text(encoding="utf-8")
    body = src.split("FACE_CLASS:")[1].split("def display_class")[0]
    quoted = [w.split('"')[0] for w in body.split('"')[1::2]]
    names = [q for q in quoted if q not in FONT_CLASSES]
    assert len(names) == len(set(names)) == len(FACE_CLASS)
    assert set(FACE_CLASS.values()) <= set(FONT_CLASSES)


def test_no_unused_mapping() -> None:
    stale = FACE_CLASS.keys() - POOLED - CI_FONTS
    assert not stale, f"classified but in no pool nor CI set: {sorted(stale)}"


@pytest.mark.parametrize("cls", FONT_CLASSES)
def test_class_has_two_installed_faces_in_ci_or_is_documented_thin(cls: FontClass) -> None:
    n = len(installed_of_class(cls, CI_FONTS))
    if cls in THIN_IN_CI:
        assert n < 2, f"{cls} is no longer thin: drop it from THIN_IN_CI"
    else:
        assert n >= 2, f"{cls}: {n} installed face(s) in the CI set"


@pytest.mark.parametrize(
    ("family", "cls"), [("mono-technical", "mono"), ("editorial-serif", None), ("swiss-grid", None)]
)
def test_display_class_of_family(family: str, cls: FontClass | None) -> None:
    first = FONTS[family]["display"][0][0]
    assert display_class(family) == FACE_CLASS[first]
    if cls:
        assert display_class(family) == cls


def test_display_class_covers_every_family() -> None:
    assert {display_class(f) for f in FAMILIES} <= set(FONT_CLASSES)


def test_display_class_unknown_family_raises() -> None:
    with pytest.raises(KeyError):
        display_class("no-such-family")


def test_installed_of_class_matches_optical_size_names_and_skips_missing() -> None:
    assert installed_of_class("text-serif", {"Newsreader 16pt", "Noto Serif", "Montserrat"}) == [
        "Newsreader 16pt",
        "Noto Serif",
    ]
    assert installed_of_class("mono", set()) == []
    assert installed_of_class("geometric", {"Noto Serif"}) == []


def test_installed_of_class_is_sorted_and_class_pure() -> None:
    got = installed_of_class("grotesque", CI_FONTS)
    assert got == sorted(got)
    assert all(FACE_CLASS[g] == "grotesque" for g in got)
