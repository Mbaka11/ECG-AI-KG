"""Score the outputs of run_variants.py against the true signals (one row per photo and variant).

    python -m digitise.score_variants WORK_DIR INDEX_CSV PACK_DIR      (ml venv, from ml/)

INDEX_CSV needs: file, page, series. Writes WORK_DIR/variants.csv.
Signal: SNR and Pearson r per lead (3x4 pages only). `leads_ok` = leads with r >= 0.9, out of 12, so
a missing lead counts as a failure. Triage: urgency from the image vs from the true signal
(rhythm rules on lead II); this is agreement with our own rules, NOT diagnostic accuracy.
"""

from __future__ import annotations

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import wfdb

from digitise.metrics import score_page
from ecg_rules.aggregate import assess

FS, ORDER = 500, {"GREEN": 0, "YELLOW": 1, "RED": 2}


def verdict(image: str, truth: str) -> str:
    if truth == "GREY":
        return "truth_grey"
    if image == "GREY":
        return "grey"
    return "same" if image == truth else "UNDER" if ORDER[image] < ORDER[truth] else "over"


def triage(sig: np.ndarray | None) -> tuple[str, float]:
    if sig is None or not len(sig):
        return "GREY", float("nan")
    a = assess(np.nan_to_num(np.asarray(sig, float)), FS)
    return a.urgency.name, a.rhythm.hr_bpm or float("nan")


def score_one(job: tuple) -> dict:
    var, f, meta, info, pack = job
    rec = wfdb.rdrecord(str(Path(pack) / "truth" / info["base_record"]))
    fix = {"AVR": "aVR", "AVL": "aVL", "AVF": "aVF"}
    truth = {fix.get(n.upper(), n): rec.p_signal[:, i] for i, n in enumerate(rec.sig_name)}
    with np.load(f) as z:
        sig = {k: z[k] for k in z.files if k != "mask"}
    ut, ht = triage(truth["II"])
    ui, hi = triage(sig.get("II"))
    row = {"variant": var, "name": Path(f).stem, "series": meta, "page": info["page"], "record": info["base_record"],
           "layout": info["variant"] or "3x4", "class": info["class"], "leads_found": len(sig),
           "snr_median": "", "r_median": "", "leads_ok": "", "hr_true": round(ht, 1), "hr_image": round(hi, 1),
           "urgency_true": ut, "urgency_image": ui, "triage": verdict(ui, ut)}
    if info["variant"] in ("", "bw"):  # the other layouts put leads elsewhere
        s = score_page(truth, sig, FS)
        r = np.nan_to_num([x.r for x in s])
        row["leads_ok"] = int((r >= 0.9).sum())
        if len(s):
            row["snr_median"], row["r_median"] = round(float(np.median([x.snr_db for x in s])), 2), round(float(np.median(r)), 3)
    return row


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.exit(__doc__)
    work, pack = Path(argv[0]), Path(argv[2])
    info = {r["page"]: r for r in csv.DictReader(open(pack / "pack.csv"))}
    index = {Path(r["file"]).stem: r for r in csv.DictReader(open(argv[1]))}
    jobs = []
    for d in sorted((work / "sig").iterdir()):
        for f in sorted(d.glob("*.npz")):
            if d.name == "pages":
                jobs.append((d.name, str(f), "original", info[str(int(f.stem.split("_")[1]))], str(pack)))
            else:
                m = index[f.stem]
                jobs.append((d.name, str(f), m["series"], info[m["page"]], str(pack)))
    with ProcessPoolExecutor(5) as ex:
        rows = list(ex.map(score_one, jobs, chunksize=8))
    with open(work / "variants.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {work / 'variants.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
