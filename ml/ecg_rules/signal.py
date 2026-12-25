"""R-peak detection and rhythm metrics for a single lead (mV)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import thresholds as T


@dataclass(frozen=True)
class Rhythm:
    fs: float
    peaks: np.ndarray          # sample indices of R peaks
    rr_s: np.ndarray           # RR intervals, seconds
    hr_bpm: float | None       # from median RR (robust)
    rr_cv: float | None        # SD/mean of RR
    rmssd_ratio: float | None  # RMSSD/mean RR
    qrs_ms: float | None       # median QRS width, None if not measurable
    n_detected: int = 0        # beats before false ones were dropped (see drop_flat_beats)


def _clean(sig: np.ndarray, fs: float) -> np.ndarray:
    import neurokit2 as nk
    return nk.ecg_clean(sig, sampling_rate=int(fs), method="neurokit")


def detect_r_peaks(sig: np.ndarray, fs: float) -> tuple[np.ndarray, int]:
    """(R peaks, number of beats before the false ones were dropped)."""
    import neurokit2 as nk
    try:
        clean = _clean(sig, fs)
        _, info = nk.ecg_peaks(clean, sampling_rate=int(fs), method="neurokit")
        peaks = np.asarray(info["ECG_R_Peaks"], dtype=int)
        return drop_flat_beats(clean, peaks, fs), len(peaks)
    except Exception:
        return np.array([], dtype=int), 0


def drop_flat_beats(clean: np.ndarray, peaks: np.ndarray, fs: float) -> np.ndarray:
    """Remove detected "beats" that are far too flat to be one.

    NeuroKit's threshold follows the mean slope of the surrounding 0.75 s. In a longer pause, or at
    the end of the strip, no QRS is in that window: the threshold falls to the noise level and a
    ripple of the baseline becomes a beat. Each beat is compared with the steep beats of the same
    strip (upper quartile, so several false beats do not move the reference).
    Only the slope counts, never the timing: an early beat is not suspicious in itself.
    """
    if len(peaks) < 3:
        return peaks
    n = max(int(round(0.1 * fs)), 1)
    slope = np.convolve(np.abs(np.gradient(clean)), np.ones(n) / n, mode="same")
    steep = np.array([slope[max(p - n, 0): p + n + 1].max() for p in peaks])
    return peaks[steep >= T.FLAT_BEAT_FRACTION * np.quantile(steep, 0.75)]


def estimate_qrs_ms(sig: np.ndarray, fs: float, peaks: np.ndarray) -> float | None:
    """Median width of the main R deflection at QRS_AMP_FRACTION of its height.

    Crude and NOT calibrated against annotated QRS durations (see README): it measures the
    width of the dominant deflection around each R peak after removing the local median.
    Returns None when fewer than 2 beats are measurable or the value is implausible.
    """
    if len(peaks) < 3:
        return None
    half = int(0.25 * fs)
    widths = []
    for r in peaks[1:-1]:
        seg = sig[max(r - half, 0): r + half]
        k = min(int(r), half)
        a = np.abs(seg - np.median(seg))
        thr = T.QRS_AMP_FRACTION * a[max(k - 3, 0): k + 4].max()
        if thr <= 0:
            continue
        i = k
        while i > 0 and a[i - 1] > thr:
            i -= 1
        j = k
        while j < len(a) - 1 and a[j + 1] > thr:
            j += 1
        widths.append((j - i + 1) / fs * 1000.0)
    if len(widths) < 2:
        return None
    q = float(np.median(widths))
    lo, hi = T.QRS_PLAUSIBLE_MS
    return q if lo <= q <= hi else None


def analyse(sig_mv, fs: float, with_qrs: bool = True) -> Rhythm:
    sig = np.asarray(sig_mv, dtype=float)
    ok = len(sig) > 0 and np.all(np.isfinite(sig)) and np.ptp(sig) > 0
    peaks, found = detect_r_peaks(sig, fs) if ok else (np.array([], dtype=int), 0)
    rr = np.diff(peaks) / fs
    if len(rr) == 0:
        return Rhythm(fs, peaks, rr, None, None, None, None, found)
    mean = float(np.mean(rr))
    hr = 60.0 / float(np.median(rr))
    cv = float(np.std(rr) / mean)
    rmssd = float(np.sqrt(np.mean(np.diff(rr) ** 2))) / mean if len(rr) > 1 else None
    qrs = estimate_qrs_ms(sig, fs, peaks) if with_qrs else None
    return Rhythm(fs, peaks, rr, hr, cv, rmssd, qrs, found)
