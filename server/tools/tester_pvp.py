#!/usr/bin/env python3
"""Tester bots in PvP and the arena (O811, server/README.md "Bots in PvP and the arena (O811)"; tests: tester_pvp_test.py).

The owner (2026-11-30): "Faça os bots usarem PvP e arena." Before this the bots fought each other only in the closed checks (tester_checks.py
closed_arena_fight, closed_pvp_fight, closed_battleground_match, O652). In the walking run (O803) they now queue for the arena, duel in the
Marches and play the battleground like players, by their needs and personality. This file holds the pure parts testers.py uses; the packets
and the walks stay in testers.py.

The hard rule of O652 stays: PvP only tester against tester, only inside a PvP place. may_attack() is the bots' own target filter: a name that
is not a tester bot of the run, a bot outside a PvP place, or a foe in another place is never a target. The server's guard (testers.lua) is the
second wall: the bots never test it with a hit.

  * rules(): the numbers of the server files: arena_config.lua (modes, level rule, fight and end seconds, minLevel), battleground_config.lua
    (minLevel, teamMin, winScore, killPoints, perTick), pvpzone_config.lua (minLevel, minLevelRatio), healing_rules_core.lua (pvp
    healingTaken), pvp_balance_config.lua (burstMax, killMin, burstSeconds)
  * may_attack(), choose_target(): the filter, then the healer first, the lowest health next; a foe at low health that another tester already
    hits is opened on from behind only now and then (THIRD_PARTY_P), a foe that just came into the place is left alone (SPAWN_GRACE)
  * burst_due(), retreat_due(), retreat_step(), pvp_heal_at(): the burst when the target is low, a step away in the ring when the bot is low
    and its heals cool, the heal thresholds raised by the PvP heal rule (healing x healingTaken)
  * appetite(), needs(): the PvP share of a bot (hunter persona, and a seeded fraction of the others) and the `pvp` score the act loop adds
  * Board: the run's matches as the bots see them: the arena queue (who waits, of which level, since when), duel invitations for the Marches,
    the battleground call, the per bot caps (CAP per hour, COOLDOWN between two); its events are findings (two fitting bots queued and never
    matched)
  * finding rules: a foe named outside a PvP place, a player in the testers' match, a tester row in the season ratings, a red or black skull
    in a PvP place, a skull kept after a match, arena levels the rule refuses, a match that does not end, a bot still inside after the end,
    a rating not updated or updated twice, a death in a place where nobody dies, a hit above the burst rule, a battleground score that falls
    or overruns
  * fight(io, ...): the shared fight loop (also for the guild war fights of O808): one look, the target by the filter, the burst, the
    retreat, the walk by the engine path; -> a trace with the kills and their times
  * model_rows(): pvp_model.py's time to kill and duel matrix (computed, not measured) for the report
  * clean_statements(): the testers' arena records, ratings, honor and Marches rows of the run, by player id
  * report_lines(): the section "PvP and arena (O811)"

Standard library only (pvp_model.py is imported only for the report, when it is there).
"""
import math
import os
import random
import re

import tester_checks as TX
import tester_closed as TCL

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')

# ------------------------------------------------------------------------------------------------ numbers
PLACES = ('arena', 'battleground', 'pvp zone', 'siege')   # blessings.lua X.pvpPlace: the places where a tester may hit a tester
KIND_PLACE = {'arena': 'arena', 'bg': 'battleground', 'zone': 'pvp zone'}
CAP = {'arena': 4, 'zone': 3, 'bg': 2}   # matches a bot plays per hour at most, by kind
COOLDOWN = 90.0          # seconds between two PvP matches of one bot
MIN_HEALTH = 70          # percent: a bot under this does not go to a fight
QUEUE_WAIT = 90.0        # seconds a bot waits in the arena queue, then it leaves it
NEVER_MATCH = 60.0       # seconds two queued testers of fitting levels may wait together before it is a finding
GATHER_WAIT = 180.0      # seconds the bots of a match have to stand in the temple
ENTER_WAIT = 30.0        # seconds a bot waits to read itself inside after the Marches window took it
INVITE_WAIT = 60.0       # seconds a duel invitation stands
BG_QUEUE_WAIT = 180.0    # seconds a bot waits in the battleground queue
BG_CALL = 300.0          # seconds a battleground call stands
LOOK = 1.0               # seconds between two looks of the fight loop
STEPS = 4                # steps of a walk between two looks
STUCK_GRACE = 8.0        # seconds after the end (and the server's end delay) a bot may still read itself inside
SKULL_GRACE = 12.0       # seconds after a match a skull may still show (the server clears the lock a moment later)
BURST_AT = 35            # percent of the target's health under which the bot spends its burst
RETREAT_AT = 30          # percent of its own health under which, heals cooling, the bot steps away
LOW_HP = 20              # percent: a foe this low that another tester hits is a kill from behind
THIRD_PARTY_P = 0.3      # the chance a bot still opens on such a foe (a player does now and then)
SPAWN_GRACE = 5.0        # seconds after a foe came into the place before a bot opens on it (no spawn camping)
DEATH_WINDOW = 10.0      # seconds after the last look inside a place a death counts as a death in that place
HEALERS = ('Illusionist', 'Iron Sage', 'Sentinel')   # docs/CLASSES.md: the healers and the healing aura
AGGRESSIVE_SHARE = 0.25  # the share of the bots of the other personas that like a fight too (seeded by index)
BUDGET = {'arena': 330.0, 'zone': 150.0, 'bg': 960.0}   # the arena's countdown + fight + end, a duel, the battleground's match
DUELS_KEEP = 300
SKULL = {0: 'none', 1: 'yellow', 2: 'green', 3: 'white', 4: 'red', 5: 'black', 6: 'orange'}
SKULL_RED, SKULL_BLACK = 4, 5

