"""Bobcat ROI via ROIx/y start/size registers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

from .commands import COL_RES, DEFAULT_HEIGHT, DEFAULT_WIDTH, ROW_RES

if TYPE_CHECKING:
    from ...xenicsSerial.serial import XenicsSerial


class ROI:
    def __init__(self, commands: XenicsSerial):
        self._commands = commands
        self.sensor_width = DEFAULT_WIDTH
        self.sensor_height = DEFAULT_HEIGHT
        self.row_res = ROW_RES
        self.col_res = COL_RES
        self.width = DEFAULT_WIDTH
        self.height = DEFAULT_HEIGHT
        self.offset_x = 0
        self.offset_y = 0
        self.effectiveROI = ((0, 0), (DEFAULT_HEIGHT, DEFAULT_WIDTH))

    def get(self) -> Tuple[int, int, int, int]:
        width = self._commands.getROIxsize()
        height = self._commands.getROIysize()
        offset_x = self._commands.getROIxstart()
        offset_y = self._commands.getROIystart()
        self.width = width
        self.height = height
        self.offset_x = offset_x
        self.offset_y = offset_y
        self.effectiveROI = ((offset_x, offset_y), (height, width))
        return width, height, offset_x, offset_y

    def set(
        self,
        rowstart: int = 0,
        rowstop: int = 255,
        colstart: int = 0,
        colstop: int = 319,
    ) -> Tuple[int, int, int, int]:
        print("BOBCAT ROI")
        colstart_w = colstart // COL_RES
        colstop_w = colstop // COL_RES
        rowstart_w = rowstart // ROW_RES
        rowstop_w = rowstop // ROW_RES

        width_w = colstop_w - colstart_w
        height_w = rowstop_w - rowstart_w

        print("seting BOBCAT roi to", colstart_w, rowstart_w, width_w, height_w)
        self._commands.setROIxsize(width_w * COL_RES)
        self._commands.setROIxstart(colstart_w * COL_RES)
        self._commands.setROIysize(height_w * ROW_RES)
        self._commands.setROIystart(rowstart_w * ROW_RES)

        self.effectiveROI = (
            (colstart_w * COL_RES, rowstart_w * ROW_RES),
            (height_w * ROW_RES, width_w * COL_RES),
        )
        return self.get()

    def grabIM(self) -> dict:
        sysmode = self._commands.getsysmode()
        extrarow = (sysmode >> 9) & 1
        xwidth = self._commands.getROIxsize()
        ywidth = self._commands.getROIysize()
        print("BOBCAT ROI")
        print(((0, 0), (ywidth, xwidth)))
        return dict(
            height=ywidth + extrarow,
            width=xwidth,
            sourceDepth=16,
            depth=16,
            imsize=xwidth * (ywidth + extrarow),
        )
