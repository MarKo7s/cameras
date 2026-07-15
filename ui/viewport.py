"""Lean live camera viewport — wires Camera + view utilities + tools."""

from __future__ import annotations

import time

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QTimer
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

from cameras.ui.tools import PowerMeterWindow
from cameras.ui.utilities import FrameViewBox, crop_roi
from cameras.utilities import Camera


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
        self._roi_a: pg.ROI | None = None
        self._roi_b: pg.ROI | None = None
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
        self._start_btn = QPushButton("Start")
        self._stop_btn = QPushButton("Stop")
        self._power_btn = QPushButton("Power meter")
        self._reset_view_btn = QPushButton("Reset view")
        self._cursor_check = QCheckBox("Cursor intensity")
        self._cursor_check.toggled.connect(self._on_cursor_toggled)
        self._start_btn.clicked.connect(self.start)
        self._stop_btn.clicked.connect(self.stop)
        self._power_btn.clicked.connect(self._toggle_power_meter)
        self._reset_view_btn.clicked.connect(self._view.fit_frame)

        camera_box = QGroupBox(f"Camera: {camera.name}")
        camera_row = QHBoxLayout(camera_box)
        camera_row.addWidget(self._start_btn)
        camera_row.addWidget(self._stop_btn)

        tools_box = QGroupBox("Tools")
        tools_row = QHBoxLayout(tools_box)
        tools_row.addWidget(self._power_btn)
        tools_row.addWidget(self._cursor_check)

        viz_box = QGroupBox("Visualisation")
        viz_row = QHBoxLayout(viz_box)
        viz_row.addWidget(self._reset_view_btn)

        controls = QHBoxLayout()
        controls.addWidget(camera_box)
        controls.addWidget(tools_box)
        controls.addWidget(viz_box)
        controls.addStretch(1)

        status = QHBoxLayout()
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

    def start(self) -> None:
        if not self.cam.is_open:
            self.cam.open()
        if not self.cam.is_streaming:
            self.cam.start_stream()
        if not self._timer.isActive():
            self._vp_count = 0
            self._vp_t0 = time.perf_counter()
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        if self.cam.is_streaming:
            self.cam.stop_stream()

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
        self._enter_power_meter()

    def _enter_power_meter(self) -> None:
        w, h = self.cam.width, self.cam.height
        size = pg.Point(w // 5, h // 5)
        view = self._img.getView()

        self._roi_a = pg.ROI(pg.Point(w * 0.25, h * 0.35), size, pen=pg.mkPen((255, 60, 60), width=2))
        self._roi_b = pg.ROI(pg.Point(w * 0.55, h * 0.35), size, pen=pg.mkPen((60, 120, 255), width=2))
        for roi in (self._roi_a, self._roi_b):
            roi.addScaleHandle([1, 1], [0, 0])
            roi.addScaleHandle([0, 0], [1, 1])
            view.addItem(roi)

        self._power_window = PowerMeterWindow()
        self._power_window.closed.connect(self._exit_power_meter)
        self._power_window.show()
        self._power_btn.setText("Power meter (on)")

    def _exit_power_meter(self) -> None:
        view = self._img.getView()
        for roi in (self._roi_a, self._roi_b):
            if roi is not None:
                view.removeItem(roi)
        self._roi_a = None
        self._roi_b = None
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

        if self._power_window is not None and self._roi_a is not None and self._roi_b is not None:
            self._power_window.append_regions(
                crop_roi(frame, self._roi_a),
                crop_roi(frame, self._roi_b),
            )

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
        self.stop()
        super().closeEvent(event)
