"""Automated Visual QA, Multi-Platform Safe-Zone Checker (YT/TikTok/IG/FB), Motion & Loop Seam QC."""
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from . import load_channel
from . import paper as P
from . import render as R

SEAM_MAX = 3.0


def _overlap(a, b):
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0
    return (x1 - x0) * (y1 - y0)


def _safe_bounds(ep):
    sz = (load_channel().get('safe_zones') or {}).get('vertical' if ep.H > ep.W else 'landscape') or {}
    if ep.H > ep.W:
        return (
            int(ep.W * float(sz.get('x_min', 0.06))),
            int(ep.H * float(sz.get('y_min', 0.13))),
            int(ep.W * float(sz.get('x_max', 0.84))),
            int(ep.H * float(sz.get('y_max', 0.75))),
        )
    return (
        int(ep.W * float(sz.get('x_min', 0.05))),
        int(ep.H * float(sz.get('y_min', 0.06))),
        int(ep.W * float(sz.get('x_max', 0.95))),
        int(ep.H * float(sz.get('y_max', 0.93))),
    )


def draw_safe_zone_overlay(img, ep):
    """Draw semi-transparent red UI danger zones (TikTok/IG/YT Shorts/FB) + green universal safe box."""
    im = img.convert('RGBA')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    sx0, sy0, sx1, sy1 = _safe_bounds(ep)
    W, H = im.size
    danger = (220, 45, 45, 78)
    # Danger margins outside universal safe zone
    d.rectangle((0, 0, W, sy0), fill=danger)
    d.rectangle((0, sy1, W, H), fill=danger)
    d.rectangle((0, sy0, sx0, sy1), fill=danger)
    d.rectangle((sx1, sy0, W, sy1), fill=danger)
    # Crisp green safe border
    d.rectangle((sx0, sy0, sx1, sy1), outline=(72, 224, 130, 235), width=4)
    f = P.font('label', max(16, int(W * 0.022)))
    d.text((sx0 + 10, sy0 + 8), 'UNIVERSAL SAFE ZONE (YT / TIKTOK / IG / FB)', font=f, fill=(72, 224, 130, 245))
    if H > W:
        d.text((sx1 + 8, int(H * 0.48)), 'UI\nBTNS', font=f, fill=(255, 190, 190, 235))
        d.text((int(W * 0.08), sy1 + 18), 'PLATFORM CAPTIONS / BAR ZONE', font=f, fill=(255, 190, 190, 235))
    return Image.alpha_composite(im, ov).convert('RGB')


def run_preview_qa(ep):
    """Inspect 3 moments per scene for overlaps, clipping, and universal safe-zone violations."""
    pdir = os.path.join(ep.ep_dir, 'previews')
    os.makedirs(pdir, exist_ok=True)
    sx0, sy0, sx1, sy1 = _safe_bounds(ep)
    issues = []
    sz_paths = []

    for i, sc in enumerate(ep.scenes):
        dur = sc.end - sc.start
        for frac in (0.25, 0.55, 0.82):
            t = sc.start + dur * frac
            rgb, fr = R.render_frame(ep, i, t, return_frame=True)
            if frac == 0.55:
                sz_img = draw_safe_zone_overlay(rgb, ep)
                sp = os.path.join(pdir, f'_sz_{i + 1:02d}.png')
                sz_img.save(sp)
                sz_paths.append((sp, f'{i + 1}. {sc.name}'))

            # Check safe zones for text & captions
            text_boxes = [(k, lbl, bx) for k, lbl, bx in fr.boxes if k in ('text', 'caption')]
            for k, lbl, bx in text_boxes:
                if bx[0] < sx0 or bx[1] < sy0 or bx[2] > sx1 or bx[3] > sy1:
                    issues.append(f'Scene {i + 1} ({sc.name}) @{t:.1f}s: {k} {lbl!r} breaches safe zone {bx}')
                if bx[0] < 0 or bx[1] < 0 or bx[2] > ep.W or bx[3] > ep.H:
                    issues.append(f'Scene {i + 1} ({sc.name}) @{t:.1f}s: {k} {lbl!r} clipped off-screen')

            # Check text-vs-caption overlap
            for a_i in range(len(text_boxes)):
                for b_i in range(a_i + 1, len(text_boxes)):
                    ka, la, ba = text_boxes[a_i]
                    kb, lb, bb = text_boxes[b_i]
                    if ka == kb == 'caption':
                        continue
                    if _overlap(ba, bb) > 150:
                        issues.append(f'Scene {i + 1} ({sc.name}) @{t:.1f}s: overlap {ka}:{la} vs {kb}:{lb}')

    # Save visual safe-zone contact sheet
    if sz_paths:
        R.contact_sheet(
            [p for p, _ in sz_paths],
            [lbl for _, lbl in sz_paths],
            os.path.join(pdir, 'safezones.png'),
            cols=min(4, len(sz_paths)),
            tw=300,
        )
        for p, _ in sz_paths:
            if os.path.exists(p):
                os.remove(p)

    # Deduplicate issues
    dedup = list(dict.fromkeys(issues))
    qa_txt = os.path.join(pdir, 'qa.txt')
    with open(qa_txt, 'w', encoding='utf-8') as f:
        if not dedup:
            f.write('QA: ALL CLEAN (0 safe-zone or overlap issues)\n')
        else:
            f.write(f'QA: {len(dedup)} issues found:\n')
            for line in dedup:
                f.write(f'- {line}\n')
    print(f'qa: {len(dedup)} issues -> {os.path.relpath(qa_txt, ep.ep_dir)} (safezones.png generated)')
    return dedup


