from dataclasses import dataclass

@dataclass(frozen=True)
class FrameStats:
    fps: float
    last_frame_index: int
