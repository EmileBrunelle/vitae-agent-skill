"""The typst-py font store is built once per (module, TYPST_FONT_PATHS) and handed to every Compiler, so a Compiler
does not rescan the system fonts (~40 ms each); a Fonts() that fails degrades to the plain `font_paths` list."""
import types
from pathlib import Path
from collections.abc import Iterator
from typing import ClassVar

import pytest
from vitae.core import env
from vitae.verify import pdf
from vitae.verify.groups import query


class CountingFonts:
    built: ClassVar[list[dict[str, object]]] = []

    def __init__(self, **kw: object) -> None:
        CountingFonts.built.append(kw)

    def families(self) -> list[str]:
        return ["Fake"]


class FailingFonts:
    def __init__(self, **_kw: object) -> None:
        raise RuntimeError("font scan failed")


def _mod(fonts: type) -> types.ModuleType:
    mod = types.ModuleType("fake_typst")
    mod.__dict__["Fonts"] = fonts
    return mod


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    CountingFonts.built = []
    env._FONT_STORES.clear()
    monkeypatch.delenv("TYPST_FONT_PATHS", raising=False)
    yield
    env._FONT_STORES.clear()


def test_store_is_built_once_and_shared() -> None:
    mod = _mod(CountingFonts)
    first = env.typst_compiler_kw(mod)["font_paths"]
    second = env.typst_compiler_kw(mod)["font_paths"]
    assert first is second
    assert env.typst_fonts_store(mod) is first
    assert len(CountingFonts.built) == 1
    assert CountingFonts.built[0] == {"include_system_fonts": True, "font_paths": []}


def test_changed_font_paths_build_a_new_store(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _mod(CountingFonts)
    plain = env.typst_fonts_store(mod)
    monkeypatch.setenv("TYPST_FONT_PATHS", "/some/fonts")
    other = env.typst_fonts_store(mod)
    assert other is not plain
    assert CountingFonts.built[-1]["font_paths"] == ["/some/fonts"]
    assert env.typst_fonts_store(mod) is other


def test_failing_fonts_degrades_to_the_path_list(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _mod(FailingFonts)
    assert env.typst_compiler_kw(mod) == {}
    monkeypatch.setenv("TYPST_FONT_PATHS", "/some/fonts")
    assert env.typst_compiler_kw(mod) == {"font_paths": ["/some/fonts"]}
    with pytest.raises(RuntimeError):
        env.typst_fonts_store(mod)


class OsErrorFonts:
    def __init__(self, **_kw: object) -> None:
        raise OSError("unreadable font dir")


def test_oserror_and_missing_fonts_degrade_and_are_not_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TYPST_FONT_PATHS", "/some/fonts")
    bad = _mod(OsErrorFonts)
    assert env.typst_compiler_kw(bad) == {"font_paths": ["/some/fonts"]}
    no_fonts = types.ModuleType("compile_only")   # a wheel without Fonts
    assert env.typst_compiler_kw(no_fonts) == {"font_paths": ["/some/fonts"]}
    assert env._FONT_STORES == {}


class RecordingCompiler:
    seen: ClassVar[list[dict[str, object]]] = []

    def __init__(self, _src: str, **kw: object) -> None:
        RecordingCompiler.seen.append(kw)

    def compile_with_warnings(self, **_kw: object) -> tuple[bytes, list[str]]:
        return b"%PDF", []

    def query(self, *_a: object, **_k: object) -> str:
        return "[1]"


def _recording_mod() -> types.ModuleType:
    RecordingCompiler.seen = []
    mod = _mod(CountingFonts)
    mod.__dict__["Compiler"] = RecordingCompiler
    return mod


def test_typst_compile_passes_the_shared_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mod = _recording_mod()
    monkeypatch.setattr(pdf, "typst_route", lambda: env.TypstRoute("api", "api", mod, env.TypstPyCaps()))
    src = tmp_path / "a.typ"
    src.write_text("x", encoding="utf-8")
    ok, _ = pdf._typst_compile(str(src), str(tmp_path / "a.pdf"), fmt="pdf", standards=False)
    assert ok
    assert RecordingCompiler.seen[0]["font_paths"] is env.typst_fonts_store(mod)


def test_values_py_passes_the_shared_store(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _recording_mod()
    monkeypatch.setattr(query, "typst_py", lambda: mod)
    monkeypatch.setattr(query, "typst_route", lambda: env.TypstRoute("api", "api", mod, env.TypstPyCaps()))
    for root in (None, "/r"):
        RecordingCompiler.seen = []
        query._values_py("a.typ", "<x>", root)
        assert RecordingCompiler.seen[0]["font_paths"] is env.typst_fonts_store(mod)
