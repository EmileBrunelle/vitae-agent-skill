"""The variation line: INFO only, never WARN or FAIL (a single CV has no measurable defect).

Reports the `// VARIATION:` banner `vary` writes, or its absence, so candidates do not share the defaults.
"""
from __future__ import annotations

from vitae.core.level import Finding, Level
from vitae.variation import BANNER_PREFIX, parse_banner


def check_variation(src: str) -> list[Finding]:
    picks = parse_banner(src)
    if picks is None:
        return [(Level.INFO, "no VARIATION banner (run `vary` so different candidates do not share defaults)")]
    body = " ".join(f"{k}={v}" for k, v in picks.items())
    return [(Level.INFO, f"{BANNER_PREFIX.removeprefix('// ')} {body}")]
