#!/usr/bin/env python3
"""Bots do quests and talk with NPCs (O806, server/README.md "Bots do quests and talk with NPCs (O806)"; tests: tester_quests_test.py).

The owner (2026-11-30): "Faça os bots fazerem quests e falarem com NPCs." Before this the quests had bot code only in the check runs
(tester_checks.py check_mainquest_walk, tales_read, kill_task, chore_faction, the daily claim, ascension_walk): a bot of the walking run
(O803, O804) never took a quest and spoke to an NPC only to say hi. This file holds the pure parts testers.py uses for quest life and NPC
talk; the walks, the words and the windows stay in testers.py, which reuses the checks' helpers for them.

  * QUESTS: the quests a bot keeps in its log (the main quest, the line spell quest, the tales, a kill task, the faction turn-in, the daily
    reward, the ascension), the level each opens at and the NPC that gives it
  * QuestLog: one bot's log: open, started (a kill step it hunts for, a task it holds), done, put aside with the reason (a level, an item,
    a place, a system that is off). A quest put aside for its level opens again with the level; any other comes back after ASIDE_S seconds,
    and after TRIES_MAX failed tries it stays aside for the session: never a loop of the same refusal. pick() takes the next quest a
    player of the bot's level would take, by its personality (explorer and social more often; a hunter takes kill tasks)
  * needs(): the `quest` and `npc` scores the act loop adds to tester_explore.needs
  * Talk: a talk with one NPC as a person has it: a greeting ("hi", now and then "oi"), the answers read, the keywords the NPC offers in
    braces followed (the quest words first), at most TURNS_MAX of them, a yes / no question answered sensibly (a quest offer yes, a price
    only when the bot has the gold and wants the trip), the end with "bye"; and the findings of the talk: a Lua value, a placeholder, a
    name tag or a Lua error in an answer, a keyword offered and not answered, the same answer LOOP_SAME times
  * parse_modals(): every modal window (0xFA) of a server message, whatever its id; modal_finding(): one with no buttons, a choice button
    with no choices; a window that comes back after it was closed is "never closes"
  * travel_finding(), quest_moved(), step_finding(), reward_finding(), missing_npcs(): the other findings (a trip that charges and does not
    move the bot, a step the NPC accepts that the quest does not count, a step counted with no reward, a quest of the level with no NPC)
  * the run's table (run.json `quests`): every NPC on the map (the helper's `npcs`), who talked to it and the keywords it offered, the
    NPCs shared out by region like the O803 regions, the quests started / steps / turned in / put aside, rewards seen, the findings
  * report_lines(): the section "Quests and NPCs (O806)"

Standard library only.
"""
import random
import re
import struct

import tester_explore as TE

# ------------------------------------------------------------------------------------------------ numbers
ASIDE_S = 1800.0         # seconds a quest put aside for a reason other than the level waits before it is tried again
TRIES_MAX = 3            # failed tries of one quest in a session: then it stays aside (no loop of the same refusal)
TURNS_MAX = 4            # keywords one talk follows at most after the greeting
LOOP_SAME = 3            # the same answer this often in one talk: a dialogue loop
ANSWER_WAIT = 3.0        # seconds an NPC may take to answer a word
QUIET = 0.8              # seconds without a new line after an answer: the answer is over
GREET_OI = 0.2           # the share of greetings in pt-BR ("oi"); a silent "oi" is followed by "hi" (the NPC library greets on hi)
TRAVEL_P = 0.5           # the share of paid trips a bot takes when it has the gold
SETTLE = 3.0             # seconds after a trip before the bot looks where it is
MODAL_BACK = 2           # times a closed window comes back before it is "a modal window that never closes"
NPC_PAGE = 60            # NPCs per page of the helper's `npcs` answer
QUEST_EVERY = 240.0      # seconds after which the time since the last quest adds its full share to the score
LOOK_S = 300.0           # seconds between two looks at a started quest (a kill step hunted for, a task held)
NPC_EVERY = 300.0        # the same for a talk with an NPC
EXAMPLES = 3

PERSONAS = TE.PERSONAS

