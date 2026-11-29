"""Categorized & Auto-Shuffling SFX Pool + Multi-Mood Stereo Music Shuffler.

Features:
- 12 curated SFX pools across all 79 recorded clips (`paper`, `whoosh`, `impact`, `pop`,
  `click`, `tick`, `reveal`, `riser`, `tension`, `comedy`, `ambience`, `transition`)
- No-repeat deck shuffling + subtle ±4% pitch/speed micro-variation so repeated hits never sound robotic
- Anti-repeat stereo music shuffler across `assets/music/<mood>/` (tracks recent picks in
  `brand/memory/audio_history.json`) + smooth multi-mood crossfades mid-video!
"""
import json
import os
import random
import subprocess
from pathlib import Path

import numpy as np

from . import ASSETS_DIR, BRAND_DIR

SR = 48000
LIB_DIR = os.path.join(ASSETS_DIR, 'sfx', 'lib')
MUSIC_DIR = os.path.join(ASSETS_DIR, 'music')
HISTORY_FILE = os.path.join(BRAND_DIR, 'memory', 'audio_history.json')

# 12 Categorized SFX Shuffle Pools (mapped to real clips in assets/sfx/lib/)
SFX_POOLS = {
    'paper':      ['paper_land', 'paper_fold', 'page_turn', 'page_flips', 'box_unfold', 'paper_swirl', 'paper_rain', 'ticket'],
    'whoosh':     ['swoosh_in', 'whoosh_close', 'air_rush', 'whip_whoosh', 'flyby', 'plane_whoosh', 'zip', 'zip_away'],
    'impact':     ['stamp', 'drawer_thud', 'board_slam', 'lid_slam', 'box_burst', 'stone_answer', 'ball_knock', 'sneaker_land'],
    'pop':        ['pop', 'catch', 'chalk_tap', 'tap', 'glass_set', 'spark_snap'],
    'click':      ['button_click', 'shutter', 'stapler', 'padlock', 'mail_clank', 'typing', 'machine_turn'],
    'tick':       ['tick', 'needle_tick', 'geiger_click', 'brass_ring'],
    'reveal':     ['reveal', 'chime_ok', 'glint', 'bell_ding', 'ring_align', 'field_bloom', 'glow_swell'],
    'riser':      ['spin_rise', 'suck_up', 'vortex', 'inflate', 'glow_swell'],
    'tension':    ['cavity_hum', 'stone_rumble', 'box_rumble', 'stone_shift', 'desert_wind', 'scan', 'glitch', 'calc_glitch'],
    'comedy':     ['boing', 'cartoon_scram', 'accordion', 'gull_squawk', 'box_meow', 'fry_shake'],
    'ambience':   ['desert_wind', 'cavity_hum', 'gull_call', 'wing_flaps', 'feet_planks', 'van', 'wheel'],
    'writing':    ['scribble', 'pencil_circle', 'typing', 'chalk_tap', 'coins', 'magnet_slide'],
    'transition': ['paper_fold', 'page_turn', 'swoosh_in', 'air_rush', 'glint', 'paper_swirl', 'whoosh_close', 'zip'],
}

_DECKS = {}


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


def _pitch_vary(x, factor):
    """Subtle resampling micro-variation (±4%) so repeated SFX feel organic and handcrafted."""
    if abs(factor - 1.0) < 0.003 or len(x) < 64:
        return x
    n_out = max(32, int(round(len(x) / factor)))
    idx = np.linspace(0, len(x) - 1, n_out, dtype=np.float32)
    return np.interp(idx, np.arange(len(x), dtype=np.float32), x).astype(np.float32)


def _draw_from_pool(pool_name, seed=None):
    """Deck-shuffle draw: plays every available clip in a pool once before reshuffling."""
    cands = [n for n in SFX_POOLS.get(pool_name, []) if _find_lib(n)]
    if not cands:
        return None
    deck = _DECKS.get(pool_name)
    if not deck:
        deck = list(cands)
        rng = random.Random(seed) if seed is not None else random.Random()
        rng.shuffle(deck)
        _DECKS[pool_name] = deck
    return deck.pop()


# --- Procedural synth fallbacks ---
def _synth_pop(dur=0.14):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    phase = 2 * np.pi * np.cumsum(280.0 * np.exp(t * 14.0)) / SR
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


def _synth_riser(dur=0.85):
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


def _synth_chime(dur=0.8):
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    sig = np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t) + 0.25 * np.sin(2 * np.pi * 1760 * t)
    return (sig * np.exp(-t * 5.2) * 0.35).astype(np.float32)


def _normalize_sfx(x, target_rms=0.25, max_peak=0.88):
    """Normalize quiet recorded Foley clips (like paper/tick) to crisp broadcast stem level (~ -12 dBFS RMS)."""
    if len(x) < 16:
        return x
    # Compute active RMS (above 5% of peak) so long trailing silence doesn't distort loudness
    pk = float(np.max(np.abs(x)))
    if pk < 1e-5:
        return x
    active = x[np.abs(x) > pk * 0.05]
    rms = float(np.sqrt(np.mean(active * active))) if len(active) else pk * 0.3
    gain = min(14.0, target_rms / max(1e-5, rms))
    out = x * gain
    npk = float(np.max(np.abs(out)))
    if npk > max_peak:
        out = out * (max_peak / npk)
    return out.astype(np.float32)


