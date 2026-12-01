#!/usr/bin/env python3
"""Channel 1-Style Layered Poster A/B Thumbnail Generator (strictly 9:16 for Shorts, 16:9 for Long-Form).

Matches Channel 1's proven high-CTR poster architecture (`what-if-all-mosquitoes/thumbnail.jpg`,
`2026-11-25-mosquito-dark/thumbnail.jpg`, `2026-11-26-lightning-survival/cover_9x16.jpg`):
- Layer 1: Clean softly-blurred scenic backdrop (brightened & color-boosted so foreground pops!)
- Layer 2: Large razor-sharp transparent `rmbg` cutouts (reacting Hero Character + Hero Prop)
           each framed with a glowing luminous outer rim (warm cream / vivid gold / teal / crimson)
- Layer 3: GIANT chunky 2-line ALL-CAPS title (Cream #FAF5E8 + Gold #F5B700, thick 14px dark ink
           stroke + solid drop shadow, optional small crimson pill badge like `HOW?` / `WHY?`)
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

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


def _prep_backdrop(bg_path, W, H, variant='A'):
    """Brighten, boost color, and softly blur the scenic backdrop so cutouts & headline pop cleanly."""
    if bg_path and os.path.exists(bg_path):
        im = Image.open(bg_path).convert('RGB')
        im = _cover_crop(im, W, H, zoom=1.08 if variant == 'A' else 1.14, shift_y=0.05)
        im = ImageEnhance.Brightness(im).enhance(1.16 if variant == 'A' else 1.08)
        im = ImageEnhance.Contrast(im).enhance(1.18)
        im = ImageEnhance.Color(im).enhance(1.24)
        im = im.filter(ImageFilter.GaussianBlur(radius=6 if W >= 1000 else 4))
    else:
        # Clean twilight gradient fallback
        y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        top = np.array([18, 28, 68], dtype=np.float32) if variant == 'A' else np.array([34, 18, 42], dtype=np.float32)
        bot = np.array([36, 62, 102], dtype=np.float32) if variant == 'A' else np.array([58, 32, 54], dtype=np.float32)
        grad = (top * (1.0 - y) + bot * y).astype(np.uint8)
        im = Image.fromarray(np.broadcast_to(grad[:, None, :], (H, W, 3)).copy(), 'RGB')

    rgba = im.convert('RGBA')
    # Subtle top tint only so cream/gold typography always reads at 100% contrast
    scrim_h = int(H * 0.42)
    yy = np.linspace(1.0, 0.0, scrim_h, dtype=np.float32) ** 1.6
    alpha = np.zeros((H, W), dtype=np.uint8)
    alpha[:scrim_h, :] = np.clip(yy[:, None] * 115, 0, 255).astype(np.uint8)
    ov = Image.new('RGBA', (W, H), (14, 20, 42, 0))
    ov.putalpha(Image.fromarray(alpha))
    return Image.alpha_composite(rgba, ov)


def _add_glow_cutout(png_path, target_h, glow_rgb=(255, 244, 210), glow_radius=18, glow_strength=220, flip_x=False):
    """Load transparent cutout, trim cleanly, resize to target_h, and wrap with a luminous Channel 1 outer glow."""
    im = Image.open(png_path).convert('RGBA')
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    if flip_x:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    sc = target_h / max(1, im.height)
    nw, nh = max(1, int(round(im.width * sc))), max(1, int(round(target_h)))
    im = im.resize((nw, nh), Image.LANCZOS)

    pad = glow_radius * 2 + 8
    cw, ch = nw + pad * 2, nh + pad * 2
    canvas = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    alpha_pad = Image.new('L', (cw, ch), 0)
    alpha_pad.paste(im.getchannel('A'), (pad, pad))

    # Crisp soft outer halo + tighter bright rim (matches what-if-all-mosquitoes & lightning-survival!)
    halo = alpha_pad.filter(ImageFilter.GaussianBlur(glow_radius))
    halo_arr = np.clip(np.array(halo, dtype=np.float32) * (glow_strength / 140.0), 0, 255).astype(np.uint8)
    rim = alpha_pad.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(3))
    merged_a = np.maximum(halo_arr, np.array(rim, dtype=np.uint8))

    glow_layer = Image.new('RGBA', (cw, ch), glow_rgb + (0,))
    glow_layer.putalpha(Image.fromarray(merged_a))
    canvas = Image.alpha_composite(canvas, glow_layer)
    canvas.paste(im, (pad, pad), im)
    return canvas


def pick_episode_cutouts(art_dir):
    """Auto-select best expressive character cutout + best hero prop cutout from an episode's art/ dir."""
    if not art_dir or not os.path.isdir(art_dir):
        return None, None
    pngs = sorted(
        p for p in Path(art_dir).glob('*_nobg.png')
        if not any(p.stem.endswith(s) for s in ('_f2_nobg', '_f3_nobg', '_f4_nobg'))
    )
    if not pngs:
        return None, None

    char_keys = ('shocked', 'surprised', 'panic', 'curious', 'cash', 'maya', 'fright', 'hero', 'host', 'architect', 'man', 'woman', 'person', 'talk_f1')
    prop_keys = ('melted', 'melt', 'burn', 'fire', 'spark', 'glowing', 'pulse_f1', 'car', 'tower', 'router', 'board', 'phone', 'sun', 'moon', 'bomb', 'plane')

    chars, props = [], []
    for p in pngs:
        nm = p.stem.lower()
        if any(k in nm for k in char_keys) and not any(k in nm for k in ('router', 'car', 'tower', 'phone', 'board')):
            chars.append(p)
        else:
            props.append(p)

    # Prefer expressive shock/curious poses for character, and dramatic transformed/glowing states for prop
    def _rank_char(p):
        nm = p.stem.lower()
        for i, kw in enumerate(('shocked', 'surprised', 'cash', 'curious', 'talk_f1', 'clipboard')):
            if kw in nm:
                return i
        return 99

    def _rank_prop(p):
        nm = p.stem.lower()
        for i, kw in enumerate(('melted', 'burn', 'smoking', 'glowing', 'pulse_f1', 'tower', 'car', 'board', 'phone')):
            if kw in nm:
                return i
        return 99

    chars.sort(key=_rank_char)
    props.sort(key=_rank_prop)
    best_char = str(chars[0]) if chars else (str(pngs[0]) if pngs else None)
    best_prop = str(props[0]) if props else (str(pngs[1]) if len(pngs) > 1 else None)
    if best_prop == best_char:
        best_prop = str(chars[1]) if len(chars) > 1 else None
    return best_char, best_prop


