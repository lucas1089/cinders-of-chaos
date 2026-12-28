#!/usr/bin/env python3
"""announce_core.py and the committed announcements.json (python3 -I announce_core_test.py; no network, no Discord)."""
import datetime
import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import announce_core as ac  # noqa: E402
import bot_core as core  # noqa: E402

DT = datetime.datetime
# the texts the owner approved on 2026-12-24, word for word; a new text needs a new approval and its own row here
APPROVED = {
    '2026-12-27': 'd6591fe4f71b9898',
    '2026-12-28': '5fc062e4c177abeb',
    '2027-01-01': 'a8d9a3327b5dcf02',
    '2027-01-03': '73142a9eaa7883ae',
}

# the card of each post, by name and digest; the post of 2026-12-27 went out as text only before the bot had cards
CARDS = {
    '2026-12-27': None,
    '2026-12-28': ('campanha.pt-BR.jpg', 'ff6dc3361d1d6578'),
    '2027-01-01': ('beta.pt-BR.jpg', 'af048c694ebbc10d'),
    '2027-01-03': ('templar.pt-BR.jpg', '1b7a83a622e7e369'),
}


def refused(f, *a):
    try:
        f(*a)
    except ac.AnnounceError:
        return True
    return False


channel, posts = ac.load(os.path.join(HERE, 'announcements.json'))
assert channel == 1565390840992366663
for p in posts:
    assert p['at'].hour == 18 and p['at'].minute == 0, p['id']
    assert hashlib.sha256(p['text'].encode()).hexdigest()[:16] == APPROVED[p['id']], 'text not approved: ' + p['id']
    data = ac.read_card(p)
    assert (data and (p['card'], hashlib.sha256(data).hexdigest()[:16])) == CARDS[p['id']], 'card: ' + p['id']
assert sorted(os.listdir(ac.CARDS)) == sorted(c[0] for c in CARDS.values() if c), 'a card no post uses'
assert refused(ac.read_card, {'card': 'missing.jpg'})
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, 'x.jpg'), 'wb') as f:
        f.write(b'not a picture')
    assert refused(ac.read_card, {'card': 'x.jpg'}, tmp)
assert [p['id'] for p in posts] == sorted(APPROVED)

s = core.Store()
first = posts[0]
assert ac.plan(s, posts, DT(2026, 12, 27, 17, 59)) == ([], [])
assert ac.plan(s, posts, DT(2026, 12, 27, 18, 0)) == ([first], [])
assert ac.plan(s, posts, DT(2026, 12, 27, 19, 0)) == ([first], [])
assert ac.plan(s, posts, DT(2026, 12, 27, 19, 1)) == ([], [first]), 'an hour late: not sent'
ac.set_state(s, first['id'], 'sending')
assert ac.plan(s, posts, DT(2026, 12, 27, 18, 0)) == ([], [])
assert ac.recover(s, posts) == [first] and ac.state(s, first['id']) == 'unsure' and ac.recover(s, posts) == []
now = DT(2026, 12, 27, 18, 30)
assert refused(ac.move, s, posts, first['id'], '30/12/2026 18:00', now), 'may be in the channel: never again'
assert refused(ac.cancel, s, posts, first['id'])
b = posts[1]
assert ac.move(s, posts, b['id'], '29/12/2026 20:15', now) == DT(2026, 12, 29, 20, 15)
assert ac.plan(s, posts, DT(2026, 12, 28, 18, 0)) == ([], []) and ac.plan(s, posts, DT(2026, 12, 29, 20, 15)) == ([b], [])
assert refused(ac.move, s, posts, b['id'], '27/12/2026 18:00', now) and refused(ac.move, s, posts, b['id'], 'amanhã', now)
assert refused(ac.move, s, posts, 'x', '29/12/2026 20:15', now)
ac.cancel(s, posts, b['id'])
assert ac.plan(s, posts, DT(2026, 12, 29, 20, 15)) == ([], [])
ac.move(s, posts, b['id'], '2026-12-30 18:00', now)
assert ac.plan(s, posts, DT(2026, 12, 30, 18, 0)) == ([b], [])
text = ac.list_text(s, posts, channel)
assert '30/12/2026 18:00, agendado, com card' in text and 'confira no canal' in text and len(text) < 2000
good = {'channel': '12345', 'posts': [{'id': 'a', 'at': '2026-12-27 18:00', 'text': ['x']}]}
assert ac.parse(json.dumps(good))[0] == 12345
for bad in ('{', '[]', '{"channel": "x", "posts": []}', '{"channel": "12345"}'):
    assert refused(ac.parse, bad), bad
for k, v in (('id', 'A b'), ('at', '27 dez'), ('text', []), ('text', ['x' * 2001]), ('card', '../bot.jpg'),
             ('card', 'a.exe'), ('card', '')):
    assert refused(ac.parse, json.dumps(dict(good, posts=[dict(good['posts'][0], **{k: v})]))), k
assert refused(ac.parse, json.dumps(dict(good, posts=good['posts'] * 2))) and refused(ac.load, '/nonexistent')
assert core.missing_permissions({'view_channel'}, 'announce') == ['Enviar mensagens', 'Anexar arquivos']
print('announce_core_test: ok')
