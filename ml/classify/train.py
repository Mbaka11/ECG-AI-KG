"""Train one classifier. Resumable: run the same command again after an interruption.

    python -m classify.train --name mixed_s0 --p-photo 0.7 --seed 0      (from ml/)
    python -m classify.train --name smoke --epochs 1 --limit 512         (smoke test)

Fold 9 in photo format picks the best epoch. Fold 10 is never loaded here.
"""

from __future__ import annotations

import argparse
import ast
import json
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from torch.nn.functional import binary_cross_entropy_with_logits

from classify.data import (CLASSES, OUT, augment, augment_demo, demo_table, load_signals, load_table, photo_mask,
                           prepare)
from classify.model import ECGNet


def device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def masked_bce(logits: torch.Tensor, y: torch.Tensor, weight: torch.Tensor | None = None) -> torch.Tensor:
    """BCE averaged over the known labels (NaN = unknown). weight: optional importance of each class."""
    known = ~torch.isnan(y) if weight is None else ~torch.isnan(y) * weight
    loss = binary_cross_entropy_with_logits(logits, torch.nan_to_num(y), reduction="none")
    return (loss * known).sum() / known.sum()


@torch.no_grad()
def predict(model: torch.nn.Module, mv: torch.Tensor, mask: torch.Tensor, bs: int = 512,
            demo: np.ndarray | None = None) -> np.ndarray:
    """Probabilities (records, 6). mv in mV (or int16 microvolts), mask (12, 1000) or per record.

    demo: optional (records, 4) from data.encode_demo; None = age and sex unknown."""
    model.eval()
    dev = next(model.parameters()).device
    out = []
    for i in range(0, len(mv), bs):
        x = mv[i : i + bs].to(dev)
        x = x.float() / 1000 if x.dtype == torch.int16 else x.float()
        m = (mask if mask.dim() == 2 else mask[i : i + bs]).to(dev).expand(len(x), -1, -1)
        d = None if demo is None else torch.as_tensor(demo[i : i + bs], dtype=torch.float32, device=dev)
        out.append(torch.sigmoid(model(prepare(x, m), d)).cpu())
    return torch.cat(out).numpy()