def _split_two_lines(title):
    words = str(title).upper().strip().split()
    if len(words) <= 2:
        return (words[0], words[1]) if len(words) == 2 else (words[0] if words else 'HIDDEN TRUTH', '')
    mid = (len(words) + 1) // 2
    return ' '.join(words[:mid]), ' '.join(words[mid:])


def _fit_text(fr, txt, font_name, base_sz, max_w_frac=0.86):
    sz = base_sz
    f = font(font_name, sz * fr.s)
    tw = f.getlength(txt) / fr.s
    max_w = fr.W * max_w_frac
    if tw > max_w and tw > 0:
        sz *= max_w / tw
    return sz


def _draw_pill_badge(fr, x, y, text, fill=(214, 64, 51, 255), text_color='#FAF5E8', sz=40, anchor='lm'):
    f = font('title', sz * fr.s)
    tw = f.getlength(text) / fr.s
    bw, bh = tw + 46, sz * 1.45
    x0 = x if anchor.startswith('l') else (x - bw / 2 if anchor.startswith('m') else x - bw)
    y0 = y - bh / 2
    s = fr.s
    d = ImageDraw.Draw(fr.img)
    d.rounded_rectangle(((x0 + 5) * s, (y0 + 6) * s, (x0 + bw + 5) * s, (y0 + bh + 6) * s), radius=int(18 * s), fill=(20, 22, 32, 210))
    d.rounded_rectangle((x0 * s, y0 * s, (x0 + bw) * s, (y0 + bh) * s), radius=int(18 * s), fill=fill, outline=(27, 26, 34, 255), width=max(2, int(4 * s)))
    fr.text(x0 + bw / 2, y + 2, text, 'title', sz, text_color, anchor='mm', stroke=0, depth=0)


