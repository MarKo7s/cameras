"""Allied Vision / Vimba X backend for the Camera ABC / viewport."""

from __future__ import annotations

import numpy as np

from ..alliedvision.utilities.pixelTypes import get_pixel_format_info
from ..alliedvision.VimbaX import VimbaXCamera

from ..utilities.base import Camera
from ..utilities.errors import CameraNotOpenError, CameraNotStreamingError
from ..utilities.types import FrameStats


class pyVimbaX(Camera):
    """Thin Camera-ABC wrapper around an already-open VimbaXCamera.

    Exposure / ROI / trigger are not exposed on this adapter yet — use
    ``FakeCamera`` to exercise those viewport panels, or the underlying
    ``VimbaXCamera`` feature objects directly.
    """

    def __init__(self, cam: VimbaXCamera) -> None:
        self._cam = cam
        self._open = False
        self._width = 0
        self._height = 0
        self._bit_depth = 0

    def open(self) -> None:
        """Cache geometry from the underlying Vimba device (already opened)."""
        vmb = self._cam._cam
        self._height = int(vmb.Height.get())
        self._width = int(vmb.Width.get())
        info = get_pixel_format_info(vmb.get_pixel_format())
        self._bit_depth = int(info["bits"])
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
        """Return the latest mono frame (HxW) via get_tail(n=1)."""
        if not self._open:
            raise CameraNotOpenError("open() before grab_frame()")
        if not self.is_streaming:
            raise CameraNotStreamingError("start_stream() before grab_frame()")

        result = self._cam.get_tail(1)
        if result is None:
            raise CameraNotStreamingError("get_tail(1) returned None")
        frames, _ids = result
        return frames[0]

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