STOCK = {'arena': {'minLevel': 50, 'ratio': 0.8, 'slack': 20, 'modes': {'1v1': 1, '2v2': 2, '3v3': 3}, 'countdown': 10, 'fight': 300,
                   'endDelay': 4},
         'bg': {'minLevel': 100, 'teamMin': 5, 'winScore': 1000, 'killPoints': 5, 'tickMax': 20, 'prep': 30, 'match': 900, 'endDelay': 12,
                'brackets': [('b1', 100, 299), ('b2', 300, 599), ('b3', 600, 899), ('b4', 900, None)]},   # O997: a match forms per bracket
         'zone': {'minLevel': 150, 'ratio': 0.6},
         'healingTaken': 0.70, 'burstMax': 0.90, 'killMin': 4.0, 'burstSeconds': 3.0, 'source': 'the stock numbers (no server file read)'}


# ------------------------------------------------------------------------------------------------ the rules of the server files
def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def _num(text, rx, default):
    m = re.search(rx, text or '')
    return float(m.group(1)) if m else default


def rules(folder=CHAOS):
    """the numbers the bots play by, read from the server's files; the stock ones for a file or a number that is not there"""
    import copy
    out = copy.deepcopy(STOCK)
    read = []
    a = _read(os.path.join(folder, 'arena_config.lua'))
    if a:
        read.append('arena_config.lua')
        ar = out['arena']
        ar['minLevel'] = int(_num(a, r'\n\tminLevel\s*=\s*(\d+)', ar['minLevel']))
        m = re.search(r'level\s*=\s*\{\s*ratio\s*=\s*([\d.]+)\s*,\s*slack\s*=\s*(\d+)', a)
        if m:
            ar['ratio'], ar['slack'] = float(m.group(1)), int(m.group(2))
        modes = dict((k, int(v)) for k, v in re.findall(r'\["(\dv\d)"\]\s*=\s*\{\s*size\s*=\s*(\d+)', a))
        if modes:
            ar['modes'] = modes
        ar['countdown'] = int(_num(a, r'countdownSeconds\s*=\s*(\d+)', ar['countdown']))
        ar['fight'] = int(_num(a, r'fightSeconds\s*=\s*(\d+)', ar['fight']))
        ar['endDelay'] = int(_num(a, r'endDelaySeconds\s*=\s*(\d+)', ar['endDelay']))
    b = _read(os.path.join(folder, 'battleground_config.lua'))
    if b:
        read.append('battleground_config.lua')
        bg = out['bg']
        bg['minLevel'] = int(_num(b, r'\n\tminLevel\s*=\s*(\d+)', bg['minLevel']))
        bg['teamMin'] = int(_num(b, r'teamMin\s*=\s*(\d+)', bg['teamMin']))
        bg['winScore'] = int(_num(b, r'winScore\s*=\s*(\d+)', bg['winScore']))
        bg['killPoints'] = int(_num(b, r'killPoints\s*=\s*(\d+)', bg['killPoints']))
        ticks = re.search(r'perTick\s*=\s*\{([^}]*)\}', b)
        if ticks:
            vals = [int(v) for v in re.findall(r'=\s*(\d+)', ticks.group(1))]
            bg['tickMax'] = max(vals) if vals else bg['tickMax']
        bg['prep'] = int(_num(b, r'prepSeconds\s*=\s*(\d+)', bg['prep']))
        bg['match'] = int(_num(b, r'matchSeconds\s*=\s*(\d+)', bg['match']))
        bg['endDelay'] = int(_num(b, r'endDelaySeconds\s*=\s*(\d+)', bg['endDelay']))
        rows = re.findall(r'\{\s*key\s*=\s*"(\w+)"\s*,\s*min\s*=\s*(\d+)\s*,\s*max\s*=\s*(\d+|nil)', b)
        if rows:
            bg['brackets'] = [(k, int(lo), None if hi == 'nil' else int(hi)) for k, lo, hi in rows]
    z = _read(os.path.join(folder, 'pvpzone_config.lua'))
    if z:
        read.append('pvpzone_config.lua')
        out['zone']['minLevel'] = int(_num(z, r'\n\tminLevel\s*=\s*(\d+)', out['zone']['minLevel']))
        out['zone']['ratio'] = _num(z, r'minLevelRatio\s*=\s*([\d.]+)', out['zone']['ratio'])
    h = _read(os.path.join(folder, 'healing_rules_core.lua'))
    if h:
        read.append('healing_rules_core.lua')
        out['healingTaken'] = _num(h, r'pvp\s*=\s*\{\s*healingTaken\s*=\s*([\d.]+)', out['healingTaken'])
    p = _read(os.path.join(folder, 'pvp_balance_config.lua'))
    if p:
        read.append('pvp_balance_config.lua')
        out['burstMax'] = _num(p, r'\n\tburstMax\s*=\s*([\d.]+)', out['burstMax'])
        out['killMin'] = _num(p, r'\n\tkillMin\s*=\s*([\d.]+)', out['killMin'])
        out['burstSeconds'] = _num(p, r'\n\tburstSeconds\s*=\s*([\d.]+)', out['burstSeconds'])
    if read:
        out['source'] = ', '.join(read)
    return out