def make_thumb(bg_path, title, out_path, vertical=False, variant='A',
               art_dir=None, char_png=None, prop_png=None, badge=''):
    W, H = (1080, 1920) if vertical else (1280, 720)
    unit = 1.5 if vertical else 1.0
    is_b = variant.upper() == 'B'

    if not char_png and not prop_png and art_dir:
        char_png, prop_png = pick_episode_cutouts(art_dir)

    canvas = _prep_backdrop(bg_path, W, H, variant='B' if is_b else 'A')

    # Composite large razor-sharp glowing cutouts (Channel 1 poster formula!)
    if vertical:
        # 9:16 Cover (like lightning-survival/cover_9x16.jpg):
        # Prop glows in midground right/center; Hero Character huge in lower-left foreground
        if prop_png and os.path.exists(prop_png):
            prop_glow = (255, 190, 46) if not is_b else (255, 85, 85)
            pc = _add_glow_cutout(prop_png, target_h=int(H * 0.44), glow_rgb=prop_glow, glow_radius=20)
            px = int(W * 0.62 - pc.width / 2) if char_png else int(W * 0.50 - pc.width / 2)
            py = int(H * 0.62 - pc.height / 2)
            canvas.alpha_composite(pc, (max(-40, min(W - pc.width + 40, px)), max(0, py)))
        if char_png and os.path.exists(char_png):
            cc = _add_glow_cutout(char_png, target_h=int(H * 0.56), glow_rgb=(255, 246, 218), glow_radius=18)
            cx_p = int(W * 0.34 - cc.width / 2) if prop_png else int(W * 0.50 - cc.width / 2)
            cy_p = int(H * 0.99 - cc.height)
            canvas.alpha_composite(cc, (max(-60, cx_p), max(int(H * 0.34), cy_p)))
    else:
        # 16:9 Horizontal Thumbnail (like what-if-all-mosquitoes/thumbnail.jpg):
        # Right 45% = HUGE glowing Hero Character; Bottom-Left = Glowing Hero Prop; Top-Left = GIANT 2-line title!
        if prop_png and os.path.exists(prop_png):
            prop_glow = (120, 240, 120) if not is_b else (255, 185, 45)
            pc = _add_glow_cutout(prop_png, target_h=int(H * 0.52), glow_rgb=prop_glow, glow_radius=18)
            px = int(W * 0.27 - pc.width / 2)
            py = int(H * 0.97 - pc.height)
            canvas.alpha_composite(pc, (max(10, px), max(int(H * 0.36), py)))
        if char_png and os.path.exists(char_png):
            cc = _add_glow_cutout(char_png, target_h=int(H * 0.94), glow_rgb=(255, 246, 218), glow_radius=20)
            cx_p = int(W * 0.76 - cc.width / 2)
            cy_p = int(H * 1.03 - cc.height)
            canvas.alpha_composite(cc, (min(W - cc.width + 40, cx_p), max(10, cy_p)))

    fr = Frame(W, H, bg='midnight', unit=unit)
    fr.paste_bg(canvas)

    line1, line2 = _split_two_lines(title)
    accent = '#FF5252' if is_b else '#F5B700'
    badge_txt = badge or ('HOW?' if is_b else '')

    if vertical:
        cx = fr.W * 0.50
        base_sz = 114 if not is_b else 118
        y1 = fr.H * 0.19 if line2 else fr.H * 0.23
        y2 = fr.H * 0.295
        sz1 = _fit_text(fr, line1, 'title', base_sz, 0.88)
        fr.text(cx, y1, line1, 'title', sz1, '#FAF5E8', anchor='mm', stroke=11, stroke_color='ink', depth=2.6)
        if line2:
            sz2 = _fit_text(fr, line2, 'title', base_sz * 1.08, 0.88)
            fr.text(cx, y2, line2, 'title', sz2, accent, anchor='mm', stroke=11, stroke_color='ink', depth=2.6)
        if badge_txt:
            _draw_pill_badge(fr, cx, fr.H * 0.375, badge_txt, sz=34, anchor='mm')
    else:
        # Left-aligned massive 2-line poster title (leaves right half clear for huge reacting character!)
        x_left = fr.W * 0.05
        max_w = 0.52 if char_png else 0.86
        base_sz = 148 if not is_b else 152
        y1 = fr.H * 0.18
        y2 = fr.H * 0.37
        sz1 = _fit_text(fr, line1, 'title', base_sz, max_w)
        fr.text(x_left, y1, line1, 'title', sz1, '#FAF5E8', anchor='lm', stroke=12, stroke_color='ink', depth=2.8)
        if line2:
            sz2 = _fit_text(fr, line2, 'title', base_sz * 1.02, max_w)
            fr.text(x_left, y2, line2, 'title', sz2, accent, anchor='lm', stroke=12, stroke_color='ink', depth=2.8)
        if badge_txt:
            _draw_pill_badge(fr, x_left, fr.H * 0.49, badge_txt, sz=38, anchor='lm')

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fr.finish(grain=2, vignette=0.14).save(out_path, quality=95)
    print(f'thumbnail [{variant}]: {out_path} ({W}x{H})')
    return out_path


