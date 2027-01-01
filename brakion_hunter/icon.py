"""Application icon, drawn in code so the window, tray and EXE icons always match.

The mark is a capture reticle: a ring with cross ticks and a centre dot, framed by
corner brackets. It reads as "local screen vision" and stays legible down to 16 px.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BG_TOP = (30, 41, 59)
BG_BOTTOM = (10, 15, 28)
ACCENT = (56, 189, 248)
ACCENT_LIGHT = (186, 230, 253)
BRACKET = (100, 116, 139)

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)t
_BASE = 1024


def _background(size: int) -> Image.Image:
    y = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]
    t = np.clip(0.7 * y + 0.3 * x, 0.0, 1.0)[..., None]
    top = np.array(BG_TOP, dtype=np.float32)
    bottom = np.array(BG_BOTTOM, dtype=np.float32)
    rgb = top * (1.0 - t) + bottom * t
    alpha = np.full((size, size, 1), 255, dtype=np.float32)
    return Image.fromarray(np.concatenate([rgb, alpha], axis=2).astype(np.uint8), 'RGBA')


def _draw_mark(size: int, small: bool) -> Image.Image:
    image = _background(size)

    # Rounded-square mask
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=int(size * 0.225), fill=255
    )
    image.putalpha(mask)

    draw = ImageDra