"""`revised`: a Mark with some keys replaced, typed.

`{**H, "text": ...}` over Mark's ReadOnly / NotRequired keys is rejected by pyrefly (bad-unpacking): one helper, one ignore, instead of one per test."""
from __future__ import annotations

from typing import TYPE_CHECKING, NotRequired, Unpack

from vitae.core.base import Mark, _MarkExtras

if TYPE_CHECKING:
    from typing_extensions import ReadOnly  # type checking only, as in vitae.core.base


class MarkPatch(_MarkExtras):
    """Any key of a Mark, each optional: the replacement keys of `revised`."""
    text: NotRequired[ReadOnly[str]]
    page: NotRequired[ReadOnly[int]]
    x: NotRequired[ReadOnly[float]]
    y: NotRequired[ReadOnly[float]]


def revised(mark: Mark, **changes: Unpack[MarkPatch]) -> Mark:
    # pyrefly types `Mark | MarkPatch` as the patch (its text is NotRequired); at run time it is the merged dict, which has Mark's `text`.
    return mark | changes  # pyrefly: ignore[bad-return]
