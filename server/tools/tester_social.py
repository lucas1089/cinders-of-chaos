#!/usr/bin/env python3
"""Tester bots in parties and talking (O804, server/README.md "Bots in parties and talking (O804)"; tests: tester_social_test.py).

The owner (2026-11-30): "Faça também eles entrarem em party e conversarem." Before this the party behaviour was a random invite, join or
leave (loadtest.py party_step) and a message was a random word of loadtest.WORDS: nothing held a party together and nothing said fit the
moment. This file holds the pure parts testers.py uses for party life and talk; the packets and the walks stay in testers.py.

  * share_rule(): the shared experience rule of the server (data/scripts/chaos/party_xp_core.lua: two thirds of the highest level,
    30 tiles, 1 floor), read from the file; the stock engine numbers when the file is not there (named in the report)
  * level_window(), shares(), pick_partner(): a near tester of a level that shares, by distance and level gap
  * Parties: the run's parties as the bots see them (one per process): invites with their delivery, joins, leaves, the engine's leader
    handover (the first member to join), the end of a party; its events are the findings "an invite never reached the invited tester",
    and the counts of the report
  * needs(): the party and talk scores the act loop adds to tester_explore.needs (answer an invite, follow the leader, leave, look for a
    party, a word to a friend)
  * Talker, ChatCap: short pt-BR and English lines chosen by the moment and the bot's personality; one line per bot per GAP seconds on
    average, no line twice in a row, only short calls in a fight, the run's total capped (RATE a minute, the same line at most
    REPEAT_MAX times a minute over all bots)
  * reply_to(): the answer to a line another tester sent (a greeting, a party ask, a drop, a level, a death, a goodbye), after 1 to 6 s of
    typing, sometimes none
  * Deliveries: a private message or a party channel line that should reach a tester, and a line the server refused (muted, spam guard,
    channel not open): the findings of talk
  * parse_talk(), parse_channels(), parse_opened(), invite_seen(): what the client gets (0xAA creature speech, 0xAB channel list, 0xAC
    channel opened, the party shield 0x91 and the invite text)
  * report_lines(): the section "Parties and talk (O804)"

Standard library only.
"""
import math
import os
import random
import re
import struct

# ------------------------------------------------------------------------------------------------ numbers
GAP = 20.0               # seconds between two lines of one bot on average (a line opens a gap of 0.5 to 1.5 x GAP)
RATE = 60                # lines a minute over all bots of a run at most (100 bots must not flood the chat)
BURST = 10               # lines the run may say at once after a quiet spell
REPEAT_MAX = 3           # the same line over all bots within a minute
RECENT = 6               # lines a bot remembers: none of them again while its kind has another
REPLY_DELAY = (1.0, 6.0)  # seconds of "typing" before an answer
SESSION = (300.0, 1500.0)  # seconds a party lasts (seeded per party: 5 to 25 minutes)
SIZES = ((2, 0.55), (3, 0.3), (4, 0.15))   # the size a leader aims at (2 to 4, mostly 2)
MAX_SIZE = 4
NEAR = 30                # tiles on the same floor: a tester this near counts as near (the shared experience range)
FOLLOW = 4               # tiles: a member this near the leader is with it
FAR_FINDING = 60.0       # seconds a member may stay out of the share range of its leader before it is a finding
INVITE_SEEN = 15.0       # seconds an invite may take to reach the invited tester (its text or the leader's party shield)
INVITE_ANSWER = 60.0     # seconds the leader waits for a join, then it takes the invite back (0xA5)
JOIN_LOOK = 4.0          # seconds after a join before the helper's `party` is read
MISMATCH_LOOKS = 2       # looks in a row where the helper's member list differs from the bots' own view before it is a finding
LOOK_EVERY = 45.0        # seconds between two party looks of a leader (members, shared experience)
SHARE_GRACE = 90.0       # seconds of a party at its hunt before "shared experience off without a reason" can be a finding
REST_TOGETHER = 20.0     # seconds the party rests after a member fled or died
PM_WAIT = 15.0           # seconds a private message may take to arrive
PARTY_LINE_WAIT = 12.0   # seconds a party channel line may take to reach a member
REFUSE_WINDOW = 4.0      # seconds after a line in which a mute or a refusal of the server is that line's
PENDING_MAX = 400        # deliveries waited for at most (the oldest are dropped)
TRADE_GAP = 300.0        # seconds between two lines of one bot in the trade channel
PARTY_CHANNEL = 1        # CHANNEL_PARTY of the engine: the party's own channel, opened with 0x98
SHIELD_INVITED = 1       # SHIELD_WHITEYELLOW: the invited player sees it on the leader (0x91)

# talk types of the 10.98 protocol (the engine's TALKTYPE_*)
SAY, WHISPER, YELL, PRIVATE_FROM, PRIVATE_TO, CHANNEL_Y, CHANNEL_O = 1, 2, 3, 4, 5, 7, 8
PRIVATE_NP, PRIVATE_PN, BROADCAST, CHANNEL_R1, PRIVATE_RED_FROM, PRIVATE_RED_TO = 10, 12, 13, 14, 15, 16
MONSTER_SAY, MONSTER_YELL = 36, 37
SPELL, CHANNEL_MANAGER = 9, 6
# O823: the engine's sendCreatureSay writes the speaker's position for every type it sends, the NPC's answer (10) and a spell (9)
# included (the Unity core's live-checked Chat.cs: position for 1, 2, 3, 9, 10, 36, 37). The NPC answer was read as a private line
# with no position: its text was read 5 bytes early and lost, so the bots heard no NPC (1 NPC of 441 talked to, 111 silent greetings)
POS_TYPES = {SAY, WHISPER, YELL, SPELL, PRIVATE_NP, MONSTER_SAY, MONSTER_YELL}
CHANNEL_TYPES = {CHANNEL_MANAGER, CHANNEL_Y, CHANNEL_O, CHANNEL_R1}
PRIVATE_TYPES = {PRIVATE_FROM, PRIVATE_TO, PRIVATE_PN, PRIVATE_RED_FROM, PRIVATE_RED_TO, BROADCAST}

