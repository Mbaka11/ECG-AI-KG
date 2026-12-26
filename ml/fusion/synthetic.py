"""Invented tables and signals with the documented MIMIC file names and columns, to try the whole pipeline without data.

    python -m fusion.synthetic <empty folder outside the repository> --visits 3000

Nothing here is copied from MIMIC. Results on these files mean nothing about patients.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from fusion.safe import FusionError, guarded, outside_git

LEAD_ORDER = ["I", "II", "III", "aVF", "aVR", "aVL", "V1", "V2", "V3", "V4", "V5", "V6"]  # as listed on the MIMIC page
COMPLAINTS = ["Chest pain", "CP, SOB", "Dyspnea", "Abd pain", "s/p Fall", "Syncope", "Palpitations", "Weakness, Dizziness",
              "ABNORMAL EKG", "Epigastric pain", "SOB, denies CP", None]


def fake_ecg(rng: np.random.Generator, st: float) -> np.ndarray:
    """(5000, 12) mV: a regular beat made of three bumps, with a chosen ST shift."""
    t = np.arange(5000) / 500
    phase = (t * rng.uniform(0.9, 1.6)) % 1
    bump = lambda at, width: np.exp(-0.5 * ((phase - at) / width) ** 2)  # noqa: E731
    beat = 0.1 * bump(0.2, 0.03) + 1.0 * bump(0.4, 0.012) + 0.25 * bump(0.7, 0.05) + st * bump(0.52, 0.05)
    return beat[:, None] * rng.uniform(0.5, 1.2, 12) + rng.normal(0, 0.02, (5000, 12))


def write(root: Path, visits: int = 200, signals: bool = True, seed: int = 0) -> None:
    import wfdb

    rng = np.random.default_rng(seed)
    patients = 10_000_000 + np.arange(max(visits * 2 // 3, 1))
    who = np.sort(rng.choice(patients, visits))
    stay, study = 30_000_000 + np.arange(visits), 40_000_000 + rng.permutation(visits)
    age = dict(zip(patients, rng.integers(18, 92, len(patients))))
    sex = dict(zip(patients, rng.choice(["M", "F"], len(patients))))
    intime = pd.Timestamp("2150-01-01") + pd.to_timedelta(rng.integers(0, 300 * 24 * 60, visits), unit="min")
    text = rng.choice(np.array(COMPLAINTS, object), visits)
    chest = np.array([isinstance(c, str) and c in ("Chest pain", "CP, SOB") for c in text])
    z = -3.2 + 1.5 * chest + 0.03 * (np.array([age[p] for p in who]) - 60)
    mi = rng.random(visits) < 1 / (1 + np.exp(-z))
    admitted = mi | (rng.random(visits) < 0.3)
    hadm = pd.array(np.where(admitted, 20_000_000 + np.arange(visits), 0), dtype="Int64")
    hadm[~admitted] = pd.NA
    vital = lambda mean, sd: np.where(rng.random(visits) < 0.05, np.nan, rng.normal(mean, sd, visits).round())  # noqa: E731
    for d in ("ed", "hosp", "ecg"):
        (root / d).mkdir(parents=True, exist_ok=True)

    def save(name: str, **columns) -> None:
        pd.DataFrame(columns).to_csv(root / f"{name}.csv.gz", index=False)

    save("ed/edstays", subject_id=who, hadm_id=hadm, stay_id=stay, intime=intime, outtime=intime + pd.Timedelta(hours=6),
         gender=[sex[p] for p in who], race="INVENTED", arrival_transport="WALK IN",
         disposition=np.where(admitted, "ADMITTED", "HOME"))
    save("ed/triage", subject_id=who, stay_id=stay, temperature=vital(98, 1), heartrate=vital(85, 18), resprate=vital(18, 3),
         o2sat=np.minimum(vital(97, 2), 100), sbp=vital(132, 22), dbp=vital(76, 14), pain=rng.choice(["0", "5", "8", "13", "unable"], visits), acuity=3, chiefcomplaint=text)
    save("ed/diagnosis", subject_id=who, stay_id=stay, seq_num=1, icd_code="R079", icd_version=10, icd_title="INVENTED")
    a = np.flatnonzero(admitted)
    save("hosp/diagnoses_icd", subject_id=who[a], hadm_id=hadm[a], seq_num=1,
         icd_code=np.where(mi[a], np.where(a % 2, "I214", "41071"), "4019"), icd_version=np.where(mi[a] & (a % 2 == 1), 10, 9))
    save("hosp/patients", subject_id=patients, gender=[sex[p] for p in patients], anchor_age=[age[p] for p in patients],
         anchor_year=2150, anchor_year_group="2011 - 2013", dod=None)
    path = [f"files/p{str(p)[:4]}/p{p}/s{s}/{s}" for p, s in zip(who, study)]
    pd.DataFrame({"subject_id": who, "study_id": study, "file_name": study, "path": path,
                  "ecg_time": intime + pd.to_timedelta(rng.integers(1, 80, visits), unit="min")}
                 ).to_csv(root / "ecg/record_list.csv", index=False)
    if signals:
        for p, s, sick in zip(path, study, mi):
            folder = root / "ecg" / Path(p).parent
            folder.mkdir(parents=True, exist_ok=True)
            wfdb.wrsamp(str(s), fs=500, units=["mV"] * 12, sig_name=LEAD_ORDER, p_signal=fake_ecg(rng, 0.3 * sick),
                        fmt=["16"] * 12, write_dir=str(folder))


@guarded
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--visits", type=int, default=3000)
    a = ap.parse_args()
    folder = outside_git(a.folder)
    if folder.exists() and any(folder.iterdir()):
        raise FusionError("the folder is not empty: real data is never overwritten")
    write(folder, a.visits)
    print("written; now set MIMIC_DIR to this folder")


if __name__ == "__main__":
    main()
