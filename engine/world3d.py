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


def _make_tag_png(text, cache_dir):
    """Draw a crisp Channel 1-style floating paper-cut 3D tag card ('• LABEL') with subtle shadow."""
    os.makedirs(cache_dir, exist_ok=True)
    import hashlib
    key = hashlib.md5(text.encode('utf-8')).hexdigest()[:10]
    out_p = os.path.join(cache_dir, f'tag_{key}.png')
    if os.path.exists(out_p):
        return out_p
    fnt = P.font('title', 52)
    label = f'• {text.upper()}' if not text.startswith('•') else text.upper()
    tmp = Image.new('RGBA', (10, 10), (0, 0, 0, 0))
    d0 = ImageDraw.Draw(tmp)
    bb = d0.textbbox((0, 0), label, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 34, 20
    W, H = tw + pad_x * 2 + 12, th + pad_y * 2 + 12
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, W - 2, H - 2), radius=18, fill=(20, 24, 38, 170))
    d.rounded_rectangle((2, 2, W - 8, H - 8), radius=18, fill=(248, 242, 224, 255), outline=(45, 42, 50, 255), width=5)
    d.text((pad_x - bb[0] + 2, pad_y - bb[1] + 2), label, font=fnt, fill=(32, 30, 40, 255))
    im.save(out_p)
    return out_p


