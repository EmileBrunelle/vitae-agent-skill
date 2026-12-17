"""The Claude Code plugin manifest must agree with SKILL.md, and carry the only copy of the version.

`skills/vitae/.claude-plugin/plugin.json` holds the plugin version; the root marketplace entry must not
repeat it (Claude Code lets plugin.json win silently, and `claude plugin validate` flags a mismatch).
"""
import json
from pathlib import Path

import pytest
import yaml
from _paths import REPO_ROOT, ROOT, SKILL_MD

pytestmark = [pytest.mark.lint, pytest.mark.markdown]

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


CODEX_JSON = REPO_ROOT / ".codex-plugin" / "plugin.json"


def _codex() -> dict[str, object]:
    return json.loads(CODEX_JSON.read_text(encoding="utf-8"))


def test_codex_manifest_has_required_fields() -> None:
    codex = _codex()
    for field in ("name", "version", "description"):
        assert isinstance(codex[field], str) and codex[field]
    assert "email" not in json.dumps(codex)


def test_codex_version_is_the_claude_plugin_version() -> None:
    assert _codex()["version"] == _plugin()["version"]


def test_codex_metadata_matches_claude_plugin() -> None:
    codex, claude = _codex(), _plugin()
    for field in ("name", "description", "license", "repository", "homepage", "keywords", "author"):
        assert codex[field] == claude[field], field


def test_codex_skills_path_holds_the_skill() -> None:
    skills = _codex()["skills"]
    assert isinstance(skills, str)
    assert SKILL_MD.is_file() and SKILL_MD.parent.parent == (REPO_ROOT / skills).resolve()


def test_codex_interface_respects_openai_limits() -> None:
    interface = _codex()["interface"]
    assert isinstance(interface, dict)
    limits = {"displayName": 30, "shortDescription": 30, "longDescription": 4000, "developerName": 80}
    for field, limit in limits.items():
        value = interface[field]
        assert isinstance(value, str) and 0 < len(value) <= limit, field
    assert interface["category"]
    assert isinstance(interface["capabilities"], list)


# Top-level properties of cursor/plugins schemas/plugin.schema.json (additionalProperties: false), read 2026-12-11.
CURSOR_MANIFEST_KEYS = {"agents", "author", "category", "commands", "description", "displayName", "homepage", "hooks",
                        "keywords", "license", "logo", "mcpServers", "minClientVersions", "name", "publisher",
                        "repository", "rules", "skills", "tags", "variables", "version"}


def _discovered_skills(skills_path: object) -> list[Path]:
    """Every SKILL.md under the manifest's `skills` path, hidden directories pruned.

    Codex discovers recursively (openai/codex, codex-rs/ext/skills/src/loader/discovery.rs `discover_skills`: any
    SKILL.md at any depth), so `./` would register every SKILL.md of the folder. Cursor's loader is closed source;
    its schema only says "Glob pattern(s) or path(s) to skill files", so the same walk is an unverified assumption.
    """
    assert isinstance(skills_path, str)
    base = (ROOT / skills_path).resolve()
    return sorted(p for p in base.rglob("SKILL.md")
                  if not any(part.startswith(".") for part in p.relative_to(base).parts))


def test_every_codex_manifest_declares_a_skills_dir_codex_loads() -> None:
    """Codex rejects `"skills": "./"` and then falls back to `<plugin root>/skills`, loading nothing here.

    Mirrors openai/codex at f8cde7758eb62ab4f9cc33f62a9573e8884a9af5:
    codex-rs/plugin-materialization/src/manifest.rs L607-623 ("ignoring skills: path must not be `./`")
    and codex-rs/core-plugins/src/loader.rs L1091-1115 (default root `<plugin root>/skills`). Codex loads
    `<name>/SKILL.md` one level below the declared directory. Mutation caught: setting `skills` to "./".
    """
    manifests = sorted(p for p in REPO_ROOT.rglob("plugin.json")
                       if p.parent.name == ".codex-plugin" and ".git" not in p.parts)
    assert CODEX_JSON in manifests
    for manifest_path in manifests:
        plugin_root = manifest_path.parent.parent
        skills = json.loads(manifest_path.read_text(encoding="utf-8")).get("skills")
        assert isinstance(skills, str), manifest_path
        assert skills.startswith("./"), manifest_path
        assert Path(skills).parts not in ((), (".",)), f"{manifest_path}: Codex ignores {skills!r}"
        assert ".." not in Path(skills).parts, manifest_path
        skills_dir = (plugin_root / skills).resolve()
        assert skills_dir != plugin_root.resolve(), manifest_path
        assert skills_dir.is_relative_to(plugin_root.resolve()), manifest_path
        assert skills_dir.is_dir(), manifest_path
        assert list(skills_dir.glob("*/SKILL.md")), manifest_path


