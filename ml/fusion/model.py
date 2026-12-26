"""Inputs, models and alert policies of the late fusion (all choices fixed in STUDY.md).

A model is a small L2-regularised logistic regression, stored as readable JSON: about thirty numbers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

from classify.data import CLASSES
from fusion.complaint import SYMPTOMS
from fusion.safe import FusionError

NUMBERS = {"age": (60, 17), "sbp": (130, 25), "dbp": (75, 15), "pulse": (85, 20), "spo2": (97, 3)}  # fixed (centre, scale)
SETS = {"ecg": ("ecg",), "age_sex": ("age_sex",), "clinical": ("age_sex", "answers"), "fusion": ("ecg", "age_sex", "answers")}
C_GRID = (0.001, 0.01, 0.1, 1.0)
MIN_USED = 50  # an input that is non-zero in fewer training visits is dropped
EXTRA_ALERTS = 0.05  # how many more alerts, as a share of visits, the fusion may add to the ECG flag


# --- inputs -------------------------------------------------------------------------------------
def features(df: pd.DataFrame, parts: tuple[str, ...]) -> pd.DataFrame:
    """Numbers: scaled value (0 if unknown) + "unknown" flag. Symptoms: one column for yes, one for no; unknown = neither."""
    x = {}
    if "ecg" in parts:
        for c in CLASSES:
            p = df[f"p_{c}"].clip(1e-4, 1 - 1e-4)
            x[f"ecg_{c}"] = np.log(p / (1 - p))
    numbers = (["age"] if "age_sex" in parts else []) + (["sbp", "dbp", "pulse", "spo2"] if "answers" in parts else [])
    for c in numbers:
        centre, scale = NUMBERS[c]
        x[c] = ((df[c] - centre) / scale).fillna(0.0)
        x[f"{c}_unknown"] = df[c].isna().astype(float)
    if "age_sex" in parts:
        x["female"] = df["sex"].map({"male": -1.0, "female": 1.0}).astype(float).fillna(0.0)
    if "answers" in parts:
        for c in SYMPTOMS:
            x[f"{c}_yes"], x[f"{c}_no"] = (df[c] == 1).astype(float), (df[c] == 0).astype(float)
    return pd.DataFrame(x, index=df.index)


def hide_some(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """A copy with answers removed at random.

    In the hospital a value is often missing because the patient was too ill to be measured; in a village post it is
    missing because nobody had a cuff. Random gaps teach the model mostly the second meaning.
    """
    rng, out = np.random.default_rng(seed), df.copy()
    for columns, share in [(["age"], 0.05), (["sex"], 0.05), (["sbp", "dbp"], 0.3), (["pulse"], 0.3), (["spo2"], 0.3),
                           *[([s], 0.1) for s in SYMPTOMS]]:
        gone = rng.random(len(df)) < share
        for c in columns:
            out[c] = out[c].mask(gone)
    return out


# --- models -------------------------------------------------------------------------------------
def fit(train: pd.DataFrame, val: pd.DataFrame, parts: tuple[str, ...], outcome: str = "ami") -> dict:
    """The regularisation strength is chosen on the validation patients (log loss)."""
    if min(train[outcome].nunique(), val[outcome].nunique()) < 2:
        raise FusionError("too few infarctions to fit a model (expected with a demo; the loading steps did work)")
    both = pd.concat([train, hide_some(train)])
    x, y = features(both, parts), both[outcome].astype(int)
    used = [c for c in x if (x[c] != 0).sum() >= 2 * MIN_USED] or list(x)  # twice: every visit is there twice
    best = None
    for c in C_GRID:
        lr = LogisticRegression(C=c, max_iter=2000).fit(x[used], y)
        m = {"C": c, "intercept": float(lr.intercept_[0]), "weights": dict(zip(used, map(float, lr.coef_[0]))),
             "parts": list(parts)}
        m["val_log_loss"] = float(log_loss(val[outcome].astype(int), predict(m, val)))
        if best is None or m["val_log_loss"] < best["val_log_loss"]:
            best = m
    return best


def predict(model: dict, df: pd.DataFrame) -> np.ndarray:
    x = features(df, tuple(model["parts"]))
    z = model["intercept"] + sum(w * x[c].to_numpy() for c, w in model["weights"].items())
    return 1 / (1 + np.exp(-z))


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
