"""Does pre-training on MIMIC-IV-ECG help our classifier? Plan and rules: STUDY.md.

    python -m pretrain.study pretrain    three networks learn the machine statements; resumes epoch by epoch
    python -m pretrain.study finetune    PTB-XL training, two learning rates, three seeds; resumes epoch by epoch
    python -m pretrain.study choose      fold 9 only: candidate against the present model, written to decision.json
    python -m pretrain.study test        fold 10 and the phone photos; refuses to run twice or without a gain on fold 9
"""

from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from torch.nn.functional import binary_cross_entropy_with_logits

from classify import compare as cmp
from classify.data import CLASSES, OUT_V2, augment, load_table, photo_mask, prepare
from classify.evaluate import FORMATS, ensemble, load_photos
from classify.model import ECGNet
from classify.train import device, predict, train
from pretrain.data import OUT

SEEDS, EPOCHS, BATCH, LR = (0, 1, 2), 20, 128, 3e-3
ARMS = {"pre_lr1": 1e-3, "pre_lr3": 3e-3}  # peak learning rate on PTB-XL; 3e-3 is the one of the present model
PRESENT, MIN_GAIN = "combined", 0.003


# --- pre-training -----------------------------------------------------------------------------------
def statement_auroc(net: ECGNet, x: torch.Tensor, y: np.ndarray) -> float:
    p = predict(net, x, photo_mask())
    return float(np.mean([roc_auc_score(y[:, j], p[:, j]) for j in range(y.shape[1]) if 0 < y[:, j].sum() < len(y)]))


def pretrain_one(seed: int, x: np.ndarray, y: np.ndarray, split: np.ndarray, epochs: int = EPOCHS, out=OUT) -> float:
    """The last epoch is kept: nothing is chosen here, so the watching patients stay a plain check."""
    final, last, dev = out / f"start_s{seed}.pt", out / f"start_s{seed}.last", device()
    if final.exists():
        return torch.load(final, map_location="cpu", weights_only=True)["val_auroc"]
    rows, val = np.flatnonzero(split == "train"), np.flatnonzero(split == "val")
    xt, yt = torch.from_numpy(x[rows]).to(dev), torch.from_numpy(y[rows]).to(dev)
    xv, yv = torch.from_numpy(x[val]), y[val]
    torch.manual_seed(seed)
    net = ECGNet(n_out=y.shape[1], per_lead=True).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=0.01)
    steps, start, auc = len(rows) // BATCH, 0, 0.0
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, LR, total_steps=steps * epochs)
    if last.exists():
        state = torch.load(last, map_location=dev, weights_only=True)
        for k, v in (("model", net), ("opt", opt), ("sched", sched)):
            v.load_state_dict(state[k])
        start = state["epoch"] + 1
    for epoch in range(start, epochs):
        t0, total = time.time(), 0.0
        g = torch.Generator(dev).manual_seed(1000 * seed + epoch)  # same batches after a resume
        net.train()
        order = torch.randperm(len(rows), device=dev, generator=g)
        for i in range(steps):
            k = order[i * BATCH : (i + 1) * BATCH]
            mv, mask = augment(xt[k].float() / 1000, torch.rand(len(k), device=dev, generator=g) < 0.7, g)
            loss = binary_cross_entropy_with_logits(net(prepare(mv, mask)), yt[k].float())
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sched.step()
            total += loss.item()
        auc = statement_auroc(net, xv, yv)
        print(f"start_s{seed} epoch {epoch} loss {total / steps:.4f} statements AUROC {auc:.4f} {time.time() - t0:.0f}s", flush=True)
        tmp = last.with_suffix(".tmp")
        torch.save({"model": net.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(), "epoch": epoch}, tmp)
        os.replace(tmp, last)
    torch.save({"features": {k: v.cpu() for k, v in net.features.state_dict().items()}, "val_auroc": auc}, final)
    last.unlink()
    return auc


# --- fold 9 -----------------------------------------------------------------------------------------
def names(arm: str) -> list[str]:
    return [f"{arm}_s{s}" for s in SEEDS]


def mean_model(arm: str, x: torch.Tensor, mask: torch.Tensor) -> np.ndarray:
    return ensemble(names(arm), x, mask, OUT_V2 if arm == PRESENT else OUT)


