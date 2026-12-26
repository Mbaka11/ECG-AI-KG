"""The HTTP contract, with a fake network."""

import json
import logging
import threading

import numpy as np
import pytest
from ecg_server import settings
from ecg_server.app import create_app
from ecg_server.digitiser import NetworkError, Reading
from ecg_server.safety import LEADS
from fastapi.testclient import TestClient

from conftest import FakeNetwork, FixedQuality, encode, leads, page_mask

URL = "/v1/analyses"


def client(network=None, quality=None) -> TestClient:
    return TestClient(create_app(network or FakeNetwork(), quality or FixedQuality()), base_url="http://127.0.0.1")


def post(c, photo, **data):
    return c.post(URL, files={"photo": ("name.jpg", photo, "image/jpeg")}, data=data)


def reading(hr=75, only=LEADS, mask=None):
    return Reading(leads(hr, only), page_mask() if mask is None else mask)


def urgency(photo, network=None, quality=None):
    r = post(client(network, quality), photo)
    assert r.status_code == 200, r.text
    return r.json()


def test_answer_has_exactly_the_fields_of_the_contract(photo):
    a = urgency(photo)
    assert set(a) == {"id", "api_version", "status", "urgency", "quality", "rhythm", "patterns", "patterns_status",
                      "signals", "crop", "failed_steps", "model_versions", "disclaimer", "timings_ms"}
    assert (a["api_version"], a["status"], a["urgency"]) == ("1", "done", "green")
    assert a["quality"] == {"verdict": "good", "reasons": [], "metrics": {}}
    assert a["rhythm"]["heart_rate_bpm"] == pytest.approx(75, abs=2)
    assert (a["patterns"], a["patterns_status"]) == ([], "unavailable")
    assert a["signals"]["fs"] == 500 and set(a["signals"]["leads"]) == set(LEADS)
    assert len(a["signals"]["leads"]["II"]) == 5000
    assert a["failed_steps"] == []
    assert a["crop"]["method"] == "auto" and len(a["crop"]["corners"]) == 4
    assert set(a["model_versions"]) == {"digitiser", "rules", "classifier"}
    assert a["disclaimer"] == "Decision support only, not a diagnosis."
    assert a["timings_ms"]["total"] > 0
    assert "normal" not in json.dumps(a).lower()  # contract rule 4


def test_slow_rate(photo):
    a = urgency(photo, FakeNetwork(reading(35)))
    assert a["urgency"] == "red"
    assert {"rule": "very_slow_avb", "urgency": "red"} in a["rhythm"]["findings"]


@pytest.mark.parametrize("network,quality", [
    (FakeNetwork(NetworkError("x")), None),
    (FakeNetwork(MemoryError()), None),
    (FakeNetwork(Reading({}, np.zeros((850, 1100), np.uint8))), None),
    (FakeNetwork(reading(only=[x for x in LEADS if x != "V3"])), None),
    (FakeNetwork(reading(only=[x for x in LEADS if x != "II"])), None),
    (FakeNetwork(reading(mask=np.zeros((850, 1100), np.uint8))), None),
    (FakeNetwork(Reading({k: np.zeros(5000) for k in LEADS}, page_mask())), None),
    (FakeNetwork(Reading({k: np.full(5000, np.nan) for k in LEADS}, page_mask())), None),
    (FakeNetwork(patterns=RuntimeError()), None),
    (FakeNetwork(patterns={"status": "ok", "patterns": [{"code": "MI"}]}), None),
    (FakeNetwork(patterns={"status": "ok", "patterns": [{"code": "MI", "probability": float("nan"),
                                                         "above_threshold": False}]}), None),
    (FakeNetwork(patterns={"status": "fine", "patterns": []}), None),
    (FakeNetwork(patterns={"status": "not_enough_leads", "patterns": []}), None),
    (None, FixedQuality(photo="retake")), (None, FixedQuality(photo="reject")), (None, FixedQuality(photo=ValueError())),
    (None, FixedQuality(signal="retake")), (None, FixedQuality(signal="reject")), (None, FixedQuality(signal=ValueError())),
])
def test_every_failure_is_grey(photo, network, quality):
    a = urgency(photo, network, quality)
    assert a["urgency"] == "grey"


@pytest.mark.parametrize("network,quality,step", [
    (None, FixedQuality(photo=ValueError()), "photo_quality"),
    (FakeNetwork(NetworkError("x")), None, "digitise"),
    (None, FixedQuality(signal=ValueError()), "signal_quality"),
    (FakeNetwork(patterns=RuntimeError()), None, "patterns"),
])
def test_a_crash_is_named(photo, network, quality, step):
    """The app must not ask for a new photo when the server is the problem."""
    a = urgency(photo, network, quality)
    assert (a["failed_steps"], a["urgency"]) == ([step], "grey")


