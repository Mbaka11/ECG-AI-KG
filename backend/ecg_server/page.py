"""Page geometry, on top of ml/digitise/crop_page.py."""

from __future__ import annotations

import cv2
import numpy as np
from digitise import crop_page as C


def find_corners(bgr: np.ndarray) -> np.ndarray | None:
    return C.find_grid(bgr)[0]


def landscape(quad: np.ndarray) -> np.ndarray:
    """Corners clockwise, long side on top. The page may still be upside down (see orientation.py)."""
    q = C._order(np.asarray(quad, np.float32))
    if np.linalg.norm(q[1] - q[0]) < np.linalg.norm(q[2] - q[1]):
        q = np.roll(q, -1, axis=0)
    return q


def turned(quad: np.ndarray) -> np.ndarray:
    return np.roll(quad, -2, axis=0)


def flatten(bgr: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Page seen from the front; the first corner becomes the top-left."""
    dst = np.float32([[0, 0], [C.PAGE_W, 0], [C.PAGE_W, C.PAGE_H], [0, C.PAGE_H]])
    m = cv2.getPerspectiveTransform(np.asarray(quad, np.float32), dst)
    return cv2.warpPerspective(bgr, m, (C.PAGE_W, C.PAGE_H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
