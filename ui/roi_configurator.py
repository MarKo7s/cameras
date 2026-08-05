"""Interactive sensor-ROI configurator dialog."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QRectF, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from cameras.utilities import Camera


class ROIConfigurator(QDialog):
    """Compact sensor preview; drag/resize ROI or edit spinboxes; Apply commits."""

    applied = Signal(int, int, int, int)  # width, height, offset_x, offset_y

    def __init__(
        self,
        cam: Camera,
        parent=None,
        background: np.ndarray | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("ROI configurator")
        self._cam = cam
        self._syncing = False
        if cam.roi_width_max is None or cam.roi_height_max is None:
            raise ValueError("Camera does not support sensor ROI")
        self._sensor_w = int(cam.roi_width_max)
        self._sensor_h = int(cam.roi_height_max)

        self._view = pg.GraphicsLayoutWidget()
        self._view.setMinimumSize(360, 280)
        self._vb = self._view.addViewBox(lockAspect=True, enableMenu=False)
        # Static sensor frame only — no pan / zoom / wheel navigation.
        self._vb.setMouseEnabled(x=False, y=False)
        self._vb.setMenuEnabled(False)
        self._vb.disableAutoRange()
        self._vb.invertY(True)
        # Margin around the sensor so full-frame ROI corner handles stay draggable.
        margin = max(8, int(0.03 * max(self._sensor_w, self._sensor_h)))
        self._margin = margin
        x0, y0 = -margin, -margin
        x1, y1 = self._sensor_w + margin, self._sensor_h + margin
        self._vb.setLimits(
            xMin=x0,
            xMax=x1,
            yMin=y0,
            yMax=y1,
            minXRange=x1 - x0,
            maxXRange=x1 - x0,
            minYRange=y1 - y0,
            maxYRange=y1 - y0,
        )

        ox0 = int(cam.roi_offset_x or 0)
        oy0 = int(cam.roi_offset_y or 0)
        w0 = int(cam.roi_width or self._sensor_w)
        h0 = int(cam.roi_height or self._sensor_h)
        w_min = int(cam.roi_width_min or 1)
        h_min = int(cam.roi_height_min or 1)

        canvas = np.full((self._sensor_h, self._sensor_w), 40, dtype=np.uint8)
        self._paste_frame(canvas, background, ox0, oy0, w0, h0, cam.bit_depth)
        self._img = pg.ImageItem(canvas, axisOrder="row-major")
        self._vb.addItem(self._img)

        self._roi = pg.ROI(
            [ox0, oy0],
            [w0, h0],
            pen=pg.mkPen((0, 200, 80), width=2),
            maxBounds=QRectF(0, 0, self._sensor_w, self._sensor_h),
            movable=True,
            resizable=True,
        )
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._vb.addItem(self._roi)
        self._roi.sigRegionChangeFinished.connect(self._roi_to_spins)
        self._roi.sigRegionChanged.connect(self._roi_to_spins)

        digits = max(4, len(str(max(self._sensor_w, self._sensor_h))))
        self._w = self._spin(w_min, self._sensor_w, w0, digits)
        self._h = self._spin(h_min, self._sensor_h, h0, digits)
        self._ox = self._spin(0, max(0, self._sensor_w - w0), ox0, digits)
        self._oy = self._spin(0, max(0, self._sensor_h - h0), oy0, digits)
        for sp in (self._w, self._h, self._ox, self._oy):
            sp.valueChanged.connect(self._spins_to_roi)

        spins = QHBoxLayout()
        spins.setSpacing(8)
        for lbl, sp in (("W", self._w), ("H", self._h), ("OX", self._ox), ("OY", self._oy)):
            spins.addWidget(QLabel(lbl))
            spins.addWidget(sp)
        spins.addStretch(1)

        reset_btn = QPushButton("Reset")
        reset_btn.setFixedWidth(72)
        apply_btn = QPushButton("Apply")
        apply_btn.setFixedWidth(72)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedWidth(72)
        reset_btn.clicked.connect(self._reset_full)
        apply_btn.clicked.connect(self._apply)
        cancel_btn.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addWidget(reset_btn)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(apply_btn)

        root = QVBoxLayout(self)
        root.addWidget(self._view, stretch=1)
        root.addLayout(spins)
        root.addLayout(buttons)

        # Compact dialog with room for full-frame ROI handles.
        self.resize(560, 480)
        self._fit_sensor()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._fit_sensor()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_sensor()

    def _fit_sensor(self) -> None:
        m = self._margin
        self._vb.setRange(
            xRange=(-m, self._sensor_w + m),
            yRange=(-m, self._sensor_h + m),
            padding=0.0,
        )

    def _paste_frame(
        self,
        canvas: np.ndarray,
        background: np.ndarray | None,
        ox: int,
        oy: int,
        w: int,
        h: int,
        bit_depth: int,
    ) -> None:
        """Overlay last frame on gray canvas at ROI status OX/OY.

        Uses status W/H when the frame matches; otherwise pastes the frame's
        own shape at OX/OY if it still fits on the sensor.
        """
        if background is None:
            return
        bg = np.asarray(background)
        if bg.ndim > 2:
            bg = bg[..., 0]
        if bg.ndim != 2:
            return
        fh, fw = int(bg.shape[0]), int(bg.shape[1])
        # Prefer ROI status size when it matches the frozen frame.
        if (fh, fw) == (h, w):
            ph, pw = h, w
        else:
            ph, pw = fh, fw
        if ox < 0 or oy < 0 or ox + pw > self._sensor_w or oy + ph > self._sensor_h:
            return
        patch = bg[:ph, :pw]
        if patch.dtype != np.uint8:
            peak = max((2 ** int(bit_depth)) - 1, 1)
            patch = (np.clip(patch.astype(np.float32) / peak, 0.0, 1.0) * 255.0).astype(
                np.uint8
            )
        canvas[oy : oy + ph, ox : ox + pw] = patch

    @staticmethod
    def _spin(lo: int, hi: int, value: int, digits: int) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, max(lo, hi))
        sp.setValue(int(np.clip(value, lo, max(lo, hi))))
        # Room for digits + stepper buttons (numbers were getting clipped at 72px).
        sp.setMinimumWidth(24 + digits * 10 + 28)
        sp.setMaximumWidth(140)
        return sp

    def _read_roi(self) -> tuple[int, int, int, int]:
        pos, size = self._roi.pos(), self._roi.size()
        w = max(1, int(round(abs(size.x()))))
        h = max(1, int(round(abs(size.y()))))
        ox = int(round(pos.x()))
        oy = int(round(pos.y()))
        w_min = int(self._cam.roi_width_min or 1)
        h_min = int(self._cam.roi_height_min or 1)
        w = int(np.clip(w, w_min, self._sensor_w))
        h = int(np.clip(h, h_min, self._sensor_h))
        ox = int(np.clip(ox, 0, max(0, self._sensor_w - w)))
        oy = int(np.clip(oy, 0, max(0, self._sensor_h - h)))
        return w, h, ox, oy

    def _roi_to_spins(self) -> None:
        if self._syncing:
            return
        self._syncing = True
        w, h, ox, oy = self._read_roi()
        self._ox.setRange(0, max(0, self._sensor_w - w))
        self._oy.setRange(0, max(0, self._sensor_h - h))
        self._w.setValue(w)
        self._h.setValue(h)
        self._ox.setValue(ox)
        self._oy.setValue(oy)
        self._syncing = False

    def _spins_to_roi(self) -> None:
        if self._syncing:
            return
        self._syncing = True
        w, h = self._w.value(), self._h.value()
        self._ox.setRange(0, max(0, self._sensor_w - w))
        self._oy.setRange(0, max(0, self._sensor_h - h))
        ox, oy = self._ox.value(), self._oy.value()
        # Block ROI signals so H/W edits are not overwritten by a stale callback.
        self._roi.sigRegionChanged.disconnect(self._roi_to_spins)
        self._roi.sigRegionChangeFinished.disconnect(self._roi_to_spins)
        try:
            self._roi.setPos([ox, oy], update=False)
            self._roi.setSize([w, h], update=True)
        finally:
            self._roi.sigRegionChanged.connect(self._roi_to_spins)
            self._roi.sigRegionChangeFinished.connect(self._roi_to_spins)
        self._syncing = False

    def _reset_full(self) -> None:
        """Restore ROI preview to the full sensor frame (Apply still commits)."""
        self._syncing = True
        self._ox.setRange(0, 0)
        self._oy.setRange(0, 0)
        self._w.setValue(self._sensor_w)
        self._h.setValue(self._sensor_h)
        self._ox.setValue(0)
        self._oy.setValue(0)
        self._roi.sigRegionChanged.disconnect(self._roi_to_spins)
        self._roi.sigRegionChangeFinished.disconnect(self._roi_to_spins)
        try:
            self._roi.setPos([0, 0], update=False)
            self._roi.setSize([self._sensor_w, self._sensor_h], update=True)
        finally:
            self._roi.sigRegionChanged.connect(self._roi_to_spins)
            self._roi.sigRegionChangeFinished.connect(self._roi_to_spins)
        self._syncing = False

    def _apply(self) -> None:
        w, h, ox, oy = self._w.value(), self._h.value(), self._ox.value(), self._oy.value()
        self._cam.set_roi(w, h, ox, oy)
        self._cam.refresh_geometry()
        self.applied.emit(
            self._cam.roi_width,
            self._cam.roi_height,
            self._cam.roi_offset_x,
            self._cam.roi_offset_y,
        )
        self.accept()
