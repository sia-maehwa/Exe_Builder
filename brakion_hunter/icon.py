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

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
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

    draw = ImageDraw.Draw(image)
    c = size / 2
    stroke = 1.55 if small else 1.0

    def px(value: float) -> int:
        return int(round(value * size))

    ring_r = 0.265
    ring_w = px(0.052 * stroke)
    draw.ellipse(
        (c - px(ring_r), c - px(ring_r), c + px(ring_r), c + px(ring_r)),
        outline=ACCENT, width=ring_w,
    )

    # Cross ticks that cross the ring
    tick_w = px(0.052 * stroke)
    inner, outer = 0.135, 0.405
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        draw.line(
            (c + dx * px(inner), c + dy * px(inner), c + dx * px(outer), c + dy * px(outer)),
            fill=ACCENT, width=tick_w,
        )

    # Centre dot
    dot = px(0.062 * (1.25 if small else 1.0))
    draw.ellipse((c - dot, c - dot, c + dot, c + dot), fill=ACCENT_LIGHT)

    if not small:
        # Capture-frame corner brackets
        lo, hi, arm, width = 0.155, 0.845, 0.125, px(0.04)
        for cx, cy, sx, sy in (
            (lo, lo, 1, 1), (hi, lo, -1, 1), (lo, hi, 1, -1), (hi, hi, -1, -1)
        ):
            x, y = px(cx), px(cy)
            draw.line((x, y, x + sx * px(arm), y), fill=BRACKET, width=width)
            draw.line((x, y, x, y + sy * px(arm)), fill=BRACKET, width=width)
    return image


def render_icon(size: int = 64) -> Image.Image:
    """Return the icon as an RGBA image of the requested square size."""
    size = max(8, int(size))
    base = _draw_mark(_BASE, small=size <= 40)
    return base.resize((size, size), Image.LANCZOS)


def tk_icon_photos(sizes=(32, 64)):
    """PhotoImage objects for Tk's iconphoto. Keep a reference to them."""
    from PIL import ImageTk

    return [ImageTk.PhotoImage(render_icon(size)) for size in sizes]


def save_ico(path) -> Path:
    """Write a multi-size .ico file (used for the PyInstaller EXE icon)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    frames = [render_icon(w) for w, _h in ICO_SIZES]
    largest = frames[-1]
    largest.save(
        target, format='ICO', sizes=ICO_SIZES, append_images=frames[:-1]
    )
    return target


if __name__ == '__main__':  # pragma: no cover
    import sys

    destination = sys.argv[1] if len(sys.argv) > 1 else 'assets/app.ico'
    print(save_ico(destination))
