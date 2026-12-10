"""Regression tests for the conv10 convergence & bugfix lot:
- date-place="meta" (role-first & org-first) + entry-sep (em|pipe|dot|paren) through date-adjacency & group-proximity
- date-place="above" multi-entry group-proximity (no paragraph-gluing of next entry's date)
- header-frame all 6 styles
- contact-sep explicit text mid: under contact-style="text"
- pick_design.py --init paper: "a4" for A4 regions (ie, nz, de, ch...) vs "us-letter" for us/ca
- tables.py leading synced with shipped templates (no immediate list-rhythm WARN)
- drawn_fill() adjusted for page-margins("regular"|"wide"|"asym")
- vary.py --no-languages omits languages-form
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from harness import ROOT
from vitae.core.base import LEADING_FAMILY_RATIO_WARN
from vitae.design.emit import paper_for
from vitae.design.init import init_folder
from vitae.design.pick import PickRequest, pick
from vitae.design.tables import FAMILIES
from vitae.variation import main as vary_main
from vitae.verify.groups import check_date_adjacency, check_group_proximity, typst_values
from vitae.verify.source import drawn_fill
from vitae.verify.typst import doc_par_list

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("typst", "pdftotext")),
                                reason="typst CLI / poppler missing")

HEAD = ('#import "lib.typ": *\n'
        '#set page(paper: "a4", margin: page-margins("narrow"))\n'
        '#set text(size: 10.5pt, lang: "en")\n'
        '#set par(leading: 0.52em, spacing: 0.60em)\n'
        '#set list(marker: list-marker("dash", luma(40)), indent: 10pt, spacing: 0.72em, body-indent: 6pt)\n'
        '#let section = wd-section(section)\n')


def _compile(tmp_path: Path, body: str) -> tuple[Path, Path, str]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path / f)
    typ = tmp_path / "cv.typ"
    pdf = tmp_path / "cv.pdf"
    typ.write_text(HEAD + body, encoding="utf-8")
    subprocess.run(["typst", "compile", str(typ), str(pdf)], check=True, capture_output=True, text=True)
    txt = subprocess.run(["pdftotext", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    return typ, pdf, txt


@pytest.mark.parametrize("sep", ["em", "pipe", "dot", "paren"])
@pytest.mark.parametrize("order", ["role-first", "org-first"])
def test_date_place_meta_passes_date_adjacency_and_group_proximity(tmp_path: Path, sep: str, order: str) -> None:
    body = (f'#set-date-place("meta")\n#set-entry-sep("{sep}")\n#set-entry-order("{order}")\n'
            '#section("Experience")[\n'
            '#entry("Senior Engineer", "Acme Corp", "2021 – 2024", "Zurich")\n'
            '- Designed distributed ingestion pipelines for hospital telemetry.\n'
            '- Reduced batch latency by 35% across three production clusters.\n'
            '#entry("Systems Analyst", "Helvetia Labs", "2018 – 2021", "Basel")\n'
            '- Automated nightly reconciliation across 12 clinical databases.\n'
            '- Authored validation runbooks adopted by four engineering squads.\n'
            ']\n')
    typ, pdf, txt = _compile(tmp_path, body)
    assert "Senior Engineer" in txt and "2021 – 2024" in txt
    if sep == "paren":
        assert "(2021 – 2024)" in txt and "Acme Corp, Zurich" in txt
    elif sep == "pipe":
        assert "Acme Corp | Zurich" in txt
    elif sep == "dot":
        assert "Acme Corp · Zurich" in txt
    stats: dict[str, int] = {}
    warns: list[str] = []
    fails = check_date_adjacency(str(typ), str(pdf), warns=warns, stats=stats)
    assert fails == [] and warns == [] and stats["measured"] == 2
    prox = check_group_proximity(str(typ), str(pdf))
    assert not [m for lvl, m in prox if str(lvl) == "FAIL"], prox


def test_date_place_above_multi_entry_passes_group_proximity(tmp_path: Path) -> None:
    body = ('#set-date-place("above")\n'
            '#section("Experience")[\n'
            '#entry("Lead Researcher", "Estudio Norte", "2022 – 2025", "Mexico City")\n'
            '- Conducted 48 usability sessions across mobile banking journeys.\n'
            '- Synthesised onboarding drop-off findings into four product fixes.\n'
            '#entry("UX Researcher", "Banco Sur", "2019 – 2022", "Guadalajara")\n'
            '- Built a searchable research repository spanning 90 studies.\n'
            '- Partnered with product managers to define quarterly test plans.\n'
            ']\n')
    typ, pdf, _ = _compile(tmp_path, body)
    stats: dict[str, int] = {}
    fails = check_date_adjacency(str(typ), str(pdf), stats=stats)
    assert fails == [] and stats["measured"] == 2
    prox = check_group_proximity(str(typ), str(pdf))
    assert not [m for lvl, m in prox if str(lvl) == "FAIL"], prox


@pytest.mark.parametrize("style", ["plain", "top-rule", "bottom-rule", "left-bar", "tinted", "centered"])
def test_header_frame_compiles_and_records_axis(tmp_path: Path, style: str) -> None:
    body = (f'#header-frame(style: "{style}", accent: rgb("#1f3a5f"))[\n'
            '  #text(size: 20pt, weight: "bold")[Ada Lovelace]\n  \\ Mathematician\n]\n'
            '#section("Profile")[Notes on the analytical engine.]\n')
    typ, _, txt = _compile(tmp_path, body)
    assert "Ada Lovelace" in txt
    axes = typst_values(str(typ), "<vitae-axis>", str(tmp_path)) or []
    assert {"axis": "header-style", "value": style} in axes


def test_contact_sep_respects_explicit_text_mid_in_text_mode(tmp_path: Path) -> None:
    body = ('#set-contact-style("text")\n'
            '#let ic = icons-line(luma(40))\n'
            '#contact(ic.pin)[Dublin] #contact-sep(6pt, mid: text(fill: rgb("#1f3a5f"))[|]) #contact(ic.tel)[+353 87 555 0189]\n')
    _, _, txt = _compile(tmp_path, body)
    assert "Dublin | +353 87 555 0189" in txt and "·" not in txt


@pytest.mark.parametrize(("sep", "glyph"), [("em", "—"), ("pipe", "|"), ("dot", "·"), ("paren", ",")])
def test_entry_with_empty_org_opens_its_note_without_separator(tmp_path: Path, sep: str, glyph: str) -> None:
    # conv11 p1: a project entry with no org printed its note as ", Sherbrooke (QC) …"
    body = (f'#set-entry-sep("{sep}")\n'
            '#entry("Place des Tisserands", "", "2024", "Sherbrooke · pedestrian square")\n'
            '#entry("Parc Saint-Henri", "Atelier Boreal", "2023", "Montreal")\n')
    _, _, txt = _compile(tmp_path, body)
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    note = next(ln for ln in lines if "Sherbrooke" in ln)
    assert note.startswith("Sherbrooke"), note
    org = next(ln for ln in lines if "Atelier Boreal" in ln)
    assert glyph in org.split("Atelier Boreal", 1)[1], org


@pytest.mark.parametrize(("region", "want"), [("ie", "a4"), ("nz", "a4"), ("ch", "a4"), ("de", "a4"), ("us", "us-letter"), ("ca", "us-letter"), (None, "us-letter")])
def test_pick_design_init_sets_paper_from_region(tmp_path: Path, region: str | None, want: str) -> None:
    assert paper_for(region) == want
    p = pick(PickRequest(name="Niamh Gallagher", field="procurement", career="mid", check_fonts=False))
    out_dir = tmp_path / (region or "none")
    init_folder(p, str(out_dir), force=True, lang="en", region=region)
    src = (out_dir / "cv.typ").read_text(encoding="utf-8")
    assert f'paper: "{want}"' in src


def test_tables_leading_matches_shipped_templates() -> None:
    for fam, d in FAMILIES.items():
        tpl = ROOT / "templates" / "families" / fam / "resume.typ"
        lead, _ = doc_par_list(tpl.read_text(encoding="utf-8"))
        if lead is None:
            continue
        t_lead = float(d["leading"].removesuffix("em"))
        assert t_lead / lead <= LEADING_FAMILY_RATIO_WARN, f"{fam}: tables={t_lead} vs template={lead}"


@pytest.mark.parametrize(("kind", "want"), [("regular", (91, 93)), ("wide", (91, 93)), ("asym", (92, 94)), ("narrow", (94, 96))])
def test_drawn_fill_adjusts_for_page_margins(tmp_path: Path, kind: str, want: tuple[int, int]) -> None:
    typ = tmp_path / "cv.typ"
    typ.write_text(
        f'// vitae: pages=1 fill=94-96\n// FAMILY: editorial-serif\n'
        f'#set page(paper: "a4", margin: page-margins("{kind}"))\n',
        encoding="utf-8",
    )
    target, warns = drawn_fill(str(typ))
    assert target == want and warns == []


def test_vary_no_languages_omits_languages_form(capsys: pytest.CaptureFixture[str]) -> None:
    vary_main(["--seed", "Hannah Lindstrom", "--family", "quiet-luxury", "--no-languages", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert "languages-form" not in data and "languages-form" not in data["snippets"]