def level_fits(levels, rule=None):
    """the arena's level rule over every player of a match (arena_core.lua): the lowest at least `ratio` x the highest, or within `slack`
    levels of it; and every level at least minLevel"""
    ar = (rule or STOCK)['arena']
    lv = [int(v) for v in levels if v]
    if len(lv) < 2 or min(lv) < ar['minLevel']:
        return False
    return min(lv) >= ar['ratio'] * max(lv) or max(lv) - min(lv) <= ar['slack']


def zone_fits(killer, victim, rule=None):
    """the Marches' anti-farming rule: the victim has at least `ratio` of the killer's level (a duel the bots offer is one that counts)"""
    z = (rule or STOCK)['zone']
    return min(killer, victim) >= z['minLevel'] and victim >= z['ratio'] * killer and killer >= z['ratio'] * victim


# ------------------------------------------------------------------------------------------------ the target filter (O652)
def may_attack(me, target, testers, place_me, place_target, closed=True):
    """(True, place) when the bot `me` may aim at `target`: both are tester bots of the run (`testers`: their names), not one and the same,
    the closed switch is on, `me` stands in a PvP place and `target` in the same one. Else (False, why); the bot then sends no target"""
    if not target or target == me:
        return False, 'itself or nobody'
    if target not in testers or me not in testers:
        return False, 'not a tester'
    if not closed:
        return False, 'closed test mode is off'
    if place_me not in PLACES:
        return False, 'outside a PvP place'
    if place_target != place_me:
        return False, 'the foe stands in another place'
    return True, place_me


def choose_target(me, foes, testers, places, classes, now, rng, engaged=None, seen_at=None, current=None):
    """the foe to aim at among `foes` (the probe's [{name, hp}]): only those may_attack allows; the current target while it is still a foe;
    else a healer first (classes: name -> class), then the lowest health. `engaged`: foe name -> testers already hitting it (a foe under LOW_HP
    that others hit is opened on from behind only with THIRD_PARTY_P); `seen_at`: foe name -> when it came into the place (SPAWN_GRACE).
    -> (name or None, why)"""
    engaged = engaged or {}
    seen_at = seen_at or {}
    rows = []
    for f in foes or []:
        name = f.get('name') if isinstance(f, dict) else None
        ok_, why = may_attack(me, name, testers, places.get(me), places.get(name, places.get(me)))
        if not ok_:
            continue
        hp = f.get('hp') if isinstance(f.get('hp'), (int, float)) else 100
        rows.append((name, hp))
    if not rows:
        return None, 'no foe the filter allows'
    if current and any(n == current for n, _ in rows):
        return current, 'stays on its target'
    fair = []
    for name, hp in rows:
        if now - seen_at.get(name, -1e9) < SPAWN_GRACE:
            continue
        others = [x for x in engaged.get(name, ()) if x != me]
        if hp < LOW_HP and others and rng.random() >= THIRD_PARTY_P:
            continue
        fair.append((name, hp))
    if not fair:
        return None, 'only a foe that just came in or one another tester is finishing'
    heal = [r for r in fair if classes.get(r[0]) in HEALERS]
    pool = heal or fair
    name, hp = min(pool, key=lambda r: (r[1], r[0]))
    return name, ('the healer %s first' % name) if heal else ('the lowest health: %s at %d %%' % (name, hp))


def burst_due(target_hp):
    return isinstance(target_hp, (int, float)) and 0 < target_hp <= BURST_AT


def retreat_due(my_hp, heal_ready, potion_ready):
    return isinstance(my_hp, (int, float)) and my_hp < RETREAT_AT and not heal_ready and not potion_ready


def retreat_step(me, foe):
    """one step (dx, dy) away from the foe ((x, y, z) both); None on another floor or unknown"""
    if not me or not foe or me[2] != foe[2]:
        return None
    dx, dy = me[0] - foe[0], me[1] - foe[1]
    step = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
    return step if step != (0, 0) else (1, 0)


def pvp_heal_at(base=(70, 50), taken=0.70):
    """the heal and potion thresholds in a PvP fight: a heal there is worth only `taken` of itself (healing_rules_core.lua), so the bot heals
    earlier by the lost share; at most 90 / 75"""
    lost = max(0.0, 1.0 - float(taken))
    return (min(90, int(round(base[0] + 50 * lost))), min(75, int(round(base[1] + 50 * lost))))


# ------------------------------------------------------------------------------------------------ personality and needs
def appetite(persona, index):
    """0..1: how much a bot likes a fight. The hunters most; a seeded AGGRESSIVE_SHARE of the others like it too"""
    m = (persona or {}).get('mix') or {}
    base = float(m.get('hunter', 0.25))
    if (persona or {}).get('main') == 'hunter':
        return min(1.0, 0.5 + base)
    rng = random.Random(104729 * (int(index) + 1))
    return min(1.0, base + (0.4 if rng.random() < AGGRESSIVE_SHARE else 0.0))


