"""evals/run_triggers.py: a non-zero exit is an ERROR unless the adapter's `completed` hook accepts it;
the claude adapter accepts exit 1 only when the last result event is `error_max_turns`."""
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

import pytest

EVALS = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS))
import run_triggers  # noqa: E402
from adapters import claude  # noqa: E402

_TOOL: Mapping[str, object] = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "vitae"}}]}}


def _result(subtype: str) -> Mapping[str, object]:
    return {"type": "result", "subtype": subtype, "is_error": True}


def _transcript(*events: Mapping[str, object]) -> str:
    return "\n".join(json.dumps(e) for e in events) + "\n"


class _Fake(ModuleType):
    """Adapter stand-in: runs a child that prints `stdout` and exits with `code`."""

    def __init__(self, stdout: str, code: int, hook: bool) -> None:
        super().__init__("fake")
        self._script = f"import sys; sys.stdout.write({stdout!r}); sys.exit({code})"
        if hook:
            self.completed = claude.completed

    def command(self, _query: str, _workdir: Path) -> list[str]:
        return [sys.executable, "-c", self._script]


def _adapter(stdout: str, code: int, hook: bool) -> _Fake:
    return _Fake(stdout, code, hook)


@pytest.mark.parametrize(("code", "events", "ok"), [
    (1, (_TOOL, _result("error_max_turns")), True),
    (1, (_TOOL, _result("error_during_execution")), False),
    (1, (_TOOL,), False),
    (2, (_TOOL, _result("error_max_turns")), False),
    (0, (_TOOL, _result("success")), True),
])
def test_claude_completed(code: int, events: tuple[Mapping[str, object], ...], ok: bool) -> None:
    assert claude.completed(code, _transcript(*events)) is ok


def test_max_turns_exit_is_counted(tmp_path: Path) -> None:
    text = _transcript(_TOOL, _result("error_max_turns"))
    assert run_triggers.run_one(_adapter(text, 1, True), tmp_path, "q") is None
    assert claude.triggered((tmp_path / "out.txt").read_text(encoding="utf-8"))


def test_other_nonzero_exit_stays_error(tmp_path: Path) -> None:
    text = _transcript(_TOOL, _result("error_during_execution"))
    assert "exit code 1" in str(run_triggers.run_one(_adapter(text, 1, True), tmp_path, "q"))
    assert not (tmp_path / "out.txt").exists()


def test_without_hook_nonzero_is_error(tmp_path: Path) -> None:
    text = _transcript(_TOOL, _result("error_max_turns"))
    assert "exit code 1" in str(run_triggers.run_one(_adapter(text, 1, False), tmp_path, "q"))


def test_empty_output_is_error_even_with_exit_zero(tmp_path: Path) -> None:
    assert "empty output" in str(run_triggers.run_one(_adapter("", 0, True), tmp_path, "q"))
