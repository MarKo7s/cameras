"""Headless 2D beam-waist fit and cross-section helpers (no Qt)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

_FIT_MAX_SIDE = 80
_R2_MIN = 0.2
_E2 = float(np.e**2)  # intensity drops to A/e^2 at the 1/e^2 radius


def _get_curve_fit():
    """Lazy scipy import so a missing install does not kill the module."""
    try:
        from scipy.optimize import curve_fit

        return curve_fit
    except ImportError:
        return None


@dataclass(frozen=True)
class BeamWaistResult:
    """1/e^2 radii and center from a 2D beam fit (pixels)."""

    wx: float
    wy: float
    wr: float
    x0: float
    y0: float
    amplitude: float
    background: float
    success: bool
    units: str = "px"
    reason: str = ""

    @property
    def intensity_at_waist(self) -> float:
        """I = B + A/e^2 — level that defines the 1/e^2 radius."""
        return self.background + self.amplitude / _E2


class FitModel(Protocol):
    def fit(self, frame: np.ndarray) -> BeamWaistResult: ...


def _failed(reason: str) -> BeamWaistResult:
    return BeamWaistResult(
        wx=float("nan"),
        wy=float("nan"),
        wr=float("nan"),
        x0=float("nan"),
        y0=float("nan"),
        amplitude=float("nan"),
        background=float("nan"),
        success=False,
        units="px",
        reason=reason,
    )


def _ok(
    wx: float,
    wy: float,
    x0: float,
    y0: float,
    amplitude: float,
    background: float,
    reason: str,
) -> BeamWaistResult:
    wx, wy = abs(float(wx)), abs(float(wy))
    return BeamWaistResult(
        wx=wx,
        wy=wy,
        wr=float(np.sqrt(wx * wy)),
        x0=float(x0),
        y0=float(y0),
        amplitude=float(amplitude),
        background=float(background),
        success=True,
        units="px",
        reason=reason,
    )


def _as_mono(frame: np.ndarray) -> np.ndarray | None:
    if frame is None or getattr(frame, "size", 0) == 0:
        return None
    img = np.asarray(frame)
    if img.ndim == 3:
        img = img.mean(axis=2) if img.shape[-1] in (3, 4) else img[..., 0]
    if img.ndim != 2:
        return None
    return img.astype(np.float64, copy=False)


def _gaussian_2d(
    coords: np.ndarray,
    amplitude: float,
    x0: float,
    y0: float,
    wx: float,
    wy: float,
    background: float,
) -> np.ndarray:
    x = coords[:, 0]
    y = coords[:, 1]
    wx = max(abs(wx), 1e-9)
    wy = max(abs(wy), 1e-9)
    return (
        amplitude * np.exp(-2.0 * ((x - x0) ** 2 / wx**2 + (y - y0) ** 2 / wy**2))
        + background
    )


def _border_background(img: np.ndarray, border: int = 2) -> float:
    """Background from edge pixels so a tight beam crop is not biased high."""
    h, w = img.shape
    b = max(1, min(border, h // 4, w // 4))
    if h < 2 * b + 1 or w < 2 * b + 1:
        return float(np.percentile(img, 5))
    edge = np.concatenate(
        [
            img[:b, :].ravel(),
            img[-b:, :].ravel(),
            img[b:-b, :b].ravel(),
            img[b:-b, -b:].ravel(),
        ]
    )
    return float(np.median(edge))


def _moment_guess(img: np.ndarray) -> tuple[float, float, float, float, float, float]:
    """Init only — not used as a reported success result (crop-size biased)."""
    background = _border_background(img)
    peak = np.clip(img - background, 0.0, None)
    total = float(peak.sum())
    h, w = img.shape
    if total <= 0.0:
        return float(img.max() - background), w * 0.5, h * 0.5, w * 0.2, h * 0.2, background

    yy, xx = np.indices(img.shape, dtype=np.float64)
    x0 = float((peak * xx).sum() / total)
    y0 = float((peak * yy).sum() / total)
    var_x = float((peak * (xx - x0) ** 2).sum() / total)
    var_y = float((peak * (yy - y0) ** 2).sum() / total)
    wx = 2.0 * max(np.sqrt(max(var_x, 1e-6)), 0.5)
    wy = 2.0 * max(np.sqrt(max(var_y, 1e-6)), 0.5)
    return float(peak.max()), x0, y0, wx, wy, background


def _downsample(img: np.ndarray) -> tuple[np.ndarray, float, float]:
    h, w = img.shape
    step = max(1, int(np.ceil(max(h, w) / _FIT_MAX_SIDE)))
    if step == 1:
        return img, 1.0, 1.0
    return img[::step, ::step], float(step), float(step)


def _fit_gaussian_numpy(
    coords: np.ndarray,
    z: np.ndarray,
    p0: list[float],
    lower: list[float],
    upper: list[float],
    max_iter: int = 40,
) -> np.ndarray | None:
    """Bounded Gauss–Newton / LM — numpy-only fallback when scipy is missing."""
    p = np.asarray(p0, dtype=np.float64)
    lo = np.asarray(lower, dtype=np.float64)
    hi = np.asarray(upper, dtype=np.float64)
    lam = 1e-2
    x = coords[:, 0]
    y = coords[:, 1]

    def residual(pp: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        A, x0, y0, wx, wy, B = pp
        wx = max(abs(float(wx)), 1e-9)
        wy = max(abs(float(wy)), 1e-9)
        dx = x - x0
        dy = y - y0
        g = np.exp(-2.0 * (dx * dx / (wx * wx) + dy * dy / (wy * wy)))
        model = A * g + B
        resid = z - model
        dA = g
        dB = np.ones_like(z)
        dx0 = A * g * (4.0 * dx / (wx * wx))
        dy0 = A * g * (4.0 * dy / (wy * wy))
        dwx = A * g * (4.0 * dx * dx / (wx**3))
        dwy = A * g * (4.0 * dy * dy / (wy**3))
        J = np.column_stack((dA, dx0, dy0, dwx, dwy, dB))
        return resid, J, float(np.dot(resid, resid))

    try:
        resid, J, cost = residual(p)
    except Exception:
        return None

    for _ in range(max_iter):
        JTJ = J.T @ J
        JTr = J.T @ resid
        stepped = False
        delta = np.zeros(6)
        for _attempt in range(10):
            try:
                delta = np.linalg.solve(JTJ + lam * np.eye(6), JTr)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            p_new = np.clip(p + delta, lo, hi)
            try:
                resid_n, J_n, cost_n = residual(p_new)
            except Exception:
                lam *= 10.0
                continue
            if cost_n < cost:
                p, resid, J, cost = p_new, resid_n, J_n, cost_n
                lam = max(lam * 0.3, 1e-8)
                stepped = True
                break
            lam *= 10.0
        if not stepped:
            break
        if float(np.linalg.norm(delta)) < 1e-6 * (1.0 + float(np.linalg.norm(p))):
            break

    return p


class GaussianFit:
    """2D Gaussian LSQ (1/e^2). Uses scipy if available, else numpy LM."""

    def fit(self, frame: np.ndarray) -> BeamWaistResult:
        img = _as_mono(frame)
        if img is None:
            return _failed("empty")
        if min(img.shape) < 5 or img.size < 25:
            return _failed("too small")
        if not np.isfinite(img).all():
            return _failed("non-finite")

        span = float(img.max() - img.min())
        if span <= 1e-12:
            return _failed("flat")

        small, sx, sy = _downsample(img)
        amp0, x0, y0, wx0, wy0, bg0 = _moment_guess(small)
        if amp0 < 0.05 * span:
            return _failed("no peak")

        h, w = small.shape
        yy, xx = np.indices((h, w), dtype=np.float64)
        coords = np.column_stack((xx.ravel(), yy.ravel()))
        z = small.ravel()

        lower = [0.0, -0.5 * w, -0.5 * h, 0.5, 0.5, float(np.min(small)) - span]
        upper = [
            max(span * 3.0, amp0 * 3.0, 1.0),
            w + 0.5 * w,
            h + 0.5 * h,
            max(3.0 * w, 2.0),
            max(3.0 * h, 2.0),
            float(np.max(small)) + span,
        ]
        if any(lo >= hi for lo, hi in zip(lower, upper)):
            return _failed("bad bounds")

        p0 = [
            float(np.clip(amp0, lower[0] + 1e-9, upper[0])),
            float(np.clip(x0, lower[1], upper[1])),
            float(np.clip(y0, lower[2], upper[2])),
            float(np.clip(wx0, lower[3], upper[3])),
            float(np.clip(wy0, lower[4], upper[4])),
            float(np.clip(bg0, lower[5], upper[5])),
        ]

        curve_fit = _get_curve_fit()
        popt: np.ndarray | None = None
        tag = "gauss"

        if curve_fit is not None:
            try:
                popt, _ = curve_fit(
                    _gaussian_2d,
                    coords,
                    z,
                    p0=p0,
                    bounds=(lower, upper),
                    maxfev=2000,
                )
                tag = "gauss"
            except Exception:
                popt = None

        if popt is None:
            popt = _fit_gaussian_numpy(coords, z, p0, lower, upper)
            tag = "gauss-np"
            if popt is None:
                return _failed("lsq fail")

        amp, x0_s, y0_s, wx_s, wy_s, bg = (float(v) for v in popt)
        wx_s, wy_s = abs(wx_s), abs(wy_s)
        if wx_s < 0.5 or wy_s < 0.5 or amp < 0.05 * span:
            return _failed("weak fit")

        model = _gaussian_2d(coords, amp, x0_s, y0_s, wx_s, wy_s, bg)
        ss_res = float(np.sum((z - model) ** 2))
        ss_tot = float(np.sum((z - z.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0.0 else 0.0
        if r2 < _R2_MIN:
            return _failed(f"r2={r2:.2f}")

        return _ok(wx_s * sx, wy_s * sy, x0_s * sx, y0_s * sy, amp, bg, tag)


def x_cut(frame: np.ndarray, y0: float) -> tuple[np.ndarray, np.ndarray]:
    img = _as_mono(frame)
    if img is None:
        empty = np.asarray([], dtype=np.float64)
        return empty, empty
    h, w = img.shape
    y0 = float(np.clip(y0, 0.0, h - 1.0))
    y0_i = int(np.floor(y0))
    t = y0 - y0_i
    profile = (1.0 - t) * img[y0_i] + t * img[min(y0_i + 1, h - 1)]
    return np.arange(w, dtype=np.float64), profile


def y_cut(frame: np.ndarray, x0: float) -> tuple[np.ndarray, np.ndarray]:
    img = _as_mono(frame)
    if img is None:
        empty = np.asarray([], dtype=np.float64)
        return empty, empty
    h, w = img.shape
    x0 = float(np.clip(x0, 0.0, w - 1.0))
    x0_i = int(np.floor(x0))
    t = x0 - x0_i
    profile = (1.0 - t) * img[:, x0_i] + t * img[:, min(x0_i + 1, w - 1)]
    return np.arange(h, dtype=np.float64), profile


def gaussian_1d(
    coords: np.ndarray,
    amplitude: float,
    center: float,
    w: float,
    background: float,
) -> np.ndarray:
    w = max(abs(w), 1e-9)
    return amplitude * np.exp(-2.0 * (coords - center) ** 2 / w**2) + background


def synthesize_gaussian(
    height: int,
    width: int,
    *,
    wx: float,
    wy: float,
    x0: float,
    y0: float,
    amplitude: float = 1000.0,
    background: float = 20.0,
    noise_std: float = 0.0,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Synthetic 1/e^2 Gaussian frame (float64) for tests."""
    yy, xx = np.indices((height, width), dtype=np.float64)
    img = (
        amplitude * np.exp(-2.0 * ((xx - x0) ** 2 / wx**2 + (yy - y0) ** 2 / wy**2))
        + background
    )
    if noise_std > 0.0:
        gen = rng if rng is not None else np.random.default_rng(0)
        img = img + gen.normal(0.0, noise_std, size=img.shape)
    return img


class BeamWaistEngine:
    def __init__(
        self,
        fit: FitModel | None = None,
        pixel_pitch_um: float | None = None,
    ) -> None:
        self.fit_model: FitModel = fit if fit is not None else GaussianFit()
        self.pixel_pitch_um = pixel_pitch_um

    @property
    def units(self) -> str:
        pitch = self.pixel_pitch_um
        return "um" if pitch is not None and pitch > 0.0 else "px"

    @property
    def length_scale(self) -> float:
        pitch = self.pixel_pitch_um
        return float(pitch) if pitch is not None and pitch > 0.0 else 1.0

    def process(self, frame: np.ndarray) -> BeamWaistResult:
        try:
            return self.fit_model.fit(frame)
        except Exception as exc:
            return _failed(f"error:{type(exc).__name__}")

    def display_wr(self, result: BeamWaistResult) -> float:
        return result.wr * self.length_scale

    def display_waists(self, result: BeamWaistResult) -> tuple[float, float, float]:
        s = self.length_scale
        return result.wx * s, result.wy * s, result.wr * s