def needs(state, persona, index=0):
    """{'pvp': (score, why)} or {}. state: enabled, level, health, resting, match (the bot is in one: its kind), invite_from (a duel
    invitation that waits), queue_near (testers of a fitting level waiting in the arena queue), bg_call (a battleground call the bot fits),
    allowed (the kinds its caps and levels allow now)"""
    s = dict(state or {})
    if not s.get('enabled'):
        return {}
    if s.get('match'):
        return {'pvp': (99.0, 'in a %s match: plays it to its end' % s['match'])}
    allowed = set(s.get('allowed') or ())
    if s.get('invite_from') and 'zone' in allowed:
        return {'pvp': (88.0, '%s asked for a duel in the Marches: answers it' % s['invite_from'])}
    if s.get('resting') or int(s.get('health', 100) or 0) < MIN_HEALTH or not allowed:
        return {}
    ap = appetite(persona, index)
    score, why = 2.0 + 22.0 * ap, 'PvP share %d %%' % round(100 * ap)
    if s.get('bg_call') and 'bg' in allowed:
        score += 30.0
        why += '; a battleground call of testers is open'
    elif int(s.get('queue_near') or 0) > 0 and 'arena' in allowed:
        score += 18.0
        why += '; %d tester(s) of its level wait in the arena queue' % s['queue_near']
    return {'pvp': (round(score, 2), why)}


# ------------------------------------------------------------------------------------------------ the run's board
class Board:
    """the arena queue, duel invitations, the battleground call and the caps, as the bots of one run see them"""

    def __init__(self, rule=None, stats=None):
        self.rule = rule or STOCK
        self.stats = stats if stats is not None else new_pvp(self.rule)
        self.queue = {}      # name -> {level, mode, since}
        self.invites = {}    # (from, to) -> since
        self.matches = {}    # name -> {kind, mode, since, foe}
        self.played = {}     # name -> [times]
        self.bg_call = None  # {since, names}
        self.met = set()     # (a, b) pairs that met in a match while both queued
        self.kind_of = {}    # (name, start time) -> kind of the match

    def allowed(self, name, level, now):
        """the kinds the bot may play now: its caps per hour, the cooldown, the levels of the places"""
        times = [t for t in self.played.get(name, []) if now - t < 3600.0]
        self.played[name] = times
        if times and now - times[-1] < COOLDOWN:
            return set()
        out = set()
        r = self.rule
        lv = int(level or 0)
        for kind, lo in (('arena', r['arena']['minLevel']), ('zone', r['zone']['minLevel']), ('bg', r['bg']['minLevel'])):
            if lv >= lo and len([t for t in times if self.kind_of.get((name, t)) == kind]) < CAP[kind]:
                out.add(kind)
        return out

    def start(self, name, kind, mode, now, foe=None, **extra):
        self.played.setdefault(name, []).append(now)
        self.kind_of[(name, now)] = kind
        self.matches[name] = dict(extra, kind=kind, mode=mode, since=now, foe=foe)

    def done(self, name):
        self.matches.pop(name, None)
        self.queue.pop(name, None)

    def busy(self, name):
        return name in self.matches or name in self.queue

    # the arena queue
    def enqueue(self, name, level, mode, now):
        self.queue[name] = {'level': int(level or 0), 'mode': mode, 'since': now}

    def queue_near(self, name, level, mode='1v1'):
        return len([n for n, q in self.queue.items() if n != name and q['mode'] == mode and level_fits([level, q['level']], self.rule)])

    def matched(self, a, b):
        self.met.add(tuple(sorted((a, b))))

    def never_matched(self, now):
        """[(a, b, seconds)] of two queued bots of the same mode and fitting levels waiting together over NEVER_MATCH s, once a pair"""
        out = []
        names = sorted(self.queue)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                qa, qb = self.queue[a], self.queue[b]
                if qa['mode'] != qb['mode'] or qa['mode'] != '1v1' or not level_fits([qa['level'], qb['level']], self.rule):
                    continue
                key = (a, b)
                together = now - max(qa['since'], qb['since'])
                if together >= NEVER_MATCH and key not in self.met:
                    self.met.add(key)
                    out.append((a, b, int(together)))
        return out

    # duels in the Marches
    def invite(self, a, b, now):
        self.invites[(a, b)] = now

    def invite_for(self, name, now):
        for (a, b), at in sorted(self.invites.items(), key=lambda r: r[1]):
            if b == name and now - at < INVITE_WAIT:
                return a
        return None

    def answer(self, a, b):
        return self.invites.pop((a, b), None) is not None

    def expire(self, now):
        for k, at in list(self.invites.items()):
            if now - at >= INVITE_WAIT:
                self.invites.pop(k, None)
                self.stats['open']['unanswered'] += 1
        if self.bg_call and now - self.bg_call['since'] > BG_CALL:
            self.bg_call = None

    # the battleground call
    def call_bg(self, eligible, now):
        """a call opens when at least two teams' worth of eligible testers (level, free) are online"""
        need = 2 * self.rule['bg']['teamMin']
        if self.bg_call is None and len(eligible) >= need:
            self.bg_call = {'since': now, 'names': set()}
            self.stats['bg']['calls'] += 1
        return self.bg_call


def pick_duel(me, rows, rng, rule=None):
    """the tester `me` asks for a duel: rows [{name, level, free}]; one whose level counts in the Marches both ways, the nearest level"""
    fit = [r for r in rows if r.get('free') and r['name'] != me['name'] and zone_fits(me['level'], r.get('level') or 0, rule)]
    if not fit:
        return None
    fit.sort(key=lambda r: (abs((r.get('level') or 0) - me['level']), r['name']))
    best = fit[:3]
    return best[int(rng.random() * len(best))]['name']


def pick_team_mode(size, rule=None):
    """the arena mode of a party of `size` (2v2 needs a party of two, 3v3 of three), None for another size"""
    for mode, n in (rule or STOCK)['arena']['modes'].items():
        if n == size and n > 1:
            return mode
    return None