def make(name, vary=True, **kw):
    """Resolve an exact SFX name OR a shuffled pool name (`paper`, `whoosh`, `impact`, `transition`, etc.)."""
    chosen = name
    if name.startswith('transition:'):
        chosen = _draw_from_pool('transition') or 'whoosh'
    elif name.startswith('pool:'):
        chosen = _draw_from_pool(name.split(':', 1)[1]) or 'pop'
    elif name in SFX_POOLS and not name.startswith('lib:'):
        # Always shuffle when a category name is given (e.g. `paper`, `whoosh`, `impact`, `reveal`, `pop`, `click`, `tick`)
        chosen = _draw_from_pool(name) or name

    p = _find_lib(chosen)
    if p is not None:
        arr = _load_clip(p, mono=True)
        if 'dur' in kw and kw['dur']:
            arr = arr[:int(float(kw['dur']) * SR)]
        if vary:
            arr = _pitch_vary(arr, random.uniform(0.96, 1.04))
        return _normalize_sfx(arr)

    synths = {
        'pop': _synth_pop,
        'boom': _synth_boom,
        'stamp': _synth_stamp,
        'riser': _synth_riser,
        'whoosh': _synth_whoosh,
        'thud': _synth_stamp,
        'chime': _synth_chime,
    }
    arr = synths.get(chosen, _synth_pop)(**{k: v for k, v in kw.items() if k in ('dur', 'up')})
    return _pitch_vary(arr, random.uniform(0.97, 1.03)) if vary else arr


# --- Anti-Repeat Multi-Mood Stereo Music Shuffler ---
def _load_audio_history():
    if os.path.exists(HISTORY_FILE):
        try:
            return json.load(open(HISTORY_FILE, encoding='utf-8'))
        except Exception:
            pass
    return {'recent_music': []}


def _record_music(rel_track):
    hist = _load_audio_history()
    rec = [x for x in hist.get('recent_music', []) if x != rel_track]
    rec.append(rel_track)
    hist['recent_music'] = rec[-8:]
    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(hist, f, indent=2)


def list_music(mood=None):
    """List available stereo music tracks in assets/music/<mood>/ (or across all moods if mood is None/any)."""
    out = []
    if not os.path.isdir(MUSIC_DIR):
        return out
    moods = [mood] if (mood and mood != 'any') else sorted(os.listdir(MUSIC_DIR))
    for m in moods:
        mdir = os.path.join(MUSIC_DIR, m)
        if not os.path.isdir(mdir):
            continue
        for fn in sorted(os.listdir(mdir)):
            if fn.lower().endswith(('.mp3', '.wav', '.m4a', '.ogg')):
                out.append(os.path.join(mdir, fn))
    return out


def pick_music_track(mood='mystery', shuffle=True, seed=None):
    """Pick a stereo music track from assets/music/<mood>/ avoiding the last 5 used tracks."""
    tracks = list_music(mood) or list_music(None)
    if not tracks:
        return None
    if not shuffle and seed is not None:
        return tracks[int(seed) % len(tracks)]
    recent = set(_load_audio_history().get('recent_music', []))
    fresh = [t for t in tracks if os.path.relpath(t, MUSIC_DIR) not in recent]
    pool = fresh or tracks
    rng = random.Random(seed) if seed is not None else random.Random()
    pick = rng.choice(pool)
    _record_music(os.path.relpath(pick, MUSIC_DIR))
    print(f'  music: picked {os.path.relpath(pick, MUSIC_DIR)} (from {len(tracks)} in {mood})')
    return pick


def stereo_music_bed(dur, mood='mystery', seed=None, shuffle=True, switches=None):
    """Build a stereo music bed for `dur` seconds, with optional mid-video mood switches + smooth crossfades."""
    need = int(round(dur * SR))

    def _tile_mood(m_name, s_seed):
        tr = pick_music_track(m_name, shuffle=shuffle, seed=s_seed)
        if tr:
            st = _load_clip(tr, mono=False)
            reps = int(np.ceil(need / max(1, len(st))))
            return np.tile(st, (reps, 1))[:need]
        # Minimal warm fallback if assets/music is completely empty
        t = np.arange(need, dtype=np.float32) / SR
        sig = 0.08 * np.sin(2 * np.pi * 146.83 * t)
        return np.stack([sig, sig], axis=1).astype(np.float32)

    base = _tile_mood(mood, seed)
    if not switches:
        return base

    # Equal-power crossfade (1.4s) into each subsequent mood segment
    xf_n = int(1.4 * SR)
    for k, sw in enumerate(sorted(switches, key=lambda x: x[0])):
        t_sw, new_mood = float(sw[0]), sw[1]
        i0 = int(round(t_sw * SR))
        if i0 <= 0 or i0 >= need:
            continue
        nxt = _tile_mood(new_mood, (seed + k + 1) if seed is not None else None)
        xa = max(0, i0 - xf_n // 2)
        xb = min(need, xa + xf_n)
        span = xb - xa
        if span > 1:
            ang = np.linspace(0.0, np.pi / 2.0, span, dtype=np.float32)[:, None]
            base[xa:xb] = base[xa:xb] * np.cos(ang) + nxt[xa:xb] * np.sin(ang)
        if xb < need:
            base[xb:] = nxt[xb:]
    return base
