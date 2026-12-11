"""Cheetah register map for XenicsSerial."""

from __future__ import annotations

from ...xenicsSerial.packers import IntPacker, StringPacker

cheetah_registers = dict(
    VIDPID=[0x0, 4, "R", IntPacker],
    serialnum=[0x4, 4, "R", IntPacker],
    cameraname=[0x8, 32, "R", StringPacker],
    IntegrationTime=[0x1118, 4, "RW", IntPacker],
    TriggerMode=[0x111C, 4, "RW", IntPacker],
    FrameTime=[0x1124, 4, "RW", IntPacker],
    Prescaler=[0x1140, 4, "RW", IntPacker],
    sysmode=[0x1100, 4, "RW", IntPacker],
    WinRwStart=[0x1144, 4, "RW", IntPacker],
    WinRwStop=[0x1148, 4, "RW", IntPacker],
    WinClStart=[0x114C, 4, "RW", IntPacker],
    WinClStop=[0x1150, 4, "RW", IntPacker],
    PixelMode=[0x1184, 4, "RW", IntPacker],
    ReadoutMode=[0x1188, 4, "RW", IntPacker],
    Command=[0x1200, 4, "RW", IntPacker],
    CommandReady=[0x1204, 4, "RW", IntPacker],
    FixedGain=[0x11FC, 4, "RW", IntPacker],
    FixedOffset=[0x11F8, 4, "RW", IntPacker],
    NrOfframes=[0x1104, 4, "RW", IntPacker],
    Gain=[0x11FC, 4, "RW", IntPacker],
)
