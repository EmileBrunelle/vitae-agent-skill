# Privacy

vitae is an agent skill. It runs locally, inside the agent you install it in, on your machine.

- The author collects no data: no telemetry, no analytics, no account, no server.
- Your CV, facts and job postings stay on your machine. The only party that sees them is the agent and model provider you chose to run vitae with; their privacy policy governs that processing, not this one.
- No script sends personal data anywhere.

## Network requests the scripts make

Only `scripts/vitae/icons.py` (run as `scripts/harvest_icons.py`) opens a connection:

- `GET https://api.iconify.design/collections?prefix=<set>` and `GET https://api.iconify.design/<set>.json?icons=<names>` (`icons.py` lines 46, 253, 255, request in `fetch`, line 199): sent are icon set prefixes and icon names (for example `tabler`, `mail`), plus a `User-Agent: vitae-harvest/2.0` header. Two requests per icon set per build. Each icon received is checked against a SHA-256 digest shipped with the skill, and one that differs is left empty. When the API is unreachable, the script writes empty marks.

`scripts/verify.py` makes no network call.

## Requests made by your tools, not by vitae's code

- `uv run` may download the Python dependencies declared in each script's PEP 723 header from the Python package index. That is `uv`'s request, and it carries package names and versions.
- When your environment cannot reach Google Fonts, `references/fonts.md` tells the agent how to fetch an exact, integrity-checked `@fontsource` package version from the npm registry. That is an instruction for the agent, not a script: the request carries a package name and version.

## Files

Output is written in your CV folder and in the system temp directory (`vitae-*` folders). Nothing is uploaded.

## Contact

Questions: open an issue at https://github.com/EmileBrunelle/vitae-agent-skill/issues. For a security problem, see [SECURITY.md](SECURITY.md).
