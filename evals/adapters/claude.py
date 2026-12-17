"""Adapter: Claude Code (`claude -p`).

Env: CFG   (required) isolated CLAUDE_CONFIG_DIR containing skills/vitae and credentials
     MODEL (default claude-sonnet-5-5)
Fixed: --effort low --max-turns MAX_TURNS. Raising the cap to 3 (2026-12-17, 3 runs per query) did
not fix p9: after an exploring first turn the model asks for the resume instead of loading the skill,
so the cap was left at 1. `triggered()` scans every assistant turn, so a higher cap adds no false
trigger by construction.
A run that ends on a tool call exits 1 with a result event of subtype
`error_max_turns`: the run completed, so `completed()` accepts exactly that exit.
"""

import json
import os
from pathlib import Path

MAX_TURNS = 1


def command(query: str, workdir: Path) -> list[str]:
    return [
        "claude", "-p", query, "--model", os.environ.get("MODEL", "claude-sonnet-5-5"),
        "--effort", "low", "--max-turns", str(MAX_TURNS), "--strict-mcp-config",
        "--output-format", "stream-json", "--verbose",
    ]  # fmt: skip


def env() -> dict[str, str | None]:
    """Overrides for the child environment (None unsets the variable)."""
    return {
        "CLAUDE_CONFIG_DIR": os.environ["CFG"],
        "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_EFFORT": None,
        "CLAUDE_CODE_EFFORT_LEVEL": None,
    }


def completed(returncode: int, transcript: str) -> bool:
    """Exit 0, or exit 1 whose last result event is `error_max_turns` (the turn cap was reached)."""
    if returncode == 0:
        return True
    if returncode != 1:
        return False
    for line in reversed(transcript.splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            return event.get("subtype") == "error_max_turns"
    return False


def triggered(transcript: str) -> bool:
    """A Skill tool_use naming vitae, or a Read of skills/vitae/SKILL.md."""
    for line in transcript.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "assistant":
            continue
        for block in event.get("message", {}).get("content", []):
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            args = block.get("input") or {}
            if block.get("name") == "Skill" and "vitae" in str(args.get("skill", "")):
                return True
            path = str(args.get("file_path", "")).replace("\\", "/")
            if block.get("name") == "Read" and "skills/vitae/SKILL.md" in path:
                return True
    return False
