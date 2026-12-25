"""Check before the network: is this photo of a paper ECG worth analysing?"""

from __future__ import annotations

import cv2
import numpy as np

from digitise import crop_page as C

from . import grid
from . import thresholds as T
from .result import GOOD, REJECT, RETAKE, QualityResult


def photo_metrics(bgr: np.ndarray) -> dict[str, float]:
    h, w = bgr.shape[:2]
    m: dict[str, float] = {"brightness": float(np.median(bgr[::16, ::16].max(2)))}
    quad, how = C.find_grid(bgr) if min(h, w) >= T.MIN_IMAGE_SIDE_PX else (None, "")
    m["page_found"] = float(quad is not None)
    if quad is None:
        return m
    m["fine_lines"] = float(how == "grid")
    q = np.asarray(quad, float)
    side = [float(np.linalg.norm(q[i] - q[i - 1])) for i in range(4)]
    m["grid_long_px"] = (max(side[0] + side[2], side[1] + side[3])) / 2
    edge = min(q.min(), (w - q[:, 0]).min(), (h - q[:, 1]).min())
    m["edge_margin_pct"] = float(edge) / max(h, w) * 100

    page = C.rectify(bgr, quad)
    half = cv2.resize(page, (C.PAGE_W // 2, C.PAGE_H // 2), interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(half, cv2.COLOR_BGR2GRAY).astype(np.float32)
    paper = cv2.GaussianBlur(cv2.morphologyEx(grey, cv2.MORPH_CLOSE, np.ones((9, 9))), (0, 0), 12)
    paper = np.maximum(paper, 1)
    lo, mid, hi = np.percentile(paper[::4, ::4], [2, 50, 98])
    m["paper_level"], m["light_ratio"] = float(mid), float(lo / hi)
    m["glare_pct"] = float((half.min(2) >= T.SATURATED).mean() * 100)
    m.update(grid.measure(1 - grey / paper))

    full = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ink = 1 - full / cv2.resize(paper, (C.PAGE_W, C.PAGE_H))
    edges = np.abs(ink[::3, 2:] - ink[::3, :-2])
    edges_v = np.abs(ink[2:, ::3] - ink[:-2, ::3])
    m["sharpness"] = float(min(np.percentile(edges, 99.5), np.percentile(edges_v, 99.5)))
    return m


def check_photo(bgr: np.ndarray) -> QualityResult:
    """Verdict on an upright BGR uint8 photo. Never raises for a bad picture: it says why instead."""
    if bgr is None or bgr.ndim != 3 or bgr.shape[2] != 3 or bgr.dtype != np.uint8:
        raise ValueError("expected a BGR uint8 image")
    m = photo_metrics(bgr)
    dark = m.get("paper_level", m["brightness"]) < T.DARK_PAPER
    if not m["page_found"]:
        return QualityResult(RETAKE if dark else REJECT, ["too_dark" if dark else "no_page"], m)
    tests = [
        ("too_dark", dark),
        ("glare", m["glare_pct"] > T.GLARE_PCT),
        ("cut_off", m["edge_margin_pct"] < T.MIN_EDGE_PCT),
        ("too_small", m["grid_long_px"] < T.MIN_GRID_PX),
        ("blurry", m["sharpness"] < T.MIN_SHARPNESS),
    ]
    reasons = [code for code, failed in tests if failed]
    if m["grid_regularity"] < T.MIN_REGULARITY:
        # Not one regular grid. With fine lines in the picture, a page may still be there (a hard
        # shadow across it breaks the crop); without them, there is nothing to photograph again.
        return QualityResult(RETAKE if m["fine_lines"] else REJECT, ["no_page", *reasons], m)
    if m["bend_pct"] > T.MAX_BEND_PCT:
        reasons.append("folded")
    return QualityResult(RETAKE if reasons else GOOD, reasons, m)
