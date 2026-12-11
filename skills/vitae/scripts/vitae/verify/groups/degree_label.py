"""Degree label column gate: a list item set after a labelled entry (instead of in `entry(body:)`) starts in the label
column, left of the institution, so the bullets no longer line up under the entry's lines."""
from __future__ import annotations

from vitae.core.base import Mark


def check_label_bullets(marks: list[Mark] | None) -> list[str]:
    """FAIL messages. Marks in document order: a `label` part mark (x = column left, `colw` = column width) is followed by
    the bullet marks of its own body, which start at x + colw or right of it. A bullet mark of the same page that comes
    before the next entry head or section title and starts left of x + colw was set outside `body:`. Needs the bullet
    marks of `list-marker`; a document whose list marker is untagged is not measured."""
    out: list[str] = []
    label: Mark | None = None
    own_head = False                    # the entry head that follows its label is the labelled entry itself
    for m in marks or []:
        k = m.get("kind")
        if k == "label" and "colw" in m and "x" in m:
            label, own_head = m, True
        elif k == "entry" and own_head:
            own_head = False
        elif k in ("entry", "heading") or ("kind" not in m and "page" in m):
            label = None
        elif k == "bullet" and label is not None and "x" in m and m.get("page") == label.get("page"):
            edge = float(label["x"]) + float(label["colw"])
            if float(m["x"]) < edge - 1.5:
                out.append(f'degree label "{label.get("ltxt", "")}": a list item starts at x={float(m["x"]):.0f}pt, left of the '
                           f'institution column (x={edge:.0f}pt); the bullets were set after the entry instead of in '
                           "`entry(body: list[...])`: move them into `body:` so they line up under the entry")
                label = None
    return out
