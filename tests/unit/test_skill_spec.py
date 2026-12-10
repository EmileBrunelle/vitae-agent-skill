"""SKILL.md and its directory must pass the official Agent Skills validator (`skills-ref`, unpinned).

The validator requires the directory name to equal the skill name, and a checkout is named after the repo, so the check runs
on a symlink named `vitae` in a temp dir (the repo itself stays symlink-free). It covers the spec's field rules: required
`name` and `description`, name format and length, description and compatibility limits, and no unknown top-level key.
"""
from pathlib import Path

import pytest
from _paths import ROOT
from skills_ref import validate

pytestmark = [pytest.mark.lint, pytest.mark.markdown]


def test_skill_dir_passes_the_agent_skills_validator(tmp_path: Path) -> None:
    link = tmp_path / "vitae"
    link.symlink_to(ROOT, target_is_directory=True)
    errors = validate(link)
    assert errors == [], "\n".join(errors)
