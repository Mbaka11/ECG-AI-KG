"""Network process. Started by digitiser.py with the Python of the digitiser environment (torch, nnU-Net).

It loads the networks once, then answers one request at a time on stdin/stdout, so the GPU never gets two
jobs from us. A crash or an out-of-memory error here cannot take the server down.

`--replay FOLDER` is a test mode without the digitiser network: see replay.py.

Operations (see frames.py): `digitise` (page -> signals + class mask) and `patterns` (signals -> patterns).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

from ecg_server import frames

MASK_STEP = 2  # the orientation check does not need the full-size mask


def load_classifier():
    """The classifier, or None and the reason. Without it the server answers "unavailable"."""
    try:
        from ecg_server.classifier import Classifier

        return Classifier(), ""
    except ModuleNotFoundError as e:
        if e.name == "classify":
            return None, "ml/classify is not in this checkout"
        return None, f"ml/classify cannot be used: {type(e).__name__}: {e}"
    except Exception as e:  # noqa: BLE001  missing weights, changed interface: the digitiser must still work
        return None, f"ml/classify cannot be used: {type(e).__name__}: {e}"


def main() -> None:
    # Libraries print to stdout: keep the real one for our messages and send the rest to stderr.
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    inp = sys.stdin.buffer

    if sys.argv[1:2] == ["--replay"]:
        from ecg_server.replay import Replayer

        net = Replayer(Path(sys.argv[2]))
    else:
        from digitise.fast_digitise import Digitiser

        net = Digitiser()
        try:
            net(np.full((1700, 2200, 3), 255, np.uint8))  # the first pass is slow: do it before saying "ready"
        except Exception as e:  # noqa: BLE001  a blank page may fail; a real problem will show on the first photo
            print(f"warm-up: {type(e).__name__}", file=sys.stderr)
    classify, why = load_classifier()
    frames.write(out, {"ready": True, "device": _device(), "classifier": classify is not None,
                       "classifier_detail": why or classify.version})
    while True:
        try:
            req, arrays = frames.read(inp)
        except EOFError:
            return  # the server has stopped
        try:
            if req["op"] == "digitise":
                signals, mask, _ = net(arrays["rgb"])
                step = MASK_STEP
                frames.write(out, {"ok": True, "gpu_mb": _gpu_mb()},
                             {"mask": mask[::step, ::step], **{f"lead_{k}": v for k, v in signals.items()}})
            elif req["op"] == "patterns":
                frames.write(out, {"ok": True, "result": classify(arrays)})
            else:
                frames.write(out, {"ok": False, "error": "unknown operation"})
        except Exception as e:  # noqa: BLE001  one photo that fails must not stop the process
            frames.write(out, {"ok": False, "error": type(e).__name__})


def _device() -> str:
    torch = sys.modules.get("torch")
    if torch is None:
        return "unknown"
    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"


def _gpu_mb() -> float:
    torch = sys.modules.get("torch")
    return round(torch.cuda.max_memory_reserved() / 2**20) if torch and torch.cuda.is_available() else 0.0


if __name__ == "__main__":
    main()
