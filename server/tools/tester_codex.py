#!/usr/bin/env python3
"""Tester bots use the Codex and the achievements like players (O813, server/README.md "Bots use the Codex and achievements (O813)").

Pure logic, seeded, no network: testers.py calls it from a walking bot (not --teleports, closed test mode, the journey or the video run;
never a bot a check or PARTY_BUSY holds).

  * Codex: the in-client Codex (client game_codex/codex_data.lua, generated from the server data; the client asks the server nothing, so
    the bot reads the same file) and the Bestiary window (opcode bestiary: the server records the kills and unlocks the stages). A bot opens
    them now and then, more often after something new (a new monster, an item, a place) and more often as an explorer, and reads entries by
    need: its class, the monsters of its hunt, the item it just found, a system it met. What it did must show: its own kill (the loot
    filter's `kill` names the monster) moves that monster's Bestiary entry (the `kill` push), and an entry is discovered once its kills reach
    the first stage.
  * Achievements (opcode achievements): the list (`get`: state, track, list chunks), a near one picked by personality and progress, worked
    toward with what the other needs already do (a small bonus to that need's score: hunt, party, quest, trade, guild, PvP, group runs), the
    unlock pushes and their reward texts (the server gives every reward at the unlock: there is no claim step), a title it earned worn
    (`title`) and read back (`activeTitle`), a line in chat now and then ("consegui a conquista X").
  * Findings: a condition the bot met by its own count (its level, its deaths, its goblin kills, its Bestiary discoveries) and no unlock, a
    row at its target and not granted over two reads, an unlock twice, a reward that the server says it could not give, progress going
    backwards, Codex and achievement texts with nil / %s / {name} or broken JSON, a Codex link or section that names something missing, a
    Bestiary kill not counted or an entry not discovered at its stage, a title refused although earned, texts in English to a pt-BR bot.

Nothing here reaches public lists: the character page, the leaderboards, records and their firsts, the Chronicle already leave tester
characters out (Chaos.isTester / chaos_tester_sql); the unlock toast goes to the bot alone. The rows of the bots (chaos_achievements,
chaos_achievement_stats, chaos_bestiary*) go with `testers.py cleanup` (every table with a player_id column).
"""
import os
import re

import tester_social as SOC

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..')
CODEX_FILE = os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'game_codex', 'codex_data.lua')
CLIENT_PT_FILE = os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
ACH_FILE = os.path.join('data', 'scripts', 'chaos', 'achievements_data.lua')
SERVER_PT_FILE = os.path.join('data', 'scripts', 'chaos', 'i18n_strings.lua')
GOBLIN_FILE = os.path.join('data', 'scripts', 'chaos', 'treasure_goblin_config.lua')

CODEX_GAP = 600.0       # seconds between two looks at the Codex of a bot with no explorer share and nothing new
ACH_GAP = 420.0         # seconds between two looks at the achievements (a new level or an unlock brings it forward)
FIRST_AFTER = 90.0      # the first look at the achievements this long after the login (the retroactive check runs at the login)
GRANT_GRACE = 45.0      # a row at its target and not unlocked: a finding only on a read this long after the first such read
OWN_GRACE = 45.0        # a condition the bot met by its own count: this long for the server's check (level up, the 30 s sweep)
KILL_WAIT = 8.0         # the Bestiary `kill` push after the bot's own kill (the loot filter's `kill`)
LIST_WAIT = 6.0         # the list chunks of a window (achievements: 30 rows a message; Bestiary: one chunk a tick)
TITLE_GAP = 1800.0      # a bot changes its title at most this often
TITLE_CHANCE = 0.5      # and on this share of its looks at the achievements
LINE_CHANCE = 0.5       # an unlock is said in chat this often (the talk of O804 keeps the pace and the run's cap)
READS_MAX = 3           # Codex entries read on one look
GOAL_BONUS = 8.0        # what a chased achievement adds to the score of the need that works toward it
GOAL_SHARE_MIN = 0.05   # a goal is picked among rows with at least this much progress (or a small target)
BROKEN = re.compile(r'(^|[^A-Za-z])nil([^A-Za-z]|$)|%[sdif]|\{[a-z_]+\}|\bundefined\b|\bNaN\b')

