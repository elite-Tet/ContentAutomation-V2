"""Safe disk cleanup after episode approval: moves heavy Blender frames & intermediates to Trash."""
import os
import shutil
import time


def _dir_size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    tot = 0
    for root, _, files in os.walk(path):
        for fn in files:
            p = os.path.join(root, fn)
            if os.path.exists(p):
                tot += os.path.getsize(p)
    return tot


def _move_to_trash(path):
    trash = os.path.expanduser('~/.Trash')
    os.makedirs(trash, exist_ok=True)
    base = os.path.basename(path.rstrip('/'))
    dst = os.path.join(trash, f'{base}_{int(time.time())}')
    shutil.move(path, dst)
    return dst


def cleanup_episode(ep_dir, apply=False):
    ep_dir = os.path.abspath(ep_dir)
    targets = []
    for rel in ('bgr', 'silent.mp4', 'mix.wav', 'scenes'):
        p = os.path.join(ep_dir, rel)
        if os.path.exists(p):
            targets.append((rel, p, _dir_size(p)))
    total_mb = sum(sz for _, _, sz in targets) / (1024 * 1024)
    if not targets:
        print(f'cleanup: nothing heavy to remove in {ep_dir}')
        return 0.0
    for rel, p, sz in targets:
        mb = sz / (1024 * 1024)
        if apply:
            _move_to_trash(p)
            print(f'  [TRASHED] {rel} ({mb:.1f} MB)')
        else:
            print(f'  [DRY-RUN] {rel} ({mb:.1f} MB)')
    if apply:
        print(f'cleanup: moved {total_mb:.1f} MB to ~/.Trash (empty Trash to reclaim space)')
    else:
        print(f'cleanup: {total_mb:.1f} MB reclaimable — re-run with --apply to move to Trash')
    return total_mb
