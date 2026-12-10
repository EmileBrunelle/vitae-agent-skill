"""No invisible or hidden Unicode in what the agent reads (hidden-instruction vector): zero-width, bidi
controls, tag characters, variation selectors, any other format (Cf) character, C0/C1 controls other than
newline and tab. A static scan of the shipped text files; the allowlist is explicit and checked for staleness."""
import pathlib
import unicodedata

import pytest

pytestmark = pytest.mark.markdown
ROOT = pathlib.Path(__file__).resolve().parents[2] / "skills" / "vitae"
TREES = ("references", "templates", "scripts")
SUFFIXES = {".md", ".typ", ".toml", ".yaml", ".yml", ".json", ".txt", ".py"}
# (posix path relative to the skill root, codepoint) -> why it is legitimate. Measured 2026-12-10: no hits.
ALLOWED: dict[tuple[str, int], str] = {}


def _hidden(ch: str) -> bool:
    cp = ord(ch)
    return (unicodedata.category(ch) in {"Cf", "Cc", "Co", "Cn"} and ch not in "\n\t") \
        or 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF


def _hits(sources: dict[str, str]) -> set[tuple[str, int]]:
    return {(rel, ord(ch)) for rel, text in sources.items() for ch in set(text) if _hidden(ch)}


def _sources() -> dict[str, str]:
    paths = [ROOT / "SKILL.md"] + [p for t in TREES for p in (ROOT / t).rglob("*") if p.is_file()]
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8")
            for p in paths if p.suffix in SUFFIXES and "__pycache__" not in p.parts}


def test_no_hidden_unicode_outside_the_allowlist():
    sources = _sources()
    assert len(sources) > 50, "scan found too few files"
    unexpected = sorted(_hits(sources) - set(ALLOWED))
    assert unexpected == [], [(rel, f"U+{cp:04X}") for rel, cp in unexpected]


def test_every_allowlisted_pair_is_still_present():
    """Guards the allowlist from going stale: a pair that no longer occurs must be dropped."""
    stale = sorted(set(ALLOWED) - _hits(_sources()))
    assert stale == []


def test_the_scan_catches_each_family():
    for ch in ("​", "‍", "⁠", "﻿", "‮", "⁦", "‏", "؜", "\U000e0041",
               "️", "\U000e0100", "­", "\x00", "\x1b", "\x85", "\r"):
        assert _hits({"a.md": f"x{ch}y"}) == {("a.md", ord(ch))}, hex(ord(ch))
    assert _hits({"a.md": "plain\n\ttext é 日本 العربية"}) == set()