# the need of the bot that moves an achievement counter (achievements_data.lua "Stats"); a counter not named here is worked toward by none
STAT_NEEDS = (
    ('level', 'hunt'), ('paragon', 'hunt'), ('kills_', 'hunt'), ('ambush', 'hunt'), ('goblin', 'hunt'), ('rat_500', 'hunt'),
    ('witching', 'hunt'), ('bestiary_tasks', 'quest'), ('bestiary', 'hunt'), ('unique_found', 'hunt'), ('rarity_max', 'hunt'),
    ('mods_max', 'hunt'), ('power_found', 'hunt'), ('party_kills', 'party'), ('mentor', 'party'), ('bounty', 'quest'),
    ('cinderhold_tale', 'quest'), ('mainquest', 'quest'), ('tutorial', 'quest'), ('faction', 'quest'), ('guild', 'guild'),
    ('siege', 'guild'), ('arena', 'pvp'), ('bg_', 'pvp'), ('pvp', 'pvp'), ('dungeon_', 'grouprun'), ('raid_', 'grouprun'),
    ('rift', 'grouprun'), ('omen', 'grouprun'), ('wb_', 'grouprun'), ('orb', 'craft'), ('ruin', 'craft'), ('quality_max', 'craft'),
    ('prof_', 'explore'), ('trial', 'grouprun'), ('ascended', 'quest'), ('cinder_', 'grouprun'),
)
# categories each persona likes to chase (achievements_data.lua categories)
PERSONA_CATS = {
    'hunter': ('combat', 'milestones', 'monsters', 'bosses', 'rifts'),
    'explorer': ('explore', 'monsters', 'secrets'),
    'trader': ('items', 'bounties'),
    'social': ('explore', 'raids', 'pvp'),
}
# Codex tabs a need reads (codex_data.lua tab ids)
SYSTEM_TABS = {'rift': ('rift',), 'craft': ('orbs', 'modifiers', 'materials'), 'item': ('uniques', 'sets', 'modifiers', 'basics'),
               'gem': ('gems',), 'support': ('supports',), 'lore': ('lore',), 'power': ('powers',)}

LINES = {
    'ach_done': {'pt': ['consegui a conquista {what}', 'conquista nova: {what}', 'peguei {what} finalmente'],
                 'en': ['got the achievement {what}', 'new achievement: {what}', 'finally got {what}']},
    'ach_near': {'pt': ['falta pouco pra {what}', 'quase la na {what}'], 'en': ['almost there on {what}', 'close to {what} now']},
    'title_on': {'pt': ['titulo novo: {what}', 'agora sou {what} kkk'], 'en': ['new title: {what}', 'wearing the title {what}']},
    'codex_read': {'pt': ['lendo o codex sobre {what}', 'fui ver {what} no codex'], 'en': ['reading the codex on {what}', 'looked up {what}']},
}
for _k, _v in LINES.items():   # the talk of O804 says them (its pace, the run's cap, no repeat)
    SOC.LINES.setdefault(_k, _v)


# ------------------------------------------------------------------------------------------------ Lua data literals
_TOKEN = re.compile(r'''\s+|--\[\[.*?\]\]|--[^\n]*|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\[\[.*?\]\]|0[xX][0-9a-fA-F]+|'''
                    r'''\d+\.?\d*(?:[eE][-+]?\d+)?|\.\.|[A-Za-z_][A-Za-z0-9_]*|[{}\[\]=,;()\-+*/^#.:<>~]''', re.S)
_ESC = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"', "'": "'", '0': '\0', 'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v'}


