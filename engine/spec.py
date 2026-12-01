"""Declarative episode.yaml loader, voice time-ref resolver, script markup parser, and scene builder."""
import copy
import json
import math
import os
import re
from functools import lru_cache

import yaml
from PIL import Image

from . import ASSETS_DIR, ROOT, load_channel
from . import captions as CAP
from . import paper as P
from . import warp as WP

_REF = re.compile(r'^\s*(start|end|\d+\$?|\d+:[^#+\-]+(?:#\d+)?)\s*([+-]\s*\d*\.?\d+)?\s*$')
_MARK = re.compile(r'\[([!*~^]?)([^\]=]+?)(?:=([^\]]+))?\]')
MARK_KIND = {'': 'tag', '!': 'banner', '*': 'stamp', '~': 'sfx_word', '^': 'badge'}


def deep_merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def read_yaml(path):
    with open(path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f) or {}
    base = {}
    for inc in cfg.pop('include', None) or []:
        for d in (os.path.dirname(os.path.abspath(path)), os.path.join(ASSETS_DIR, 'cast'), ROOT):
            p = os.path.join(d, inc)
            if os.path.exists(p):
                base = deep_merge(base, read_yaml(p))
                break
        else:
            raise FileNotFoundError(f'include {inc!r} not found')
    return deep_merge(base, cfg)


def _tok(w):
    return re.sub(r'^[^\w]+', '', w.lower())


def _first_word(spoken):
    toks = spoken.split()
    m = re.match(r'\w+', _tok(toks[0])) if toks else None
    return m.group(0) if m else ''


def parse_marks(text):
    """Strip inline markup ([tag], [!banner], [*stamp], [~sfx], [^badge], [spoken=SHOWN]) for TTS."""
    marks, out, pos = [], [], 0
    for m in _MARK.finditer(text):
        out.append(text[pos:m.start()])
        before = ''.join(out)
        spoken = m.group(2)
        first = _first_word(spoken)
        nth = sum(1 for w in before.split() if _tok(w).startswith(first)) if first else 0
        show = (m.group(3) or spoken).strip().upper().rstrip('.,;:')
        marks.append(dict(kind=MARK_KIND[m.group(1)], show=show, word=first, nth=nth))
        out.append(spoken)
        pos = m.end()
    out.append(text[pos:])
    return ''.join(out), marks


# Leading plain-language delivery note, e.g. "[calm, curious, slightly slower] So here's the thing."
# (Master Blueprint Stage 1). It is NEVER spoken or captioned: it becomes the line's `delivery` (VoiceStudio
# instruct) and carries forward to following lines until the next note or an explicit per-line `delivery:`.
_DELIVERY_WORDS = (
    'calm', 'curious', 'slow', 'slower', 'fast', 'quick', 'quicker', 'soft', 'warm', 'dry', 'deadpan', 'whisper',
    'excited', 'surprised', 'shocked', 'playful', 'serious', 'suspense', 'lower', 'leaned', 'tense', 'urgent',
    'amused', 'sarcastic', 'awe', 'wonder', 'gentle', 'confident', 'energetic', 'punchy', 'measured', 'pause',
    'understated', 'teasing', 'grim', 'hushed', 'bright', 'mock', 'flat', 'beat', 'tone', 'delivery',
)
_LEAD_NOTE = re.compile(r'^\s*\[([^\[\]=!*~^][^\[\]=]*)\]\s*')


def split_delivery(raw):
    """Return (delivery_note or '', text_without_note)."""
    m = _LEAD_NOTE.match(raw or '')
    if not m:
        return '', raw
    note = m.group(1).strip()
    rest = raw[m.end():]
    words = re.findall(r'[a-z]+', note.lower())
    if rest.strip() and (',' in note or any(w in _DELIVERY_WORDS for w in words)):
        return note, rest
    return '', raw


