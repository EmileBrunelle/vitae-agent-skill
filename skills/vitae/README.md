# vitae

An agent skill for building résumés and CVs in Typst that pass both automated screening (ATS and AI screeners) and the human 30-second scan. Your facts file is the single source of truth: every build runs a test gate (page count, page fill, split sections, contrast, invented facts) and an adversarial review before anything is delivered. It also covers academic CVs, regional and multilingual conventions, and tailoring a CV to a job posting.

## Usage

This folder is an Agent Skill. Install it in your agent, then ask for what you need: a one-page résumé from your notes, a CV tailored to a posting, a translation, or an academic CV. The agent follows `SKILL.md`.

## Requirements

Python 3.11+ and Typst 0.15+. The exact list is in the `compatibility` field of `SKILL.md`; script dependencies live in each script's PEP 723 header, and `scripts/verify.py --doctor` diagnoses the setup.

## Configuration

Configuration is by environment variable, for example `VITAE_TYPST=cli` or `api` to force the Typst route. The other options are documented in `SKILL.md` and `references/`.

## License and docs

MIT, see `LICENSE`. Full documentation, examples and changelog: https://github.com/EmileBrunelle/vitae-agent-skill
