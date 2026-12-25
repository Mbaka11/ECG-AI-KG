import sys
import types

import numpy as np
from ecg_server.parts import QualityResult, StubQuality, load_quality
from ecg_server.safety import LEADS

from conftest import leads, page_photo


def test_stub_photo_check():
    q = StubQuality()
    good = page_photo()
    assert q.check_photo(good).verdict == "good"
    assert q.check_photo((good * 0.1).astype(np.uint8)).reasons == ["too_dark"]
    assert "too_small" in q.check_photo(good[::4, ::4]).reasons
    assert q.check_photo(np.full((900, 1200, 3), 200, np.uint8)).verdict == "reject"


def test_stub_signal_check():
    q, x = StubQuality(), leads()
    assert q.check_signal(x, 500).verdict == "good"
    assert q.check_signal({k: x[k] for k in LEADS[1:]}, 500).reasons == ["leads_missing"]
    gap = x["V1"].copy()
    gap[:300] = np.nan
    for bad in (np.zeros(1250), np.full(1250, np.nan), x["V1"] * 100, gap):
        r = q.check_signal({**x, "V1": bad}, 500)
        assert r.verdict == "retake" and r.reasons


def test_real_package_replaces_the_stub(monkeypatch):
    monkeypatch.setitem(sys.modules, "quality", None)  # import fails, but not because the package is absent
    assert load_quality().source == "stub"
    fake = types.ModuleType("quality")
    fake.check_photo = lambda bgr: QualityResult("good")
    fake.check_signal = lambda signals, fs: QualityResult("good")
    monkeypatch.setitem(sys.modules, "quality", fake)
    assert load_quality().source == "ml/quality"
    del fake.check_signal
    q = load_quality()
    assert q.source == "stub" and "cannot be used" in q.detail