# key: (label, NPC or None (a window), the level it opens at, persona weights (explorer, hunter, trader, social))
QUESTS = {
    'main': ('The Ember Oath (main quest)', 'Warden Ysolde', 1, (1.0, 0.6, 0.5, 0.9)),
    'tales': ('a tale of Archivist Maelis', 'Archivist Maelis', 8, (0.9, 0.2, 0.3, 0.7)),
    'kill_task': ('a kill task of the Bestiary board', None, 8, (0.3, 1.4, 0.3, 0.3)),
    'daily': ('the daily reward', None, 1, (0.4, 0.4, 0.6, 0.4)),
    'faction': ('a faction turn-in', None, 40, (0.3, 0.4, 1.0, 0.5)),
    'ascension': ('the class ascension (the Calling)', 'Ascendant Oracle', 100, (0.7, 0.5, 0.3, 0.6)),
    'spell': ('the line spell quest', 'Archivist Odrenna', 500, (0.8, 0.6, 0.3, 0.6)),
}
ORDER = ('main', 'tales', 'kill_task', 'daily', 'faction', 'ascension', 'spell')
QUEST_WORDS = {'main': ('oath', 'quest', 'mission'), 'spell': ('quest', 'spell'), 'tales': ('tales', 'tale'),
               'ascension': ('ascension', 'calling', 'quest')}
FOLLOW = ('quest', 'mission', 'missao', 'missão', 'task', 'tarefa', 'job', 'trabalho', 'name', 'nome', 'help', 'ajuda', 'travel', 'viajar',
          'trade', 'tales', 'oath', 'spell')
WINDOW_WORDS = ('trade', 'offer', 'comercio', 'comércio', 'troca')   # a keyword that opens a window, not a line
BYE = ('bye', 'farewell', 'tchau', 'adeus')
YES_WORDS = ('yes', 'sim')
NO_WORDS = ('no', 'nao', 'não')


# ------------------------------------------------------------------------------------------------ the quest log of one bot
class QuestLog:
    """one bot's quests: rows key -> {state: open | started | done | aside, why, kind (of the reason), need (a level), at, tries, steps,
    step (the open step it works on), text}"""

    def __init__(self, name, index, seed=None):
        self.name = name
        self.rng = random.Random(seed if seed is not None else 7907 * (int(index) + 1))
        self.rows = {}
        self.last = None       # the clock of the last quest pick
        self.last_npc = None   # the clock of the last talk with an NPC
        self.mine = set()      # NPC names this bot talked to

    def row(self, key):
        r = self.rows.get(key)
        if r is None:
            r = self.rows[key] = {'state': 'open', 'why': '', 'kind': '', 'need': 0, 'at': 0.0, 'tries': 0, 'steps': 0, 'step': None, 'text': ''}
        return r

    def available(self, key, level, now):
        """True when the bot may take the quest now: its level opens it, it is not done, and an aside is over"""
        q = QUESTS.get(key)
        if q is None or int(level or 0) < q[2]:
            return False
        r = self.rows.get(key)
        if r is None or r['state'] == 'open':
            return True
        if r['state'] == 'started':
            return now >= r.get('look_at', 0.0)   # a started quest is looked at again after LOOK_S (the bot hunts meanwhile)
        if r['state'] == 'done':
            return False
        if r['tries'] >= TRIES_MAX:
            return False
        if r['kind'] == 'level':
            return int(level or 0) >= int(r['need'] or 0)
        return now - r['at'] >= ASIDE_S

    def aside(self, key, why, now, kind='other', need=0):
        """the quest waits: kind 'level' (it opens again at `need`), else ASIDE_S seconds; a third aside of another kind ends it for the
        session. -> the row"""
        r = self.row(key)
        r['state'], r['why'], r['kind'], r['need'], r['at'] = 'aside', str(why)[:100], kind, int(need or 0), now
        if kind != 'level':
            r['tries'] += 1
        return r

    def started(self, key, step=None, text='', now=None):
        """the quest is under way (a kill step it hunts for, a task it holds); with `now` the next look waits LOOK_S seconds"""
        r = self.row(key)
        r['state'], r['step'], r['text'] = 'started', step, str(text)[:80]
        r['look_at'] = (now + LOOK_S) if now is not None else r.get('look_at', 0.0)
        return r

    def wait(self, key, now, text=''):
        """a started quest that needs time (a kill step, a task held): looked at again after LOOK_S seconds"""
        r = self.row(key)
        r['state'], r['look_at'] = 'started', now + LOOK_S
        if text:
            r['text'] = str(text)[:80]
        return r

    def stepped(self, key, step=None, text=''):
        r = self.row(key)
        r['steps'] += 1
        r['state'], r['step'], r['text'], r['tries'] = 'open', step, str(text)[:80], 0
        return r

    def done(self, key, text=''):
        r = self.row(key)
        r['state'], r['text'] = 'done', str(text)[:80]
        return r

    def open_count(self, level, now):
        return sum(1 for k in ORDER if self.available(k, level, now))

    def due(self):
        """quests started that wait for a look (a kill step hunted for, a task held)"""
        return [k for k in ORDER if (self.rows.get(k) or {}).get('state') == 'started']

    def pick(self, level, persona, now, member=False):
        """the next quest: among the available ones, weighted by the persona's mix of the quest's weights; a started one counts double
        (a player goes on with what it began); a party member leaves kill work to its leader. None when none is open"""
        m = (persona or {}).get('mix') or {p: 0.25 for p in PERSONAS}
        rows = []
        for k in ORDER:
            if not self.available(k, level, now):
                continue
            if member and k == 'kill_task':
                continue
            w = sum(m.get(p, 0.0) * QUESTS[k][3][i] for i, p in enumerate(PERSONAS))
            if (self.rows.get(k) or {}).get('state') == 'started':
                w *= 2.0
            if w > 0:
                rows.append((k, w))
        if not rows:
            return None
        total = sum(w for _, w in rows)
        r = self.rng.random() * total
        for k, w in rows:
            r -= w
            if r < 0:
                return k
        return rows[-1][0]


