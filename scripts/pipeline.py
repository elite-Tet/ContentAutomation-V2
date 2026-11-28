#!/usr/bin/env python3
"""Channel 2 Automated Pipeline Engine (called by scripts/tg_bot.py or CLI).

Zero ChatGPT browser scraping. One strong local agent (Claude Code CLI) handles
scripting, fact verification, anti-repetition checks, YAML authoring, and edits.
VoiceStudio handles local voice cloning; Blender EEVEE handles 3D paper worlds.
"""
import argparse
import json
import os
import re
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
CLAUDE_BIN = os.environ.get('CLAUDE_BIN', str(Path.home() / '.local' / 'bin' / 'claude'))
HERMES_GEMINI = Path.home() / '.hermes' / 'browser-tools' / 'gemini-image'
HERMES_CHROME = Path.home() / '.hermes' / 'browser-tools' / 'start-chrome'
STYLE_REF = ROOT / 'assets' / 'cast' / 'style_ref.png'


def _read_tg_creds():
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    chat_id = os.environ.get('TELEGRAM_CHAT_ID', '').strip()
    return token, chat_id


def tg_send_text(text, buttons=None):
    token, chat_id = _read_tg_creds()
    if not token or not chat_id:
        print(f'[TG local] {text[:300]}')
        return False
    url = f'https://api.telegram.org/bot{token}/sendMessage'
    payload = {'chat_id': chat_id, 'text': text[:4000]}
    if buttons:
        payload['reply_markup'] = json.dumps({'inline_keyboard': buttons})
    data = urllib.parse.urlencode(payload).encode('utf-8')
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=25) as resp:
            return resp.status == 200
    except Exception as e:
        print(f'[TG warn] sendMessage failed: {e}')
        return False


def tg_send_file(kind, file_path, caption=''):
    token, chat_id = _read_tg_creds()
    if not token or not chat_id:
        print(f'[TG local] {kind}: {file_path}')
        return False
    method = 'sendPhoto' if kind == 'photo' else 'sendVideo'
    field = 'photo' if kind == 'photo' else 'video'
    cmd = [
        'curl', '-sS', '-X', 'POST',
        f'https://api.telegram.org/bot{token}/{method}',
        '-F', f'chat_id={chat_id}',
        '-F', f'{field}=@{file_path}',
    ]
    if caption:
        cmd += ['-F', f'caption={caption[:950]}']
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    return r.returncode == 0 and '"ok":true' in r.stdout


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
    """Run headless Claude Code inside Video_channel2 (strictly allowlisted, no uploads)."""
    if not Path(CLAUDE_BIN).exists():
        raise RuntimeError(f'Claude CLI not found at {CLAUDE_BIN}')
    allowed = [
        'Read', 'Write', 'Edit', 'Glob', 'Grep', 'WebSearch', 'WebFetch',
        'Bash(.venv/bin/python:*)', 'Bash(ls:*)', 'Bash(mkdir:*)', 'Bash(cp:*)',
    ]
    cmd = [
        CLAUDE_BIN, '-p', prompt,
        '--permission-mode', 'dontAsk',
        '--allowedTools', ','.join(allowed),
    ]
    if model:
        cmd += ['--model', model]
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f'Claude CLI failed (exit {r.returncode}): {(r.stderr or r.stdout)[-400:]}')
    return r.stdout.strip()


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
    lines.append(f"  {'✅' if Path(CLAUDE_BIN).exists() else '⚠️'} Script AI (Claude CLI): {'ready' if Path(CLAUDE_BIN).exists() else 'missing'}")
    tok, cid = _read_tg_creds()
    lines.append(f"  {'✅' if (tok and cid) else '⚠️'} Channel 2 Bot: {'connected' if (tok and cid) else 'not set'}")
    has_api = bool(os.environ.get('GEMINI_API_KEY'))
    has_hermes = HERMES_GEMINI.exists()
    lines.append(f"  {'✅' if (has_api or has_hermes) else '⚠️'} Art Gen: {'Gemini API' if has_api else ('Hermes Gemini fallback' if has_hermes else 'manual')}")
    print('\n'.join(lines))
    return 0 if ok else 1


