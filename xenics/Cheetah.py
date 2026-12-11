"""Xenics Cheetah 12-bit dual-channel camera."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .CameraControl.Cheetah import (
    COMMAND_START,
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    SYSMODE_12BIT_BIT,
    Exposure,
    ROI,
    Trigger,
    cheetah_registers,
)
from .xenicsEuresys.EuresysCamera import EuresysCameraDual
from .xenicsEuresys.EuresysSerial import euresysSerial
from .xenicsSerial import XenicsSerial, changemaskedregister

_CAMUTIL = Path(__file__).resolve().parent / "camUtilities" / "Cheetah"
_DEFAULT_CAMFILE1 = str(_CAMUTIL / "CHEETAH_A.cam").encode()
_DEFAULT_CAMFILE2 = str(_CAMUTIL / "CHEETAH_B.cam").encode()


class CheetahCamera(EuresysCameraDual):
    """12-bit Cheetah over dual Euresys channels + Xenics serial."""

    def __init__(
        self,
        baud: int = 115200,
        serialport: int = 0,
        board1: int = 0,
        board2: int = 1,
        camfile1: bytes | None = None,
        camfile2: bytes | None = None,
        buffer_size: int = 10000,
    ):
        if camfile1 is None:
            camfile1 = _DEFAULT_CAMFILE1
        if camfile2 is None:
            camfile2 = _DEFAULT_CAMFILE2

        self.serialPort = euresysSerial(serialport, baud=baud)
        self.commands = XenicsSerial(self.serialPort, cmdl=cheetah_registers)

        sysmode = self.commands.getsysmode()
        newsysmode = changemaskedregister(sysmode, SYSMODE_12BIT_BIT, 1)
        self.commands.setsysmode(newsysmode)

        super().__init__(
            board1=board1,
            board2=board2,
            camfile1=camfile1,
            camfile2=camfile2,
            buffer_size=buffer_size,
        )

        self.commands.setCommand(COMMAND_START)

        self.bitsperpixel = 12
        self.sourceDepth = 16
        self.dtype = np.uint16
        self.width = DEFAULT_WIDTH
        self.height = DEFAULT_HEIGHT
        self.name = "Cheetah"

        #Camera Controls interfaces:
        #This are class wrapper around Xenic Serial commands that write instructions to the camera registers directly.
        self.exposure = Exposure(self.commands)
        self.roi = ROI(self.commands)
        self.trigger = Trigger(self)

    def grabIM(self) -> dict:
        im = self.roi.grabIM()
        self.roi.effectiveROI = ((0, 0), (im["height"], im["width"]))
        print(im["width"], im["height"])
        return im