# ------------------------------------------------------------------------------------------------ needs
def needs(state, persona):
    """{'quest': (score, why), 'npc': (score, why)} for the act loop. state: resting, busy (a party check holds the bot), open (quests it
    may take now), due (started ones waiting for a look), member (in a party, not its leader), since_quest / since_npc (seconds or None),
    npcs_left (NPCs of its share of the map no bot talked to)"""
    m = (persona or {}).get('mix') or {p: 0.25 for p in PERSONAS}
    s = dict(state or {})
    out = {}
    if s.get('resting') or s.get('busy'):
        return out

    def ago(t, every, cap):
        return cap if t is None else min(cap, cap * float(t) / every)
    open_n, due = int(s.get('open') or 0), int(s.get('due') or 0)
    if open_n:
        score = 6 + 30 * (m['explorer'] + m['social']) + 12 * m['hunter'] + ago(s.get('since_quest'), QUEST_EVERY, 18) + (12 if due else 0)
        if s.get('member'):
            score *= 0.5
        out['quest'] = (round(score, 2), '%d quest(s) open at its level%s; explorer %d %%, social %d %%' % (
            open_n, ', %d started waiting for a look' % due if due else '', round(100 * m['explorer']), round(100 * m['social'])))
    left = s.get('npcs_left')
    if left is None or left > 0 or (s.get('since_npc') or 0) > 3 * NPC_EVERY:
        near = 6 if left is None else min(14, 4 * int(left))
        score = 3 + 22 * m['social'] + 12 * m['explorer'] + near + ago(s.get('since_npc'), NPC_EVERY, 10)
        if s.get('member'):
            score *= 0.5
        out['npc'] = (round(score, 2), 'a talk with an NPC (%s no bot talked to yet in its share); social %d %%' % (
            '?' if left is None else left, round(100 * m['social'])))
    return out


# ------------------------------------------------------------------------------------------------ what an NPC says
KEYWORD_RE = re.compile(r'\{([^{}|]{1,24})\}')
PLACEHOLDER_KEYS = {'player', 'playername', 'count', 'amount', 'price', 'cost', 'gold', 'item', 'monster', 'n', 'x', 'value'}
NPC_TEXT_RULES = (
    ('an NPC answer shows a Lua error', re.compile(r'attempt to (?:index|call|compare|concatenate|perform)|stack traceback|\.lua:\d+')),
    ('an NPC answer shows a Lua value', re.compile(r'\b(?:table|userdata|function): 0x[0-9a-f]+|\bnil\b')),
    ('an NPC answer shows a format placeholder', re.compile(r'%[0-9.]*[sdifx]\b|%\{|\$\{')),
    ('an NPC answer shows an unfilled name tag', re.compile(r'\|[A-Z]{3,}\|')),
)


