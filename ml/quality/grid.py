"""Read the printed ECG grid as a ruler: how far do its lines stray from a flat sheet?

On a flat sheet seen by a camera, grid lines stay straight and evenly spaced once perspective is
removed. The local phase of the grid (lock-in detection at the grid period) gives the position of the
lines everywhere, without tracing them one by one. What is left after fitting a flat sheet is the
bending of the paper: folds, curl, or a wrong crop.
"""

from __future__ import annotations

import cv2
import numpy as np


def line_period(lines: np.ndarray, lo: int, hi: int) -> tuple[float, float]:
    """Spacing of the main vertical lines (pixels) and its strength (0-1).

    The spacing must repeat (peak of the autocorrelation) and carry energy at its own frequency. The
    second condition discards false spacings made of a few 1 mm lines, or of two 5 mm squares.
    """
    n, pad = 256, 2048
    starts = range(0, lines.shape[1] - n + 1, n // 2)
    power = np.zeros(pad // 2 + 1)
    for x in starts:
        t = lines[::2, x:x + n]
        p = (np.abs(np.fft.rfft(t - t.mean(1, keepdims=True), pad, axis=1)) ** 2).sum(0)
        power += p / (p.sum() + 1e-9) / len(starts)
    acc = np.fft.irfft(power)[:n]
    acc = acc * n / (n - np.arange(n)) / (acc[0] + 1e-12)
    peaks = [i for i in range(lo, hi) if acc[i] > 0 and acc[i] >= acc[i - 1] and acc[i] > acc[i + 1]]
    if not peaks:
        return 0.0, 0.0
    top = max(acc[i] for i in peaks)
    i = max((i for i in peaks if acc[i] >= 0.5 * top), key=lambda i: power[round(pad / i)])
    a, b, c = acc[i - 1:i + 2]
    return i + 0.5 * (a - c) / (a - 2 * b + c - 1e-12), float(acc[i])


def line_shift(lines: np.ndarray, period: float) -> tuple[np.ndarray, float]:
    """Distance of the vertical lines from a flat sheet (fraction of the image width, coarse map) and
    regularity (0-1): do lines two periods apart agree? Low when `period` is not a real grid."""
    h, w = lines.shape
    x = np.arange(w)
    s, step = 0.75 * period, max(4, int(period / 3))

    def low(a: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur((lines * a).astype(np.float32), (0, 0), s)[step // 2::step, step // 2::step]

    z = low(np.cos(2 * np.pi * x / period)) - 1j * low(np.sin(2 * np.pi * x / period))
    far = max(1, round(2 * period / step))
    regular = [abs(np.vdot(a, b)) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)
               for a, b in ((z[:, :-far], z[:, far:]), (z[:-far], z[far:]))]
    phase = np.unwrap(np.angle(z), axis=1)
    mid = phase[:, phase.shape[1] // 2]
    phase += (np.unwrap(mid) - mid)[:, None]
    shift = -phase / (2 * np.pi) * period / w

    m = 3  # the filter is biased at the very edge
    shift = shift[m:-m, m:-m]
    v, u = np.mgrid[:shift.shape[0], :shift.shape[1]].astype(float)
    u, v = u / u.max() - 0.5, v / v.max() - 0.5
    flat = np.stack([np.ones_like(u), u, v, u * u, u * v], -1).reshape(-1, 5)  # leftover perspective
    b, wt = shift.ravel(), np.ones(shift.size)
    for _ in range(6):  # robust fit: ink and phase jumps are outliers
        k = np.linalg.lstsq(flat * wt[:, None], b * wt, rcond=None)[0]
        r = b - flat @ k
        wt = 1 / np.maximum(1, np.abs(r) / (3 * np.median(np.abs(r)) + 1e-9))
    return r.reshape(shift.shape), float(min(regular))


def measure(ink: np.ndarray) -> dict[str, float]:
    """Grid metrics of a rectified page. `ink`: darkness relative to the paper, width about 1100 px."""
    out: dict[str, float] = {}
    soft = cv2.GaussianBlur(np.minimum(ink, 0.25), (0, 0), 1.2)  # the 1 mm lines vanish, 5 mm stay
    lines = soft - cv2.GaussianBlur(soft, (0, 0), 8)
    bend, periods, regular = [], [], []
    for img in (lines, lines.T):
        period, _ = line_period(np.ascontiguousarray(img), 8, 70)
        periods.append(period)
        if period:
            shift, reg = line_shift(img, period)
            regular.append(reg)
            bend.append(float(np.percentile(np.abs(shift), 75)) * 100 * img.shape[1] / ink.shape[1])
    found = len(bend) == 2
    out["grid_regularity"] = min(regular) if found else 0.0
    out["bend_pct"] = max(bend) if found else float("nan")
    out["cell_aspect"] = float(max(periods) / min(periods)) if found else float("nan")
    return out
