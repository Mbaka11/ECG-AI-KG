"""Photo -> answer. Each step may fail on its own; `safety.final_urgency` decides what that means."""

from __future__ import annotations

import logging
import time
import uuid
from importlib.metadata import PackageNotFoundError, version

import numpy as np
from ecg_rules import Urgency, assess

from . import API_VERSION, parts, schemas
from .digitiser import NotReady
from .orientation import read_upright
from .page import find_corners
from .safety import LEADS, final_urgency

log = logging.getLogger("ecg_server")
FS = 500  # the digitiser's output rate
SHORT = 1250  # samples of a 2.5 s lead

try:
    RULES_VERSION = "ecg-rules " + version("ecg-rules")
except PackageNotFoundError:
    RULES_VERSION = "ecg-rules (version unknown)"


class Pipeline:
    def __init__(self, network, quality: parts.QualityCheck | None = None):
        self.network, self.quality = network, quality or parts.load_quality()

    @staticmethod
    def warm_up() -> None:
        """Load NeuroKit2 now (several seconds) rather than on the first photo."""
        assess(np.sin(np.linspace(0, 60, 10 * FS)), FS)

    def run(self, bgr: np.ndarray, corners: np.ndarray | None = None) -> schemas.Analysis:
        """Raises NotReady when the network is not loaded; every other failure gives a grey answer."""
        return _Run(self.network, self.quality).answer(bgr, corners)


class _Run:
    def __init__(self, network, quality):
        self.network, self.quality = network, quality
        self.id = str(uuid.uuid4())
        self.failed: list[str] = []
        self.ms: dict[str, float] = {}

    def step(self, name: str, action):
        """Run one step; an exception is recorded and gives None. Only its type is logged, never the data."""
        t0 = time.perf_counter()
        try:
            return action()
        except NotReady:
            raise
        except Exception as e:  # noqa: BLE001
            self.failed.append(name)
            log.error("analysis %s: step %s failed (%s)", self.id, name, type(e).__name__)
            return None
        finally:
            self.ms[name] = round((time.perf_counter() - t0) * 1000, 1)

    def answer(self, bgr: np.ndarray, corners: np.ndarray | None) -> schemas.Analysis:
        t0 = time.perf_counter()
        photo = self.step("photo_quality", lambda: self.quality.check_photo(bgr))
        quad = reading = signal = rhythm = patterns = None
        hr, findings, reasons = None, [], []

        if photo is not None and photo.verdict != "reject":
            quad = corners if corners is not None else self.step("page", lambda: find_corners(bgr))
            if quad is None:
                reasons.append("no_page")
            else:
                reading = self.step("digitise", lambda: read_upright(self.network, bgr, quad))
                if reading is None:
                    reasons.append("leads_missing")
        if reading is not None:
            quad = reading.corners
            read = {k: unstretch(k, np.asarray(reading.signals[k], float)) for k in LEADS
                    if k in reading.signals and np.isfinite(reading.signals[k]).any()}
            signal = self.step("signal_quality", lambda: self.quality.check_signal(read, FS))
            # From here on, a lead that the check calls unusable was not read: not by the rules, not by the
            # classifier, not in `signals`. The check may still say "good" with 10 or 11 leads.
            read = {k: v for k, v in read.items() if usable(signal, k)}
            if not reading.layout_ok:
                reasons.append("unsupported_layout")
            if len(read) < len(LEADS):
                reasons.append("leads_missing")
            leads = {k: bridge_gaps(v) for k, v in read.items()}
            if "II" in leads:
                rhythm = self.step("rhythm", lambda: assess(leads["II"], FS))
            patterns = self.step("patterns", lambda: _checked(parts.read_patterns(self.network, read)))
        else:
            leads = {}

        if rhythm is not None:
            findings = [{"rule": f.rule, "urgency": f.urgency.name.lower()} for f in rhythm.findings]
            if rhythm.urgency == Urgency.GREY:  # the rules refused the signal: no rate from it either
                reasons.append("signal_implausible")
            elif rhythm.rhythm.hr_bpm is not None:
                hr = round(float(rhythm.rhythm.hr_bpm), 1)

        quality = merge_quality(photo, signal, reasons)
        patterns = patterns or parts.PatternResult("unavailable")
        urgency = final_urgency(
            photo_verdict=photo and _worst(photo.verdict, "retake" if reasons else "good"),
            signal_verdict=signal and signal.verdict,
            rhythm_urgency=rhythm and rhythm.urgency.name.lower(),
            leads_read=leads,
            positive_patterns=[p["code"] for p in patterns.patterns if p["above_threshold"]],
            patterns_status=patterns.status,
            failed_steps=self.failed,
        )
        self.ms["total"] = round((time.perf_counter() - t0) * 1000, 1)
        return schemas.Analysis(
            id=self.id, api_version=API_VERSION, status="done", urgency=urgency, quality=quality,
            rhythm={"heart_rate_bpm": hr, "findings": findings},
            patterns=patterns.patterns, patterns_status=patterns.status,
            signals={"fs": FS, "leads": {k: np.round(v, 3).tolist() for k, v in leads.items()}},
            crop=None if quad is None else {"corners": np.round(np.asarray(quad, float), 1).tolist(),
                                            "method": "auto" if corners is None else "manual"},
            failed_steps=self.failed,
            model_versions={"digitiser": self.network.version, "rules": RULES_VERSION, "classifier": patterns.version},
            timings_ms=self.ms,
        )


