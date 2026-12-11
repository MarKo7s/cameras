"""Xenics Bobcat single-channel camera."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .CameraControl.Bobcat import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    Exposure,
    ROI,
    Trigger,
    bobcat_registers,
)
from .xenicsEuresys.EuresysCamera import EuresysCamera
from .xenicsEuresys.EuresysSerial import euresysSerial
from .xenicsSerial import XenicsSerial

_CAMUTIL = Path(__file__).resolve().parent / "camUtilities" / "Bobcat"
_DEFAULT_CAMFILE = str(_CAMUTIL / "F03C.cam").encode()


class BobcatCamera(EuresysCamera):
    """Bobcat over a single Euresys channel + Xenics serial."""

    def __init__(
        self,
        baud: int = 115200,
        serialport: int = 0,
        board: int = 0,
        camfile: bytes | None = None,
        serial: bool = True,
        buffer_size: int = 12000,
    ):
        if camfile is None:
            camfile = _DEFAULT_CAMFILE

        super().__init__(board=board, camfile=camfile, buffer_size=buffer_size)

        print("init Xenics Camera")
        if serial:
            self.serialPort = euresysSerial(serialport, baud=baud)
            self.commands = XenicsSerial(self.serialPort, cmdl=bobcat_registers)
        else:
            self.commands = None
            self.serialPort = None

        self.bitsperpixel = 16
        self.sourceDepth = 16
        self.dtype = np.uint16
        self.width = DEFAULT_WIDTH
        self.height = DEFAULT_HEIGHT
        self.name = "Bobcat"

        if self.commands is not None:
            self.exposure = Exposure(self.commands)
            self.roi = ROI(self.commands)
            self.trigger = Trigger(self)
        else:
            self.exposure = None
            self.roi = None
            self.trigger = None

    def grabIM(self) -> dict:
        if self.roi is None:
            raise RuntimeError("serial disabled; cannot query ROI")
        im = self.roi.grabIM()
        ywidth = self.commands.getROIysize()
        xwidth = self.commands.getROIxsize()
        self.roi.effectiveROI = ((0, 0), (ywidth, xwidth))
        return im
