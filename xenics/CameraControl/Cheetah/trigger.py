"""Cheetah trigger control (sysmode + TriggerMode + grabber soft CC1)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .commands import CAM, CC1, EXTERNAL, FREE_RUN

if TYPE_CHECKING:
    from ...Cheetah import CheetahCamera


class Trigger:
    def __init__(self, cam: CheetahCamera):
        self._cam = cam
        self._commands = cam.commands
        self._simplified_trigger_modes = ["freeRun", "software", "external"]
        self._external_sources = ["CC1", "CAM"]
        self.source = "CC1"
        self.mode = "freeRun"

    def freeRun(self) -> None:
        """Set camera to free-run (sysmode FREE_RUN)."""
        self._commands.setsysmode(FREE_RUN)
        newsysmode = self._commands.getsysmode()
        if newsysmode == FREE_RUN:
            self.mode = "freeRun"
            print("Cheetah is in freeRun")
        else:
            print("It did not work - Sysmode Register is", newsysmode)

    def externalTrigger(self) -> None:
        """Set camera to external trigger (sysmode EXTERNAL)."""
        self._commands.setsysmode(EXTERNAL)
        newsysmode = self._commands.getsysmode()
        if newsysmode == EXTERNAL:
            self.mode = "external"
            print("Cheetah is controlled by external trigger")
        else:
            print("It did not work - Sysmode Register is", newsysmode)

    def set_external_trigger_source(self, mode: str = "CC1") -> None:
        """
        Route external trigger.

        ``CC1`` — Camera Link via frame grabber
        ``CAM`` — SMA / back of the camera
        """
        if mode == "CC1":
            self._commands.setTriggerMode(CC1)
            self.source = "CC1"
        elif mode == "CAM":
            self._commands.setTriggerMode(CAM)
            self.source = "CAM"
        else:
            print("only CC1 and CAM modes allowed")

    def softwareTrigger(self) -> None:
        """Prepare software trigger path: external + CC1 (grabber softTriggerCC1)."""
        self.set_external_trigger_source("CC1")
        self.externalTrigger()
        self.mode = "software"

    def get_mode(self) -> str:
        """Return last simplified mode (``freeRun`` / ``software`` / ``external``)."""
        return self.mode

    def trigger_frame(self, board: int | None = None):
        """Fire one software trigger via Euresys softTriggerCC1."""
        brd = self._cam.board1 if board is None else board
        return self._cam.swTrigger(brd)
