"""TEST MODE. Stands in for the digitiser network with outputs that were saved earlier, to run the whole server
without a GPU. Started only by `ecg-server --replay FOLDER`; /v1/health and every answer say so.

FOLDER is laid out by ml/digitise/crop_photos.py and run_variants.py: crop/<name>.png (flattened page) and
sig/crop/<name>.npz (what the network gave for it). The page is recognised by its picture. A page that is not in
the folder is an error, so the answer is grey: another page's signals are never returned.
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger("ecg_server")
SIZE = (440, 340)
SAME = 0.98        # correlation of a page cut at the corners that were saved (they give 1.00)
MIN_MATCH = 0.982  # the same after alignment, when the user moved the corners (38 photos: 0.985 to 0.993;
                   # another page: up to 0.98, because the grid is the same)
MIN_MARGIN = 0.005  # over the next page
CANDIDATES = 6


class UnknownPage(Exception):
    """No saved output for this page."""


def thumbnail(bgr: np.ndarray) -> np.ndarray:
    """Small, without uneven light, zero mean and unit length: the sum of a product of two is their correlation."""
    g = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
    g -= cv2.GaussianBlur(g, (0, 0), 8)
    return _unit(cv2.GaussianBlur(g, (0, 0), 1.0))


def _unit(g: np.ndarray) -> np.ndarray:
    g = g - g.mean()
    return g / max(float(np.linalg.norm(g)), 1e-6)


def _aligned(page: np.ndarray, saved: np.ndarray) -> float:
    """Correlation after moving `page` onto `saved`: the user may have placed the corners a little differently."""
    m, stop = np.eye(3, dtype=np.float32), (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 60, 1e-5)
    try:
        for blur in (15, 5):  # coarse, then fine
            _, m = cv2.findTransformECC(saved, page, m, cv2.MOTION_HOMOGRAPHY, stop, None, blur)
    except cv2.error:  # did not converge: not this page
        return 0.0
    return float((_unit(cv2.warpPerspective(page, m, SIZE, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)) * saved).sum())


class Replayer:
    """Same call as digitise.fast_digitise.Digitiser: RGB page -> signals, class mask, None."""

    def __init__(self, folder: Path):
        self.files = [f for f in sorted((folder / "sig/crop").glob("*.npz")) if (folder / f"crop/{f.stem}.png").exists()]
        if not self.files:
            raise FileNotFoundError("no saved outputs (crop/*.png with sig/crop/*.npz) in the replay folder")
        up = np.stack([thumbnail(cv2.imread(str(folder / f"crop/{f.stem}.png"))) for f in self.files])
        self._pages = np.concatenate([up, up[:, ::-1, ::-1]])  # the second half is upside down

    def match(self, rgb: np.ndarray) -> tuple[int, bool, float, float]:
        """Index of the best page, whether it is upside down, its correlation, and that of the next one."""
        page = thumbnail(rgb[:, :, ::-1])
        r = np.tensordot(self._pages, page, 2)
        order = np.argsort(r)[::-1][:CANDIDATES]
        score = {int(i): float(r[i]) for i in order}
        if score[int(order[0])] < SAME:
            score = {i: _aligned(page, self._pages[i]) for i in score}
        (best, a), *rest = sorted(score.items(), key=lambda x: -x[1])
        n = len(self.files)
        return best % n, best >= n, a, max((s for i, s in rest if i % n != best % n), default=0.0)

    def __call__(self, rgb: np.ndarray):
        i, turned, best, second = self.match(rgb)
        if best < MIN_MATCH or best - second < MIN_MARGIN:
            log.warning("replay: page not recognised (%.2f, next %.2f)", best, second)
            raise UnknownPage
        with np.load(self.files[i]) as z:
            signals = {k: z[k] for k in z.files if k != "mask"}
            mask = z["mask"]
        # The saved mask is at half size; the worker halves it again, and the orientation check works on shares.
        return signals, mask[::-1, ::-1].copy() if turned else mask, None
