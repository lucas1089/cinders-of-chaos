"""Scheduled posts of the announcements channel (O1120): the rules, no Discord here (tests: announce_core_test.py).

announcements.json holds the channel and the posts: id, at ("YYYY-MM-DD HH:MM", America/Sao_Paulo), text (a list of
lines) and card (a picture of the folder cards/, sent with the text; owner 2026-12-27: the bot posts the day's card, not only
text). A post whose card cannot be read does not go out without it. The owner approves every text before it goes in: the bot writes nothing of its own here. The state is in the
meta table of the bugs store, one row a post:
  announce:ID     sending | sent | late | cancelled | unsure
  announce_at:ID  the time /anuncios mudar gave it
A post goes out once. "sending" is written before the send, so a bot that dies in the middle never sends it twice: the
next start marks it "unsure" and tells the owner. A post more than LATE_MINUTES past its time does not go out: "late",
and the owner hears of it.
"""
import datetime
import json
import os
import re

LATE_MINUTES = 60
MAX_TEXT = 2000  # one Discord message
CARDS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cards')
MAX_CARD = 8 * 1024 * 1024  # under Discord's limit for one file
CARD_HEAD = {'jpg': b'\xff\xd8\xff', 'png': b'\x89PNG\r\n\x1a\n'}
AT_FORMAT = '%Y-%m-%d %H:%M'
OPEN = (None, '')
LABEL = {None: 'agendado', '': 'agendado', 'sending': 'saindo agora', 'sent': 'publicado', 'late': 'perdeu a hora, não saiu',
         'cancelled': 'cancelado', 'unsure': 'confira no canal se saiu'}


class AnnounceError(ValueError):
    """A problem the owner can read (pt-BR)."""


def parse_at(text):
    """'2026-12-27 18:00' or '27/12/2026 18:00' -> naive local datetime."""
    for f in (AT_FORMAT, '%d/%m/%Y %H:%M'):
        try:
            return datetime.datetime.strptime(str(text).strip(), f)
        except ValueError:
            pass
    raise AnnounceError('data inválida: use DD/MM/AAAA HH:MM, por exemplo 27/12/2026 18:00')


def parse(raw):
    """The file's text -> (channel id, posts by time). Raises AnnounceError: a file with a fault posts nothing."""
    try:
        d = json.loads(raw)
        channel, rows = str(d['channel']), d['posts']
        if not re.fullmatch(r'[0-9]{5,25}', channel):
            raise AnnounceError('o canal não é um id do Discord')
        posts, seen = [], set()
        for r in rows:
            pid, text = str(r['id']), '\n'.join(r['text']).strip()
            if not re.fullmatch(r'[a-z0-9-]{1,40}', pid) or pid in seen:
                raise AnnounceError('id de post inválido ou repetido: %s' % pid[:40])
            if not text or len(text) > MAX_TEXT:
                raise AnnounceError('o post %s está vazio ou passa de %d letras' % (pid, MAX_TEXT))
            card = r.get('card')
            if card is not None and not (isinstance(card, str) and re.fullmatch(r'[a-z0-9][A-Za-z0-9.-]{0,60}\.(jpg|png)', card)):
                raise AnnounceError('o card do post %s tem um nome inválido' % pid)
            seen.add(pid)
            posts.append({'id': pid, 'at': parse_at(r['at']), 'text': text, 'card': card})
    except AnnounceError:
        raise
    except (ValueError, KeyError, TypeError) as e:
        raise AnnounceError('announcements.json não abre (%s)' % type(e).__name__)
    return int(channel), sorted(posts, key=lambda p: p['at'])


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return parse(f.read())
    except OSError as e:
        raise AnnounceError('announcements.json não abre (%s)' % type(e).__name__)


def read_card(post, folder=CARDS):
    """The picture of a post -> bytes, None for a post without one. Raises AnnounceError when it cannot be sent."""
    name = post.get('card')
    if not name:
        return None
    try:
        with open(os.path.join(folder, name), 'rb') as f:
            data = f.read(MAX_CARD + 1)
    except OSError:
        raise AnnounceError('o card %s não está na pasta do bot' % name)
    if len(data) > MAX_CARD or not data.startswith(CARD_HEAD[name.rsplit('.', 1)[1]]):
        raise AnnounceError('o card %s não é uma imagem válida ou passa de 8 MB' % name)
    return data


def state(store, pid):
    return store.meta_get('announce:' + pid)


def set_state(store, pid, value):
    store.meta_set('announce:' + pid, value)


def at_of(store, post):
    v = store.meta_get('announce_at:' + post['id'])
    return parse_at(v) if v else post['at']


def plan(store, posts, now):
    """What to do now (now: naive local time): (posts to send, posts that lost their time)."""
    send, late = [], []
    for p in posts:
        if state(store, p['id']) not in OPEN:
            continue
        behind = (now - at_of(store, p)).total_seconds()
        if behind < 0:
            continue
        (send if behind <= LATE_MINUTES * 60 else late).append(p)
    return send, late


def recover(store, posts):
    """At start: the posts a dead bot left at "sending" become "unsure". Returns them."""
    out = [p for p in posts if state(store, p['id']) == 'sending']
    for p in out:
        set_state(store, p['id'], 'unsure')
    return out


def find(posts, pid):
    for p in posts:
        if p['id'] == str(pid).strip():
            return p
    raise AnnounceError('não há post com esse id; veja /anuncios lista')


def move(store, posts, pid, when, now):
    """A new time for a post that did not go out (a late or cancelled one opens again). Returns the time."""
    p, t = find(posts, pid), parse_at(when)
    if state(store, p['id']) not in OPEN + ('late', 'cancelled'):
        raise AnnounceError('esse post já saiu ou pode ter saído')
    if t <= now:
        raise AnnounceError('essa hora já passou')
    store.meta_set('announce_at:' + p['id'], t.strftime(AT_FORMAT))
    set_state(store, p['id'], '')
    return t


def cancel(store, posts, pid):
    p = find(posts, pid)
    if state(store, p['id']) not in OPEN + ('late', 'cancelled'):
        raise AnnounceError('esse post já saiu ou pode ter saído')
    set_state(store, p['id'], 'cancelled')


def label_at(t):
    return t.strftime('%d/%m/%Y %H:%M')


def list_text(store, posts, channel):
    rows = ['Posts de <#%d>, hora de São Paulo:' % channel]
    for p in posts:
        first = p['text'].split('\n')[0]
        rows.append('- `%s` %s, %s, %s: %s' % (p['id'], label_at(at_of(store, p)), LABEL.get(state(store, p['id']), '?'),
                                          'com card' if p.get('card') else 'só texto',
                                          first[:70] + ('...' if len(first) > 70 else '')))
    return '\n'.join(rows)
