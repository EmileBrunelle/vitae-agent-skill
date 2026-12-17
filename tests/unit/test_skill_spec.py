"""The shipped skill folder must pass the official Agent Skills validator (`skills-ref`, unpinned), and carry the repo's LICENSE.

The validator requires the directory name to equal the skill name, which `skills/vitae/` does, so it is validated in place. It
covers the spec's field rules: required `name` and `description`, name format and length, description and compatibility
limits, and no unknown top-level key.
"""
import re
from pathlib import Path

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


CANONICAL_MIT = """MIT License

Copyright (c) {year} {holder}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


@pytest.mark.parametrize("path", [REPO_ROOT / "LICENSE", SKILL_ROOT / "LICENSE"], ids=["root", "skill"])
def test_license_is_exactly_the_canonical_mit_text(path: Path) -> None:
    """GitHub's licensee reports "Other" if anything follows the MIT text (third-party notices did once); those live in THIRD_PARTY_NOTICES.md."""
    text = path.read_text(encoding="utf-8")
    match = re.fullmatch(r"MIT License\n\nCopyright \(c\) (\d{4}) (.+)\n", text.split("\n\nPermission", 1)[0] + "\n")
    assert match, "copyright line is not `Copyright (c) <year> <holder>`"
    assert text == CANONICAL_MIT.format(year=match[1], holder=match[2])


def test_third_party_notices_file_exists() -> None:
    notices = (REPO_ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "Iconify" in notices
    assert "Typefaces" in notices


def test_shipped_security_policy_is_the_root_one() -> None:
    """Same reason as the licence: the reporting channel must reach users who only have skills/vitae/."""
    assert (SKILL_ROOT / "SECURITY.md").read_bytes() == (REPO_ROOT / "SECURITY.md").read_bytes()


def test_no_root_skill_md() -> None:
    """A root SKILL.md would shadow the real skill in the skills CLI."""
    assert not (REPO_ROOT / "SKILL.md").exists()
