"""MIMIC-IV-ECG (open part): which ECGs may be used, machine statements as labels, signals at 100 Hz.

    python -m pretrain.data missing      how many usable ECGs of the sample are not downloaded yet
    python -m pretrain.data              checks every record against its header and writes the training cache

The download lives in data/mimic_ecg/: one random ECG per patient (sample.txt). Nothing here is credentialed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from classify.data import DATA, LEADS, N

MIMIC, OUT = DATA / "mimic_ecg", DATA / "mimic_pretrain"
MIN_COUNT = 300  # a statement needs this many training ECGs to become an output
# remarks about the recording or the patient form, not about the heart
NOT_A_FINDING = re.compile(r"assumed to be|without knowing|warning|unsuitable|suspect|^summary|available leads|^-* ?$")


def _hash(text: str) -> float:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16) / 16**8


def patient_of(path: str) -> int:
    return int(path.split("/")[2][1:])


def reserved(patient: int) -> bool:
    """Validation and test patients of the fusion study: same formula as `split_of` in ml/fusion/cohort.py."""
    return _hash(f"ecg-ai-kg fusion {patient}") >= 0.70


def split_of(patient: int) -> str:
    """5 % of the usable patients only watch the pre-training."""
    return "reserved" if reserved(patient) else "val" if _hash(f"ecg-ai-kg pretrain {patient}") < 0.05 else "train"


def usable() -> list[str]:
    return [p for p in (MIMIC / "sample.txt").read_text().split() if not reserved(patient_of(p))]


def missing(paths: list[str]) -> int:
    return sum(not (MIMIC / f"{p}.hea").exists() for p in paths)


# --- labels ---------------------------------------------------------------------------------------
def clean(statement: str) -> str:
    """Same wording, one spelling: lower case, single spaces, no final full stop, no leading dash."""
    return re.sub(r"\s+", " ", statement).strip().lower().rstrip(".").removeprefix("- ").strip()


def statements(row: dict[str, str]) -> set[str]:
    found = {clean(row[f"report_{i}"] or "") for i in range(18)}
    return {s for s in found if s and not NOT_A_FINDING.search(s)}


def read_statements(studies: set[int]) -> dict[int, set[str]]:
    with open(MIMIC / "machine_measurements.csv", newline="") as f:
        return {int(r["study_id"]): statements(r) for r in csv.DictReader(f) if int(r["study_id"]) in studies}


def vocabulary(train: list[set[str]], min_count: int = MIN_COUNT) -> list[str]:
    n = Counter(s for found in train for s in found)
    return sorted(s for s, k in n.items() if k >= min_count)


# --- signals --------------------------------------------------------------------------------------
def parse_record(hea: str, dat: bytes) -> np.ndarray:
    """(12, 5000) raw units (200 per mV) in OUR lead order (MIMIC writes aVF before aVL), or ValueError."""
    head = [line.split() for line in hea.splitlines() if line.strip() and not line.startswith("#")]
    if head[0][1:4] != ["12", "500", "5000"] or len(head) != 13:
        raise ValueError(f"unexpected header {head[0]}")
    if any(h[1] != "16" or h[2] != "200.0(0)/mV" for h in head[1:]):
        raise ValueError("unexpected gain or format")
    x = np.frombuffer(dat, "<i2")
    if x.size != 60_000:
        raise ValueError(f"{x.size} values")
    x = x.reshape(5000, 12).T
    if (x == -32768).any():
        raise ValueError("missing samples")
    first, check = (np.array([int(h[k]) for h in head[1:]]) for k in (5, 6))
    if (x[:, 0] != first).any() or ((x.sum(1, dtype=np.int64) - check) % 65536 != 0).any():
        raise ValueError("checksum")
    names = [h[-1].upper() for h in head[1:]]
    return x[[names.index(lead.upper()) for lead in LEADS]]


def _convert(paths: list[str]) -> tuple[np.ndarray, list[str]]:
    """int16 microvolts, (records, 12, 1000), and one line per refused record ('' = fine)."""
    out, bad = np.zeros((len(paths), 12, N), np.int16), []
    for i, p in enumerate(paths):
        try:
            x = parse_record((MIMIC / f"{p}.hea").read_text(), (MIMIC / f"{p}.dat").read_bytes())
            y = resample_poly(x * 5.0, 1, 5, axis=1, padtype="line")
            out[i] = np.clip(np.round(y), -32768, 32767)
            bad.append("flat lead" if (np.ptp(out[i], axis=1) == 0).any() else "")
        except (ValueError, OSError, IndexError) as e:
            bad.append(f"{type(e).__name__}: {e}"[:60])
    return out, bad


def build(workers: int = 4) -> dict:
    """signals.npy, labels.npy, info.json in data/mimic_pretrain/. Refused records and ECGs without statement are left out."""
    paths = usable()
    here = [p for p in paths if (MIMIC / f"{p}.hea").exists()]
    parts = [here[i : i + 1000] for i in range(0, len(here), 1000)]
    with ProcessPoolExecutor(workers) as ex:
        done = list(ex.map(_convert, parts))
    bad = [b for _, part in done for b in part]
    found = read_statements({int(p.split("/")[-1]) for p in here})
    said = [found.get(int(p.split("/")[-1]), set()) for p in here]
    keep = np.array([not b and bool(s) for b, s in zip(bad, said)])
    split = np.array([split_of(patient_of(p)) for p in here])
    words = vocabulary([s for s, k, t in zip(said, keep, split) if k and t == "train"])
    labels = np.array([[w in s for w in words] for s, k in zip(said, keep) if k], np.uint8)
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(OUT / "signals.npy", np.concatenate([x for x, _ in done])[keep])
    np.save(OUT / "labels.npy", labels)
    info = {"usable in the sample": len(paths), "downloaded": len(here), "kept": int(keep.sum()),
            "refused": dict(Counter(b for b in bad if b)), "without statement": int(sum(not s for s in said)),
            "train": int((split[keep] == "train").sum()), "val": int((split[keep] == "val").sum()),
            "ECGs with no retained statement": int((labels.sum(1) == 0).sum()),
            "words": words, "count": labels.sum(0).tolist(), "split": split[keep].tolist()}
    (OUT / "info.json").write_text(json.dumps(info))
    return info


if __name__ == "__main__":
    if sys.argv[1:] == ["missing"]:
        print(missing(usable()))
    else:
        r = build(int(os.environ.get("ECG_WORKERS", 4)))
        print(json.dumps({k: v for k, v in r.items() if k not in ("words", "count", "split")}, indent=1))
        print(len(r["words"]), "statements:", *(f"{c:6d}  {w}" for w, c in zip(r["words"], r["count"])), sep="\n")
