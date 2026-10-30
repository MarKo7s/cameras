"""Structural type for the vmbpy camera object used by these wrappers."""

from typing import Protocol

from vmbpy import BoolFeature, CommandFeature, EnumFeature, FloatFeature, IntFeature


class VimbaCamera(Protocol):
    """GenICam features this package reads off a vmbpy camera.

    vmbpy creates those attributes at runtime (``cam.ExposureTime``, ``cam.Width``, …).
    This protocol is imported only under ``TYPE_CHECKING``.
    """

    def is_streaming(self) -> bool: ...

    ExposureTime: FloatFeature

    Width: IntFeature
    WidthMax: IntFeature
    Height: IntFeature
    HeightMax: IntFeature
    OffsetX: IntFeature
    OffsetY: IntFeature

    TriggerSelector: EnumFeature
    TriggerSource: EnumFeature
    TriggerMode: EnumFeature
    TriggerActivation: EnumFeature
    AcquisitionMode: EnumFeature
    TriggerSoftware: CommandFeature

    LineSelector: EnumFeature
    LineMode: EnumFeature
    LineStatus: BoolFeature
    LineStatusAll: IntFeature