SHARE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'party_xp_core.lua')
STOCK_SHARE = {'num': 2, 'den': 3, 'range': 30, 'floors': 1, 'source': 'the stock engine rule (party_xp_core.lua not found)'}


# ------------------------------------------------------------------------------------------------ the shared experience rule
def share_rule(path=SHARE_FILE):
    """{num, den, range, floors, source} of ChaosPartyXpCore (K.LEVEL_NUM, K.LEVEL_DEN, K.RANGE, K.FLOORS); the stock engine numbers
    (party.cpp: two thirds, 30 tiles, 1 floor) when the file or a number is missing"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return dict(STOCK_SHARE)
    out = dict(STOCK_SHARE)
    m = re.search(r'K\.LEVEL_NUM\s*,\s*K\.LEVEL_DEN\s*=\s*(\d+)\s*,\s*(\d+)', text)
    r = re.search(r'K\.RANGE\s*=\s*(\d+)', text)
    fl = re.search(r'K\.FLOORS\s*=\s*(\d+)', text)
    if m and r and fl:
        out.update(num=int(m.group(1)), den=int(m.group(2)), range=int(r.group(1)), floors=int(fl.group(1)),
                   source='data/scripts/chaos/party_xp_core.lua')
    return out


def min_level(highest, rule=None):
    """K.minLevel: ceil(highest x num / den)"""
    rule = rule or STOCK_SHARE
    return int(math.ceil(highest * rule['num'] / float(rule['den'])))


def shares(levels, rule=None):
    """True when a party of these levels shares experience by the level rule"""
    levels = [int(v) for v in levels if v]
    return bool(levels) and min(levels) >= min_level(max(levels), rule)


def level_window(level, rule=None):
    """(lo, hi): the levels a tester of `level` shares with in a party of two"""
    rule = rule or STOCK_SHARE
    level = max(1, int(level))
    lo = min_level(level, rule)
    hi = level
    while min_level(hi + 1, rule) <= level:
        hi += 1
    return lo, hi


def in_range(a, b, rule=None):
    """the share range: both axes within `range` tiles, floors within `floors`"""
    rule = rule or STOCK_SHARE
    if not a or not b:
        return False
    return abs(a[0] - b[0]) <= rule['range'] and abs(a[1] - b[1]) <= rule['range'] and abs(a[2] - b[2]) <= rule['floors']


def tiles(a, b):
    """Chebyshev tiles on one floor; None on another floor or unknown"""
    if not a or not b or a[2] != b[2]:
        return None
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def region(p, size=64):
    return None if not p else '%d:%d:%d' % (p[0] // size, p[1] // size, p[2])


# ------------------------------------------------------------------------------------------------ partners
def pick_partner(me, others, rng, rule=None, prefer=None):
    """the tester to invite: `me` and every row of `others` are {name, level, pos (x, y, z) or None, hunt (an id or None), free (in no
    party, in no party check)}. A row is a candidate when it is free, its level shares with mine, and it is near: within NEAR tiles on
    my floor, in my region, or at the same hunt. The nearest of the best levels wins, with a little randomness; `prefer` (the name of
    a tester that asked me for a party) first when it is a candidate. -> name or None"""
    lo, hi = level_window(me.get('level') or 1, rule)
    rows = []
    for o in others or []:
        if not o.get('free') or o.get('name') == me.get('name'):
            continue
        lv = int(o.get('level') or 0)
        if not lo <= lv <= hi:
            continue
        d = tiles(me.get('pos'), o.get('pos'))
        same_hunt = me.get('hunt') is not None and me.get('hunt') == o.get('hunt')
        near = (d is not None and d <= NEAR) or (region(me.get('pos')) is not None and region(me.get('pos')) == region(o.get('pos'))) or same_hunt
        if not near:
            continue
        if prefer and o['name'] == prefer:
            return o['name']
        gap = abs(lv - int(me.get('level') or 1)) / float(max(1, me.get('level') or 1))
        score = (d if d is not None else NEAR) + 40 * gap + 6 * rng.random()
        rows.append((score, o['name']))
    if not rows:
        return None
    rows.sort()
    return rows[0][1]


def party_size(rng):
    """the size a new leader aims at"""
    r = rng.random()
    for size, p in SIZES:
        r -= p
        if r < 0:
            return size
    return SIZES[-1][0]


def session_length(rng):
    return round(SESSION[0] + (SESSION[1] - SESSION[0]) * rng.random(), 1)


# ------------------------------------------------------------------------------------------------ the run's parties
class Group:
    """one party as the bots see it: the leader, the members in join order, when it formed and ends"""

    def __init__(self, leader, now, ends, goal):
        self.leader = leader
        self.members = []
        self.created = now
        self.formed = None      # the first join
        self.ends = ends
        self.goal = goal
        self.max_size = 1
        self.share_on = False   # the leader switched shared experience on (0xA8)
        self.look_at = 0.0
        self.mismatch = 0
        self.far_since = {}     # member -> since when it is out of the share range
        self.rest_until = 0.0
        self.hunt_since = None  # the leader at its hunt with members (share findings wait SHARE_GRACE)
        self.share_off = 0      # looks in a row with the share off and no reason the helper sees

    def names(self):
        return [self.leader] + list(self.members)

    def size(self):
        return 1 + len(self.members)


class Parties:
    """the run's parties (one object per process). The events it returns go to the report (counts) and to the findings"""

    def __init__(self, stats=None, rng=None):
        self.groups = {}        # leader -> Group
        self.of = {}            # name -> leader of its group
        self.invites = {}       # (leader, member) -> {'at': t, 'seen': t or None}
        self.stats = stats if stats is not None else new_social()
        self.rng = rng or random.Random(4099)

    # -- reading
    def group_of(self, name):
        leader = self.of.get(name)
        return self.groups.get(leader) if leader else None

    def free(self, name):
        return name not in self.of

    def waiting_for(self, member, now):
        """the leaders whose invite reached `member` and still stands, the oldest first"""
        rows = [(v['at'], k[0]) for k, v in self.invites.items() if k[1] == member and v.get('seen') is not None
                and now - v['at'] <= INVITE_ANSWER]
        return [leader for _, leader in sorted(rows)]

    def invited(self, leader):
        return [k[1] for k in self.invites if k[0] == leader]

    # -- writing
    def invite(self, leader, member, now):
        """the leader sent 0xA3: the engine makes a party for a leader that had none"""
        p = self.stats['parties']
        if leader not in self.of:
            self.groups[leader] = Group(leader, now, now + session_length(self.rng), party_size(self.rng))
            self.of[leader] = leader
        self.invites[(leader, member)] = {'at': now, 'seen': None}
        p['invites'] += 1
        return self.groups[self.of[leader]]

    def seen(self, member, leader, now):
        inv = self.invites.get((leader, member))
        if inv is not None and inv.get('seen') is None:
            inv['seen'] = now
            return True
        return False

    def joined(self, member, leader, now):
        """the member's 0xA4 took (the helper lists it); -> the group"""
        g = self.groups.get(self.of.get(leader, leader))
        if g is None:
            return None
        self.invites.pop((leader, member), None)
        if member in self.of:
            return g
        g.members.append(member)
        self.of[member] = g.leader
        g.max_size = max(g.max_size, g.size())
        p = self.stats['parties']
        p['joins'] += 1
        if g.formed is None:
            g.formed = now
            p['formed'] += 1
        return g

    def left(self, name, now, why):
        """`name` left (a leave, a logout, the end of its session); the engine passes the lead to the first member and ends a party of
        one with no invite. -> ('handover', new leader) | ('ended', None) | ('left', None) | (None, None) when it was in no party"""
        leader = self.of.pop(name, None)
        if leader is None:
            return None, None
        g = self.groups.get(leader)
        p = self.stats['parties']
        p['leaves'][why] = p['leaves'].get(why, 0) + 1
        pending = [(k[1], v) for k, v in self.invites.items() if name == leader and k[0] == name]
        for k in [k for k in self.invites if (name == leader and k[0] == name) or k[1] == name]:
            self.invites.pop(k, None)
        if g is None:
            return 'left', None
        g.far_since.pop(name, None)
        if name == leader:
            if len(g.members) >= 2 or (g.members and pending):
                new = g.members.pop(0)
                del self.groups[leader]
                g.leader = new
                self.groups[new] = g
                for n in g.names():
                    self.of[n] = new
                for member, v in pending:
                    if member != new:
                        self.invites[(new, member)] = v
                p['handovers'] += 1
                return 'handover', new
            for n in g.members:
                self.of.pop(n, None)
            g.members = []
            self._end(g, now)
            return 'ended', None
        if name in g.members:
            g.members.remove(name)
        if not g.members and not self.invited(g.leader):
            self.of.pop(g.leader, None)
            self._end(g, now)
            return 'ended', None
        return 'left', None

    def _end(self, g, now):
        self.groups.pop(g.leader, None)
        if g.formed is not None:
            p = self.stats['parties']
            p['ended'] += 1
            p['size_sum'] += g.max_size
            p['dur_sum'] += max(0.0, now - g.formed)

    def expire(self, now, online):
        """the invites that are over: -> [(event, leader, member)]. 'unseen': the invite never reached a tester that stayed online
        (a finding); 'unanswered': it reached it and no join came in INVITE_ANSWER s (the leader takes it back: counted). A leader left
        alone with no invite and no member ends its party"""
        out = []
        p = self.stats['parties']
        for (leader, member), v in list(self.invites.items()):
            age = now - v['at']
            if v.get('seen') is None and age > INVITE_SEEN:
                self.invites.pop((leader, member))
                if online(member) and online(leader):
                    out.append(('unseen', leader, member))
                    p['unseen'] += 1
            elif v.get('seen') is not None and age > INVITE_ANSWER:
                self.invites.pop((leader, member))
                out.append(('unanswered', leader, member))
                p['unanswered'] += 1
        for g in list(self.groups.values()):
            if not g.members and not self.invited(g.leader):
                self.of.pop(g.leader, None)
                self._end(g, now)
        return out

    def compare(self, g, seen_leader, seen_members):
        """the helper's member list against the bots' own view; -> text of the difference after MISMATCH_LOOKS looks in a row, else None"""
        mine = set(g.names())
        theirs = set([seen_leader] if seen_leader else []) | set(seen_members or [])
        if mine == theirs and (not seen_leader or seen_leader == g.leader):
            g.mismatch = 0
            return None
        g.mismatch += 1
        if g.mismatch < MISMATCH_LOOKS:
            return None
        g.mismatch = 0
        extra, missing = sorted(theirs - mine), sorted(mine - theirs)
        bits = []
        if seen_leader and seen_leader != g.leader:
            bits.append('leader %s, the bots think %s' % (seen_leader, g.leader))
        if missing:
            bits.append('the helper does not list %s' % ', '.join(missing))
        if extra:
            bits.append('the helper lists %s the bots do not' % ', '.join(extra))
        return '; '.join(bits) or 'the lists differ'

    def far(self, g, positions, now, rule=None):
        """members out of the share range of the leader (other floor included) for over FAR_FINDING s: -> [(name, seconds, pos)] once each
        stay (the clock restarts after a report)"""
        lp = positions.get(g.leader)
        out = []
        for m in list(g.members):
            mp = positions.get(m)
            if lp is None or mp is None or in_range(lp, mp, rule):
                g.far_since.pop(m, None)
                continue
            since = g.far_since.setdefault(m, now)
            if now - since > FAR_FINDING:
                out.append((m, round(now - since), mp))
                g.far_since[m] = now
        return out