def keywords_of(text):
    """the keywords an NPC offers in a line: the words in braces (the client highlights them), lower case, in order, no placeholder names"""
    out = []
    for m in KEYWORD_RE.finditer(str(text or '')):
        k = ' '.join(m.group(1).lower().split())
        if k and k not in out and k not in PLACEHOLDER_KEYS:
            out.append(k)
    return out


def npc_text_finding(text):
    """(kind, text) of an NPC answer that shows a Lua error, a Lua value, a format placeholder, an unfilled name tag (|PLAYERNAME|) or a
    template placeholder ({player}); None when the line is fine"""
    t = str(text or '')
    for kind, rx in NPC_TEXT_RULES:
        if rx.search(t):
            return kind, t[:120]
    for m in KEYWORD_RE.finditer(t):
        if ' '.join(m.group(1).lower().split()) in PLACEHOLDER_KEYS:
            return 'an NPC answer shows a template placeholder', t[:120]
    return None


COST_RE = re.compile(r'(\d[\d.,]*)\s*(?:gold|ouro|moedas?|coins?)', re.I)
TRIP_RE = re.compile(r'travel|sail|passage|take you|bring you|ferry|viaj|levar|barco|navio|transport', re.I)
OFFER_RE = re.compile(r'quest|mission|task|oath|tale|trial|calling|miss[aã]o|tarefa|hist[oó]ria|juramento|chamado', re.I)
ASK_RE = re.compile(r'do you want|would you|will you|are you (?:sure|ready)|shall i|accept|quer |deseja|aceita|voc[eê] est[aá] pront', re.I)


def question(text):
    """True when the line asks a yes / no question: {yes} offered, or a question mark after a way of asking"""
    t = str(text or '')
    kw = keywords_of(t)
    if any(w in kw for w in YES_WORDS):
        return True
    return t.rstrip().endswith('?') and bool(ASK_RE.search(t))


def cost_of(text):
    m = COST_RE.search(str(text or ''))
    if not m:
        return None
    digits = re.sub(r'[^\d]', '', m.group(1))
    return int(digits) if digits else None


def answer_to(text, rng, gold=None, trips=True):
    """('yes' | 'no', why) to a yes / no question: a quest offer yes; a paid trip yes with TRAVEL_P when the bot has the gold; anything
    else that costs gold no (the bot buys at the shops, not by a question); a question with no price yes"""
    t = str(text or '')
    cost = cost_of(t)
    if TRIP_RE.search(t):
        if cost is not None and gold is not None and gold < cost:
            return 'no', 'a trip for %d gold, the bot holds %d' % (cost, gold)
        if trips and rng.random() < TRAVEL_P:
            return 'yes', 'takes the trip%s' % (' for %d gold' % cost if cost is not None else '')
        return 'no', 'not this trip'
    if OFFER_RE.search(t):
        return 'yes', 'a quest offer'
    if cost is not None:
        return 'no', 'a price of %d gold' % cost
    return 'yes', 'a question with no price'


