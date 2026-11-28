"""Pluggable TTS narration engine (edge-tts default + ElevenLabs/OpenAI/Gemini adapters) with word timestamps."""
import asyncio
import json
import os
import re

import numpy as np

from .mix import SR, load_audio_mono, save_wav

DEFAULT_VOICE = 'en-US-BrianNeural'
DEFAULT_RATE = '+4%'
DEFAULT_PITCH = '+0Hz'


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
    """Offline fallback synthesizer for unit tests (gentle spoken-cadence tone burst)."""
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
    """Deterministic fallback word timestamps proportional to word length."""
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


def _say(text, path, provider, voice, rate, pitch):
    if provider == 'mock':
        wav_p, words = _tts_mock(text, path)
        x = load_audio_mono(wav_p)
        return x, words
    elif provider == 'elevenlabs':
        words = _tts_elevenlabs(text, path, voice)
    elif provider == 'openai':
        words = _tts_openai(text, path, voice)
    else:
        words = _tts_edge(text, path, voice, rate, pitch)

    x = load_audio_mono(path)
    if not words:
        words = _whisper_words(path)
    a, b = _trim(x)
    x = x[a:b]
    off, dur = a / SR, len(x) / SR
    if not words:
        words = _proportional_words(text, dur)
    else:
        words = _attach_punct(words, text)
        words = [dict(w=w['w'], start=max(0.0, w['start'] - off), end=min(dur, w['end'] - off)) for w in words]
    return x, words


def make_lines(lines, out_dir, provider='edge', voice=DEFAULT_VOICE, rate=DEFAULT_RATE,
               pitch=DEFAULT_PITCH, gap=0.16, lead=0.20, tail=0.20, gaps=None, opts=None,
               chunk_pause=0.14):
    """Generate per-line clips, joined 48kHz voice.wav, and word-level timings.json."""
    os.makedirs(out_dir, exist_ok=True)
    gaps, opts = gaps or {}, opts or {}
    out, chunks = [], [np.zeros(int(lead * SR), np.float32)]
    cursor = lead

    for i, raw in enumerate(lines, 1):
        base_o = dict(provider=provider, rate=rate, pitch=pitch, voice=voice,
                      chunk_pause=chunk_pause, chunks={})
        base_o.update(opts.get(i, {}))
        parts = [p.strip() for p in raw.split('|') if p.strip()]
        text = ' '.join(parts)
        path = os.path.join(out_dir, f'line{i:02d}.mp3')
        xs, gw, t = [], [], 0.0
        for k, part in enumerate(parts):
            p = path if len(parts) == 1 else os.path.join(out_dir, f'line{i:02d}{chr(97 + k)}.mp3')
            co = dict(base_o, **(base_o['chunks'].get(k) or {}))
            x, ws = _say(part, p, co['provider'], co['voice'], co['rate'], co['pitch'])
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
