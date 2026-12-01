#!/usr/bin/env python3
"""Cutout & stop-motion sprite-sheet pipeline powered by local `rmbg` (rembg + birefnet-general).

Supports:
- Single cutouts via local `rmbg` CLI (falls back to edge flood-fill if `--flat` or `rmbg` missing)
- Multi-frame motion sprite sheets via `--grid 2x2` (or `1x4`, `2x3`, etc.):
  splits each frame cleanly, removes background per cell via `rmbg`, then normalizes all
  frames to a shared bottom-center canvas so stop-motion cycles stay floor-locked with zero jitter!
- Connected-component `--split` mode for irregular multi-prop sheets.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.ndimage import label

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.paper import add_paper_rim

RMBG_CANDIDATES = (
    os.environ.get('RMBG_BIN', ''),
    shutil.which('rmbg') or '',
    os.path.expanduser('~/.local/bin/rmbg'),
)


def find_rmbg():
    for cand in RMBG_CANDIDATES:
        if cand and os.path.exists(cand):
            return cand
    return None


def remove_bg_rmbg(img_path, out_path):
    """Run user's local `rmbg` CLI (birefnet-general) for crisp studio-grade alpha cutouts."""
    rmbg = find_rmbg()
    if not rmbg:
        raise RuntimeError('Local `rmbg` CLI not found on PATH or ~/.local/bin/rmbg')
    env = os.environ.copy()
    env['PATH'] = f"{os.path.expanduser('~/.local/bin')}:{env.get('PATH', '')}"
    r = subprocess.run([rmbg, str(img_path), str(out_path)], capture_output=True, text=True, env=env, timeout=240)
    if r.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError(f'rmbg failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:]}')
    return Image.open(out_path).convert('RGBA')


def remove_flat_bg(img, tol=28.0):
    """Fast edge flood-fill fallback for plain grey/white studio backgrounds."""
    im = img.convert('RGBA')
    arr = np.array(im, dtype=np.float32)
    h, w, _ = arr.shape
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


def cut_image(img_path, use_flat=False, tol=28.0):
    if not use_flat and find_rmbg():
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
            tmp_out = tf.name
        try:
            im = remove_bg_rmbg(img_path, tmp_out)
            im.load()
            return im
        finally:
            try:
                os.remove(tmp_out)
            except OSError:
                pass
    return remove_flat_bg(Image.open(img_path).convert('RGBA'), tol=tol)


def _clean_alpha_bbox(im, alpha_thr=18, pad=0):
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > alpha_thr)
    if len(xs) == 0:
        return im
    cropped = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    if pad > 0:
        canvas = Image.new('RGBA', (cropped.width + pad * 2, cropped.height + pad * 2), (0, 0, 0, 0))
        canvas.paste(cropped, (pad, pad), cropped)
        return canvas
    return cropped


def normalize_cycle_frames(frames, pad=16):
    """Bottom-center align all 8-frame stop-motion cycle frames on a shared canvas with uniform scale & ground line."""
    cropped = [_clean_alpha_bbox(fr, pad=0) for fr in frames]
    heights = [im.height for im in cropped if im.height > 10]
    med_h = float(np.median(heights)) if heights else 0.0

    # NO per-frame rescaling: cells of one grid are drawn at one scale, and a frame's height legitimately changes
    # with the pose (knee bend, crouch, jump). Rescaling to the median height made a lowered pose grow into a giant.
    scaled = list(cropped)

    max_w = max(im.width for im in scaled) + pad * 2
    max_h = max(im.height for im in scaled) + pad * 2
    aligned = []
    for im in scaled:
        canvas = Image.new('RGBA', (max_w, max_h), (0, 0, 0, 0))
        ox = (max_w - im.width) // 2
        oy = max_h - pad - im.height  # floor-locked bottom alignment!
        canvas.paste(im, (ox, oy), im)
        aligned.append(canvas)
    return aligned