class Talk:
    """one talk with one NPC: the words said, the lines heard, the keywords offered and followed, the findings"""

    def __init__(self, npc, rng, want=(), turns=TURNS_MAX, trips=True):
        self.npc = npc
        self.rng = rng
        self.want = [w.lower() for w in want or ()]
        self.turns_max = turns
        self.trips = trips
        self.said = []         # words said after the greeting
        self.offered = []      # keywords the NPC offered, in order
        self.heard = []        # every line heard
        self.counts = {}       # line -> times heard
        self.findings = []     # (kind, detail)
        self.followed = 0      # offered keywords the bot followed
        self.unanswered = []   # offered keywords that got no answer
        self.loop = False
        self.answered = False  # the NPC said anything at all
        self.pending_q = None  # the last yes / no question, until it is answered
        self.yes_said = None   # the question a yes went to (a trip, an offer)
        self.greeting = None

    def greet(self):
        self.greeting = 'oi' if self.rng.random() < GREET_OI else 'hi'
        return self.greeting

    def hear(self, lines, word=None, window=False):
        """the NPC's lines after `word` (None: the greeting); `window`: a trade or modal window came instead of words. -> the new
        findings"""
        new = []
        lines = [str(x) for x in lines or [] if str(x).strip()]
        if window:
            self.answered = True
        elif not lines:
            if word is not None and word in self.offered and word not in YES_WORDS + NO_WORDS + WINDOW_WORDS:
                self.unanswered.append(word)
                new.append(('a keyword the NPC offered gets no answer', '%s: "%s"' % (self.npc, word)))
        else:
            self.answered = True
        for line in lines:
            self.heard.append(line)
            n = self.counts[line] = self.counts.get(line, 0) + 1
            if n == LOOP_SAME and not self.loop:
                self.loop = True
                new.append(('a dialogue loop (the same answer %d times)' % LOOP_SAME, '%s: "%s"' % (self.npc, line[:80])))
            f = npc_text_finding(line)
            if f:
                new.append((f[0], '%s: %s' % (self.npc, f[1])))
            for k in keywords_of(line):
                if k not in self.offered:
                    self.offered.append(k)
            if question(line):
                self.pending_q = line
        self.findings.extend(new)
        return new

    def next_word(self, gold=None):
        """(word, why) to say next, or (None, why) to end with bye. A question first, then a wanted word (a quest's word, said even when not
        offered), then the offered keywords by FOLLOW, then the rest; nothing more after a loop or TURNS_MAX words"""
        if self.loop:
            return None, 'the NPC repeats itself'
        if len(self.said) >= self.turns_max:
            return None, 'enough for one talk (%d words)' % self.turns_max
        if self.pending_q is not None:
            q, self.pending_q = self.pending_q, None
            word, why = answer_to(q, self.rng, gold, self.trips)
            self.said.append(word)
            if word == 'yes':
                self.yes_said = q
            return word, why
        for w in self.want:
            if w not in self.said and (w in self.offered or not self.said):
                self.said.append(w)
                if w in self.offered:
                    self.followed += 1
                return w, 'the quest word'
        rest = [k for k in self.offered if k not in self.said and k not in BYE + YES_WORDS + NO_WORDS]
        if not rest:
            return None, 'no keyword left'
        rank = {w: i for i, w in enumerate(FOLLOW)}
        rest.sort(key=lambda k: (rank.get(k, len(FOLLOW)), self.offered.index(k)))
        k = rest[0] if self.rng.random() < 0.8 else self.rng.choice(rest)
        self.said.append(k)
        self.followed += 1
        return k, 'a keyword it offered'


# ------------------------------------------------------------------------------------------------ windows
def _text(buf, i):
    n = struct.unpack_from('<H', buf, i)[0]
    if n > 1024 or i + 2 + n > len(buf):
        raise IndexError
    raw = buf[i + 2:i + 2 + n]
    if any(b < 0x20 and b not in (0x0a, 0x09) for b in raw):
        raise ValueError
    return raw.decode('latin-1'), i + 2 + n


def parse_modals(plain):
    """[{id, title, message, buttons [(id, text)], choices [(id, text)], escape, enter}] of every modal window (0xFA) in a decrypted message,
    whatever its id (testers.parse_modal knows the ids of the checks' windows; an NPC of the map may open any). A 0xFA byte inside another
    message only counts when the whole window reads: a printable title of 1 to 80 characters, at most 20 buttons and 40 choices"""
    out = []
    at = plain.find(b'\xfa')
    while at >= 0:
        try:
            i = at + 1
            wid = struct.unpack_from('<I', plain, i)[0]
            i += 4
            title, i = _text(plain, i)
            message, i = _text(plain, i)
            if not 1 <= len(title) <= 80:
                raise ValueError
            nb = plain[i]
            i += 1
            if nb > 20:
                raise ValueError
            buttons = []
            for _ in range(nb):
                t, i = _text(plain, i)
                buttons.append((plain[i], t))
                i += 1
            nc = plain[i]
            i += 1
            if nc > 40:
                raise ValueError
            choices = []
            for _ in range(nc):
                t, i = _text(plain, i)
                choices.append((plain[i], t))
                i += 1
            out.append({'id': wid, 'title': title, 'message': message, 'buttons': buttons, 'choices': choices, 'escape': plain[i],
                        'enter': plain[i + 1]})
        except (struct.error, IndexError, ValueError):
            pass
        at = plain.find(b'\xfa', at + 1)
    return out


