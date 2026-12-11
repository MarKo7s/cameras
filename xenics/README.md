# cameras.xenics

Xenics Cheetah (12-bit dual) and Bobcat cameras for ModeLab `cameras`, structured like `cameras.alliedvision`:

- raw camera classes (`CheetahCamera`, `BobcatCamera`)
- `CameraControl` wrappers (`exposure`, `roi`, `trigger`)
- generic `xenicsSerial` + per-camera register / command tables
- Euresys MultiCam grabber under `xenicsEuresys/`
- viewport adapter: `from cameras import pyCheetah`

## Host requirements

| Piece | Needed for |
| --- | --- |
| Euresys MultiCam SDK + Visual C++ | build / import `_euresys` |
| `clseremc.dll` (shipped beside `EuresysSerial.py`) | Camera Link serial |
| Built `_xenics_serial` CFFI | register CRC / byte stuffing |

Allied Vision-only installs do not need these until you import `cameras.xenics`.

## Build

From a machine with a C compiler (and MultiCam for the grabber):

```bash
# Serial protocol (any Windows/MSVC or compatible toolchain)
cd xenics/xenicsSerial
python buildXenicsSerial.py

# Frame grabber (requires MultiCam Include + Lib/amd64)
cd ../xenicsEuresys
python buildEuresys.py
```

Without MultiCam installed, `_euresys` cannot be built; `CheetahCamera` / `BobcatCamera` imports will fail until you build on the grabber host. Serial + `CameraControl` imports work without MultiCam.

Then from the Camera repo root:

```bash
pip install -e ".[gui,notebooks,xenics]"
```

## Quick use (Cheetah raw)

```python
from cameras.xenics import CheetahCamera

cam = CheetahCamera(
    board1=1,
    board2=0,
    serialport=1,
    buffer_size=10000,  # Euresys circular buffer frames
)
cam.exposure.set(100.0)          # µs
cam.trigger.freeRun()
cam.trigger.set_external_trigger_source("CC1")  # or "CAM"
# cam.trigger.externalTrigger()
# cam.trigger.softwareTrigger(); cam.trigger.trigger_frame()
cam.roi.set(640, 512, 0, 0)      # width, height, offset_x, offset_y
cam.startStream()
frames, timestamps, counters = cam.grabTail(1)
cam.stopStream()
```

## Viewport (`pyCheetah`)

```python
from cameras.xenics import CheetahCamera
from cameras import pyCheetah
from cameras.ui import CameraViewport

cam = CheetahCamera(board1=1, board2=0, serialport=1)
viewport_cam = pyCheetah(cam)
viewport_cam.open()
viewport = CameraViewport(viewport_cam)
viewport.show()
viewport.start()
```

Example notebook: `test/xenics_Cheetah_cam_viewport_example_test.ipynb` (raw controls first, viewport later).

Bobcat:

```python
from cameras.xenics import BobcatCamera

cam = BobcatCamera(board=0, serialport=0)
cam.trigger.trigger_frame()  # Command register software fire
```

## Layout notes

- Camfiles: `camUtilities/Cheetah/CHEETAH_A.cam`, `CHEETAH_B.cam`, `camUtilities/Bobcat/F03C.cam`
- Magic sysmode / TriggerMode values live in `CameraControl/*/commands.py` — not in camera methods
- `pyCheetah` lives in `backends/Xenics.py` and is exported as `from cameras import pyCheetah`