# ------------------------------------------------------------------------------------------------ finding rules
def probe_findings(s, kind):
    """[(kind, detail)] of one `!tester pvp` answer: the O652 problems (a player in the testers' match, a tester in the season ratings, a fight
    with the switch off) and a foe the server names outside a PvP place"""
    out = [('the testers\' PvP place holds a player or a ranking lists a tester', p) for p in TX.pvp_problems(s, kind)]
    if isinstance(s, dict) and not s.get('place') and isinstance(s.get('foe'), dict):
        out.append(('the server named a foe outside a PvP place', 'foe %s with no place' % s['foe'].get('name')))
    return out


def skull_finding(skull, place, ended_ago):
    """a skull in a PvP place: red or black ever (a frag there), any skull SKULL_GRACE s after the match ended (it was not cleared)"""
    if place in PLACES and skull in (SKULL_RED, SKULL_BLACK):
        return 'a %s skull in the %s (no frag there by its rules)' % (SKULL.get(skull), place)
    if ended_ago is not None and ended_ago > SKULL_GRACE and skull and skull != 0 and place is None:
        return 'a %s skull kept %d s after a PvP match' % (SKULL.get(skull, str(skull)), ended_ago)
    return None


def rating_findings(mode, before, end, after):
    """[detail] of a rated arena result: end {before, after, delta, rated}; before / after the window's rating of the mode around it"""
    out = []
    if not isinstance(end, dict):
        return ['no result message after the match']
    if not end.get('rated'):
        return out
    b, a, d = end.get('before'), end.get('after'), end.get('delta')
    if isinstance(b, (int, float)) and isinstance(a, (int, float)) and isinstance(d, (int, float)) and a - b != d:
        out.append('the result says %s -> %s but a change of %s' % (b, a, d))
    if isinstance(before, (int, float)) and isinstance(b, (int, float)) and before != b:
        out.append('the window showed %s before the match, the result starts from %s' % (before, b))
    if isinstance(after, (int, float)) and isinstance(a, (int, float)) and after != a:
        if isinstance(d, (int, float)) and d and after == a + d:
            out.append('the rating was updated twice (%s, the result said %s)' % (after, a))
        elif isinstance(b, (int, float)) and after == b and d:
            out.append('the rating was not updated (%s, the result said %s)' % (after, a))
        else:
            out.append('the window shows %s, the result said %s' % (after, a))
    return out


def results_findings(rows):
    """[detail] over the results of one match: rows [{name, side, result}] of the testers in it. One side wins and the other loses, or all
    draw; one result per tester"""
    by = {}
    for r in rows:
        by.setdefault(r.get('side'), set()).add(r.get('result'))
    res = set(x for v in by.values() for x in v)
    if not rows or res == {'draw'}:
        return []
    if len(by) == 2 and all(len(v) == 1 for v in by.values()) and sorted(x for v in by.values() for x in v) == ['loss', 'win']:
        return []
    return ['the results do not add up: %s' % ', '.join('%s %s' % (r.get('name'), r.get('result')) for r in rows)]


def match_overdue(kind, started, now, rule=None):
    """True when a match runs longer than its own clock allows (the arena's countdown, fight and end; the battleground's prep, match and end)"""
    r = rule or STOCK
    if kind == 'arena':
        limit = r['arena']['countdown'] + r['arena']['fight'] + r['arena']['endDelay'] + 30
    elif kind == 'bg':
        limit = r['bg']['prep'] + r['bg']['match'] + r['bg']['endDelay'] + 30
    else:
        return False
    return now - started > limit


def score_finding(prev, cur, rule=None):
    """a battleground score that fell or ran over winScore by more than one tick and a kill"""
    bg = (rule or STOCK)['bg']
    if not (isinstance(cur, (list, tuple)) and len(cur) == 2):
        return None
    if isinstance(prev, (list, tuple)) and len(prev) == 2 and (cur[0] < prev[0] or cur[1] < prev[1]):
        return 'the score fell from %s to %s' % (list(prev), list(cur))
    top = bg['winScore'] + bg['tickMax'] + 2 * bg['killPoints'] * 10
    if max(cur) > top:
        return 'a score of %d over the winning %d' % (max(cur), bg['winScore'])
    return None


def bg_bracket(level, rule=None):
    """O997: the battleground level bracket of `level` (battleground_config.lua brackets), None under the lowest"""
    for key, lo, hi in (rule or STOCK)['bg'].get('brackets') or STOCK['bg']['brackets']:
        if level >= lo and (hi is None or level <= hi):
            return key
    return None


def bg_stuck(waiting, rule=None, level=None):
    """a battleground queue that never matched: the bot left after BG_QUEUE_WAIT while `waiting` testers (itself too) of the run's call
    stood in it, enough for two teams by battleground_config.lua teamMin. O997: a match forms per level bracket, so with `waiting` a list
    of levels only the testers of the bot's own bracket (`level`, else the first) count: 5 of level 500 and 5 of 1000 are no stuck queue"""
    r = rule or STOCK
    need = 2 * r['bg']['teamMin']
    if isinstance(waiting, (list, tuple)):
        lv = [int(v) for v in waiting if v]
        mine = bg_bracket(level if level else (lv[0] if lv else 0), r)
        n = len([v for v in lv if bg_bracket(v, r) == mine]) if mine else 0
        if n >= need:
            return '%d testers of bracket %s waited %d s, two teams need %d' % (n, mine, BG_QUEUE_WAIT, need)
        return None
    if waiting >= need:
        return '%d testers waited %d s, two teams need %d' % (waiting, BG_QUEUE_WAIT, need)
    return None


