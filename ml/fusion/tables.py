"""Read the few MIMIC columns we need. Column names: https://mimic.mit.edu/docs/iv/ (read 2026-12-25)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from fusion.safe import FusionError

# file (without .csv or .csv.gz) -> columns. Nothing else is loaded: no race, acuity, treatment, laboratory or report text.
COLUMNS = {
    "ed/edstays": ["subject_id", "hadm_id", "stay_id", "intime", "outtime", "gender", "disposition"],
    "ed/triage": ["stay_id", "temperature", "heartrate", "resprate", "o2sat", "sbp", "dbp", "pain", "chiefcomplaint"],
    "ed/diagnosis": ["stay_id", "seq_num", "icd_code", "icd_version"],
    "hosp/patients": ["subject_id", "anchor_age", "anchor_year"],
    "hosp/diagnoses_icd": ["hadm_id", "seq_num", "icd_code", "icd_version"],
    "ecg/record_list": ["subject_id", "study_id", "ecg_time", "path"],
}
TEXT = {"icd_code": str, "chiefcomplaint": str, "gender": str, "disposition": str, "path": str, "hadm_id": "Int64"}
TIMES = {"intime", "outtime", "ecg_time"}


def load(root: Path, name: str) -> pd.DataFrame:
    """One table. ICD codes stay text: 0-leading ICD-9 codes would be damaged as numbers."""
    file = next((f for f in (root / f"{name}.csv.gz", root / f"{name}.csv") if f.exists()), None)
    if file is None:
        raise FusionError(f"missing table {name}.csv or {name}.csv.gz")
    absent = set(COLUMNS[name]) - set(pd.read_csv(file, nrows=0).columns)
    if absent:
        raise FusionError(f"{name}: missing columns {sorted(absent)}; is it the expected version?")
    df = pd.read_csv(file, usecols=COLUMNS[name], dtype={c: t for c, t in TEXT.items() if c in COLUMNS[name]})
    for c in TIMES & set(df.columns):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in {"temperature", "heartrate", "resprate", "o2sat", "sbp", "dbp", "pain"} & set(df.columns):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def load_all(root: Path) -> dict[str, pd.DataFrame]:
    return {name.split("/")[1]: load(root, name) for name in COLUMNS}
