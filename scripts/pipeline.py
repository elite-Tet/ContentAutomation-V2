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

from engine import blender_runner, load_env, voice  # noqa: E402

load_env(str(ROOT / '.env'))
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
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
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
    prompt = f"""Channel 2 Gate 1 inside {ROOT}.
Read ONLY these 3 compact files first (save tokens): brand/quick_brief.md, brand/memory/episode_log.yaml, assets/LIBRARY.md.

Episode: episodes/{slug}/ | Topic: "{topic}" | Format: {fmt}
{fb_block}
Do ONLY Gate 1 (no rendering/voice):
1. Pick hook_type, structure, palette, opening_set that DIFFER from the last entry in episode_log.yaml.
2. Verify key science/history facts concisely via WebSearch if unsure.
3. Write episodes/{slug}/idea.md (concept, chosen variation tags, 3 non-ragebait Hook Options A/B/C, verified facts + sources).
4. Write episodes/{slug}/script.md (Part 1 Clean Narration numbered lines with expressive punctuation `?`, `!`, `—`, `...`, dramatic twist pauses, and ONE natural comment/engagement trigger near the payoff that sparks viewer replies; Part 2 Performance Notes with per-line speed/gap beats; Part 3 Visual Shot Sheet modeled after Channel 1 sky-blue-sunset/moon-phases).
5. Write episodes/{slug}/art/cast.json (8-11 items for short, 12-16 for long):
   - STORY-MATCHED CHARACTER ACTING & MULTI-STATE PROPS (Channel 1 sky-blue-sunset / moon-phases craft!):
     - Every transforming hero prop MUST have 2-3 distinct drawn states (e.g. car_normal -> car_smoking -> car_melted), chained via `"ref": ["episodes/{slug}/art/<state1>.png", "assets/cast/style_ref.png"]` (NEVER stretch/flatten 1 static prop!).
     - Include Sample B human character(s) with 3-4 distinct STORY-MATCHED poses (`curious`, `pointing_up`, `magnifying_glass`, `shocked`, `deadpan`) chained from pose 1 + `assets/cast/style_ref.png`!
     - Use a `2x2` motion sprite sheet (`"grid": "2x2"`) ONLY where genuine cycling fits the story (e.g. shimmering heat/fire/sparks, gesturing reaction, or an actual running/walking beat — NEVER put running where the story isn't about running!).
   - Format: `{{"file": "art/<name>.png", "grid": "2x2" (optional), "prompt": "<Sample B stacked matte cardstock prompt, flat #808080 grey bg, no floor shadow>", "ref": ["assets/cast/style_ref.png"]}}`.
6. Write episodes/{slug}/publish/hooks.json with crisp human-sharp A/B hooks:
   `{{"thumb_A":"<2-3 punchy words>","thumb_B":"<2-3 different punchy words>","title_A":"<YT title A <65 chars>","title_B":"<YT title B <65 chars>","tiktok_title":"<short punchy TikTok hook>","fb_title":"<short punchy Facebook hook>","pinned_comment":"<1 engaging question>"}}`.
7. Write concise phone summary (<1800 chars) to episodes/{slug}/gate1_summary.txt (3 hooks, clean script, grouped multi-state art list).
"""
    try:
        prog.start(1, f'Writer ({AGY_WRITER_MODEL}) drafting script, 3 hooks & directing...')
        _run_claude(prompt, model=AGY_WRITER_MODEL, timeout=480)
        prog.note(f'Verifier ({AGY_REVIEWER_MODEL}) checking facts, pacing, loop & multi-state props...')
        review_prompt = f"""Review and verify the draft files written for `{slug}` in {ROOT}:
Read episodes/{slug}/idea.md, episodes/{slug}/script.md, episodes/{slug}/art/cast.json, episodes/{slug}/publish/hooks.json, and brand/quick_brief.md.
Fix any issues directly in those files:
1. Verify facts, snappy connected narration pacing (no filler, seamless loop for Shorts), and punchy 2-3 word thumbnail hooks in publish/hooks.json.
2. Verify directing shot sheet has varied camera angles (no steep top-down over standing 2D cutouts, daytime lighting for daylight stories) and multi-state props + Sample B characters in art/cast.json.
3. Update episodes/{slug}/gate1_summary.txt if you improved any hook or line.
Keep edits surgical and fast. Do NOT run voice or Blender."""
        _run_claude(review_prompt, model=AGY_REVIEWER_MODEL, timeout=360)
        prog.start(2, 'Saving state & preparing Telegram review...')
        save_state(slug, {'stage': 'gate1'})
        prog.finish('Script + 3 Hooks written by GPT & verified by Claude Opus!')
    except Exception as e:
        prog.fail(1, e)
        raise

    summary_p = ep_dir / 'gate1_summary.txt'
    txt = summary_p.read_text(encoding='utf-8') if summary_p.exists() else (ep_dir / 'script.md').read_text(encoding='utf-8')[:2200]
    print(txt)
    return 0


