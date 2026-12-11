"""Named Cheetah command / mode constants (from legacy xenicsEuresys)."""

from __future__ import annotations

# Sysmode values (12-bit ITR)
FREE_RUN = 7233  # 0b1110001000001
EXTERNAL = 7238  # 0b1110001000110

# TriggerMode register: external routing
CC1 = 258  # 0b100000010 — Camera Link CC1 via frame grabber
CAM = 2  # 0b000000010 — SMA / back of camera

# Sequencer Command register
COMMAND_START = 1
COMMAND_APPLY_ROI = 2

# IntegrationTime tick → µs
INTEGRATION_TIME_RESOLUTION_US = 0.025  # 25 ns
INTEGRATION_TIME_MIN_US = 1.0
INTEGRATION_TIME_MAX_US = 40_000.0  # ~40 ms HG (datasheet order of magnitude)

# Window → pixel geometry
ROW_RES = 4
COL_RES = 16
DEFAULT_WIDTH = 640
DEFAULT_HEIGHT = 512

# sysmode bit 6 → 12-bit mode
SYSMODE_12BIT_BIT = 6
