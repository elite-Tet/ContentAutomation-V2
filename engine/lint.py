"""Pre-flight YAML linter for episode.yaml & world.yaml (catches errors before spending render time)."""
import difflib
import os
import re

from . import spec

TOP_KEYS = {
    'title', 'format', 'width', 'height', 'fps', 'unit', 'loop', 'push',
    'voice', 'pronunciations', 'captions', 'music', 'cast', 'images', 'lines', 'scenes', 'clips', 'world',
}
SCENE_KEYS = {
    'name', 'lines', 'bg', 'fallback', 'push', 'busy', 'transition', 'tdur',
    'actors', 'props', 'events', 'sounds', 'marks', 'auto_sfx', 'loop', 'music_mood',
}


def _check_ref(ref, line_texts):
    """Validate a voice time-ref ("3", "3$", "3:word#2+0.2", "start", "end") WITHOUT needing voice timings.
    Returns an error string or ''. A bad ref used to fail silently at render time and hide characters."""
    if isinstance(ref, (int, float)):
        return ''
    r = str(ref).strip()
    m = spec._REF.match(r)
    if not m:
        return f'bad time-ref {r!r} (use "3", "3$", "3:word", "start", "end", optional +/-sec)'
    body = m.group(1)
    if body in ('start', 'end'):
        return ''
    n = int(re.match(r'\d+', body).group(0))
    if not 1 <= n <= len(line_texts):
        return f'time-ref {r!r} points at line {n}, but there are {len(line_texts)} lines'
    if ':' in body:
        word = body.split(':', 1)[1].split('#')[0].strip().lower()
        toks = [re.sub(r'[^a-z0-9]', '', t.lower()) for t in re.split(r'[\s\u2014\u2013/-]+', line_texts[n - 1]) if t]
        key = re.sub(r'[^a-z0-9]', '', word)
        if key and not any(t.startswith(key) for t in toks):
            return f'time-ref {r!r}: word {word!r} is not in line {n} ("{line_texts[n - 1][:60]}")'
    return ''


