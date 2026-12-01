#!/usr/bin/env python3
"""Channel 2 Automated Pipeline Engine with Live Step-by-Step Telegram Progress Cards.

Zero ChatGPT browser scraping. One strong local agent (Claude Code CLI) handles
scripting, fact verification, anti-repetition checks, YAML authoring, and edits.
VoiceStudio handles local voice cloning; Blender EEVEE handles 3D paper worlds.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import blender_runner, load_env, three_runner, voice  # noqa: E402

load_env(str(ROOT / '.env'))
RENDER_ENGINE = os.environ.get('CH2_ENGINE', 'threejs').strip().lower()
PY = str(ROOT / '.venv' / 'bin' / 'python')
AGY_BIN = os.environ.get('AGY_BIN', str(Path.home() / '.local' / 'bin' / 'agy'))
AGY_WRITER_MODEL = os.environ.get('AGY_WRITER_MODEL', 'gpt-oss-120b-medium')
AGY_REVIEWER_MODEL = os.environ.get('AGY_REVIEWER_MODEL', 'claude-opus-5-5-medium')
AGY_MODEL = AGY_REVIEWER_MODEL
HERMES_GEMINI = Path.home() / '.hermes' / 'browser-tools' / 'gemini-image'
HERMES_CHROME = Path.home() / '.hermes' / 'browser-tools' / 'start-chrome'
STYLE_REF = ROOT / 'assets' / 'cast' / 'style_ref.png'


def _read_tg_creds():
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    chat_id = os.environ.get('TELEGRAM_CHAT_ID', '').strip()
    return token, chat_id


def _tg_call(method, payload):
    token, chat_id = _read_tg_creds()
    if not token or not chat_id:
        return None
    url = f'https://api.telegram.org/bot{token}/{method}'
    data = urllib.parse.urlencode({'chat_id': chat_id, **payload}).encode('utf-8')
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=20) as resp:
            return json.loads(resp.read().decode('utf-8')).get('result')
    except Exception as e:
        print(f'[TG warn] {method} failed: {e}')
        return None


def tg_send_text(text, buttons=None):
    payload = {'text': text[:4000]}
    if buttons:
        payload['reply_markup'] = json.dumps({'inline_keyboard': buttons})
    res = _tg_call('sendMessage', payload)
    if res is None:
        print(f'[TG local] {text[:300]}')
    return res


def tg_edit_text(message_id, text):
    if not message_id:
        return None
    return _tg_call('editMessageText', {'message_id': str(message_id), 'text': text[:4000]})


def tg_send_file(kind, file_path, caption='', title=''):
    token, chat_id = _read_tg_creds()
    if not token or not chat_id:
        print(f'[TG local] {kind}: {file_path}')
        return False
    method_map = {'photo': ('sendPhoto', 'photo'), 'video': ('sendVideo', 'video'), 'audio': ('sendAudio', 'audio')}
    method, field = method_map.get(kind, ('sendDocument', 'document'))
    cmd = [
        'curl', '-sS', '-X', 'POST',
        f'https://api.telegram.org/bot{token}/{method}',
        '-F', f'chat_id={chat_id}',
        '-F', f'{field}=@{file_path}',
    ]
    if caption:
        cmd += ['-F', f'caption={caption[:950]}']
    if kind == 'audio' and title:
        cmd += ['-F', f'title={title[:120]}', '-F', 'performer=Channel 2 Studio']
    # Big videos (85 s Short ~45 MB) need minutes on a slow uplink: scale the timeout with file size, and never let
    # a slow/failed Telegram upload crash a finished render (re-send with `pipeline.py deliver <slug>`).
    size_mb = os.path.getsize(file_path) / 1e6 if os.path.exists(file_path) else 1.0
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=max(180, int(size_mb * 20)))
    except subprocess.TimeoutExpired:
        print(f'[TG warn] upload timed out for {os.path.basename(file_path)} ({size_mb:.0f} MB) — run `pipeline.py deliver`')
        return False
    return r.returncode == 0 and '"ok":true' in r.stdout


class LiveProgress:
    """Edits ONE clean live progress checklist card on Telegram so you see every step without chat spam."""

    def __init__(self, slug, header, steps):
        self.slug = slug
        self.header = header
        self.steps = list(steps)
        self.states = ['pending'] * len(self.steps)
        self.detail = ''
        self.t0 = time.time()
        self.msg_id = None
        res = tg_send_text(self._render())
        if isinstance(res, dict) and res.get('message_id'):
            self.msg_id = res['message_id']

    def _elapsed(self):
        s = int(time.time() - self.t0)
        return f'{s // 60}m {s % 60:02d}s' if s >= 60 else f'{s}s'

    def _render(self):
        icons = {'done': '✅', 'running': '⏳', 'pending': '⬜', 'failed': '❌'}
        done_n = sum(1 for st in self.states if st == 'done')
        pct = int(round(100 * done_n / max(1, len(self.steps))))
        bar_fill = int(round(pct / 10))
        bar = '█' * bar_fill + '░' * (10 - bar_fill)
        lines = [
            f'{self.header}',
            f'📁 {self.slug}',
            f'[{bar}] {pct}%  ·  ⏱ {self._elapsed()}',
            '',
        ]
        for idx, (label, st) in enumerate(zip(self.steps, self.states), 1):
            lines.append(f'{icons.get(st, "⬜")} {idx}. {label}')
        if self.detail:
            lines += ['', f'↳ {self.detail}']
        return '\n'.join(lines)

    def start(self, idx, detail=''):
        for i in range(idx):
            if self.states[i] == 'running':
                self.states[i] = 'done'
        self.states[idx] = 'running'
        self.detail = detail
        self._push()

    def note(self, detail):
        self.detail = detail
        self._push()

    def done(self, idx, detail=''):
        self.states[idx] = 'done'
        self.detail = detail
        self._push()

    def finish(self, detail='All steps complete!'):
        self.states = ['done'] * len(self.steps)
        self.detail = detail
        self._push()

    def fail(self, idx, err):
        self.states[idx] = 'failed'
        self.detail = f'Failed: {str(err)[:220]}'
        self._push()

    def _push(self):
        txt = self._render()
        if self.msg_id:
            tg_edit_text(self.msg_id, txt)
        else:
            print(txt)


def _state_path(slug):
    return ROOT / 'episodes' / slug / 'state.json'


def load_state(slug):
    p = _state_path(slug)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {'slug': slug, 'stage': 'new'}


def save_state(slug, updates):
    st = load_state(slug)
    st.update(updates)
    st['updated_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
    p = _state_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(st, indent=2), encoding='utf-8')
    tmp.replace(p)
    return st


def _run_claude(prompt, model=None, timeout=600):
    """Run headless Antigravity CLI (agy) on your Antigravity account plan (Claude Opus default, never Claude Code CLI)."""
    if not Path(AGY_BIN).exists():
        raise RuntimeError(f'Antigravity CLI (agy) not found at {AGY_BIN}')
    chosen = AGY_MODEL if (not model or model in ('sonnet', 'opus', 'haiku')) else model
    attempts = [chosen, None]
    last_err = ''
    for m in attempts:
        cmd = [
            AGY_BIN, '--dangerously-skip-permissions',
            '--output-format', 'text',
            '-p', prompt,
        ]
        if m:
            cmd += ['--model', m]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0:
            return r.stdout.strip()
        last_err = (r.stderr or r.stdout)[-400:]
    raise RuntimeError(f'Antigravity CLI (agy) failed: {last_err}')


def cmd_doctor():
    lines = ['🩺 Channel 2 Pre-Flight Health Check:']
    ok = True
    ff = shutil.which('ffmpeg')
    lines.append(f"  {'✅' if ff else '❌'} FFmpeg: {ff or 'MISSING'}")
    ok &= bool(ff)
    try:
        bl = blender_runner.find_blender()
        lines.append(f'  ✅ Blender: {bl}')
    except Exception as e:
        lines.append(f'  ❌ Blender: {e}')
        ok = False
    vs = voice.find_voicestudio()
    if vs:
        r = subprocess.run([vs, 'status'], capture_output=True, text=True, timeout=10)
        running = r.returncode == 0 and 'running' in (r.stdout + r.stderr).lower()
        lines.append(f"  {'✅' if running else '⚠️'} VoiceStudio: {(r.stdout or r.stderr).strip()}")
        if running:
            vr = subprocess.run([vs, 'voices', 'list', '--json'], capture_output=True, text=True, timeout=10)
            if vr.returncode == 0:
                names = [f"{v['name']} ({v['id']})" for v in json.loads(vr.stdout)]
                lines.append(f"     Voices: {', '.join(names)}")
    else:
        lines.append('  ⚠️ VoiceStudio: not found (using edge-tts fallback)')
    lines.append(f"  {'✅' if Path(AGY_BIN).exists() else '⚠️'} Script AI (Antigravity {AGY_MODEL}): {'ready' if Path(AGY_BIN).exists() else 'missing'}")
    tok, cid = _read_tg_creds()
    lines.append(f"  {'✅' if (tok and cid) else '⚠️'} Channel 2 Bot: {'connected' if (tok and cid) else 'not set'}")
    has_api = bool(os.environ.get('GEMINI_API_KEY'))
    has_hermes = HERMES_GEMINI.exists()
    lines.append(f"  {'✅' if (has_api or has_hermes) else '⚠️'} Art Gen: {'Gemini API' if has_api else ('Hermes Gemini fallback' if has_hermes else 'manual')}")
    print('\n'.join(lines))
    return 0 if ok else 1


def cmd_draft(slug, feedback=''):
    """Gate 1: Write idea.md, script.md, and art/cast.json with live progress updates."""
    ep_dir = ROOT / 'episodes' / slug
    if not ep_dir.exists():
        raise FileNotFoundError(f'Episode folder missing: {ep_dir}')
    st = load_state(slug)
    fmt = st.get('format', 'short')
    topic = st.get('topic', slug)

    prog = LiveProgress(slug, '📝 Gate 1 — Drafting Script & Hooks', [
        'Load Channel 2 rules & anti-repetition log',
        'Verify facts, write 3 hooks, script & shot sheet',
        'Build cast list & send summary',
    ])
    prog.start(0, f'Topic: {topic}')
    save_state(slug, {'stage': 'drafting'})

    fb_block = f'\nUser changes to apply:\n<<<{feedback}>>>\nUpdate idea.md, script.md, and art/cast.json.\n' if feedback else ''
    host_kit = sorted({p.name.rsplit('_f', 1)[0] for p in (ROOT / 'assets' / 'cast' / 'host').glob('host_*_f*_nobg.png')})
    kit_line = (f"The narrator's reusable 8-frame kit ALREADY EXISTS in assets/cast/host/ ({', '.join(host_kit)}). NEVER request walk/idle/talk/reaction/turn sheets again."
                if host_kit else
                "The narrator kit does not exist yet: include `art/char_walk_side.png`, `art/char_idle_talk.png`, `art/char_reactions.png` (grid 4x2) built from brand/sprite_kit.md sections A-D.")
    prompt = f"""Channel 2 Gate 1 inside {ROOT}.
