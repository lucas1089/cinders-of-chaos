#!/usr/bin/env python3
"""Tester bots run dungeons and raids like players (O809, server/README.md "Bots run dungeons and raids (O809)"; tests: tester_groupcontent_test.py).

The owner (2026-11-30): "Faça os bots fazerem dungeons e raids." Before this the group content had bot code only in the check runs (--checks /
--closed: tester_checks.py check_closed_dungeon, check_closed_raid, check_rift_walk, check_tower_walk, check_descent_walk, check_pocket_walk). The
walking run (O803, O804) now takes them up as a player does: a bot of the right level (with its party, or testers of its level it gathers, as the
Party Finder would) picks a dungeon of its level and a difficulty it can clear, a raid when enough testers of the level are in game, now and then a
rift, the Ember Descent, a Tower climb or a pocket boss. The runs themselves are the checks' own loops (walk, fight, retreat, loot, leave); this
file holds the pure parts testers.py uses round them:

  * read_config(): the numbers of the server files (dungeons in chaos_constants.lua, raid_config.lua, party_finder_config.lua classRoles,
    descent_balance_config.lua), the named defaults when a file or a number is missing
  * needs(): the score of the `grouprun` need the act loop adds to tester_explore.needs (hunters and social bots more often, a daily and a
    weekly cap per bot, a pause between two runs, never while resting, never a member of another bot's party)
  * pick_content(), pick_dungeon(), Ladder: what to run: the dungeon of its level, the difficulty by the ladder (start easy, one up after a
    clear, one down after a wipe) and the level margin of each difficulty; the raid only with enough free testers of its level
  * roles_of(), form_group(): the group: the leader's own party first, then free testers of the level, a tank and a healer by the class roles
    of party_finder_config.lua classRoles when the group has room for them
  * outcome(), wipe_cause(): cleared, wiped, abandoned or refused, and what killed the bots
  * the finding rules: an entrance refused with the level and the party right, a member not taken in, a run that cannot be finished, a boss
    stuck or reset with players inside (BossWatch), a reward not given or given twice, the cooldown / lockout not set or set wrong, a
    queue that matched a wrong level, a run left open, a time outside the model's band
  * new_stats(), record_run(), report_lines(): the section "Dungeons and raids (O809)"

Testers never take a real player's place: dungeons, raids, the group queue and the Party Finder take a tester only with the closed switch on
(testers_core.lua K.CLOSED_SYSTEMS), a tester bucket never starts while a player entry waits (dungeons_core.lua K.pick), the testers' raid has
its own slot (raid_config.lua testerSlot); the Tower, the Descent, rifts and pocket bosses take a tester only while `reserve` halls stay free for
the players (testers_core.lua K.soloRefusal). No tester run is ranked or recorded. RULES_TEXT says so in the report.

Standard library only.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')

# ------------------------------------------------------------------------------------------------ numbers
CONTENTS = ('dungeon', 'raid', 'rift', 'descent', 'tower', 'pocket')
LABELS = {'dungeon': 'Dungeon', 'raid': 'Raid', 'rift': 'Rift', 'descent': 'Ember Descent', 'tower': 'Infinity Tower', 'pocket': 'Pocket boss'}
CLOSED_ONLY = ('dungeon', 'raid')   # testers_core.lua K.CLOSED_SYSTEMS: a tester plays them only with the closed switch on
WEIGHTS = {'dungeon': 6.0, 'raid': 3.0, 'rift': 1.5, 'descent': 1.0, 'tower': 1.0, 'pocket': 1.0}   # how often each is picked when it can be
DAILY = {'dungeon': 5, 'raid': 2, 'rift': 3, 'descent': 1, 'tower': 2, 'pocket': 2}   # runs per bot and day, like a player's evening
WEEKLY = {'raid': 3}      # the raid keeps its progress for the week (raid_config.lua resetDay): a player raids a few times a week
PERSONA_RATE = {'hunter': 1.5, 'social': 1.5, 'explorer': 1.0, 'trader': 0.6}   # hunters and social bots run group content more often
GAP = 900.0               # seconds between two runs of one bot at a rate of 1 (a player hunts, sells and rests between runs)
MIN_HEALTH = 70           # percent: a bot under it rests first
GATHER_WAIT = 60.0        # seconds the leader waits for its members to finish what they do and come (a member that does not is left out)
DIFF_MARGIN = {1: 1.0, 2: 1.0, 3: 1.3, 4: 1.7, 5: 2.2, 6: 3.0}   # the level over the dungeon's a difficulty needs (tester_checks.DUNGEON_DIFF_MARGIN)
GROUP_AIMS = ((1, 0.25), (2, 0.4), (3, 0.2), (4, 0.1), (5, 0.05))   # the size a leader with no party aims at (solo is allowed, beta 2026-10-22)
RAID_BOTS = 2             # bots in one raid of the testers at most (tester_checks.RAID_PARTY: the raid loop plays a leader and one member)
TANKS = ('Juggernaut', 'Sentinel', 'Samurai')    # docs/CLASSES.md "Roles in a group" when classRoles is not readable
HEALERS = ('Illusionist', 'Iron Sage')
BOSS_STUCK = 120.0        # seconds a boss in a fight keeps its health with the bots at it: stuck (no damage reaches it)
BOSS_RESET = 30           # health points a boss gains between two looks with players inside: a reset
REWARD_TWICE = 5.0        # seconds: the same reward line twice within them is a reward given twice
EXAMPLES = 3
FINDINGS_MAX = 40

RULES_TEXT = ('testers never take a real player\'s place: dungeons, raids, the group queue and the Party Finder take a tester only with the '
              'closed switch on (testers_core.lua K.CLOSED_SYSTEMS), a tester bucket never starts while a player waits (dungeons_core.lua '
              'K.pick), the raid has the testers\' own slot (raid_config.lua testerSlot); the Tower, the Descent, rifts and pocket bosses take a '
              'tester only while the reserve halls stay free for players (testers_core.lua K.soloRefusal); no tester run is ranked or recorded')

DEFAULTS = {
    'dungeon': {'maxTime': 900, 'failCooldown': 300, 'cooldown': 0, 'cooldownOnSuccess': False, 'cooldownOnFail': True, 'soloWait': 5,
                'maxDifficulty': 6, 'progressNeeded': 85, 'model': (570.0, 822.0), 'source': 'defaults (chaos_constants.lua not read)'},
    'raid': {'minLevel': 800, 'minPlayers': 1, 'maxPlayers': 15, 'testerSlot': 3, 'source': 'defaults (raid_config.lua not read)'},
    'descent': {'room': (8.0, 60.0), 'source': 'defaults (descent_balance_config.lua not read)'},
    'pocket': {'alone': 300.0, 'source': 'boss_length_model.py: a pocket boss 300 s alone (O704)'},
    'roles': {},
}


# ------------------------------------------------------------------------------------------------ the server's numbers
def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def _num(text, name):
    text = re.sub(r'--[^\n]*', '', text or '')
    m = re.search(r'\b%s\s*=\s*(\d+(?:\.\d+)?)' % re.escape(name), text)
    return float(m.group(1)) if m else None


def _bool(text, name):
    text = re.sub(r'--[^\n]*', '', text or '')   # a Lua comment names the field too (beta_mode_config.lua: "enabled = true lifts ...")
    m = re.search(r'\b%s\s*=\s*(true|false)\b' % re.escape(name), text)
    return None if m is None else m.group(1) == 'true'


def dungeon_config(text):
    """the Chaos.dungeons block of chaos_constants.lua -> the numbers DEFAULTS['dungeon'] names; the run model of its comment ("the run model
    gives 9.5 minutes at difficulty 1 and 13.7 at 6") is the time band's middle"""
    out = dict(DEFAULTS['dungeon'])
    if not text:
        return out
    i = text.find('Chaos.dungeons = {')
    if i < 0:
        return out
    block = text[i:i + 12000]
    j = block.find('\n}')
    block = block[:j] if j > 0 else block
    for key, name in (('maxTime', 'maxTimeSeconds'), ('failCooldown', 'failCooldownSeconds'), ('cooldown', 'cooldownSeconds'),
                      ('soloWait', 'soloWaitSeconds'), ('maxDifficulty', 'maxDifficulty'), ('progressNeeded', 'progressNeeded')):
        v = _num(block, name)
        if v is not None:
            out[key] = int(v)
    for key, name in (('cooldownOnSuccess', 'cooldownOnSuccess'), ('cooldownOnFail', 'cooldownOnFail')):
        v = _bool(block, name)
        if v is not None:
            out[key] = v
    m = re.search(r'(\d+(?:\.\d+)?) minutes at difficulty 1 and (\d+(?:\.\d+)?) at 6', block)
    if m:
        out['model'] = (60.0 * float(m.group(1)), 60.0 * float(m.group(2)))
    out['source'] = 'chaos_constants.lua Chaos.dungeons'
    return out


def raid_config(text):
    out = dict(DEFAULTS['raid'])
    if not text:
        return out
    for key in ('minLevel', 'minPlayers', 'maxPlayers', 'testerSlot'):
        v = _num(text, key)
        if v is not None:
            out[key] = int(v)
    out['source'] = 'raid_config.lua'
    return out


def roles_config(text):
    """party_finder_config.lua classRoles -> {vocation id: [roles, the main one first]}"""
    out = {}
    if not text:
        return out
    i = text.find('classRoles')
    if i < 0:
        return out
    j = text.find('}\n', text.find('{', i))
    block = text[i:text.find('defaultRoles', i) if text.find('defaultRoles', i) > 0 else j]
    for m in re.finditer(r'\[(\d+)\]\s*=\s*\{([^}]*)\}', block):
        roles = re.findall(r'"([a-z]+)"', m.group(2))
        if roles:
            out[int(m.group(1))] = roles
    return out


def descent_config(text):
    out = dict(DEFAULTS['descent'])
    if not text:
        return out
    m = re.search(r'room1\s*=\s*\{[^\n]*?clear\s*=\s*\{(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\}', text)
    if m:
        out['room'] = (float(m.group(1)), float(m.group(2)))
        out['source'] = 'descent_balance_config.lua room1 clear'
    return out


def read_config(chaos=CHAOS):
    return {'dungeon': dungeon_config(_read(os.path.join(chaos, 'chaos_constants.lua'))),
            'raid': raid_config(_read(os.path.join(chaos, 'raid_config.lua'))),
            'roles': roles_config(_read(os.path.join(chaos, 'party_finder_config.lua'))),
            'descent': descent_config(_read(os.path.join(chaos, 'descent_balance_config.lua'))),
            'pocket': dict(DEFAULTS['pocket']),
            'beta': bool(_bool(_read(os.path.join(chaos, 'beta_mode_config.lua')), 'enabled'))}   # ChaosBetaMode lifts the dungeon cooldown


# ------------------------------------------------------------------------------------------------ the time bands of the models
def model_band(content, cfg, difficulty=1, rooms=None):
    """(low, high, source) seconds a run should take by the server's models, or None (no model: only the times are reported).
    Dungeon: the run model of chaos_constants.lua (9.5 minutes at difficulty 1, 13.7 at 6, straight between), half of it to the server's
    own limit (maxTimeSeconds); Descent: rooms x the room clear band of descent_balance_config.lua plus a minute of boons and walks; pocket
    boss: half to twice the 300 s of boss_length_model.py"""
    cfg = cfg or {}
    if content == 'dungeon':
        d = cfg.get('dungeon') or DEFAULTS['dungeon']
        lo1, hi6 = d.get('model') or DEFAULTS['dungeon']['model']
        k = (min(6, max(1, int(difficulty or 1))) - 1) / 5.0
        mid = lo1 + (hi6 - lo1) * k
        return (round(0.5 * mid), int(d.get('maxTime') or 900), '%s run model %.1f min at difficulty %d' % (d.get('source'), mid / 60.0, difficulty or 1))
    if content == 'descent' and rooms:
        d = cfg.get('descent') or DEFAULTS['descent']
        a, b = d['room']
        return (round(a * rooms), round(b * rooms + 60), '%s, %d room(s)' % (d.get('source'), rooms))
    if content == 'pocket':
        d = cfg.get('pocket') or DEFAULTS['pocket']
        return (round(d['alone'] / 2), round(d['alone'] * 2), d.get('source'))
    return None


# ------------------------------------------------------------------------------------------------ roles
def roles_of(cls, voc=None, cfg=None):
    """the roles of a class, the main one first: party_finder_config.lua classRoles by vocation id; docs/CLASSES.md "Roles in a group" by
    name when the id is not in it (Tank: Juggernaut, Sentinel, Samurai; Healer: Illusionist, Iron Sage); else dps"""
    table = (cfg or {}).get('roles') or {}
    if isinstance(voc, int) and voc in table:
        return list(table[voc])
    if cls in TANKS:
        return ['tank', 'dps']
    if cls in HEALERS:
        return ['healer', 'dps']
    return ['dps']


def main_role(cls, voc=None, cfg=None):
    return roles_of(cls, voc, cfg)[0]


# ------------------------------------------------------------------------------------------------ when a bot wants a run
def rate_of(persona):
    """runs a bot makes against the plain rate: the sum of its persona shares by PERSONA_RATE (hunters and social bots 1.5, traders 0.6)"""
    mix = (persona or {}).get('mix') or {}
    if not mix:
        return 1.0
    return round(sum(float(v) * PERSONA_RATE.get(k, 1.0) for k, v in mix.items()), 3)


def caps_left(done_day, done_week, persona):
    """{content: runs left today} by DAILY and WEEKLY, scaled by the bot's rate (at least 1 of each where the cap is not 0)"""
    rate = rate_of(persona)
    out = {}
    for c in CONTENTS:
        day = max(1, int(round(DAILY[c] * rate)))
        left = day - int((done_day or {}).get(c, 0))
        if c in WEEKLY:
            left = min(left, max(1, int(round(WEEKLY[c] * rate))) - int((done_week or {}).get(c, 0)))
        out[c] = max(0, left)
    return out


def needs(state, persona):
    """{'grouprun': (score, why)} for the walking run's act loop, or {} when the bot does not want a run now. state: health, resting, held
    (a member of another bot's run), member (a member, not the leader, of a party: it follows its leader), since_run (seconds since its last
    run, None: never), done_day, done_week ({content: runs}), level, free_near (free testers of its level in game), party (size of its party
    when it leads one), busy (a check, the keystones, the video or a party check holds it)"""
    s = dict(state or {})
    if s.get('held') or s.get('busy') or s.get('member') or s.get('resting'):
        return {}
    health = int(s.get('health', 100) or 0)
    if health < MIN_HEALTH:
        return {}
    rate = rate_of(persona)
    gap = GAP / max(0.3, rate)
    since = s.get('since_run')
    if since is not None and since < gap:
        return {}
    left = caps_left(s.get('done_day'), s.get('done_week'), persona)
    if not any(left.values()):
        return {}
    mix = (persona or {}).get('mix') or {}
    party = int(s.get('party') or 0)
    near = int(s.get('free_near') or 0)
    score = 18 + 22 * float(mix.get('hunter', 0.25)) + 22 * float(mix.get('social', 0.25)) + min(12.0, (since or gap * 2) / 300.0)
    score += 12 if party >= 2 else 4 * min(3, near)
    why = 'group content: %s, %s since its last run, %d run(s) left today (hunter %d %%, social %d %%)' % (
        'leads a party of %d' % party if party >= 2 else '%d free tester(s) of its level in game' % near,
        'never a run' if since is None else '%d min' % round(since / 60.0), sum(left.values()),
        round(100 * float(mix.get('hunter', 0))), round(100 * float(mix.get('social', 0))))
    return {'grouprun': (round(score, 2), why)}


# ------------------------------------------------------------------------------------------------ what to run
class Ladder:
    """the difficulty a bot plays a dungeon at, as a person climbs: 1 at first, one up after a clear, one down after a wipe, kept after a run
    it left (time, the second retreat). JSON-safe state: {str(dungeon id): {'at', 'clears', 'wipes'}}"""

    def __init__(self, state=None, top=6):
        self.state = state if state is not None else {}
        self.top = int(top or 6)

    def at(self, dungeon_id):
        return int((self.state.get(str(dungeon_id)) or {}).get('at', 1))

    def after(self, dungeon_id, outcome):
        row = self.state.setdefault(str(dungeon_id), {'at': 1, 'clears': 0, 'wipes': 0})
        if outcome == 'cleared':
            row['clears'] += 1
            row['at'] = min(self.top, row['at'] + 1)
        elif outcome == 'wiped':
            row['wipes'] += 1
            row['at'] = max(1, row['at'] - 1)
        return row['at']


def fits_difficulty(level, dungeon_level, difficulty):
    return int(level or 0) >= int(dungeon_level or 0) * DIFF_MARGIN.get(int(difficulty), 3.0)


def pick_difficulty(level, dg, ladder):
    """the difficulty for one dungeon: the ladder's, no higher than the one unlocked (`max`: a person unlocks the next by clearing one) and the
    highest the level margin allows; the Weekly Challenge's fixed one stands"""
    if dg.get('fixed'):
        return int(dg['fixed'])
    want = min(ladder.at(dg['id']) if ladder is not None else 1, int(dg.get('max') or 1))
    while want > 1 and not fits_difficulty(level, dg.get('level'), want):
        want -= 1
    return max(1, want)


def pick_dungeon(listing, level, ladder=None, busy=(), rng=None):
    """the dungeon a bot of `level` plays: of its level, not a Weekly Challenge, none another tester run holds now (`busy`: ids); the highest
    two of its level by their level, one of them at random (a person does the best one mostly). -> (dungeon, difficulty, why) or
    (None, None, why)"""
    ok = [d for d in listing or [] if isinstance(d, dict) and isinstance(d.get('id'), int) and not d.get('weekly')]
    fit = [d for d in ok if int(d.get('level') or 0) <= int(level or 0)]
    if not fit:
        low = min([int(d.get('level') or 0) for d in ok] or [0])
        return None, None, 'level %d: the lowest dungeon needs level %d' % (int(level or 0), low) if ok else 'no dungeon list'
    free = [d for d in fit if d['id'] not in set(busy or ())]
    if not free:
        return None, None, 'every dungeon of level %d holds a tester run now' % int(level or 0)
    free.sort(key=lambda d: (-int(d.get('level') or 0), d['id']))
    top = free[:2]
    dg = top[0] if rng is None or len(top) < 2 or rng.random() < 0.7 else top[1]
    diff = pick_difficulty(level, dg, ladder)
    return dg, diff, '%s (level %s) at difficulty %d: the ladder says %d, unlocked %s' % (
        dg.get('title') or dg['id'], dg.get('level'), diff, ladder.at(dg['id']) if ladder is not None else 1, dg.get('max') or 1)


def pick_content(state, persona, rng):
    """the content of one run: state = closed_on (the closed switch as the last probe read it; None: unknown), level, left ({content: runs
    left}), dungeon_fit (a dungeon of the level), raid (minLevel, minPlayers), free_raid (free testers of the raid's level), raid_busy (the
    testers' raid slot is taken), solo_ok ({content: bool}: no refusal known). -> (content, why) or (None, why)"""
    s = dict(state or {})
    mix = (persona or {}).get('mix') or {}
    left = s.get('left') or {}
    w = {}
    skip = []
    closed = s.get('closed_on')
    level = int(s.get('level') or 0)
    for c in CONTENTS:
        if left.get(c, 0) <= 0:
            skip.append('%s: the cap of the day or the week' % c)
            continue
        if c in CLOSED_ONLY and closed is not True:
            skip.append('%s: the closed switch is %s' % (c, 'off' if closed is False else 'unknown'))
            continue
        if c == 'dungeon' and not s.get('dungeon_fit'):
            skip.append('dungeon: none of level %d' % level)
            continue
        if c == 'raid':
            raid = s.get('raid') or {}
            need = int(raid.get('minLevel') or DEFAULTS['raid']['minLevel'])
            if level < need:
                skip.append('raid: level %d, the raid needs %d' % (level, need))
                continue
            if s.get('raid_busy'):
                skip.append('raid: the testers\' raid slot is taken')
                continue
            if int(s.get('free_raid') or 0) + 1 < int(raid.get('minPlayers') or 1):
                skip.append('raid: too few testers of its level in game')
                continue
        if (s.get('solo_ok') or {}).get(c) is False:
            skip.append('%s: refused at the last try' % c)
            continue
        weight = WEIGHTS[c]
        if c in ('dungeon', 'raid'):
            weight *= 0.6 + float(mix.get('social', 0.25)) * 2
        else:
            weight *= 0.6 + float(mix.get('hunter', 0.25)) * 2
        if c == 'raid':
            weight *= 1.0 + min(1.0, int(s.get('free_raid') or 0) / 2.0)
        w[c] = weight
    if not w:
        return None, '; '.join(skip) or 'nothing to run'
    total = sum(w.values())
    roll = rng.random() * total
    for c in CONTENTS:
        if c in w:
            roll -= w[c]
            if roll <= 0:
                return c, '%s (weight %.1f of %.1f)' % (LABELS[c], w[c], total)
    c = [c for c in CONTENTS if c in w][-1]
    return c, '%s (weight %.1f of %.1f)' % (LABELS[c], w[c], total)


# ------------------------------------------------------------------------------------------------ the group
def group_aim(rng, party=0):
    """the size a leader aims at: its party when it leads one, else a draw of GROUP_AIMS"""
    if party and party >= 2:
        return int(party)
    roll, acc = rng.random(), 0.0
    for size, p in GROUP_AIMS:
        acc += p
        if roll < acc:
            return size
    return GROUP_AIMS[-1][0]


def form_group(leader, cands, size, min_level=0, cfg=None, party=()):
    """the bots of one run: the leader, then its own party's members, then free testers of `min_level` or more, the nearest level first, a
    tank and a healer first when the group has three places or more. leader / cands: {'name', 'level', 'cls', 'voc'}.
    -> [{'name', 'level', 'cls', 'role'}] with the leader first"""
    lead = dict(leader)
    lead['role'] = main_role(lead.get('cls'), lead.get('voc'), cfg)
    out = [lead]
    size = max(1, int(size or 1))
    pool = [dict(c) for c in cands or [] if c.get('name') != lead.get('name') and int(c.get('level') or 0) >= int(min_level or 0)]
    for c in pool:
        c['role'] = main_role(c.get('cls'), c.get('voc'), cfg)
        c['all'] = roles_of(c.get('cls'), c.get('voc'), cfg)
    own = [c for c in pool if c['name'] in set(party or ())]
    rest = sorted([c for c in pool if c['name'] not in set(party or ())],
                  key=lambda c: (abs(int(c.get('level') or 0) - int(lead.get('level') or 0)), c['name']))
    taken = set()

    def take(c, role=None):
        if len(out) < size and c['name'] not in taken:
            taken.add(c['name'])
            out.append({'name': c['name'], 'level': c.get('level'), 'cls': c.get('cls'), 'role': role or c['role']})
    for c in own:
        take(c)
    if size >= 3:
        for want in ('tank', 'healer'):
            if any(r['role'] == want for r in out):
                continue
            c = next((c for c in rest if c['name'] not in taken and want in c['all']), None)
            if c is not None:
                take(c, want)
    for c in rest:
        take(c)
    return out


def roles_text(group):
    n = {}
    for r in group or []:
        n[r.get('role') or 'dps'] = n.get(r.get('role') or 'dps', 0) + 1
    return ', '.join('%d %s' % (n[k], k) for k in ('tank', 'healer', 'support', 'dps') if n.get(k))


# ------------------------------------------------------------------------------------------------ how a run ended
ATTACK_RE = re.compile(r'(?:due to an attack by|por um ataque de)\s+(?:an?\s+|um\s+|uma\s+)?(.+?)\.?\s*$', re.I)


def attacker_of(text):
    """the attacker of a damage line ("You lose 812 hitpoints due to an attack by a Dragon.") or None"""
    m = ATTACK_RE.search(str(text or ''))
    return m.group(1).strip()[:40] if m else None


def wipe_cause(attackers, boss=None):
    """the cause of a death in words: the boss, a named monster, or unknown (no damage line before it)"""
    names = [a for a in attackers or [] if a]
    if not names:
        return 'unknown (no damage line before the death)'
    last = names[-1]
    if boss and last.lower() == str(boss).lower():
        return 'the boss (%s)' % last
    return 'a monster (%s)' % last


def cleared(content, status, trace):
    t = trace or {}
    if content == 'dungeon':
        return bool(t.get('won'))
    if content == 'raid':
        return int(t.get('bosses') or 0) > 0 and int(t.get('killed') or 0) >= int(t.get('bosses') or 0)
    if content == 'pocket':
        return bool(t.get('won'))
    return status == 'pass'


def outcome(content, status, trace, deaths, inside):
    """'refused' (the run never took the bots in: no trace), 'cleared', 'wiped' (every bot inside died) or 'abandoned' (the time, the second
    retreat home, a walk blocked, a fight with no end)"""
    if not trace:
        return 'refused'
    if cleared(content, status, trace):
        return 'cleared'
    inside = max(1, int(inside or 1))
    if int(deaths or 0) >= inside or (inside == 1 and trace.get('died')):
        return 'wiped'
    return 'abandoned'


def left_why(trace):
    t = trace or {}
    if t.get('gone'):
        return 'retreated home (the second retreat, O659)'
    if t.get('stuck'):
        return 'the walk was blocked'
    return str(t.get('left') or 'the time of the run')[:60]


# ------------------------------------------------------------------------------------------------ the finding rules
REFUSAL_RULES = (   # (pattern of the server's refusal, the condition that makes it wrong, the finding)
    (re.compile(r'You need level|precisa de n[ií]vel', re.I), 'level', 'the entrance refused a tester whose level is right'),
    (re.compile(r'never mixed|nunca se misturam', re.I), 'party', 'the entrance called an all-tester group mixed'),
    (re.compile(r'Closed test mode is off', re.I), 'closed', 'the entrance said the closed mode is off while it reads on'),
)


def refusal_finding(text, level, need, all_testers=True, closed_on=None):
    """(kind, detail) when the server refused an entrance it should have taken (the level and the party right), else None"""
    t = str(text or '')
    for rx, cond, kind in REFUSAL_RULES:
        if not rx.search(t):
            continue
        if cond == 'level' and need is not None and int(level or 0) >= int(need):
            return kind, 'level %d, the content needs %d: "%s"' % (int(level or 0), int(need), t[:90])
        if cond == 'party' and all_testers:
            return kind, t[:110]
        if cond == 'closed' and closed_on is True:
            return kind, t[:110]
    return None


def member_findings(content, squad, trace):
    """a member of the run's group the run did not take in: the group had n bots, the run counts fewer inside"""
    t = trace or {}
    n = len(squad or [])
    if content not in ('dungeon', 'raid') or n < 2 or not t:
        return []
    inside = int(t.get('members') or 0)
    if 0 < inside < n:
        return [('a party member was not taken into the run', '%s: %d bot(s) went in, %d inside the run (%s)' % (
            content, n, inside, ', '.join(r['name'] for r in squad)))]
    return []


def stuck_findings(content, trace, fight_min=180.0, progress_needed=85):
    """a run that cannot be finished: a walk blocked at a door or a wall, the boss never coming after the unlock, a fight (a wave, a pack, a
    boss) with no kill and no damage for fight_min seconds"""
    t = trace or {}
    out = []
    if t.get('stuck'):
        out.append(('a run that cannot be finished: the way is blocked (a door that never opens?)', '%s at %s' % (content, tuple(t['stuck']))))
    if content == 'dungeon' and t.get('unlocked') and not t.get('won') and int(t.get('percent') or 0) >= int(progress_needed) \
            and not t.get('gone') and 'time' in str(t.get('left') or ''):
        out.append(('a run that cannot be finished: the boss never died or never came after the unlock', '%s, %d %% of the monsters dead' % (
            t.get('title') or content, int(t.get('percent') or 0))))
    if float(t.get('fought') or 0) >= fight_min:
        out.append(('a run that cannot be finished: a fight with no progress (a wave or a boss that never ends)', '%s: %d s at it' % (
            content, int(t['fought']))))
    return out


def fault_findings(content, trace):
    """the faults of the checks' own rules (dungeon_problems, raid_problems, the close) as findings; a run left open has its own kind"""
    out = []
    for f in (trace or {}).get('faults') or []:
        f = str(f)
        if 'still inside' in f:
            out.append(('a run left open after the bots left (the slot is not freed)', '%s: %s' % (content, f[:100])))
        elif 'a player may be in it' in f or 'must be the testers' in f:
            out.append(('the queue or the entrance put a tester with someone not of its group', '%s: %s' % (content, f[:100])))
        else:
            out.append(('a fault of the run (the checks\' rules)', '%s: %s' % (content, f[:100])))
    return out


def level_findings(content, squad, need):
    """the queue matched a tester under the content's level into the run"""
    out = []
    for r in squad or []:
        if need and int(r.get('level') or 0) < int(need):
            out.append(('the queue took a tester under the content\'s level', '%s needs %d, %s is %s' % (content, int(need), r.get('name'), r.get('level'))))
    return out


def reward_findings(content, result, before, after, xp, loot_lines, reward_lines):
    """a cleared run that gave nothing (no gold, no experience, no loot line) and the same reward line twice within REWARD_TWICE seconds.
    before / after: {'gold': bank + money, 'level'}; reward_lines: [(seconds, text)]"""
    out = []
    if result == 'cleared' and before and after and before.get('gold') is not None and after.get('gold') is not None:
        if int(after['gold']) <= int(before['gold']) and not int(xp or 0) and not int(loot_lines or 0):
            out.append(('a reward not given', '%s cleared: gold %d -> %d, no experience, no loot line' % (content, int(before['gold']), int(after['gold']))))
    seen = {}
    for t, text in sorted(reward_lines or []):
        last = seen.get(text)
        if last is not None and t - last <= REWARD_TWICE:
            out.append(('a reward given twice', '%s: "%s" twice in %.1f s' % (content, text[:80], t - last)))
            break
        seen[text] = t
    return out


REWARD_RE = re.compile(r'^(Boss chest of |Ba[uú] do chefe de |\+\d+ Conquest Tokens|You received? .*(?:reward|spoils)|Raid spoils)', re.I)
CHEST_RE = re.compile(r'^(?:Boss chest of|Ba[uú] do chefe de) (.+?): (\d+) gold', re.I)


def chest_findings(content, result, lines):
    """the boss chest of a generated dungeon (areagen.lua AG.giveChest: "Boss chest of NAME: N gold to your bank, ITEMS."): one line per bot and
    clear; a chest of no gold and no item is empty, two chest lines of one run were given twice. lines: the reward lines of one bot"""
    chests = [t for t in lines or [] if CHEST_RE.match(str(t))]
    out = []
    if len(chests) > 1:
        out.append(('a loot chest given twice', '%s: %d chest lines in one run: "%s"' % (content, len(chests), chests[0][:70])))
    for t in chests[:1]:
        m = CHEST_RE.match(t)
        rest = t[m.end():].strip(' .')
        items = rest.split(',', 1)[1].strip() if ',' in rest else ''   # " to your bank, ITEMS"
        if int(m.group(2)) == 0 and not items:
            out.append(('a loot chest empty', '%s: "%s"' % (content, t[:90])))
    if result != 'cleared' and chests:
        out.append(('a loot chest given for a run that was not cleared', '%s (%s): "%s"' % (content, result, chests[0][:70])))
    return out


def stage_text(content, a):
    """where the run is, in words, from the leader's newest helper answer of the content (`!tester dungeon | raid | tower | descent | pocket |
    rift`): queued, the monsters dead, the boss unlocked and its health, the raid's bosses, the floor or the room"""
    if not isinstance(a, dict) or a.get('err'):
        return 'on the way'
    if not a.get('inside'):
        return 'queued' if a.get('queued') else 'outside, on the way in'
    r = a.get('run') if isinstance(a.get('run'), dict) else {}
    parts = []
    if content == 'dungeon':
        parts.append('%d %% of the monsters dead' % int(r.get('percent') or 0))
        if r.get('unlocked'):
            parts.append('boss unlocked')
    elif content == 'raid':
        parts.append('%s of %s boss(es) slain' % (r.get('killed', 0), a.get('bosses', '?')))
        if r.get('trashLeft') is not None:
            parts.append('%s of the corridor left' % r['trashLeft'])
    elif content == 'tower' and r.get('floor') is not None:
        parts.append('floor %s' % r['floor'])
    elif content == 'descent' and (r.get('room') or r.get('depth')) is not None:
        parts.append('room %s' % (r.get('room') or r.get('depth')))
    if r.get('bossHp') is not None:
        parts.append('boss at %d %%' % int(r['bossHp']))
    return ', '.join(parts) or 'inside'


COOLDOWN_RE = re.compile(r'cooldown for dungeons\. Wait (\d+) minute', re.I)


def cooldown_finding(result, joined, text, cfg, beta=False):
    """the dungeon's cooldown after a run, from one queue try made right after it (the window's button, as a person tries again):
    a run that failed (wiped, abandoned) must set failCooldownSeconds when cooldownOnFail is on, a clear sets cooldownSeconds only when
    cooldownOnSuccess is on; a wait longer than the config is set wrong. beta: the beta mode lifts every dungeon cooldown (ChaosBetaMode)"""
    d = (cfg or {}).get('dungeon') or DEFAULTS['dungeon']
    m = COOLDOWN_RE.search(str(text or ''))
    if result == 'cleared':
        want = int(d.get('cooldown') or 0) if d.get('cooldownOnSuccess') else 0
    elif result in ('wiped', 'abandoned'):
        want = int(d.get('failCooldown') or 0) if d.get('cooldownOnFail') else 0
    else:
        return None
    if m is None:
        if joined and want > 0 and not beta:
            return ('the cooldown or lockout was not set', 'a %s dungeon run: the queue took the bot again at once (the config says %d s; '
                    'the beta mode lifts it: ChaosBetaMode dungeon_cooldown)' % (result, want))
        return None
    mins = int(m.group(1))
    if want <= 0:
        return ('the cooldown was set where the config sets none', 'after a %s run: "%s"' % (result, str(text)[:80]))
    if mins > (want + 59) // 60:
        return ('the cooldown was set wrong', 'after a %s run: %d minute(s), the config says %d s' % (result, mins, want))
    return None


def raid_week_finding(prev_killed, first_killed):
    """the raid keeps its progress for the week: a leader that slew n bosses and comes back the same week must find them slain"""
    if prev_killed is None or first_killed is None:
        return None
    if int(first_killed) < int(prev_killed):
        return ('the raid lost its progress of the week (lockout not kept)', '%d boss(es) slain before, the next run shows %d' % (
            int(prev_killed), int(first_killed)))
    return None


def time_finding(content, secs, band, result):
    """a cleared run that took a time outside the model's band"""
    if band is None or result != 'cleared' or not secs:
        return None
    lo, hi, src = band
    if secs < lo or secs > hi:
        return ('a run time outside the model\'s band', '%s cleared in %d s, the band is %d-%d s (%s)' % (content, int(secs), lo, hi, src))
    return None


class BossWatch:
    """a boss's health as the looks show it (percent, while the bots are inside): stuck = in a fight and not one point lost for BOSS_STUCK
    seconds; reset = BOSS_RESET points or more back between two looks while bots are inside and alive"""

    def __init__(self):
        self.hp = None
        self.since = None
        self.found = set()

    def feed(self, t, hp, fighting=True, wiped=False):
        """-> a finding (kind, detail) the first time a rule holds, else None"""
        if hp is None:
            self.hp, self.since = None, None
            return None
        hp = int(hp)
        out = None
        if self.hp is not None and hp - self.hp >= BOSS_RESET and not wiped and 'reset' not in self.found:
            self.found.add('reset')
            out = ('a boss reset with players inside', 'health %d %% -> %d %% between two looks' % (self.hp, hp))
        if self.hp is None or hp != self.hp or not fighting:
            self.since = t
        elif self.since is not None and t - self.since >= BOSS_STUCK and 'stuck' not in self.found:
            self.found.add('stuck')
            out = out or ('a boss stuck: no damage reaches it', 'health %d %% for %d s in a fight' % (hp, int(t - self.since)))
        self.hp = hp
        return out


# ------------------------------------------------------------------------------------------------ the report
def new_stats():
    return {'runs': {}, 'deaths': {}, 'rewards': {'gold': 0, 'xp': 0, 'loot': 0, 'levels': 0}, 'waits': [], 'skips': {}, 'findings': {},
            'picks': {}, 'roles': {}, 'closed_off': 0}


def _count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def run_key(content, difficulty=None):
    return '%s %s' % (content, difficulty) if content == 'dungeon' and difficulty else content


def record_run(stats, content, difficulty, result, secs, band=None, deaths=(), rewards=None, wait=None, title=None):
    """one run into the report: its result, time and band, the deaths by cause, the rewards, the queue wait"""
    row = stats['runs'].setdefault(run_key(content, difficulty), {'started': 0, 'cleared': 0, 'wiped': 0, 'abandoned': 0, 'refused': 0,
                                                                   'secs': [], 'band': None, 'titles': []})
    if result != 'refused':
        row['started'] += 1
        if secs:
            row['secs'].append(int(secs))
            del row['secs'][:-200]
    row[result] = row.get(result, 0) + 1
    if band is not None:
        row['band'] = [band[0], band[1], band[2]]
    if title and title not in row['titles'] and len(row['titles']) < 4:
        row['titles'].append(str(title)[:40])
    for cause in deaths or ():
        _count(stats['deaths'], str(cause)[:60])
    for k, v in (rewards or {}).items():
        if k in stats['rewards'] and v:
            stats['rewards'][k] += int(v)
    if wait is not None:
        stats['waits'].append(round(float(wait), 1))
        del stats['waits'][:-200]


def add_finding(stats, kind, detail, bot=''):
    f = stats['findings'].get(kind)
    if f is None:
        if len(stats['findings']) >= FINDINGS_MAX:
            return False
        f = stats['findings'][kind] = {'n': 0, 'examples': [], 'bots': []}
    f['n'] += 1
    if len(f['examples']) < EXAMPLES and detail not in f['examples']:
        f['examples'].append(str(detail)[:140])
    if bot and bot not in f['bots'] and len(f['bots']) < 8:
        f['bots'].append(bot)
    return True


def skip(stats, why):
    _count(stats['skips'], str(why)[:90])


def report_lines(stats):
    s = stats or new_stats()
    out = ['', 'Dungeons and raids (O809)', '-------------------------',
           'The walking run takes up group content as a player does (the checks\' own loops: walk on foot, enter together, fight, retreat, '
           'loot, leave). Testers and players: ' + RULES_TEXT + '.']
    runs = s.get('runs') or {}
    if not runs:
        out.append('No run was started.')
    else:
        out.append('%-22s %7s %7s %6s %9s %7s %8s  %s' % ('content', 'started', 'cleared', 'wiped', 'abandoned', 'refused', 'mean s', 'model band'))
        for key in sorted(runs, key=lambda k: (CONTENTS.index(k.split()[0]) if k.split()[0] in CONTENTS else 99, k)):
            r = runs[key]
            mean = '%d' % round(sum(r['secs']) / len(r['secs'])) if r.get('secs') else '-'
            band = '%d-%d s (%s)' % tuple(r['band']) if r.get('band') else 'no model: times only'
            name = LABELS.get(key.split()[0], key) + (' d' + key.split()[1] if len(key.split()) > 1 else '')
            out.append('%-22s %7d %7d %6d %9d %7d %8s  %s' % (name, r['started'], r['cleared'], r['wiped'], r['abandoned'], r['refused'], mean, band))
            if r.get('titles'):
                out.append('    %s' % ', '.join(r['titles']))
    if s.get('deaths'):
        out.append('Deaths in runs by cause: ' + '; '.join('%s %d' % (k, v) for k, v in sorted(s['deaths'].items(), key=lambda kv: -kv[1])[:8]))
    rw = s.get('rewards') or {}
    out.append('Rewards of the runs: %d gold, %d experience, %d loot line(s), %d level(s)' % (rw.get('gold', 0), rw.get('xp', 0), rw.get('loot', 0), rw.get('levels', 0)))
    waits = s.get('waits') or []
    if waits:
        out.append('Queue waits: %d, mean %.0f s, longest %.0f s' % (len(waits), sum(waits) / len(waits), max(waits)))
    if s.get('roles'):
        out.append('Roles in the groups: ' + ', '.join('%s %d' % kv for kv in sorted(s['roles'].items())))
    if s.get('skips'):
        out.append('Not started: ' + '; '.join('%s (%d)' % (k, v) for k, v in sorted(s['skips'].items(), key=lambda kv: -kv[1])[:8]))
    f = s.get('findings') or {}
    out.append('Findings of the runs: %s' % ('none' if not f else '%d kind(s)' % len(f)))
    for kind, row in sorted(f.items(), key=lambda kv: -kv[1]['n']):
        out.append('  %s: %d (%s)' % (kind, row['n'], ', '.join(row['bots'][:4])))
        for e in row['examples']:
            out.append('      %s' % e)
    return out
