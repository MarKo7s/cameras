"""Scaffolding for camera backends — ABC, types, errors."""

from .base import Camera
from .errors import CameraError, CameraNotOpenError, CameraNotStreamingError
from .types import FrameStats

__all__ = [
    "Camera",
    "CameraError",
    "CameraNotOpenError",
    "CameraNotStreamingError",
    "FrameStats",
]
