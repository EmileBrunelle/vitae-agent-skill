"""The Claude Code plugin manifest must agree with SKILL.md, and carry the only copy of the version.

`skills/vitae/.claude-plugin/plugin.json` holds the plugin version; the root marketplace entry must not
repeat it (Claude Code lets plugin.json win silently, and `claude plugin validate` flags a mismatch).
"""
import json

import pytest
import yaml
from _paths import REPO_ROOT, ROOT, SKILL_MD

pytestmark = [pytest.mark.lint]

PLUGIN_JSON = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE_JSON = REPO_ROOT / ".claude-plugin" / "marketplace.json"


def _frontmatter() -> dict[str, object]:
    text = SKILL_MD.read_text(encoding="utf-8")
    return yaml.safe_load(text[4:text.index("\n---", 4)])


def _plugin() -> dict[str, object]:
    return json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))


def test_plugin_name_matches_skill_name() -> None:
    assert _plugin()["name"] == _frontmatter()["name"]


def test_plugin_version_matches_skill_version() -> None:
    metadata = _frontmatter()["metadata"]
    assert isinstance(metadata, dict)
    assert _plugin()["version"] == metadata["version"]


def test_marketplace_entry_has_no_version() -> None:
    marketplace = json.loads(MARKETPLACE_JSON.read_text(encoding="utf-8"))
    entries = [p for p in marketplace["plugins"] if p["name"] == _plugin()["name"]]
    assert len(entries) == 1
    assert "version" not in entries[0]
