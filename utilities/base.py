"""Vendor-agnostic camera abstract base."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from .types import FrameStats


class Camera(ABC):
    """Common interface for all camera backends."""

    def __enter__(self) -> Camera:
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    @abstractmethod
    def open(self) -> None:
        """Open the device / allocate resources."""

    @abstractmethod
    def close(self) -> None:
        """Release the device."""

    @abstractmethod
    def start_stream(self) -> None:
        """Start continuous acquisition."""

    @abstractmethod
    def stop_stream(self) -> None:
        """Stop continuous acquisition."""

    @abstractmethod
    def grab_frame(self) -> np.ndarray:
        """Return one mono frame as HxW ndarray."""

    @property
    @abstractmethod
    def width(self) -> int:
        """Frame width in pixels."""

    @property
    @abstractmethod
    def height(self) -> int:
        """Frame height in pixels."""

    @property
    @abstractmethod
    def bit_depth(self) -> int:
        """Bits per pixel."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable camera name / id."""

    @property
    @abstractmethod
    def is_open(self) -> bool:
        """True if the device is open."""

    @property
    @abstractmethod
    def is_streaming(self) -> bool:
        """True if acquisition is running."""

    @abstractmethod
    def stats(self) -> FrameStats:
        """Return fps and last frame index."""
