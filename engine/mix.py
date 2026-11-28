"""True Stereo 48kHz Audio Mixer (voice center, X-panned SFX, voice-ducked stereo music) + two-pass -14 LUFS mux."""
import json
import math
import os
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

SR = 48000


def load_audio_mono(path, sr=SR):
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.float32).copy()


def load_audio_stereo(path, sr=SR):
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', path, '-ac', '2', '-ar', str(sr), '-f', 'f32le', '-'],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def save_wav(path, x, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    arr = np.asarray(x, np.float32)
    wavfile.write(path, sr, (np.clip(arr, -1.0, 1.0) * 32767.0).astype(np.int16))


def db(g):
    return 10.0 ** (float(g) / 20.0)


def _pan_gains(pan):
    """Constant-power stereo panning: pan in [-1.0 (left), +1.0 (right)]."""
    p = max(-1.0, min(1.0, float(pan)))
    theta = (p + 1.0) * math.pi / 4.0
    return math.cos(theta), math.sin(theta)


def _place_stereo(bus, mono_x, t_sec, gain=1.0, pan=0.0):
    i = int(round(t_sec * SR))
    if i >= len(bus):
        return
    if i < 0:
        mono_x, i = mono_x[-i:], 0
    n = min(len(mono_x), len(bus) - i)
    if n <= 0:
        return
    gl, gr = _pan_gains(pan)
    bus[i:i + n, 0] += mono_x[:n] * (gain * gl)
    bus[i:i + n, 1] += mono_x[:n] * (gain * gr)


def _envelope(mono, win=0.03):
    n = max(1, int(win * SR))
    return np.sqrt(np.convolve(mono * mono, np.ones(n, np.float32) / n, 'same'))


def _duck_curve(voice_mono, duck_db=-10.5, thr=0.02, attack=0.05, release=0.42):
    e = _envelope(voice_mono)
    target = np.where(e > thr, db(duck_db), 1.0).astype(np.float32)
    blk = int(0.01 * SR)
    nb = len(target) // blk + 1
    tb = np.array([target[i * blk:(i + 1) * blk].min() if i * blk < len(target) else 1.0 for i in range(nb)])
    g = np.empty(nb, np.float32)
    cur = 1.0
    ka, kr = 1.0 - math.exp(-0.01 / attack), 1.0 - math.exp(-0.01 / release)
    for i, v in enumerate(tb):
        cur += (v - cur) * (ka if v < cur else kr)
        g[i] = cur
    return np.repeat(g, blk)[:len(target)]


def _stereo_reverb(st, size=0.45, wet=0.14):
    n = int(size * SR)
    out = np.empty_like(st)
    for ch, seed in ((0, 101), (1, 202)):
        rng = np.random.default_rng(seed)
        ir = rng.normal(0, 1, n).astype(np.float32) * np.exp(-np.linspace(0, 7.5, n, dtype=np.float32))
        ir[0] = 0.0
        ir /= max(1e-6, float(np.sqrt((ir * ir).sum())))
        out[:, ch] = st[:, ch] * (1.0 - wet) + fftconvolve(st[:, ch], ir)[:len(st)] * wet
    return out


