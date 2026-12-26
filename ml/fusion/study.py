"""Fit on train, choose on validation, then look at the test patients once (rules fixed in STUDY.md).

    python -m fusion.study fit                     after fusion.select (also --format full / photo_noisy)
    python -m fusion.study test                    refuses to run twice

Prints rounded counts and aggregate measures only; the same text goes to report_<format>.txt in MIMIC_OUT.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from fusion.model import CANDIDATES, features, fit, fit_trees, predict, raise_only, simple_score, threshold_for
from fusion.safe import MIN_CELL, FusionError, count, guarded, out_dir, rate

FORMATS = ("photo", "full", "photo_noisy")
MIN_EVENTS = 100  # test infarctions needed for any conclusion
MIN_GAIN = 0.02  # AUROC gain over the ECG alone that would be worth the extra questions
MAX_LOSS = 0.05  # largest acceptable loss of sensitivity in a watched subgroup
SUBGROUPS = {
    "women under 50": lambda d: (d["sex"] == "female") & (d["age"] < 50),
    "women 50 and over": lambda d: (d["sex"] == "female") & (d["age"] >= 50),
    "men": lambda d: d["sex"] == "male",
    "75 and over": lambda d: d["age"] >= 75,
    "chest pain": lambda d: d["chest_pain"] == 1,
    "no chest pain mentioned": lambda d: d["chest_pain"] != 1,
}
WATCHED = ("women under 50", "75 and over")


# --- measures -----------------------------------------------------------------------------------
def auroc(y: np.ndarray, p: np.ndarray, w: np.ndarray | None = None) -> float:
    """Weighted AUROC, ties count for one half. Same value as scikit-learn, faster in the bootstrap."""
    w = np.ones(len(y)) if w is None else w
    _, rank = np.unique(p, return_inverse=True)
    pos, neg = np.bincount(rank, w * y), np.bincount(rank, w * (1 - y))
    total = pos.sum() * neg.sum()
    return float((pos * (np.cumsum(neg) - neg / 2)).sum() / total) if total else float("nan")


def bootstrap_weights(patients: np.ndarray, n: int, seed: int = 0):
    """How often each visit is drawn when whole patients are drawn with replacement."""
    rng = np.random.default_rng(seed)
    _, who = np.unique(patients, return_inverse=True)
    k = who.max() + 1
    for _ in range(n):
        yield np.bincount(rng.integers(0, k, k), minlength=k)[who].astype(float)


def interval(values: list[float]) -> list[float]:
    return [float(q) for q in np.nanpercentile(values, [2.5, 97.5])]


def compare(y: np.ndarray, scores: dict[str, np.ndarray], alerts: dict[str, np.ndarray], patients: np.ndarray,
            n_boot: int = 1000) -> dict:
    """AUROC of each score, sensitivity and alert rate of each policy, and paired differences with intervals."""
    def once(w: np.ndarray) -> dict:
        r = {f"auroc {k}": auroc(y, s, w) for k, s in scores.items()}
        r |= {f"gain over {k}": r["auroc fusion"] - r[f"auroc {k}"] for k in scores if k != "fusion"}
        sens = {k: float((w * y * a).sum() / (w * y).sum()) if (w * y).sum() else float("nan") for k, a in alerts.items()}
        r |= {f"alerts {k}": float((w * a).sum() / w.sum()) for k, a in alerts.items()}
        return r | {"sens fusion - matched ECG": sens["ECG or fusion"] - sens["ECG, same extra alerts"]}

    point = once(np.ones(len(y)))
    boot = [once(w) for w in bootstrap_weights(patients, n_boot)]
    return {k: {"value": v, "ci": interval([b[k] for b in boot])} for k, v in point.items()}


def calibration(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """(observed / expected events, slope). Ideal: 1 and 1."""
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    slope = LogisticRegression(C=1e6, max_iter=2000).fit(z[:, None], y).coef_[0, 0]
    return float(y.sum() / p.sum()), float(slope)


def reliability(y: np.ndarray, p: np.ndarray, groups: int = 5) -> list[str]:
    """Predicted against observed frequency, visits sorted by predicted risk."""
    parts = np.array_split(np.argsort(p, kind="stable"), groups)
    return [f"  fifth {i + 1}: predicted {p[k].mean():.3f}, observed {rate(int(y[k].sum()), len(k))}" for i, k in enumerate(parts)]


def error_table(d: pd.DataFrame, alert: np.ndarray, thr: dict[str, float]) -> list[str]:
    """Who is missed and who is alerted for nothing? Shares only."""
    y = d["ami"].to_numpy(bool)
    traits = {"women": d["sex"] == "female", "under 50": d["age"] < 50, "75 and over": d["age"] >= 75, "chest pain": d["chest_pain"] == 1,
              "no known symptom": ~(d[["chest_pain", "dyspnoea", "syncope", "pain_equivalent"]] == 1).any(axis=1),
              "old-infarction code": d["old_mi"].astype(bool), "network: AF": d["p_AFIB"] >= thr["AFIB"],
              "network: conduction": d["p_CD"] >= thr["CD"], "network: nothing abnormal":
              ~np.any([d[f"p_{c}"] >= thr[c] for c in ("MI", "STTC", "CD", "HYP", "AFIB")], axis=0)}
    kinds = {"missed": y & ~alert, "caught": y & alert, "false alert": ~y & alert, "rightly quiet": ~y & ~alert}
    lines = [f"{'':<27}" + "".join(f"{k:>15}" for k in kinds), f"{'visits':<27}" + "".join(f"{count(int(m.sum())):>15}" for m in kinds.values())]
    return lines + [f"{t:<27}" + "".join(f"{rate(int((np.asarray(v) & m).sum()), int(m.sum())):>15}" for m in kinds.values())
                    for t, v in traits.items()]


# --- decision -----------------------------------------------------------------------------------
def verdict(res: dict, groups: dict[str, dict | None], n_events: int) -> list[str]:
    """The decision rules of STUDY.md, applied by code so that they cannot be bent afterwards."""
    if n_events < MIN_EVENTS:
        return [f"NO CONCLUSION: fewer than {MIN_EVENTS} infarctions in the test patients."]
    gain = res["gain over ecg"]
    others = [res[f"gain over {k}"]["ci"][0] > 0 for k in ("age_sex", "clinical", "simple score")]
    checks = {
        f"1. AUROC gain over the ECG alone at least {MIN_GAIN}, interval above 0": gain["value"] >= MIN_GAIN and gain["ci"][0] > 0,
        "2. better than age+sex, clinical alone and the simple score": all(others),
        "3. more infarctions caught than by the ECG with as many extra alerts": res["sens fusion - matched ECG"]["ci"][0] > 0,
    }
    lines = [f"{'yes' if ok else 'NO ':>3}  {k}" for k, ok in checks.items()]
    safe = True
    for g in WATCHED:
        d = groups.get(g)
        if d is None:
            state = "not decided, too few infarctions"
        else:
            r = d["sens fusion - matched ECG"]
            harmed, sure = r["value"] < -MAX_LOSS, r["ci"][0] >= -MAX_LOSS
            state = "HARMED" if harmed else "ok" if sure else "not decided, interval too wide"
        safe &= state == "ok"
        lines.append(f"     4. {g}: {state}")
    good = all(checks.values())
    lines.append("RESULT: " + ("positive; next step is external validation, not use" if good and safe else
                               "gain seen, safety in the watched groups NOT shown" if good else
                               "negative: keep the ECG network and the written rules, do not add the fusion"))
    return lines


# --- commands -----------------------------------------------------------------------------------
def load(out: Path, fmt: str) -> pd.DataFrame:
    files = [out / "cohort.csv", out / f"ecg_{fmt}.csv"]
    if not all(f.exists() for f in (*files, out / f"ecg_{fmt}.done")):
        raise FusionError("run fusion.cohort, then fusion.ecg until it finishes")
    visits = pd.read_csv(files[0])
    df = visits.merge(pd.read_csv(files[1]), on="study_id")
    print(f"visits without a usable ECG file, left out: {count(len(visits) - len(df))} of {count(len(visits))}")
    where = df.groupby("subject_id")["split"].nunique()
    if (where > 1).any():
        raise FusionError("a patient is in two splits")
    return df


def ecg_thresholds(fmt: str) -> dict[str, float]:
    """The network's own frozen thresholds (rule f1). Not tuned here."""
    from classify.data import OUT_V2

    folder = Path(os.environ.get("ECG_CLASSIFIER_DIR") or OUT_V2)
    return json.loads((folder / "decision.json").read_text())["thresholds"]["full" if fmt == "full" else "photo"]["f1"]


