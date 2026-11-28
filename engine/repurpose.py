"""Long-to-Short repurposer: extracts 9:16 vertical shorts from a 16:9 long-form episode using the same 3D world."""
import copy
import os

import yaml

from . import spec as SP


def repurpose_clips(yaml_path, draft=False):
    """Read `clips:` in a long-form episode.yaml and build standalone 9:16 vertical short folders under shorts/."""
    yaml_path = os.path.abspath(yaml_path)
    ep_dir = os.path.dirname(yaml_path)
    cfg = SP.read_yaml(yaml_path)
    clips = cfg.get('clips') or []
    if not clips:
        print('repurpose: no `clips:` defined in episode.yaml')
        return []

    world_src_p = os.path.join(ep_dir, cfg.get('world', 'world.yaml'))
    wcfg_src = SP.read_yaml(world_src_p) if os.path.exists(world_src_p) else None

    from . import cli
    outputs = []
    for clip in clips:
        cid = clip['id']
        line_range = clip['lines']  # e.g. [4, 12] (1-based inclusive)
        l0, l1 = int(line_range[0]), int(line_range[1])
        sdir = os.path.join(ep_dir, 'shorts', cid)
        os.makedirs(sdir, exist_ok=True)

        sub_lines = cfg['lines'][l0 - 1:l1]
        if clip.get('hook_line'):
            sub_lines = [clip['hook_line']] + list(sub_lines)
        if clip.get('loop_line'):
            sub_lines = list(sub_lines) + [clip['loop_line']]

        # Remap scenes overlapping [l0, l1]
        offset = 1 if clip.get('hook_line') else 0
        sub_scenes = []
        used_shots = set()
        for sc in cfg.get('scenes') or []:
            overlap = [n for n in (sc.get('lines') or []) if l0 <= n <= l1]
            if not overlap:
                continue
            sc2 = copy.deepcopy(sc)
            sc2['lines'] = [n - l0 + 1 + offset for n in overlap]
            bg = sc2.get('bg')
            if isinstance(bg, dict) and bg.get('kind') == 'blender':
                used_shots.add(bg.get('shot'))
            sub_scenes.append(sc2)
        if clip.get('hook_line') and sub_scenes:
            sub_scenes[0]['lines'] = [1] + sub_scenes[0]['lines']
        if clip.get('loop_line') and sub_scenes:
            sub_scenes[-1]['lines'].append(len(sub_lines))
            sub_scenes[-1]['loop'] = True

        short_cfg = dict(
            title=clip.get('title', f"{cfg.get('title', 'Clip')} — {cid}"),
            format='short',
            loop=bool(clip.get('loop', True)),
            voice=cfg.get('voice') or {},
            music=cfg.get('music') or {},
            cast=cfg.get('cast') or {},
            images=cfg.get('images') or {},
            lines=sub_lines,
            scenes=sub_scenes,
        )
        short_yaml = os.path.join(sdir, 'episode.yaml')
        with open(short_yaml, 'w', encoding='utf-8') as f:
            yaml.safe_dump(short_cfg, f, sort_keys=False, allow_unicode=True)

        if wcfg_src:
            w2 = copy.deepcopy(wcfg_src)
            # Keep only shots referenced by this clip and remap voice refs cleanly
            w2['shots'] = [sh for sh in (w2.get('shots') or []) if not used_shots or sh['id'] in used_shots]
            for sh in w2['shots']:
                sh.pop('during', None)  # auto-fit clip duration
            with open(os.path.join(sdir, 'world.yaml'), 'w', encoding='utf-8') as f:
                yaml.safe_dump(w2, f, sort_keys=False, allow_unicode=True)

        print(f'repurpose: building 9:16 short `{cid}` -> {sdir}')
        cli.run_command(short_yaml, 'voice')
        cli.run_command(short_yaml, 'world', draft=draft)
        cli.run_command(short_yaml, 'full')
        outputs.append(os.path.join(sdir, 'publish', 'final_master.mp4'))

    return outputs
