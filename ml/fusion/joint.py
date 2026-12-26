"""Comparison arm: ONE network with two outputs (STUDY.md, section 12). Model and loss only; nothing is trained here.

    ECG -> present network (its weights) -> 512 features --+--> six ECG patterns
                                                           +--> joined --> acute infarction
    patient answers -> small patient branch -> 16 features --^

The six patterns are read from the ECG features alone, on purpose: with age and sex inside that output, MI sensitivity in women
under 50 went from 11 to 6 of 17 (ml/classify/STUDY.md). The patient can only influence the second output.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn.functional import binary_cross_entropy_with_logits

from classify.model import ECGNet
from fusion.model import features

PATIENT_PARTS = ("age_sex", "answers")  # the same inputs and "unknown" flags as the late fusion


def patient_inputs(df: pd.DataFrame) -> torch.Tensor:
    return torch.from_numpy(features(df, PATIENT_PARTS).to_numpy(np.float32))


class JointNet(nn.Module):
    def __init__(self, ecg: ECGNet, n_patient: int, width: int = 16, drop: float = 0.3):
        """ecg: a trained signal-only network, for example classify.train.load_model(name, folder)."""
        super().__init__()
        if ecg.demo is not None:
            raise ValueError("start from a network that does not already use age and sex")
        self.ecg = ecg
        self.patient = nn.Sequential(nn.Linear(n_patient, width), nn.ReLU(), nn.Linear(width, width), nn.ReLU())
        n_ecg = ecg.head[-1].in_features
        self.outcome = nn.Sequential(nn.Dropout(drop), nn.Linear(n_ecg + width, 1))

    def forward(self, x: torch.Tensor, patient: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """x: (B, 24, 1000) from classify.data.prepare. Returns logits: patterns (B, 6), outcome (B,)."""
        f = self.ecg.features(x)
        f = torch.cat([f.mean(-1), f.amax(-1)], dim=1)  # same pooling as ECGNet
        return self.ecg.head(f), self.outcome(torch.cat([f, self.patient(patient)], dim=1)).squeeze(1)


def known_bce(logits: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    """Loss over the known labels (NaN = unknown); 0 if there are none."""
    known = ~torch.isnan(y)
    loss = binary_cross_entropy_with_logits(logits, torch.nan_to_num(y), reduction="none")
    return (loss * known).sum() / known.sum().clamp(min=1)


def joint_loss(patterns: torch.Tensor, outcome: torch.Tensor, y_patterns: torch.Tensor, y_outcome: torch.Tensor) -> torch.Tensor:
    """Batches mix both sources: PTB-XL rows know the patterns, MIMIC rows know the outcome. Equal weights."""
    return known_bce(patterns, y_patterns) + known_bce(outcome, y_outcome)
