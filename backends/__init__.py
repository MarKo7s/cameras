"""Concrete camera backends (FakeCamera, Allied Vision, …)."""

from __future__ import annotations

from typing import Any

from .fake import FakeCamera

__all__ = ["FakeCamera", "pyVimbaX"]


def __getattr__(name: str) -> Any:
    if name == "pyVimbaX":
        from .AlliedVision import pyVimbaX

        return pyVimbaX
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
