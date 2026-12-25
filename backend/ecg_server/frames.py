"""Messages between the server and the network process: a JSON header plus numpy arrays (never pickle).

Standard library and numpy only, because the network process runs it with another Python environment.
"""

from __future__ import annotations

import io
import json
import struct
from typing import BinaryIO

import numpy as np


def write(stream: BinaryIO, header: dict, arrays: dict[str, np.ndarray] | None = None) -> None:
    head, buf = json.dumps(header).encode(), io.BytesIO()
    np.savez(buf, **(arrays or {}))
    stream.write(struct.pack("<II", len(head), buf.tell()) + head)
    stream.write(buf.getbuffer())
    stream.flush()


def read(stream: BinaryIO) -> tuple[dict, dict[str, np.ndarray]]:
    a, b = struct.unpack("<II", _exactly(stream, 8))
    header = json.loads(_exactly(stream, a))
    with np.load(io.BytesIO(_exactly(stream, b)), allow_pickle=False) as z:
        return header, {k: z[k] for k in z.files}


def _exactly(stream: BinaryIO, n: int) -> bytes:
    out = stream.read(n)
    if len(out) != n:
        raise EOFError("the other process closed the connection")
    return out
