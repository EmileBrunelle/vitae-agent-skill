"""The typst-py route is in-process, yet bounded by the limit the CLI route has (`proc.TYPST_S`): a hung compile or query
ends as the same ToolTimeout, which `proc.guarded` turns into `FAIL  typst compile timed out after N s`. The fake
Compiler sleeps past a tiny monkeypatched limit."""
import threading
import time
import types
from pathlib import Path
from typing import ClassVar

import pytest
from vitae.core import proc
from vitae.verify import pdf
from vitae.verify.groups import query

SLEEP = 3.0
LIMIT = 0.2


class SlowCompiler:
    finished: ClassVar[list[str]] = []

    def __init__(self, src: str, **_kw: object) -> None:
        self.src = src

    def compile_with_warnings(self, **_kw: object) -> tuple[bytes, list[str]]:
        time.sleep(SLEEP)
        SlowCompiler.finished.append("compile")
        return b"%PDF", []

    def query(self, *_a: object, **_kw: object) -> str:
        time.sleep(SLEEP)
        return "[1]"

    def _eval(self, *_a: object, **_kw: object) -> str:
        time.sleep(SLEEP)
        return "[1]"
    eval = _eval


class _Typst(types.ModuleType):
    Compiler = SlowCompiler


@pytest.fixture
def slow_api(fake_typst, monkeypatch):
    fake_typst(api=_Typst("typst"))
    monkeypatch.setattr(proc, "TYPST_S", LIMIT)
    SlowCompiler.finished = []


def _typ(tmp_path: Path) -> str:
    src = tmp_path / "a.typ"
    src.write_text("hello", encoding="utf-8")
    return str(src)


def test_a_hung_api_compile_is_a_tool_timeout(slow_api, tmp_path):
    started = time.monotonic()
    with pytest.raises(proc.ToolTimeout, match=r"typst compile timed out after 0\.2 s"):
        pdf.typst_compile(_typ(tmp_path), str(tmp_path / "a.pdf"), standards=True)
    assert time.monotonic() - started < SLEEP / 2


def test_a_hung_api_query_is_a_tool_timeout(slow_api, tmp_path):
    with pytest.raises(proc.ToolTimeout, match=r"typst query timed out after 0\.2 s"):
        query.typst_values(_typ(tmp_path), "<m>")


def test_the_timeout_ends_as_a_fail_line(slow_api, tmp_path, capsys):
    with pytest.raises(SystemExit) as ei:
        proc.guarded(lambda: pdf.compile_pdf(_typ(tmp_path), str(tmp_path / "a.pdf")))
    assert ei.value.code == 1
    assert "FAIL  typst compile timed out after 0.2 s" in capsys.readouterr().out


def test_a_fast_api_call_is_unchanged(fake_typst, tmp_path):
    class Fast(SlowCompiler):
        def compile_with_warnings(self, **_kw: object) -> tuple[bytes, list[str]]:
            return b"%PDF", ["careful"]

    class Mod(_Typst):
        Compiler = Fast

    fake_typst(api=Mod("typst"))
    ok, text = pdf.typst_compile(_typ(tmp_path), str(tmp_path / "a.pdf"), standards=True)
    assert ok and text == "careful"


def test_call_bounded_reraises_the_callee_error_unchanged():
    def boom() -> int:
        raise RuntimeError("typst said no")

    with pytest.raises(RuntimeError, match="typst said no"):
        proc.call_bounded(boom, 5, name="typst compile")


def test_call_bounded_runs_in_a_daemon_thread():
    seen: list[bool] = []
    proc.call_bounded(lambda: seen.append(threading.current_thread().daemon), 5, name="x")
    assert seen == [True]




def test_a_missing_source_reads_as_the_cli_says_it(fake_typst, tmp_path):
    fake_typst(api=_Typst("typst"))
    ok, err = pdf.typst_compile(str(tmp_path / "nope.typ"), str(tmp_path / "a.pdf"), standards=True)
    assert not ok and err == f"error: input file not found (searched at {tmp_path / 'nope.typ'})\n"


def test_after_one_timeout_later_api_calls_fail_at_once(slow_api, tmp_path):
    typ = _typ(tmp_path)
    with pytest.raises(proc.ToolTimeout):
        pdf.typst_compile(typ, str(tmp_path / "a.pdf"), standards=True)
    started = time.monotonic()
    with pytest.raises(proc.ApiHung, match=r"typst-py hung earlier.*VITAE_TYPST=cli"):
        pdf.typst_compile(typ, str(tmp_path / "b.pdf"), standards=True)
    with pytest.raises(proc.ApiHung):
        query.typst_values(typ, "<m>")
    assert time.monotonic() - started < LIMIT   # no second wait of the limit
