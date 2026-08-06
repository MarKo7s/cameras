from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from typings.cameras.backends.AlliedVision import VimbaCamera


class ROI:
    def __init__(self, cam: VimbaCamera):
        self._cam = cam
        # Full sensor size (stable); Width/Height.get_range() max shrinks with offsets.
        self.sensor_width = int(cam.WidthMax.get())
        self.sensor_height = int(cam.HeightMax.get())
        self.refresh_limits()
        self.width, self.height, self.offset_x, self.offset_y = self.get()

    def refresh_limits(self) -> None:
        """Re-read Width/Height/Offset ranges from the device (offset max depends on size)."""
        cam = self._cam
        self.width_min, self.width_max = cam.Width.get_range()
        self.width_inc = cam.Width.get_increment()
        self.height_min, self.height_max = cam.Height.get_range()
        self.height_inc = cam.Height.get_increment()
        self.offset_x_min, self.offset_x_max = cam.OffsetX.get_range()
        self.offset_x_inc = cam.OffsetX.get_increment()
        self.offset_y_min, self.offset_y_max = cam.OffsetY.get_range()
        self.offset_y_inc = cam.OffsetY.get_increment()


    def get(self) -> Tuple[int, int, int, int]:
        self.width = self._cam.Width.get()
        self.height = self._cam.Height.get()
        self.offset_x = self._cam.OffsetX.get()
        self.offset_y = self._cam.OffsetY.get()
        return self.width, self.height, self.offset_x, self.offset_y

    @staticmethod
    def _snap(value: int, min_val: int, max_val: int, inc: int) -> int:
        """Clip to range and align to GenICam increment (round down toward min)."""
        value = int(value)
        if value < min_val:
            value = min_val
        elif value > max_val:
            value = max_val
        if inc and inc > 1:
            value = min_val + ((value - min_val) // inc) * inc
            if value > max_val:
                value = min_val + ((max_val - min_val) // inc) * inc
        return value

    def set(self, width: int, height: int, offset_x: int, offset_y: int):
        """Apply ROI; values are snapped to device increments (e.g. Alvium step 8)."""
        self.refresh_limits()
        width = self._snap(width, self.width_min, self.width_max, self.width_inc)
        height = self._snap(height, self.height_min, self.height_max, self.height_inc)

        self._cam.OffsetX.set(0)
        self._cam.OffsetY.set(0)
        self._cam.Width.set(width)
        self._cam.Height.set(height)

        self.refresh_limits()
        offset_x = self._snap(offset_x, self.offset_x_min, self.offset_x_max, self.offset_x_inc)
        offset_y = self._snap(offset_y, self.offset_y_min, self.offset_y_max, self.offset_y_inc)
        self._cam.OffsetX.set(offset_x)
        self._cam.OffsetY.set(offset_y)
        self.refresh_limits()
        return self.get()

    def full(self):
        self._cam.OffsetX.set(0)
        self._cam.OffsetY.set(0)
        self._cam.Width.set(self._cam.WidthMax.get())
        self._cam.Height.set(self._cam.HeightMax.get())
        self.refresh_limits()
        return self.get()
