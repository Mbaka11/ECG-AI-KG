"""Remove stray pixels from the digitiser's class mask, before it is turned into signals.

The network sometimes gives a lead's class to a few pixels far away from its trace: on our test pages
most often aVR, on the QR code. Upstream cuts the mask from the first to the last pixel of a class, so the lead then
looks more than 5 s wide. It is read as a 10 s strip: stretched over 5000 samples, mostly NaN, and
shifted by about 10 mV because the strip's height on the page is used. Without the stray pixels
all three errors disappear. Only numpy, so it can be tested without the network.
"""

from __future__ import annotations

import numpy as np

STRIP = 2  # class of lead II, printed as the 10 s strip: never touched
TOO_WIDE = 1.2  # x the usual width of a lead on this page
GAP = 0.2  # x the usual width (0.5 s): a smaller hole belongs to the trace
MAIN_SHARE = 0.8  # stray = the trace itself still holds at least this share of the lead's columns
MAX_WIDE = 0.25  # more too-wide leads than this: not a 3x4 page or a failed reading, so nothing is changed


def _parts(columns: np.ndarray, gap: float) -> list[np.ndarray]:
    return np.split(columns, np.flatnonzero(np.diff(columns) > gap) + 1)


def _width(columns: np.ndarray) -> int:
    return int(columns[-1] - columns[0] + 1)


def drop_stray_pixels(mask: np.ndarray, strip: int = STRIP) -> np.ndarray:
    """(H, W) class mask, 0 = background -> the same mask without pixels far outside a short lead.

    A lead is changed only when it is too wide AND its longest part has the width of a normal short
    lead, so a real long strip (one part, or several large ones) stays as it is. Anything less clear
    is left to the later repairs (`classify.data.digitised_to_input`, the server's `unstretch`).
    """
    cols = {}
    for c in np.unique(mask):
        if c not in (0, strip):
            cols[c] = np.flatnonzero((mask == c).any(axis=0))
    if not cols:
        return mask
    # Usual width: median over the leads of their longest part. A gap here is a tenth of the page.
    usual = float(np.median([_width(max(_parts(x, mask.shape[1] / 10), key=len)) for x in cols.values()]))
    wide = {c: x for c, x in cols.items() if _width(x) > TOO_WIDE * usual}
    if not wide or len(wide) > MAX_WIDE * len(cols):
        return mask
    out = mask
    for c, x in wide.items():
        main = max(_parts(x, GAP * usual), key=len)
        if len(main) == len(x) or len(main) < MAIN_SHARE * len(x) or _width(main) > TOO_WIDE * usual:
            continue
        if out is mask:
            out = mask.copy()
        away = np.ones(mask.shape[1], bool)
        away[main[0]:main[-1] + 1] = False
        out[(mask == c) & away] = 0
    return out
