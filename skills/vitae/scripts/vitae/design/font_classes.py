"""Typographic class of every Latin face in the font pools (basis: ATypI, Vox-ATypI classification; Google Fonts category and designer descriptions). Data plus two lookups."""

from __future__ import annotations

from typing import Literal, TypeAlias, get_args

from vitae.design.fonts import installed_face
from vitae.design.tables import FONTS

FontClass: TypeAlias = Literal[
    "geometric", "grotesque", "humanist", "condensed-display", "text-serif", "classic-serif", "mono"
]
FONT_CLASSES: tuple[FontClass, ...] = get_args(FontClass)

# Faces of non-Latin scripts: installed for the script coverage, never drawn for a Latin heading, so not classified.
NON_LATIN = frozenset(
    {"Noto Naskh Arabic", "Noto Sans Arabic", "Noto Sans Devanagari", "Noto Sans Hebrew", "Noto Sans Thai"}
)

# Judgment calls: Vazirmatn is classified (not excluded): its Latin glyphs are Roboto-derived and keyline-corporate
# draws it as a Latin display face; Adwaita Sans is an Inter derivative (grotesque, not humanist like Cantarell); IBM Plex Sans follows
# Franklin Gothic (grotesque); Red Hat Text shares Red Hat Display's skeleton (geometric); STIX Two Text, Libertinus
# Serif and the Times clones (Liberation Serif, Nimbus Roman) are classic old-style/transitional, not screen text serifs.
FACE_CLASS: dict[str, FontClass] = {
    **dict.fromkeys(
        (
            "DM Sans",
            "Manrope",
            "Montserrat",
            "Outfit",
            "Red Hat Display",
            "Red Hat Text",
            "Sora",
            "URW Gothic",
            "Unbounded",
        ),
        "geometric",
    ),
    **dict.fromkeys(
        (
            "Adwaita Sans",
            "Archivo",
            "Bricolage Grotesque",
            "Chivo",
            "Familjen Grotesk",
            "Geist",
            "Hanken Grotesk",
            "IBM Plex Sans",
            "Instrument Sans",
            "Karla",
            "Liberation Sans",
            "Libre Franklin",
            "Nimbus Sans",
            "Onest",
            "Public Sans",
            "Schibsted Grotesk",
            "Space Grotesk",
            "Vazirmatn",
            "Work Sans",
        ),
        "grotesque",
    ),
    **dict.fromkeys(
        ("Cantarell", "Carlito", "Fira Sans", "Noto Sans", "Open Sans", "PT Sans", "Source Sans 3"), "humanist"
    ),
    **dict.fromkeys(("Big Shoulders Display", "Fira Sans Condensed"), "condensed-display"),
    **dict.fromkeys(
        (
            "Alegreya",
            "Caladea",
            "Crimson Pro",
            "Newsreader",
            "Noto Serif",
            "Piazzolla",
            "PT Serif",
            "Source Serif 4",
            "Spectral",
        ),
        "text-serif",
    ),
    **dict.fromkeys(
        ("C059", "Liberation Serif", "Libertinus Serif", "Nimbus Roman", "P052", "STIX Two Text", "URW Bookman"),
        "classic-serif",
    ),
    **dict.fromkeys(
        (
            "Adwaita Mono",
            "DejaVu Sans Mono",
            "Fira Mono",
            "Geist Mono",
            "IBM Plex Mono",
            "JetBrains Mono",
            "Noto Sans Mono",
            "Red Hat Mono",
            "Source Code Pro",
        ),
        "mono",
    ),
}


def display_class(family: str) -> FontClass:
    """Class of a design family's own display face (the first face of its display pool)."""
    return FACE_CLASS[FONTS[family]["display"][0][0]]


def installed_of_class(cls: FontClass, have: set[str]) -> list[str]:
    """Installed faces of class `cls`, sorted, under the name Typst reports in `have` ("Newsreader 16pt")."""
    return sorted({got for name, c in FACE_CLASS.items() if c == cls and (got := installed_face(name, have))})
