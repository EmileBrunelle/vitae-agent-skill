"""typst-py does not read TYPST_PACKAGE_PATH, TYPST_PACKAGE_CACHE_PATH or SOURCE_DATE_EPOCH, the CLI does: with the API
first, they are passed as `package_path` / `package_cache_path` (Compiler constructor) and `timestamp` (compile call), only
when set."""
import types
from pathlib import Path
from typing import ClassVar

import pytest
from vitae.verify import pdf
from vitae.verify.groups import query

VARS = ("TYPST_PACKAGE_PATH", "TYPST_PACKAGE_CACHE_PATH", "SOURCE_DATE_EPOCH")


class Recorder:
    init: ClassVar[list[dict[str, object]]] = []
    compiled: ClassVar[list[dict[str, object]]] = []

    def __init__(self, src: str = "", **kw: object) -> None:
        Recorder.init.append(kw)

    def compile_with_warnings(self, **kw: object) -> tuple[bytes, list[str]]:
        Recorder.compiled.append(kw)
        return b"%PDF", []

    def query(self, *_a: object, **_kw: object) -> str:
        return "[1]"

    def _eval(self, *_a: object, **_kw: object) -> str:
        return "[1]"
    eval = _eval


class _Typst(types.ModuleType):
    Compiler = Recorder


@pytest.fixture
def api(fake_typst, monkeypatch):
    for v in VARS:
        monkeypatch.delenv(v, raising=False)
    Recorder.init, Recorder.compiled = [], []
    fake_typst(api=_Typst("typst"))


def _typ(tmp_path: Path) -> str:
    src = tmp_path / "a.typ"
    src.write_text("x", encoding="utf-8")
    return str(src)


def test_set_variables_reach_the_compiler(api, monkeypatch, tmp_path):
    monkeypatch.setenv("TYPST_PACKAGE_PATH", "/pk")
    monkeypatch.setenv("TYPST_PACKAGE_CACHE_PATH", "/cache")
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    assert pdf.typst_compile(_typ(tmp_path), str(tmp_path / "a.pdf"), standards=True)[0]
    assert Recorder.init[-1]["package_path"] == "/pk" and Recorder.init[-1]["package_cache_path"] == "/cache"
    assert Recorder.compiled[-1]["timestamp"] == 1700000000


def test_query_gets_the_package_paths(api, monkeypatch, tmp_path):
    monkeypatch.setenv("TYPST_PACKAGE_PATH", "/pk")
    assert query.typst_values(_typ(tmp_path), "<m>") == [1]
    assert Recorder.init[-1]["package_path"] == "/pk"


def test_unset_variables_add_no_keyword(api, tmp_path):
    pdf.typst_compile(_typ(tmp_path), str(tmp_path / "a.pdf"), standards=True)
    assert not {"package_path", "package_cache_path"} & set(Recorder.init[-1])
    assert "timestamp" not in Recorder.compiled[-1]


def test_a_bad_epoch_is_ignored(api, monkeypatch, tmp_path):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "yesterday")
    assert pdf.typst_compile(_typ(tmp_path), str(tmp_path / "a.pdf"), standards=True)[0]
    assert "timestamp" not in Recorder.compiled[-1]
