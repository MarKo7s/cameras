from typing import Protocol

import numpy as np

class BeamWaistResult:
    wx: float
    wy: float
    wr: float
    x0: float
    y0: float
    amplitude: float
    background: float
    success: bool
    units: str
    reason: str
    def __init__(
        self,
        wx: float,
        wy: float,
        wr: float,
        x0: float,
        y0: float,
        amplitude: float,
        background: float,
        success: bool,
        units: str = ...,
        reason: str = ...,
    ) -> None: ...
    @property
    def intensity_at_waist(self) -> float: ...

class FitModel(Protocol):
    def fit(self, frame: np.ndarray) -> BeamWaistResult: ...

class GaussianFit:
    def fit(self, frame: np.ndarray) -> BeamWaistResult: ...

def x_cut(frame: np.ndarray, y0: float) -> tuple[np.ndarray, np.ndarray]: ...
def y_cut(frame: np.ndarray, x0: float) -> tuple[np.ndarray, np.ndarray]: ...
def gaussian_1d(
    coords: np.ndarray,
    amplitude: float,
    center: float,
    w: float,
    background: float,
) -> np.ndarray: ...
def synthesize_gaussian(
    height: int,
    width: int,
    *,
    wx: float,
    wy: float,
    x0: float,
    y0: float,
    amplitude: float = ...,
    background: float = ...,
    noise_std: float = ...,
    rng: np.random.Generator | None = ...,
) -> np.ndarray: ...

class BeamWaistEngine:
    fit_model: FitModel
    pixel_pitch_um: float | None
    def __init__(
        self,
        fit: FitModel | None = ...,
        pixel_pitch_um: float | None = ...,
    ) -> None: ...
    @property
    def units(self) -> str: ...
    @property
    def length_scale(self) -> float: ...
    def process(self, frame: np.ndarray) -> BeamWaistResult: ...
    def display_wr(self, result: BeamWaistResult) -> float: ...
    def display_waists(self, result: BeamWaistResult) -> tuple[float, float, float]: ...
