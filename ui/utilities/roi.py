"""ROI helpers for camera UI."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg


def crop_roi(frame: np.ndarray, roi: pg.ROI) -> np.ndarray:
    """Crop frame pixels under the ROI (row-major HxW)."""
    pos = roi.pos()
    size = roi.size()
    x0 = int(np.floor(pos.x()))
    y0 = int(np.floor(pos.y()))
    x1 = int(np.ceil(pos.x() + size.x()))
    y1 = int(np.ceil(pos.y() + size.y()))

    h, w = frame.shape[:2]
    x0 = max(0, min(x0, w))
    x1 = max(0, min(x1, w))
    y0 = max(0, min(y0, h))
    y1 = max(0, min(y1, h))
    if x1 <= x0 or y1 <= y0:
        return np.empty((0, 0), dtype=frame.dtype)
    return frame[y0:y1, x0:x1]
