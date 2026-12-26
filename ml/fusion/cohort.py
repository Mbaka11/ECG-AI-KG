"""Build the study table: one row per emergency visit with an ECG near arrival (rules fixed in STUDY.md).

    python -m fusion.cohort            writes cohort.csv and ecg_files.txt in MIMIC_OUT, prints rounded counts
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from fusion.complaint import flag_table
from fusion.safe import count, data_dir, guarded, out_dir
from fusion.tables import load_all

WINDOW_MIN = (-30, 90)  # ECG time minus arrival, minutes. Negative because the ECG machine's clock is not synchronised
NO_OUTCOME = ["LEFT WITHOUT BEING SEEN", "ELOPED", "LEFT AGAINST MEDICAL ADVICE"]
# name -> (MIMIC column, lowest, highest possible value). Limits of what can be true, NOT clinical limits
VITALS = {"pulse": ("heartrate", 20, 300), "sbp": ("sbp", 40, 300), "dbp": ("dbp", 20, 200), "spo2": ("o2sat", 50, 100),
          "resp": ("resprate", 4, 70), "temp": ("temperature", 30, 43), "pain": ("pain", 0, 10)}
ECG_URL = "https://physionet.org/files/mimic-iv-ecg/1.0/"


# --- outcome ------------------------------------------------------------------------------------
def code_groups(dx: pd.DataFrame) -> pd.DataFrame:
    """One boolean column per outcome definition, for each diagnosis row."""
    code = dx["icd_code"].fillna("").str.replace(".", "", regex=False).str.strip().str.upper()
    v9, v10 = dx["icd_version"] == 9, dx["icd_version"] == 10
    g = pd.DataFrame(index=dx.index)
    # ICD-9 410.x2 is a later episode of care for the same infarction, not a new event
    g["ami"] = (v10 & code.str.match("I21|I22")) | (v9 & code.str.match("410") & ~code.str.match(r"410\d2"))
    g["ami_first"] = g["ami"] & (dx["seq_num"] == 1)
    g["ami_not_type2"] = g["ami"] & ~(v10 & code.str.match("I21A"))
    g["acs"] = g["ami"] | (v10 & code.str.match("I200")) | (v9 & code.str.match("4111"))
    g["old_mi"] = (v10 & code.str.match("I252")) | (v9 & code.str.match("412"))  # to study errors, never an input
    return g


def outcomes(stays: pd.DataFrame, ed: pd.DataFrame, hosp: pd.DataFrame) -> pd.DataFrame:
    """Any code of the visit or of the hospital stay that followed. `known` = the codes that should exist do exist."""
    by_stay = code_groups(ed).groupby(ed["stay_id"]).any()
    by_adm = code_groups(hosp).groupby(hosp["hadm_id"]).any()
    a = by_stay.reindex(stays["stay_id"], fill_value=False).set_axis(stays.index)
    b = by_adm.reindex(stays["hadm_id"], fill_value=False).set_axis(stays.index)
    y = (a | b).astype(bool)
    admitted = stays["hadm_id"].notna()
    y["known"] = (~admitted & stays["stay_id"].isin(by_stay.index)) | (admitted & stays["hadm_id"].isin(by_adm.index))
    y["known"] &= ~stays["disposition"].isin(NO_OUTCOME)
    return y


# --- visits and ECGs ----------------------------------------------------------------------------
def first_ecg(stays: pd.DataFrame, ecg: pd.DataFrame, window: tuple[int, int] = WINDOW_MIN) -> pd.DataFrame:
    """The first ECG of the window for each visit. An ECG that fits two visits goes to the nearest arrival."""
    m = stays[["subject_id", "stay_id", "intime", "outtime"]].merge(ecg, on="subject_id")
    m["ecg_delay_min"] = (m["ecg_time"] - m["intime"]).dt.total_seconds() / 60
    m = m[m["ecg_delay_min"].between(*window) & ~(m["ecg_time"] > m["outtime"])]
    m = m.assign(gap=m["ecg_delay_min"].abs()).sort_values(["gap", "stay_id"]).drop_duplicates("study_id")
    m = m.sort_values(["ecg_time", "study_id"]).drop_duplicates("stay_id")
    return m[["stay_id", "study_id", "path", "ecg_delay_min"]]


def split_of(subject_id: int) -> str:
    """70 / 15 / 15, decided by the patient number alone: the same patient is always on the same side."""
    u = int(hashlib.sha256(f"ecg-ai-kg fusion {int(subject_id)}".encode()).hexdigest()[:8], 16) / 16**8
    return "train" if u < 0.70 else "val" if u < 0.85 else "test"


def clean_vitals(triage: pd.DataFrame) -> pd.DataFrame:
    """Impossible values become "not measured", and `odd_<name>` remembers it for the data checks.

    Temperature is documented in Fahrenheit with some values in Celsius: 86-110 is read as Fahrenheit, 30-43 as Celsius.
    A diastolic pressure at or above the systolic one is a typing error: both are dropped, we cannot know which is wrong.
    """
    out = pd.DataFrame(index=triage.index)
    for name, (column, low, high) in VITALS.items():
        x = triage[column]
        if name == "temp":
            x = x.where(~x.between(86, 110), (x - 32) / 1.8)
        out[name] = x.where(x.between(low, high))
        out[f"odd_{name}"] = x.notna() & out[name].isna()
    swapped = out["dbp"] >= out["sbp"]
    out[["odd_sbp", "odd_dbp"]] = out[["odd_sbp", "odd_dbp"]].apply(lambda c: c | swapped)
    out[["sbp", "dbp"]] = out[["sbp", "dbp"]].mask(swapped)
    return out


def to_fetch(paths: pd.Series, folder: Path, url: str = ECG_URL) -> str:
    """The signal files not on disk yet, as a curl configuration: only these, not the complete 90 GB."""
    files = [p + e for p in paths for e in (".hea", ".dat")]
    return "".join(f'url = "{url}{f}"\noutput = "{f}"\n' for f in files if not (folder / f).exists())


def build(t: dict[str, pd.DataFrame], window: tuple[int, int] = WINDOW_MIN) -> tuple[pd.DataFrame, list[tuple[str, int]]]:
    """(study table, [(step, visits left)]). No free text, date or diagnosis code is kept."""
    s = t["edstays"].dropna(subset=["intime"]).drop_duplicates("stay_id")
    flow = [("emergency visits", len(s))]
    s = s.merge(t["patients"].drop_duplicates("subject_id"), on="subject_id")
    flow.append(("patient found in hosp/patients", len(s)))
    s["age"] = (s["anchor_age"] + s["intime"].dt.year - s["anchor_year"]).clip(upper=90)  # above 89 is hidden by MIMIC
    s = s[s["age"] >= 18]
    flow.append(("adults", len(s)))
    s = s.merge(first_ecg(s, t["record_list"], window), on="stay_id")
    flow.append((f"ECG from {window[0]} to {window[1]} min around arrival", len(s)))
    s = s.join(outcomes(s, t["diagnosis"], t["diagnoses_icd"]))
    s = s[s["known"]]
    flow.append(("outcome known", len(s)))

    s = s.merge(t["triage"].drop_duplicates("stay_id"), on="stay_id", how="left")
    s = s.join(flag_table(s["chiefcomplaint"]))
    clean = clean_vitals(s)
    s = s.drop(columns=[c for c, _, _ in VITALS.values()]).join(clean)
    s["sex"] = s["gender"].map({"M": "male", "F": "female"})
    s["split"] = s["subject_id"].map(split_of)
    flow.append(("complaint does not give the diagnosis away (main analysis)", int((~s["gives_away"]).sum())))
    private = ["hadm_id", "intime", "outtime", "gender", "disposition", "anchor_age", "anchor_year", "chiefcomplaint",
               "known"]
    s = s.sort_values(["subject_id", "intime"])
    return s.drop(columns=private).reset_index(drop=True), flow


@guarded
def main() -> None:
    root = data_dir()
    df, flow = build(load_all(root))
    out = out_dir()
    df.to_csv(out / "cohort.csv", index=False)
    (out / "ecg_files.txt").write_text(to_fetch(df["path"], root / "ecg"))
    for step, n in flow:
        print(f"{count(n):>9}  {step}")
    main_set = df[~df["gives_away"]]
    print("\nvisits / patients / acute infarctions, main analysis")
    for name, d in main_set.groupby("split"):
        print(f"{name:>6}: {count(len(d))} / {count(d['subject_id'].nunique())} / {count(int(d['ami'].sum()))}")


if __name__ == "__main__":
    main()
