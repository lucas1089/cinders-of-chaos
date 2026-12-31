#!/usr/bin/env python3
"""Tester bots, pure parts (server/tools/testers.py; server/README.md "Tester bots"; tests: testers_test.py).

No I/O here: the behaviour scheduler, the anomaly rules of what a bot sees, the classification of the server's text
messages, the server log parsing (the same grouping as chaos-ctl.sh errors) and the report.
"""
import json
import math
import random
import re
import struct

TESTER_STORAGE = 7102900          # Chaos.storage.tester (chaos_constants.lua), src-patch 0059 CHAOS_TESTER_STORAGE
NAME_RE = re.compile(r'^Tester [A-Z][a-z][a-z]$')
ACCOUNT_RE = re.compile(r'^tstbot[0-9a-f]{10}$')
MAX_BOTS = 150
DEFAULT_BOTS = 100
DEFAULT_MINUTES = 60
HELPER_MARK = '[tester-helper]'
ANOMALY_MARK = '[tester-anomaly]'
EVENT_MARK = '[tester-event]'

# ------------------------------------------------------------------------------------------------ behaviours
# what a bot does next: weight (how often it is picked when its cooldown is over) and cooldown in seconds
BEHAVIOURS = {
    'hunt':     (40, 0),     # stay: fight the helper's target, cast the rotation (the default)
    'wander':   (12, 0),     # a few random steps
    'town':     (4, 240),    # back to the temple (helper teleport), walk a bit, then back to the hunt
    'depot':    (4, 300),    # to a depot locker, open it, back
    'shop':     (5, 300),    # to an NPC: hi, trade, buy potions, sell, bye
    'party':    (5, 120),    # invite / join / leave
    'pm':       (6, 60),     # a private message to another tester
    'opcodes':  (10, 20),    # a client module request (a scenario step, --opcodes)
    'loot':     (8, 30),     # loot filter take, open the backpack
    'relog':    (2, 600),    # log out and in again
    'keep':     (6, 150),    # the bag the way a player keeps it: wear a better piece, sell at the Loot Buyer, drop junk (O584)
    'explore':  (10, 45),    # O803: walk to a place no bot reached yet, note what is wrong on the way (tester_explore.py)
    'rest':     (0, 0),      # O803: after a flee or a death, a slow walk in the protection zone until the health is back (picked by need only)
    'back':     (0, 0),      # O803: the walk back to a hunt by the hall (picked by need only)
    'market':   (0, 240),    # O805: the market at the depot: list, browse, buy, cancel (picked by need only, walking runs; tester_trade.py)
    'trade':    (0, 60),     # O805: a trade with another tester near, its chat and the trade window (picked by need only, walking runs)
    'bank':     (0, 180),    # O807: the banker on foot, one move proved by the gold (picked by need only: tester_home.needs)
    'house':    (0, 60),     # O807: a house of its own, used a while and left (picked by need only)
}


def pick(weights, rng, ready):
    """a weighted choice among the behaviours whose cooldown is over (ready: set of names); None if none is"""
    items = [(k, w) for k, w in sorted(weights.items()) if k in ready and w > 0]
    total = sum(w for _, w in items)
    if total <= 0:
        return None
    r = rng.random() * total
    for k, w in items:
        r -= w
        if r < 0:
            return k
    return items[-1][0]


class Scheduler:
    """per bot: which behaviour next, honouring each behaviour's cooldown"""

    def __init__(self, seed, behaviours=None):
        self.rng = random.Random(seed)
        self.table = dict(behaviours or BEHAVIOURS)
        self.ready_at = {k: 0.0 for k in self.table}

    def ready(self, now):
        return {k for k, t in self.ready_at.items() if t <= now}

    def next(self, now):
        name = pick({k: w for k, (w, _) in self.table.items()}, self.rng, self.ready(now))
        if name:
            self.ready_at[name] = now + self.table[name][1]
        return name


# ------------------------------------------------------------------------------------------------ text messages
FAILURES = [
    ('not possible', re.compile(r'Sorry, not possible\.')),
    ('no way', re.compile(r'There is no way\.')),
    ('exhausted', re.compile(r'You are exhausted\.')),
    ('no mana', re.compile(r'You do not have enough mana\.')),
    ('no soul', re.compile(r'You do not have enough soul\.')),
    ('need weapon', re.compile(r'You need to equip a weapon|You need a weapon', re.I)),
    ('no target', re.compile(r'You can only use (this rune|it) on creatures\.|A target is required', re.I)),
    ('too far', re.compile(r'Destination is out of range\.|Too far away\.', re.I)),
    ('not enough room', re.compile(r'There is not enough room\.|You cannot put more objects in this container\.')),
    ('no capacity', re.compile(r'This object is too heavy for you to carry\.')),
    ('first go downstairs', re.compile(r'First go (down|up)stairs\.')),
    ('not learned', re.compile(r'You need to learn this spell first\.')),
    ('level too low', re.compile(r'You do not have enough level\.')),
    ('wrong vocation', re.compile(r'Your vocation cannot use this spell\.')),
    ('not enough money', re.compile(r'You do not have enough money|not enough gold', re.I)),
    ('cannot use object', re.compile(r'You cannot use this object\.')),
    ('no chi', re.compile(r'You have no chi\.')),   # F2: a Monk finisher (Kindled Breath) at 0 chi (monk_chi_core.lua)
]
# expected in normal play: counted, not reported as bugs
EXPECTED = {'exhausted', 'no mana', 'no soul', 'no chi', 'no target', 'too far', 'first go downstairs', 'level too low',
            'not enough money', 'shop: Loot Buyer buys nothing the tester carries',
            'not possible (a blind step into an obstacle)', 'not enough room'}
LUA_ERROR = re.compile(r'Lua Script Error|stack traceback|attempt to (index|call|compare|perform|concatenate)'
                       r'|bad argument #\d|\.lua:\d+:', re.I)
XP_RE = re.compile(r'You gained (-?\d+) experience points?\.')
LOOT_RE = re.compile(r'^Loot of (?:an? )?([^:]+): (.*)$')
GOLD_RE = re.compile(r'(\d+) (gold|platinum|crystal) coins?')
SOLD_RE = re.compile(r'^Sold (?:(\d+)x )?(.+) for ([\d,]+) gold\.$')  # loot_buyer.lua onSell: "Sold 3x item for 120 gold."
ADVANCE_RE = re.compile(r'You advanced from Level (\d+) to Level (\d+)\.')
DEATH_RE = re.compile(r'You are dead\.')
HELPER_RE = re.compile(r'^\[tester-helper\] ([a-z]+) (\{.*\})$')
HELPER_HEAD = re.compile(r'^\[tester-helper\] [a-z]+ \{')
# O821: the server splits a text message over 8000 bytes (data/scripts/chaos/textsplit_core.lua K.max) into pieces that
# join to the text again; a helper answer that long comes in pieces, the first one of nearly that size
SPLIT_PIECE = 7000
HELPER_JOIN_MAX = 262144


def _helper_whole(text):
    m = HELPER_RE.match(text)
    if not m:
        return False
    try:
        json.loads(m.group(2))
        return True
    except ValueError:
        return False


def helper_join(buf, text):
    """O821: joins a long helper answer the server sent in pieces (textsplit.lua). -> (the buffer to keep, the text to handle now
    or None). A helper line that does not parse and is about a piece long starts a buffer; the next texts join it until the JSON
    parses (or the buffer grows past HELPER_JOIN_MAX: dropped). Every other text passes as it is"""
    if buf is not None:
        buf += text
        if _helper_whole(buf):
            return None, buf
        return (buf if len(buf) <= HELPER_JOIN_MAX else None), None
    if len(text) >= SPLIT_PIECE and HELPER_HEAD.match(text) and not _helper_whole(text):
        return text, None
    return None, text


TEXT_RE = re.compile(rb'[\x20-\x7e\xa0-\xff\n]+')


def strings_of(plain, minimum=6):
    """the protocol strings (u16 length, then that many printable bytes) of a decrypted server message; bytes -> [str].
    The length must match exactly, so a length byte that happens to be printable never sticks to the text"""
    out, i, n = [], 0, len(plain)
    while i + 2 + minimum <= n:
        size = plain[i] | plain[i + 1] << 8
        if minimum <= size <= n - i - 2 and TEXT_RE.fullmatch(plain, i + 2, i + 2 + size):
            out.append(plain[i + 2:i + 2 + size].decode('latin-1'))
            i += 2 + size
        else:
            i += 1
    return out


def classify(text):
    """one text the server sent -> (kind, detail):
    ('helper', (kind, data)), ('lua_error', text), ('failure', key), ('xp', n), ('loot', (monster, gold)),
    ('advance', (old, new)), ('death', None) or (None, None)"""
    m = HELPER_RE.match(text)
    if m:
        try:
            return 'helper', (m.group(1), json.loads(m.group(2)))
        except ValueError:
            return 'helper', (m.group(1), {})
    if LUA_ERROR.search(text):
        return 'lua_error', text
    for key, rx in FAILURES:
        if rx.search(text):
            return 'failure', key
    m = XP_RE.search(text)
    if m:
        return 'xp', int(m.group(1))
    m = LOOT_RE.match(text)
    if m:
        gold = 0
        for n, kind in GOLD_RE.findall(m.group(2)):
            gold += int(n) * {'gold': 1, 'platinum': 100, 'crystal': 10000}[kind]
        return 'loot', (m.group(1), gold)
    m = SOLD_RE.match(text)
    if m:
        return 'sold', (int(m.group(1) or 1), int(m.group(3).replace(',', '')))
    m = ADVANCE_RE.search(text)
    if m:
        return 'advance', (int(m.group(1)), int(m.group(2)))
    if DEATH_RE.search(text):
        return 'death', None
    return None, None


# ------------------------------------------------------------------------------------------------ anomaly rules
LIMITS = {
    'xp_per_level': 2000000,      # one gain larger than this x level
    'gold_per_level': 50000,      # gold in one corpse larger than this x level (+ 100000)
    'gold_base': 100000,
}


def xp_anomaly(level, gained):
    if gained < 0:
        return 'negative experience gain'
    if gained > LIMITS['xp_per_level'] * max(1, level):
        return 'absurd experience gain'
    return None


def gold_anomaly(level, gold):
    if gold < 0:
        return 'negative gold'
    if gold > LIMITS['gold_base'] + LIMITS['gold_per_level'] * max(1, level):
        return 'absurd gold in one corpse'
    return None


FRESH = 0.5  # seconds: the health the bot saw must be this young for "one hit from full health"


def health_anomaly(before_pct, after_pct, died, age=None, seen=True):
    """a bot at full health dead (or at 0 %) at the next health update: one hit from full. Only on health the bot really
    saw (seen: an update of its own creature arrived) and saw just before (age: seconds since it; None = unknown = no):
    the first live run (2026-10-27) filed 500 of these for bots that died one second after logging in, whose "100" was
    the value they start with. The exact rule is the helper's (tester_helper_core.lua hitAnomaly: health, maximum and
    damage of one hit on the server)."""
    if not seen or age is None or age > FRESH:
        return None
    if before_pct >= 100 and (died or after_pct <= 0):
        return 'death within one hit from full health'
    return None


# ------------------------------------------------------------------------------------------------ where a bot hunts
# Since 2026-10-27 the map marks print the HUNTING level (gen_poi.py: pool level x pace_config.lua baseLevelMult, which is 1 since
# 2026-10-28, O285: the pool level), so a
# band is compared with the character level as it is; only pool levels (bounty_pool.lua) still need baseLevelMult.
DEATH_REST = 20.0     # seconds in the temple after the first death in a row, doubled for each one that follows
DEATH_REST_MAX = 300.0
DEATH_WINDOW = 300.0  # deaths this close together are "in a row"


def safe_hunts(hunts, level):
    """the hunts a tester of this level may be placed in: [(low, high, x, y, z)] of the map marks (loadtest.hunt_marks;
    their band is in hunting levels since 2026-10-27, before that in pool levels; baseLevelMult is 1 since 2026-10-28, O285, so both scales are the same) whose whole
    band is at or under the level. The first live run put level 30-45 testers into bands such as 20-30 or 20-90 (read as
    pool levels: hunting level 40 to 180): 2998 deaths in 20 minutes, killers with a pool level of 20 to 284. Of those the ones with the highest top (at least 0.8 x the highest),
    else, when no band is that low, the lowest ones."""
    fit = [h for h in hunts if h[1] <= level]
    if fit:
        top = max(h[1] for h in fit)
        return [h for h in fit if h[1] >= top * 0.8]
    low = min(h[1] for h in hunts)
    return [h for h in hunts if h[1] == low]


HIT_RE = re.compile(r'You lose (\d+) (?:hitpoints|health|mana)\b.*?\bdue to an attack by ([^.]+?)\.?\s*$', re.I)
DEATH_WORDS = re.compile(r'(you are dead|killed by|you died|you lose \d+ hit|due to an attack|burn|poison|drown|electrif|freez|curse|bleed)', re.I)


