"""Bobcat register map for XenicsSerial."""

from __future__ import annotations

from ...xenicsSerial.packers import IntPacker, StringPacker

bobcat_registers = dict(
    exposure=[0x1100 + 0xE4, 4, "RW", IntPacker],
    triggermode=[0x1100 + 0x18, 4, "RW", IntPacker],
    triggertimer=[0x1100 + 0x28, 4, "RW", IntPacker],
    sysmode=[0x1100, 4, "RW", IntPacker],
    ROIxstart=[0x1100 + 0x54, 4, "RW", IntPacker],
    ROIystart=[0x1100 + 0x58, 4, "RW", IntPacker],
    ROIxsize=[0x1100 + 0x5C, 4, "RW", IntPacker],
    ROIysize=[0x1100 + 0x60, 4, "RW", IntPacker],
    VIDPID=[0x0, 4, "R", IntPacker],
    serialnum=[0x4, 4, "R", IntPacker],
    cameraname=[0x8, 32, "R", StringPacker],
    correctionSource=[0x1100 + 0x112C, 4, "RW", IntPacker],
    trueNUC=[0x18C0, 4, "RW", IntPacker],
    trueNUCStatus=[0x18C0 + 0x28, 4, "R", IntPacker],
    gainmode=[0x1100 + 0xB0, 4, "RW", IntPacker],
    autogainmanconfig=[0x1100 + 0x04, 4, "RW", IntPacker],
    triggerindelay=[0x1100 + 0x1C, 4, "RW", IntPacker],
    AutoExpConfig=[0x1880 + 0x08, 4, "RW", IntPacker],
    HistogramEqualizationConfig=[0x1980, 4, "RW", IntPacker],
    GainMode=[0x1100 + 0xB0, 4, "RW", IntPacker],
    Command=[0x1200, 4, "RW", IntPacker],
    IntMode=[0x1100 + 0xE0, 4, "RW", IntPacker],
)
