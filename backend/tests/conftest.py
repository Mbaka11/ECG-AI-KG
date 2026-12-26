"""Shared fakes. No GPU, weights or data needed; signals are simulated with NeuroKit2."""

from __future__ import annotations

import io
import threading

import cv2
import neurokit2 as nk
import numpy as np
import pytest
from ecg_server.digitiser import NotReady, Reading
from ecg_server.parts import QualityResult
from ecg_server.safety import LEADS
from PIL import Image

FS = 500


def ecg(hr: float, seconds: float = 10.0) -> np.ndarray:
    return nk.ecg_simulate(duration=int(np.ceil(seconds)), sampling_rate=FS, heart_rate=hr, noise=0, random_state=1,
                           heart_rate_std=0)[: int(seconds * FS)]


def page_mask(upside_down: bool = False) -> np.ndarray:
    """Class mask of a 3x4 page with a lead II rhythm strip, laid out like the real output."""
    m = np.zeros((850, 1100), np.uint8)
    grid = [["I", "aVR", "V1", "V4"], [None, "aVL", "V2", "V5"], ["III", "aVF", "V3", "V6"]]
    for r, row in enumerate(grid):
        for c, name in enumerate(row):
            if name:
                y, x = int(850 * (0.42 + 0.165 * r)), int(1100 * (0.06 + 0.22 * c))
                m[y - 4:y + 4, x:x + 210] = LEADS.index(name) + 1
    m[761:769, 70:950] = LEADS.index("II") + 1
    return m[::-1, ::-1].copy() if upside_down else m


def leads(hr: float = 75, only: tuple[str, ...] = LEADS) -> dict[str, np.ndarray]:
    return {k: ecg(hr) if k == "II" else ecg(hr, 2.5) for k in only}


class FakeNetwork:
    """Stands in for NetworkProcess. `answers`: what each call to read_page returns (the last one repeats)."""
    version, source, device, detail, gpu_mb, classifier_detail = "fake", "real", "cpu", "", 0.0, "not installed"

    def __init__(self, *answers, patterns=None, state="ready"):
        self.answers = list(answers) or [Reading(leads(), page_mask())]
        self.state, self._patterns, self.calls = state, patterns, 0
        self.has_classifier = patterns is not None
        self.gate = threading.Event()
        self.gate.set()
        self.entered = threading.Event()

    def start(self): ...
    def stop(self): ...

    def read_page(self, bgr):
        if self.state != "ready":
            raise NotReady("loading")
        self.entered.set()
        self.gate.wait(10)
        a = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        if isinstance(a, Exception):
            raise a
        return a

    def patterns(self, signals):
        self.sent = signals
        if isinstance(self._patterns, Exception):
            raise self._patterns
        return self._patterns


class FixedQuality:
    source, detail = "test", ""

    def __init__(self, photo="good", signal="good", unusable=()):
        self.photo, self.signal, self.unusable, self.checked = photo, signal, unusable, []

    @staticmethod
    def _give(v):
        if isinstance(v, Exception):
            raise v
        return QualityResult(v, [] if v == "good" else ["blurry"], {})

    def check_photo(self, bgr):
        return self._give(self.photo)

    def check_signal(self, signals, fs):
        self.checked.append(signals)
        r = self._give(self.signal)
        r.metrics.update({f"usable_{k}": float(k not in self.unusable) for k in LEADS} if self.unusable else {})
        return r


def page_photo() -> np.ndarray:
    """A gridded sheet on a dark table, 1600x1200."""
    im = np.full((1200, 1600, 3), 45, np.uint8)
    cv2.rectangle(im, (150, 120), (1450, 1080), (250, 250, 250), -1)
    for x in range(210, 1391, 10):
        cv2.line(im, (x, 180), (x, 1020), (150, 150, 235), 1)
    for y in range(180, 1021, 10):
        cv2.line(im, (210, y), (1390, y), (150, 150, 235), 1)
    return im


def encode(bgr: np.ndarray, fmt: str = "JPEG", **kw) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(bgr[:, :, ::-1]).save(buf, fmt, **kw)
    return buf.getvalue()


@pytest.fixture
def photo() -> bytes:
    return encode(page_photo())

