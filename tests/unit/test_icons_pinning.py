"""harvest_icons.py pins the Iconify content: body and viewBox are checked against SHA-256 digests."""
import sys

import pytest
from _paths import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from vitae import icons

BODY = '<path d="M0 0h8v8z"/>'
BODY_TYP = BODY.replace('"', '\\"')


def fake_fetch(body_for: dict[str, str], width: int = 16):
    """A fetch_set stand-in: every requested icon gets its body from `body_for` (default BODY)."""
    def fetch_set(prefix, names):
        data = {"icons": {n: {"body": body_for.get(f"{prefix}:{n}", BODY)} for n in names},
                "width": width, "height": 16}
        return data, {"name": prefix, "license": {"title": "MIT", "url": "u"}, "version": "1"}
    return fetch_set


def pin_all(monkeypatch):
    pins = {var: (icons.sha256(BODY), icons.sha256("0 0 16 16")) for var in icons.ICONS}
    monkeypatch.setattr(icons, "PINNED", pins)


def harvest(monkeypatch, tmp_path, fetch):
    monkeypatch.setattr(icons, "fetch_set", fetch)
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", str(tmp_path)])
    icons.main()
    return (tmp_path / "icons.typ").read_text(encoding="utf-8")


def test_table_covers_exactly_the_icons():
    assert set(icons.PINNED) == set(icons.ICONS)
    for body_hash, vb_hash in icons.PINNED.values():
        assert len(body_hash) == len(vb_hash) == 64 and int(body_hash, 16) >= 0 and int(vb_hash, 16) >= 0


def test_pinned_content_is_accepted_and_written(monkeypatch, tmp_path, capsys):
    pin_all(monkeypatch)
    text = harvest(monkeypatch, tmp_path, fake_fetch({}))
    assert text.count(f'-body = "{BODY_TYP}"') == len(icons.ICONS)
    assert '#let li-vb = "0 0 16 16"' in text
    assert "not pinned" not in capsys.readouterr().err


def test_one_byte_change_empties_that_icon_only(monkeypatch, tmp_path, capsys):
    pin_all(monkeypatch)
    text = harvest(monkeypatch, tmp_path, fake_fetch({"bi:github": BODY.replace("8v8", "9v8")}))
    assert '#let gh-body = ""' in text and '#let gh-vb = ""' in text
    assert text.count(f'-body = "{BODY_TYP}"') == len(icons.ICONS) - 1
    err = capsys.readouterr().err
    assert err.count("not pinned") == 1 and "gh ('github') content changed upstream; not pinned" in err


def test_viewbox_change_is_rejected(monkeypatch, tmp_path, capsys):
    pin_all(monkeypatch)
    text = harvest(monkeypatch, tmp_path, fake_fetch({}, width=24))   # pins say 16 wide
    assert '-body = "<path' not in text
    assert capsys.readouterr().err.count("content changed upstream; not pinned") == len(icons.ICONS)


def test_icon_missing_from_table_is_never_accepted(monkeypatch, tmp_path, capsys):
    pin_all(monkeypatch)
    monkeypatch.setattr(icons, "PINNED", {v: p for v, p in icons.PINNED.items() if v != "pin"})
    text = harvest(monkeypatch, tmp_path, fake_fetch({}))
    assert '#let pin-body = ""' in text and f'#let web-body = "{BODY_TYP}"' in text
    assert "pin ('map-pin-filled') content changed upstream; not pinned" in capsys.readouterr().err


def test_print_pins_emits_the_table_and_writes_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(icons, "fetch_set", fake_fetch({}))
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", "--print-pins"])
    monkeypatch.chdir(tmp_path)
    icons.main()
    out = capsys.readouterr().out
    assert out.startswith("PINNED: dict[str, tuple[str, str]] = {") and icons.sha256(BODY) in out
    assert not list(tmp_path.iterdir())


def test_folder_still_required_without_print_pins(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py"])
    with pytest.raises(SystemExit) as e:
        icons.main()
    assert e.value.code == 2


def test_print_pins_with_missing_icons_fails_naming_them(monkeypatch, tmp_path, capsys):
    def partial(prefix, names):
        return {}, {}   # network down: no icons come back
    monkeypatch.setattr(icons, "fetch_set", partial)
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", "--print-pins"])
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        icons.main()
    msg = str(exc.value)
    assert exc.value.code != 0 and msg.startswith("FAIL  ICONS: --print-pins got 0/")
    assert all(v in msg for v in icons.ICONS)
    assert "PINNED" not in capsys.readouterr().out


def test_no_folder_and_no_flag_is_a_usage_error(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["harvest_icons.py", "--"])
    with pytest.raises(SystemExit) as exc:
        icons.main()
    assert exc.value.code == 2
    assert "the following arguments are required: folder" in capsys.readouterr().err
