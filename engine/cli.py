"""Unified Channel 2 CLI:
    python -m engine.cli episodes/<slug>/episode.yaml <cmd> [flags]

Commands:
    lint                Validate episode.yaml & world.yaml
    voice               Generate narration audio + word timings.json (skipped in `all` if unchanged)
    world               Render Blender 3D shots (`--draft`, `--stills`, `--force`, `--format short|long`)
    preview             Render scene contact sheets + safe-zone overlay + automated QA report
    full                Render 30fps composite + stereo mix + -14 LUFS master + mobile copy + QC
    sound               Re-mix stereo audio & re-mux only + QC
    check               Run final video QC (duration, loudness, loop seam, motion/flashes)
    repurpose           Extract 9:16 shorts from `clips:` in a 16:9 long-form episode
    cleanup             Show reclaimable disk size (`--apply` moves heavy bgr/ & intermediates to Trash)
    test5s              Render a fast 5-second motion + voice + captions preview clip (`previews/test_5s.mp4`)
    frame <t>           Render one single frame at global timestamp `t` (seconds)
    all                 lint -> voice -> world -> preview -> full
"""
import hashlib
import json
import os
import sys
import time

from . import ROOT, cleanup, lint, load_channel, mix, qa, render, repurpose, spec, voice, world3d


