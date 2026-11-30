#!/usr/bin/env python3
"""Generate High-CTR A/B Thumbnails (9:16 Short / 16:9 Long) + Multi-Platform Publish Kit.

Reads AI-crafted hooks from `publish/hooks.json` when present (written during Gate 1/4),
or uses smart keyword extraction (NEVER gibberish first-3-word slicing!).
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import spec as SP  # noqa: E402
from scripts import make_thumbnail as MT  # noqa: E402

STOP_WORDS = {
    'how', 'why', 'what', 'when', 'where', 'who', 'if', 'the', 'a', 'an', 'of', 'to', 'in', 'on',
    'for', 'and', 'or', 'is', 'are', 'was', 'were', 'did', 'do', 'does', 'one', 'tiny', 'really',
    'actually', 'made', 'make', 'this', 'that', 'just', 'only', 'every', 'all', 'about', 'with',
    'stronger', 'weaker', 'bigger', 'smaller', 'faster', 'slower', 'exactly', 'would', 'could', 'have', 'your',
    'they', 'their', 'went', 'were', 'happened', 'happens', 'disappeared', 'everyone', 'same', 'time', 'seconds',
}


def _fmt_ts(sec):
    s = max(0, int(round(sec)))
    return f'{s // 60}:{s % 60:02d}'


def _clean_plain_text(s):
    """Strip LaTeX, markdown bold/italics/backticks, and extra whitespace for crisp YouTube descriptions."""
    s = re.sub(r'\$[^$]*\$', '', s)
    s = re.sub(r'[*_`]+', '', s)
    s = re.sub(r'^Sources?:\s*', '', s, flags=re.I)
    s = re.sub(r'\s+', ' ', s).strip(' -—:;,.')
    return s


def _smart_truncate(text, max_len):
    """Truncate cleanly at a word boundary (never chop mid-word like 'leave Ear'!)."""
    text = re.sub(r'\s+', ' ', (text or '').strip())
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(' ', 1)[0].rstrip(' ,;:-—…')
    return (cut or text[:max_len - 1]).rstrip() + '…'


def _extract_sources(idea_path, max_items=3):
    """Extract at most 3 concise source names/citations (NEVER multi-paragraph textbook dumps!)."""
    if not idea_path.exists():
        return []
    txt = idea_path.read_text(encoding='utf-8', errors='ignore')
    raw_lines, in_src = [], False
    for line in txt.splitlines():
        if re.search(r'verified facts|sources', line, re.I):
            in_src = True
            continue
        if in_src and line.startswith('## '):
            break
        if in_src and line.strip().startswith(('-', '*', '•')):
            clean = line.strip().lstrip('-*• ').strip()
            if clean and clean != 'Fact 1 (Source)':
                raw_lines.append(clean)

    # Prefer explicit named citations ("Source:", journal/study/NASA/Nature/Cell/etc.) first
    cited = [l for l in raw_lines if re.search(r'source:|nature|cell|nasa|science|study|et al\.|\(\d{4}\)|university|journal', l, re.I)]
    chosen = cited or raw_lines
    out = []
    for item in chosen:
        c = _clean_plain_text(item)
        # Keep only the citation part before long explanatory dashes
        if ' — ' in c and len(c) > 60:
            c = c.split(' — ', 1)[0].strip()
        m_cite = re.search(r'([A-Z][A-Za-z\-]+)[^()]*?\((\d{4})\)[^A-Za-z]*(?:["\u201c][^"\u201d]+["\u201d],?\s*)?([A-Z][A-Za-z ]{2,30})?', c)
        if m_cite and len(c) > 60:
            c = f"{m_cite.group(1)} et al. ({m_cite.group(2)})" + (f", {m_cite.group(3).strip()}" if m_cite.group(3) else '')
        if c:
            out.append(_smart_truncate(c, 82))
        if len(out) >= max_items:
            break
    return out


def _topic_hashtags(title, is_short=True, custom=None):
    """Build 5-6 crisp, topic-matched hashtags guaranteed to appear in YouTube description."""
    tags = []
    if custom and isinstance(custom, list):
        for t in custom:
            tok = str(t).strip()
            if tok:
                tags.append(tok if tok.startswith('#') else f'#{tok}')
    base = ['#Shorts', '#WhatIf', '#Science'] if is_short else ['#WhatIf', '#Science', '#Explained']
    for b in base:
        if b.lower() not in {x.lower() for x in tags}:
            tags.append(b)
    # Extract 2-3 punchy topic keywords from the episode title
    clean = re.sub(r'[^A-Za-z0-9\s]', ' ', title or '')
    for w in clean.split():
        wl = w.lower()
        if len(wl) >= 4 and wl not in STOP_WORDS and not wl.isdigit():
            tag = '#' + w.capitalize()
            if tag.lower() not in {x.lower() for x in tags}:
                tags.append(tag)
        if len(tags) >= 6:
            break
    for extra in ('#Facts', '#DidYouKnow'):
        if len(tags) < 5 and extra.lower() not in {x.lower() for x in tags}:
            tags.append(extra)
    return tags[:6]


def _pick_bg_frames(ep_dir):
    frames = []
    bgr = ep_dir / 'bgr'
    if bgr.is_dir():
        for d in sorted(bgr.iterdir()):
            if d.is_dir() and not d.name.startswith('_'):
                pngs = sorted(d.glob('f_*.png'))
                if pngs:
                    frames.append(pngs[len(pngs) // 2])
    if len(frames) < 2:
        pub = ep_dir / 'publish'
        mp4 = next((pub / c for c in ('final_short.mp4', 'final_long.mp4') if (pub / c).exists()), None)
        if mp4:
            tmp_dir = ep_dir / 'previews'
            tmp_dir.mkdir(exist_ok=True)
            for idx, ts in enumerate(('1.2', '4.0'), 1):
                out_p = tmp_dir / f'_thumb_src_{idx}.png'
                subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', ts, '-i', str(mp4), '-frames:v', '1', str(out_p)], check=False)
                if out_p.exists():
                    frames.append(out_p)
    if not frames:
        return None, None
    return str(frames[0]), str(frames[min(1, len(frames) - 1)])


def _smart_thumb_hooks(title):
    """Extract punchy 2-4 word visual thumbnail hooks (never meaningless leading filler words!)."""
    clean = re.sub(r'[^A-Za-z0-9\s\'-]', '', title).strip()
    words = clean.split()
    strong = [w for w in words if w.lower() not in STOP_WORDS]
    if len(strong) >= 3:
        hook_a = ' '.join(strong[-3:]).upper()
        hook_b = ' '.join(strong[:2] + ['MISTAKE' if 'mistake' in title.lower() else 'SECRET']).upper()
    elif len(strong) >= 2:
        hook_a = ' '.join(strong).upper()
        hook_b = (strong[-1] + ' EXPLAINED').upper()
    else:
        hook_a = ' '.join(words[-3:]).upper() or 'HIDDEN MECHANICS'
        hook_b = 'THE REAL CAUSE'
    if hook_b == hook_a:
        hook_b = 'THE HIDDEN FLAW'
    return hook_a, hook_b


def build_publish_kit(ep_dir, fmt_override=None, title_a='', title_b='', thumb_text_a='', thumb_text_b='',
                      tiktok_title='', fb_title='', pinned_q=''):
    ep_dir = Path(ep_dir).resolve()
    ep_yaml = ep_dir / 'episode.yaml'
    cfg = SP.read_yaml(str(ep_yaml)) if ep_yaml.exists() else {}
    fmt = fmt_override or cfg.get('format', 'short')
    is_short = (fmt == 'short')

    pub_dir = ep_dir / 'publish'
    pub_dir.mkdir(parents=True, exist_ok=True)

    # Read optional AI-crafted hooks.json so thumbnails & A/B titles are genuinely human-sharp!
    hooks = {}
    hooks_p = pub_dir / 'hooks.json'
    if hooks_p.exists():
        try:
            hooks = json.loads(hooks_p.read_text(encoding='utf-8'))
        except Exception:
            hooks = {}

    base_title = (cfg.get('title') or ep_dir.name).strip()
    lines = SP.lines_text(cfg) if cfg.get('lines') else []
    hook_line = lines[0] if lines else base_title
    timings_p = ep_dir / 'voice' / 'timings.json'
    timings = json.loads(timings_p.read_text(encoding='utf-8')) if timings_p.exists() else {}

    def_ta, def_tb = _smart_thumb_hooks(base_title)
    yt_title_a = _smart_truncate(title_a or hooks.get('title_A') or base_title, 68)
    yt_title_b = _smart_truncate(title_b or hooks.get('title_B') or f'The Real Science Behind: {base_title}', 68)
    tk_short = _smart_truncate(tiktok_title or hooks.get('tiktok_title') or base_title, 60)
    fb_short = _smart_truncate(fb_title or hooks.get('fb_title') or base_title, 60)
    ta_txt = (thumb_text_a or hooks.get('thumb_A') or def_ta).upper()
    tb_txt = (thumb_text_b or hooks.get('thumb_B') or def_tb).upper()

    bg_a, bg_b = _pick_bg_frames(ep_dir)
    thumb_a_path, thumb_b_path = None, None
    art_dir = str(ep_dir / 'art') if (ep_dir / 'art').is_dir() else None
    if bg_a or art_dir:
        thumb_a_path, thumb_b_path = MT.make_ab_pair(bg_a, bg_b, ta_txt, tb_txt, str(pub_dir), fmt=fmt, art_dir=art_dir)

    # Clean up temporary extracted fallback frames if any
    for tmp_f in (ep_dir / 'previews').glob('_thumb_src_*.png'):
        tmp_f.unlink(missing_ok=True)

    chapters = []
    if not is_short and timings.get('lines') and cfg.get('scenes'):
        L = {ln['i']: ln for ln in timings['lines']}
        for idx, sc in enumerate(cfg['scenes']):
            l0 = (sc.get('lines') or [1])[0]
            t0 = 0.0 if idx == 0 else L.get(l0, {}).get('start', 0.0)
            label = sc.get('name', f'Chapter {idx + 1}').replace('_', ' ').title()
            chapters.append(f'{_fmt_ts(t0)} {label}')

    sources = _extract_sources(ep_dir / 'idea.md', max_items=2 if is_short else 4)
    hashtags_yt = _topic_hashtags(base_title, is_short=is_short, custom=hooks.get('hashtags'))
    hashtags_tk = [h.lower() for h in hashtags_yt if h.lower() != '#shorts'][:4] + ['#papercut', '#mindblown']
    hashtags_tk = list(dict.fromkeys(hashtags_tk))[:5]
    hashtags_fb = [h for h in hashtags_yt if h.lower() != '#shorts'][:4]
    question = pinned_q or hooks.get('pinned_comment') or 'Would you have spotted this before it happened? Tell me below!'

    # SHORT copy-paste YouTube description: hook + 1-line teaser + comment question + 1 compact source + hashtags.
    # Shorts stay under ~300 chars (fits above "...more"); long-form adds chapters. Hashtags ALWAYS last.
    clean_hook = _smart_truncate(_clean_plain_text(hook_line), 110)
    teaser = _smart_truncate(_clean_plain_text(hooks.get('yt_teaser') or ''), 90)
    desc_parts = [clean_hook]
    if teaser:
        desc_parts.append(teaser)
    desc_parts += ['', f'\U0001F447 {_smart_truncate(question, 100)}']
    if chapters:
        desc_parts += [''] + chapters
    short_src = [x for x in sources if len(x) <= 70][:1 if is_short else 3]
    if short_src:
        desc_parts += ['', 'Source: ' + ' | '.join(short_src)]
    desc_parts += ['', ' '.join(hashtags_yt[:5] if is_short else hashtags_yt)]
    yt_description = '\n'.join(desc_parts)

    meta = {
        'slug': ep_dir.name,
        'format': fmt,
        'thumbnails': {
            'orientation': 'vertical_9x16' if is_short else 'horizontal_16x9',
            'variant_A': os.path.relpath(thumb_a_path, ROOT) if thumb_a_path else None,
            'variant_B': os.path.relpath(thumb_b_path, ROOT) if thumb_b_path else None,
            'text_A': ta_txt,
            'text_B': tb_txt,
        },
        'youtube': {
            'title_A': yt_title_a,
            'title_B': yt_title_b,
            'description': yt_description,
            'hashtags': hashtags_yt,
            'tags': ['what if', 'science explained', 'history facts', 'paper cut animation', 'mini documentary', 'thought experiment'],
            'pinned_comment': question,
        },
        'tiktok': {'short_title': tk_short, 'caption': f"{tk_short} {' '.join(hashtags_tk)}"},
        'facebook': {'short_title': fb_short, 'caption': f"{fb_short}\n{question}\n{' '.join(hashtags_fb)}"},
        'instagram': {'caption': f"{tk_short}\n\n{question}\n{' '.join(hashtags_tk)}"},
    }
    (pub_dir / 'metadata.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')

    md = f"""# Multi-Platform Publish Kit — {base_title}