def despill(cut, raw_cell, dist_thr=70.0, edge_px=4):
    """Drop leftover background-coloured fringe pixels (e.g. cyan halo on hands) along the cut edge."""
    raw = np.asarray(raw_cell.convert('RGB'), dtype=np.float32)
    k = max(4, min(raw.shape[0], raw.shape[1]) // 40)
    corners = np.concatenate([raw[:k, :k].reshape(-1, 3), raw[:k, -k:].reshape(-1, 3),
                              raw[-k:, :k].reshape(-1, 3), raw[-k:, -k:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    arr = np.array(cut.convert('RGBA'))
    if arr.shape[:2] != raw.shape[:2]:
        return cut
    alpha = arr[:, :, 3] > 0
    from scipy.ndimage import binary_erosion
    edge = alpha & ~binary_erosion(alpha, iterations=edge_px)
    near_bg = np.linalg.norm(arr[:, :, :3].astype(np.float32) - bg, axis=2) < dist_thr
    arr[edge & near_bg, 3] = 0
    return Image.fromarray(arr, 'RGBA')


def split_grid(img_path, grid_spec, use_flat=False, tol=28.0, margin_pct=0.025):
    """Slice a sprite sheet (e.g. '4x2' = 4 cols x 2 rows = 8 cells, or '2x2'), run rmbg per cell, and bottom-align frames."""
    parts = grid_spec.lower().split('x')
    a, b = int(parts[0]), int(parts[1])
    im = Image.open(img_path).convert('RGB')
    w, h = im.size
    # Auto-orient asymmetric grids (e.g. 4x2 or 2x4) to match the image aspect ratio so 4-col x 2-row sheets never slice sideways!
    if a != b:
        if w >= h:
            cols, rows = max(a, b), min(a, b)
        else:
            rows, cols = max(a, b), min(a, b)
    else:
        rows, cols = a, b
    cw, ch = w / cols, h / rows
    mx, my = int(cw * margin_pct), int(ch * margin_pct)
    raw_frames = []
    with tempfile.TemporaryDirectory() as td:
        idx = 0
        for r in range(rows):
            for c in range(cols):
                idx += 1
                x0 = int(round(c * cw)) + mx
                y0 = int(round(r * ch)) + my
                x1 = int(round((c + 1) * cw)) - mx
                y1 = int(round((r + 1) * ch)) - my
                cell = im.crop((x0, y0, x1, y1))
                cell_p = os.path.join(td, f'cell_{idx}.png')
                cell.save(cell_p)
                raw_frames.append(despill(cut_image(cell_p, use_flat=use_flat, tol=tol), cell))
    return normalize_cycle_frames(raw_frames, pad=16)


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
    ap = argparse.ArgumentParser(description='Remove background via local `rmbg` and optionally slice sprite sheets.')
    ap.add_argument('input', help='Input PNG/JPG path')
    ap.add_argument('-o', '--output', help='Output path (or directory when --split / --grid)')
    ap.add_argument('--flat', action='store_true', help='Use fast flat-color flood-fill instead of local rmbg')
    ap.add_argument('--tol', type=float, default=28.0, help='Color tolerance for --flat bg removal')
    ap.add_argument('--grid', default='', help='Slice RxC motion sheet (e.g. 2x2 or 1x4) into aligned _f1.._fN PNGs')
    ap.add_argument('--split', action='store_true', help='Split multiple disconnected subjects into numbered PNGs')
    ap.add_argument('--rim', type=int, default=0, help='Optional cardstock rim px')
    args = ap.parse_args()

    backend = 'flat-floodfill' if (args.flat or not find_rmbg()) else f'rmbg ({find_rmbg()})'

    if args.grid:
        frames = split_grid(args.input, args.grid, use_flat=args.flat, tol=args.tol)
        out_dir = args.output or os.path.dirname(os.path.abspath(args.input))
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(args.input))[0]
        if base.endswith('_sheet'):
            base = base[:-6]
        saved = []
        for i, fr in enumerate(frames, 1):
            if args.rim > 0:
                fr = add_paper_rim(fr, rim_px=args.rim)
            out_p = os.path.join(out_dir, f'{base}_f{i}_nobg.png')
            fr.save(out_p)
            saved.append(out_p)
        print(f'[{backend}] Sliced {args.grid} motion sheet -> {len(saved)} aligned frames in {out_dir}')
        return

    cut = cut_image(args.input, use_flat=args.flat, tol=args.tol)

    if args.split:
        out_dir = args.output or (os.path.splitext(args.input)[0] + '_cut')
        os.makedirs(out_dir, exist_ok=True)
        pieces = split_components(cut)
        base = os.path.splitext(os.path.basename(args.input))[0]
        for i, pc in enumerate(pieces):
            if args.rim > 0:
                pc = add_paper_rim(pc, rim_px=args.rim)
            pc.save(os.path.join(out_dir, f'{base}_{i:02d}_nobg.png'))
        print(f'[{backend}] Split {len(pieces)} cutouts -> {out_dir}')
    else:
        out_p = args.output or (os.path.splitext(args.input)[0] + '_nobg.png')
        # Keep 16px transparent margin so shader ink-like silhouette outlines wrap cleanly without clipping
        cut = _clean_alpha_bbox(cut, pad=16)
        if args.rim > 0:
            cut = add_paper_rim(cut, rim_px=args.rim)
        cut.save(out_p)
        print(f'[{backend}] Saved cutout -> {out_p}')


if __name__ == '__main__':
    main()
