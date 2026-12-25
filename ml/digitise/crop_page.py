"""Find the ECG grid in a phone photo and rectify it to a flat, upright page (no background).

Steps: paper mask (bright sheet on a darker background) -> grid area inside it (fine-line texture,
so it also works on black-and-white pages) -> four fitted sides -> perspective warp.

A sheet found this way can still be upside down. `upright_from_qr` fixes that for our printed test
pages only: real ECG strips have no QR code, so the app needs another cue (EXIF, lead labels).

Needs opencv (digitiser venv). Used by notebooks/04_phone_photos.ipynb.
"""

from __future__ import annotations

import cv2
import numpy as np

PAGE_W, PAGE_H = 2200, 1700  # size the digitiser weights were trained on
DETECT_W = 2000


def _largest(mask: np.ndarray) -> np.ndarray:
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=4)
    if n < 2:
        return np.zeros_like(mask, bool)
    return lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))


def _order(q: np.ndarray) -> np.ndarray:
    """Clockwise from the top-left corner."""
    c = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]
    return np.roll(q, -int(np.argmin(q.sum(1))), axis=0)


def _quad(mask: np.ndarray) -> np.ndarray | None:
    """Four sides fitted robustly to the outline of a blob (corners may be rounded or hidden)."""
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return None
    hull = cv2.convexHull(max(cs, key=cv2.contourArea))
    peri, q = cv2.arcLength(hull, True), None
    for eps in np.linspace(0.01, 0.12, 45):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            q = ap[:, 0].astype(np.float32)
            break
    if q is None:
        q = cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)
    q = _order(q)
    pts = max(cs, key=cv2.contourArea)[:, 0].astype(np.float32)
    lines = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        d = b - a
        ln = float(np.hypot(*d))
        if ln < 20:
            return q
        t = (pts - a) @ d / ln**2
        dist = np.abs((pts - a) @ np.array([-d[1], d[0]]) / ln)
        side = pts[(t > 0.08) & (t < 0.92) & (dist < 0.03 * ln)]
        if len(side) < 20:
            return q
        vx, vy, x0, y0 = cv2.fitLine(side, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((vx, vy, x0, y0))
    out = []
    for i in range(4):
        (ax, ay, x1, y1), (bx, by, x2, y2) = lines[i - 1], lines[i]
        try:
            s, _ = np.linalg.solve([[ax, -bx], [ay, -by]], [x2 - x1, y2 - y1])
        except np.linalg.LinAlgError:
            return q
        out.append((x1 + s * ax, y1 + s * ay))
    return np.array(out, np.float32)


def find_grid(bgr: np.ndarray) -> tuple[np.ndarray | None, str]:
    """Corners of the grid area (photo pixels, clockwise from top-left) and how they were found."""
    s = DETECT_W / max(bgr.shape[:2])
    im = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    _, m = cv2.threshold(g, 0, 1, cv2.THRESH_OTSU)
    paper = _largest(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9))))
    if paper.mean() < 0.05:
        return None, "no paper found"
    filled = cv2.morphologyEx(paper.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((41, 41)))
    inner = cv2.erode(filled, np.ones((9, 9))) > 0

    # Grid = dense fine lines: local high-pass energy relative to local brightness.
    raw = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = np.abs(raw - cv2.GaussianBlur(raw, (0, 0), 3)) / (cv2.GaussianBlur(raw, (0, 0), 8) + 1)
    hp[~inner] = 0
    tex = cv2.blur(np.minimum(hp, 0.06), (13, 13))
    # The blank margin is far below the typical grid texture, even where flash or blur fades the grid.
    core = cv2.erode(filled, np.ones((201, 201))) > 0
    level = float(np.median(tex[core])) if core.any() else float(np.median(tex[inner]))
    grid = ((tex > 0.45 * level) & inner).astype(np.uint8)
    grid = cv2.morphologyEx(grid, cv2.MORPH_CLOSE, np.ones((35, 35)))
    grid = _largest(cv2.morphologyEx(grid, cv2.MORPH_OPEN, np.ones((35, 35))))
    if grid.sum() > 0.45 * paper.sum():
        q = _quad(grid)
        if q is not None:
            return q / s, "grid"
    q = _quad(paper)
    return (None, "no outline") if q is None else (q / s, "paper")


def rectify(bgr: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Warp the quad to a PAGE_W x PAGE_H landscape page (180-degree ambiguity remains)."""
    q = _order(np.asarray(quad, np.float32))
    if np.linalg.norm(q[1] - q[0]) < np.linalg.norm(q[2] - q[1]):  # portrait: long side becomes width
        q = np.roll(q, -1, axis=0)
    dst = np.float32([[0, 0], [PAGE_W, 0], [PAGE_W, PAGE_H], [0, PAGE_H]])
    return cv2.warpPerspective(bgr, cv2.getPerspectiveTransform(q, dst), (PAGE_W, PAGE_H),
                               flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)


def upright_from_qr(page: np.ndarray) -> tuple[np.ndarray, bool | None]:
    """Turn the page so the QR code is top right (test pages only). None = QR not located."""
    ok, pts = cv2.QRCodeDetector().detect(page)
    if not ok:
        return page, None
    x, y = pts.reshape(-1, 2).mean(0)
    flip = bool(x < page.shape[1] / 2 and y > page.shape[0] / 2)
    return (cv2.rotate(page, cv2.ROTATE_180) if flip else page), flip


def to_gray(page: np.ndarray) -> np.ndarray:
    """Plain phone-style grey filter (luminance), returned as 3 equal channels."""
    return cv2.cvtColor(cv2.cvtColor(page, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)


def flatten_colour(page: np.ndarray) -> np.ndarray:
    """Colour page with the lighting divided out per channel (white paper becomes white)."""
    return cv2.merge([_flatten(c) for c in cv2.split(page)])


def to_black_white(page: np.ndarray) -> np.ndarray:
    """Scanner look: only dark ink stays, grid and shadows go to white."""
    red = _flatten(page[:, :, 2])  # a red grid is almost invisible in the red channel
    return cv2.cvtColor(np.where(red < 150, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def _flatten(c: np.ndarray) -> np.ndarray:
    small = cv2.resize(c, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    bg = cv2.GaussianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((15, 15))), (0, 0), 8)
    bg = cv2.resize(bg, (c.shape[1], c.shape[0])).astype(np.float32)
    return np.clip(c / np.maximum(bg, 1) * 250, 0, 255).astype(np.uint8)
