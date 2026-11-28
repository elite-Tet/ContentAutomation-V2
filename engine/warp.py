"""Subtle 2D cutout micro-animation (joint bend, breathe, pump) + joint grid inspector."""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

from .paper import clamp

MAX_ANGLE = 15.0
MAX_PUMP = 0.15


def _pulse(t, at=0.0, dur=0.8, cycle=0.0, back=True):
    if cycle > 0:
        return 0.5 - 0.5 * math.cos(2.0 * math.pi * max(0.0, t - at) / max(0.4, cycle))
    if t < at:
        return 0.0
    u = clamp((t - at) / max(0.05, dur))
    if back:
        return math.sin(math.pi * u)
    return 1.0 - (1.0 - u) ** 3


def apply_warp(img, t, bend=None, pump=None):
    """Apply subtle limb bend or chest/object pump to an RGBA PIL cutout."""
    if not bend and not pump:
        return img
    arr = np.array(img.convert('RGBA'), dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx, sy = xx.copy(), yy.copy()

    if bend:
        amt = _pulse(t, bend.get('at', 0.0), bend.get('dur', 0.8), bend.get('cycle', 0.0), bend.get('back', True))
        ang_deg = clamp(float(bend.get('angle', 8.0)), -MAX_ANGLE, MAX_ANGLE) * amt
        if abs(ang_deg) > 0.05:
            px, py = bend.get('pivot', [0.5, 0.5])
            cx, cy = px * w, py * h
            r0, r1, r2, r3 = bend.get('region', [0.0, 0.0, 1.0, 1.0])
            mask = (
                (xx >= r0 * w) & (xx <= r2 * w) &
                (yy >= r1 * h) & (yy <= r3 * h)
            ).astype(np.float32)
            # Soft feather near pivot
            rad = np.hypot(xx - cx, yy - cy)
            blend = clamp(rad / max(8.0, min(w, h) * float(bend.get('blend', 0.15))), 0.0, 1.0)
            a = -math.radians(ang_deg) * mask * blend
            ca, sa = np.cos(a), np.sin(a)
            dx, dy = xx - cx, yy - cy
            sx = cx + dx * ca - dy * sa
            sy = cy + dx * sa + dy * ca

    if pump:
        amt = _pulse(t, pump.get('at', 0.0), pump.get('dur', 0.9), pump.get('cycle', 0.0), pump.get('back', True))
        strength = clamp(float(pump.get('amount', 0.08)), -MAX_PUMP, MAX_PUMP) * amt
        if abs(strength) > 0.002:
            pcx, pcy = pump.get('center', [0.5, 0.5])
            cx, cy = pcx * w, pcy * h
            rad_px = max(8.0, float(pump.get('radius', 0.25)) * min(w, h))
            dx, dy = sx - cx, sy - cy
            r = np.hypot(dx, dy)
            fall = np.exp(-((r / rad_px) ** 2))
            k = 1.0 - strength * fall
            sx = cx + dx * k
            sy = cy + dy * k

    ix = np.clip(np.round(sx).astype(np.int32), 0, w - 1)
    iy = np.clip(np.round(sy).astype(np.int32), 0, h - 1)
    out = arr[iy, ix]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


def save_grid(png_path):
    """Write <name>_grid.png with a 10% coordinate grid to inspect warp pivots/regions."""
    im = Image.open(png_path).convert('RGBA')
    w, h = im.size
    d = ImageDraw.Draw(im)
    for i in range(1, 10):
        x, y = int(w * i / 10), int(h * i / 10)
        d.line([(x, 0), (x, h)], fill=(233, 168, 37, 190), width=2)
        d.line([(0, y), (w, y)], fill=(233, 168, 37, 190), width=2)
        d.text((x + 4, 6), f'0.{i}', fill=(255, 255, 255, 240))
        d.text((6, y + 4), f'0.{i}', fill=(255, 255, 255, 240))
    out = os.path.splitext(png_path)[0] + '_grid.png'
    im.save(out)
    return out


if __name__ == '__main__' and len(sys.argv) >= 3 and sys.argv[1] == 'grid':
    print(save_grid(sys.argv[2]))
