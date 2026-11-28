#!/usr/bin/env python3
"""Cut plain-background cutouts (solid grey/white flood-fill or rembg) + split multi-pose sprite sheets."""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import label

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.paper import add_paper_rim


def remove_flat_bg(img, tol=28.0):
    """Fast edge flood-fill background removal for plain grey/white studio backgrounds."""
    im = img.convert('RGBA')
    arr = np.array(im, dtype=np.float32)
    h, w, _ = arr.shape
    # Sample 4 corners for median background color
    corners = np.array([arr[0, 0, :3], arr[0, w - 1, :3], arr[h - 1, 0, :3], arr[h - 1, w - 1, :3]])
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(arr[:, :, :3] - bg[None, None, :], axis=2)
    bg_like = dist < tol
    labeled, _ = label(bg_like)
    border_ids = set(np.unique(np.concatenate([
        labeled[0, :], labeled[-1, :], labeled[:, 0], labeled[:, -1],
    ]))) - {0}
    bg_mask = np.isin(labeled, list(border_ids))
    out = arr.copy()
    out[bg_mask, 3] = 0
    return Image.fromarray(out.astype(np.uint8), 'RGBA')


def split_components(im, min_area=2500):
    alpha = np.array(im.getchannel('A')) > 20
    labeled, n = label(alpha)
    pieces = []
    for cid in range(1, n + 1):
        ys, xs = np.where(labeled == cid)
        if len(xs) < min_area:
            continue
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        crop = im.crop((x0, y0, x1, y1))
        pieces.append((y0 // 200, x0, crop))
    pieces.sort(key=lambda p: (p[0], p[1]))
    return [p[2] for p in pieces]


def main():
    ap = argparse.ArgumentParser(description='Remove flat background and optionally split sprite sheets.')
    ap.add_argument('input', help='Input PNG/JPG path')
    ap.add_argument('-o', '--output', help='Output path (or directory when --split)')
    ap.add_argument('--tol', type=float, default=28.0, help='Color tolerance for flat bg removal')
    ap.add_argument('--split', action='store_true', help='Split multiple subjects into numbered PNGs')
    ap.add_argument('--rim', type=int, default=0, help='Optional cardstock rim px')
    args = ap.parse_args()

    im = Image.open(args.input).convert('RGBA')
    cut = remove_flat_bg(im, tol=args.tol)

    if args.split:
        out_dir = args.output or (os.path.splitext(args.input)[0] + '_cut')
        os.makedirs(out_dir, exist_ok=True)
        pieces = split_components(cut)
        base = os.path.splitext(os.path.basename(args.input))[0]
        for i, pc in enumerate(pieces):
            if args.rim > 0:
                pc = add_paper_rim(pc, rim_px=args.rim)
            pc.save(os.path.join(out_dir, f'{base}_{i:02d}_nobg.png'))
        print(f'Split {len(pieces)} cutouts -> {out_dir}')
    else:
        out_p = args.output or (os.path.splitext(args.input)[0] + '_nobg.png')
        bbox = cut.getbbox()
        if bbox:
            cut = cut.crop(bbox)
        if args.rim > 0:
            cut = add_paper_rim(cut, rim_px=args.rim)
        cut.save(out_p)
        print(f'Saved cutout -> {out_p}')


if __name__ == '__main__':
    main()
