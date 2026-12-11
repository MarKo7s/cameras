"""Cheetah integration-time control (µs)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .commands import (
    INTEGRATION_TIME_MAX_US,
    INTEGRATION_TIME_MIN_US,
    INTEGRATION_TIME_RESOLUTION_US,
)

if TYPE_CHECKING:
    from ...xenicsSerial.serial import XenicsSerial


class Exposure:
    def __init__(self, commands: XenicsSerial):
        self._commands = commands
        self._units = "µs"
        self.min = INTEGRATION_TIME_MIN_US
        self.max = INTEGRATION_TIME_MAX_US
        self.value = self.get()

    @property
    def units(self) -> str:
        return self._units

    def get(self) -> float:
        ticks = self._commands.getIntegrationTime()
        self.value = ticks * INTEGRATION_TIME_RESOLUTION_US
        return self.value

    def set(self, value: float) -> float:
        """Set integration time in µs."""
        value = float(value)
        if value < self.min:
            value = self.min
        elif value > self.max:
            value = self.max
        ticks = int(value / INTEGRATION_TIME_RESOLUTION_US)
        self._commands.setIntegrationTime(ticks)
        return self.get()
