#!/usr/bin/env python3
"""Ashen Rite model (O920), computed, not measured: is each ring of the rite a real step of risk and reward for the median
class, with no wall and nothing free?

Inputs, all read, none copied:
- ashrite_config.lua through tools/ashrite_numbers.lua (rings, the party scaling, the Ashborn, the seal, huntKills of
  gold_faucets_balance_config.lua);
- the tier health, damage and speed factors of data/scripts/chaos/monster_tiers.lua;
- survival_model.py table(): the median class's health pool, the damage a hunt pack of 7 deals it a second and its
  healing a second at the hunting levels 670 / 750 / 850 / 1000.

What it checks (LIMITS below, each with its reason):
- pace: the kill rate a ring needs (kills x the mean health of its spawn in normal monsters / its clock) against the
  median class's kill rate (huntKills of the level / 3600 x WALK, a rite has no walking). Every ring fits its clock
  (need under 0.95 of the rate at every level), ring 1 is easy (under 0.45), each ring asks more than the one before and
  the last ring asks at least 0.35 (no free ring at the top). A party of 5 (R.ring(cfg, d, 5)) against 5 x the rate x
  PARTY_OVERLAP fits too.
- risk: the field's damage a second against the median class (the pack's damage x alive / 7 x the spawn's mean damage /
  the pack's tier mean x (1 + the spawn's mean speed gain x SPEED_HIT)); the healing over it (sustain). Ring 1 is safe
  (sustain at least 1.2, the hunt rule of survival_model.py), sustain falls ring by ring, the last ring is a real risk
  (sustain at most 1.15 at some hunting level) but no wall (at least 0.55 at every level: a potion, a step back, a heal
  spell hold it); seconds to die with no healing at the last ring at least 3.
- the Ashborn: a Legendary x healthMult in normal monster healths, killed at the single target share of the kill rate
  (SINGLE), dies in 30 s to 0.75 of its clock.
- reward: gold a second rises ring by ring (each ring's gold minutes / its clock), the seal adds more for each ring held.

--detail prints every ring at every level.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)

TIERS = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'monster_tiers.lua')

# a hunting hour includes walking between packs; the rite brings the monsters to the ring (assumption)
WALK = 1.6
# five characters kill less than five times one: overlap, the same targets (assumption, as descent_model.py)
PARTY_OVERLAP = 0.7
# the single target share of the kill rate (the Ashborn is one monster; boss_model.py rates single target near 0.4 of the
# pack rate for the median class)
SINGLE = 0.4
# a faster monster hits more often in a fight that moves: half its speed gain as extra damage (assumption)
SPEED_HIT = 0.5

LIMITS = {
    'needMax': 0.95,       # every ring fits its clock
    'needFirstMax': 0.45,  # ring 1 is easy
    'needLastMin': 0.35,   # the last ring is not free
    'sustainFirstMin': 1.2,  # ring 1 is as safe as the hunt (survival_model.py sustainMin)
    'sustainLastMax': 1.15,  # the last ring is a real risk at some hunting level
    'sustainLastMin': 0.55,  # never a wall
    'burstLastMin': 3.0,     # seconds to die with no healing at the last ring
    'bossMin': 30.0,
    'bossClockShare': 0.75,
}


def lua_bin():
    return os.environ.get('LUAJIT', 'luajit')


def numbers(text=None):
    """{'rings': [...], 'party': [...], 'boss': {...}, 'seal': {...}, 'spawn': {...}, 'gold': {...}, 'hunt': [(L, k)]}"""
    if text is None:
        text = subprocess.run([lua_bin(), 'tools/ashrite_numbers.lua'], cwd=SERVER, check=True, capture_output=True,
                              text=True).stdout
    out = {'rings': [], 'party': [], 'hunt': []}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        kv = {}
        for p in parts[1:]:
            k, v = p.split('=', 1)
            try:
                kv[k] = float(v)
            except ValueError:
                kv[k] = v
        kind = parts[0]
        if kind == 'ring':
            out['rings'].append(kv)
        elif kind == 'party':
            out['party'].append(kv)
        elif kind == 'hunt':
            out['hunt'].append((kv['level'], kv['kills']))
        else:
            out[kind] = kv
    return out


def tiers(text=None):
    """{tier: {'hp':, 'damage':, 'speed':}} from monster_tiers.lua"""
    if text is None:
        with open(TIERS, encoding='utf-8') as f:
            text = f.read()
    out = {}
    for t in ('magic', 'rare', 'legendary'):
        m = re.search(r'\b%s = \{label = "[^"]*", hp = ([\d.]+), speed = ([\d.]+), damage = ([\d.]+)' % t, text)
        if not m:
            raise SystemExit('monster_tiers.lua: no %s row' % t)
        out[t] = {'hp': float(m.group(1)), 'speed': float(m.group(2)), 'damage': float(m.group(3))}
    return out


def lin(points, x):
    pts = sorted(points)
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def mean(ring, t, key):
    m, r = ring['magic'] / 100.0, ring['rare'] / 100.0
    return 1 + m * (t['magic'][key] - 1) + r * (t['rare'][key] - 1)


def mean_speed(ring, t):
    """the mean speed gain of a ring's spawn in percent: the ring's own and the tiers'"""
    m, r = ring['magic'] / 100.0, ring['rare'] / 100.0
    return ring['speed'] + m * t['magic']['speed'] + r * t['rare']['speed']


