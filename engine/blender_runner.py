"""Host-side Blender orchestrator with cardstock rim caching, shot-level hashing, and --draft mode."""
import hashlib
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

from . import ROOT
from .paper import add_paper_rim


def find_blender():
    for cand in (
        os.environ.get('BLENDER', ''),
        '/Applications/Blender.app/Contents/MacOS/Blender',
        shutil.which('blender') or '',
    ):
        if cand and os.path.exists(cand):
            return cand
    raise FileNotFoundError('Blender binary not found. Install Blender.app or set BLENDER env var.')


def prepare_rim_png(png_path, rim_dir, rim_px=3):
    """Apply crisp white cardstock rim to a cutout PNG once and cache it."""
    if rim_px <= 0:
        return os.path.abspath(png_path)
    os.makedirs(rim_dir, exist_ok=True)
    st = os.stat(png_path)
    key = hashlib.sha1(f'{os.path.abspath(png_path)}:{st.st_mtime_ns}:{rim_px}'.encode()).hexdigest()[:12]
    out = os.path.join(rim_dir, f'{os.path.splitext(os.path.basename(png_path))[0]}_rim{rim_px}_{key}.png')
    if not os.path.exists(out):
        im = Image.open(png_path).convert('RGBA')
        add_paper_rim(im, rim_px=rim_px, shadow_px=0).save(out)
    return os.path.abspath(out)


def _spec_fingerprint(sp):
    clean = dict(sp)
    clean.pop('out', None)
    blob = json.dumps(clean, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode('utf-8')).hexdigest()


def render_shot(spec, out_dir, size=(1080, 1920), frames=15, fps=15, engine='EEVEE',
                samples=32, draft=False, only=None, force=False, t0=0.0):
    """Render one 3D Blender shot into `out_dir/f_####.png` with automatic shot-level caching."""
    sp = dict(spec)
    if draft:
        # Fast draft preview: ~360p short edge, 8 EEVEE samples (5-10x faster)
        w, h = size
        if h > w:
            size = (360, 640)
        else:
            size = (640, 360)
        samples = min(samples, 8)

    cards_resolved = []
    for i, c in enumerate(sp.get('cards', [])):
        cc = dict(c)
        cc.setdefault('name', f'card{i}')
        cc['png'] = os.path.abspath(cc['png'])
        if 'h' not in cc:
            im = Image.open(cc['png'])
            cc['h'] = float(cc['w']) * im.height / max(1, im.width)
        cards_resolved.append(cc)
    sp['cards'] = cards_resolved
    sp.update(
        out=os.path.abspath(out_dir),
        size=[int(size[0]), int(size[1])],
        frames=int(frames),
        fps=int(fps),
        engine=engine,
        samples=int(samples),
    )
    if only:
        sp['only'] = [int(f) for f in only]

    os.makedirs(out_dir, exist_ok=True)
    fp = _spec_fingerprint(sp)
    cache_file = os.path.join(out_dir, 'cache_key.txt')
    need = len(only) if only else frames
    existing_pngs = [fn for fn in os.listdir(out_dir) if fn.startswith('f_') and fn.endswith('.png')]

    if not force and os.path.exists(cache_file) and len(existing_pngs) >= need:
        with open(cache_file, encoding='utf-8') as f:
            if f.read().strip() == fp:
                print(f'  blender: {os.path.basename(out_dir)} cached ({len(existing_pngs)} frames)')
                return out_dir

    # Clean stale frames when re-rendering a full shot
    if not only:
        for fn in existing_pngs:
            os.remove(os.path.join(out_dir, fn))

    js = os.path.abspath(out_dir).rstrip('/') + '_spec.json'
    with open(js, 'w', encoding='utf-8') as f:
        json.dump(sp, f)

    blender_bin = find_blender()
    script_py = os.path.join(ROOT, 'engine', 'blender_scene.py')
    r = subprocess.run(
        [blender_bin, '-b', '--factory-startup', '-P', script_py, '--', js],
        capture_output=True,
        text=True,
    )
    if os.path.exists(js):
        os.remove(js)

    got = [fn for fn in os.listdir(out_dir) if fn.startswith('f_') and fn.endswith('.png')]
    if len(got) < need:
        sys.stderr.write((r.stdout or '')[-2500:] + '\n' + (r.stderr or '')[-2500:])
        raise RuntimeError(f'Blender render failed for {out_dir} (got {len(got)}/{need} frames)')

    with open(cache_file, 'w', encoding='utf-8') as f:
        f.write(fp)
    with open(os.path.join(out_dir, 'shot.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(fps=fps, frames=frames, t0=t0, draft=draft, size=list(size)), f)
    print(f"  blender: {os.path.basename(out_dir)} rendered {len(got)} frames ({size[0]}x{size[1]} @ {fps}fps{' DRAFT' if draft else ''})")
    return out_dir