def lines_text(cfg):
    out = []
    for ln in cfg.get('lines') or []:
        raw = ln if isinstance(ln, str) else ln['text']
        _, raw = split_delivery(raw)
        clean, _ = parse_marks(raw)
        out.append(clean)
    return out


def voice_args(cfg):
    ch_v = load_channel().get('voice') or {}
    v = dict(ch_v)
    v.update(cfg.get('voice') or {})
    gaps, opts = {}, {}
    carry_note = ''
    for i, ln in enumerate(cfg.get('lines') or [], 1):
        note, _ = split_delivery(ln if isinstance(ln, str) else ln.get('text', ''))
        if note:
            carry_note = note
        has_own = isinstance(ln, dict) and (ln.get('delivery') or ln.get('instruct'))
        if carry_note and not has_own:
            opts.setdefault(i, {})['delivery'] = carry_note
        if isinstance(ln, dict):
            if 'gap' in ln:
                gaps[i] = float(ln['gap'])
            o = {
                k: ln[k]
                for k in (
                    'voice', 'rate', 'pitch', 'instruct', 'delivery', 'speak',
                    'speed', 'seed', 'engine_id', 'chunk_pause', 'chunks', 'provider', 'emotion_tags',
                )
                if k in ln
            }
            if o:
                opts.setdefault(i, {}).update(o)
    pronunciations = dict(v.get('pronunciations') or {})
    pronunciations.update(cfg.get('pronunciations') or {})
    return dict(
        provider=v.get('provider', 'edge'),
        voice=v.get('name', 'en-US-BrianNeural'),
        rate=v.get('rate', '+4%'),
        pitch=v.get('pitch', '+0Hz'),
        instruct=v.get('instruct', ''),
        speed=v.get('speed'),
        seed=v.get('seed'),
        engine_id=v.get('engine_id'),
        ref_f0=v.get('ref_f0'),
        gap=float(v.get('gap', 0.14)),
        lead=float(v.get('lead', 0.15)),
        tail=float(v.get('tail', 0.15)),
        chunk_pause=float(v.get('chunk_pause', 0.22)),
        gaps=gaps,
        opts=opts,
        pronunciations=pronunciations,
    )


def resolve_global_ref(ref, timings, scene_start=0.0, scene_end=None):
    """Resolve a time ref into global timeline seconds."""
    if isinstance(ref, (int, float)):
        return scene_start + float(ref)
    s = str(ref).strip()
    m = _REF.match(s)
    if not m:
        raise ValueError(f'Invalid time ref: {ref!r}')
    head, off_s = m.group(1), m.group(2)
    off = float(off_s.replace(' ', '')) if off_s else 0.0
    L = {ln['i']: ln for ln in timings['lines']}
    if head == 'start':
        base = scene_start
    elif head == 'end':
        base = scene_end if scene_end is not None else timings['total']
    elif head.endswith('$'):
        n = int(head[:-1])
        base = L[n]['end']
    elif ':' in head:
        n_s, w_s = head.split(':', 1)
        nth = 0
        if '#' in w_s:
            w_s, nth_s = w_s.split('#', 1)
            nth = max(0, int(nth_s) - 1)
        ln = L[int(n_s)]
        target = w_s.lower().strip()
        hits = []  # (start_time) of every match; dash-joined tokens like "harmless—right?" count as two words
        for w in ln['words']:
            parts = [x for x in re.split(r'[\u2014\u2013/-]+', w['w']) if x]
            total = max(1, sum(len(x) for x in parts))
            done = 0
            for x in parts:
                if _tok(x).startswith(target):
                    frac = done / total
                    hits.append(w['start'] + (w['end'] - w['start']) * frac)
                done += len(x)
        if not hits:
            print(f'[spec] WARN time-ref {ref!r}: word {target!r} not found in line {n_s}; using line start')
        base = hits[min(nth, len(hits) - 1)] if hits else ln['start']
    else:
        base = L[int(head)]['start']
    return base + off


