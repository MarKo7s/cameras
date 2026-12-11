"""Cheetah window ROI via WinRw / WinCl registers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

from .commands import COL_RES, COMMAND_APPLY_ROI, DEFAULT_HEIGHT, DEFAULT_WIDTH, ROW_RES

if TYPE_CHECKING:
    from ...xenicsSerial.serial import XenicsSerial


class ROI:
    def __init__(self, commands: XenicsSerial):
        self._commands = commands
        self.sensor_width = DEFAULT_WIDTH
        self.sensor_height = DEFAULT_HEIGHT
        self.row_res = ROW_RES
        self.col_res = COL_RES
        self.width_inc = COL_RES
        self.height_inc = ROW_RES
        self.offset_x_inc = COL_RES
        self.offset_y_inc = ROW_RES
        self.refresh_limits()
        self.width, self.height, self.offset_x, self.offset_y = self.get()
        self.effectiveROI = ((self.offset_x, self.offset_y), (self.height, self.width))

    def refresh_limits(self) -> None:
        """Window increments are fixed; offset max shrinks with size."""
        self.width_min = COL_RES
        self.width_max = self.sensor_width
        self.height_min = ROW_RES
        self.height_max = self.sensor_height
        self.offset_x_min = 0
        self.offset_y_min = 0
        self.offset_x_max = max(0, self.sensor_width - self.width)
        self.offset_y_max = max(0, self.sensor_height - self.height)

    @staticmethod
    def _snap(value: int, min_val: int, max_val: int, inc: int) -> int:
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

    def get(self) -> Tuple[int, int, int, int]:
        """Return (width, height, offset_x, offset_y) in pixels."""
        rwstart = self._commands.getWinRwStart()
        rwend = self._commands.getWinRwStop()
        clstart = self._commands.getWinClStart()
        clstop = self._commands.getWinClStop()
        height = (rwend - rwstart + 1) * ROW_RES
        width = (clstop - clstart + 1) * COL_RES
        offset_x = clstart * COL_RES
        offset_y = rwstart * ROW_RES
        self.width = width
        self.height = height
        self.offset_x = offset_x
        self.offset_y = offset_y
        self.effectiveROI = ((offset_x, offset_y), (height, width))
        self.refresh_limits()
        return width, height, offset_x, offset_y

    def set(
        self,
        width: int,
        height: int,
        offset_x: int = 0,
        offset_y: int = 0,
    ) -> Tuple[int, int, int, int]:
        """Apply ROI in pixels (Allied Vision-style); snapped to Col/Row resolution."""
        self.refresh_limits()
        width = self._snap(width, self.width_min, self.width_max, self.width_inc)
        height = self._snap(height, self.height_min, self.height_max, self.height_inc)
        offset_x_max = max(0, self.sensor_width - width)
        offset_y_max = max(0, self.sensor_height - height)
        offset_x = self._snap(offset_x, 0, offset_x_max, self.offset_x_inc)
        offset_y = self._snap(offset_y, 0, offset_y_max, self.offset_y_inc)

        clstart = offset_x // COL_RES
        clstop = clstart + width // COL_RES - 1
        rwstart = offset_y // ROW_RES
        rwstop = rwstart + height // ROW_RES - 1

        self._commands.setWinRwStop(rwstop)
        self._commands.setWinClStart(clstart)
        self._commands.setWinClStop(clstop)
        self._commands.setWinRwStart(rwstart)
        self._commands.setCommand(COMMAND_APPLY_ROI)

        return self.get()

    def full(self) -> Tuple[int, int, int, int]:
        return self.set(self.sensor_width, self.sensor_height, 0, 0)

    def grabIM(self) -> dict:
        """Geometry dict used by the Euresys grabber ``setGrabberFrame``."""
        rwstart = self._commands.getWinRwStart()
        rwend = self._commands.getWinRwStop()
        ywidth = (rwend - rwstart + 1) * ROW_RES

        clstart = self._commands.getWinClStart()
        clstop = self._commands.getWinClStop()
        xwidth = (clstop - clstart + 1) * COL_RES

        return dict(
            height=ywidth,
            width=xwidth,
            sourceDepth=16,
            depth=12,
            imsize=xwidth * ywidth,
        )
