"""Acute infarction study. Plan and rules: STUDY.md.

    python -m acute.study train        six networks (three fine-tuned, three from scratch); resumes run by run
    python -m acute.study choose       validation patients: candidate and thresholds, written to decision.json
    python -m acute.study test         test patients, PTB-XL and phone photos; refuses to run twice
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from torch.nn.functional import binary_cross_entropy_with_logits

from acute.data import CACHE, OUT, load_table
from classify import data as ptb
from classify.evaluate import PACK, PHOTO_WORK, resamples
from classify.model import ECGNet
from classify.train import device, load_model, predict

SEEDS, EPOCHS, BATCH = (0, 1, 2), 15, 128
LR = {"finetuned": 1e-3, "scratch": 3e-3}
SPECIFICITY = 0.90
SUBTYPES = ["AMI", "STEMI", "NSTEMI", "OMI"]


# --- training -----------------------------------------------------------------------------------
def new_network(kind: str, seed: int) -> ECGNet:
    """Same architecture as the present classifier, with one output instead of six."""
    torch.manual_seed(seed)
    start = load_model(f"combined_s{seed}", ptb.OUT_V2).cpu()
    net = ECGNet(n_out=1, per_lead=True)
    if kind == "finetuned":
        net.features.load_state_dict(start.features.state_dict())
    return net


def train_one(kind: str, seed: int, x: torch.Tensor, df: pd.DataFrame, epochs: int = EPOCHS) -> float:
    """Best epoch by validation AUROC in photo format. The test patients are never read here."""
    path = OUT / f"{kind}_s{seed}.pt"
    if path.exists():
        return torch.load(path, map_location="cpu", weights_only=True)["val_auroc"]
    dev, y = device(), torch.from_numpy(df["AMI"].to_numpy(np.float32))
    rows, val = (np.flatnonzero(df["split"] == s) for s in ("train", "val"))
    xt, yt, xv, yv = x[rows].to(dev), y[rows].to(dev), x[val], y[val].numpy()
    net = new_network(kind, seed).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=LR[kind], weight_decay=0.01)
    steps = len(rows) // BATCH
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, LR[kind], total_steps=steps * epochs)
    g, best, t0 = torch.Generator(dev).manual_seed(seed), {"val_auroc": 0.0}, time.time()
    for epoch in range(epochs):
        net.train()
        order, total = torch.randperm(len(rows), device=dev, generator=g), 0.0
        for i in range(steps):
            k = order[i * BATCH : (i + 1) * BATCH]
            mv, mask = ptb.augment(xt[k].float() / 1000, torch.rand(len(k), device=dev, generator=g) < 0.7, g)
            loss = binary_cross_entropy_with_logits(net(ptb.prepare(mv, mask))[:, 0], yt[k])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sched.step()
            total += loss.item()
        auc = float(roc_auc_score(yv, predict(net, xv, ptb.photo_mask())[:, 0]))
        print(f"{kind}_s{seed} epoch {epoch} loss {total / steps:.4f} val AUROC {auc:.4f} {time.time() - t0:.0f}s", flush=True)
        if auc > best["val_auroc"]:
            best = {"val_auroc": auc, "epoch": epoch, "model": {k: v.cpu().clone() for k, v in net.state_dict().items()}}
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(best, path)
    return best["val_auroc"]


# --- scores -------------------------------------------------------------------------------------
def acute_score(kind: str, x: torch.Tensor, mask: torch.Tensor) -> np.ndarray:
    out = []
    for s in SEEDS:
        net = ECGNet(n_out=1, per_lead=True)
        net.load_state_dict(torch.load(OUT / f"{kind}_s{s}.pt", map_location="cpu", weights_only=True)["model"])
        out.append(predict(net.to(device()), x, mask)[:, 0])
    return np.mean(out, axis=0)


def current_outputs(x: torch.Tensor, mask: torch.Tensor) -> np.ndarray:
    names = json.loads((ptb.OUT_V2 / "decision.json").read_text())["models"]
    return np.mean([predict(load_model(n, ptb.OUT_V2), x, mask) for n in names], axis=0)


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def threshold(y: np.ndarray, p: np.ndarray, specificity: float = SPECIFICITY) -> float:
    """An alert is p > threshold; at least `specificity` of the negatives stay below or at it."""
    return float(np.quantile(p[y == 0], specificity, method="higher"))


def small_models(df: pd.DataFrame, six: np.ndarray) -> dict[str, tuple[LogisticRegression, np.ndarray]]:
    """The two logistic regressions, fitted on the training patients: name -> (model, inputs of every row)."""
    fit, y = (df["split"] == "train").to_numpy(), df["AMI"].to_numpy()
    age = df["age"].to_numpy(float)
    inputs = {"refit": logit(six), "age_sex": np.c_[(age - 65) / 10, ((age - 65) / 10) ** 2, df["gender"]]}
    return {k: (LogisticRegression(max_iter=1000).fit(v[fit], y[fit]), v) for k, v in inputs.items()}


def choose() -> dict:
    if (OUT / "test_done.json").exists():
        raise SystemExit("the test patients have been opened: nothing may be chosen any more")
    df, x = load_table(), torch.from_numpy(np.load(CACHE))
    keep = (df["split"] != "test").to_numpy()
    df, x = df[keep].reset_index(drop=True), x[keep]
    six, val = current_outputs(x, ptb.photo_mask()), (df["split"] == "val").to_numpy()
    p = {"current": six[val, ptb.CLASSES.index("MI")]}
    p |= {k: m.predict_proba(v[val])[:, 1] for k, (m, v) in small_models(df, six).items()}
    p |= {k: acute_score(k, x[val], ptb.photo_mask()) for k in LR}
    y = df["AMI"].to_numpy()[val]
    auc = {k: float(roc_auc_score(y, v)) for k, v in p.items()}
    d = {"candidate": max(LR, key=auc.get), "val_auroc": auc, "threshold": {k: threshold(y, v) for k, v in p.items()}}
    (OUT / "decision.json").write_text(json.dumps(d, indent=1))
    return d


# --- the single look ----------------------------------------------------------------------------
def interval(values: list[float]) -> list[float]:
    return [round(float(v), 3) for v in np.nanpercentile(values, [2.5, 97.5])]


def compare(df: pd.DataFrame, p: dict[str, np.ndarray], thr: dict[str, float], cand: str, n: int = 1000) -> dict:
    y, boot = df["AMI"].to_numpy(), list(resamples(df["Patient_id"].to_numpy(), n))
    auc = {k: [roc_auc_score(y[b], v[b]) for b in boot] for k, v in p.items()}
    r = {"auroc": {k: [round(float(roc_auc_score(y, v)), 3), *interval(auc[k])] for k, v in p.items()}, "gain": {}}
    for k in p:
        if k != cand:
            d = np.subtract(auc[cand], auc[k])
            r["gain"][k] = [round(float(roc_auc_score(y, p[cand]) - roc_auc_score(y, p[k])), 3), *interval(d)]
    groups = {"all": df["age"] > 0, "men": df["gender"] == 1, "women": df["gender"] == 0,
              "women under 50": (df["gender"] == 0) & (df["age"] < 50), "75 and over": df["age"] >= 75,
              "no pacing, no VF/VT": (df["Paced"] == 0) & (df["VF_VT"] == 0), "no earlier stent": df["Prior_PCI"] == 0}
    r["groups"] = {}
    for g, m in groups.items():
        m = m.to_numpy()
        row = {"negatives": int((m & (y == 0)).sum())}
        for k, v in p.items():
            hit = v > thr[k]
            row[k] = {s: f"{int(hit[m & (df[s] == 1)].sum())}/{int((m & (df[s] == 1)).sum())}" for s in SUBTYPES}
            row[k]["false alerts, unstable angina"] = round(float(hit[m & (df["UA"] == 1) & (y == 0)].mean()), 3)
            row[k]["false alerts, no acute syndrome"] = round(float(hit[m & (df["UA"] == 0) & (y == 0)].mean()), 3)
        r["groups"][g] = row
    w = (df["gender"] == 0).to_numpy() & (y == 1)
    loss = (p[cand] > thr[cand]).astype(float) - (p["refit"] > thr["refit"])
    r["women: sensitivity against refit"] = [round(float(loss[w].mean()), 3), *interval([loss[b][w[b]].mean() for b in boot])]
    return r


def outside(thr: dict[str, float], cand: str) -> dict:
    """Share of alerts on PTB-XL fold 10 (photo format) and on the phone photos, at unchanged thresholds."""
    t = ptb.load_table()
    test = (t["split"] == "test").to_numpy()
    t, x = t[test], torch.from_numpy(ptb.load_signals(ptb.load_table())[test])
    stage = t["infarction_stadium1"].fillna("")
    alerts = {"current": current_outputs(x, ptb.photo_mask())[:, ptb.CLASSES.index("MI")] > thr["current"],
              cand: acute_score(cand, x, ptb.photo_mask()) > thr[cand]}
    groups = {"normal ECGs": t["NORM"] == 1, "infarction, stage I": stage.isin(["Stadium I"]),
              "infarction, stage II-III or III": stage.isin(["Stadium II-III", "Stadium III"]),
              "infarction, all": t["MI"] == 1, "abnormal without infarction": (t["NORM"] == 0) & (t["MI"] == 0)}
    r = {k: {g: f"{int(a[m.to_numpy()].sum())}/{int(m.sum())}" for g, m in groups.items()} for k, a in alerts.items()}
    r["normal share, candidate"] = round(float(alerts[cand][(t["NORM"] == 1).to_numpy()].mean()), 3)

    index = pd.read_csv(PHOTO_WORK / "index.csv").merge(pd.read_csv(PACK / "pack.csv"), on="page", suffixes=("", "_pack"))
    full, sigs, rec = ptb.load_table(), [], []
    for f, record in zip(index["file"], index["base_record"]):
        npz = PHOTO_WORK / "sig/crop" / f"{f.rsplit('.', 1)[0]}.npz"
        eid = int(str(record).split("/")[-1].split("_")[0])
        if npz.exists() and eid in full.index:
            with np.load(npz) as z:
                sigs.append(ptb.digitised_to_input({k: z[k] for k in z.files if k != "mask"}))
            rec.append(eid)
    mv, mask = (torch.from_numpy(np.stack(v)) for v in zip(*sigs))
    a, lab = acute_score(cand, mv, mask) > thr[cand], full.loc[rec]
    r["photos, candidate"] = {g: f"{int(a[(lab[g] == 1).to_numpy()].sum())}/{int((lab[g] == 1).sum())}" for g in ("NORM", "MI")}
    return r


def test() -> dict:
    done = OUT / "test_done.json"
    if done.exists():
        raise SystemExit(f"already opened, see {done}")
    d = json.loads((OUT / "decision.json").read_text())
    df, x = load_table(), torch.from_numpy(np.load(CACHE))
    six, t, cand = current_outputs(x, ptb.photo_mask()), (df["split"] == "test").to_numpy(), d["candidate"]
    p = {"current": six[t, ptb.CLASSES.index("MI")]}
    p |= {k: m.predict_proba(v[t])[:, 1] for k, (m, v) in small_models(df, six).items()}
    p |= {k: acute_score(k, x[t], ptb.photo_mask()) for k in LR}
    r = compare(df[t].reset_index(drop=True), p, d["threshold"], cand)
    r["outside"] = outside(d["threshold"], cand)
    r["rules"] = {"1 gain": all(r["gain"][k][0] >= 0.02 and r["gain"][k][1] > 0 for k in ("current", "refit")),
                  "2 women": r["women: sensitivity against refit"][0] >= -0.05,
                  "3 normal ECGs": r["outside"]["normal share, candidate"] <= 0.10}
    done.write_text(json.dumps({"decision": d, **r}, indent=1))
    return r


def main(step: str) -> None:
    if step == "train":
        df, x = load_table(), torch.from_numpy(np.load(CACHE))
        for kind in LR:
            for s in SEEDS:
                print(kind, s, round(train_one(kind, s, x, df), 4), flush=True)
    else:
        print(json.dumps({"choose": choose, "test": test}[step](), indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("train", "choose", "test"):
        sys.exit(__doc__)
    main(sys.argv[1])
