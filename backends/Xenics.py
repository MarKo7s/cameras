"""Xenics Cheetah backend for the Camera ABC / viewport."""

from __future__ import annotations

import numpy as np

from ..utilities.base import Camera
from ..utilities.errors import CameraNotOpenError, CameraNotStreamingError
from ..utilities.types import FrameStats
from ..xenics.Cheetah import CheetahCamera

_TRIGGER_MODES = ["freeRun", "software", "external"]


class pyCheetah(Camera):
    """Thin Camera-ABC wrapper around an already-constructed ``CheetahCamera``.

    Adapts exposure, sensor ROI, and simplified trigger modes
    (``freeRun`` / ``software`` / ``external``) for the viewport.
    External trigger routing (``CC1`` / ``CAM``) and buffer sizing stay on
    ``CheetahCamera.trigger`` / ``CheetahCamera.buffer_size`` for programmatic setup.
    """

    def __init__(self, cam: CheetahCamera) -> None:
        self._cam = cam
        self._open = False
        self._width = 0
        self._height = 0
        self._bit_depth = int(getattr(cam, "bitsperpixel", 12))

        self._averaging_count = 1
        self._averaging_supported = True

    def open(self) -> None:
        """Cache geometry from the underlying Cheetah device (already opened)."""
        self.refresh_geometry()
        self._open = True

    def close(self) -> None:
        self.stop_stream()
        self._cam.close()
        self._open = False

    def start_stream(self) -> None:
        if not self._open:
            raise CameraNotOpenError("open() before start_stream()")
        self._cam.startStream()

    def stop_stream(self) -> None:
        if self._cam.streaming:
            self._cam.stopStream()

    def grab_frame(self) -> np.ndarray:
        """Return the latest mono frame (HxW) via ``grabTail``."""
        if not self._open:
            raise CameraNotOpenError("open() before grab_frame()")
        if not self.is_streaming:
            raise CameraNotStreamingError("start_stream() before grab_frame()")

        grab_n = self._averaging_count
        frames, _timestamps, _counters = self._cam.grabTail(grab_n)
        if frames is None:
            raise CameraNotStreamingError("grabTail returned None")

        if grab_n == 1:
            return frames[0]
        return np.mean(frames, axis=0)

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
        return str(self._cam.name)

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def is_streaming(self) -> bool:
        return bool(self._cam.streaming)

    def stats(self) -> FrameStats:
        s = self._cam.stats()
        return FrameStats(fps=float(s["fps"]), last_frame_index=int(s["lastframe"]))

    # --- Exposure --------------------------------------------------------

    @property
    def exposure_time_min(self) -> float:
        return float(self._cam.exposure.min)

    @property
    def exposure_time_max(self) -> float:
        return float(self._cam.exposure.max)

    @property
    def exposure_time(self) -> float:
        return float(self._cam.exposure.get())

    @property
    def exposure_units(self) -> str | None:
        return self._cam.exposure.units

    def set_exposure_time(self, value: float) -> None:
        self._cam.exposure.set(value)

    # --- Sensor ROI ------------------------------------------------------

    @property
    def roi_width_min(self) -> int:
        return int(self._cam.roi.width_min)

    @property
    def roi_width_max(self) -> int:
        return int(self._cam.roi.sensor_width)

    @property
    def roi_height_min(self) -> int:
        return int(self._cam.roi.height_min)

    @property
    def roi_height_max(self) -> int:
        return int(self._cam.roi.sensor_height)

    @property
    def roi_offset_x_min(self) -> int:
        return int(self._cam.roi.offset_x_min)

    @property
    def roi_offset_x_max(self) -> int:
        return int(self._cam.roi.offset_x_max)

    @property
    def roi_offset_y_min(self) -> int:
        return int(self._cam.roi.offset_y_min)

    @property
    def roi_offset_y_max(self) -> int:
        return int(self._cam.roi.offset_y_max)

    @property
    def roi_width(self) -> int:
        return int(self._cam.roi.width)

    @property
    def roi_height(self) -> int:
        return int(self._cam.roi.height)

    @property
    def roi_offset_x(self) -> int:
        return int(self._cam.roi.offset_x)

    @property
    def roi_offset_y(self) -> int:
        return int(self._cam.roi.offset_y)

    def set_roi(self, width: int, height: int, offset_x: int, offset_y: int) -> None:
        was_streaming = self.is_streaming
        if was_streaming:
            self.stop_stream()
        try:
            self._cam.roi.set(width, height, offset_x, offset_y)
            self.refresh_geometry()
        finally:
            if was_streaming:
                self.start_stream()

    def refresh_geometry(self) -> None:
        """Re-read cached frame size / bit depth after ROI or open()."""
        w, h, _, _ = self._cam.roi.get()
        self._width = int(w)
        self._height = int(h)
        self._bit_depth = int(getattr(self._cam, "bitsperpixel", 12))
        self._cam.roi.refresh_limits()

    # --- Trigger ---------------------------------------------------------

    @property
    def trigger_modes(self) -> list[str]:
        return list(_TRIGGER_MODES)

    @property
    def trigger_mode(self) -> str:
        return self._cam.trigger.get_mode()

    def set_trigger_mode(self, mode: str) -> None:
        if mode not in _TRIGGER_MODES:
            return
        was_streaming = self.is_streaming
        if was_streaming:
            self.stop_stream()
        try:
            trig = self._cam.trigger
            if mode == "freeRun":
                trig.freeRun()
            elif mode == "software":
                trig.softwareTrigger()
            else:
                trig.externalTrigger()
        finally:
            if was_streaming:
                self.start_stream()

    def fire_software_trigger(self) -> None:
        self._cam.trigger.trigger_frame()

    # --- Averaging --------------------------------------------------------

    @property
    def is_averaging_supported(self) -> bool:
        return self._averaging_supported

    @property
    def averaging_count(self) -> int:
        return self._averaging_count

    @property
    def averaging_max(self) -> int:
        """Leave one circular slot free, matching Euresys ``buffer_size`` usage."""
        return max(1, int(self._cam.buffer_size) - 1)

    def set_averaging(self, count: int) -> None:
        if count < 1 or not isinstance(count, int):
            return
        self._averaging_count = min(int(count), self.averaging_max)
