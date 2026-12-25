"""Real network on one of our printed test photos. Skipped without the weights and photos (as in CI).

    ECG_DATA_DIR=<main checkout>/data uv run --project backend --extra dev pytest backend/tests/test_real_model.py

Uses the GPU: check first that nothing else does.
"""

import io
import time

import pytest
from ecg_server import settings
from ecg_server.app import create_app
from fastapi.testclient import TestClient
from PIL import Image

PHOTO = settings.DATA_DIR / "photos_inbox/IMG_9046.JPG"  # upright close-up of page 1, true rate 61/min

pytestmark = pytest.mark.skipif(not (settings.WEIGHTS.exists() and settings.WORKER_PYTHON.exists() and PHOTO.exists()),
                                reason="digitiser weights or test photos are not on this computer")


def test_upright_and_upside_down_give_the_same_answer():
    turned = io.BytesIO()
    Image.open(PHOTO).rotate(180).save(turned, "JPEG", quality=95)
    app = create_app()
    with TestClient(app, base_url="http://127.0.0.1") as c:
        while c.get("/v1/health").json()["status"] == "loading":
            time.sleep(0.5)
        assert c.get("/v1/health").json()["status"] == "ready", c.get("/v1/health").text
        a, b = (c.post("/v1/analyses", files={"photo": p}).json() for p in (PHOTO.read_bytes(), turned.getvalue()))
    for r in (a, b):
        assert len(r["signals"]["leads"]) == 12
        assert r["rhythm"]["heart_rate_bpm"] == pytest.approx(61, abs=2)
    assert a["urgency"] == b["urgency"]
    top_a, top_b = a["crop"]["corners"][0], b["crop"]["corners"][0]
    w, h = Image.open(PHOTO).size
    assert top_b == pytest.approx([w - top_a[0], h - top_a[1]], abs=40)  # same corner of the paper