def _stills_sample_frames(n_frames, dur):
    """Pick 2-3 evenly spaced key frames per shot so storyboard shows start -> action -> end (~24-36 tiles)."""
    if n_frames <= 3:
        return [max(1, n_frames // 2)]
    if dur >= 4.2:
        pts = [0.16, 0.54, 0.88]
    else:
        pts = [0.22, 0.78]
    out = []
    for p in pts:
        f = max(1, min(n_frames, int(round(p * n_frames))))
        if f not in out:
            out.append(f)
    return out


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

    # Build all stations (cards, lights, AND real 3D miniature meshes)
    all_cards, all_lights, all_meshes = [], [], []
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
        all_meshes += list(built.get('meshes') or [])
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
                    thickness=float(c.get('thickness', 0.015 if abs(float(c.get('tilt', 0.0))) < 45 else 0.0)),
                    enter=str(c.get('enter', '') or ''),
                    enter_frames=int(c.get('enter_frames', 8)),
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

        # Resolve floating 3D in-world paper tags (`tags:` — Channel 1 moon-phases / sky-blue style!)
        tag_cache = os.path.join(ep_dir, 'bgr', '_tags')
        for tg in wcfg.get('tags') or []:
            txt = str(tg.get('text') or '').strip()
            if not txt:
                continue
            show_pair = None
            if tg.get('show'):
                fa = _frame_for_ref(tg['show'][0], timings, t0, fps)
                fb = _frame_for_ref(tg['show'][1], timings, t0, fps)
                if fb < 1 or fa > n_frames:
                    continue
                show_pair = [max(1, fa), min(n_frames, fb)]
            t_png = _make_tag_png(txt, tag_cache)
            im = Image.open(t_png)
            h_m = float(tg.get('h', 0.42))
            w_m = float(tg.get('w', h_m * im.width / max(1, im.height)))
            td = dict(
                name=f"tag_{tg.get('id', txt[:12])}",
                png=t_png,
                w=w_m,
                h=h_m,
                x=float(tg.get('x', 0.0)),
                y=float(tg.get('y', 0.4)),
                z=float(tg.get('z', 1.2)),
                face=float(tg.get('face', 0.85)),
                sway=float(tg.get('sway', 0.4)),
                emit=float(tg.get('emit', 0.35)),
                bump=0.01,
                shadow=False,
                thickness=0.012,
                enter=str(tg.get('enter', 'pop') or 'pop'),
                enter_frames=int(tg.get('enter_frames', 7)),
            )
            if show_pair:
                td['show'] = show_pair
            if tg.get('move'):
                td['move'] = [[_frame_for_ref(k[0], timings, t0, fps), k[1]] for k in tg['move']]
            shot_cards.append(td)

        # Resolve custom 3D Blender meshes (`meshes:` — curved towers, 3D buildings, boxes, lampposts, clouds)
        shot_meshes = list(all_meshes)
        for m in wcfg.get('meshes') or []:
            mc = dict(m)
            if mc.get('show'):
                fa = _frame_for_ref(mc['show'][0], timings, t0, fps)
                fb = _frame_for_ref(mc['show'][1], timings, t0, fps)
                if fb < 1 or fa > n_frames:
                    continue
                mc['show'] = [max(1, fa), min(n_frames, fb)]
            shot_meshes.append(mc)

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

        # Resolve 3D tubes (supporting optional voice time-ref `show: [t0, t1]`!)
        shot_tubes = []
        for tb in wcfg.get('tubes') or []:
            tc = dict(tb)
            if tc.get('show'):
                fa = _frame_for_ref(tc['show'][0], timings, t0, fps)
                fb = _frame_for_ref(tc['show'][1], timings, t0, fps)
                if fb < 1 or fa > n_frames:
                    continue
                tc['show'] = [max(1, fa), min(n_frames, fb)]
            shot_tubes.append(tc)

        shot_spec = dict(
            cards=shot_cards,
            meshes=shot_meshes,
            lights=all_lights,
            tubes=shot_tubes,
            world=wcfg.get('world_color', world_hex),
            world_strength=float(wcfg.get('world_strength', world_strength)),
            cam=cam_cfg,
            dust=bool(wcfg.get('dust', True)),
            dust_center_x=float(cam_cfg.get('look', [0, 0, 0])[0]) if isinstance(cam_cfg.get('look'), list) else 0.0,
        )

        out_dir = os.path.join(ep_dir, 'bgr', sid)
        only_list = _stills_sample_frames(n_frames, dur) if stills else None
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
        rendered.append((sid, out_dir, t0, t1, sh.get('note', ''), only_list, fps))

    if stills and rendered:
        _build_storyboard(ep_dir, rendered, timings)
    return rendered


def _build_storyboard(ep_dir, rendered, timings):
    """Compose Channel 1-style dense multi-frame previews/storyboard.png (~24-36 tiles) for thorough inspection."""
    imgs, labels = [], []
    lines = timings.get('lines') or []
    tile_no = 0
    for item in rendered:
        sid, out_dir, t0, t1, note = item[:5]
        only_list = item[5] if len(item) > 5 else None
        shot_fps = item[6] if len(item) > 6 else 15
        if only_list:
            cand = [f'f_{int(fi):04d}.png' for fi in only_list if os.path.exists(os.path.join(out_dir, f'f_{int(fi):04d}.png'))]
        else:
            cand = sorted(fn for fn in os.listdir(out_dir) if fn.startswith('f_') and fn.endswith('.png'))
            if len(cand) > 3:
                cand = [cand[len(cand) // 6], cand[len(cand) // 2], cand[(5 * len(cand)) // 6]]
        for fn in cand:
            tile_no += 1
            try:
                fi = int(fn[2:6])
            except Exception:
                fi = 1
            t_cur = t0 + (fi - 1) / max(1, shot_fps)
            mm, ss = divmod(int(round(t_cur)), 60)
            spoken = next((ln['text'] for ln in lines if ln['start'] - 0.15 <= t_cur <= ln['end'] + 0.15), '')
            if not spoken and lines:
                spoken = min(lines, key=lambda ln: abs((ln['start'] + ln['end']) * 0.5 - t_cur))['text']
            imgs.append(os.path.join(out_dir, fn))
            labels.append((f'{tile_no} · {mm}:{ss:02d}  ({sid})', spoken, note or '3D diorama shot'))

    if not imgs:
        return None
    im0 = Image.open(imgs[0])
    tw = 300 if im0.height > im0.width else 340
    th = int(tw * im0.height / max(1, im0.width))
    cols = 5 if len(imgs) >= 15 else min(4, max(1, len(imgs)))
    cap_h = 132
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 14) + 14, rows * (th + cap_h + 14) + 14), (22, 27, 46))
    d = ImageDraw.Draw(sheet)
    f1, f2, f3 = P.font('title', 18), P.font('label', 14), P.font('label', 13)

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
        x, y = 14 + c * (tw + 14), 14 + r * (th + cap_h + 14)
        im = Image.open(p).convert('RGB').resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle((x, y + th, x + tw, y + th + cap_h), fill=(244, 236, 216))
        d.text((x + 8, y + th + 6), title, font=f1, fill=(200, 62, 59))
        yy = y + th + 30
        for ln in wrap(f'"{spoken}"', f2, tw - 16)[:3]:
            d.text((x + 8, yy), ln, font=f2, fill=(27, 26, 34))
            yy += 19
        for ln in wrap(note, f3, tw - 16)[:2]:
            d.text((x + 8, yy), ln, font=f3, fill=(40, 128, 114))
            yy += 17

    out = os.path.join(ep_dir, 'previews', 'storyboard.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print(f'storyboard: {out} ({len(imgs)} tiles)')
    return out
