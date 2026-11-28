#!/usr/bin/env python3
"""Scaffold a new Channel 2 episode under episodes/YYYY-MM-DD-<slug>/."""
import argparse
import datetime
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slugify(title):
    s = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
    return s[:48] or 'untitled'


def main():
    ap = argparse.ArgumentParser(description='Create a new Channel 2 episode folder.')
    ap.add_argument('title', help='Episode title')
    ap.add_argument('--format', choices=['short', 'long'], default='short')
    ap.add_argument('--date', default=datetime.date.today().isoformat())
    args = ap.parse_args()

    slug = f'{args.date}-{slugify(args.title)}'
    ep_dir = os.path.join(ROOT, 'episodes', slug)
    if os.path.exists(ep_dir):
        print(f'Episode already exists: {ep_dir}')
        return 1

    for sub in ('art', 'voice', 'previews', 'publish'):
        os.makedirs(os.path.join(ep_dir, sub), exist_ok=True)

    tpl = os.path.join(ROOT, 'templates', f'{args.format}_episode.yaml')
    with open(tpl, encoding='utf-8') as f:
        ep_yaml = f.read().replace('Episode Title', args.title)
    with open(os.path.join(ep_dir, 'episode.yaml'), 'w', encoding='utf-8') as f:
        f.write(ep_yaml)

    shutil.copy2(os.path.join(ROOT, 'templates', 'world_diorama.yaml'), os.path.join(ep_dir, 'world.yaml'))

    with open(os.path.join(ep_dir, 'idea.md'), 'w', encoding='utf-8') as f:
        f.write(f'# {args.title}\n\n- **Format:** {args.format}\n- **Mode:** cinematic_mini_doc\n\n'
                '## 3 Opening Hook Options\n1. **Paradox:** ...\n2. **Visual Scene:** ...\n3. **Myth-Breaker:** ...\n\n'
                '## Verified Facts & Sources\n- Fact 1 (Source)\n')

    with open(os.path.join(ep_dir, 'script.md'), 'w', encoding='utf-8') as f:
        f.write(f'# {args.title} — Script\n\n## Part 1: Clean Narration\n1. ...\n\n'
                '## Part 2: Performance Narration\n1. [STORY] ...\n\n'
                '## Part 3: Directing Shot Sheet\n| Scene | Lines | 3D Set | Camera | Visual Action | Sound |\n|---|---|---|---|---|---|\n')

    print(f'Created episode: {ep_dir}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