def cmd_make_art(slug):
    """Gate 2: Generate cutouts in art/cast.json and run cut_sheet.py with live per-image progress."""
    ep_dir = ROOT / 'episodes' / slug
    cast_p = ep_dir / 'art' / 'cast.json'
    if not cast_p.exists():
        print('No art/cast.json found — skipping straight to Gate 3.')
        save_state(slug, {'stage': 'gate2'})
        return 0
    items = json.loads(cast_p.read_text(encoding='utf-8'))
    if not items:
        print('art/cast.json is empty — no new art needed.')
        save_state(slug, {'stage': 'gate2'})
        return 0

    steps = ['Prepare art generator & Sample B style lock'] + [f"Draw & cut out {Path(it['file']).name}" for it in items]
    prog = LiveProgress(slug, '🎨 Gate 2 — Generating Paper-Cut Art', steps)
    prog.start(0, f'{len(items)} cutout(s) queued')
    save_state(slug, {'stage': 'making_art'})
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
            nobg_out = raw_out.with_name(raw_out.stem + '_nobg.png')
            prog.start(idx, f'Generating image {idx}/{len(items)}: {raw_out.name}...')
            if nobg_out.exists():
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
                args = [str(HERMES_GEMINI), '--prompt', it['prompt'], '--out', str(raw_out), '--timeout', '200']
                if idx == 1:
                    args.append('--new-chat')
                for r_rel in it.get('ref') or [str(STYLE_REF)]:
                    rp = Path(r_rel) if Path(r_rel).is_absolute() else (ROOT / r_rel)
                    if rp.exists():
                        args += ['--ref', str(rp)]
                r = subprocess.run(args, capture_output=True, text=True, timeout=260)
                if r.returncode != 0 or not raw_out.exists():
                    raise RuntimeError(f'Gemini browser art failed on {rel}: {(r.stdout + r.stderr)[-250:]}')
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

        save_state(slug, {'stage': 'gate2'})
        prog.finish(f'All {len(made)} paper-cut asset(s) ready for approval!')
    except Exception as e:
        prog.fail(min(len(steps) - 1, len(made) + 1), e)
        raise

    print(f'Art ready: {len(made)} cutout(s) prepared.')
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
Read ONLY (save tokens): brand/quick_brief.md, brand/channel.yaml, episodes/{slug}/script.md, templates/short_episode.yaml, templates/world_diorama.yaml, and list episodes/{slug}/art/.
{fb}
1. Write valid episodes/{slug}/episode.yaml (voice provider/name from brand/channel.yaml = voicestudio `"Our narrator"`, audible music `db: -9.0, duck_db: -6.5`, shuffled stereo SFX pools on EVERY visual beat at `-12` to `-8` gain, per-scene `music_mood:` shifts, minimal 2-word captions).
2. Write valid episodes/{slug}/world.yaml modeled after Channel 1's `sky-blue-sunset` & `moon-phases`: bright cohesive 3D miniature world, floating in-world 3D paper `tags:` (`• CONCAVE GLASS`, `• FOCAL POINT`, etc.) above key objects, glowing 3D `tubes:` for physical rays/paths, motivated camera travel (`ease: snap/smooth`, `arc_deg: ±16`, `handheld: 0.03`, close-in hero framing), and STORY-MATCHED character poses & multi-state prop swaps (`show: [t0, t1]` or `frames:` ONLY when motion matches the line — NEVER random running or stretching 1 static prop!).
3. Run `.venv/bin/python -m engine.cli episodes/{slug}/episode.yaml lint` until `lint: OK`.
Do NOT run voice or Blender rendering yet.
"""
    _run_claude(prompt, model=AGY_WRITER_MODEL, timeout=480)
    verify_yaml = f"""Verify episodes/{slug}/episode.yaml and episodes/{slug}/world.yaml in {ROOT}.
