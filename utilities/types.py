"""Shared camera data types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FrameStats:
    """Acquisition telemetry for viewport / experiment code."""

    fps: float
    last_frame_index: int
