#!/usr/bin/env python3
"""Generate 16:9 YouTube Thumbnails & 9:16 TikTok/IG/FB Cover Frames from clean Blender stills."""
import argparse
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.paper import Frame


def make_thumb(bg_path, title, out_path, vertical=False, subtitle=''):
    W, H = (1080, 1920) if vertical else (1280, 720)
    unit = 1.5 if vertical else 1.0
    fr = Frame(W, H, bg='midnight', unit=unit)
    bg = Image.open(bg_path).convert('RGB')
    # Cover-crop preserving aspect ratio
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
    fr.paste_bg(bg.resize((W, H), Image.LANCZOS))

    cx = fr.W * 0.5
    if vertical:
        # Locked inside the 1:1 center profile-grid crop zone (y: 34%..60%)
        fr.banner(cx, fr.H * 0.42, title, color='amber', text_color='ink', scale=1.18, rot=-1.5)
        if subtitle:
            fr.tag(cx, fr.H * 0.52, subtitle, bg='paper', text_color='ink', scale=1.15)
    else:
        fr.banner(cx, fr.H * 0.25, title, color='amber', text_color='ink', scale=1.45, rot=-1.2)
        if subtitle:
            fr.tag(cx, fr.H * 0.40, subtitle, bg='crimson', text_color='paper', scale=1.25)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fr.finish(grain=5, vignette=0.25).save(out_path, quality=94)
    print(f'thumbnail: {out_path} ({W}x{H})')


def main():
    ap = argparse.ArgumentParser(description='Generate 16:9 YouTube thumbnail or 9:16 social cover frame.')
    ap.add_argument('bg', help='Clean background frame PNG/JPG')
    ap.add_argument('title', help='Bold 2-4 word hook title')
    ap.add_argument('-o', '--output', required=True, help='Output JPG path')
    ap.add_argument('--vertical', action='store_true', help='Output 1080x1920 9:16 cover frame')
    ap.add_argument('--sub', default='', help='Optional subtitle paper tag')
    args = ap.parse_args()
    make_thumb(args.bg, args.title, args.output, vertical=args.vertical, subtitle=args.sub)


if __name__ == '__main__':
    main()