def cmd_draft(slug, feedback=''):
    """Gate 1: Write idea.md (3 non-ragebait hooks + verified sources), script.md, and art/cast.json."""
    ep_dir = ROOT / 'episodes' / slug
    if not ep_dir.exists():
        raise FileNotFoundError(f'Episode folder missing: {ep_dir}')
    st = load_state(slug)
    fmt = st.get('format', 'short')
    topic = st.get('topic', slug)

    fb_block = f'\nThe user requested these changes to the existing draft:\n<<<{feedback}>>>\nUpdate idea.md, script.md, and art/cast.json to apply every point.\n' if feedback else ''
    prompt = f"""You are the Channel 2 Creative Director working inside {ROOT}.
Read: AGENTS.md, brand/channel.yaml, brand/show_bible.md, brand/hook_playbook.md, brand/directing_playbook.md, brand/art_prompts.md, brand/memory/episode_log.yaml, and assets/LIBRARY.md.

Episode folder: episodes/{slug}/
Topic: "{topic}"
Format: {fmt} ({'9:16 55-70s looping Short' if fmt == 'short' else '16:9 6-10 min chaptered Long-Form'})
{fb_block}
Do ONLY Gate 1 (do NOT render video or run voice yet):
1. Pick a hook_type, structure, palette, and opening_set that DIFFER from the last entry in brand/memory/episode_log.yaml.
2. Verify all science/history facts using WebSearch if needed.
3. Write episodes/{slug}/idea.md with: Concept, chosen hook_type/structure/palette, 3 classy non-ragebait Hook Options (A/B/C), and Verified Facts + Sources.
4. Write episodes/{slug}/script.md with: Part 1 Clean Narration (numbered lines), Part 2 Performance Narration, and Part 3 Visual Directing Shot Sheet (using cinematic angles from brand/directing_playbook.md: OTS, top-down, cutaway, spotlight close-up, wide scale reveal).
5. Write episodes/{slug}/art/cast.json: a JSON array of ONLY the new cutouts needed (max 4 for short, max 8 for long), each object:
   {{"file": "art/<name>.png", "prompt": "<Sample B Theatrical Miniature Diorama Paper-Cut prompt per brand/art_prompts.md>", "ref": ["assets/cast/style_ref.png"]}}
   Use [] if no new cutouts are needed.
6. Write a short, phone-friendly summary (under 1800 chars) to episodes/{slug}/gate1_summary.txt showing: the 3 hook options, the full clean script, and the short list of new cutouts.
"""
    save_state(slug, {'stage': 'drafting'})
    _run_claude(prompt, timeout=480)
    save_state(slug, {'stage': 'gate1'})
    summary_p = ep_dir / 'gate1_summary.txt'
    txt = summary_p.read_text(encoding='utf-8') if summary_p.exists() else (ep_dir / 'script.md').read_text(encoding='utf-8')[:2200]
    print(txt)
    return 0


def cmd_make_art(slug):
    """Gate 2: Generate cutouts in art/cast.json (Gemini API or Hermes Gemini fallback) and run cut_sheet.py."""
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

    save_state(slug, {'stage': 'making_art'})
    has_api = bool(os.environ.get('GEMINI_API_KEY'))
    made = []

    if not has_api and HERMES_CHROME.exists():
        subprocess.run([str(HERMES_CHROME)], capture_output=True, timeout=30)

    for idx, it in enumerate(items, 1):
        rel = it['file']
        raw_out = ep_dir / rel
        raw_out.parent.mkdir(parents=True, exist_ok=True)
        nobg_out = raw_out.with_name(raw_out.stem + '_nobg.png')
        if nobg_out.exists():
            made.append(nobg_out)
            continue

        if has_api:
            # Direct Gemini Image API (fast & zero browser breakage)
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

        # Auto-cut plain background to transparent cutout
        subprocess.run([PY, str(ROOT / 'scripts' / 'cut_sheet.py'), str(raw_out), '-o', str(nobg_out)], check=True)
        made.append(nobg_out)
        tg_send_file('photo', str(raw_out), f'[{slug}] Art {idx}/{len(items)}: {raw_out.name}')

    save_state(slug, {'stage': 'gate2'})
    print(f'Art ready: {len(made)} cutout(s) prepared.')
    return 0


def _run_cli(ep_yaml, *args):
    cmd = [PY, '-m', 'engine.cli', str(ep_yaml), *args]
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise RuntimeError(f"CLI failed: {' '.join(args)} (exit {r.returncode})")


def cmd_gate3_prep(slug, feedback=''):
    """Gate 3: Build episode.yaml + world.yaml (via Claude CLI if script exists) -> VoiceStudio -> draft stills -> safezones -> test5s."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    save_state(slug, {'stage': 'building_storyboard'})

    if (ep_dir / 'script.md').exists() and Path(CLAUDE_BIN).exists():
        fb = f'\nApply user feedback:\n<<<{feedback}>>>\n' if feedback else ''
        prompt = f"""You are building Gate 3 for Channel 2 episode `{slug}` inside {ROOT}.
