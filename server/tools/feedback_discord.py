#!/usr/bin/env python3
"""The Discord bot's bugs in the feedback list of the admin app (chaos-ctl.sh feedback / feedback-close).

The bot keeps the bugs players report on Discord in its own SQLite store (DATA/bugs.sqlite3, table bugs). The admin
app card Painel > Bugs e sugestoes reads chaos-ctl.sh feedback, which read only the in-game reports (chaos_reports).
This prints the bot's bugs in the same block format (feedback_format.py, FeedbackInfo.java), so the app shows both:

  #900000003 | 2026-12-19 14:03 UTC | discord | open | pos 0,0,0 | Discord #3 Médio 2 relatos
    Title: summary
    closed: Corrigido: note        (closed bugs)

The suggestions of the bot (DATA/suggestions.sqlite3, O1096, listed since O1162) come the same way, category suggestion:

  #800000004 | 2026-12-20 10:00 UTC | suggestion | open | pos 0,0,0 | Discord #4 Entra 3 pedidos

Open is one that waits for the owner's decision or was accepted. It is decided in the bot's message, never closed here.

The id is ID_BASE (suggestions: IDEA_BASE) + the bot's id, so it never meets a chaos_reports id. No Discord author id, message id or link is
read. Texts lose control and format characters and are capped.

usage (python3 -I, run as the bot's user so the WAL files keep their owner):
  feedback_discord.py list DB --days N [--all] [--now T]
  feedback_discord.py ideas DB --days N [--all] [--now T]
  feedback_discord.py close DB ID [NOTE_HEX] [--now T]      ID is the printed one (ID_BASE + bot id)
"""
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime, timezone

ID_BASE = 900000000
IDEA_BASE = 800000000
TEXT_MAX = 400
NOTE_MAX = 200
OPEN = ('aberto', 'confirmado', 'em_andamento')
STATUS_LABEL = {'aberto': 'Aberto', 'confirmado': 'Confirmado', 'em_andamento': 'Em andamento',
                'corrigido': 'Corrigido', 'nao_e_bug': 'Não é bug', 'duplicado': 'Duplicado'}
IDEA_OPEN = ('nova', 'aceita')
IDEA_LABEL = {'nova': 'Esperando decisão', 'aceita': 'Entra', 'recusada': 'Não entra', 'feita': 'Já no jogo'}
SEVERITY_LABEL = {'critico': 'Crítico', 'alto': 'Alto', 'medio': 'Médio', 'baixo': 'Baixo'}
SEVERITY_RANK = {'critico': 0, 'alto': 1, 'medio': 2, 'baixo': 3}


def clean(s, cap):
    s = '' if s is None else str(s)
    s = ''.join(' ' if c in '\n\r\t' else c for c in s)
    s = ''.join(c for c in s if c == ' ' or unicodedata.category(c) not in ('Cc', 'Cf', 'Cs', 'Co', 'Cn'))
    s = re.sub(r' +', ' ', s).strip()
    return s[:cap].rstrip()


def connect(path, write=False):
    if not os.path.isfile(path):
        return None
    if write:
        return sqlite3.connect(path, timeout=10)
    return sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)


def rows(db, days, all_, now):
    since = int(now) - int(days) * 86400
    cur = db.execute('SELECT id, title, summary, severity, status, note, report_count, created_at, updated_at '
                     'FROM bugs WHERE created_at >= ? OR updated_at >= ?', (since, since))
    out = []
    for r in cur.fetchall():
        bid, title, summary, sev, status, note, count, created, updated = r
        if not all_ and status not in OPEN:
            continue
        out.append(dict(id=int(bid), title=title, summary=summary, severity=sev, status=status, note=note,
                        count=int(count or 1), created=int(created or 0)))
    out.sort(key=lambda b: (b['status'] not in OPEN, SEVERITY_RANK.get(b['severity'], 9), -b['count'], -b['id']))
    return out


