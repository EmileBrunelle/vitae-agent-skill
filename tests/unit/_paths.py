"""Repo path constants shared by the unit tests (pathlib only)."""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_ROOT = REPO_ROOT / "skills" / "vitae"
ROOT = SKILL_ROOT  # the shipped skill: SKILL.md, scripts/, templates/, references/, assets/
SCRIPTS = ROOT / "scripts"
PICK_DESIGN = SCRIPTS / "pick_design.py"
SKILL_MD = ROOT / "SKILL.md"
