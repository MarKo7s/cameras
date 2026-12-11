"""ModeLab cameras — vendor-agnostic ABC, backends, and viewport UI."""

from importlib.metadata import PackageNotFoundError, version
from typing import Any

try:
    __version__ = version("cameras")
except PackageNotFoundError:
    __version__ = "0.4.0"

from .backends import FakeCamera
from .utilities import (
    Camera,
    CameraError,
    CameraNotOpenError,
    CameraNotStreamingError,
    FrameStats,
)

__all__ = [
    "Camera",
    "CameraError",
    "CameraNotOpenError",
    "CameraNotStreamingError",
    "FakeCamera",
    "FrameStats",
    "pyCheetah",
    "pyVimbaX",
    "__version__",
]


def __getattr__(name: str) -> Any:
    if name == "pyVimbaX":
        from .backends import pyVimbaX

        return pyVimbaX
    if name == "pyCheetah":
        from .backends import pyCheetah

        return pyCheetah
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
