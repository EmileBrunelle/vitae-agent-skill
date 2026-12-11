"""--tune fill order, the rule step: on an under-full page the section rule moves from the title's line to ABOVE the title
(the fill lever of core.md § Where the section rule sits) BEFORE any rhythm / leading stretch, only for a file that draws
its rule inline without a device of its own. The compile/measure probe is injected: the fake page is
`base + 40 * rhythm + 20 * leading` tall in fill percent, plus RULE_COST when the text sets the rule above."""
from pathlib import Path

import pytest
from vitae.core.env import PdfCheck
from vitae.verify import tune as T
from vitae.verify.typst import read_par, read_rhythm

pytestmark = pytest.mark.usefixtures("tuner_original_compiles")

RULE_COST = 6
BODY = ("#let rhythm = 1.000\n#set text(lang: \"en\")\n#set par(leading: 0.600em, spacing: 0.700em)\n#set list(spacing: 0.500em)\n")
DRAWN = '// VARIATION: v=5 seed=abc boundary=rule-inline bullet=dot\n#set-boundary("rule-inline")\n' + BODY
OWN_RULE = '#let section(t, body) = lib-section(t, body, rule: "inline", stroke: 1pt)\n' + BODY
DEVICE = ('#let section(t, body) = lib-section(t, body, rule: "inline", device: (title, acc, h) => title)\n' + BODY)


def install(monkeypatch: pytest.MonkeyPatch, base: float, log: list[tuple[str, float]] | None = None,
            cost: int = RULE_COST) -> None:
    monkeypatch.setattr(T, "preflight", lambda: PdfCheck(True, "pypdf"))

    def probe(typ: str, candidate: str, expected: int, backend: object) -> tuple[bool, int | None]:
        Path(typ).write_text(candidate, encoding="utf-8")
        par = read_par(candidate)
        assert par is not None
        r = read_rhythm(candidate) or 1.0
        above = '"rule-above"' in candidate or 'rule: "above"' in candidate
        if log is not None:
            log.append(("above" if above else "inline", r))
        return True, round(base + 40 * r + 20 * par[0] + (cost if above else 0))
    monkeypatch.setattr(T, "_probe_text", probe)


def run(tmp_path: Path, text: str) -> tuple[int, str]:
    p = tmp_path / "cv.typ"
    p.write_text(text, encoding="utf-8")
    code, _ = T.tune(str(p), T.FillTarget(1, 94, 96))
    return code, p.read_text(encoding="utf-8")


def test_the_rule_moves_above_the_title_before_any_rhythm_stretch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                  capsys: pytest.CaptureFixture[str]) -> None:
    log: list[tuple[str, float]] = []
    install(monkeypatch, base=38.0, log=log)              # 38 + 40 + 12 = 90 inline, 96 with the rule above: in the window
    code, text = run(tmp_path, DRAWN)
    assert code == 0
    assert '#set-boundary("rule-above")' in text and "rule-inline" not in text.replace("boundary=rule-above", "")
    assert "boundary=rule-above" in text                   # the banner follows, so the variation gate still agrees
    assert read_rhythm(text) == 1.0 and read_par(text) == (0.6, 0.7)      # no spacing stretch was needed
    assert all(r == 1.0 for _, r in log)                   # and none was even probed
    assert "rule above the title" in capsys.readouterr().out


def test_without_the_rule_step_the_rhythm_would_have_done_the_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The control of the test above: a CV with no inline rule to move is stretched through the rhythm as before."""
    install(monkeypatch, base=38.0)
    code, text = run(tmp_path, BODY)
    assert code == 0 and (read_rhythm(text) or 1.0) > 1.0


def test_a_rule_argument_without_a_device_moves_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, base=38.0)
    code, text = run(tmp_path, OWN_RULE)
    assert code == 0 and 'rule: "above"' in text and 'rule: "inline"' not in text and read_rhythm(text) == 1.0


def test_a_family_device_is_never_changed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log: list[tuple[str, float]] = []
    install(monkeypatch, base=38.0, log=log)
    code, text = run(tmp_path, DEVICE)
    assert 'rule: "inline"' in text and 'rule: "above"' not in text and {k for k, _ in log} == {"inline"}
    assert code == 0 and (read_rhythm(text) or 1.0) > 1.0          # the rhythm took over, as it always did


def test_a_page_already_in_range_keeps_its_rule_on_the_title_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, base=44.0, cost=0)                # 44 + 52 = 96: in the window at the start, and the rule above would keep it there
    code, text = run(tmp_path, DRAWN)
    assert code == 0 and '#set-boundary("rule-inline")' in text


def test_an_overshooting_rule_is_not_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, base=40.0)                        # 92 inline, 98 above: over fmax, so the rule stays
    code, text = run(tmp_path, DRAWN)
    assert '#set-boundary("rule-inline")' in text and "rule-above" not in text
    assert code == 0 and (read_rhythm(text) or 1.0) > 1.0


def test_a_rule_above_that_is_not_enough_is_kept_and_the_rhythm_finishes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log: list[tuple[str, float]] = []
    install(monkeypatch, base=33.0, log=log)               # 85 inline, 91 above: still under 94
    code, text = run(tmp_path, DRAWN)
    assert code == 0 and '#set-boundary("rule-above")' in text and (read_rhythm(text) or 1.0) > 1.0
    first_stretch = next(i for i, (_, r) in enumerate(log) if r != 1.0)
    assert all(k == "above" for k, _ in log[first_stretch:])      # every rhythm probe already carries the rule above


def test_the_file_is_restored_when_nothing_reaches_the_target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, base=0.0)
    p = tmp_path / "cv.typ"
    p.write_text(DRAWN, encoding="utf-8")
    code, _ = T.tune(str(p), T.FillTarget(1, 94, 96))
    assert code == 1 and p.read_text(encoding="utf-8") == DRAWN


def test_with_rule_above_unit() -> None:
    assert T.with_rule_above(BODY) is None
    assert T.with_rule_above(DEVICE) is None
    assert T.with_rule_above('#set-boundary("rule-above")\n') is None
    assert T.with_rule_above('#set-boundary( "rule-inline" )\n') == '#set-boundary( "rule-above" )\n'
    for value in ("rule-baseline", "rule-centered"):
        assert T.with_rule_above(f'#set-boundary("{value}")\n') == '#set-boundary("rule-above")\n'


@pytest.mark.parametrize("boundary", ["bar", "none", "band"])
def test_an_overriding_set_boundary_blocks_the_rule_inline_rewrite(boundary: str) -> None:
    text = f'#set-boundary("{boundary}")\n' + OWN_RULE
    assert T.with_rule_above(text) is None
    assert T.with_rule_above(OWN_RULE) is not None


def test_the_phase_is_not_applied_when_set_boundary_overrides_the_rule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log: list[tuple[str, float]] = []
    install(monkeypatch, base=60.0, log=log)
    text = '#set-boundary("bar")\n' + OWN_RULE
    p = tmp_path / "cv.typ"
    p.write_text(text, encoding="utf-8")
    _, report = T.tune(str(p), T.FillTarget(1, 94, 96))
    assert all(k == "inline" for k, _ in log)
    assert "rule above" not in str(report)


def test_a_commented_set_boundary_does_not_block_the_rewrite() -> None:
    assert T.with_rule_above('// #set-boundary("bar")\n' + OWN_RULE) is not None
