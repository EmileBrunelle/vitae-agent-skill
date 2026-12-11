"""The one place a subprocess is spawned: every call has a wall-clock bound, and a timeout is a typed failure.

A hung `typst` or poppler tool must end as a clean gate FAIL (one message naming the tool and the limit), never as a
hang and never as a traceback. `run` wraps `subprocess.run` with the bound and raises `ToolTimeout` (a
`subprocess.SubprocessError`, so a site that already catches that, or `OSError`-style failures next to it, folds the
timeout into its own failure path). A site with no failure path of its own lets it reach `guarded`, which the entry
points wrap: it prints `FAIL  <message>` and exits 1. A test (tests/unit/test_subprocess_timeouts.py) forbids any
other `subprocess.run` / `Popen` / `check_output` call under scripts/, so a new site cannot skip the bound. On a timeout
the whole process tree is killed (POSIX: the child leads its own process group). The typst-py route runs in-process and
is not bounded by these limits.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")

TYPST_S = 300           # typst compile / query / eval: a large CV with many fonts compiles in seconds; this is the hang bound
POPPLER_S = 120         # pdfinfo, pdftotext, pdfdetach, pdftoppm on one CV (a 300 dpi page raster is the slowest)
PROBE_S = 20            # version / font-list probes (`typst --version`, `typst fonts`)
# verify.py re-run by `verify.py --all`: its own children run one after another (one compile, a few queries,
# poppler passes), each bounded above; this covers a full run with margin, so only a hung child is cut.
RERUN_S = 3 * TYPST_S


class ToolTimeout(subprocess.SubprocessError):
    """A spawned tool ran past its wall-clock limit and was killed. `str()` is the gate message."""

    def __init__(self, name: str, limit: float) -> None:
        super().__init__(f"{name} timed out after {limit:g} s (killed; the tool hung or the input is pathological)")
        self.tool, self.limit = name, limit


class ApiHung(ToolTimeout):
    """A typst-py call timed out earlier in this process: its thread still runs and cannot be killed, so later API calls
    fail at once with this instead of each waiting a full limit."""

    def __init__(self, name: str, limit: float) -> None:
        super().__init__(name, limit)
        self.args = (f"{name}: typst-py hung earlier in this run (its thread is still running), so it is not called again; "
                     "set VITAE_TYPST=cli to use the typst CLI instead",)


_API_HUNG: list[str] = []   # the name of the first bounded call that timed out in this process


_DRAIN_S = 5.0   # after the kill: how long to wait for the pipes to close before abandoning them


def run(argv: Sequence[str], limit: float, *, name: str | None = None,
        capture: bool = True) -> subprocess.CompletedProcess[str]:
    """`subprocess.run(argv)` with text output, never raising on a non-zero exit, killed after `limit` seconds.
    `name` is what a timeout message calls the tool (default: the program's base name). `capture=False` lets the
    child write to our stdout/stderr. Raises ToolTimeout on the limit; OSError (tool missing) goes through unchanged."""
    pipe = subprocess.PIPE if capture else None
    posix = os.name != "nt"
    stdout: str | None
    stderr: str | None
    with subprocess.Popen(list(argv), stdout=pipe, stderr=pipe, text=True, start_new_session=posix) as child:
        try:
            stdout, stderr = child.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            _kill_tree(child)
            try:
                child.communicate(timeout=_DRAIN_S)
            except subprocess.TimeoutExpired:
                pass   # a grandchild that left the group (setsid) still holds the pipe open: give up on its output, the limit is still a ToolTimeout
            raise ToolTimeout(name or os.path.basename(argv[0]), limit) from None
        except BaseException:
            _kill_tree(child)
            raise
    return subprocess.CompletedProcess(list(argv), child.returncode, stdout, stderr)


def call_bounded(fn: Callable[[], T], limit: float, *, name: str) -> T:
    """`fn()` in a daemon thread, waited for `limit` seconds: the in-process (typst-py) counterpart of `run`'s bound.
    Raises ToolTimeout(name, limit) when it is still running (the thread is abandoned: it cannot be killed, and being a
    daemon it does not hold the process open); an exception of `fn` is re-raised here unchanged. typst-py releases the
    GIL while it compiles, so the waiting thread stays responsive."""
    if _API_HUNG:
        raise ApiHung(name, limit)
    box: list[T] = []
    err: list[BaseException] = []

    def work() -> None:
        try:
            box.append(fn())
        except BaseException as e:   # noqa: BLE001 - carried to the caller's thread and re-raised there, whatever it is
            err.append(e)

    worker = threading.Thread(target=work, daemon=True, name=name)
    worker.start()
    worker.join(limit)
    if worker.is_alive():
        _API_HUNG.append(name)
        raise ToolTimeout(name, limit)
    if err:
        raise err[0]
    return box[0]


def _kill_tree(child: subprocess.Popen[str]) -> None:
    """SIGKILL the child's whole process group (it leads its own session, so a grandchild such as the typst a verify.py
    re-run spawned goes with it). Windows has no process groups here: a plain kill of the child, grandchildren may stay."""
    if os.name == "nt":
        child.kill()
        return
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def guarded(fn: Callable[[], T]) -> T:
    """fn(), with a ToolTimeout anywhere inside turned into `FAIL  <message>` on stdout and exit 1."""
    try:
        return fn()
    except ToolTimeout as e:
        print(f"FAIL  {e}", flush=True)
        sys.exit(1)
