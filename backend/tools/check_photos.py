"""Send our test photos to a running server and compare with the earlier offline results.

    uv run --project backend python backend/tools/check_photos.py DATA_DIR OUT_CSV [--turn] [--all] [--url URL]

DATA_DIR needs photos_inbox/, photo_work/index.csv and photo_work/variants.csv (never in git). By default a
sample of 30 covers every series; --all takes every photo. --turn turns each photo upside down before sending
it, to test the orientation without relying on the QR code of the test pages. OUT_CSV holds no image.
"Agreement" is with our own rules on the true signal: it is NOT diagnostic accuracy.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import time
import urllib.request
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

SAMPLE = {"close": 6, "far": 5, "rotated": 6, "mixed_light": 3, "flash": 4, "folded": 6}
RANK = {"green": 0, "yellow": 1, "red": 2}


def post(url: str, photo: bytes) -> dict:
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="photo"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n").encode() + photo + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(url + "/v1/analyses", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


def upside_down(photo: bytes) -> bytes:
    """Half a turn in the pixels; the new file has no EXIF rotation flag."""
    im = Image.open(io.BytesIO(photo))
    turn = {1: 180, 3: 0, 6: 90, 8: 270}[im.getexif().get(0x0112, 1)]  # EXIF rotation plus half a turn
    buf = io.BytesIO()
    im.rotate(turn, expand=True).save(buf, "JPEG", quality=95)
    return buf.getvalue()


def compare(new: str, old: str) -> str:
    if new == old:
        return "same"
    if "grey" in (new, old):
        return "now grey" if new == "grey" else "was grey"
    return "lower" if RANK[new] < RANK[old] else "higher"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--turn", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    a = ap.parse_args()

    before = {r["name"]: r for r in csv.DictReader(open(a.data / "photo_work/variants.csv")) if r["variant"] == "crop"}
    names: dict[str, list[str]] = {}
    for r in csv.DictReader(open(a.data / "photo_work/index.csv")):
        if Path(r["file"]).stem in before:
            names.setdefault(r["series"], []).append(r["file"])
    files = [f for s, fs in names.items() for f in
             (fs if a.all else [fs[i] for i in np.linspace(0, len(fs) - 1, min(SAMPLE[s], len(fs))).round().astype(int)])]

    rows, wall = [], []
    for f in files:
        photo = (a.data / "photos_inbox" / f).read_bytes()
        photo = upside_down(photo) if a.turn else photo
        t0 = time.perf_counter()
        r = post(a.url, photo)
        wall.append(time.perf_counter() - t0)
        b = before[Path(f).stem]
        found = [x["urgency"] for x in r["rhythm"]["findings"]] or ["green" if "II" in r["signals"]["leads"] else "grey"]
        rhythm = max(found, key=("green", "yellow", "red", "grey").index)  # rules alone, as in the earlier results
        hr, hr_old = r["rhythm"]["heart_rate_bpm"], float(b["hr_image"])
        rows.append({
            "file": f, "series": b["series"], "layout": b["layout"], "urgency": r["urgency"], "rhythm": rhythm,
            "patterns": " ".join(p["code"] for p in r["patterns"] if p["above_threshold"]), "patterns_status": r["patterns_status"],
            "before": b["urgency_image"].lower(), "true_signal": b["urgency_true"].lower(),
            "vs_before": compare(rhythm, b["urgency_image"].lower()),
            "vs_true": compare(rhythm, b["urgency_true"].lower()),
            "hr": hr, "hr_before": hr_old, "hr_true": b["hr_true"], "leads": len(r["signals"]["leads"]),
            "leads_before": b["leads_found"], "verdict": r["quality"]["verdict"], "reasons": " ".join(r["quality"]["reasons"]),
            "findings": " ".join(x["rule"] for x in r["rhythm"]["findings"]),
            "corner0": r["crop"] and r["crop"]["corners"][0], "seconds": round(wall[-1], 2), "digitise_ms": r["timings_ms"].get("digitise"),
            "photo_check_ms": r["timings_ms"].get("photo_quality"), "signal_check_ms": r["timings_ms"].get("signal_quality")})
        print(*rows[-1].values(), flush=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    hr_diff = [abs(r["hr"] - r["hr_before"]) for r in rows if r["hr"] is not None and np.isfinite(r["hr_before"])]
    print(f"\n{len(rows)} photos, by series {dict(Counter(r['series'] for r in rows))}")
    print("final urgency:", dict(Counter(r["urgency"] for r in rows)))
    print("rhythm rules vs earlier offline run:", dict(Counter(r["vs_before"] for r in rows)))
    print("rhythm rules vs the same rules on the true signal:", dict(Counter(r["vs_true"] for r in rows)))
    if hr_diff:
        print(f"heart rate vs earlier: {len(hr_diff)} pairs, median difference {np.median(hr_diff):.2f}/min, worst {max(hr_diff):.1f}")
    print(f"seconds per photo: median {np.median(wall):.1f}, worst {max(wall):.1f}")


if __name__ == "__main__":
    main()
