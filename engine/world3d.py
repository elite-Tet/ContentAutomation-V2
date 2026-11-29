"""Declarative world.yaml compiler: maps voice time-refs -> Blender 3D shots + labelled storyboards."""
import json
import math
import os

from PIL import Image, ImageDraw

from . import blender_runner as BR
from . import paper as P
from . import sets as SETS
from . import spec as SP


def _frame_for_ref(ref, timings, shot_t0, fps):
    tg = SP.resolve_global_ref(ref, timings, scene_start=shot_t0)
    return int(round((tg - shot_t0) * fps)) + 1


def _adapt_cam_for_aspect(cam_cfg, target_fmt, base_fmt):
    """If repurposing a 16:9 shot to 9:16 (or vice versa) without explicit cam_9x16, auto-adjust lens."""
    cam = dict(cam_cfg)
    if target_fmt == base_fmt:
        return cam
    if target_fmt == 'short' and base_fmt == 'long':
        # Widen focal length slightly so vertical crop keeps the subject cleanly framed
        lens = cam.get('lens', 34)
        if isinstance(lens, list):
            cam['lens'] = [max(22, v * 0.78) for v in lens]
        else:
            cam['lens'] = max(22, float(lens) * 0.78)
    elif target_fmt == 'long' and base_fmt == 'short':
        lens = cam.get('lens', 34)
        if isinstance(lens, list):
            cam['lens'] = [v * 1.22 for v in lens]
        else:
            cam['lens'] = float(lens) * 1.22
    return cam