def _voice_hash(cfg):
    blob = json.dumps([spec.lines_text(cfg), spec.voice_args(cfg)], sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(blob.encode('utf-8')).hexdigest()


def do_voice(yaml_path, force=True):
    cfg = spec.read_yaml(yaml_path)
    ep_dir = os.path.dirname(os.path.abspath(yaml_path))
    vd = os.path.join(ep_dir, 'voice')
    hf = os.path.join(vd, 'spec_hash.txt')
    h = _voice_hash(cfg)
    if not force and os.path.exists(hf) and os.path.exists(os.path.join(vd, 'timings.json')):
        with open(hf, encoding='utf-8') as f:
            if f.read().strip() == h:
                print('voice: unchanged, skipped')
                return
    tm = voice.make_lines(spec.lines_text(cfg), vd, **spec.voice_args(cfg))
    os.makedirs(vd, exist_ok=True)
    with open(hf, 'w', encoding='utf-8') as f:
        f.write(h)
    print(f"voice: {len(tm['lines'])} lines, {tm['total']:.1f}s ({tm['provider']}:{tm['voice']})")


def build_mix_wav(ep, wav=None):
    """Stereo voice + ducked mood music + panned SFX cues -> wav (shared by Blender and Three.js renders)."""
    ch_aud = load_channel().get('audio') or {}
    m = ep.cfg.get('music') or {}
    cues = spec.auto_cues(ep)
    wav = wav or os.path.join(ep.ep_dir, 'mix.wav')
    v_wav = os.path.join(ep.ep_dir, 'voice', 'voice.wav')
    m_file = spec.resolve_asset(m.get('file'), ep.ep_dir) if m.get('file') else None
    switches = []
    for sw in m.get('switches') or []:
        t_sw = spec.resolve_global_ref(sw['at'], ep.timings)
        switches.append((t_sw, sw['mood']))
    # Also honor per-scene `music_mood:` switches automatically!
    last_mood = m.get('mood', 'mystery')
    for sc in ep.scenes:
        sm = (sc.spec or {}).get('music_mood')
        if sm and sm != last_mood:
            switches.append((sc.start, sm))
            last_mood = sm

    mix.mix_stereo(
        v_wav,
        cues,
        wav,
        length=ep.total,
        mood=m.get('mood', 'mystery'),
        music_file=m_file,
        music_db=max(-11.0, float(m.get('db', ch_aud.get('music_db', -9.0)))),
        duck_db=max(-7.5, float(m.get('duck_db', ch_aud.get('duck_db', -6.5)))),
        sfx_db=float(m.get('sfx_db', ch_aud.get('sfx_db', 9.0))),
        music_seed=m.get('seed'),
        music_shuffle=bool(m.get('shuffle', True)),
        music_switches=switches or None,
        fade_in=0.05 if ep.loop else 0.8,
        fade_out=0.05 if ep.loop else 1.8,
    )
    return wav


def do_sound(ep):
    wav = build_mix_wav(ep)
    pub_dir = os.path.join(ep.ep_dir, 'publish')
    os.makedirs(pub_dir, exist_ok=True)
    master = os.path.join(pub_dir, f'final_{ep.fmt}.mp4')
    mix.mux(
        os.path.join(ep.ep_dir, 'silent.mp4'),
        wav,
        master,
        lufs=float(m.get('lufs', ch_aud.get('lufs', -14.0))),
        true_peak=float(ch_aud.get('true_peak', -1.0)),
    )
    mobile = os.path.join(pub_dir, f'final_{ep.fmt}_mobile.mp4')
    mix.export_mobile(master, mobile)
    print(f'sound: {len(cues)} stereo cues -> {os.path.relpath(master, ROOT)}')
    return master


def _scene_hashes(ep):
    bgr_dir = os.path.join(ep.ep_dir, 'bgr')
    bgr_sig = []
    if os.path.isdir(bgr_dir):
        for name in sorted(os.listdir(bgr_dir)):
            p = os.path.join(bgr_dir, name)
            if os.path.isdir(p) and not name.startswith('_'):
                ck = os.path.join(p, 'cache_key.txt')
                val = open(ck).read().strip() if os.path.exists(ck) else str(len(os.listdir(p)))
                bgr_sig.append((name, val))
    common = json.dumps([ep.timings, ep.W, ep.H, ep.fps, ep.caption_style, bgr_sig], sort_keys=True, default=str)
    out = []
    for sc in ep.scenes:
        blob = json.dumps([sc.spec, sc.start, sc.end, common], sort_keys=True, default=str)
        out.append(hashlib.sha1(blob.encode('utf-8')).hexdigest())
    return out


def do_render(yaml_path, ep, force=False):
    sdir = os.path.join(ep.ep_dir, 'scenes')
    os.makedirs(sdir, exist_ok=True)
    cache_p = os.path.join(sdir, f'render_cache_{ep.fmt}.json')
    old = json.load(open(cache_p, encoding='utf-8')) if (os.path.exists(cache_p) and not force) else {}
    keys = _scene_hashes(ep)
    todo = [
        i for i, (sc, k) in enumerate(zip(ep.scenes, keys))
        if old.get(f'{i + 1:02d}_{sc.name}') != k or not os.path.exists(os.path.join(sdir, f'{i + 1:02d}_{sc.name}.mp4'))
    ]
    silent = os.path.join(ep.ep_dir, 'silent.mp4')
    if not todo and os.path.exists(silent):
        print('render: all scenes cached')
        return silent
    print(f'render: {len(todo) or len(ep.scenes)}/{len(ep.scenes)} scenes ({ep.W}x{ep.H} @ {ep.fps}fps)')
    out = render.render_all(yaml_path, ep, only=todo or None)
    with open(cache_p, 'w', encoding='utf-8') as f:
        json.dump({f'{i + 1:02d}_{sc.name}': k for i, (sc, k) in enumerate(zip(ep.scenes, keys))}, f, indent=1)
    return out


def run_command(yaml_path, cmd, draft=False, stills=False, force=False, apply=False,
                purge=False, format_override=None, frame_t=None):
    yaml_path = os.path.abspath(yaml_path)
    ep_dir = os.path.dirname(yaml_path)
    t0 = time.time()

    if cmd == 'cleanup':
        cleanup.cleanup_episode(ep_dir, apply=apply, purge=purge)
        return 0

    if not lint.report(yaml_path):
        print('Fix lint errors in YAML first.')
        return 1
    if cmd == 'lint':
        return 0

    if cmd == 'repurpose':
        repurpose.repurpose_clips(yaml_path, draft=draft)
        return 0

    if cmd in ('voice', 'all'):
        do_voice(yaml_path, force=(cmd == 'voice' or force))

    if cmd in ('world', 'all'):
        world3d.render_world(yaml_path, draft=draft, stills=stills, force=force, format_override=format_override)
        if cmd == 'world':
            print(f'done: world in {time.time() - t0:.1f}s')
            return 0

    if cmd == 'voice':
        print(f'done: voice in {time.time() - t0:.1f}s')
        return 0

    ep = spec.build_episode(yaml_path, format_override=format_override)

    if cmd == 'test5s':
        # Fast 5-second motion + voice + captions + stereo mix verification clip before full render
        ep_cut = spec.build_episode(yaml_path, format_override=format_override)
        dur = min(5.0, ep_cut.total)
        f_end = max(1, int(round(dur * ep_cut.fps)))
        out_dir = os.path.join(ep_cut.ep_dir, 'previews')
        os.makedirs(out_dir, exist_ok=True)
        raw_mp4 = os.path.join(out_dir, '_test5s_silent.mp4')
        out_mp4 = os.path.join(out_dir, 'test_5s.mp4')
        import subprocess
        proc = subprocess.Popen(
            [
                'ffmpeg', '-y', '-v', 'error',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                '-s', f'{ep_cut.W}x{ep_cut.H}', '-r', str(ep_cut.fps), '-i', '-',
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22',
                '-pix_fmt', 'yuv420p', raw_mp4,
            ],
            stdin=subprocess.PIPE,
        )
        try:
            for fi in range(f_end):
                im = render.frame_at(ep_cut, fi / ep_cut.fps)
                proc.stdin.write(im.tobytes())
        finally:
            proc.stdin.close()
            proc.wait()
        wav = os.path.join(out_dir, '_test5s_mix.wav')
        cues = [c for c in spec.auto_cues(ep_cut) if c[0] <= dur]
        m = ep_cut.cfg.get('music') or {}
        mix.mix_stereo(
            os.path.join(ep_cut.ep_dir, 'voice', 'voice.wav'),
            cues, wav, length=dur, mood=m.get('mood', 'mystery'),
            fade_in=0.05, fade_out=0.25,
        )
        mix.mux(raw_mp4, wav, out_mp4)
        for tmp in (raw_mp4, wav):
            if os.path.exists(tmp):
                os.remove(tmp)
        print(f'test5s: {dur:.1f}s preview -> {os.path.relpath(out_mp4, ROOT)} (in {time.time() - t0:.1f}s)')
        return 0

    if cmd == 'frame':
        t = float(frame_t or 0.0)
        p = os.path.join(ep.ep_dir, 'previews', f'frame_{t:05.2f}.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        render.frame_at(ep, t).save(p)
        print(p)
        return 0

    if cmd in ('preview', 'all'):
        outs, small = render.preview(ep)
        qa.run_preview_qa(ep)
        print(f'preview: {len(outs)} scenes -> {os.path.relpath(small, ROOT)}')

    ok = True
    if cmd in ('full', 'all'):
        do_render(yaml_path, ep, force=force)
    if cmd in ('full', 'all', 'sound'):
        master = do_sound(ep)
        ok = qa.check_final(ep, master)
    elif cmd == 'check':
        master = os.path.join(ep.ep_dir, 'publish', f'final_{ep.fmt}.mp4')
        ok = qa.check_final(ep, master)

    print(f'done: {cmd} in {time.time() - t0:.1f}s')
    return 0 if ok else 2


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print(__doc__)
        return 1
    yaml_path, cmd = argv[0], argv[1]
    flags = set(argv[2:])
    fmt = None
    if '--format' in argv:
        idx = argv.index('--format')
        if idx + 1 < len(argv):
            fmt = argv[idx + 1]
    frame_t = argv[2] if cmd == 'frame' and len(argv) > 2 else None
    return run_command(
        yaml_path, cmd,
        draft='--draft' in flags,
        stills='--stills' in flags,
        force='--force' in flags,
        apply='--apply' in flags,
        purge='--purge' in flags,
        format_override=fmt,
        frame_t=frame_t,
    )


if __name__ == '__main__':
    sys.exit(main())
