"""Every Markdown file the skill ships fits one agent read.

Agent harnesses cap what a single file read returns (Antigravity: 800 lines or 45 KiB, whichever comes first), and an
agent that reads a longer file whole gets it truncated without noticing. 46,080 bytes is that byte ceiling; the files
are kept well under it by splitting along section boundaries (references/design/ shows how).
"""

import pytest
from _paths import REPO_ROOT

pytestmark = pytest.mark.markdown

MAX_BYTES = 46_080
MAX_LINES = 800
SKILL = REPO_ROOT / "skills" / "vitae"
MARKDOWN = sorted(SKILL.rglob("*.md"))


def test_the_skill_ships_markdown() -> None:
    assert len(MARKDOWN) > 20


@pytest.mark.parametrize("path", MARKDOWN, ids=lambda p: str(p.relative_to(SKILL)))
def test_markdown_fits_one_agent_read(path) -> None:
    data = path.read_bytes()
    lines = data.count(b"\n") + (not data.endswith(b"\n"))
    rel = path.relative_to(REPO_ROOT)
    assert len(data) <= MAX_BYTES, (
        f"{rel} is {len(data):,} bytes, over {MAX_BYTES:,}: the per-read ceiling of agent harnesses "
        "truncates it; split it along its section boundaries"
    )
    assert lines <= MAX_LINES, (
        f"{rel} is {lines} lines, over {MAX_LINES}: the per-read ceiling of agent harnesses "
        "truncates it; split it along its section boundaries"
    )