def mix_stereo(voice_wav, cues, out_wav, length=None, mood='mystery', music_file=None,
               music_db=-15.0, duck_db=-10.5, sfx_db=0.0, dip_before_boom=0.35,
               music_seed=None, music_shuffle=True, music_switches=None,
               fade_in=0.05, fade_out=0.05):
    """Mix centered voice + X-panned stereo SFX + voice-ducked stereo music bed (with optional mood switches)."""
    from . import sfx as SFX

    voice = load_audio_mono(voice_wav)
    total = float(length or (len(voice) / SR))
    N = int(round(total * SR))

    v_mono = np.zeros(N, np.float32)
    v_mono[:min(N, len(voice))] = voice[:N]
    v_bus = np.stack([v_mono, v_mono], axis=1)

    fx_bus = np.zeros((N, 2), np.float32)
    booms = []
    for c in cues:
        t, what, g_db = c[0], c[1], c[2]
        pan = c[3] if len(c) > 3 else 0.0
        kw = c[4] if len(c) > 4 else {}
        clip = SFX.make(what, **kw) if isinstance(what, str) else np.asarray(what, np.float32)
        if what == 'riser':
            t = t - len(clip) / SR
        if what in ('boom', 'impact'):
            booms.append(t)
        _place_stereo(fx_bus, clip, t, gain=db(g_db + sfx_db), pan=pan)

    fx_bus = _stereo_reverb(fx_bus, size=0.45, wet=0.13)

    if music_file and os.path.exists(music_file):
        m_st = load_audio_stereo(music_file)
        reps = int(np.ceil(N / max(1, len(m_st))))
        m_bus = np.tile(m_st, (reps, 1))[:N]
    else:
        m_bus = SFX.stereo_music_bed(
            total + 0.5, mood=mood, seed=music_seed, shuffle=music_shuffle, switches=music_switches,
        )[:N]

    g = _duck_curve(v_mono, duck_db=duck_db)
    for bt in booms:
        a, b = int((bt - dip_before_boom) * SR), int(bt * SR)
        if 0 <= a < b <= N:
            g[a:b] *= np.linspace(1.0, 0.15, b - a, dtype=np.float32)
            rec = min(N - b, int(0.75 * SR))
            g[b:b + rec] *= np.linspace(0.15, 1.0, rec, dtype=np.float32)

    # Edge fades (0.05s for seamless loops, 0.8-2.0s for non-looping long-form)
    fi = min(N, int(fade_in * SR))
    fo = min(N, int(fade_out * SR))
    if fi > 1:
        g[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        g[N - fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    m_bus = m_bus * (g[:, None] * db(music_db))
    master = v_bus + fx_bus + m_bus
    peak = float(np.max(np.abs(master)))
    if peak > 0.96:
        master = master * (0.96 / peak)
    save_wav(out_wav, master)
    return out_wav


def mux(video_mp4, audio_wav, out_mp4, lufs=-14.0, true_peak=-1.0):
    """Two-pass EBU R128 loudness-normalized stereo mux -> H.264/AAC MP4 (+faststart)."""
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    # Pass 1: measure loudness
    p1 = subprocess.run(
        [
            'ffmpeg', '-hide_banner', '-i', audio_wav,
            '-af', f'loudnorm=I={lufs}:TP={true_peak}:LRA=11:print_format=json',
            '-f', 'null', '-',
        ],
        capture_output=True, text=True, check=True,
    )
    js_txt = p1.stderr[p1.stderr.rfind('{'):p1.stderr.rfind('}') + 1]
    stats = json.loads(js_txt)
    ln_filter = (
        f"loudnorm=I={lufs}:TP={true_peak}:LRA=11:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    subprocess.run(
        [
            'ffmpeg', '-y', '-v', 'error',
            '-i', video_mp4, '-i', audio_wav,
            '-map', '0:v:0', '-map', '1:a:0',
            '-c:v', 'copy',
            '-af', ln_filter,
            '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', str(SR),
            '-shortest', '-movflags', '+faststart',
            out_mp4,
        ],
        check=True,
    )
    return out_mp4


def export_mobile(master_mp4, mobile_mp4, max_mb=28.0):
    """Produce a phone-friendly copy (< 30 MB) for instant transfer."""
    os.makedirs(os.path.dirname(os.path.abspath(mobile_mp4)), exist_ok=True)
    size_mb = os.path.getsize(master_mp4) / (1024 * 1024)
    if size_mb <= max_mb:
        import shutil
        shutil.copy2(master_mp4, mobile_mp4)
        return mobile_mp4
    subprocess.run(
        [
            'ffmpeg', '-y', '-v', 'error', '-i', master_mp4,
            '-c:v', 'libx264', '-crf', '24', '-preset', 'slow', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', mobile_mp4,
        ],
        check=True,
    )
    return mobile_mp4