CHOOSE_RE = re.compile(r'select|choose|read|travel|pick|escolh|ler\b|viaj|ok\b', re.I)


def modal_finding(w):
    """(kind, detail) of a modal window a person could not use: no buttons at all, or a button to pick a choice with no choice to pick"""
    if not isinstance(w, dict):
        return None
    if not w.get('buttons'):
        return 'a modal window with no buttons', '%s (id %s)' % (str(w.get('title'))[:40], w.get('id'))
    if not w.get('choices') and any(CHOOSE_RE.search(str(t)) for _, t in w['buttons']) and len(w['buttons']) >= 2 and \
            not re.search(r'no |none|nenhum|nada', str(w.get('message') or ''), re.I):
        return 'a modal window offers a choice with no choices', '%s (id %s): buttons %s' % (
            str(w.get('title'))[:40], w.get('id'), ', '.join(str(t) for _, t in w['buttons'])[:60])
    return None


def modal_reply(w, rng, purpose='chat'):
    """(button, choice) a person presses: in a chat the window is read and closed (escape); for a quest the first choice with the enter
    button"""
    if not isinstance(w, dict):
        return None
    if purpose == 'quest' and w.get('choices'):
        return w.get('enter', 1), w['choices'][0][0]
    return w.get('escape', 0), 255


# ------------------------------------------------------------------------------------------------ trips, quest state, rewards
def gold_of(wallet):
    if not isinstance(wallet, dict):
        return None
    return int(wallet.get('bank') or 0) + int(wallet.get('money') or 0)


def travel_finding(before, after, question_text=''):
    """(kind, detail) of a trip the bot said yes to: before / after are the helper's `npcs wallet` answers (bank, money, pos, ground).
    Charged and still where it stood: a trip that charges and does not move; moved onto no ground: a trip to nowhere"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    a, b = TE.pos_of(before.get('pos')), TE.pos_of(after.get('pos'))
    if a is None or b is None:
        return None
    paid = (gold_of(before) or 0) - (gold_of(after) or 0)
    moved = a[2] != b[2] or TE.cheb(a, b) > 3
    if moved and after.get('ground') is False:
        return 'a travel moved the bot nowhere (no ground)', 'to %d,%d,%d: "%s"' % (b + (str(question_text)[:60],))
    if paid > 0 and not moved:
        return 'a travel offer charged and did not move the bot', 'paid %d gold, still at %d,%d,%d: "%s"' % ((paid,) + b + (str(question_text)[:60],))
    return None


STATE_KEYS = ('step', 'stage', 'progress', 'state', 'quest', 'done', 'active', 'kills', 'fragments', 'ready', 'taken', 'streak')


def quest_moved(before, after):
    """True when a quest state answer of the helper (mainquest, spellquest, ascend, daily) shows any change of its progress fields"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    return any(before.get(k) != after.get(k) for k in STATE_KEYS if k in before or k in after)


def step_finding(action, answered, moved, ready=True):
    """(kind, detail) of a quest step played at an NPC: the NPC answered the quest words and the quest did not count it. `ready` False:
    the step waits for something the bot does not have (the drops of a bring step): no finding, the step is put aside"""
    if moved or not answered or not ready:
        return None
    return 'a quest step the NPC accepts and the quest state does not move', '%s step' % action


