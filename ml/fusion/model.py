"""Inputs, models and alert policies of the late fusion (all choices fixed in STUDY.md).

A model is a small L2-regularised logistic regression, stored as readable JSON: about thirty numbers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

from classify.data import CLASSES
from fusion.complaint import SYMPTOMS
from fusion.safe import FusionError

# One entry = one field of the form, with the seconds needed to fill it in. Seconds are estimates from research 17, section 6
# (pulse, resp, temp, pain and pain_equivalent: ours). Taking the measurement is not included.
SECONDS = {"age": 4, "sex": 2, "chest_pain": 3, "dyspnoea": 1, "syncope": 1, "palpitations": 1, "weak_dizzy": 1,
           "pain_equivalent": 1, "bp": 6, "pulse": 4, "spo2": 4, "resp": 4, "temp": 4, "pain": 2}
CANDIDATES = list(SECONDS)  # everything a feldsher can know without a laboratory AND that MIMIC has
SHORT_LIST = ["age", "sex", "chest_pain", "dyspnoea", "syncope", "palpitations", "weak_dizzy"]  # by hand: the app's quick form
NUMBERS = {"age": (60, 17), "sbp": (130, 25), "dbp": (75, 15), "pulse": (85, 20), "spo2": (97, 3), "resp": (18, 4),
           "temp": (36.8, 0.6), "pain": (4, 4)}  # fixed (centre, scale)
COLUMNS = {f: [f] for f in CANDIDATES} | {"bp": ["sbp", "dbp"]}
C_GRID = (0.001, 0.01, 0.1, 1.0)
TREES_GRID = (50, 100, 200, 400)
MIN_USED = 50  # an input that is non-zero in fewer training visits is dropped
EXTRA_ALERTS = 0.05  # how many more alerts, as a share of visits, the fusion may add to the ECG flag


# --- inputs -------------------------------------------------------------------------------------
def features(df: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    """Numbers for the chosen fields ("ecg" = the six network outputs).

    Number: scaled value, held within 4 scales, 0 if unknown + "unknown" flag. Symptom: one column for yes, one for no;
    unknown = neither.
    """
    x = {}
    for f in fields:
        if f == "ecg":
            for c in CLASSES:
                p = df[f"p_{c}"].clip(1e-4, 1 - 1e-4)
                x[f"ecg_{c}"] = np.log(p / (1 - p))
        elif f == "sex":
            x["female"] = df["sex"].map({"male": -1.0, "female": 1.0}).astype(float).fillna(0.0)
        elif f in SYMPTOMS:
            x[f"{f}_yes"], x[f"{f}_no"] = (df[f] == 1).astype(float), (df[f] == 0).astype(float)
        else:
            for c in COLUMNS[f]:
                centre, scale = NUMBERS[c]
                x[c] = ((df[c] - centre) / scale).clip(-4, 4).fillna(0.0)
            x[f"{f}_unknown"] = df[COLUMNS[f]].isna().any(axis=1).astype(float)
    return pd.DataFrame(x, index=df.index)


def hide_some(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """A copy with answers removed at random.

    In the hospital a value is often missing because the patient was too ill to be measured; in a village post it is
    missing because nobody had a cuff. Random gaps teach the model mostly the second meaning.
    """
    rng, out = np.random.default_rng(seed), df.copy()
    for f in CANDIDATES:
        gone = rng.random(len(df)) < (0.05 if f in ("age", "sex") else 0.1 if f in SYMPTOMS else 0.3)
        for c in COLUMNS[f]:
            out[c] = out[c].mask(gone)
    return out


# --- models -------------------------------------------------------------------------------------
def fit(train: pd.DataFrame, val: pd.DataFrame, fields: list[str], outcome: str = "ami") -> dict:
    """The regularisation strength is chosen on the validation patients (log loss)."""
    if min(train[outcome].nunique(), val[outcome].nunique()) < 2:
        raise FusionError("too few infarctions to fit a model (expected with a demo; the loading steps did work)")
    both = pd.concat([train, hide_some(train)])
    x, y = features(both, fields), both[outcome].astype(int)
    used = [c for c in x if (x[c] != 0).sum() >= 2 * MIN_USED] or list(x)  # twice: every visit is there twice
    best = None
    for c in C_GRID:
        lr = LogisticRegression(C=c, max_iter=2000).fit(x[used], y)
        m = {"C": c, "intercept": float(lr.intercept_[0]), "weights": dict(zip(used, map(float, lr.coef_[0]))),
             "fields": list(fields)}
        m["val_log_loss"] = float(log_loss(val[outcome].astype(int), predict(m, val)))
        if best is None or m["val_log_loss"] < best["val_log_loss"]:
            best = m
    return best


def predict(model: dict, df: pd.DataFrame) -> np.ndarray:
    x = features(df, model["fields"])
    z = model["intercept"] + sum(w * x[c].to_numpy() for c, w in model["weights"].items())
    return 1 / (1 + np.exp(-z))


def fit_trees(train: pd.DataFrame, val: pd.DataFrame, fields: list[str], outcome: str = "ami") -> HistGradientBoostingClassifier:
    """Check only: the same inputs in a model that can bend and combine them. Number of trees chosen on validation."""
    both = pd.concat([train, hide_some(train)])
    options = [HistGradientBoostingClassifier(max_iter=n, max_depth=3, learning_rate=0.05, min_samples_leaf=50,
                                              early_stopping=False, random_state=0)
               .fit(features(both, fields), both[outcome].astype(int)) for n in TREES_GRID]
    loss = [log_loss(val[outcome].astype(int), m.predict_proba(features(val, fields))[:, 1]) for m in options]
    return options[int(np.argmin(loss))]


def simple_score(df: pd.DataFrame, thresholds: dict[str, float]) -> np.ndarray:
    """A comparison without any fitting, 0 to 6 points: age, main symptom, ECG flags. NOT a validated clinical score."""
    age = (df["age"] >= 45).astype(int) + (df["age"] >= 65)
    symptom = np.where(df["chest_pain"] == 1, 2, (df[["dyspnoea", "syncope", "pain_equivalent"]] == 1).any(axis=1))
    other = np.any([df[f"p_{c}"] >= thresholds[c] for c in ("STTC", "CD", "HYP", "AFIB")], axis=0)
    return (age + symptom + np.where(df["p_MI"] >= thresholds["MI"], 2, other)).to_numpy(float)


# --- alert policies -----------------------------------------------------------------------------
def raise_only(ecg_flag: np.ndarray, score: np.ndarray, threshold: float) -> np.ndarray:
    """The fusion can add an alert. It can never remove the one of the ECG."""
    return ecg_flag | (score >= threshold)


def threshold_for(ecg_flag: np.ndarray, score: np.ndarray, extra: float = EXTRA_ALERTS) -> float:
    """Lowest threshold that adds at most `extra` alerts (share of all visits) to the ECG flag."""
    new = np.sort(score[~ecg_flag])[::-1]
    k = int(extra * len(score))
    if k >= len(new):
        return float(new[-1]) if len(new) else np.inf
    return float(np.nextafter(new[k], np.inf))
