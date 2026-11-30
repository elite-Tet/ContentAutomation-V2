"""Reusable modular 3D paper-diorama sets for Blender (study, desk, gallery, street, hills, cosmos, stage)."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FLOOR_Z = -2.6

PALETTES = {
    'midnight_gold': dict(
        wall='#1F2A44', wall2='#182138', floor='#4A3525', trim='#8A6438',
        accent='#E9A825', accent2='#C83E3B', sky_top='#0E1326', sky_bot='#243154',
        hill1='#23354D', hill2='#1A273B', hill3='#131C2B', world='#111626', light='#FFE5B4',
    ),
    'parchment_sage': dict(
        wall='#EDE2C8', wall2='#E2D4B4', floor='#7D5A3B', trim='#523B26',
        accent='#3D7A6E', accent2='#D97B29', sky_top='#72A8B8', sky_bot='#EFE4CA',
        hill1='#5D8E7D', hill2='#3D7A6E', hill3='#28574E', world='#2D3B38', light='#FFF3DC',
    ),
    'crimson_archive': dict(
        wall='#2A1E24', wall2='#21161C', floor='#3D2A24', trim='#7A4B3A',
        accent='#C83E3B', accent2='#E5B24C', sky_top='#1A1218', sky_bot='#422028',
        hill1='#4A262D', hill2='#331920', hill3='#211016', world='#171014', light='#FFD7B5',
    ),
    'twilight_teal': dict(
        wall='#1A2B38', wall2='#14222E', floor='#2E4049', trim='#4B6A74',
        accent='#3D9E93', accent2='#F2C96B', sky_top='#101B2D', sky_bot='#23485C',
        hill1='#2A5863', hill2='#1D404A', hill3='#132B33', world='#101824', light='#DDF4FF',
    ),
}


def _hex(h, a=255):
    s = h.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def _add_paper_grain(im, strength=8, seed=1):
    arr = np.array(im.convert('RGBA'), dtype=np.int16)
    rng = np.random.default_rng(seed)
    noise = rng.integers(-strength, strength + 1, size=(arr.shape[0], arr.shape[1], 1), dtype=np.int16)
    arr[:, :, :3] = np.clip(arr[:, :, :3] + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), 'RGBA')


def _cached_piece(cache_dir, name, fn):
    os.makedirs(cache_dir, exist_ok=True)
    p = os.path.join(cache_dir, f'{name}.png')
    if not os.path.exists(p):
        fn().save(p)
    return p


def _draw_wall(p, w=1600, h=1400, striped=True):
    im = Image.new('RGBA', (w, h), _hex(p['wall']))
    d = ImageDraw.Draw(im)
    if striped:
        for x in range(0, w, 90):
            d.rectangle((x, 0, x + 36, int(h * 0.78)), fill=_hex(p['wall2']))
    d.rectangle((0, int(h * 0.77), w, int(h * 0.80)), fill=_hex(p['trim']))
    d.rectangle((0, int(h * 0.80), w, h), fill=_hex(p['floor']))
    for y in range(int(h * 0.84), h, 46):
        d.rectangle((0, y, w, y + 3), fill=(0, 0, 0, 35))
    return _add_paper_grain(im, 7, seed=11)


def _draw_floor(p, w=1600, h=1200):
    im = Image.new('RGBA', (w, h), _hex(p['floor']))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 80):
        d.rectangle((0, y, w, y + 4), fill=(0, 0, 0, 42))
    return _add_paper_grain(im, 9, seed=12)


def _draw_window(p, night=True, w=460, h=620):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Arched frame
    d.rounded_rectangle((10, 10, w - 10, h - 10), radius=34, fill=_hex(p['trim']))
    sky_c = _hex(p['sky_top']) if night else _hex('#8AC4D6')
    d.rounded_rectangle((32, 32, w - 32, h - 36), radius=24, fill=sky_c)
    rnd = random.Random(7)
    if night:
        for _ in range(32):
            sx, sy = rnd.randint(46, w - 46), rnd.randint(46, h - 120)
            r = rnd.choice([2, 3, 4])
            d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(255, 240, 180, 240))
        d.ellipse((w - 150, 72, w - 76, 146), fill=(255, 232, 165, 255))
    else:
        d.ellipse((w - 160, 72, w - 76, 156), fill=(255, 224, 115, 255))
    d.rectangle((w // 2 - 9, 32, w // 2 + 9, h - 36), fill=_hex(p['trim']))
    d.rectangle((32, h // 2 - 9, w - 32, h // 2 + 9), fill=_hex(p['trim']))
    d.rectangle((0, h - 42, w, h - 8), fill=_hex(p['accent']))
    return _add_paper_grain(im, 6, seed=13)


def _draw_bookshelf(p, w=460, h=760, seed=5):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, w - 10, h - 10), radius=10, fill=_hex(p['trim']))
    rnd = random.Random(seed)
    cols = [p['accent'], p['accent2'], '#3D7A6E', '#5A657D', '#D97B29', '#E9C46A']
    for row in range(4):
        y0 = 36 + row * 176
        d.rectangle((30, y0, w - 30, y0 + 152), fill=(18, 16, 24, 210))
        x = 40
        while x < w - 65:
            bw, bh = rnd.randint(22, 38), rnd.randint(100, 140)
            d.rectangle((x, y0 + 152 - bh, x + bw, y0 + 152), fill=_hex(rnd.choice(cols)))
            x += bw + 4
    return _add_paper_grain(im, 7, seed=14)


def _draw_curtain(p, side='left', w=420, h=1400):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c1 = _hex(p['accent2'])
    c2 = _hex('#141018', 110)
    if side == 'left':
        pts = [(0, 0), (w, 0), (int(w * 0.72), int(h * 0.35)), (int(w * 0.48), int(h * 0.65)),
               (int(w * 0.66), h), (0, h)]
    else:
        pts = [(0, 0), (w, 0), (w, h), (int(w * 0.34), h), (int(w * 0.52), int(h * 0.65)),
               (int(w * 0.28), int(h * 0.35))]
    d.polygon(pts, fill=c1)
    for k in range(3):
        ox = int(w * (0.2 + k * 0.22))
        d.line([(ox, 0), (ox + (-30 if side == 'left' else 30), h)], fill=c2, width=10)
    return _add_paper_grain(im, 8, seed=15)


def _draw_sky(p, w=1800, h=1200, stars=60, seed=3):
    im = Image.new('RGBA', (w, h))
    t_rgb = _hex(p['sky_top'])[:3]
    b_rgb = _hex(p['sky_bot'])[:3]
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    u = np.linspace(0.0, 1.0, h)[:, None]
    for ch in range(3):
        arr[:, :, ch] = (t_rgb[ch] * (1 - u) + b_rgb[ch] * u).astype(np.uint8)
    arr[:, :, 3] = 255
    im = Image.fromarray(arr, 'RGBA')
    d = ImageDraw.Draw(im)
    rnd = random.Random(seed)
    for _ in range(stars):
        sx, sy = rnd.randint(20, w - 20), rnd.randint(20, int(h * 0.72))
        r = rnd.choice([2, 2, 3, 4])
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(255, 244, 200, 230))
    return _add_paper_grain(im, 5, seed=16)


def _draw_hill_ridge(color_hex, w=1800, h=700, amp=130, freq=2.2, phase=0.0, trees=8, seed=9):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base_y = h * 0.45
    pts = [(0, h)]
    for x in range(0, w + 20, 24):
        u = x / w
        y = base_y + amp * math.sin(u * math.pi * freq + phase) + (amp * 0.35) * math.cos(u * math.pi * freq * 2.1)
        pts.append((x, y))
    pts.append((w, h))
    d.polygon(pts, fill=_hex(color_hex))
    # Paper-cut pine silhouettes along ridge
    rnd = random.Random(seed)
    tc = tuple(max(0, c - 18) for c in _hex(color_hex)[:3]) + (255,)
    for _ in range(trees):
        tx = rnd.randint(80, w - 80)
        u = tx / w
        ty = base_y + amp * math.sin(u * math.pi * freq + phase) + (amp * 0.35) * math.cos(u * math.pi * freq * 2.1)
        th = rnd.randint(70, 130)
        tw = int(th * 0.42)
        d.polygon([(tx, ty - th), (tx - tw, ty + 14), (tx + tw, ty + 14)], fill=tc)
    return _add_paper_grain(im, 8, seed=seed + 20)


def _draw_sidewalk(p, is_day=True, w=2000, h=300):
    base = (196, 190, 176, 255) if is_day else (88, 94, 124, 255)
    seam = (170, 164, 150, 255) if is_day else (72, 78, 108, 255)
    kerb = (224, 218, 204, 255) if is_day else (120, 126, 156, 255)
    im = Image.new('RGBA', (w, h), base)
    d = ImageDraw.Draw(im)
    for x in range(0, w, 64):
        d.line((x, 0, x, h), fill=seam, width=3)
    d.rectangle((0, 0, w, 12), fill=kerb)
    return _add_paper_grain(im, 6, seed=21)


def _draw_asphalt_road(p, is_day=True, w=2000, h=240):
    base = (92, 96, 104, 255) if is_day else (43, 47, 69, 255)
    dash = (242, 232, 190, 255) if is_day else (214, 200, 150, 255)
    im = Image.new('RGBA', (w, h), base)
    d = ImageDraw.Draw(im)
    for x in range(0, w, 90):
        d.rectangle((x, h // 2 - 4, x + 48, h // 2 + 4), fill=dash)
    return _add_paper_grain(im, 7, seed=22)


def _draw_building_row(p, w=1800, h=900, seed=4):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(seed)
    x = 20
    bcols = [p['wall'], p['wall2'], p['hill1'], p['hill2']]
    while x < w - 120:
        bw = rnd.randint(150, 260)
        bh = rnd.randint(360, 740)
        y0 = h - bh
        d.rectangle((x, y0, x + bw, h), fill=_hex(rnd.choice(bcols)))
        # Lit warm windows
        for wy in range(y0 + 44, h - 80, 74):
            for wx in range(x + 28, x + bw - 48, 56):
                lit = rnd.random() < 0.55
                wc = _hex(p['accent'], 235) if lit else (14, 18, 30, 200)
                d.rectangle((wx, wy, wx + 28, wy + 40), fill=wc)
        x += bw + rnd.randint(16, 42)
    return _add_paper_grain(im, 7, seed=seed + 30)


def _draw_orbit_ring(p, w=1000, h=1000):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = w // 2, h // 2
    for r, col_h, wd in ((440, p['accent'], 6), (310, p['wall'], 4), (190, p['accent2'], 5)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=_hex(col_h, 190), width=wd)
    d.ellipse((cx - 86, cy - 86, cx + 86, cy + 86), fill=_hex(p['accent']))
    return _add_paper_grain(im, 5, seed=41)


def _draw_proscenium(p, w=1600, h=1200):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = _hex(p['accent2'])
    # Top valance arch
    d.rectangle((0, 0, w, 170), fill=c)
    d.rectangle((0, 0, 140, h), fill=c)
    d.rectangle((w - 140, 0, w, h), fill=c)
    d.rectangle((140, 170, w - 140, 188), fill=_hex(p['accent']))
    return _add_paper_grain(im, 8, seed=55)


def build_station(set_name, cache_dir, x=0.0, palette='midnight_gold', time_of_day='night', light_scale=1.0):
    """Build a modular 3D paper-diorama station dict {cards, lights, world} shifted to world X."""
    p = PALETTES.get(palette, PALETTES['midnight_gold'])
    tag = f'{set_name}_{palette}_{time_of_day}'
    cards, lights = [], []

    if set_name == 'study':
        wall_p = _cached_piece(cache_dir, f'{tag}_wall', lambda: _draw_wall(p))
        flr_p = _cached_piece(cache_dir, f'{tag}_floor', lambda: _draw_floor(p))
        win_p = _cached_piece(cache_dir, f'{tag}_win', lambda: _draw_window(p, night=(time_of_day != 'day')))
        shf_p = _cached_piece(cache_dir, f'{tag}_shelf', lambda: _draw_bookshelf(p))
        cl_p = _cached_piece(cache_dir, f'{tag}_curtL', lambda: _draw_curtain(p, 'left'))
        cr_p = _cached_piece(cache_dir, f'{tag}_curtR', lambda: _draw_curtain(p, 'right'))
        cards += [
            dict(png=wall_p, w=14.0, h=11.5, x=x, y=5.0, z=FLOOR_Z - 0.8, bump=0.06),
            dict(png=flr_p, w=15.0, h=14.0, x=x, y=-5.0, z=FLOOR_Z, tilt=-90, bump=0.07),
            dict(png=win_p, w=3.1, x=x - 2.6, y=4.5, z=0.2, emit=0.35, bump=0.03),
            dict(png=shf_p, w=3.2, x=x + 3.4, y=3.8, z=FLOOR_Z, bump=0.05),
            # Foreground framing curtains for genuine 3D parallax depth
            dict(png=cl_p, w=3.0, h=11.0, x=x - 5.4, y=-2.2, z=FLOOR_Z - 0.5, bump=0.05, shadow=False),
            dict(png=cr_p, w=3.0, h=11.0, x=x + 5.4, y=-2.2, z=FLOOR_Z - 0.5, bump=0.05, shadow=False),
        ]
        lights += [
            dict(type='AREA', at=[x - 1.5, -3.5, 4.2], aim=[x, 1.0, 0.2], energy=420 * light_scale, color=p['light'], size=4.5),
            dict(type='AREA', at=[x + 3.5, -2.0, 2.5], aim=[x, 2.5, 0.0], energy=180 * light_scale, color=p['accent'], size=3.0),
        ]

    elif set_name == 'desk':
        wall_p = _cached_piece(cache_dir, f'{tag}_wall', lambda: _draw_wall(p, striped=False))
        flr_p = _cached_piece(cache_dir, f'{tag}_desk', lambda: _draw_floor(p))
        win_p = _cached_piece(cache_dir, f'{tag}_win', lambda: _draw_window(p, night=True))
        cards += [
            dict(png=wall_p, w=16.0, h=12.0, x=x, y=6.0, z=FLOOR_Z - 0.6, bump=0.05),
            dict(png=flr_p, w=16.0, h=14.0, x=x, y=-5.0, z=FLOOR_Z, tilt=-90, bump=0.08),
            dict(png=win_p, w=3.4, x=x, y=5.5, z=1.0, emit=0.28, bump=0.03),
        ]
        lights += [
            dict(type='SPOT', at=[x, -2.5, 5.8], aim=[x, 0.6, FLOOR_Z + 1.0], energy=750 * light_scale, color=p['light'], size=2.2),
            dict(type='AREA', at=[x - 4.0, -4.0, 2.5], aim=[x, 1.5, 0.0], energy=150 * light_scale, color='#8CB4E8', size=4.0),
        ]

    elif set_name == 'street':
        # Modeled on Channel 1 `moon-follow`: real multi-plane 3D street depth!
        # Near sidewalk (y=-12..+2.5), road (y=+2.5..+9.5), far sidewalk (y=+9.5..+15.5),
        # distant city rows (y=22, 30), panoramic sky (y=44) so 20m+ skyscrapers tower cleanly!
        is_day = (time_of_day == 'day')
        p_use = dict(p)
        if is_day:
            p_use.update(sky_top='#4E97CC', sky_bot='#F6EAD2', wall='#DFD5C0', wall2='#C9BDA6',
                         hill1='#A8B4BD', hill2='#8796A3', floor='#6E6A63', world='#A8CBE0', light='#FFF7E2')
        sky_p = _cached_piece(cache_dir, f'{tag}_sky_v2', lambda: _draw_sky(p_use, stars=0 if is_day else 140))
        b1_p = _cached_piece(cache_dir, f'{tag}_b1_v2', lambda: _draw_building_row(p_use, seed=4))
        b2_p = _cached_piece(cache_dir, f'{tag}_b2_v2', lambda: _draw_building_row(p_use, seed=9))
        walk_p = _cached_piece(cache_dir, f'{tag}_walk_v2', lambda: _draw_sidewalk(p_use, is_day=is_day))
        road_p = _cached_piece(cache_dir, f'{tag}_road_v2', lambda: _draw_asphalt_road(p_use, is_day=is_day))
        cards += [
            # Deep panoramic sky wall (huge so tilting up at 22m+ skyscrapers never runs out of sky)
            dict(png=sky_p, w=140.0, h=80.0, x=x, y=44.0, z=FLOOR_Z - 4.0, emit=0.82 if is_day else 0.45, bump=0.01, shadow=False),
            # Distant background city skyline layers (behind the hero across-the-street plane y=11..15)
            dict(png=b2_p, w=95.0, h=22.0, x=x - 2.0, y=30.0, z=FLOOR_Z, bump=0.04, shadow=False),
            dict(png=b1_p, w=80.0, h=15.0, x=x + 1.5, y=22.0, z=FLOOR_Z, bump=0.05),
            # Ground planes: near sidewalk (y=-12..+2.5), dashed road (y=+2.5..+9.5), far sidewalk (y=+9.5..+18)
            dict(png=walk_p, w=110.0, h=14.5, x=x, y=-12.0, z=FLOOR_Z, tilt=-90, bump=0.05),
            dict(png=road_p, w=110.0, h=7.0, x=x, y=2.5, z=FLOOR_Z + 0.01, tilt=-90, bump=0.06),
            dict(png=walk_p, w=110.0, h=14.0, x=x, y=9.5, z=FLOOR_Z, tilt=-90, bump=0.04),
        ]
        # Real 3D Blender miniature street geometry (raised 3D kerbs, 3D extruded buildings, lampposts, trees & drifting clouds!)
        meshes = [
            # Raised near sidewalk + crisp beveled kerb lip along y=2.45
            dict(kind='box', x=x, y=-4.8, z=FLOOR_Z - 0.14, w=110.0, d=14.4, h=0.18, color='#CEC6B4' if is_day else '#525874', bevel=0.03),
            dict(kind='box', x=x, y=2.45, z=FLOOR_Z - 0.10, w=110.0, d=0.28, h=0.16, color='#E4DDD0' if is_day else '#727A9A', bevel=0.025),
            # Raised far sidewalk + far kerb along y=9.55
            dict(kind='box', x=x, y=13.8, z=FLOOR_Z - 0.14, w=110.0, d=8.4, h=0.18, color='#CEC6B4' if is_day else '#525874', bevel=0.03),
            dict(kind='box', x=x, y=9.55, z=FLOOR_Z - 0.10, w=110.0, d=0.28, h=0.16, color='#E4DDD0' if is_day else '#727A9A', bevel=0.025),
            # Real 3D miniature paper buildings flanking both sides of the hero street slot (casts real 3D shadows!)
            dict(kind='building', x=x - 16.5, y=15.0, z=FLOOR_Z, w=5.6, d=4.8, h=9.5,  color='#D9CBB4' if is_day else '#313B5C', roof_color='#6E584D', window_emit=0.18 if is_day else 1.4),
            dict(kind='building', x=x - 10.2, y=16.0, z=FLOOR_Z, w=5.2, d=4.6, h=11.5, color='#C6B79E' if is_day else '#262F4D', roof_color='#5A4C46', window_emit=0.18 if is_day else 1.4),
            dict(kind='building', x=x - 4.6,  y=15.2, z=FLOOR_Z, w=4.6, d=4.4, h=8.2,  color='#DDD2BD' if is_day else '#374266', roof_color='#7C5A4A', window_emit=0.18 if is_day else 1.4),
            dict(kind='building', x=x + 8.6,  y=15.2, z=FLOOR_Z, w=5.0, d=4.6, h=10.2, color='#CFC1AA' if is_day else '#2E3756', roof_color='#63534A', window_emit=0.18 if is_day else 1.4),
            dict(kind='building', x=x + 14.4, y=16.2, z=FLOOR_Z, w=5.4, d=4.8, h=8.6,  color='#DED3BF' if is_day else '#394469', roof_color='#74584C', window_emit=0.18 if is_day else 1.4),
            # 3D street lampposts lining the near kerb (authentic foreground depth & shadows)
            dict(kind='lamp', x=x - 6.8, y=2.15, z=FLOOR_Z, h=4.4, emit=0.6 if is_day else 2.4),
            dict(kind='lamp', x=x + 5.8, y=2.15, z=FLOOR_Z, h=4.4, emit=0.6 if is_day else 2.4),
            dict(kind='lamp', x=x + 12.2, y=2.15, z=FLOOR_Z, h=4.4, emit=0.6 if is_day else 2.4),
            # 3D layered paper-cut street trees (far sidewalk & foreground wing)
            dict(kind='tree', x=x - 13.4, y=10.6, z=FLOOR_Z, h=4.8, color='#5B8C5A' if is_day else '#28473F'),
            dict(kind='tree', x=x + 11.4, y=10.6, z=FLOOR_Z, h=4.6, color='#669862' if is_day else '#2E5248'),
        ]
        if is_day:
            meshes += [
                # Drifting 3D matte cardstock clouds across the bright sky (environmental animation!)
                dict(kind='cloud', x=x - 10.0, y=30.0, z=15.0, scale=1.7, drift_x=0.35),
                dict(kind='cloud', x=x + 4.0,  y=34.0, z=18.5, scale=2.1, drift_x=0.25),
                dict(kind='cloud', x=x + 18.0, y=32.0, z=14.0, scale=1.6, drift_x=0.30),
            ]
        lights += [
            dict(type='AREA', at=[x + 4.0, -6.0, 14.0], aim=[x, 8.0, 2.0], energy=(2400 if is_day else 900) * light_scale, color=p_use['light'], size=14.0),
            dict(type='AREA', at=[x - 8.0, -4.0, 6.0], aim=[x, 4.0, 0.5], energy=(900 if is_day else 380) * light_scale, color='#FFFFFF' if is_day else p['accent'], size=9.0),
        ]
        return dict(cards=cards, lights=lights, meshes=meshes, world=p_use['world'], world_strength=1.15 if is_day else 0.65)

    elif set_name == 'hills':
        sky_p = _cached_piece(cache_dir, f'{tag}_sky', lambda: _draw_sky(p, stars=80 if time_of_day == 'night' else 0))
        h3_p = _cached_piece(cache_dir, f'{tag}_h3', lambda: _draw_hill_ridge(p['hill3'], amp=140, phase=0.4, trees=4, seed=1))
        h2_p = _cached_piece(cache_dir, f'{tag}_h2', lambda: _draw_hill_ridge(p['hill2'], amp=115, phase=1.7, trees=8, seed=2))
        h1_p = _cached_piece(cache_dir, f'{tag}_h1', lambda: _draw_hill_ridge(p['hill1'], amp=85, phase=3.0, trees=10, seed=3))
        cards += [
            dict(png=sky_p, w=24.0, h=15.0, x=x, y=11.0, z=FLOOR_Z - 1.0, emit=0.45, bump=0.02, shadow=False),
            dict(png=h3_p, w=20.0, h=7.5, x=x, y=8.5, z=FLOOR_Z - 0.5, bump=0.05),
            dict(png=h2_p, w=18.0, h=6.5, x=x, y=5.5, z=FLOOR_Z - 0.3, bump=0.06),
            dict(png=h1_p, w=16.0, h=5.5, x=x, y=2.8, z=FLOOR_Z - 0.2, bump=0.06),
        ]
        lights += [
            dict(type='AREA', at=[x + 2.0, -4.0, 5.2], aim=[x, 2.0, 0.0], energy=460 * light_scale, color=p['light'], size=6.0),
        ]

    elif set_name == 'cosmos':
        sky_p = _cached_piece(cache_dir, f'{tag}_cosmos', lambda: _draw_sky(p, stars=160, seed=19))
        orb_p = _cached_piece(cache_dir, f'{tag}_orbit', lambda: _draw_orbit_ring(p))
        cards += [
            dict(png=sky_p, w=24.0, h=16.0, x=x, y=10.5, z=FLOOR_Z - 2.0, emit=0.55, bump=0.01, shadow=False),
            dict(png=orb_p, w=7.2, h=7.2, x=x, y=4.2, z=-1.8, emit=0.35, bump=0.03, sway=0.6, shadow=False),
        ]
        lights += [
            dict(type='AREA', at=[x, -4.0, 3.0], aim=[x, 1.0, 0.5], energy=380 * light_scale, color=p['light'], size=5.0),
        ]

    else:
        # `stage` / `gallery` theatrical paper-cut proscenium
        wall_p = _cached_piece(cache_dir, f'{tag}_wall', lambda: _draw_wall(p, striped=True))
        flr_p = _cached_piece(cache_dir, f'{tag}_floor', lambda: _draw_floor(p))
        arch_p = _cached_piece(cache_dir, f'{tag}_arch', lambda: _draw_proscenium(p))
        cards += [
            dict(png=wall_p, w=15.0, h=11.5, x=x, y=5.2, z=FLOOR_Z - 0.5, bump=0.06),
            dict(png=flr_p, w=15.0, h=13.0, x=x, y=-4.5, z=FLOOR_Z, tilt=-90, bump=0.07),
            dict(png=arch_p, w=11.5, h=8.8, x=x, y=-2.0, z=FLOOR_Z - 0.3, bump=0.05, shadow=False),
        ]
        lights += [
            dict(type='SPOT', at=[x, -3.2, 5.2], aim=[x, 0.8, 0.0], energy=680 * light_scale, color=p['light'], size=2.6),
            dict(type='AREA', at=[x - 3.5, -2.5, 2.0], aim=[x, 2.0, 0.0], energy=160 * light_scale, color=p['accent'], size=3.5),
        ]

    return dict(cards=cards, lights=lights, world=p['world'], world_strength=0.65)
