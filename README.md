# cameras

ModeLab camera package: vendor-agnostic `Camera` ABC, concrete backends, and a lean PySide6/pyqtgraph viewport.

Repository: [github.com/MarKo7s/cameras](https://github.com/MarKo7s/cameras)

## Package layout

```
cameras/                    # pip package root (import cameras)
├── utilities/              # scaffolding: Camera ABC, types, errors
├── backends/               # camera implementations (FakeCamera, …)
├── ui/
│   ├── viewport.py
│   ├── tools/              # power meter, …
│   └── utilities/          # FrameViewBox, ROI helpers
├── test/
├── pyproject.toml          # version source (must stay at repo root for pip/git)
└── build/                  # packaging extras
    ├── CHANGELOG.md
    ├── environment.yml
    └── scripts/release.py
```

`backends/` holds implementations (not named `cameras/` — that would collide with the package name). Public imports stay simple: `from cameras import FakeCamera`.

Allied Vision backend comes later; upper modules should depend only on `Camera`.

## Quick start

```bash
pip install -e ".[gui,notebooks]"
```

```python
from PySide6.QtWidgets import QApplication
from cameras import FakeCamera
from cameras.ui import CameraViewport

app = QApplication([])
cam = FakeCamera()
cam.open()
viewport = CameraViewport(cam)
viewport.show()
viewport.start()
app.exec()
```

**Power meter:** click *Power meter* on the viewport. Two movable ROIs appear (red / blue); a second window plots their intensity sums vs frame index, tracks the running max with a white line, and has *Reset max*. Closing that window exits power-meter mode.

## Making a camera compatible with the viewport

`CameraViewport` only talks to the `Camera` ABC (`cameras.utilities.base.Camera`). Your hardware does not need to be written for this package: wrap any existing camera object (SDK handle, vendor class, …) in a thin `Camera` subclass and forward calls.

### Methods the viewport uses

| Member | When / why |
| --- | --- |
| `name` | Window / toolbar labels |
| `width`, `height` | Layout, image buffer, ROI defaults |
| `bit_depth` | Display levels `(0, 2**bit_depth - 1)` |
| `is_open` / `open()` | Start button opens the device if needed |
| `is_streaming` / `start_stream()` / `stop_stream()` | Start / Stop acquisition |
| `grab_frame()` | Each refresh: mono `HxW` `ndarray` |
| `stats()` → `FrameStats` | Status bar: `fps`, `last_frame_index` |

`close()` is part of the ABC (context manager / cleanup). The viewport stops streaming on close; call `close()` yourself when tearing down the device.

### Wrapper sketch

```python
from cameras.utilities.base import Camera
from cameras.utilities.types import FrameStats
import numpy as np

class MyVendorCamera(Camera):
    """Adapt an existing third-party camera to the ModeLab Camera ABC."""

    def __init__(self, device):
        self._dev = device  # any foreign camera object

    def open(self) -> None:
        self._dev.connect()  # map to vendor API

    def close(self) -> None:
        self._dev.disconnect()

    def start_stream(self) -> None:
        self._dev.start()

    def stop_stream(self) -> None:
        self._dev.stop()

    def grab_frame(self) -> np.ndarray:
        return np.asarray(self._dev.get_image())  # HxW mono

    @property
    def width(self) -> int:
        return self._dev.width

    @property
    def height(self) -> int:
        return self._dev.height

    @property
    def bit_depth(self) -> int:
        return self._dev.bits

    @property
    def name(self) -> str:
        return str(self._dev.id)

    @property
    def is_open(self) -> bool:
        return self._dev.connected

    @property
    def is_streaming(self) -> bool:
        return self._dev.acquiring

    def stats(self) -> FrameStats:
        return FrameStats(fps=self._dev.fps, last_frame_index=self._dev.frame_id)
```

Then:

```python
viewport = CameraViewport(MyVendorCamera(foreign_device))
```

Implementations that live in this repo go under `backends/` (see `FakeCamera`).

## Installation

Tagged release (when published):

```bash
pip install "cameras @ git+https://github.com/MarKo7s/cameras.git@v0.1.0"
```

Editable local install:

```bash
cd hardware/Camera
pip install -e ".[gui,notebooks]"
```

Conda env skeleton:

```bash
conda env create -f build/environment.yml
conda activate camera_env
pip install -e ".[gui,notebooks]"
```

## Versioning and releasing

- Single version source: `[project].version` in root `pyproject.toml`
- Changelog: `build/CHANGELOG.md`
- `__version__` is read from installed package metadata
- Bump version in `pyproject.toml`, add `## [X.Y.Z]` in `build/CHANGELOG.md`, commit, then:

```bash
python build/scripts/release.py --from-changelog
```

Dry run:

```bash
python build/scripts/release.py --from-changelog --dry-run
```
