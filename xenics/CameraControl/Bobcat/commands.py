"""Named Bobcat command / mode constants (from legacy xenicsEuresys)."""

from __future__ import annotations

# Software trigger via Command register
SOFTWARE_TRIGGER_COMMAND = 8388608

# Legacy bobcatControl triggermode presets
TRIGGERMODE_EXTERNAL = 0b110000011
TRIGGERMODE_INTERNAL = 0b110100011
TRIGGERMODE_EXTERNAL_SMA = 0b010000011

# ROI geometry
ROW_RES = 4
COL_RES = 4
DEFAULT_WIDTH = 320
DEFAULT_HEIGHT = 256