def resolve_local_ref(ref, timings, scene_start, scene_end):
    return resolve_global_ref(ref, timings, scene_start, scene_end) - scene_start


@lru_cache(maxsize=256)
def _load_rgba(path):
    return Image.open(path).convert('RGBA')


@lru_cache(maxsize=64)
def _load_rgb(path):
    return Image.open(path).convert('RGB')


def resolve_asset(rel, ep_dir):
    if not rel:
        return None
    if os.path.isabs(rel) and os.path.exists(rel):
        return rel
    for base in (ep_dir, os.path.join(ep_dir, 'art'), ASSETS_DIR, ROOT):
        p = os.path.join(base, rel)
        if os.path.exists(p):
            return p
    return os.path.join(ep_dir, rel)


def _load_blender_frame(ep_dir, shot_name, t_sec, fallback_fps=15):
    """Load the nearest pre-rendered Blender frame from episodes/<slug>/bgr/<shot_name>/."""
    shot_dir = os.path.join(ep_dir, 'bgr', shot_name)
    if not os.path.isdir(shot_dir):
        return None
    meta_p = os.path.join(shot_dir, 'shot.json')
    fps = fallback_fps
    t0 = 0.0
    n_frames = 0
    if os.path.exists(meta_p):
        meta = json.load(open(meta_p, encoding='utf-8'))
        fps = float(meta.get('fps', fallback_fps))
        t0 = float(meta.get('t0', 0.0))
        n_frames = int(meta.get('frames', 0))
    idx = max(1, int(math.floor(max(0.0, t_sec - t0) * fps)) + 1)
    if n_frames > 0:
        idx = min(idx, n_frames)
    fp = os.path.join(shot_dir, f'f_{idx:04d}.png')
    if os.path.exists(fp):
        return _load_rgb(fp)
    # Fallback to available frame if fewer exist (e.g., --stills preview)
    pngs = sorted(fn for fn in os.listdir(shot_dir) if fn.startswith('f_') and fn.endswith('.png'))
    if not pngs:
        return None
    pick = pngs[min(len(pngs) - 1, max(0, idx - 1))]
    return _load_rgb(os.path.join(shot_dir, pick))


