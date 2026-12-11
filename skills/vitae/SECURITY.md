# Security policy

## Supported versions

Only the latest release gets fixes. vitae is in beta (0.x): upgrade to the newest version before reporting.

## Reporting a vulnerability

Report it privately through GitHub: on the **Security** tab of https://github.com/EmileBrunelle/vitae-agent-skill, choose **Report a vulnerability**. Do not open a public issue for a security problem.

Expect a first answer within 7 days. A confirmed problem gets a fix in a new release and a CHANGELOG entry crediting the reporter, unless they ask not to be named.

## Scope

vitae runs on the user's machine, inside their agent. Its scripts read the files the agent gives them (facts, Typst sources, compiled PDFs), compile with Typst and write their output next to them. One script reaches the network: `harvest_icons.py` downloads the contact and platform icons (MIT and CC0 path data) from `api.iconify.design` and sends only icon names; the content is pinned by SHA-256 and anything that differs is dropped. `uv run` may also download the dependencies declared in each script's PEP 723 header. No other script makes network calls.

In scope: a script that writes outside its output folder, runs code from its input, or leaks the content of a résumé. Out of scope: problems in Typst, Python or the agent itself (report them upstream), and anything that needs an attacker who can already edit the user's files.