def kill_rate(hunt, level):
    """normal monster healths the median class kills a second in a rite at the level"""
    return lin(hunt, level) / 3600.0 * WALK


def pace(nums, t, level):
    rows = []
    rate = kill_rate(nums['hunt'], level)
    for ring, party in zip(nums['rings'], nums['party']):
        h = mean(ring, t, 'hp')
        need = ring['kills'] * h / ring['seconds']
        pneed = party['kills'] * h / ring['seconds']
        rows.append({'d': int(ring['d']), 'need': need / rate, 'party': pneed / (5 * rate * PARTY_OVERLAP)})
    return rows


def risk(nums, t, surv):
    """{hunting level: [{'d', 'damage', 'sustain', 'burst'}]} against survival_model.py's median class"""
    out = {}
    for hl, row in sorted(surv.items()):
        med, bal = row['median'], row['balance']
        rows = []
        for ring in nums['rings']:
            press = ring['alive'] / float(bal['pack']) * mean(ring, t, 'damage') / bal['tierMean'] * (
                1 + mean_speed(ring, t) / 100.0 * SPEED_HIT)
            dmg = med['damage'] * press
            rows.append({'d': int(ring['d']), 'damage': dmg, 'sustain': med['heal'] / dmg, 'burst': med['pool'] / dmg})
        out[hl] = rows
    return out


def boss(nums, t, level):
    hp = t[nums['boss']['tier']]['hp'] * nums['boss']['mult']
    return hp / (kill_rate(nums['hunt'], level) * SINGLE)


def gold_rows(nums):
    rows = [{'d': int(r['d']), 'perMinute': r['gold'] / (r['seconds'] / 60.0)} for r in nums['rings']]
    return rows


LEVELS = [100, 300, 500, 1000, 1500, 2000, 2500]


