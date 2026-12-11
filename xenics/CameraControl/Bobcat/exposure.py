"""Bobcat exposure register control (raw register ticks)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...xenicsSerial.serial import XenicsSerial


class Exposure:
    def __init__(self, commands: XenicsSerial):
        self._commands = commands
        self._units = None
        self.value = self.get()

    @property
    def units(self):
        return self._units

    def get(self) -> int:
        self.value = self._commands.getexposure()
        return self.value

    def set(self, value: int) -> int:
        self._commands.setexposure(int(value))
        return self.get()
