#!/usr/bin/env python3
"""High-CTR Cinematic A/B Thumbnail Generator (strictly 9:16 for Shorts, 16:9 for Long-Form).

Design principles:
- Bright, punchy, contrast-enhanced hero visual (never muddy/dark)
- Clean top/bottom cinema gradient scrim so bold typography pops WITHOUT clunky boxes covering the subject
- Variant A: Crisp 2-line ALL-CAPS cinema headline (Pure White top + Glowing Amber Gold punch line)
- Variant B: Tighter dramatic zoom + High-Impact White + Crimson accent stamp-free typography
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.paper import Frame, font


def _cover_crop(bg, W, H, zoom=1.0, shift_y=0.0):
    bw, bh = bg.size
    target_ar = W / H
    src_ar = bw / bh
    if src_ar > target_ar:
        nw = int(bh * target_ar)
        x0 = (bw - nw) // 2
        bg = bg.crop((x0, 0, x0 + nw, bh))
    else:
        nh = int(bw / target_ar)
        y0 = (bh - nh) // 2
        bg = bg.crop((0, y0, bw, y0 + nh))
    if zoom > 1.01:
        cw, ch = bg.size
        zw, zh = int(cw / zoom), int(ch / zoom)
        x0 = (cw - zw) // 2
        y0 = max(0, min(ch - zh, int((ch - zh) * (0.5 + shift_y))))
        bg = bg.crop((x0, y0, x0 + zw, y0 + zh))
    return bg.resize((W, H), Image.LANCZOS)


def _enhance_hero(im, variant='A'):
    """Lift exposure/contrast/color so thumbnails pop brightly on phone feeds."""
    im = ImageEnhance.Brightness(im).enhance(1.18 if variant == 'A' else 1.12)
    im = ImageEnhance.Contrast(im).enhance(1.22 if variant == 'A' else 1.28)
    im = ImageEnhance.Color(im).enhance(1.18)
    im = ImageEnhance.Sharpness(im).enhance(1.25)
    return im


def _apply_top_scrim(rgba_img, height_frac=0.44, max_alpha=185, tint=(12, 16, 28)):
    """Smooth top cinema gradient scrim so big clean headlines read effortlessly without blocking the hero."""
    W, H = rgba_img.size
    scrim_h = int(H * height_frac)
    y = np.linspace(1.0, 0.0, scrim_h, dtype=np.float32) ** 1.45
    alpha = np.zeros((H, W), dtype=np.uint8)
    alpha[:scrim_h, :] = np.clip(y[:, None] * max_alpha, 0, 255).astype(np.uint8)
    ov = Image.new('RGBA', (W, H), tint + (0,))
    ov.putalpha(Image.fromarray(alpha))
    return Image.alpha_composite(rgba_img, ov)


def _split_two_lines(title):
    words = str(title).upper().strip().split()
    if len(words) <= 2:
        return (words[0], words[1]) if len(words) == 2 else (words[0] if words else 'HIDDEN TRUTH', '')
    mid = (len(words) + 1) // 2
    return ' '.join(words[:mid]), ' '.join(words[mid:])


def _fit_text(fr, txt, font_name, base_sz, max_w_frac=0.84):
    sz = base_sz
    f = font(font_name, sz * fr.s)
    tw = f.getlength(txt) / fr.s
    max_w = fr.W * max_w_frac
    if tw > max_w and tw > 0:
        sz *= max_w / tw
    return sz


def make_thumb(bg_path, title, out_path, vertical=False, variant='A'):
    W, H = (1080, 1920) if vertical else (1280, 720)
    unit = 1.5 if vertical else 1.0
    is_b = variant.upper() == 'B'

    bg = Image.open(bg_path).convert('RGB')
    bg = _cover_crop(bg, W, H, zoom=1.18 if is_b else 1.04, shift_y=0.10 if is_b else 0.05)
    bg = _enhance_hero(bg, variant='B' if is_b else 'A').convert('RGBA')
    bg = _apply_top_scrim(
        bg,
        height_frac=0.45 if vertical else 0.48,
        max_alpha=195 if is_b else 175,
        tint=(26, 12, 16) if is_b else (12, 17, 32),
    )

    fr = Frame(W, H, bg='midnight', unit=unit)
    fr.paste_bg(bg)

    line1, line2 = _split_two_lines(title)
    cx = fr.W * 0.50

    if vertical:
        # Placed cleanly in upper safe zone (y = 22%..34%) — leaves the hero completely unobstructed AND inside 1:1 crop!
        base_sz = 104 if not is_b else 110
        y1 = fr.H * 0.25 if line2 else fr.H * 0.29
        y2 = fr.H * 0.34
        sz1 = _fit_text(fr, line1, 'title', base_sz, 0.84)
        fr.text(cx, y1, line1, 'title', sz1, 'white', anchor='mm', stroke=9, stroke_color='ink', depth=2.0)
        if line2:
            sz2 = _fit_text(fr, line2, 'title', base_sz * 1.05, 0.86)
            accent = '#FF4D4D' if is_b else '#FFBE2E'
            fr.text(cx, y2, line2, 'title', sz2, accent, anchor='mm', stroke=9, stroke_color='ink', depth=2.0)
    else:
        # 16:9 YouTube Long-Form: bold top-center/upper-third headline, clean bottom-right for duration badge
        base_sz = 122 if not is_b else 128
        y1 = fr.H * 0.20 if line2 else fr.H * 0.25
        y2 = fr.H * 0.36
        sz1 = _fit_text(fr, line1, 'title', base_sz, 0.86)
        fr.text(cx, y1, line1, 'title', sz1, 'white', anchor='mm', stroke=10, stroke_color='ink', depth=2.2)
        if line2:
            sz2 = _fit_text(fr, line2, 'title', base_sz * 1.06, 0.88)
            accent = '#FF4D4D' if is_b else '#FFBE2E'
            fr.text(cx, y2, line2, 'title', sz2, accent, anchor='mm', stroke=10, stroke_color='ink', depth=2.2)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fr.finish(grain=3, vignette=0.18 if not is_b else 0.26).save(out_path, quality=95)
    print(f'thumbnail [{variant}]: {out_path} ({W}x{H})')
    return out_path


def make_ab_pair(bg_a, bg_b, title_a, title_b, out_dir, fmt='short'):
    vertical = (fmt == 'short')
    suffix = '9x16' if vertical else '16x9'
    out_a = os.path.join(out_dir, f'thumb_A_{suffix}.jpg')
    out_b = os.path.join(out_dir, f'thumb_B_{suffix}.jpg')
    make_thumb(bg_a, title_a, out_a, vertical=vertical, variant='A')
    make_thumb(bg_b or bg_a, title_b, out_b, vertical=vertical, variant='B')
    return out_a, out_b


def main():
    ap = argparse.ArgumentParser(description='Generate high-CTR A/B thumbnails (9:16 short, 16:9 long).')
    ap.add_argument('bg', help='Background frame A')
    ap.add_argument('title', help='Short punchy 2-4 word hook A')
    ap.add_argument('-o', '--output', required=True, help='Output JPG path (or dir with --ab)')
    ap.add_argument('--bg-b', default='', help='Optional background frame B')
    ap.add_argument('--title-b', default='', help='Short punchy 2-4 word hook B')
    ap.add_argument('--vertical', action='store_true', help='9:16 vertical format')
    ap.add_argument('--variant', default='A', choices=['A', 'B'])
    ap.add_argument('--ab', action='store_true')
    args = ap.parse_args()

    if args.ab:
        make_ab_pair(args.bg, args.bg_b or args.bg, args.title, args.title_b or args.title,
                     args.output, fmt='short' if args.vertical else 'long')
    else:
        make_thumb(args.bg, args.title, args.output, vertical=args.vertical, variant=args.variant)


if __name__ == '__main__':
    main()
