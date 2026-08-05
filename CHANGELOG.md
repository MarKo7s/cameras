# Changelog

All notable changes to cameras are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
