from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typings.cameras.backends.AlliedVision import VimbaCamera


class Exposure:
    def __init__(self, cam: VimbaCamera):
        self._cam = cam
        self.min, self.max = self._cam.ExposureTime.get_range()
        self.value = self._cam.ExposureTime.get()
        self._units = self._read_units()

    @property
    def units(self) -> str | None:
        """ExposureTime unit from the device, or ``None`` if unavailable."""
        return self._units

    def _read_units(self) -> str | None:
        try:
            unit = self._cam.ExposureTime.get_unit()
        except Exception:
            return None
        if unit is None:
            return None
        text = str(unit).strip()
        return text or None

    def get(self):
        return self._cam.ExposureTime.get()

    def set(self, value: float):
        if value < self.min or value > self.max:
            print(f'Attempted to set exposure to {value} but it is out of range ({self.min}, {self.max})')
            return
        self._cam.ExposureTime.set(value)
        self.value = self.get()

        return self.value