def render_world(yaml_path, draft=False, stills=False, force=False, format_override=None, only_shots=None):
    """Compile and render every shot declared in `world.yaml` into `episodes/<slug>/bgr/<shot_id>/`."""
    yaml_path = os.path.abspath(yaml_path)
    ep_dir = os.path.dirname(yaml_path)
    ep_cfg = SP.read_yaml(yaml_path)
    world_p = os.path.join(ep_dir, ep_cfg.get('world', 'world.yaml'))
    if not os.path.exists(world_p):
        print('world: no world.yaml found, skipping 3D render')
        return []

    wcfg = SP.read_yaml(world_p)
    timings_p = os.path.join(ep_dir, 'voice', 'timings.json')
    if not os.path.exists(timings_p):
        raise FileNotFoundError(f'Missing {timings_p}. Run `voice` before `world`.')
    timings = json.load(open(timings_p, encoding='utf-8'))

    base_fmt = ep_cfg.get('format', 'short')
    fmt = format_override or base_fmt
    W = int(ep_cfg.get('width', 1080 if fmt == 'short' else 1920))
    H = int(ep_cfg.get('height', 1920 if fmt == 'short' else 1080))
    if format_override == 'short':
        W, H = 1080, 1920
    elif format_override == 'long':
        W, H = 1920, 1080

    fps = int(wcfg.get('fps', 15))
    engine = wcfg.get('engine', 'EEVEE')
    samples = int(wcfg.get('samples', 32))
    rim_px = int(wcfg.get('paper_rim', 3))

    sets_cache = os.path.join(ep_dir, 'bgr', '_sets')
    rim_cache = os.path.join(ep_dir, 'bgr', '_rims')

    # Build all stations
    all_cards, all_lights = [], []
    world_hex = '#111626'
    world_strength = 0.7
    for idx, st in enumerate(wcfg.get('stations') or []):
        built = SETS.build_station(
            st.get('set', 'study'),
            sets_cache,
            x=float(st.get('x', idx * 14.0)),
            palette=st.get('palette', 'midnight_gold'),
            time_of_day=st.get('time_of_day', 'night'),
            light_scale=float(st.get('light_scale', 1.0)),
        )
        all_cards += built['cards']
        all_lights += built['lights']
        if idx == 0:
            world_hex = built['world']
            world_strength = built['world_strength']

    # Custom extra lights from world.yaml
    all_lights += list(wcfg.get('lights') or [])

    rendered = []
    for sh in wcfg.get('shots') or []:
        sid = sh['id']
        if only_shots and sid not in only_shots:
            continue
        during = sh.get('during')
        if during:
            t0 = SP.resolve_global_ref(during[0], timings)
            t1 = SP.resolve_global_ref(during[1], timings)
        else:
            t0, t1 = 0.0, float(timings['total'])
        dur = max(0.2, t1 - t0)
        n_frames = max(1, int(math.ceil(dur * fps)))

        # Resolve hero/prop cards (supports single `png:` OR multi-frame stop-motion `frames: [...]`)
        shot_cards = list(all_cards)
        for c in wcfg.get('cards') or []:
            raw_frames = c.get('frames')
            if raw_frames and isinstance(raw_frames, list):
                png_list = [SP.resolve_asset(p, ep_dir) for p in raw_frames]
                png_list = [p for p in png_list if p and os.path.exists(p)]
            else:
                single = SP.resolve_asset(c.get('png'), ep_dir)
                png_list = [single] if (single and os.path.exists(single)) else []
            if not png_list:
                continue

            card_rim = int(c.get('rim', rim_px))
            show_pair = None
            if c.get('show'):
                fa = _frame_for_ref(c['show'][0], timings, t0, fps)
                fb = _frame_for_ref(c['show'][1], timings, t0, fps)
                if fb < 1 or fa > n_frames:
                    continue  # Completely outside this shot — don't even spawn it!
                show_pair = [max(1, fa), min(n_frames, fb)]

            move_keys = None
            if c.get('move'):
                move_keys = [[_frame_for_ref(k[0], timings, t0, fps), k[1]] for k in c['move']]

            cycle_len = len(png_list)
            cycle_fps = float(c.get('cycle_fps', 6.0))
            for idx_fr, png in enumerate(png_list):
                png_use = BR.prepare_rim_png(png, rim_cache, rim_px=card_rim) if card_rim > 0 else png
                im = Image.open(png_use)
                h_m = float(c.get('h', 3.6))
                w_m = float(c.get('w', h_m * im.width / max(1, im.height)))
                cd = dict(
                    name=f"{c.get('id', 'card')}_f{idx_fr + 1}" if cycle_len > 1 else c.get('id', 'card'),
                    png=png_use,
                    w=w_m,
                    h=h_m,
                    x=float(c.get('x', 0.0)),
                    y=float(c.get('y', 0.8)),
                    z=float(c.get('z', SETS.FLOOR_Z)),
                    face=float(c.get('face', 0.35)),
                    sway=float(c.get('sway', 1.0)),
                    tilt=float(c.get('tilt', 0.0)),
                    yaw=float(c.get('yaw', 0.0)),
                    emit=float(c.get('emit', 0.0)),
                    bump=float(c.get('bump', 0.04)),
                    shadow=bool(c.get('shadow', True)),
                    flip_x=bool(c.get('flip_x', False)),
                    bob=float(c.get('bob', 0.0)),
                    phase=float(c.get('phase', 0.0)),
                    linear=bool(c.get('linear', False)),
                )
                if cycle_len > 1:
                    cd['cycle_len'] = cycle_len
                    cd['cycle_idx'] = idx_fr
                    cd['cycle_fps'] = cycle_fps
                if show_pair:
                    cd['show'] = show_pair
                if move_keys:
                    cd['move'] = move_keys
                shot_cards.append(cd)

        cam_key = f"cam_{'9x16' if fmt == 'short' else '16x9'}"
        if cam_key in sh:
            cam_cfg = dict(sh[cam_key])
        else:
            cam_cfg = _adapt_cam_for_aspect(sh.get('cam') or {}, fmt, base_fmt)

        # Resolve voice refs inside camera path if present
        if cam_cfg.get('path'):
            cam_cfg['path'] = [
                [_frame_for_ref(k[0], timings, t0, fps)] + list(k[1:])
                for k in cam_cfg['path']
            ]

        shot_spec = dict(
            cards=shot_cards,
            lights=all_lights,
            tubes=wcfg.get('tubes') or [],
            world=wcfg.get('world_color', world_hex),
            world_strength=float(wcfg.get('world_strength', world_strength)),
            cam=cam_cfg,
            dust=bool(wcfg.get('dust', True)),
            dust_center_x=float(cam_cfg.get('look', [0, 0, 0])[0]) if isinstance(cam_cfg.get('look'), list) else 0.0,
        )

        out_dir = os.path.join(ep_dir, 'bgr', sid)
        only_list = [max(1, n_frames // 2)] if stills else None
        BR.render_shot(
            shot_spec,
            out_dir,
            size=(W, H),
            frames=n_frames,
            fps=fps,
            engine=engine,
            samples=samples,
            draft=draft,
            only=only_list,
            force=force,
            t0=0.0,
        )
        rendered.append((sid, out_dir, t0, t1, sh.get('note', '')))

    if stills and rendered:
        _build_storyboard(ep_dir, rendered, timings)
    return rendered


def _build_storyboard(ep_dir, rendered, timings):
    """Compose previews/storyboard.png with time, spoken line, and shot description."""
    imgs, labels = [], []
    lines = timings.get('lines') or []
    for sid, out_dir, t0, t1, note in rendered:
        pngs = sorted(fn for fn in os.listdir(out_dir) if fn.startswith('f_') and fn.endswith('.png'))
        if not pngs:
            continue
        imgs.append(os.path.join(out_dir, pngs[len(pngs) // 2]))
        mid = (t0 + t1) / 2.0
        spoken = next((ln['text'] for ln in lines if ln['start'] <= mid <= ln['end']), '')
        if not spoken and lines:
            spoken = min(lines, key=lambda ln: abs(ln['start'] - t0))['text']
        labels.append((f'{sid}  ({t0:.1f}s–{t1:.1f}s)', spoken, note or '3D diorama shot'))

    if not imgs:
        return None
    im0 = Image.open(imgs[0])
    tw = 360
    th = int(tw * im0.height / max(1, im0.width))
    cols = min(4, max(1, len(imgs)))
    cap_h = 128
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 16) + 16, rows * (th + cap_h + 16) + 16), (22, 27, 46))
    d = ImageDraw.Draw(sheet)
    f1, f2, f3 = P.font('title', 19), P.font('label', 15), P.font('label', 14)

    def wrap(txt, fnt, max_w):
        out, cur = [], ''
        for wd in txt.split():
            cand = (cur + ' ' + wd).strip()
            if d.textlength(cand, font=fnt) > max_w and cur:
                out.append(cur)
                cur = wd
            else:
                cur = cand
        return out + ([cur] if cur else [])

    for i, (p, (title, spoken, note)) in enumerate(zip(imgs, labels)):
        r, c = divmod(i, cols)
        x, y = 16 + c * (tw + 16), 16 + r * (th + cap_h + 16)
        im = Image.open(p).convert('RGB').resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle((x, y + th, x + tw, y + th + cap_h), fill=(244, 236, 216))
        d.text((x + 8, y + th + 6), title, font=f1, fill=(200, 62, 59))
        yy = y + th + 32
        for ln in wrap(f'"{spoken}"', f2, tw - 16)[:3]:
            d.text((x + 8, yy), ln, font=f2, fill=(27, 26, 34))
            yy += 20
        for ln in wrap(note, f3, tw - 16)[:2]:
            d.text((x + 8, yy), ln, font=f3, fill=(61, 122, 110))
            yy += 18

    out = os.path.join(ep_dir, 'previews', 'storyboard.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print(f'storyboard: {out}')
    return out
