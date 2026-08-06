"""Allied Vision / Vimba X helpers."""

from __future__ import annotations

from typing import Any

__all__ = [
    "VimbaXCamera",
    "VimbaXInterface",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from .VimbaX import VimbaXCamera, VimbaXInterface

        exports = {
            "VimbaXCamera": VimbaXCamera,
            "VimbaXInterface": VimbaXInterface,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