**Format:** {'9:16 Vertical Short' if is_short else '16:9 Horizontal Long-Form'}

---

## YouTube (A/B Testing Ready)
- **Thumbnail A (`{ta_txt}`):** `{os.path.basename(thumb_a_path) if thumb_a_path else 'n/a'}`
- **Thumbnail B (`{tb_txt}`):** `{os.path.basename(thumb_b_path) if thumb_b_path else 'n/a'}`
- **Title A:** `{yt_title_a}`
- **Title B:** `{yt_title_b}`

### YouTube Description
```text
{yt_description}
```

- **Pinned Comment:** {question}
- **Tags:** `{', '.join(meta['youtube']['tags'])}`

---

## TikTok (Short Title)
```text
{meta['tiktok']['caption']}
```

---

## Facebook (Short Title)
```text
{meta['facebook']['caption']}
```

---

## Instagram Reels
```text
{meta['instagram']['caption']}
```
"""
    (pub_dir / 'publish.md').write_text(md, encoding='utf-8')
    print(f'publish_kit: wrote {pub_dir / "publish.md"} + metadata.json + A/B thumbnails ({fmt})')
    return meta


def main():
    ap = argparse.ArgumentParser(description='Generate A/B thumbnails + YouTube/TikTok/Facebook/IG publish kit.')
    ap.add_argument('episode_dir')
    ap.add_argument('--format', choices=['short', 'long'], default=None)
    ap.add_argument('--title-a', default='')
    ap.add_argument('--title-b', default='')
    ap.add_argument('--thumb-a', default='')
    ap.add_argument('--thumb-b', default='')
    ap.add_argument('--tiktok-title', default='')
    ap.add_argument('--fb-title', default='')
    ap.add_argument('--question', default='')
    args = ap.parse_args()
    build_publish_kit(
        args.episode_dir, fmt_override=args.format, title_a=args.title_a, title_b=args.title_b,
        thumb_text_a=args.thumb_a, thumb_text_b=args.thumb_b, tiktok_title=args.tiktok_title,
        fb_title=args.fb_title, pinned_q=args.question,
    )


if __name__ == '__main__':
    main()
