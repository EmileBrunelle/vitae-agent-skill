"""Network access is opt-in and confined: only the icon harvester (scripts/vitae/icons.py, run by
harvest_icons.py) may import a network module. A static scan, no import of the scanned code."""
import ast
import pathlib

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / "skills" / "vitae" / "scripts"
NETWORK = {"urllib.request", "http.client", "socket", "requests", "httpx", "ftplib", "smtplib", "telnetlib"}
ALLOWED = {pathlib.PurePosixPath("vitae/icons.py")}


def _imports(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{a.name}" for a in node.names)
    return found


def _offenders(sources: dict[str, str]) -> list[str]:
    return sorted(rel for rel, src in sources.items()
                  if pathlib.PurePosixPath(rel) not in ALLOWED and _imports(ast.parse(src)) & NETWORK)


def test_only_the_icon_harvester_imports_a_network_module():
    sources = {p.relative_to(SCRIPTS).as_posix(): p.read_text(encoding="utf-8") for p in SCRIPTS.rglob("*.py")}
    assert sources, "scan found no scripts"
    assert _offenders(sources) == []


def test_the_icon_module_is_the_one_that_does_reach_the_network():
    """Guards the allowlist from going stale: if icons.py stops using the network, drop it from ALLOWED."""
    src = (SCRIPTS / "vitae" / "icons.py").read_text(encoding="utf-8")
    assert _imports(ast.parse(src)) & NETWORK


def test_the_scan_catches_each_import_form():
    for line in ("import socket", "import urllib.request", "from urllib import request",
                 "from http.client import HTTPSConnection", "import requests"):
        assert _offenders({"vitae/other.py": line}) == ["vitae/other.py"], line
    assert _offenders({"vitae/other.py": "import urllib.parse, json"}) == []
