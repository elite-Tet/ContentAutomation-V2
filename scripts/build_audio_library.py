#!/usr/bin/env python3
"""Build Channel 2's 20-track royalty-free stereo background music library across 6 moods.

Creates warm, non-intrusive cinematic documentary/storytelling loops (felt keys, pizzicato plucks,
marimba/celesta arps, deep bass, gentle clockwork/brush rhythm, stereo widening, warm low-pass filter)
saved as compact 192 kbps stereo MP3s in `assets/music/<mood>/`.

Users can also drop ANY royalty-free .mp3/.wav tracks (YouTube Audio Library, Pixabay, etc.)
into `assets/music/<mood>/` and the shuffler picks them up automatically!
"""
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt

ROOT = Path(__file__).resolve().parent.parent
MUSIC_DIR = ROOT / 'assets' / 'music'
SR = 44100


def _note(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _lowpass(stereo, cutoff=3200.0):
    b, a = butter(3, min(0.95, cutoff / (SR * 0.5)), btype='low')
    out = np.empty_like(stereo)
    out[:, 0] = filtfilt(b, a, stereo[:, 0])
    out[:, 1] = filtfilt(b, a, stereo[:, 1])
    return out


def _warm_key(freq, dur, vel=0.22):
    """Warm felt-piano / Rhodes tone with soft attack & gentle harmonic decay."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    att = np.clip(t / 0.025, 0.0, 1.0)
    dec = np.exp(-t * (1.8 / max(0.35, dur)))
    rel = np.clip((dur - t) / 0.08, 0.0, 1.0)
    sig = (
        np.sin(2 * np.pi * freq * t)
        + 0.30 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3.5)
        + 0.10 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 6.0)
    )
    return (sig * att * dec * rel * vel).astype(np.float32)


def _pluck(freq, dur=0.45, vel=0.18):
    """Tactile marimba/pizzicato pluck for paper-cut curiosity vibes."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    att = np.clip(t / 0.006, 0.0, 1.0)
    dec = np.exp(-t * 8.5)
    sig = np.sin(2 * np.pi * freq * t) + 0.22 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 14.0)
    return (sig * att * dec * vel).astype(np.float32)


