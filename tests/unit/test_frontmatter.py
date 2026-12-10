"""SKILL.md frontmatter must be valid YAML: skill loaders and GitHub parse it strictly.

A plain (unquoted) scalar may not contain ": " or " #" — `(pip-only: typst …)` in
`compatibility:` broke GitHub's rendering from 0.7.x to 0.9.1. The plain-scalar rule is
checked textually, then the whole block is parsed with PyYAML (a hard test dependency: it is in the CI pip line).
"""
import re

import pytest
import yaml
from _paths import SKILL_MD

pytestmark = [pytest.mark.lint, pytest.mark.markdown]


def _frontmatter() -> str:
    text = SKILL_MD.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "SKILL.md must open with a --- frontmatter block"
    return text[4:text.index("\n---", 4)]


def test_plain_scalars_have_no_mapping_or_comment_markers() -> None:
    for n, line in enumerate(_frontmatter().splitlines(), start=2):
        m = re.match(r"\s*[\w-]+:\s+(.*)$", line)
        if not m or m.group(1)[:1] in ('"', "'", "|", ">"):
            continue
        value = m.group(1)
        assert ": " not in value, f"SKILL.md line {n}: ': ' in an unquoted value is invalid YAML"
        assert " #" not in value, f"SKILL.md line {n}: ' #' in an unquoted value starts a YAML comment"


def test_parses_as_yaml() -> None:
    data = yaml.safe_load(_frontmatter())
    assert {"name", "description", "metadata"} <= set(data)


def test_fields_meet_the_agent_skills_spec_limits() -> None:
    """agentskills.io/specification: name 1-64 chars, lowercase letters, digits and single hyphens (the directory match
    depends on where it is installed, not checked); description 1-1024 chars; compatibility, when present, 1-500 chars (it was 719 in 0.17)."""
    data = yaml.safe_load(_frontmatter())
    name = data["name"]
    assert 1 <= len(name) <= 64 and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name), name
    assert 1 <= len(data["description"]) <= 1024, len(data["description"])
    if "compatibility" in data:
        assert 1 <= len(data["compatibility"]) <= 500, len(data["compatibility"])