def burst_finding(drop, rule=None):
    """a foe lost more of its health in one look (1 s) than the burst rule lets a class take in burstSeconds"""
    r = rule or STOCK
    if isinstance(drop, (int, float)) and drop > 100 * r['burstMax']:
        return 'a foe lost %d %% of its health in one second (burstMax %.2f in %.0f s)' % (drop, r['burstMax'], r['burstSeconds'])
    return None


def ttk_finding(secs, rule=None):
    r = rule or STOCK
    if isinstance(secs, (int, float)) and 0 < secs < r['killMin'] / 2.0:
        return 'a tester killed in %.1f s (the model\'s fastest is %.0f s without healing)' % (secs, r['killMin'])
    return None


# ------------------------------------------------------------------------------------------------ the fight loop (shared with O808)
def new_trace(kind, level=None):
    return {'kind': kind, 'faults': [], 'steps': 0, 'secs': 0, 'was_in': False, 'ended': False, 'level': level, 'kills': [],
            'targets': 0, 'bursts': 0, 'retreats': 0, 'refused': 0, 'findings': [], 'foes': {}, 'score': None, 'phase': None,
            'target': None, 'mode': None, 'foe_names': set()}


async def fight(io, me, kind, trace, budget, testers, classes, rng, rule=None, stop=None):
    """O811 (and the guild war fights of O808): the bot `me` plays a PvP fight of `kind` ('arena', 'zone', 'bg') for at most `budget` seconds.
    io: alive(), sleep(s), now(), helper(cmd, kind, wait) (the bot's `!tester pvp state` / `pvp path`), step(dx, dy), attack(name) (the
    target packet; testers.py checks may_attack again), burst(), heals() -> (heal ready, potion ready), health (own percent), places() ->
    {name: place} of the testers as last seen. Each look: the probe's findings, the end of the match, the target by choose_target, the burst
    when it is low, a step away when the bot is low and its heals cool, else the walk the server's guide names. Kills are timed from the first
    hit seen to the foe gone from the list"""
    rule = rule or STOCK
    t0 = io.now()
    misses = 0
    engaged = {}
    seen_at = {}
    first_hit = {}
    last_hp = {}
    while io.alive() and io.now() - t0 < budget:
        now = io.now()
        s = await io.helper('pvp state', 'pvp', 6.0)
        if not isinstance(s, dict) or s.get('err'):
            misses += 1
            if misses >= 6:
                break
            await io.sleep(LOOK)
            continue
        misses = 0
        for k, d in probe_findings(s, kind):
            if (k, d) not in trace['findings']:
                trace['findings'].append((k, d))
        inside = TX.pvp_inside(s, kind)
        if trace['was_in'] and not inside:
            trace['ended'] = True
            break
        trace['was_in'] = trace['was_in'] or inside
        if not trace['was_in'] and now - t0 > ENTER_WAIT:
            trace['faults'].append('never inside the %s' % KIND_PLACE.get(kind, kind))
            break
        sec = TX.pvp_sec(s, kind)
        trace['phase'] = sec.get('phase') or trace['phase']
        trace['mode'] = sec.get('mode') or trace['mode']
        if kind == 'bg' and isinstance(sec.get('score'), list):
            f = score_finding(trace['score'], sec['score'], rule)
            if f:
                trace['findings'].append(('a battleground score that is wrong', f))
            trace['score'] = list(sec['score'])
        foes = [f for f in (sec.get('foes') or []) if isinstance(f, dict) and f.get('name')]
        if isinstance(s.get('foe'), dict) and s['foe'].get('name') and all(f['name'] != s['foe']['name'] for f in foes):
            foes.append(s['foe'])
        names_now = set(f['name'] for f in foes)
        for f in foes:
            n = f['name']
            trace['foe_names'].add(n)
            seen_at.setdefault(n, now if trace['was_in'] and now - t0 > LOOK else -1e9)
            hp = f.get('hp') if isinstance(f.get('hp'), (int, float)) else None
            if hp is not None:
                if n in last_hp:
                    bf = burst_finding(last_hp[n] - hp, rule)
                    if bf:
                        trace['findings'].append(('a PvP hit above the burst rule', bf))
                if hp < 100 and n not in first_hit:
                    first_hit[n] = now
                last_hp[n] = hp
        for n in list(first_hit):
            if n not in names_now and last_hp.get(n, 100) < 60:
                secs = now - first_hit.pop(n)
                trace['kills'].append({'foe': n, 'secs': round(secs, 1)})
                f = ttk_finding(secs, rule)
                if f:
                    trace['findings'].append(('a PvP kill faster than the model allows', f))
        if stop and stop(trace):
            break
        if not inside:
            await io.sleep(LOOK)
            continue
        places = io.places()
        places[me] = s.get('place')
        for f in foes:
            places.setdefault(f['name'], s.get('place'))
        target, why = choose_target(me, foes, testers, places, classes, now, rng, engaged, seen_at, trace['target'])
        if target and target != trace['target']:
            if io.attack(target):
                trace['targets'] += 1
            else:
                trace['refused'] += 1
                target = None
        trace['target'] = target
        if target:
            engaged.setdefault(target, set()).add(me)
        thp = next((f.get('hp') for f in foes if f['name'] == target), None)
        if target and burst_due(thp) and io.burst():
            trace['bursts'] += 1
        heal_ready, pot_ready = io.heals()
        pos = s.get('pos')
        fpos = next(((f['x'], f['y'], f['z']) for f in foes if f['name'] == target and 'x' in f), None)
        if retreat_due(io.health, heal_ready, pot_ready) and isinstance(pos, dict) and fpos:
            st = retreat_step((pos['x'], pos['y'], pos['z']), fpos)
            if st:
                await io.step(st[0], st[1])
                trace['retreats'] += 1
        else:
            g = s.get('guide') or {}
            if g.get('mode') == 'walk' and isinstance(g.get('goal'), dict) and isinstance(pos, dict):
                pg = await io.helper('pvp path', 'pvp', 4.0)
                steps = TX.raid_path_steps((pg or {}).get('path')) if isinstance(pg, dict) and not pg.get('err') else []
                for dx, dy in steps[:STEPS]:
                    await io.step(dx, dy)
                    trace['steps'] += 1
                    await io.sleep(0.3)
        await io.sleep(LOOK)
    trace['secs'] = int(io.now() - t0)
    return trace