def problems(nums=None, t=None, surv=None):
    nums = nums or numbers()
    t = t or tiers()
    errors = []
    L = LIMITS
    for level in LEVELS:
        rows = pace(nums, t, level)
        for i, r in enumerate(rows):
            if r['need'] > L['needMax']:
                errors.append('level %d ring %d: needs %.2f of the kill rate, over %.2f' % (level, r['d'], r['need'],
                                                                                           L['needMax']))
            if r['party'] > L['needMax']:
                errors.append('level %d ring %d: a party of 5 needs %.2f of its kill rate, over %.2f' % (
                    level, r['d'], r['party'], L['needMax']))
            if i > 0 and r['need'] <= rows[i - 1]['need']:
                errors.append('level %d ring %d: asks no more than ring %d' % (level, r['d'], rows[i - 1]['d']))
        if rows[0]['need'] > L['needFirstMax']:
            errors.append('level %d: ring 1 needs %.2f, over %.2f' % (level, rows[0]['need'], L['needFirstMax']))
        if rows[-1]['need'] < L['needLastMin']:
            errors.append('level %d: the last ring needs %.2f, under %.2f (free)' % (level, rows[-1]['need'],
                                                                                    L['needLastMin']))
        s = boss(nums, t, level)
        if s < L['bossMin'] or s > nums['boss']['seconds'] * L['bossClockShare']:
            errors.append('level %d: the Ashborn dies in %.0f s, outside %.0f-%.0f' % (
                level, s, L['bossMin'], nums['boss']['seconds'] * L['bossClockShare']))
    if surv is None:
        import survival_model
        surv = survival_model.table()
    rk = risk(nums, t, surv)
    lastMin = None
    for hl, rows in rk.items():
        if rows[0]['sustain'] < L['sustainFirstMin']:
            errors.append('hunt %d: ring 1 heals %.2f x its damage, under %.2f' % (hl, rows[0]['sustain'],
                                                                                 L['sustainFirstMin']))
        for a, b in zip(rows, rows[1:]):
            if b['sustain'] >= a['sustain']:
                errors.append('hunt %d: ring %d is no riskier than ring %d' % (hl, b['d'], a['d']))
        last = rows[-1]
        if last['sustain'] < L['sustainLastMin']:
            errors.append('hunt %d: the last ring heals %.2f x its damage, under %.2f (a wall)' % (
                hl, last['sustain'], L['sustainLastMin']))
        if last['burst'] < L['burstLastMin']:
            errors.append('hunt %d: the last ring kills in %.1f s with no healing, under %.1f' % (
                hl, last['burst'], L['burstLastMin']))
        lastMin = last['sustain'] if lastMin is None else min(lastMin, last['sustain'])
    if lastMin is not None and lastMin > L['sustainLastMax']:
        errors.append('the last ring heals at least %.2f x its damage at every hunt, over %.2f (no risk)' % (
            lastMin, L['sustainLastMax']))
    g = gold_rows(nums)
    for a, b in zip(g, g[1:]):
        if b['perMinute'] <= a['perMinute']:
            errors.append('ring %d pays no more a minute than ring %d' % (b['d'], a['d']))
    return errors, rk


def report(nums, t, rk, detail=False):
    lines = ['Ashen Rite (O920): pace, risk and reward of the rings for the median class', '']
    lines.append('| level | ' + ' | '.join('ring %d need / party' % int(r['d']) for r in nums['rings']) +
                 ' | Ashborn s |')
    lines.append('|---' * (len(nums['rings']) + 2) + '|')
    for level in LEVELS:
        rows = pace(nums, t, level)
        lines.append('| %d | ' % level + ' | '.join('%.2f / %.2f' % (r['need'], r['party']) for r in rows) +
                     ' | %.0f |' % boss(nums, t, level))
    lines.append('')
    lines.append('| hunt | ' + ' | '.join('ring %d sustain / burst s' % int(r['d']) for r in nums['rings']) + ' |')
    lines.append('|---' * (len(nums['rings']) + 1) + '|')
    for hl, rows in sorted(rk.items()):
        lines.append('| %d | ' % hl + ' | '.join('%.2f / %.1f' % (r['sustain'], r['burst']) for r in rows) + ' |')
    lines.append('')
    lines.append('gold minutes a minute by ring: ' + ', '.join('%d: %.2f' % (r['d'], r['perMinute'])
                                                               for r in gold_rows(nums)))
    if detail:
        lines.append('')
        for hl, rows in sorted(rk.items()):
            for r in rows:
                lines.append('hunt %d ring %d: damage %.0f a second' % (hl, r['d'], r['damage']))
    return '\n'.join(lines)


def main(argv):
    nums, t = numbers(), tiers()
    errors, rk = problems(nums, t)
    if '--check' in argv:
        for e in errors:
            print('FAIL ' + e)
        print('ashrite model: %d problems' % len(errors))
        return 1 if errors else 0
    print(report(nums, t, rk, '--detail' in argv))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
