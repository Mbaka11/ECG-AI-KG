"""Data checks and exploration, TRAINING patients only. Prints aggregates; nothing here is an input of a model.

    python -m fusion.explore                  missing values, impossible values, ranges, symptoms, time of the ECG
    python -m fusion.explore --complaints     also writes a local sample of raw complaints to check the text rules by eye
"""

from __future__ import annotations

import argparse

import pandas as pd

from fusion.cohort import VITALS
from fusion.complaint import SYMPTOMS, flag_table
from fusion.safe import MIN_CELL, count, data_dir, guarded, out_dir, rate
from fusion.tables import load


def share(mask: pd.Series) -> str:
    return rate(int(mask.sum()), len(mask))


def quantiles(x: pd.Series) -> str:
    """5, 25, 50, 75 and 95 %. Never the minimum or maximum: they belong to one patient."""
    x = x.dropna()
    if len(x) * 0.05 < MIN_CELL:
        return "too few values"
    return " / ".join(f"{q:.0f}" for q in x.quantile([0.05, 0.25, 0.5, 0.75, 0.95]))


def report(d: pd.DataFrame) -> list[str]:
    mi = d["ami"].astype(bool)
    lines = [f"training visits: {count(len(d))}, infarctions: {count(int(mi.sum()))} ({share(mi)})", "",
             "number      missing  missing if infarction  impossible  5 / 25 / 50 / 75 / 95 %"]
    for v in ["age", *VITALS]:
        odd = share(d[f"odd_{v}"]) if f"odd_{v}" in d else "-"
        lines.append(f"{v:<11} {share(d[v].isna()):<8} {share(d.loc[mi, v].isna()):<22} {odd:<11} {quantiles(d[v])}")
    lines += ["", "symptom           yes      denied   infarction if yes / if not mentioned"]
    for s in SYMPTOMS:
        lines.append(f"{s:<17} {share(d[s] == 1):<8} {share(d[s] == 0):<8} {share(mi[d[s] == 1])} / {share(mi[d[s].isna()])}")
    lines.append(f"no symptom recognised in the complaint: {share(~(d[list(SYMPTOMS)] == 1).any(axis=1))}")
    lines += ["", "infarction by group:"]
    for name, g in d.groupby(["sex", pd.cut(d["age"], [17, 49, 64, 74, 120], labels=["18-49", "50-64", "65-74", "75+"])], observed=True):
        lines.append(f"  {name[0]:<7} {name[1]:<6} {count(len(g)):>8} visits, {share(g['ami'].astype(bool))}")
    lines += ["", f"ECG, minutes after arrival: {quantiles(d['ecg_delay_min'])}; before arrival: {share(d['ecg_delay_min'] < 0)}",
              f"old-infarction code: {share(d['old_mi'].astype(bool))}"]
    return lines


@guarded
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--complaints", action="store_true")
    a = ap.parse_args()
    out = out_dir()
    cohort = pd.read_csv(out / "cohort.csv")
    train = cohort[(cohort["split"] == "train") & ~cohort["gives_away"]]
    text = "\n".join(report(train))
    (out / "explore.txt").write_text(text + "\n")
    print(text)
    if a.complaints:
        stays = cohort.loc[cohort["split"] == "train", "stay_id"]
        t = load(data_dir(), "ed/triage").set_index("stay_id")["chiefcomplaint"].reindex(stays).dropna()
        t = t.sample(min(300, len(t)), random_state=0).reset_index(drop=True)
        t.to_frame().join(flag_table(t)).to_csv(out / "PRIVATE_complaints.csv", index=False)
        print("\nPRIVATE_complaints.csv written: patients' own words. Read it alone, never show it to anyone or to an AI assistant.")


if __name__ == "__main__":
    main()
