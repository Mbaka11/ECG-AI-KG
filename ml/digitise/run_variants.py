"""Digitise several versions of the same photos (raw, cropped, grey, ...) for a paired comparison.

    python -m digitise.run_variants WORK_DIR VARIANT[:STEP] ...      (digitiser venv, from ml/)

WORK_DIR/raw|crop|ref/*.png are inputs; gray, bw and flat are made from crop on the fly; `pages`
reads the original page images from the photo_pack data folder. STEP=3 takes every third photo.
Signals go to WORK_DIR/sig/<variant>/<name>.npz. Finished images are skipped, so a run can resume.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2
import numpy as np

from digitise import crop_page as C
from digitise.data_dir import DATA
from digitise.fast_digitise import Digitiser

FILTERS = {"gray": C.to_gray, "bw": C.to_black_white, "flat": C.flatten_colour}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        sys.exit(__doc__)
    work, dig = Path(argv[0]), Digitiser(tta=True)
    for spec in argv[1:]:
        var, _, step = spec.partition(":")
        src = DATA / "photo_pack" if var == "pages" else \
            work / ("crop" if var in FILTERS else var)
        files = sorted(src.glob("page_*.png" if var == "pages" else "*.png"))[:: int(step or 1)]
        out = work / "sig" / var
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        for f in files:
            dst = out / f"{f.stem}.npz"
            if dst.exists():
                continue
            im = cv2.imread(str(f))
            im = FILTERS[var](im) if var in FILTERS else im
            try:
                sig, mask, _ = dig(im[:, :, ::-1].copy())
            except Exception as e:  # noqa: BLE001  (a photo the pipeline cannot handle is a result)
                print(var, f.stem, type(e).__name__, e, flush=True)
                sig, mask = {}, np.zeros(im.shape[:2], np.uint8)
            np.savez_compressed(dst, mask=mask[::2, ::2], **sig)
        print(f"{var}: {len(files)} images, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
