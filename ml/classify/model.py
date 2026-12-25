"""A small 1D ResNet (xresnet1d18-like): 24 channels x 1000 samples -> 6 logits."""

from __future__ import annotations

import torch
from torch import nn


def conv(ci: int, co: int, k: int = 7, stride: int = 1, act: bool = True) -> nn.Sequential:
    layers = [nn.Conv1d(ci, co, k, stride, k // 2, bias=False), nn.BatchNorm1d(co)]
    return nn.Sequential(*layers, *([nn.ReLU(inplace=True)] if act else []))


class Block(nn.Module):
    """Two convolutions plus a shortcut: the block only has to learn a correction to its input."""

    def __init__(self, ci: int, co: int, stride: int):
        super().__init__()
        self.body = nn.Sequential(conv(ci, co, stride=stride), conv(co, co, act=False))
        nn.init.zeros_(self.body[1][1].weight)  # start as the identity
        skip = [nn.AvgPool1d(2, ceil_mode=True)] if stride > 1 else []
        self.skip = nn.Sequential(*skip, *([conv(ci, co, k=1, act=False)] if ci != co else []))
        self.act = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.act(self.body(x) + self.skip(x))


class ECGNet(nn.Module):
    def __init__(self, n_in: int = 24, n_out: int = 6, widths=(64, 128, 192, 256), blocks: int = 2, drop: float = 0.3):
        super().__init__()
        layers = [conv(n_in, 32, stride=2), conv(32, 32), conv(32, widths[0])]
        ci = widths[0]
        for i, co in enumerate(widths):
            for b in range(blocks):
                layers.append(Block(ci, co, stride=2 if b == 0 and i > 0 else 1))
                ci = co
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Dropout(drop), nn.Linear(2 * ci, n_out))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        f = self.features(x)  # (B, 256, 63): what was seen, and when
        return self.head(torch.cat([f.mean(-1), f.amax(-1)], dim=1))  # on average, and at its strongest
