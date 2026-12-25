"""Degraded copies of good photos, to test defects our photo session did not cover."""

from __future__ import annotations

import cv2
import numpy as np

from digitise import crop_page as C

# (kind, level). Units: blur = sigma and motion = length, in pixels of a 5712 px wide photo; dark = share
# of the light kept; glare = radius, cut = part of the grid lost, fold = bend (%), all relative to the
# grid width; shadow = light left in it; lowres = long side of the photo in pixels.
LEVELS = [("clean", 0), ("blur", 2), ("blur", 3.5), ("motion", 10), ("fold", 0.4), ("fold", 0.8), ("fold", 1.6),
          ("glare", 0.04), ("glare", 0.1), ("dark", 0.25), ("dark", 0.12), ("lowres", 2400), ("lowres", 1600),
          ("lowres", 1000), ("cut_right", 0.03), ("cut_right", 0.1), ("cut_bottom", 0.1), ("shadow", 0.2),
          ("flip", 0)]


def degrade(im: np.ndarray, quad: np.ndarray, kind: str, level: float, seed: int = 0) -> np.ndarray:
    """`quad`: grid corners in the photo, from crop_page.find_grid."""
    rng = np.random.default_rng(seed)
    h, w = im.shape[:2]
    scale = max(h, w) / 5712
    q = C._order(np.asarray(quad, np.float32))
    centre, width = q.mean(0), float(np.linalg.norm(q[1] - q[0]))
    if kind == "clean":
        return im
    if kind == "flip":
        return cv2.rotate(im, cv2.ROTATE_180)
    if kind == "blur":
        return cv2.GaussianBlur(im, (0, 0), level * scale)
    if kind == "motion":
        n = int(level * scale) | 1
        a, m, k = rng.uniform(0, np.pi), n // 2, np.zeros((n, n), np.float32)
        d = np.array([np.cos(a), np.sin(a)]) * m
        cv2.line(k, tuple(int(v) for v in m - d), tuple(int(v) for v in m + d), 1)
        return cv2.filter2D(im, -1, k / k.sum())
    if kind == "dark":  # photon and read noise, then the smoothing phones apply
        x = im.astype(np.float32) * level
        x += rng.normal(0, 1, im.shape).astype(np.float32) * (np.sqrt(x) * 1.2 + 3)
        return np.clip(cv2.GaussianBlur(x, (0, 0), 1), 0, 255).astype(np.uint8)
    if kind == "lowres":
        s = level / max(h, w)
        return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    if kind == "cut_right":
        return im[:, :int(q[1:3, 0].min() - level * width)].copy()
    if kind == "cut_bottom":
        return im[:int(q[2:, 1].min() - level * width)].copy()

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if kind == "glare":
        cx, cy = centre + np.array([rng.uniform(-0.25, 0.25), rng.uniform(-0.05, 0.25)]) * width
        d = np.sqrt(((xx - cx) / (level * width)) ** 2 + ((yy - cy) / (0.7 * level * width)) ** 2)
        return np.clip(im + (420 * np.exp(-d**3))[..., None], 0, 255).astype(np.uint8)
    if kind == "shadow":
        a = rng.uniform(0.3, 1.2)
        d = (xx - centre[0]) * np.cos(a) + (yy - centre[1]) * np.sin(a)
        return (im * (1 - (1 - level) / (1 + np.exp(-d / (0.006 * width))))[..., None]).astype(np.uint8)
    if kind == "fold":
        return _fold(im, q, level / 100, *rng.uniform(0.4, 0.6, 2))
    raise ValueError(kind)


def _fold(im: np.ndarray, q: np.ndarray, bend: float, fold_x: float, fold_y: float) -> np.ndarray:
    """Sheet folded in four: grid lines keep running but change direction at both folds."""
    h, w = im.shape[:2]
    width = float(np.linalg.norm(q[1] - q[0]))
    to_page = cv2.getPerspectiveTransform(q, np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]))
    yy, xx = np.mgrid[0:h:8, 0:w:8].astype(np.float32)
    u, v = cv2.perspectiveTransform(np.stack([xx.ravel(), yy.ravel()], 1)[None], to_page)[0].T
    along = bend * (u - 0.5) * (1 - np.clip(np.abs(v - fold_y) / 0.5, 0, 1.5))
    down = 2 * bend * (1 - np.clip(np.abs(u - fold_x) / 0.5, 0, 1.5))
    ex, ey = (q[1] - q[0]) / width, (q[3] - q[0]) / np.linalg.norm(q[3] - q[0])
    x, y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    dx, dy = (cv2.resize(((along * ex[i] + down * ey[i]) * width).reshape(xx.shape).astype(np.float32), (w, h))
              for i in (0, 1))
    return cv2.remap(im, x + dx, y + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