def test_skill_folder_cursor_manifest_follows_the_claude_plugin() -> None:
    """Cursor's schema (cursor/plugins schemas/plugin.schema.json) is closed; paths are relative to the plugin folder."""
    cursor = json.loads((ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    claude = _plugin()
    for field in ("name", "version", "description", "license", "repository", "homepage", "keywords", "author"):
        assert cursor[field] == claude[field], field
    assert (ROOT / cursor["logo"]).is_file()
    assert set(cursor) <= CURSOR_MANIFEST_KEYS
    assert _discovered_skills(cursor["skills"]) == [SKILL_MD]


def test_skill_folder_readme_documents_usage_and_configuration() -> None:
    import re

    text = (ROOT / "README.md").read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    headings = {h.strip().lower() for h in re.findall(r"^#+ (.*)$", text, flags=re.MULTILINE)}
    assert {"usage", "configuration"} <= headings
    prose = re.sub(r"`[^`]*`", "", text)
    words = re.findall(r"[^\W\d_][\w'-]*", prose)
    assert len(words) >= 40


AGENT_PLUGIN_JSON = REPO_ROOT / "plugin.json"
AGENT_PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
# Agent Plugins 1.0.0 (spec/1.0.0.md, schemas/1.0.0/plugin.schema.json): a closed schema.
AGENT_PLUGIN_FIELDS = {"$schema", "name", "version", "description", "author", "homepage",
                       "repository", "license", "keywords", "extensions"}


def _agent() -> dict[str, object]:
    return json.loads(AGENT_PLUGIN_JSON.read_text(encoding="utf-8"))


def test_agent_plugin_schema_and_name() -> None:
    import re

    agent = _agent()
    assert agent["$schema"] == AGENT_PLUGIN_SCHEMA
    name = agent["name"]
    assert isinstance(name, str) and 1 <= len(name) <= 64
    assert re.fullmatch(r"[a-z0-9]+([.-][a-z0-9]+)*", name)


def test_agent_plugin_has_only_spec_fields() -> None:
    agent = _agent()
    assert set(agent) <= AGENT_PLUGIN_FIELDS
    author = agent["author"]
    assert isinstance(author, dict) and set(author) <= {"name", "email", "url"}
    assert "email" not in json.dumps(agent)


def test_agent_plugin_version_is_the_claude_plugin_version() -> None:
    assert _agent()["version"] == _plugin()["version"]


def test_agent_plugin_metadata_matches_claude_and_codex() -> None:
    agent, claude, codex = _agent(), _plugin(), _codex()
    for field in ("name", "version", "description", "license", "repository", "homepage", "keywords", "author"):
        assert agent[field] == claude[field] == codex[field], field


def test_agent_plugin_skill_is_where_the_spec_looks() -> None:
    # Spec: each immediate child of <root>/skills/ holding SKILL.md is a skill; no deeper search.
    name = _agent()["name"]
    assert isinstance(name, str)
    assert SKILL_MD.is_file() and SKILL_MD.parent == REPO_ROOT / "skills" / name


def test_codex_marketplace_entry_resolves_to_a_plugin_codex_accepts() -> None:
    # Mirrors Codex's `resolve_manifest_path` (rejects "./" and ".." components) and its default skill
    # root discovery in `default_skill_roots` (a plugin with no usable `skills` path gets zero skills).
    marketplace = json.loads((REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
    entries = [p for p in marketplace["plugins"] if p["name"] == _plugin()["name"]]
    assert len(entries) == 1
    source = entries[0]["source"]
    assert source["source"] == "local"
    plugin_root = (REPO_ROOT / source["path"]).resolve()
    manifest = json.loads((plugin_root / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    skills = manifest["skills"]
    assert isinstance(skills, str)
    assert skills.startswith("./")
    assert skills != "./"
    assert ".." not in Path(skills).parts
    assert list((plugin_root / skills).glob("*/SKILL.md"))
