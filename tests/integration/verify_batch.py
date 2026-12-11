"""Test-only batch runner: `python -I verify_batch.py <scripts_dir> PAGES LO HI FILE...` runs verify's one-file gate
(`check_cv`, what `scripts/verify.py FILE PAGES LO HI --allow-placeholders` runs) over many files in ONE process, so the
start-up, imports and dependency preflight are paid once, not once per file. Each file's output follows a banner line
(`BANNER` + the file name); a crash in one file prints `FAIL  batch: ...` in its section and the others still run. The
exit status is the highest of the files'. The public CLI is not changed: this module only calls what the CLI calls.

The pure helpers (`banner`, `split_sections`) are importable without the skill's scripts on the path."""
from __future__ import annotations

import sys
from collections.abc import Callable, Iterable

BANNER = "=== BATCH "
VERDICT_OK = "CASE OK "
VERDICT_FAIL = "CASE FAIL "


def banner(name: str) -> str:
    return BANNER + name


def verdict(name: str, rc: int) -> str:
    """The closing line of a file's section; a section that does not end with it was cut short (the process died)."""
    return f"{VERDICT_OK if rc == 0 else VERDICT_FAIL}{name}"


def split_sections(out: str, names: Iterable[str]) -> dict[str, str]:
    """The output of one batch run cut into one section per file name: the lines after its banner up to the next
    banner (or the end). A name whose banner is missing has no entry; a banner for a name not asked for is a section
    boundary only."""
    wanted = set(names)
    sections: dict[str, list[str]] = {}
    cur: list[str] | None = None
    for line in out.splitlines():
        if line.startswith(BANNER):
            name = line[len(BANNER):]
            cur = sections.setdefault(name, []) if name in wanted else None
            continue
        if cur is not None:
            cur.append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


def run_files(files: Iterable[str], check: Callable[[str], int]) -> int:
    """`check(file)` for each file under its banner; an exception (SystemExit included, as the CLI's exit paths use it)
    becomes a `FAIL  batch:` line and rc 1, so one crash does not hide the files after it. Returns the highest rc."""
    rc = 0
    for f in files:
        print(banner(f), flush=True)
        try:
            r = check(f)
        except SystemExit as e:
            r = 0 if e.code is None else e.code if isinstance(e.code, int) else 1     # the interpreter's exit status
            if r != 0:
                print(f"FAIL  batch: {e.code if isinstance(e.code, str) else f'exit {e.code}'}")
        except Exception as e:  # noqa: BLE001 - the point is to keep going and name the file's crash
            print(f"FAIL  batch: {type(e).__name__}: {e}")
            r = 1
        print(verdict(f, r), flush=True)       # last line of the section: a section without it was cut short
        rc = max(rc, r)
    return rc


def main(argv: list[str]) -> int:
    scripts_dir, pages, lo, hi, *files = argv
    sys.path.insert(0, scripts_dir)
    from vitae.core import limits, proc
    from vitae.verify.cv import PageTarget, check_cv

    def check(typ: str) -> int:
        limits.check_size(typ, limits.MAX_TYP_BYTES)
        rc, footer = proc.guarded(lambda: check_cv(typ, PageTarget(pages, lo, hi), allow_placeholders=True))
        if footer and rc != 0:
            print(footer, flush=True)
        return rc

    return run_files(files, check)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
