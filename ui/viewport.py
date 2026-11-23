"""Lean live camera viewport — wires Camera + view utilities + tools."""

from __future__ import annotations

import time

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

# from cameras.ui.camera_controls import CameraControlPanel
# from cameras.ui.tools import BeamWaistWindow, CrossSectionWindow, PowerMeterWindow
# from cameras.ui.tools.cross_section import COLOR_HLINE, COLOR_VLINE
# from cameras.ui.utilities import FrameViewBox, crop_roi
# from cameras.utilities import Camera

from .camera_controls import CameraControlPanel
from .tools import BeamWaistWindow, CrossSectionWindow, PowerMeterWindow
from .tools.cross_section import COLOR_HLINE, COLOR_VLINE
from .utilities import FrameViewBox, crop_roi
from ..utilities import Camera


class CameraViewport(QMainWindow):
    """Live preview for any Camera. Tools attach via the toolbar."""

    def __init__(
        self,
        camera: Camera,
        refresh_ms: int = 33,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cam = camera
        self.setWindowTitle(f"Camera — {camera.name}")
        self._power_window: PowerMeterWindow | None = None
        self._beam_window: BeamWaistWindow | None = None
        self._cross_window: CrossSectionWindow | None = None
        self._roi_a: pg.ROI | None = None
        self._roi_b: pg.ROI | None = None
        # Remember analysis ROI pose across tool open/close (pos_x, pos_y, size_x, size_y).
        self._roi_a_geom: tuple[float, float, float, float] | None = None
        self._roi_b_geom: tuple[float, float, float, float] | None = None
        self._cross_vline: pg.InfiniteLine | None = None
        self._cross_hline: pg.InfiniteLine | None = None
        self._viewport_fps = 0.0
        self._vp_count = 0
        self._vp_t0 = 0.0
        self._last_frame: np.ndarray | None = None
        self._cursor_xy: tuple[int, int] | None = None

        self._view = FrameViewBox()
        self._img = pg.ImageView(view=self._view)
        self._img.ui.roiBtn.hide()
        self._img.ui.menuBtn.hide()
        self._img.roi.hide()
        self._img.normRoi.hide()
        item = self._img.getImageItem()
        item.setBorder(None)
        item.axisOrder = "row-major"
        levels = (0, (2**camera.bit_depth) - 1)
        self._img.setLevels(*levels)
        noise = np.random.default_rng(1).random((camera.height, camera.width))
        self._img.setImage(
            noise * levels[1],
            autoHistogramRange=False,
            autoLevels=False,
            autoRange=False,
        )
        self._view.set_frame_size(camera.width, camera.height)

        self._cursor_text = pg.TextItem(
            color=(0, 255, 0),
            anchor=(0, 1),
            fill=pg.mkBrush(0, 0, 0, 140),
        )
        self._cursor_text.setZValue(100)
        self._view.addItem(self._cursor_text)
        self._cursor_text.hide()
        self._view.scene().sigMouseMoved.connect(self._on_mouse_moved)

        self._stats_label = QLabel(
            "camfps: 0  viewportfps: 0  frame: 0    |  "
            "Ctrl+wheel zoom · Ctrl+drag zoom box · left-drag pan · Reset view"
        )
        self._stream_status = QLabel()
        self._stream_status.setFont(QFont(self._stream_status.font().family(), -1, QFont.Weight.Bold))
        self._bit_label = QLabel()
        self._exposure_range_label = QLabel()
        self._roi_status_label = QLabel()
        self._refresh_bit_label()
        self._refresh_exposure_range_label()
        self._refresh_roi_status_label()
        self._set_stream_status(False)

        self._power_btn = QPushButton("Power meter")
        self._cross_btn = QPushButton("Cross section")
        self._beam_btn = QPushButton("BeamWaist meter")
        self._reset_view_btn = QPushButton("Reset view")
        self._reset_hist_btn = QPushButton("Reset histogram")
        self._cursor_check = QCheckBox("Cursor intensity")
        self._cursor_check.toggled.connect(self._on_cursor_toggled)
        self._power_btn.clicked.connect(self._toggle_power_meter)
        self._cross_btn.clicked.connect(self._toggle_cross_section)
        self._beam_btn.clicked.connect(self._toggle_beam_waist)
        self._reset_view_btn.clicked.connect(self._view.fit_frame)
        self._reset_hist_btn.clicked.connect(self._reset_histogram)

        self._camera_panel = CameraControlPanel(
            camera,
            frame_provider=lambda: self._last_frame,
        )
        self._camera_panel.toggle_stream_clicked.connect(self._toggle_stream)
        self._camera_panel.geometry_changed.connect(self._sync_frame_geometry)

        tools_box = QGroupBox("Tools")
        tools_row = QHBoxLayout(tools_box)
        tools_row.setContentsMargins(6, 2, 6, 2)
        tools_row.addWidget(self._power_btn)
        tools_row.addWidget(self._cross_btn)
        tools_row.addWidget(self._beam_btn)
        tools_row.addWidget(self._cursor_check)

        viz_box = QGroupBox("Visualisation")
        viz_row = QHBoxLayout(viz_box)
        viz_row.setContentsMargins(6, 2, 6, 2)
        viz_row.addWidget(self._reset_view_btn)
        viz_row.addWidget(self._reset_hist_btn)

        controls = QHBoxLayout()
        controls.addWidget(self._camera_panel)
        controls.addWidget(tools_box)
        controls.addWidget(viz_box)
        controls.addStretch(1)

        status = QHBoxLayout()
        status.addWidget(self._stream_status)
        status.addWidget(QLabel(" | "))
        status.addWidget(self._bit_label)
        if camera.exposure_time_min is not None:
            status.addWidget(QLabel(" | "))
            status.addWidget(self._exposure_range_label)
        if camera.roi_width_max is not None:
            status.addWidget(QLabel(" | "))
            status.addWidget(self._roi_status_label)
        status.addWidget(QLabel(" | "))
        status.addWidget(self._stats_label)
        status.addStretch(1)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addLayout(controls)
        layout.addWidget(self._img, stretch=1)
        layout.addLayout(status)
        self.setCentralWidget(root)
        self.resize(int(camera.width * 1.1), int(camera.height * 1.15))

        self._timer = QTimer(self)
        self._timer.setInterval(refresh_ms)
        self._timer.timeout.connect(self._update)

    def _toggle_stream(self) -> None:
        if self.cam.is_streaming:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if not self.cam.is_open:
            self.cam.open()
            self._sync_frame_geometry()
        if not self.cam.is_streaming:
            self.cam.start_stream()
        if not self._timer.isActive():
            self._vp_count = 0
            self._vp_t0 = time.perf_counter()
            self._timer.start()
        self._camera_panel.set_streaming(True)
        self._set_stream_status(True)

    def stop(self) -> None:
        self._timer.stop()
        if self.cam.is_streaming:
            self.cam.stop_stream()
        self._camera_panel.set_streaming(False)
        self._set_stream_status(False)

    def _set_stream_status(self, streaming: bool) -> None:
        if streaming:
            self._stream_status.setText("Streaming")
            self._stream_status.setStyleSheet("color: #1a7f37; font-weight: bold;")
        else:
            self._stream_status.setText("Stopped")
            self._stream_status.setStyleSheet("color: #cf222e; font-weight: bold;")

    def _refresh_bit_label(self) -> None:
        self._bit_label.setText(f"{self.cam.bit_depth}-bit")

    def _refresh_exposure_range_label(self) -> None:
        cam = self.cam
        if cam.exposure_time_min is None or cam.exposure_time_max is None:
            self._exposure_range_label.clear()
            return
        units = cam.exposure_units
        suffix = f" {units}" if units else ""
        lo = int(round(cam.exposure_time_min))
        hi = int(round(cam.exposure_time_max))
        self._exposure_range_label.setText(f"exposure [{lo}–{hi}]{suffix}")

    def _refresh_roi_status_label(self) -> None:
        cam = self.cam
        if cam.roi_width is None or cam.roi_height is None:
            self._roi_status_label.clear()
            return
        ox = cam.roi_offset_x if cam.roi_offset_x is not None else 0
        oy = cam.roi_offset_y if cam.roi_offset_y is not None else 0
        self._roi_status_label.setText(
            f"ROI W {cam.roi_width}  H {cam.roi_height}  OX {ox}  OY {oy}"
        )

    def _reset_histogram(self) -> None:
        """Restore display levels to the full bit-depth range."""
        levels = (0, (2**self.cam.bit_depth) - 1)
        self._img.setLevels(*levels)
        hist = getattr(self._img, "ui", None)
        if hist is not None and hasattr(hist, "histogram"):
            hist.histogram.setHistogramRange(*levels)

    def _sync_frame_geometry(self) -> None:
        """Update view / levels after ROI or open() changes frame size."""
        w, h = self.cam.width, self.cam.height
        levels = (0, (2**self.cam.bit_depth) - 1)
        self._img.setLevels(*levels)
        self._view.set_frame_size(w, h)
        self._refresh_bit_label()
        self._refresh_roi_status_label()
        if self._last_frame is None or self._last_frame.shape[:2] != (h, w):
            placeholder = np.zeros((h, w), dtype=np.float32)
            self._img.setImage(
                placeholder,
                autoHistogramRange=False,
                autoLevels=False,
                autoRange=False,
            )
        self._sync_crosshair_bounds()

    def _on_cursor_toggled(self, checked: bool) -> None:
        if not checked:
            self._cursor_xy = None
            self._cursor_text.hide()

    def _on_mouse_moved(self, scene_pos) -> None:
        if not self._cursor_check.isChecked():
            return
        if not self._view.sceneBoundingRect().contains(scene_pos):
            self._cursor_xy = None
            self._cursor_text.hide()
            return

        view_pos = self._view.mapSceneToView(scene_pos)
        x = int(np.floor(view_pos.x()))
        y = int(np.floor(view_pos.y()))
        self._cursor_xy = (x, y)
        self._refresh_cursor_readout()

    def _refresh_cursor_readout(self) -> None:
        if not self._cursor_check.isChecked() or self._cursor_xy is None:
            self._cursor_text.hide()
            return
        if self._last_frame is None:
            self._cursor_text.hide()
            return

        x, y = self._cursor_xy
        frame = self._last_frame
        h, w = frame.shape[:2]
        if x < 0 or y < 0 or x >= w or y >= h:
            self._cursor_text.hide()
            return

        intensity = frame[y, x]
        self._cursor_text.setText(f"({x}, {y})  {intensity}")
        self._cursor_text.setPos(float(x), float(y))
        self._cursor_text.show()

    def _toggle_power_meter(self) -> None:
        if self._power_window is not None:
            self._power_window.close()
            return
        self._exit_beam_waist()
        self._exit_cross_section()
        self._enter_power_meter()

    def _enter_power_meter(self) -> None:
        self._ensure_analysis_rois()
        self._power_window = PowerMeterWindow()
        self._power_window.closed.connect(self._exit_power_meter)
        self._power_window.show()
        self._power_btn.setText("Power meter (on)")

    def _exit_power_meter(self) -> None:
        win = self._power_window
        self._power_window = None
        self._power_btn.setText("Power meter")
        if win is not None:
            try:
                win.closed.disconnect(self._exit_power_meter)
            except (RuntimeError, TypeError):
                pass
            if win.isVisible():
                win.close()
        if self._beam_window is None:
            self._clear_analysis_rois()

    def _toggle_beam_waist(self) -> None:
        if self._beam_window is not None:
            self._beam_window.close()
            return
        self._exit_power_meter()
        self._exit_cross_section()
        self._enter_beam_waist()

    def _enter_beam_waist(self) -> None:
        self._ensure_analysis_rois()
        self._beam_window = BeamWaistWindow()
        levels = (0, (2**self.cam.bit_depth) - 1)
        self._beam_window.set_display_levels(*levels)
        self._beam_window.closed.connect(self._exit_beam_waist)
        self._beam_window.show()
        self._beam_btn.setText("BeamWaist meter (on)")

    def _exit_beam_waist(self) -> None:
        win = self._beam_window
        self._beam_window = None
        self._beam_btn.setText("BeamWaist meter")
        if win is not None:
            try:
                win.closed.disconnect(self._exit_beam_waist)
            except (RuntimeError, TypeError):
                pass
            if win.isVisible():
                win.close()
        if self._power_window is None:
            self._clear_analysis_rois()

    def _toggle_cross_section(self) -> None:
        if self._cross_window is not None:
            self._cross_window.close()
            return
        self._exit_power_meter()
        self._exit_beam_waist()
        self._enter_cross_section()

    def _enter_cross_section(self) -> None:
        self._ensure_crosshairs()
        self._cross_window = CrossSectionWindow()
        self._cross_window.closed.connect(self._exit_cross_section)
        self._cross_window.show()
        self._cross_btn.setText("Cross section (on)")
        self._push_cross_section()

    def _exit_cross_section(self) -> None:
        win = self._cross_window
        self._cross_window = None
        self._cross_btn.setText("Cross section")
        if win is not None:
            try:
                win.closed.disconnect(self._exit_cross_section)
            except (RuntimeError, TypeError):
                pass
            if win.isVisible():
                win.close()
        self._clear_crosshairs()

    def _ensure_analysis_rois(self) -> None:
        if self._roi_a is not None and self._roi_b is not None:
            return
        w, h = self.cam.width, self.cam.height
        view = self._img.getView()

        def _make(geom: tuple[float, float, float, float] | None, default_pos, default_size, pen):
            if geom is not None:
                px, py, sx, sy = geom
                # Clamp into current frame if sensor ROI changed.
                sx = max(8.0, min(sx, float(w)))
                sy = max(8.0, min(sy, float(h)))
                px = float(np.clip(px, 0.0, max(w - sx, 0.0)))
                py = float(np.clip(py, 0.0, max(h - sy, 0.0)))
                pos, size = pg.Point(px, py), pg.Point(sx, sy)
            else:
                pos, size = default_pos, default_size
            roi = pg.ROI(pos, size, pen=pen)
            roi.addScaleHandle([1, 1], [0, 0])
            roi.addScaleHandle([0, 0], [1, 1])
            view.addItem(roi)
            return roi

        default_size = pg.Point(w // 5, h // 5)
        self._roi_a = _make(
            self._roi_a_geom,
            pg.Point(w * 0.25, h * 0.35),
            default_size,
            pg.mkPen((255, 60, 60), width=2),
        )
        self._roi_b = _make(
            self._roi_b_geom,
            pg.Point(w * 0.55, h * 0.35),
            default_size,
            pg.mkPen((60, 120, 255), width=2),
        )

    def _remember_analysis_rois(self) -> None:
        for roi, attr in ((self._roi_a, "_roi_a_geom"), (self._roi_b, "_roi_b_geom")):
            if roi is None:
                continue
            pos, size = roi.pos(), roi.size()
            setattr(
                self,
                attr,
                (float(pos.x()), float(pos.y()), float(size.x()), float(size.y())),
            )

    def _clear_analysis_rois(self) -> None:
        self._remember_analysis_rois()
        view = self._img.getView()
        for roi in (self._roi_a, self._roi_b):
            if roi is not None:
                view.removeItem(roi)
        self._roi_a = None
        self._roi_b = None

    def _ensure_crosshairs(self) -> None:
        if self._cross_vline is not None and self._cross_hline is not None:
            self._sync_crosshair_bounds()
            return
        w, h = self.cam.width, self.cam.height
        view = self._img.getView()
        self._cross_vline = pg.InfiniteLine(
            pos=w * 0.5,
            angle=90,
            pen=pg.mkPen(COLOR_VLINE, width=2),
            movable=True,
            bounds=[0, max(w - 1, 0)],
        )
        self._cross_hline = pg.InfiniteLine(
            pos=h * 0.5,
            angle=0,
            pen=pg.mkPen(COLOR_HLINE, width=2),
            movable=True,
            bounds=[0, max(h - 1, 0)],
        )
        self._cross_vline.setZValue(50)
        self._cross_hline.setZValue(50)
        view.addItem(self._cross_vline)
        view.addItem(self._cross_hline)
        self._cross_vline.sigPositionChanged.connect(self._on_crosshair_moved)
        self._cross_hline.sigPositionChanged.connect(self._on_crosshair_moved)

    def _sync_crosshair_bounds(self) -> None:
        if self._cross_vline is None or self._cross_hline is None:
            return
        w, h = self.cam.width, self.cam.height
        x_max = max(w - 1, 0)
        y_max = max(h - 1, 0)
        self._cross_vline.setBounds([0, x_max])
        self._cross_hline.setBounds([0, y_max])
        self._cross_vline.setValue(float(np.clip(self._cross_vline.value(), 0, x_max)))
        self._cross_hline.setValue(float(np.clip(self._cross_hline.value(), 0, y_max)))

    def _clear_crosshairs(self) -> None:
        view = self._img.getView()
        for line in (self._cross_vline, self._cross_hline):
            if line is not None:
                try:
                    line.sigPositionChanged.disconnect(self._on_crosshair_moved)
                except (RuntimeError, TypeError):
                    pass
                view.removeItem(line)
        self._cross_vline = None
        self._cross_hline = None

    def _crosshair_xy(self) -> tuple[float, float] | None:
        if self._cross_vline is None or self._cross_hline is None:
            return None
        return float(self._cross_vline.value()), float(self._cross_hline.value())

    def _on_crosshair_moved(self, *_args) -> None:
        self._push_cross_section()

    def _push_cross_section(self) -> None:
        if self._cross_window is None or self._last_frame is None:
            return
        xy = self._crosshair_xy()
        if xy is None:
            return
        self._cross_window.update_frame(self._last_frame, xy[0], xy[1])

    def _update(self) -> None:
        frame = self.cam.grab_frame()
        self._last_frame = frame
        self._img.setImage(
            frame,
            autoHistogramRange=False,
            autoLevels=False,
            autoRange=False,
        )
        self._refresh_cursor_readout()

        if self._roi_a is not None and self._roi_b is not None:
            crop_a = crop_roi(frame, self._roi_a)
            crop_b = crop_roi(frame, self._roi_b)
            if self._power_window is not None:
                self._power_window.append_regions(crop_a, crop_b)
            if self._beam_window is not None:
                self._beam_window.append_regions(crop_a, crop_b)

        if self._cross_window is not None:
            self._push_cross_section()

        self._vp_count += 1
        now = time.perf_counter()
        dt = now - self._vp_t0
        if dt >= 1.0:
            self._viewport_fps = self._vp_count / dt
            self._vp_count = 0
            self._vp_t0 = now

        st = self.cam.stats()
        self._stats_label.setText(
            f"camfps: {st.fps:.0f}  viewportfps: {self._viewport_fps:.0f}  "
            f"frame: {st.last_frame_index}    |  "
            f"Ctrl+wheel zoom · Ctrl+drag zoom box · left-drag pan"
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        self._exit_power_meter()
        self._exit_beam_waist()
        self._exit_cross_section()
        self.stop()
        super().closeEvent(event)

