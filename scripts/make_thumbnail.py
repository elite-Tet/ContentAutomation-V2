#!/usr/bin/env python3
"""Generate A/B Test Thumbnails (strictly 9:16 vertical for Shorts, 16:9 horizontal for Long-Form).

Variant A: Warm Amber Gold banner + editorial contrast (Curiosity angle)
Variant B: High-Contrast Crimson Wax stamp + dramatic zoom/vignette (Tension / Twist angle)
"""
import argparse
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.paper import Frame


def _cover_crop(bg, W, H, zoom=1.0):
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
        x0, y0 = (cw - zw) // 2, (ch - zh) // 2
        bg = bg.crop((x0, y0, x0 + zw, y0 + zh))
    return bg.resize((W, H), Image.LANCZOS)


def make_thumb(bg_path, title, out_path, vertical=False, subtitle='', variant='A'):
    W, H = (1080, 1920) if vertical else (1280, 720)
    unit = 1.5 if vertical else 1.0
    fr = Frame(W, H, bg='midnight', unit=unit)
    bg = Image.open(bg_path).convert('RGB')
    zoom = 1.14 if variant.upper() == 'B' else 1.02
    fr.paste_bg(_cover_crop(bg, W, H, zoom=zoom))

    cx = fr.W * 0.5
    is_b = variant.upper() == 'B'

    if vertical:
        # 9:16 Vertical Cover / Shorts Thumbnail — text locked inside 1:1 center profile-grid safe zone (y: 34%..60%)
        if is_b:
            fr.stamp(cx, fr.H * 0.40, title, color='crimson', scale=1.22, rot=-3.0)
            if subtitle:
                fr.banner(cx, fr.H * 0.51, subtitle, color='midnight', text_color='amber', scale=0.88, rot=1.2)
        else:
            fr.banner(cx, fr.H * 0.41, title, color='amber', text_color='ink', scale=1.18, rot=-1.4)
            if subtitle:
                fr.tag(cx, fr.H * 0.51, subtitle, bg='paper', text_color='ink', scale=1.12)
    else:
        # 16:9 Horizontal YouTube Long-Form Thumbnail — uncluttered bottom-right (timestamp badge)
        if is_b:
            fr.stamp(cx, fr.H * 0.27, title, color='crimson', scale=1.52, rot=-2.8)
            if subtitle:
                fr.banner(cx, fr.H * 0.44, subtitle, color='midnight', text_color='amber', scale=0.95, rot=1.0)
        else:
            fr.banner(cx, fr.H * 0.24, title, color='amber', text_color='ink', scale=1.45, rot=-1.2)
            if subtitle:
                fr.tag(cx, fr.H * 0.40, subtitle, bg='crimson', text_color='paper', scale=1.22)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fr.finish(grain=5, vignette=0.32 if is_b else 0.22).save(out_path, quality=94)
    print(f'thumbnail [{variant}]: {out_path} ({W}x{H})')
    return out_path


def make_ab_pair(bg_a, bg_b, title_a, title_b, out_dir, fmt='short', sub_a='', sub_b=''):
    """Generate two A/B thumbnails strictly matching format (9:16 for short, 16:9 for long)."""
    vertical = (fmt == 'short')
    suffix = '9x16' if vertical else '16x9'
    out_a = os.path.join(out_dir, f'thumb_A_{suffix}.jpg')
    out_b = os.path.join(out_dir, f'thumb_B_{suffix}.jpg')
    make_thumb(bg_a, title_a, out_a, vertical=vertical, subtitle=sub_a, variant='A')
    make_thumb(bg_b or bg_a, title_b, out_b, vertical=vertical, subtitle=sub_b, variant='B')
    return out_a, out_b


def main():
    ap = argparse.ArgumentParser(description='Generate A/B thumbnails (9:16 for short, 16:9 for long).')
    ap.add_argument('bg', help='Background frame A PNG/JPG')
    ap.add_argument('title', help='Hook title A (2-5 bold words)')
    ap.add_argument('-o', '--output', help='Single output JPG path (or output dir when --ab)')
    ap.add_argument('--bg-b', default='', help='Optional second background frame for Variant B')
    ap.add_argument('--title-b', default='', help='Hook title B for A/B testing')
    ap.add_argument('--sub', default='', help='Optional subtitle A')
    ap.add_argument('--sub-b', default='', help='Optional subtitle B')
    ap.add_argument('--vertical', action='store_true', help='9:16 vertical format (Shorts)')
    ap.add_argument('--variant', default='A', choices=['A', 'B'])
    ap.add_argument('--ab', action='store_true', help='Generate both A and B thumbnails in --output dir')
    args = ap.parse_args()

    if args.ab:
        out_dir = args.output or '.'
        fmt = 'short' if args.vertical else 'long'
        make_ab_pair(
            args.bg, args.bg_b or args.bg,
            args.title, args.title_b or args.title,
            out_dir, fmt=fmt, sub_a=args.sub, sub_b=args.sub_b or args.sub,
        )
    else:
        make_thumb(args.bg, args.title, args.output, vertical=args.vertical, subtitle=args.sub, variant=args.variant)


if __name__ == '__main__':
    main()