def _apply_push(img, lt, dur, push=0.025, focus=(0.5, 0.45)):
    if not push or dur <= 0:
        return img
    u = P.ease_in_out(lt / max(1e-5, dur))
    sc = 1.0 + push * u
    w, h = img.size
    nw, nh = int(round(w / sc)), int(round(h / sc))
    cx, cy = int(w * focus[0]), int(h * focus[1])
    x0 = int(P.clamp(cx - nw // 2, 0, w - nw))
    y0 = int(P.clamp(cy - nh // 2, 0, h - nh))
    return img.crop((x0, y0, x0 + nw, y0 + nh)).resize((w, h), Image.LANCZOS)


def _mark_events(cfg, line_nums):
    evs = []
    for n in line_nums:
        ln = cfg['lines'][n - 1]
        raw = ln if isinstance(ln, str) else ln['text']
        _, raw = split_delivery(raw)
        _, marks = parse_marks(raw)
        for mk in marks:
            ref = f"{n}:{mk['word']}" + (f"#{mk['nth'] + 1}" if mk['nth'] else '') + '-0.05'
            ev = {mk['kind']: mk['show'], 'at': ref}
            if mk['kind'] in ('banner', 'stamp'):
                ev['big'] = True
            evs.append(ev)
    return evs


def build_episode(yaml_path, format_override=None):
    """Build a render.Episode object from episode.yaml + voice/timings.json."""
    from .render import Episode, Scene

    yaml_path = os.path.abspath(yaml_path)
    ep_dir = os.path.dirname(yaml_path)
    cfg = read_yaml(yaml_path)
    ch = load_channel()

    fmt_name = format_override or cfg.get('format', 'short')
    fcfg = dict((ch.get('formats') or {}).get(fmt_name, {}))
    W = int(cfg.get('width', fcfg.get('width', 1080 if fmt_name == 'short' else 1920)))
    H = int(cfg.get('height', fcfg.get('height', 1920 if fmt_name == 'short' else 1080)))
    fps = int(cfg.get('fps', fcfg.get('fps', 30)))
    unit = float(cfg.get('unit', fcfg.get('unit', 1.5)))
    loop = bool(cfg.get('loop', fcfg.get('loop', fmt_name == 'short')))

    timings_p = os.path.join(ep_dir, 'voice', 'timings.json')
    if not os.path.exists(timings_p):
        raise FileNotFoundError(f'Missing {timings_p}. Run `voice` first.')
    with open(timings_p, encoding='utf-8') as f:
        timings = json.load(f)

    cap_style = CAP.resolve_style(fmt_name, cfg.get('captions'))
    captions_on = cfg.get('captions') is not False
    default_push = float(cfg.get('push', 0.02))
    cast_map = cfg.get('cast') or {}
    images_map = cfg.get('images') or {}

    raw_scenes = cfg.get('scenes') or []
    scenes = []

    def make_draw(sc_cfg, sc_idx, all_scenes_cfg):
        bg_cfg = sc_cfg.get('bg', 'midnight')
        evs_raw = list(sc_cfg.get('events') or [])
        if sc_cfg.get('marks', True):
            evs_raw = _mark_events(cfg, sc_cfg.get('lines') or []) + evs_raw
        actors_raw = sc_cfg.get('actors') or []
        props_raw = sc_cfg.get('props') or []
        push_amt = float(sc_cfg.get('push', default_push))
        is_loop = bool(sc_cfg.get('loop'))

        def draw(fr, lt, cx):
            t_global = cx.t
            dur = cx.dur
            # Loop scene redraws scene 0 on clock T = lt - dur + 1/fps so last frame == frame 0
            if is_loop and sc_idx > 0:
                T = lt - dur + 1.0 / fps
                first_sc = all_scenes_cfg[0]
                first_bg = first_sc.get('bg', bg_cfg)
                _draw_bg(fr, first_bg, max(0.0, T), dur, 0.0, ep_dir, max(0.0, T))
            else:
                _draw_bg(fr, bg_cfg, lt, dur, push_amt, ep_dir, t_global)

            # 2D Cutout Actors & Props (in front of Blender 3D / 2.5D background)
            for item in list(props_raw) + list(actors_raw):
                _draw_item(fr, item, lt, cx, timings, ep_dir, cast_map, images_map)

            # On-screen paper events (banners, stamps, tags, badges, sfx words)
            tag_idx = 0
            for ev in evs_raw:
                t_at = resolve_local_ref(ev.get('at', 0.0), timings, cx.sc.start, cx.sc.end)
                t_out = resolve_local_ref(ev['out'], timings, cx.sc.start, cx.sc.end) if 'out' in ev else (dur - 0.35 if is_loop else dur + 1.0)
                if lt < t_at or lt > t_out:
                    continue
                sc_pop = P.pop(lt, t_at, 0.28)
                fade = 1.0 - P.prog(lt, t_out - 0.2, t_out) if lt > t_out - 0.2 else 1.0
                alpha = P.clamp(fade)
                # Respect Universal Vertical Safe Zone (x ~ 45% center, y inside 18%..55%)
                is_vert = fr.PH > fr.PW
                def_x = fr.W * (0.45 if is_vert else 0.50)
                x = float(ev.get('x', def_x))
                if 'banner' in ev:
                    y = float(ev.get('y', fr.H * (0.21 if is_vert else 0.16)))
                    fr.banner(x, y, ev['banner'], color=ev.get('color', 'amber'),
                              text_color=ev.get('text_color', 'ink'), scale=sc_pop, alpha=alpha)
                elif 'stamp' in ev:
                    y = float(ev.get('y', fr.H * (0.27 if is_vert else 0.22)))
                    fr.stamp(x, y, ev['stamp'], color=ev.get('color', 'crimson'), scale=sc_pop, alpha=alpha)
                elif 'tag' in ev:
                    y = float(ev.get('y', fr.H * (0.31 if is_vert else 0.24) + tag_idx * 58))
                    tag_idx += 1
                    fr.tag(x, y, ev['tag'], bg=ev.get('color', 'paper'), scale=sc_pop, alpha=alpha)
                elif 'badge' in ev:
                    y = float(ev.get('y', fr.H * (0.17 if is_vert else 0.12)))
                    fr.badge(x, y, ev['badge'], color=ev.get('color', 'sage'), scale=sc_pop, alpha=alpha)
                elif 'sfx_word' in ev:
                    y = float(ev.get('y', fr.H * 0.36))
                    fr.sfx_word(x, y, ev['sfx_word'], color=ev.get('color', 'amber'), scale=sc_pop, alpha=alpha)

        return draw

    for idx, sc_cfg in enumerate(raw_scenes):
        scenes.append(Scene(
            name=sc_cfg['name'],
            lines=sc_cfg['lines'],
            draw=make_draw(sc_cfg, idx, raw_scenes),
            busy=float(sc_cfg.get('busy', 0.55)),
            bg=sc_cfg.get('fallback', 'midnight') if isinstance(sc_cfg.get('bg'), dict) else sc_cfg.get('bg', 'midnight'),
            transition=sc_cfg.get('transition', ''),
            tdur=float(sc_cfg.get('tdur', 0.35)),
            spec=sc_cfg,
        ))

    return Episode(
        W=W,
        H=H,
        fps=fps,
        timings=timings,
        scenes=scenes,
        ep_dir=ep_dir,
        cfg=cfg,
        fmt=fmt_name,
        loop=loop,
        captions=captions_on,
        caption_style=cap_style,
        unit=unit,
    )


def _draw_bg(fr, bg_cfg, lt, dur, push_amt, ep_dir, t_global):
    if isinstance(bg_cfg, str):
        # Solid palette color already filled in Frame.__init__
        return
    kind = bg_cfg.get('kind', 'color')
    if kind == 'blender':
        shot = bg_cfg.get('shot', 'world')
        clock = bg_cfg.get('clock', 'shot')
        t_pick = t_global if clock == 'reel' else lt
        im = _load_blender_frame(ep_dir, shot, t_pick, fallback_fps=int(bg_cfg.get('fps', 15)))
        if im is not None:
            if push_amt:
                im = _apply_push(im, lt, dur, push=push_amt)
            fr.paste_bg(im)
    elif kind == 'picture':
        p = resolve_asset(bg_cfg.get('path'), ep_dir)
        if p and os.path.exists(p):
            im = _load_rgb(p)
            if bg_cfg.get('flip'):
                im = im.transpose(Image.FLIP_LEFT_RIGHT)
            im = _apply_push(im, lt, dur, push=float(bg_cfg.get('zoom', 0.06)))
            fr.paste_bg(im)


def _draw_item(fr, item, lt, cx, timings, ep_dir, cast_map, images_map):
    t_at = resolve_local_ref(item.get('at', 0.0), timings, cx.sc.start, cx.sc.end)
    t_out = resolve_local_ref(item['out'], timings, cx.sc.start, cx.sc.end) if 'out' in item else cx.dur + 1.0
    if lt < t_at or lt > t_out:
        return
    # Resolve PNG path from `who` (cast) or `img` (images map or path)
    png_path = None
    label = item.get('who') or item.get('img') or 'prop'
    if 'who' in item:
        c = cast_map.get(item['who']) or {}
        pose = item.get('pose', c.get('default', 'idle'))
        if 'swap' in item:
            sw = item['swap']
            if lt >= resolve_local_ref(sw['at'], timings, cx.sc.start, cx.sc.end):
                pose = sw['pose']
        rel = (c.get('poses') or {}).get(pose) or c.get('path')
        png_path = resolve_asset(rel, ep_dir)
    elif 'img' in item:
        rel = images_map.get(item['img'], item['img'])
        png_path = resolve_asset(rel, ep_dir)
    if not png_path or not os.path.exists(png_path):
        return
    im = _load_rgba(png_path)
    if item.get('bend') or item.get('pump'):
        im = WP.apply_warp(im, lt, bend=item.get('bend'), pump=item.get('pump'))

    sc_pop = P.pop(lt, t_at, float(item.get('pop_dur', 0.30))) if item.get('pop', True) else 1.0
    x = float(item.get('x', fr.W * 0.45))
    y = float(item.get('y', fr.H * 0.62))
    if 'move' in item:
        mv = item['move']
        t0 = resolve_local_ref(mv.get('at', t_at), timings, cx.sc.start, cx.sc.end)
        t1 = resolve_local_ref(mv.get('to_at', t0 + float(mv.get('dur', 1.0))), timings, cx.sc.start, cx.sc.end)
        u = P.ease_in_out(P.prog(lt, t0, t1))
        x = P.lerp(mv['from'][0], mv['to'][0], u)
        y = P.lerp(mv['from'][1], mv['to'][1], u)
    wob = P.wobble(lt, float(item.get('wobble', 1.2)), speed=2.0, seed=hash(label) & 0xFF)
    h = float(item.get('h', 340)) * max(0.01, sc_pop)
    fr.paste_cutout(
        im, x, y, h=h,
        anchor=item.get('anchor', 'bottom'),
        flip=bool(item.get('flip', False)),
        rot=float(item.get('rot', 0.0)) + wob,
        alpha=float(item.get('alpha', 1.0)),
        rim=int(item.get('rim', 3)),
        shadow=int(item.get('shadow', 6)),
        track_kind='actor' if 'who' in item else 'prop',
        track_label=label,
    )


def auto_cues(episode):
    """Build stereo SFX cues [(time_s, sfx_name, gain_db, pan, kwargs)] from episode.yaml + script marks."""
    cues = []
    timings = episode.timings
    cfg = episode.cfg
    for idx, sc in enumerate(episode.scenes):
        sc_cfg = sc.spec or {}
        if idx > 0 and sc_cfg.get('auto_sfx', True):
            cues.append((sc.start, f'transition:{idx}', -23.0, 0.0, {}))
        evs = list(sc_cfg.get('events') or [])
        if sc_cfg.get('marks', True):
            evs = _mark_events(cfg, sc.lines) + evs
        for ev in evs:
            if not sc_cfg.get('auto_sfx', True):
                continue
            tg = resolve_global_ref(ev.get('at', 0.0), timings, sc.start, sc.end)
            # Stereo pan mapped from design X coordinate (-0.6..+0.6)
            x_frac = float(ev.get('x', episode.W / episode.unit * 0.5)) / (episode.W / episode.unit)
            pan = P.clamp((x_frac - 0.5) * 1.1, -0.65, 0.65)
            if ev.get('big') or 'banner' in ev or 'stamp' in ev:
                cues.append((tg, 'riser', -16.0, pan * 0.5, {}))
                cues.append((tg, 'impact' if 'stamp' in ev else 'reveal', -10.0, pan, {}))
            elif 'tag' in ev or 'badge' in ev:
                cues.append((tg, 'paper', -16.0, pan, {}))
        for snd in sc_cfg.get('sounds') or []:
            tg = resolve_global_ref(snd.get('at', 0.0), timings, sc.start, sc.end)
            pan = float(snd.get('pan', 0.0))
            gain = float(snd.get('gain', -14.0))
            kw = {k: v for k, v in snd.items() if k not in ('at', 'name', 'gain', 'pan', 'repeat', 'every')}
            rep = int(snd.get('repeat', 1))
            every = float(snd.get('every', 0.4))
            for r in range(rep):
                cues.append((tg + r * every, snd['name'], gain, pan, kw))
    return cues
