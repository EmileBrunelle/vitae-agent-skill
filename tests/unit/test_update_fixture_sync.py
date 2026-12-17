"""The update-existing eval fixture carries byte copies of two shipped templates; verify's lib integrity check FAILs on drift."""
import pytest
from _paths import REPO_ROOT, SKILL_ROOT

FIXTURE = REPO_ROOT / "evals" / "files" / "update-existing"


@pytest.mark.parametrize("name", ["lib.typ", "icons.typ"])
def test_fixture_copy_equals_shipped_template(name):
    """Catches a template edit (lib.typ, or the empty icons.typ fallback) not re-copied into the fixture:
    the fixture would then FAIL its own integrity check before the update case starts."""
    assert (FIXTURE / name).read_bytes() == (SKILL_ROOT / "templates" / name).read_bytes(), (
        f"evals/files/update-existing/{name} drifted from skills/vitae/templates/{name}: re-copy the template over the fixture"
    )
