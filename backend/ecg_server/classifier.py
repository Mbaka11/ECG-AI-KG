"""Adapter to the disease-pattern classifier (ml/classify). Runs inside the network process, which has torch.

`classify.predict.predict_page` loads the models on every call and reads them from its own checkout. Here they are
loaded once, from ECG_CLASSIFIER_DIR.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

# "NORM" is an output of the model but never a finding: it is dropped here, so nothing after this point can
# show it or lower an urgency with it (contract rule 4).
PATTERNS = ("MI", "STTC", "CD", "HYP", "AFIB")
RHYTHM_ONLY = ("AFIB",)  # all that may be said with fewer than 12 leads (docs/safety/INTENDED_USE.md, 4.4)
THRESHOLDS = ("photo", "f1")  # which set of decision.json; the default of ml/classify


class Classifier:
    def __init__(self, folder: Path | None = None):
        import torch
        from classify.data import CLASSES, digitised_to_input
        from classify.evaluate import usable_leads
        from classify.train import load_model, predict

        folder = folder or Path(os.environ["ECG_CLASSIFIER_DIR"])
        decision = json.loads((folder / "decision.json").read_text())
        self._thresholds = decision["thresholds"][THRESHOLDS[0]][THRESHOLDS[1]]
        self._models = [load_model(name, folder) for name in decision["models"]]
        self._torch, self._classes, self._predict = torch, CLASSES, predict
        self._to_input, self._usable = digitised_to_input, usable_leads
        self.version = "+".join(decision["models"]) + f" ({THRESHOLDS[1]} thresholds)"

    def __call__(self, signals: dict[str, np.ndarray]) -> dict:
        """{lead: mV at 500 Hz, NaN where nothing was read} -> status, version and patterns."""
        mv, mask = self._to_input(signals)
        batch = self._torch.from_numpy(mv[None]), self._torch.from_numpy(mask[None])
        p = np.mean([self._predict(m, *batch)[0] for m in self._models], axis=0)
        return {**answer(dict(zip(self._classes, map(float, p))), self._thresholds, int(self._usable(mask).sum())),
                "version": self.version}


def answer(probability: dict[str, float], thresholds: dict[str, float], n_leads: int) -> dict:
    enough = n_leads == 12
    return {"status": "ok" if enough else "not_enough_leads",
            "patterns": [{"code": c, "probability": round(probability[c], 3),
                          "above_threshold": probability[c] >= thresholds[c]}
                         for c in (PATTERNS if enough else RHYTHM_ONLY)]}
