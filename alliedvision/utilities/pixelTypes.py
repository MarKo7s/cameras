"""Supported VimbaX / Allied Vision pixel format metadata."""

import numpy as np
from vmbpy import PixelFormat

#For Alvium cameras Mono:
#This could be extended to support other cameras and it would need to be hardcoded for each camera.
SUPPORTED_PIXEL_FORMATS = {
    PixelFormat.Mono8: {    'dtype': np.uint8,    'bits': 8,   'conversion': False},
    PixelFormat.Mono10: {   'dtype': np.uint16,   'bits': 10,  'conversion': False},
    PixelFormat.Mono10p: {  'dtype': np.uint16,   'bits': 10,  'conversion': PixelFormat.Mono16},
    PixelFormat.Mono12: {   'dtype': np.uint16,   'bits': 12,  'conversion': False},
    PixelFormat.Mono12p: {  'dtype': np.uint16,   'bits': 12,  'conversion': PixelFormat.Mono16},
                        }


def get_pixel_format_info(pixel_format: PixelFormat) -> dict:
    """Get the information about the pixel format"""
    if pixel_format in SUPPORTED_PIXEL_FORMATS:
        return SUPPORTED_PIXEL_FORMATS[pixel_format]
    else:
        raise ValueError(f"Unsupported pixel format: {pixel_format}") from None
