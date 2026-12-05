#!/usr/bin/env python3
"""Realm War balance model (O864, docs/GUERRA_DOS_REINOS.md section 12), computed not measured.

usage: python3 -I server/tools/realm_war_model.py [--check] [--sim]

Reads the configs and the core's answers through tools/realm_war_numbers.lua (luajit, else lua5.3; run from server/) and
holds:
  points    the war points an hour of each source for the median class at the model levels (1500 / 2000 / 2500): hunting
            in a Frontier zone, rift tier 15, the Greater Rift at the tier the median class reaches, Ember Descent, the
            waystone tier of the level, pinnacle, invasion, Frontier Field; no source above maxRatio x the mean of the
            main others (hunt, rift, greater, descent, waystone, pinnacle); the realm boss bounded by its respawn
  week      a typical player's week (typicalHoursWeek over 7 days, the daily falloff, the weekly cap): a contested zone with
            the leading side at typicalSplit moves weekMove bar points; bar.ref is 2 x that week / zones within 10%; one
            night of one side alone (nightShare of a week) does not flip a zone
  sim       seeded weeks of two sides of every split in sim.splits: the smaller side wins sim.small of the weeks (the score
            is points per active player, the loser bonus the next week)
  rewards   the victory chest gold at most chestGoldShare of a typical week's hunting gold, its tokens at most
            chestTokensDays x the rift_clear daily token cap
  boss      the realm bosses' XML health within 3% of the pinnacle health for fullShares players at boss.level
  mirror    the Python copy of the core (content points, falloff, bar, owner, chest) equals the Lua answers
No flag prints the tables; --check exits 1 when a rule fails; --sim prints the simulation per split.
Limits live in data/scripts/chaos/realmwar_config.lua `model`. server/README.md "Realm War (O864)".
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.normpath(os.path.join(HERE, '..'))
BOSS_DIR = os.path.join(SERVER, 'data', 'monster', 'monsters', 'chaos', 'realmwar')
BOSS_FILES = {'Fallen Seraph': 'fallen_seraph.xml', 'Lord of the Pit': 'lord_of_the_pit.xml', 'Chaos Angel': 'chaos_angel.xml'}
MAIN = ('hunt', 'rift', 'greater', 'descent', 'waystone', 'pinnacle')
EXTRA = ('invasion', 'field')


# ------------------------------------------------------------------------------------------------ inputs
def load(lua=None):
    """the numbers of tools/realm_war_numbers.lua as a dict"""
    exe = lua or shutil.which('luajit') or shutil.which('lua5.3')
    if not exe:
        raise SystemExit('realm_war_model: needs luajit or lua5.3')
    out = subprocess.run([exe, 'tools/realm_war_numbers.lua'], cwd=SERVER, capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise SystemExit('realm_war_model: realm_war_numbers.lua failed: ' + out.stderr.strip())
    return json.loads(out.stdout)


def lerp(points, x, col=1):
    """linear between the rows (x, ...) of points, flat beyond"""
    if x <= points[0][0]:
        return points[0][col]
    for a, b in zip(points, points[1:]):
        if x <= b[0]:
            return a[col] + (b[col] - a[col]) * (x - a[0]) / (b[0] - a[0])
    return points[-1][col]


# ------------------------------------------------------------------------------------------------ the core, mirrored
def content_points(cfg, kind, level):
    p = cfg['points'].get(kind)
    if isinstance(p, (int, float)):
        return p
    if not isinstance(p, dict):
        return 0
    f = min(1.0, max(0.0, (level - p['from']) / (p['to'] - p['from'])))
    return math.floor(p['lo'] + (p['hi'] - p['lo']) * f + 0.5)


def dr(cfg, day_act, amount):
    out, pos, left = 0.0, day_act, amount
    for b in cfg['daily']['bands']:
        if left <= 0:
            break
        room = max(0, b['upTo'] - pos) if 'upTo' in b else left
        take = min(left, room)
        if take > 0:
            out += take * b['mult']
            pos += take
            left -= take
    return out


def source_points(cfg, kind, level, char_level):
    """the points one content source offers before the falloff (realmwar.lua W.onSource): an invasion pays its share (0..1) of
    points.invasion, a waystone below its `from` pays nothing, a character under minContentLevel nothing"""
    if char_level < cfg.get('minContentLevel', 0):
        return 0
    if kind == 'invasion':
        share = max(0.0, min(1.0, float(level)))
        return math.floor(cfg['points']['invasion'] * share + 0.5)
    if kind == 'waystone' and level < cfg['points']['waystone']['from']:
        return 0
    return content_points(cfg, kind, level)


def expected_gain(cfg, kind, level, char_level, before, now):
    """the war points one source credits (realmwar_core.lua K.gain of kind activity): the week and day roll of K.roll, the daily
    falloff on the war day's activity, the carry, the weekly cap. before = {week, day, dayAct, carry, capPts}, now = {week, day}"""
    pts = source_points(cfg, kind, level, char_level)
    if pts <= 0:
        return 0
    day_act, carry, cap = float(before.get('dayAct') or 0), float(before.get('carry') or 0), float(before.get('capPts') or 0)
    if before.get('week') != now.get('week'):
        day_act, carry, cap = 0.0, 0.0, 0.0
    elif before.get('day') != now.get('day'):
        day_act = 0.0
    value = dr(cfg, day_act, pts) + carry
    whole = math.floor(value + 1e-9)
    return int(min(whole, max(0, cfg['weekCap'] - cap)))


