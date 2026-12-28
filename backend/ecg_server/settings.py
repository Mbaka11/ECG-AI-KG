"""Limits and paths. Paths can be changed with environment variables; the bind address cannot."""

from __future__ import annotations

import os
import sys
from pathlib import Path

HOST = "127.0.0.1"  # contract section 4: never reachable from the network
PORT = int(os.environ.get("ECG_SERVER_PORT", "8000"))

MAX_PHOTO_BYTES = 20 * 1024 * 1024
MAX_BODY_BYTES = MAX_PHOTO_BYTES + 64 * 1024  # room for the multipart envelope and `corners`
MAX_PIXELS = 60_000_000  # a 48 MP phone photo passes, a decompression bomb does not
MAX_REQUESTS = 4  # one analysed, the others waiting for the GPU; more get 503

REPO = Path(__file__).resolve().parents[2]
ML_DIR = REPO / "ml"
# The data folder is never in git: beside the repository or, as before, inside it (same rule as ml/digitise/data_dir.py).
# A git worktree has neither: set ECG_DATA_DIR.
_BESIDE = REPO.parent / "data"
DATA_DIR = Path(os.environ.get("ECG_DATA_DIR") or (
    _BESIDE if not (REPO / "data").is_dir() and (_BESIDE / "third_party/ECG-Digitiser").is_dir() else REPO / "data"))
DIGITISER_DIR = Path(os.environ.get("ECG_DIGITISER_DIR", DATA_DIR / "third_party/ECG-Digitiser"))
# decision.json and weights. The first model is still in data/classifier: set ECG_CLASSIFIER_DIR to go back to it.
CLASSIFIER_DIR = Path(os.environ.get("ECG_CLASSIFIER_DIR", DATA_DIR / "classifier_v2"))
_VENV = DATA_DIR / "third_party/venv-digitiser"
WORKER_PYTHON = Path(os.environ.get(
    "ECG_DIGITISER_PYTHON", _VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")))
WEIGHTS = DIGITISER_DIR / ("models/M3/nnUNet_results/Dataset500_Signals/nnUNetTrainer__nnUNetPlans__2d/"
                           "fold_all/checkpoint_final.pth")

START_TIMEOUT_S = float(os.environ.get("ECG_START_TIMEOUT", "180"))  # raise it when the disk is slow or busy
CALL_TIMEOUT_S = float(os.environ.get("ECG_DIGITISER_TIMEOUT", "120"))  # raise it on a computer without GPU