def lint_episode(yaml_path):
    errors, warnings = [], []
    yaml_path = os.path.abspath(yaml_path)
    ep_dir = os.path.dirname(yaml_path)
    try:
        cfg = spec.read_yaml(yaml_path)
    except Exception as e:
        return [f'YAML parse error: {e}'], []

    for k in cfg:
        if k not in TOP_KEYS:
            hint = difflib.get_close_matches(k, TOP_KEYS, n=1)
            msg = f'Unknown top-level key {k!r}' + (f' (did you mean {hint[0]!r}?)' if hint else '')
            warnings.append(msg)

    lines = cfg.get('lines') or []
    if not lines:
        errors.append('No `lines` defined in episode.yaml.')

    scenes = cfg.get('scenes') or []
    if not scenes:
        errors.append('No `scenes` defined in episode.yaml.')

    covered = set()
    for i, sc in enumerate(scenes, 1):
        name = sc.get('name', f'scene_{i}')
        for k in sc:
            if k not in SCENE_KEYS:
                hint = difflib.get_close_matches(k, SCENE_KEYS, n=1)
                warnings.append(f'Scene {name}: unknown key {k!r}' + (f' (did you mean {hint[0]!r}?)' if hint else ''))
        sc_lines = sc.get('lines') or []
        if not sc_lines:
            errors.append(f'Scene {name}: missing `lines`.')
        for n in sc_lines:
            if not (1 <= n <= len(lines)):
                errors.append(f'Scene {name}: line {n} out of range (1..{len(lines)}).')
            covered.add(n)

        # Check asset existence for 2D props/actors
        for item in (sc.get('props') or []) + (sc.get('actors') or []):
            if 'img' in item:
                rel = (cfg.get('images') or {}).get(item['img'], item['img'])
                p = spec.resolve_asset(rel, ep_dir)
                if not p or not os.path.exists(p):
                    errors.append(f'Scene {name}: missing image asset {rel!r}')

    missing = sorted(set(range(1, len(lines) + 1)) - covered)
    if missing:
        errors.append(f'Lines not covered by any scene: {missing}')

    fmt = cfg.get('format', 'short')
    is_loop = cfg.get('loop', fmt == 'short')
    if is_loop and scenes and not scenes[-1].get('loop'):
        warnings.append('Short-form looping enabled, but last scene does not set `loop: true`.')

    # Optional world.yaml validation + 2.5D camera/empty-room guardrails
    world_p = os.path.join(ep_dir, cfg.get('world', 'world.yaml'))
    if os.path.exists(world_p):
        try:
            wcfg = spec.read_yaml(world_p)
            shots = wcfg.get('shots') or []
            cards = wcfg.get('cards') or []
            if not shots:
                warnings.append('world.yaml has no `shots` defined.')
            for card in cards:
                cid = card.get('id', '?')
                if card.get('frames'):
                    for fp in card['frames']:
                        p = spec.resolve_asset(fp, ep_dir)
                        if not p or not os.path.exists(p):
                            errors.append(f'world.yaml card {cid}: missing frame PNG {fp!r}')
                elif card.get('sprite_sets') or card.get('spriteSets'):
                    ssets = card.get('sprite_sets') or card.get('spriteSets') or {}
                    for sk, sframes in ssets.items():
                        if isinstance(sframes, list):
                            for fp in sframes:
                                p = spec.resolve_asset(fp, ep_dir)
                                if not p or not os.path.exists(p):
                                    errors.append(f'world.yaml card {cid}.{sk}: missing sprite PNG {fp!r}')
                else:
                    p = spec.resolve_asset(card.get('png'), ep_dir)
                    if card.get('png') and (not p or not os.path.exists(p)):
                        errors.append(f"world.yaml card {cid}: missing PNG {card.get('png')!r}")

            # Three.js engine checks (default renderer): time-refs, narrator movement, camera format
            line_texts = spec.lines_text(cfg)
            for c in cards:
                for k, ref in [('show', r) for r in (c.get('show') or [])] + [('path.at', kf.get('at')) for kf in (c.get('path') or []) if 'at' in kf]:
                    err = _check_ref(ref, line_texts)
                    if err:
                        errors.append(f"world.yaml card {c.get('id')}.{k}: {err}")
            for sh in shots:
                for ref in sh.get('during') or []:
                    err = _check_ref(ref, line_texts)
                    if err:
                        errors.append(f"world.yaml shot {sh.get('id')}.during: {err}")
            if os.environ.get('CH2_ENGINE', 'threejs').strip().lower() != 'blender':
                chars = [c for c in cards if any(k in str(c.get('id', '')).lower() for k in ('char', 'host', 'narrator'))]
                if chars and not any(c.get('path') for c in chars):
                    warnings.append('world.yaml: the narrator never walks — give `char_narrator` a `path:` so he moves to the objects the narration names (brand/sprite_kit.md G).')
                blender_cams = [sh.get('id', '?') for sh in shots if sh.get('cam') and not (sh.get('cam_from') or sh.get('camFrom'))]
                if blender_cams:
                    warnings.append(f"world.yaml shots {', '.join(blender_cams[:4])}{'...' if len(blender_cams) > 4 else ''}: Blender `cam:` blocks are ignored by the Three.js engine — use `cam_from/cam_to/look_from/look_to/fov`.")

            # Real-world scale guardrails: human ~1.7m, trees/rockets/buildings must tower over characters!
            # (the Three.js compiler also enforces these minimums; warnings show what it will change)
            char_heights = [
                float(c.get('h', 1.7))
                for c in cards
                if any(k in str(c.get('id', '')).lower() for k in ('char', 'host', 'narrator', 'actor', 'clone'))
            ]
            ref_char_h = (sum(char_heights) / len(char_heights)) if char_heights else 1.70
            for c in cards:
                cid_l = str(c.get('id', '')).lower()
                ch = float(c.get('h', 1.7))
                if any(k in cid_l for k in ('char', 'host', 'narrator', 'actor')) and ch > 2.05:
                    warnings.append(
                        f"world.yaml card {c.get('id')}: human character h={ch:.2f}m is too tall (keep 1.60-1.85m so trees/props tower over them!)."
                    )
                if any(k in cid_l for k in ('tree', 'redwood', 'pine', 'oak', 'rocket', 'tower', 'skyscraper')) and ch < ref_char_h * 2.2:
                    warnings.append(
                        f"world.yaml card {c.get('id')}: tall prop h={ch:.2f}m looks too small next to character ({ref_char_h:.2f}m) — make it >= {ref_char_h * 2.5:.1f}m!"
                    )
            for m in wcfg.get('meshes') or []:
                if str(m.get('kind', '')).lower() == 'tree':
                    mh = float(m.get('h', (m.get('size') or [3, 6, 3])[1]))
                    if 2.0 <= mh < ref_char_h * 2.5:
                        warnings.append(
                            f"world.yaml 3D tree {m.get('id', '?')}: h={mh:.1f}m is too short next to character ({ref_char_h:.2f}m) — use h >= 5.5m."
                        )
            # Guardrail 1: detect empty stations/shots with zero hero cards nearby
            for sh in shots:
                sid = sh.get('id', '?')
                cam = sh.get('cam') or {}
                look = cam.get('look') or [0, 0, 0]
                cfrom = cam.get('from') or [0, -7, 1]
                cto = cam.get('to') or cfrom
                lx = float(look[0]) if isinstance(look, list) and look else 0.0
                near = [c for c in cards if abs(float(c.get('x', 0.0)) - lx) <= 6.5]
                if cards and not near:
                    warnings.append(f'world.yaml shot {sid}: NO cards near x={lx:.1f} (empty room!). Place props/characters here.')
                # Guardrail 2: steep top-down camera onto standing vertical cards squashes them!
                if isinstance(cfrom, list) and isinstance(look, list) and len(cfrom) >= 3 and len(look) >= 3:
                    if (float(cfrom[2]) - float(look[2])) > 4.0:
                        upright = [c for c in near if abs(float(c.get('tilt', 0.0))) < 45]
                        if upright:
                            warnings.append(f'world.yaml shot {sid}: steep top-down camera (z={cfrom[2]}->{look[2]}) over upright 2D cards squashes them! Use eye-level z=0.2..2.2 or tilt:-90 tabletop cards.')
                    if min(float(cfrom[1]), float(cto[1])) < -10.5:
                        warnings.append(f'world.yaml shot {sid}: camera y < -10.5 may expose backdrop side edges.')
        except Exception as e:
            errors.append(f'world.yaml error: {e}')

    return errors, warnings


def report(yaml_path):
    errs, warns = lint_episode(yaml_path)
    for w in warns:
        print(f'  [WARN] {w}')
    for e in errs:
        print(f'  [ERR]  {e}')
    if not errs:
        print(f'lint: OK ({len(warns)} warnings)')
    return len(errs) == 0
