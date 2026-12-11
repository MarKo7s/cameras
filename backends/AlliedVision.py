"""Allied Vision / Vimba X backend for the Camera ABC / viewport."""

from __future__ import annotations

import numpy as np

from ..alliedvision.utilities.pixelTypes import get_pixel_format_info
from ..alliedvision.VimbaX import VimbaXCamera

from ..utilities.base import Camera
from ..utilities.errors import CameraNotOpenError, CameraNotStreamingError
from ..utilities.types import FrameStats

_TRIGGER_MODES = ["freeRun", "software", "external"]


class pyVimbaX(Camera):
    """Thin Camera-ABC wrapper around an already-open VimbaXCamera.

    Adapts Exposure, sensor ROI, and simplified trigger modes
    (``freeRun`` / ``software`` / ``external``) for the viewport.
    GPIO line selection, TriggerSelector, and other advanced trigger
    settings stay on ``VimbaXCamera.trigger`` for programmatic setup.
    """

    def __init__(self, cam: VimbaXCamera) -> None:
        self._cam = cam
        self._open = False
        self._width = 0
        self._height = 0
        self._bit_depth = 0

        self._averaging_count = 1
        self._averaging_supported = True

    def open(self) -> None:
        """Cache geometry from the underlying Vimba device (already opened)."""
        self.refresh_geometry()
        self._open = True

    def close(self) -> None:
        self.stop_stream()
        self._cam.destroy()
        self._open = False

    def start_stream(self) -> None:
        if not self._open:
            raise CameraNotOpenError("open() before start_stream()")
        self._cam.start_streaming()

    def stop_stream(self) -> None:
        if self._cam.isStreaming():
            self._cam.stop_streaming()

    def grab_frame(self) -> np.ndarray:
        """Return the latest mono frame (HxW) via get_tail (non-blocking batch)."""
        if not self._open:
            raise CameraNotOpenError("open() before grab_frame()")
        if not self.is_streaming:
            raise CameraNotStreamingError("start_stream() before grab_frame()")

        grab_n = self._averaging_count

        # Peek only: never wait on / disarm set_batch used by acquisition.
        result = self._cam.get_tail(grab_n, wait_for_batch=False)
        if result is None:
            raise CameraNotStreamingError("get_tail(1) returned None")
        frames, _ids = result
        
        if grab_n == 1:
            return frames[0]
        else:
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
        return self._cam.name

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def is_streaming(self) -> bool:
        return self._cam.isStreaming()

    def stats(self) -> FrameStats:
        buf = getattr(self._cam, "_buffer", None)
        last = int(buf._camera_frame_counter) if buf is not None else 0
        return FrameStats(fps=float(self._cam._fps), last_frame_index=last)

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
        """Full sensor width (WidthMax), not the current GenICam Width range max."""
        return int(self._cam.roi.sensor_width)

    @property
    def roi_height_min(self) -> int:
        return int(self._cam.roi.height_min)

    @property
    def roi_height_max(self) -> int:
        """Full sensor height (HeightMax), not the current GenICam Height range max."""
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
        self._cam.roi.set(width, height, offset_x, offset_y)
        self.refresh_geometry()

    def refresh_geometry(self) -> None:
        """Re-read cached frame size / bit depth after ROI or open()."""
        vmb = self._cam._cam
        w, h, _, _ = self._cam.roi.get()
        self._width = int(w)
        self._height = int(h)
        info = get_pixel_format_info(vmb.get_pixel_format())
        self._bit_depth = int(info["bits"])
        self._cam.roi.refresh_limits()

    # --- Trigger ---------------------------------------------------------

    @property
    def trigger_modes(self) -> list[str]:
        return list(_TRIGGER_MODES)

    @property
    def trigger_mode(self) -> str:
        trig = self._cam.trigger
        mode = trig.get_mode()
        if mode == "Off":
            return "freeRun"
        source = trig.get_source()
        if source == "Software":
            return "software"
        return "external"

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
        """One slot stays free for the next write, matching ``RingBuffer.get_tail``."""
        return max(1, int(self._cam._ring_buffer_size) - 1)

    def set_averaging(self, count: int) -> None:
        if count < 1 or not isinstance(count, int):
            return
        self._averaging_count = min(int(count), self.averaging_max)