def reward_finding(before, after, what=''):
    """(kind, detail) of a credited quest step whose reward did not come: the gold (bank and carried) and the experience did not rise"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    g0, g1 = gold_of(before) or 0, gold_of(after) or 0
    e0, e1 = int(before.get('exp') or 0), int(after.get('exp') or 0)
    if g1 > g0 or e1 > e0 or int(after.get('level') or 0) > int(before.get('level') or 0):
        return None
    return 'a quest step was credited and no reward came', '%s: gold %d -> %d, experience %d -> %d' % (what, g0, g1, e0, e1)


def reward_seen(before, after):
    """(gold, experience) the bot gained between two wallets (never negative)"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return 0, 0
    return max(0, (gold_of(after) or 0) - (gold_of(before) or 0)), max(0, int(after.get('exp') or 0) - int(before.get('exp') or 0))


def missing_npcs(level, names):
    """[(quest key, NPC)] of the quests a bot of `level` is offered whose NPC is not on the map (`names`: every NPC the helper listed)"""
    have = {str(n).lower() for n in names or ()}
    if not have:
        return []
    return [(k, QUESTS[k][1]) for k in ORDER if QUESTS[k][1] and int(level or 0) >= QUESTS[k][2] and QUESTS[k][1].lower() not in have]


# ------------------------------------------------------------------------------------------------ the run's table
def new_world():
    return {'npcs_all': {}, 'npcs': {}, 'regions': [], 'offered': 0, 'followed': 0, 'talks': 0, 'silent': 0,
            'greet': {'hi': 0, 'oi': 0, 'oi_silent': 0}, 'modals': 0, 'trips': {'asked': 0, 'taken': 0},
            'quests': {}, 'rewards': {'n': 0, 'gold': 0, 'exp': 0}, 'together': 0, 'findings': {}}


def set_npcs(world, rows):
    """the map's NPCs from the helper's `npcs` pages ([{n, x, y, z}]); -> the count"""
    for r in rows or []:
        if isinstance(r, dict) and r.get('n') and TE.pos_of(r) is not None:
            world['npcs_all'][str(r['n'])[:40]] = {'x': r['x'], 'y': r['y'], 'z': r['z']}
    world['regions'] = sorted({TE.region_key((v['x'], v['y'], v['z'])) for v in world['npcs_all'].values()})
    return len(world['npcs_all'])


def share(world, index, count):
    """the NPC regions of bot `index` of `count` (tester_explore.assign_regions)"""
    return set(TE.assign_regions(world.get('regions') or [], index, count))


def npcs_left(world, prefer):
    """NPCs no bot talked to yet in the regions `prefer` (all regions when the bot has none)"""
    n = 0
    for name, p in (world.get('npcs_all') or {}).items():
        if (world.get('npcs') or {}).get(name, {}).get('talks'):
            continue
        if prefer and TE.region_key((p['x'], p['y'], p['z'])) not in prefer:
            continue
        n += 1
    return n


def pick_npc(world, pos, mine, prefer, rng):
    """the next NPC to talk to: {n, x, y, z}. One this bot has not talked to; no bot talked to it first, then the bot's own regions, then the
    nearest (another floor counts 50 tiles), a little randomness among equals. None when the bot talked to every NPC it knows"""
    p = TE.pos_of(pos)
    best, best_s = None, None
    for name, q in sorted((world.get('npcs_all') or {}).items()):
        if name in (mine or ()):
            continue
        t = (q['x'], q['y'], q['z'])
        d = (TE.cheb(p, t) + 50 * abs(p[2] - t[2])) if p is not None else 500
        s = min(d, 2000)
        if not (world.get('npcs') or {}).get(name, {}).get('talks'):
            s -= 400
        if prefer and TE.region_key(t) in prefer:
            s -= 200
        s += 8 * rng.random()
        if best_s is None or s < best_s:
            best, best_s = {'n': name, 'x': q['x'], 'y': q['y'], 'z': q['z']}, s
    return best


def note_talk(world, talk, bot, pos=None):
    """a finished talk into the run's table: the NPC's row (talks, keywords offered, followed, silent), the counts, the findings"""
    row = world['npcs'].get(talk.npc)
    if row is None:
        row = world['npcs'][talk.npc] = {'talks': 0, 'silent': 0, 'keywords': [], 'followed': 0, 'bots': []}
    if talk.answered:
        row['talks'] += 1
        world['talks'] += 1
    else:
        row['silent'] += 1
        world['silent'] += 1
    for k in talk.offered:
        if k not in row['keywords'] and len(row['keywords']) < 20:
            row['keywords'].append(k)
            world['offered'] += 1
    row['followed'] += talk.followed
    world['followed'] += talk.followed
    if bot and bot not in row['bots'] and len(row['bots']) < 5:
        row['bots'].append(bot)
    p = TE.pos_of(pos) or TE.pos_of(world['npcs_all'].get(talk.npc))
    for kind, detail in talk.findings:
        TE.add_finding(world, kind, p, detail, bot)
    return row


