"""Choose on fold 9, then report on fold 10 and on the real photos.

    python -m classify.evaluate select --candidates mixed_s0 mixed_s1 mixed_s2   (fold 9 only)
    python -m classify.evaluate test                                            (fold 10 + photos)

`select` compares single models with their ensemble (mean probability) and freezes the choice and
the decision thresholds in data/classifier/decision.json. `test` only reads that file.
Confidence intervals: bootstrap over patients (fold 10) or over printed records (photos).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

from classify.data import CLASSES, DATA, OUT, digitised_to_input, load_signals, load_table, photo_mask
from classify.train import aurocs, load_model, predict

FULL = torch.ones(12, 1000, dtype=torch.bool)
FORMATS = {"full": FULL, "photo": photo_mask()}
PHOTO_WORK, PACK = DATA / "photo_work", DATA / "photo_pack"
STATS = ["auroc", "auprc", "sens", "spec", "ppv", "f1"]


def ensemble(names: list[str], mv: torch.Tensor, mask: torch.Tensor, out: Path = OUT,
             demo: np.ndarray | None = None) -> np.ndarray:
    return np.mean([predict(load_model(n, out), mv, mask, demo=demo) for n in names], axis=0)


# --- fold 9: thresholds -------------------------------------------------------------------------
def f1_threshold(y: np.ndarray, p: np.ndarray) -> float:
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-12)
    return float(thr[np.argmax(f1[:-1])])


def sens_threshold(y: np.ndarray, p: np.ndarray, target: float = 0.90) -> float:
    """Highest threshold that still catches `target` of the positives."""
    pos = np.sort(p[y == 1])
    return float(pos[int(np.floor((1 - target) * len(pos)))])


def select(candidates: list[str], out: Path = OUT) -> dict:
    df = load_table()
    rows = np.flatnonzero(df["split"] == "val")
    x, y = torch.from_numpy(load_signals(df)[rows]), df[CLASSES].to_numpy(float)[rows]
    options = {n: [n] for n in candidates}
    if len(candidates) > 1:
        options["ensemble"] = candidates
    p = {o: {f: ensemble(names, x, m, out) for f, m in FORMATS.items()} for o, names in options.items()}
    scores = {o: {f: aurocs(y, p[o][f]) for f in FORMATS} for o in options}
    best = max(options, key=lambda o: scores[o]["photo"]["macro"])
    thr = {f: {rule: {} for rule in ("f1", "sens90")} for f in FORMATS}
    for f in FORMATS:
        for j, c in enumerate(CLASSES):
            ok = ~np.isnan(y[:, j])
            thr[f]["f1"][c] = f1_threshold(y[ok, j], p[best][f][ok, j])
            thr[f]["sens90"][c] = sens_threshold(y[ok, j], p[best][f][ok, j])
    decision = {"chosen": best, "models": options[best], "val_auroc": scores, "thresholds": thr}
    (out / "decision.json").write_text(json.dumps(decision, indent=1))
    return decision


# --- metrics ------------------------------------------------------------------------------------
def point_metrics(y: np.ndarray, p: np.ndarray, thr: float) -> dict[str, float]:
    pos, hit = y == 1, p >= thr
    tp, fp = int((pos & hit).sum()), int((~pos & hit).sum())
    n_pos, n_neg = int(pos.sum()), int((~pos).sum())
    div = lambda a, b: a / b if b else float("nan")  # noqa: E731
    both = n_pos > 0 and n_neg > 0
    return {"auroc": float(roc_auc_score(pos, p)) if both else float("nan"),
            "auprc": float(average_precision_score(pos, p)) if both else float("nan"),
            "sens": div(tp, n_pos), "spec": div(n_neg - fp, n_neg), "ppv": div(tp, tp + fp),
            "f1": div(2 * tp, tp + fp + n_pos), "tp": tp, "fp": fp, "n_pos": n_pos, "n_neg": n_neg}


def resamples(groups: np.ndarray, n: int, seed: int = 0):
    """Row indices of `n` bootstrap samples that draw whole groups (patients or records)."""
    rng = np.random.default_rng(seed)
    _, code = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(code == g) for g in range(code.max() + 1)]
    for _ in range(n):
        yield np.concatenate([members[g] for g in rng.integers(0, len(members), len(members))])


def evaluate(y: np.ndarray, p: np.ndarray, thr: dict[str, float], groups: np.ndarray, n_boot: int = 1000) -> dict:
    """{class: {metric: value, metric_ci: [low, high]}, macro: {...}}; unknown labels are left out."""
    def run(idx: np.ndarray) -> dict:
        r = {}
        for j, c in enumerate(CLASSES):
            rows = idx[~np.isnan(y[idx, j])]
            r[c] = point_metrics(y[rows, j], p[rows, j], thr[c])
        return r

    res = run(np.arange(len(y)))
    boot = [run(i) for i in resamples(groups, n_boot)]
    ci = lambda v: [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]  # noqa: E731
    for c in CLASSES:
        for s in STATS:
            res[c][f"{s}_ci"] = ci([b[c][s] for b in boot])
        ok = ~np.isnan(y[:, CLASSES.index(c)])
        res[c]["n_groups_pos"] = int(len(set(groups[ok & (y[:, CLASSES.index(c)] == 1)])))
        res[c]["ece"] = ece(y[ok, CLASSES.index(c)], p[ok, CLASSES.index(c)])
    macro = lambda r: float(np.mean([r[c]["auroc"] for c in CLASSES]))  # noqa: E731
    res["macro"] = {"auroc": macro(res), "auroc_ci": ci([macro(b) for b in boot])}
    return res


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    b = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum(abs(p[b == k].mean() - y[b == k].mean()) * (b == k).mean() for k in range(bins) if (b == k).any()))


def macro_difference(y: np.ndarray, a: np.ndarray, b: np.ndarray, groups: np.ndarray, n_boot: int = 1000) -> dict:
    """Macro AUROC of `a` minus that of `b` on the same rows, with a paired bootstrap interval."""
    d = lambda i: aurocs(y[i], a[i])["macro"] - aurocs(y[i], b[i])["macro"]  # noqa: E731
    boot = [d(i) for i in resamples(groups, n_boot)]
    return {"diff": d(np.arange(len(y))), "ci": [float(q) for q in np.nanpercentile(boot, [2.5, 97.5])]}


def table(res: dict) -> pd.DataFrame:
    """Readable version of an `evaluate` result."""
    show = lambda r, s: f"{r[s]:.2f} [{r[s + '_ci'][0]:.2f}, {r[s + '_ci'][1]:.2f}]"  # noqa: E731
    rows = {c: {"positives / n": f"{res[c]['n_pos']} / {res[c]['n_pos'] + res[c]['n_neg']}",
                **{s: show(res[c], s) for s in STATS}} for c in CLASSES}
    return pd.DataFrame(rows).T


# --- fold 10 and photos -------------------------------------------------------------------------
def test_ptbxl(decision: dict, reference: str | None = None, out: Path = OUT) -> dict:
    df = load_table()
    te = df[df["split"] == "test"]
    x, y = torch.from_numpy(load_signals(df)[np.flatnonzero(df["split"] == "test")]), te[CLASSES].to_numpy(float)
    groups, res = te["patient_id"].to_numpy(), {}
    for f, m in FORMATS.items():
        p = ensemble(decision["models"], x, m, out)
        pd.DataFrame(p, index=te.index, columns=CLASSES).to_csv(out / f"test_{f}_probabilities.csv")
        for rule, thr in decision["thresholds"][f].items():
            res[f"{f}/{rule}"] = evaluate(y, p, thr, groups, 1000)
        if reference and (out / reference / "best.pt").exists():
            q = ensemble([reference], x, m, out)
            res[f"{f}/{reference}"] = {"auroc": aurocs(y, q), "main_minus_reference": macro_difference(y, p, q, groups)}
    return res


def load_photos(variant: str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """3x4 pages only. variant: `crop` (phone photos) or `pages` (clean page images)."""
    pack = pd.read_csv(PACK / "pack.csv", dtype={"variant": str}).fillna({"variant": ""}).set_index("page")
    if variant == "pages":
        files = sorted((PHOTO_WORK / "sig" / "pages").glob("*.npz"))
        info = pd.DataFrame({"file": files, "page": [int(f.stem.split("_")[1]) for f in files], "series": "original"})
    else:
        info = pd.read_csv(PHOTO_WORK / "index.csv")[["file", "page", "series"]]
        info["file"] = [PHOTO_WORK / "sig" / variant / f"{Path(f).stem}.npz" for f in info["file"]]
    info = info.join(pack[["base_record", "variant", "class"]], on="page")
    info = info[info["variant"].isin(["", "bw"])].reset_index(drop=True)
    info["ecg_id"] = info["base_record"].str[:5].astype(int)
    mv, mask = [], []
    for f in info["file"]:
        with np.load(f) as z:
            a, b = digitised_to_input({k: z[k] for k in z.files if k != "mask"})
        mv.append(a)
        mask.append(b)
    mv, mask = np.stack(mv), np.stack(mask)
    info["leads_ok"] = usable_leads(mask).sum(1)
    info["name"] = [Path(f).stem for f in info.pop("file")]
    return info, mv, mask


def usable_leads(mask: np.ndarray) -> np.ndarray:
    """(..., 12) bool: at least half of the lead's 2.5 s was recovered."""
    return mask.sum(-1) >= 125


