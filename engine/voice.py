"""Pluggable TTS narration engine:
- `voicestudio` (local on-device VoiceStudio CLI voice cloning + expressive --instruct, ZERO cloud cost)
- `edge`        (free Microsoft Edge neural voices with native word timestamps)
- `elevenlabs`  (optional API key via .env)
- `openai`      (optional API key via .env)
- `mock`        (offline synthetic cadence for CI tests)
"""
import asyncio
import json
import os
import re
import shutil
import subprocess

import numpy as np

from .mix import SR, load_audio_mono, save_wav

DEFAULT_VOICE = 'en-US-BrianNeural'
DEFAULT_RATE = '+4%'
DEFAULT_PITCH = '+0Hz'
VOICESTUDIO_DEFAULT_BIN = '/Applications/VoiceStudio.app/Contents/Resources/cli/voicestudio'


def find_voicestudio():
    for cand in (
        os.environ.get('VOICESTUDIO_BIN', ''),
        VOICESTUDIO_DEFAULT_BIN,
        shutil.which('voicestudio') or '',
    ):
        if cand and os.path.exists(cand):
            return cand
    return None


def _rate_to_speed(rate):
    """Convert '+10%' / '-5%' / 1.05 into a VoiceStudio float speed multiplier."""
    if rate is None:
        return 1.0
    if isinstance(rate, (int, float)):
        return max(0.5, min(2.0, float(rate)))
    s = str(rate).strip()
    if s.endswith('%'):
        try:
            pct = float(s[:-1])
            return max(0.5, min(2.0, 1.0 + pct / 100.0))
        except ValueError:
            return 1.0
    try:
        return max(0.5, min(2.0, float(s)))
    except ValueError:
        return 1.0


async def _edge_tts_stream(text, voice, rate, pitch, path):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary='WordBoundary')
    words = []
    with open(path, 'wb') as f:
        async for ch in c.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'WordBoundary':
                words.append(dict(
                    w=ch['text'],
                    start=ch['offset'] / 1e7,
                    end=(ch['offset'] + ch['duration']) / 1e7,
                ))
    return words


def _tts_edge(text, path, voice, rate, pitch, retries=3):
    for k in range(retries):
        try:
            return asyncio.run(_edge_tts_stream(text, voice, rate, pitch, path))
        except Exception:
            if k == retries - 1:
                raise


def _tts_voicestudio(text, path, voice, rate='+0%', instruct='', speed=None, seed=None, engine_id=None, retries=2):
    """Synthesize speech using local VoiceStudio.app CLI (supports cloned voices + --instruct emotion)."""
    vs = find_voicestudio()
    if not vs:
        raise RuntimeError('VoiceStudio CLI not found. Install VoiceStudio.app or set VOICESTUDIO_BIN.')

    wav_path = path if path.endswith('.wav') else os.path.splitext(path)[0] + '.wav'
    spd = float(speed) if speed is not None else _rate_to_speed(rate)

    last_err = ''
    use_instruct = bool(instruct)
    for attempt in range(retries + 1):
        run_cmd = [vs, 'speak', '--voice', str(voice), '-o', wav_path, '--overwrite', '--json']
        if abs(spd - 1.0) > 0.01:
            run_cmd += ['--speed', f'{spd:.2f}']
        if use_instruct and instruct:
            run_cmd += ['--instruct', str(instruct)]
        if seed is not None:
            run_cmd += ['--seed', str(int(seed))]
        if engine_id:
            run_cmd += ['--engine', str(engine_id)]
        run_cmd.append(text)

        r = subprocess.run(run_cmd, capture_output=True, text=True, timeout=300)
        if r.returncode == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 1000:
            words = _voicestudio_transcribe_words(vs, wav_path)
            return wav_path, words
        last_err = (r.stderr or r.stdout or '').strip()
        if 'unsupported instruct' in last_err.lower() and use_instruct:
            # Cloned voices / OmniVoice only accept specific tokens; retry cleanly without --instruct
            use_instruct = False
            continue
        if 'not running' in last_err.lower() or 'connection refused' in last_err.lower():
            raise RuntimeError(
                'VoiceStudio backend is not running at http://127.0.0.1:3900. '
                'Open VoiceStudio.app once and retry.'
            )
    raise RuntimeError(f'VoiceStudio speak failed: {last_err[:300]}')


