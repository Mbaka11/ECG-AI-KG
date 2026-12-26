"""Find the ECG grid in a phone photo and rectify it to a flat, upright page (no background).

First method: paper mask (bright sheet on a darker background) -> grid area inside it (fine-line texture,
so it also works on black-and-white pages) -> beyond a hard shadow if there is one -> four fitted
sides -> perspective warp. On a light table there is no "darker background": when the sides found are not
credible (`_sides`), `grid_lattice` looks for the grid lines themselves instead. No answer is better than
a wrong one.

A sheet found this way can still be upside down. `upright_from_qr` fixes that for our printed test
pages only: real ECG strips have no QR code, so the app needs another cue (EXIF, lead labels).

Needs opencv (digitiser venv). Used by notebooks/04_phone_photos.ipynb.
"""

from __future__ import annotations

import cv2
import numpy as np

from digitise.grid_lattice import find_lattice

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


def _solid(mask: np.ndarray, square: int = 35) -> np.ndarray:
    """Fill the squares between the grid lines, then drop what is thinner than a few squares."""
    m = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((square, square)))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((35, 35)))


def _beyond_shadow(texture: np.ndarray, grid: np.ndarray) -> np.ndarray | None:
    """Corners of the whole grid when `grid` is only its lit part, else None.

    A hard shadow splits the sheet into a bright and a dark part, and the paper mask keeps one of
    them. The texture is relative to the local brightness, so it does not see the shadow: the same
    patch of fine lines simply goes on, up to the blank margin. It is trusted only if it is a clean
    four-sided shape; without a margin it runs into the table and nothing is concluded.
    """
    size = int(grid.sum())
    for square in (35, 25, 15, 9) if size else ():  # a margin narrower than `square` would be filled
        _, lab = cv2.connectedComponents(_solid(texture, square), connectivity=4)
        ids = np.bincount(lab[grid])
        ids[0] = 0
        if ids.max() < 0.8 * size:
            return None
        cs, _ = cv2.findContours((lab == int(np.argmax(ids))).astype(np.uint8), cv2.RETR_EXTERNAL,
                                 cv2.CHAIN_APPROX_NONE)
        whole = cv2.drawContours(np.zeros(grid.shape, np.uint8), cs, -1, 1, cv2.FILLED)
        area = int(whole.sum())
        if area < 1.02 * size:  # nothing more to find: no shadow
            return None
        if whole[[0, -1]].any() or whole[:, [0, -1]].any():  # joined to the table
            continue
        q = _quad(whole)
        if q is None or not cv2.isContourConvex(q):
            continue
        shape = cv2.fillConvexPoly(np.zeros(grid.shape, np.uint8), np.round(q).astype(np.int32), 1)
        if int((whole & shape).sum()) > 0.95 * max(area, int(shape.sum())):
            return q
    return None


GOES_ON = 0.8  # likeness of the lines on both sides of an edge; good crops 0.79 at most, most cut ones 0.86 or more


def _goes_on(raw: np.ndarray, texture: np.ndarray, blank: float, q: np.ndarray) -> float:
    """Highest likeness (0-1), over the four sides, of the fine lines just inside and just outside.

    Beyond the true edge of a grid there is blank paper or a table. If the same lines (same spacing and
    direction, compared by their spectrum) go on there, the side is not an edge: a shadow, for example.
    A side followed by a blank band (texture below `blank`) is a real edge, even if another ECG page
    sticks out from under this one.
    """
    size, half = 96, 48
    lines = (raw - cv2.GaussianBlur(raw, (0, 0), 3)) / (cv2.GaussianBlur(raw, (0, 0), 8) + 1)
    lines = np.clip(lines, -0.06, 0.06)
    window = np.outer(np.hanning(size), np.hanning(size))

    def spectrum(centre: np.ndarray) -> np.ndarray | None:
        x, y = (int(round(float(v))) - half for v in centre)
        if x < 0 or y < 0 or x + size > raw.shape[1] or y + size > raw.shape[0]:
            return None
        patch = lines[y:y + size, x:x + size]
        f = np.abs(np.fft.rfft2((patch - patch.mean()) * window))
        f[:3, :3] = f[-2:, :3] = 0  # slow changes of brightness
        return f / (np.linalg.norm(f) + 1e-9)

    q, best = _order(np.asarray(q, np.float32)), 0.0
    for i in range(4):
        a, d = q[i], q[(i + 1) % 4] - q[i]
        out = np.array([d[1], -d[0]]) / (np.linalg.norm(d) + 1e-9)  # outwards: corners are clockwise
        along = np.linspace(0.12, 0.88, 60)[:, None]
        x, y = np.round(a + along * d + np.arange(12, half + 10)[:, None, None] * out).astype(int).transpose(2, 0, 1)
        inside = (x >= 0) & (y >= 0) & (x < raw.shape[1]) & (y < raw.shape[0])
        if not inside.all():
            continue
        bands = np.convolve(texture[y, x].mean(1), np.ones(12) / 12, mode="valid")
        if bands.min() < blank:
            continue
        like = []
        for t in np.linspace(0.12, 0.88, 9):
            pair = [spectrum(a + t * d + k * (half + 10) * out) for k in (1, -1)]
            if pair[0] is not None and pair[1] is not None:
                like.append(float((pair[0] * pair[1]).sum()))
        if len(like) >= 5:
            best = max(best, float(np.median(like)))
    return best