def leave_reason(g, now, levels, leader_online, rule=None):
    """why a party should end now, or None: its session is over, the levels no longer share, the leader is gone (the engine hands over;
    the bots see it when the leader logged out)"""
    if not leader_online:
        return 'the leader logged out'
    if now >= g.ends:
        return 'the session is over (%d min)' % round((g.ends - g.created) / 60.0)
    if levels and len(levels) >= 2 and not shares(levels, rule):
        return 'the level gap grew (%d to %d)' % (min(levels), max(levels))
    return None


def share_reason(look, rule=None):
    """(state, why) of one `!tester party` answer of a party of two or more: ('working', ''), ('off', why) where why names the members and
    the rule the helper sees (level, range, idle), or ('off', '') when it sees none"""
    if look.get('shareEnabled'):
        return 'working', ''
    if not look.get('shareActive'):
        return 'off', 'the leader has not switched it on'
    kinds = {}
    for p in look.get('problems') or []:
        kinds.setdefault(p.get('kind', '?'), []).append(p.get('name', '?'))
    names = {'level': 'level gap', 'range': 'distance', 'idle': 'inactivity'}
    return 'off', '; '.join('%s: %s' % (names.get(k, k), ', '.join(v[:3])) for k, v in sorted(kinds.items()))


# ------------------------------------------------------------------------------------------------ needs
def needs(state, persona):
    """{behaviour: (score, why)} of party life and talk, added to tester_explore.needs. state (all optional): role ('leader', 'member' or
    None), size, invite_from (a leader whose invite waits), leader_far (tiles to the leader, None on another floor), member_far (a member
    out of range), leave_why (leave_reason), near (testers near of a level that shares), others (testers online), friends (testers it
    partied with, online), since_look (seconds since the leader's last party look), at_hunt, resting (the party rests)"""
    m = (persona or {}).get('mix') or {'social': 0.25}
    social = float(m.get('social', 0.25))
    s = dict(state or {})
    out = {}
    role = s.get('role')
    if s.get('invite_from') and role is None:
        out['party'] = (92.0, 'an invite of %s waits: answers it' % s['invite_from'])
    elif role is not None and s.get('leave_why'):
        out['party'] = (86.0, 'leaves the party: %s' % s['leave_why'])
    elif role == 'member' and s.get('leader_far', 0) is None:
        out['party'] = (70.0, 'the leader is on another floor: back to the hunt, then to the leader')
    elif role == 'member' and (s.get('leader_far') or 0) > FOLLOW:
        out['party'] = (78.0 + min(15.0, s['leader_far'] / 4.0), 'the leader is %d tiles away: walks to it' % s['leader_far'])
    elif role == 'leader' and s.get('member_far'):
        out['party'] = (64.0, 'waits for %s, who fell back' % s['member_far'])
    elif role is not None:
        since = float(s.get('since_look') or 0)
        out['party'] = (10.0 + min(45.0, since / 2.0), 'in a party of %d: a look at it (members, shared experience), %d s since the last' % (
            int(s.get('size') or 2), since))
    elif int(s.get('near') or 0) > 0:
        out['party'] = (6.0 + 45.0 * social + (10.0 if s.get('at_hunt') else 0.0),
                        '%d testers near of a level that shares: looks for a party (social share %d %%)' % (s['near'], round(100 * social)))
    elif int(s.get('others') or 0) > 0:
        out['party'] = (2.0 + 12.0 * social, 'no tester near of its level: asks for a party (social share %d %%)' % round(100 * social))
    friends = int(s.get('friends') or 0)
    if friends:
        out['pm'] = (3.0 + 22.0 * social, 'a word to one of %d friends online' % friends)
    elif int(s.get('others') or 0) > 0:
        out['pm'] = (1.0 + 6.0 * social, 'a word to a tester near')
    return {k: (round(v, 2), why) for k, (v, why) in out.items()}