def _voicestudio_transcribe_words(vs_bin, wav_path):
    """Run local VoiceStudio Whisper MLX (--json verbose_json) for accurate segment/word timestamps."""
    try:
        r = subprocess.run(
            [vs_bin, '--json', 'transcribe', wav_path, '--format', 'verbose_json'],
            capture_output=True, text=True, timeout=120,
        )
        if r.returncode != 0:
            return []
        data = json.loads(r.stdout)
        words = []
        if isinstance(data, dict):
            for w in data.get('words') or []:
                txt = (w.get('word') or w.get('text') or '').strip()
                if txt:
                    words.append(dict(w=txt, start=float(w.get('start', 0.0)), end=float(w.get('end', 0.0))))
            if not words:
                for seg in data.get('segments') or []:
                    if seg.get('words'):
                        for w in seg['words']:
                            txt = (w.get('word') or w.get('text') or '').strip()
                            if txt:
                                words.append(dict(w=txt, start=float(w.get('start', 0.0)), end=float(w.get('end', 0.0))))
                    elif seg.get('text'):
                        s0, s1 = float(seg.get('start', 0.0)), float(seg.get('end', 0.0))
                        seg_w = _proportional_words(seg['text'], max(0.05, s1 - s0))
                        for w in seg_w:
                            words.append(dict(w=w['w'], start=round(s0 + w['start'], 3), end=round(s0 + w['end'], 3)))
        return words
    except Exception:
        return []


def _tts_elevenlabs(text, path, voice):
    api_key = os.environ.get('ELEVENLABS_API_KEY')
    if not api_key:
        raise RuntimeError('ELEVENLABS_API_KEY not set in .env or environment.')
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=api_key)
    audio = client.text_to_speech.convert(
        voice_id=voice,
        text=text,
        model_id='eleven_multilingual_v2',
        output_format='mp3_44100_128',
    )
    with open(path, 'wb') as f:
        for chunk in audio:
            f.write(chunk)
    return []


def _tts_openai(text, path, voice):
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        raise RuntimeError('OPENAI_API_KEY not set in .env or environment.')
    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    resp = client.audio.speech.create(model='gpt-4o-mini-tts', voice=voice or 'onyx', input=text)
    resp.stream_to_file(path)
    return []


def _tts_mock(text, path):
    toks = [t for t in text.split() if t.strip()]
    dur = max(0.8, len(toks) * 0.34)
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.clip(np.sin(np.pi * t / dur) * 2.5, 0, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * 3.5 * t))
    sig = 0.08 * env * np.sin(2 * np.pi * 220.0 * t)
    wav_p = path if path.endswith('.wav') else os.path.splitext(path)[0] + '.wav'
    save_wav(wav_p, sig)
    return wav_p, _proportional_words(text, dur)


def _whisper_words(path, model='base.en'):
    try:
        from faster_whisper import WhisperModel
        m = WhisperModel(model, device='cpu', compute_type='int8')
        segs, _ = m.transcribe(path, word_timestamps=True)
        return [dict(w=w.word.strip(), start=float(w.start), end=float(w.end)) for s in segs for w in s.words]
    except Exception:
        return []


def _proportional_words(text, dur):
    toks = [t for t in re.split(r'\s+', text.strip()) if t]
    if not toks:
        return []
    weights = [max(2, len(re.sub(r'\W', '', t))) + (2 if t[-1:] in ',.!?;:' else 0) for t in toks]
    tot = sum(weights)
    out, cur = [], 0.0
    for tok, w in zip(toks, weights):
        d = dur * (w / tot)
        out.append(dict(w=tok, start=round(cur, 3), end=round(cur + d, 3)))
        cur += d
    return out


def _attach_punct(words, text):
    pos = 0
    for wd in words:
        i = text.find(wd['w'], pos)
        if i < 0:
            continue
        j = i + len(wd['w'])
        while j < len(text) and text[j] in ',.!?:;':
            j += 1
        wd['w'] = text[i:j]
        pos = j
    return words


def _trim(x, thr=0.004):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return 0, len(x)
    return max(0, int(idx[0]) - int(0.02 * SR)), min(len(x), int(idx[-1]) + int(0.06 * SR))


def _normalize_rms(x, target_rms=0.14):
    """Match per-line RMS loudness so cloned multi-line takes sound cohesive."""
    rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
    if rms < 1e-4:
        return x
    gain = min(3.5, target_rms / rms)
    out = x * gain
    pk = float(np.max(np.abs(out)))
    if pk > 0.92:
        out = out * (0.92 / pk)
    return out.astype(np.float32)


