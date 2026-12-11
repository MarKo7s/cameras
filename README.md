# cameras

ModeLab camera package: vendor-agnostic `Camera` ABC, concrete backends (`FakeCamera`, `pyVimbaX`, `pyCheetah`), and a lean PySide6/pyqtgraph viewport with optional exposure, averaging, ROI, and trigger panels.

Repository: [github.com/MarKo7s/cameras](https://github.com/MarKo7s/cameras)

## Package layout

```
cameras/                    # pip package root (import cameras)
├── utilities/              # Camera ABC, types, errors, ring buffer
├── analysis/               # headless beam-waist fit (no Qt)
├── backends/               # FakeCamera, pyVimbaX, pyCheetah
├── alliedvision/           # Vimba X helpers (not required for FakeCamera)
│   ├── VimbaX.py           # VimbaXInterface / VimbaXCamera
│   ├── CameraControl/      # Exposure, ROI, Trigger feature wrappers
│   └── utilities/          # pixel-format helpers
├── xenics/                 # Xenics Cheetah / Bobcat (host: Euresys MultiCam)
│   ├── Cheetah.py / BobCat.py
│   ├── CameraControl/      # per-camera registers + exposure / ROI / trigger
│   ├── xenicsSerial/       # serial protocol CFFI
│   ├── xenicsEuresys/      # MultiCam grabber + Camera Link serial
│   └── camUtilities/       # .cam files
├── ui/
│   ├── viewport.py         # CameraViewport
│   ├── camera_controls.py  # exposure / trigger panel
│   ├── roi_configurator.py
│   ├── tools/              # power meter, cross section, beam waist, …
│   └── utilities/          # FrameViewBox, ROI helpers
├── test/
├── pyproject.toml          # version source (must stay at repo root for pip/git)
├── CHANGELOG.md           # release history
├── environment.yml        # conda env skeleton
└── scripts/               # release helper
    └── release.py
```

`backends/` holds ABC adapters. Public imports stay simple: `from cameras import FakeCamera, pyVimbaX, pyCheetah`. Upper modules should depend only on `Camera`.

## Optional extras

| Extra | Meaning |
| --- | --- |
| `gui` | Viewport UI (PySide6 / pyqtgraph / scipy) |
| `notebooks` | Jupyter + ipykernel |
| `alliedvision` | Intent to use Allied Vision (host still needs Vimba X / `vmbpy`) |
| `xenics` | Intent to use Xenics (host still needs MultiCam + built CFFI) |
| `all_vendors` | `alliedvision` + `xenics` |
| `full` | `gui` + `notebooks` + `all_vendors` |

Vendor extras are labels (and future pip pins). They do **not** install camera SDKs and do **not** strip the other vendor’s Python code from the package.

```bash
pip install -e ".[gui]"                      # FakeCamera + viewport
pip install -e ".[gui,alliedvision]"         # Alvium PC
pip install -e ".[gui,notebooks,xenics]"     # Cheetah PC
pip install -e ".[full]"                     # UI + notebooks + both vendors
```

## Quick start (FakeCamera)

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

`FakeCamera` implements the optional exposure / ROI / trigger contract so those viewport panels appear without hardware. Averaging is opt-in per backend (`pyVimbaX` and `pyCheetah` support it).

**Power meter:** click *Power meter* on the viewport. Two movable ROIs appear (red / blue); a second window plots their intensity sums vs frame index, tracks the running max with a white line, and has *Reset max*. Closing that window exits power-meter mode.

**Cross section:** click *Cross section* in Tools. Cyan/amber crosshairs appear on the viewport; drag them to choose the cut. A second window plots the live 1D horizontal (along \(x\) at \(y\)) and vertical (along \(y\) at \(x\)) profiles, with peak readouts. Closing that window removes the crosshairs.

**BeamWaist meter:** click *BeamWaist meter* in Tools. Same dual ROIs feed a headless 2D Gaussian fit (`cameras.analysis`). The tool window shows each crop with a waist circle (\(w_r=\sqrt{w_x\,w_y}\)), interpolated x/y cuts vs dashed fit, and a live evolution plot that tracks the running **min** of \(w_r\) plus a *Snapshot* white reference line for collimation. Optional pixel pitch (µm) scales the evolution axis; Enable A/B skips empty ROIs.

## Allied Vision (Vimba X)

Requires Allied Vision Vimba X / `vmbpy` installed on the machine.

```python
from cameras.alliedvision import VimbaXInterface, VimbaXCamera
from cameras import pyVimbaX
from cameras.ui import CameraViewport

iface = VimbaXInterface()
iface.discover()
raw = iface.get_camera(0)          # or pick by index from the discovery list
cam = VimbaXCamera(raw)            # opens the device; owns Exposure / ROI / Trigger

viewport_cam = pyVimbaX(cam)       # Camera-ABC adapter for the viewport
viewport = CameraViewport(viewport_cam)
viewport.show()
viewport.start()

# When finished: stop the viewport, then destroy the Vimba camera you built
viewport.stop()
cam.destroy()
iface.close()
```

`pyVimbaX` wraps an already-constructed `VimbaXCamera` for streaming into the viewport and exposes exposure, ROI, trigger (`freeRun` / `software` / `external`), and optional frame averaging for the control panels. Advanced Vimba trigger lines and buffer sizing stay on `cam.trigger` / `VimbaXCamera.setRingBufferSize` / `setCameraBufferSize`.

See `test/camera_test.ipynb` for a full discovery → stream → viewport walkthrough.

## Xenics (Cheetah)

Requires Euresys MultiCam and built `_euresys` / `_xenics_serial` on the machine. See [`xenics/README.md`](xenics/README.md) for build steps.

```python
from cameras.xenics import CheetahCamera
from cameras import pyCheetah
from cameras.ui import CameraViewport

cam = CheetahCamera(board1=1, board2=0, serialport=1, buffer_size=10000)
cam.exposure.set(100.0)                       # µs
cam.trigger.freeRun()                         # or softwareTrigger / externalTrigger
# cam.trigger.set_external_trigger_source("CC1")  # or "CAM"

viewport_cam = pyCheetah(cam)                 # Camera-ABC adapter for the viewport
viewport_cam.open()
viewport = CameraViewport(viewport_cam)
viewport.show()
viewport.start()

# When finished:
viewport.stop()
viewport_cam.close()
```

`pyCheetah` wraps an already-constructed `CheetahCamera` for the viewport (exposure, ROI, `freeRun` / `software` / `external`, averaging). CC1 vs CAM routing and buffer sizing stay on the raw camera.

See `test/xenics_Cheetah_cam_viewport_example_test.ipynb` for raw controls first, then viewport launch.

## Making a camera compatible with the viewport

`CameraViewport` only talks to the `Camera` ABC (`cameras.utilities.base.Camera`). Wrap any hardware in a `Camera` subclass — that file is the full contract. Leave optional methods at their defaults (`None` / no-op) and the UI simply hides those panels.

### Methods the viewport uses

| Member | When / why |
| --- | --- |
| `name` | Window title |
| `width`, `height` | Layout, image buffer |
| `bit_depth` | Display levels + status bar |
| `is_open` / `open()` | Start opens the device if needed |
| `is_streaming` / `start_stream()` / `stop_stream()` | Streaming toggle |
| `grab_frame()` | Each refresh: mono `HxW` `ndarray` |
| `stats()` → `FrameStats` | Status bar fps / frame index |
| **Optional exposure** (`exposure_time_*`, `set_exposure_time`) | Override → Exposure panel; leave `None` → hidden |
| **Optional averaging** (`is_averaging_supported`, `averaging_*`, `set_averaging`) | Override → Averaging panel; leave `False` → hidden |
| **Optional ROI** (`roi_*`, `set_roi`, `refresh_geometry`) | Override → ROI configurator; `roi_width_max is None` → hidden |
| **Optional trigger** (`trigger_modes`, `set_trigger_mode`, `fire_software_trigger`) | Override → Trigger panel; `None` / `[]` → hidden |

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

Implementations that live in this repo go under `backends/` (see `FakeCamera`, `pyVimbaX`, `pyCheetah`).

## Installation

Tagged release (when published):

```bash
pip install "cameras @ git+https://github.com/MarKo7s/cameras.git@v0.4.0"
```

Editable local install:

```bash
cd hardware/Camera
pip install -e ".[gui,notebooks]"            # FakeCamera / UI
pip install -e ".[gui,alliedvision]"         # + Allied Vision intent
pip install -e ".[gui,notebooks,xenics]"     # + Xenics intent
pip install -e ".[full]"                     # gui + notebooks + all_vendors
```

Conda env skeleton (**Python + pip only** via conda; install the package with pip so conda Qt does not clash with PySide6):

```bash
conda env create -f environment.yml
conda activate camera_env
pip install -e ".[gui,notebooks]"
```

Host SDKs are not pip extras: Allied Vision needs Vimba X / `vmbpy`; Xenics needs MultiCam + built CFFI.

## Versioning and releasing

- Single version source: `[project].version` in root `pyproject.toml`
- Changelog: `CHANGELOG.md`
- `__version__` is read from installed package metadata
- Bump version in `pyproject.toml`, add `## [X.Y.Z]` in `CHANGELOG.md`, commit, then:

```bash
python scripts/release.py --from-changelog
```

Dry run:

```bash
python scripts/release.py --from-changelog --dry-run
```
