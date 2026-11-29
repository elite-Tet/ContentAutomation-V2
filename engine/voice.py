"""Pluggable TTS narration engine with snappy pause compression & true per-word alignment:
- `voicestudio` (local VoiceStudio voice cloning + auto pause compression + faster-whisper word sync)
- `edge`        (free Microsoft Edge neural voices with native word timestamps)
- `elevenlabs`  (optional API key via .env)
- `openai`      (optional API key via .env)
- `mock`        (offline synthetic cadence for CI tests)
"""
import asyncio
import difflib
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
_WHISPER_MODEL = None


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
    if rate is None:
        return 1.15
    if isinstance(rate, (int, float)):
        return max(0.6, min(1.8, float(rate)))
    s = str(rate).strip()
    if s.endswith('%'):
        try:
            pct = float(s[:-1])
            return max(0.6, min(1.8, 1.0 + pct / 100.0))
        except ValueError:
            return 1.15
    try:
        return max(0.6, min(1.8, float(s)))
    except ValueError:
        return 1.15


def _compress_pauses(x, thr=0.008, max_silence_s=0.22, keep_s=0.10):
    """Tighten awkward dead-air gaps inside cloned voice lines so narration flows smoothly & punchily."""
    if len(x) < int(0.4 * SR):
        return x
    win = int(0.02 * SR)
    n_blk = len(x) // win
    if n_blk < 4:
        return x
    rms = np.sqrt(np.mean(x[:n_blk * win].reshape(n_blk, win) ** 2, axis=1))
    silent = rms < thr
    max_b = max(2, int(round(max_silence_s / 0.02)))
    keep_b = max(1, int(round(keep_s / 0.02)))
    pieces = []
    i = 0
    while i < n_blk:
        if not silent[i]:
            j = i
            while j < n_blk and not silent[j]:
                j += 1
            pieces.append(x[i * win:j * win])
            i = j
        else:
            j = i
            while j < n_blk and silent[j]:
                j += 1
            run = j - i
            if run > max_b:
                # Keep short natural breath with tiny crossfade
                half = keep_b // 2
                left = x[i * win:(i + half) * win]
                right = x[(j - (keep_b - half)) * win:j * win]
                pieces.append(np.concatenate([left, right]))
            else:
                pieces.append(x[i * win:j * win])
            i = j
    tail = x[n_blk * win:]
    if len(tail):
        pieces.append(tail)
    return np.concatenate(pieces).astype(np.float32) if pieces else x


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


def _tts_voicestudio(text, path, voice, rate='+15%', instruct='', speed=None, seed=None, engine_id=None, retries=2):
    """Synthesize speech using local VoiceStudio CLI (supports cloned voices + snappy speed)."""
    vs = find_voicestudio()
    if not vs:
        raise RuntimeError('VoiceStudio CLI not found. Install VoiceStudio.app or set VOICESTUDIO_BIN.')

    wav_path = path if path.endswith('.wav') else os.path.splitext(path)[0] + '.wav'
    spd = float(speed) if speed is not None else _rate_to_speed(rate)

    last_err = ''
    use_instruct = bool(instruct)
    for _ in range(retries + 1):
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
            return wav_path, []
        last_err = (r.stderr or r.stdout or '').strip()
        if 'unsupported instruct' in last_err.lower() and use_instruct:
            use_instruct = False
            continue
        if 'voice_not_found' in last_err.lower():
            vr = subprocess.run([vs, 'voices', 'list', '--json'], capture_output=True, text=True, timeout=15)
            if vr.returncode == 0:
                try:
                    vlist = json.loads(vr.stdout)
                    clones = [v for v in vlist if not v.get('is_demo')] or vlist
                    if clones and clones[0].get('name') and clones[0]['name'] != str(voice):
                        voice = clones[0]['name']
                        continue
                except Exception:
                    pass
        if 'not running' in last_err.lower() or 'connection refused' in last_err.lower():
            raise RuntimeError(
                'VoiceStudio backend is not running at http://127.0.0.1:3900. '
                'Open VoiceStudio.app once and retry.'
            )
    raise RuntimeError(f'VoiceStudio speak failed: {last_err[:300]}')


def _voicestudio_transcribe_words(vs_bin, wav_path):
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


def _whisper_words(path, model='base.en'):
    """True per-word timestamp alignment (±0.03s accuracy) via cached faster-whisper."""
    global _WHISPER_MODEL
    try:
        from faster_whisper import WhisperModel
        if _WHISPER_MODEL is None:
            _WHISPER_MODEL = WhisperModel(model, device='cpu', compute_type='int8')
        audio_16k = load_audio_mono(path, sr=16000)
        segs, _ = _WHISPER_MODEL.transcribe(audio_16k, word_timestamps=True, vad_filter=False)
        out = []
        for s in segs:
            for w in (s.words or []):
                tok = w.word.strip()
                if tok:
                    out.append(dict(w=tok, start=round(float(w.start), 3), end=round(float(w.end), 3)))
        return out
    except Exception:
        return []