def _checked(result: parts.PatternResult) -> parts.PatternResult:
    """Refuse a malformed classifier answer inside the step, where it counts as a failure."""
    return parts.PatternResult(result.status, [schemas.Pattern(**p).model_dump() for p in result.patterns], result.version)


def usable(signal, lead: str) -> bool:
    """`usable_<lead>` from the signal check. No flag (the stub, or a check that failed) means usable; NaN does not."""
    return signal is None or signal.metrics.get(f"usable_{lead}", 1.0) > 0


def unstretch(lead: str, x: np.ndarray) -> np.ndarray:
    """Undo a digitiser artefact: one stray pixel far from a short lead makes upstream take it for a 10 s strip, and it
    comes back as 5000 stretched samples, mostly NaN. Back to its 2.5 s. Same repair as classify.data.digitised_to_input.

    A lead that is mostly filled is a real strip and stays as it is. Lead II is the printed strip: never touched.
    """
    ok = np.flatnonzero(np.isfinite(x))
    if lead == "II" or len(x) <= SHORT + 50 or len(ok) > len(x) / 2:
        return x
    part = max(np.split(ok, np.flatnonzero(np.diff(ok) > FS) + 1), key=len)  # without the stray pixels
    x = x[part[0]:part[-1] + 1]
    return x[np.linspace(0, len(x) - 1, SHORT).round().astype(int)]


def bridge_gaps(x: np.ndarray) -> np.ndarray:
    """Straight line across the samples where the network saw no trace. Zeros there would look like beats."""
    ok = np.isfinite(x)
    return np.interp(np.arange(len(x)), np.flatnonzero(ok), x[ok])


def _worst(*verdicts: str) -> str:
    return max(verdicts, key=("good", "retake", "reject").index)


def merge_quality(photo, signal, extra: list[str]) -> schemas.Quality:
    """One verdict for the app: the worst of the photo check, the signal check and the pipeline's own findings."""
    results = [r for r in (photo, signal) if r is not None]
    verdicts = [r.verdict for r in results] + (["retake"] if extra else [])
    if not results or "no_page" in extra:
        verdicts.append("reject")
    reasons = list(dict.fromkeys([*(c for r in results for c in r.reasons), *extra]))
    metrics = {k: float(v) for r in results for k, v in r.metrics.items() if np.isfinite(v)}
    return schemas.Quality(verdict=_worst(*verdicts), reasons=reasons, metrics=metrics)
