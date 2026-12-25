"""Prepare phone photos of the print pack for run_variants.py.

    python -m digitise.crop_photos PHOTOS_DIR PACK_DIR WORK_DIR     (digitiser venv, from ml/)

Reads the QR code of every photo and writes, in WORK_DIR:
- index.csv: file, page, record, series (= sub-folder name, or the `series` already in index.csv),
- raw/:  the photo, upright per EXIF, at most 3000 px wide,
- crop/: grid found automatically and flattened (what the app would do),
- ref/:  photo aligned on the original page image (needs the original: a yardstick, not a method).
"""

from __future__ import annotations

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import cv2
import numpy as np

from digitise import crop_page as C
from digitise.qr_index import EXT, read_qr


def align_to_original(im: np.ndarray, page_png: Path) -> np.ndarray | None:
    """Homography from SIFT matches with the original page; None when too few points agree."""
    ref = cv2.GaussianBlur(cv2.imread(str(page_png), 0), (0, 0), 1.2)
    s = C.PAGE_W / max(im.shape[:2])
    small = cv2.cvtColor(cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    sift = cv2.SIFT_create(8000)
    (k1, d1), (k2, d2) = sift.detectAndCompute(ref, None), sift.detectAndCompute(small, None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < 0.75 * n.distance]
    if len(good) < 25:
        return None
    page = np.float32([k1[m.queryIdx].pt for m in good])
    photo = np.float32([k2[m.trainIdx].pt for m in good]) / s
    h, inliers = cv2.findHomography(photo, page, cv2.RANSAC, 6)
    if h is None or inliers.sum() < 25:
        return None
    return cv2.warpPerspective(im, h, (C.PAGE_W, C.PAGE_H), flags=cv2.INTER_AREA, borderValue=(255,) * 3)


def prepare(f: Path, pages: dict, pack: Path, work: Path, series: dict) -> dict:
    cv2.setNumThreads(1)
    im = cv2.imread(str(f))  # applies the EXIF rotation
    record, name = read_qr(f), f"{f.stem}.png"
    row = {"file": f.name, "record": record, "page": pages.get(record, ""),
           "series": series.get(f.name, f.parent.name), "crop": ""}
    s = min(1.0, 3000 / im.shape[1])
    cv2.imwrite(str(work / "raw" / name), cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))
    quad, row["crop"] = C.find_grid(im)
    if quad is not None:
        cv2.imwrite(str(work / "crop" / name), C.upright_from_qr(C.rectify(im, quad))[0])
    if row["page"]:
        ref = align_to_original(im, next(pack.glob(f"page_{int(row['page']):02d}_*.png")))
        if ref is not None:
            cv2.imwrite(str(work / "ref" / name), ref)
    return row


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.exit(__doc__)
    photos, pack, work = map(Path, argv)
    for d in ("raw", "crop", "ref"):
        (work / d).mkdir(parents=True, exist_ok=True)
    pages = {r["record"]: r["page"] for r in csv.DictReader(open(pack / "pack.csv"))}
    index = work / "index.csv"
    series = {r["file"]: r["series"] for r in csv.DictReader(open(index))} if index.exists() else {}
    files = sorted(f for f in photos.rglob("*") if f.suffix.lower() in EXT)
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(partial(prepare, pages=pages, pack=pack, work=work, series=series), files))
    with open(index, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} photos, {sum(not r['page'] for r in rows)} without a readable QR code -> {index}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
