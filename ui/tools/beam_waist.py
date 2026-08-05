"""Dual-ROI beam-waist meter (2D + cuts + evolution)."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from cameras.analysis import BeamWaistEngine, BeamWaistResult, GaussianFit, gaussian_1d, x_cut, y_cut

COLOR_A = (255, 60, 60)
COLOR_B = (60, 120, 255)
COLOR_DATA = (80, 200, 80)
COLOR_FIT = (255, 140, 40)
COLOR_SNAP = (255, 255, 255)
COLOR_WAIST_I = (255, 255, 255)
COLOR_OK = "#1a7f37"
COLOR_FAIL = "#cf222e"


def _bold_label(text: str, color: tuple[int, int, int]) -> QLabel:
    lab = QLabel(text)
    font = QFont()
    font.setPointSize(11)
    font.setBold(True)
    lab.setFont(font)
    lab.setStyleSheet(f"color: rgb{color};")
    return lab


class _RoiPanel(QWidget):
    """One ROI column: 2D crop + circle/center, x/y cuts with I_w line and wx/wy text."""

    def __init__(self, name: str, color: tuple[int, int, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = name
        self._color = color
        self._enabled = True
        self._length_scale = 1.0
        self._units = "px"
        # Sticky label positions (view pixels) to avoid flicker while streaming.
        self._x_label_scene: tuple[float, float] | None = None
        self._y_label_scene: tuple[float, float] | None = None
        self._label_move_px = 25.0

        self._header = QLabel(f"{name} — …")
        self._header.setStyleSheet(f"color: rgb{color}; font-weight: bold;")

        self._img = pg.ImageView()
        self._img.ui.roiBtn.hide()
        self._img.ui.menuBtn.hide()
        self._img.ui.histogram.hide()
        self._img.roi.hide()
        self._img.normRoi.hide()
        self._img.getImageItem().axisOrder = "row-major"
        self._img.setMinimumHeight(120)

        view = self._img.getView()
        self._circle = pg.PlotCurveItem(pen=pg.mkPen(color, width=2), name="waist")
        self._circle.setZValue(20)
        view.addItem(self._circle)
        self._center = pg.ScatterPlotItem(
            size=10,
            brush=pg.mkBrush(*color),
            pen=pg.mkPen(255, 255, 255, width=1),
            name="center",
        )
        self._center.setZValue(21)
        view.addItem(self._center)

        self._x_plot = pg.PlotWidget()
        self._x_plot.setTitle("Transversal cut (x)", color=(220, 220, 220), size="11pt")
        self._x_plot.addLegend(offset=(8, 8))
        self._x_plot.setLabel("bottom", "x")
        self._x_plot.setLabel("left", "I")
        self._x_plot.setMinimumHeight(160)
        self._x_data = self._x_plot.plot(pen=pg.mkPen(COLOR_DATA, width=2), name="data")
        self._x_fit = self._x_plot.plot(
            pen=pg.mkPen(COLOR_FIT, width=2, style=Qt.PenStyle.DashLine), name="fit"
        )
        self._x_iw = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen(COLOR_WAIST_I, width=1.5, style=Qt.PenStyle.DotLine),
            movable=False,
        )
        self._x_plot.addItem(self._x_iw, ignoreBounds=True)
        self._x_iw.setVisible(False)
        self._x_text = pg.TextItem(color=(255, 255, 255), anchor=(0, 1))
        self._x_text.setZValue(30)
        self._x_plot.addItem(self._x_text, ignoreBounds=True)

        self._y_plot = pg.PlotWidget()
        self._y_plot.setTitle("Transversal cut (y)", color=(220, 220, 220), size="11pt")
        self._y_plot.addLegend(offset=(8, 8))
        self._y_plot.setLabel("bottom", "y")
        self._y_plot.setLabel("left", "I")
        self._y_plot.setMinimumHeight(160)
        self._y_data = self._y_plot.plot(pen=pg.mkPen(COLOR_DATA, width=2), name="data")
        self._y_fit = self._y_plot.plot(
            pen=pg.mkPen(COLOR_FIT, width=2, style=Qt.PenStyle.DashLine), name="fit"
        )
        self._y_iw = pg.InfiniteLine(
            angle=0,
            pen=pg.mkPen(COLOR_WAIST_I, width=1.5, style=Qt.PenStyle.DotLine),
            movable=False,
        )
        self._y_plot.addItem(self._y_iw, ignoreBounds=True)
        self._y_iw.setVisible(False)
        self._y_text = pg.TextItem(color=(255, 255, 255), anchor=(0, 1))
        self._y_text.setZValue(30)
        self._y_plot.addItem(self._y_text, ignoreBounds=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.addWidget(self._header)
        layout.addWidget(self._img, stretch=2)
        layout.addWidget(self._x_plot, stretch=2)
        layout.addWidget(self._y_plot, stretch=2)

    def set_display_scale(self, scale: float, units: str) -> None:
        self._length_scale = scale
        self._units = units

    def _set_cut_label(
        self,
        text_item: pg.TextItem,
        plot: pg.PlotWidget,
        x: float,
        y: float,
        text: str,
        scene_attr: str,
    ) -> None:
        """Update label text every frame; only move if shifted by >~25 view pixels."""
        text_item.setText(text)
        vb = plot.getPlotItem().getViewBox()
        scene_pt = vb.mapViewToScene(pg.Point(x, y))
        sx, sy = float(scene_pt.x()), float(scene_pt.y())
        last = getattr(self, scene_attr)
        if last is not None:
            dx = sx - last[0]
            dy = sy - last[1]
            if dx * dx + dy * dy < self._label_move_px * self._label_move_px:
                return
        text_item.setPos(x, y)
        setattr(self, scene_attr, (sx, sy))

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.set_status(None, "off")
            self._circle.setData([], [])
            self._center.setData([], [])
            self._x_label_scene = None
            self._y_label_scene = None

    def set_status(self, ok: bool | None, detail: str = "") -> None:
        if ok is None:
            self._header.setText(f"{self._name} — {detail or '…'}")
            self._header.setStyleSheet("color: #888; font-weight: bold;")
            return
        if ok:
            label = f"{self._name} — ok"
            if detail:
                label += f" ({detail})"
            self._header.setText(label)
            self._header.setStyleSheet(f"color: {COLOR_OK}; font-weight: bold;")
        else:
            label = f"{self._name} — fail"
            if detail:
                label += f" ({detail})"
            self._header.setText(label)
            self._header.setStyleSheet(f"color: {COLOR_FAIL}; font-weight: bold;")

    def show_crop(self, region: np.ndarray, levels: tuple[float, float] | None) -> None:
        if region.size == 0:
            return
        try:
            self._img.setImage(region, autoHistogramRange=False, autoLevels=False, autoRange=False)
            if levels is not None:
                self._img.setLevels(*levels)
        except Exception:
            pass

    def update_fit(self, region: np.ndarray, result: BeamWaistResult) -> None:
        if not self._enabled or not result.success or region.size == 0:
            return
        try:
            theta = np.linspace(0.0, 2.0 * np.pi, 73)
            r = float(result.wr)
            self._circle.setData(
                result.x0 + r * np.cos(theta),
                result.y0 + r * np.sin(theta),
            )
            self._center.setData([result.x0], [result.y0])

            xs, ix = x_cut(region, result.y0)
            ys, iy = y_cut(region, result.x0)
            self._x_data.setData(xs, ix)
            self._y_data.setData(ys, iy)
            if xs.size:
                self._x_fit.setData(
                    xs,
                    gaussian_1d(xs, result.amplitude, result.x0, result.wx, result.background),
                )
            if ys.size:
                self._y_fit.setData(
                    ys,
                    gaussian_1d(ys, result.amplitude, result.y0, result.wy, result.background),
                )

            iw = float(result.intensity_at_waist)
            self._x_iw.setValue(iw)
            self._y_iw.setValue(iw)
            self._x_iw.setVisible(True)
            self._y_iw.setVisible(True)

            s = self._length_scale
            u = self._units
            wx_d = result.wx * s
            wy_d = result.wy * s
            # Place labels at the 1/e^2 intensity (below the peak), inset from the left.
            if xs.size:
                x_pos = float(xs[0] + 0.04 * max(xs[-1] - xs[0], 1.0))
                self._set_cut_label(
                    self._x_text,
                    self._x_plot,
                    x_pos,
                    iw,
                    f"wx = {wx_d:.3g} {u}",
                    "_x_label_scene",
                )
            if ys.size:
                y_pos = float(ys[0] + 0.04 * max(ys[-1] - ys[0], 1.0))
                self._set_cut_label(
                    self._y_text,
                    self._y_plot,
                    y_pos,
                    iw,
                    f"wy = {wy_d:.3g} {u}",
                    "_y_label_scene",
                )
        except Exception:
            self.set_status(False, "display error")


class BeamWaistWindow(QWidget):
    """Live dual-ROI beam waist: 2D + cuts + scrolling wr evolution."""

    closed = Signal()

    def __init__(self, history: int = 1000, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("BeamWaist meter")
        self._history = history
        self._write = 0
        self._count = 0
        self._levels: tuple[float, float] | None = None
        self._paused = False
        self._follow_y = True

        self._engine_a = BeamWaistEngine(fit=GaussianFit())
        self._engine_b = BeamWaistEngine(fit=GaussianFit())

        self._wr_a = np.full(history, np.nan, dtype=np.float64)
        self._wr_b = np.full(history, np.nan, dtype=np.float64)

        self._min_wr_a: float | None = None
        self._min_wr_b: float | None = None
        self._snap_wr_a: float | None = None
        self._snap_wr_b: float | None = None
        self._last_wr_a: float | None = None
        self._last_wr_b: float | None = None

        self._pitch = QDoubleSpinBox()
        self._pitch.setDecimals(4)
        self._pitch.setRange(0.0, 1e6)
        self._pitch.setValue(0.0)
        self._pitch.setSpecialValueText("px")
        self._pitch.setSuffix(" µm")
        self._pitch.setToolTip("Pixel pitch in µm (0 = report waists in pixels)")
        self._pitch.valueChanged.connect(self._on_pitch_changed)

        self._enable_a = QCheckBox("Enable A")
        self._enable_a.setChecked(True)
        self._enable_b = QCheckBox("Enable B")
        self._enable_b.setChecked(True)
        self._enable_a.toggled.connect(self._on_enable_changed)
        self._enable_b.toggled.connect(self._on_enable_changed)

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.setToolTip("Freeze fit pipeline (holds last good display)")
        self._pause_btn.toggled.connect(self._on_pause_toggled)

        snap_btn = QPushButton("Snapshot")
        snap_btn.setToolTip("White reference line at current wr")
        snap_btn.clicked.connect(self.snapshot)
        reset_btn = QPushButton("Reset min")
        reset_btn.clicked.connect(self.reset_min)
        auto_btn = QPushButton("Auto")
        auto_btn.setToolTip("Re-enable Y auto-range (X stays fixed scrolling window)")
        auto_btn.clicked.connect(self._auto_y)

        self._status = QLabel("waiting for fit")

        top = QHBoxLayout()
        top.addWidget(QLabel("pitch"))
        top.addWidget(self._pitch)
        top.addWidget(self._enable_a)
        top.addWidget(self._enable_b)
        top.addWidget(self._pause_btn)
        top.addWidget(self._status)
        top.addStretch(1)
        top.addWidget(auto_btn)
        top.addWidget(snap_btn)
        top.addWidget(reset_btn)

        self._panel_a = _RoiPanel("ROI A", COLOR_A)
        self._panel_b = _RoiPanel("ROI B", COLOR_B)
        cols = QHBoxLayout()
        cols.addWidget(self._panel_a, stretch=1)
        cols.addWidget(self._panel_b, stretch=1)

        # Between cut plots and evolution tracker: grouped wr readouts.
        self._bar_a = _bold_label("A wr (current: —, min: —, snap: —)", COLOR_A)
        self._bar_b = _bold_label("B wr (current: —, min: —, snap: —)", COLOR_B)
        readouts = QHBoxLayout()
        readouts.addWidget(self._bar_a)
        readouts.addStretch(1)
        readouts.addWidget(self._bar_b)

        self._evo = pg.PlotWidget()
        self._evo.addLegend()
        self._evo.setLabel("bottom", "sample")
        self._evo.setLabel("left", "wr (px)")
        # ~2/3 of the previous vertical share (reduced by 1/3, not to 1/3).
        self._evo.setMinimumHeight(120)
        dash = Qt.PenStyle.DashLine
        self._c_wr_a = self._evo.plot(pen=pg.mkPen(COLOR_A, width=2), name="A wr")
        self._c_wr_b = self._evo.plot(pen=pg.mkPen(COLOR_B, width=2), name="B wr")

        self._min_line_a = pg.InfiniteLine(
            angle=0, pen=pg.mkPen((*COLOR_A, 160), width=1.5, style=dash), movable=False
        )
        self._min_line_b = pg.InfiniteLine(
            angle=0, pen=pg.mkPen((*COLOR_B, 160), width=1.5, style=dash), movable=False
        )
        self._snap_line_a = pg.InfiniteLine(
            angle=0, pen=pg.mkPen(COLOR_SNAP, width=1.5), movable=False
        )
        self._snap_line_b = pg.InfiniteLine(
            angle=0, pen=pg.mkPen((*COLOR_SNAP, 180), width=1.5, style=dash), movable=False
        )
        for line in (self._min_line_a, self._min_line_b, self._snap_line_a, self._snap_line_b):
            line.setVisible(False)
            self._evo.addItem(line, ignoreBounds=True)

        self._evo.enableAutoRange(enable=False)
        self._evo.setXRange(0, history - 1, padding=0.0)
        self._evo.getViewBox().sigRangeChangedManually.connect(self._on_manual_range)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addLayout(cols, stretch=5)
        layout.addLayout(readouts)
        layout.addWidget(self._evo, stretch=2)
        self.resize(1100, 900)

    def set_display_levels(self, lo: float, hi: float) -> None:
        self._levels = (lo, hi)

    def _on_manual_range(self, *_args) -> None:
        self._follow_y = False

    def _auto_y(self) -> None:
        self._follow_y = True
        self._refresh_evolution()

    def _sync_panel_scale(self) -> None:
        scale = self._engine_a.length_scale
        units = "µm" if self._engine_a.units == "um" else "px"
        self._panel_a.set_display_scale(scale, units)
        self._panel_b.set_display_scale(scale, units)

    def _on_pitch_changed(self, *_args) -> None:
        pitch = float(self._pitch.value())
        value = pitch if pitch > 0.0 else None
        self._engine_a.pixel_pitch_um = value
        self._engine_b.pixel_pitch_um = value
        self._sync_panel_scale()
        label = "µm" if self._engine_a.units == "um" else "px"
        self._evo.setLabel("left", f"wr ({label})")
        self._write = 0
        self._count = 0
        self._wr_a[:] = np.nan
        self._wr_b[:] = np.nan
        self._snap_wr_a = None
        self._snap_wr_b = None
        self._last_wr_a = None
        self._last_wr_b = None
        self.reset_min()
        self._refresh_readouts()

    def _on_enable_changed(self, *_args) -> None:
        self._panel_a.set_enabled(self._enable_a.isChecked())
        self._panel_b.set_enabled(self._enable_b.isChecked())

    def _on_pause_toggled(self, paused: bool) -> None:
        self._paused = paused
        self._pause_btn.setText("Resume" if paused else "Pause")
        if paused:
            self._status.setText("paused")
            self._panel_a.set_status(None, "paused")
            self._panel_b.set_status(None, "paused")

    def append_regions(self, region_a: np.ndarray, region_b: np.ndarray) -> None:
        if self._paused:
            return

        self._sync_panel_scale()

        if region_a.size:
            self._panel_a.show_crop(region_a, self._levels)
        if region_b.size:
            self._panel_b.show_crop(region_b, self._levels)

        ok_a = False
        ok_b = False
        wr_a = float("nan")
        wr_b = float("nan")

        if self._enable_a.isChecked() and region_a.size:
            ra = self._engine_a.process(region_a)
            if ra.success:
                ok_a = True
                wr_a = self._engine_a.display_wr(ra)
                self._last_wr_a = wr_a
                self._panel_a.set_status(True, ra.reason or "ok")
                self._panel_a.update_fit(region_a, ra)
            else:
                self._panel_a.set_status(False, ra.reason or "fail")
        elif not self._enable_a.isChecked():
            self._panel_a.set_status(None, "off")
        else:
            self._panel_a.set_status(False, "empty")

        if self._enable_b.isChecked() and region_b.size:
            rb = self._engine_b.process(region_b)
            if rb.success:
                ok_b = True
                wr_b = self._engine_b.display_wr(rb)
                self._last_wr_b = wr_b
                self._panel_b.set_status(True, rb.reason or "ok")
                self._panel_b.update_fit(region_b, rb)
            else:
                self._panel_b.set_status(False, rb.reason or "fail")
        elif not self._enable_b.isChecked():
            self._panel_b.set_status(None, "off")
        else:
            self._panel_b.set_status(False, "empty")

        self._refresh_readouts()

        if not ok_a and not ok_b:
            self._status.setText("no fit")
            return

        parts = []
        if ok_a:
            parts.append(f"A wr={wr_a:.3g}")
        if ok_b:
            parts.append(f"B wr={wr_b:.3g}")
        self._status.setText("  |  ".join(parts))

        i = self._write % self._history
        self._wr_a[i] = wr_a if ok_a else float("nan")
        self._wr_b[i] = wr_b if ok_b else float("nan")
        self._write += 1
        self._count = min(self._count + 1, self._history)

        if ok_a and (self._min_wr_a is None or wr_a < self._min_wr_a):
            self._min_wr_a = wr_a
        if ok_b and (self._min_wr_b is None or wr_b < self._min_wr_b):
            self._min_wr_b = wr_b

        self._refresh_evolution()

    def snapshot(self) -> None:
        if self._enable_a.isChecked() and self._last_wr_a is not None:
            self._snap_wr_a = self._last_wr_a
        if self._enable_b.isChecked() and self._last_wr_b is not None:
            self._snap_wr_b = self._last_wr_b
        self._refresh_readouts()
        self._refresh_overlays()
        if self._follow_y:
            self._refresh_evolution()

    def reset_min(self) -> None:
        self._min_wr_a = None
        self._min_wr_b = None
        self._refresh_readouts()
        self._refresh_overlays()
        if self._follow_y:
            self._refresh_evolution()

    def _ordered_wr(self) -> tuple[np.ndarray, np.ndarray]:
        if self._count == 0:
            empty = np.asarray([], dtype=np.float64)
            return empty, empty
        if self._count < self._history:
            n = self._count
            return self._wr_a[:n].copy(), self._wr_b[:n].copy()
        start = self._write % self._history
        return (
            np.concatenate((self._wr_a[start:], self._wr_a[:start])),
            np.concatenate((self._wr_b[start:], self._wr_b[:start])),
        )

    def _refresh_evolution(self) -> None:
        wr_a, wr_b = self._ordered_wr()
        label = "µm" if self._engine_a.units == "um" else "px"
        self._evo.setLabel("left", f"wr ({label})")

        # Fixed scrolling X: relative sample index, window always [0, history-1].
        self._evo.setXRange(0, self._history - 1, padding=0.0)

        if wr_a.size == 0:
            self._c_wr_a.setData([], [])
            self._c_wr_b.setData([], [])
            self._refresh_overlays()
            return

        n = wr_a.size
        # Pad on the left so newest sits at the right edge of the fixed window.
        xs = np.arange(self._history - n, self._history, dtype=np.float64)
        show_a = self._enable_a.isChecked()
        show_b = self._enable_b.isChecked()
        ya = wr_a if show_a else np.full(n, np.nan)
        yb = wr_b if show_b else np.full(n, np.nan)
        self._c_wr_a.setData(xs, ya, connect="finite")
        self._c_wr_b.setData(xs, yb, connect="finite")

        if self._follow_y:
            y_vals: list[float] = []
            for arr, on in ((wr_a, show_a), (wr_b, show_b)):
                finite = arr[np.isfinite(arr)]
                if on and finite.size:
                    lo, hi = np.nanpercentile(finite, [2, 98])
                    y_vals.extend([float(lo), float(hi)])
            for v in (self._min_wr_a, self._min_wr_b, self._snap_wr_a, self._snap_wr_b):
                if v is not None:
                    y_vals.append(v)
            if y_vals:
                ymin, ymax = min(y_vals), max(y_vals)
                span = ymax - ymin
                pad = 0.08 * span if span > 0 else max(abs(ymax) * 0.08, 1.0)
                self._evo.setYRange(ymin - pad, ymax + pad, padding=0.0)

        self._refresh_overlays()

    def _refresh_readouts(self) -> None:
        def _fmt(v: float | None) -> str:
            return f"{v:.3g}" if v is not None else "—"

        self._bar_a.setText(
            f"A wr (current: {_fmt(self._last_wr_a)}, min: {_fmt(self._min_wr_a)}, "
            f"snap: {_fmt(self._snap_wr_a)})"
        )
        self._bar_b.setText(
            f"B wr (current: {_fmt(self._last_wr_b)}, min: {_fmt(self._min_wr_b)}, "
            f"snap: {_fmt(self._snap_wr_b)})"
        )

    def _refresh_overlays(self) -> None:
        if self._min_wr_a is not None and self._enable_a.isChecked():
            self._min_line_a.setValue(self._min_wr_a)
            self._min_line_a.setVisible(True)
        else:
            self._min_line_a.setVisible(False)

        if self._min_wr_b is not None and self._enable_b.isChecked():
            self._min_line_b.setValue(self._min_wr_b)
            self._min_line_b.setVisible(True)
        else:
            self._min_line_b.setVisible(False)

        if self._snap_wr_a is not None:
            self._snap_line_a.setValue(self._snap_wr_a)
            self._snap_line_a.setVisible(True)
        else:
            self._snap_line_a.setVisible(False)

        if self._snap_wr_b is not None:
            self._snap_line_b.setValue(self._snap_wr_b)
            self._snap_line_b.setVisible(True)
        else:
            self._snap_line_b.setVisible(False)

        self._refresh_readouts()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed.emit()
        super().closeEvent(event)
