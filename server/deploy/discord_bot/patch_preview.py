#!/usr/bin/env python3
"""Preview of the patch notes post in the Discord channel (O951), with no Discord and no network.

Reads a patch notes file (server/data/patchnotes/<date>.pt-br.md; the newest one when none is named) and prints the
post the bot sends: the messages as Discord JSON (--json), the plain text the bot sends without the Insert links
permission (--plain), or a text sketch of the cards (the default).

usage: python3 -I server/deploy/discord_bot/patch_preview.py [FILE] [--version V] [--site-url https://...]
                                                              [--json | --plain]
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bot_core as core  # noqa: E402

NOTES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'patchnotes')


def newest_note(directory, lang='pt'):
    """The newest <date>[-n].pt-br.md (lang pt) or <date>[-n].md (lang en) of the folder, or None."""
    pat = r'(\d{4}-\d{2}-\d{2})(?:-(\d+))?' + (r'\.pt-br\.md' if lang == 'pt' else r'\.md')
    best = None
    for name in os.listdir(directory) if os.path.isdir(directory) else []:
        m = re.fullmatch(pat, name)
        if m:
            key = (m.group(1), int(m.group(2) or 1))
            if best is None or key > best[0]:
                best = (key, name)
    return os.path.join(directory, best[1]) if best else None


def sketch(messages):
    """A text picture of the cards: one box per embed, its colour, title, text and footer."""
    out = []
    for i, m in enumerate(messages, 1):
        out.append('=== mensagem %d de %d (%d cards, %d caracteres) ===' % (
            i, len(messages), len(m['embeds']), sum(core.embed_size(e) for e in m['embeds'])))
        for e in m['embeds']:
            bar = '#%06X' % e.get('color', 0)
            out.append('┃ [%s] %s%s' % (bar, e.get('title', ''), '   (logo)' if e.get('thumbnail') else ''))
            for line in e.get('description', '').split('\n'):
                out.append('┃ ' + line)
            if e.get('footer'):
                out.append('┃ -- ' + e['footer']['text'])
            out.append('')
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Preview of the Discord patch notes post (O951).')
    ap.add_argument('file', nargs='?', help='a patch notes file (default: the newest .pt-br.md of server/data/patchnotes)')
    ap.add_argument('--version', default='', help='the patch version shown in the title')
    ap.add_argument('--site-url', default='', help='the site address (the news link and the logo)')
    ap.add_argument('--lang', choices=('pt', 'en'), default='pt')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--json', action='store_true', help='the messages as Discord JSON')
    g.add_argument('--plain', action='store_true', help='the plain text messages (no embeds)')
    a = ap.parse_args(argv)
    path = a.file or newest_note(NOTES_DIR, a.lang)
    if not path or not os.path.isfile(path):
        print('patch_preview: no patch notes file', file=sys.stderr)
        return 2
    with open(path, encoding='utf-8') as f:
        text = f.read()
    m = re.search(r'^Date:\s*(\S+)', text, re.M)
    date = m.group(1) if m else os.path.basename(path).split('.')[0]
    try:
        notes = core.parse_site_md(text)
    except core.BotError as e:
        print('patch_preview: %s' % e, file=sys.stderr)
        return 2
    if a.plain:
        for i, t in enumerate(core.render_plain(notes, a.version, date, a.site_url, a.lang), 1):
            print('=== mensagem %d (%d caracteres) ===\n%s\n' % (i, len(t), t))
    elif a.json:
        print(json.dumps(core.render_post(notes, a.version, date, a.site_url, a.lang), ensure_ascii=False, indent=1))
    else:
        print(sketch(core.render_post(notes, a.version, date, a.site_url, a.lang)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