# ------------------------------------------------------------------------------------------------ the model (pvp_model.py)
def _fin(v):
    return None if v is None or (isinstance(v, float) and math.isinf(v)) else round(float(v), 1)


def model_rows(levels=(100, 500, 1000)):
    """{level: {'rows': {class: {kill0, kill1}}, 'matrix': {'A|B': verdict}}} of pvp_model.py (computed, not measured), or (None, why)"""
    try:
        import pvp_model as PM
        cfg, rule = PM.config(), PM.rules()
        res = PM.solve(PM.inputs(list(levels)), cfg, rule, list(levels))
    except Exception as e:  # noqa: BLE001 - the report still runs without the model
        return None, '%s: %s' % (type(e).__name__, e)
    out = {}
    for lv, t in res.items():
        out[lv] = {'rows': {c: {'kill0': _fin(r['kill0']), 'kill1': _fin(r['kill1'])} for c, r in t['rows'].items()},
                   'matrix': {'%s|%s' % k: v for k, v in t['matrix'].items()}}
    return out, None


def model_level(model, level):
    if not model:
        return None
    return min(model, key=lambda lv: (abs(int(lv) - int(level or 0)), int(lv)))


def expected(model, a_cls, b_cls, level):
    """the model's duel verdict for a_cls against b_cls at the nearest level (damage race), None when it has none"""
    lv = model_level(model, level)
    if lv is None:
        return None
    return model[lv]['matrix'].get('%s|%s' % (a_cls, b_cls))


def band(model, cls, level):
    """(kill0, kill1) seconds the model gives the class to kill the median class, without and with its healing"""
    lv = model_level(model, level)
    if lv is None:
        return None
    r = model[lv]['rows'].get(cls)
    return (r['kill0'], r['kill1']) if r else None


# ------------------------------------------------------------------------------------------------ talk
LINES = {
    'duel_ask': {'pt': ['x1?', 'bora x1?', 'x1 na marcha?', 'duelo?'], 'en': ['1v1?', 'duel?', 'fight me?']},
    'duel_yes': {'pt': ['bora', 'fechou, x1', 'vem'], 'en': ['sure', 'ok lets go', 'bring it']},
    'duel_no': {'pt': ['agora nao', 'depois, vlw'], 'en': ['not now', 'maybe later']},
    'arena': {'pt': ['bora arena?', 'arena 1v1 alguem?', 'fila da arena'], 'en': ['arena anyone?', 'queue arena?']},
    'bg_call': {'pt': ['bg? falta gente', 'bora bg'], 'en': ['bg anyone?', 'queue bg?']},
    'gg': {'pt': ['gg', 'boa luta', 'gg wp'], 'en': ['gg', 'gg wp', 'good fight']},
}
DUEL_RE = re.compile(r'(^|\s)(x1|1v1|duel|duelo|fight me)\b', re.I)


def line(kind, rng, lang=None):
    pool = LINES[kind]
    lang = lang or ('pt' if rng.random() < 0.6 else 'en')
    return rng.choice(pool[lang])


def duel_asked(text):
    return bool(text) and bool(DUEL_RE.search(text)) and text.strip().endswith('?')


# ------------------------------------------------------------------------------------------------ the clean-up
PLAYER_TABLES = ('chaos_arena_match_players', 'chaos_arena_ratings', 'chaos_pvp_ratings', 'chaos_pvp_players', 'chaos_pvp_season_rewards',
                 'chaos_pvpzone_players')
BOARDS = ('arena1v1', 'arena2v2', 'arena3v3', 'marches')


def clean_statements(present, tester_ids):
    """DELETEs of what the run's PvP made, by exact player ids: the arena matches with testers only (tester_closed.py's rule), the testers'
    match rows, arena ratings, season ratings and rewards, honor and Marches rows, and a leaderboard row of a PvP board (none is written:
    leaderboard.lua skips testers; a leftover would be a bug)"""
    present = set(present)
    ids = ','.join(str(int(i)) for i in sorted(set(tester_ids)))
    if not ids:
        return []
    st = [s for s in TCL.clean_statements(present & {'chaos_arena_matches', 'chaos_arena_match_players'}, tester_ids) if 'chaos_arena' in s]
    for t in PLAYER_TABLES:
        if t in present:
            st.append('DELETE FROM `%s` WHERE `player_id` IN (%s);' % (t, ids))
    if 'chaos_leaderboard' in present:
        st.append('DELETE FROM `chaos_leaderboard` WHERE `player_id` IN (%s) AND `board` IN (%s);' % (ids, ', '.join("'%s'" % b for b in BOARDS)))
    return st


