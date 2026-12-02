"""The learned system-crop model (option E of the Solution Review "system crops", adopted 2026-12-01): for one
system of a page, which ink is that system's. Input: a band of the page around the system at INTERLINE px per
interline, and a channel marking the system's own staff rows (+1) and every other system's (-1); output: per pixel,
the logit that its ink belongs to the system. Shared by training (train_crop.py) and reading (eval/learned_crop.py),
so both cut the window the same way.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

INTERLINE = 8.0   # px per interline the model sees
MARGIN = 16       # interlines of page above and below the system's staves in the window
DEPTH = 4         # halvings in the U-Net; window sides are padded to a multiple of 2**DEPTH


def window_rows(band: tuple[int, int], height: int) -> tuple[int, int]:
    top, bottom = band
    reach = int(MARGIN * INTERLINE)
    return max(0, top - reach), min(height, bottom + reach + 1)


def band_channel(rows: tuple[int, int], own: tuple[int, int], others: list[tuple[int, int]]) -> np.ndarray:
    """Per window row: +1 inside the system's staff band, -1 inside another system's, else 0."""
    start, end = rows
    channel = np.zeros(end - start, np.float32)
    for (t, b), value in [(o, -1.0) for o in others] + [(own, 1.0)]:
        channel[max(0, t - start):max(0, b + 1 - start)] = value
    return channel


def model_input(window: np.ndarray, channel: np.ndarray) -> torch.Tensor:
    """(2, H, W), H and W padded with paper to a multiple of 2**DEPTH: ink bright on black, and the band channel."""
    unit = 2 ** DEPTH
    h, w = window.shape
    ph, pw = -h % unit, -w % unit
    ink = torch.from_numpy(255 - np.pad(window, ((0, ph), (0, pw)), constant_values=255)).float().div(255)
    bands = torch.from_numpy(np.pad(channel, (0, ph))).float()[:, None].expand(-1, w + pw)
    return torch.stack([ink, bands])


def block(cin: int, cout: int) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(cin, cout, 3, padding=1), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
                         nn.Conv2d(cout, cout, 3, padding=1), nn.BatchNorm2d(cout), nn.ReLU(inplace=True))


class CropNet(nn.Module):
    """A plain U-Net. The deepest level sees about 50 interlines across, enough to follow a stem to its beam."""

    def __init__(self, width: int = 24):
        super().__init__()
        sizes = [width * 2 ** i for i in range(DEPTH + 1)]
        self.down = nn.ModuleList([block(2, sizes[0])] + [block(a, b) for a, b in zip(sizes, sizes[1:])])
        self.up = nn.ModuleList([nn.ConvTranspose2d(b, a, 2, stride=2) for a, b in zip(sizes, sizes[1:])])
        self.merge = nn.ModuleList([block(2 * a, a) for a in sizes[:-1]])
        self.out = nn.Conv2d(sizes[0], 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        skips = []
        for i, level in enumerate(self.down):
            x = level(x if i == 0 else nn.functional.max_pool2d(x, 2))
            skips.append(x)
        for up, merge, skip in zip(reversed(self.up), reversed(self.merge), reversed(skips[:-1])):
            x = merge(torch.cat([up(x), skip], 1))
        return self.out(x)[:, 0]
