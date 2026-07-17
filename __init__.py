"""ModeLab cameras — vendor-agnostic ABC, backends, and viewport UI."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("cameras")
except PackageNotFoundError:
    __version__ = "0.1.0"

from .backends import FakeCamera, pyVimbaX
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
    "pyVimbaX",
    "__version__",
]
