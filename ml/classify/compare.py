"""Paired comparisons for the study in STUDY.md: fold 9 for every choice, then one look at fold 10 and the photos.

    python -m classify.compare screen                 (fold 9: every single run against the baseline seeds)
    python -m classify.compare candidates NAME ...    (fold 9: three-seed ensembles against the current model)
    python -m classify.compare subgroups NAME DEMO   (fold 9: MI by sex and age, without and with age/sex input)
    python -m classify.compare freeze NAME            (fold 9: thresholds of the final model -> decision.json)
    python -m classify.compare test                   (once: final against current on fold 10 and the photos)

NAME is a run without its seed, for example `demo`. Results go to data/classifier_v2/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier

from classify.data import CLASSES, OUT, OUT_V2, clean_age, demo_table, load_signals, load_table
from classify.evaluate import FORMATS, ensemble, f1_threshold, load_photos, resamples, sens_threshold

CURRENT = "mixed"  # the model of notebook 05, read from data/classifier
MI = CLASSES.index("MI")
ABNORMAL = [CLASSES.index(c) for c in ("MI", "STTC", "CD", "HYP", "AFIB")]
RULES = ("sens95", "sens90", "f1", "spec90", "spec95")
SEEDS = (0, 1, 2)


def folder(name: str) -> Path:
    return OUT if name.startswith(CURRENT) else OUT_V2


class Fold:
    """Signals, labels and patients of one split, with cached predictions."""

    def __init__(self, split: str):
        df = load_table()
        self.split, self.rows = split, np.flatnonzero(df["split"] == split)
        self.x = torch.from_numpy(load_signals(df)[self.rows])
        self.df = df.iloc[self.rows]
        self.y = self.df[CLASSES].to_numpy(float)
        self.patients = self.df["patient_id"].to_numpy()

    def predict(self, run: str, mode: str = "exact", fmt: str = "photo") -> np.ndarray:
        """Probabilities of one run (`demo_s0`), or of the mean of its three seeds (`demo`)."""
        if "_s" not in run:
            return np.mean([self.predict(f"{run}_s{s}", mode, fmt) for s in SEEDS], axis=0)
        file = OUT_V2 / "pred" / f"{self.split}_{fmt}_{mode}_{run}.npy"
        if not file.exists():
            file.parent.mkdir(parents=True, exist_ok=True)
            np.save(file, ensemble([run], self.x, FORMATS[fmt], folder(run), demo_table(self.df, mode)))
        return np.load(file)


# --- metrics --------------------------------------------------------------------------------------
def auc(y: np.ndarray, p: np.ndarray, j: int) -> float:
    """Same value as sklearn's roc_auc_score (rank formula), about ten times faster for the bootstrap."""
    ok = ~np.isnan(y[:, j])
    pos, n = y[ok, j] == 1, int(ok.sum())
    n1 = int(pos.sum())
    if n1 in (0, n):
        return float("nan")
    return float((rankdata(p[ok, j])[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * (n - n1)))


def macro(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean([auc(y, p, j) for j in range(len(CLASSES))]))


def mi_auc(y: np.ndarray, p: np.ndarray) -> float:
    return auc(y, p, MI)


def score(y: np.ndarray, p: np.ndarray) -> float:
    return (macro(y, p) + mi_auc(y, p)) / 2


def paired(fn, y: np.ndarray, a: np.ndarray, b: np.ndarray, groups: np.ndarray, n: int = 1000) -> dict:
    """fn(y, a) - fn(y, b) on the same bootstrap draws of whole patients."""
    boot = [fn(y[i], a[i]) - fn(y[i], b[i]) for i in resamples(groups, n)]
    return {"a": fn(y, a), "b": fn(y, b), "diff": fn(y, a) - fn(y, b),
            "ci": [float(q) for q in np.nanpercentile(boot, [2.5, 97.5])]}


def spec_threshold(y: np.ndarray, p: np.ndarray, target: float) -> float:
    """Lowest threshold that leaves at least `target` of the negatives alone (a flag is p >= threshold)."""
    neg = np.sort(p[y == 0])
    return float(np.nextafter(neg[min(int(np.ceil(target * len(neg))), len(neg)) - 1], np.float32(np.inf), dtype=neg.dtype))


def thresholds(y: np.ndarray, p: np.ndarray, rule: str) -> dict[str, float]:
    """One threshold per class. rule: f1, or sensNN / specNN = NN % on this fold."""
    out = {}
    for j, c in enumerate(CLASSES):
        ok = ~np.isnan(y[:, j])
        yy, pp = y[ok, j], p[ok, j]
        out[c] = (f1_threshold(yy, pp) if rule == "f1" else
                  (sens_threshold if rule.startswith("sens") else spec_threshold)(yy, pp, int(rule[4:]) / 100))
    return out


def rate(hit: np.ndarray) -> float:
    return float(np.mean(hit)) if len(hit) else float("nan")


def trade_off(y: np.ndarray, p: np.ndarray, thr: dict[str, float]) -> dict[str, float]:
    """MI sensitivity and specificity, and how often a record gets at least one abnormal flag."""
    flag = p >= np.array([thr[c] for c in CLASSES])
    any_flag, known = flag[:, ABNORMAL].any(1), ~np.isnan(y[:, MI])
    disease = known & (np.nan_to_num(y[:, ABNORMAL]) == 1).any(1)
    return {"MI sensitivity": rate(flag[y[:, MI] == 1, MI]), "MI specificity": rate(~flag[y[:, MI] == 0, MI]),
            "NORM records with an abnormal flag": rate(any_flag[y[:, 0] == 1]),
            "abnormal records with an abnormal flag": rate(any_flag[disease])}


def with_ci(fn, groups: np.ndarray, *arrays, n: int = 1000) -> dict[str, list[float]]:
    """{name: [value, low, high]} for a function returning a dict."""
    value, boot = fn(*arrays), [fn(*(a[i] for a in arrays)) for i in resamples(groups, n)]
    return {k: [v, *(float(q) for q in np.nanpercentile([b[k] for b in boot], [2.5, 97.5]))] for k, v in value.items()}


def false_mi_sources(y: np.ndarray, p: np.ndarray, thr: float) -> dict[str, list]:
    """Share of non-MI records flagged MI, by the other labels they carry: {label: [n, share]}."""
    neg = y[:, MI] == 0
    return {c: [int((neg & (y[:, j] == 1)).sum()), rate(p[neg & (y[:, j] == 1), MI] >= thr)]
            for j, c in enumerate(CLASSES) if c != "MI"}


# --- age and sex ------------------------------------------------------------------------------------
def groups_of(df: pd.DataFrame) -> dict[str, np.ndarray]:
    age, woman = clean_age(df["age"].to_numpy()), df["sex"].to_numpy() == 1  # 0 = male, 1 = female
    out = {"all": np.ones(len(df), bool), "men": ~woman, "women": woman}
    for name, lo, hi in (("under 40", 0, 40), ("40-64", 40, 65), ("65+", 65, 200)):
        for who, m in (("men", ~woman), ("women", woman)):
            out[f"{who} {name}"] = m & (age >= lo) & (age < hi)
    return out | {"under 50": age < 50, "men under 50": ~woman & (age < 50), "women under 50": woman & (age < 50)}


def subgroup_table(df: pd.DataFrame, y: np.ndarray, patients: np.ndarray, models: dict[str, tuple[np.ndarray, float]],
                   n: int = 1000) -> pd.DataFrame:
    """MI sensitivity and specificity by sex and age. models: {name: (probabilities, MI threshold)}; the first one is
    the reference of the paired differences."""
    (ref, (p0, t0)), *others = models.items()
    rows = {}
    for g, m in groups_of(df).items():
        m = m & ~np.isnan(y[:, MI])
        row = {"MI records": int((y[m, MI] == 1).sum()), "other records": int((y[m, MI] == 0).sum())}
        for stat, v in (("sens", 1), ("spec", 0)):
            k = m & (y[:, MI] == v)
            right = {name: ((p[k, MI] >= t) == (v == 1)).astype(float) for name, (p, t) in models.items()}
            row |= {f"{stat} {name}": rate(r) for name, r in right.items()}
            draws = list(resamples(patients[k], n)) if k.sum() else []
            for name, _ in others:
                d = right[name] - right[ref]
                lo, hi = np.percentile([d[i].mean() for i in draws], [2.5, 97.5]) if draws else (np.nan, np.nan)
                row[f"{stat} {name} - {ref}"] = f"{rate(d):+.3f} [{lo:+.3f}, {hi:+.3f}]"
        rows[g] = row
    return pd.DataFrame(rows).T


def demographics_only(train_df: pd.DataFrame, df: pd.DataFrame) -> np.ndarray:
    """Probabilities from age and sex alone (gradient boosting, fixed settings, trained on folds 1-8)."""
    x = lambda d: np.column_stack([clean_age(d["age"]), d["sex"]])  # noqa: E731
    out = []
    for c in CLASSES:
        ok = train_df[c].notna()
        m = HistGradientBoostingClassifier(learning_rate=0.05, max_iter=100, max_leaf_nodes=8, random_state=0)
        out.append(m.fit(x(train_df[ok]), train_df.loc[ok, c]).predict_proba(x(df))[:, 1])
    return np.column_stack(out)


# --- steps ------------------------------------------------------------------------------------------
def single_run(y: np.ndarray, p: np.ndarray) -> dict:
    ok = ~np.isnan(y[:, MI])
    t = sens_threshold(y[ok, MI], p[ok, MI], 0.9)
    return {"macro": macro(y, p), "MI": mi_auc(y, p), "MI spec at sens 0.90": rate(p[y[:, MI] == 0, MI] < t),
            **{c: auc(y, p, j) for j, c in enumerate(CLASSES) if c != "MI"}}


def screen() -> pd.DataFrame:
    """Fold 9, photo format, one row per run. Age/sex runs appear with known and with unknown demographics."""
    v, rows = Fold("val"), {}
    names = [f"{CURRENT}_s{s}" for s in SEEDS] + sorted(f.parent.name for f in OUT_V2.glob("*_s?/best.pt"))
    for n in names:
        for mode in ("exact", "band", "unknown") if "demo" in n else ("exact",):
            r = single_run(v.y, v.predict(n, mode))
            full = v.predict(n, mode, "full")
            h = json.loads((folder(n) / n / "history.json").read_text())["history"]
            rows[n if "demo" not in n else f"{n} {mode}"] = {**r, "macro, full 10 s": macro(v.y, full),
                                                           "minutes": sum(e["seconds"] for e in h) / 60}
    t = pd.DataFrame(rows).T
    for m in ("macro", "MI"):  # against the baseline run with the same seed
        t[f"gain {m}"] = [t.loc[i, m] - t.loc[f"{CURRENT}_{i.split(' ')[0][-2:]}", m] for i in t.index]
    t.to_csv(OUT_V2 / "screen.csv")
    return t


def candidates(names: list[str], against: str = CURRENT) -> dict:
    v, res = Fold("val"), {}
    base = v.predict(against)
    for n in names:
        for mode in ("exact", "band", "unknown", "age", "sex") if "demo" in n else ("exact",):
            p = v.predict(n, mode)
            res[f"{n} {mode}" if "demo" in n else n] = {
                f.__name__: paired(f, v.y, p, base, v.patients) for f in (score, macro, mi_auc)}
        if "demo" in n and n != "demo":  # what age and sex add to the same recipe
            plain = v.predict(n.removesuffix("_demo"))
            res[f"{n} exact, against {n.removesuffix('_demo')}"] = {
                f.__name__: paired(f, v.y, v.predict(n), plain, v.patients) for f in (score, macro, mi_auc)}
    d = demographics_only(load_table().query("split == 'train'"), v.df)
    res["age and sex only"] = {f.__name__: paired(f, v.y, d, base, v.patients) for f in (score, macro, mi_auc)}
    (OUT_V2 / f"candidates_against_{against}.json").write_text(json.dumps(res, indent=1))
    return res


def mi_threshold_like(y: np.ndarray, p: np.ndarray, spec: float) -> float:
    ok = ~np.isnan(y[:, MI])
    return spec_threshold(y[ok, MI], p[ok, MI], spec)


def matched_models(v: Fold, names: dict[str, tuple[str, str]]) -> dict[str, float]:
    """Fold 9 MI thresholds giving every model the specificity the current one has with its f1 threshold."""
    p = v.predict(CURRENT)
    spec = trade_off(v.y, p, thresholds(v.y, p, "f1"))["MI specificity"]
    return {k: mi_threshold_like(v.y, v.predict(*a), spec) for k, a in names.items()}


def subgroups(name: str, demo: str) -> pd.DataFrame:
    """Fold 9: recipe `name` against the same recipe with age and sex, all at the same overall MI specificity."""
    v = Fold("val")
    runs = {name: (name, "exact"), **{f"{demo} {m}": (demo, m) for m in modes(demo)}}
    models = {k: (v.predict(*a), t) for (k, a), t in zip(runs.items(), matched_models(v, runs).values())}
    d = demographics_only(load_table().query("split == 'train'"), v.df)
    p = v.predict(CURRENT)
    spec = trade_off(v.y, p, thresholds(v.y, p, "f1"))["MI specificity"]
    models["age and sex only"] = (d, mi_threshold_like(v.y, d, spec))
    t = subgroup_table(v.df, v.y, v.patients, models)
    t.to_csv(OUT_V2 / f"val_subgroups_{demo}.csv")
    return t


def freeze(name: str) -> dict:
    """decision.json with the keys the server reads, plus the thresholds of every rule for the trade-off table."""
    v = Fold("val")
    mode = "exact"
    dec = {"chosen": name, "models": [f"{name}_s{s}" for s in SEEDS],
           "thresholds": {f: {r: thresholds(v.y, v.predict(name, mode, f), r) for r in RULES} for f in FORMATS},
           "current_thresholds": {f: {r: thresholds(v.y, v.predict(CURRENT, mode, f), r) for r in RULES} for f in FORMATS},
           "matched_MI": matched_models(v, {"current": (CURRENT, mode), **{f"final {m}": (name, m) for m in modes(name)}})}
    (OUT_V2 / "decision.json").write_text(json.dumps(dec, indent=1))
    return dec


def modes(name: str) -> tuple[str, ...]:
    return ("exact", "band", "unknown") if "demo" in name else ("exact",)


def test() -> dict:
    """The single look at fold 10 and at the photos. Refuses to run twice."""
    file = OUT_V2 / "test_results.json"
    if file.exists():
        raise SystemExit(f"{file} exists: fold 10 was already used. Read it instead.")
    dec = json.loads((OUT_V2 / "decision.json").read_text())
    name, res = dec["chosen"], {}
    te = Fold("test")
    fns = (macro, *(_auc_of(c) for c in CLASSES))

    def compare(y, p, q, g) -> dict:
        return {"auroc": {f.__name__: paired(f, y, p, q, g) for f in fns}}

    def operating(y, p, q, g, fmt) -> dict:
        return {r: {"final": with_ci(lambda a, b: trade_off(a, b, dec["thresholds"][fmt][r]), g, y, p),
                    "current": with_ci(lambda a, b: trade_off(a, b, dec["current_thresholds"][fmt][r]), g, y, q),
                    "difference": with_ci(lambda a, b, c: _minus(trade_off(a, b, dec["thresholds"][fmt][r]),
                                                                trade_off(a, c, dec["current_thresholds"][fmt][r])), g, y, p, q)}
                for r in RULES}

    for fmt in FORMATS:
        q = te.predict(CURRENT, fmt=fmt)
        for m in modes(name):
            p = te.predict(name, m, fmt)
            res[f"fold10/{fmt}/{m}"] = compare(te.y, p, q, te.patients) | {"rules": operating(te.y, p, q, te.patients, fmt)}
    q, t = te.predict(CURRENT), dec["matched_MI"]
    models = {"current": (q, t["current"])} | {f"final {m}": (te.predict(name, m), t[f"final {m}"]) for m in modes(name)}
    subgroup_table(te.df, te.y, te.patients, models).to_csv(OUT_V2 / "test_subgroups.csv")
    res["false_MI"] = {k: false_mi_sources(te.y, p, thr) for k, (p, thr) in models.items()}
    d = demographics_only(load_table().query("split == 'train'"), te.df)
    res["fold10/age and sex only"] = compare(te.y, d, q, te.patients)

    df = load_table()
    info, mv, mask = load_photos("crop")
    rec = df.loc[info["ecg_id"]]
    y, g, x = rec[CLASSES].to_numpy(float), info["ecg_id"].to_numpy(), (torch.from_numpy(mv), torch.from_numpy(mask))
    q = ensemble([f"{CURRENT}_s{s}" for s in SEEDS], *x, OUT)
    for m in modes(name):
        p = ensemble(dec["models"], *x, OUT_V2, demo_table(rec, m))
        res[f"photos/{m}"] = compare(y, p, q, g) | {"rules": operating(y, p, q, g, "photo")}
        np.save(OUT_V2 / "pred" / f"photos_{m}_{name}.npy", p)
    np.save(OUT_V2 / "pred" / "photos_current.npy", q)
    file.write_text(json.dumps(res, indent=1))
    return res


def _minus(a: dict, b: dict) -> dict:
    return {k: a[k] - b[k] for k in a}


def _auc_of(c: str):
    def f(y, p):
        return auc(y, p, CLASSES.index(c))
    f.__name__ = c
    return f


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["screen", "candidates", "subgroups", "freeze", "test"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--against", default=CURRENT, help="reference of `candidates`")
    a = ap.parse_args()
    if a.step == "screen":
        print(screen().round(4).to_string())
    elif a.step == "candidates":
        for k, r in candidates(a.names, a.against).items():
            print(f"{k:45s}", "  ".join(f"{m} {v['a']:.4f} ({v['diff']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}])" for m, v in r.items()))
    elif a.step == "subgroups":
        print(subgroups(*a.names).to_string())
    elif a.step == "freeze":
        print(json.dumps(freeze(a.names[0]), indent=1))
    else:
        for k, r in test().items():
            if "auroc" in r:
                print(k, {m: (round(v["a"], 3), round(v["b"], 3), round(v["diff"], 3), np.round(v["ci"], 3).tolist()) for m, v in r["auroc"].items()})