# ------------------------------------------------------------------------------------------------ talk
# short lines of players; {hunt} the hunt, {name} the other. No names of other games or servers, no offensive words
LINES = {
    'greet': {'pt': ['oi', 'eae', 'salve', 'opa, tudo certo?', 'eae {name}', 'fala {name}'],
              'en': ['hi', 'hey', 'yo', 'hey {name}', 'hello there']},
    'lf_party': {'pt': ['bora party?', 'alguem pra party?', 'lf party {hunt}', 'procurando party pra {hunt}', 'party {hunt}?'],
                 'en': ['lf party {hunt}', 'anyone party?', 'looking for party', 'party at {hunt}?']},
    'invite_ask': {'pt': ['bora party?', 'vamo de party {name}?', 'quer party?', 'chamo na party?'],
                   'en': ['party?', 'want to party {name}?', 'inviting you ok?']},
    'accept': {'pt': ['bora', 'fechou', 'entrei', 'valeu pelo convite', 'show'], 'en': ['sure', 'joined', 'ty', 'ok lets go']},
    'decline': {'pt': ['agora nao, vlw', 'to indo depot, depois', 'ja to de saida'], 'en': ['not now ty', 'maybe later', 'leaving soon sorry']},
    'pull': {'pt': ['puxa mais', 'pode puxar', 'puxa ai', 'mais bicho'], 'en': ['pull more', 'go pull', 'more mobs']},
    'no_pot': {'pt': ['to sem pot', 'acabou meu pot', 'pot acabando'], 'en': ['out of pots', 'low on pots', 'no pots']},
    'come_back': {'pt': ['volta aqui', 'cade vc?', 'vem {name}', 'espera a gente'], 'en': ['come back', 'where are you?', 'wait up']},
    'wait': {'pt': ['espera ai', 'calma ai', 'peraí'], 'en': ['wait', 'hold on', 'one sec']},
    'drop': {'pt': ['boa drop', 'olha a drop!', 'dropou coisa boa'], 'en': ['nice drop', 'good loot!', 'sweet drop']},
    'level': {'pt': ['upei', 'up!', 'upei aqui'], 'en': ['level up', 'lvl up!', 'dinged']},
    'death': {'pt': ['morri kkk', 'morri', 'rip eu'], 'en': ['died lol', 'rip me', 'i died']},
    'rest': {'pt': ['vamo descansar um pouco', 'respira ai', 'bora curar'], 'en': ['lets rest a bit', 'heal up first']},
    'depot': {'pt': ['vou depot', 'ja volto, depot', 'vou no depot rapidinho'], 'en': ['going depot', 'brb depot']},
    'leave': {'pt': ['vou sair da party, vlw', 'flw galera', 'boa hunt, to saindo'], 'en': ['leaving party ty', 'gg all', 'thanks for the hunt']},
    'bye': {'pt': ['flw', 'falou', 'tchau', 'ate mais'], 'en': ['bye', 'cya', 'later']},
    'friend': {'pt': ['eae, bora hunt depois?', 'como ta a hunt ai?', 'upou?', 'onde vc ta?'],
               'en': ['how is the hunt?', 'hunt later?', 'where are you?', 'any good drops?']},
    'trade': {'pt': ['vendo loot barato', 'compro pot', 'alguem vende pot?'], 'en': ['selling loot cheap', 'buying pots', 'anyone sell pots?']},
    # answers
    'greet_back': {'pt': ['oi', 'eae', 'opa', 'salve salve'], 'en': ['hi', 'hey', 'hello']},
    'yes_party': {'pt': ['bora', 'pode chamar', 'manda convite'], 'en': ['sure', 'invite me', 'ok']},
    'no_party': {'pt': ['agora nao', 'to de boa, vlw'], 'en': ['not now', 'no thanks']},
    'tip_pot': {'pt': ['tem no npc do templo', 'compra no shop', 'volta e compra'], 'en': ['shop has them', 'buy at the npc']},
    'grats': {'pt': ['parabens', 'boa!', 'gz'], 'en': ['gz', 'grats', 'nice']},
    'thanks': {'pt': ['vlw', 'valeu', 'tmj'], 'en': ['ty', 'thanks', 'thx']},
    'rip': {'pt': ['kkk', 'f', 'acontece'], 'en': ['rip', 'f', 'happens']},
    'bye_back': {'pt': ['flw', 'falou', 'vlw'], 'en': ['bye', 'cya', 'later']},
    'unsure': {'pt': ['nao sei', 'sei la', 'nao faco ideia'], 'en': ['no idea', 'not sure', 'dunno']},
    'ack': {'pt': ['kk', 'blz', 'ok', 'sim'], 'en': ['ok', 'lol', 'yeah', 'k']},
}
SHORT = {'pull', 'wait', 'come_back', 'no_pot', 'death', 'rest', 'ack', 'thanks', 'drop', 'level'}   # calls a person makes in a fight
REPLY_RULES = (   # (rule, answer kind): the first that matches the line
    (re.compile(r'\b(bora party|party\?|lf party|procurando party|want to party|anyone party|looking for party|quer party|chamo na party|'
                r'inviting you)', re.I), 'party'),
    (re.compile(r'\b(sem pot|acabou meu pot|pot acabando|out of pots|low on pots|no pots)\b', re.I), 'tip_pot'),
    (re.compile(r'\b(boa drop|olha a drop|dropou|nice drop|good loot|sweet drop)\b', re.I), 'grats'),
    (re.compile(r'\b(upei|up!|level up|lvl up|dinged|upou)\b', re.I), 'grats'),
    (re.compile(r'\b(morri|rip eu|died|rip me)\b', re.I), 'rip'),
    (re.compile(r'\b(flw|falou|tchau|ate mais|bye|cya|later|gg all|leaving party|saindo)\b', re.I), 'bye_back'),
    (re.compile(r'\b(parabens|gz|grats|boa!|valeu pelo convite)\b', re.I), 'thanks'),
    (re.compile(r'^(oi|eae|salve|opa|fala|hi|hey|yo|hello)\b', re.I), 'greet_back'),
    (re.compile(r'\?\s*$'), 'unsure'),
)


