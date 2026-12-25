"""A small 1D ResNet (xresnet1d18-like): 24 channels x 1000 samples -> 6 logits. Age and sex are optional."""

from __future__ import annotations

import torch
from torch import nn


def conv(ci: int, co: int, k: int = 7, stride: int = 1, act: bool = True, groups: int = 1) -> nn.Sequential:
    layers = [nn.Conv1d(ci, co, k, stride, k // 2, groups=groups, bias=False), nn.BatchNorm1d(co)]
    return nn.Sequential(*layers, *([nn.ReLU(inplace=True)] if act else []))


class Block(nn.Module):
    """Two convolutions plus a shortcut: the block only has to learn a correction to its input."""

    def __init__(self, ci: int, co: int, stride: int, k: int = 7):
        super().__init__()
        self.body = nn.Sequential(conv(ci, co, k, stride), conv(co, co, k, act=False))
        nn.init.zeros_(self.body[1][1].weight)  # start as the identity
        skip = [nn.AvgPool1d(2, ceil_mode=True)] if stride > 1 else []
        self.skip = nn.Sequential(*skip, *([conv(ci, co, k=1, act=False)] if ci != co else []))
        self.act = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.act(self.body(x) + self.skip(x))


class LeadStem(nn.Module):
    """First two layers with one small filter bank per lead (signal + its mask), mixed only afterwards."""

    def __init__(self, co: int, k: int, per_lead: int = 8):
        super().__init__()
        c = 12 * per_lead
        self.body = nn.Sequential(conv(24, c, k, 2, groups=12), conv(c, c, k, groups=12), conv(c, co, k))

    def forward(self, x):
        return self.body(x.unflatten(1, (2, 12)).transpose(1, 2).flatten(1, 2))  # sig1, mask1, sig2, mask2, ...


class ECGNet(nn.Module):
    def __init__(self, n_in: int = 24, n_out: int = 6, widths=(64, 128, 192, 256), blocks: int = 2, drop: float = 0.3,
                 k: int = 7, per_lead: bool = False, demo: bool = False, n_aux: int = 0):
        """per_lead: see LeadStem. demo: accept age and sex. n_aux: extra outputs used only by the training loss."""
        super().__init__()
        layers = [LeadStem(widths[0], k)] if per_lead else [conv(n_in, 32, k, 2), conv(32, 32, k), conv(32, widths[0], k)]
        ci = widths[0]
        for i, co in enumerate(widths):
            for b in range(blocks):
                layers.append(Block(ci, co, stride=2 if b == 0 and i > 0 else 1, k=k))
                ci = co
        self.features = nn.Sequential(*layers)
        n_demo = 32 if demo else 0
        self.head = nn.Sequential(nn.Dropout(drop), nn.Linear(2 * ci + n_demo, n_out))
        self.demo = nn.Sequential(nn.Linear(4, 32), nn.ReLU(), nn.Linear(32, n_demo), nn.ReLU()) if demo else None
        self.aux = nn.Linear(2 * ci, n_aux) if n_aux else None

    def forward(self, x: torch.Tensor, demo: torch.Tensor | None = None, with_aux: bool = False):
        """demo: (B, 4) from data.encode_demo; None means age and sex unknown. Ignored by a signal-only model."""
        f = self.features(x)  # (B, 256, 63): what was seen, and when
        f = ecg = torch.cat([f.mean(-1), f.amax(-1)], dim=1)  # on average, and at its strongest
        if self.demo is not None:
            f = torch.cat([ecg, self.demo(x.new_zeros(len(x), 4) if demo is None else demo)], dim=1)
        return (self.head(f), self.aux(ecg)) if with_aux else self.head(f)
