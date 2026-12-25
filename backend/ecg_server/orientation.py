"""Which way up is the page? Works without the QR code of our test pages.

The network recognises the leads from the print (names and shapes) and still names them correctly on a page
that is upside down, so where it finds each lead tells which way the page is turned. Paper ECGs with several leads
are read column by column (I, II, III, aVR, ... V6): on an upright page a later lead is to the right of an
earlier one or, in the same column, below it. Upside down, every pair is reversed.

One network pass is enough for an upright page. Only when the pairs say "upside down" or are not clear is the
page turned and read again; the reading with the better order is kept.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .page import flatten, landscape, turned
from .safety import LEADS

SURE = 0.5         # share of pairs in the right order minus share in the wrong order
MIN_LEADS = 4
SAME_COLUMN = 0.08  # of the page width
STRIP_WIDTH = 0.4   # a lead wider than this is the long rhythm strip, which is outside the columns
MIN_PIXELS = 30


@dataclass(frozen=True)
class UprightReading:
    signals: dict[str, np.ndarray]
    corners: np.ndarray   # clockwise from the top-left of the page as it is read
    order: float          # +1 = leads in reading order, -1 = all reversed, 0 = cannot tell
    upright_sure: bool


def reading_order(mask: np.ndarray) -> float:
    """From +1 (upright) to -1 (upside down); 0 when too few leads were found."""
    h, w = mask.shape
    found = []
    for value in range(1, len(LEADS) + 1):
        ys, xs = np.nonzero(mask == value)
        if len(ys) >= MIN_PIXELS and len(np.unique(xs)) < STRIP_WIDTH * w:
            found.append((np.median(xs) / w, np.median(ys) / h))
    if len(found) < MIN_LEADS:
        return 0.0
    votes = []
    for i, (xa, ya) in enumerate(found):
        for xb, yb in found[i + 1:]:
            votes.append(np.sign(xb - xa if abs(xb - xa) > SAME_COLUMN else yb - ya))
    return float(np.mean(votes))


def read_upright(network, bgr: np.ndarray, quad: np.ndarray) -> UprightReading:
    """Flatten, read, and read again upside down unless the first reading is clearly upright."""
    q = landscape(quad)
    best = _read(network, bgr, q)
    if best.order < SURE:
        other = _read(network, bgr, turned(q))
        if other.order > best.order:
            best = other
    return best


def _read(network, bgr: np.ndarray, quad: np.ndarray) -> UprightReading:
    r = network.read_page(flatten(bgr, quad))
    order = reading_order(r.mask)
    return UprightReading(r.signals, quad, order, order >= SURE)
