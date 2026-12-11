#!/usr/bin/env bash
# Regenerates the static README badges from shields.io in the logo palette (docs/assets/logo.typ); the CI badge is live, loaded by the READMEs:
# label navy #1E2A38, value navy #2E4057, white text. None carries the version, so rerun only to restyle:
#   bash docs/assets/badges/regen.sh
set -euo pipefail

dir="docs/assets/badges"
style="style=for-the-badge&labelColor=1E2A38"
value="2E4057"

get() { # get <file> <label> <message> [extra query]
  curl -fsS -o "$dir/$1" "https://img.shields.io/badge/$2-$3-$value?$style${4:+&$4}"
}

get license-mit.svg License MIT
get licence-mit.svg Licence MIT
get typst.svg Typst "0.15%2B" "logo=typst&logoColor=white"
get python.svg Python "3.11%2B" "logo=python&logoColor=white"
get agent-skills.svg "Agent%20Skills" "open%20standard"
get agent-skills-fr.svg "Agent%20Skills" "standard%20ouvert"
