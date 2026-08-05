"""Cross-section viewer: live 1D X/Y profiles through movable crosshairs."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from cameras.analysis import x_cut, y_cut

# Match viewport hairs: horizontal hair (amber) defines the X-cut;
# vertical hair (cyan) defines the Y-cut.
COLOR_HLINE = (255, 180, 40)  # amber — horizontal hair / along-x profile
COLOR_VLINE = (0, 220, 220)  # cyan — vertical hair / along-y profile


class CrossSectionWindow(QWidget):
    """Live horizontal (X) and vertical (Y) intensity cuts at a crosshair."""

    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cross section")
        self._follow_view = True
        self._x0 = 0.0
        self._y0 = 0.0

        self._pos_label = QLabel("x: —   y: —")
        font = QFont()
        font.setPointSize(11)
        font.setBold(True)
        self._pos_label.setFont(font)

        self._peak_x = QLabel("X peak: —")
        self._peak_y = QLabel("Y peak: —")
        self._peak_x.setStyleSheet(f"color: rgb{COLOR_HLINE};")
        self._peak_y.setStyleSheet(f"color: rgb{COLOR_VLINE};")

        auto_btn = QPushButton("Auto")
        auto_btn.setToolTip("Fit views to current profiles")
        auto_btn.clicked.connect(self._auto_scale)

        top = QHBoxLayout()
        top.addWidget(self._pos_label)
        top.addStretch(1)
        top.addWidget(self._peak_x)
        top.addWidget(self._peak_y)
        top.addWidget(auto_btn)

        self._x_plot = pg.PlotWidget()
        self._x_plot.setLabel("bottom", "x (px)")
        self._x_plot.setLabel("left", "I")
        self._x_plot.setTitle("Horizontal cut (along x at y)")
        self._x_curve = self._x_plot.plot(pen=pg.mkPen(COLOR_HLINE, width=2))
        self._x_marker = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen((*COLOR_VLINE, 160), width=1),
            movable=False,
        )
        self._x_plot.addItem(self._x_marker, ignoreBounds=True)
        self._x_plot.enableAutoRange(enable=False)
        self._x_plot.getViewBox().sigRangeChangedManually.connect(self._on_manual_range)

        self._y_plot = pg.PlotWidget()
        self._y_plot.setLabel("bottom", "y (px)")
        self._y_plot.setLabel("left", "I")
        self._y_plot.setTitle("Vertical cut (along y at x)")
        self._y_curve = self._y_plot.plot(pen=pg.mkPen(COLOR_VLINE, width=2))
        self._y_marker = pg.InfiniteLine(
            angle=90,
            pen=pg.mkPen((*COLOR_HLINE, 160), width=1),
            movable=False,
        )
        self._y_plot.addItem(self._y_marker, ignoreBounds=True)
        self._y_plot.enableAutoRange(enable=False)
        self._y_plot.getViewBox().sigRangeChangedManually.connect(self._on_manual_range)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._x_plot, stretch=1)
        layout.addWidget(self._y_plot, stretch=1)
        self.resize(640, 520)

    def update_frame(self, frame: np.ndarray, x: float, y: float) -> None:
        """Refresh both profiles from a full frame and crosshair position."""
        self._x0 = float(x)
        self._y0 = float(y)
        self._pos_label.setText(f"x: {self._x0:.1f}   y: {self._y0:.1f}")

        xs, ix = x_cut(frame, self._y0)
        ys, iy = y_cut(frame, self._x0)
        self._x_curve.setData(xs, ix)
        self._y_curve.setData(ys, iy)
        self._x_marker.setValue(self._x0)
        self._y_marker.setValue(self._y0)

        if ix.size:
            i = int(np.argmax(ix))
            self._peak_x.setText(f"X peak: {float(ix[i]):.3g} @ {float(xs[i]):.0f}")
        else:
            self._peak_x.setText("X peak: —")
        if iy.size:
            i = int(np.argmax(iy))
            self._peak_y.setText(f"Y peak: {float(iy[i]):.3g} @ {float(ys[i]):.0f}")
        else:
            self._peak_y.setText("Y peak: —")

        if self._follow_view:
            self._apply_follow_range(xs, ix, ys, iy)

    def _on_manual_range(self, *_args) -> None:
        self._follow_view = False

    def _auto_scale(self) -> None:
        self._follow_view = True
        xs, ix = self._x_curve.getData()
        ys, iy = self._y_curve.getData()
        if xs is None or ys is None:
            return
        self._apply_follow_range(
            np.asarray(xs, dtype=np.float64),
            np.asarray(ix, dtype=np.float64),
            np.asarray(ys, dtype=np.float64),
            np.asarray(iy, dtype=np.float64),
        )

    def _apply_follow_range(
        self,
        xs: np.ndarray,
        ix: np.ndarray,
        ys: np.ndarray,
        iy: np.ndarray,
    ) -> None:
        if xs.size:
            self._x_plot.setXRange(float(xs[0]), float(xs[-1]), padding=0.02)
            ymin, ymax = float(np.nanmin(ix)), float(np.nanmax(ix))
            span = ymax - ymin
            pad = 0.08 * span if span > 0 else max(abs(ymax) * 0.08, 1.0)
            self._x_plot.setYRange(ymin - pad, ymax + pad, padding=0.0)
        if ys.size:
            self._y_plot.setXRange(float(ys[0]), float(ys[-1]), padding=0.02)
            ymin, ymax = float(np.nanmin(iy)), float(np.nanmax(iy))
            span = ymax - ymin
            pad = 0.08 * span if span > 0 else max(abs(ymax) * 0.08, 1.0)
            self._y_plot.setYRange(ymin - pad, ymax + pad, padding=0.0)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed.emit()
        super().closeEvent(event)