def make_ab_pair(bg_a, bg_b, title_a, title_b, out_dir, fmt='short', art_dir=None):
    vertical = (fmt == 'short')
    suffix = '9x16' if vertical else '16x9'
    out_a = os.path.join(out_dir, f'thumb_A_{suffix}.jpg')
    out_b = os.path.join(out_dir, f'thumb_B_{suffix}.jpg')
    make_thumb(bg_a, title_a, out_a, vertical=vertical, variant='A', art_dir=art_dir)
    make_thumb(bg_b or bg_a, title_b, out_b, vertical=vertical, variant='B', art_dir=art_dir)
    return out_a, out_b


def main():
    ap = argparse.ArgumentParser(description='Generate Channel 1-style layered A/B thumbnails (9:16 short, 16:9 long).')
    ap.add_argument('bg', help='Background frame A')
    ap.add_argument('title', help='Short punchy 2-4 word hook A')
    ap.add_argument('-o', '--output', required=True, help='Output JPG path (or dir with --ab)')
    ap.add_argument('--bg-b', default='', help='Optional background frame B')
    ap.add_argument('--title-b', default='', help='Short punchy 2-4 word hook B')
    ap.add_argument('--art-dir', default='', help='Episode art/ dir containing *_nobg.png cutouts')
    ap.add_argument('--char', default='', help='Explicit character cutout PNG')
    ap.add_argument('--prop', default='', help='Explicit hero prop cutout PNG')
    ap.add_argument('--badge', default='', help='Optional small pill badge (e.g. HOW?)')
    ap.add_argument('--vertical', action='store_true', help='9:16 vertical format')
    ap.add_argument('--variant', default='A', choices=['A', 'B'])
    ap.add_argument('--ab', action='store_true')
    args = ap.parse_args()

    if args.ab:
        make_ab_pair(
            args.bg, args.bg_b or args.bg, args.title, args.title_b or args.title,
            args.output, fmt='short' if args.vertical else 'long', art_dir=args.art_dir or None,
        )
    else:
        make_thumb(
            args.bg, args.title, args.output, vertical=args.vertical, variant=args.variant,
            art_dir=args.art_dir or None, char_png=args.char or None, prop_png=args.prop or None,
            badge=args.badge,
        )


if __name__ == '__main__':
    main()