def _unquote(s):
    body = s[1:-1]
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == '\\' and i + 1 < len(body):
            n = body[i + 1]
            if n.isdigit():
                j = i + 1
                while j < len(body) and j < i + 4 and body[j].isdigit():
                    j += 1
                out.append(chr(int(body[i + 1:j]) % 256))
                i = j
                continue
            out.append(_ESC.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def _tokens(text):
    out = []
    for m in _TOKEN.finditer(text):
        t = m.group(0)
        if t[:1].isspace() or t.startswith('--'):
            continue
        out.append(t)
    return out


class _Parser:
    """a table literal of a data file: strings, numbers, true / false / nil, tables (name = v, ["k"] = v, [n] = v, list items). A call
    (orbs(5, 1)), a name of a local or an expression is None: the data files the bot reads keep their facts in literals"""

    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def skip_group(self, opening, closing):
        depth = 0
        while self.peek() is not None:
            tok = self.take()
            if tok == opening:
                depth += 1
            elif tok == closing:
                depth -= 1
                if depth == 0:
                    return

    def value(self):
        tok = self.peek()
        if tok is None:
            return None
        if tok == '{':
            v = self.table()
        elif tok[0] in '"\'':
            self.take()
            v = _unquote(tok)
        elif tok.startswith('[['):
            self.take()
            v = tok[2:-2]
        elif tok == '-' and self.peek(1) and self.peek(1)[0].isdigit():
            self.take()
            v = -self.number(self.take())
        elif tok[0].isdigit():
            v = self.number(self.take())
        elif tok in ('true', 'false'):
            self.take()
            v = tok == 'true'
        elif tok == 'nil':
            self.take()
            v = None
        elif re.match(r'[A-Za-z_]', tok):
            self.take()
            name = tok
            while self.peek() in ('.', ':') and self.peek(1) and re.match(r'[A-Za-z_]', self.peek(1)):
                name += self.peek() + self.peek(1)
                self.i += 2
            if name in ('place', 'Chaos.place') and self.peek() == '(' and self.peek(2) == ',':
                # world places (O969): place("name", old) reads as old, the old map's value
                self.i += 3
                v = self.value()
                if self.peek() == ')':
                    self.take()
                return v
            if self.peek() == '(':
                self.skip_group('(', ')')
            v = None
        else:
            self.take()
            v = None
        # an expression (a .. b, 2 ^ 53, x * y): its value is not a literal
        while self.peek() in ('..', '+', '-', '*', '/', '^', '<', '>'):
            self.take()
            self.value()
            v = None
        return v

    @staticmethod
    def number(tok):
        try:
            return int(tok, 16) if tok[:2] in ('0x', '0X') else (int(tok) if re.match(r'^\d+$', tok) else float(tok))
        except ValueError:
            return None

    def table(self):
        self.take()   # {
        out, arr = {}, []
        while self.peek() is not None and self.peek() != '}':
            tok = self.peek()
            if tok == '[' and self.peek(1) != '[':
                self.take()
                key = self.value()
                if self.peek() == ']':
                    self.take()
                if self.peek() == '=':
                    self.take()
                out[key] = self.value()
            elif re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', tok) and self.peek(1) == '=':
                self.i += 2
                out[tok] = self.value()
            else:
                arr.append(self.value())
            if self.peek() in (',', ';'):
                self.take()
        self.take()   # }
        if arr and not out:
            return arr
        for n, v in enumerate(arr, 1):
            out[n] = v
        return out


def lua_table(text, anchor=r'return\s*\{'):
    """the first table literal after `anchor` (a regex ending at its opening brace) of a Lua data file, as Python (dict / list), else None"""
    m = re.search(anchor, text or '')
    if m is None:
        return None
    p = _Parser(_tokens(text[m.end() - 1:]))
    try:
        v = p.table()
    except (IndexError, TypeError):
        return None
    return v


def _read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


_CACHE = {}


def pt_keys(path):
    """the English keys of a pt-BR table (client pt_br.lua, server i18n_strings.lua) -> {key: translation}"""
    if ('pt', path) in _CACHE:
        return _CACHE[('pt', path)]
    text = _read(path) or ''
    out = {}
    for m in re.finditer(r'\[\s*"((?:[^"\\\n]|\\.)*)"\s*\]\s*=\s*"((?:[^"\\\n]|\\.)*)"', text):
        out[_unquote('"%s"' % m.group(1))] = _unquote('"%s"' % m.group(2))
    _CACHE[('pt', path)] = out
    return out


# ------------------------------------------------------------------------------------------------ the Codex (client data)
def load_codex(path=CODEX_FILE):
    """CodexData of codex_data.lua -> {'tabs': [...], 'shared': {...}}, or None (no client file next to the server tools)"""
    if ('codex', path) in _CACHE:
        return _CACHE[('codex', path)]
    text = _read(path)
    data = lua_table(text, r'CodexData\s*=\s*\{') if text else None
    _CACHE[('codex', path)] = data if isinstance(data, dict) else None
    return _CACHE[('codex', path)]


def _list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return [v[k] for k in sorted(k for k in v if isinstance(k, int))]
    return []


def codex_entries(data):
    """[{tab, tab_name, id, name, sub, items, sections (shared refs resolved, a missing ref kept as {'missing': key})}] of the Codex"""
    if not isinstance(data, dict):
        return []
    shared = data.get('shared') if isinstance(data.get('shared'), dict) else {}
    out = []
    for tab in _list(data.get('tabs')):
        if not isinstance(tab, dict):
            continue
        for e in _list(tab.get('entries')):
            if not isinstance(e, dict):
                continue
            secs = []
            for s in _list(e.get('sections')):
                if isinstance(s, dict) and isinstance(s.get('ref'), str) and len(s) == 1:
                    secs.append(shared.get(s['ref']) if isinstance(shared.get(s['ref']), dict) else {'missing': s['ref']})
                elif isinstance(s, dict):
                    secs.append(s)
            out.append({'tab': tab.get('id'), 'tab_name': tab.get('name'), 'id': e.get('id'), 'name': e.get('name'), 'sub': e.get('sub'),
                        'items': [i for i in _list(e.get('items')) if isinstance(i, int)], 'sections': secs})
    return out


def entry_text(e):
    """every text of an entry in one lower-case string (the search of the Codex: names and pages)"""
    bits = [str(e.get('name') or ''), str(e.get('sub') or '')]
    for s in e.get('sections') or []:
        bits.append(str(s.get('h') or ''))
        bits.extend(str(p) for p in _list(s.get('p')))
        for row in _list(s.get('rows')):
            bits.extend(str(c) for c in _list(row))
    return ' '.join(bits).lower()


def codex_pick(entries, need, rng, read=()):
    """the entry a bot reads for `need` = (kind, what): ('class', 'Ranger'), ('monster', 'Ghoul'), ('item', 'Ember Blade' or a server id),
    ('system', 'rift'), ('any', None). Entries it already read come last; None when the Codex has nothing for the need"""
    kind, what = need if isinstance(need, tuple) else (need, None)
    pool = []
    if kind in ('class', 'monster') and what:
        w = str(what).lower()
        pool = [e for e in entries if w in entry_text(e)]
    elif kind == 'item' and what is not None:
        if isinstance(what, int):
            pool = [e for e in entries if what in e['items']]
        else:
            w = str(what).lower()
            pool = [e for e in entries if w == str(e.get('name') or '').lower()] or [e for e in entries if w in str(e.get('name') or '').lower()]
    elif kind == 'system':
        tabs = SYSTEM_TABS.get(what, (what,))
        pool = [e for e in entries if e.get('tab') in tabs]
    if not pool and kind == 'any':
        pool = list(entries)
    if not pool:
        return None
    fresh = [e for e in pool if (e.get('tab'), e.get('id')) not in set(read)]
    return rng.choice(fresh or pool)


def broken(text):
    """the part of a shown text that is a template left unfilled or a missing value (nil, %s, {name}, undefined, NaN), else None"""
    if not isinstance(text, str):
        return None
    m = BROKEN.search(text)
    return m.group(0).strip() if m else None


def codex_problems(entry, ids):
    """[(kind, detail)] of a Codex entry a bot read: no name, a template left in a text, a link to an entry that does not exist, a section
    of the shared pages that is missing. `ids` = the entry ids of the whole Codex"""
    out = []
    label = '%s/%s' % (entry.get('tab'), entry.get('id'))
    if not entry.get('name'):
        out.append(('a Codex entry without a name', label))
    for s in entry.get('sections') or []:
        if 'missing' in s:
            out.append(('a Codex page that names something missing', '%s: shared section %s does not exist' % (label, s['missing'])))
            continue
        texts = [s.get('h')] + _list(s.get('p')) + [c for row in _list(s.get('rows')) for c in _list(row)]
        for t in texts:
            b = broken(t)
            if b:
                out.append(('a Codex text with a template left in it', '%s: %r in "%s"' % (label, b, str(t)[:60])))
                break
        for link in _list(s.get('links')):
            if isinstance(link, str) and link and link not in ids:
                out.append(('a Codex page that names something missing', '%s: link to %s, no such entry' % (label, link)))
                break
    return out


def codex_key(text):
    """the key the client gives tr() for a Codex text (game_codex/codextext.lua C.key): % -> %%, every number -> %s"""
    t = str(text).replace('%', '%%')
    return re.sub(r'\d+\.?\d*', lambda m: '%s.' if m.group(0).endswith('.') else '%s', t)


def codex_pt_problems(entry, keys):
    """[(kind, detail)] for a pt-BR bot: the tab name and the headings of the page are tr() keys of the client (pt_br.lua "Codex"); the long
    paragraphs and the names of items stay English by design"""
    out = []
    for text in [entry.get('tab_name')] + [s.get('h') for s in entry.get('sections') or [] if 'missing' not in s]:
        if isinstance(text, str) and re.search('[A-Za-z]', text) and text.isascii() and codex_key(text) not in keys and text not in keys:
            out.append(('a Codex text without pt-BR', '%s/%s: "%s"' % (entry.get('tab'), entry.get('id'), text[:60])))
    return out


# ------------------------------------------------------------------------------------------------ the Bestiary (server records the kills)
class BestiaryWatch:
    """one bot's Bestiary as the server shows it (list rows, `kill` pushes) against its own kills (the loot filter's `kill`, monster `m`)"""

    def __init__(self):
        self.by_name = {}    # lower name -> id
        self.names = {}      # id -> name
        self.kills = {}      # id -> kills
        self.stage = {}      # id -> stage
        self.pending = []    # [(due, name, id, kills before)]
        self.early = []      # [(at, id)] pushes no own kill was waiting for: the server sends the push at the death, the
                             # loot filter's `kill` comes after the loot is dropped (O823), so a push often comes first
        self.discovered = 0  # stage 0 -> 1 seen in a push (the bot's own count of discoveries)
        self.chunks = []

    def on_list(self, data):
        """a `list` chunk {first, last, rows = [[id, name, cat, diff, level, kills, stage, look]]}; -> True when the list is complete"""
        if not isinstance(data, dict):
            return False
        if data.get('first'):
            self.chunks = []
        self.chunks.extend(r for r in data.get('rows') or [] if isinstance(r, list) and len(r) >= 7)
        if not data.get('last'):
            return False
        for r in self.chunks:
            try:
                i = int(r[0])
            except (TypeError, ValueError):
                continue
            self.names[i] = str(r[1])
            self.by_name[str(r[1]).lower()] = i
            self.kills[i] = int(r[5] or 0)
            self.stage[i] = int(r[6] or 0)
        self.chunks = []
        return True

    def on_own_kill(self, name, now):
        i = self.by_name.get(str(name or '').lower())
        self.early = [e for e in self.early if e[0] >= now - KILL_WAIT]
        if i is not None:
            for n, e in enumerate(self.early):
                if e[1] == i:
                    del self.early[n]   # its push already came: counted
                    return i
            self.pending.append((now + KILL_WAIT, self.names.get(i, name), i, self.kills.get(i, 0)))
            del self.pending[:-40]
        return i

    def on_push(self, data, now):
        """a `kill` push {id, kills, stage, next}: -> [(kind, detail)]"""
        out = []
        if not isinstance(data, dict):
            return out
        try:
            i, kills, stage = int(data.get('id')), int(data.get('kills') or 0), int(data.get('stage') or 0)
        except (TypeError, ValueError):
            return [('a Bestiary answer that is not readable', str(data)[:80])]
        name = self.names.get(i, '#%d' % i)
        before, sbefore = self.kills.get(i), self.stage.get(i, 0)
        if before is not None and kills < before:
            out.append(('progress going backwards', 'Bestiary %s: %d kills after %d' % (name, kills, before)))
        if stage < sbefore:
            out.append(('progress going backwards', 'Bestiary %s: stage %d after %d' % (name, stage, sbefore)))
        nxt = data.get('next')
        if stage == 0 and isinstance(nxt, int) and 0 < nxt <= kills:
            out.append(('a Bestiary entry not discovered at its stage', '%s: %d kills, the first stage at %d, still undiscovered' % (name, kills, nxt)))
        if stage >= 1 and sbefore == 0 and i in self.stage:   # O832: an entry the list showed undiscovered; a push before the list says nothing of before
            self.discovered += 1
        self.kills[i], self.stage[i] = max(kills, before or 0), max(stage, sbefore)
        waiting = [p for p in self.pending if p[2] == i and kills > p[3]]
        self.pending = [p for p in self.pending if not (p[2] == i and kills > p[3])]
        if not waiting:
            self.early.append((now, i))
            del self.early[:-40]
        return out

    def due(self, now):
        """[(kind, detail)] of own kills whose Bestiary entry did not move in KILL_WAIT seconds"""
        late = [p for p in self.pending if p[0] <= now]
        self.pending = [p for p in self.pending if p[0] > now]
        return [('a Bestiary kill not counted', '%s: killed by the bot, the entry stays at %d kills' % (p[1], p[3])) for p in late]


# ------------------------------------------------------------------------------------------------ the goblins of goblin_kills
def goblin_names(server_dir=SERVER):
    """the monster names the server counts as goblin_kills (achievements.lua: ChaosTreasureGoblin.isGoblinName, the config's
    `name` and its variants' names), lower case. A hunt monster with 'goblin' in its name (Mountain Goblin) is not one (O823)."""
    path = os.path.join(server_dir or SERVER, GOBLIN_FILE)
    if ('gob', path) in _CACHE:
        return _CACHE[('gob', path)]
    text = _read(path) or ''
    names = {'treasure goblin'}
    names.update(n.lower() for n in re.findall(r'\bname\s*=\s*"([^"]+)"', text))
    _CACHE[('gob', path)] = frozenset(names)
    return _CACHE[('gob', path)]


def is_goblin(name, server_dir=SERVER):
    return str(name or '').strip().lower() in goblin_names(server_dir)


# ------------------------------------------------------------------------------------------------ achievements
def load_achievements(server_dir=SERVER):
    """achievements_data.lua of the server -> {id: {id, name, desc, cat, points, stat, target, title, hidden, reward}}; {} without it"""
    path = os.path.join(server_dir or SERVER, ACH_FILE)
    if ('ach', path) in _CACHE:
        return _CACHE[('ach', path)]
    data = lua_table(_read(path) or '')
    out = {}
    for d in _list((data or {}).get('list') if isinstance(data, dict) else None):
        if isinstance(d, dict) and isinstance(d.get('id'), str):
            out[d['id']] = {'id': d['id'], 'name': d.get('name'), 'desc': d.get('desc'), 'cat': d.get('cat'), 'points': d.get('points') or 0,
                            'stat': d.get('stat'), 'target': d.get('target') if isinstance(d.get('target'), (int, float)) else 1,
                            'title': d.get('title'), 'hidden': bool(d.get('hidden')), 'reward': 'reward' in d, 'all': d.get('all')}
    _CACHE[('ach', path)] = out
    return out


def stat_need(stat):
    """the need of the bot that moves an achievement counter, else None"""
    for prefix, need in STAT_NEEDS:
        if stat and str(stat).startswith(prefix):
            return need
    return None


class AchBook:
    """one bot's achievements as the server shows them, its own counts and what it chases"""

    def __init__(self):
        self.rows = {}        # id -> row of the last complete list {i, c, p, u, n, d, v, t, h, ti, r}
        self.chunks = []
        self.state = None     # the last `state` message
        self.reads = 0
        self.at_target = {}   # id -> first time a read showed it at its target and locked
        self.unlocks = {}     # id -> times an `unlock` push came
        self.own = {'deaths': 0, 'goblin_kills': 0, 'bestiary_known': 0}
        self.base = None      # {stat: server value} at the first read, with the own counts then
        self.level_at = {}    # level -> when the bot first had it
        self.goal = None      # (id, name, need, v, t)
        self.title = None     # the title it wears (its pick)
        self.title_at = -1e9
        self.reward_due = []  # [(id, name, n of the recent texts at the unlock)]
        self.noted = set()    # ids with an own-count finding already

    def on_state(self, data):
        if isinstance(data, dict):
            self.state = data

    def on_list(self, data):
        """a `list` chunk {first, last, rows}; -> the complete rows {id: row} once the last chunk came, else None"""
        if not isinstance(data, dict):
            return None
        if data.get('first'):
            self.chunks = []
        self.chunks.extend(r for r in data.get('rows') or [] if isinstance(r, dict) and r.get('i'))
        if not data.get('last'):
            return None
        rows = {r['i']: r for r in self.chunks}
        self.chunks = []
        return rows

    def on_unlock(self, data, recent_n):
        """an `unlock` push {id, name, points, title}: -> [(kind, detail)] (an unlock twice)"""
        if not isinstance(data, dict) or not data.get('id'):
            return []
        i = data['id']
        self.unlocks[i] = self.unlocks.get(i, 0) + 1
        row = self.rows.get(i)
        out = []
        if self.unlocks[i] > 1 or (row is not None and int(row.get('u') or 0) > 0):
            out.append(('an achievement granted twice', '%s (%s): an unlock push for an achievement it already has' % (data.get('name') or i, i)))
        self.reward_due.append((i, data.get('name') or i, recent_n))
        return out


def own_stat_values(book, level):
    """the counters the bot counts itself: {stat: value since the first read} plus its level"""
    v = dict(book.own)
    v['level'] = int(level or 0)
    return v


def read_problems(book, rows, defs, now, level, lang_pt=False, pt_map=None):
    """[(kind, detail)] of a complete achievement list against the last one and the bot's own counts; updates the book"""
    out = []
    defs = defs or {}
    prev = book.rows
    for i, r in rows.items():
        name = r.get('n') or i
        v, t, u = r.get('v') or 0, r.get('t') or 0, int(r.get('u') or 0)
        p = prev.get(i)
        if p is not None and not u and not int(p.get('u') or 0) and (p.get('v') or 0) > v and p.get('t') == t:
            out.append(('progress going backwards', '%s: %s of %s after %s' % (name, v, t, p.get('v'))))
        if p is not None and int(p.get('u') or 0) and not u:
            out.append(('progress going backwards', '%s: unlocked before, locked now' % name))
        hidden_shut = r.get('h') and r.get('n') == '???'
        if not hidden_shut:
            for field in ('n', 'd', 'r'):
                b = broken(r.get(field))
                if b:
                    out.append(('an achievement text with a template left in it', '%s: %r in "%s"' % (i, b, str(r.get(field))[:60])))
                    break
            if not r.get('n'):
                out.append(('an achievement text with a template left in it', '%s: no name' % i))
        if t and v >= t and not u and not hidden_shut:
            first = book.at_target.setdefault(i, now)
            if now - first >= GRANT_GRACE:
                out.append(('an achievement condition met but not granted', '%s: %s of %s for %d s and still locked' % (name, v, t, now - first)))
                book.at_target[i] = now + 1e9   # once
        elif u:
            book.at_target.pop(i, None)
        d = defs.get(i)
        if lang_pt and d and not hidden_shut and pt_map is not None:
            for field, eng in (('n', d.get('name')), ('d', d.get('desc'))):
                if eng and r.get(field) == eng and re.search('[A-Za-z]{3}', eng) and pt_map.get(eng, eng) != eng:
                    out.append(('a pt-BR text shown in English', '%s: "%s" (pt-BR: "%s")' % (i, eng[:50], pt_map[eng][:50])))
                elif eng and r.get(field) == eng and re.search('[A-Za-z]{3}', eng) and eng not in pt_map:
                    out.append(('an achievement text without pt-BR', '%s: "%s"' % (i, eng[:60])))
    # the bot's own counts
    own = own_stat_values(book, level)
    for i, d in defs.items():
        r = rows.get(i)
        if r is None or int(r.get('u') or 0) or i in book.noted:
            continue
        target = d.get('target') or 1
        if d.get('stat') == 'level' and own['level'] >= target:
            reached = min([at for lv, at in book.level_at.items() if lv >= target] or [now])
            if now - reached >= OWN_GRACE:
                book.noted.add(i)
                out.append(('an achievement condition met but not granted', '%s (%s): the bot is level %d, the target %d' % (
                    r.get('n') or i, i, own['level'], target)))
    if book.base is None:
        book.base = {'server': server_stats(rows, defs), 'own': dict(book.own), 'at': now}
    elif now - book.base['at'] >= OWN_GRACE:
        srv = server_stats(rows, defs)
        for stat in ('deaths', 'goblin_kills', 'bestiary_known'):
            if stat not in srv or stat not in book.base['server']:
                continue
            if srv[stat] >= stat_top(defs, stat):   # O832: the server shows a counter up to the largest target only (progressOf caps it): a lower bound
                continue
            mine = book.own[stat] - book.base['own'].get(stat, 0)
            theirs = srv[stat] - book.base['server'][stat]
            if mine > theirs:
                out.append(('an achievement counter behind the bot\'s own count', '%s: the bot counted %d since its first look, the server %d' % (
                    stat, mine, theirs)))
                book.base['own'][stat] = book.own[stat] - theirs   # once per difference
    book.rows = rows
    book.reads += 1
    return out


def stat_top(defs, stat):
    """the largest target of the achievements that count `stat`: a row shows its counter capped at its target (achievements_core.lua
    progressOf), so a server value at it says only "at least" (O832)"""
    return max([(d.get('target') or 1) for d in (defs or {}).values() if d.get('stat') == stat] or [float('inf')])


def server_stats(rows, defs):
    """{stat: the server's counter} read off the rows (a locked row's value is its counter; an unlocked row says at least its target)"""
    out = {}
    for i, r in rows.items():
        d = (defs or {}).get(i)
        if not d or not d.get('stat') or r.get('h') and r.get('n') == '???':
            continue
        v = r.get('v') or 0
        if int(r.get('u') or 0):
            v = max(v, d.get('target') or 1)
        out[d['stat']] = max(out.get(d['stat'], 0), v)
    return out


def pick_goal(rows, defs, persona, rng, current=None):
    """(id, name, need, v, t) of a locked achievement the bot chases: a near one (progress share), in a category its persona likes, that one
    of its needs moves; the current goal is kept while it is locked and moves. None when nothing fits"""
    defs = defs or {}
    main = (persona or {}).get('main')
    liked = PERSONA_CATS.get(main, ())
    if current and current[0] in rows and not int(rows[current[0]].get('u') or 0):
        r = rows[current[0]]
        return (current[0], r.get('n') or current[1], current[2], r.get('v') or 0, r.get('t') or 0)
    cands = []
    for i, r in rows.items():
        if int(r.get('u') or 0) or (r.get('h') and r.get('n') == '???'):
            continue
        d = defs.get(i) or {}
        need = stat_need(d.get('stat'))
        t = r.get('t') or 0
        if need is None or t <= 0:
            continue
        share = min(1.0, float(r.get('v') or 0) / t)
        if share < GOAL_SHARE_MIN and t > 5:
            continue
        w = 0.2 + share * share * 3.0 + (1.0 if r.get('c') in liked else 0.0)
        cands.append((w, i, r, need))
    if not cands:
        return None
    cands.sort(key=lambda c: (-c[0], c[1]))
    top = cands[:5]
    total = sum(c[0] for c in top)
    x = rng.random() * total
    for w, i, r, need in top:
        x -= w
        if x < 0:
            return (i, r.get('n') or i, need, r.get('v') or 0, r.get('t') or 0)
    w, i, r, need = top[-1]
    return (i, r.get('n') or i, need, r.get('v') or 0, r.get('t') or 0)


def goal_boost(scores, goal):
    """the need that works toward the chased achievement scores GOAL_BONUS more (its why names the goal); scores is changed in place"""
    if not goal or goal[2] not in scores:
        return scores
    score, why = scores[goal[2]]
    scores[goal[2]] = (round(score + GOAL_BONUS, 2), '%s; toward the achievement %s (%s/%s)' % (why, goal[1], goal[3], goal[4]))
    return scores


def goal_words(goal):
    """the chased achievement in words for the staff map"""
    if not goal:
        return None
    return 'chases %s (%s/%s, by %s)' % (goal[1], goal[3], goal[4], goal[2])


def title_pick(state, own_titles, rng, current=None):
    """a title the bot earned to wear: one of `heldTitles` of the state, an achievement title first (`titles` of its achievements);
    None when it holds none or wears the only one"""
    if not isinstance(state, dict):
        return None
    held = [t.get('text') for t in state.get('heldTitles') or [] if isinstance(t, dict) and t.get('text')]
    mine = [t.get('text') for t in state.get('titles') or [] if isinstance(t, dict) and t.get('text') in held]
    cur = current or state.get('activeTitle')
    pool = [t for t in mine if t != cur] or [t for t in held if t != cur]
    return rng.choice(sorted(pool)) if pool else None


def title_problems(chosen, after, texts):
    """[(kind, detail)] after a title was picked: the state's activeTitle must be it; the server's refusal text names the cause"""
    if not chosen:
        return []
    active = (after or {}).get('activeTitle') if isinstance(after, dict) else None
    if active == chosen:
        return []
    said = [t for t in texts or [] if 'do not hold the title' in t or 'não tem o título' in t]
    if said:
        return [('a title refused although earned', '"%s": %s' % (chosen, said[-1][:80]))]
    if after is None:
        return []
    return [('a title refused although earned', '"%s" picked, the window shows "%s"' % (chosen, active or ''))]


def reward_problems(texts):
    """[(kind, detail)] in the server texts after an unlock with a reward: the server's own words that it could not give it"""
    bad = [t for t in texts or [] if 'reward could not be given' in t or 'recompensa não pôde' in t]
    return [('a reward claimed but not given', bad[-1][:100])] if bad else []


# ------------------------------------------------------------------------------------------------ when
def needs(state, persona=None):
    """{'codex': (score, why), 'achieve': (score, why)} added to tester_explore.needs. state: free, fight, now, since_login, codex_at,
    ach_at (last looks), news (something new since the last Codex look: 'monster', 'item', 'place', 'system'), level_up / unlocked (since
    the last achievement look), has_codex"""
    s = dict(state or {})
    if not s.get('free', True) or s.get('fight'):
        return {}
    m = (persona or {}).get('mix') or {}
    explorer = float(m.get('explorer', 0.25))
    now = float(s.get('now') or 0.0)
    out = {}
    news = s.get('news')
    last = s.get('codex_at')
    gap = CODEX_GAP * (1.0 - 0.6 * explorer)
    if s.get('has_codex', True):
        if news and (last is None or now - last >= 60.0):
            out['codex'] = (round(18.0 + 40.0 * explorer, 2), 'something new (%s): a look in the Codex' % news)
        elif last is None or now - last >= gap:
            out['codex'] = (round(5.0 + 25.0 * explorer, 2), 'a look in the Codex now and then (explorer share %d %%)' % round(100 * explorer))
    last = s.get('ach_at')
    since_login = float(s.get('since_login') or 0.0)
    if last is None and since_login >= FIRST_AFTER:
        out['achieve'] = (40.0, 'in game: a look at its achievements, a near one to chase')
    elif last is not None and (s.get('level_up') or s.get('unlocked')) and now - last >= 30.0:
        out['achieve'] = (35.0, 'a level up or an unlock since its last look at the achievements')
    elif last is not None and now - last >= ACH_GAP:
        out['achieve'] = (round(6.0 + 10.0 * float(m.get('hunter', 0.25)), 2), 'a look at its achievements now and then')
    return out


# ------------------------------------------------------------------------------------------------ the report
def new_stats():
    return {'bots': 0, 'codex': {'looks': 0, 'entries': 0, 'by_need': {}, 'tabs': {}}, 'bestiary': {'looks': 0, 'entries': 0, 'kills_seen': 0,
            'own_kills': 0, 'discovered': 0},
            'ach': {'looks': 0, 'progressed': 0, 'earned': 0, 'rewards': 0, 'goals': {}, 'said': 0, 'pt_reads': 0},
            'titles': {'worn': 0, 'refused': 0}, 'findings': {}}


def count(d, key, n=1):
    d[key] = d.get(key, 0) + n


def report_lines(st):
    """the section "Codex and achievements (O813)" of the report (st: run.json `codex`)"""
    if not st:
        return []
    c, b, a, t = st.get('codex') or {}, st.get('bestiary') or {}, st.get('ach') or {}, st.get('titles') or {}
    out = ['== Codex and achievements (O813)']
    by = c.get('by_need') or {}
    tabs = c.get('tabs') or {}
    out.append('  Codex: %d looks, %d entries read; by need: %s; tabs: %s' % (
        c.get('looks', 0), c.get('entries', 0), ', '.join('%s %d' % (k, by[k]) for k in sorted(by, key=lambda k: (-by[k], k))) or '-',
        ', '.join('%s %d' % (k, tabs[k]) for k in sorted(tabs, key=lambda k: (-tabs[k], k))[:8]) or '-'))
    out.append('  Bestiary: %d looks, %d entries read; own kills %d, kill pushes %d, entries discovered (unlocks seen) %d' % (
        b.get('looks', 0), b.get('entries', 0), b.get('own_kills', 0), b.get('kills_seen', 0), b.get('discovered', 0)))
    goals = a.get('goals') or {}
    out.append('  achievements: %d bots looked, %d looks (%d in pt-BR); progressed %d, earned %d, rewards given %d, said in chat %d' % (
        st.get('bots', 0), a.get('looks', 0), a.get('pt_reads', 0), a.get('progressed', 0), a.get('earned', 0), a.get('rewards', 0), a.get('said', 0)))
    out.append('  chased: %s' % (', '.join('%s %d' % (k, goals[k]) for k in sorted(goals, key=lambda k: (-goals[k], k))[:8]) or 'none'))
    out.append('  titles worn %d, refused %d (the server gives every reward at the unlock: no claim step)' % (t.get('worn', 0), t.get('refused', 0)))
    fs = st.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