def do_fit(df: pd.DataFrame, thr: dict[str, float], fields: list[str]) -> dict:
    """fields: the form chosen by fusion.select."""
    d = df[~df["gives_away"]]
    train, val = d[d["split"] == "train"], d[d["split"] == "val"]
    sets = {"ecg": ["ecg"], "age_sex": ["age", "sex"], "clinical": fields, "fusion": ["ecg", *fields],
            "fusion, long form": ["ecg", *CANDIDATES]}
    models = {k: fit(train, val, s) for k, s in sets.items()}
    flag = (val["p_MI"] >= thr["MI"]).to_numpy()
    cut = {k: threshold_for(flag, predict(models[k], val)) for k in ("fusion", "ecg")}
    return {"models": models, "trees": fit_trees(train, val, sets["fusion"]), "cut": cut, "ecg_thresholds": thr}


def score(d: pd.DataFrame, study: dict) -> tuple[dict, dict]:
    scores = {k: predict(m, d) for k, m in study["models"].items()}
    scores["fusion, trees"] = study["trees"].predict_proba(features(d, study["models"]["fusion"]["fields"]))[:, 1]
    scores["simple score"] = simple_score(d, study["ecg_thresholds"])
    flag = (d["p_MI"] >= study["ecg_thresholds"]["MI"]).to_numpy()
    alerts = {"ECG flag": flag, "ECG or fusion": raise_only(flag, scores["fusion"], study["cut"]["fusion"]),
              "ECG, same extra alerts": raise_only(flag, scores["ecg"], study["cut"]["ecg"])}
    return scores, alerts