def bar_move(cfg, s, h):
    b = cfg['bar']
    move = b['gain'] * (s - h) / max(s + h, b['ref'])
    return min(b['maxWeek'], max(-b['maxWeek'], move))


def per_capita(cfg, pts, act, side, last_loser):
    return pts / max(1, act) * ((1 + cfg['loserBonus']) if side == last_loser else 1)


def bar_now(cfg, start, zp, active, last_loser):
    s = per_capita(cfg, zp[0], active[0], 'sky', last_loser)
    h = per_capita(cfg, zp[1], active[1], 'hell', last_loser)
    bar = start + bar_move(cfg, s, h)
    return math.floor(min(cfg['bar']['max'], max(cfg['bar']['min'], bar)) + 0.5)


def owner(cfg, prev, bar):
    if bar >= cfg['bar']['flipAt']:
        return 'sky'
    if bar <= -cfg['bar']['flipAt']:
        return 'hell'
    return prev


def chest_gold(cfg, kind, gold_per_hour):
    return math.floor(gold_per_hour * cfg['rewards'][kind]['goldHours'] / 1000 + 0.5) * 1000


def close(a, b):
    """equal to the 10 digits realm_war_numbers.lua prints"""
    return abs(a - b) <= 1e-8 * max(1.0, abs(a), abs(b))


def mirror(n):
    """[(ok, text)] the Python core against the Lua vectors"""
    cfg, v, out = n['cfg'], n['vectors'], []
    bad = [r for r in v['content'] if content_points(cfg, r[0], r[1]) != r[2]]
    out.append((not bad, 'mirror: content points %d rows%s' % (len(v['content']), ', bad %r' % bad[:3] if bad else '')))
    bad = [r for r in v['dr'] if not close(dr(cfg, r[0], r[1]), r[2])]
    out.append((not bad, 'mirror: daily falloff %d rows%s' % (len(v['dr']), ', bad %r' % bad[:3] if bad else '')))
    bad = [r for r in v['barMove'] if not close(bar_move(cfg, r[0], r[1]), r[2])]
    out.append((not bad, 'mirror: bar move %d rows%s' % (len(v['barMove']), ', bad %r' % bad[:3] if bad else '')))
    bad = [r for r in v['barNow'] if bar_now(cfg, r[0], (r[1], r[2]), (r[3], r[4]), r[5]) != r[6]]
    out.append((not bad, 'mirror: live bar %d rows%s' % (len(v['barNow']), ', bad %r' % bad[:3] if bad else '')))
    bad = [r for r in v['owner'] if owner(cfg, r[0], r[1]) != r[2]]
    out.append((not bad, 'mirror: owner %d rows%s' % (len(v['owner']), ', bad %r' % bad[:3] if bad else '')))
    bad = [r for r in v['chest'] if chest_gold(cfg, r[1], lerp(n['hunting'], r[0])) != r[2]]
    out.append((not bad, 'mirror: chest gold %d rows%s' % (len(v['chest']), ', bad %r' % bad[:3] if bad else '')))
    return out


# ------------------------------------------------------------------------------------------------ points an hour
def rates(n, level):
    """{source: points an hour} for the median class at level (before the daily falloff)"""
    cfg = n['cfg']
    m, pts = cfg['model'], cfg['points']
    kills = lerp(n['huntKills'], level) * m['frontierKills']
    elite = m['eliteShare']
    hunt = kills * ((1 - elite) * pts['kill']['normal'] + elite * pts['kill']['rare'])
    rift = content_points(cfg, 'rift', m['riftTier']) * 3600 / (m['riftRunSeconds'] + m['riftAround'])
    gtier = round(lerp(n['greaterReach'], level, 1))
    gsec = lerp(n['greaterReach'], level, 2) + n['riftAround']
    greater = content_points(cfg, 'greater', gtier) * 3600 / gsec
    descent = content_points(cfg, 'descent', n['descent']['depth']) * 60 / n['descent']['minutes']
    wtier = round(lerp(m['waystoneTier'], level))
    waystone = content_points(cfg, 'waystone', wtier) * 3600 / lerp(m['waystoneSeconds'], level)
    pinnacle = pts['pinnacle'] * 3600 / m['pinnacleSeconds']
    invasion = pts['invasion'] * m['invasionShare'] * 60 / n['invasionMinutes']
    field = pts['field'] * m['fieldWinRate'] * 3600 / m['fieldSeconds']
    return {'hunt': hunt, 'rift': rift, 'greater': greater, 'descent': descent, 'waystone': waystone,
            'pinnacle': pinnacle, 'invasion': invasion, 'field': field}


