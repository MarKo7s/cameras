"""Euresys MultiCam grabber + Camera Link serial helpers."""

from __future__ import annotations

from typing import Any

__all__ = ["EuresysCamera", "EuresysCameraDual", "euresysSerial"]


def __getattr__(name: str) -> Any:
    if name in ("EuresysCamera", "EuresysCameraDual"):
        from .EuresysCamera import EuresysCamera, EuresysCameraDual

        return {"EuresysCamera": EuresysCamera, "EuresysCameraDual": EuresysCameraDual}[
            name
        ]
    if name == "euresysSerial":
        from .EuresysSerial import euresysSerial

        return euresysSerial
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