def block(b):
    when = datetime.fromtimestamp(b['created'], timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    closed = b['status'] not in OPEN
    sev = SEVERITY_LABEL.get(b['severity'], 'Sem gravidade')
    who = 'Discord #%d %s %d relato%s' % (b['id'], sev, b['count'], '' if b['count'] == 1 else 's')
    head = ' | '.join(['#%d' % (ID_BASE + b['id']), when, 'discord', 'closed' if closed else 'open', 'pos 0,0,0',
                       clean(who, 60)])
    title, summary = clean(b['title'], 120), clean(b['summary'], TEXT_MAX)
    text = (title + ': ' + summary) if title and summary else (title or summary)
    out = [head, '  ' + (clean(text, TEXT_MAX) or '-')]
    if closed:
        label = STATUS_LABEL.get(b['status'], 'Fechado')
        note = clean(b['note'], NOTE_MAX)
        out.append('  closed: ' + clean(label + (': ' + note if note else ''), NOTE_MAX))
    return out


def ideas(db, days, all_, now):
    since = int(now) - int(days) * 86400
    cur = db.execute('SELECT id, title, summary, status, note, report_count, created_at FROM suggestions '
                     "WHERE created_at >= ? OR decided_at >= ? OR status = 'aceita'", (since, since))
    out = [dict(zip(('id', 'title', 'summary', 'status', 'note', 'count', 'created'), r)) for r in cur.fetchall()]
    out = [x for x in out if all_ or x['status'] in IDEA_OPEN]
    out.sort(key=lambda x: (x['status'] not in IDEA_OPEN, -int(x['count'] or 1), -int(x['id'])))
    return out


def idea_block(x):
    when = datetime.fromtimestamp(int(x['created'] or 0), timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    closed, n = x['status'] not in IDEA_OPEN, int(x['count'] or 1)
    label = IDEA_LABEL.get(x['status'], 'Fechada')
    who = 'Discord #%d %s %d pedido%s' % (x['id'], label, n, '' if n == 1 else 's')
    title, summary = clean(x['title'], 120), clean(x['summary'], TEXT_MAX)
    text = (title + ': ' + summary) if title and summary else (title or summary)
    out = [' | '.join(['#%d' % (IDEA_BASE + int(x['id'])), when, 'suggestion', 'closed' if closed else 'open', 'pos 0,0,0', clean(who, 60)]),
           '  ' + (clean(text, TEXT_MAX) or '-')]
    if closed:
        note = clean(x['note'], NOTE_MAX)
        out.append('  closed: ' + clean(label + (': ' + note if note else ''), NOTE_MAX))
    return out


def opt(argv, name, default=None):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def cmd_list(argv, read=rows, show=block):
    if len(argv) < 1:
        return usage()
    days = opt(argv, '--days', '30')
    now = opt(argv, '--now')
    if not re.fullmatch(r'\d{1,4}', days or '') or (now is not None and not re.fullmatch(r'\d{1,12}', now)):
        return usage()
    try:
        db = connect(argv[0])
        if db is None:
            return 0
        bugs = read(db, int(days), '--all' in argv, int(now) if now else time.time())
        db.close()
    except sqlite3.Error as e:
        print('discord-store: %s' % type(e).__name__, file=sys.stderr)
        return 0
    for b in bugs:
        print('\n'.join(show(b)))
    return 0


def cmd_close(argv):
    if len(argv) < 2 or not re.fullmatch(r'\d{1,9}', argv[1]):
        return usage()
    pid = int(argv[1])
    if pid <= ID_BASE:
        return usage()
    hexnote = argv[2] if len(argv) > 2 and not argv[2].startswith('--') else ''
    if not re.fullmatch(r'[0-9a-f]*', hexnote) or len(hexnote) % 2:
        return usage()
    note = clean(bytes.fromhex(hexnote).decode('utf-8', 'replace'), NOTE_MAX)
    now = opt(argv, '--now')
    if now is not None and not re.fullmatch(r'\d{1,12}', now):
        return usage()
    t = int(now) if now else int(time.time())
    try:
        db = connect(argv[0], write=True)
        if db is None:
            print('feedback-not-found: no Discord bug store', file=sys.stderr)
            return 3
        cur = db.execute('UPDATE bugs SET status = ?, note = ?, updated_at = ?, fixed_at = ?, patched_in = NULL '
                         'WHERE id = ? AND status IN (?, ?, ?)',
                         ('corrigido', note, t, t, pid - ID_BASE) + OPEN)
        db.commit()
        n = cur.rowcount
        db.close()
    except sqlite3.Error as e:
        print('discord-store: %s' % type(e).__name__, file=sys.stderr)
        return 2
    if n != 1:
        print('feedback-not-found: no open Discord bug #%d' % (pid - ID_BASE), file=sys.stderr)
        return 3
    print('closed #%d (Discord #%d)' % (pid, pid - ID_BASE))
    return 0


def usage():
    print(__doc__.strip().split('usage', 1)[1], file=sys.stderr)
    return 2


def main(argv):
    if argv and argv[0] == 'list':
        return cmd_list(argv[1:])
    if argv and argv[0] == 'ideas':
        return cmd_list(argv[1:], ideas, idea_block)
    if argv and argv[0] == 'close':
        return cmd_close(argv[1:])
    return usage()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