def death_facts(recent, last_move=None, now=0.0):
    """O689: what the server said before a bot died, as one short text for its DEATH line: the attackers named by the last damage lines ("You lose 812
    hitpoints due to an attack by a Dragon.": name, damage taken over the last 12 hits), the last other lines about damage or death, and the last helper move
    ((kind, monotonic time): 'hunt' or 'town') with its age. '' when there is nothing to say. `recent` is the list of the bot's last server texts"""
    hits, others = [], []
    for t in list(recent or [])[-40:]:
        m = HIT_RE.search(str(t))
        if m:
            hits.append((m.group(2).strip(), int(m.group(1))))
        elif DEATH_WORDS.search(str(t)):
            others.append(' '.join(str(t).split())[:70])
    parts = []
    if hits:
        last = hits[-12:]
        total = {}
        for who, n in last:
            total[who] = total.get(who, 0) + n
        top = sorted(total.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        parts.append('killed by %s' % ', '.join('%s %d' % (w[:40], n) for w, n in top) + ' (%d last hit(s))' % len(last))
    if others:
        parts.append('last lines: ' + ' | '.join(others[-2:]))
    if last_move:
        parts.append('last helper move %s %d s before' % (last_move[0], max(0, int(now - last_move[1]))))
    if not hits and not others:
        parts.insert(0, 'no damage line seen')
    return '; '.join(parts)


def death_rest(deaths, now):
    """seconds a tester waits in the temple before it goes back to its hunt, from the times (monotonic) of its deaths so
    far (the last one is now): DEATH_REST, doubled for each death within DEATH_WINDOW before it, at most DEATH_REST_MAX
    (a player walks back from the temple; the first run's testers were teleported to the same pack at once, 17-35 s
    between two deaths)"""
    recent = [t for t in deaths if now - t <= DEATH_WINDOW]
    return min(DEATH_REST_MAX, DEATH_REST * 2 ** max(0, len(recent) - 1))


# ------------------------------------------------------------------------------------------------ the server log
TS_RE = re.compile(r'^\[?\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d[^ ]*\]?[ :-]*')


def own_speech(plain, name, text):
    """O802: True when the decrypted server message holds a creature speech (0xAA: statement id u32, name, level u16, kind u8,
    position, text) of the creature `name` saying `text` (bytes). The bot's own potion sound, not a neighbour's"""
    nm = name.encode('latin-1', 'replace') if isinstance(name, str) else name
    pat = (b'\xaa[\x00-\xff]{4}' + re.escape(struct.pack('<H', len(nm)) + nm) + b'[\x00-\xff]{3,10}'
           + re.escape(struct.pack('<H', len(text)) + text))
    return re.search(pat, plain, re.S) is not None


def is_error(line):
    # whole words: a monster name such as "Terror Bird" in a death line is no error
    return 'Lua Script Error' in line or re.search(r'\berrors?\b|\bexception\b|segfault', line, re.I) is not None


def is_warning(line):
    return re.search(r'\bwarn(ing)?\b', line, re.I) is not None


LUA_JOIN = 5   # lines a Lua Script Error may join before its message is in (O802)
LUA_MSG_RE = re.compile(r'\.lua:\d+:|attempt to ')


def parse_log(lines):
    """the server console lines of the run -> {'errors': {text: count}, 'warnings': {text: count},
    'anomalies': [dict], 'events': [dict], 'first': {text: line number}}. Errors are grouped as chaos-ctl.sh errors does:
    the timestamp stripped, a Lua Script Error joined with its next lines (" | ") up to its message line (O802),
    its stack traceback skipped."""
    out = {'errors': {}, 'warnings': {}, 'anomalies': [], 'events': [], 'first': {}}

    def add(kind, text, n):
        text = TS_RE.sub('', text)
        out[kind][text] = out[kind].get(text, 0) + 1
        out['first'].setdefault(text, n)

    cur, join, cur_n, cur_kind, in_tb = None, 0, 0, 'errors', False
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip('\r\n')
        for mark, key in ((ANOMALY_MARK, 'anomalies'), (EVENT_MARK, 'events')):
            i = line.find(mark)
            if i >= 0:
                try:
                    data = json.loads(line[i + len(mark):].strip())
                    data['line'] = n
                    out[key].append(data)
                except ValueError:
                    pass
        if in_tb:
            # the stack traceback of a Lua error already counted: its frames ("in function 'error'") are no new error
            if line.startswith('stack traceback') or line[:1] in ' \t':
                continue
            in_tb = False
        if join > 0:
            if cur_kind == 'errors' and line.startswith('stack traceback'):
                # O802: the error ends where its traceback starts; the frames are skipped
                add(cur_kind, cur, cur_n)
                cur, join, in_tb = None, 0, True
                continue
            # a Lua error, or a warning with its stack traceback (the guards print one): the next lines join it
            more = line.strip() and (cur_kind == 'errors' and not is_error(line)
                                     or cur_kind == 'warnings' and (line[:1] in ' \t' or line.startswith('stack traceback')))
            if not more:
                add(cur_kind, cur, cur_n)
                cur, join = None, 0
            else:
                cur += ' | ' + line.strip()
                join -= 1
                # O802: a Lua error joins until its message ("file.lua:12: attempt to ...") is in; TFS 1.4 prints the
                # interface, "in a timer event called from:" and "(Unknown scriptfile)" before it
                if join == 0 or cur_kind == 'errors' and LUA_MSG_RE.search(line):
                    add(cur_kind, cur, cur_n)
                    cur, join = None, 0
                    in_tb = cur_kind == 'errors'
                continue
        if 'Lua Script Error' in line:
            cur, join, cur_n, cur_kind = line.rstrip(), LUA_JOIN, n, 'errors'
            continue
        if ANOMALY_MARK in line or EVENT_MARK in line:
            continue  # the bots' own records: reported apart (anomalies, deaths)
        if is_error(line):
            add('errors', line, n)
        elif is_warning(line):
            cur, join, cur_n, cur_kind = line, 3, n, 'warnings'
    if cur is not None:
        add(cur_kind, cur, cur_n)
    return out


# ------------------------------------------------------------------------------------------------ outcomes that mean something
HUNT_WINDOW = 90.0   # seconds a bot may hunt without one experience message before "hunt" counts as failed
FLEE_LOOK = 5.0      # seconds after the flee at which its result is judged


def hunt_outcome(now, hunt_since, last_progress, window=HUNT_WINDOW):
    """what one pick of "hunt" proved (O584: it always said ok): 'ok' when the bot gained experience or took a loot message
    within the window, 'failed' when it stood at its hunt that long and gained nothing, 'expected' (not judged) while it has
    not been at the hunt for a window yet (just logged in, in the temple, back from a flee)"""
    if hunt_since is None or now - hunt_since < window:
        return 'expected'
    if last_progress is not None and now - last_progress <= window and last_progress >= hunt_since:
        return 'ok'
    return 'failed'


# ------------------------------------------------------------------------------------------------ playing carefully (O800)
# Live run 2026-11-29: about 21 deaths per bot per hour, a median of 18 hits and 92 % of the health in the last 5 s, 127 deaths
# within 5 s of a flee (the flee went at 20 % and only with the heal and the potion both on cooldown: at that pace one second),
# 11 within 5 s of a login (a relog out of a fight: the engine keeps the character in the game while it is in a fight). A
# careful player heals earlier, leaves while he still can, waits for his health before he goes back, and after two deaths
# or flees in a row hunts somewhere easier.
HEAL_AT = (70, 50)        # health percent under which the heal spell / a potion goes (was 60 / 40)
# O802: FLEE_AT 25 -> 40. The 4 h run of 2026-11-29 still lost 479 bots within 5 s of a flee: a death took a median 17 hits and
# 103 % of the max health in its last 5 s (about 21 % a second, the biggest hit 14 %), and the helper's town teleport answered
# 44854 times under 1 s, 10016 in 1-2 s, 2297 in 2-4 s (96 % within 2 s). At 25 % the bot has 1.2 s; at 40 % it has 1.9 s,
# enough for the answers within 2 s, and one biggest hit after a second of that pace (21 + 14) still leaves it alive. The heal
# (70) and the potion (50) still go first
FLEE_AT = 40              # under it the bot leaves for the temple whatever is ready (was 20 and only with both on cooldown, O800 25)
FLEE_FALL = 0.25          # O802: a flee fails on a fall of more than this share of the max health after it (a burn or poison ticking on
                          # in the temple is no failure)
FLEE_LAST = 20            # a bot a check holds (no free play) keeps the old rule: under it with the heal and the potion both on cooldown
FLEE_SOFT = 50           # under it the bot leaves when the health falls faster than it can last the next window
FLEE_RATE_WINDOW = 3.0    # seconds of health history the fall is measured over
BACK_HEALTH = 80          # percent of health before the bot goes back to the hunt after a flee or a death
BACK_WAIT_MAX = 120.0     # ... or this many seconds in the temple at most (regeneration is slow at a low level)
STEP_DOWN_WINDOW = 600.0  # two deaths or flees within this send the bot to an easier hunt (`!tester hunt easier`)
STEP_DOWN_COUNT = 2
RELOG_TOWN_WAIT = 2.0     # seconds in the temple before a relog's logout (a protection zone logs out in a fight too)


def health_push(history, now, health, keep=FLEE_RATE_WINDOW * 3):
    """one more (time, health percent) in the bot's history; the old ones go"""
    history.append((now, health))
    while history and now - history[0][0] > keep:
        history.pop(0)
    return history


def flee_due(health, history, now, window=FLEE_RATE_WINDOW):
    """O800: why the bot should leave the hunt now, or None. 'low': at or under FLEE_AT. 'falling': at or under FLEE_SOFT and
    the health lost in the last `window` seconds is at least what is left (another such window kills it)"""
    if health <= FLEE_AT:
        return 'low'
    if health <= FLEE_SOFT:
        recent = [h for t, h in (history or []) if now - t <= window]
        if recent and max(recent) - health >= health:
            return 'falling'
    return None


def back_due(now, back_at, health, since, mana_pct=None):
    """O800: True when the bot goes back to its hunt: the rest is over and the health is BACK_HEALTH or more, or the bot waited
    BACK_WAIT_MAX since the flee or the death (`since`). O983: a bot whose mana shield holds its pool (`mana_pct` given: the
    mana percent of a shield class) also waits for BACK_MANA of its mana: live run 7 sent a Mystic back at 80 % health and a
    third of its mana, nine flees in a row"""
    if back_at is None or now < back_at:
        return False
    if since is None or now - since >= BACK_WAIT_MAX:
        return True
    return health >= BACK_HEALTH and (mana_pct is None or mana_pct >= BACK_MANA)


# ------------------------------------------------------------------------------------------------ the mana shield (O983)
# Live run 7 (2026-12-11): a level 984 Mystic died 11 times in 30 min, 3 in the Wandering Paths check and 8 in plain hunts of
# level 700-780, by packs (a median of 24 hits and 162 % of its 8,092 health in the last 5 s). The survival model counts the
# Mystic, Ranger and Necromancer lines with Ward of the Mind up (survival_balance_config.lua manaShield: the mana adds to the
# pool, about 52,000 at 984 against 7,900 health alone, and the mana potion is its potion); the bot cast it only in the
# pinnacle fight. Without it the Mystic's sustain in the hunt of its level is 0.91 (dies in 18 s), with it 1.80 (never).
SHIELD_WORDS = 'tor ael'   # Ward of the Mind (spell 44, the stock CONDITION_MANASHIELD of 200 s; manashield_config.lua)
SHIELD_EVERY = 30.0        # seconds between two casts: the condition lasts 200 s, a cast refreshes it, so a missed or refused cast is
                           # made good within this (the bot does not read the icon packet); it costs the spell's mana and the support group
SHIELD_MANA_POTION_AT = 75 # percent mana under which a shield bot drinks a mana potion (the mana is its pool; the model's potion)
BACK_MANA = 70             # percent mana a shield bot waits for before it goes back after a flee or a death (BACK_WAIT_MAX still ends it)
FLEE_MANA = 15             # percent mana at or under which a shield bot in a fight leaves: the shield has nothing left to take


def shield_spell(spells):
    """the mana shield of the class among its spells (loadtest.parse_spells rows the class may cast at its level), or None: Ward of the
    Mind by its words, not one a quest teaches"""
    return next((s for s in spells or [] if s.get('words') == SHIELD_WORDS and not s.get('needlearn')), None)


def shield_due(spell, ready, now, mana=None):
    """True when the bot casts its mana shield this beat: it has one, its own and its group's cooldowns are over, the refresh time
    (`ready['shield']`) is reached, and the mana pays it when the mana is known"""
    if not spell:
        return False
    if ready.get('shield', 0) > now or ready.get(spell['words'], 0) > now or ready.get(spell.get('group') or 'support', 0) > now:
        return False
    return mana is None or int(spell.get('mana') or 0) <= mana


def shield_flee_due(shield, mana, mana_max, fight=True):
    """O983: 'mana' when a shield bot's mana is at or under FLEE_MANA percent (its health percent hides the fall: the mana takes
    the hits first), else None. O1009: only in a fight (`fight`, TC.in_fight): in the temple or on a quiet road the low mana is
    regenerated or topped up, not fled from"""
    if not shield or mana is None or not mana_max or not fight:
        return None
    return 'mana' if mana * 100 <= FLEE_MANA * mana_max else None


# ------------------------------------------------------------------------------------------------ mana by class role (O1009)
# Live campaign world walks of 2026-12-13 (reports ltww3 / ltww4, 3 h, 4 bots of level 600): 444 flees, 291 of them at 97-100 %
# health "(mana)". The Illusionist fled 245 times, from 14:10:56 on every 30 s from the temple itself at 11-19 % mana with no
# potion left (its last mana potion 14:10:37): the check's hold (`stay`) skips the rest's back_at, so the shield rule fled again
# each time ready['flee'] ran out, and the mana (about 0.3 % a second of regeneration) never came back. The Deadeye drank 1364
# mana potions, 14 in a row in the temple after one flee (25 -> 71 %). A person flees on health; on mana only when the class needs
# it to live or to heal in the fight it is in, and otherwise drinks a potion or regenerates. The roles follow docs/CLASSES.md: the
# three mana shield lines (Ward of the Mind) and the casters hold their pool or their heals in mana, the Thief and Monk lines
# spend a little, the Warrior and Templar lines barely any.
MANA_ROLE = {
    'Mystic': 'caster', 'Elementalist': 'caster', 'Illusionist': 'caster',
    'Ranger': 'caster', 'Deadeye': 'caster', 'Beastmaster': 'caster',
    'Necromancer': 'caster', 'Lich': 'caster', 'Bone Lord': 'caster',
    'Thief': 'hybrid', 'Ninja': 'hybrid', 'Samurai': 'hybrid',
    'Monk': 'hybrid', 'Shadowfist': 'hybrid', 'Iron Sage': 'hybrid',
    'Warrior': 'melee', 'Juggernaut': 'melee', 'Berserker': 'melee',
    'Templar': 'melee', 'Inquisitor': 'melee', 'Sentinel': 'melee',
}
# flee: percent mana at or under which the role may leave a fight on its mana (None: never on mana); flee_health: a caster leaves
# on its mana only with the health falling or at or under this; potion_fight / potion_calm: percent mana under which it drinks a
# mana potion in a fight / out of one (0: never out of a fight, the regeneration does it)
MANA_RULES = {
    'shield': {'flee': FLEE_MANA, 'flee_health': 60, 'potion_fight': SHIELD_MANA_POTION_AT, 'potion_calm': 50},   # O1010: 60, was 100
    'caster': {'flee': 10, 'flee_health': 60, 'potion_fight': 40, 'potion_calm': 30},
    'hybrid': {'flee': None, 'flee_health': 0, 'potion_fight': 30, 'potion_calm': 15},
    'melee':  {'flee': None, 'flee_health': 0, 'potion_fight': 20, 'potion_calm': 0},
}
FIGHT_WINDOW = 6.0   # seconds since the last damage line ("You lose N ... due to an attack by") or health fall that count as a fight
FIGHT_FALL = 3       # health percent points lost within FIGHT_WINDOW that count as a fight (a burn or a field names no attacker)


def mana_role(cls, shield=False):
    """O1009: 'shield' for a bot that keeps a mana shield (its mana is its pool), else the class's role of MANA_ROLE ('caster' for a
    class not in it: the careful default)"""
    if shield:
        return 'shield'
    return MANA_ROLE.get(cls, 'caster')


def health_falling(history, now, window=FIGHT_WINDOW, fall=FIGHT_FALL):
    """O1009: True when the health percent fell by `fall` points or more within the last `window` seconds"""
    recent = [h for t, h in (history or []) if now - t <= window]
    return bool(recent) and max(recent) - recent[-1] >= fall


def in_fight(now, hit_at, history, window=FIGHT_WINDOW):
    """O1009: True when the bot took a hit within `window` seconds (hit_at: the monotonic time of the last damage line) or its
    health is falling"""
    return (hit_at is not None and now - hit_at <= window) or health_falling(history, now, window)


def mana_flee_due(role, health, mana, mana_max, fight, falling, mana_fast=False):
    """O1009: 'mana' when the bot should leave on its mana: the role flees on mana at all, the mana is at or under its mark, it is in
    a fight, and (a caster) the health is falling or at or under flee_health. Never on mana outside a fight, never for the melee or
    hybrid roles. O1010: a shield bot only when both pools are low (the health at or under its flee_health, 60) or the shield is
    emptied faster than it lasts (`mana_fast`, TC.mana_falling_fast: the O983 burst, 72 % to 2 % in 13 s); at full health with the
    mana sinking slowly it stays: the shield runs dry, the health takes the hits and its potions and heals hold it"""
    rule = MANA_RULES.get(role) or MANA_RULES['caster']
    if rule['flee'] is None or mana is None or not mana_max or not fight:
        return None
    if mana * 100 > rule['flee'] * mana_max:
        return None
    low = health is not None and health <= rule['flee_health']
    if role == 'shield':
        return 'mana' if (mana_fast or low) else None
    if falling or low:
        return 'mana'
    return None


# ------------------------------------------------------------------------------------------------ the shield's economy (O1010)
# Live campaign world walk 49163868206 (2026-12-13, ltww6, 5 h, 4 bots of level 600): 418 flees, 353 of them "at 100 % health (mana,
# 10-14 % mana)" (Illusionist 219, Deadeye 72, Mystic 62). The shield bots held stock mana potions only (100 of 7620 at the login,
# 75-125 + 3 % of the pool, about 850 mana of an Illusionist's 25,000), drank them about once a second against about 800 damage a
# second that the shield took on the campaign's roads and ran out: the Illusionist at 21:28:25 (222 potions in 9 min), the Mystic at
# 22:21:56, the Deadeye at 23:35:46. The restock after a flee (`!tester bag`) said "topped" 166 times but put nothing in: the backpack
# was full of loot (319 "not enough room" for the Illusionist from 21:29). With no potion and about 0.3 % a second of regeneration
# the cycle was rest 40 s to about 25 %, walk on, hit down to 13 %, flee: every 36-50 s for hours. The survival model plans the
# Everfull potion of tier 4 (575-775 + 12 % of the pool, never empties), which the helper now gives a tester of its level at the
# login; and a shield bot with no mana potion lets the shield lapse under SHIELD_DROP so the mana regenerates for its heals and the
# health takes the hits (no spell cancels Ward of the Mind: it is not cast again)
SHIELD_DROP = 30       # percent mana under which a shield bot with no mana potion stops casting its shield
MANA_FAST_WINDOW = FIGHT_WINDOW   # seconds over which the mana fall is measured
HIT_WINDOW = 10.0      # seconds of damage lines a flee line sums up


def mana_push(history, now, mana, mana_max, keep=FIGHT_WINDOW * 3):
    """O1010: one more (time, mana percent) in the bot's mana history; the old ones go; an unknown mana adds nothing"""
    history = history if history is not None else []
    if mana is not None and mana_max:
        history.append((now, 100.0 * mana / mana_max))
    while history and now - history[0][0] > keep:
        history.pop(0)
    return history


def mana_falling_fast(history, now, window=MANA_FAST_WINDOW):
    """O1010: True when the mana lost within `window` seconds is at least what is left (another such window empties the shield), as
    TC.flee_due's 'falling' rule for the health"""
    recent = [p for t, p in (history or []) if now - t <= window]
    if not recent:
        return False
    lost = max(recent) - recent[-1]
    return lost > 0 and lost >= recent[-1]


# ------------------------------------------------------------------------------------------------ the retreat on foot (O1047)
# Live runs 49618537217 and 49879654932: the level 35 Mystic of the campaign walk on foot died at the end of Campos de Varn to a
# Mechanical Fighter and a Furious Troll. Each hit took 25-30 % of the shield's mana, the stock mana potion gave back about 10 %,
# and the walk on foot has no test retreat: the bot stood in the pack drinking until it died (69 % to 39 % in 1 s, then 0 % in
# 20 s). A person steps back the way they came and comes again with the mana up. FLEE_MANA (15 %) is too late for that.
FOOT_RETREAT_MANA = 40          # percent mana at or under which a shield bot whose mana fell fast steps back
FOOT_RETREAT_MANA_LOW = 20      # percent mana at or under which a shield bot steps back even without a fast drop
FOOT_RETREAT_DROP = 25          # percent points of mana lost within FIGHT_WINDOW that count as a fast fall
FOOT_RETREAT_HEALTH = 50        # percent health at or under which a bot whose health falls steps back
FOOT_RETREAT_STEPS = 12         # steps of the bot's own trail it walks back at most
FOOT_RETREAT_REST = 60.0        # seconds it rests at most before it walks the steps again
FOOT_RETREAT_MAX = 2            # retreats within FOOT_RETREAT_SPAN seconds; more: it stands and fights (unless emergency)
FOOT_RETREAT_SPAN = 90.0
FOOT_RETREAT_FAIL_COOLDOWN = 8.0  # seconds before retrying after a blocked retreat (0 steps moved)
FOOT_BACK_HEALTH = 80           # percent health a bot that stepped back on its health waits for


def foot_retreat_due(role, health, mana, mana_max, mana_hist, health_hist, now, window=FIGHT_WINDOW, fight=None):
    """O1047: 'health' when the health is at or under FOOT_RETREAT_HEALTH and falling (or at or under FLEE_AT in a fight);
    'mana' when a shield bot's mana is at or under FOOT_RETREAT_MANA and fell FOOT_RETREAT_DROP points or more within `window`,
    or at or under FOOT_RETREAT_MANA_LOW (unless known to be out of combat with steady mana), or a caster's mana is at or under
    20 % with the health falling; else None"""
    falling = health_falling(health_hist, now, window)
    if health is not None and ((health <= FOOT_RETREAT_HEALTH and falling) or (health <= FLEE_AT and fight is not False)):
        return 'health'
    if mana is None or not mana_max:
        return None
    pct = 100.0 * mana / mana_max
    if role == 'shield':
        recent = [p for t, p in (mana_hist or []) if now - t <= window]
        if pct <= FOOT_RETREAT_MANA and recent and max(recent) - pct >= FOOT_RETREAT_DROP:
            return 'mana'
        mana_drop = bool(recent) and max(recent) > pct
        if pct <= FOOT_RETREAT_MANA_LOW and (fight is not False or mana_drop):
            return 'mana'
    elif role == 'caster' and pct <= 20 and falling:
        return 'mana'
    return None


def foot_retreat_emergency(role, health, mana, mana_max):
    """Emergency escape when FOOT_RETREAT_MAX is exhausted on a foot_campaign (where `!tester town` is disabled): critical
    health (<= FLEE_AT) or critical shield mana (<= FLEE_MANA, or caster <= 10 % with health <= 60)."""
    if health is not None and health <= FLEE_AT:
        return True
    if mana is None or not mana_max:
        return False
    pct = 100.0 * mana / mana_max
    if role == 'shield':
        return pct <= FLEE_MANA
    if role == 'caster':
        return pct <= 10 and health is not None and health <= 60
    return False


def foot_rested(why, health, mana, mana_max, role=None):
    """O1047: True when a bot that stepped back on `why` may walk on: a 'mana' retreat at BACK_MANA percent mana, a 'health' one at
    FOOT_BACK_HEALTH percent health (unknown: True)"""
    if why == 'pack' and role == 'melee':
        why = 'health'   # O1266: its mana takes no hit; a Warrior at 24 % mana rested 60 s after every retreat and never was "rested"
    if why == 'pack':   # the campaign's step back before it is surrounded (story_retreat_due): both pools
        return foot_rested('mana', health, mana, mana_max) and foot_rested('health', health, mana, mana_max)
    if why == 'mana':
        return mana is None or not mana_max or mana * 100 >= BACK_MANA * mana_max
    return health is None or health >= FOOT_BACK_HEALTH


# The campaign's story bot (testers.py --worldwalk --only story) steps back before it is surrounded. Matrix 51116573334: the marks above
# fired at a median of 32 to 38 % mana by act, with the pack already round the bot.
STORY_NEAR = 2            # tiles from the bot that count as beside it
STORY_PACK = 3            # monsters beside it at which it steps back with its pool at or under STORY_PACK_POOL percent
STORY_PACK_POOL = 70      # ... the mana of a shield bot, the health of any other
STORY_PACK_BIG = 5        # monsters beside it at which it steps back at any pool
# O1190: 38 of the 51 Act I deaths of ten matrices had five or more monsters aiming at the bot and fewer than five beside it: Chitterkins
# hit from afar, and a rule that counted only the tiles beside the bot saw no pack. What aims at it counts now, wherever it stands.
STORY_SWARM = 8           # monsters aiming at it at which it steps back at any pool
STORY_HOLDS = 3           # fights in a row it stands for with STORY_PACK or more on it and none fewer than before; then it walks on (STORY_TOW)
STORY_POOL = 55           # percent of the pool at which it steps back with STORY_FEW or more on it
STORY_FEW = 2             # monsters on it at which it pulls no more
STORY_SKIRMISH = 45       # seconds it fights on where it stands while STORY_FEW or more are on it
STORY_TOW = 6             # steps it walks on after such a fight with STORY_FEW or more still behind it, then it fights again
STORY_KITE_GAP = 1.5      # seconds between two steps off a monster at its side
STORY_KITE_STEPS = 8      # ... at most in a row, then it stands and casts for STORY_KITE_REST
STORY_KITE_REST = 20.0    # seconds without such a step after which the count begins anew
STORY_KITE_LEASH = 8      # tiles from where the fight began that no such step leads past, however long it lasts (review of #870: the
#                           count alone let a boss that follows push the bot 43 tiles away in 180 s)


POTION_EVERY = 1.1        # seconds between two potions (keep_alive): the health and the mana potion share the wait
POTION_HEAL = ((200, 1000), (130, 750), (80, 500), (50, 300), (0, 150))   # (level, mean health) of the stock health potions (data/actions/scripts/other/potions.lua)
POTION_MANA = ((130, 500), (80, 200), (50, 150), (0, 100))   # the same of the stock mana potions
LOSS_HEALTH = 50          # percent health under which a story bot may leave by the last-resort flee, and ...
LOSS_LAST = 10.0          # ... the seconds in which its net loss must end it (losing)
DRINK_WAIT = 3.0          # seconds under the potion mark in which a cure it had no time to drink still counts (drink_first)
LOW_WATCH = 30.0          # seconds a stay under FLEE_AT percent is followed (low_push)


def potion_level(info, level):
    """the level of the health potion a bot holds (helper info potions.health_level), its own level when the helper does not say. The level 80
    Mystic of 2026-12-29, 01:03:23, held plain potions (level 0): 172 health each, not the 528 of its level's best"""
    potions = info.get('potions') if isinstance(info, dict) else None
    held = potions.get('health_level') if isinstance(potions, dict) else None
    return held if isinstance(held, int) else level


def potion_size(level, health_max=0):
    """the mean health one stock health potion of the level gives: its roll and 3 % (0.01 more a potion level) of the most health
    (data/scripts/chaos/potions_config.lua amount)"""
    lv, roll = next(t for t in POTION_HEAL if (level or 0) >= t[0])
    return roll + (health_max or 0) * (3 + 0.01 * lv) / 100.0


def potion_heal(level, health_max=0):
    """the most health a second the health potion of the level gives, drunk whenever it is ready"""
    return potion_size(level, health_max) / POTION_EVERY


def hard_hit(taken, health, health_max, level):
    """O1266: True when a class whose health takes the hits loses this fight before its wait is over (STORY_SKIRMISH): the damage a second
    (`taken`) against the health it has left and what it can heal. Half the potions count: the other half is the mana its attacks need. The
    Warrior of the 60 min run of 2026-12-28 had 17 monsters on it, 100 % health and 95 damage a second: every potion went into its health, its
    mana ran out, 21 were on it two minutes on and it died with 170 potions left. A dozen archers that take 1 to 3 a second are no such fight"""
    if not taken or health is None or not health_max:
        return False
    net = taken - potion_heal(level, health_max) / 2
    return net > 0 and health * health_max / 100.0 / net <= STORY_SKIRMISH


def hit_rate(bot, now):
    """the damage a second a bot takes: the higher of the last FLEE_RATE_WINDOW and HIT_WINDOW seconds (a nest that wakes shows in the short one)"""
    return max(fight_rates(bot, now, FLEE_RATE_WINDOW)[0], fight_rates(bot, now)[0])


def still_losing(was, hard, on, taken, level, health_max=0):
    """O1266: hard_hit with a memory, for a melee class: a fight once lost is lost until STORY_PACK or fewer aim at it (`on`, None unknown) or a quarter
    of its potions heals what it takes. The Warrior of 2026-12-29, 00:26:56, rested in a nest of Chitterkins at 145 to 174 damage a second; for a
    moment it was 81, one under the mark, and it walked back among 15 of them"""
    if hard or not was:
        return bool(hard)
    return not ((on is not None and on <= STORY_PACK) or (taken or 0) <= potion_heal(level, health_max) / 4)


def cure_push(cures, now, before, health, health_max, keep=HIT_WINDOW * 3):
    """O1315: one more (time, health points) the bot's health rose by: a potion, a flask or a spell as it landed, not as it was sent"""
    cures = cures if cures is not None else []
    if before is not None and health > before and health_max:
        cures.append((now, (health - before) * health_max / 100.0))
    while cures and now - cures[0][0] > keep:
        cures.pop(0)
    return cures


def pool_push(history, now, health, health_max, mana, keep=HIT_WINDOW * 2):
    """O1315: one more (time, health + mana in points) of a bot; what is not known yet adds nothing"""
    history = history if history is not None else []
    if health is not None and health_max and mana is not None:
        history.append((now, health * health_max / 100.0 + mana))
    while history and now - history[0][0] > keep:
        history.pop(0)
    return history


def net_loss(bot, now):
    """O1315: (damage, cure) a second of the last HIT_WINDOW seconds, both as the bot really had them where it stands now. A bot with a mana shield:
    the damage lines count what the mana took, so its cure is what the two pools together did not lose (the mana of a potion in, that of a spell out)"""
    here = getattr(bot, 'look_from', None) or 0.0
    if getattr(bot, 'shield_on', None) and bot.shield_on():
        seen = [x for x in getattr(bot, 'pool_hist', None) or () if x[0] >= here]
        old = [x for x in seen if now - x[0] >= HIT_WINDOW]
        if len(seen) > 1:
            taken = fight_rates(bot, now)[0]
            return taken, round(taken - ((old[-1] if old else seen[0])[1] - seen[-1][1]) / HIT_WINDOW, 1)
    cured = sum(n for t, n in getattr(bot, 'cures', None) or () if now - t <= HIT_WINDOW and t >= here)
    return fight_rates(bot, now)[0], round(cured / HIT_WINDOW, 1)


def losing(taken, cured, health, health_max, shield=0):
    """O1315: the one rule of the last-resort flee of a fight that is lost, for every class: under LOSS_HEALTH percent, and the mean damage less the
    cure it really gets ends its health within LOSS_LAST seconds. No peak: of 25 alerts of the old rules (doomed, shield lost, overrun) in six rounds
    of 25 minutes with the flee switched off, the 19 that could be judged all lived the next 30 s, and only the peak of 3 s was over their cure. `shield`: the mana that
    still takes the hits before the health does"""
    if health is None or not health_max or health >= LOSS_HEALTH or health <= 0:
        return False
    net = (taken or 0) - (cured or 0)
    return net > 0 and (health * health_max / 100.0 + (shield or 0)) / net <= LOSS_LAST


def drink_first(bot, now, low_since, level):
    """O1315: True when a bot that is `losing` drinks before it leaves: under its potion mark for less than DRINK_WAIT seconds, so the cure it really
    got says nothing yet, its health potion (of `level`) could heal the peak and the mean of the damage, and it outlives two hits as the hardest of the
    last HIT_WINDOW seconds. The Warrior of 2026-12-30, 09:13:17: 80 to 34 % in about a second, 80 potions, 116 a second at the peak against 154"""
    health, top = getattr(bot, 'health', None), getattr(bot, 'health_max', None)
    if low_since is None or now - low_since >= DRINK_WAIT or not health or not top:
        return False
    here = getattr(bot, 'look_from', None) or 0.0
    hardest = max((n for t, n, _ in getattr(bot, 'hits', None) or () if now - t <= HIT_WINDOW and t >= here), default=0)
    return hit_rate(bot, now) <= potion_heal(level, top) and health * top / 100.0 > 2 * hardest


def empty_push(bot, now, on):
    """O1315: a line a second while the shield of a story bot is empty (FLEE_MANA percent mana or less): both pools, how many aim at it, and the potion it
    chose in that second (testers.py drank: `sipped`). The line comes when the second is over. None: nothing to tell"""
    row, line = getattr(bot, 'empty_row', None), None
    if row and now - row[0] < 1.0:
        return None
    if row:
        line = 'empty shield: health %s %% of %s, mana %s of %s, shield %s, %d on it; drank in this second: %s' % (*row[1:], getattr(bot, 'sipped', None) or 'nothing')
    empty = bot.mana_role() == 'shield' and bot.mana is not None and bot.mana_max and bot.mana * 100 <= FLEE_MANA * bot.mana_max
    bot.sipped = None
    bot.empty_row = (now, bot.health, bot.health_max, bot.mana, bot.mana_max, 'off' if not bot.shield_on() else 'let lapse' if getattr(bot, 'shield_lapsed', False) else 'kept',
                     on) if empty else None
    return line


def time_push(bot, now, back, fight, pos):
    """O1315: a line a minute of what a story bot spent its time on: stepping back or resting after that, a fight (a monster aims at it), its way, or
    standing with nothing on it"""
    rec = bot.__dict__.setdefault('time_rec', {'at': now, 'last': now, 'pos': pos, 'moved': now, 'n': {}})
    if pos != rec['pos']:
        rec['pos'], rec['moved'] = pos, now
    kind = 'retreat' if back else 'fight' if fight else 'way' if now - rec['moved'] <= 2.0 else 'wait'
    rec['n'][kind] = rec['n'].get(kind, 0.0) + now - rec['last']
    rec['last'] = now
    if now - rec['at'] < 60.0:
        return None
    n, rec['n'], rec['at'] = rec['n'], {}, now
    return 'time spent: ' + ', '.join('%s %d s' % (k, round(n.get(k, 0))) for k in ('fight', 'way', 'retreat', 'wait'))


STAGE_GAP = 5.0           # O1343: seconds with nothing aiming at the bot and no hit after which a fight is over


def stage_push(rec, now, foes, hits, state, end=None):
    """O1343: the fights of a staged scenario one by one. `foes`: the monsters that aim at the bot, `hits`: its hits (hit_push), `state`: {'pos', 'health' (percent), 'mana' (percent),
    'doses': [health, mana potions left], 'flask': [health, mana drinks of the Everfull]}. `end`: 'died' or 'cut' closes the open one. -> (rec, the row of a fight that ended, or None).
    rec: {'open', 'upto', 'n'}"""
    rec = rec or {'open': None, 'upto': now, 'n': 0}
    new = [(t, n, who) for t, n, who in hits or () if t > rec['upto']]
    if new:
        rec['upto'] = max(t for t, _, _ in new)
    row = rec['open']
    if row is None and (foes or new) and end is None:
        rec['n'] += 1
        row = rec['open'] = {'n': rec['n'], 'at': now, 'last': now, 'from': state.get('pos'), 'most': {}, 'ids': {}, 'taken': {}, 'start': state, 'least': [state.get('health'), state.get('mana')]}
    if row is None:
        return rec, None
    if foes or new:
        row['last'] = now
    now_on = {}
    for f in foes or ():
        name = str(f.get('name') or '?').lower()
        now_on[name] = now_on.get(name, 0) + 1
        if f.get('id') is not None:
            row['ids'].setdefault(name, set()).add(f['id'])
    for name, n in now_on.items():
        row['most'][name] = max(row['most'].get(name, 0), n)
    for _, n, who in new:
        row['taken'][who.lower()] = row['taken'].get(who.lower(), 0) + n
    row['least'] = [b if a is None else a if b is None else min(a, b) for a, b in zip(row['least'], (state.get('health'), state.get('mana')))]
    if end is None and now - row['last'] < STAGE_GAP:
        return rec, None
    rec['open'] = None
    start = row['start']
    used = lambda k: [max(0, a - b) for a, b in zip(state[k], start[k])] if state.get(k) and start.get(k) else None
    drunk = used('flask')
    return rec, {'n': row['n'], 'secs': round(row['last'] - row['at'], 1), 'from': row['from'], 'to': state.get('pos'), 'most': row['most'], 'met': {k: len(v) for k, v in row['ids'].items()},
                 'taken': row['taken'], 'doses': [start.get('doses'), state.get('doses')], 'flask': drunk, 'health': [start.get('health'), row['least'][0], 0 if end == 'died' else state.get('health')],
                 'mana': [start.get('mana'), row['least'][1], state.get('mana')], 'end': end or 'over'}


def stage_line(r):
    """a stage_push row as the log and the report print it"""
    def of(d):
        return ', '.join('%d %s' % (n, k) for k, n in sorted(d.items(), key=lambda x: -x[1])) or 'none'
    pair = lambda p: '%s to %s' % tuple('?' if v is None else '%d health + %d mana' % tuple(v) for v in p)
    pct = lambda p: 'start %s %%, least %s %%, end %s %%' % tuple('?' if v is None else round(v) for v in p)
    at = lambda p: ','.join(str(c) for c in p or ['?'])
    return 'fight %d, %s: %s s, %s to %s; met %s; most on it at once %s; doses %s, Everfull %s; mana %s; health %s; damage taken %d (%s)' % (
        r['n'], r['end'], r['secs'], at(r['from']), at(r['to']), of(r['met']), of(r['most']), pair(r['doses']), '?' if r['flask'] is None else '%d health + %d mana' % tuple(r['flask']),
        pct(r['mana']), pct(r['health']), sum(r['taken'].values()), of(r['taken']))


def low_push(rec, now, health, lost=False, dead=False):
    """O1315: the stays under FLEE_AT percent of a story bot on foot, counted and never acted on (the walking retreat is what that mark is for):
    {'n', 'lived', 'died', 'losing', 'open'}. `lost`: the flee rule said go at some moment of them. -> (rec, the line of a stay that ended, or None)"""
    rec = rec if rec is not None else {'n': 0, 'lived': 0, 'died': 0, 'losing': 0, 'open': None}
    row, line = rec['open'], None
    if row is None and not dead and health is not None and 0 < health < FLEE_AT:
        row = rec['open'] = {'at': now, 'least': health, 'losing': False}
        rec['n'] += 1
    if row is None:
        return rec, None
    if health is not None and not dead:
        row['least'] = min(row['least'], health)
    if lost and not row['losing']:
        row['losing'], rec['losing'] = True, rec['losing'] + 1
    if dead or now - row['at'] >= LOW_WATCH:
        end = 'died' if dead else 'lived'
        rec[end] += 1
        rec['open'] = None
        line = 'under %d %% health: %s %d s on, least %d %%, at %s %%; the flee rule said %s' % (
            FLEE_AT, end, round(now - row['at']), row['least'], 0 if dead else health, 'go' if row['losing'] else 'stay')
    return rec, line


# ------------------------------------------------------------------------------------------------ the potions a melee class needs (O1300)
LEAVE_MINUTES = 2.0       # of drinking at its rate a hunting melee class keeps to break off and reach the way to the shop: two waits of FOOT_RETREAT_REST
DRINK_KEEP = 1800.0       # seconds of potions remembered


def drink_push(times, now):
    """the times of the health potions a bot drank (tally_count), the old ones gone"""
    times = times if times is not None else []
    times.append(now)
    while times and now - times[0] > DRINK_KEEP:
        times.pop(0)
    return times


def drink_rate(times, now, since=None):
    """health potions a minute: the higher of the last minute and the last five; with `since`, of the whole time from then on"""
    times = times or ()
    if since is not None:
        return 60.0 * sum(1 for t in times if t >= since) / max(60.0, now - since)
    return max(sum(1 for t in times if now - t <= w) / (w / 60.0) for w in (60.0, 300.0))


def leave_floor(times, now, least):
    """O1300: the health potions at which a hunting melee class goes for more: LEAVE_MINUTES at its rate over FOOT_POTIONS_LAST, never under `least`. The
    Warrior of 2026-12-29 drank 14 a minute in Campos and 25 at its end, and left at 24 potions: 10 were left 40 s later, still in the pack"""
    return max(least, math.ceil(drink_rate(times, now) * LEAVE_MINUTES) + FOOT_POTIONS_LAST)


def aim_kinds(log):
    """{monster: [looks with it as the target, those with it beside the bot, seconds it was the target]} of a fight log"""
    return {k: list(v) for k, v in ((log or {}).get('kinds') or {}).items()}


def flee_numbers(bot, now, potions):
    """O1266: what a last-resort flee was decided on, for its log line: the peak of FLEE_RATE_WINDOW, the mean of HIT_WINDOW, the cure, the pool"""
    top = getattr(bot, 'health_max', None)
    cure = potion_heal(potion_level((getattr(bot, 'helper', None) or {}).get('info'), getattr(bot, 'level', None) or 0), top or 0)
    taken, cured = net_loss(bot, now)
    return 'mean of %d s %s, cured %s, net %.1f; peak of %d s %s, cure %.1f a second at most; %s most health, %s health potions' % (
        HIT_WINDOW, taken, cured, taken - cured, FLEE_RATE_WINDOW, fight_rates(bot, now, FLEE_RATE_WINDOW)[0], cure, top or '?', '?' if potions is None else potions)


def shield_empty(mana, mana_max, on):
    """O1266: True when a shield bot's mana is at most FLEE_MANA percent with STORY_PACK or more on it: its health takes the hits now"""
    return on >= STORY_PACK and mana is not None and bool(mana_max) and mana * 100 <= FLEE_MANA * mana_max


def mana_potion_size(level, mana_max=0):
    """the mean mana one stock mana potion of the level gives (as potion_size)"""
    lv, roll = next(t for t in POTION_MANA if (level or 0) >= t[0])
    return roll + (mana_max or 0) * (3 + 0.01 * lv) / 100.0


def empty_shield_potion_at(health_max, level, mana_max=None, own_level=None):
    """O1266: percent health under which a bot with an empty shield drinks health: as soon as a whole potion fits. The two potions share one
    wait, and at level 46 one gives 171 health or 122 mana. The Ranger of 2026-12-29, 00:31:38, drank eight for mana at 0 to 11 % while its
    health fell, and one for health, in its last second. O1315: or as soon as the health it lacks is more than a mana potion gives (`mana_max`
    known): the Ranger of 2026-12-30, 08:06:17, drank mana (some 660) four times in a row at 72 % of 4104 health, 1149 short"""
    if not health_max:
        return 0
    size = potion_size(level, health_max)
    return 100 - 100.0 * (min(size, mana_potion_size(own_level or level, mana_max)) if mana_max else size) / health_max


def area_cost(rotation, heal):
    """the mana that pays the cheapest area attack of the rotation and keeps one heal back (campaign_mana); None without such a spell"""
    costs = [int(s.get('mana') or 0) for s in rotation or () if s.get('group') == 'attack' and (s.get('t5') or 0) >= 2]
    return min(costs) + int((heal or {}).get('mana') or 0) if costs else None


def melee_mana_first(health, health_max, taken, mana, cost, on):
    """O1266: True when the next potion of a melee class in a pack is mana: it cannot pay an area attack and its health lasts three potion waits
    at the damage a second it takes. All of 37 potions a minute went into the health of the Warrior above; at 4 to 10 % mana it dealt 5 to 33
    damage a second"""
    if on < STORY_PACK or cost is None or mana is None or mana >= cost or health is None or not health_max:
        return False
    return health * health_max / 100.0 >= 3 * POTION_EVERY * (taken or 0) and health >= HEAL_POTION_AT


def fight_sums(log):
    """the running sums of a fight log (fight_push) that pack_push takes the minute's share of"""
    log = log or {}
    return {'by': {k: list(v) for k, v in (log.get('by') or {}).items()}, 'looks': dict(log.get('looks') or {})}


def minute_text(was, log, peak):
    """O1266: what a story bot dealt in the minute, fighting and stepping back with its rest, its peak of FLEE_RATE_WINDOW, and why it had no target"""
    now, out = fight_sums(log), ''
    if log:
        (hit, secs), (back, rest) = ([b - a for a, b in zip(was['by'].get(k, (0, 0.0)), now['by'].get(k, (0, 0.0)))] for k in ('fight', 'back'))
        out += '; dealt %d in %d s of fight, %d in %d s of retreat' % (hit, round(secs), back, round(rest))
    out += '; peak of %d s: %s damage/s' % (FLEE_RATE_WINDOW, peak)
    looks = {k: n - was['looks'].get(k, 0) for k, n in now['looks'].items()}
    none = {k: n for k, n in sorted(looks.items()) if k.startswith('none') and n}
    if sum(looks.values()):
        out += '; no target in %d of %d looks' % (sum(none.values()), sum(looks.values()))
        if none:
            out += ' (%s)' % ', '.join('%s %d' % (k[6:] or 'no reason seen', n) for k, n in none.items())
    return out


def pack_push(rec, now, on, taken, tally, foes=(), view=None, peak=None, log=None):
    """O1266: the minute record of a story bot's fights: the most monsters on it, the most damage a second and what it cast and drank. -> (the
    record, the line of the minute that ended or None). `foes`: the monsters on it, their tiles are kept at the peak. `view`: the helper's answer, for the share of
    the beats among monsters with the mana shield up and slowed. `peak`: the damage a second of FLEE_RATE_WINDOW, `log`: fight_push (minute_text).
    The run above had no count between two retreats, so the start of its pack is not known"""
    kinds = ('cast:area', 'cast:attack', 'cast:cure', 'potion:health', 'potion:mana', 'flask:health', 'flask:mana', 'beat:foes', 'beat:low', 'beat:unfed')
    line = None
    if rec is not None and now - rec['at'] >= 60.0:
        used = {k: tally.get(k, 0) - rec['tally'].get(k, 0) for k in kinds}
        if rec['on']:
            line = 'pack minute: at most %d on it, at most %s damage/s; area casts %d of %d, %d cures, potions %d health, %d mana' % (
                rec['on'], rec['taken'], used['cast:area'], used['cast:attack'], used['cast:cure'], used['potion:health'], used['potion:mana'])
            if used['flask:health'] or used['flask:mana']:
                line += ', Everfull %d health, %d mana' % (used['flask:health'], used['flask:mana'])
            if peak is not None:
                line += minute_text(rec['sums'], log, rec['peak'])
            if rec.get('beats'):
                line += '; shield up %d %%, slowed %d %% of the time' % (100 * rec['shield'] // rec['beats'], 100 * rec['slow'] // rec['beats'])
            if used['beat:foes']:
                line += '; under the potion mark %d %% of the time, a ready one not drunk %d %%' % (
                    100 * used['beat:low'] // used['beat:foes'], 100 * used['beat:unfed'] // used['beat:foes'])
            if rec['on'] >= STORY_SWARM and rec.get('where'):
                line += '; at the peak: ' + ', '.join('%s %s,%s' % w for w in rec['where'])
        rec = None
    if rec is None:
        rec = {'at': now, 'on': 0, 'taken': 0.0, 'peak': 0.0, 'sums': fight_sums(log), 'tally': {k: tally.get(k, 0) for k in kinds}}
    if on > rec['on']:
        rec['where'] = [(f.get('name'), f.get('x'), f.get('y')) for f in foes][:30]
    if on and isinstance((view or {}).get('shield'), bool):
        for k, n in (('beats', True), ('shield', view['shield']), ('slow', view.get('slow'))):
            rec[k] = rec.get(k, 0) + bool(n)
    rec['on'], rec['taken'] = max(rec['on'], on), max(rec['taken'], taken or 0.0)
    rec['peak'] = max(rec.get('peak', 0.0), peak or 0.0)
    return rec, line


def story_retreat_due(role, health, mana, mana_max, foes, fight, hard=False):
    """'pack' before the story bot is surrounded (beside it, or aiming at it from anywhere in view), 'mana' (a shield bot) or 'health' when STORY_FEW are
    on it and its pool is at STORY_POOL; None. `foes`: the rows of a fresh `!tester foes` answer ({dist, onMe}), None when there is none"""
    if not foes or not fight:
        return None
    near = sum(1 for f in foes if (f.get('dist') if f.get('dist') is not None else 99) <= STORY_NEAR)
    shield = role == 'shield'
    pool = (100.0 * mana / mana_max if mana is not None and mana_max else None) if shield else health
    on = sum(1 for f in foes if f.get('onMe'))
    if role == 'melee' and pool is not None and pool > STORY_PACK_POOL and not hard:
        return None   # O1266: it fights beside them and its armour holds: a Warrior stepped back from 12 monsters that took 1 to 3 health a second
    if near >= STORY_PACK_BIG or on >= STORY_SWARM or (max(near, on) >= STORY_PACK and pool is not None and pool <= STORY_PACK_POOL):
        return 'pack'
    if pool is not None and pool <= STORY_POOL and on >= STORY_FEW:
        return 'mana' if shield else 'health'
    return None


def rest_over(why, health, mana, mana_max, role, attacked, on=0, hard=False):
    """O1266: True when a rest after a retreat may end: foot_rested, and nothing at it; a melee class goes back into the fight once its health is up,
    whatever is at it (a Warrior at 92 % health stood 60 s among archers that took 4 health a second), and any other with at most STORY_PACK
    monsters on it (`on`, 0 unknown): a Mystic at 100 % mana waited 60 s for one Chitterkin and three Trolls to leave it. `hard` (hard_hit): a melee
    class fights on where it stepped back to; it went back at 82 to 96 % health three times in 22 s, into 17, 26 and 24 monsters"""
    return foot_rested(why, health, mana, mana_max, role) and (role == 'melee' and not hard or not attacked or 0 < on <= STORY_PACK)


STORY_MELEE_HEAL = (50, 75)   # O1266: the story's heal marks (spell, potion) of a melee class with health potions: the potion first, its mana goes into
#                               its attack spells. With HEAL_AT the heal spell took all of it: 0 to 16 % mana and 150 potions left over
PRESS_FIGHT = 150.0   # seconds of fight waits on one spot (PRESS_TILES, PRESS_SPAN) that count as PRESS_AFTER retreats do
PRESS_POOL = 40       # percent mana down to which a shield bot that presses on stands its ground against a pack (any other: STORY_POOL): the
#                       Mystic of the Minas went 10 tiles on and 10 back at 50 to 55 % for 13 min, its potions filling the shield each time
PRESS_SKIRMISH = 20   # a melee class that presses on fights this many seconds where it stands (else STORY_SKIRMISH) ...
PRESS_TOW = 12        # ... and walks this many steps before the next such fight (else STORY_TOW), while its health is over STORY_PACK_POOL
CHASE_LEASH = 5       # tiles from its way a melee class chases; after the fight it walks back to its way (ExploreIO.chase_home). With 8 tiles anew
#                       from the start of each fight the Warrior of the live run of 2026-12-28 was 14 tiles off its way after a minute, in a nest
#                       of 27 archers that its route passes by
PRESS_AFTER = 3       # retreats on one spot (PRESS_TILES) within PRESS_SPAN seconds after which it no longer steps back from their number alone
PRESS_TILES = 24
PRESS_SPAN = 600.0


def press_on(spots, here, now, fights=None):
    """O1266: True when the story bot has stepped back PRESS_AFTER times round this tile: more retreats only bring the same monsters, or new ones,
    back. `spots`: [(time, tile)]. The Mystic of the local run of 2026-12-28 stepped back 12 times in 17 min round one tile of the Minas
    Rachadas at full health and mana, and killed there about as fast as they came again. `fights`: [(time, tile, seconds)], its fight waits:
    PRESS_FIGHT seconds of them round here do the same"""
    if here is None:
        return False

    def lately(rows):
        return [r for r in rows or () if now - r[0] <= PRESS_SPAN and r[1] and r[1][2] == here[2]
                and max(abs(r[1][0] - here[0]), abs(r[1][1] - here[1])) <= PRESS_TILES]
    return len(lately(spots)) >= PRESS_AFTER or sum(r[2] for r in lately(fights)) >= PRESS_FIGHT


def story_pool(role, health, mana, mana_max):
    """percent of what takes the hits: the mana of a shield bot, the health of any other; None unknown"""
    if role != 'shield':
        return health
    return 100.0 * mana / mana_max if mana is not None and mana_max else None


def seen_foes(foes):
    """O1266: the monsters a person can click: not the invisible ones (`unseen`, helper v101; the engine drops an invisible target)"""
    return [f for f in foes or () if f.get('id') and f.get('dist') is not None and not f.get('unseen')]


def ranged_aim(foes, aim):
    """O1266: a class that fights from afar without a target in view takes the nearest monster that aims at it; None: no change"""
    foes = seen_foes(foes)
    on = [f for f in foes if f.get('onMe')]
    if not on or any(f['id'] == aim for f in foes):
        return None
    return min(on, key=lambda f: (f['dist'], f['id']))['id']


def melee_aim(foes, aim):
    """O1266: the monster a melee class of the story hits: one beside it (its target as long as that one is beside it, else the weakest), else
    the nearest that aims at it (its target when no nearer one does); None: no change of its own. The helper gives a target only to a bot
    that has none, so a Warrior kept an Orc Spearman four tiles off as its target and hit nothing while a wolf bit it"""
    foes = seen_foes(foes)
    beside = [f for f in foes if f['dist'] <= 1]
    pick = beside or [f for f in foes if f.get('onMe')]
    if not pick:
        return None
    cur = next((f for f in pick if f['id'] == aim), None)
    if beside:
        return (cur or min(beside, key=lambda f: (f.get('hp', 100), f['id'])))['id']
    near = min(pick, key=lambda f: (f['dist'], f['id']))
    return (cur if cur and cur['dist'] <= near['dist'] else near)['id']


def king_steps(a, b, most=8):
    """the unit steps from tile a to tile b, the diagonal ones first; [] on another floor, farther than `most`, or for none"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if a[2] != b[2] or max(abs(dx), abs(dy)) > most:
        return []
    out = []
    while dx or dy:
        s = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
        out.append(s)
        dx, dy = dx - s[0], dy - s[1]
    return out


def death_entry(rec, view):
    """one death of a story bot for the report: the server's record (tester_helper.lua T.deathScene, None when it did not come) over the
    bot's own `view` of the same fields. `source` says which; a field nobody knows is None, never a guess"""
    rec = rec if isinstance(rec, dict) else {}
    out = dict(view, source='server' if rec else 'bot')
    p = rec.get('pos')
    if isinstance(p, dict) and None not in (p.get('x'), p.get('y'), p.get('z')):
        out['pos'] = [p['x'], p['y'], p['z']]
    for k in ('level', 'health', 'maxHealth', 'mana', 'maxMana', 'near', 'onMe', 'foes', 'killer', 'sceneError'):
        if rec.get(k) is not None:
            out[k] = rec[k]
    if 'worn' in rec:   # the helper writes an empty table as []
        out['worn'] = [{k: w.get(k) for k in ('slot', 'id', 'name')} for w in rec['worn'] or [] if isinstance(w, dict)]
    if 'potions' in rec:
        out['potions'] = [{k: w.get(k) for k in ('id', 'name', 'n')} for w in rec['potions'] or [] if isinstance(w, dict)]
    if isinstance(rec.get('foeNames'), dict):
        out['foeNames'] = rec['foeNames']
    if rec.get('by'):
        out['by'] = [list(r) for r in rec['by']]
    return out


def death_line(e):
    """a death_entry as one line of the activity log and the report"""
    def of(a, b):
        return '%s/%s' % ('?' if a is None else a, '?' if b is None else b)
    worn, potions = e.get('worn'), e.get('potions')
    return 'at %s; health %s, mana %s; wore %s; potions %s; %s monsters near, %s on it, %s in view%s; hit by %s (%s)' % (
        ','.join(str(c) for c in e.get('pos') or ['?']), of(e.get('health'), e.get('maxHealth')), of(e.get('mana'), e.get('maxMana')),
        'unknown' if worn is None else ', '.join('%s %s' % (w.get('slot'), w.get('name')) for w in worn) or 'nothing',
        'unknown' if potions is None else ', '.join('%s %s' % (w.get('n'), w.get('name')) for w in potions) or 'none',
        *('?' if e.get(k) is None else e[k] for k in ('near', 'onMe', 'foes')),
        ' (%s)' % ', '.join('%s %s' % (n, k) for k, n in sorted(e['foeNames'].items())) if e.get('foeNames') else '',
        ', '.join('%s %sx %s' % tuple(r[:3]) for r in (e.get('by') or [])[:5]) or 'unknown', e.get('source'))


def foot_retreat_steps(trail, n=FOOT_RETREAT_STEPS):
    """O1047: the steps back along the last `n` steps of the bot's trail ((dx, dy) in the order walked), last step first"""
    return [(-dx, -dy) for dx, dy in reversed((trail or [])[-n:])]


def foot_retreat_escape(step):
    """Alternate adjacent steps when the first step back along the trail is blocked: keeps the retreat hemisphere
    (dot product >= 0), best alignment first, then cardinal before diagonal on ties, deterministic order"""
    dx, dy = step
    out = []
    for ax in (-1, 0, 1):
        for ay in (-1, 0, 1):
            if (ax, ay) == (0, 0) or (ax, ay) == (dx, dy):
                continue
            dot = ax * dx + ay * dy
            if dot >= 0:
                out.append((ax, ay))
    out.sort(key=lambda a: (-(a[0] * dx + a[1] * dy), abs(a[0]) + abs(a[1]), a[0], a[1]))
    return out


# Live run 50828157533: the level 43 Mystic of the level gate stepped back east along its trail, and the three tiles east of it
# and the trail tile were all taken by the pack ("campaign step occupied" 4x at 40305,41690-41692); the tiles west were free and it
# died 4 s later where it stood. When the whole hemisphere of the trail is taken, the pack stands on the trail: the bot steps away
# from it, FOOT_ESCAPE_AWAY tiles on in the same direction.
FOOT_ESCAPE_AWAY = 3


def foot_retreat_away(step):
    """the adjacent steps against the trail's way back (dot product < 0), least opposite first, cardinal before diagonal on ties:
    tried after foot_retreat_escape when every tile towards the trail is taken"""
    dx, dy = step
    out = [(ax, ay) for ax in (-1, 0, 1) for ay in (-1, 0, 1) if ax * dx + ay * dy < 0]
    out.sort(key=lambda a: (-(a[0] * dx + a[1] * dy), abs(a[0]) + abs(a[1]), a[0], a[1]))
    return out


# Live run 50846565845: the level 42 Mystic, on the level gate's walk to the Gambler, stood boxed in at 40214,41631 for 2.5 min:
# every tile beside it taken, a failed retreat every 10 s (17 in all, "stuck" 0), 104 health potions drunk, dead 2 s after the
# last. FOOT_BOXED failed retreats within a tile of each other, each at most FOOT_BOXED_GAP s after the one before, are a stuck spot.
FOOT_BOXED = 3
FOOT_BOXED_GAP = 30.0
FOOT_POTIONS_LAST = 10   # health potions left (the last bag read less those drunk since) at which a bot in a fight leaves


def foot_boxed(box, pos, now):
    """the boxed-in record {'at', 'n', 'since', 'last'} after one more failed retreat at `pos`: counted on beside the last one, else anew"""
    at = tuple(pos) if pos else None
    if (box and at and box.get('at') and box['at'][2] == at[2] and max(abs(box['at'][0] - at[0]), abs(box['at'][1] - at[1])) <= 1
            and now - box['last'] <= FOOT_BOXED_GAP):
        return dict(box, n=box['n'] + 1, last=now)
    return {'at': at, 'n': 1, 'since': now, 'last': now}


def foot_boxed_in(box, now):
    """True while the bot is boxed in: FOOT_BOXED failed retreats in a row, the last within FOOT_BOXED_GAP s"""
    return bool(box) and box.get('n', 0) >= FOOT_BOXED and now - box.get('last', now) <= FOOT_BOXED_GAP


def hit_lately(now, hit_at, fled_at=None, window=HIT_WINDOW):
    """O1266: True when a damage line came within `window` seconds and after its last flee. The Warrior and the Mystic of the local run of
    2026-12-28 fled for want of potions, stood in the temple unhurt and fled again half a minute on, before they had bought any: story over"""
    return hit_at is not None and now - hit_at <= window and (fled_at is None or hit_at > fled_at + FLEE_LOOK)


LOOK_JUMP = 10   # tiles between two places of the bot that no walk explains: a teleport


def teleported(was, here):
    """True when the bot stands where no walk since `was` took it (a flee, a waypoint, a portal): what it saw there says nothing about here"""
    return bool(was and here) and (abs(was[2] - here[2]) > 1 or max(abs(was[0] - here[0]), abs(was[1] - here[1])) > LOOK_JUMP)


def aimed_here(on, look_at, look_from):
    """True when a look taken where the bot stands now saw a monster aim at it, for the potions flee. `look_at`: when the fresh look came (None:
    there is none), `look_from`: when it arrived here. No look, or one from before the way here: no monster is known, so no flee"""
    return on > 0 and look_at is not None and look_at > look_from


def foot_last_flee(boxed, health_left, fight, lost=False, own=False):
    """the foot campaign's last resort (it never flees by `!tester town` otherwise): 'boxed' when no step gets the bot out, 'potions'
    when a bot in a fight holds FOOT_POTIONS_LAST health potions or fewer, 'losing' when its net loss
    ends it (`lost`, losing); None. The flee is counted (flee_log) and the target ends. `own` (O1308, a run on its own gold): no
    'potions', it plays on with the Everfull as a player does; the other reasons stay"""
    if boxed:
        return 'boxed'
    if lost:
        return 'losing'
    if not own and fight and health_left is not None and health_left <= FOOT_POTIONS_LAST:
        return 'potions'
    return None


def shield_keep(mana, mana_max, has_potion):
    """O1010: True when a shield bot casts its shield again: it holds a mana potion, or its mana is over SHIELD_DROP percent (unknown:
    as before). False: the shield lapses, the mana regenerates for the heals and the health takes the hits"""
    if has_potion or mana is None or not mana_max:
        return True
    return mana * 100 > SHIELD_DROP * mana_max


def hit_push(hits, now, text, keep=HIT_WINDOW * 3):
    """O1010: a damage line ("You lose 312 mana due to an attack by a Dragon.") as (time, amount, attacker) in `hits`; other texts add
    nothing; the old ones go"""
    hits = hits if hits is not None else []
    m = HIT_RE.search(str(text))
    if m:
        who = m.group(2).strip()
        who = re.sub(r'^(an?|the)\s+', '', who, flags=re.I)
        hits.append((now, int(m.group(1)), who[:40]))
    while hits and now - hits[0][0] > keep:
        hits.pop(0)
    return hits


# ------------------------------------------------------------------------------------------------ what a retreat was like (O1266)
def fight_push(log, now, view, back=False):
    """an `!tester foes` answer of the story bot (helper v99) into its fight log: {'recent': [(time, damage dealt so far)], 'looks':
    {where its target stood while something aimed at it: looks}, 'by': {'fight' or 'back': [damage dealt, seconds]}}. `back`: it steps back or rests
    after that; the seconds are those with a monster on it"""
    log = log if log is not None else {'recent': [], 'looks': {}}
    if view.get('err') or 'dealt' not in view:
        return log
    dealt, last = int(view['dealt'] or 0), log['recent'][-1] if log['recent'] else None
    was = last[0] if last else None
    log['recent'] = [r for r in log['recent'] if now - r[0] <= HIT_WINDOW * 3] + [(now, dealt)]
    foes = [f for f in view.get('foes') or () if isinstance(f, dict)]
    if last:   # a count that fell began anew at a login
        part = log.setdefault('by', {}).setdefault('back' if back else 'fight', [0, 0.0])
        part[0] += dealt - last[1] if dealt >= last[1] else dealt
        part[1] += min(HIT_WINDOW, now - last[0]) if any(f.get('onMe') for f in foes) else 0.0
    if any(f.get('onMe') for f in foes):
        aim = next((f for f in foes if f.get('id') == view.get('aim')), None)
        beside = any((f.get('dist') or 99) <= 1 for f in foes)
        key = 'beside' if aim and aim.get('dist', 99) <= 1 else 'far, one beside' if beside else 'far'
        if aim is None:   # why: the one it aimed at last is invisible now, all that aim at it are, some monster near is, or none of these
            last, unseen = log.get('last_aim'), [f for f in foes if f.get('unseen')]
            key = ('none, went unseen' if any(f.get('id') == last for f in unseen) else 'none, all unseen' if all(f.get('unseen') for f in foes if f.get('onMe'))
                   else 'none, some unseen' if unseen else 'none')
        log['looks'][key] = log['looks'].get(key, 0) + 1
        if aim is not None and aim.get('name'):   # O1300: by monster
            kind = log.setdefault('kinds', {}).setdefault(str(aim['name']).lower(), [0, 0, 0.0])
            kind[0] += 1
            kind[1] += aim.get('dist', 99) <= 1
            kind[2] += min(HIT_WINDOW, now - was) if was is not None else 0.0
    if view.get('aim'):
        log['last_aim'] = view['aim']
    return log


def aim_shares(log):
    """percent of the looks in a fight by where the bot's target stood ('beside', 'far', 'far, one beside', 'none'), with their number"""
    looks = (log or {}).get('looks') or {}
    n = sum(looks.values())
    return dict({k: round(100.0 * v / n) for k, v in sorted(looks.items())}, looks=n) if n else None


def fight_rates(bot, now, window=HIT_WINDOW):
    """(damage taken a second, damage dealt a second) of the last `window` seconds; None for the dealt one without two looks. O1315: only the hits
    since it stands here (`look_from`: a flee, a waypoint, a portal), those of the old place say nothing about this one"""
    here = getattr(bot, 'look_from', None) or 0.0
    taken = sum(n for t, n, _ in getattr(bot, 'hits', None) or () if now - t <= window and t >= here)
    seen = [r for r in (getattr(bot, 'fight_log', None) or {}).get('recent') or () if now - r[0] <= window]
    dealt = round((seen[-1][1] - seen[0][1]) / (seen[-1][0] - seen[0][0]), 1) if len(seen) > 1 and seen[-1][0] > seen[0][0] else None
    return round(taken / window, 1), dealt


def pack_rows(foes):
    """the monsters of a look as the record keeps them: [name, level, health percent, distance, aims at the bot]"""
    return [[f.get('name'), f.get('lvl'), f.get('hp'), f.get('dist'), bool(f.get('onMe'))] for f in foes or ()]


def pools(bot):
    mana, top = getattr(bot, 'mana', None), getattr(bot, 'mana_max', None)
    return {'health': getattr(bot, 'health', None), 'mana': round(100.0 * mana / top) if mana is not None and top else None}


def retreat_note(why, at, bot, foes, now):
    """the record of a retreat as it begins"""
    taken, dealt = fight_rates(bot, now)
    return dict(pools(bot), why=why, at=list(at or ()), level=getattr(bot, 'level', None), pack=pack_rows(foes), taken=taken, dealt=dealt)


def retreat_rest(note, why, bot, foes, now, started, rested, interrupted, attacked):
    """its end: how long the rest took, the pools then, and `rest`: 'rested', or every cause it was not"""
    end = pools(bot)
    causes = ['cut short'] if interrupted else []
    if attacked:
        causes.append('under attack')
    if why in ('pack', 'health') and end['health'] is not None and end['health'] < FOOT_BACK_HEALTH:
        causes.append('health %d' % end['health'])
    if why in ('pack', 'mana') and end['mana'] is not None and end['mana'] < BACK_MANA:
        causes.append('mana %d' % end['mana'])
    taken, dealt = fight_rates(bot, now, max(HIT_WINDOW, min(HIT_WINDOW * 3, now - started)))
    note['end'] = dict(end, secs=round(now - started), rest='rested' if rested else ', '.join(causes) or 'unknown', pack=pack_rows(foes),
                       taken=taken, dealt=dealt)


def retreat_line(note, log=None):
    """a retreat's record as one line of the activity log"""
    def side(n):
        near = {}
        for name, level, _, _, on in n.get('pack') or ():
            if on:
                near[(name, level)] = near.get((name, level), 0) + 1
        return 'health %s, mana %s, took %s/s, dealt %s/s, on it: %s' % (
            *('?' if n.get(k) is None else n[k] for k in ('health', 'mana', 'taken', 'dealt')),
            ', '.join('%d %s L%s' % (c, k[0], k[1]) for k, c in sorted(near.items(), key=str)) or 'none')
    end = note.get('end')
    aim = aim_shares(log)
    return 'retreat record (%s): %s%s%s' % (note.get('why'), side(note), '' if end is None else '; after %d s %s: %s' % (end['secs'], end['rest'], side(end)),
                                           '' if not aim else '; aim %s' % ', '.join('%s %s' % kv for kv in aim.items()))


def hit_summary(hits, now, window=HIT_WINDOW):
    """O1010: the hits of the last `window` seconds as the flee line names them: '9 hit(s) in 10 s, 812 a second, by Dragon 5, Orc 4'
    (the attackers by number of hits, at most 4), or 'no hit in 10 s'"""
    recent = [(n, who) for t, n, who in (hits or []) if now - t <= window]
    if not recent:
        return 'no hit in %d s' % int(window)
    by = {}
    for _, who in recent:
        by[who] = by.get(who, 0) + 1
    top = sorted(by.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    return '%d hit(s) in %d s, %d a second, by %s' % (len(recent), int(window), sum(n for n, _ in recent) // max(1, int(window)),
                                                     ', '.join('%s %d' % kv for kv in top))


def mana_potion_at(role, fight):
    """O1009: the percent mana under which the role drinks a mana potion, in a fight or out of one"""
    rule = MANA_RULES.get(role) or MANA_RULES['caster']
    return rule['potion_fight' if fight else 'potion_calm']


# A fight flag lasts six seconds for retreat decisions. During a story
# walk a shorter check prevents an old hit from driving idle casts.
STORY_HIT_WINDOW = 2.5
STORY_SHIELD_POTION_AT = 50   # O1050: the story shield bot's mana potion between packs (a fight keeps the full threshold)
STORY_SHIELD_REFRESH = 150.0  # the confirmed 200 s ward leaves 50 s for a retry


def story_potion_at(role, attacked, health, draining, recovery=0, attackers=0):
    """Leave quiet stretches to regeneration. Keep the full combat
    threshold on a fast drain or when health is already threatened."""
    if role == 'shield' and attackers >= STORY_PACK:
        return 90  # leave room for a great mana potion before a pack hits together
    if draining or health < HEAL_AT[0]:
        return mana_potion_at(role, True)
    if role == 'shield':
        # Mana absorbs incoming damage. In 49595829706 the next pack
        # caught the walker at 28% mana despite a full supply of potions.
        # O1050: run 49966591100 drank at 60-74% all the time and spent
        # about 20k gold a trip. Between packs it waits for 50%. In a fight
        # the full threshold stays: run 49983809163 at 50% in a fight fell
        # from 42% to 0 in two seconds to a charger and died at level 34.
        return mana_potion_at(role, True) if attacked or attackers else max(recovery, STORY_SHIELD_POTION_AT)
    if not attacked:
        return min(20, mana_potion_at(role, False))
    return mana_potion_at(role, True)


def rotation_quiet(resting, fight):
    """O1009: True when the rotation holds its spells: the bot rests after a flee or a death (the temple) and nothing hits it; a
    person does not cast attack spells in the temple, the mana is for the way back"""
    return bool(resting) and not fight


def stay_flee_due(health, heal_ready, potion_ready, shield, mana, mana_max, fight=True):
    """O983: why a bot a check holds (`stay`) leaves now, or None. 'low': the old last-resort rule (under FLEE_LAST with the heal and the
    potion both on cooldown). 'mana': a shield bot at or under FLEE_MANA percent of its mana, as in free play: live run 8, a level 994 Mystic
    held by the checks drank mana potions from 72 % down to 2 % in 13 s and died in the same second (its health percent showed nothing while
    the mana took the hits); three of its 14 deaths were in checks with the shield drained"""
    if health is not None and health <= FLEE_LAST and not heal_ready and not potion_ready:
        return 'low'
    return shield_flee_due(shield, mana, mana_max, fight)


def shield_cast_line(spell, mana, mana_max):
    """O983: the activity log line of a mana shield cast: the spell's words and the mana percent at the cast"""
    pct = '' if mana is None or not mana_max else ' at %d %% mana' % (100 * mana // max(1, mana_max))
    return 'mana shield: cast %s%s' % ((spell or {}).get('words') or SHIELD_WORDS, pct)


SHIELD_HEARD = 2.0   # seconds after a shield cast within which the server says its words as the bot's own speech (only a cast that went through)


def shield_report_lines(d):
    """O983: the report section of the mana shield: per bot the casts, the casts the server confirmed (the words said as the bot's own speech:
    the engine says a spell's words only when the cast went through), the casts not confirmed, and the flees on mana. d: {bot: {kind: n}}"""
    if not d:
        return []
    out = ['', 'Mana shield (O983): Ward of the Mind kept up by the Mystic, Ranger and Necromancer bots (a cast every %d s, a mana potion '
               'under %d %%, a flee at %d %% mana)' % (int(SHIELD_EVERY), SHIELD_MANA_POTION_AT, FLEE_MANA)]
    for name in sorted(d):
        v = d[name] or {}
        out.append('  %s: %d cast(s), %d confirmed by the server, %d not confirmed, %d flee(s) on mana' % (
            name, v.get('cast', 0), v.get('up', 0), v.get('unheard', 0), v.get('flee', 0)))
    return out


def step_down_due(events, now, window=STEP_DOWN_WINDOW, count=STEP_DOWN_COUNT):
    """O800: True when the bot died or fled `count` times within `window` seconds (events: monotonic times)"""
    return len([t for t in events if now - t <= window]) >= count


def back_move(walking, worldwalk, step_down):
    """the move once the rest after a flee or a death is over (back_due): 'walk' (O803: a walking bot walks back, its `back` need),
    'stay' (O1007: a world walk steps back by itself, tester_worldwalk.go_back to its anchor; the helper's `!tester hunt` teleported
    the bot to its hunt spot behind the walk's back: in live run 49094677243 each of the 429 flees was followed 15 to 120 s later
    by that teleport, and the walk of the next target went on from the hunt spot or the Brenmoor temple), 'easier' (two deaths or
    flees in a row: `!tester hunt easier`) or 'hunt' (`!tester hunt`)"""
    if worldwalk:
        return 'stay'
    if walking:
        return 'walk'
    return 'easier' if step_down else 'hunt'


def login_at_hunt(after_death, logout_town):
    """O800: True when the login spot is the bot's hunt (a relog at the hunt, a dropped connection); False after a death (the temple)
    or a relog that logged out in the temple: the hunt is judged only once `!tester hunt` brought it back. The death rest was judged
    as a hunt ("no experience in 90 s at the hunt spot" for a bot resting up to 300 s in the temple)"""
    return not after_death and not logout_town


def keep_due(report):
    """O800: the bag a look (`!tester bag`) shows needs keeping now: full enough to sell, junk to drop or a better piece to wear.
    The look every 4 minutes only reported (O584) and the bag filled up between two keep picks: 64 bank withdrawals and 52
    daily rewards found no room for the coins or the reward"""
    if not isinstance(report, dict):
        return False
    return bag_fill(report) >= BAG_FULL or bool(report.get('junk')) or report.get('better') is not None


def flee_kind(command):
    """O977: the helper answer kind of a flee command: `town` -> 'town', `paths camp` -> 'camp' (tester_helper.lua answers it so)"""
    words = str(command or 'town').split()
    return 'camp' if words[:2] == ['paths', 'camp'] else words[0]


def flee_fallback(command, helper_answer):
    """O979: the camp retreat (`paths camp`) refused, as with no path running ("no path runs"): the bot flees to the temple
    (`town`) and forgets the camp. Live run 6 (2026-12-11): a flee command left over after a death in the path check sent 8
    flees to a camp that was gone, and the bot stood in the pack. None when the flee needs nothing more"""
    if flee_kind(command) != 'camp' or not isinstance(helper_answer, dict) or not helper_answer.get('err'):
        return None
    return 'town'


def flee_outcome(health_at_flee, health_now, died, helper_answer, max_health=100):
    """what a flee (the helper's town teleport at low health) proved, FLEE_LOOK seconds later: 'ok' when the helper brought the
    bot to the temple without an error and it is alive, else 'failed' with the reason. O802: a damage over time condition
    (burn, poison, bleed) still ticks in the temple: a fall of up to FLEE_FALL of `max_health` (in the unit of the healths, the
    bots read percent) is no failure ("health fell from 24 to 23" was counted failed); a bigger fall keeps its reason"""
    if helper_answer is None:
        return 'failed', 'no helper answer to the town teleport'
    if isinstance(helper_answer, dict) and helper_answer.get('err'):
        return 'failed', 'the town teleport was refused: %s' % str(helper_answer['err'])[:60]
    if died:
        return 'failed', 'died within %d s of the flee' % FLEE_LOOK
    if health_at_flee - health_now > FLEE_FALL * max_health:
        return 'failed', 'health fell from %d to %d after the flee' % (health_at_flee, health_now)
    return 'ok', ''


# ------------------------------------------------------------------------------------------------ keeping the bag (O584)
BAG_FULL = 0.7     # tester_helper_core.lua H.BAG_FULL: the share of the slots that sends a bot to sell
BAG_JAM = 0.9      # H.BAG_JAM: a bag this full after the keeping counts as jammed (O802: the drops start at BAG_FULL)
MAX_DROPS = 8      # O802 (was 3): down to under BAG_FULL - 0.1 of a 20 slot bag; 3 left it 0.85 full, out of room at the next kill
MAX_JAMS = 3       # rounds a bag stays jammed with what cannot be sold or dropped before the helper wipes it (a counted failure)
SELL_AMOUNT = 100  # the u8 amount of a sale packet: the Loot Buyer sells at most what the bot carries
SELL_ITEMS = 40    # kinds sold in one visit (O802: was 12; the Loot Buyer lists only what the bot carries and buys)
SELL_STACKS = 5    # O802: sale packets of one kind at most (a u8 amount of 100 each: a kind held as 250 needs three)


def sale_counts(report, items):
    """O802: [(shop item, sale packets)] for the kinds the Loot Buyer lists (sell price > 0), at most SELL_ITEMS: one packet of
    SELL_AMOUNT per 100 the bag report holds of that client id (rows 'cid', 'n'), at least one, at most SELL_STACKS"""
    held = {}
    for r in (report or {}).get('rows') or []:
        if r.get('cid') is not None:
            held[r['cid']] = held.get(r['cid'], 0) + int(r.get('n') or 1)
    out = []
    for item in [i for i in items or [] if i.get('sell', 0) > 0][:SELL_ITEMS]:
        n = held.get(item['id'], 0)
        out.append((item, max(1, min(SELL_STACKS, -(-n // SELL_AMOUNT)))))
    return out


def move_packet(src, sprite, stackpos, dst, count=1):
    """the client's move item packet (0x78): u16 x, u16 y, u8 z of the item, u16 sprite id, u8 stack position, the target
    position, u8 count. A backpack slot is (0xFFFF, 0x40 + container id, slot), an equipment slot (0xFFFF, slot, 0), the floor
    a map position"""
    return (b'\x78' + struct.pack('<HHB', *src) + struct.pack('<HB', sprite, stackpos) + struct.pack('<HHB', *dst)
            + struct.pack('<B', max(1, min(255, count))))


def use_packet(pos, sprite, stackpos=0, index=0):
    """use an item (0x82); index: the container id the item opens as"""
    return b'\x82' + struct.pack('<HHB', *pos) + struct.pack('<HBB', sprite, stackpos, index)


def close_container_packet(cid=0):
    """close the open container `cid` (0x87, u8 container id). The use of an open backpack closes it again (the engine toggles a container
    on use), so a bot that wants its backpack as container 0 closes that id first (O832)"""
    return b'\x87' + struct.pack('<B', cid & 0xFF)


BAG_CLOSE_IDS = 16   # O983: the container ids a client may hold open (0-15)


def open_bag_messages(sprite):
    """the messages that open the backpack, each sent on its own: the engine reads one opcode a message (ProtocolGame::parsePacket), so the
    closes and the use joined in one message only closed container 0 and the backpack stayed shut (O1134, live run 51701845880).
    The backpack opened as container 0 whatever was open before: close every container id, then use the backpack slot (O832: a backpack that
    was already open was closed by the use, and a drag from (0xFFFF, 0x40, slot) then named no container; O983, live run 8: closing only 0 was
    not enough, a backpack open under id 1 or 2 was closed by the use all the same. The engine ignores the close of an id that is not open)"""
    return [close_container_packet(c) for c in range(BAG_CLOSE_IDS)] + [use_packet((0xFFFF, 3, 0), int(sprite))]


def use_with_packet(src, sprite, stackpos, dst, dst_sprite, dst_stackpos):
    """use an item on another (0x83): the item's position, sprite id and stack position, then the target's"""
    return (b'\x83' + struct.pack('<HHB', *src) + struct.pack('<HB', sprite, stackpos)
            + struct.pack('<HHB', *dst) + struct.pack('<HB', dst_sprite, dst_stackpos))


def sale_packet(item_id, sub, amount):
    """sell to the NPC of the open trade window (0x7b): u16 id, u8 sub type, u8 amount, u8 ignore equipped"""
    return b'\x7b' + struct.pack('<HBBB', item_id, sub, max(1, min(255, amount)), 1)


BUY_GAP = 1.2       # seconds from one purchase to the next in an NPC's window: the NPC keeps 0.8 s between two (O1267; before it, one a second of its clock)
BUY_TRIES = 3       # sends of one purchase that the NPC refuses for its haste
BUY_TOO_SOON = tuple(t.encode('latin-1') for t in ('One purchase at a time. Try again in a moment.', 'Uma compra de cada vez. Tente de novo em um instante.'))


async def paced_buy(bot, item_id, sub, amount, sleep):
    """one purchase in the open trade window, BUY_GAP waited after it, so whatever buys next is never too soon. The NPC's refusal for haste
    (bot.buy_too_soon, set by the reader of its words: nothing charged, nothing given) is no failed purchase: sent again, BUY_TRIES in all.
    -> False when every one was refused so"""
    for _ in range(BUY_TRIES):
        bot.buy_too_soon = False
        bot.conn.send(buy_packet(int(item_id), int(sub or 0), int(amount)))
        await bot.conn.w.drain()
        await sleep(BUY_GAP)
        if not bot.buy_too_soon:
            return True
        if getattr(bot, 'boss_dead', None):   # O1343: refused, and the act is done since: not asked again
            break
    return False


def buy_packet(item_id, sub, amount, ignore_capacity=False, in_backpacks=False):
    """buy from the NPC of the open trade window (0x7a, O655): u16 id, u8 sub type, u8 amount, u8 ignore capacity, u8 in backpacks"""
    return b'\x7a' + struct.pack('<HBBBB', item_id, sub, max(1, min(100, amount)), 1 if ignore_capacity else 0, 1 if in_backpacks else 0)


def modal_answer_packet(window_id, button, choice):
    """the answer to a modal window (0xf9, O655): u32 window id, u8 button id, u8 choice id (what a person presses in the window)"""
    return b'\xf9' + struct.pack('<IBB', window_id, button & 0xFF, choice & 0xFF)


def bag_fill(report):
    return (report.get('used') or 0) / max(1, report.get('size') or 1)


def row_at(report, index):
    for r in report.get('rows') or []:
        if r.get('i') == index:
            return r
    return None


def keep_plan(report, refused=(), room_fails=0):
    """what a bot does with the `!tester bag` report: {'equip': row or None, 'sell': bool}. Equip a piece the helper found
    better than the worn one (never one the server refused before); sell when the bag is BAG_FULL full, when pickups said
    there is no room, or when there is enough to make the trip worth it, and the Loot Buyer buys something"""
    better = row_at(report, report.get('better')) if report.get('better') is not None else None
    if better and better.get('id') in refused:
        better = None
    sells = report.get('sell') or 0
    sell = sells > 0 and (bag_fill(report) >= BAG_FULL or room_fails > 0 or sells >= 4)
    return {'equip': better, 'sell': sell}


def drop_rows(report):
    """the junk rows to drop from a report (the helper listed their container indexes: at BAG_FULL or more since O802, junk then locked), at most MAX_DROPS"""
    out = []
    for i in report.get('junk') or []:
        r = row_at(report, i)
        if r:
            out.append(r)
    return out[:MAX_DROPS]


DIFF_MIN = 10     # a counter must move by this many ...
DIFF_SHARE = 0.25  # ... and by this share to show in the "against the previous run" section
SECTION_RE = re.compile(r'^== (.*?)(?: \(.*)?$')
FAIL_ROW_RE = re.compile(r'^\s*(\d+)x (.+?)(?: \(expected in play\))?(?: \(first: .*)?$')
BEHAVIOUR_ROW_RE = re.compile(r'^  ([a-z_]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$')
PROOF_ROW_RE = re.compile(r'^  (\S+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$')
CHECK_ROW_RE = re.compile(r'^  ([a-z_]+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$')


def read_report(text):
    """the numbers of a report text (this format or an older one) -> {'head': {name: n}, 'failures': {text: n}, 'behaviours':
    {name: (tried, ok, failed, expected)}, 'proof': {system: (real, ans, help, failed)}, 'checks': {name: (pass, fail, skip)},
    'bugs': set(text), 'effects': set(text)}"""
    out = {'head': {}, 'failures': {}, 'behaviours': {}, 'proof': {}, 'checks': {}, 'bugs': set(), 'effects': set()}
    section = ''
    for line in (text or '').splitlines():
        m = re.match(r'^logins (\d+), deaths (\d+), relogs (\d+), reconnects (\d+)', line)
        if m:
            out['head'] = dict(zip(('logins', 'deaths', 'relogs', 'reconnects'), (int(x) for x in m.groups())))
            continue
        m = SECTION_RE.match(line)
        if m:
            section = m.group(1)
            continue
        if line.strip().startswith('BUG '):
            out['bugs'].add(line.strip()[:160])
            continue
        if section.startswith('Failure messages'):
            m = FAIL_ROW_RE.match(line)
            if m:
                out['failures'][m.group(2).strip()] = int(m.group(1))
        elif section.startswith('Behaviours'):
            m = BEHAVIOUR_ROW_RE.match(line)
            if m:
                out['behaviours'][m.group(1)] = tuple(int(x) for x in m.groups()[1:])
        elif section.startswith('Proof by system'):
            m = PROOF_ROW_RE.match(line)
            if m:
                v = tuple(int(x) for x in m.groups()[1:])
                out['proof'][m.group(1)] = (v[0], v[1], v[2], v[3])
        elif section.startswith('System checks'):
            m = CHECK_ROW_RE.match(line)
            if m:
                out['checks'][m.group(1)] = tuple(int(x) for x in m.groups()[1:])
        elif section.startswith('Effects that did not hold'):
            if line.startswith('  FAIL '):
                out['effects'].add(line.strip()[:160])
    return out


def moved(a, b):
    return abs(b - a) >= DIFF_MIN and abs(b - a) >= DIFF_SHARE * max(1, a, b)


def report_diff(previous, current, title=''):
    """lines of the "against the previous run" section: what changed between two report texts (O584). Counters that moved by
    DIFF_MIN and DIFF_SHARE, failure kinds that are new or gone, BUG lines that are new or gone, systems whose REAL proof
    appeared or vanished, checks that started failing. [] when there is no previous report or nothing moved"""
    if not previous or not previous.strip():
        return []
    a, b = read_report(previous), read_report(current)
    L = []
    for k, v in sorted(b['head'].items()):
        old = a['head'].get(k)
        if old is not None and moved(old, v):
            L.append('  %s %d -> %d' % (k, old, v))
    for name, v in sorted(b['behaviours'].items()):
        old = a['behaviours'].get(name)
        if old is None:
            L.append('  behaviour %s is new: %d tried, %d ok' % (name, v[0], v[1]))
        elif moved(old[2], v[2]) or moved(old[1], v[1]):
            L.append('  behaviour %s ok %d -> %d, failed %d -> %d' % (name, old[1], v[1], old[2], v[2]))
    for name in sorted(set(a['behaviours']) - set(b['behaviours'])):
        L.append('  behaviour %s is gone' % name)
    for text, n in sorted(b['failures'].items()):
        if text not in a['failures']:
            L.append('  new failure: %dx %s' % (n, text[:100]))
        elif moved(a['failures'][text], n):
            L.append('  failure %s: %d -> %d' % (text[:80], a['failures'][text], n))
    for text in sorted(set(a['failures']) - set(b['failures'])):
        L.append('  failure gone: %s' % text[:100])
    for name, v in sorted(b['proof'].items()):
        old = a['proof'].get(name)
        if old is None:
            continue
        if v[0] > 0 and old[0] == 0:
            L.append('  %s: REAL proof now (%d)' % (name, v[0]))
        elif v[0] == 0 and old[0] > 0:
            L.append('  %s: REAL proof lost (was %d)' % (name, old[0]))
        if v[3] > old[3]:
            L.append('  %s: failed effects %d -> %d' % (name, old[3], v[3]))
    for name, v in sorted(b['checks'].items()):
        old = a['checks'].get(name)
        if old is not None and v[1] > old[1]:
            L.append('  check %s: fail %d -> %d' % (name, old[1], v[1]))
    for text in sorted(b['bugs'] - a['bugs']):
        L.append('  new ' + text)
    for text in sorted(a['bugs'] - b['bugs']):
        L.append('  gone ' + text)
    for text in sorted(b['effects'] - a['effects']):
        L.append('  new effect failure: ' + text[7:])
    if not L:
        return ['== Against the previous run%s: nothing moved by %d and %d%%' % (title, DIFF_MIN, int(DIFF_SHARE * 100))]
    return ['== Against the previous run%s (%d changes)' % (title, len(L))] + L[:60]


# ------------------------------------------------------------------------------------------------ the report
def group(counts, top=40):
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]


def build_report(run, log, previous=None, previous_title=''):
    """run: the run's results (testers.py writes them to the state folder) {started, ended, bots, behaviours: {name:
    {tried, ok, failed}}, failures: {key: count}, lua_errors: {text: count}, kicks: {text: count}, deaths, relogs,
    reconnects, anomalies: [dict], first: {key: {bot, did, at}}}; log: parse_log of the server log of the run.
    Returns the report text."""
    L = []
    L.append('Tester bots report')
    L.append('run: %s to %s, %d bots' % (run.get('started', '?'), run.get('ended', 'running'), run.get('bots', 0)))
    L.append('logins %d, deaths %d, relogs %d, reconnects %d' % (
        run.get('logins', 0), run.get('deaths', 0), run.get('relogs', 0), run.get('reconnects', 0)))
    first = run.get('first', {})

    def ctx(key):
        f = first.get(key)
        return ' (first: %s after %s)' % (f.get('bot', '?'), f.get('did', '?')) if f else ''

    L.append('')
    L.append('== Server log: errors (%d kinds)' % len(log['errors']))
    for text, n in group(log['errors']):
        L.append('%5dx %s' % (n, text))
    L.append('== Server log: warnings (%d kinds)' % len(log['warnings']))
    for text, n in group(log['warnings'], 20):
        L.append('%5dx %s' % (n, text))
    deaths = [e for e in log['events'] if e.get('kind') == 'death']
    L.append('== Deaths on the server (%d; the bots counted %d)' % (len(deaths), run.get('deaths', 0)))
    for title, key in (('killer', 'killer'), ('level', 'level'), ('tester', 'who')) if deaths else ():
        counts = {}
        for e in deaths:
            k = str(e.get(key, '?'))
            counts[k] = counts.get(k, 0) + 1
        L.append('  by %s: %s' % (title, ', '.join('%s %d' % kv for kv in group(counts, 10))))
    rec = [e for e in deaths if 'hits' in e]
    if rec:
        # what killed: one hit or many (the helper's death record: the last 5 seconds, as a percent of the maximum health)
        def med(key):
            v = sorted(e.get(key) or 0 for e in rec)
            return v[len(v) // 2]
        one = sum(1 for e in rec if (e.get('biggestPct') or 0) >= 100)
        def secs(e):  # 'online' of the first run was the seconds since the login, not a player count
            return e.get('secsOnline', e.get('online'))
        quick = sum(1 for e in rec if secs(e) is not None and secs(e) <= 5)
        L.append('  last 5 s before the death (%d records): median %d hits, %d%% of the maximum health in all, the biggest hit '
                 '%d%%; %d deaths by one hit of 100%% or more, %d within 5 s of the login' % (
                     len(rec), med('hits'), med('damagePct'), med('biggestPct'), one, quick))
    anomalies = list(log['anomalies']) + list(run.get('anomalies', []))
    L.append('== Anomalies (%d)' % len(anomalies))
    by_rule = {}
    for a in anomalies:
        by_rule.setdefault(a.get('rule', '?'), []).append(a)
    for rule, rows in sorted(by_rule.items(), key=lambda kv: -len(kv[1])):
        L.append('%5dx %s; first: %s' % (len(rows), rule, json.dumps(rows[0], sort_keys=True)))
    L.append('== Lua errors the bots received (%d kinds)' % len(run.get('lua_errors', {})))
    for text, n in group(run.get('lua_errors', {})):
        L.append('%5dx %s%s' % (n, text, ctx('lua:' + text)))
    L.append('== Failure messages the bots received')
    for key, n in group(run.get('failures', {})):
        L.append('%5dx %s%s%s' % (n, key, ' (expected in play)' if key in EXPECTED else '', ctx('fail:' + key)))
    L.append('== Kicks and disconnects')
    for text, n in group(run.get('kicks', {})):
        L.append('%5dx %s%s' % (n, text, ctx('kick:' + text)))
    L.append('== Behaviours (tried / ok / failed / expected: cut short by the bot\'s own death, no cast through exhaustion or mana)')
    for name, b in sorted(run.get('behaviours', {}).items()):
        L.append('  %-10s %6d %6d %6d %6d' % (name, b.get('tried', 0), b.get('ok', 0), b.get('failed', 0),
                                              b.get('expected', 0)))
    h = run.get('helper')
    if h:
        # O579: how fast the helper answered the bots' numbered commands; a busy server shows here (answers over 4 s, late
        # ones) before it shows as "no helper answer" in the failures above
        slow = (list(h.get('slow') or []) + [0] * 5)[:5]
        L.append('== Helper answers (%d commands: %d answered, %d with no answer in time, %d late and dropped; seconds to answer: '
                 'under 1 %d, 1-2 %d, 2-4 %d, 4-8 %d, over 8 %d; slowest %.1f s)' % (
                     h.get('answered', 0) + h.get('lost', 0), h.get('answered', 0), h.get('lost', 0), h.get('late', 0),
                     slow[0], slow[1], slow[2], slow[3], slow[4], float(h.get('max_s', 0) or 0)))
    if run.get('keytest') or run.get('keytest_resets'):
        import tester_keystones as TK  # the per-node results of the keystone and mastery scenario (O249)
        L.extend(TK.report_lines(run.get('keytest') or [], run.get('keytest_resets') or []))
    if run.get('checks'):
        import tester_checks as TX  # the system checks, BUG lines first-class (O110)
        L.extend(TX.report_lines(run.get('checks') or []))
    cov = run.get('coverage')
    if cov:
        # short enough to paste: only what needs a look; the fine, out of scope and passive systems are counted
        L.append('== System coverage, what needs a look (tried / ok / errors; never reached)')
        fine, skipped, silent = 0, {}, []
        for system, c in sorted(cov.items()):
            tried, okn, err, why = c.get('tried', 0), c.get('ok', 0), c.get('errors', 0), c.get('why') or ''
            if tried and okn and not err:
                fine += 1
                continue
            if not tried and why.startswith(('out of scope', 'passive', 'closed test mode')):
                skipped.setdefault(why, []).append(system)
                continue
            if tried and not okn and not err and not c.get('refused', 0):
                silent.append(system)
                continue
            L.append('  %-22s %5d %5d %5d%s' % (system, tried, okn, err,
                                                '  never reached: ' + why if not tried and why else ''))
        # one line per reason: what bots cannot do stays visible, but short
        for why, names in sorted(skipped.items()):
            L.append('  never reached: %s: %s' % (why, ', '.join(names)))
        if silent:
            # sent, never answered and no log error: the request needs data the bot does not have (an item id, a
            # choice); a bug shows as a log error or a refusal
            L.append('  no answer, no error: %s' % ', '.join(silent))
        L.append('  (%d systems fine: not listed)' % fine)
        L.extend(proof_lines(cov))
    fx = run.get('effects')
    if fx:
        L.append('== Effects that did not hold (%d: the server answered, the effect was not there)' % len(fx))
        for e in fx[:40]:
            L.append('  FAIL %s %s: %s (%s)' % (e.get('effect'), e.get('step'), e.get('why'), e.get('bot')))
    keep = run.get('keep')
    if keep:
        L.append('== Bag keeping (sold %d items for %d gold in %d visits, equipped %d, dropped %d, helper wipes %d, '
                 'sell visits with nothing to sell %d)' % (
                     keep.get('sold_units', 0), keep.get('sold_gold', 0), keep.get('sell_visits', 0), keep.get('equipped', 0),
                     keep.get('dropped', 0), keep.get('wiped', 0), keep.get('nothing', 0)))
    text = '\n'.join(L) + '\n'
    diff = report_diff(previous, text, previous_title)
    if diff:
        # after the three header lines: what moved is the first thing the owner reads
        lines = text.split('\n')
        text = '\n'.join(lines[:3] + [''] + diff + lines[3:])
    return text


def proof_lines(cov):
    """the proof table: for every system the bots reached, what kind of proof there is (O584 item 15)
    REAL: an effect the bot saw (an effect scenario that held, a system check that passed); ANS: an answer, no effect checked;
    HELP: the helper's shortcut (teleport, item); fail: an answer without its effect or a failed check"""
    rows = []
    for system, c in sorted(cov.items()):
        real, ans, helped, failed = c.get('real', 0), c.get('ans', 0), c.get('help', 0), c.get('failed', 0)
        if real or ans or helped or failed:
            rows.append((system, real, ans, helped, failed, c.get('refused', 0), c.get('errors', 0)))
    if not rows:
        return []
    only = lambda i: sum(1 for r in rows if r[i] and not any(r[j] for j in (1, 2, 3) if j != i))
    L = ['== Proof by system (REAL: an effect the bot saw; ANS: an answer, no effect checked; HELP: the helper\'s shortcut)',
         '  %-24s %5s %5s %5s %5s %5s %5s' % ('system', 'real', 'ans', 'help', 'fail', 'refus', 'errs')]
    for r in rows:
        L.append('  %-24s %5d %5d %5d %5d %5d %5d' % r)
    L.append('  (%d systems reached: %d with REAL proof, %d with ANS only, %d with HELP only)' % (
        len(rows), sum(1 for r in rows if r[1]), only(2), only(3)))
    return L


# ------------------------------------------------------------------------------------------------ the fight a person plays (O663)
# O662 measured the bots at the pocket boss: the casters at 0.46-0.55 of class_dps_model's median, the melee classes at 0.03-0.09. The bot's
# fight loop (testers.py keep_alive) had two habits no player has: under 50 % health with a heal it cast NO attack at all (a bot hit every second
# healed every second and never hit back, the heal and the attack are two spell groups), and it never watched its mana (the Illusionist's
# spells cost 540-780, so a long fight ran dry and the bot stood still; a person drinks a mana potion). Both are the bot's, not the game's.
MANA_POTION_AT = 40    # percent mana under which a bot drinks a mana potion (a health potion first when the health is under HEAL_POTION_AT)
HEAL_POTION_AT = 40    # percent health under which the health potion goes first (testers.py keep_alive)
STATS_HEAD = 1 + 4 * 4 + 8      # 0xA0, u32 health, max health, free capacity, capacity, u64 experience (the level follows)
STATS_MANA = STATS_HEAD + 2 + 1 + 10   # level u16, level percent u8, 10 bytes (the experience rates), then u32 mana and u32 max mana
STATS_LEN = STATS_MANA + 8


def parse_stats(plain):
    """parse_stats_all without the health"""
    got = parse_stats_all(plain)
    return got and got[:2]


def parse_stats_all(plain):
    """(mana, max mana, max health) from the last player stats packet (0xA0) of a server message, else None. The packet is in the middle of a message, so every
    0xA0 byte is tried and one must read as a stats packet: health under its maximum, free capacity under capacity, mana under its maximum,
    a level of 1 to 5000 (cast_relay.py op_stats has the same layout)"""
    best = _stats_of(plain)
    return best and (best[4], best[5], best[1])


def parse_caps(plain):
    """O1327: (free capacity, capacity) in hundredths of an oz from the same packet, else None"""
    best = _stats_of(plain)
    return best and best[2:4]


def _stats_of(plain):
    best = None
    i = plain.find(b'\xa0')
    while i != -1:
        if i + STATS_LEN <= len(plain):
            hp, mhp, free, cap = struct.unpack_from('<IIII', plain, i + 1)
            level = struct.unpack_from('<H', plain, i + STATS_HEAD)[0]
            mana, mana_max = struct.unpack_from('<II', plain, i + STATS_MANA)
            if 0 < mhp <= 10 ** 7 and hp <= mhp and free <= cap and 1 <= level <= 5000 and 0 < mana_max <= 10 ** 7 and mana <= mana_max:
                best = (hp, mhp, free, cap, mana, mana_max)
        i = plain.find(b'\xa0', i + 1)
    return best


# ---------------------------------------------------------------- what the server draws on the map (O678)
# The packets a client turns into pictures and items on the floor: 0x83 magic effect (position, u16 effect: the engine sends a two byte id, O832), 0x85 distance effect (from, to, u8 missile),
# 0x6A add a thing to a tile and 0x6B update a thing of a tile (position, u8 stack place, u16 client id). A decrypted server message holds
# several packets and the bot reads none of them in order, so every lead byte is tried and a hit must read as a packet: positions on the floor
# of the box (the death tile of a loot burst, nine tiles each way), a known effect byte. The loot burst check (O678, tester_checks.py) sorts the
# stock flights of the loot explosion from the real landings with them.
WORLD_LEADS = (0x83, 0x85, 0x6A, 0x6B)


def _pos_in(box, x, y, z, slack=0):
    x0, y0, x1, y1, bz = box
    return z == bz and x0 - slack <= x <= x1 + slack and y0 - slack <= y <= y1 + slack


def scan_world(plain, box):
    """[(kind, a, b)] of a decrypted server message, in byte order: ('magic', (x, y, z), effect), ('distance', (x, y, z) from, (x, y, z) to, missile) as
    ('distance', from, (to, missile)), ('item', (x, y, z), client id) for 0x6A and 0x6B. `box` = (x0, y0, x1, y1, z): only packets whose positions lie in
    it (a distance effect: from and to within two tiles of it) are read"""
    out = []
    for i, byte in enumerate(plain):
        if byte not in WORLD_LEADS:
            continue
        if byte == 0x83 and i + 8 <= len(plain):
            x, y, z, effect = struct.unpack_from('<HHBH', plain, i + 1)
            if _pos_in(box, x, y, z):
                out.append(('magic', (x, y, z), effect))
        elif byte == 0x85 and i + 12 <= len(plain):
            x, y, z, tx, ty, tz, ani = struct.unpack_from('<HHBHHBB', plain, i + 1)
            if _pos_in(box, x, y, z, 2) and _pos_in(box, tx, ty, tz, 2):
                out.append(('distance', (x, y, z), ((tx, ty, tz), ani)))
        elif byte in (0x6A, 0x6B) and i + 9 <= len(plain):
            x, y, z, _place, cid = struct.unpack_from('<HHBBH', plain, i + 1)
            if _pos_in(box, x, y, z) and cid >= 100:
                out.append(('item', (x, y, z), cid))
    return out


COOLDOWN_RE = re.compile(rb'\xa4([\x00-\xff]{2})([\x00-\xff]{4})', re.S)


def scan_cooldowns(plain, first=256, last=444):
    """[(spell id, ms)] of the 0xA4 spell cooldown packets with a 16-bit id (src-patch 0079, feature 152) in a decrypted message: only ids of
    first..last and a time of 1 ms to 10 min, so a 0xA4 byte inside another packet is rarely read as one (O982 lot 9 reads the new spell ids)"""
    out = []
    for m in COOLDOWN_RE.finditer(plain):
        sid, ms = struct.unpack('<H', m.group(1))[0], struct.unpack('<I', m.group(2))[0]
        if first <= sid <= last and 0 < ms <= 600000:
            out.append((sid, ms))
    return out


class WorldTap:
    """the packets of the map a bot read since the tap began: events [(seconds, kind, a, b)] from scan_world in the arrival order of the messages,
    and ('cooldown', spell id, ms) of the 16-bit 0xA4 packets (scan_cooldowns, O982 lot 9; the box does not limit them)"""

    def __init__(self, box):
        self.box = tuple(box)
        self.events = []

    def feed(self, at, plain):
        for kind, a, b in scan_world(plain, self.box):
            self.events.append((at, kind, a, b))
        if b'\xa4' in plain:
            for sid, ms in scan_cooldowns(plain):
                self.events.append((at, 'cooldown', sid, ms))


def campaign_mana(mana, heal, healed):
    """Keep one heal available on a continuous walk. The stats packet predates this beat's cast."""
    if mana is None:
        return None
    cost = int((heal or {}).get('mana') or 0)
    return max(0, mana - cost * (2 if healed else 1))


def hold_attack(health, heal, heal_ready):
    """True when the bot spends this beat on its heal and not on an attack spell: under 50 % health with a heal spell that is ready (or was cast
    this beat). The heal and the attack are two spell groups with their own cooldowns: with the heal on cooldown the bot attacks, as a player does"""
    return bool(heal) and health < 50 and bool(heal_ready)


def heal_first_hold(health, first_at, heal, healed, potion_ready):
    """O684: True when the bot spends this beat on healing and not on an attack: its health is under `first_at` percent (0 = the rule is off) and the heal
    spell went this beat (`healed`) or the health potion is ready. With both on cooldown the attack goes, as a person's does"""
    return bool(first_at) and health is not None and health < first_at and bool((heal and healed) or potion_ready)


SCENARIO_HUNT = ('say', '!tester hunt')   # the last step of a coverage scenario (tester_scenarios.py): the helper's teleport back to the hunt


def scenario_hunt_step(resting, walking):
    """O990: what the bot does with a scenario's closing `!tester hunt`: 'rest' while the rest after a flee or a death is not over (the back
    rule, back_due, sends it back once its health and its shield's mana are up), 'walk' for a walking bot (the walk back is its `back` need,
    as after any errand), else 'say'. Live run 48918307807: 27 of 120 deaths came after that teleport, e.g. a Ranger fled on its mana at
    03:00:50, did its errands and was sent back by the scenario 93 s later at 17 % mana, and fled again within a second"""
    if resting:
        return 'rest'
    return 'walk' if walking else 'say'


def check_stay(place, held):
    """O992: the bot's `stay` after a check's io.go(place): True in the temple, and at the hunt while a check holds it (raid_mode, `held`).
    io.go('hunt') set stay False inside a held check: live run 48955050691, boss_copy_walk went to the hunt from the temple to make the copy
    (none in a protection zone), so the free-play back rule ran inside the fight and said `!tester hunt easier` three times (09:23:47,
    09:26:35, 09:30:47): the Ranger was teleported off its copy of Caelith, made 16 steps in 343 s and left it at 73 %"""
    return place == 'town' or bool(held)


DRAG_HOLD_HEALTH = 60   # O990: percent health at or above which a bot that drags a piece onto its paper doll holds its mana potions and shield


def drag_hold(quiet, health):
    """O990: True while a check drags a piece (tester_checks.wear_weapon sets bot.drag_quiet) and the health needs nothing: no mana potion and no
    mana shield cast then. The engine runs one item action at a time: a use or a move that comes inside the exhaust of a potion waits as the
    player's next action, and the next potion takes that slot (Game::playerUseWithCreature, setNextActionTask). Live run 48918307807: a
    shield Ranger drank mana potions in the temple every 1.1 s, the open of its backpack was dropped each time, and weapon 27199 was not worn
    in three gear-ups ("backpack not open, slot 0 held 27199")"""
    return bool(quiet) and health is not None and health >= DRAG_HOLD_HEALTH


def mana_potion_due(health, mana, mana_max, at=None):
    """True when the bot should drink a mana potion now: its mana is known, under `at` (MANA_POTION_AT; a mana shield bot passes
    SHIELD_MANA_POTION_AT, O983) percent, and the health does not need the potion (the health potion and the mana potion share one exhaust)"""
    if mana is None or not mana_max or health < HEAL_POTION_AT:
        return False
    return mana * 100 < (MANA_POTION_AT if at is None else at) * mana_max


def preset_rotation(row, level, names, by_name, base):
    """the rotation of a player who switched on Auto setup (O663): the preset of the class at the level from autorotation_data.lua (`row`: {'presets':
    [{'level', 'spells': [id]}], 'extras': [id], 'ultimate': id}), its spells first spell first, the class's ultimate ahead of them when it is ready, the attack
    spells no preset holds last. `names` {spell id: name}, `by_name` {name: spell of loadtest.parse_spells}; `base` is loadtest.rotation_for's list: its support
    spells (the pet, the rage) stay in front. The measured table the balance models rest on (class_dps_measured.csv) was cast by this rotation. -> the
    new list, or `base` when the class has no row or no spell of the preset can be told on the server"""
    if not row or not row.get('presets'):
        return base
    preset = None
    for p in row['presets']:
        if p['level'] <= level:
            preset = p
    if preset is None:
        return base
    ids = ([row['ultimate']] if row.get('ultimate') else []) + list(preset['spells']) + list(row.get('extras') or [])
    base_by_words = {s['words']: s for s in base}
    attack, seen = [], set()
    for sid in ids:
        s = by_name.get(names.get(sid))
        if s is None or s['words'] in seen or s['level'] > level or s['needlearn'] or s['params']:
            continue
        seen.add(s['words'])
        attack.append(dict(base_by_words.get(s['words']) or s, group=s['group']))
    if not attack:
        return base
    return [s for s in base if s['group'] == 'support'] + attack


# ------------------------------------------------------------------------------------------------ the rotation the helper builds (O665)
# O663 gave the bots the preset of Auto setup. The button does more than copy the preset (client game_helperrotation autorotation.lua A.select): the
# spells of the preset the character cannot cast are left out and the five are TOPPED UP from the other presets (the earlier ones newest first, then
# the later ones), then from the class's extras, never more than MAX_ROTATION; the area spells go first (an area spell casts on one monster too);
# the class's ultimate comes first when it can be cast. The bots have no line spell quests, so the Deadeye (Moonshard Rain, level 500), the Thief
# (Last Breath, level 500) and the Elementalist lost their strongest slot and cast 4 of the 5; a player's button fills it from an earlier preset.
MAX_ROTATION = 5   # A.MAX_SPELLS: attack spells in a rotation, the ultimate not counted

# The cadence. The bot looked at its spells four times a second and held a spell 0.1 s longer than its cooldown, so an attack went off every 2.25 s
# where the group cooldown is 2.0 s (the helper of the client casts the moment the group allows it, and the models rest on that: rotation_sim.py gap 2.0),
# 11 % of every class's spell damage. A spell is sent CAST_SLOP after its cooldown and the guard wakes up when the attack group is ready.
CAST_SLOP = 0.03      # seconds after a cooldown a spell is tried (a try a hair early only costs "You are exhausted.", an expected text)
CAST_WAIT_MAX = 3.0   # the longest a wandering bot waits for its own cast-time spell to end (the longest cast is 2 s, ChaosCasting maxMs 5000)


def cast_bar(text):
    """('start', ms) for the cast bar's start message of the bot's own cast-time spell (client opcode 231, ChaosCasting: {"action":"start","data":{"ms":1500,
    "id":..}}), ('end', 0) for its end message, None for any other text. The keys come in any order (the server writes them from a Lua table)"""
    if not text.startswith('{') or '"action":"' not in text or '"data"' not in text:
        return None
    try:
        msg = json.loads(text)
    except ValueError:
        return None
    if not isinstance(msg, dict) or not isinstance(msg.get('data'), dict):
        return None
    if msg.get('action') == 'start' and isinstance(msg['data'].get('ms'), int) and 'c' not in msg['data']:
        return ('start', msg['data']['ms'])
    if msg.get('action') == 'end' and 'c' not in msg['data']:
        return ('end', 0)
    return None
BEAT_MAX = 0.25       # the longest sleep of the guard loop
BEAT_MIN = 0.02       # the shortest


def beat_delay(now, ready):
    """seconds the guard sleeps: until the attack group is ready when that comes before the usual beat, else BEAT_MAX. `ready` is the bot's table of
    times; the attack group's key is 'attack'"""
    wait = ready.get('attack', 0) - now   # the attack group's time already holds CAST_SLOP (keep_alive)
    if 0 < wait < BEAT_MAX:
        return max(BEAT_MIN, wait)
    return BEAT_MAX


def load_area(path):
    """{spell id: True} of the area spells in autorotation_data.lua (`spells[id].area`), {} when the file cannot be read"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return {}
    _, _, tail = text.partition('  spells = {')
    return {int(m.group(1)): True for m in re.finditer(r'\[(\d+)\] = \{ name = "[^"]*", words = "[^"]*"[^\n]*? area = true', tail)}


def helper_rotation(row, level, names, by_name, base, area=None):
    """the rotation the Auto setup button writes for a character that can cast what `by_name` holds at `level`: the same arguments as `preset_rotation`
    plus `area` {spell id: True} (the `area` flag of autorotation_data.lua `spells`; none: no spell is area). The support spells of `base` stay in front.
    -> the new list, or `base` when the class has no row or no spell of it can be told on the server"""
    if not row or not row.get('presets'):
        return base
    index = None
    for i, p in enumerate(row['presets']):
        if p['level'] <= level:
            index = i
    if index is None:
        return base
    area = area or {}
    base_by_words = {s['words']: s for s in base}

    def castable(sid):
        s = by_name.get(names.get(sid))
        return s if s is not None and s['level'] <= level and not s['needlearn'] and not s['params'] else None

    ids, words = [], set()

    def add(sid):
        s = castable(sid)
        if s is not None and s['words'] not in words:
            words.add(s['words'])
            ids.append(sid)

    for sid in row['presets'][index]['spells']:
        add(sid)
    for j in list(range(index - 1, -1, -1)) + list(range(index + 1, len(row['presets']))):
        for sid in row['presets'][j]['spells']:
            if len(ids) < MAX_ROTATION:
                add(sid)
    for sid in row.get('extras') or []:
        if len(ids) < MAX_ROTATION:
            add(sid)
    ids = [i for i in ids if area.get(i)] + [i for i in ids if not area.get(i)]
    ultimate = row.get('ultimate')
    if ultimate and castable(ultimate) is not None and castable(ultimate)['words'] not in words:
        ids.insert(0, ultimate)
    attack = []
    for sid in ids:
        s = castable(sid)
        attack.append(dict(base_by_words.get(s['words']) or s, group=s['group']))
    if not attack:
        return base
    return [s for s in base if s['group'] == 'support'] + attack