def fill(text, **kw):
    for k, v in kw.items():
        text = text.replace('{%s}' % k, str(v) if v else '')
    return re.sub(r'\s+', ' ', text).strip()


class ChatCap:
    """the run's chat budget over all bots: RATE lines a minute (a bucket of BURST), the same line at most REPEAT_MAX times a minute"""

    def __init__(self, rate=RATE, burst=BURST):
        self.rate, self.burst = float(rate), float(burst)
        self.tokens = float(burst)
        self.at = None
        self.same = {}   # line -> [times]
        self.dropped = 0

    def take(self, now, line=''):
        if self.at is not None:
            self.tokens = min(self.burst, self.tokens + (now - self.at) * self.rate / 60.0)
        self.at = now
        key = line.lower()
        times = [t for t in self.same.get(key, []) if now - t < 60.0]
        if self.tokens < 1.0 or (key and len(times) >= REPEAT_MAX):
            self.dropped += 1
            return False
        self.tokens -= 1.0
        if key:
            times.append(now)
            self.same[key] = times
            if len(self.same) > 500:
                self.same = {k: v for k, v in self.same.items() if v and now - v[-1] < 60.0}
        return True


class Talker:
    """what one bot says: its language (pt-BR mostly, seeded), its chattiness (the social share), its pace and its last lines"""

    def __init__(self, name, index, persona=None, seed=None):
        self.name = name
        self.rng = random.Random(seed if seed is not None else 26407 * (int(index) + 1))
        self.lang = 'pt' if self.rng.random() < 0.75 else 'en'
        self.social = float(((persona or {}).get('mix') or {}).get('social', 0.25))
        self.next_ok = 0.0
        self.trade_ok = 0.0
        self.recent = []
        self.queue = []          # (when, channel, to, kind, about): answers waiting for their typing time
        self.greeted = {}        # name -> when it greeted that tester
        self.friends = set()     # testers it partied with
        self.asked_by = None     # (name, when): a tester that asked it for a party
        self.last_line = None    # (channel, text) for the staff map

    def gap(self):
        return GAP * (0.5 + self.rng.random())

    def line(self, kind, now, fighting=False, cap=None, **kw):
        """the text of a line of `kind` when the bot may say one now, else None (its gap, a fight, the run's cap, no new line left)"""
        rows = LINES.get(kind)
        if not rows or now < self.next_ok:
            return None
        if fighting and kind not in SHORT:
            return None
        options = [fill(t, **kw) for t in rows[self.lang]]
        recent = self.recent[-min(RECENT, len(options) - 1):] if len(options) > 1 else []   # never the same line twice while another is left
        options = [t for t in options if t and t not in recent]
        if not options:
            return None
        text = self.rng.choice(options)
        if cap is not None and not cap.take(now, text):
            return None
        self.next_ok = now + self.gap()
        self.recent.append(text)
        del self.recent[:-RECENT]
        return text

    def may_greet(self, other, now, every=600.0):
        t = self.greeted.get(other)
        return t is None or now - t >= every

    def schedule(self, now, channel, to, kind, about=''):
        """an answer after its typing time (REPLY_DELAY)"""
        if len(self.queue) >= 4:
            return None
        when = round(now + REPLY_DELAY[0] + (REPLY_DELAY[1] - REPLY_DELAY[0]) * self.rng.random(), 3)
        self.queue.append((when, channel, to, kind, about))
        self.queue.sort()
        return when

    def due(self, now):
        """the answers whose typing time is over"""
        out = [q for q in self.queue if q[0] <= now]
        self.queue = [q for q in self.queue if q[0] > now]
        return out