def against(y, p, q, groups, fns=(cmp.score, cmp.macro, cmp.mi_auc)) -> dict:
    return {f.__name__: cmp.paired(f, y, p, q, groups) for f in fns}


def choose() -> dict:
    if (OUT / "test_results.json").exists():
        raise SystemExit("fold 10 has been opened: nothing may be chosen any more")
    v = cmp.Fold("val")
    p = {a: mean_model(a, v.x, FORMATS["photo"]) for a in (PRESENT, *ARMS)}
    best = max(ARMS, key=lambda a: cmp.score(v.y, p[a]))
    res = {a: against(v.y, p[a], p[PRESENT], v.patients) for a in ARMS}
    gain = res[best]["score"]
    f1 = json.loads((OUT_V2 / "decision.json").read_text())["thresholds"]["photo"]["f1"]
    spec = cmp.trade_off(v.y, p[PRESENT], f1)["MI specificity"]  # every model is compared at the specificity of the present one
    d = {"candidate": best, "worth opening fold 10": bool(gain["diff"] >= MIN_GAIN and gain["ci"][0] > 0), "fold 9": res,
         "MI specificity": spec, "MI threshold": {a: cmp.mi_threshold_like(v.y, p[a], spec) for a in (PRESENT, best)}}
    (OUT / "decision.json").write_text(json.dumps(d, indent=1))
    return d


# --- the single look ----------------------------------------------------------------------------------
def test() -> dict:
    file, d = OUT / "test_results.json", json.loads((OUT / "decision.json").read_text())
    if file.exists():
        raise SystemExit(f"{file} exists: read it instead")
    if not d["worth opening fold 10"]:
        raise SystemExit("no gain on fold 9: fold 10 stays closed (STUDY.md)")
    t, fns = cmp.Fold("test"), (cmp.macro, *(cmp._auc_of(c) for c in CLASSES))
    res, both = {}, (PRESENT, d["candidate"])
    for fmt, mask in FORMATS.items():
        q, p = (mean_model(a, t.x, mask) for a in both)
        res[f"fold10/{fmt}"] = against(t.y, p, q, t.patients, fns)
        if fmt == "photo":
            models = {a: (v, d["MI threshold"][a]) for a, v in zip(both, (q, p))}
            table = cmp.subgroup_table(t.df, t.y, t.patients, models)
            table.to_csv(OUT / "test_subgroups.csv")
            woman = (t.df["sex"] == 1).to_numpy() & (t.y[:, cmp.MI] == 1)
            women = float(np.mean([(m[woman, cmp.MI] >= thr).mean() * s for (m, thr), s in zip(models.values(), (-2, 2))]))
    info, mv, mask = load_photos("crop")
    y, x = load_table().loc[info["ecg_id"], CLASSES].to_numpy(float), (torch.from_numpy(mv), torch.from_numpy(mask))
    res["photos"] = against(y, mean_model(d["candidate"], *x), mean_model(PRESENT, *x), info["ecg_id"].to_numpy(), fns)
    f = res["fold10/photo"]
    res["rules"] = {"1 gain": max(f["macro"]["ci"][0], f["MI"]["ci"][0]) > 0 and min(f["macro"]["ci"][1], f["MI"]["ci"][1]) >= 0,
                    "2 women": women >= -0.05, "3 photos": res["photos"]["macro"]["diff"] >= -0.01}
    res["women, MI sensitivity"] = women
    file.write_text(json.dumps(res, indent=1))
    return res


def main(step: str) -> None:
    if step == "pretrain":
        split = np.array(json.loads((OUT / "info.json").read_text())["split"])
        x, y = np.load(OUT / "signals.npy", mmap_mode="r"), np.load(OUT / "labels.npy")
        for s in SEEDS:
            print("start", s, round(pretrain_one(s, x, y, split), 4), flush=True)
    elif step == "finetune":
        for arm, lr in ARMS.items():
            for s in SEEDS:
                h = train(f"{arm}_s{s}", seed=s, lr=lr, out=OUT, net={"per_lead": True}, mi_weight=3.0, init=OUT / f"start_s{s}.pt")
                print("finetuned", arm, s, round(max(r["val_auroc_photo"] for r in h), 4), flush=True)
    else:
        print(json.dumps({"choose": choose, "test": test}[step](), indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("pretrain", "finetune", "choose", "test"):
        sys.exit(__doc__)
    main(sys.argv[1])