def _extract_frame(video, which, w, h):
    args = ['ffmpeg', '-v', 'error']
    if which == 'last':
        args += ['-sseof', '-0.5', '-i', video, '-vf', 'reverse', '-frames:v', '1']
    else:
        args += ['-i', video, '-frames:v', '1']
    raw = subprocess.run(args + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw[:w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32)


def check_motion(video_mp4, fps=30):
    """Detect photosensitivity flash spikes (>3 whole-frame flashes/s) and frozen stretches (>1.5s)."""
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', video_mp4, '-vf', 'scale=160:-2', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
        capture_output=True, check=True,
    ).stdout
    # Get scaled dimensions
    pr = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video_mp4],
        capture_output=True, text=True, check=True,
    )
    ow, oh = [int(v) for v in pr.stdout.strip().split(',')]
    sw = 160
    sh = int(round(oh * sw / ow / 2.0)) * 2
    n = len(raw) // (sw * sh)
    if n < 4:
        return True, []
    frames = np.frombuffer(raw[:n * sw * sh], np.uint8).reshape(n, sh, sw).astype(np.float32)
    lum = frames.mean(axis=(1, 2))
    # Flash detection: abrupt luminance swing > 28 in a single frame
    flashes = np.where(np.abs(np.diff(lum)) > 28.0)[0]
    max_per_sec = 0
    for f in flashes:
        cnt = int(np.sum((flashes >= f) & (flashes < f + fps)))
        if cnt > max_per_sec:
            max_per_sec = cnt
    # Freeze detection: consecutive 2-frame mean diff < 0.08 for > 1.5s
    diffs = np.abs(frames[2:] - frames[:-2]).mean(axis=(1, 2))
    run, max_freeze = 0, 0
    for d in diffs:
        if d < 0.08:
            run += 1
            max_freeze = max(max_freeze, run)
        else:
            run = 0
    notes = []
    ok = True
    if max_per_sec > 3:
        ok = False
        notes.append(f'FAIL: {max_per_sec} flashes/s (>3 limit)')
    if max_freeze > int(fps * 1.5):
        notes.append(f'WARN: static stretch {max_freeze / fps:.1f}s (>1.5s)')
    return ok, notes


def check_final(ep, video_mp4):
    """Run full final QC: duration, audio peak, loop seam (if looping), and motion/flash checks."""
    pr = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video_mp4],
        capture_output=True, text=True, check=True,
    )
    dur = float(pr.stdout.strip() or 0.0)
    vd = subprocess.run(
        ['ffmpeg', '-hide_banner', '-i', video_mp4, '-af', 'volumedetect', '-f', 'null', '-'],
        capture_output=True, text=True,
    ).stderr
    peak = float(next((ln.split('max_volume:')[1].split('dB')[0] for ln in vd.splitlines() if 'max_volume' in ln), 'nan'))
    mean = float(next((ln.split('mean_volume:')[1].split('dB')[0] for ln in vd.splitlines() if 'mean_volume' in ln), 'nan'))

    ok_d = abs(dur - ep.total) < 0.25
    ok_p = (peak <= -0.5) if peak == peak else True
    ok_s = True
    seam_msg = 'loop n/a'
    if ep.loop:
        f0 = _extract_frame(video_mp4, 'first', ep.W, ep.H)
        fl = _extract_frame(video_mp4, 'last', ep.W, ep.H)
        seam = float(np.abs(f0 - fl).mean())
        ok_s = seam < SEAM_MAX
        seam_msg = f"seam {seam:.2f} {'OK' if ok_s else 'FAIL'} (< {SEAM_MAX})"

    ok_m, m_notes = check_motion(video_mp4, fps=ep.fps)
    print(
        f"qc: dur {dur:.2f}s/{ep.total:.2f}s {'OK' if ok_d else 'FAIL'} | "
        f"peak {peak:.1f}dB mean {mean:.1f}dB {'OK' if ok_p else 'FAIL'} | "
        f"{seam_msg} | motion {'OK' if ok_m else 'FAIL'}"
    )
    for nt in m_notes:
        print(f'    {nt}')
    return ok_d and ok_p and ok_s and ok_m
