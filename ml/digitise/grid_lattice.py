"""Find the ECG grid from its own lines, whatever the table looks like.

`crop_page.find_grid` starts from "bright sheet on a darker table". Here the table does not matter:

1. seed: a patch whose pattern repeats in two directions, with the spacing of ECG squares (tile joints are
   much wider apart, cloth threads much closer, wood grain runs in one direction only);
2. grow: number the lines, predict the next ones from those already seen, keep those that are really there,
   and fit a smooth map (line numbers -> photo) to them;
3. ends: follow the lines that cross each side until they stop.

The answer is None unless all four ends are seen inside the photo: a part of a grid is never returned.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

MIN_STEP, MAX_STEP = 8, 60  # distance between two grid lines, in pixels of a 2000-pixel photo
MIN_CELLS = 15  # an ECG page has at least this many squares on each side
PRESENT = 0.35  # share of a line that must be seen; the rest may be under a text box, a QR code, a finger
MIN_FILLED = 0.9  # share of the pieces of line that must be seen; flat pages 0.94 or more, folded ones 0.86 or less
SEED = 160  # patch size for the seed
ACROSS = np.linspace(-0.5, 0.5, 21)  # positions across a line, in squares
ALONG = np.linspace(-0.4, 0.4, 7)  # positions along a piece of line one square long


@dataclass
class Lattice:
    quad: np.ndarray  # clockwise corners, in the pixels of the image given
    cells: tuple[float, float]  # squares along the two directions
    filled: float  # share of the expected pieces of line that are really there


def line_image(bgr: np.ndarray) -> np.ndarray:
    """Thin dark lines relative to the local brightness. Green: red grids are darkest there."""
    g = bgr[:, :, 1].astype(np.float32)
    ink = (cv2.GaussianBlur(g, (0, 0), 4) - cv2.GaussianBlur(g, (0, 0), 0.7)) / (cv2.GaussianBlur(g, (0, 0), 8) + 4)
    return np.clip(ink, -0.05, 0.12)


def _seeds(ink: np.ndarray, count: int = 6) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Patches that repeat along two directions: (centre, step 1, step 2), best first."""
    win = np.outer(np.hanning(SEED), np.hanning(SEED)).astype(np.float32)

    def repeat(p: np.ndarray) -> np.ndarray:
        return np.fft.fftshift(np.fft.irfft2(np.abs(np.fft.rfft2(p)) ** 2))

    r = MAX_STEP + 4
    cut = slice(SEED // 2 - r, SEED // 2 + r + 1)
    norm = repeat(win)[cut, cut]
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    dist = np.hypot(x, y)
    ring = (dist >= MIN_STEP) & (dist <= MAX_STEP) & ((y > 0) | ((y == 0) & (x > 0)))
    found = []
    for y0 in range(0, ink.shape[0] - SEED + 1, 3 * SEED // 4):
        for x0 in range(0, ink.shape[1] - SEED + 1, 3 * SEED // 4):
            p = np.minimum(ink[y0:y0 + SEED, x0:x0 + SEED], 0.06)
            if p.std() < 0.002:
                continue
            a = repeat((p - p.mean()) * win)[cut, cut] / norm
            a = (a / a[r, r]).astype(np.float32)
            peak = ring & (a >= cv2.dilate(a, np.ones((5, 5)))) & (a > 0.15)
            ys, xs = np.nonzero(peak)
            if len(ys) < 2:
                continue
            v, d = a[ys, xs], np.stack([xs, ys], 1) - float(r)
            keep = v > 0.75 * v.max()
            v, d = v[keep], d[keep]
            order = np.argsort(np.hypot(*d.T))
            u = d[order[0]]
            for k in order[1:]:
                w = d[k]
                sine = abs(u[0] * w[1] - u[1] * w[0]) / (np.hypot(*u) * np.hypot(*w))
                if sine > 0.8 and np.hypot(*w) < 1.7 * np.hypot(*u):
                    found.append((float(min(v[order[0]], v[k])), np.array([x0, y0]) + SEED / 2, u, w))
                    break
    found.sort(key=lambda f: -f[0])
    return [f[1:] for f in found[:count]]


class _Map:
    """Line numbers (i, j) -> photo: a flat page in perspective, plus a gentle curve once enough is seen."""

    def __init__(self, ij: np.ndarray, xy: np.ndarray):
        self.mid, self.size = ij.mean(0), np.ptp(ij, axis=0).max() / 2 + 1e-6
        n = (ij - self.mid) / self.size
        some = slice(None, None, 1 + len(n) // 1500)  # enough for eight numbers, and fast
        self.h, _ = cv2.findHomography(n[some].astype(np.float64), xy[some].astype(np.float64), cv2.RANSAC, 4.0)
        self.c = None
        if self.h is None:
            return
        left = xy - self._flat(n)
        ok = np.hypot(*left.T) < 12
        if ok.sum() > 150:
            t = self._terms(n[ok])
            self.c = np.linalg.solve(t.T @ t + 1e-3 * len(t) * np.eye(t.shape[1]), t.T @ left[ok])

    def _flat(self, n: np.ndarray) -> np.ndarray:
        return cv2.perspectiveTransform(n.reshape(-1, 1, 2).astype(np.float64), self.h).reshape(n.shape)

    @staticmethod
    def _terms(n: np.ndarray) -> np.ndarray:
        x, y = np.clip(n, -1.3, 1.3).T
        return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y, x**3, x * x * y, x * y * y, y**3], 1)

    def __call__(self, ij: np.ndarray) -> np.ndarray:
        n = (np.asarray(ij, np.float64) - self.mid) / self.size
        flat = n.reshape(-1, 2)
        out = self._flat(flat)
        if self.c is not None:
            out = out + self._terms(flat) @ self.c
        return out.reshape(n.shape)


def _read(ink: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Values at photo positions; NaN outside the photo."""
    f = xy.reshape(xy.shape[0], -1, 2).astype(np.float32)
    v = cv2.remap(ink, f[..., 0], f[..., 1], cv2.INTER_LINEAR, borderValue=float("nan"))
    return v.reshape(xy.shape[:-1])


def _pieces(ink: np.ndarray, m: _Map, i: np.ndarray, j: np.ndarray, axis: int) -> tuple[np.ndarray, np.ndarray]:
    """Pieces of line, one square long, centred on (i, j) and running along `axis`.

    Returns the contrast of each piece (line minus the paper beside it) and where it is, in squares, across.
    """
    node = np.stack([i.ravel(), j.ravel()], 1).astype(float)
    step = np.eye(2)[axis] / 2
    along, across = (m(node + s) - m(node - s) for s in (step, step[::-1]))  # the map is straight within a square
    p = m(node)[:, None, None] + ACROSS[:, None, None] * across[:, None, None] + ALONG[:, None] * along[:, None, None]
    prof = _read(ink, p).mean(2)
    near = np.abs(ACROSS) < 0.23
    top = np.where(np.isnan(prof), -1, prof)
    k = np.flatnonzero(near)[np.argmax(top[:, near], 1)]
    contrast = prof[np.arange(len(k)), k] - np.median(prof, 1)
    return np.nan_to_num(contrast, nan=-1.0).reshape(i.shape), ACROSS[k].reshape(i.shape)


def _run(ok: np.ndarray, start: int) -> tuple[int, int]:
    """First and last index of the run of True around `start`; one bad line between good ones is allowed."""
    a = b = start
    while b + 1 < len(ok) and (ok[b + 1] or ok[b + 2:b + 4].sum() == 2):
        b += 1
    while a > 0 and (ok[a - 1] or (a >= 3 and ok[a - 3:a - 1].all())):
        a -= 1
    return a, b


def _there(line: np.ndarray, crossing: np.ndarray) -> np.ndarray:
    """Is each line of the grid there? Under a text box little of it is left, but the lines that cross it
    still pass beside the box. In a blank margin there is neither.
    """
    return (line > PRESENT) | ((line > 0.15) & (crossing > 0.15))


def _grow(ink: np.ndarray, centre: np.ndarray, u: np.ndarray, v: np.ndarray):
    """Map and first/last line numbers of the grid around a seed, or None."""
    # Phase: where the lines pass, in fractions of a square.
    t = np.linspace(-2.5, 2.5, 101)
    a, b = np.meshgrid(t, t, indexing="ij")
    val = np.nan_to_num(_read(ink, centre + a[..., None] * u + b[..., None] * v))
    fold = np.arange(100) % 20
    pi = np.bincount(fold, val.mean(1)[:100]).argmax() / 20
    pj = np.bincount(fold, val.mean(0)[:100]).argmax() / 20
    origin = centre + (pi - 0.5) * u + (pj - 0.5) * v  # t starts at -2.5: a line sits at -0.5 + phase
    ij = np.stack(np.meshgrid(np.arange(-2, 3), np.arange(-2, 3), indexing="ij"), -1).reshape(-1, 2).astype(float)
    m = _Map(ij, origin + ij @ np.stack([u, v]))
    lo, hi, last = np.array([-2, -2]), np.array([2, 2]), None
    for _ in range(24):
        if m.h is None:
            return None
        g = np.maximum(2, (0.25 * (hi - lo)).astype(int))
        lo2, hi2 = lo - g, hi + g
        if (hi2 - lo2).max() > 175:  # far more squares than any ECG page
            return None
        I, J = np.meshgrid(np.arange(lo2[0], hi2[0] + 1), np.arange(lo2[1], hi2[1] + 1), indexing="ij")
        # c0: pieces along i (lines of constant j), one per node and centred on it; c1: the other direction.
        c0, o0 = _pieces(ink, m, I, J, 0)
        c1, o1 = _pieces(ink, m, I, J, 1)
        core = (slice(g[0], -g[0]), slice(g[1], -g[1]))
        t0, t1 = 0.35 * np.median(c0[core]), 0.35 * np.median(c1[core])
        if min(t0, t1) < 0.0015:
            return None
        s0, s1 = (c0 > t0) & (np.abs(o0) < 0.2), (c1 > t1) & (np.abs(o1) < 0.2)
        mid = (np.array(I.shape) // 2)
        rows = _there(s0[core[0], :].mean(0), s1[core[0], :].mean(0))
        cols = _there(s1[:, core[1]].mean(1), s0[:, core[1]].mean(1))
        a0, b0 = _run(cols, mid[0])
        a1, b1 = _run(rows, mid[1])
        lo, hi = lo2 + [a0, a1], lo2 + [b0, b1]
        if (hi - lo).min() < 3:
            return None
        seen = np.zeros(I.shape, bool)
        seen[a0:b0 + 1, a1:b1 + 1] = True
        good = seen & s0 & s1
        if good.sum() < 12:
            return None
        nodes = np.stack([I, J], -1)[good].astype(float)
        m = _Map(nodes, m(nodes + np.stack([o1[good], o0[good]], -1)))
        now = (*lo, *hi)
        if now == last:
            filled = float((s0[seen].mean() + s1[seen].mean()) / 2)
            return m, lo, hi, filled
        last = now
    return None


def _end(ink: np.ndarray, m: _Map, lo: np.ndarray, hi: np.ndarray, axis: int, side: int) -> float | None:
    """Where the lines that cross a side stop (a line number, with decimals); None if it is not seen.

    Read separately in five parts of the side. The grid goes on as long as two parts show it: the others may be
    under a text box.
    """
    last = (hi if side > 0 else lo)[axis]
    d = np.arange(-3, 1.5, 0.1)
    other = np.arange(lo[1 - axis], hi[1 - axis] + 1).astype(float)
    p = np.empty((len(other), len(d), len(ACROSS), 2))
    p[..., axis] = (last + side * d)[:, None]
    p[..., 1 - axis] = other[:, None, None] + ACROSS
    v = _read(ink, m(p))
    if np.isnan(v).any():
        return None  # the photo ends here
    prof = np.stack([part.mean(0) for part in np.array_split(v, 5)])  # part, distance, across
    c = prof[:, :, np.abs(ACROSS) < 0.08].max(2) - np.median(prof, 2)
    c = np.stack([np.convolve(np.pad(k, 1, mode="edge"), np.ones(3) / 3, mode="valid") for k in c])
    on = (c > 0.5 * np.median(c[:, d < -0.2])).sum(0) >= 2
    off = np.flatnonzero(~on & (d > 0.05))
    return float(last + side * (d[off[0]] - 0.05)) if len(off) else None


def _again(ink: np.ndarray, m: _Map, lo: np.ndarray, hi: np.ndarray, axis: int, side: int) -> bool:
    """Do the lines of this grid come back further out, beyond a gap (glare, a pen, a fold)?"""
    far = (hi if side > 0 else lo)[axis] + side * np.arange(2, 15)
    other = np.arange(lo[1 - axis], hi[1 - axis] + 1)
    grid = np.meshgrid(far, other, indexing="ij")
    i, j = grid if axis == 0 else grid[::-1]
    there = []
    for a in (0, 1):
        contrast, offset = _pieces(ink, m, i, j, a)
        offset = offset - np.median(offset, 1, keepdims=True)  # the map drifts a little this far out
        there.append(((contrast > 0.015) & (np.abs(offset) < 0.12)).mean(1))
    both = np.minimum(*there) > 0.5
    return bool((both[:-1] & both[1:]).any())


def find_lattice(bgr: np.ndarray, debug: list | None = None) -> Lattice | None:
    """The whole ECG grid of a photo about 2000 pixels wide, or None."""
    say = (debug if debug is not None else []).append
    ink = line_image(bgr)
    seeds = _seeds(ink)
    say(f"{len(seeds)} seeds")
    # Where all lines look alike the pattern repeats every 1 or 2 mm: also try the 5 mm squares.
    for c, u, v in [(c, k * u, k * v) for c, u, v in seeds for k in (1, 2.5, 5) if k * np.hypot(*u) < MAX_STEP]:
        got = _grow(ink, c, u, v)
        if got is None:
            say("no growth")
            continue
        m, lo, hi, filled = got
        if (hi - lo).min() < MIN_CELLS or filled < MIN_FILLED:
            say(f"rejected {hi - lo} {filled:.2f}")
            continue
        ends = [_end(ink, m, lo, hi, ax, sd) for ax, sd in ((0, -1), (0, 1), (1, -1), (1, 1))]
        if any(e is None for e in ends):
            say(f"open {[e is None for e in ends]} {hi - lo} {filled:.2f}")
            return None
        again = [_again(ink, m, lo, hi, ax, sd) for ax, sd in ((0, -1), (0, 1), (1, -1), (1, 1))]
        i0, i1, j0, j1 = ends
        say(f"cells {i1 - i0:.1f} {j1 - j0:.1f} filled {filled:.2f} again {again}")
        if any(again):
            return None
        q = m(np.array([[i0, j0], [i1, j0], [i1, j1], [i0, j1]]))
        return Lattice(q.astype(np.float32), (i1 - i0, j1 - j0), filled)
    return None
