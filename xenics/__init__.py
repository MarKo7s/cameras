"""Xenics cameras (Cheetah, Bobcat) over Euresys + serial register control."""

from __future__ import annotations

from typing import Any

__all__ = [
    "BobcatCamera",
    "CheetahCamera",
]


def __getattr__(name: str) -> Any:
    if name == "CheetahCamera":
        from .Cheetah import CheetahCamera

        return CheetahCamera
    if name == "BobcatCamera":
        from .BobCat import BobcatCamera

        return BobcatCamera
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