def _sides(texture: np.ndarray, q: np.ndarray) -> tuple[float, float]:
    """Share (0-1) of the worst side with grid just inside it, and with a blank band just outside it.

    On dark tables: inside 0.94 or more, outside 0.93 or more (50 photos).
    """
    h, w = texture.shape
    q = np.asarray(q, np.float32)
    if not np.abs(q).max() < 4 * max(h, w):  # two almost parallel sides, or not a number
        return 0.0, 0.0
    q = _order(q)
    middle = q.mean(0) + 0.7 * (q - q.mean(0))
    core = cv2.fillConvexPoly(np.zeros((h, w), np.uint8), np.round(middle).astype(np.int32), 1) > 0
    if not core.any():
        return 0.0, 0.0
    blank = 0.45 * float(np.median(texture[core]))
    worst_in = worst_out = 1.0
    t = np.linspace(0.03, 0.97, 80)[:, None]
    for i in range(4):
        a, d = q[i], q[(i + 1) % 4] - q[i]
        out = np.array([d[1], -d[0]]) / (np.linalg.norm(d) + 1e-9)

        def band(first: int, last: int) -> np.ndarray:
            x, y = np.round(a + t * d + np.arange(first, last)[:, None, None] * out).astype(int).transpose(2, 0, 1)
            ok = (x >= 0) & (y >= 0) & (x < w) & (y < h)
            return np.where(ok, texture[y.clip(0, h - 1), x.clip(0, w - 1)], 0)

        inside = np.median(band(-41, -11), 0) > blank  # median: the edge of the paper is not a grid
        outside = cv2.blur(band(8, 28).astype(np.float32), (1, 8))[4:-4].min(0) < blank
        worst_in, worst_out = min(worst_in, float(inside.mean())), min(worst_out, float(outside.mean()))
    return worst_in, worst_out


def _table_is_dark(raw: np.ndarray, q: np.ndarray) -> bool:
    """Is most of what surrounds the page far darker than the page?"""
    def fill(k: float) -> np.ndarray:
        c = q.mean(0)
        return cv2.fillConvexPoly(np.zeros(raw.shape, np.uint8), np.round(c + k * (q - c)).astype(np.int32), 1) > 0

    page, around = fill(1.0), ~fill(1.35)
    if not page.any() or around.mean() < 0.02:
        return False
    return bool(np.percentile(raw[around], 75) < 0.4 * np.median(raw[page]))


def find_grid(bgr: np.ndarray) -> tuple[np.ndarray | None, str]:
    """Corners of the grid area (photo pixels, clockwise from top-left) and how they were found.

    "grid": bright sheet on a darker table. "grid lines": from the lines themselves, any table.
    No corners when neither gives four credible sides, or when the grid clearly goes on beyond the area
    found: a part of a page looks like a page, but its time axis and its leads would be wrong.
    """
    s = DETECT_W / max(bgr.shape[:2])
    im = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    raw = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # Grid = dense fine lines: local high-pass energy relative to local brightness.
    hp = np.abs(raw - cv2.GaussianBlur(raw, (0, 0), 3)) / (cv2.GaussianBlur(raw, (0, 0), 8) + 1)
    texture = cv2.blur(np.minimum(hp, 0.06), (13, 13))
    q, how = _on_darker_table(im, raw, hp, texture)
    inside, outside = (0.0, 0.0) if q is None else _sides(texture, q)
    if inside > 0.85 and outside > 0.9:
        return q / s, how
    lines = find_lattice(im)
    if lines is None:
        if inside > 0.3 and outside > 0.9 and _table_is_dark(raw, q):
            return q / s, how  # a folded sheet on a dark table: sides are not straight, the quality check says so
        return None, how if q is None else "no credible sides"
    page = _order(lines.quad)
    if q is not None and np.linalg.norm(_order(q) - page, axis=1).max() < 0.01 * DETECT_W:
        return q / s, how  # both agree
    inside = cv2.fillConvexPoly(np.zeros(raw.shape, np.uint8), np.round(page).astype(np.int32), 1) > 0
    if _goes_on(raw, texture, 0.45 * float(np.median(texture[inside])), page) > GOES_ON:
        return None, "only a part of the grid"
    return page / s, "grid lines"


def _on_darker_table(im: np.ndarray, raw: np.ndarray, hp: np.ndarray,
                     everywhere: np.ndarray) -> tuple[np.ndarray | None, str]:
    """First method, in pixels of the reduced photo `im`."""
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    _, m = cv2.threshold(g, 0, 1, cv2.THRESH_OTSU)
    paper = _largest(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9))))
    if paper.mean() < 0.05:
        return None, "no paper found"
    filled = cv2.morphologyEx(paper.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((41, 41)))
    inner = cv2.erode(filled, np.ones((9, 9))) > 0

    hp = np.where(inner, hp, 0)
    tex = cv2.blur(np.minimum(hp, 0.06), (13, 13))
    # The blank margin is far below the typical grid texture, even where flash or blur fades the grid.
    core = cv2.erode(filled, np.ones((201, 201))) > 0
    level = float(np.median(tex[core])) if core.any() else float(np.median(tex[inner]))
    grid = _largest(_solid((tex > 0.45 * level) & inner))
    q = _beyond_shadow(everywhere > 0.45 * level, grid)
    if q is None and grid.sum() > 0.45 * paper.sum():
        q = _quad(grid)
    if q is not None:
        return (None, "only a part of the grid") if _goes_on(raw, everywhere, 0.45 * level, q) > GOES_ON else (q, "grid")
    q = _quad(paper)
    return (None, "no outline") if q is None else (q, "paper")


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
