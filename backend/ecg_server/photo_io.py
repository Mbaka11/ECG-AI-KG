"""Safe decoding of an uploaded photo, in memory only."""

from __future__ import annotations

import io
import json
import math
import warnings

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import settings


class PhotoError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def decode_photo(data: bytes) -> np.ndarray:
    """JPEG or PNG bytes -> BGR uint8, EXIF rotation applied. The type is read from the content, not the name."""
    if len(data) > settings.MAX_PHOTO_BYTES:
        raise PhotoError(413, "too_large", "The photo is larger than 20 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)  # our own limit is just below
            im = Image.open(io.BytesIO(data), formats=("JPEG", "PNG"))
        if im.width * im.height > settings.MAX_PIXELS:  # known from the header, nothing decoded yet
            raise PhotoError(413, "too_many_pixels", "The photo has too many pixels.")
        im = ImageOps.exif_transpose(im)
        rgb = np.asarray(im.convert("RGB"))
    except PhotoError:
        raise
    except Exception as e:  # Pillow raises many types on damaged files
        raise PhotoError(400, "unreadable_image", "The file is not a readable JPEG or PNG image.") from e
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def parse_corners(text: str | None, width: int, height: int) -> np.ndarray | None:
    """The `corners` field -> 4x2 float32, or None when absent."""
    if text is None or not text.strip():
        return None
    bad = PhotoError(400, "bad_corners", "corners must be four [x, y] points around the grid, inside the photo.")
    try:
        pts = json.loads(text)
        if len(pts) != 4 or any(len(p) != 2 for p in pts):
            raise bad
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for p in pts for v in p):
            raise bad
    except (ValueError, TypeError, KeyError, RecursionError) as e:
        raise bad from e
    q = np.array(pts, np.float32)
    # The automatic corners may lie a little outside the photo (a hidden corner), and the app can send them back.
    size = np.array([width, height])
    inside = (q >= -0.1 * size).all() and (q <= 1.1 * size).all()
    if not inside or not cv2.isContourConvex(q) or cv2.contourArea(q) < 0.01 * width * height:
        raise bad
    return q