def test_a_bad_photo_is_not_a_crash(photo):
    assert urgency(photo, None, FixedQuality(photo="reject"))["failed_steps"] == []
    assert urgency(photo, FakeNetwork(reading(only=LEADS[:8])))["failed_steps"] == []


def test_a_crash_does_not_hide_an_alarm(photo):
    a = urgency(photo, FakeNetwork(reading(35), patterns=RuntimeError()))
    assert (a["urgency"], a["failed_steps"], a["patterns_status"]) == ("red", ["patterns"], "unavailable")


def test_reject_stops_before_the_network(photo):
    net = FakeNetwork()
    a = urgency(photo, net, FixedQuality(photo="reject"))
    assert net.calls == 0 and a["crop"] is None and a["quality"]["verdict"] == "reject"


def test_no_page_is_a_successful_grey_answer():
    a = urgency(encode(np.zeros((900, 1200, 3), np.uint8)))
    assert (a["urgency"], a["quality"]["verdict"], a["crop"]) == ("grey", "reject", None)
    assert "no_page" in a["quality"]["reasons"]


def test_missing_leads_are_named(photo):
    a = urgency(photo, FakeNetwork(reading(only=LEADS[:8])))
    assert "leads_missing" in a["quality"]["reasons"] and a["quality"]["verdict"] == "retake"


NO_PATTERN = {"status": "ok", "patterns": []}


def test_good_check_with_an_unusable_lead_is_not_green(photo):
    """The real check says "good" with 10 or 11 usable leads, and flags the others."""
    x = leads()
    x["V2"] = x["V2"].copy()
    x["V2"][200:900] = np.nan
    net = FakeNetwork(Reading(x, page_mask()), patterns=NO_PATTERN)
    a = urgency(photo, net, FixedQuality(unusable=("V2",)))
    assert a["urgency"] == "grey"
    assert (a["quality"]["verdict"], a["quality"]["reasons"]) == ("retake", ["leads_missing"])
    assert "V2" not in net.sent and "V2" not in a["signals"]["leads"] and len(a["signals"]["leads"]) == 11


@pytest.mark.parametrize("hr,expected", [(140, "yellow"), (35, "red")])
def test_an_unusable_lead_does_not_hide_an_alarm(photo, hr, expected):
    a = urgency(photo, FakeNetwork(reading(hr), patterns=NO_PATTERN), FixedQuality(unusable=("V2",)))
    assert a["urgency"] == expected and "leads_missing" in a["quality"]["reasons"]


@pytest.mark.parametrize("hr", [75, 35])
def test_no_rhythm_from_an_unusable_lead_ii(photo, hr):
    a = urgency(photo, FakeNetwork(reading(hr)), FixedQuality(unusable=("II",)))
    assert a["urgency"] == "grey" and a["rhythm"] == {"heart_rate_bpm": None, "findings": []}
    assert "II" not in a["signals"]["leads"]


def test_a_turned_page_is_checked_after_turning(photo):
    """The signal check sees only the reading that was kept, so it cannot call the page upside down."""
    q = FixedQuality()
    a = urgency(photo, FakeNetwork(reading(200, mask=page_mask(True)), reading(60)), q)
    assert a["urgency"] == "green" and len(q.checked) == 1
    assert np.array_equal(q.checked[0]["II"], leads(60)["II"])


def test_unusable_lead_ii_gives_no_heart_rate(photo):
    noise = {**leads(), "II": np.random.default_rng(0).normal(0, 1, 5000)}
    a = urgency(photo, FakeNetwork(Reading(noise, page_mask())))
    assert a["urgency"] == "grey" and a["rhythm"]["heart_rate_bpm"] is None
    assert "signal_implausible" in a["quality"]["reasons"]


def test_positive_pattern(photo):
    p = [{"code": "STTC", "probability": 0.8, "above_threshold": True},
         {"code": "MI", "probability": 0.1, "above_threshold": False}]
    a = urgency(photo, FakeNetwork(patterns={"status": "ok", "version": "c1", "patterns": p}))
    assert (a["urgency"], a["patterns_status"], a["patterns"]) == ("yellow", "ok", p)
    assert a["model_versions"]["classifier"] == "c1"


