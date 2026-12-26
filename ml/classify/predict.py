"""Classify one digitised 3x4 page and print cautious wording.

    python -m classify.predict data/photo_work/sig/crop/IMG_9046.npz      (paths from the current folder)

Research output, not a diagnosis. The absence of a finding is never reported as a normal ECG.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch

from classify.data import CLASSES, OUT, digitised_to_input, encode_demo
from classify.evaluate import ensemble, usable_leads

WORDING = {
    "MI": "Pattern suggestive of myocardial infarction (recent or old; the model cannot tell which)",
    "STTC": "Pattern suggestive of ST/T-wave changes",
    "CD": "Pattern suggestive of a conduction disturbance",
    "HYP": "Pattern suggestive of hypertrophy",
    "AFIB": "Suspected atrial fibrillation",
}
NO_FINDING = "No pattern flagged by this model. This does not rule out heart disease."
NOTE = "Research output, decision support only. Not a diagnosis; a clinician must read the ECG."


def describe(prob: dict[str, float], thresholds: dict[str, float], n_leads: int) -> dict:
    """Findings above threshold. With fewer than 12 usable leads only the rhythm finding is allowed
    (docs/safety/INTENDED_USE.md, outputs 4)."""
    allowed = list(WORDING) if n_leads == 12 else ["AFIB"]
    findings = [WORDING[c] for c in allowed if prob[c] >= thresholds[c]]
    if n_leads < 12:
        findings.append(f"Only {n_leads} of 12 leads could be read: pattern findings withheld. Retake the photo.")
    return {"findings": findings or [NO_FINDING], "probabilities": prob, "leads_read": n_leads, "note": NOTE}


def predict_page(sig: dict[str, np.ndarray], rule: str = "f1", age: float | None = None, sex: str | None = None,
                 age_band: str | None = None, out: Path = OUT) -> dict:
    """sig: {lead: mV at 500 Hz} from the digitiser. rule: `f1` or `sens90` thresholds.

    age, sex ("male" / "female") and age_band ("<40", "40-64", "65+") are optional, and only used by a model
    trained with them."""
    decision = json.loads((out / "decision.json").read_text())
    mv, mask = digitised_to_input(sig)
    p = ensemble(decision["models"], torch.from_numpy(mv[None]), torch.from_numpy(mask[None]), out,
                 np.array([encode_demo(age, sex, age_band)]))[0]
    return describe({c: round(float(v), 3) for c, v in zip(CLASSES, p)}, decision["thresholds"]["photo"][rule],
                    int(usable_leads(mask).sum()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with np.load(sys.argv[1]) as z:
        print(json.dumps(predict_page({k: z[k] for k in z.files if k != "mask"}), indent=1))