# ------------------------------------------------------------------------------------------------ the run's numbers and the report
def new_pvp(rule=None):
    rule = rule or STOCK
    return {'enabled': False, 'off': '', 'rule': rule.get('source', ''),
            'arena': {'queued': 0, 'matched': 0, 'played': 0, 'ended': 0, 'left_queue': 0, 'modes': {}},
            'zone': {'entered': 0, 'duels': 0, 'skirmishes': 0, 'refused': 0},
            'open': {'asked': 0, 'accepted': 0, 'declined': 0, 'unanswered': 0},
            'bg': {'calls': 0, 'queued': 0, 'matches': 0, 'left_queue': 0, 'scores': []},
            'results': {}, 'duels': [], 'kills': [], 'ratings': {}, 'rating_reads': 0,
            'targets': 0, 'bursts': 0, 'retreats': 0, 'filtered': 0, 'findings': {}}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def record_result(stats, cls, result):
    row = stats['results'].setdefault(cls or '?', {'win': 0, 'loss': 0, 'draw': 0})
    if result in row:
        row[result] += 1


def record_duel(stats, kind, mode, a, b, winner):
    """a: {name, cls, level} of one side (1v1 or a duel), b the other, winner 'a', 'b' or 'draw'"""
    stats['duels'].append({'kind': kind, 'mode': mode, 'a': a, 'b': b, 'winner': winner})
    del stats['duels'][:-DUELS_KEEP]


def compare(stats, model):
    """(agree, disagree, unknown, [lines]) of the duels against the model's matrix; a duel two bots decided is a 'win' for a (or b)"""
    agree = dis = unk = 0
    for d in stats.get('duels') or []:
        a, b = d.get('a') or {}, d.get('b') or {}
        v = expected(model, a.get('cls'), b.get('cls'), max(a.get('level') or 0, b.get('level') or 0)) if model else None
        got = {'a': 'win', 'b': 'loss', 'draw': 'draw'}.get(d.get('winner'))
        if v is None or got is None:
            unk += 1
        elif v == got:
            agree += 1
        else:
            dis += 1
    return agree, dis, unk


def report_lines(stats, model=None, model_why=None):
    """the section "PvP and arena (O811)" of the report (stats: run.json `pvp`)"""
    if not stats:
        return []
    out = ['== PvP and arena (O811)']
    if not stats.get('enabled'):
        out.append('  off: %s' % (stats.get('off') or 'no walking run'))
        return out
    ar, z, op, bg = stats['arena'], stats['zone'], stats['open'], stats['bg']
    modes = ar.get('modes') or {}
    out.append('  arena: queued %d, matched %d, played to the end %d, left the queue unmatched %d; by mode: %s' % (
        ar['queued'], ar['matched'], ar['ended'], ar['left_queue'], ', '.join('%s %d' % (k, modes[k]) for k in sorted(modes)) or 'none'))
    out.append('  open PvP (the Marches): duels asked %d, accepted %d, declined %d, unanswered %d; duels fought %d, skirmishes %d, entries %d'
               % (op['asked'], op['accepted'], op['declined'], op['unanswered'], z['duels'], z['skirmishes'], z['entered']))
    sc = bg.get('scores') or []
    out.append('  battleground: calls %d, queued %d, matches %d%s' % (bg['calls'], bg['queued'], bg['matches'],
                                                                     ('; last scores ' + ', '.join('%d-%d' % tuple(s) for s in sc[-5:])) if sc else ''))
    out.append('  fight choices: targets %d, bursts %d, retreats %d; targets the bots\' own filter refused %d (a non-tester or outside a PvP place)'
               % (stats['targets'], stats['bursts'], stats['retreats'], stats['filtered']))
    res = stats.get('results') or {}
    if res:
        out.append('  wins / losses / draws by class: ' + ', '.join('%s %d/%d/%d' % (c, r['win'], r['loss'], r['draw']) for c, r in sorted(res.items())))
    if model:
        agree, dis, unk = compare(stats, model)
        out.append('  1v1 and duels against pvp_model.py\'s matrix (damage race, computed): %d agree, %d differ, %d not in the model' % (agree, dis, unk))
    else:
        out.append('  pvp_model.py not read%s' % ((': ' + model_why) if model_why else ''))
    kills = stats.get('kills') or []
    if kills:
        mean = sum(k['secs'] for k in kills) / float(len(kills))
        bands = [band(model, k.get('cls'), k.get('level')) for k in kills] if model else []
        bands = [b for b in bands if b and b[0] is not None]
        lo = sum(b[0] for b in bands) / float(len(bands)) if bands else None
        hi_v = [b[1] for b in bands if b[1] is not None]
        hi = sum(hi_v) / float(len(hi_v)) if hi_v else None
        out.append('  time to kill: %d kills, mean %.1f s; the model\'s band for the same classes: %s to %s s (no healing to with healing, '
                   'against the median class)' % (len(kills), mean, '%.1f' % lo if lo is not None else '-',
                                                  '%.1f' % hi if hi is not None else 'never'))
    rt = stats.get('ratings') or {}
    if rt:
        top = sorted(rt.items(), key=lambda r: -max(r[1].values()))[:6]
        out.append('  arena ratings read %d times; highest: %s (tester ratings never enter a ranking; the run removes them at its end)' % (
            stats.get('rating_reads', 0), ', '.join('%s %s' % (n, '/'.join('%s %d' % (m, v) for m, v in sorted(r.items()))) for n, r in top)))
    fs = stats.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
