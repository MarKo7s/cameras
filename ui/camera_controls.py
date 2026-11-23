"""Camera control widgets for the viewport toolbar.

Panels appear only when the corresponding ``Camera`` optional APIs are
implemented (non-``None``); see ``cameras.utilities.base.Camera``.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QWidget,
)

from cameras.ui.roi_configurator import ROIConfigurator
from cameras.utilities import Camera


def _compact_button(text: str, width: int = 72) -> QPushButton:
    btn = QPushButton(text)
    btn.setFixedWidth(width)
    btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return btn


def _box(title: str) -> tuple[QGroupBox, QHBoxLayout]:
    box = QGroupBox(title)
    layout = QHBoxLayout(box)
    layout.setContentsMargins(6, 2, 6, 2)
    layout.setSpacing(4)
    return box, layout


class CameraControlPanel(QWidget):
    """Peer group boxes: Streaming (toggle) + optional Exposure / Averaging / ROI / Trigger."""

    toggle_stream_clicked = Signal()
    geometry_changed = Signal()

    def __init__(
        self,
        camera: Camera,
        parent: QWidget | None = None,
        frame_provider: Callable[[], np.ndarray | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._cam = camera
        self._frame_provider = frame_provider
        self._roi_cfg: ROIConfigurator | None = None
        self._roi_btn: QPushButton | None = None
        self._streaming = False

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        stream_box, stream_row = _box("Streaming")
        self._stream_btn = _compact_button("Start", 64)
        self._stream_btn.clicked.connect(self.toggle_stream_clicked.emit)
        stream_row.addWidget(self._stream_btn)
        row.addWidget(stream_box)

        if camera.exposure_time_min is not None and camera.exposure_time_max is not None:
            row.addWidget(self._build_exposure(camera))
        if camera.is_averaging_supported:
            row.addWidget(self._build_averaging(camera))
        if camera.roi_width_max is not None and camera.roi_height_max is not None:
            row.addWidget(self._build_roi(camera))
        if camera.trigger_modes:
            row.addWidget(self._build_trigger(camera))

        self.set_streaming(False)

    def set_streaming(self, streaming: bool) -> None:
        """Update toggle label and disable ROI while streaming."""
        self._streaming = streaming
        self._stream_btn.setText("Stop" if streaming else "Start")
        if self._roi_btn is not None:
            self._roi_btn.setEnabled(not streaming)
        if streaming and self._roi_cfg is not None and self._roi_cfg.isVisible():
            self._roi_cfg.reject()

    def _build_exposure(self, cam: Camera) -> QGroupBox:
        box, layout = _box("Exposure")
        units = cam.exposure_units

        spin = QSpinBox()
        lo = int(round(cam.exposure_time_min))  # type: ignore[arg-type]
        hi = int(round(cam.exposure_time_max))  # type: ignore[arg-type]
        spin.setRange(lo, max(lo, hi))
        spin.setValue(int(round(cam.exposure_time or lo)))
        if units:
            spin.setSuffix(f" {units}")
        spin.setSingleStep(10)
        digits = max(4, len(str(hi)))
        unit_extra = (len(units) + 1) if units else 0
        spin.setMinimumWidth(24 + (digits + unit_extra) * 9 + 28)
        spin.setMaximumWidth(180)

        def _apply(value: int) -> None:
            cam.set_exposure_time(float(value))
            spin.blockSignals(True)
            cur = cam.exposure_time
            if cur is not None:
                spin.setValue(int(round(cur)))
            spin.blockSignals(False)

        spin.valueChanged.connect(_apply)
        layout.addWidget(spin)
        return box

    def _build_averaging(self, cam: Camera) -> QGroupBox:
        box, layout = _box("Averaging")
        hi = cam.averaging_max if cam.averaging_max is not None else 64
        hi = max(1, int(hi))
        current = cam.averaging_count if cam.averaging_count is not None else 1

        spin = QSpinBox()
        spin.setRange(1, hi)
        spin.setValue(int(np.clip(current, 1, hi)))
        spin.setSuffix(" frames")
        spin.setSingleStep(1)
        digits = max(2, len(str(hi)))
        spin.setMinimumWidth(24 + (digits + len(" frames")) * 9 + 28)
        spin.setMaximumWidth(140)

        def _apply(value: int) -> None:
            cam.set_averaging(value)
            cur = cam.averaging_count
            if cur is None:
                return
            spin.blockSignals(True)
            spin.setValue(int(cur))
            spin.blockSignals(False)

        spin.valueChanged.connect(_apply)
        layout.addWidget(spin)
        return box

    def _build_roi(self, cam: Camera) -> QGroupBox:
        box, layout = _box("ROI")
        self._roi_btn = _compact_button("ROI configurator", 120)
        self._roi_btn.clicked.connect(lambda: self._open_roi_configurator(cam))
        layout.addWidget(self._roi_btn)
        return box

    def _open_roi_configurator(self, cam: Camera) -> None:
        if self._roi_cfg is not None and self._roi_cfg.isVisible():
            self._roi_cfg.raise_()
            self._roi_cfg.activateWindow()
            return

        background = self._frame_provider() if self._frame_provider is not None else None
        dlg = ROIConfigurator(cam, parent=self, background=background)
        self._roi_cfg = dlg
        dlg.applied.connect(lambda *_: self.geometry_changed.emit())
        dlg.finished.connect(lambda _=None: setattr(self, "_roi_cfg", None))
        dlg.show()

    def _build_trigger(self, cam: Camera) -> QGroupBox:
        box, layout = _box("Trigger")
        modes = list(cam.trigger_modes or [])

        combo = QComboBox()
        combo.addItems(modes)
        combo.setFixedWidth(100)
        current = cam.trigger_mode or modes[0]
        idx = combo.findText(current)
        if idx >= 0:
            combo.setCurrentIndex(idx)

        fire_btn = _compact_button("Fire", 56)

        def _sync_fire(mode: str) -> None:
            fire_btn.setVisible(mode == "software")

        def _on_mode(mode: str) -> None:
            cam.set_trigger_mode(mode)
            actual = cam.trigger_mode or mode
            combo.blockSignals(True)
            i = combo.findText(actual)
            if i >= 0:
                combo.setCurrentIndex(i)
            combo.blockSignals(False)
            _sync_fire(actual)

        fire_btn.clicked.connect(cam.fire_software_trigger)
        combo.currentTextChanged.connect(_on_mode)
        _sync_fire(combo.currentText())

        layout.addWidget(combo)
        layout.addWidget(fire_btn)
        return box
