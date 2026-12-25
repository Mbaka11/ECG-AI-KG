"""The real network process and its protocol, with a stand-in for the network itself."""

import sys
import time

import numpy as np
import pytest
from ecg_server import settings
from ecg_server.digitiser import NetworkError, NetworkProcess, NotReady
from ecg_server.parts import read_patterns

FAKE_DIGITISER = '''
import os, time
import numpy as np
print("a library that talks on stdout")
class Digitiser:
    def __call__(self, rgb):
        print("again")
        if rgb[0, 0, 0] == 1: raise ValueError("secret detail")
        if rgb[0, 0, 0] == 2: os._exit(3)
        if rgb[0, 0, 0] == 3: time.sleep(60)
        return {"II": np.array([float(rgb[0, 0, 0]), np.nan])}, np.ones(rgb.shape[:2], np.uint8), rgb
'''
FAKE_CLASSIFIER = '''
def classify_signals(signals, fs):
    return {"status": "ok", "version": "t1", "patterns": [
        {"code": "MI", "probability": float(signals["II"][0]), "above_threshold": fs == 500}]}
'''


@pytest.fixture
def start(tmp_path):
    made = []

    def _start(classifier: str | None = None, digitiser: str = FAKE_DIGITISER):
        (tmp_path / "digitise").mkdir()
        (tmp_path / "digitise/__init__.py").write_text("")
        (tmp_path / "digitise/fast_digitise.py").write_text(digitiser)
        if classifier:
            (tmp_path / "classify.py").write_text(classifier)
        net = NetworkProcess(sys.executable, (str(tmp_path),), weights=None)
        made.append(net)
        net.start()
        wait(net)
        return net

    yield _start
    for n in made:
        n.stop()


def wait(net):
    end = time.time() + 60
    while net.state == "loading" and time.time() < end:
        time.sleep(0.05)


def page(value: int) -> np.ndarray:
    im = np.zeros((20, 30, 3), np.uint8)
    im[:, :, 2] = value  # red: must reach the network as the first channel
    return im


def test_round_trip(start):
    net = start()
    assert net.state == "ready", net.detail
    r = net.read_page(page(77))
    assert r.signals["II"][0] == 77 and np.isnan(r.signals["II"][1]) and r.mask.shape == (10, 15)


def test_a_failure_on_one_page_does_not_stop_the_process(start):
    net = start()
    with pytest.raises(NetworkError) as e:
        net.read_page(page(1))
    assert "secret" not in str(e.value)
    assert net.read_page(page(50)).signals["II"][0] == 50


def test_a_dead_process_is_restarted(start):
    net = start()
    with pytest.raises(NetworkError):
        net.read_page(page(2))
    wait(net)
    assert net.read_page(page(50)).signals["II"][0] == 50


def test_a_stuck_process_is_stopped(start, monkeypatch):
    net = start()
    monkeypatch.setattr(settings, "CALL_TIMEOUT_S", 0.5)
    t0 = time.time()
    with pytest.raises(NetworkError):
        net.read_page(page(3))
    assert time.time() - t0 < 10


def test_classifier_is_used_when_present(start):
    net = start(FAKE_CLASSIFIER)
    r = read_patterns(net, {"II": np.array([0.5])}, 500)
    assert r.status == "ok" and r.version == "t1"
    assert r.patterns == [{"code": "MI", "probability": 0.5, "above_threshold": True}]


def test_absent_or_broken_classifier_is_reported(start):
    net = start("raise ImportError('needs something')")
    assert net.state == "ready" and "cannot be used" in net.classifier_detail
    assert read_patterns(net, {}, 500).status == "unavailable"


def test_missing_weights(tmp_path):
    net = NetworkProcess(sys.executable, weights=tmp_path / "none.pth")
    net.start()
    wait(net)
    assert net.state == "failed" and "ECG_DATA_DIR" in net.detail
    with pytest.raises(NotReady):
        net.read_page(page(0))


def test_a_network_that_does_not_load(start):
    assert start(digitiser="raise RuntimeError()").state == "failed"