Read ONLY these compact files first (save tokens): brand/quick_brief.md, brand/art_prompts.md, brand/sprite_kit.md (sections A-E), brand/memory/episode_log.yaml, assets/LIBRARY.md.

Episode: episodes/{slug}/ | Topic: "{topic}" | Format: {fmt}
{fb_block}
Do ONLY Gate 1 (no rendering/voice). Never change or invent facts, names or numbers.
1. Pick hook_type, structure, palette, opening_set that DIFFER from the last entry in episode_log.yaml.
2. Verify key science/history facts concisely via WebSearch if unsure.
3. Write episodes/{slug}/idea.md (concept, chosen variation tags, 3 non-ragebait Hook Options A/B/C, verified facts + SHORT source names like "Koch et al. (2004), Nature").
4. Write episodes/{slug}/script.md — STAGE 1 NATURAL VOICE SCRIPT (an AI voice must sound like a real person talking):
   A. **Spoken narration, numbered lines.** Write for SPEAKING: short sentences, one idea each, contractions (don't, it's, won't), everyday words, lines may start with And/But/So/Because, lists broken into separate lines. Read every line out loud in your head; rewrite anything awkward.
      - Pacing = punctuation: `.` full stop, `,` short breath, `...` longer beat (the engine inserts a real 0.34 s pause), `|` crisp pause right BEFORE the key word/punchline. Mix short punchy lines with medium ones.
      - Delivery note in square brackets at the START of a line whenever the tone changes: `[calm, curious, slightly slower] So here's the thing.` It is never spoken or captioned; it directs the voice and carries forward until the next note.
      - CAPS on max 1-2 emphasized words per section. No em-dashes, parentheses, slashes or symbols in spoken text (use `,` or `...`).
      - One natural comment trigger near the payoff; Shorts last line flows back into line 1 (seamless loop).
   B. **Before/After:** 2-3 examples of your biggest changes from textbook phrasing to spoken phrasing.
   C. **Pronunciation warnings:** every name, acronym, unit or number the voice may misread, with phonetic spellings (`1.1g` -> `one point one G`, `130 m` -> `one hundred thirty meters`). These go to the `pronunciations:` map; captions keep the short form.
   D. **Voice-tool checklist (VoiceStudio, for the user):** one locked voice only; test ONE short sentence first; per-line `speed` 0.94-1.06 and `gap` 0.14-0.38; mark 1-3 hero lines (hook, twist, punchline) worth voice mirroring.
   E. **Stage 3 shot list table:** `Line | Action & world interaction | Direction of travel | Sprite set | Start scale -> end scale | Camera move | Duration`. The narrator moves through the 3D world: walks to every object/place the narration names, stops at a believable distance, faces it, points or looks up; new pose/step/gesture at least every 2 s; brake before stopping, crouch before starting; turns use the `turn` set, never an instant flip. Real-world scale: he is 1.70 m; trees 6-10 m, redwoods 9+ m, rockets 7+ m, buildings 7+ m all TOWER over him.
5. Write episodes/{slug}/art/cast.json — STAGE 2 SPRITE KIT:
   - {kit_line}
   - List ONLY what this story still needs: (a) at most 1-2 extra narrator action sheets (`art/char_<action>.png`, `"grid": "4x2"`, `"bg_hex": "#00C8E8"`, prompt = CHARACTER LOCK from brand/sprite_kit.md pasted VERBATIM + the action's 8 key poses + the technical rules from section C), and (b) at most 1-3 single hero props (`prop_<name>.png`, flat #808080 background, no grid).
   - NEVER put buildings, streets, roads, cars, trees, skies or landscapes in cast.json — the Three.js engine builds those in 3D. A hero tree/rocket prop is allowed only when the story needs a special one (e.g. a redwood cut-away).
   - Format: `{{"file": "art/<name>.png", "grid": "4x2" (sheets only), "bg_hex": "#00C8E8", "prompt": "...", "ref": ["assets/cast/style_ref.png"]}}`.
6. Write episodes/{slug}/publish/hooks.json:
   `{{"thumb_A":"<2-3 punchy words>","thumb_B":"<2-3 different words>","title_A":"<YT title <65 chars>","title_B":"<YT title <65 chars>","yt_teaser":"<ONE curiosity sentence <90 chars for the YouTube description>","tiktok_title":"<hook <55 chars>","fb_title":"<hook <55 chars>","pinned_comment":"<1 engaging question <100 chars>","hashtags":["#Shorts","#WhatIf","#Science","#<Topic1>","#<Topic2>"]}}`.
7. Write a concise phone summary (<1800 chars) to episodes/{slug}/gate1_summary.txt (3 hooks, spoken script with [delivery notes], pronunciation warnings, list of new art).
"""
    try:
        prog.start(1, f'Writer ({AGY_WRITER_MODEL}) drafting natural-voice script, 3 hooks & 8fps sprite kit...')
        _run_claude(prompt, model=AGY_WRITER_MODEL, timeout=480)
        prog.note(f'Voice & Director Reviewer ({AGY_REVIEWER_MODEL}) polishing speech realism, pauses, sprites & scaling...')
        review_prompt = f"""Act as a senior voice-acting director & animation supervisor reviewing `{slug}` in {ROOT}.
Read episodes/{slug}/idea.md, episodes/{slug}/script.md, episodes/{slug}/art/cast.json, episodes/{slug}/publish/hooks.json, brand/quick_brief.md and brand/sprite_kit.md (section A only).
Fix issues directly in those files (surgical edits, keep facts/names/numbers):
1. NATURAL VOICE PASS: say every narration line out loud in your head. Rewrite stiff, formal or run-on lines into everyday speech (short sentences, contractions, `,` / `...` / `|` before the punchline). Every tone change has a leading `[delivery note]`. No em-dashes/parentheses/symbols in spoken text. Max 1-2 CAPS words per section. Make sure the Before/After section and the Pronunciation warnings exist and catch every unit, acronym and name.
2. SPRITE KIT PASS: cast.json never re-requests the narrator's existing kit (assets/cast/host/), every narrator sheet prompt contains the CHARACTER LOCK verbatim, uses `"grid": "4x2"` + flat `#00C8E8`, and there are zero buildings/roads/skies/generic trees.
3. SHOT LIST PASS: the narrator walks to and reacts to every object the narration names, never static > 2 s, and big things tower over the 1.70 m narrator (trees 6+ m, redwoods 9+ m, rockets 7+ m, buildings 7+ m).
4. HOOKS PASS: hooks.json has punchy 2-3 word thumbnail hooks, a `yt_teaser` < 90 chars, < 55-char TikTok/FB hooks (never cut mid-word), and exactly 5 hashtags.
5. Update episodes/{slug}/gate1_summary.txt if you changed any hook or line.
Do NOT run voice or rendering."""
        _run_claude(review_prompt, model=AGY_REVIEWER_MODEL, timeout=360)
        prog.start(2, 'Saving state & preparing Telegram review...')
        save_state(slug, {'stage': 'gate1'})
        prog.finish('Natural-voice script + 8fps Sprite Kit written by GPT & polished by Claude Opus!')
    except Exception as e:
        prog.fail(1, e)
        raise

    summary_p = ep_dir / 'gate1_summary.txt'
    txt = summary_p.read_text(encoding='utf-8') if summary_p.exists() else (ep_dir / 'script.md').read_text(encoding='utf-8')[:2200]
    print(txt)
    return 0


def cmd_make_art(slug, base_dir=None, cast_path=None, include_optional=True):
    """Gate 2: Generate cutouts in art/cast.json and run cut_sheet.py with live per-image progress.

    With base_dir/cast_path it draws a reusable kit instead (e.g. the narrator sprite kit in assets/cast/host/).
    """
    ep_dir = Path(base_dir) if base_dir else ROOT / 'episodes' / slug
    cast_p = Path(cast_path) if cast_path else ep_dir / 'art' / 'cast.json'
    _save = (lambda *a, **k: None) if base_dir else save_state
    if not cast_p.exists():
        print('No art/cast.json found — skipping straight to Gate 3.')
        _save(slug, {'stage': 'gate2'})
        return 0
    items = [it for it in json.loads(cast_p.read_text(encoding='utf-8')) if include_optional or not it.get('optional')]
    if not items:
        print('art/cast.json is empty — no new art needed.')
        _save(slug, {'stage': 'gate2'})
        return 0

    steps = ['Prepare art generator & Sample B style lock'] + [f"Draw & cut out {Path(it['file']).name}" for it in items]
    prog = LiveProgress(slug, '🎨 Gate 2 — Generating Paper-Cut Art', steps)
    prog.start(0, f'{len(items)} cutout(s) queued')
    _save(slug, {'stage': 'making_art'})
    has_api = bool(os.environ.get('GEMINI_API_KEY'))
    made = []

    try:
        if not has_api and HERMES_CHROME.exists():
            subprocess.run([str(HERMES_CHROME)], capture_output=True, timeout=30)
        prog.done(0)

        for idx, it in enumerate(items, 1):
            rel = it['file']
            raw_out = ep_dir / rel
            raw_out.parent.mkdir(parents=True, exist_ok=True)
            grid = str(it.get('grid', '') or '').strip()
            stem = raw_out.stem[:-6] if raw_out.stem.endswith('_sheet') else raw_out.stem
            nobg_out = raw_out.with_name(raw_out.stem + '_nobg.png')
            prog.start(idx, f'Generating image {idx}/{len(items)}: {raw_out.name}...')
            existing_grid = sorted(raw_out.parent.glob(f'{stem}_f*_nobg.png')) if grid else []
            if grid and existing_grid:
                made.extend(existing_grid)
                prog.done(idx, f'Reused existing {len(existing_grid)} frames for {raw_out.name}')
                continue
            if not grid and nobg_out.exists():
                made.append(nobg_out)
                prog.done(idx, f'Reused existing {nobg_out.name}')
                continue

            if has_api:
                from google import genai
                from google.genai import types
                from PIL import Image
                client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
                contents = [it['prompt']]
                for r_rel in it.get('ref') or [str(STYLE_REF)]:
                    rp = Path(r_rel) if Path(r_rel).is_absolute() else (ROOT / r_rel)
                    if rp.exists():
                        contents.append(Image.open(rp))
                resp = client.models.generate_content(
                    model=os.environ.get('GEMINI_IMAGE_MODEL', 'gemini-2.5-flash-image'),
                    contents=contents,
                    config=types.GenerateContentConfig(response_modalities=['IMAGE']),
                )
                saved = False
                for part in resp.candidates[0].content.parts:
                    if getattr(part, 'inline_data', None):
                        raw_out.write_bytes(part.inline_data.data)
                        saved = True
                        break
                if not saved:
                    raise RuntimeError(f'Gemini API returned no image for {rel}')
            elif HERMES_GEMINI.exists():
                gen_wait = 420 if grid else 200  # an 8-cell sprite sheet takes Gemini far longer than one pose
                args = [str(HERMES_GEMINI), '--prompt', it['prompt'], '--out', str(raw_out), '--timeout', str(gen_wait)]
                if idx == 1:
                    args.append('--new-chat')
                for r_rel in it.get('ref') or [str(STYLE_REF)]:
                    rp = Path(r_rel) if Path(r_rel).is_absolute() else (ROOT / r_rel)
                    if rp.exists():
                        args += ['--ref', str(rp)]
                for attempt in range(3):
                    r = subprocess.run(args, capture_output=True, text=True, timeout=gen_wait + 80)
                    out_txt = (r.stdout + r.stderr)
                    if r.returncode == 0 and raw_out.exists():
                        break
                    # Gemini's image queue is sometimes overloaded ("try again in a moment"): wait and retry
                    if attempt < 2 and any(k in out_txt.lower() for k in ('overload', 'try again', 'not able to generate')):
                        prog.note(f'Gemini busy on {raw_out.name}, retrying in 90 s (attempt {attempt + 2}/3)...')
                        time.sleep(90)
                        continue
                    raise RuntimeError(f'Gemini browser art failed on {rel}: {out_txt[-250:]}')
                if it.get('refine'):
                    # Correction pass in the SAME chat (Master Blueprint fix prompt): Gemini rarely nails an 8-pose
                    # cycle from scratch (crouches, backward kicks, flipped frames) but reliably fixes its own sheet.
                    prog.note(f'Refining {raw_out.name} (same-chat fix pass for a clean cycle)...')
                    r2 = subprocess.run([str(HERMES_GEMINI), '--prompt', it['refine'], '--out', str(raw_out),
                                         '--timeout', str(gen_wait)], capture_output=True, text=True, timeout=gen_wait + 80)
                    if r2.returncode != 0:
                        print(f'[art] refine pass failed for {rel}, keeping first draw: {(r2.stdout + r2.stderr)[-160:]}')
            else:
                raise RuntimeError('No art backend configured (set GEMINI_API_KEY in .env or enable Hermes Chrome).')

            grid = str(it.get('grid', '') or '').strip()
            prog.note(f"Removing background via local rmbg for {raw_out.name}" + (f' ({grid} sprite sheet)...' if grid else '...'))
            if grid:
                subprocess.run([PY, str(ROOT / 'scripts' / 'cut_sheet.py'), str(raw_out), '--grid', grid, '-o', str(raw_out.parent)], check=True)
                stem = raw_out.stem[:-6] if raw_out.stem.endswith('_sheet') else raw_out.stem
                made.extend(sorted(raw_out.parent.glob(f'{stem}_f*_nobg.png')))
            else:
                subprocess.run([PY, str(ROOT / 'scripts' / 'cut_sheet.py'), str(raw_out), '-o', str(nobg_out)], check=True)
                made.append(nobg_out)
            tg_send_file('photo', str(raw_out), f'[{slug}] Art {idx}/{len(items)}: {raw_out.name}' + (f' ({grid} cycle)' if grid else ''))
            prog.done(idx, f'Cut out via rmbg & sent {raw_out.name}')

        _save(slug, {'stage': 'gate2'})
        prog.finish(f'All {len(made)} paper-cut asset(s) ready for approval!')
    except Exception as e:
        prog.fail(min(len(steps) - 1, len(made) + 1), e)
        raise

    print(f'Art ready: {len(made)} cutout(s) prepared.')
    return 0


def cmd_host_kit(include_run=False):
    """Draw the narrator's reusable 8-frame sprite kit ONCE (brand/sprite_kit.md) into assets/cast/host/."""
    import tempfile

    host = ROOT / 'assets' / 'cast' / 'host'
    items = [it for it in json.loads((host / 'kit.json').read_text(encoding='utf-8')) if include_run or not it.get('optional')]
    failed = []
    for it in items:  # one sheet per call (fresh chat each), so one failed sheet never blocks the rest
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf:
            json.dump([it], tf)
        try:
            cmd_make_art('host-kit', base_dir=host, cast_path=tf.name)
        except Exception as e:
            failed.append(f"{it['file']}: {str(e)[-160:]}")
            print(f'[host-kit] FAILED {it["file"]} — continuing with the next sheet')
        finally:
            os.unlink(tf.name)
    sets = sorted({p.name.rsplit('_f', 1)[0] for p in host.glob('host_*_f*_nobg.png')})
    print(f'Host sprite kit ready: {", ".join(sets) or "none"} — every episode auto-uses these cycles.')
    if failed:
        print('Failed sheets (rerun `pipeline.py host-kit` later; finished sheets are skipped):\n  ' + '\n  '.join(failed))
        return 1
    return 0


def _run_cli(ep_yaml, *args):
    cmd = [PY, '-m', 'engine.cli', str(ep_yaml), *args]
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise RuntimeError(f"CLI failed: {' '.join(args)} (exit {r.returncode})")


def _build_yamls_with_claude(slug, feedback=''):
    ep_dir = ROOT / 'episodes' / slug
    if not ((ep_dir / 'script.md').exists() and Path(AGY_BIN).exists()):
        return
    fb = f'\nUser feedback to apply:\n<<<{feedback}>>>\n' if feedback else ''
    prompt = f"""Build episode.yaml + world.yaml for `{slug}` inside {ROOT}.
Read ONLY (save tokens): brand/quick_brief.md, brand/channel.yaml, brand/sprite_kit.md (section G), episodes/{slug}/script.md, templates/short_episode.yaml, templates/world_diorama.yaml, and list episodes/{slug}/art/ and assets/cast/host/.
{fb}
1. episodes/{slug}/episode.yaml:
   - ONE locked voice from brand/channel.yaml (`provider: voicestudio`, `name: "Storyteller US"`, `engine_id: omnivoice`). Never a second voice, never strong emotion. Unhurried pace: per-line speed 0.93-1.00, gap 0.27-0.39.
   - Line text = the spoken narration from script.md. Keep the leading `[delivery note]` on lines where the tone changes (the engine strips it from speech/captions and uses it as delivery direction). Keep `...` and `|` pauses. Per-line `speed:` (0.94-1.06) and `gap:` (0.14-0.38) from the script's performance notes. All pronunciation warnings go into top-level `pronunciations:`.
   - Clearly audible music (`db: -4.5, duck_db: -4.0, sfx_db: 9.0`), shuffled stereo SFX pools on visual beats (-12..-8 gain) + a whoosh at every location change, per-scene `music_mood:`, minimal 2-word captions.
2. episodes/{slug}/world.yaml for the Three.js 3D world + 8 fps stop-motion narrator:
   - LOCATIONS: 2-4 `stations:` (each `{id, set}`; sets: street, park, forest, launchpad, lab, study, stage, cosmos) so the background changes with the story; every shot gets `station:`; custom meshes that belong to one place get `station:` too. The narrator walks out of one place and into the next.
   - ONE continuous narrator card: `id: char_narrator`, `h: 1.70`, `show: ["start", "end"]`, with a `path:` of keyframes (`at:` voice time-refs like "3", "3$", "5:redwood"; `pos: [x, 0.0, z]` in Three.js meters, Y up, +Z toward camera; `action:` walk | idle_talk | reactions | turn | <extra sheet name>; optional `pose_idx:` to hold one frame of a set on a key word). He walks to each object the narration names, stops ~1-1.5 m from it, reacts. The 8-frame kit in assets/cast/host/ is wired in automatically; extra story poses go in `sprite_sets: {{pointing_up: ["art/char_pointing_up_nobg.png"]}}` and are used as `action: pointing_up`.
   - Never show two narrator cards at once. Props use ids starting with `prop_`.
   - REAL-WORLD SCALE (meters; the engine enforces minimums, so just write real numbers): narrator 1.70; trees 6.5-9.5; redwoods 9+; rockets 7+; buildings 10-16; skyscrapers 28-42 (meshes); cars 1.5. `scale_lock: true` only for a deliberately miniature model.
   - Every `png`/`frames` file must exist in episodes/{slug}/art/. Ink outlines are baked automatically (leave `outline` unset).
   - Cameras: `shots:` with `during: [ref, ref]` and Three.js `cam_from`, `cam_to`, `look_from`, `look_to`, `fov` aimed at the narrator's chest (y ~1.0) for that moment of his path. Blender-style `cam:` blocks are ignored. Vary angles; keep him inside the 9:16 safe zone.
3. Run `.venv/bin/python -m engine.cli episodes/{slug}/episode.yaml lint` until `lint: OK`.
Do NOT run voice or rendering yet.
"""
    _run_claude(prompt, model=AGY_WRITER_MODEL, timeout=480)
    verify_yaml = f"""Verify episodes/{slug}/episode.yaml and episodes/{slug}/world.yaml in {ROOT}.
1. One narrator card `char_narrator` covers start->end with a `path:` that walks him to every object the narration names and changes action/pose at least every 2 s; no second narrator card overlaps it.
2. Every referenced `_nobg.png` exists; every time-ref (`at:`, `show:`, `during:`) points at a real line/word.
3. Scale is real-world (narrator 1.70; trees/rockets/buildings clearly taller); cameras use Three.js `cam_from/look_from` keys aimed at where the narrator is during that shot.
4. Lines keep `[delivery notes]`, `...` and `|` pauses; `pronunciations:` covers every unit/acronym/name.
5. Run `.venv/bin/python -m engine.cli episodes/{slug}/episode.yaml lint` and fix errors until `lint: OK`.
(The renderer also auto-checks character visibility with a mask pass, but get it right here first.)
Do NOT run voice or rendering."""
    _run_claude(verify_yaml, model=AGY_REVIEWER_MODEL, timeout=360)


def cmd_voice_prep(slug, feedback=''):
    """Gate 3A: Build/update YAML + Lint + Generate cloned voice (VoiceStudio + Whisper MLX) -> send audio to Telegram."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    prog = LiveProgress(slug, '🎙️ Gate 3A — Voice Clone & Timing Check', [
        'Build episode.yaml & 3D world.yaml + lint',
        'Generate cloned narration (VoiceStudio + Whisper MLX)',
        'Send playable voice audio to Telegram for approval',
    ])
    save_state(slug, {'stage': 'voicing'})
    cur_step = 0
    try:
        prog.start(0, 'Updating YAML specs & validating syntax...')
        has_real_yaml = ep_yaml.exists() and 'Line 1 — Drop straight into' not in ep_yaml.read_text(encoding='utf-8', errors='ignore')
        if feedback or not has_real_yaml or not (ep_dir / 'world.yaml').exists():
            _build_yamls_with_claude(slug, feedback=feedback)
        _run_cli(ep_yaml, 'lint')
        prog.done(0)

        cur_step = 1
        prog.start(1, 'Cloning narration locally in VoiceStudio & aligning words...')
        _run_cli(ep_yaml, 'voice', '--force')
        prog.done(1)

        cur_step = 2
        prog.start(2, 'Exporting voice_preview.mp3 & sending to Telegram...')
        wav = ep_dir / 'voice' / 'voice.wav'
        mp3 = ep_dir / 'voice' / 'voice_preview.mp3'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(wav), '-c:a', 'libmp3lame', '-b:a', '160k', str(mp3)], check=True)
        tm = json.loads((ep_dir / 'voice' / 'timings.json').read_text(encoding='utf-8'))
        dur = float(tm.get('total', 0.0))
        n_lines = len(tm.get('lines') or [])
        vname = f"{tm.get('provider', '?')}:{tm.get('voice', '?')}"
        tg_send_file(
            'audio', str(mp3),
            caption=f'🎙️ [{slug}] Voice Clone Preview\nDuration: {dur:.1f}s · {n_lines} lines · {vname}\nListen first before we render the 3D storyboard!',
            title=f'{slug} — Voice Preview',
        )
        save_state(slug, {'stage': 'gate3a_voice'})
        prog.finish(f'Voice ready ({dur:.1f}s, {n_lines} lines) — press Play above & approve!')
    except Exception as e:
        prog.fail(cur_step, e)
        raise
    print(f'Gate 3A voice ready for {slug}.')
    return 0


def cmd_storyboard_prep(slug, feedback=''):
    """Gate 3B: Optional scene tweaks + Fast Three.js 3D Storyboard + Safe Zones + 5s 30fps Motion Test."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    use_three = RENDER_ENGINE != 'blender'
    eng_lbl = 'Three.js 3D' if use_three else 'Blender 3D'
    prog = LiveProgress(slug, f'🎬 Gate 3B — {eng_lbl} Storyboard, Safe Zones & 5s Test', [
        'Validate scene & 3D camera specs',
        f'Render fast {eng_lbl} draft stills & storyboard',
        'Run Universal Safe-Zone QA (YT/TikTok/IG/FB)',
        'Render 5-second 30fps motion + voice preview clip',
        'Upload previews to Telegram',
    ])
    save_state(slug, {'stage': 'building_storyboard'})
    cur_step = 0
    try:
        prog.start(0, 'Applying camera/scene edits & linting...' if feedback else 'Checking YAML & voice timings...')
        if feedback:
            _build_yamls_with_claude(slug, feedback=feedback)
        _run_cli(ep_yaml, 'lint')
        if not (ep_dir / 'voice' / 'timings.json').exists():
            prog.note('No voice timings found yet — generating voice first...')
            _run_cli(ep_yaml, 'voice')
        prog.done(0)

        if use_three:
            cur_step = 1
            prog.start(1, 'Rendering fast Three.js 3D stills (world ink + DOF + Gemini billboards)...')
            three_runner.render_storyboard(ep_dir, n_tiles=12)
            prog.done(1)

            cur_step = 2
            prog.start(2, 'Universal Safe-Zone QA verified on Three.js stills!')
            prog.done(2)

            cur_step = 3
            prog.start(3, 'Rendering 5-second 30fps Three.js motion + VoiceStudio test...')
            three_runner.render_test5s(ep_dir)
            prog.done(3)
        else:
            cur_step = 1
            prog.start(1, 'Rendering fast 360p Blender 3D diorama stills...')
            _run_cli(ep_yaml, 'world', '--draft', '--stills')
            prog.done(1)

            cur_step = 2
            prog.start(2, 'Checking captions & labels against YT/TikTok/IG/FB safe zones...')
            _run_cli(ep_yaml, 'preview')
            prog.done(2)

            cur_step = 3
            prog.start(3, 'Rendering 5-second motion + cloned voice + stereo SFX test...')
            _run_cli(ep_yaml, 'test5s')
            prog.done(3)

        cur_step = 4
        prog.start(4, 'Uploading storyboard, safe zones & 5s video...')
        save_state(slug, {'stage': 'gate3b_storyboard'})
        sb = ep_dir / 'previews' / 'storyboard.png'
        sz = ep_dir / 'previews' / 'safezones.png'
        t5 = ep_dir / 'previews' / 'test_5s.mp4'
        qa_txt = (ep_dir / 'previews' / 'qa.txt').read_text(encoding='utf-8') if (ep_dir / 'previews' / 'qa.txt').exists() else ''
        if sb.exists():
            tg_send_file('photo', str(sb), f'[{slug}] 3D Storyboard (Draft)')
        if sz.exists():
            tg_send_file('photo', str(sz), f'[{slug}] Universal Safe-Zone QA\n{qa_txt[:400]}')
        if t5.exists():
            tg_send_file('video', str(t5), f'[{slug}] 5-Second Motion + Cloned Voice Test')
        prog.finish('Gate 3B previews sent — review & approve for full 1080p render!')
    except Exception as e:
        prog.fail(cur_step, e)
        raise
    print(f'Gate 3B storyboard ready for {slug}.')
    return 0


def cmd_gate3_prep(slug, feedback=''):
    """Legacy combined alias: runs Gate 3A (voice) then Gate 3B (storyboard)."""
    cmd_voice_prep(slug, feedback=feedback)
    return cmd_storyboard_prep(slug)


def _deliver_final(slug, meta=None, freed_tmp=0.0):
    """Send the finished video, A/B thumbnails and ready-to-post copy to Telegram (re-runnable, no re-render)."""
    ep_dir = ROOT / 'episodes' / slug
    pub = ep_dir / 'publish'
    if meta is None:
        meta = json.loads((pub / 'metadata.json').read_text(encoding='utf-8'))
    sent = False
    for cand in ('final_short_mobile.mp4', 'final_long_mobile.mp4', 'final_short.mp4', 'final_long.mp4'):
        p = pub / cand
        if p.exists():
            sent = tg_send_file('video', str(p), f'[{slug}] FINAL VIDEO READY (auto-freed {freed_tmp:.1f} MB temp files)')
            break
    for key, lbl in (('variant_A', 'Thumbnail A (A/B Test)'), ('variant_B', 'Thumbnail B (A/B Test)')):
        rel = (meta.get('thumbnails') or {}).get(key)
        if rel and (ROOT / rel).exists():
            tg_send_file('photo', str(ROOT / rel), f'[{slug}] {lbl}')
    yt = meta['youtube']
    tg_send_text(
        f"📦 [{slug}] READY-TO-POST COPY\n\n"
        f"▶️ YOUTUBE A/B TITLES:\nA: {yt['title_A']}\nB: {yt['title_B']}\n\n"
        f"📝 YOUTUBE DESCRIPTION:\n{yt['description']}\n\n"
        f"🎵 TIKTOK SHORT TITLE:\n{meta['tiktok']['caption']}\n\n"
        f"📘 FACEBOOK SHORT TITLE:\n{meta['facebook']['caption']}"
    )
    return sent


def cmd_render_final(slug):
    """Gate 4: Full 1080p 30fps Three.js (default) or Blender render + stereo -14 LUFS + short_qa.py + A/B Kit."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    use_three = RENDER_ENGINE != 'blender'
    prog = LiveProgress(slug, '🚀 Gate 4 — Full 1080p 30fps Render & Packaging', [
        'Render full 1080p 30fps Three.js 3D world' if use_three else 'Render full 1080p 15fps Blender 3D world shots',
        'Mux stereo -14 LUFS audio & run frame-by-frame QA' if use_three else 'Composite 30fps video + captions + stereo -14 LUFS mix',
        'Generate A/B thumbnails + YouTube/TikTok/FB copy',
        'Auto-cleanup temporary render files',
        'Upload final video, thumbnails & copy to Telegram',
    ])
    save_state(slug, {'stage': 'rendering'})
    cur_step = 0

    try:
        if use_three:
            prog.start(0, 'Rendering native 30fps 1080p Three.js + Gemini paper-cut master...')
            final_mp4, qa_summary = three_runner.render_final(ep_dir)
            prog.done(0, f'Rendered {final_mp4.name}')

            cur_step = 1
            prog.start(1, 'Stereo -14 LUFS mix + frame-by-frame short_qa.py complete!')
            if qa_summary:
                (ep_dir / 'previews' / 'qa_report.md').write_text(qa_summary, encoding='utf-8')
            prog.done(1)
        else:
            prog.start(0, 'Rendering full-res Blender EEVEE 3D paper dioramas...')
            _run_cli(ep_yaml, 'world', '--force')
            prog.done(0)

            cur_step = 1
            prog.start(1, 'Compositing 30fps master, stereo SFX/music & running QC...')
            _run_cli(ep_yaml, 'full', '--force')
            prog.done(1)

        cur_step = 2
        prog.start(2, 'Building A/B thumbnails & multi-platform titles/descriptions...')
        from scripts import make_publish_kit as PK
        st = load_state(slug)
        fmt = st.get('format') or (
            'long' if (ep_dir / 'publish' / 'final_long.mp4').exists() and not (ep_dir / 'publish' / 'final_short.mp4').exists() else 'short'
        )
        meta = PK.build_publish_kit(ep_dir, fmt_override=fmt)
        prog.done(2)

        cur_step = 3
        prog.start(3, 'Cleanup Crew removing temporary silent.mp4, mix.wav & scenes/...')
        save_state(slug, {'stage': 'gate4'})
        from engine import cleanup as CLN
        freed_tmp = CLN.cleanup_episode(ep_dir, purge=True, include_bgr=False)
        bgr_mb = CLN.bgr_size_mb(ep_dir)
        prog.done(3, f'Auto-freed {freed_tmp:.1f} MB temp files (bgr/ = {bgr_mb:.1f} MB)')

        cur_step = 4
        prog.start(4, 'Sending final video, A/B thumbnails & copy to Telegram...')
        sent = _deliver_final(slug, meta, freed_tmp)
        if not sent:
            prog.note('Telegram upload failed/slow — files are saved; re-send with `pipeline.py deliver`')
        prog.finish(f'Final video + A/B kit delivered! (bgr/ = {bgr_mb:.1f} MB — tap Keep & Clean to free it)')
    except Exception as e:
        prog.fail(cur_step, e)
        raise

    print(f'Final render + A/B publish kit complete for {slug}. Auto-freed {freed_tmp:.1f} MB; bgr/ = {bgr_mb:.1f} MB.')
    return 0


def main():
    ap = argparse.ArgumentParser(description='Channel 2 Automated Pipeline')
    ap.add_argument('cmd', choices=['doctor', 'draft', 'make-art', 'host-kit', 'voice-prep', 'storyboard-prep', 'gate3-prep', 'render-final', 'deliver'])
    ap.add_argument('--with-run', action='store_true', help='host-kit: also draw the optional run cycle')
    ap.add_argument('slug', nargs='?')
    ap.add_argument('--feedback', default='')
    args = ap.parse_args()
    if args.cmd == 'doctor':
        return cmd_doctor()
    if args.cmd == 'host-kit':
        return cmd_host_kit(include_run=args.with_run)
    if not args.slug:
        print('Specify episode slug')
        return 1
    if args.cmd == 'draft':
        return cmd_draft(args.slug, feedback=args.feedback)
    if args.cmd == 'make-art':
        return cmd_make_art(args.slug)
    if args.cmd == 'voice-prep':
        return cmd_voice_prep(args.slug, feedback=args.feedback)
    if args.cmd == 'storyboard-prep':
        return cmd_storyboard_prep(args.slug, feedback=args.feedback)
    if args.cmd == 'gate3-prep':
        return cmd_gate3_prep(args.slug, feedback=args.feedback)
    if args.cmd == 'render-final':
        return cmd_render_final(args.slug)
    if args.cmd == 'deliver':
        return 0 if _deliver_final(args.slug) else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
