"""IDE stubs for the flat-layout `cameras` package (package-dir maps repo root → cameras)."""

from .backends import FakeCamera as FakeCamera
from .utilities import (
    Camera as Camera,
    CameraError as CameraError,
    CameraNotOpenError as CameraNotOpenError,
    CameraNotStreamingError as CameraNotStreamingError,
    FrameStats as FrameStats,
)

__version__: str
__all__ = [
    "Camera",
    "CameraError",
    "CameraNotOpenError",
    "CameraNotStreamingError",
    "FakeCamera",
    "FrameStats",
    "__version__",
]
