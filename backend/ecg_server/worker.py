"""Network process. Started by digitiser.py with the Python of the digitiser environment (torch, nnU-Net).

It loads the networks once, then answers one request at a time on stdin/stdout, so the GPU never gets two
jobs from us. A crash or an out-of-memory error here cannot take the server down.

Operations (see frames.py): `digitise` (page -> signals + class mask) and `patterns` (signals -> patterns).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frames  # noqa: E402

MASK_STEP = 2  # the orientation check does not need the full-size mask


def load_classifier():
    """Expected interface of ml/classify, not on main yet (see backend/README.md):

    classify.classify_signals(signals: {lead: mV}, fs: int) ->
        {"status": "ok" | "not_enough_leads", "version": str,
         "patterns": [{"code": str, "probability": float, "above_threshold": bool}]}
    """
    try:
        from classify import classify_signals
    except ImportError as e:
        missing = isinstance(e, ModuleNotFoundError) and e.name == "classify"
        return None, "ml/classify is not installed" if missing else f"ml/classify cannot be used: {e}"
    return classify_signals, ""


def main() -> None:
    # Libraries print to stdout: keep the real one for our messages and send the rest to stderr.
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    inp = sys.stdin.buffer

    from digitise.fast_digitise import Digitiser

    net = Digitiser()
    classify, why = load_classifier()
    frames.write(out, {"ready": True, "device": _device(), "classifier": classify is not None, "classifier_detail": why})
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
                frames.write(out, {"ok": True, "result": classify(arrays, req["fs"])})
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