def quest_row(world, key):
    q = world['quests'].get(key)
    if q is None:
        q = world['quests'][key] = {'started': 0, 'steps': 0, 'turned': 0, 'aside': {}}
    return q


def note_quest(world, key, outcome, why=''):
    """outcome: started | step | turned | aside (with its reason)"""
    q = quest_row(world, key)
    if outcome == 'aside':
        w = str(why)[:70] or '?'
        q['aside'][w] = q['aside'].get(w, 0) + 1
    elif outcome == 'step':
        q['steps'] += 1
    elif outcome in q:
        q[outcome] += 1


def note_reward(world, gold, exp):
    if gold or exp:
        r = world['rewards']
        r['n'] += 1
        r['gold'] += int(gold)
        r['exp'] += int(exp)


def live_text(key, row=None, npc=None):
    """the staff map's words for the quest and the NPC in talk"""
    q = QUESTS.get(key)
    out = q[0] if q else (key or '')
    if row and row.get('text'):
        out += ': ' + row['text']
    if npc:
        out += '; talking to %s' % npc
    return out


# ------------------------------------------------------------------------------------------------ the report
def report_lines(world):
    """the section "Quests and NPCs (O806)" (world: run.json `quests`)"""
    if not world:
        return []
    out = ['== Quests and NPCs (O806)']
    alln, rows = world.get('npcs_all') or {}, world.get('npcs') or {}
    talked = [n for n, r in rows.items() if r.get('talks')]
    on_map = [n for n in talked if n in alln]
    out.append('  NPCs talked to: %d of %d on the map%s; talks %d, silent greetings %d; greetings hi %d, oi %d (oi unanswered, then hi: %d)' % (
        len(on_map), len(alln), ' (the map\'s list was not read)' if not alln else '', world.get('talks', 0), world.get('silent', 0),
        (world.get('greet') or {}).get('hi', 0), (world.get('greet') or {}).get('oi', 0), (world.get('greet') or {}).get('oi_silent', 0)))
    out.append('  keywords offered %d, followed %d; modal windows read %d; trips offered %d, taken %d' % (
        world.get('offered', 0), world.get('followed', 0), world.get('modals', 0), (world.get('trips') or {}).get('asked', 0),
        (world.get('trips') or {}).get('taken', 0)))
    never = sorted(n for n in alln if n not in talked)
    if never:
        out.append('  NPCs no bot talked to: ' + ', '.join(never[:25]) + (' and %d more' % (len(never) - 25) if len(never) > 25 else ''))
    qs = world.get('quests') or {}
    for k in [k for k in ORDER if k in qs] + sorted(k for k in qs if k not in ORDER):
        q = qs[k]
        aside = q.get('aside') or {}
        out.append('  %s: started %d, steps done %d, turned in %d%s' % (
            QUESTS[k][0] if k in QUESTS else k, q.get('started', 0), q.get('steps', 0), q.get('turned', 0),
            ('; put aside: ' + ', '.join('%s %d' % (w, aside[w]) for w in sorted(aside, key=lambda w: (-aside[w], w))[:6])) if aside else ''))
    rw = world.get('rewards') or {}
    out.append('  rewards seen: %d steps paid, %d gold, %d experience; kill steps done in a party %d' % (
        rw.get('n', 0), rw.get('gold', 0), rw.get('exp', 0), world.get('together', 0)))
    fs = world.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        pos = first.get('pos')
        out.append('%5dx %s; first: %s at %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', ','.join(str(v) for v in pos) if pos else '?',
                                                     first.get('detail') or ''))
        for e in (f.get('examples') or [])[:EXAMPLES]:
            out.append('        also: %s' % (e.get('detail') or ''))
    return out