def reply_to(text, channel, talker, mentioned=False, free=True, fits=True):
    """(kind, chance) of an answer to `text` heard in `channel` ('say', 'party', 'pm', 'trade'): a party ask gets yes when the bot is free
    and its level fits, else no; the chance grows with the social share, a private message and a mention; a plain line gets an `ack`
    seldom. None when nothing fits"""
    t = str(text or '').strip()
    if not t:
        return None
    kind = 'ack'
    for rx, k in REPLY_RULES:
        if rx.search(t):
            kind = k
            break
    if kind == 'party':
        kind = 'yes_party' if free and fits else 'no_party'
    chance = 0.3 + 0.5 * talker.social
    chance *= {'pm': 1.4, 'party': 1.1, 'say': 1.0 if mentioned else 0.55, 'trade': 0.25}.get(channel, 0.5)
    if kind == 'ack':
        chance *= 0.4
    return kind, round(min(0.95, chance), 3)


def answers(text, channel, talker, mentioned=False, free=True, fits=True):
    """the answer kind when the bot answers (the seeded chance), else None: sometimes no answer at all"""
    r = reply_to(text, channel, talker, mentioned, free, fits)
    if r is None:
        return None
    kind, chance = r
    return kind if talker.rng.random() < chance else None


ANSWER_KINDS = ('greet_back', 'yes_party', 'no_party', 'tip_pot', 'grats', 'thanks', 'rip', 'bye_back', 'unsure', 'ack', 'accept', 'decline')
ANSWER_TEXTS = {t.lower() for k in ANSWER_KINDS for lang in LINES[k].values() for t in lang}


def is_answer(text):
    """True for a line that is itself an answer: no answer to it (two bots would answer each other for ever)"""
    return str(text or '').strip().lower() in ANSWER_TEXTS


def rare_drop(text):
    """True for a loot line with a piece worth a word (a unique, a set piece, a legendary or a rare one)"""
    return re.search(r'^Loot of .*\b(unique|legendary|set|rare|mythic|ancient)\b', str(text or ''), re.I) is not None


# ------------------------------------------------------------------------------------------------ deliveries and refusals
REFUSALS = (
    ('muted', re.compile(r'You are (?:still )?muted|You have been muted|foi silenciado|est[aá] silenciado', re.I)),
    ('spam guard', re.compile(r'You may only place one offer|only one (?:offer|message)|too (?:many|fast)|wait a moment before', re.I)),
    ('channel not open', re.compile(r'not (?:in|a member of) (?:this|the) channel|channel (?:is )?(?:closed|not open)|You are not in a party', re.I)),
    ('not online', re.compile(r'(?:A player with this name|That player|Player \S+(?: \S+)*|\S+) is not online|n[aã]o est[aá] online', re.I)),
    ('level too low', re.compile(r'You (?:need|must) (?:to )?be (?:at least )?level \d+ to (?:speak|talk|send|use)', re.I)),
)


