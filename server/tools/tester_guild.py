#!/usr/bin/env python3
"""Tester bots in guilds and at war (O808, server/README.md "Bots in guilds and wars (O808)"; tests: tester_guild_test.py).

The owner (2026-11-30): "Faça os bots usarem guilds e entrarem em guerras." Before this only the closed checks touched guilds: two guilds
made by SQL before the login, one war declared, accepted and surrendered at once. This file holds the pure parts testers.py uses for the
guild life of the walking run; the packets, the walks and the SQL calls stay in testers.py.

How the server sees guilds (read from the files, not guessed):
  * a guild is founded, joined and left on the website (guild.lua: "Guilds are founded and joined on the website."): rows of `guilds`,
    `guild_ranks`, `guild_membership` and `guild_invites`; the engine reads a character's guild and rank at its login. The bots write the
    same rows the website writes (found / invite / join / leave / kick / rank) and the character it concerns logs out and in again
  * a tester may use only a tester guild ("Tester " name, every member a tester) and only while the closed switch is on
    (testers_core.lua K.guildBlocked); a guild of a tester and a player is never made. With the switch off the guild life is skipped and
    the report says why
  * war: guildwar_core.lua (declare by the leader or a vice-leader, minMembers 3 each, maxWars, pair cooldown, declare cooldown, the kill
    verdict); the testers fight each other only in a place made for PvP (K.pvpRefusal: closed switch and the same place); every such place
    (the Marches, the arena, the battleground, the siege) cancels the lethal hit, nobody dies there, and guildwar.lua counts a war kill only
    on a death: so a war between testers ends by surrender or by time, never by the frag limit (the report says so)

  * rules(): the numbers of guildwar_config.lua, guild_config.lua and guildboss_config.lua, the stock numbers when a file is missing
  * founder_score(), founders_wanted(), pick_invitee(), wants_join(): who founds, whom a leader invites (friends of O804 first), who joins
  * can(): the rank rules of the website and of guildwar_core.lua (invite, kick, promote, declare, accept, surrender, deposit, stake)
  * Guilds: the run's guilds as the bots see them (members and ranks, invites, wars), their events and the counts of the report
  * war_pairs(), declare_error(): two tester guilds of close strength that may fight (the core's rules in Python)
  * fight_targets(), pvp_refusal(): a foe is a member of an enemy guild of an active war, a tester, in the same PvP place, closed switch on
  * kill_verdict(), FragBook: the war kill rules of guildwar_core.lua, the kills the bots expect against the score the server shows
  * war_end_due(), surrender_due(): the end by the limit or the time (a finding when the server does not end it) and the surrender
  * findings: members_diff(), refusal_kind(), bank_moved(), in_hall_area(), skull_finding()
  * guild_line(): short guild channel lines (pt-BR mostly, seeded per bot) by the pace of tester_social.Talker
  * SQL: found_statements(), invite_statements(), join_statements(), leave_statements(), rank_statements(), clean_statements()
  * report_lines(): the section "Guilds and wars (O808)"

Standard library only.
"""
import os
import random
import re

import tester_closed as TCL
import tester_explore as TE
import tester_social as SOC

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')

# ------------------------------------------------------------------------------------------------ numbers
GUILD_MARK = 'Tester Guild '     # testers_core.lua K.GUILD_MARK: a tester guild's name, never in a broadcast
# tester words of the guilds the walking run founds (the closed checks keep Alfa and Bravo, tester_closed.GUILDS)
WORDS = ('Brasa', 'Cinza', 'Corvo', 'Ferro', 'Lobo', 'Vigia', 'Trovao', 'Pedra', 'Aurora', 'Ruina', 'Chama', 'Sombra')
NAME_RE = re.compile(r'^Tester Guild (%s)$' % '|'.join(WORDS))
BOT_RE = TCL.NAME_RE
MAX_GUILDS = 4           # guilds the run founds at most
PER_GUILD = 4            # online walking testers per guild founded (8 bots: 2 guilds, enough for one war)
SIZE = (3, 6)            # members a leader aims at (seeded per guild)
MAX_VICE = 2             # vice-leaders a guild names at most
PROMOTE_AFTER = 240.0    # seconds of membership before a member may be named vice-leader
LEAVE_PER_HOUR = 0.06    # chance an hour that a member leaves (a person leaves now and then)
KICK_PER_HOUR = 0.04     # chance an hour that a leader or vice-leader kicks a member
GUILD_GAP = 45.0         # seconds between two guild steps of one bot (a person opens the window now and then)
LOOK_EVERY = 120.0       # seconds between two looks of a bot at its guild window (members, ranks, bank)
MISMATCH_LOOKS = 2       # looks in a row where the window differs from the bots' own view before it is a finding
RELOG_LOOK = 6.0         # seconds after a login before the helper's view of the guild is read
INVITE_WAIT = 300.0      # seconds an invite waits for its answer, then the leader takes it back
WAR_SESSION = (480.0, 1200.0)   # seconds a war lasts in a run before the weaker side surrenders (seeded per war: 8 to 20 minutes)
WAR_FIGHT = 90.0         # seconds a member fights in the PvP place per war step
WAR_END_GRACE = 75.0     # seconds over the limit or the time before "the war did not end" is a finding (guildwar thinkSeconds 30)
STRENGTH_RATIO = 1.6     # two guilds whose strength (sum of member levels) differ by more than this do not fight
DEPOSIT = (1000, 5000)   # gold a member puts into the guild bank (bank.minDeposit and up)
BOSS_TRIES = 1           # guild boss runs per guild and run
HALL_GAP = 900.0         # seconds between two hall visits of one bot
CHANNEL = 0              # CHANNEL_GUILD of the engine: the guild's own channel, opened with 0x98
LINE_WAIT = 12.0         # seconds a guild channel line may take to reach a member
SKULLS = {0: 'none', 1: 'yellow', 2: 'green', 3: 'white', 4: 'red', 5: 'black', 6: 'orange'}
RANKS = {3: 'leader', 2: 'vice', 1: 'member'}
PLACES = ('arena', 'battleground', 'zone')   # the PvP places of the testers (blessings.lua pvpPlace): the Marches is `zone`

