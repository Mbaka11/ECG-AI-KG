"""MIMIC-IV-ECG records -> the input of the existing network -> its six outputs, one row per ECG.

    python -m fusion.ecg --format photo           (also: full, photo_noisy)

`photo` hides what a 3x4 paper page does not show, because the product reads photos. The network is used as it is
(ECG_CLASSIFIER_DIR, by default data/classifier_v2) and nothing is retrained here. Resumable.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import wfdb

from classify.data import CLASSES, LEADS, N, OUT_V2, _to_100hz, augment, photo_mask
from classify.train import load_model, predict
from fusion.safe import FusionError, count, data_dir, guarded, out_dir

FORMATS = ("photo", "full", "photo_noisy")


class BadRecord(Exception):
    """The file is not a 10 s, 500 Hz, mV recording."""


def read_record(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """(mV, known sample) on the network's 12 x 1000 grid at 100 Hz.

    Leads are matched by NAME: the MIMIC page lists aVF before aVR, PTB-XL does not. Units and sampling rate are
    checked, never assumed. A missing or completely flat lead counts as unknown.
    """
    r = wfdb.rdrecord(str(path))
    if r.fs != 500 or r.sig_len < 5000:
        raise BadRecord
    names = [n.strip().upper() for n in r.sig_name]
    mv, known = np.zeros((12, N), np.float32), np.zeros((12, N), bool)
    for i, lead in enumerate(LEADS):
        if lead.upper() not in names:
            continue
        j = names.index(lead.upper())
        if r.units[j].lower() != "mv":
            raise BadRecord
        x = r.p_signal[:5000, j]
        if np.isfinite(x).sum() < 2 or np.nanstd(x) == 0:
            continue
        mv[i], known[i] = _to_100hz(x)
    return np.where(known, mv, 0), known


def to_format(mv: torch.Tensor, known: torch.Tensor, fmt: str, seed: int = 0) -> tuple[torch.Tensor, torch.Tensor]:
    """What the network is allowed to see. photo_noisy adds the digitiser-like errors used in training."""
    if fmt == "full":
        return mv, known
    if fmt == "photo":
        return mv, known & photo_mask()
    noisy, mask = augment(mv, torch.ones(len(mv), dtype=torch.bool), torch.Generator().manual_seed(seed))
    return noisy, mask & known


def ecg_path(root: Path, path: str) -> Path:
    """The local file of a record_list path. It must stay inside MIMIC_DIR/ecg."""
    full = (root / "ecg" / path).resolve()
    if not full.is_relative_to((root / "ecg").resolve()):
        raise FusionError("an ECG path leaves the ecg folder")
    return full


def run(cohort: pd.DataFrame, root: Path, file: Path, fmt: str, models: list, batch: int = 256) -> dict[str, int]:
    """Append probabilities to `file`; ECGs already there are skipped. Returns counts."""
    done = set(pd.read_csv(file, usecols=["study_id"])["study_id"]) if file.exists() else set()
    todo = cohort[~cohort["study_id"].isin(done)]
    n = {"already done": len(done), "scored": 0, "file missing": 0, "unreadable or unexpected format": 0,
         "unusable (fewer than 12 leads)": 0}
    for start in range(0, len(todo), batch):
        ids, mv, known = [], [], []
        for study, path in todo.iloc[start : start + batch][["study_id", "path"]].itertuples(index=False):
            p = ecg_path(root, path)
            if not (p.with_name(p.name + ".hea").exists() and p.with_name(p.name + ".dat").exists()):
                n["file missing"] += 1
                continue
            try:
                a, b = read_record(p)
            except (BadRecord, ValueError, OSError):  # counted and shown, never silent
                n["unreadable or unexpected format"] += 1
                continue
            if (b.sum(1) < N // 2).any():  # the product withholds its pattern findings in this case
                n["unusable (fewer than 12 leads)"] += 1
                continue
            ids.append(study), mv.append(a), known.append(b)
        if ids:
            x, m = to_format(torch.from_numpy(np.stack(mv)), torch.from_numpy(np.stack(known)), fmt, seed=start)
            p = np.mean([predict(net, x, m) for net in models], axis=0)
            rows = pd.DataFrame(p, columns=[f"p_{c}" for c in CLASSES])
            rows.insert(0, "study_id", ids)
            rows.to_csv(file, mode="a", header=not file.exists(), index=False)
            n["scored"] += len(ids)
    return n


def network(folder: Path | None = None) -> list:
    """The ensemble chosen in decision.json."""
    folder = Path(folder or os.environ.get("ECG_CLASSIFIER_DIR") or OUT_V2)
    if not (folder / "decision.json").exists():
        raise FusionError("network weights not found: set ECG_CLASSIFIER_DIR")
    return [load_model(name, folder) for name in json.loads((folder / "decision.json").read_text())["models"]]


@guarded
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=FORMATS, default="photo")
    a = ap.parse_args()
    out = out_dir()
    if not (out / "cohort.csv").exists():
        raise FusionError("run python -m fusion.cohort first")
    done = out / f"ecg_{a.format}.done"  # study.py refuses a half-finished file: visits would be missing silently
    done.unlink(missing_ok=True)
    n = run(pd.read_csv(out / "cohort.csv"), data_dir(), out / f"ecg_{a.format}.csv", a.format, network())
    done.write_text("complete\n")
    for k, v in n.items():
        print(f"{count(v):>9}  {k}")


if __name__ == "__main__":
    main()
