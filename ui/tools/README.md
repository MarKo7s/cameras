# Viewport tools

Live analysis windows opened from the camera viewport **Tools** group. The viewport owns movable ROIs / crosshairs and feeds cropped `numpy` frames into each tool each refresh tick.

## Shared ideas

- Analysis ROIs are **viewport overlays** (`pyqtgraph.ROI`), not the camera sensor ROI.
- Crops use `cameras.ui.utilities.crop_roi` (row-major `HxW`).
- Tool windows emit `closed` when dismissed; the viewport removes overlays (ROI pose is remembered across open/close).

---

## Power meter

**Module:** `power_meter.py` → `PowerMeterWindow`

For each ROI crop:

- **sum** \(P_\Sigma = \sum_{i,j} I_{ij}\)
- **average** \(P_\mu = \langle I\rangle\)

Displayed value is \(P / d\) with optional divisor \(d\) (calibration / units). Traces vs frame index; tracks running **max**.

---

## BeamWaist meter

**Modules:** GUI `beam_waist.py` · engine `cameras.analysis.beam_waist`

### Model (1/e² Gaussian)

\[
I(x,y) = A\exp\!\left(-2\left[\frac{(x-x_0)^2}{w_x^2}+\frac{(y-y_0)^2}{w_y^2}\right]\right)+B
\]

- \(w_x\), \(w_y\): \(1/e^2\) intensity radii (columns / rows)
- \(w_r = \sqrt{w_x\,w_y}\): equivalent waist (geometric mean); circle radius drawn on the 2D crop
- Intensity at the waist radius: \(I_w = B + A/e^2\) (horizontal line on the 1D cuts)

Fit is **least-squares** on a downsampled crop (`scipy.optimize.curve_fit` when available, otherwise a **numpy** Gauss–Newton/LM solver). Background for the initial guess uses **border pixels** (not a global low percentile) so shrinking the ROI around a real Gaussian does not invent a huge waist. Moments are init-only — not reported as a successful result. Status tag is `gauss` or `gauss-np`.

Optional **pixel pitch** (µm): lengths in the evolution plot and cut labels are scaled; geometry on the image stays in crop pixels.

### GUI behavior

| Control | Role |
|--------|------|
| Enable A/B | Skip fit for that ROI |
| Pause | Freeze pipeline; keep last good display |
| Snapshot | White horizontal reference at current \(w_r\) |
| Reset min | Clear running minimum \(w_r\) |
| Auto | Re-enable Y auto-range on the evolution plot |

Evolution plot: fixed **1000-sample** scrolling window (relative sample index, newest on the right). X does not grow with absolute frame index. Y auto-range uses percentiles and always includes **min** and **snapshot** levels. Manual zoom disables Y follow only.

Failed fits / pause: do not overwrite the last good circle, cuts, or \(w_r\) history sample.

### Headless use

```python
from cameras.analysis import BeamWaistEngine, GaussianFit

eng = BeamWaistEngine(fit=GaussianFit(), pixel_pitch_um=3.45)
r = eng.process(crop_2d)  # r.wx, r.wy, r.wr, r.success, r.reason
```

Regression: `test/test_beam_waist_fit.py` checks nested crops of a synthetic Gaussian recover the same waist.

---

## Cross section

**Module:** `cross_section.py` (if present) — line cuts through movable crosshairs on the main view (orthogonal to the BeamWaist ROI-fit tool).