STOCK = {'war': {'enabled': True, 'rank': 2, 'stakeRank': 3, 'minLevel': 50, 'fragLimits': [10, 25, 50, 100, 200], 'durations': [6, 24, 72, 168],
                 'stakeMin': 100000, 'maxWars': 3, 'pairCooldownHours': 24, 'minMembers': 3, 'declareCooldown': 60, 'offerHours': 24,
                 'kills': {'minVictimLevel': 100, 'minLevelRatio': 0.5, 'sameVictimMinutes': 30, 'sameIp': True, 'sameAccount': True}},
         'bank': {'minDeposit': 1000, 'depositRank': 1, 'withdrawRank': 3},
         'hall': {'origin': (9216, 9216, 7), 'columns': 8, 'stride': 40, 'maxSlots': 64, 'level': 5},
         'boss': {'minLevel': 150}, 'source': 'the stock numbers (a config file was not found)'}


# ------------------------------------------------------------------------------------------------ the server's numbers
def _num(text, key, default):
    m = re.search(r'(?<![\w.])%s\s*=\s*(-?\d+(?:\.\d+)?)' % re.escape(key), text)
    if not m:
        return default
    v = m.group(1)
    return float(v) if '.' in v else int(v)


def _list(text, key, default):
    m = re.search(r'(?<![\w.])%s\s*=\s*\{([\d,\s]+)\}' % re.escape(key), text)
    return [int(v) for v in re.findall(r'\d+', m.group(1))] if m else list(default)


def _read(name, folder):
    try:
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def rules(folder=CHAOS):
    """the numbers the guild life plays by: guildwar_config.lua, guild_config.lua (bank, hall grid), guildboss_config.lua (minLevel); the
    stock numbers for a file that is missing (the `source` names what was read)"""
    out = {'war': dict(STOCK['war'], kills=dict(STOCK['war']['kills'])), 'bank': dict(STOCK['bank']), 'hall': dict(STOCK['hall']),
           'boss': dict(STOCK['boss'])}
    read = []
    w = _read('guildwar_config.lua', folder)
    if w is not None:
        read.append('guildwar_config.lua')
        wr = out['war']
        wr['enabled'] = re.search(r'enabled\s*=\s*false', w) is None
        for k in ('rank', 'stakeRank', 'minLevel', 'maxWars', 'pairCooldownHours', 'minMembers', 'declareCooldown', 'offerHours'):
            wr[k] = _num(w, k, wr[k])
        wr['fragLimits'] = _list(w, 'fragLimits', wr['fragLimits'])
        wr['durations'] = _list(w, 'durations', wr['durations'])
        m = re.search(r'stake\s*=\s*\{(.*?)\}', w, re.S)
        wr['stakeMin'] = _num(m.group(1), 'min', wr['stakeMin']) if m else wr['stakeMin']
        m = re.search(r'kills\s*=\s*\{(.*?)\n\t\}', w, re.S)
        if m:
            k = m.group(1)
            for key in ('minVictimLevel', 'minLevelRatio', 'sameVictimMinutes'):
                wr['kills'][key] = _num(k, key, wr['kills'][key])
            for key in ('sameIp', 'sameAccount'):
                wr['kills'][key] = re.search(r'%s\s*=\s*true' % key, k) is not None
    g = _read('guild_config.lua', folder)
    if g is not None:
        read.append('guild_config.lua')
        m = re.search(r'bank\s*=\s*\{(.*?)\}', g, re.S)
        if m:
            for k in ('minDeposit', 'depositRank', 'withdrawRank'):
                out['bank'][k] = _num(m.group(1), k, out['bank'][k])
        m = re.search(r'origin\s*=\s*\{x\s*=\s*(\d+),\s*y\s*=\s*(\d+),\s*z\s*=\s*(\d+)\}', g)
        if m:
            out['hall']['origin'] = tuple(int(v) for v in m.groups())
        for k in ('columns', 'stride', 'maxSlots'):
            out['hall'][k] = _num(g, k, out['hall'][k])
    b = _read('guildboss_config.lua', folder)
    if b is not None:
        read.append('guildboss_config.lua')
        out['boss']['minLevel'] = _num(b, 'minLevel', out['boss']['minLevel'])
    out['source'] = ', '.join(read) if read else STOCK['source']
    return out


# ------------------------------------------------------------------------------------------------ names
def guild_name(rng, taken):
    """a free tester guild name ("Tester Guild Brasa"), None when every word is taken"""
    free = [GUILD_MARK + w for w in WORDS if GUILD_MARK + w not in set(taken or ())]
    return rng.choice(free) if free else None


def is_run_guild(name):
    return bool(NAME_RE.match(str(name or '')))


# ------------------------------------------------------------------------------------------------ who founds, whom to invite, who joins
def founder_score(persona):
    """the leader-minded share of a bot: its social share, more for a bot whose main persona is social"""
    p = persona or {}
    mix = p.get('mix') or {}
    return round(float(mix.get('social', 0.25)) + (0.3 if p.get('main') == 'social' else 0.0), 3)


