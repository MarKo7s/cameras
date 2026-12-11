# Changelog

All notable changes to cameras are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.5.0] - 2026-12-11

### Added

- `cameras.xenics` submodule: `CheetahCamera` (12-bit dual) and `BobcatCamera` with Allied-Vision-style `CameraControl` (exposure / ROI / trigger).
- Per-camera register maps and command constants under `CameraControl/Cheetah` and `CameraControl/Bobcat`.
- Package-local Xenics serial CFFI (`xenicsSerial`) and configurable Euresys circular `buffer_size`.
- `pyCheetah` Camera-ABC backend (`backends/Xenics.py`) for `CameraViewport`; lazy export `from cameras import pyCheetah`.
- Example notebook `test/xenics_Cheetah_cam_viewport_example_test.ipynb` (raw Cheetah controls, then viewport).
- Pip extras `alliedvision`, `xenics`, `all_vendors`, and `full` (intent / future pins; host SDKs stay machine-local).

### Changed

- Cheetah `ROI.set` is Allied Vision-style `(width, height, offset_x, offset_y)` with Col/Row snap; exposure min/max and trigger mode tracking for the viewport panels.

### Removed

- Monolithic `xenics/xenicsEuresys.py` camera blob and PyQt control widgets from the Xenics path.

## [0.4.0] - 2026-11-23

### Added

- Optional frame-averaging contract on `Camera` (`is_averaging_supported`, `averaging_count` / `averaging_max`, `set_averaging`).
- Viewport Averaging panel (shown when the backend supports it).
- `pyVimbaX` averaging via ring-buffer `get_tail` mean.
- Software trigger wait: `Trigger.trigger_frame(wait_for_frame=…, timeout=…)` with frame-ready `Event` from the stream callback.
- `VimbaXCamera.setRingBufferSize` / `setCameraBufferSize` (apply on next `start_streaming`).

### Changed

- Default Vimba ring buffer size `10` → `100`.
- `CameraViewport` uses package-relative imports (works under editable and installed layouts).

## [0.3.0] - 2026-10-30

### Changed

- Drop the extra top-level `alliedvision` package. Vimba X is only `cameras.alliedvision`.
- Remove the `typings/` stub tree. The vmbpy camera protocol lives in `alliedvision.CameraControl.vimba`.

## [0.2.1] - 2026-08-06

### Fixed

- Package `cameras.alliedvision` (and subpackages) so Vimba X helpers install with pip.
- Keep top-level `alliedvision` installable for existing notebooks (`from alliedvision.VimbaX import …`).
- Use package-relative / `cameras.utilities` imports in Vimba X modules so installed imports resolve.
- Defer `typings` Protocol imports behind `TYPE_CHECKING` in CameraControl (no runtime typings dependency).
- Lazy-load `pyVimbaX` / Vimba X exports so `FakeCamera` imports without host `vmbpy`.

### Added

- Public re-exports: `from cameras.alliedvision import VimbaXInterface, VimbaXCamera`.

## [0.2.0] - 2026-08-05

### Added
- Headless `cameras.analysis` 2D Gaussian beam-waist fit
- Viewport cross section tool (crosshairs + live H/V profiles)
- Viewport BeamWaist meter (ROI crops, waist overlay, evolution / min tracking)
- `scipy` under the `gui` extra

### Changed
- Allied Vision / ROI / trigger plumbing updated to support the new viewport tools
- Typings, tests, and notebooks for the above

## [0.1.0] - 2026-07-13

### Added

- Vendor-agnostic `Camera` ABC with stream lifecycle, `grab_frame`, geometry properties, and `FrameStats`.
- `FakeCamera` synthetic backend for UI development without hardware.
- PySide6/pyqtgraph viewport with dual-ROI power meter (live 1D traces, max line, reset).
- ModeLab pip packaging and `build/scripts/release.py` git-tag workflow.