def refusal(text):
    """the kind of a server refusal of a line, else None"""
    for kind, rx in REFUSALS:
        if rx.search(str(text or '')):
            return kind
    return None


class Deliveries:
    """lines that should reach other testers: a private message (one receiver) and a party channel line (every member whose channel is
    open). due() names the ones that never came; `said` keeps each bot's last line for the refusals"""

    def __init__(self):
        self.pending = []   # [{'kind', 'from', 'to', 'text', 'at'}]
        self.said = {}      # bot -> (time, channel, text)

    def expect(self, kind, sender, receivers, text, now):
        for r in receivers:
            if r and r != sender:
                self.pending.append({'kind': kind, 'from': sender, 'to': r, 'text': text, 'at': now})
        del self.pending[:-PENDING_MAX]

    def spoke(self, sender, channel, text, now):
        self.said[sender] = (now, channel, text)

    def heard(self, receiver, sender, text, kind=None):
        for i, p in enumerate(self.pending):
            if p['to'] == receiver and p['from'] == sender and p['text'] == text and (kind is None or p['kind'] == kind):
                del self.pending[i]
                return True
        return False

    def due(self, now, online):
        """the deliveries over their wait: -> [row] of those whose sender and receiver stayed online (the others are dropped)"""
        out, keep = [], []
        for p in self.pending:
            wait = PM_WAIT if p['kind'] == 'pm' else PARTY_LINE_WAIT
            if now - p['at'] <= wait:
                keep.append(p)
            elif online(p['to']) and online(p['from']):
                out.append(p)
        self.pending = keep
        return out

    def refused(self, sender, server_text, now):
        """(kind, channel, line) when `server_text` refuses the line `sender` said a moment ago, else None"""
        kind = refusal(server_text)
        s = self.said.get(sender)
        if kind is None or s is None or now - s[0] > REFUSE_WINDOW:
            return None
        return kind, s[1], s[2]


# ------------------------------------------------------------------------------------------------ packets
def pstr(text):
    b = str(text).encode('latin-1', 'replace')
    return struct.pack('<H', len(b)) + b


def pkt_say(text):
    return b'\x96' + bytes([SAY]) + pstr(text)


def pkt_channel(channel, text):
    return b'\x96' + bytes([CHANNEL_Y]) + struct.pack('<H', channel) + pstr(text)


def pkt_pm(to, text):
    return b'\x96' + bytes([PRIVATE_TO]) + pstr(to) + pstr(text)


def pkt_open(channel):
    return b'\x98' + struct.pack('<H', channel)


PKT_CHANNELS = b'\x97'   # the channel list (the answer is 0xAB)
OWN_CHANNELS = (0, PARTY_CHANNEL)   # CHANNEL_GUILD and CHANNEL_PARTY: the engine makes them only while it builds the channel list (Chat::getChannelList)


def pkt_open_asked(channel):
    """what a bot sends to open `channel`: 0x98, and for the guild's and the party's own channel the channel list (0x97) first. The engine
    creates those two only while it builds the list for the player, so a 0x98 alone finds no channel and gets no 0xAC (O832, as a person's
    client asks the list before it opens one)"""
    return (PKT_CHANNELS if channel in OWN_CHANNELS else b'') + pkt_open(channel)
TEXT_OK = re.compile(rb'[\x20-\x7e\xa0-\xff]*')
NAME_OK = re.compile(rb'[A-Za-z][A-Za-z \'-]{1,29}')


def _str_at(buf, i, limit=255, rx=TEXT_OK):
    if i + 2 > len(buf):
        return None, i
    n = buf[i] | buf[i + 1] << 8
    if n > limit or i + 2 + n > len(buf) or not rx.fullmatch(buf, i + 2, i + 2 + n):
        return None, i
    return buf[i + 2:i + 2 + n].decode('latin-1'), i + 2 + n


def parse_talk(plain):
    """the creature speeches (0xAA) of a decrypted server message: [{name, level, type, channel, text}] (channel None unless a channel
    type). The layout of the engine's sendCreatureSay / sendToChannel / sendPrivateMessage: u32 statement, name, u16 level, u8 type, then a
    position (5 bytes) for say, whisper, yell and monsters, a u16 channel for the channel types, nothing for a private one; then the text"""
    out = []
    i = plain.find(b'\xaa')
    while i >= 0:
        j = i + 5
        name, j2 = _str_at(plain, j, 30, NAME_OK)
        row = None
        if name is not None and j2 + 3 <= len(plain):
            level = plain[j2] | plain[j2 + 1] << 8
            kind = plain[j2 + 2]
            k = j2 + 3
            channel = None
            if kind in POS_TYPES:
                k += 5
            elif kind in CHANNEL_TYPES:
                if k + 2 <= len(plain):
                    channel = plain[k] | plain[k + 1] << 8
                k += 2
            elif kind not in PRIVATE_TYPES:
                k = -1
            if k > 0:
                text, k2 = _str_at(plain, k)
                if text:
                    row = {'name': name, 'level': level, 'type': kind, 'channel': channel, 'text': text}
                    out.append(row)
                    i = plain.find(b'\xaa', k2)
                    continue
        i = plain.find(b'\xaa', i + 1)
    return out


