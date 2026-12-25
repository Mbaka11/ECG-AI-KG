"""Test mode with saved network outputs: recognises its own pages, refuses others, and always says what it is."""

import sys
import time

import cv2
import numpy as np
import pytest
from ecg_server.__main__ import main
from ecg_server.app import create_app
from ecg_server.digitiser import NetworkProcess
from ecg_server.page import find_corners, flatten, landscape, turned
from ecg_server.replay import Replayer, UnknownPage
from ecg_server.safety import LEADS
from fastapi.testclient import TestClient

from conftest import FixedQuality, encode, leads, page_mask, page_photo


def photo_of(rate: int) -> np.ndarray:
    im = page_photo()
    x = np.arange(260, 1340)
    y = 600 + 120 * np.sin(x / rate) * np.sin(x / 97)
    cv2.polylines(im, [np.stack([x, y], 1).astype(np.int32)], False, (20, 20, 20), 4)
    return im


def corners(im):
    return landscape(find_corners(im))


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "crop").mkdir()
    (tmp_path / "sig/crop").mkdir(parents=True)
    for i, rate in enumerate((9, 23, 41)):
        im = photo_of(rate)
        cv2.imwrite(str(tmp_path / f"crop/p{i}.png"), flatten(im, corners(im)))
        np.savez(tmp_path / f"sig/crop/p{i}.npz", mask=page_mask(), **{k: v + i for k, v in leads().items()})
    return tmp_path


def read(r, im, quad):
    return r(flatten(im, quad)[:, :, ::-1])


def test_known_pages_also_turned_and_with_moved_corners(folder):
    r = Replayer(folder)
    for i, rate in enumerate((9, 23, 41)):
        im = photo_of(rate)
        q = corners(im)
        signals, mask, _ = read(r, im, q)
        assert np.allclose(signals["II"], leads()["II"] + i) and np.array_equal(mask, page_mask())
        assert np.array_equal(read(r, im, turned(q))[1], page_mask(upside_down=True))
        moved = q + np.float32([[6, -5], [-4, 6], [5, 4], [-6, 3]])
        assert np.allclose(read(r, im, moved)[0]["II"], leads()["II"] + i)


def test_an_unknown_page_is_never_answered_with_another_one(folder):
    im = photo_of(31)
    with pytest.raises(UnknownPage):
        read(Replayer(folder), im, corners(im))


def test_whole_server_in_replay_mode(folder, monkeypatch):
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    net = NetworkProcess(sys.executable, replay=folder)
    assert net._env["CUDA_VISIBLE_DEVICES"] == "-1", "never on the GPU"
    with TestClient(create_app(net, FixedQuality()), base_url="http://127.0.0.1") as c:
        while net.state == "loading":
            time.sleep(0.05)
        part = c.get("/v1/health").json()["parts"]["digitiser"]
        assert part["loaded"] and part["source"] == "replay" and part["version"].startswith("REPLAY")
        a = c.post("/v1/analyses", files={"photo": encode(photo_of(9), quality=95)}).json()
        assert set(a["signals"]["leads"]) == set(LEADS) and a["failed_steps"] == []
        assert a["model_versions"]["digitiser"].startswith("REPLAY")
        b = c.post("/v1/analyses", files={"photo": encode(photo_of(31), quality=95)}).json()
        assert (b["urgency"], b["failed_steps"]) == ("grey", ["digitise"])


def test_only_the_command_line_starts_it(folder, monkeypatch):
    started = []
    monkeypatch.setattr("ecg_server.__main__.uvicorn.run", lambda app, **kw: started.append(kw))
    monkeypatch.setattr("ecg_server.__main__.create_app", lambda net: started.append(net.source))
    monkeypatch.setenv("ECG_REPLAY", str(folder))
    main([])
    main(["--replay", str(folder)])
    assert started[::2] == ["real", "replay"]
    for wrong in (["--replay", str(folder / "none")], ["--rep", str(folder)]):
        with pytest.raises(SystemExit):
            main(wrong)