def test_photos(decision: dict, out: Path = OUT) -> dict:
    df = load_table()
    signals, thr = load_signals(df), decision["thresholds"]["photo"]
    res = {}
    for variant in ("crop", "pages"):
        info, mv, mask = load_photos(variant)
        y = df.loc[info["ecg_id"], CLASSES].to_numpy(float)
        true_mv = torch.from_numpy(signals[df.index.get_indexer(info["ecg_id"])])
        p = ensemble(decision["models"], torch.from_numpy(mv), torch.from_numpy(mask), out)
        q = ensemble(decision["models"], true_mv, FORMATS["photo"], out)  # same rows, perfect digitiser
        g = info["ecg_id"].to_numpy()
        cut = np.array([thr["f1"][c] for c in CLASSES])
        same = (p >= cut) == (q >= cut)
        res[variant] = {
            "n": len(info), "n_records": int(len(set(g))), "leads_below_12": int((info["leads_ok"] < 12).sum()),
            "image": {r: evaluate(y, p, thr[r], g) for r in thr}, "true_signal": {r: evaluate(y, q, thr[r], g) for r in thr},
            "macro_image_minus_true": macro_difference(y, p, q, g),
            "same_decision": {c: float(same[:, j].mean()) for j, c in enumerate(CLASSES)},
            "mean_abs_prob_diff": {c: float(np.abs(p - q)[:, j].mean()) for j, c in enumerate(CLASSES)},
            "by_series": {s: {"n": int((info["series"] == s).sum()), "same_decision": float(same[info["series"] == s].mean()),
                              "mean_abs_prob_diff": float(np.abs(p - q)[info["series"] == s].mean())}
                          for s in info["series"].unique()},
        }
        info[[f"y_{c}" for c in CLASSES]] = y
        info[[f"p_{c}" for c in CLASSES]] = p
        info[[f"true_{c}" for c in CLASSES]] = q
        info.to_csv(out / f"photo_{variant}_probabilities.csv", index=False)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["select", "test"])
    ap.add_argument("--candidates", nargs="+", default=["mixed_s0", "mixed_s1", "mixed_s2"])
    ap.add_argument("--reference", default="full_s0", help="model trained on complete signals only, for comparison")
    a = ap.parse_args()
    if a.step == "select":
        d = select(a.candidates)
        print(json.dumps({"chosen": d["chosen"], "val_auroc": d["val_auroc"], "thresholds": d["thresholds"]}, indent=1))
    else:
        d = json.loads((OUT / "decision.json").read_text())
        results = {"ptbxl": test_ptbxl(d, a.reference)}
        if (PHOTO_WORK / "index.csv").exists():
            results["photos"] = test_photos(d)
        (OUT / "results.json").write_text(json.dumps(results, indent=1))
        for k, r in results["ptbxl"].items():
            print(f"\n== fold 10, {k}")
            print(table(r).to_string() if "macro" in r else json.dumps(r, indent=1))
            if "macro" in r:
                print("macro AUROC", r["macro"])
        for v, r in results.get("photos", {}).items():
            print(f"\n== photos, {v}: {r['n']} images of {r['n_records']} records")
            for k in ("image", "true_signal"):
                print(k, r[k]["f1"]["macro"])
                print(table(r[k]["f1"]).to_string())
            print({k: r[k] for k in ("leads_below_12", "macro_image_minus_true", "same_decision", "by_series")})
