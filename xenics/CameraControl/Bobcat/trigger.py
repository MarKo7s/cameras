"""Bobcat trigger control (triggermode register + Command software fire)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .commands import (
    SOFTWARE_TRIGGER_COMMAND,
    TRIGGERMODE_EXTERNAL,
    TRIGGERMODE_EXTERNAL_SMA,
    TRIGGERMODE_INTERNAL,
)

if TYPE_CHECKING:
    from ...BobCat import BobcatCamera


class Trigger:
    def __init__(self, cam: BobcatCamera):
        self._cam = cam
        self._commands = cam.commands
        self._simplified_trigger_modes = ["freeRun", "software", "external"]

    def freeRun(self) -> None:
        """Internal / free-run triggermode preset."""
        self._commands.settriggermode(TRIGGERMODE_INTERNAL)

    def externalTrigger(self) -> None:
        """External triggermode preset (Camera Link)."""
        self._commands.settriggermode(TRIGGERMODE_EXTERNAL)

    def set_external_trigger_source(self, mode: str = "CC1") -> None:
        """
        ``CC1`` → External triggermode
        ``CAM`` / ``SMA`` → External SMA triggermode
        """
        if mode in ("CC1", "External"):
            self._commands.settriggermode(TRIGGERMODE_EXTERNAL)
        elif mode in ("CAM", "SMA", "External SMA"):
            self._commands.settriggermode(TRIGGERMODE_EXTERNAL_SMA)
        else:
            print("only CC1/CAM (or External/External SMA) modes allowed")

    def softwareTrigger(self) -> None:
        """No mode switch required; fire via ``trigger_frame``."""

    def trigger_frame(self):
        """Fire software trigger via Command register."""
        return self._commands.setCommand(SOFTWARE_TRIGGER_COMMAND)
