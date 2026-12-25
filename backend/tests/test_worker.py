"""The real network process and its protocol, with a stand-in for the network itself."""

import json
import sys
import time

import numpy as np
import pytest
from ecg_server import settings
from ecg_server.digitiser import NetworkError, NetworkProcess, NotReady
from ecg_server.parts import read_patterns
from ecg_server.safety import LEADS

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
# Same names as ml/classify, tiny content.
FAKE_CLASSIFIER = {
    "torch.py": "def from_numpy(x): return x\nclass cuda:\n    is_available = staticmethod(lambda: False)",
    "classify/__init__.py": "",
    "classify/data.py": '''
import numpy as np
CLASSES = ["NORM", "MI", "STTC", "CD", "HYP", "AFIB"]
def digitised_to_input(sig):
    return np.zeros((12, 1000), np.float32), np.array([[i < len(sig)] * 1000 for i in range(12)])
''',
    "classify/evaluate.py": "def usable_leads(mask): return mask.sum(-1) >= 125",
    "classify/train.py": '''
import numpy as np
def load_model(name, out): return float(name)
def predict(model, mv, mask): return np.full((1, 6), model)
''',
}
DECISION = {"models": ["0.4", "0.8"], "thresholds": {"photo": {"f1": {
    "NORM": 0.1, "MI": 0.5, "STTC": 0.7, "CD": 0.7, "HYP": 0.7, "AFIB": 0.55}}}}


@pytest.fixture
def start(tmp_path):
    made = []

    def _start(classifier: dict | None = None, digitiser: str = FAKE_DIGITISER):
        (tmp_path / "digitise").mkdir()
        (tmp_path / "digitise/__init__.py").write_text("")
        (tmp_path / "digitise/fast_digitise.py").write_text(digitiser)
        for name, code in (classifier or {}).items():
            (tmp_path / name).parent.mkdir(exist_ok=True)
            (tmp_path / name).write_text(code)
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


@pytest.fixture
def decision(tmp_path, monkeypatch):
    (tmp_path / "decision.json").write_text(json.dumps(DECISION))
    monkeypatch.setattr(settings, "CLASSIFIER_DIR", tmp_path)


def test_classifier(start, decision):
    net = start(FAKE_CLASSIFIER)
    assert net.has_classifier, net.classifier_detail
    r = read_patterns(net, {k: np.zeros(5) for k in LEADS})
    assert r.status == "ok" and "0.4+0.8" in r.version
    assert [(p["code"], p["above_threshold"]) for p in r.patterns] == [
        ("MI", True), ("STTC", False), ("CD", False), ("HYP", False), ("AFIB", True)]  # mean of the models; no NORM
    r = read_patterns(net, {"II": np.zeros(5)})
    assert r.status == "not_enough_leads" and [p["code"] for p in r.patterns] == ["AFIB"]


def test_absent_or_broken_classifier_is_reported(start, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "CLASSIFIER_DIR", tmp_path / "none")  # no decision.json
    net = start(FAKE_CLASSIFIER)
    assert net.state == "ready" and "FileNotFoundError" in net.classifier_detail
    assert read_patterns(net, {}).status == "unavailable"


def test_missing_weights(tmp_path):
    net = NetworkProcess(sys.executable, weights=tmp_path / "none.pth")
    net.start()
    wait(net)
    assert net.state == "failed" and "ECG_DATA_DIR" in net.detail
    with pytest.raises(NotReady):
        net.read_page(page(0))


def test_a_network_that_does_not_load(start):
    assert start(digitiser="raise RuntimeError()").state == "failed"
