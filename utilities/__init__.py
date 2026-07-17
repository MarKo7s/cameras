"""Scaffolding for camera backends — ABC, types, errors."""

from .base import Camera
from .buffers import RingBuffer
from .errors import CameraError, CameraNotOpenError, CameraNotStreamingError
from .types import FrameStats

__all__ = [
    "Camera",
    "CameraError",
    "CameraNotOpenError",
    "CameraNotStreamingError",
    "FrameStats",
    "RingBuffer",
]
