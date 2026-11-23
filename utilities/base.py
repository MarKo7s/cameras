"""Vendor-agnostic camera abstract base — contract for viewport / ModeLab wraps.

Required: open/close/stream/grab + geometry + stats.
Optional (override to enable UI panels): exposure, frame averaging, sensor ROI, trigger.
Unsupported optionals keep the defaults below (``None`` / no-op); the viewport
hides those controls.
"""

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

    # --- Required: lifecycle / frames ------------------------------------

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

    # --- Optional: exposure (``None`` => UI hides Exposure) --------------

    @property
    def exposure_time_min(self) -> float | None:
        return None

    @property
    def exposure_time_max(self) -> float | None:
        return None

    @property
    def exposure_time(self) -> float | None:
        return None

    @property
    def exposure_units(self) -> str | None:
        """Unit string (e.g. ``\"µs\"``), or ``None`` if unknown / unsupported."""
        return None

    def set_exposure_time(self, value: float) -> None:
        """Set exposure time. No-op if unsupported."""

    # --- Optional: sensor ROI (``roi_width_max is None`` => UI hides ROI) -

    @property
    def roi_width_min(self) -> int | None:
        return None

    @property
    def roi_width_max(self) -> int | None:
        return None

    @property
    def roi_height_min(self) -> int | None:
        return None

    @property
    def roi_height_max(self) -> int | None:
        return None

    @property
    def roi_offset_x_min(self) -> int | None:
        return None

    @property
    def roi_offset_x_max(self) -> int | None:
        return None

    @property
    def roi_offset_y_min(self) -> int | None:
        return None

    @property
    def roi_offset_y_max(self) -> int | None:
        return None

    @property
    def roi_width(self) -> int | None:
        return None

    @property
    def roi_height(self) -> int | None:
        return None

    @property
    def roi_offset_x(self) -> int | None:
        return None

    @property
    def roi_offset_y(self) -> int | None:
        return None

    def set_roi(self, width: int, height: int, offset_x: int, offset_y: int) -> None:
        """Apply sensor ROI. No-op if unsupported."""

    def refresh_geometry(self) -> None:
        """Re-read cached frame size after ROI change. No-op if unsupported."""

    # --- Optional: trigger (``None`` / empty => UI hides Trigger) --------

    @property
    def trigger_modes(self) -> list[str] | None:
        """User-facing modes (e.g. ``freeRun``, ``software``, ``external``)."""
        return None

    @property
    def trigger_mode(self) -> str | None:
        return None

    def set_trigger_mode(self, mode: str) -> None:
        """Select a mode from :attr:`trigger_modes`. No-op if unsupported."""

    def fire_software_trigger(self) -> None:
        """Fire one software trigger. No-op if unsupported."""

    # --- Optional: frame averaging (``False`` => UI hides Averaging) ------

    @property
    def is_averaging_supported(self) -> bool:
        """Return True if grab_frame can average a tail of frames."""
        return False

    @property
    def averaging_count(self) -> int | None:
        """Current tail length, or ``None`` if unsupported."""
        return None

    @property
    def averaging_max(self) -> int | None:
        """Largest tail length the backend can average, or ``None`` if unsupported."""
        return None

    def set_averaging(self, count: int) -> None:
        """Set averaging count. No-op if unsupported."""
        