def mean_main(r, skip=None):
    vals = [r[k] for k in MAIN if k != skip]
    return sum(vals) / len(vals)


def week_points(n, hours, rate):
    """the activity points of a week of `hours` at `rate` an hour: 7 equal days, the falloff, the weekly cap"""
    cfg = n['cfg']
    day = dr(cfg, 0, hours / 7.0 * rate)
    return min(cfg['weekCap'], 7 * day)


def typical_week(n, level):
    m = n['cfg']['model']
    return week_points(n, m['typicalHoursWeek'], mean_main(rates(n, level)))


def week_move(n, level):
    cfg = n['cfg']
    w = typical_week(n, level)
    split = cfg['model']['typicalSplit']
    zone = 2 * w / cfg['zones']
    return bar_move(cfg, split * zone, (1 - split) * zone), w


def night_move(n, level):
    cfg = n['cfg']
    w = typical_week(n, level)
    return bar_move(cfg, cfg['model']['nightShare'] * w / cfg['zones'], 0)


# ------------------------------------------------------------------------------------------------ simulation
class Rng:
    """Park-Miller minimal standard; deterministic"""

    def __init__(self, seed):
        self.s = seed % 2147483647 or 1

    def next(self):
        self.s = self.s * 16807 % 2147483647
        return self.s / 2147483647.0

    def gauss(self):
        u1 = max(self.next(), 1e-12)
        return math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * self.next())


def simulate(n, split, level=2000):
    """(small side's win share, weeks) over sim.weeks of a sky share `split` of sim.players"""
    cfg = n['cfg']
    sim = cfg['model']['sim']
    rng = Rng(sim['seed'] + int(round(split * 1000)))
    players = {'sky': int(round(sim['players'] * split))}
    players['hell'] = sim['players'] - players['sky']
    rate = mean_main(rates(n, level))
    hours = cfg['model']['typicalHoursWeek']
    sigma = sim['hoursSigma']
    wins = {'sky': 0, 'hell': 0}
    last_loser = ''
    for _ in range(sim['weeks']):
        score = {}
        for side in ('sky', 'hell'):
            total, active = 0.0, 0
            for _p in range(players[side]):
                if rng.next() >= sim['active']:
                    continue
                h = hours * math.exp(sigma * rng.gauss() - sigma * sigma / 2)
                total += week_points(n, h, rate)
                active += 1
            score[side] = per_capita(cfg, total, active, side, last_loser)
        if score['sky'] == score['hell']:
            continue
        win = 'sky' if score['sky'] > score['hell'] else 'hell'
        wins[win] += 1
        last_loser = 'hell' if win == 'sky' else 'sky'
    small = 'sky' if players['sky'] <= players['hell'] else 'hell'
    weeks = wins['sky'] + wins['hell']
    return wins[small] / max(1, weeks), weeks, small


# ------------------------------------------------------------------------------------------------ bosses
def boss_health(name):
    path = os.path.join(BOSS_DIR, BOSS_FILES[name])
    m = re.search(r'<health\s+now="(\d+)"\s+max="(\d+)"', open(path, encoding='utf-8').read())
    if not m:
        raise SystemExit('realm_war_model: no health in %s' % path)
    return int(m.group(2))


def pinnacle_party_health(n):
    cfg = n['cfg']
    rows = sorted((b['level'], b['health'], b['perExtra']) for b in n['pinnacle'])
    lvl = cfg['boss']['level']
    health = lerp(rows, lvl, 1)
    extra = lerp(rows, lvl, 2)
    return health * (1 + extra * (cfg['boss']['fullShares'] - 1))