1. Ensure every scene has characters/multi-state props (no empty rooms), daytime lighting for daylight scenes, varied camera angles (no steep top-down squashing upright 2D cards), and wide walls.
2. Run `.venv/bin/python -m engine.cli episodes/{slug}/episode.yaml lint` and fix any warnings/errors until `lint: OK`.
Do NOT run voice or Blender."""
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
    """Gate 3B: Optional scene tweaks + Fast 3D Blender Draft Storyboard + Safe Zones + 5s Motion Test."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    prog = LiveProgress(slug, '🎬 Gate 3B — 3D Storyboard, Safe Zones & 5s Test', [
        'Validate scene & 3D camera specs',
        'Render fast 360p Blender 3D draft stills & storyboard',
        'Run Universal Safe-Zone QA (YT/TikTok/IG/FB)',
        'Render 5-second motion + voice preview clip',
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


def cmd_render_final(slug):
    """Gate 4: Full 1080p Blender 3D -> 30fps composite + stereo -> A/B Thumbnails + Copy -> Auto Cleanup."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    prog = LiveProgress(slug, '🚀 Gate 4 — Full 1080p Render & Packaging', [
        'Render full 1080p 15fps Blender 3D world shots',
        'Composite 30fps video + captions + stereo -14 LUFS mix',
        'Generate A/B thumbnails + YouTube/TikTok/FB copy',
        'Auto-cleanup temporary render files',
        'Upload final video, thumbnails & copy to Telegram',
    ])
    save_state(slug, {'stage': 'rendering'})
    cur_step = 0

    try:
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
        pub = ep_dir / 'publish'
        for cand in ('final_short_mobile.mp4', 'final_long_mobile.mp4', 'final_short.mp4', 'final_long.mp4'):
            p = pub / cand
            if p.exists():
                tg_send_file('video', str(p), f'[{slug}] FINAL VIDEO READY (auto-freed {freed_tmp:.1f} MB temp files)')
                break

        for key, lbl in (('variant_A', 'Thumbnail A (A/B Test)'), ('variant_B', 'Thumbnail B (A/B Test)')):
            rel = (meta.get('thumbnails') or {}).get(key)
            if rel and (ROOT / rel).exists():
                tg_send_file('photo', str(ROOT / rel), f'[{slug}] {lbl}')

        yt = meta['youtube']
        copy_msg = (
            f"📦 [{slug}] READY-TO-POST COPY\n\n"
            f"▶️ YOUTUBE A/B TITLES:\n"
            f"A: {yt['title_A']}\n"
            f"B: {yt['title_B']}\n\n"
            f"📝 YOUTUBE DESCRIPTION:\n{yt['description'][:1200]}\n\n"
            f"🎵 TIKTOK SHORT TITLE:\n{meta['tiktok']['caption']}\n\n"
            f"📘 FACEBOOK SHORT TITLE:\n{meta['facebook']['caption']}"
        )
        tg_send_text(copy_msg)
        prog.finish(f'Final video + A/B kit delivered! (bgr/ = {bgr_mb:.1f} MB — tap Keep & Clean to free it)')
    except Exception as e:
        prog.fail(cur_step, e)
        raise

    print(f'Final render + A/B publish kit complete for {slug}. Auto-freed {freed_tmp:.1f} MB; bgr/ = {bgr_mb:.1f} MB.')
    return 0


def main():
    ap = argparse.ArgumentParser(description='Channel 2 Automated Pipeline')
    ap.add_argument('cmd', choices=['doctor', 'draft', 'make-art', 'voice-prep', 'storyboard-prep', 'gate3-prep', 'render-final'])
    ap.add_argument('slug', nargs='?')
    ap.add_argument('--feedback', default='')
    args = ap.parse_args()
    if args.cmd == 'doctor':
        return cmd_doctor()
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
    return 0


if __name__ == '__main__':
    sys.exit(main())
