import io
import json
import struct
import zlib

import numpy as np
import pytest
from ecg_server import settings
from ecg_server.photo_io import PhotoError, decode_photo, parse_corners
from PIL import Image

from conftest import encode


def test_exif_rotation_is_applied():
    im = np.zeros((40, 80, 3), np.uint8)
    im[:, :40] = 255  # left half white
    exif = Image.Exif()
    exif[0x0112] = 6  # shown after a quarter turn clockwise: the left side goes to the top
    out = decode_photo(encode(im, exif=exif))
    assert out.shape == (80, 40, 3) and out[:35].mean() > 240 and out[45:].mean() < 15


@pytest.mark.parametrize("data", [b"", b"hello", b"\xff\xd8\xff\xe0 broken", b"%PDF-1.4"])
def test_unreadable(data):
    with pytest.raises(PhotoError) as e:
        decode_photo(data)
    assert e.value.status == 400


def test_truncated_photo_is_refused(photo):
    with pytest.raises(PhotoError) as e:
        decode_photo(photo[: len(photo) // 2])
    assert e.value.status == 400


def test_other_formats_are_refused():
    buf = io.BytesIO()
    Image.new("RGB", (50, 50)).save(buf, "GIF")
    with pytest.raises(PhotoError) as e:
        decode_photo(buf.getvalue())
    assert e.value.status == 400


def test_decompression_bomb_is_refused_from_its_header():
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 9000, 9000, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")
    with pytest.raises(PhotoError) as e:
        decode_photo(png)
    assert (e.value.status, e.value.code) == (413, "too_many_pixels")
    huge = png.replace(struct.pack(">II", 9000, 9000), struct.pack(">II", 60000, 60000))
    with pytest.raises(PhotoError):
        decode_photo(huge)


def test_byte_limit(monkeypatch, photo):
    monkeypatch.setattr(settings, "MAX_PHOTO_BYTES", 100)
    with pytest.raises(PhotoError) as e:
        decode_photo(photo)
    assert e.value.status == 413


def test_corners():
    ok = [[10, 10], [90, 12], [88, 70], [8, 72]]
    assert parse_corners(json.dumps(ok), 100, 80).shape == (4, 2)
    assert parse_corners(None, 100, 80) is None
    for bad in ("x", "{}", "5", "null", "[[1,2],[3,4],[5,6]]", "[[1,2],[3,4],[5,6],[7]]", "[[0,0],[1,0],[1,1],[0,1]]",
                "[[NaN,0],[90,0],[90,70],[0,70]]", '[["a",0],[90,0],[90,70],[0,70]]', "[[0,0],[900,0],[900,70],[0,70]]",
                "[[10,10],[88,70],[90,12],[8,72]]", "[1,2,3,4]", "[true,1,2,3]"):
        with pytest.raises(PhotoError) as e:
            parse_corners(bad, 100, 80)
        assert e.value.status == 400, bad