def aurocs(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    out = {}
    for j, c in enumerate(CLASSES):
        ok = ~np.isnan(y[:, j])
        out[c] = float(roc_auc_score(y[ok, j], p[ok, j])) if len(set(y[ok, j])) == 2 else float("nan")
    out["macro"] = float(np.mean([out[c] for c in CLASSES]))
    return out


def load_split(split: str, limit: int | None = None) -> tuple[torch.Tensor, np.ndarray]:
    df = load_table()
    rows = np.flatnonzero(df["split"] == split)[:limit]
    return torch.from_numpy(load_signals(df)[rows]), df[CLASSES].to_numpy(np.float32)[rows]


def statement_labels(min_count: int = 50) -> np.ndarray:
    """(training records, statements): every SCP statement with at least `min_count` training records."""
    df = load_table()
    codes = df.loc[df["split"] == "train", "scp_codes"].map(ast.literal_eval)
    counts = codes.map(list).explode().value_counts()
    keep = sorted(counts.index[counts >= min_count])
    return np.array([[float(s in c) for s in keep] for c in codes], np.float32)


def train(name: str, p_photo: float = 0.7, seed: int = 0, epochs: int = 40, bs: int = 128,
          lr: float = 3e-3, limit: int | None = None, out: Path = OUT, net: dict | None = None, mi_weight: float = 1.0,
          aux: bool = False, init: Path | None = None) -> list[dict]:
    """Returns the per-epoch history. Files: <out>/<name>/{last.pt, best.pt, history.json}.

    net: options of ECGNet; {"demo": True} trains with age and sex. aux: also learn the SCP statements.
    init: file with pre-trained {"features": weights} to start from; the last layer always starts fresh."""
    run = out / name
    run.mkdir(parents=True, exist_ok=True)
    cfg = dict(name=name, p_photo=p_photo, seed=seed, epochs=epochs, bs=bs, lr=lr, limit=limit)
    # only what differs from the first study, so that its checkpoints are still recognised
    cfg |= ({"net": net} if net else {}) | ({"mi_weight": mi_weight} if mi_weight != 1 else {}) | ({"aux": True} if aux else {})
    cfg |= {"init": Path(init).name} if init else {}
    last = run / "last.pt"
    state = torch.load(last, map_location="cpu", weights_only=True) if last.exists() else None
    if state and state["cfg"] != cfg:
        raise ValueError(f"{last} was trained with other settings: {state['cfg']}")
    if state and state["epoch"] + 1 >= epochs:
        return state["history"]

    dev = device()
    xtr, ytr = load_split("train", limit)
    xva, yva = load_split("val", limit)
    xtr, ytr_t = xtr.to(dev), torch.from_numpy(ytr).to(dev)  # 420 MB: the whole set fits on the GPU
    net, extra = dict(net or {}), {}
    if aux:
        ytr_aux = torch.from_numpy(statement_labels()[:limit]).to(dev)
        net["n_aux"] = ytr_aux.shape[1]
    if net.get("demo"):
        df = load_table()
        exact, band = (torch.from_numpy(demo_table(df[df["split"] == "train"], m)[:limit]).to(dev) for m in ("exact", "band"))
        extra["_known"] = demo_table(df[df["split"] == "val"])[:limit]
    weight = torch.tensor([mi_weight if c == "MI" else 1.0 for c in CLASSES], device=dev) if mi_weight != 1 else None
    torch.manual_seed(seed)
    model = ECGNet(**net).to(dev)
    if init and not state:
        model.features.load_state_dict(torch.load(init, map_location=dev, weights_only=True)["features"])
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = len(xtr) // bs
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps * epochs)
    history, start = [], 0
    if state:
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["opt"])
        sched.load_state_dict(state["sched"])
        history, start = state["history"], state["epoch"] + 1
        print(f"resuming {name} at epoch {start}", flush=True)

    full = torch.ones(12, xtr.shape[-1], dtype=torch.bool)
    for epoch in range(start, epochs):
        t0 = time.time()
        g = torch.Generator(dev).manual_seed(1000 * seed + epoch)  # same batches after a resume
        g_demo = torch.Generator(dev).manual_seed(500_000 + 1000 * seed + epoch)  # apart: ECG batches stay the same
        model.train()
        total = 0.0
        order = torch.randperm(len(xtr), device=dev, generator=g)
        for i in range(steps):
            idx = order[i * bs : (i + 1) * bs]
            is_photo = torch.rand(len(idx), device=dev, generator=g) < p_photo
            mv, mask = augment(xtr[idx].float() / 1000, is_photo, g)
            demo = augment_demo(exact[idx], band[idx], g_demo) if net.get("demo") else None
            logits = model(prepare(mv, mask), demo, with_aux=aux)
            if aux:
                logits, logits_aux = logits
            loss = masked_bce(logits, ytr_t[idx], weight)
            if aux:
                loss = loss + binary_cross_entropy_with_logits(logits_aux, ytr_aux[idx])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            total += loss.item()
        row = {"epoch": epoch, "train_loss": total / steps}
        for fmt, m in (("photo", photo_mask()), ("full", full)):
            p = predict(model, xva, m)
            row[f"val_auroc_{fmt}"] = aurocs(yva, p)["macro"]
            row[f"val_loss_{fmt}"] = masked_bce(torch.logit(torch.from_numpy(p), 1e-6), torch.from_numpy(yva)).item()
        for tag, demo in extra.items():
            row[f"val_auroc_photo{tag}"] = aurocs(yva, predict(model, xva, photo_mask(), demo=demo))["macro"]
        row["seconds"] = round(time.time() - t0, 1)
        history.append(row)
        score = lambda h: h["val_auroc_photo"] + h.get("val_auroc_photo_known", 0)  # noqa: E731
        if score(row) == max(map(score, history)):
            torch.save({"model": model.state_dict(), "epoch": epoch, "cfg": cfg, "net": net}, run / "best.pt")
        tmp = run / "last.tmp"
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "epoch": epoch, "history": history, "cfg": cfg}, tmp)
        tmp.replace(last)
        (run / "history.json").write_text(json.dumps({"cfg": cfg, "history": history}, indent=1))
        print({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}, flush=True)
    return history


def load_model(name: str, out: Path = OUT) -> ECGNet:
    saved = torch.load(out / name / "best.pt", map_location="cpu", weights_only=True)
    model = ECGNet(**saved.get("net", {}))
    model.load_state_dict(saved["model"])
    return model.to(device()).eval()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--p-photo", type=float, default=0.7, help="share of training samples shown in photo format")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    train(a.name, a.p_photo, a.seed, a.epochs, limit=a.limit)
