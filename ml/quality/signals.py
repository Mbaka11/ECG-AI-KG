"""Check after the network: do the digitised leads agree with each other?

No ground truth is needed. The page itself repeats information: the 10 s strip and the short leads
show the same heartbeats, and the limb leads are bound by Einthoven's law. The digitiser also places
every trace relative to where that lead is printed on a 3x4 page, so a trace far from 0 mV means that
it was not printed there.
"""

from __future__ import annotations

import numpy as np

from digitise.metrics import COLUMN_OF, plotted_part

from . import thresholds as T
from .result import GOOD, REJECT, RETAKE, QualityResult

LEADS = tuple(COLUMN_OF)
ROW_OF = {k: 3 if k == "II" else i % 3 for i, k in enumerate(LEADS)}  # II is read from the strip
COLUMN_S, STRIP_S, LAG_S = 2.5, 10.0, 0.12
FS = 250  # working rate


def _prepare(raw: np.ndarray, fs: float) -> tuple[np.ndarray, float]:
    """(signal at FS with small holes bridged, share of samples that were read)."""
    x = np.array(raw, dtype=float).ravel()
    x[~np.isfinite(x)] = np.nan
    x = x[: len(plotted_part(x))]
    ok = np.isfinite(x)
    if ok.sum() < 0.2 * fs:
        return np.zeros(0), 0.0
    t = np.arange(int(len(x) * FS / fs)) * fs / FS
    return np.interp(t, np.flatnonzero(ok), x[ok]), float(ok.mean())


def _smooth(x: np.ndarray, seconds: float) -> np.ndarray:
    n = int(seconds * FS) | 1
    return np.convolve(np.pad(x, n // 2, "edge"), np.ones(n) / n, "valid")


def _slope(x: list[int], y: list[float]) -> float:
    """Median slope over all pairs (Theil-Sen), blind to a few absurd values."""
    pairs = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i) if x[i] != x[j]]
    return float(np.median(pairs)) if pairs else 0.0


def _wave(x: np.ndarray) -> np.ndarray:
    """Without baseline wander and pixel noise."""
    x = _smooth(x, 0.012)
    return x - _smooth(x, 0.6)


def _beats(x: np.ndarray) -> np.ndarray:
    """Steepness over time: high at each QRS whatever its shape or sign."""
    return _smooth(np.abs(np.gradient(_wave(x))), 0.04)


def _match(x: np.ndarray, strip: np.ndarray, column: int) -> float:
    """Best correlation of a short lead with the strip in the same 2.5 s, allowing a small shift."""
    a, best = int(column * COLUMN_S * FS), -1.0
    for lag in range(-int(LAG_S * FS), int(LAG_S * FS) + 1, 2):
        i = a + lag
        lo, hi = max(i, 0), min(i + len(x), len(strip))
        u, v = x[lo - i: hi - i], strip[lo:hi]
        if len(u) > FS and u.std() > 0 and v.std() > 0:
            best = max(best, float(np.corrcoef(u, v)[0, 1]))
    return best


def signal_metrics(signals: dict[str, np.ndarray], fs: float) -> dict[str, float]:
    m: dict[str, float] = {}
    sig: dict[str, np.ndarray] = {}
    offsets: dict[str, float] = {}
    for lead in LEADS:
        x, read = _prepare(signals[lead], fs) if lead in signals else (np.zeros(0), 0.0)
        ok = False
        if len(x):
            offsets[lead] = float(np.median(x))
            size = float(np.subtract(*np.percentile(x, [99.5, 0.5])))
            short = abs(len(x) / FS - COLUMN_S) < 0.5
            strip = lead == "II" and len(x) / FS > STRIP_S - 1
            ok = read >= T.MIN_READ and T.MIN_SIZE_MV <= size <= T.MAX_SIZE_MV and (short or strip)
        m[f"usable_{lead}"] = float(ok)
        if ok:
            sig[lead] = x
    m["leads_found"], m["leads_usable"] = float(len(offsets)), float(len(sig))
    m["offset_mv"] = float(np.median(np.abs(list(offsets.values())))) if offsets else float("nan")
    if len(offsets) >= 6:  # mV per printed row; the rows are named in reverse on an upside-down page
        m["row_slope_mv"] = _slope([ROW_OF[k] for k in offsets], list(offsets.values()))
    strip = sig.get("II", np.zeros(0))
    m["strip_found"] = float(len(strip) / FS > STRIP_S - 1)
    if not m["strip_found"]:
        return m

    wave, beats = _wave(strip), _beats(strip)
    short = {k: x for k, x in sig.items() if k != "II"}
    sync = [_match(_beats(x), beats, COLUMN_OF[k]) for k, x in short.items()]
    if sync:
        m["beat_match"] = float(np.median(sync))
    w = {k: _wave(x) for k, x in short.items()}

    def combine(*terms: tuple[float, str]) -> np.ndarray:
        n = min(len(w[k]) for _, k in terms)
        return sum(c * w[k][:n] for c, k in terms)

    laws = []
    if {"I", "III"} <= w.keys():
        laws.append(_match(combine((1, "I"), (1, "III")), wave, 0))      # II = I + III
    if {"aVR", "aVF"} <= w.keys():
        laws.append(_match(combine((1, "aVF"), (-1, "aVR")), wave, 1))   # aVF - aVR = 1.5 II
    if laws:
        m["einthoven"] = max(laws)  # one badly read short lead must not condemn the strip
        m["strip_like_other"] = max(_match(w[k], wave, COLUMN_OF[k]) for k in w)
    return m


def check_signal(signals: dict[str, np.ndarray], fs: int) -> QualityResult:
    """Verdict on the digitised leads (mV). `metrics["usable_<lead>"]` is 0 for a lead to ignore."""
    m = signal_metrics(signals, fs)
    if not m["leads_found"]:
        return QualityResult(REJECT, ["leads_missing"], m)
    reasons = []
    if m.get("row_slope_mv", 0.0) > T.REVERSED_ROWS_MV:
        reasons.append("upside_down")
    elif m["offset_mv"] > T.MAX_OFFSET_MV or _wrong_strip(m):
        reasons.append("unsupported_layout")
    if m["leads_usable"] < T.MIN_LEADS or not m["strip_found"]:
        reasons.append("leads_missing")
    if m.get("beat_match", 1.0) < T.MIN_BEAT_MATCH or m.get("einthoven", 1.0) < T.MIN_EINTHOVEN:
        reasons.append("signal_implausible")
    return QualityResult(RETAKE if reasons else GOOD, reasons, m)


def _wrong_strip(m: dict[str, float]) -> bool:
    """The long strip is a copy of another lead, not lead II."""
    return ("einthoven" in m and m["strip_like_other"] >= T.STRIP_COPY
            and m["strip_like_other"] - m["einthoven"] > T.STRIP_COPY_GAP)
