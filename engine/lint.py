"""Pre-flight YAML linter for episode.yaml & world.yaml (catches errors before spending render time)."""
import difflib
import os

from . import spec

TOP_KEYS = {
    'title', 'format', 'width', 'height', 'fps', 'unit', 'loop', 'push',
    'voice', 'captions', 'music', 'cast', 'images', 'lines', 'scenes', 'clips', 'world',
}
SCENE_KEYS = {
    'name', 'lines', 'bg', 'fallback', 'push', 'busy', 'transition', 'tdur',
    'actors', 'props', 'events', 'sounds', 'marks', 'auto_sfx', 'loop', 'music_mood',
}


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

    # Optional world.yaml validation
    world_p = os.path.join(ep_dir, cfg.get('world', 'world.yaml'))
    if os.path.exists(world_p):
        try:
            wcfg = spec.read_yaml(world_p)
            if not wcfg.get('shots'):
                warnings.append('world.yaml has no `shots` defined.')
            for card in wcfg.get('cards') or []:
                p = spec.resolve_asset(card.get('png'), ep_dir)
                if card.get('png') and (not p or not os.path.exists(p)):
                    errors.append(f"world.yaml card {card.get('id', '?')}: missing PNG {card.get('png')!r}")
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