# ------------------------------------------------------------------------------------------------ the checks
def checks(n):
    cfg = n['cfg']
    m = cfg['model']
    out = list(mirror(n))
    out.append((cfg['enabled'] is False, 'switch: realmwar_config.lua enabled = false (ships off)'))
    for level in m['levels']:
        r = rates(n, level)
        for k in MAIN + EXTRA:
            ratio = r[k] / mean_main(r, skip=k)
            out.append((ratio <= m['maxRatio'], 'points %d: %-8s %6.0f an hour, %.2f x the mean of the others (at most %.2f)'
                        % (level, k, r[k], ratio, m['maxRatio'])))
    boss_week = cfg['bossZones'] * 7 * 24 / cfg['boss']['respawnHours'] * cfg['points']['realmBoss']
    out.append((boss_week <= m['maxRatio'] * cfg['weekCap'],
                'points: realm boss at most %.0f a week by its respawn (%d zone(s)), at most %.2f x the weekly cap %d'
                % (boss_week, cfg['bossZones'], m['maxRatio'], cfg['weekCap'])))
    lo, hi = m['weekMove']
    for level in m['levels']:
        move, w = week_move(n, level)
        out.append((lo <= move <= hi, 'week %d: a typical week (%.0f points) moves a contested zone %.1f bar points (%d-%d)'
                    % (level, w, move, lo, hi)))
        night = night_move(n, level)
        out.append((abs(night) < cfg['bar']['flipAt'], 'week %d: one night of one side alone moves %.1f, under the flip at %d'
                    % (level, night, cfg['bar']['flipAt'])))
    mid = m['levels'][len(m['levels']) // 2]
    want = 2 * typical_week(n, mid) / cfg['zones']
    gap = abs(cfg['bar']['ref'] - want) / want
    out.append((gap <= 0.10, 'week: bar.ref %d against 2 x the typical week / %d zones at level %d = %.0f (%.1f%%, at most 10%%)'
                % (cfg['bar']['ref'], cfg['zones'], mid, want, gap * 100)))
    slo, shi = m['sim']['small']
    for split in m['sim']['splits']:
        share, weeks, small = simulate(n, split)
        out.append((slo <= share <= shi, 'sim %.0f/%.0f: the smaller side (%s) wins %.1f%% of %d weeks (%.0f-%.0f%%)'
                    % (split * 100, (1 - split) * 100, small, share * 100, weeks, slo * 100, shi * 100)))
    for level in m['levels']:
        gph = lerp(n['hunting'], level)
        gold = chest_gold(cfg, 'victory', gph)
        cap = m['chestGoldShare'] * m['typicalHoursWeek'] * gph
        out.append((gold <= cap, 'rewards %d: victory chest %d gold, at most %.0f (%.0f%% of a %d hour hunting week)'
                    % (level, gold, cap, m['chestGoldShare'] * 100, m['typicalHoursWeek'])))
        cons = chest_gold(cfg, 'consolation', gph)
        out.append((cons <= gold, 'rewards %d: consolation chest %d gold, not above the victory chest' % (level, cons)))
    tok = cfg['rewards']['victory']['tokens']
    tcap = m['chestTokensDays'] * n['riftClearCap']
    out.append((tok <= tcap, 'rewards: victory chest %d tokens, at most %.0f (%.1f x the rift_clear daily cap %d)'
                % (tok, tcap, m['chestTokensDays'], n['riftClearCap'])))
    out.append((cfg['rewards']['consolation']['tokens'] <= tok, 'rewards: consolation tokens not above the victory chest'))
    want = pinnacle_party_health(n)
    for side, name in sorted(cfg['boss']['monsters'].items()):
        h = boss_health(name)
        gap = abs(h - want) / want
        out.append((gap <= 0.03, 'boss: %s %d health, the pinnacle health for %d at level %d is %.0f (%.1f%%, at most 3%%)'
                    % (name, h, cfg['boss']['fullShares'], cfg['boss']['level'], want, gap * 100)))
    return out


def table(n):
    cfg = n['cfg']
    lines = ['Realm War points an hour (median class, before the daily falloff)', '']
    lines.append('%-10s' % 'source' + ''.join('%10d' % lvl for lvl in cfg['model']['levels']))
    rs = [rates(n, lvl) for lvl in cfg['model']['levels']]
    for k in MAIN + EXTRA:
        lines.append('%-10s' % k + ''.join('%10.0f' % r[k] for r in rs))
    lines.append('')
    for lvl in cfg['model']['levels']:
        move, w = week_move(n, lvl)
        lines.append('level %d: typical week %.0f points, contested zone moves %.1f, one night alone %.1f'
                     % (lvl, w, move, night_move(n, lvl)))
    return '\n'.join(lines)


def main(argv):
    flags = set(argv)
    if flags - {'--check', '--sim'}:
        print(__doc__)
        return 1
    n = load()
    if '--sim' in flags:
        for split in n['cfg']['model']['sim']['splits']:
            share, weeks, small = simulate(n, split)
            print('split %.2f: smaller side %s wins %.1f%% of %d weeks' % (split, small, share * 100, weeks))
        return 0
    res = checks(n)
    if '--check' in flags:
        bad = [t for ok, t in res if not ok]
        for t in bad:
            print('FAIL ' + t)
        print('realm_war_model: %d checks, %d failed' % (len(res), len(bad)))
        return 1 if bad else 0
    print(table(n))
    print('')
    for ok, t in res:
        print(('ok   ' if ok else 'FAIL ') + t)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