def _say(text, path, provider, voice, rate, pitch, instruct='', speed=None, seed=None, engine_id=None):
    actual_path = path
    if provider == 'mock':
        actual_path, words = _tts_mock(text, path)
    elif provider == 'voicestudio':
        actual_path, words = _tts_voicestudio(
            text, path, voice, rate=rate, instruct=instruct, speed=speed, seed=seed, engine_id=engine_id,
        )
    elif provider == 'elevenlabs':
        words = _tts_elevenlabs(text, path, voice)
    elif provider == 'openai':
        words = _tts_openai(text, path, voice)
    else:
        words = _tts_edge(text, path, voice, rate, pitch)

    x = load_audio_mono(actual_path)
    if not words:
        words = _whisper_words(actual_path)
    a, b = _trim(x)
    x = _normalize_rms(x[a:b])
    off, dur = a / SR, len(x) / SR
    if not words:
        words = _proportional_words(text, dur)
    else:
        words = _attach_punct(words, text)
        words = [dict(w=w['w'], start=max(0.0, w['start'] - off), end=min(dur, w['end'] - off)) for w in words]
    return x, words


def make_lines(lines, out_dir, provider='edge', voice=DEFAULT_VOICE, rate=DEFAULT_RATE,
               pitch=DEFAULT_PITCH, gap=0.16, lead=0.20, tail=0.20, gaps=None, opts=None,
               chunk_pause=0.14, instruct='', speed=None, seed=None, engine_id=None):
    """Generate per-line clips, joined 48kHz voice.wav, and word-level timings.json."""
    os.makedirs(out_dir, exist_ok=True)
    gaps, opts = gaps or {}, opts or {}
    out, chunks = [], [np.zeros(int(lead * SR), np.float32)]
    cursor = lead
    ext = '.wav' if provider in ('voicestudio', 'mock') else '.mp3'

    for i, raw in enumerate(lines, 1):
        base_o = dict(
            provider=provider, rate=rate, pitch=pitch, voice=voice,
            instruct=instruct, speed=speed, seed=seed, engine_id=engine_id,
            chunk_pause=chunk_pause, chunks={},
        )
        base_o.update(opts.get(i, {}))
        parts = [p.strip() for p in raw.split('|') if p.strip()]
        text = ' '.join(parts)
        path = os.path.join(out_dir, f'line{i:02d}{ext}')
        xs, gw, t = [], [], 0.0
        for k, part in enumerate(parts):
            p = path if len(parts) == 1 else os.path.join(out_dir, f'line{i:02d}{chr(97 + k)}{ext}')
            co = dict(base_o, **(base_o['chunks'].get(k) or {}))
            x, ws = _say(
                part, p, co['provider'], co['voice'], co['rate'], co['pitch'],
                instruct=co.get('instruct', ''), speed=co.get('speed'),
                seed=co.get('seed'), engine_id=co.get('engine_id'),
            )
            if k:
                xs.append(np.zeros(int(base_o['chunk_pause'] * SR), np.float32))
                t += base_o['chunk_pause']
            gw += [
                dict(w=w['w'], start=round(cursor + t + w['start'], 3), end=round(cursor + t + w['end'], 3))
                for w in ws
            ]
            xs.append(x)
            t += len(x) / SR
        x = np.concatenate(xs) if xs else np.zeros(int(0.2 * SR), np.float32)
        dur = len(x) / SR
        out.append(dict(
            i=i, text=text, file=os.path.basename(path),
            start=round(cursor, 3), end=round(cursor + dur, 3), dur=round(dur, 3), words=gw,
        ))
        chunks.append(x)
        pause = gap + float(gaps.get(i, 0.0))
        chunks.append(np.zeros(int(pause * SR), np.float32))
        cursor += dur + pause

    chunks.append(np.zeros(int(tail * SR), np.float32))
    full = np.concatenate(chunks)
    save_wav(os.path.join(out_dir, 'voice.wav'), full)
    timings = dict(provider=provider, voice=voice, rate=rate, total=round(len(full) / SR, 3), lines=out)
    with open(os.path.join(out_dir, 'timings.json'), 'w', encoding='utf-8') as f:
        json.dump(timings, f, indent=1, ensure_ascii=False)
    return timings
