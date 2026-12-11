"""tests/integration/verify_batch.py: the section splitting and the exit-code aggregation the drawn-lines gate relies on."""
import importlib.util
from collections.abc import Callable

import pytest
from _paths import REPO_ROOT

_spec = importlib.util.spec_from_file_location("verify_batch", REPO_ROOT / "tests" / "integration" / "verify_batch.py")
assert _spec is not None and _spec.loader is not None
vb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vb)


def out(*parts: tuple[str, list[str]]) -> str:
    return "\n".join(line for name, body in parts for line in [vb.banner(name), *body]) + "\n"


def test_each_file_gets_the_lines_between_its_banner_and_the_next() -> None:
    text = out(("a.typ", ["OK  x", "FAIL  y"]), ("b.typ", ["WARN  z"]), ("c.typ", ["OK  last"]))
    assert vb.split_sections(text, ["a.typ", "b.typ", "c.typ"]) == {
        "a.typ": "OK  x\nFAIL  y", "b.typ": "WARN  z", "c.typ": "OK  last"}


def test_an_empty_section_exists_and_is_empty() -> None:
    sections = vb.split_sections(out(("a.typ", []), ("b.typ", ["OK  b"])), ["a.typ", "b.typ"])
    assert sections == {"a.typ": "", "b.typ": "OK  b"}


def test_a_file_whose_banner_never_came_has_no_section() -> None:
    sections = vb.split_sections(out(("a.typ", ["OK  a"])), ["a.typ", "b.typ"])
    assert "b.typ" not in sections and sections["a.typ"] == "OK  a"


def test_lines_of_an_unrequested_banner_are_not_given_to_the_previous_file() -> None:
    sections = vb.split_sections(out(("a.typ", ["OK  a"]), ("other.typ", ["FAIL  not a's"])), ["a.typ"])
    assert sections == {"a.typ": "OK  a"}


def test_a_name_that_prefixes_another_does_not_swallow_it() -> None:
    sections = vb.split_sections(out(("a.typ", ["1"]), ("a.typ.bak", ["2"])), ["a.typ", "a.typ.bak"])
    assert sections == {"a.typ": "1", "a.typ.bak": "2"}


def runner(rcs: dict[str, int | BaseException]) -> Callable[[str], int]:
    def check(f: str) -> int:
        r = rcs[f]
        if isinstance(r, BaseException):
            raise r
        print(f"OK  {f}")
        return r
    return check


def test_exit_status_is_the_highest_and_every_file_runs(capsys: pytest.CaptureFixture[str]) -> None:
    assert vb.run_files(["a", "b", "c"], runner({"a": 0, "b": 1, "c": 0})) == 1
    assert vb.run_files(["a", "b"], runner({"a": 0, "b": 0})) == 0
    assert vb.run_files([], runner({})) == 0
    text = capsys.readouterr().out
    assert vb.split_sections(text, ["a", "b", "c"])["c"] == "OK  c\n" + vb.verdict("c", 0)


def test_a_crash_is_reported_in_its_own_section_and_the_next_file_still_runs(capsys: pytest.CaptureFixture[str]) -> None:
    rc = vb.run_files(["a", "b", "c"], runner({"a": 0, "b": ValueError("boom"), "c": 0}))
    sections = vb.split_sections(capsys.readouterr().out, ["a", "b", "c"])
    assert rc == 1
    assert sections["a"] == "OK  a\n" + vb.verdict("a", 0) and sections["c"] == "OK  c\n" + vb.verdict("c", 0)
    assert sections["b"] == "FAIL  batch: ValueError: boom\n" + vb.verdict("b", 1)


def test_a_crash_in_the_last_file_still_fails_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert vb.run_files(["a", "b"], runner({"a": 0, "b": RuntimeError("x")})) == 1
    assert "FAIL  batch: RuntimeError: x" in vb.split_sections(capsys.readouterr().out, ["b"])["b"]


def test_a_system_exit_is_the_files_status_not_the_runs(capsys: pytest.CaptureFixture[str]) -> None:
    assert vb.run_files(["a", "b"], runner({"a": SystemExit(2), "b": 0})) == 2
    s = vb.split_sections(capsys.readouterr().out, ["a", "b"])
    assert s["b"] == "OK  b\n" + vb.verdict("b", 0)
    assert "FAIL  batch: exit 2" in s["a"]
    assert vb.run_files(["a"], runner({"a": SystemExit("refused")})) == 1
    assert "FAIL  batch: refused" in capsys.readouterr().out


def test_system_exit_none_is_success_like_the_interpreter(capsys: pytest.CaptureFixture[str]) -> None:
    assert vb.run_files(["a"], runner({"a": SystemExit(None)})) == 0
    out = vb.split_sections(capsys.readouterr().out, ["a"])["a"]
    assert "FAIL" not in out.replace("CASE FAIL", "") and out.endswith(vb.verdict("a", 0))


def test_every_section_ends_with_its_verdict_line(capsys: pytest.CaptureFixture[str]) -> None:
    vb.run_files(["a", "b"], runner({"a": 0, "b": 1}))
    s = vb.split_sections(capsys.readouterr().out, ["a", "b"])
    assert s["a"].endswith(vb.verdict("a", 0)) and s["b"].endswith(vb.verdict("b", 1))
    assert vb.verdict("b", 1).startswith(vb.VERDICT_FAIL)

