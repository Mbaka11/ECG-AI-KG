"""Evaluate the quality check on our own photos and on degraded copies of them.

    python -m quality.evaluate digitise DATA_DIR OUT_DIR [N_PHOTOS]   (digitiser venv; CPU; about 1 min per image)
    python -m quality.evaluate check DATA_DIR OUT_DIR                 (any venv with opencv and scipy)
    python -m quality.evaluate report OUT_DIR

DATA_DIR is the main checkout's data/ (read only). `digitise` writes the digitised signals of the
degraded copies and their score against the true signal. `check` runs both checks on everything.
`report` prints the counts. Bad photo: at most BAD_LEADS of 12 leads read (r >= 0.9).
Pages with an even number were used to choose the thresholds, odd pages only to test them.
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from digitise import crop_page as C

from .degrade import LEVELS, degrade

BAD_LEADS = 6
OTHER_LAYOUTS = ("cols2", "norhythm")  # no lead-by-lead score for these pages


TURNED = ("IMG_9158",)  # our test tool missed its QR code and digitised it upside down; the photo is fine


def unstretch(lead: str, x: np.ndarray) -> np.ndarray:
    """Repair a short lead that the digitiser returned as 10 s because of one stray pixel, as the server
    does before check_signal (backend/ecg_server/pipeline.py, classify/data.py)."""
    ok = np.flatnonzero(np.isfinite(x))
    if lead == "II" or len(x) <= 1300 or len(ok) > len(x) / 2 or not len(ok):
        return x
    part = max(np.split(ok, np.flatnonzero(np.diff(ok) > 500) + 1), key=len)
    x = x[part[0]:part[-1] + 1]
    return x[np.linspace(0, len(x) - 1, 1250).round().astype(int)]


def _photo(data: Path, name: str) -> np.ndarray:
    return cv2.imread(str(data / "photos_inbox" / f"{name}.JPG"))


def _rows(data: Path) -> list[dict]:
    with open(data / "photo_work/variants.csv") as fh:
        return [r for r in csv.DictReader(fh) if r["variant"] == "crop"]


def leads_read(data: Path, record: str, sig: dict) -> int:
    """Leads with r >= 0.9 against the true signal, of 12; a missing lead counts as not read."""
    import wfdb

    from digitise.metrics import score_page

    fix = {"AVR": "aVR", "AVL": "aVL", "AVF": "aVF"}
    rec = wfdb.rdrecord(str(data / "photo_pack/truth" / record))
    truth = {fix.get(k.upper(), k): rec.p_signal[:, i] for i, k in enumerate(rec.sig_name)}
    return int((np.nan_to_num([s.r for s in score_page(truth, sig, 500)] or [0.0]) >= 0.9).sum())


def base_photos(data: Path) -> list[dict]:
    """Good, flat, upright photos of eight different pages, alternating tuning (even) and test (odd)."""
    import random
    rows = [r for r in _rows(data) if r["layout"] == "3x4" and int(r["leads_ok"]) >= 10 and r["series"] != "folded"]
    random.Random(0).shuffle(rows)
    used, half = set(), {0: [], 1: []}
    for r in rows:
        page = int(r["page"])
        if page in used or len(half[page % 2]) >= 4:
            continue
        im = _photo(data, r["name"])
        if C.upright_from_qr(C.rectify(im, C.find_grid(im)[0]))[1] is not False:
            continue
        used.add(page)
        half[page % 2].append({"name": r["name"], "page": page, "record": r["record"]})
    return [r for pair in zip(half[0], half[1]) for r in pair]


def _key(b: dict, kind: str, level: float) -> str:
    return f"{b['name']}_{kind}_{level}"


def digitise(data: Path, out: Path, n: int = 8) -> None:
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # "" would be ignored on Windows
    from digitise.fast_digitise import Digitiser

    (out / "signals").mkdir(parents=True, exist_ok=True)
    net = Digitiser(tta=False)
    bases = base_photos(data)[:n]
    for kind, level in LEVELS:
        for b in bases:
            f = out / "signals" / f"{_key(b, kind, level)}.npz"
            if f.exists():
                continue
            t, im = time.time(), _photo(data, b["name"])
            im = degrade(im, C.find_grid(im)[0], kind, level, b["page"])
            quad, sig = C.find_grid(im)[0], {}
            if quad is not None:
                sig = net(C.rectify(im, quad)[:, :, ::-1])[0]
            np.savez_compressed(f, **sig)
            print(f.stem, leads_read(data, b["record"], sig), f"{time.time() - t:.0f} s", flush=True)


def _both(photo: np.ndarray, sig: dict) -> dict:
    from . import check_photo, check_signal
    t = time.perf_counter()
    p = check_photo(photo)
    seconds = time.perf_counter() - t
    s = check_signal(sig, 500)
    return {"photo": p.reasons, "signal": s.reasons, "seconds": seconds, **p.metrics, **s.metrics}


def _load(f: Path) -> dict:
    with np.load(f) as z:
        return {k: unstretch(k, z[k]) for k in z.files if k != "mask"}


def _check_real(job: tuple) -> dict:
    data, r = job
    cv2.setNumThreads(1)
    sig = _load(data / f"photo_work/sig/crop/{r['name']}.npz")
    keep = {k: r[k] for k in ("name", "series", "page", "layout", "triage")}
    keep["leads_ok"] = "" if r["layout"] in OTHER_LAYOUTS else leads_read(data, r["record"], sig)
    return keep | _both(_photo(data, r["name"]), sig)


def _check_synthetic(job: tuple) -> list[dict]:
    data, out, b = job
    cv2.setNumThreads(1)
    im, rows = _photo(data, b["name"]), []
    quad = C.find_grid(im)[0]
    for kind, level in LEVELS:
        f = out / "signals" / f"{_key(b, kind, level)}.npz"
        if not f.exists():
            continue
        sig = _load(f)
        row = {"name": b["name"], "page": b["page"], "kind": kind, "level": level,
               "leads_ok": leads_read(data, b["record"], sig)}
        rows.append(row | _both(degrade(im, quad, kind, level, b["page"]), sig))
    return rows


def check(data: Path, out: Path) -> None:
    with ProcessPoolExecutor(4) as ex:
        real = list(ex.map(_check_real, [(data, r) for r in _rows(data)]))
        synthetic = sum(ex.map(_check_synthetic, [(data, out, b) for b in base_photos(data)]), [])
    (out / "results.json").write_text(json.dumps({"real": real, "synthetic": synthetic}, default=float))


def _state(r: dict) -> str:
    if r["name"] in TURNED and "kind" not in r:
        return "turned"
    if r["leads_ok"] == "":
        return "unscored"
    return "bad" if int(r["leads_ok"]) <= BAD_LEADS else "usable"


def _refused(r: dict, by: str = "both") -> bool:
    return bool((by != "signal" and r["photo"]) or (by != "photo" and r["signal"]))


def report(out: Path) -> None:
    res = json.loads((out / "results.json").read_text())
    for part, split in (("tuning (even pages)", 0), ("test (odd pages)", 1)):
        real = [r for r in res["real"] if int(r["page"]) % 2 == split]
        print(f"\n== REAL PHOTOS, {part}: {len(real)}")
        for state in ("bad", "usable", "unscored", "turned"):
            g = [r for r in real if _state(r) == state]
            print(f"  {state}: {len(g)}; refused by photo check {sum(_refused(r, 'photo') for r in g)}, "
                  f"by signal check {sum(_refused(r, 'signal') for r in g)}, by either {sum(map(_refused, g))}")
        for s in dict.fromkeys(r["series"] for r in res["real"]):
            g = [r for r in real if r["series"] == s]
            bad, ok = ([r for r in g if _state(r) == x] for x in ("bad", "usable"))
            print(f"    {s}: bad caught {sum(map(_refused, bad))}/{len(bad)}, "
                  f"usable refused {sum(map(_refused, ok))}/{len(ok)}")
        scored = [r for r in real if _state(r) in ("bad", "usable")]
        for label, g in (("all scored", scored), ("answered", [r for r in scored if not _refused(r)])):
            n = np.array([int(r["leads_ok"]) for r in g])
            print(f"  {label}: {len(g)} photos, leads read {n.sum()}/{12 * len(n)} = {n.mean() / 12:.0%}, "
                  f"lowest {n.min()}")
        for r in real:
            if _refused(r) or _state(r) == "bad":
                read = r["layout"] if r["leads_ok"] == "" else f"{r['leads_ok']} leads"
                print("     ", r["name"], r["series"], "page", r["page"], read, r["photo"], r["signal"])
        syn = [r for r in res["synthetic"] if int(r["page"]) % 2 == split]
        print(f"== DEGRADED COPIES, {part}: {len(syn)}")
        for state in ("bad", "usable"):
            g = [r for r in syn if _state(r) == state]
            print(f"  {state}: {len(g)}; refused by photo check {sum(_refused(r, 'photo') for r in g)}, "
                  f"by signal check {sum(_refused(r, 'signal') for r in g)}, by either {sum(map(_refused, g))}")
        for kind, level in LEVELS:
            g = [r for r in syn if (r["kind"], r["level"]) == (kind, level)]
            if g:
                print(f"    {kind} {level}: leads read {[r['leads_ok'] for r in g]}, photo {[r['photo'] for r in g]}, "
                      f"signal {[r['signal'] for r in g]}")
    t = [r["seconds"] for r in res["real"]]
    print(f"\nphoto check: median {np.median(t):.2f} s, slowest {max(t):.2f} s (one thread, four in parallel)")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("digitise", "check", "report"):
        sys.exit(__doc__)
    paths = [Path(a) for a in sys.argv[2:4]]
    if sys.argv[1] == "digitise":
        digitise(*paths, *map(int, sys.argv[4:5]))
    else:
        {"check": check, "report": report}[sys.argv[1]](*paths)
