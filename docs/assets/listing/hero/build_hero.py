#!/usr/bin/env python3
"""Build the README hero: 00-before-after.webp (en) and 00-before-after-fr.webp (fr).

Left: before.typ, an ordinary Word-style résumé. Right: after-cv.typ, the README
example built with vitae. Every number under the images is measured here by the
repo's own tools (pdfinfo, verify.py, measure_fill.py), never typed in.

Run from anywhere (both languages by default, or --lang en / --lang fr):
  ~/.cache/vitae-venv/bin/python -I docs/assets/listing/hero/build_hero.py
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import typst
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPTS = REPO / "skills/vitae/scripts"
TEMPLATES = REPO / "skills/vitae/templates"
PY = sys.executable
W, PAGE_W, MARGIN = 1600, 740, 40
INK, MUTED, GOOD, BAD = (28, 38, 50), (110, 120, 132), (22, 120, 80), (170, 50, 40)


@dataclass(frozen=True)
class Lang:
    """Source files, measured anchors and every label drawn on the image for one language."""

    out: Path
    before: str
    cv: str
    facts: str
    headings: tuple[str, ...]  # first section heading of the extracted text
    location: str  # contact line whose extraction order is checked
    handle: str  # the real LinkedIn path, as written on the page
    skill_word: str  # a skill that must appear in the extracted text
    before_tag: str
    before_caption: str
    after_tag: str
    after_caption: str
    fractions: tuple[tuple[int, str], ...]  # (n, words) for "1/n of the page"
    t: dict[str, str]  # sentences, by key


LANGS = {
    "en": Lang(
        out=HERE.parent / "00-before-after.webp",
        before="before.typ",
        cv="after-cv.typ",
        facts="after-facts.md",
        headings=("PROFILE", "SUMMARY"),
        location="Cork, Ireland",
        handle="example-obrennan",
        skill_word="LIMS",
        before_tag="BEFORE",
        before_caption="A typical Word-style résumé",
        after_tag="AFTER",
        after_caption="The same résumé, built with vitae",
        fractions=(
            (3, "a third"),
            (4, "a quarter"),
            (5, "a fifth"),
            (6, "a sixth"),
            (7, "a seventh"),
            (8, "an eighth"),
        ),
        t={
            "empty": "The bottom of the page is empty (about {part})",
            "empty_n": "The bottom {pct}% of the page is empty",
            "contact_late": "Contact details are read after your experience",
            "link_broken": "Your LinkedIn link comes out broken",
            "bars": "Skill levels are invisible to hiring software",
            "no_checks": "No automatic checks before sending",
            "full": "Fills the page, still one page",
            "contact_first": "Contact details are read first",
            "link_ok": "LinkedIn link intact",
            "skills_text": "Skills are plain text, readable by software",
            "checks": "{ok} automatic checks passed before sending",
            "checks_fail": "{ok} automatic checks passed, {fail} failed",
        },
    ),
    "fr": Lang(
        out=HERE.parent / "00-before-after-fr.webp",
        before="before-fr.typ",
        cv="after-cv-fr.typ",
        facts="after-facts-fr.md",
        headings=("PROFIL",),
        location="Laval (Québec)",
        handle="example-cgauthier",
        skill_word="LIMS",
        before_tag="AVANT",
        before_caption="Un CV typique de style Word",
        after_tag="APRÈS",
        after_caption="Le même CV, produit avec vitae",
        fractions=(
            (3, "un tiers"),
            (4, "un quart"),
            (5, "un cinquième"),
            (6, "un sixième"),
            (7, "un septième"),
            (8, "un huitième"),
        ),
        t={
            "empty": "Le bas de la page est vide (environ {part})",
            "empty_n": "Le bas de la page est vide ({pct} %)",
            "contact_late": "Coordonnées lues après l’expérience",
            "link_broken": "Votre lien LinkedIn ressort brisé",
            "bars": "Niveaux de compétence invisibles aux logiciels",
            "no_checks": "Aucun contrôle automatique avant l’envoi",
            "full": "Remplit la page, toujours sur une page",
            "contact_first": "Coordonnées lues en premier",
            "link_ok": "Lien LinkedIn intact",
            "skills_text": "Compétences en texte, lisibles par les logiciels",
            "checks": "{ok} contrôles automatiques réussis avant l’envoi",
            "checks_fail": "{ok} contrôles réussis, {fail} échoués",
        },
    ),
}


def found(match: re.Match[str] | None) -> re.Match[str]:
    if match is None:
        raise SystemExit("expected measurement not found in tool output")
    return match


def run(*cmd: object) -> str:
    done = subprocess.run([str(c) for c in cmd], check=False, capture_output=True, text=True)
    return done.stdout + done.stderr


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/liberation-sans-fonts/{name}", size)


def measure(pdf: Path, png: Path, lang: Lang, ink_pdf: Path | None = None) -> dict[str, str]:
    pages = found(re.search(r"Pages:\s+(\d+)", run("pdfinfo", pdf))).group(1)
    run("pdftoppm", "-r", "100", "-png", "-f", "1", "-l", "1", ink_pdf or pdf, png.with_suffix(""))
    page_png = next(png.parent.glob(png.stem + "-*.png"))
    fill = found(re.search(r"ink from (\d+)% to (\d+)%", run(PY, "-I", SCRIPTS / "measure_fill.py", page_png)))
    text = run(PY, "-I", SCRIPTS / "verify.py", "--text", pdf)
    first_heading = min(text.find(h) for h in lang.headings if h in text)
    return {
        "pages": pages,
        "ink_lo": fill.group(1),
        "ink_hi": fill.group(2),
        "contact_first": "yes" if 0 <= text.find(lang.location) < first_heading else "no",
        "link_ok": "yes" if lang.handle in text else "no",
        "skills_text": "yes" if lang.skill_word in text else "no",
        "level_text": "yes" if re.search(r"\d+\s*%", text) else "no",
    }


Row = tuple[tuple[int, int, int], str]


def rows_for(
    lang: Lang, before: dict[str, str], after: dict[str, str], gate: tuple[int, int]
) -> tuple[list[Row], list[Row]]:
    """The sentences under each page, chosen from what was measured (no claim without a measure)."""
    ok, fail = gate
    t = lang.t
    blank = 100 - int(before["ink_hi"])
    part = min(lang.fractions, key=lambda f: abs(100 / f[0] - blank))[1]
    before_rows: list[Row] = []
    if blank >= 10:
        before_rows.append((BAD, t["empty"].format(part=part)))
    if before["contact_first"] == "no":
        before_rows.append((BAD, t["contact_late"]))
    if before["link_ok"] == "no":
        before_rows.append((BAD, t["link_broken"]))
    if before["skills_text"] == "yes" and before["level_text"] == "no":
        before_rows.append((BAD, t["bars"]))
    before_rows.append((MUTED, t["no_checks"]))
    after_rows: list[Row] = []
    if after["pages"] == "1" and int(after["ink_hi"]) >= 90:
        after_rows.append((GOOD, t["full"]))
    if after["contact_first"] == "yes":
        after_rows.append((GOOD, t["contact_first"]))
    if after["link_ok"] == "yes":
        after_rows.append((GOOD, t["link_ok"]))
    if after["skills_text"] == "yes":
        after_rows.append((GOOD, t["skills_text"]))
    after_rows.append((GOOD if not fail else BAD, t["checks" if not fail else "checks_fail"].format(ok=ok, fail=fail)))

    return before_rows, after_rows


def build(lang: Lang) -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        shutil.copy(HERE / lang.before, tmp / "before.typ")
        shutil.copy(TEMPLATES / "lib.typ", tmp / "lib.typ")
        # real marks, as a vitae build gets them: fetched (SHA-256 pinned), never committed
        harvest = run(PY, "-I", SCRIPTS / "harvest_icons.py", tmp)
        if "empty" in harvest.lower() or not (tmp / "icons.typ").exists():
            raise SystemExit(f"icon harvest failed, refusing to build a hero without icons:\n{harvest}")
        shutil.copy(HERE / lang.cv, tmp / "cv.typ")
        shutil.copy(HERE / lang.facts, tmp / "facts.md")
        typst.compile(tmp / "before.typ", tmp / "before.pdf")
        typst.compile(tmp / "cv.typ", tmp / "after.pdf")
        # text ink only: the full-height sidebar shading would make the fill read 0% to 100%
        typst.compile(tmp / "before.typ", tmp / "before-text.pdf", sys_inputs={"sidebar": "0"})
        typst.compile(tmp / "before.typ", tmp / "before.png", format="png", ppi=150)
        typst.compile(tmp / "cv.typ", tmp / "after.png", format="png", ppi=150)
        before, after = (
            measure(tmp / "before.pdf", tmp / "b100", lang, tmp / "before-text.pdf"),
            measure(tmp / "after.pdf", tmp / "a100", lang),
        )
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
        left, right = (im.resize((PAGE_W, page_h), Image.Resampling.LANCZOS) for im in (left, right))

        before_rows, after_rows = rows_for(lang, before, after, (ok, fail))
        head_h, row_h = 70, 40
        facts_h = 36 + row_h * max(len(before_rows), len(after_rows))
        canvas = Image.new("RGB", (W, head_h + page_h + facts_h), (244, 246, 249))
        d = ImageDraw.Draw(canvas)
        columns = [
            (MARGIN, left, lang.before_tag, lang.before_caption, before_rows),
            (W - MARGIN - PAGE_W, right, lang.after_tag, lang.after_caption, after_rows),
        ]
        for x, page, tag, caption, rows in columns:
            d.text((x, 14), tag, font=font(30, True), fill=INK)
            d.text((x + 150, 22), caption, font=font(22), fill=MUTED)
            canvas.paste(page, (x, head_h))
            d.rectangle((x, head_h, x + PAGE_W - 1, head_h + page_h - 1), outline=(205, 211, 220), width=2)
            for i, (color, line) in enumerate(rows):
                y = head_h + page_h + 22 + i * row_h
                d.ellipse((x, y + 8, x + 14, y + 22), fill=color)
                d.text((x + 28, y), line, font=font(25), fill=INK)
        canvas.save(lang.out, "WEBP", quality=82, method=6)
        print(lang.out, canvas.size, lang.out.stat().st_size)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--lang", choices=sorted(LANGS), help="build one language (default: all)")
    args = parser.parse_args()
    for code in [args.lang] if args.lang else list(LANGS):
        build(LANGS[code])


if __name__ == "__main__":
    main()