def test_other_layouts_are_not_green(photo):
    """6x2 page: every lead is read and in order, but the time scale would be wrong."""
    m = np.zeros((850, 1100), np.uint8)
    for i in range(12):
        m[60 + i % 6 * 130:66 + i % 6 * 130, 40 + i // 6 * 500:400 + i // 6 * 500] = i + 1
    a = urgency(photo, FakeNetwork(reading(mask=m)))
    assert a["urgency"] == "grey" and "unsupported_layout" in a["quality"]["reasons"]


def test_stretched_lead_is_put_back(photo):
    x, true = leads(), leads()["aVR"]
    x["aVR"] = np.full(5000, np.nan)
    x["aVR"][100:1350] = true
    x["aVR"][4990:] = 0.3  # the stray pixel
    net = FakeNetwork(Reading(x, page_mask()), patterns={"status": "ok", "patterns": []})
    a = urgency(photo, net)
    assert a["urgency"] == "green"
    assert np.allclose(a["signals"]["leads"]["aVR"], true, atol=1e-3) and len(net.sent["aVR"]) == 1250


def test_classifier_gets_the_gaps(photo):
    """It has its own mask for unread samples: a bridged gap would look like signal."""
    x = leads()
    x["V1"] = x["V1"].copy()
    x["V1"][:50] = np.nan
    net = FakeNetwork(Reading(x, page_mask()), patterns={"status": "ok", "patterns": []})
    urgency(photo, net)
    assert np.isnan(net.sent["V1"][:50]).all()


def test_gaps_are_bridged_not_sent_as_nan(photo):
    x = leads()
    x["II"] = x["II"].copy()
    x["II"][1000:1040] = np.nan
    a = urgency(photo, FakeNetwork(Reading(x, page_mask())))
    assert all(np.isfinite(a["signals"]["leads"]["II"]))


def test_manual_corners_can_be_sent_back(photo):
    c = client()
    auto = post(c, photo).json()["crop"]["corners"]
    again = post(c, photo, corners=json.dumps(auto)).json()["crop"]
    assert again["method"] == "manual" and np.allclose(again["corners"], auto)
    assert post(c, photo, corners="[[0,0]]").json()["error"]["code"] == "bad_corners"
    page = c.post("/dev/flatten", files={"photo": photo}, data={"corners": json.dumps(auto)})
    assert page.status_code == 200 and page.headers["content-type"] == "image/jpeg"


def test_errors(photo, monkeypatch):
    c = client()
    for r, status in ((post(c, b"not an image"), 400), (c.post(URL), 400), (c.post(URL, data={"photo": "text"}), 400),
                      (post(c, b"0" * (settings.MAX_BODY_BYTES + 1)), 413), (post(client(FakeNetwork(state="loading")), photo), 503)):
        assert r.status_code == status and set(r.json()["error"]) == {"code", "message"}, r.text


def test_too_many_requests(photo, monkeypatch):
    monkeypatch.setattr(settings, "MAX_REQUESTS", 1)
    net = FakeNetwork()
    net.gate.clear()
    c = client(net)
    out = []
    t = threading.Thread(target=lambda: out.append(post(c, photo).status_code))
    t.start()
    try:
        assert net.entered.wait(30)
        r = post(c, photo)
        assert r.json()["error"]["code"] == "busy" and r.status_code == 503
    finally:
        net.gate.set()
        t.join()
    assert out == [200] and post(c, photo).status_code == 200


def test_health():
    h = client().get("/v1/health").json()
    assert h["status"] == "ready" and h["parts"]["classifier"] == {
        "loaded": False, "source": "none", "version": "", "detail": "not installed"}
    assert client(FakeNetwork(state="failed")).get("/v1/health").json()["parts"]["digitiser"]["loaded"] is False


def test_only_local_pages_may_call(photo):
    c = client()
    ok = c.options(URL, headers={"Origin": "http://localhost:5555", "Access-Control-Request-Method": "POST"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5555"
    for origin in ("https://example.com", "http://localhost.example.com", "null"):
        r = c.post(URL, files={"photo": photo}, headers={"Origin": origin})
        assert "access-control-allow-origin" not in r.headers
    assert c.get("/v1/health", headers={"Host": "example.com"}).status_code == 400
    assert settings.HOST == "127.0.0.1"


def test_errors_carry_cors_headers():
    r = client().post(URL, files={"photo": b"0" * (settings.MAX_BODY_BYTES + 1)}, headers={"Origin": "http://localhost:1"})
    assert r.status_code == 413 and r.headers["access-control-allow-origin"] == "http://localhost:1"


def test_nothing_personal_in_the_log(photo, caplog):
    caplog.set_level(logging.DEBUG)
    net = FakeNetwork(ValueError("content of the photo"))
    client(net).post(URL, files={"photo": ("Ivan_Petrov.jpg", photo, "image/jpeg")})
    assert "step digitise failed (ValueError)" in caplog.text
    assert "Ivan" not in caplog.text and "content of the photo" not in caplog.text


def test_openapi_and_developer_page():
    c = client()
    s = c.get("/openapi.json").json()
    assert set(s["paths"]) == {"/v1/analyses", "/v1/health"}
    assert {"200", "400", "413", "503"} <= set(s["paths"][URL]["post"]["responses"])
    page = c.get("/").text
    assert "http://" not in page and "https://" not in page


def test_stored_openapi_is_up_to_date():
    from pathlib import Path
    stored = json.loads((Path(__file__).parents[1] / "openapi.json").read_text(encoding="utf-8"))
    assert stored == create_app(FakeNetwork()).openapi(), "run: python -m ecg_server.export_openapi"
