"""Channel 2 Cleanup Crew: frees heavy Blender PNG sequences & render intermediates while preserving all final assets.

Always KEPT (lightweight):
  episode.yaml, world.yaml, idea.md, script.md, state.json, art/, voice/,
  previews/{storyboard.png, safezones.png, sheet_small.png, qa.txt}, publish/

Cleaned (heavy intermediates):
  bgr/ (Blender PNG frames — hundreds of MB to GBs), scenes/ (temp clips),
  silent.mp4, mix.wav, previews/NN_*.png, previews/test_5s.mp4
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _size_bytes(path):
    p = Path(path)
    if not p.exists():
        return 0
    if p.is_file():
        return p.stat().st_size
    tot = 0
    for r, _, files in os.walk(p):
        for fn in files:
            fp = os.path.join(r, fn)
            if os.path.exists(fp):
                tot += os.path.getsize(fp)
    return tot


def _remove_target(path, purge=False):
    p = Path(path)
    if not p.exists():
        return
    if purge:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
    else:
        trash = Path.home() / '.Trash'
        trash.mkdir(parents=True, exist_ok=True)
        dst = trash / f'{p.name}_{int(time.time())}'
        shutil.move(str(p), str(dst))


def _find_targets(ep_dir, include_bgr=True):
    ep = Path(ep_dir)
    targets = []
    rels = ['scenes', 'silent.mp4', 'mix.wav']
    if include_bgr:
        rels.insert(0, 'bgr')
    for rel in rels:
        p = ep / rel
        if p.exists():
            targets.append((rel, p, _size_bytes(p)))
    # Three.js engine leftovers (post-approval only, i.e. with include_bgr): QA frames, still/mask frames, audio
    # preview, 5 s tests, and the staged images in studio3d/public/ep/<slug> (all regenerated on the next compile).
    if include_bgr:
        for rel in ('previews/qa_frames', 'previews/three_stills', 'previews/mask_stills',
                    'previews/audio_preview.mp3', 'previews/test_5s_mix.wav'):
            p = ep / rel
            if p.exists():
                targets.append((rel, p, _size_bytes(p)))
        staged = ROOT / 'studio3d' / 'public' / 'ep' / ep.name
        if staged.is_dir():
            targets.append((f'studio3d/public/ep/{ep.name}', staged, _size_bytes(staged)))
    # Also clean heavy individual preview frames (keep storyboard.png, safezones.png, sheet_small.png, qa.txt)
    pdir = ep / 'previews'
    if pdir.is_dir():
        for item in sorted(pdir.iterdir()):
            if item.name in ('storyboard.png', 'safezones.png', 'sheet_small.png', 'qa.txt'):
                continue
            if item.is_file() and (item.name.startswith(('0', '1', '2', '3', 'frame_')) or item.name in ('sheet.png', 'test_5s.mp4')):
                targets.append((f'previews/{item.name}', item, _size_bytes(item)))
    return targets


def cleanup_episode(ep_dir, apply=False, purge=False, include_bgr=True):
    """Clean one episode. apply=True moves to Trash; purge=True deletes permanently to reclaim disk immediately."""
    ep = Path(ep_dir).resolve()
    targets = _find_targets(ep, include_bgr=include_bgr)
    total_mb = sum(sz for _, _, sz in targets) / (1024 * 1024)
    if not targets:
        print(f'cleanup ({ep.name}): already clean (0.0 MB)')
        return 0.0
    do_del = apply or purge
    mode = 'PURGED' if purge else ('TRASHED' if apply else 'DRY-RUN')
    for rel, p, sz in targets:
        mb = sz / (1024 * 1024)
        if do_del:
            _remove_target(p, purge=purge)
        print(f'  [{mode}] {ep.name}/{rel} ({mb:.1f} MB)')
    if purge:
        print(f'cleanup ({ep.name}): permanently freed {total_mb:.1f} MB (final videos, scripts & art kept safe)')
    elif apply:
        print(f'cleanup ({ep.name}): moved {total_mb:.1f} MB to ~/.Trash (empty Trash to reclaim space)')
    else:
        print(f'cleanup ({ep.name}): {total_mb:.1f} MB reclaimable — run with --apply (Trash) or --purge (immediate)')
    return total_mb


def cleanup_all(apply=False, purge=False):
    """Sweep every non-active episode under episodes/."""
    ep_root = ROOT / 'episodes'
    if not ep_root.is_dir():
        print('cleanup: no episodes folder')
        return 0.0
    grand_mb = 0.0
    cleaned_count = 0
    for ep in sorted(ep_root.iterdir()):
        if not ep.is_dir() or ep.name.startswith('.'):
            continue
        st_p = ep / 'state.json'
        if st_p.exists():
            try:
                stage = json.loads(st_p.read_text(encoding='utf-8')).get('stage', '')
                if stage in ('rendering', 'building_storyboard', 'making_art'):
                    print(f'  [SKIP] {ep.name} (currently busy: {stage})')
                    continue
            except Exception:
                pass
        mb = cleanup_episode(ep, apply=apply, purge=purge, include_bgr=True)
        if mb > 0:
            grand_mb += mb
            cleaned_count += 1
    action = 'Permanently freed' if purge else ('Moved to Trash' if apply else 'Reclaimable')
    print(f'== Cleanup Crew Summary: {action} {grand_mb:.1f} MB across {cleaned_count} episode(s).')
    return grand_mb


def bgr_size_mb(ep_dir):
    return _size_bytes(Path(ep_dir) / 'bgr') / (1024 * 1024)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Channel 2 Cleanup Crew')
    ap.add_argument('episode', nargs='?', help='Episode directory path (omit with --all)')
    ap.add_argument('--all', action='store_true', help='Clean all finished episodes')
    ap.add_argument('--apply', action='store_true', help='Move heavy files to ~/.Trash')
    ap.add_argument('--purge', action='store_true', help='Delete heavy files permanently (instant disk recovery)')
    args = ap.parse_args()
    if args.all:
        cleanup_all(apply=args.apply, purge=args.purge)
    elif args.episode:
        cleanup_episode(args.episode, apply=args.apply, purge=args.purge)
    else:
        cleanup_all(apply=False, purge=False)