def enough(y: np.ndarray) -> bool:
    return min(y.sum(), len(y) - y.sum()) >= MIN_CELL


def do_test(df: pd.DataFrame, study: dict, n_boot: int = 1000) -> list[str]:
    everyone = df[df["split"] == "test"]
    d = everyone[~everyone["gives_away"]]
    y = d["ami"].to_numpy(int)
    if not enough(y):
        raise FusionError("too few infarctions among the test patients to print anything")
    show = lambda r, f="+.3f": f"{r['value']:{f}} [{r['ci'][0]:{f}}, {r['ci'][1]:{f}}]"  # noqa: E731
    scores, alerts = score(d, study)
    res = compare(y, scores, alerts, d["subject_id"].to_numpy(), n_boot)
    lines = [f"test: {count(len(d))} visits, {count(d['subject_id'].nunique())} patients, {count(y.sum())} infarctions", ""]
    lines += [f"{k:<32} {show(v, '+.3f' if 'gain' in k or ' - ' in k else '.3f')}" for k, v in res.items()]
    lines += [""] + [f"sensitivity, {k:<24} {rate(int(a[y == 1].sum()), int(y.sum()))}" for k, a in alerts.items()]
    oe, slope = calibration(y, scores["fusion"])
    lines += ["", f"fusion calibration: observed/expected {oe:.2f}, slope {slope:.2f}", *reliability(y, scores["fusion"]),
              "", "errors of 'ECG or fusion' (share of each column):", *error_table(d, alerts["ECG or fusion"], study["ecg_thresholds"]),
              "", "subgroups (AUROC ECG -> fusion):"]

    groups = {}
    for name, pick in SUBGROUPS.items():
        g = d[pick(d)]
        yg = g["ami"].to_numpy(int)
        groups[name] = None
        if not enough(yg):
            lines.append(f"  {name}: fewer than {MIN_CELL} infarctions, not shown")
            continue
        groups[name] = r = compare(yg, *score(g, study), g["subject_id"].to_numpy(), n_boot)
        lines.append(f"  {name}: {count(yg.sum())} infarctions, {r['auroc ecg']['value']:.3f} -> {r['auroc fusion']['value']:.3f}, "
                     f"gain {show(r['gain over ecg'])}, sensitivity against matched ECG {show(r['sens fusion - matched ECG'])}")

    lines += ["", "robustness (AUROC of ECG and fusion):"]
    vitals = ["sbp", "dbp", "pulse", "spo2", "resp", "temp"]
    variants = {"vital signs not measured": d.assign(**dict.fromkeys(vitals, np.nan)),
                "SpO2 not measured": d.assign(spo2=np.nan),
                "first visit of each patient only": d.drop_duplicates("subject_id"),
                "with complaints that give the diagnosis away": everyone}
    checks = [(k, v, "ami") for k, v in variants.items()]
    checks += [("outcome: first-listed code only", d, "ami_first"), ("outcome: without type 2 codes", d, "ami_not_type2"),
               ("outcome: with unstable angina", d, "acs"), ("without visits that have an old-infarction code", d[~d["old_mi"]], "ami")]
    for name, v, outcome in checks:
        yv = v[outcome].to_numpy(int)
        s = score(v, study)[0]
        lines.append(f"  {name}: " + (f"{auroc(yv, s['ecg']):.3f}, {auroc(yv, s['fusion']):.3f}" if enough(yv) else "not shown"))
    return lines + ["", "decision rules:"] + verdict(res, groups, int(y.sum()))


@guarded
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["fit", "test"])
    ap.add_argument("--format", choices=FORMATS, default="photo")
    a = ap.parse_args()
    out = out_dir()
    df, file, opened = load(out, a.format), out / f"study_{a.format}.joblib", out / f"test_opened_{a.format}.txt"
    if opened.exists():
        raise FusionError("the test patients were already used for this format; see STUDY.md, deviations")
    if a.step == "fit":
        chosen = out / f"fields_{a.format}.json"
        if not chosen.exists():
            raise FusionError("run fusion.select first")
        study = do_fit(df, ecg_thresholds(a.format), json.loads(chosen.read_text())["fields"])
        joblib.dump(study, file)
        (out / f"weights_{a.format}.json").write_text(json.dumps(study["models"], indent=1))  # to read, not to load
        for k, m in study["models"].items():
            print(f"{k:>17}: C = {m['C']}, validation log loss {m['val_log_loss']:.4f}, {len(m['weights'])} inputs")
        print("fusion weights:", {k: round(w, 2) for k, w in study["models"]["fusion"]["weights"].items()})
        val = df[(df["split"] == "val") & ~df["gives_away"]]
        print("\nerrors on the validation patients (these may be studied, the test patients may not):")
        print("\n".join(error_table(val, score(val, study)[1]["ECG or fusion"], study["ecg_thresholds"])))
        return
    if not file.exists():
        raise FusionError("run the fit step first")
    study = joblib.load(file)  # our own file
    text = "\n".join(do_test(df, study))
    opened.write_text("opened\n")  # after the computation: a crash shows nothing, so it does not use up the test
    (out / f"report_{a.format}.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
