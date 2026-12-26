"""Same digitiser as run_digitiser.py, but the network is loaded once and kept in memory.

The upstream pipeline starts a new nnU-Net process for each image (15-30 s). Here one predictor
segments many images (a few seconds each), then upstream's own post-processing turns the mask into
signals. Needs the digitiser venv.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

from digitise.clean_mask import drop_stray_pixels

DIG_DIR = Path(os.environ.get("ECG_DIGITISER_DIR",
                              Path(__file__).resolve().parents[2] / "data/third_party/ECG-Digitiser"))
MODEL = DIG_DIR / "models/M3/nnUNet_results/Dataset500_Signals/nnUNetTrainer__nnUNetPlans__2d"


class Digitiser:
    def __init__(self, tta: bool = True, model_dir: Path = MODEL):
        for v in ("nnUNet_raw", "nnUNet_preprocessed", "nnUNet_results"):
            os.environ.setdefault(v, "x")
        import torch
        from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor

        if str(DIG_DIR) not in sys.path:
            sys.path.insert(0, str(DIG_DIR))
        import src.run.digitize as upstream

        self.torch, self.up = torch, upstream
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.pred = nnUNetPredictor(tile_step_size=0.5, use_gaussian=True, use_mirroring=tta,
                                    perform_everything_on_device=True, device=dev, verbose=False,
                                    allow_tqdm=False)
        self.pred.initialize_from_trained_model_folder(str(model_dir), use_folds=("all",),
                                                       checkpoint_name="checkpoint_final.pth")

    def __call__(self, rgb: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray, np.ndarray]:
        """RGB uint8 page -> ({lead: mV at 500 Hz}, class mask, image after upstream's rotation)."""
        torch, up = self.torch, self.up
        img = torch.from_numpy(np.ascontiguousarray(rgb)).permute(2, 0, 1)
        angle = float(up.get_rotation_angle(rgb))
        if np.isfinite(angle) and angle != 0:
            img = up.rotate(img, angle)
        # The network has one input channel. nnU-Net reads an RGB png as three slices, segments each
        # one, and its writer keeps slice 0 only: upstream's result comes from the RED channel alone.
        # Feeding just that channel gives the same mask three times faster.
        data = img[:1].numpy()[None].astype(np.float32)
        seg = self.pred.predict_single_npy_array(data, {"spacing": (999, 1, 1)}, None, None, False)
        clean = drop_stray_pixels(np.asarray(seg).astype(np.uint8).reshape(img.shape[1:]))
        mask = torch.from_numpy(clean)[None]

        masks, pos, _ = up.cut_binary(mask, img)
        widths = [m.shape[2] for m in masks.values() if m is not None]
        if not widths:
            return {}, mask[0].numpy(), img.permute(1, 2, 0).numpy()
        sec = 2.5 / np.mean([w for w in widths if w < 2 * np.median(widths)])
        sig = {k: up.vectorise(img, m, pos[k]["y1"], sec, 25 * sec / 10, up.Y_SHIFT_RATIO, k).numpy()
               for k, m in masks.items() if m is not None}
        return sig, mask[0].numpy(), img.permute(1, 2, 0).numpy()