def founders_wanted(online, guilds):
    """how many more guilds the run may found now: one per PER_GUILD testers online (walking, free), at most MAX_GUILDS"""
    return max(0, min(MAX_GUILDS, int(online) // PER_GUILD) - int(guilds))


def may_found(persona, rank_among, wanted):
    """True for a bot that founds now: among the `wanted` most leader-minded of the free testers (rank_among 0 is the most)"""
    return wanted > 0 and rank_among < wanted and founder_score(persona) >= 0.2


def pick_invitee(candidates, rng, friends=(), met=()):
    """the tester a leader invites: free testers (in no guild, not held, walking), friends of O804 (partied with) first, then testers it met
    (greeted, near), then any; within a group the nearest level. candidates: [{name, level, free}] -> a name or None"""
    rows = [c for c in candidates or [] if c.get('free') and BOT_RE.match(c.get('name') or '')]
    if not rows:
        return None
    friends, met = set(friends or ()), set(met or ())

    def group(c):
        return 0 if c['name'] in friends else 1 if c['name'] in met else 2
    best = min(group(c) for c in rows)
    rows = [c for c in rows if group(c) == best]
    rows.sort(key=lambda c: c['name'])
    return rng.choice(rows)['name']


def wants_join(persona, rng, friend=False):
    """True when a bot takes an invite: more often a social bot and an invite of a friend"""
    p = 0.55 + 0.4 * float(((persona or {}).get('mix') or {}).get('social', 0.25)) + (0.15 if friend else 0.0)
    return rng.random() < min(0.95, p)


# ------------------------------------------------------------------------------------------------ rank rules
def can(action, rank, cfg=None, target_rank=None):
    """the rank rules: the website's (invite and kick by a leader or a vice-leader, a kick only of a lower rank, the leader names and
    unnames vice-leaders, the leader does not leave) and guildwar_core.lua's (declare, accept, decline, surrender: rank >= war.rank; a stake:
    stakeRank) and guild.lua's (deposit: bank.depositRank)"""
    cfg = cfg or STOCK
    rank = int(rank or 0)
    war = cfg['war']
    if action in ('invite',):
        return rank >= 2
    if action == 'kick':
        return rank >= 2 and target_rank is not None and int(target_rank) < rank
    if action in ('promote', 'demote'):
        return rank >= 3 and target_rank is not None and int(target_rank) < 3
    if action == 'leave':
        return 1 <= rank < 3
    if action in ('declare', 'accept', 'decline', 'surrender', 'cancel'):
        return rank >= int(war['rank'])
    if action == 'stake':
        return rank >= int(war['stakeRank'])
    if action == 'deposit':
        return rank >= int(cfg['bank']['depositRank'])
    if action == 'withdraw':
        return rank >= int(cfg['bank']['withdrawRank'])
    return False


# ------------------------------------------------------------------------------------------------ the run's guilds
class Guild:
    __slots__ = ('name', 'leader', 'members', 'joined', 'founded', 'goal', 'looks_off', 'bank', 'wars', 'boss_tries', 'hall', 'declared_at')

    def __init__(self, name, leader, now, goal):
        self.name, self.leader, self.founded, self.goal = name, leader, now, goal
        self.members = {leader: 3}   # name -> rank level (3 leader, 2 vice, 1 member)
        self.joined = {leader: now}
        self.looks_off = 0
        self.bank = None
        self.wars = []               # war ids it is part of
        self.boss_tries = 0
        self.hall = False
        self.declared_at = None

    def size(self):
        return len(self.members)

    def vices(self):
        return [n for n, r in self.members.items() if r == 2]


class War:
    __slots__ = ('id', 'a', 'b', 'status', 'declared', 'started', 'ends', 'frag', 'hours', 'stake', 'kills', 'session', 'reason', 'ended',
                 'over_since', 'defeats')

    def __init__(self, wid, a, b, now, frag, hours, session):
        self.id, self.a, self.b, self.declared = wid, a, b, now
        self.status, self.started, self.ends, self.ended, self.reason = 'pending', None, None, None, ''
        self.frag, self.hours, self.stake, self.session = frag, hours, 0, session
        self.kills = {a: 0, b: 0}       # the score the server shows
        self.defeats = {a: 0, b: 0}     # foes beaten in the PvP place (the place's own count, no death)
        self.over_since = None

    def enemy(self, guild):
        return self.b if guild == self.a else self.a if guild == self.b else None


class Guilds:
    """the guilds of the run as the bots see them (one per process): members and ranks, invites, wars; events go to `stats` (the report)"""

    def __init__(self, stats=None, rng=None, cfg=None):
        self.stats = stats if stats is not None else new_stats()
        self.rng = rng or random.Random(80808)
        self.cfg = cfg or STOCK
        self.guilds = {}     # name -> Guild
        self.of = {}         # bot -> guild name
        self.invites = {}    # bot -> (guild, at, by)
        self.wars = {}       # id -> War
        self.history = {}    # frozenset((a, b)) -> ended at (the pair cooldown)
        self.relog = {}      # bot -> why: a change of its rows it sees only after a new login

    def guild_of(self, name):
        g = self.of.get(name)
        return self.guilds.get(g) if g else None

    def rank_of(self, name):
        g = self.guild_of(name)
        return g.members.get(name, 0) if g else 0

    def founded(self, name, leader, now):
        g = self.guilds[name] = Guild(name, leader, now, SIZE[0] + self.rng.randint(0, SIZE[1] - SIZE[0]))
        self.of[leader] = name
        self.invites.pop(leader, None)
        self.stats['guilds']['founded'] += 1
        self.stats['guilds']['members'] += 1
        SOC.count(self.stats['ranks'], 'leader')
        self.relog[leader] = 'founded %s' % name
        return g

    def invite(self, guild, member, by, now):
        if self.of.get(member) or member in self.invites:
            return False
        self.invites[member] = (guild, now, by)
        self.stats['guilds']['invites'] += 1
        return True

    def invite_of(self, member, now):
        v = self.invites.get(member)
        if v and now - v[1] > INVITE_WAIT:
            self.invites.pop(member, None)
            self.stats['guilds']['invites_expired'] += 1
            return None
        return v

    def joined(self, member, guild, now):
        g = self.guilds.get(guild)
        self.invites.pop(member, None)
        if g is None or self.of.get(member):
            return False
        g.members[member] = 1
        g.joined[member] = now
        self.of[member] = guild
        self.stats['guilds']['joins'] += 1
        self.stats['guilds']['members'] += 1
        SOC.count(self.stats['ranks'], 'member')
        self.relog[member] = 'joined %s' % guild
        return True

    def declined(self, member):
        if self.invites.pop(member, None):
            self.stats['guilds']['declined'] += 1

    def left(self, member, why='leave'):
        """a member leaves or is kicked ('kick'); the leader does not leave (the guild stays with it)"""
        g = self.guild_of(member)
        if g is None or g.leader == member:
            return False
        g.members.pop(member, None)
        g.joined.pop(member, None)
        self.of.pop(member, None)
        self.stats['guilds']['kicks' if why == 'kick' else 'leaves'] += 1
        self.relog[member] = '%s %s' % ('kicked from' if why == 'kick' else 'left', g.name)
        return True

    def ranked(self, member, level):
        g = self.guild_of(member)
        if g is None or member == g.leader or level not in (1, 2):
            return False
        g.members[member] = level
        SOC.count(self.stats['ranks'], 'promoted to vice' if level == 2 else 'back to member')
        self.relog[member] = 'rank %s' % RANKS[level]
        return True

    def strength(self, guild, levels):
        g = self.guilds.get(guild)
        return sum(int(levels.get(n) or 0) for n in (g.members if g else ()))

    def busy_pair(self, a, b):
        return any({w.a, w.b} == {a, b} and w.status in ('pending', 'active') for w in self.wars.values())

    def open_wars(self, guild):
        return [w for w in self.wars.values() if guild in (w.a, w.b) and w.status in ('pending', 'active')]

    def war_of(self, guild):
        """the active war of a guild (the first), else None"""
        for w in self.wars.values():
            if w.status == 'active' and guild in (w.a, w.b):
                return w
        return None

    def offered(self, wid, a, b, now, frag, hours):
        w = self.wars[wid] = War(wid, a, b, now, frag, hours, WAR_SESSION[0] + (WAR_SESSION[1] - WAR_SESSION[0]) * self.rng.random())
        self.guilds[a].declared_at = now
        self.stats['wars']['declared'] += 1
        return w

    def accepted(self, wid, now, ends=None):
        w = self.wars.get(wid)
        if w is None or w.status != 'pending':
            return False
        w.status, w.started, w.ends = 'active', now, ends
        self.stats['wars']['accepted'] += 1
        return True

    def ended(self, wid, now, reason):
        w = self.wars.get(wid)
        if w is None or w.status in ('ended', 'declined', 'cancelled', 'expired'):
            return False
        was = w.status
        w.status, w.ended, w.reason = 'ended' if was == 'active' else reason, now, reason
        self.history[frozenset((w.a, w.b))] = now
        if was == 'active':
            SOC.count(self.stats['wars']['ended'], reason)
        else:
            SOC.count(self.stats['wars']['offers_closed'], reason)
        return True


# ------------------------------------------------------------------------------------------------ war pairing and the declare rules
def declare_error(info, cfg=None):
    """guildwar_core.lua C.declareError for what the bots know: rank, both sizes, the pair busy, the pair cooldown, the wars of both, the
    declare cooldown, a stake. -> the reason (English, short) or None"""
    war = (cfg or STOCK)['war']
    if not war.get('enabled', True):
        return 'closed'
    if int(info.get('rank') or 0) < int(war['rank']):
        return 'rank'
    if info.get('target') == info.get('guild'):
        return 'itself'
    if int(info.get('members') or 0) < int(war['minMembers']) or int(info.get('targetMembers') or 0) < int(war['minMembers']):
        return 'members'
    if info.get('pairBusy'):
        return 'pair busy'
    if info.get('pairCooldown'):
        return 'pair cooldown'
    if int(info.get('wars') or 0) >= int(war['maxWars']) or int(info.get('targetWars') or 0) >= int(war['maxWars']):
        return 'max wars'
    since = info.get('sinceLastDeclare')
    if since is not None and since < float(war['declareCooldown']):
        return 'declare cooldown'
    if int(info.get('stake') or 0) > 0 and int(info.get('rank') or 0) < int(war['stakeRank']):
        return 'stake rank'
    if int(info.get('level') or 0) < int(war.get('minLevel') or 0):
        return 'level'
    return None


def declare_info(reg, guild, target, now, rank, level):
    """the facts declare_error weighs, from the bots' own view"""
    g, t = reg.guilds.get(guild), reg.guilds.get(target)
    ended = reg.history.get(frozenset((guild, target)))
    cool = float(reg.cfg['war']['pairCooldownHours']) * 3600.0
    return {'guild': guild, 'target': target, 'rank': rank, 'level': level, 'members': g.size() if g else 0,
            'targetMembers': t.size() if t else 0, 'pairBusy': reg.busy_pair(guild, target),
            'pairCooldown': ended is not None and now - ended < cool, 'wars': len(reg.open_wars(guild)),
            'targetWars': len(reg.open_wars(target)), 'sinceLastDeclare': None if g is None or g.declared_at is None else now - g.declared_at}


def war_pairs(reg, levels, now, rank_of_guild=None):
    """[(declarer, target)] of tester guilds that may fight now: both at least minMembers, no war or offer between them, no pair cooldown,
    room for a war on both sides; pairs of close strength (sum of the member levels within STRENGTH_RATIO), closest first"""
    war = reg.cfg['war']
    names = sorted(n for n, g in reg.guilds.items() if g.size() >= int(war['minMembers']) and len(reg.open_wars(n)) < int(war['maxWars']))
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if reg.busy_pair(a, b):
                continue
            ended = reg.history.get(frozenset((a, b)))
            if ended is not None and now - ended < float(war['pairCooldownHours']) * 3600.0:
                continue
            sa, sb = reg.strength(a, levels), reg.strength(b, levels)
            if min(sa, sb) <= 0 or max(sa, sb) > STRENGTH_RATIO * min(sa, sb):
                continue
            out.append((abs(sa - sb) / float(max(sa, sb)), a, b))
    out.sort()
    return [(a, b) for _, a, b in out]


def war_terms(cfg=None):
    """the terms a tester guild offers: the smallest frag limit, the shortest duration, no gold at stake (a run lasts minutes)"""
    war = (cfg or STOCK)['war']
    return {'fragLimit': min(war['fragLimits']), 'hours': min(war['durations']), 'stake': 0}


# ------------------------------------------------------------------------------------------------ the fight: targets and kills
def pvp_refusal(a_tester, b_tester, closed_on, a_place, b_place):
    """testers_core.lua K.pvpRefusal: 'mixed' (a tester and a player), 'closed-off', 'no-place' (not both in the same PvP place) or None"""
    if bool(a_tester) != bool(b_tester):
        return 'mixed'
    if not a_tester:
        return None
    if closed_on is not True:
        return 'closed-off'
    if not a_place or not b_place or a_place != b_place:
        return 'no-place'
    return None


def fight_targets(me, foes, enemies, closed_on):
    """the foes a war member may attack: [{name, x, y, z, hp, place, tester}] -> the ones that are members of an enemy guild of an active
    war, testers, in the bot's own PvP place with the closed switch on; nearest first. A player, a tester of no enemy guild, a foe outside
    the place: never"""
    me = me or {}
    pos = me.get('pos')
    out = []
    for f in foes or []:
        name = f.get('name')
        if name not in set(enemies or ()):
            continue
        if not BOT_RE.match(name or '') or f.get('tester') is False:
            continue
        if pvp_refusal(True, f.get('tester', True), closed_on, me.get('place'), f.get('place', me.get('place'))):
            continue
        d = None
        if pos and all(k in f for k in ('x', 'y')):
            d = max(abs(int(f['x']) - int(pos[0])), abs(int(f['y']) - int(pos[1])))
        out.append((d if d is not None else 9999, name, f))
    out.sort(key=lambda r: (r[0], r[1]))
    return [f for _, _, f in out]


def kill_verdict(k, war, cfg=None):
    """guildwar_core.lua C.killVerdict: (counted, reason) of a war kill. k: killerGuild, victimGuild, killerAccount, victimAccount,
    killerIp, victimIp, killerLevel, victimLevel, at, lastCounted; war: a War (or a dict with status, a, b, ends)"""
    rules_ = (cfg or STOCK)['war']['kills']
    status = getattr(war, 'status', None) if not isinstance(war, dict) else war.get('status')
    if status != 'active':
        return False, 'no war'
    a, b = (war.a, war.b) if not isinstance(war, dict) else (war.get('a'), war.get('b'))
    sides = {a, b}
    if k.get('killerGuild') not in sides or k.get('victimGuild') not in sides or k.get('killerGuild') == k.get('victimGuild'):
        return False, 'no war'
    ends = war.ends if not isinstance(war, dict) else war.get('ends')
    if ends and (k.get('at') or 0) >= ends:
        return False, 'war over'
    if rules_.get('sameAccount') and k.get('killerAccount') and k.get('killerAccount') == k.get('victimAccount'):
        return False, 'same account'
    if rules_.get('sameIp') and k.get('killerIp') and k.get('killerIp') == k.get('victimIp'):
        return False, 'same IP'
    vl, kl = int(k.get('victimLevel') or 0), int(k.get('killerLevel') or 0)
    if vl < int(rules_.get('minVictimLevel') or 0) or vl < kl * float(rules_.get('minLevelRatio') or 0):
        return False, 'low level'
    last = k.get('lastCounted')
    if last is not None and (k.get('at') or 0) - last < float(rules_.get('sameVictimMinutes') or 0) * 60.0:
        return False, 'repeat'
    return True, 'ok'


def war_kill_expected(place):
    """a beaten foe is a war kill only where it dies: every PvP place of the testers cancels the lethal hit (a defeat), so none is"""
    return place not in PLACES and place is not None


class FragBook:
    """the kills the bots expect to count, per war and side, against the score the server shows"""

    def __init__(self):
        self.expected = {}   # (war id, guild) -> counted kills the bots expect
        self.last = {}       # (war id, victim) -> time of the last counted kill (the repeat rule)

    def kill(self, war, killer_guild, victim, k, cfg=None):
        """a kill the bots saw (a death of an enemy member outside a PvP place): its verdict, counted into the expectation"""
        k = dict(k, killerGuild=killer_guild, lastCounted=self.last.get((war.id, victim)))
        counted, why = kill_verdict(k, war, cfg)
        if counted:
            self.expected[(war.id, killer_guild)] = self.expected.get((war.id, killer_guild), 0) + 1
            self.last[(war.id, victim)] = k.get('at') or 0
        return counted, why

    def check(self, war, guild, shown):
        """(kind, detail) when the score the server shows differs from the kills the bots expect, else None"""
        want = self.expected.get((war.id, guild), 0)
        shown = int(shown or 0)
        if shown < want:
            return 'war frags not counted', '%s: %d counted kills expected, the war shows %d' % (guild, want, shown)
        if shown > want:
            return 'war frags counted twice or without a kill', '%s: the war shows %d, the bots saw %d counted kills (defeats in a PvP place ' \
                   'are no deaths)' % (guild, shown, want)
        return None


REASON_KEYS = {'frag limit reached': 'limit', 'time is up': 'time', 'surrender': 'surrender', 'a guild disbanded': 'disband',
               'ended by the staff': 'staff', 'ended outside the game': 'external'}


def sync_wars(reg, guild, data, now):
    """the bots' wars from the guild war window of a member of `guild` (guildwar.lua W.state: wars.pending / active / history rows of
    C.row): an offer to the guild, an accepted war, the score, the end. -> [(event, war)] with event 'offer', 'active', 'ended'"""
    out = []
    wars = (data or {}).get('wars') or {}
    for row in (wars.get('pending') or []) + (wars.get('active') or []) + (wars.get('history') or []):
        if not isinstance(row, dict) or row.get('id') is None or row.get('enemy') not in reg.guilds:
            continue
        wid, enemy = int(row['id']), row['enemy']
        w = reg.wars.get(wid)
        status = row.get('status')
        if w is None:
            if status not in ('pending', 'active'):
                continue
            a, b = (enemy, guild) if row.get('incoming') or int(row.get('side') or 1) == 2 else (guild, enemy)
            w = reg.offered(wid, a, b, now, int(row.get('fragLimit') or 0), int(row.get('hours') or 0))
            out.append(('offer', w))
        if status == 'active':
            if w.status == 'pending':
                reg.accepted(wid, now)
                out.append(('active', w))
            w.kills[guild] = int(row.get('ownKills') or 0)
            w.kills[enemy] = int(row.get('enemyKills') or 0)
            if row.get('left') is not None:
                w.ends = now + float(row['left'])
        elif status in ('ended', 'declined', 'cancelled', 'expired') and w.status in ('pending', 'active'):
            reason = REASON_KEYS.get(str(row.get('reason') or '').lower(), status if status != 'ended' else str(row.get('reason') or 'ended'))
            if status == 'ended':
                w.kills[guild] = int(row.get('ownKills') or w.kills.get(guild, 0))
                w.kills[enemy] = int(row.get('enemyKills') or w.kills.get(enemy, 0))
            reg.ended(wid, now, reason)
            out.append(('ended', w))
    return out


def war_end_due(war, now):
    """the reason the server should have ended an active war by now ('limit' or 'time'), else None"""
    if war.status != 'active':
        return None
    if max(war.kills.values() or [0]) >= int(war.frag or 0) > 0:
        return 'limit'
    if war.ends and now >= war.ends:
        return 'time'
    return None


def surrender_due(war, guild, now, run_left):
    """True when the guild gives up: the war lasted its session (a run lasts minutes, the war hours, and testers never die to each other),
    or the run is about to end; the side that beat fewer foes gives up (the declarer on a tie)"""
    if war.status != 'active' or war.started is None:
        return False
    if now - war.started < war.session and run_left > 120.0:
        return False
    enemy = war.enemy(guild)
    mine, theirs = war.defeats.get(guild, 0), war.defeats.get(enemy, 0)
    return mine < theirs or (mine == theirs and guild == war.a)


# ------------------------------------------------------------------------------------------------ findings
def members_diff(own, window):
    """'' when the guild window lists the same members and rank levels as the bots' own view, else what differs. own: {name: rank};
    window: [{name, rankLevel}]"""
    seen = {}
    for m in window or []:
        if isinstance(m, dict) and m.get('name'):
            seen[m['name']] = int(m.get('rankLevel') or 0)
    out = []
    missing = sorted(set(own) - set(seen))
    extra = sorted(set(seen) - set(own))
    if missing:
        out.append('missing ' + ', '.join(missing[:4]))
    if extra:
        out.append('more ' + ', '.join(extra[:4]))
    ranks = sorted(n for n in set(own) & set(seen) if int(own[n]) != seen[n])
    if ranks:
        out.append('rank of ' + ', '.join('%s %s (own %s)' % (n, RANKS.get(seen[n], seen[n]), RANKS.get(own[n], own[n])) for n in ranks[:3]))
    return '; '.join(out)


def helper_diff(expect_guild, expect_rank, seen):
    """'' when the helper's view of the bot's own guild (`!tester closed`: guild {name, level, side}) matches the bots' view, else what
    differs (a tester guild must have side 'tester')"""
    g = (seen or {}).get('guild') if isinstance(seen, dict) else None
    if not expect_guild:
        return 'still in %s' % g.get('name') if isinstance(g, dict) and g.get('name') else ''
    if not isinstance(g, dict) or not g.get('name'):
        return 'in no guild (expected %s)' % expect_guild
    if g.get('name') != expect_guild:
        return 'in %s (expected %s)' % (g.get('name'), expect_guild)
    out = []
    if expect_rank and int(g.get('level') or 0) != int(expect_rank):
        out.append('rank %s (expected %s)' % (RANKS.get(int(g.get('level') or 0), g.get('level')), RANKS.get(int(expect_rank))))
    if g.get('side') not in (None, 'tester'):
        out.append('side %s (a tester guild must be a tester guild)' % g.get('side'))
    return '; '.join(out)


EXPECTED_REFUSALS = (   # texts of a refusal the rules explain on their own (the bots' view may lag a second): not a finding
    re.compile(r'Slow down|Wait a moment|fought recently|already an offer|already has \d+ wars|as many wars', re.I),
)


def refusal_kind(text):
    """'expected' for a refusal the rules explain (a rate limit, a cooldown), 'refused' for any other text"""
    t = str(text or '')
    return 'expected' if any(rx.search(t) for rx in EXPECTED_REFUSALS) else 'refused'


def bank_moved(before, after, amount, ok):
    """'' when the guild bank moved as it should: up by the deposit when the window said yes, unchanged when it said no"""
    if before is None or after is None:
        return ''
    before, after, amount = int(before), int(after), int(amount)
    if ok and after < before + amount:
        return 'deposit of %d said yes, the guild bank went from %d to %d' % (amount, before, after)
    if not ok and after < before:
        return 'deposit of %d refused, the guild bank went down from %d to %d' % (amount, before, after)
    return ''


def stake_paid(before, after, ok):
    """'' unless a refused declare or accept took gold from the guild bank"""
    if ok or before is None or after is None:
        return ''
    return 'refused, the guild bank went from %d to %d' % (int(before), int(after)) if int(after) < int(before) else ''


def in_hall_area(pos, cfg=None):
    """True for a position inside the guild hall grid (guild_config.lua hall.origin, columns x stride, maxSlots)"""
    h = (cfg or STOCK)['hall']
    p = TE.pos_of(pos)
    if not p:
        return False
    ox, oy, oz = h['origin']
    cols, stride = int(h['columns']), int(h['stride'])
    rows_ = (int(h['maxSlots']) + cols - 1) // cols
    return p[2] == oz and ox <= p[0] < ox + cols * stride and oy <= p[1] < oy + rows_ * stride


def skull_finding(skull, place, at_war):
    """the detail when a tester carries a skull after a fight in a PvP place (no skull there, a war spares it too), else ''"""
    s = int(skull or 0)
    if s in (3, 4, 5) and place:
        return '%s skull after a fight in the %s%s' % (SKULLS[s], place, ' (at war)' if at_war else '')
    return ''


def parse_skull(plain, cid):
    """the skull byte of 0x90 (u32 id, u8 skull) for the creature `cid` in a decrypted message, else None"""
    if not cid:
        return None
    key = b'\x90' + int(cid).to_bytes(4, 'little')
    i = plain.find(key)
    if i < 0 or i + 5 >= len(plain):
        return None
    s = plain[i + 5]
    return s if s in SKULLS else None


# ------------------------------------------------------------------------------------------------ the needs
def needs(state, persona):
    """{'guild': (score, why)} added to tester_explore.needs. state: on (the closed switch), guild, rank, invite (a guild whose invite waits),
    may_found, war (an active war of its guild), offer (an offer to its guild waits), pair (a guild it may declare on), relog (a change
    it sees only after a new login), check (a look at its guild is due), since (seconds since its last guild step)"""
    s = dict(state or {})
    if not s.get('on'):
        return {}
    social = float(((persona or {}).get('mix') or {}).get('social', 0.25))
    since = float(s.get('since') if s.get('since') is not None else GUILD_GAP)
    if since < GUILD_GAP and not (s.get('relog') or s.get('verify') or s.get('invite') or s.get('offer')):
        return {}
    if s.get('relog'):
        return {'guild': (88.0, 'its guild rows changed (%s): logs out and in again, the engine reads the guild at login' % s['relog'])}
    if s.get('verify'):
        return {'guild': (86.0, 'after the new login: does the server show the change (%s)?' % s['verify'])}
    if s.get('invite') and not s.get('guild'):
        return {'guild': (84.0, 'an invite of %s waits: answers it' % s['invite'])}
    if s.get('offer'):
        return {'guild': (82.0, 'a war offer to %s waits: answers it' % s.get('guild'))}
    if s.get('war'):
        return {'guild': (40.0 + 30.0 * social, 'its guild %s is at war with %s: to the PvP place with the members' % (s.get('guild'), s['war']))}
    if s.get('pair'):
        return {'guild': (45.0 + 20.0 * social, '%s may declare war on %s (close strength)' % (s.get('guild'), s['pair']))}
    if s.get('guild'):
        return {'guild': (8.0 + 22.0 * social + min(15.0, since / 20.0), 'a look at its guild %s (%s): members, ranks, bank, chat' % (
            s['guild'], RANKS.get(int(s.get('rank') or 1), 'member')))}
    if s.get('may_found'):
        return {'guild': (20.0 + 40.0 * social, 'leader-minded (social share %d %%) and few guilds yet: founds one' % round(100 * social))}
    if s.get('door'):
        return {'guild': (12.0, 'of no guild: tries the Guild Hall Portal (it must not let it in)')}
    return {}


# ------------------------------------------------------------------------------------------------ guild chat
LINES = {
    'hello': {'pt': ['salve guild', 'eae galera', 'opa, boa noite guild', 'cheguei'], 'en': ['hi guild', 'hey all', 'evening guild']},
    'welcome': {'pt': ['bem vindo {name}', 'boa {name}, bem vindo', 'chegou reforco'], 'en': ['welcome {name}', 'welcome aboard', 'gz on joining']},
    'joined': {'pt': ['valeu pelo convite', 'tamo junto', 'entrei, bora'], 'en': ['thanks for the invite', 'glad to be here']},
    'promo': {'pt': ['parabens pelo vice {name}', 'vice novo: {name}'], 'en': ['gz on vice {name}', 'new vice: {name}']},
    'war': {'pt': ['guerra contra {guild}!', 'declaramos guerra na {guild}', 'bora pra guerra'], 'en': ['war on {guild}!', 'we are at war', 'war time']},
    'gather': {'pt': ['todo mundo pras Marches', 'bora juntar pra guerra', 'vem pras Marches'], 'en': ['all to the Marches', 'gather up for the war']},
    'beat': {'pt': ['derrubei um da {guild}', 'mais um da {guild}', 'boa guild'], 'en': ['got one of {guild}', 'one down']},
    'peace': {'pt': ['acabou a guerra', 'gg {guild}', 'fim da guerra'], 'en': ['war is over', 'gg {guild}']},
    'bank': {'pt': ['depositei no banco da guild', 'ajudei o banco'], 'en': ['put gold in the guild bank', 'donated to the bank']},
    'boss': {'pt': ['bora no boss da guild', 'vou no boss da guild'], 'en': ['guild boss time', 'going to the guild boss']},
    'hall': {'pt': ['to na hall', 'passando na hall da guild'], 'en': ['at the hall', 'visiting the guild hall']},
    'leave': {'pt': ['vou sair da guild, vlw', 'flw guild, valeu'], 'en': ['leaving the guild, thanks', 'bye guild']},
}


def guild_line(talker, kind, now, cap=None, **kw):
    """the text of a guild line of `kind` by the pace of the bot's tester_social.Talker (its language, gap, last lines and the run's cap),
    else None"""
    rows = LINES.get(kind)
    if not rows or talker is None or now < talker.next_ok:
        return None
    options = [SOC.fill(t, **kw) for t in rows[talker.lang]]
    recent = talker.recent[-min(SOC.RECENT, len(options) - 1):] if len(options) > 1 else []
    options = [t for t in options if t and t not in recent]
    if not options:
        return None
    text = talker.rng.choice(options)
    if cap is not None and not cap.take(now, text):
        return None
    talker.next_ok = now + talker.gap()
    talker.recent.append(text)
    del talker.recent[:-SOC.RECENT]
    return text


# ------------------------------------------------------------------------------------------------ SQL (the website's rows)
def _q(text, rx):
    assert rx.match(text or ''), text
    return "'%s'" % text


def found_statements(guild, leader):
    """the guild of `leader` with its three ranks and the leader's membership (the website's create; the base schema's trigger may make the
    ranks already: tester_closed.guild_statements' rule)"""
    gq, lq = _q(guild, NAME_RE), _q(leader, BOT_RE)
    st = ["INSERT INTO `guilds` (`name`, `ownerid`, `creationdata`, `motd`) SELECT %s, `id`, UNIX_TIMESTAMP(), '' FROM `players` WHERE "
          "`name` = %s AND NOT EXISTS (SELECT 1 FROM `guilds` WHERE `name` = %s);" % (gq, lq, gq)]
    for level, rank in ((3, 'Leader'), (2, 'Vice-Leader'), (1, 'Member')):
        st.append("INSERT INTO `guild_ranks` (`guild_id`, `name`, `level`) SELECT `id`, '%s', %d FROM `guilds` WHERE `name` = %s AND NOT EXISTS "
                  "(SELECT 1 FROM `guild_ranks` `x` WHERE `x`.`guild_id` = `guilds`.`id` AND `x`.`level` = %d);" % (rank, level, gq, level))
    st.append("INSERT INTO `guild_membership` (`player_id`, `guild_id`, `rank_id`, `nick`) SELECT `p`.`id`, `g`.`id`, `r`.`id`, '' FROM `players` "
              "`p` JOIN `guilds` `g` ON `g`.`name` = %s JOIN `guild_ranks` `r` ON `r`.`guild_id` = `g`.`id` AND `r`.`level` = 3 WHERE `p`.`name` "
              "= %s AND NOT EXISTS (SELECT 1 FROM `guild_membership` `m` WHERE `m`.`player_id` = `p`.`id`) LIMIT 1;" % (gq, lq))
    return st


def invite_statements(guild, member, present=None):
    """the website's invite row (guild_invites), only when the table exists"""
    if present is not None and 'guild_invites' not in present:
        return []
    return ["INSERT INTO `guild_invites` (`player_id`, `guild_id`) SELECT `p`.`id`, `g`.`id` FROM `players` `p` JOIN `guilds` `g` ON "
            "`g`.`name` = %s WHERE `p`.`name` = %s AND NOT EXISTS (SELECT 1 FROM `guild_invites` `i` WHERE `i`.`player_id` = `p`.`id` "
            "AND `i`.`guild_id` = `g`.`id`);" % (_q(guild, NAME_RE), _q(member, BOT_RE))]


def uninvite_statements(member, present=None):
    if present is not None and 'guild_invites' not in present:
        return []
    return ["DELETE FROM `guild_invites` WHERE `player_id` = (SELECT `id` FROM `players` WHERE `name` = %s);" % _q(member, BOT_RE)]


def join_statements(guild, member, present=None):
    """the invite taken: the membership as a member (rank level 1)"""
    return uninvite_statements(member, present) + [
        "INSERT INTO `guild_membership` (`player_id`, `guild_id`, `rank_id`, `nick`) SELECT `p`.`id`, `g`.`id`, `r`.`id`, '' FROM `players` `p` "
        "JOIN `guilds` `g` ON `g`.`name` = %s JOIN `guild_ranks` `r` ON `r`.`guild_id` = `g`.`id` AND `r`.`level` = 1 WHERE `p`.`name` = %s "
        "AND NOT EXISTS (SELECT 1 FROM `guild_membership` `m` WHERE `m`.`player_id` = `p`.`id`) LIMIT 1;" % (_q(guild, NAME_RE), _q(member, BOT_RE))]


def leave_statements(guild, member):
    """a leave or a kick: the membership row of the member in that guild"""
    return ["DELETE FROM `guild_membership` WHERE `player_id` = (SELECT `id` FROM `players` WHERE `name` = %s) AND `guild_id` = (SELECT `id` "
            "FROM `guilds` WHERE `name` = %s);" % (_q(member, BOT_RE), _q(guild, NAME_RE))]


def rank_statements(guild, member, level):
    """the member's rank in that guild (1 member, 2 vice-leader)"""
    assert int(level) in (1, 2)
    return ["UPDATE `guild_membership` `m` JOIN `guilds` `g` ON `g`.`id` = `m`.`guild_id` JOIN `guild_ranks` `r` ON `r`.`guild_id` = `g`.`id` "
            "AND `r`.`level` = %d JOIN `players` `p` ON `p`.`id` = `m`.`player_id` SET `m`.`rank_id` = `r`.`id` WHERE `g`.`name` = %s AND "
            "`p`.`name` = %s;" % (int(level), _q(guild, NAME_RE), _q(member, BOT_RE))]


def clean_statements(present, tester_ids):
    """DELETEs of what the guild life made, by exact keys only: the guilds named GUILD_MARK + a word of WORDS owned by a tester, their wars
    (chaos_guildwar, its kills, the base guild_wars), the Chaos guild tables, invites, memberships and ranks (tester_closed.clean_statements
    does the same for Alfa and Bravo)"""
    present = set(present)
    ids = ','.join(str(int(i)) for i in sorted(set(tester_ids))) or '0'
    names = ', '.join("'%s'" % (GUILD_MARK + w) for w in WORDS)
    gsub = "(SELECT `id` FROM `guilds` WHERE `name` IN (%s) AND `ownerid` IN (%s))" % (names, ids)
    st = []
    if 'guilds' not in present:
        return st
    if {'chaos_guildwar_kills', 'chaos_guildwar'} <= present:
        st.append("DELETE FROM `chaos_guildwar_kills` WHERE `war_id` IN (SELECT `id` FROM `chaos_guildwar` WHERE `guild1` IN %s OR `guild2` "
                  "IN %s);" % (gsub, gsub))
    for t in ('chaos_guildwar', 'guild_wars'):
        if t in present:
            st.append("DELETE FROM `%s` WHERE `guild1` IN %s OR `guild2` IN %s;" % (t, gsub, gsub))
    for t in TCL.GUILD_TABLES + ('guild_invites', 'guild_membership', 'guild_ranks'):
        if t in present and TCL.SAFE_TABLE.match(t):
            st.append("DELETE FROM `%s` WHERE `guild_id` IN %s;" % (t, gsub))
    st.append("DELETE FROM `guilds` WHERE `name` IN (%s) AND `ownerid` IN (%s);" % (names, ids))
    return st


# ------------------------------------------------------------------------------------------------ the run's table and the report
def new_stats(cfg=None):
    cfg = cfg or STOCK
    return {'on': None, 'off_why': '', 'rules': cfg.get('source', ''),
            'guilds': {'founded': 0, 'members': 0, 'invites': 0, 'invites_expired': 0, 'joins': 0, 'declined': 0, 'leaves': 0, 'kicks': 0,
                       'relogs': 0, 'looks': 0, 'deposits': 0, 'deposited': 0, 'hall_visits': 0},
            'ranks': {}, 'lines': 0, 'heard': 0, 'names': [],
            'wars': {'declared': 0, 'accepted': 0, 'declined': 0, 'ended': {}, 'offers_closed': {}, 'fights': 0, 'fight_s': 0.0,
                     'defeats': 0, 'refused_targets': 0, 'frags_shown': 0, 'frags_expected': 0},
            'boss': {'tries': 0, 'results': {}},
            'findings': {}}


def report_lines(stats):
    """the section "Guilds and wars (O808)" of the report (stats: run.json `guilds`)"""
    if not stats:
        return []
    out = ['== Guilds and wars (O808)']
    if stats.get('on') is False:
        out.append('  skipped: %s' % (stats.get('off_why') or 'the closed switch is off'))
        return out
    g = stats.get('guilds') or {}
    out.append('  guilds founded %d (%s); members %d; invites %d (expired %d), joins %d, declined %d, leaves %d, kicks %d; new logins for a guild '
               'change %d' % (g.get('founded', 0), ', '.join(stats.get('names') or []) or 'none', g.get('members', 0), g.get('invites', 0),
                              g.get('invites_expired', 0), g.get('joins', 0), g.get('declined', 0), g.get('leaves', 0), g.get('kicks', 0),
                              g.get('relogs', 0)))
    rk = stats.get('ranks') or {}
    out.append('  ranks: %s; guild window looks %d; deposits %d (%d gold); hall visits %d; guild lines said %d, heard %d' % (
        ', '.join('%s %d' % (k, rk[k]) for k in sorted(rk)) or 'none', g.get('looks', 0), g.get('deposits', 0), g.get('deposited', 0),
        g.get('hall_visits', 0), stats.get('lines', 0), stats.get('heard', 0)))
    w = stats.get('wars') or {}
    ended = w.get('ended') or {}
    closed = w.get('offers_closed') or {}
    out.append('  wars declared %d, accepted %d, ended %s%s' % (
        w.get('declared', 0), w.get('accepted', 0), ', '.join('%s %d' % (k, ended[k]) for k in sorted(ended)) or 'none',
        ('; offers closed: ' + ', '.join('%s %d' % (k, closed[k]) for k in sorted(closed))) if closed else ''))
    out.append('  war fights %d (%.1f min in a PvP place), foes beaten %d, foes left alone (not an enemy tester or not in the place) %d; war '
               'score shown %d, counted kills the bots expect %d (testers never die to each other: a PvP place cancels the lethal hit, so a '
               'tester war ends by surrender or time)' % (
                   w.get('fights', 0), float(w.get('fight_s', 0)) / 60.0, w.get('defeats', 0), w.get('refused_targets', 0),
                   w.get('frags_shown', 0), w.get('frags_expected', 0)))
    b = stats.get('boss') or {}
    res = b.get('results') or {}
    out.append('  guild boss runs %d%s' % (b.get('tries', 0), (': ' + '; '.join('%s %s' % (k, v) for k, v in sorted(res.items()))) if res else ''))
    out.append('  rules: %s' % (stats.get('rules') or '?'))
    fs = stats.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out


def live_words(reg, name):
    """the guild and the war of a bot in words for the staff map ("in Tester Guild Brasa (vice), at war with Tester Guild Corvo"), '' when
    it is in no guild"""
    g = reg.guild_of(name) if reg is not None else None
    if g is None:
        inv = reg.invites.get(name) if reg is not None else None
        return 'invited to %s' % inv[0] if inv else ''
    out = 'in %s (%s)' % (g.name, RANKS.get(g.members.get(name, 1), 'member'))
    w = reg.war_of(g.name)
    if w is not None:
        out += ', at war with %s (%d : %d)' % (w.enemy(g.name), w.kills.get(g.name, 0), w.kills.get(w.enemy(g.name), 0))
    return out
