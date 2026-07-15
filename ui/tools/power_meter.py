"""Dual-ROI power meter window (pyqtgraph 1D live traces)."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

COLOR_A = (255, 60, 60)
COLOR_B = (60, 120, 255)


class PowerMeterWindow(QWidget):
    """Live red/blue ROI power with per-ROI max lines and labels."""

    closed = Signal()

    def __init__(self, history: int = 300, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Power meter")
        self._history = history
        self._index = 0
        self._xs = np.full(history, np.nan, dtype=np.float64)
        self._sum_a = np.full(history, np.nan, dtype=np.float64)
        self._sum_b = np.full(history, np.nan, dtype=np.float64)
        self._mean_a = np.full(history, np.nan, dtype=np.float64)
        self._mean_b = np.full(history, np.nan, dtype=np.float64)
        self._write = 0
        self._count = 0
        self._max_sum_a: float | None = None
        self._max_sum_b: float | None = None
        self._max_mean_a: float | None = None
        self._max_mean_b: float | None = None
        # Live rescale until the user zooms/pans; "Follow" turns it back on.
        self._follow_view = True

        self._mode = QComboBox()
        self._mode.addItems(["sum", "average"])
        self._mode.currentTextChanged.connect(self._on_settings_changed)

        self._divisor = QDoubleSpinBox()
        self._divisor.setDecimals(6)
        self._divisor.setRange(1e-12, 1e12)
        self._divisor.setValue(1.0)
        self._divisor.setSingleStep(1.0)
        self._divisor.valueChanged.connect(self._on_settings_changed)

        reset_btn = QPushButton("Reset max")
        reset_btn.clicked.connect(self.reset_max)
        self._auto_btn = QPushButton("Auto")
        self._auto_btn.setToolTip("Fit view to data and max lines")
        self._auto_btn.clicked.connect(self._auto_scale)

        self._bar_max_a = QLabel("A max: —")
        self._bar_max_b = QLabel("B max: —")
        font = QFont()
        font.setPointSize(12)
        font.setBold(True)
        self._bar_max_a.setFont(font)
        self._bar_max_b.setFont(font)
        self._bar_max_a.setStyleSheet(f"color: rgb{COLOR_A};")
        self._bar_max_b.setStyleSheet(f"color: rgb{COLOR_B};")

        top = QHBoxLayout()
        top.addWidget(QLabel("mode"))
        top.addWidget(self._mode)
        top.addWidget(QLabel("÷"))
        top.addWidget(self._divisor)
        top.addStretch(1)
        top.addWidget(self._bar_max_a)
        top.addWidget(self._bar_max_b)
        top.addWidget(self._auto_btn)
        top.addWidget(reset_btn)

        self._plot = pg.PlotWidget()
        self._plot.addLegend()
        self._plot.setLabel("bottom", "index")
        self._plot.setLabel("left", "power (sum ÷ 1)")
        self._curve_a = self._plot.plot(pen=pg.mkPen(COLOR_A, width=2), name="ROI A")
        self._curve_b = self._plot.plot(pen=pg.mkPen(COLOR_B, width=2), name="ROI B")

        dash = Qt.PenStyle.DashLine
        self._max_line_a = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen((*COLOR_A, 128), width=1.5, style=dash),
            movable=False,
        )
        self._max_line_b = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen((*COLOR_B, 128), width=1.5, style=dash),
            movable=False,
        )
        self._max_line_a.setVisible(False)
        self._max_line_b.setVisible(False)
        # Overlays must not feed auto-range (avoids X racing ahead of the data).
        self._plot.addItem(self._max_line_a, ignoreBounds=True)
        self._plot.addItem(self._max_line_b, ignoreBounds=True)

        label_font = QFont()
        label_font.setPointSize(11)
        label_font.setBold(True)
        self._max_text_a = pg.TextItem(color=COLOR_A, anchor=(1, 1))
        self._max_text_b = pg.TextItem(color=COLOR_B, anchor=(1, 1))
        self._max_text_a.setFont(label_font)
        self._max_text_b.setFont(label_font)
        self._max_text_a.hide()
        self._max_text_b.hide()
        self._plot.addItem(self._max_text_a, ignoreBounds=True)
        self._plot.addItem(self._max_text_b, ignoreBounds=True)

        self._plot.enableAutoRange(enable=False)
        vb = self._plot.getViewBox()
        vb.sigRangeChangedManually.connect(self._on_manual_range)
        # Corner "A" button (and our Auto) must include max lines.
        self._plot.getPlotItem().autoBtnClicked = self._auto_scale

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._plot)
        self.resize(720, 360)

    def _divisor_value(self) -> float:
        value = float(self._divisor.value())
        return value if value != 0.0 else 1.0

    def _is_average(self) -> bool:
        return self._mode.currentText() == "average"

    def _on_manual_range(self, *_args) -> None:
        self._follow_view = False

    def _auto_scale(self) -> None:
        """Fit X/Y to current traces and both max lines (also used by plot 'A' button)."""
        self._follow_view = True
        plot_item = self._plot.getPlotItem()
        if getattr(plot_item, "autoBtn", None) is not None:
            plot_item.autoBtn.hide()

        xs, sa, sb, ma, mb = self._ordered_raw()
        if xs.size == 0:
            return

        div = self._divisor_value()
        if self._is_average():
            ya = ma / div
            yb = mb / div
        else:
            ya = sa / div
            yb = sb / div

        x0 = float(xs[0])
        x1 = float(xs[-1])
        if x1 <= x0:
            x1 = x0 + 1.0
        self._apply_follow_range(x0, x1, ya, yb)
        self._refresh_max(x_right=x1, ya=ya, yb=yb)

    def append_regions(self, region_a: np.ndarray, region_b: np.ndarray) -> None:
        sum_a = float(np.sum(region_a)) if region_a.size else 0.0
        sum_b = float(np.sum(region_b)) if region_b.size else 0.0
        mean_a = float(np.mean(region_a)) if region_a.size else 0.0
        mean_b = float(np.mean(region_b)) if region_b.size else 0.0

        i = self._write % self._history
        self._xs[i] = self._index
        self._sum_a[i] = sum_a
        self._sum_b[i] = sum_b
        self._mean_a[i] = mean_a
        self._mean_b[i] = mean_b
        self._write += 1
        self._count = min(self._count + 1, self._history)
        self._index += 1

        if self._max_sum_a is None or sum_a > self._max_sum_a:
            self._max_sum_a = sum_a
        if self._max_sum_b is None or sum_b > self._max_sum_b:
            self._max_sum_b = sum_b
        if self._max_mean_a is None or mean_a > self._max_mean_a:
            self._max_mean_a = mean_a
        if self._max_mean_b is None or mean_b > self._max_mean_b:
            self._max_mean_b = mean_b

        self._refresh_display()

    def reset_max(self) -> None:
        self._max_sum_a = None
        self._max_sum_b = None
        self._max_mean_a = None
        self._max_mean_b = None
        xs, *_rest = self._ordered_raw()
        x_right = float(xs[-1]) if xs.size else 0.0
        self._refresh_max(x_right=x_right, ya=None, yb=None)
        if self._follow_view:
            self._refresh_display()

    def _on_settings_changed(self, *_args) -> None:
        self._refresh_display()

    def _raw_maxes(self) -> tuple[float | None, float | None]:
        if self._is_average():
            return self._max_mean_a, self._max_mean_b
        return self._max_sum_a, self._max_sum_b

    def _refresh_display(self) -> None:
        mode = self._mode.currentText()
        div = self._divisor_value()
        self._plot.setLabel("left", f"power ({mode} ÷ {div:g})")

        xs, sa, sb, ma, mb = self._ordered_raw()
        if xs.size == 0:
            self._curve_a.setData([], [])
            self._curve_b.setData([], [])
            self._refresh_max(x_right=0.0, ya=None, yb=None)
            return

        if self._is_average():
            ya = ma / div
            yb = mb / div
        else:
            ya = sa / div
            yb = sb / div

        self._curve_a.setData(xs, ya, connect="finite")
        self._curve_b.setData(xs, yb, connect="finite")

        x0 = float(xs[0])
        x1 = float(xs[-1])
        if x1 <= x0:
            x1 = x0 + 1.0

        if self._follow_view:
            self._apply_follow_range(x0, x1, ya, yb)

        self._refresh_max(x_right=x1 if self._follow_view else None, ya=ya, yb=yb)

    def _apply_follow_range(
        self,
        x0: float,
        x1: float,
        ya: np.ndarray,
        yb: np.ndarray,
    ) -> None:
        """Fit X to samples and Y to data + max lines (so maxes stay visible)."""
        div = self._divisor_value()
        raw_a, raw_b = self._raw_maxes()
        y_vals = [float(np.nanmin(ya)), float(np.nanmax(ya)), float(np.nanmin(yb)), float(np.nanmax(yb))]
        if raw_a is not None:
            y_vals.append(raw_a / div)
        if raw_b is not None:
            y_vals.append(raw_b / div)

        ymin = min(y_vals)
        ymax = max(y_vals)
        span = ymax - ymin
        pad = 0.08 * span if span > 0 else max(abs(ymax) * 0.08, 1.0)
        # Extra headroom so labels above the max lines stay inside the view.
        self._plot.setXRange(x0, x1, padding=0.02)
        self._plot.setYRange(ymin - pad, ymax + 1.5 * pad, padding=0.0)

    def _refresh_max(
        self,
        x_right: float | None = None,
        ya: np.ndarray | None = None,
        yb: np.ndarray | None = None,
    ) -> None:
        del ya, yb  # reserved if we later style from live arrays
        div = self._divisor_value()
        raw_a, raw_b = self._raw_maxes()
        vb = self._plot.getPlotItem().getViewBox()
        rect = vb.viewRect()
        if x_right is None:
            x_right = float(rect.right())
        y_span = max(float(rect.height()), 1e-12)

        if raw_a is None:
            self._max_line_a.setVisible(False)
            self._max_text_a.hide()
            self._bar_max_a.setText("A max: —")
        else:
            max_a = raw_a / div
            self._max_line_a.setValue(max_a)
            self._max_line_a.setVisible(True)
            self._max_text_a.setText(f"A {max_a:.3g}")
            self._bar_max_a.setText(f"A max: {max_a:.3g}")

        if raw_b is None:
            self._max_line_b.setVisible(False)
            self._max_text_b.hide()
            self._bar_max_b.setText("B max: —")
        else:
            max_b = raw_b / div
            self._max_line_b.setValue(max_b)
            self._max_line_b.setVisible(True)
            self._max_text_b.setText(f"B {max_b:.3g}")
            self._bar_max_b.setText(f"B max: {max_b:.3g}")

        if raw_a is None and raw_b is None:
            return

        offset = 0.04 * y_span
        if raw_a is not None and raw_b is not None:
            max_a = raw_a / div
            max_b = raw_b / div
            close = abs(max_a - max_b) < 0.05 * y_span
            if close:
                ya_label = max_a + offset
                yb_label = max_b - offset
                self._max_text_a.setAnchor((1, 1))
                self._max_text_b.setAnchor((1, 0))
            else:
                ya_label = max_a
                yb_label = max_b
                self._max_text_a.setAnchor((1, 1))
                self._max_text_b.setAnchor((1, 1))
            self._max_text_a.setPos(x_right, ya_label)
            self._max_text_b.setPos(x_right, yb_label)
            self._max_text_a.show()
            self._max_text_b.show()
        elif raw_a is not None:
            self._max_text_a.setAnchor((1, 1))
            self._max_text_a.setPos(x_right, raw_a / div)
            self._max_text_a.show()
        else:
            self._max_text_b.setAnchor((1, 1))
            self._max_text_b.setPos(x_right, raw_b / div)
            self._max_text_b.show()

    def _ordered_raw(
        self,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if self._count == 0:
            empty = np.asarray([], dtype=np.float64)
            return empty, empty, empty, empty, empty
        if self._count < self._history:
            n = self._count
            return (
                self._xs[:n].copy(),
                self._sum_a[:n].copy(),
                self._sum_b[:n].copy(),
                self._mean_a[:n].copy(),
                self._mean_b[:n].copy(),
            )
        start = self._write % self._history
        return (
            np.concatenate((self._xs[start:], self._xs[:start])),
            np.concatenate((self._sum_a[start:], self._sum_a[:start])),
            np.concatenate((self._sum_b[start:], self._sum_b[:start])),
            np.concatenate((self._mean_a[start:], self._mean_a[:start])),
            np.concatenate((self._mean_b[start:], self._mean_b[:start])),
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed.emit()
        super().closeEvent(event)
