"""Synthetic camera for UI development without hardware."""

from __future__ import annotations

import time

import numpy as np

from ..utilities.base import Camera
from ..utilities.errors import CameraNotOpenError, CameraNotStreamingError
from ..utilities.types import FrameStats


class FakeCamera(Camera):
    """Drifting Gaussian beam with constant integrated energy (good for power-meter tests)."""

    def __init__(
        self,
        width: int = 640,
        height: int = 480,
        bit_depth: int = 8,
        target_fps: float = 30.0,
        name: str = "FakeCamera",
    ) -> None:
        self._sensor_width = width
        self._sensor_height = height
        self._width = width
        self._height = height
        self._offset_x = 0
        self._offset_y = 0
        self._bit_depth = bit_depth
        self._target_fps = target_fps
        self._name = name
        self._open = False
        self._streaming = False
        self._frame_index = 0
        self._fps = 0.0
        self._fps_count = 0
        self._fps_t0 = 0.0
        self._exposure_min = 100.0
        self._exposure_max = 100_000.0
        self._exposure = 10_000.0
        self._exposure_units: str | None = "µs"
        self._trigger_mode = "freeRun"
        yy, xx = np.mgrid[0:height, 0:width]
        self._yy = yy.astype(np.float32)
        self._xx = xx.astype(np.float32)
        self._rng = np.random.default_rng(0)
        # Keep the beam well inside the sensor so ROI tracking stays meaningful.
        self._sigma = 0.06 * min(width, height)
        self._margin = 3.0 * self._sigma

    def open(self) -> None:
        self._open = True
        self._frame_index = 0
        self._fps = 0.0
        self._fps_count = 0
        self._fps_t0 = time.perf_counter()

    def close(self) -> None:
        self.stop_stream()
        self._open = False

    def start_stream(self) -> None:
        if not self._open:
            raise CameraNotOpenError("open() before start_stream()")
        self._streaming = True
        self._fps_count = 0
        self._fps_t0 = time.perf_counter()

    def stop_stream(self) -> None:
        self._streaming = False

    def grab_frame(self) -> np.ndarray:
        if not self._open:
            raise CameraNotOpenError("open() before grab_frame()")
        if not self._streaming:
            raise CameraNotStreamingError("start_stream() before grab_frame()")

        t = self._frame_index / max(self._target_fps, 1.0)
        # Path stays inside the margin so the beam is not clipped by the frame.
        ax = max(self._sensor_width * 0.5 - self._margin, 1.0)
        ay = max(self._sensor_height * 0.5 - self._margin, 1.0)
        cx = self._sensor_width * 0.5 + ax * 0.85 * np.sin(2.0 * np.pi * 0.07 * t)
        cy = self._sensor_height * 0.5 + ay * 0.85 * np.cos(2.0 * np.pi * 0.05 * t)

        blob = np.exp(
            -((self._xx - cx) ** 2 + (self._yy - cy) ** 2) / (2.0 * self._sigma**2)
        )
        total = float(blob.sum())
        if total > 0.0:
            blob /= total

        peak = float((2**self._bit_depth) - 1)
        # Constant beam energy; amplitude kept below saturation.
        energy = 0.75 * peak * (2.0 * np.pi * self._sigma**2)
        noise = self._rng.normal(0.0, 0.004 * peak, size=blob.shape).astype(np.float32)
        frame = np.clip(blob * energy + noise, 0.0, peak)

        if self._bit_depth <= 8:
            full = frame.astype(np.uint8)
        else:
            full = frame.astype(np.uint16)

        x0, y0 = self._offset_x, self._offset_y
        out = full[y0 : y0 + self._height, x0 : x0 + self._width]

        self._frame_index += 1
        self._fps_count += 1
        now = time.perf_counter()
        dt = now - self._fps_t0
        if dt >= 1.0:
            self._fps = self._fps_count / dt
            self._fps_count = 0
            self._fps_t0 = now
        return out

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def bit_depth(self) -> int:
        return self._bit_depth

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def is_streaming(self) -> bool:
        return self._streaming

    def stats(self) -> FrameStats:
        return FrameStats(fps=self._fps, last_frame_index=self._frame_index)

    # --- Exposure --------------------------------------------------------

    @property
    def exposure_time_min(self) -> float:
        return self._exposure_min

    @property
    def exposure_time_max(self) -> float:
        return self._exposure_max

    @property
    def exposure_time(self) -> float:
        return self._exposure

    @property
    def exposure_units(self) -> str | None:
        return self._exposure_units

    def set_exposure_time(self, value: float) -> None:
        self._exposure = float(np.clip(value, self._exposure_min, self._exposure_max))

    # --- Sensor ROI ------------------------------------------------------

    @property
    def roi_width_min(self) -> int:
        return 16

    @property
    def roi_width_max(self) -> int:
        return self._sensor_width

    @property
    def roi_height_min(self) -> int:
        return 16

    @property
    def roi_height_max(self) -> int:
        return self._sensor_height

    @property
    def roi_offset_x_min(self) -> int:
        return 0

    @property
    def roi_offset_x_max(self) -> int:
        return max(0, self._sensor_width - self._width)

    @property
    def roi_offset_y_min(self) -> int:
        return 0

    @property
    def roi_offset_y_max(self) -> int:
        return max(0, self._sensor_height - self._height)

    @property
    def roi_width(self) -> int:
        return self._width

    @property
    def roi_height(self) -> int:
        return self._height

    @property
    def roi_offset_x(self) -> int:
        return self._offset_x

    @property
    def roi_offset_y(self) -> int:
        return self._offset_y

    def set_roi(self, width: int, height: int, offset_x: int, offset_y: int) -> None:
        w = int(np.clip(width, self.roi_width_min, self.roi_width_max))
        h = int(np.clip(height, self.roi_height_min, self.roi_height_max))
        max_ox = max(0, self._sensor_width - w)
        max_oy = max(0, self._sensor_height - h)
        self._width = w
        self._height = h
        self._offset_x = int(np.clip(offset_x, 0, max_ox))
        self._offset_y = int(np.clip(offset_y, 0, max_oy))

    def refresh_geometry(self) -> None:
        pass  # width/height already updated in set_roi

    # --- Trigger ---------------------------------------------------------

    @property
    def trigger_modes(self) -> list[str]:
        return ["freeRun", "software"]

    @property
    def trigger_mode(self) -> str:
        return self._trigger_mode

    def set_trigger_mode(self, mode: str) -> None:
        if mode not in self.trigger_modes:
            return
        self._trigger_mode = mode

    def fire_software_trigger(self) -> None:
        pass
