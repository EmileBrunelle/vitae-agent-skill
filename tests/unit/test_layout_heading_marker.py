"""A compact mark left of each section heading (gutter bar, numbered pastille) is a boundary device; one mark, a mark
mid-section and a glyph covered by its word box are not. PIL-built rasters, word boxes in PDF points, no typst."""

import pytest
from PIL import Image, ImageDraw
from vitae.verify.layout import check_whitespace
from vitae.verify.page import FURNITURE_SCALE

W, H = 1275, 1650
GAP = 45


def page(tmp_path, kind: str | tuple[str, ...], rows=(0, 0, 0, 0), bullet_box=False):
    """4 sections of 6 text rows (row 0 is the heading line, after a GAP-px white run). `rows[s]` is the row of
    section s that carries a mark left of its first word (None: no mark). kind: 'bar' (4x8 solid), 'pastille'
    (14px filled disc with a digit word box inside), 'bullet' (a 6x6 dot, with `bullet_box` its own word box)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes = []
    y = 200

    def box(x0, y0, x1, y1):
        boxes.append((x0 / FURNITURE_SCALE, y0 / FURNITURE_SCALE, x1 / FURNITURE_SCALE, y1 / FURNITURE_SCALE))

    for s in range(4):
        y += GAP
        for i in range(6):
            for x in range(150, 1100, 60):
                d.rectangle([x, y, x + 44, y + 8], fill=30)
                box(x, y, x + 44, y + 8)
            if rows[s] == i:
                k = kind if isinstance(kind, str) else kind[s]
                if k == "bar":
                    d.rectangle([132, y, 135, y + 8], fill=20)
                elif k == "pastille":
                    d.ellipse([122, y - 3, 136, y + 11], fill=20)
                    d.rectangle([127, y + 1, 131, y + 7], fill=255)
                    box(127, y + 1, 131, y + 7)
                else:
                    d.ellipse([134, y + 1, 139, y + 6], fill=20)
                    if bullet_box:
                        box(134, y + 1, 139, y + 6)
            y += 22
    path = str(tmp_path / "p.png")
    im.save(path)
    return path, boxes


def verdict(tmp_path, kind, **kw):
    png, bx = page(tmp_path, kind, **kw)
    r = list(check_whitespace(png, boxes=bx))
    return any(f for f, _ in r), [m for _, m in r]


@pytest.mark.parametrize("kind", ["bar", "pastille"])
def test_repeated_heading_marker_is_a_boundary_device(tmp_path, kind):
    failed, msgs = verdict(tmp_path, kind)
    assert not failed and any("boundary devices:" in m for m in msgs)


@pytest.mark.parametrize("kind", ["bar", "pastille"])
def test_single_marker_is_a_flourish_not_a_system(tmp_path, kind):
    failed, _ = verdict(tmp_path, kind, rows=(0, None, None, None))
    assert failed


@pytest.mark.parametrize("kind", ["bar", "pastille"])
def test_marks_inside_sections_are_not_boundary_devices(tmp_path, kind):
    # the header-icon case: repeated marks beside text lines that are not a heading
    failed, _ = verdict(tmp_path, kind, rows=(3, 3, 3, 3))
    assert failed


def test_bullet_glyph_covered_by_its_word_box_is_text(tmp_path):
    failed, _ = verdict(tmp_path, "bullet", bullet_box=True)
    assert failed


def test_marks_of_unrelated_geometry_are_not_one_system(tmp_path):
    # a bar at one heading and a pastille at another: two flourishes, not a repeated device
    failed, _ = verdict(tmp_path, ("bar", "pastille", "bar", "bar"), rows=(None, 0, 0, None))
    assert failed


def entries_page(tmp_path, entry_gap, shape, headings=False):
    """4 unmarked section headings, each followed by 2 entries (4 rows) of which the second starts after `entry_gap`
    extra px; the second entry's first line carries a dot or a square at x=130 (list decoration, not a boundary)."""
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    boxes = []

    def box(x0, y0, x1, y1):
        boxes.append((x0 / FURNITURE_SCALE, y0 / FURNITURE_SCALE, x1 / FURNITURE_SCALE, y1 / FURNITURE_SCALE))

    y = 150
    for _ in range(4):
        y += 60
        d.rectangle([150, y, 194, y + 8], fill=30)
        box(150, y, 194, y + 8)
        if headings:
            d.rectangle([132, y, 135, y + 8], fill=20)
        y += 22
        for e in range(2):
            y += entry_gap if e else 0
            for i in range(4):
                for x in range(150, 1100, 60):
                    d.rectangle([x, y, x + 44, y + 8], fill=30)
                    box(x, y, x + 44, y + 8)
                if i == 0 and e == 1:
                    if shape == "bar":
                        d.rectangle([132, y, 135, y + 8], fill=20)
                    elif shape == "dot":
                        d.ellipse([130, y, 138, y + 8], fill=20)
                    else:
                        d.rectangle([128, y - 2, 138, y + 10], fill=20)
                y += 22
    path = str(tmp_path / "e.png")
    im.save(path)
    return path, boxes


@pytest.mark.parametrize("entry_gap", [0, 10, 25, 40])
@pytest.mark.parametrize("shape", ["dot", "square"])
def test_marks_at_entry_level_are_list_decoration_whatever_the_entry_spacing(tmp_path, entry_gap, shape):
    png, bx = entries_page(tmp_path, entry_gap, shape)
    assert any(f for f, _ in check_whitespace(png, boxes=bx))


@pytest.mark.parametrize("entry_gap", [55, 60, 70])
def test_marks_on_half_of_the_top_tier_lines_are_not_a_system(tmp_path, entry_gap):
    # headings and entries tie on the gap above them: the mark sits on 4 of the 8 top-tier lines
    png, bx = entries_page(tmp_path, entry_gap, "dot")
    assert any(f for f, _ in check_whitespace(png, boxes=bx))


def test_the_heading_mark_repeated_at_entry_level_is_decoration(tmp_path):
    # the same bar before every heading AND before every entry: no boundary system
    png, bx = entries_page(tmp_path, 10, "bar", headings=True)
    assert any(f for f, _ in check_whitespace(png, boxes=bx))


def test_many_marks_are_a_pattern_not_a_heading_system(tmp_path, monkeypatch):
    from vitae.verify import page as page_mod
    monkeypatch.setattr(page_mod, "MARKER_CAP", 2)
    failed, _ = verdict(tmp_path, "bar")
    assert failed
