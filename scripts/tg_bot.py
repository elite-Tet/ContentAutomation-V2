#!/usr/bin/env python3
"""ADHD-Friendly 1-Tap Telegram Studio Bot for Channel 2.

Zero commands to memorize:
- Persistent bottom thumb-menu: [🎬 New Video] [💡 Suggest Topics] [📂 My Episodes] [🩺 Health Check]
- 1-tap topic picker from brand/topic_bank.yaml (plus shuffle!)
- Guided big green Next-Step button at every gate (Approve -> Art -> Storyboard+5s Test -> Final Render -> Cleanup)
- Plain-text replies when tweaking anything (no slash commands needed!)
- 100% isolated from Channel 1's ~/.hermes/ bot.

Usage:
  .venv/bin/python scripts/tg_bot.py --init-chat   # Auto-detect chat ID + push menu buttons
  .venv/bin/python scripts/tg_bot.py --push-menu   # Push welcome dashboard + bottom keyboard right now
  .venv/bin/python scripts/tg_bot.py run           # Start long-polling bot daemon
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / '.env'
STATE_FILE = ROOT / 'episodes' / '.bot_state.json'
TOPIC_BANK = ROOT / 'brand' / 'topic_bank.yaml'
PY = str(ROOT / '.venv' / 'bin' / 'python')

sys.path.insert(0, str(ROOT))
from engine import load_env  # noqa: E402
from scripts import pipeline as PL  # noqa: E402

load_env(str(ENV_PATH))

# Persistent big thumb buttons always visible at the bottom of Telegram!
BOTTOM_KEYBOARD = {
    'keyboard': [
        [{'text': '🎬 New Video'}, {'text': '💡 Suggest Topics'}],
        [{'text': '📂 My Episodes'}, {'text': '🩺 Health Check'}],
    ],
    'resize_keyboard': True,
    'is_persistent': True,
}

STAGE_BADGE = {
    'new': '🆕 New',
    'drafting': '⏳ Drafting Script...',
    'gate1': '📝 Script Ready (Approve)',
    'making_art': '⏳ Drawing Art...',
    'gate2': '🎨 Art Ready (Approve)',
    'voicing': '⏳ Cloning Voice...',
    'gate3a_voice': '🎙️ Voice Ready (Listen & Approve)',
    'building_storyboard': '⏳ Building 3D Storyboard...',
    'gate3': '🎬 Storyboard + 5s Ready',
    'gate3b_storyboard': '🎬 Storyboard + 5s Ready',
    'rendering': '⏳ Rendering 1080p...',
    'gate4': '✅ Final Video Ready!',
    'done': '💾 Saved & Cleaned',
}


def _token():
    t = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not t:
        raise RuntimeError('TELEGRAM_BOT_TOKEN is empty in .env')
    return t


def _owner_id():
    return os.environ.get('TELEGRAM_CHAT_ID', '').strip()


def _api(method, params=None, timeout=35):
    url = f'https://api.telegram.org/bot{_token()}/{method}'
    data = urllib.parse.urlencode(params or {}).encode('utf-8') if params else None
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def send_msg(chat_id, text, inline=None, show_bottom=False):
    params = {'chat_id': str(chat_id), 'text': text[:4000]}
    if inline is not None:
        params['reply_markup'] = json.dumps({'inline_keyboard': inline})
    elif show_bottom:
        params['reply_markup'] = json.dumps(BOTTOM_KEYBOARD)
    return _api('sendMessage', params)


def _btn(label, data):
    return {'text': label, 'callback_data': data[:64]}


def _load_bot_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {'active_slug': '', 'awaiting': None, 'shown_topics': []}


def _save_bot_state(st):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, indent=2), encoding='utf-8')


def _load_topics():
    if TOPIC_BANK.exists():
        data = yaml.safe_load(TOPIC_BANK.read_text(encoding='utf-8')) or {}
        return data.get('topics') or []
    return []


def _list_episodes():
    ep_root = ROOT / 'episodes'
    if not ep_root.exists():
        return []
    return sorted([p.name for p in ep_root.iterdir() if p.is_dir() and not p.name.startswith('.')], reverse=True)


def _slug_short_id(slug):
    """Map slug to index for compact <=64-byte Telegram callback_data."""
    eps = _list_episodes()
    return eps.index(slug) if slug in eps else -1


def _slug_from_idx(idx_s):
    eps = _list_episodes()
    i = int(idx_s)
    return eps[i] if 0 <= i < len(eps) else None


def send_home(chat_id):
    bst = _load_bot_state()
    bst['awaiting'] = None
    _save_bot_state(bst)
    active = bst.get('active_slug') or 'None yet'
    send_msg(
        chat_id,
        f'🎬 Channel 2 Studio Dashboard\n'
        f'Active episode: {active}\n\n'
        f'Tap any button below — zero commands to type!',
        show_bottom=True,
    )
    rows = [
        [_btn('💡 Pick a Viral Topic Idea', 'm:ideas'), _btn('🎬 New Custom Topic', 'm:new')],
        [_btn('📂 Open My Episodes', 'm:eps'), _btn('🧹 Free Disk Space', 'm:clnall')],
        [_btn('🩺 Health Check', 'm:doc')],
    ]
    if bst.get('active_slug') and (ROOT / 'episodes' / bst['active_slug']).exists():
        idx = _slug_short_id(bst['active_slug'])
        if idx >= 0:
            rows.insert(0, [_btn(f"▶️ Resume: {bst['active_slug'][:26]}", f'ep:{idx}')])
    send_msg(chat_id, 'Quick Actions:', inline=rows)


def send_topic_suggestions(chat_id):
    topics = _load_topics()
    if not topics:
        send_msg(chat_id, 'Topic bank is empty. Tap 🎬 New Video to type a topic!')
        return
    picks = random.sample(topics, min(5, len(topics)))
    bst = _load_bot_state()
    bst['shown_topics'] = picks
    bst['awaiting'] = None
    _save_bot_state(bst)

    lines = ['💡 Pick a Channel 2 Topic (tap a number below!):\n']
    num_emoji = ['1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣']
    row1, row2 = [], []
    for i, t in enumerate(picks):
        lines.append(f"{num_emoji[i]} {t['title']}\n   ↳ {t.get('angle', '')}\n")
        b = _btn(f"{num_emoji[i]} Pick #{i + 1}", f'tp:{i}')
        (row1 if i < 3 else row2).append(b)
    rows = [row1]
    if row2:
        rows.append(row2)
    rows.append([_btn('🔄 Shuffle 5 More Ideas', 'm:ideas'), _btn('✍️ Type My Own', 'm:new')])
    rows.append([_btn('🏠 Home', 'm:home')])
    send_msg(chat_id, '\n'.join(lines), inline=rows)


def send_episode_card(chat_id, slug):
    ep_dir = ROOT / 'episodes' / slug
    if not ep_dir.exists():
        send_msg(chat_id, f'Episode not found: {slug}')
        return
    bst = _load_bot_state()
    bst['active_slug'] = slug
    bst['awaiting'] = None
    _save_bot_state(bst)

    st = PL.load_state(slug)
    stage = st.get('stage', 'new')
    badge = STAGE_BADGE.get(stage, stage)
    fmt = st.get('format', 'short')
    topic = st.get('topic', slug)
    idx = _slug_short_id(slug)

    # Smart big green primary Next-Step button depending on current stage!
    rows = []
    if stage in ('new', 'drafting'):
        rows.append([_btn('📝 Step 1: Draft Script + 3 Hooks', f'go:draft:{idx}')])
    elif stage == 'gate1':
        rows.append([_btn('✅ Approve Script → Make Art', f'go:art:{idx}')])
        rows.append([_btn('⏭ Skip Art → Clone Voice', f'go:voc:{idx}'), _btn('✏️ Tweak Script', f'tw:draft:{idx}')])
    elif stage in ('gate2', 'making_art'):
        rows.append([_btn('✅ Approve Art → Clone Voice First', f'go:voc:{idx}')])
        rows.append([_btn('🔄 Redo Art', f'go:art:{idx}')])
    elif stage in ('gate3a_voice', 'voicing'):
        rows.append([_btn('✅ Voice Approved → 3D Storyboard & 5s Test', f'go:sb:{idx}')])
        rows.append([_btn('✏️ Tweak Voice / Lines', f'tw:voc:{idx}'), _btn('🔁 Re-Clone Voice', f'go:voc:{idx}')])
    elif stage in ('gate3', 'gate3b_storyboard', 'building_storyboard'):
        rows.append([_btn('🚀 Approve → Render Full 1080p', f'go:fin:{idx}')])
        rows.append([_btn('✏️ Tweak Scenes / Camera', f'tw:sb:{idx}'), _btn('🔁 Redo Storyboard', f'go:sb:{idx}')])
    elif stage in ('gate4', 'rendering'):
        rows.append([_btn('💾 Keep & Clean Disk (bgr/)', f'go:cln:{idx}')])
        if fmt == 'long':
            rows.append([_btn('📱 Extract 9:16 Shorts', f'go:rep:{idx}')])
        rows.append([_btn('🔁 Re-Render Final', f'go:fin:{idx}')])
    else:
        rows.append([_btn('🎙️ Re-Run Voice Check', f'go:voc:{idx}')])

    # Manual jump buttons (always handy if you want to jump straight to any stage)
    rows.append([
        _btn('📝 Script', f'go:draft:{idx}'),
        _btn('🎨 Art', f'go:art:{idx}'),
        _btn('🎙️ Voice', f'go:voc:{idx}'),
        _btn('🎬 Board', f'go:sb:{idx}'),
        _btn('🚀 Final', f'go:fin:{idx}'),
    ])
    rows.append([_btn('🧹 Cleanup Disk', f'go:cln:{idx}'), _btn('📂 All Episodes', 'm:eps'), _btn('🏠 Home', 'm:home')])

    send_msg(
        chat_id,
        f'🎬 Episode: {slug}\n'
        f'📌 Topic: {topic}\n'
        f'📐 Format: {"📱 9:16 Short" if fmt == "short" else "🖥️ 16:9 Long"}\n'
        f'📍 Status: {badge}\n\n'
        f'Tap the top button to keep moving forward:',
        inline=rows,
    )


def send_episodes_list(chat_id):
    eps = _list_episodes()[:10]
    if not eps:
        send_msg(chat_id, 'No episodes yet! Tap 💡 Suggest Topics or 🎬 New Video.', inline=[[_btn('💡 Suggest Topics', 'm:ideas')]])
        return
    rows = []
    for i, slug in enumerate(eps):
        st = PL.load_state(slug)
        badge = STAGE_BADGE.get(st.get('stage', 'new'), '🆕')
        rows.append([_btn(f'{badge} · {slug[:24]}', f'ep:{i}')])
    rows.append([_btn('🎬 New Video', 'm:new'), _btn('🏠 Home', 'm:home')])
    send_msg(chat_id, '📂 Tap any episode to open its 1-tap controls:', inline=rows)


def _create_episode_and_start(chat_id, topic, fmt):
    r = subprocess.run([PY, 'scripts/new_episode.py', topic, '--format', fmt], cwd=str(ROOT), capture_output=True, text=True)
    m = re.search(r'Created episode:\s*(.+)', r.stdout)
    if r.returncode != 0 or not m:
        send_msg(chat_id, f'❌ Could not create episode:\n{(r.stdout + r.stderr)[-500:]}')
        return
    slug = Path(m.group(1).strip()).name
    PL.save_state(slug, {'topic': topic, 'format': fmt, 'stage': 'new'})
    bst = _load_bot_state()
    bst['active_slug'] = slug
    bst['awaiting'] = None
    _save_bot_state(bst)
    idx = _slug_short_id(slug)
    send_msg(
        chat_id,
        f'✅ Created {"📱 9:16 Short" if fmt == "short" else "🖥️ 16:9 Long"}:\n`{slug}`\n\n'
        f'Tap below to auto-draft the script, 3 hooks & cast list!',
        inline=[
            [_btn('📝 Auto-Draft Script + 3 Hooks Now', f'go:draft:{idx}')],
            [_btn('📂 Open Episode Controls', f'ep:{idx}'), _btn('🏠 Home', 'm:home')],
        ],
    )


def _run_step_bg(chat_id, slug, action, feedback=''):
    idx = _slug_short_id(slug)
    labels = {
        'draft': ('📝 Drafting Script + 3 Hooks (~1 min)...', [PY, 'scripts/pipeline.py', 'draft', slug] + (['--feedback', feedback] if feedback else [])),
        'art':   ('🎨 Generating Sample B Paper-Cut Art...', [PY, 'scripts/pipeline.py', 'make-art', slug]),
        'voc':   ('🎙️ Cloning Voice in VoiceStudio + Aligning Words...', [PY, 'scripts/pipeline.py', 'voice-prep', slug] + (['--feedback', feedback] if feedback else [])),
        'sb':    ('🎬 Building 3D Storyboard + Safe Zones + 5s Preview...', [PY, 'scripts/pipeline.py', 'storyboard-prep', slug] + (['--feedback', feedback] if feedback else [])),
        'g3':    ('🎬 Running Voice + 3D Storyboard...', [PY, 'scripts/pipeline.py', 'gate3-prep', slug] + (['--feedback', feedback] if feedback else [])),
        'fin':   ('🚀 Rendering Full 1080p 3D World + Stereo Master + A/B Kit...', [PY, 'scripts/pipeline.py', 'render-final', slug]),
        'rep':   ('📱 Extracting 9:16 Shorts from 16:9 Episode...', [PY, '-m', 'engine.cli', f'episodes/{slug}/episode.yaml', 'repurpose']),
        'cln':   ('🧹 Running Cleanup Crew (freeing Blender bgr/ & temp files)...', [PY, '-m', 'engine.cleanup', f'episodes/{slug}', '--purge']),
    }
    start_msg, cmd = labels[action]
    # Note: draft/art/voc/sb/g3/fin send their own live-updating step-by-step progress card!
    if action in ('rep', 'cln'):
        send_msg(chat_id, f'[{slug}]\n{start_msg}')

    def worker():
        try:
            r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=3600)
            out = (r.stdout or '').strip()
            err = (r.stderr or '').strip()
            if r.returncode != 0:
                send_msg(
                    chat_id,
                    f'❌ [{slug}] Step `{action}` failed:\n{(err or out)[-1200:]}',
                    inline=[[_btn('🔁 Retry Step', f'go:{action}:{idx}'), _btn('📂 Episode Card', f'ep:{idx}')]],
                )
                return

            if action == 'draft':
                send_msg(chat_id, f'📝 GATE 1 — Script & 3 Hooks Ready:\n\n{out[:3300]}')
                send_msg(
                    chat_id,
                    'What do you think? Tap a button below:',
                    inline=[
                        [_btn('✅ Approve → Make Art', f'go:art:{idx}')],
                        [_btn('⏭ Skip Art → Clone Voice', f'go:voc:{idx}'), _btn('✏️ Tweak Script', f'tw:draft:{idx}')],
                        [_btn('🔄 Redo Script', f'go:draft:{idx}'), _btn('🏠 Home', 'm:home')],
                    ],
                )
            elif action == 'art':
                send_msg(
                    chat_id,
                    f'🎨 GATE 2 — Art Cutouts Ready!\n{out[-500:]}',
                    inline=[
                        [_btn('✅ Approve Art → Clone Voice First', f'go:voc:{idx}')],
                        [_btn('🔄 Redo Art', f'go:art:{idx}'), _btn('🏠 Home', 'm:home')],
                    ],
                )
            elif action == 'voc':
                send_msg(
                    chat_id,
                    '🎙️ GATE 3A — Listen to your cloned voice clip above!\nApprove it before we spend time rendering the 3D storyboard:',
                    inline=[
                        [_btn('✅ Voice Approved → Build 3D Storyboard & 5s Test', f'go:sb:{idx}')],
                        [_btn('✏️ Tweak Voice / Script', f'tw:voc:{idx}'), _btn('🔁 Re-Clone Voice', f'go:voc:{idx}')],
                        [_btn('🏠 Home', 'm:home')],
                    ],
                )
            elif action in ('sb', 'g3'):
                send_msg(
                    chat_id,
                    '🎬 GATE 3B — Storyboard, Safe Zones & 5s Motion Test sent above!\nCheck framing & motion, then tap:',
                    inline=[
                        [_btn('🚀 Approve → Render Full 1080p', f'go:fin:{idx}')],
                        [_btn('✏️ Tweak Scenes / Camera', f'tw:sb:{idx}'), _btn('🔁 Redo Storyboard', f'go:sb:{idx}')],
                        [_btn('🎙️ Redo Voice Instead', f'go:voc:{idx}'), _btn('🏠 Home', 'm:home')],
                    ],
                )
            elif action == 'fin':
                send_msg(
                    chat_id,
                    '🎉 GATE 4 — Final 1080p Video, A/B Thumbnails & Ready-to-Post Copy sent above!',
                    inline=[
                        [_btn('💾 Keep & Clean Disk (bgr/)', f'go:cln:{idx}')],
                        [_btn('✏️ Request Edits', f'tw:sb:{idx}'), _btn('🏠 Home', 'm:home')],
                    ],
                )
            elif action == 'cln':
                PL.save_state(slug, {'stage': 'done'})
                send_msg(chat_id, f'✅ Cleaned up heavy files for `{slug}`!\n{out[-600:]}', inline=[[_btn('💡 Start Next Video', 'm:ideas'), _btn('🏠 Home', 'm:home')]])
            else:
                send_msg(chat_id, f'✅ Done:\n{out[-1000:]}', inline=[[_btn('📂 Episode Card', f'ep:{idx}'), _btn('🏠 Home', 'm:home')]])
        except Exception as e:
            send_msg(chat_id, f'❌ [{slug}] Error: {e}', inline=[[_btn('🔁 Retry', f'go:{action}:{idx}'), _btn('🏠 Home', 'm:home')]])

    threading.Thread(target=worker, daemon=True).start()


def handle_callback(chat_id, data):
    parts = data.split(':')
    head = parts[0]

    if head == 'm':
        sub = parts[1]
        if sub == 'home':
            send_home(chat_id)
        elif sub == 'ideas':
            send_topic_suggestions(chat_id)
        elif sub == 'eps':
            send_episodes_list(chat_id)
        elif sub == 'doc':
            r = subprocess.run([PY, 'scripts/pipeline.py', 'doctor'], cwd=str(ROOT), capture_output=True, text=True)
            send_msg(chat_id, (r.stdout + r.stderr).strip(), inline=[[_btn('🏠 Home', 'm:home')]])
        elif sub == 'clnall':
            r = subprocess.run([PY, '-m', 'engine.cleanup', '--all', '--purge'], cwd=str(ROOT), capture_output=True, text=True)
            send_msg(chat_id, f'🧹 Cleanup Crew Done!\n\n{(r.stdout + r.stderr).strip()[-1800:]}', inline=[[_btn('🏠 Home', 'm:home')]])
        elif sub == 'new':
            send_msg(
                chat_id,
                '🎬 Pick your video format:',
                inline=[
                    [_btn('📱 9:16 Short (YT / TikTok / IG / FB)', 'nf:short')],
                    [_btn('🖥️ 16:9 Long-Form (YouTube)', 'nf:long')],
                    [_btn('💡 Actually, Give Me Topic Ideas', 'm:ideas')],
                    [_btn('🏠 Cancel', 'm:home')],
                ],
            )
    elif head == 'nf':
        fmt = parts[1]
        bst = _load_bot_state()
        bst['awaiting'] = {'kind': 'new_topic', 'format': fmt}
        _save_bot_state(bst)
        send_msg(
            chat_id,
            f'✍️ Type your topic for the {"📱 9:16 Short" if fmt == "short" else "🖥️ 16:9 Long"} right now (just plain English, no command needed!):',
            inline=[[_btn('💡 Pick a Suggested Idea Instead', 'm:ideas'), _btn('❌ Cancel', 'm:home')]],
        )
    elif head == 'tp':
        t_idx = int(parts[1])
        bst = _load_bot_state()
        picks = bst.get('shown_topics') or []
        if 0 <= t_idx < len(picks):
            title = picks[t_idx]['title']
            send_msg(
                chat_id,
                f'✨ Selected:\n"{title}"\n\nChoose format:',
                inline=[
                    [_btn('📱 Make 9:16 Short', f'tpf:{t_idx}:short')],
                    [_btn('🖥️ Make 16:9 Long', f'tpf:{t_idx}:long')],
                    [_btn('⬅️ Back to Ideas', 'm:ideas')],
                ],
            )
    elif head == 'tpf':
        t_idx, fmt = int(parts[1]), parts[2]
        bst = _load_bot_state()
        picks = bst.get('shown_topics') or []
        if 0 <= t_idx < len(picks):
            _create_episode_and_start(chat_id, picks[t_idx]['title'], fmt)
    elif head == 'ep':
        slug = _slug_from_idx(parts[1])
        if slug:
            send_episode_card(chat_id, slug)
        else:
            send_episodes_list(chat_id)
    elif head == 'go':
        action, idx = parts[1], parts[2]
        slug = _slug_from_idx(idx)
        if slug:
            _run_step_bg(chat_id, slug, action)
        else:
            send_episodes_list(chat_id)
    elif head == 'tw':
        action, idx = parts[1], parts[2]
        slug = _slug_from_idx(idx)
        if slug:
            bst = _load_bot_state()
            bst['awaiting'] = {'kind': 'tweak', 'action': action, 'slug': slug}
            _save_bot_state(bst)
            send_msg(
                chat_id,
                f'✏️ Tell me what you want changed for `{slug}` in plain English (e.g., "make hook 2 punchier" or "slower voice"):',
                inline=[[_btn('❌ Cancel', f'ep:{idx}')]],
            )


def handle_text(chat_id, text):
    t = text.strip()
    # Bottom persistent keyboard taps!
    if t == '🎬 New Video':
        handle_callback(chat_id, 'm:new')
        return
    if t == '💡 Suggest Topics':
        send_topic_suggestions(chat_id)
        return
    if t == '📂 My Episodes':
        send_episodes_list(chat_id)
        return
    if t == '🩺 Health Check':
        handle_callback(chat_id, 'm:doc')
        return
    if t.lower().startswith(('/start', '/help', '/menu', 'menu', 'home')):
        send_home(chat_id)
        return

    # Check if we're waiting for plain-English user input (new topic or feedback tweak!)
    bst = _load_bot_state()
    wait = bst.get('awaiting')
    if wait:
        bst['awaiting'] = None
        _save_bot_state(bst)
        if wait['kind'] == 'new_topic':
            _create_episode_and_start(chat_id, t, wait['format'])
            return
        if wait['kind'] == 'tweak':
            _run_step_bg(chat_id, wait['slug'], wait['action'], feedback=t)
            return

    # If user just casually drops ANY topic idea in chat -> 1-tap Short or Long!
    bst['shown_topics'] = [{'title': t, 'angle': ''}]
    _save_bot_state(bst)
    send_msg(
        chat_id,
        f'🎬 Make a video about:\n"{t}"?',
        inline=[
            [_btn('📱 Yes — 9:16 Short', 'tpf:0:short'), _btn('🖥️ Yes — 16:9 Long', 'tpf:0:long')],
            [_btn('💡 Show Suggested Topics', 'm:ideas'), _btn('🏠 Home', 'm:home')],
        ],
    )


def register_bot_menu():
    _api('setMyCommands', {
        'commands': json.dumps([
            {'command': 'menu', 'description': 'Open 1-tap Channel 2 Studio Dashboard'},
        ]),
    })


def push_menu():
    cid = _owner_id()
    if not cid:
        print('TELEGRAM_CHAT_ID not set. Run --init-chat first.')
        return 1
    register_bot_menu()
    send_home(cid)
    print(f'Pushed 1-tap dashboard + bottom keyboard to Telegram chat {cid}.')
    return 0


def init_chat():
    res = _api('getUpdates', {'limit': 20})
    updates = res.get('result') or []
    cid = None
    for u in reversed(updates):
        msg = u.get('message') or (u.get('callback_query') or {}).get('message') or {}
        chat = msg.get('chat') or {}
        if chat.get('id'):
            cid = str(chat['id'])
            break
    if not cid:
        print('No messages found. Send /start to your bot first.')
        return 1
    txt = ENV_PATH.read_text(encoding='utf-8') if ENV_PATH.exists() else ''
    if re.search(r'^TELEGRAM_CHAT_ID=.*$', txt, re.M):
        txt = re.sub(r'^TELEGRAM_CHAT_ID=.*$', f'TELEGRAM_CHAT_ID={cid}', txt, flags=re.M)
    else:
        txt = txt.rstrip() + f'\nTELEGRAM_CHAT_ID={cid}\n'
    ENV_PATH.write_text(txt, encoding='utf-8')
    os.environ['TELEGRAM_CHAT_ID'] = cid
    register_bot_menu()
    send_home(cid)
    print(f'Connected chat {cid} and sent 1-tap dashboard.')
    return 0


def run_bot():
    owner = _owner_id()
    if not owner:
        print('TELEGRAM_CHAT_ID not set. Run --init-chat first.')
        return 1
    register_bot_menu()
    print(f'Channel 2 1-Tap Telegram Bot listening (owner={owner})...')
    offset = 0
    while True:
        try:
            res = _api('getUpdates', {'offset': offset, 'timeout': 25}, timeout=35)
            for u in res.get('result') or []:
                offset = u['update_id'] + 1
                if 'message' in u:
                    msg = u['message']
                    cid = str((msg.get('chat') or {}).get('id', ''))
                    if cid != owner:
                        continue
                    if msg.get('text'):
                        handle_text(cid, msg['text'])
                elif 'callback_query' in u:
                    cq = u['callback_query']
                    cid = str(((cq.get('message') or {}).get('chat') or {}).get('id', ''))
                    if cid != owner:
                        continue
                    _api('answerCallbackQuery', {'callback_query_id': cq['id']})
                    handle_callback(cid, cq.get('data') or '')
        except KeyboardInterrupt:
            print('Stopped.')
            return 0
        except Exception as e:
            print(f'[warn] poll error: {e}')
            time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description='Channel 2 1-Tap ADHD-Friendly Telegram Bot')
    ap.add_argument('--init-chat', action='store_true')
    ap.add_argument('--push-menu', action='store_true')
    ap.add_argument('cmd', nargs='?', choices=['run'])
    args = ap.parse_args()
    if args.init_chat:
        return init_chat()
    if args.push_menu:
        return push_menu()
    if args.cmd == 'run':
        return run_bot()
    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())
