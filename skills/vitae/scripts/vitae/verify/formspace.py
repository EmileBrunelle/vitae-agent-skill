"""Where a Form XObject puts its text on the page.

pypdf's `extract_text` starts every form from the identity matrix, so its visitors see form coordinates: a page exported
as one scaled, flipped form (Canva does it) reads as text far outside the page box. `FormSpace` follows the nesting from
the operand visitors and gives the matrix those coordinates need.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

Matrix = tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def matmul(m: Sequence[float], n: Sequence[float]) -> Matrix:
    """The PDF product m x n: apply `m` first, then `n`."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3],
            m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def _resolved(value: object) -> object:
    """The object behind an indirect reference, or the value itself."""
    resolve = getattr(value, "get_object", None)
    return resolve() if callable(resolve) else value


def _entry(source: object, key: str) -> object:
    """The resolved value of `key` in a PDF dictionary, None when absent."""
    return _resolved(source.get(key)) if isinstance(source, Mapping) else None


def _form_matrix(form: object) -> Matrix:
    """The form's /Matrix; the identity, its default, when absent or malformed (as PDF readers do)."""
    raw = _entry(form, "/Matrix")
    if not isinstance(raw, Sequence) or len(raw) != 6:
        return IDENTITY
    values: Sequence[object] = raw
    try:
        a, b, c, d, e, f = (float(str(v)) for v in values)
    except ValueError:
        return IDENTITY
    return a, b, c, d, e, f


class FormSpace:
    """The matrix from the current form's coordinates to the page's, kept by pypdf's two operand visitors."""

    def __init__(self, resources: object) -> None:
        self._open: list[tuple[Matrix, object]] = [(IDENTITY, _resolved(resources))]

    @property
    def matrix(self) -> Matrix:
        return self._open[-1][0]

    def before(self, operator: object, operands: object, cm: Sequence[float], _tm: object) -> None:
        """At a `Do`, enter the form it names (an image too: it holds no text, and `after` leaves it at once)."""
        if operator != b"Do":
            return
        outer, resources = self._open[-1]
        name = operands[0] if isinstance(operands, Sequence) and operands else None
        form = _entry(_entry(resources, "/XObject"), str(name))
        self._open.append((matmul(_form_matrix(form), matmul(cm, outer)), _entry(form, "/Resources") or resources))

    def after(self, operator: object, _operands: object, _cm: object, _tm: object) -> None:
        if operator == b"Do":
            self._open.pop()
