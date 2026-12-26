"""Chongqing ACS dataset: patient table, our own split, and the signals at 100 Hz.

    python -m acute.data        checks every record against its header and writes signals_100hz_uv.npy

Files are read straight from the downloaded zip archives, which are never modified.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import resample_poly

from classify.data import DATA, LEADS, N

ACS = DATA / "chongqing_acs"
OUT = DATA / "acute_mi"
CACHE = OUT / "signals_100hz_uv.npy"
RAW = "zips/ECG_row_data.zip"


def split_of(patient: str) -> str:
    """70 / 15 / 15, from the patient number alone."""
    u = int(hashlib.sha256(f"ecg-ai-kg acute {patient}".encode()).hexdigest()[:8], 16) / 16**8
    return "train" if u < 0.70 else "val" if u < 0.85 else "test"


def load_table(root: Path = ACS) -> pd.DataFrame:
    """The labelled file only: the official test file has no diagnoses."""
    with zipfile.ZipFile(root / "zips/CSV.zip") as z:
        df = pd.read_csv(io.BytesIO(z.read("CSV/train.csv")))
    df["split"] = df["Patient_id"].map(split_of)
    if df["ecg_row_record"].duplicated().any():
        raise AssertionError("one ECG is listed twice")
    return df


def parse_record(hea: str, dat: bytes) -> np.ndarray:
    """(12, 5000) int16 microvolts in our lead order, or ValueError if the file is not what its header says."""
    head = [line.split() for line in hea.splitlines() if line.strip()]
    if head[0][1:4] != ["12", "500", "5000"]:
        raise ValueError(f"unexpected header {head[0]}")
    if any(h[1] != "16" or not h[2].startswith("1000.0(0)/mV") for h in head[1:13]):
        raise ValueError("unexpected gain or format")
    x = np.frombuffer(dat, "<i2")
    if x.size != 60_000:
        raise ValueError(f"{x.size} values")
    x = x.reshape(5000, 12).T
    names = [h[-1].upper() for h in head[1:13]]
    high, low = (np.array([int(h[k]) for h in head[1:13]]) for k in (5, 6))  # this dataset writes max and min here
    if (x.max(1) != high).any() or (x.min(1) != low).any():
        raise ValueError("extreme values differ from the header")
    return x[[names.index(lead.upper()) for lead in LEADS]]


def _convert(job: tuple[str, list[str]]) -> tuple[np.ndarray, list[str]]:
    path, names = job
    out, bad = np.zeros((len(names), 12, N), np.int16), []
    with zipfile.ZipFile(path) as z:
        for i, name in enumerate(names):
            stem = f"row_data/{name.removesuffix('.dat')}"
            try:
                x = parse_record(z.read(stem + ".hea").decode(), z.read(stem + ".dat"))
                y = resample_poly(x.astype(float), 1, 5, axis=1, padtype="line")
                out[i] = np.clip(np.round(y), -32768, 32767)
            except (ValueError, KeyError) as e:
                bad.append(f"{name}: {e}")
    return out, bad


def build_cache(workers: int = 4) -> list[str]:
    names = load_table()["ecg_row_record"].tolist()
    parts = [(str(ACS / RAW), names[i : i + 500]) for i in range(0, len(names), 500)]
    with ProcessPoolExecutor(workers) as ex:
        done = list(ex.map(_convert, parts))
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(CACHE, np.concatenate([x for x, _ in done]))
    return [b for _, bad in done for b in bad]


def main() -> None:
    bad = build_cache()
    df, x = load_table(), np.load(CACHE, mmap_mode="r")
    print(f"{len(df)} ECGs, {len(bad)} unreadable", *bad[:10], sep="\n")
    flat = np.array([(np.ptp(r, axis=1) == 0).sum() for r in x])
    print("ECGs with a flat lead:", int((flat > 0).sum()))
    limb = np.abs(x[:, 1].astype(int) - x[:, 0] - x[:, 2]).max(axis=1)
    print("II = I + III within 0.05 mV:", int((limb <= 50).sum()))
    print(df.groupby("split").agg(ecgs=("AMI", "size"), patients=("Patient_id", "nunique"), ami=("AMI", "sum"),
                                  stemi=("STEMI", "sum"), nstemi=("NSTEMI", "sum"), omi=("OMI", "sum"), ua=("UA", "sum")))


if __name__ == "__main__":
    main()
