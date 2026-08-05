"""Regression tests: nested crops of a true Gaussian recover the same waist."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.beam_waist import BeamWaistEngine, GaussianFit, synthesize_gaussian  # noqa: E402


def _crop_centered(img: np.ndarray, side: int, cx: float, cy: float) -> np.ndarray:
    h, w = img.shape
    half = side // 2
    x0 = int(round(cx)) - half
    y0 = int(round(cy)) - half
    x0 = max(0, min(x0, w - side))
    y0 = max(0, min(y0, h - side))
    return img[y0 : y0 + side, x0 : x0 + side]


def test_nested_crops_same_waist() -> None:
    wx_true, wy_true = 25.0, 15.0
    x0, y0 = 160.0, 120.0
    img = synthesize_gaussian(
        240,
        320,
        wx=wx_true,
        wy=wy_true,
        x0=x0,
        y0=y0,
        amplitude=1200.0,
        background=30.0,
        noise_std=2.0,
        rng=np.random.default_rng(1),
    )
    eng = BeamWaistEngine(fit=GaussianFit())

    sides = [320, int(6 * max(wx_true, wy_true)), int(4 * max(wx_true, wy_true)), int(3.2 * max(wx_true, wy_true))]
    # Full frame uses full image; others are centered crops.
    results = []
    for i, side in enumerate(sides):
        crop = img if i == 0 else _crop_centered(img, side, x0, y0)
        r = eng.process(crop)
        assert r.success, f"fit failed for side={side}: {r.reason}"
        results.append((side, r))
        # Absolute truth check
        assert abs(r.wx - wx_true) < 2.0 or abs(r.wx - wx_true) / wx_true < 0.05, (
            f"side={side} wx={r.wx:.2f} expected {wx_true}"
        )
        assert abs(r.wy - wy_true) < 2.0 or abs(r.wy - wy_true) / wy_true < 0.05, (
            f"side={side} wy={r.wy:.2f} expected {wy_true}"
        )

    # Nested crops agree with each other
    ref = results[0][1]
    for side, r in results[1:]:
        assert abs(r.wx - ref.wx) < 2.0, f"side={side} wx jumped {ref.wx:.2f} -> {r.wx:.2f}"
        assert abs(r.wy - ref.wy) < 2.0, f"side={side} wy jumped {ref.wy:.2f} -> {r.wy:.2f}"


def test_noise_fails() -> None:
    eng = BeamWaistEngine(fit=GaussianFit())
    noise = np.random.default_rng(0).random((80, 80)) * 100.0
    r = eng.process(noise)
    assert not r.success


if __name__ == "__main__":
    test_nested_crops_same_waist()
    test_noise_fails()
    print("test_beam_waist_fit: OK")
