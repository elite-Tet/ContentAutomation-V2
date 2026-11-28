"""Parallel 30fps compositor: combines 15fps Blender 3D renders + 2D paper layers + captions -> silent.mp4."""
import math
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

from PIL import Image, ImageDraw

from . import captions as CAP
from . import paper as P


@dataclass
class Scene:
    name: str
    lines: list
    draw: object
    busy: float = 0.55
    start: float = 0.0
    end: float = 0.0
    bg: str = 'midnight'
    transition: str = ''
    tdur: float = 0.35
    spec: dict = field(default_factory=dict)


@dataclass
class Episode:
    W: int
    H: int
    fps: int
    timings: dict
    scenes: list
    ep_dir: str = ''
    cfg: dict = field(default_factory=dict)
    fmt: str = 'short'
    loop: bool = True
    captions: bool = True
    caption_style: dict = field(default_factory=dict)
    unit: float = 1.5

    def __post_init__(self):
        L = {ln['i']: ln for ln in self.timings['lines']}
        self._L = L
        for k, sc in enumerate(self.scenes):
            sc.start = 0.0 if k == 0 else max(0.0, L[sc.lines[0]]['start'] - 0.12)
        for k, sc in enumerate(self.scenes):
            sc.end = self.scenes[k + 1].start if k + 1 < len(self.scenes) else self.timings['total']
        last = self.scenes[-1]
        last.end = math.ceil(last.end * self.fps - 1e-6) / self.fps
        self.total = last.end
        self.phrases = CAP.build_phrases(
            self.timings['lines'],
            max_words=int(self.caption_style.get('max_words', 2)),
            linger=float(self.caption_style.get('linger', 0.14)),
        )


class Ctx:
    def __init__(self, ep, sc, t):
        self.ep = ep
        self.sc = sc
        self.t = t
        self.dur = sc.end - sc.start
        self.W = ep.W / ep.unit
        self.H = ep.H / ep.unit


def render_frame(ep, scene_idx, t_global, return_frame=False):
    sc = ep.scenes[scene_idx]
    fr = P.Frame(ep.W, ep.H, sc.bg, unit=ep.unit)
    lt = max(0.0, t_global - sc.start)
    sc.draw(fr, lt, Ctx(ep, sc, t_global))
    if ep.captions:
        CAP.draw(fr, t_global, ep.phrases, ep.caption_style)
    rgb = fr.finish()
    if return_frame:
        return rgb, fr
    return rgb


def frame_at(ep, t_global):
    for i, sc in enumerate(ep.scenes):
        if sc.start <= t_global < sc.end or i == len(ep.scenes) - 1:
            return render_frame(ep, i, t_global)
    return render_frame(ep, 0, 0.0)


def contact_sheet(img_paths, labels, out_path, cols=4, tw=320):
    if not img_paths:
        return out_path
    im0 = Image.open(img_paths[0])
    th = int(tw * im0.height / max(1, im0.width))
    cap_h = 34
    rows = (len(img_paths) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 12) + 12, rows * (th + cap_h + 12) + 12), (22, 27, 46))
    d = ImageDraw.Draw(sheet)
    f = P.font('label', 16)
    for idx, (p, lbl) in enumerate(zip(img_paths, labels)):
        r, c = divmod(idx, cols)
        x, y = 12 + c * (tw + 12), 12 + r * (th + cap_h + 12)
        im = Image.open(p).convert('RGB').resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle((x, y + th, x + tw, y + th + cap_h), fill=(244, 236, 216))
        d.text((x + 8, y + th + 7), lbl[:38], font=f, fill=(27, 26, 34))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    sheet.save(out_path)
    return out_path


def preview(ep):
    """Render one busy preview frame per scene + contact sheets."""
    pdir = os.path.join(ep.ep_dir, 'previews')
    os.makedirs(pdir, exist_ok=True)
    outs = []
    for i, sc in enumerate(ep.scenes):
        dur = sc.end - sc.start
        lt = sc.busy * dur if sc.busy <= 1.0 else min(dur - 0.05, sc.busy)
        t = sc.start + max(0.0, lt)
        im = render_frame(ep, i, t)
        p = os.path.join(pdir, f'{i + 1:02d}_{sc.name}.png')
        im.save(p)
        outs.append((p, sc.name))
    contact_sheet([o[0] for o in outs], [f'{i + 1}. {o[1]}' for i, o in enumerate(outs)],
                  os.path.join(pdir, 'sheet.png'), cols=4, tw=420)
    small = contact_sheet([o[0] for o in outs], [f'{i + 1}. {o[1]}' for i, o in enumerate(outs)],
                          os.path.join(pdir, 'sheet_small.png'), cols=6, tw=270)
    return outs, small


def _render_scene_worker(args):
    yaml_path, fmt, scene_idx, out_mp4 = args
    from . import spec
    ep = spec.build_episode(yaml_path, format_override=fmt)
    sc = ep.scenes[scene_idx]
    f0 = int(round(sc.start * ep.fps))
    f1 = int(round(sc.end * ep.fps))
    if f1 <= f0:
        f1 = f0 + 1
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    cmd = [
        'ffmpeg', '-y', '-v', 'error',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s', f'{ep.W}x{ep.H}', '-r', str(ep.fps), '-i', '-',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fi in range(f0, f1):
            t = fi / ep.fps
            im = render_frame(ep, scene_idx, t)
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f'ffmpeg scene {scene_idx + 1} encode failed (exit {ret})')
    return out_mp4


def render_all(yaml_path, ep, only=None, workers=None):
    """Render scenes in parallel and concat into silent.mp4."""
    sdir = os.path.join(ep.ep_dir, 'scenes')
    os.makedirs(sdir, exist_ok=True)
    indices = list(range(len(ep.scenes))) if only is None else list(only)
    tasks = []
    clip_paths = []
    for i, sc in enumerate(ep.scenes):
        mp4 = os.path.join(sdir, f'{i + 1:02d}_{sc.name}.mp4')
        clip_paths.append(mp4)
        if i in indices:
            tasks.append((yaml_path, ep.fmt, i, mp4))

    max_w = workers or max(1, min(len(tasks), (os.cpu_count() or 4) - 1))
    if len(tasks) > 1 and max_w > 1:
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            list(ex.map(_render_scene_worker, tasks))
    else:
        for task in tasks:
            _render_scene_worker(task)

    concat_txt = os.path.join(sdir, 'concat.txt')
    with open(concat_txt, 'w', encoding='utf-8') as f:
        for cp in clip_paths:
            f.write(f"file '{os.path.abspath(cp)}'\n")
    silent = os.path.join(ep.ep_dir, 'silent.mp4')
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', concat_txt, '-c', 'copy', silent],
        check=True,
    )
    return silent
