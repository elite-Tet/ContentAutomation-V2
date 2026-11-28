"""SFX library loader + procedural synth SFX + stereo mood music beds."""
import os
import subprocess

import numpy as np

from . import ASSETS_DIR

SR = 48000
LIB_DIR = os.path.join(ASSETS_DIR, 'sfx', 'lib')
MUSIC_DIR = os.path.join(ASSETS_DIR, 'music')


def _load_clip(path, mono=True):
    ch = '1' if mono else '2'
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', path, '-ac', ch, '-ar', str(SR), '-f', 'f32le', '-'],
        capture_output=True, check=True,
    ).stdout
    arr = np.frombuffer(raw, np.float32).copy()
    return arr if mono else arr.reshape(-1, 2)


def _find_lib(name):
    clean = name[4:] if name.startswith('lib:') else name
    for ext in ('.mp3', '.wav', '.m4a', '.ogg'):
        p = os.path.join(LIB_DIR, clean + ext)
        if os.path.exists(p):
            return p
    return None


def _synth_pop(dur=0.14):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    freq = 280.0 * np.exp(t * 14.0)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return (np.sin(phase) * np.exp(-t * 28.0) * 0.7).astype(np.float32)


def _synth_boom(dur=0.95):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    rng = np.random.default_rng(7)
    sub = np.sin(2 * np.pi * np.cumsum(110.0 * np.exp(-t * 4.5) + 38.0) / SR) * np.exp(-t * 4.2)
    punch = np.sin(2 * np.pi * 420.0 * t) * np.exp(-t * 32.0) * 0.45
    noise = rng.normal(0, 1, len(t)).astype(np.float32) * np.exp(-t * 9.0) * 0.25
    return np.clip((sub + punch + noise) * 0.8, -1, 1).astype(np.float32)


def _synth_stamp(dur=0.28):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    rng = np.random.default_rng(13)
    thump = np.sin(2 * np.pi * 140.0 * np.exp(-t * 12.0) * t) * np.exp(-t * 16.0)
    slap = rng.normal(0, 1, len(t)).astype(np.float32) * np.exp(-t * 38.0) * 0.55
    return np.clip((thump * 0.7 + slap) * 0.85, -1, 1).astype(np.float32)


def _synth_riser(dur=0.9):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    u = t / max(1e-5, dur)
    rng = np.random.default_rng(21)
    tone = np.sin(2 * np.pi * np.cumsum(160.0 + 950.0 * (u ** 2.4)) / SR)
    air = rng.normal(0, 1, len(t)).astype(np.float32) * 0.25
    return ((tone * 0.5 + air) * (u ** 2.2) * 0.65).astype(np.float32)


def _synth_whoosh(dur=0.42, up=True):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    u = t / max(1e-5, dur)
    rng = np.random.default_rng(31)
    env = np.sin(np.pi * u) ** 1.5
    f = (240 + 720 * u) if up else (960 - 720 * u)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25 + rng.normal(0, 1, len(t)).astype(np.float32) * 0.4
    return (sig * env * 0.55).astype(np.float32)


def _synth_click(dur=0.06):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    return (np.sin(2 * np.pi * 1650.0 * t) * np.exp(-t * 95.0) * 0.65).astype(np.float32)


def _synth_chime(dur=0.8):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    sig = np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t) + 0.25 * np.sin(2 * np.pi * 1760 * t)
    return (sig * np.exp(-t * 5.2) * 0.35).astype(np.float32)


def _synth_transition(idx=0, dur=0.45):
    modes = [
        lambda: _synth_whoosh(dur, up=True) * 0.65,
        lambda: _synth_whoosh(dur * 1.1, up=False) * 0.6,
        lambda: _synth_chime(dur * 1.2) * 0.5,
        lambda: _synth_pop(0.18) * 0.7,
    ]
    return modes[int(idx) % len(modes)]()


