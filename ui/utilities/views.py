"""Reusable view helpers for camera UI."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import QApplication
from pyqtgraph import Point


class FrameViewBox(pg.ViewBox):
    """Fit full frame; Ctrl+wheel zoom; Ctrl+drag exact-rect zoom; left-drag pan."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.setAspectLocked(True)
        self.setMenuEnabled(False)
        self.setMouseMode(self.PanMode)
        self.disableAutoRange()
        self._frame_w = 1.0
        self._frame_h = 1.0
        self._fit_mode = True
        self._drag_rect_zoom = False

    def set_frame_size(self, width: int, height: int) -> None:
        self._frame_w = float(width)
        self._frame_h = float(height)
        self.fit_frame()

    def fit_frame(self) -> None:
        """Reset to full frame with locked aspect (no stretch)."""
        self._fit_mode = True
        self.setAspectLocked(True)
        self.setRange(
            xRange=(0.0, self._frame_w),
            yRange=(0.0, self._frame_h),
            padding=0.0,
        )

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        if self._fit_mode:
            self.fit_frame()

    def wheelEvent(self, ev, axis=None) -> None:  # noqa: N802
        mods = ev.modifiers() | QApplication.keyboardModifiers()
        if not (mods & Qt.KeyboardModifier.ControlModifier):
            ev.ignore()
            return

        delta = int(ev.delta()) if hasattr(ev, "delta") else 0
        if delta == 0 and hasattr(ev, "pixelDelta"):
            delta = int(ev.pixelDelta().y())

        if delta < 0 and self._fit_mode:
            ev.accept()
            return

        self._fit_mode = False
        super().wheelEvent(ev, axis=axis)

        vr = self.viewRect()
        w, h = self._frame_w, self._frame_h
        if delta < 0 and vr.left() <= 0.0 and vr.right() >= w and vr.top() <= 0.0 and vr.bottom() >= h:
            self.fit_frame()
        else:
            self._clamp_pan()
        ev.accept()

    def mouseDragEvent(self, ev, axis=None) -> None:  # noqa: N802
        left = ev.button() == Qt.MouseButton.LeftButton or bool(
            ev.buttons() & Qt.MouseButton.LeftButton
        )
        if not left:
            ev.ignore()
            return

        mods = ev.modifiers() | QApplication.keyboardModifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)

        if ev.isStart():
            self._drag_rect_zoom = ctrl

        if self._drag_rect_zoom:
            # Rubber-band preview via RectMode; apply exact zoom ourselves on release.
            self.state["mouseMode"] = self.RectMode
            if ev.isFinish():
                if self._rbScaleBox is not None:
                    self.rbScaleBox.hide()
                ax = QRectF(Point(ev.buttonDownPos(ev.button())), Point(ev.pos()))
                ax = self.childGroup.mapRectFromParent(ax)
                self._zoom_to_rect(ax)
                self._drag_rect_zoom = False
                self.state["mouseMode"] = self.PanMode
                ev.accept()
                return
            super().mouseDragEvent(ev, axis=axis)
            return

        if self._fit_mode:
            ev.ignore()
            return

        self.state["mouseMode"] = self.PanMode
        super().mouseDragEvent(ev, axis=axis)
        self._clamp_pan()

    def _zoom_to_rect(self, rect: QRectF) -> None:
        """Zoom to the drawn rectangle exactly (aspect unlocked)."""
        x0 = float(min(rect.left(), rect.right()))
        x1 = float(max(rect.left(), rect.right()))
        y0 = float(min(rect.top(), rect.bottom()))
        y1 = float(max(rect.top(), rect.bottom()))

        # At least one pixel in each axis so a 2-row strip stays 2 rows.
        if x1 - x0 < 1.0:
            cx = 0.5 * (x0 + x1)
            x0, x1 = cx - 0.5, cx + 0.5
        if y1 - y0 < 1.0:
            cy = 0.5 * (y0 + y1)
            y0, y1 = cy - 0.5, cy + 0.5

        x0 = max(0.0, min(x0, self._frame_w))
        x1 = max(0.0, min(x1, self._frame_w))
        y0 = max(0.0, min(y0, self._frame_h))
        y1 = max(0.0, min(y1, self._frame_h))
        if x1 <= x0 or y1 <= y0:
            return

        self._fit_mode = False
        self.setAspectLocked(False)
        self.setRange(xRange=(x0, x1), yRange=(y0, y1), padding=0.0)

    def _clamp_pan(self) -> None:
        w, h = self._frame_w, self._frame_h
        vr = self.viewRect()
        span_x = vr.width()
        span_y = vr.height()
        x0 = vr.left()
        y0 = vr.top()
        if span_x <= w:
            x0 = max(0.0, min(x0, w - span_x))
        if span_y <= h:
            y0 = max(0.0, min(y0, h - span_y))
        if abs(x0 - vr.left()) > 1e-6 or abs(y0 - vr.top()) > 1e-6:
            self.setRange(
                xRange=(x0, x0 + span_x),
                yRange=(y0, y0 + span_y),
                padding=0.0,
            )