Read: episodes/{slug}/script.md, brand/channel.yaml, brand/directing_playbook.md, templates/short_episode.yaml, templates/world_diorama.yaml, and list episodes/{slug}/art/.
{fb}
1. Write valid episodes/{slug}/episode.yaml (using VoiceStudio provider from brand/channel.yaml, inline [tag]/[*stamp] sparingly, stereo SFX cues, and scenes mapped to Blender 3D shots).
2. Write valid episodes/{slug}/world.yaml using voice time-refs (`during: ["1", "2$"]`), varied camera angles from brand/directing_playbook.md (OTS, top-down, cutaway, spotlight close-up, wide reveal), and any *_nobg.png cutouts in episodes/{slug}/art/.
3. Run `.venv/bin/python -m engine.cli episodes/{slug}/episode.yaml lint` and fix any lint errors until it prints `lint: OK`.
Do NOT run full 1080p render yet.
"""
        _run_claude(prompt, timeout=480)

    _run_cli(ep_yaml, 'lint')
    _run_cli(ep_yaml, 'voice')
    _run_cli(ep_yaml, 'world', '--draft', '--stills')
    _run_cli(ep_yaml, 'preview')
    _run_cli(ep_yaml, 'test5s')
    save_state(slug, {'stage': 'gate3'})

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
    print(f'Gate 3 ready for {slug}.')
    return 0


def cmd_render_final(slug):
    """Gate 4: Full 1080p Blender 3D render -> 30fps composite -> stereo -14 LUFS master -> thumbnails -> Telegram."""
    ep_dir = ROOT / 'episodes' / slug
    ep_yaml = ep_dir / 'episode.yaml'
    save_state(slug, {'stage': 'rendering'})
    _run_cli(ep_yaml, 'world', '--force')
    _run_cli(ep_yaml, 'full', '--force')

    # Generate clean cover/thumbnail from first Blender shot frame
    bgr = ep_dir / 'bgr'
    first_png = None
    if bgr.exists():
        for d in sorted(bgr.iterdir()):
            if d.is_dir() and not d.name.startswith('_'):
                pngs = sorted(d.glob('f_*.png'))
                if pngs:
                    first_png = pngs[len(pngs) // 2]
                    break
    if first_png:
        st = load_state(slug)
        title = (st.get('topic') or slug).upper()[:26]
        pub = ep_dir / 'publish'
        subprocess.run([PY, str(ROOT / 'scripts' / 'make_thumbnail.py'), str(first_png), title,
                        '--vertical', '-o', str(pub / 'cover_9x16.jpg')], check=False)
        subprocess.run([PY, str(ROOT / 'scripts' / 'make_thumbnail.py'), str(first_png), title,
                        '-o', str(pub / 'thumbnail_16x9.jpg')], check=False)

    save_state(slug, {'stage': 'gate4'})
    # Auto-Cleanup Crew (Stage 1): immediately purge redundant silent.mp4, mix.wav & temp scenes/
    # now that publish/final_*.mp4 is safely mastered & verified! Keep bgr/ until user approves or cleans.
    from engine import cleanup as CLN
    freed_tmp = CLN.cleanup_episode(ep_dir, purge=True, include_bgr=False)
    bgr_mb = CLN.bgr_size_mb(ep_dir)

    pub = ep_dir / 'publish'
    for cand in ('final_short_mobile.mp4', 'final_long_mobile.mp4', 'final_short.mp4', 'final_long.mp4'):
        p = pub / cand
        if p.exists():
            tg_send_file('video', str(p), f'[{slug}] FINAL VIDEO READY (auto-freed {freed_tmp:.1f} MB temp files)')
            break
    for thumb in ('cover_9x16.jpg', 'thumbnail_16x9.jpg'):
        p = pub / thumb
        if p.exists():
            tg_send_file('photo', str(p), f'[{slug}] {thumb}')
    print(f'Final render complete for {slug}. Auto-freed {freed_tmp:.1f} MB temp files; bgr/ = {bgr_mb:.1f} MB.')
    return 0


def main():
    ap = argparse.ArgumentParser(description='Channel 2 Automated Pipeline')
    ap.add_argument('cmd', choices=['doctor', 'draft', 'make-art', 'gate3-prep', 'render-final'])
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
    if args.cmd == 'gate3-prep':
        return cmd_gate3_prep(args.slug, feedback=args.feedback)
    if args.cmd == 'render-final':
        return cmd_render_final(args.slug)
    return 0


if __name__ == '__main__':
    sys.exit(main())