def make(name, **kw):
    """Return a mono float32 48kHz numpy array for any library clip or synth SFX name."""
    if name.startswith('transition:'):
        idx = int(name.split(':', 1)[1])
        # Prefer soft library clips if present
        soft_choices = ['paper_fold', 'air_rush', 'swoosh_in', 'glint']
        p = _find_lib(soft_choices[idx % len(soft_choices)])
        return _load_clip(p, mono=True) if p else _synth_transition(idx)

    p = _find_lib(name)
    if p is not None:
        arr = _load_clip(p, mono=True)
        if 'dur' in kw and kw['dur']:
            arr = arr[:int(float(kw['dur']) * SR)]
        return arr

    synths = {
        'pop': _synth_pop,
        'boom': _synth_boom,
        'stamp': _synth_stamp,
        'riser': _synth_riser,
        'whoosh': _synth_whoosh,
        'thud': _synth_stamp,
        'click': _synth_click,
        'chime': _synth_chime,
        'paper_land': _synth_stamp,
    }
    fn = synths.get(name, _synth_pop)
    return fn(**{k: v for k, v in kw.items() if k in ('dur', 'up')})


def stereo_music_bed(dur, mood='mystery', seed=1):
    """Load a royalty-free stereo stem from assets/music/<mood>/ if available, else synthesize a warm stereo pad."""
    mdir = os.path.join(MUSIC_DIR, mood)
    if os.path.isdir(mdir):
        tracks = sorted(fn for fn in os.listdir(mdir) if fn.endswith(('.mp3', '.wav', '.m4a')))
        if tracks:
            st = _load_clip(os.path.join(mdir, tracks[seed % len(tracks)]), mono=False)
            need = int(dur * SR)
            reps = int(np.ceil(need / max(1, len(st))))
            return np.tile(st, (reps, 1))[:need]

    # Synthesize atmospheric stereo cinema bed tailored to Channel 2 moods
    mood_chords = {
        'mystery':  [(146.83, 220.00, 261.63, 329.63), (130.81, 196.00, 246.94, 293.66)],  # Dm9 -> Cmaj9
        'tension':  [(110.00, 164.81, 196.00, 233.08), (116.54, 174.61, 207.65, 261.63)],  # Am(b9) -> Bbm
        'wonder':   [(174.61, 220.00, 261.63, 329.63), (196.00, 246.94, 293.66, 392.00)],  # Fmaj7 -> G6
        'dramatic': [(130.81, 196.00, 233.08, 293.66), (116.54, 174.61, 220.00, 261.63)],  # Cm9 -> Bbmaj7
        'upbeat':   [(196.00, 246.94, 293.66, 369.99), (220.00, 277.18, 329.63, 440.00)],  # Gmaj7 -> A
    }
    chords = mood_chords.get(mood, mood_chords['mystery'])
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    bar = 4.0
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    for b_idx in range(int(np.ceil(dur / bar))):
        i0 = int(b_idx * bar * SR)
        i1 = min(n, int((b_idx + 1) * bar * SR))
        if i1 <= i0:
            break
        tb = t[i0:i1] - b_idx * bar
        env = np.clip(tb / 0.35, 0, 1) * np.clip((bar - tb) / 0.45, 0, 1)
        chord = chords[b_idx % len(chords)]
        # Warm stereo detuned pad + gentle rhythmic clock pulse
        pulse = 0.78 + 0.22 * np.sin(2 * np.pi * 1.0 * tb)
        for idx_f, freq in enumerate(chord):
            det = 0.35 * (1 if idx_f % 2 == 0 else -1)
            left[i0:i1] += np.sin(2 * np.pi * (freq + det) * tb) * env * pulse * (0.22 / len(chord))
            right[i0:i1] += np.sin(2 * np.pi * (freq - det) * tb) * env * pulse * (0.22 / len(chord))

    return np.stack([left, right], axis=1).astype(np.float32)