def _pad(freq, dur, vel=0.11, detune=0.4):
    """Wide lush stereo ambient pad."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.clip(t / 0.45, 0.0, 1.0) * np.clip((dur - t) / 0.55, 0.0, 1.0)
    L = (np.sin(2 * np.pi * (freq + detune) * t) + 0.25 * np.sin(2 * np.pi * (freq * 2 + detune) * t)) * env * vel
    R = (np.sin(2 * np.pi * (freq - detune) * t) + 0.25 * np.sin(2 * np.pi * (freq * 2 - detune) * t)) * env * vel
    return np.stack([L, R], axis=1).astype(np.float32)


def _tick_perc(kind, rng, vel=0.10):
    if kind == 'kick':
        n = int(0.18 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        f = 95.0 * np.exp(-t * 24.0) + 42.0
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 16.0) * vel * 1.8).astype(np.float32)
    elif kind == 'clock':
        n = int(0.05 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        return ((np.sin(2 * np.pi * 1950 * t) * 0.5 + rng.normal(0, 0.4, n)) * np.exp(-t * 85.0) * vel).astype(np.float32)
    else:  # soft brush shaker
        n = int(0.09 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        return (rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 38.0) * vel * 0.55).astype(np.float32)


def _place(buf, sig, t_sec, pan=0.0):
    i = int(round(t_sec * SR))
    if i < 0 or i >= len(buf):
        return
    if sig.ndim == 2:
        n = min(len(sig), len(buf) - i)
        buf[i:i + n] += sig[:n]
    else:
        n = min(len(sig), len(buf) - i)
        theta = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4.0
        buf[i:i + n, 0] += sig[:n] * math.cos(theta)
        buf[i:i + n, 1] += sig[:n] * math.sin(theta)


def render_track(spec, out_mp3):
    bpm = spec['bpm']
    beat = 60.0 / bpm
    bars = spec.get('bars', 16)
    chords = spec['chords']  # list of midi note lists (1 chord per 2 bars)
    dur = bars * 4 * beat
    n = int(math.ceil(dur * SR))
    buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(spec['seed'])

    for b in range(bars):
        t_bar = b * 4 * beat
        ch = chords[(b // 2) % len(chords)]
        bass_midi = ch[0] - 12

        # 1. Warm stereo pad on chord change (every 2 bars)
        if b % 2 == 0:
            for idx_n, m in enumerate(ch):
                _place(buf, _pad(_note(m), 8 * beat, vel=spec.get('pad_v', 0.085), detune=0.35 + idx_n * 0.12), t_bar)

        # 2. Deep warm bass pulse
        _place(buf, _warm_key(_note(bass_midi), 2.5 * beat, vel=spec.get('bass_v', 0.22)), t_bar, pan=0.0)
        if spec.get('bass_sync'):
            _place(buf, _warm_key(_note(bass_midi + 7), 1.4 * beat, vel=spec.get('bass_v', 0.16) * 0.75), t_bar + 2.5 * beat, pan=0.05)

        # 3. Musical arp / felt-piano motif with gentle stereo spread
        arp_mode = spec.get('arp', 'pluck')
        steps = spec.get('steps', [0, 1, 2, 3, 2, 1, 3, 2])
        for s_i, chord_i in enumerate(steps):
            t_step = t_bar + s_i * (4.0 * beat / len(steps))
            if spec.get('skip_prob', 0.0) and rng.random() < spec['skip_prob']:
                continue
            midi_n = ch[chord_i % len(ch)] + (12 if spec.get('hi_oct') and s_i % 3 == 2 else 0)
            pan = -0.45 + 0.90 * ((s_i % 4) / 3.0)
            if arp_mode == 'pluck':
                _place(buf, _pluck(_note(midi_n), dur=0.55, vel=spec.get('arp_v', 0.16)), t_step, pan=pan)
            elif arp_mode == 'felt':
                _place(buf, _warm_key(_note(midi_n), dur=1.4 * beat, vel=spec.get('arp_v', 0.14)), t_step, pan=pan)

        # 4. Subtle rhythmic texture (clock ticks, soft kick, or brush)
        perc = spec.get('perc', 'clock')
        if perc == 'clock':
            for q in range(4):
                _place(buf, _tick_perc('clock', rng, vel=0.075 if q % 2 == 0 else 0.045), t_bar + q * beat, pan=-0.25 if q % 2 == 0 else 0.25)
        elif perc == 'pulse':
            _place(buf, _tick_perc('kick', rng, vel=0.14), t_bar, pan=0.0)
            _place(buf, _tick_perc('kick', rng, vel=0.10), t_bar + 2.5 * beat, pan=0.0)
            for q in range(8):
                _place(buf, _tick_perc('brush', rng, vel=0.055), t_bar + q * 0.5 * beat, pan=0.3 if q % 2 else -0.3)
        elif perc == 'playful':
            _place(buf, _tick_perc('kick', rng, vel=0.12), t_bar, pan=0.0)
            _place(buf, _tick_perc('kick', rng, vel=0.11), t_bar + 2.0 * beat, pan=0.0)
            for q in (1, 3):
                _place(buf, _tick_perc('clock', rng, vel=0.08), t_bar + q * beat, pan=0.2)
            for q in range(8):
                _place(buf, _tick_perc('brush', rng, vel=0.05), t_bar + q * 0.5 * beat, pan=-0.35 if q % 2 else 0.35)

    # Warm analog low-pass + smooth loop crossfade + gentle normalization
    buf = _lowpass(buf, cutoff=spec.get('cutoff', 3400.0))
    xf = int(0.12 * SR)
    ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
    buf[:xf] = buf[:xf] * ramp + buf[-xf:] * (1.0 - ramp)
    buf = buf[:-xf]
    pk = float(np.max(np.abs(buf)))
    if pk > 1e-5:
        buf = buf * (0.72 / pk)

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tf:
        tmp_wav = tf.name
    try:
        wavfile.write(tmp_wav, SR, (np.clip(buf, -1.0, 1.0) * 32767.0).astype(np.int16))
        subprocess.run(
            ['ffmpeg', '-y', '-v', 'error', '-i', tmp_wav, '-c:a', 'libmp3lame', '-b:a', '192k', str(out_mp3)],
            check=True,
        )
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


CATALOG = {
    'mystery': [
        dict(name='midnight_clockwork', bpm=92, seed=101, chords=[[50, 57, 60, 64], [48, 55, 59, 62], [45, 52, 57, 60], [46, 53, 57, 62]], arp='pluck', perc='clock', cutoff=3000),
        dict(name='velvet_archive', bpm=84, seed=102, chords=[[45, 52, 55, 59], [41, 48, 52, 57], [43, 50, 55, 59], [40, 47, 52, 55]], arp='felt', perc='clock', steps=[0, 2, 1, 3], cutoff=2600),
        dict(name='paper_labyrinth', bpm=98, seed=103, chords=[[52, 59, 62, 66], [48, 55, 59, 64], [47, 54, 59, 62], [50, 57, 62, 66]], arp='pluck', perc='pulse', hi_oct=True, skip_prob=0.15, cutoff=3200),
        dict(name='lantern_clues', bpm=88, seed=104, chords=[[48, 55, 58, 62], [44, 51, 55, 60], [46, 53, 58, 62], [43, 50, 55, 58]], arp='pluck', perc='clock', bass_sync=True, cutoff=2800),
    ],
    'tension': [
        dict(name='ticking_vault', bpm=104, seed=201, chords=[[45, 52, 53, 57], [46, 53, 57, 60], [45, 52, 55, 58], [44, 52, 56, 59]], arp='pluck', perc='pulse', bass_sync=True, cutoff=2500),
        dict(name='shadow_ledger', bpm=90, seed=202, chords=[[48, 55, 56, 62], [47, 53, 56, 62], [48, 55, 58, 63], [43, 50, 53, 59]], arp='felt', perc='clock', steps=[0, 1, 0, 2, 3, 1], cutoff=2200),
        dict(name='rising_pressure', bpm=112, seed=203, chords=[[50, 57, 58, 64], [51, 58, 62, 65], [50, 57, 60, 65], [49, 55, 60, 64]], arp='pluck', perc='pulse', arp_v=0.19, cutoff=2900),
    ],
    'wonder': [
        dict(name='golden_observatory', bpm=96, seed=301, chords=[[53, 57, 60, 64], [55, 59, 62, 67], [57, 60, 64, 67], [55, 60, 62, 67]], arp='pluck', perc='clock', hi_oct=True, cutoff=4200),
        dict(name='starlight_mechanism', bpm=86, seed=302, chords=[[48, 55, 60, 64], [50, 57, 62, 66], [52, 59, 64, 67], [55, 62, 66, 69]], arp='felt', perc='none', steps=[0, 1, 2, 3, 2, 3], cutoff=3800),
        dict(name='horizon_scale', bpm=100, seed=303, chords=[[55, 59, 62, 66], [57, 61, 64, 69], [59, 62, 66, 69], [52, 59, 62, 66]], arp='pluck', perc='playful', hi_oct=True, cutoff=4400),
        dict(name='curious_orbit', bpm=92, seed=304, chords=[[50, 57, 62, 66], [55, 59, 62, 66], [57, 61, 64, 69], [54, 57, 61, 66]], arp='pluck', perc='clock', skip_prob=0.12, cutoff=4000),
    ],
    'dramatic': [
        dict(name='empire_turning', bpm=82, seed=401, chords=[[48, 55, 58, 62], [46, 53, 58, 62], [44, 51, 55, 60], [43, 50, 55, 59]], arp='felt', perc='pulse', bass_v=0.28, pad_v=0.12, cutoff=2800),
        dict(name='iron_pendulum', bpm=94, seed=402, chords=[[45, 52, 57, 60], [43, 50, 55, 59], [41, 48, 53, 57], [40, 47, 52, 56]], arp='felt', perc='pulse', bass_sync=True, bass_v=0.27, cutoff=2700),
        dict(name='cathedral_scale', bpm=76, seed=403, chords=[[50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 61]], arp='felt', perc='clock', pad_v=0.13, cutoff=3000),
    ],
    'playful': [
        dict(name='dry_wit_bounce', bpm=110, seed=501, chords=[[55, 59, 62, 66], [57, 60, 64, 67], [50, 57, 60, 66], [55, 59, 62, 67]], arp='pluck', perc='playful', bass_sync=True, cutoff=4500),
        dict(name='paper_tinkerer', bpm=116, seed=502, chords=[[48, 52, 55, 59], [53, 57, 60, 64], [50, 53, 57, 60], [55, 59, 62, 65]], arp='pluck', perc='playful', hi_oct=True, cutoff=4600),
        dict(name='coffee_paradox', bpm=106, seed=503, chords=[[50, 54, 57, 61], [55, 59, 62, 66], [52, 55, 59, 62], [57, 61, 64, 67]], arp='pluck', perc='playful', skip_prob=0.1, cutoff=4300),
    ],
    'ambient': [
        dict(name='warm_study_dust', bpm=74, seed=601, chords=[[48, 55, 59, 64], [45, 52, 57, 60], [41, 48, 52, 57], [43, 50, 55, 59]], arp='felt', perc='none', steps=[0, 2, 1, 3], pad_v=0.12, cutoff=2600),
        dict(name='parchment_drift', bpm=72, seed=602, chords=[[50, 57, 60, 64], [53, 57, 60, 64], [48, 55, 59, 62], [55, 59, 62, 67]], arp='felt', perc='none', steps=[0, 3, 1, 2], pad_v=0.12, cutoff=2500),
        dict(name='quiet_horizon', bpm=78, seed=603, chords=[[45, 52, 56, 59], [52, 56, 59, 64], [48, 55, 59, 64], [50, 57, 62, 64]], arp='felt', perc='none', steps=[0, 1, 2, 3], pad_v=0.11, cutoff=2700),
    ],
}


def main():
    total = 0
    for mood, tracks in CATALOG.items():
        for sp in tracks:
            out = MUSIC_DIR / mood / f"{sp['name']}.mp3"
            render_track(sp, out)
            total += 1
            print(f'  [ok] {mood}/{out.name} ({out.stat().st_size // 1024} KB)')

    readme = MUSIC_DIR / 'README.md'
    readme.write_text(
        '# Channel 2 Background Music Pool (Auto-Shuffled)\n\n'
        '6 mood folders with 20 bundled stereo loops (`mystery`, `tension`, `wonder`, `dramatic`, `playful`, `ambient`).\n\n'
        '## Adding More Songs\n'
        'Just drop any royalty-free `.mp3`, `.wav`, or `.m4a` track (e.g., YouTube Audio Library, Pixabay, Uppbeat) '
        'into the matching mood folder. `engine/sfx.py` automatically discovers and shuffles all tracks while avoiding '
        'recent repeats via `brand/memory/audio_history.json`!\n',
        encoding='utf-8',
    )
    print(f'== Built {total} stereo music tracks across {len(CATALOG)} moods in {MUSIC_DIR}')


if __name__ == '__main__':
    main()