def channel_of(row):
    """'say', 'party', 'pm', 'channel:<id>' or None (an NPC's private line, a monster) of a parse_talk row"""
    t = row.get('type')
    if t in (SAY, WHISPER, YELL):
        return 'say'
    if t in (PRIVATE_FROM, PRIVATE_RED_FROM):
        return 'pm'
    if t in CHANNEL_TYPES:
        return 'party' if row.get('channel') == PARTY_CHANNEL else 'channel:%s' % row.get('channel')
    return None


def parse_channels(plain):
    """{id: name} of the channel list (0xAB: u8 count, then u16 id and name each), {} when the message has none"""
    i = plain.find(b'\xab')
    while i >= 0:
        if i + 2 <= len(plain):
            count, j, got = plain[i + 1], i + 2, {}
            for _ in range(count):
                if j + 2 > len(plain):
                    break
                cid = plain[j] | plain[j + 1] << 8
                name, j = _str_at(plain, j + 2, 40, NAME_OK)
                if name is None:
                    break
                got[cid] = name
            if count and len(got) == count:
                return got
        i = plain.find(b'\xab', i + 1)
    return {}


def parse_opened(plain, asked):
    """the channel ids of `asked` the server opened (0xAC: u16 id, then the name)"""
    out = set()
    for cid in asked or ():
        if re.search(re.escape(b'\xac' + struct.pack('<H', cid)) + rb'[\x01-\x28]\x00[A-Za-z]', plain):
            out.add(cid)
    return out


def trade_channel(channels):
    """the id of a trade channel (a name with trade or advert), never the Help channel (Ember, its assistant, answers there and every
    line costs a call) nor a staff one; None when the server has none"""
    for cid, name in sorted((channels or {}).items()):
        n = name.lower()
        if ('trade' in n or 'advert' in n or 'troca' in n or 'comercio' in n) and 'help' not in n and 'ajuda' not in n:
            return cid
    return None


INVITE_RE = re.compile(r'^(.+?) (?:has invited you to (?:his|her|their|its) party|(?:te )?convidou (?:voc[eê] )?(?:para|pra) (?:a |sua )?party)', re.I)


def invite_seen(text):
    """the leader's name of an invite text, else None"""
    m = INVITE_RE.match(str(text or ''))
    return m.group(1).strip() if m else None


def shield_invited(plain, cid):
    """True when the message shows the creature `cid` with the invite shield (0x91: u32 id, u8 shield): a tester invited by it"""
    return bool(cid) and (b'\x91' + struct.pack('<I', cid) + bytes([SHIELD_INVITED])) in plain


# ------------------------------------------------------------------------------------------------ the run's table and the report
def new_social(rule=None):
    rule = rule or STOCK_SHARE
    return {'parties': {'invites': 0, 'joins': 0, 'formed': 0, 'ended': 0, 'size_sum': 0, 'dur_sum': 0.0, 'leaves': {}, 'handovers': 0,
                        'unseen': 0, 'unanswered': 0, 'declined': 0, 'refused_joins': 0},
            'hunt_s': 0.0, 'hunt_party_s': 0.0,
            'share': {'looks': 0, 'working': 0, 'off': {}},
            'lines': {}, 'heard': {}, 'replies': 0, 'refused': {}, 'capped': 0,
            'rule': '%d/%d of the highest level, %d tiles, %d floor (%s)' % (rule['num'], rule['den'], rule['range'], rule['floors'], rule['source']),
            'findings': {}}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def report_lines(social):
    """the section "Parties and talk (O804)" of the report (social: run.json `social`)"""
    if not social:
        return []
    p = social.get('parties') or {}
    out = ['== Parties and talk (O804)']
    ended = int(p.get('ended') or 0)
    out.append('  parties formed %d (ended %d): mean size %s, mean length %s; invites %d (never reached the tester %d, unanswered %d), joins %d,'
               ' joins the server refused %d, leader handovers %d' % (
                   p.get('formed', 0), ended, ('%.1f' % (p['size_sum'] / float(ended))) if ended else '-',
                   ('%.1f min' % (p['dur_sum'] / 60.0 / ended)) if ended else '-', p.get('invites', 0), p.get('unseen', 0),
                   p.get('unanswered', 0), p.get('joins', 0), p.get('refused_joins', 0), p.get('handovers', 0)))
    lv = p.get('leaves') or {}
    if lv:
        out.append('  leaves: ' + ', '.join('%s %d' % (k, lv[k]) for k in sorted(lv, key=lambda k: (-lv[k], k))))
    hs, hp = float(social.get('hunt_s') or 0), float(social.get('hunt_party_s') or 0)
    out.append('  hunting time in a party: %s of %.0f min' % (('%d %%' % round(100 * hp / hs)) if hs else '-', hs / 60.0))
    sh = social.get('share') or {}
    off = sh.get('off') or {}
    out.append('  shared experience working in %s of %d party looks (rule: %s)%s' % (
        ('%d %%' % round(100.0 * sh.get('working', 0) / sh['looks'])) if sh.get('looks') else '-', sh.get('looks', 0), social.get('rule', '?'),
        ('; off: ' + ', '.join('%s %d' % (k, off[k]) for k in sorted(off, key=lambda k: (-off[k], k))[:8])) if off else ''))
    ln, hd = social.get('lines') or {}, social.get('heard') or {}
    out.append('  lines said: %s; heard from other testers: %s; answers %d; held back by the run\'s cap %d' % (
        ', '.join('%s %d' % (k, ln[k]) for k in sorted(ln)) or 'none', ', '.join('%s %d' % (k, hd[k]) for k in sorted(hd)) or 'none',
        social.get('replies', 0), social.get('capped', 0)))
    rf = social.get('refused') or {}
    if rf:
        out.append('  lines the server refused: ' + ', '.join('%s %d' % (k, rf[k]) for k in sorted(rf, key=lambda k: (-rf[k], k))))
    fs = social.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
