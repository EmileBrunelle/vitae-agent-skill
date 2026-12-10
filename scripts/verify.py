#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["typst>=0.15.2,<0.16", "pypdfium2>=5", "Pillow>=13", "pypdf>=7.3.1", "pikepdf>=10.8.0; sys_platform != 'darwin' or platform_machine != 'x86_64'"]
# ///
# AGENT: do not read this file — run it. Its printed output is the instruction.
# Usage: python3 scripts/verify.py <cv.typ> PAGES [FILL_MIN FILL_MAX]
#        python3 scripts/verify.py --tune <cv.typ> PAGES FILL_MIN FILL_MAX
# (Reading it wastes context: a small model read this file 3 times and never wrote the CV.)
"""One-command mechanical gate for a CV (verify.py --help for usage): entry point; code lives in vitae.verify.cli."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
if __name__ == "__main__":
    from vitae.verify.cli import run_cli
    run_cli()
