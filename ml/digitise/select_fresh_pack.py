"""Pick 24 ECGs that were never printed, for a second photo test (rules in FRESH_PHOTOS.md).

    python -m digitise.select_fresh_pack OUT_DIR       (digitiser venv, from ml/)

Writes OUT_DIR/selection.csv for make_print_pack.py, and the Chongqing records as WFDB files in OUT_DIR/records/.
No model output is used to choose. Fixed seed: the same data give the same pages.
"""

from __future__ import annotations

import ast
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import wfdb

from acute import data as acs
from classify import data as ptb

SEED = 2026
PTB = {"NORM": 3, "AFIB": 2, "IMI": 1, "ASMI": 1, "CLBBB": 1, "CRBBB": 1, "AFLT": 1, "LVH": 1, "ISCAL": 1}
RHYTHM = {"AFIB", "AFLT"}  # PTB-XL gives rhythm statements no likelihood
ACUTE = {("STEMI", 0): 2, ("STEMI", 1): 2, ("NSTEMI", 0): 2, ("NSTEMI", 1): 2, ("none", 0): 2, ("none", 1): 2}  # (group, gender): pages
NOISE = ["baseline_drift", "static_noise", "burst_noise", "electrodes_problems", "extra_beats", "pacemaker"]


def pick_ptbxl(t: pd.DataFrame) -> pd.DataFrame:
    """Test fold, checked by a human, no noise flag, and never a patient of the first pack."""
    known = set(t.loc[list(ptb.PHOTO_TEST_IDS), "patient_id"])
    ok = t[(t["split"] == "test") & t["validated_by_human"].astype(bool) & (t["age"] <= 89) & t[NOISE].isna().all(axis=1)]
    ok = ok[~ok["patient_id"].isin(known)]
    codes, rows = ok["scp_codes"].map(ast.literal_eval), []
    for code, n in PTB.items():
        pool = ok[codes.map(lambda c, k=code: k in c and (k in RHYTHM or c[k] >= 80))]
        rows.append(pool[~pool["patient_id"].isin(known)].drop_duplicates("patient_id").sample(n, random_state=SEED).assign(cls=code))
        known |= set(rows[-1]["patient_id"])
    return pd.concat(rows)


def pick_acute(t: pd.DataFrame, flat: np.ndarray) -> pd.DataFrame:
    """Our test patients, without flat leads. "none": neither an infarction nor unstable angina."""
    ok = t[(t["split"] == "test") & (t["Paced"] == 0) & (t["VF_VT"] == 0) & ~flat].copy()
    ok["cls"] = np.select([ok["STEMI"] == 1, ok["NSTEMI"] == 1, (ok["AMI"] == 0) & (ok["UA"] == 0)], ["STEMI", "NSTEMI", "none"], "")
    known, rows = set(), []
    for (group, gender), n in ACUTE.items():
        pool = ok[(ok["cls"] == group) & (ok["gender"] == gender) & ~ok["Patient_id"].isin(known)].drop_duplicates("Patient_id")
        rows.append(pool.sample(n, random_state=SEED))
        known |= set(rows[-1]["Patient_id"])
    return pd.concat(rows)


def write_acute(names: list[str], out: Path) -> None:
    """Clean WFDB copies: the original headers keep max and min where WFDB expects the first value and the checksum."""
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(acs.ACS / acs.RAW) as z:
        for name in names:
            stem = f"row_data/{name.removesuffix('.dat')}"
            x = acs.parse_record(z.read(stem + ".hea").decode(), z.read(stem + ".dat"))
            wfdb.wrsamp(f"cq{name.removesuffix('.dat')}", fs=500, units=["mV"] * 12, sig_name=ptb.LEADS, d_signal=x.T.astype(np.int16),
                        fmt=["16"] * 12, adc_gain=[1000.0] * 12, baseline=[0] * 12, write_dir=str(out))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        sys.exit(__doc__)
    out = Path(argv[0]).resolve()
    flat = (np.ptp(np.load(acs.CACHE), axis=2) == 0).any(axis=1)
    a, b = pick_ptbxl(ptb.load_table()), pick_acute(acs.load_table(), flat)
    write_acute(b["ecg_row_record"].tolist(), out / "records")
    rows = pd.concat([
        pd.DataFrame({"cls": a["cls"], "file": a["filename_hr"], "age": a["age"], "sex": a["sex"], "variant": "", "source": "ptbxl"}),
        pd.DataFrame({"cls": b["cls"], "file": [str(out / "records" / f"cq{r[:-4]}") for r in b["ecg_row_record"]], "age": b["age"],
                      "sex": 1 - b["gender"], "variant": "", "source": "chongqing"}),
    ]).sample(frac=1, random_state=SEED)  # mixed: the page number says nothing. sex: 1 = woman, as in PTB-XL
    rows.to_csv(out / "selection.csv", index=False)
    print(f"{len(rows)} pages -> {out / 'selection.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
