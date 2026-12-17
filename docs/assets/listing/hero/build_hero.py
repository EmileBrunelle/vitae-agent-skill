#!/usr/bin/env python3
"""Build docs/assets/listing/00-before-after.webp, the README hero.

Left: before.typ, an ordinary Word-style résumé. Right: after-cv.typ, the README
example built with vitae. Every number under the images is measured here by the
repo's own tools (pdfinfo, verify.py, measure_fill.py), never typed in.

Run from anywhere:  ~/.cache/vitae-venv/bin/python -I docs/assets/listing/hero/build_hero.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import typst
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPTS = REPO / "skills/vitae/scripts"
TEMPLATES = REPO / "skills/vitae/templates"
OUT = HERE.parent / "00-before-after.webp"
PY = sys.executable
W, PAGE_W, MARGIN = 1600, 740, 40
INK, MUTED, GOOD, BAD = (28, 38, 50), (110, 120, 132), (22, 120, 80), (170, 50, 40)


def run(*cmd: object) -> str:
    done = subprocess.run([str(c) for c in cmd], check=False, capture_output=True, text=True)
    return done.stdout + done.stderr


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/liberation-sans-fonts/{name}", size)


def measure(pdf: Path, png: Path) -> dict[str, str]:
    pages = re.search(r"Pages:\s+(\d+)", run("pdfinfo", pdf)).group(1)
    run("pdftoppm", "-r", "100", "-png", "-f", "1", "-l", "1", pdf, png.with_suffix(""))
    page_png = next(png.parent.glob(png.stem + "-*.png"))
    fill = re.search(r"ink from (\d+)% to (\d+)%", run(PY, "-I", SCRIPTS / "measure_fill.py", page_png))
    text = run(PY, "-I", SCRIPTS / "verify.py", "--text", pdf)
    first_heading = min(text.find(h) for h in ("PROFILE", "SUMMARY") if h in text)
    gates = run(PY, "-I", SCRIPTS / "verify.py", "--pdf-gates", pdf)
    return {
        "pages": pages,
        "ink": f"{fill.group(1)}% to {fill.group(2)}%",
        "contact_first": "yes" if 0 <= text.find("Cork, Ireland") < first_heading else "no",
        "handle": "example-obrennan" if "example-obrennan" in text else re.search(r"example\w+", text).group(0),
        "pdf_gates": re.search(r"^(PASS|FAIL)", gates, re.MULTILINE).group(1),
    }


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        shutil.copy(HERE / "before.typ", tmp / "before.typ")
        for name in ("lib.typ", "icons.typ"):
            shutil.copy(TEMPLATES / name, tmp / name)
        shutil.copy(HERE / "after-cv.typ", tmp / "cv.typ")
        shutil.copy(HERE / "after-facts.md", tmp / "facts.md")
        typst.compile(tmp / "before.typ", tmp / "before.pdf")
        typst.compile(tmp / "cv.typ", tmp / "after.pdf")
        typst.compile(tmp / "before.typ", tmp / "before.png", format="png", ppi=150)
        typst.compile(tmp / "cv.typ", tmp / "after.png", format="png", ppi=150)
        before, after = measure(tmp / "before.pdf", tmp / "b100"), measure(tmp / "after.pdf", tmp / "a100")
        # run in the build folder so verify finds cv.typ next to its lib.typ
        gate = subprocess.run(
            [PY, "-I", str(SCRIPTS / "verify.py"), "cv.typ", "1", "--facts", "facts.md", "--rebuild"],
            cwd=tmp,
            check=False,
            capture_output=True,
            text=True,
        ).stdout
        ok, fail = len(re.findall(r"^OK ", gate, re.MULTILINE)), len(re.findall(r"^FAIL ", gate, re.MULTILINE))
        print(before, after, f"verify OK={ok} FAIL={fail}", sep="\n")

        left = Image.open(tmp / "before.png").convert("RGB")
        right = Image.open(tmp / "after.png").convert("RGB")
        page_h = round(PAGE_W * left.height / left.width)
        left, right = (im.resize((PAGE_W, page_h), Image.LANCZOS) for im in (left, right))

        head_h, facts_h = 70, 190
        canvas = Image.new("RGB", (W, head_h + page_h + facts_h), (244, 246, 249))
        d = ImageDraw.Draw(canvas)
        columns = [
            (
                MARGIN,
                left,
                "BEFORE",
                "A typical Word-style résumé",
                [
                    (BAD, f"{before['pages']} page, ink {before['ink']} of its height"),
                    (
                        BAD,
                        "Contact details extracted after the EXPERIENCE heading"
                        if before["contact_first"] == "no"
                        else "Contact details extracted first",
                    ),
                    (BAD, f"LinkedIn handle extracted as {before['handle']}"),
                    (MUTED, f"verify.py --pdf-gates: {before['pdf_gates']}"),
                ],
            ),
            (
                W - MARGIN - PAGE_W,
                right,
                "AFTER",
                "The same résumé, built with vitae",
                [
                    (GOOD, f"{after['pages']} page, ink {after['ink']} of its height"),
                    (
                        GOOD,
                        "Contact details extracted first"
                        if after["contact_first"] == "yes"
                        else "Contact details NOT first",
                    ),
                    (GOOD, f"LinkedIn handle extracted as {after['handle']}"),
                    (GOOD, f"verify.py: {ok} checks OK, {fail} FAIL"),
                ],
            ),
        ]
        for x, page, tag, caption, rows in columns:
            d.text((x, 14), tag, font=font(30, True), fill=INK)
            d.text((x + 150, 22), caption, font=font(22), fill=MUTED)
            canvas.paste(page, (x, head_h))
            d.rectangle((x, head_h, x + PAGE_W - 1, head_h + page_h - 1), outline=(205, 211, 220), width=2)
            for i, (color, line) in enumerate(rows):
                y = head_h + page_h + 22 + i * 38
                d.ellipse((x, y + 8, x + 14, y + 22), fill=color)
                d.text((x + 28, y), line, font=font(24), fill=INK)
        canvas.save(OUT, "WEBP", quality=82, method=6)
        print(OUT, canvas.size, OUT.stat().st_size)


if __name__ == "__main__":
    main()
