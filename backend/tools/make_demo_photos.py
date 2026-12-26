"""Make synthetic "phone photos" of simulated ECGs, with a replay folder for them. No patient, no dataset, no GPU.

    uv run --project backend python backend/tools/make_demo_photos.py OUT_DIR
    uv run --project backend ecg-server --replay OUT_DIR

Photos to send: OUT_DIR/photos/*.jpg. The "network outputs" in OUT_DIR/sig/crop are the simulated signals
themselves: this shows the server and the app working, and says NOTHING about how well a photo is read.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from ecg_server.page import find_corners, flatten, landscape
from ecg_server.photo_io import decode_photo
from ecg_server.safety import LEADS
from PIL import Image

FS, MM = 500, 10.0  # samples per second; pixels per mm on the drawn page
W, H = 2800, 2100   # page of 280 x 210 mm
GRID = (120, 260, 2680, 1960)  # left, top, right, bottom
ROWS = (("I", "aVR", "V1", "V4"), ("II", "aVL", "V2", "V5"), ("III", "aVF", "V3", "V6"))

# name: heart rate, irregular beats, lead left out, EXIF orientation of the file
CASES = {
    "regular_72": (72, False, None, 1),
    "very_slow_35": (35, False, None, 1),
    "irregular_95": (95, True, None, 1),
    "fast_140_lead_missing": (140, False, "V2", 1),
    "regular_64_exif_turned": (64, False, None, 6),
}


# Height in mV of each wave (P, Q, R, S, T). The other limb leads follow from I and II (Einthoven).
WAVES = {"I": (.08, -.03, .60, -.08, .20), "II": (.14, -.06, 1.05, -.15, .30),
         "V1": (.05, 0, .20, -.85, -.05), "V2": (.06, 0, .40, -1.10, .35), "V3": (.07, 0, .75, -.70, .40),
         "V4": (.08, -.04, 1.25, -.40, .40), "V5": (.08, -.06, 1.15, -.20, .33), "V6": (.08, -.06, .90, -.08, .25)}
SHAPE = ((-.16, .022), (-.028, .008), (0, .012), (.030, .010), (.27, .045))  # centre and width in seconds


def simulate(hr: int, irregular: bool) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(4)
    t = np.arange(10 * FS) / FS
    gaps = 60 / hr * (rng.uniform(0.6, 1.5, 40) if irregular else np.ones(40))
    beats = 0.3 + np.concatenate([[0], np.cumsum(gaps)])
    x = {k: np.zeros_like(t) for k in WAVES}
    for lead, heights in WAVES.items():
        for b in beats:
            for i, (h, (centre, width)) in enumerate(zip(heights, SHAPE)):
                if not (irregular and i == 0):  # no P waves
                    x[lead] += h * np.exp(-((t - b - centre) ** 2) / (2 * width**2))
        x[lead] += rng.normal(0, 0.004, len(t))
    one, two = x["I"], x["II"]
    return {**x, "III": two - one, "aVR": -(one + two) / 2, "aVL": one - two / 2, "aVF": two - one / 2}


def draw_page(x: dict[str, np.ndarray], missing: str | None) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """Page, class mask and what a perfect network would return."""
    page = np.full((H, W, 3), 252, np.uint8)
    mask = np.zeros((H, W), np.uint8)
    left, top, right, bottom = GRID
    for mm in range(0, (right - left) // 10 + 1):
        c, t = ((140, 140, 225), 2) if mm % 5 == 0 else ((205, 205, 245), 1)
        cv2.line(page, (left + mm * 10, top), (left + mm * 10, bottom), c, t)
    for mm in range(0, (bottom - top) // 10 + 1):
        c, t = ((140, 140, 225), 2) if mm % 5 == 0 else ((205, 205, 245), 1)
        cv2.line(page, (left, top + mm * 10), (right, top + mm * 10), c, t)
    out: dict[str, np.ndarray] = {}

    def lead(name: str, start_s: float, seconds: float, x0: float, base: float) -> None:
        cv2.putText(page, name, (int(x0) + 8, int(base) + 95), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (30, 30, 30), 3, cv2.LINE_AA)
        if name == missing:
            return
        v = x[name][int(start_s * FS): int((start_s + seconds) * FS)]
        pts = np.stack([x0 + np.arange(len(v)) / FS * 25 * MM, base - v * 10 * MM], 1).round().astype(np.int32)
        cv2.polylines(page, [pts], False, (25, 25, 25), 5, cv2.LINE_AA)
        cv2.polylines(mask, [pts], False, LEADS.index(name) + 1, 7)
        out[name] = v.astype(np.float32)

    for r, names in enumerate(ROWS):
        for c, name in enumerate(names):
            lead(name, c * 2.5, 2.5, left + 30 + c * 625, top + 230 + r * 400)
    lead("II", 0, 10, left + 30, top + 1450)
    cv2.putText(page, "SYNTHETIC ECG - NO PATIENT     25 mm/s   10 mm/mV", (left, 160), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (40, 40, 40), 4, cv2.LINE_AA)
    return page, mask, out


def photograph(page: np.ndarray, seed: int) -> np.ndarray:
    """The page on a dark table, seen at a small angle, with uneven light and sensor noise."""
    rng = np.random.default_rng(seed)
    w, h = 4000, 3000
    corners = np.float32([[430, 420], [3610, 330], [3700, 2700], [340, 2780]]) + rng.uniform(-30, 30, (4, 2)).astype(np.float32)
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [W, 0], [W, H], [0, H]]), corners)
    table = np.full((h, w, 3), (52, 44, 38), np.uint8)
    im = cv2.warpPerspective(page, m, (w, h), dst=table, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_TRANSPARENT).astype(np.float32)
    light = 0.86 + 0.10 * np.linspace(0, 1, w)[None, :, None] - 0.05 * np.linspace(0, 1, h)[:, None, None]
    return np.clip(im * light + rng.normal(0, 2.0, im.shape), 0, 255).astype(np.uint8)


def save(im: np.ndarray, path: Path, orientation: int) -> None:
    """JPEG as a phone writes it: with orientation 6 the stored pixels are turned and EXIF says so."""
    img = Image.fromarray(im[:, :, ::-1])
    exif = Image.Exif()
    if orientation == 6:
        img = img.transpose(Image.Transpose.ROTATE_90)
        exif[0x0112] = 6
    img.save(path, "JPEG", quality=90, exif=exif)


def main(out: Path) -> None:
    for d in ("photos", "crop", "sig/crop"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for i, (name, (hr, irregular, missing, orientation)) in enumerate(CASES.items()):
        page, mask, signals = draw_page(simulate(hr, irregular), missing)
        photo = photograph(page, i)
        save(photo, out / f"photos/{name}.jpg", orientation)
        seen = decode_photo((out / f"photos/{name}.jpg").read_bytes())
        quad = find_corners(seen)
        if quad is None:
            sys.exit(f"{name}: the grid was not found")
        crop = flatten(seen, landscape(quad))
        cv2.imwrite(str(out / f"crop/{name}.png"), crop)
        mask = cv2.resize(mask, (crop.shape[1] // 2, crop.shape[0] // 2), interpolation=cv2.INTER_NEAREST)
        np.savez_compressed(out / f"sig/crop/{name}.npz", mask=mask, **signals)
        print(name, "ok")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