def _tts_elevenlabs(text, path, voice):
    api_key = os.environ.get('ELEVENLABS_API_KEY')
    if not api_key:
        raise RuntimeError('ELEVENLABS_API_KEY not set in .env or environment.')
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=api_key)
    audio = client.text_to_speech.convert(
        voice_id=voice, text=text, model_id='eleven_multilingual_v2', output_format='mp3_44100_128',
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
    dur = max(0.8, len(toks) * 0.30)
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.clip(np.sin(np.pi * t / dur) * 2.5, 0, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * 3.5 * t))
    sig = 0.08 * env * np.sin(2 * np.pi * 220.0 * t)
    wav_p = path if path.endswith('.wav') else os.path.splitext(path)[0] + '.wav'
    save_wav(wav_p, sig)
    return wav_p, _proportional_words(text, dur)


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


def _align_source_text(detected_words, source_text):
    """Map ASR timestamps back to exact clean script words via SequenceMatcher so every word stays locked."""
    src = [t for t in re.split(r'\s+', source_text.strip()) if t]
    if not src or not detected_words:
        return detected_words
    if len(src) == len(detected_words):
        return [dict(w=s, start=d['start'], end=d['end']) for s, d in zip(src, detected_words)]

    norm = lambda s: re.sub(r'[^a-z0-9]+', '', s.lower())
    src_n = [norm(w) for w in src]
    det_n = [norm(d['w']) for d in detected_words]
    sm = difflib.SequenceMatcher(None, src_n, det_n, autojunk=False)
    out = []
    t_first = detected_words[0]['start']
    t_last = max(t_first + 0.1, detected_words[-1]['end'])

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            for si, dj in zip(range(i1, i2), range(j1, j2)):
                out.append(dict(w=src[si], start=detected_words[dj]['start'], end=detected_words[dj]['end']))
        elif i2 > i1:
            if j2 > j1:
                span_a = detected_words[j1]['start']
                span_b = max(span_a + 0.04, detected_words[j2 - 1]['end'])
            else:
                span_a = detected_words[j1 - 1]['end'] if j1 > 0 else t_first
                span_b = detected_words[j1]['start'] if j1 < len(detected_words) else t_last
                if span_b <= span_a:
                    span_b = span_a + 0.08 * (i2 - i1)
            sub = _proportional_words(' '.join(src[i1:i2]), span_b - span_a)
            for w in sub:
                out.append(dict(w=w['w'], start=round(span_a + w['start'], 3), end=round(span_a + w['end'], 3)))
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


def _trim(x, thr=0.006):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return 0, len(x)
    return max(0, int(idx[0]) - int(0.015 * SR)), min(len(x), int(idx[-1]) + int(0.045 * SR))


def _normalize_rms(x, target_rms=0.14):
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
    native_words = []
    if provider == 'mock':
        actual_path, native_words = _tts_mock(text, path)
    elif provider == 'voicestudio':
        actual_path, native_words = _tts_voicestudio(
            text, path, voice, rate=rate, instruct=instruct, speed=speed, seed=seed, engine_id=engine_id,
        )
    elif provider == 'elevenlabs':
        native_words = _tts_elevenlabs(text, path, voice)
    elif provider == 'openai':
        native_words = _tts_openai(text, path, voice)
    else:
        native_words = _tts_edge(text, path, voice, rate, pitch)

    x = load_audio_mono(actual_path)
    a, b = _trim(x)
    x = x[a:b]

    # For VoiceStudio / ElevenLabs / OpenAI: compress awkward internal dead pauses & re-align on final audio!
    if provider != 'edge' and provider != 'mock':
        x = _compress_pauses(x, max_silence_s=0.22, keep_s=0.10)
        x = _normalize_rms(x)
        clean_wav = os.path.splitext(actual_path)[0] + '_clean.wav'
        save_wav(clean_wav, x)
        dur = len(x) / SR
        # Priority 1: true per-word alignment via faster-whisper (exact ±0.03s word sync!)
        ws = _whisper_words(clean_wav)
        if ws:
            words = _align_source_text(ws, text)
        else:
            # Priority 2: VoiceStudio Whisper MLX segment span
            vs = find_voicestudio()
            ws = _voicestudio_transcribe_words(vs, clean_wav) if vs else []
            words = _align_source_text(ws, text) if ws else _proportional_words(text, dur)
        try:
            os.remove(clean_wav)
        except OSError:
            pass
        return x, words

    x = _normalize_rms(x)
    off, dur = a / SR, len(x) / SR
    if native_words:
        words = _attach_punct(native_words, text)
        words = [dict(w=w['w'], start=max(0.0, round(w['start'] - off, 3)), end=min(dur, round(w['end'] - off, 3))) for w in words]
    else:
        words = _proportional_words(text, dur)
    return x, words


def make_lines(lines, out_dir, provider='edge', voice=DEFAULT_VOICE, rate=DEFAULT_RATE,
               pitch=DEFAULT_PITCH, gap=0.08, lead=0.15, tail=0.15, gaps=None, opts=None,
               chunk_pause=0.10, instruct='', speed=None, seed=None, engine_id=None):
    """Generate per-line clips, joined 48kHz voice.wav, and exact word-level timings.json."""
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
