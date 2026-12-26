"""Which fields does the form need? Decided on the TRAINING patients only (STUDY.md, section 8).

    python -m fusion.select            writes fields_<format>.json in MIMIC_OUT

The unit is a field of the form, not a column: blood pressure is one field with several columns.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold

from fusion.model import CANDIDATES, SECONDS, SHORT_LIST, features, hide_some
from fusion.safe import FusionError, guarded, out_dir
from fusion.study import FORMATS, load

L1_GRID = (0.001, 0.003, 0.01, 0.03, 0.1, 0.3)
FOLDS = 5
STABLE = 0.8  # a field must be kept in at least 80 % of the random halves of the patients
BUDGET = 14  # seconds; the 15th is the "none of these" button


def l1(d: pd.DataFrame, c: float) -> tuple[list[str], LogisticRegression]:
    """L1 logistic regression on all candidates. The ECG outputs cost the user nothing, so they are scaled up to be
    almost free of the penalty: a field is kept only for what it adds to the ECG."""
    both = pd.concat([d, hide_some(d)])
    x = inputs(both)
    m = LogisticRegression(C=c, l1_ratio=1.0, solver="liblinear", max_iter=500, random_state=0)
    return list(x), m.fit(x, both["ami"].astype(int))


def inputs(d: pd.DataFrame) -> pd.DataFrame:
    x = features(d, ["ecg", *CANDIDATES])
    ecg = [c for c in x if c.startswith("ecg_")]
    return x.assign(**{c: x[c] * 10 for c in ecg})


def folds(d: pd.DataFrame):
    """Whole patients on one side."""
    return GroupKFold(FOLDS).split(d, groups=d["subject_id"])


def loss(y: pd.Series, p: np.ndarray) -> float:
    return float(log_loss(y.astype(int), p, labels=[0, 1]))


def penalty(d: pd.DataFrame) -> float:
    """Strongest penalty whose cross-validated loss is within one standard error of the best."""
    table = np.array([[loss(d["ami"].iloc[b], l1(d.iloc[a], c)[1].predict_proba(inputs(d.iloc[b]))[:, 1]) for c in L1_GRID]
                      for a, b in folds(d)])
    mean, se = table.mean(0), table.std(0, ddof=1) / np.sqrt(FOLDS)
    best = int(mean.argmin())
    return L1_GRID[int(np.flatnonzero(mean <= mean[best] + se[best])[0])]


def field_of(column: str) -> str:
    """Which field a column belongs to; "" for the ECG and for "unknown" flags, which alone do not justify a question."""
    if column.startswith("ecg_") or column.endswith("_unknown"):
        return ""
    return {"female": "sex", "sbp": "bp", "dbp": "bp"}.get(column, column.removesuffix("_yes").removesuffix("_no"))


def stability(d: pd.DataFrame, c: float, n: int) -> dict[str, float]:
    """How often each field survives when only half of the patients, drawn at random, are used.

    Halves instead of bootstrap samples: a bootstrap sample repeats the accidents of the full table, and on invented data it
    kept more useless fields.
    """
    kept, rng = dict.fromkeys(CANDIDATES, 0), np.random.default_rng(0)
    who = d["subject_id"].to_numpy()
    patients = np.unique(who)
    for _ in range(n):
        names, m = l1(d[np.isin(who, rng.choice(patients, len(patients) // 2, replace=False))], c)
        for f in {field_of(name) for name, b in zip(names, m.coef_[0]) if abs(b) > 1e-6} - {""}:
            kept[f] += 1
    return {f: k / n for f, k in kept.items()}


def within_budget(freq: dict[str, float]) -> list[str]:
    """Stable fields, most stable first (then the quickest), as long as the form stays under the time budget."""
    chosen, spent = [], 0
    for f in sorted(freq, key=lambda f: (-freq[f], SECONDS[f], f)):
        if freq[f] >= STABLE and spent + SECONDS[f] <= BUDGET:
            chosen.append(f)
            spent += SECONDS[f]
    return chosen


def choose(d: pd.DataFrame, n: int) -> tuple[list[str], dict[str, float]]:
    freq = stability(d, penalty(d), n)
    return within_budget(freq), freq


def plain_loss(a: pd.DataFrame, b: pd.DataFrame, fields: list[str]) -> float:
    both = pd.concat([a, hide_some(a)])
    m = LogisticRegression(C=0.1, max_iter=2000).fit(features(both, ["ecg", *fields]), both["ami"].astype(int))
    return loss(b["ami"], m.predict_proba(features(b, ["ecg", *fields]))[:, 1])


def run(train: pd.DataFrame, n: int = 100) -> dict:
    """The selection is repeated inside each fold, so that it is judged on patients it did not see."""
    if train["ami"].sum() < 10 * FOLDS:
        raise FusionError("too few infarctions among the training patients to select fields")
    better = []
    for a, b in folds(train):
        inner, held = train.iloc[a], train.iloc[b]
        better.append(plain_loss(inner, held, SHORT_LIST) - plain_loss(inner, held, choose(inner, max(n // 4, 5))[0]))
    gain, se = float(np.mean(better)), float(np.std(better, ddof=1) / np.sqrt(FOLDS))
    selected, freq = choose(train, n)
    use = "selected" if gain > se and selected else "short list"
    return {"use": use, "fields": selected if use == "selected" else SHORT_LIST, "selected": selected, "kept_in": freq,
            "loss_gain_over_short_list": gain, "standard_error": se}


@guarded
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=FORMATS, default="photo")
    a = ap.parse_args()
    out = out_dir()
    df = load(out, a.format)
    r = run(df[(df["split"] == "train") & ~df["gives_away"]])
    (out / f"fields_{a.format}.json").write_text(json.dumps(r, indent=1))
    for f, k in sorted(r["kept_in"].items(), key=lambda kv: -kv[1]):
        print(f"{f:<16} kept in {k:4.0%} of samples, {SECONDS[f]} s")
    print(f"selected: {r['selected']}\nshort list: {SHORT_LIST}")
    print(f"gain of the selected list in log loss: {r['loss_gain_over_short_list']:+.5f} (standard error {r['standard_error']:.5f})")
    print(f"used from now on: {r['use']}")


if __name__ == "__main__":
    main()
