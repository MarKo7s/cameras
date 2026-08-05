from typing import Protocol

from vmbpy import BoolFeature, CommandFeature, EnumFeature, FloatFeature, IntFeature


class VimbaCamera(Protocol):
    """
    Structural typing for the VmbPy Camera object as used by this project.

    VmbPy exposes GenICam features dynamically (as attributes like `cam.LineSelector`).
    The runtime object has these attributes, but Pyright/basedpyright may not.
    This Protocol tells the type checker which feature attributes are expected.
    """

    def is_streaming(self) -> bool: ...

    # Exposure
    ExposureTime: FloatFeature

    # ROI / geometry
    Width: IntFeature
    WidthMax: IntFeature
    Height: IntFeature
    HeightMax: IntFeature
    OffsetX: IntFeature
    OffsetY: IntFeature

    # Triggering / GPIO
    TriggerSelector: EnumFeature
    TriggerSource: EnumFeature
    TriggerMode: EnumFeature
    TriggerActivation: EnumFeature
    AcquisitionMode: EnumFeature
    TriggerSoftware: CommandFeature

    # Line (GPIO) selection/output
    LineSelector: EnumFeature
    LineMode: EnumFeature
    LineStatus: BoolFeature
    LineStatusAll: IntFeature
