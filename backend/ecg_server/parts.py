"""The one place that chooses between the real parts and our stand-ins.

| Part | Real | Until then |
|---|---|---|
| Quality check | `quality` package (ml/quality) | `StubQuality`: obvious checks only |
| Disease patterns | `classify` package (ml/classify) through classifier.py, in the network process | none: status "unavailable" |

`GET /v1/health` tells which one is in use.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

import cv2
import numpy as np

from .safety import LEADS

log = logging.getLogger("ecg_server")


@dataclass(frozen=True)
class QualityResult:
    """Same fields as `quality.QualityResult` in the contract."""
    verdict: str
    reasons: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)


class QualityCheck(Protocol):
    source: str
    detail: str

    def check_photo(self, bgr: np.ndarray) -> QualityResult: ...
    def check_signal(self, signals: dict[str, np.ndarray], fs: int) -> QualityResult: ...


class StubQuality:
    """Obvious checks only: it does not see blur, glare, folds or a cut-off page. Limits are developer drafts."""
    source = "stub"
    detail = "obvious checks only: blur, glare, folds and cut-off pages are not detected"

    MIN_SIDE_PX = 700
    MIN_BRIGHTNESS = 40.0
    MIN_CONTRAST = 8.0
    MAX_GAP = 0.10         # share of a lead where no trace was seen
    MAX_ABS_MV = 10.0      # same limit as the digitiser's own output check
    MIN_PTP_MV = 0.05      # same as ecg_rules FLATLINE_PTP_MV

    def check_photo(self, bgr: np.ndarray) -> QualityResult:
        side = min(bgr.shape[:2])
        small = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (256, 256), interpolation=cv2.INTER_AREA)
        light, contrast = float(small.mean()), float(small.std())
        metrics = {"short_side_px": float(side), "brightness": round(light, 1), "contrast": round(contrast, 1)}
        if contrast < self.MIN_CONTRAST and light >= self.MIN_BRIGHTNESS:
            return QualityResult("reject", ["no_page"], metrics)
        reasons = (["too_dark"] if light < self.MIN_BRIGHTNESS else []) + (["too_small"] if side < self.MIN_SIDE_PX else [])
        return QualityResult("retake" if reasons else "good", reasons, metrics)

    def check_signal(self, signals: dict[str, np.ndarray], fs: int) -> QualityResult:
        read, implausible, worst_gap = 0, False, 0.0
        for name in LEADS:
            x = np.asarray(signals.get(name, []), float)
            ok = np.isfinite(x)
            if not ok.any():
                continue
            read += 1
            gap = 1 - float(ok.mean())
            worst_gap = max(worst_gap, gap)
            implausible |= gap > self.MAX_GAP or np.abs(x[ok]).max() > self.MAX_ABS_MV or np.ptp(x[ok]) < self.MIN_PTP_MV
        reasons = (["leads_missing"] if read < len(LEADS) else []) + (["signal_implausible"] if implausible else [])
        return QualityResult("retake" if reasons else "good", reasons,
                             {"leads_read": float(read), "worst_gap": round(worst_gap, 3)})


class RealQuality:
    source = "ml/quality"
    detail = ""

    def __init__(self, check_photo, check_signal):
        self.check_photo, self.check_signal = check_photo, check_signal


def load_quality() -> QualityCheck:
    try:
        from quality import check_photo, check_signal
    except ImportError as e:
        stub = StubQuality()
        if not (isinstance(e, ModuleNotFoundError) and e.name == "quality"):
            log.error("ml/quality exists but cannot be used (%s); using the stub", e)
            stub.detail = f"ml/quality cannot be used ({e}); {StubQuality.detail}"
        return stub
    return RealQuality(check_photo, check_signal)


@dataclass(frozen=True)
class PatternResult:
    status: str  # "ok" | "unavailable" | "not_enough_leads"
    patterns: list[dict] = field(default_factory=list)
    version: str = ""


def read_patterns(network, signals: dict[str, np.ndarray]) -> PatternResult:
    """Real classifier when the network process has it, "unavailable" otherwise. Raises when it fails."""
    if not network.has_classifier:
        return PatternResult("unavailable")
    r = network.patterns(signals)
    if r["status"] not in ("ok", "not_enough_leads"):
        raise ValueError("unexpected classifier status")
    return PatternResult(r["status"], [dict(p) for p in r["patterns"]], str(r.get("version", "")))
