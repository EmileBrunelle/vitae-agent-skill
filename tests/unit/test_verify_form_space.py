"""Off-page and tiny text inside Form XObjects (vitae.verify.formspace), on hand-written PDFs.

Canva can export a page as one form, scaled and flipped by the page's own matrix; pypdf reports the form's text without it.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from vitae.verify.formspace import IDENTITY, matmul
from vitae.verify.text import _text_runs, check_hidden_text

CANVA = ".24 0 0 -.24 0 200 cm"       # top-left origin, 4 units to the point, on a 300 x 200 pt page


def _text(words: str, x: float, y: float, size: float = 40, flip: bool = True) -> str:
    return f"BT /T {size} Tf 1 0 0 {-1 if flip else 1} {x} {y} Tm ({words}) Tj ET"


def _pdf(tmp_path: Path, page: str, *forms: tuple[str, str], indirect: bool = False) -> Path:
    """A one-page PDF; `forms` are (content, extra dictionary entries), named /X1, /X2... and usable from anywhere.
    `indirect` writes the page's resources as a reference (object forms + 6; the next object is the number .1)."""
    names = " ".join(f"/X{i} {i + 5} 0 R" for i in range(1, len(forms) + 1))
    res = f"/Resources << /Font << /T 5 0 R >> /XObject << {names} >> >>"
    page_res = f"/Resources {len(forms) + 6} 0 R" if indirect else res

    def stream(extra: str, content: str) -> str:
        return f"<< {extra} /Length {len(content)} >>\nstream\n{content}\nendstream"
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R {page_res} >>", stream("", page),
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               *(stream(f"/Type /XObject /Subtype /Form /BBox [-9999 -9999 9999 9999] {res} {extra}", c) for c, extra in forms),
               res.removeprefix("/Resources "), ".1"]
    out, offsets = b"%PDF-1.7\n", list[int]()
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = "".join(f"{o:010d} 00000 n \n" for o in offsets)
    end = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{xref}trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF\n"
    path = tmp_path / "form.pdf"
    path.write_bytes(out + end.encode("latin-1"))
    return path


def _runs(pdf: Path) -> tuple[list[str], list[tuple[str, float]]]:
    off, tiny, ran, failure = _text_runs(str(pdf))
    assert ran and not failure
    return [t for _, t in off], [(t, round(size, 1)) for _, t, size in tiny]


def test_the_visible_text_of_a_scaled_flipped_form_is_not_hidden(tmp_path: Path) -> None:
    pdf = _pdf(tmp_path, f"q {CANVA} /X1 Do Q", (_text("Experience", 100, 700), ""))
    assert _runs(pdf) == ([], [])
    assert [m for _, m in check_hidden_text(str(pdf)) if m.startswith(("hidden text: remove", "tiny"))] == []


def test_text_a_form_puts_off_the_page_or_shrinks_is_found(tmp_path: Path) -> None:
    off = _pdf(tmp_path, f"q {CANVA} /X1 Do Q", (_text("Kubernetes", 100, 100) + " " + _text("Terraform", 100, 900), ""))
    assert _runs(off) == (["Terraform"], [])      # y = 200 - .24 x 900, under the page
    small = _pdf(tmp_path, f"q {CANVA} /X1 Do Q", (_text("Kubernetes", 100, 100, 12), ""))
    assert _runs(small) == ([], [("Kubernetes", 2.9)])


def test_a_form_matrix_and_nested_forms_are_followed(tmp_path: Path) -> None:
    inner = (_text("Deep", 0, 0, 10, flip=False), "/Matrix [2 0 0 2 10 20]")
    pdf = _pdf(tmp_path, "q 1 0 0 1 200 50 cm /X2 Do Q", inner, ("q 1 0 0 1 100 0 cm /X1 Do Q " + _text("Outer", 0, 0, 10, flip=False), ""))
    assert _runs(pdf) == (["Deep"], [])           # x = 10 + 100 + 200, past the 300 pt page; "Outer" is back at x = 200


def test_indirect_resources_and_matrix_numbers_are_followed(tmp_path: Path) -> None:
    scale = "8 0 R"                               # the last object, the number .1
    form = (_text("Inside", 500, 1500, 100, flip=False), f"/Matrix [{scale} 0 0 {scale} 0 0]")
    assert _runs(_pdf(tmp_path, "/X1 Do", form, indirect=True)) == ([], [])


@pytest.mark.parametrize("matrix", ["[1 0 0 1]", "[/a 0 0 1 0 0]", "/None"])
def test_a_malformed_matrix_counts_as_none(tmp_path: Path, matrix: str) -> None:
    form = (_text("Inside", 50, 100, 10, flip=False) + _text("Off", 400, 100, 10, flip=False), f"/Matrix {matrix}")
    assert _runs(_pdf(tmp_path, "/X1 Do", form)) == (["Off"], [])


def test_page_text_around_a_form_keeps_the_page_matrix(tmp_path: Path) -> None:
    shrink = "/Matrix [.1 0 0 .1 0 0]"
    pdf = _pdf(tmp_path, _text("Before", 50, 150, 10, flip=False) + " /X1 Do /X2 Do " + _text("After", 50, 100, 10, flip=False),
               (_text("Inside", 500, 500, 100, flip=False), shrink), ("", shrink))
    assert _runs(pdf) == ([], [])


@pytest.mark.parametrize(("m", "n", "point"), [
    ((1, 0, 0, 1, 5, 7), (2, 0, 0, 3, 0, 0), (10, 21)),     # move, then scale
    ((2, 0, 0, 3, 0, 0), (1, 0, 0, 1, 5, 7), (5, 7)),       # scale, then move
    (IDENTITY, (0, 1, -1, 0, 4, 9), (4, 9)),
])
def test_matmul_applies_the_first_matrix_first(m: tuple[float, ...], n: tuple[float, ...], point: tuple[float, float]) -> None:
    assert matmul(m, n)[4:] == point
