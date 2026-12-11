"""The shipped skill folder must pass the official Agent Skills validator (`skills-ref`, unpinned), and carry the repo's LICENSE.

The validator requires the directory name to equal the skill name, which `skills/vitae/` does, so it is validated in place. It
covers the spec's field rules: required `name` and `description`, name format and length, description and compatibility
limits, and no unknown top-level key.
"""
import pytest
from _paths import REPO_ROOT, SKILL_ROOT
from skills_ref import validate

pytestmark = [pytest.mark.lint, pytest.mark.markdown]


def test_skill_dir_passes_the_agent_skills_validator() -> None:
    errors = validate(SKILL_ROOT)
    assert errors == [], "\n".join(errors)


def test_shipped_license_is_the_root_license() -> None:
    """Installers copy only skills/vitae/, so the licence travels as a copy; the root one stays for GitHub."""
    assert (SKILL_ROOT / "LICENSE").read_bytes() == (REPO_ROOT / "LICENSE").read_bytes()


def test_shipped_security_policy_is_the_root_one() -> None:
    """Same reason as the licence: the reporting channel must reach users who only have skills/vitae/."""
    assert (SKILL_ROOT / "SECURITY.md").read_bytes() == (REPO_ROOT / "SECURITY.md").read_bytes()


def test_no_root_skill_md() -> None:
    """A root SKILL.md would shadow the real skill in the skills CLI."""
    assert not (REPO_ROOT / "SKILL.md").exists()
