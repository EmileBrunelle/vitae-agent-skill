"""The `summary:` and `expected:` arguments of lib.typ reach the <vitae-sec> / <vitae-head> marks (both toolchains),
with and without the workday flag path, and only when declared."""
from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from harness import ROOT
from vitae.verify.declared import check_expected_past
from vitae.verify.groups import typst_query
from vitae.verify.pdf import typst_compile

SRC = ('#import "lib.typ": *\n#set page(width: 14cm, height: 12cm, margin: 2cm)\n'
       '#let section = wd-section((t, body, airy: false) => block[#strong(t) #body])\n'
       '#section("About", summary: true)[Cut costs by 40%.]\n'
       '#section("Work")[#entry("Analyst", "Acme", "2020 – 2022", none)]\n'
       '#section("School")[#entry("B.Sc. Physics", "McGill", "2021 – 2024", none, expected: true)]\n'
       '#section("Later")[#entry("M.Sc.", "McGill", "May 2026", none, expected: "2026-05")]\n')


def test_declared_arguments_reach_the_marks(toolchain: str, tmp_path: Path) -> None:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    src = tmp_path / "d.typ"
    src.write_text(SRC, encoding="utf-8")
    ok, err = typst_compile(str(src), str(tmp_path / "d.pdf"))
    assert ok, err
    marks = typst_query(str(src), "selector(<vitae-sec>).or(<vitae-head>)")
    assert marks is not None
    secs = {m["text"]: m for m in marks if "kind" not in m}
    assert secs["About"].get("summary") is True
    assert "summary" not in secs["Work"] and "summary" not in secs["School"]
    heads = {m["text"]: m for m in marks if m.get("kind") == "entry"}
    assert heads["B.Sc. Physics"].get("expected") is True and "2024" in heads["B.Sc. Physics"].get("dates", "")
    assert "expected" not in heads["Analyst"]
    got = check_expected_past(list(heads.values()), date(2026, 1, 1))
    assert len(got) == 1 and "B.Sc. Physics" in got[0]
    iso = heads["M.Sc."]
    assert iso.get("expected") == "2026-05" and "2026" in iso.get("dates", "")
    assert check_expected_past([iso], date(2026, 5, 31)) == []
    late = check_expected_past([iso], date(2026, 6, 1))
    assert len(late) == 1 and "M.Sc." in late[0]


def _secs(tmp_path: Path, body: str) -> list[str]:
    for f in ("lib.typ", "icons.typ"):
        shutil.copy(ROOT / "templates" / f, tmp_path)
    src = tmp_path / "m.typ"
    src.write_text('#import "lib.typ": *\n#set page(width: 14cm, height: 12cm, margin: 2cm)\n' + body, encoding="utf-8")
    ok, err = typst_compile(str(src), str(tmp_path / "m.pdf"))
    assert ok, err
    marks = typst_query(str(src), "<vitae-sec>")
    assert marks is not None
    return [m["text"] for m in marks]


def test_lib_section_emits_its_own_mark_once_however_the_family_wraps_it(tmp_path: Path) -> None:
    # no wd-section (the witness shape): the lib `section()` marks the title itself
    plain = '#let lib-section = section\n#let section(t, body) = lib-section(t, body, below: 17pt)\n#section("Work")[x]\n#section("School")[y]\n'
    assert _secs(tmp_path, plain) == ["Work", "School"]
    # wd-section around a lib-based `section`: one mark per title, not two
    wrapped = plain.replace("#section(\"Work\")", "#let section = wd-section(section)\n#section(\"Work\")", 1)
    assert _secs(tmp_path, wrapped) == ["Work", "School"]
    # wd-section around a section that draws its own heading: still marked, once
    own = '#let section = wd-section((t, body, airy: false) => block[#strong(t) #body])\n#section("Work")[x]\n'
    assert _secs(tmp_path, own) == ["Work"]
    # the bare lib section()
    assert _secs(tmp_path, '#section("Work")[x]\n') == ["Work"]
