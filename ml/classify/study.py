"""Runs of the age/sex and hyperparameter study. The plan and the decision rules are in STUDY.md.

    python -m classify.study screen                     (17 runs; safe to stop and start again)
    python -m classify.study combine leads aux ...      (accepted changes together, without and with age/sex)
    python -m classify.study one leads 2                (one change, one seed)
"""

from __future__ import annotations

import sys
import time

from classify.data import OUT_V2
from classify.train import train

WIDE = (96, 192, 288, 384)
CHANGES = {
    "leads": {"net": {"per_lead": True}},
    "k15": {"net": {"k": 15}},
    "wide": {"net": {"widths": WIDE}},
    "lr10": {"lr": 1e-2},
    "photo90": {"p_photo": 0.9},
    "mi3": {"mi_weight": 3.0},
    "aux": {"aux": True},
}
DEMO = {"net": {"demo": True}}


def merge(*changes: dict) -> dict:
    out: dict = {"net": {}}
    for c in changes:
        out |= {k: v for k, v in c.items() if k != "net"}
        out["net"] = out["net"] | c.get("net", {})
    return out if out["net"] else {k: v for k, v in out.items() if k != "net"}


def run(name: str, change: dict, seed: int) -> None:
    t0 = time.time()
    h = train(f"{name}_s{seed}", seed=seed, out=OUT_V2, **change)
    print(f"DONE {name}_s{seed} macro {max(r['val_auroc_photo'] for r in h):.4f} {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["screen"]:
        for s in (0, 1, 2):
            run("demo", DEMO, s)
        for s in (0, 1):
            for name, change in CHANGES.items():
                run(name, change, s)
    elif len(sys.argv) > 2 and sys.argv[1] == "combine":
        change = merge(*(CHANGES[c] for c in sys.argv[2:]))
        single = sys.argv[2] if len(sys.argv) == 3 else "combined"  # one change only: seeds 0 and 1 exist already
        for s in (0, 1, 2):
            run(single, change, s)
            run(f"{single}_demo", merge(change, DEMO), s)
    elif len(sys.argv) == 4 and sys.argv[1] == "one":
        run(sys.argv[2], CHANGES[sys.argv[2]], int(sys.argv[3]))
    else:
        sys.exit(__doc__)
