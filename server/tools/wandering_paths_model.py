#!/usr/bin/env python3
"""Wandering Paths model (O964), computed, not measured: does a path of the guide pay within the gold faucets rule, and
does each gold option buy more risk and more reward the dearer it is?

Inputs, all read, none copied: wandering_paths_config.lua, the core's P.expect, P.price and P.goldRow, the curve of
hunt_gold_config.lua `hunting` and gold_faucets_balance_config.lua (limit, party, coinShare, goblin, wanderingPaths),
through tools/wandering_paths_numbers.lua (luajit, or LUAJIT=lua5.3).

What it checks at levels 400 / 1000 / 1500 / 2000 / 2500:
- gold: a path's gold an hour (the kills against a hunt's corpse gold, the boons' goblin and coffer, minus the price) is at
  most `limit` x the curve: the plain roll, each gold option alone (solo and a party sharing the price) and every option
  in a party (the most a character takes). The model computes the row again from the numbers and holds it equal to
  P.goldRow (gold_faucets_model.lua uses the same function).
- monotone: the options sorted by price (raise, addmod, harder): each buys strictly more risk (P.expect power: the hunt's
  level, the monsters' health and damage, the other modifiers' own reward fields) and strictly more gold (the gross gold
  of P.goldRow: the hunt's level, the extra monsters, quantity, the boons) than the cheaper one. Every option also adds to
  the item and experience reward (P.expect reward: the hunt's level x quantity x rarity x experience, capped); that part
  need not rise with the price, because the caps of bonusCap hold the dearest paths.
- a sink: an option never gives back in gold over a path what it costs (the gross gold it adds over the path's hours is
  under its price); the rest of its reward is experience and rarity.
- prices: each option's price grows with the level, a reroll costs something and each reroll more than the one before.

--detail prints every number.
"""
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # python -I leaves the script's folder out of sys.path (survival_model)
SERVER = os.path.dirname(HERE)

# the order of the options by price (wandering_paths_config.lua options: raise < addmod < harder)
ORDER = ['raise', 'addmod', 'harder']
# P.goldRow and this model agree within this share
TOL = 1e-6


def lua_bin():
    return os.environ.get('LUAJIT', 'luajit')


def numbers(text=None):
    if text is None:
        text = subprocess.run([lua_bin(), 'tools/wandering_paths_numbers.lua'], cwd=SERVER, check=True,
                              capture_output=True, text=True).stdout
    return json.loads(text)


def gold_row(e, row, price, party, around, share, hunt_at):
    """P.goldRow again: kills, own, ratio. hunt_at(level) is the curve an hour."""
    seconds = e['seconds']
    hours = (seconds + around) / 3600.0
    inside = seconds / float(seconds + around)
    L = row['level']
    kills = (hunt_at(L * e['ratio']) / hunt_at(L) * (1 + e['extras'] * share)
             * (1 + e['quantity'] / 100.0 * (1 - row['coin'])) * inside)
    boons = e['gilded'] / 100.0 * row['goblin'] + e['coffer'] / 100.0 * row['coffer']
    own = (boons - price / float(max(1, party))) / hours
    return {'kills': kills, 'own': own, 'ratio': own / hunt_at(L) + kills, 'hours': hours}


def problems(nums):
    errs = []
    limit = nums['limit']
    for row in nums['levels']:
        L = row['level']
        sets = {s['name']: s for s in row['sets']}
        # the curve at the hunt's level, read back from the Lua row (the model checks the rest of the formula)
        for s in row['sets']:
            e = s['e']
            g = s['gross']
            inside = e['seconds'] / float(e['seconds'] + nums['around'])
            factor = (1 + e['extras'] * nums['share']) * (1 + e['quantity'] / 100.0 * (1 - row['coin'])) * inside
            curve_ratio = g['kills'] / factor if factor > 0 else 1.0
            hunt_at = (lambda lv, L=L, h=row['hunt'], cr=curve_ratio: h if lv == L else h * cr)
            for key, party, price in (('gross', 1, 0), ('solo', 1, s['price']), ('party', nums['party'], s['price'])):
                mine = gold_row(e, row, price, party, nums['around'], nums['share'], hunt_at)
                lua = s[key]
                if abs(mine['ratio'] - lua['ratio']) > TOL * max(1.0, abs(lua['ratio'])):
                    errs.append('level %d %s %s: the model %.6f, P.goldRow %.6f' % (L, s['name'], key, mine['ratio'],
                                                                                    lua['ratio']))
            if e['ratio'] < 0.8 or e['ratio'] > 1.25:
                errs.append('level %d %s: the hunt is %.2f x the level (the window is 0.85-1.15)' % (L, s['name'],
                                                                                                  e['ratio']))
            for key in ('solo', 'party'):
                if s[key]['ratio'] > limit + 1e-9:
                    errs.append('level %d %s (%s): %.2f x the curve, above %.2f' % (L, s['name'], key,
                                                                                s[key]['ratio'], limit))
        plain = sets['plain']
        prev = None
        for k in ORDER:
            s = sets[k]
            dp = s['e']['power'] - plain['e']['power']
            dr = s['e']['reward'] - plain['e']['reward']
            dg = s['gross']['ratio'] - plain['gross']['ratio']
            if dp <= 0 or dr <= 0 or dg <= 0:
                errs.append('level %d %s: buys no more risk or reward than the plain roll (power %+.3f, reward %+.3f, '
                            'gold %+.3f)' % (L, k, dp, dr, dg))
            if prev is not None:
                if s['price'] <= prev['price']:
                    errs.append('level %d %s: price %d not above %s (%d)' % (L, k, s['price'], prev['name'],
                                                                             prev['price']))
                if dp <= prev['dp'] or dg <= prev['dg']:
                    errs.append('level %d %s: dearer than %s but not more risk and gold (power %+.3f / %+.3f, gold '
                                '%+.3f / %+.3f)' % (L, k, prev['name'], dp, prev['dp'], dg, prev['dg']))
            back = dg * row['hunt'] * s['gross']['hours']
            if back >= s['price']:
                errs.append('level %d %s: gives back %d gold over a path for a price of %d (not a sink)' % (
                    L, k, back, s['price']))
            prev = {'name': k, 'price': s['price'], 'dp': dp, 'dr': dr, 'dg': dg}
        rr = row['rerolls']
        if not rr or rr[0] <= 0 or any(b <= a for a, b in zip(rr, rr[1:])):
            errs.append('level %d: rerolls must cost something and grow (%s)' % (L, rr))
    levels = nums['levels']
    for a, b in zip(levels, levels[1:]):
        for k in ORDER:
            if b['prices'][k] < a['prices'][k]:
                errs.append('%s: price falls from level %d to %d' % (k, a['level'], b['level']))
    return errs


# ------------------------------------------------------------------ survival (O979)
# Live tester run of 2026-12-11 (sixth): a level 984-1000 Mystic died three times on the check's path (every option bought: raise,
# addmod, harder): one capped hit of 60 % (raw 90 %) of a Dread elite, packs of 108-155 % in 5 s. The model holds the hardest roll
# the options allow against the median class of tools/survival_model.py in the hunt at the top of the bought window.
SURVIVAL_LEVELS = [400, 700, 1000, 1500, 2000, 2500]
SUSTAIN_MIN = 0.9    # the median class heals at least 0.9 x the stacked pack damage (bargain_model.py's rule) ...
DIE_MIN = 20.0       # ... or lives at least 20 s in the stacked pack (time to retreat: the path is a choice, never a wall)
WORSE_MAX = 1.85     # every roll: its hardest stack presses at most 1.85 x the plain hunt (hitBudget.pressure 1.5 and the ground)
GROUND_STAND = 0.4   # share of the time a member stands on Scorched Earth / Rimefloor (two plus patches within 2 sqm of it)


def stack_eval(t, st):
    """the median class in the hunt pack of t (survival_model.table row) under a stack (P.hitFactors: hit = the pack's damage
    against a hunt's after the budget, ground, heal): sustain (healing / damage), die (seconds with the healing), pressure
    (damage / healing), each the median of the classes' own, as survival_model and bargain_model take it"""
    sus, die, press = [], [], []
    for r in t['rows'].values():
        damage = r['damage'] * st['hit'] + r['health'] * st['ground'] / 100.0 * GROUND_STAND
        heal = r['heal'] * st['heal']
        sus.append(heal / damage if damage > 0 else float('inf'))
        die.append(float('inf') if heal >= damage else r['pool'] / (damage - heal))
        press.append(damage / heal if heal > 0 else float('inf'))
    return {'sustain': statistics.median(sus), 'die': statistics.median(die), 'pressure': statistics.median(press)}


def survival_rows(nums, table=None):
    """per level two rolls: `plain` (no option bought: the hunt at the top of the window, the stacks a roll gives) and `all`
    (every option: the hunt at the top of the raised window, the stacks of a harder roll); each with the plain hunt's numbers
    and its worst stack (the shortest life, then the least healing)"""
    if table is None:
        import survival_model as SV
        table = lambda h, gap: SV.table([h], bal_override={'gap': gap})[h]
    plain_stack = {'hit': 1.0, 'ground': 0.0, 'heal': 1.0, 'mods': []}
    rows = []
    for s in nums['survival']:
        L = s['level']
        for roll, top, stacks in (('plain', s['top'], s['plain']), ('all', s['raised'], s['harder'])):
            h = int(L * top + 0.5)
            t = table(h, L - h)
            if not t['median']['damage'] or t['median']['damage'] <= 0:
                rows.append({'level': L, 'hunt': h, 'roll': roll, 'skip': True})
                continue
            worst = None
            for st in stacks:
                e = stack_eval(t, st)
                if worst is None or (e['die'], e['sustain']) < (worst['die'], worst['sustain']):
                    worst = dict(e, stack=st)
            rows.append({'level': L, 'hunt': h, 'tier': s['tier'], 'roll': roll, 'base': stack_eval(t, plain_stack),
                         'worst': worst})
    return rows


def survival_problems(rows):
    """the plain roll (what a person gets without paying): the median class heals SUSTAIN_MIN x its hardest stack or lives
    DIE_MIN s in it; every roll, the bought ones too: its hardest stack presses at most WORSE_MAX x the plain hunt"""
    errs = []
    for r in rows:
        if r.get('skip'):
            continue
        w, b = r['worst'], r['base']
        names = ', '.join(w['stack']['mods']) or 'no modifier'
        if r['roll'] == 'plain' and w['sustain'] < SUSTAIN_MIN and w['die'] < DIE_MIN:
            errs.append('level %d %s (hunt %d): the median class heals %.2f x the damage and dies in %.1f s under %s' % (
                r['level'], r['roll'], r['hunt'], w['sustain'], w['die'], names))
        if w['pressure'] > WORSE_MAX * b['pressure'] + 1e-9:
            errs.append('level %d %s (hunt %d): %s presses %.2f x the plain hunt (at most %.2f)' % (
                r['level'], r['roll'], r['hunt'], names, w['pressure'] / b['pressure'], WORSE_MAX))
    if not any(not r.get('skip') for r in rows):
        errs.append('no level with a hunt pack for the survival check')
    return errs


def survival_report(rows):
    lines = ['| Level | Roll | Hunt | Plain heals / dmg | Worst heals / dmg | Dies in s | x plain | Worst stack |', '|---|---|---|---|---|---|---|---|']
    for r in rows:
        if r.get('skip'):
            lines.append('| %d | %s | %d | no hunt pack | | | | |' % (r['level'], r['roll'], r['hunt']))
            continue
        w = r['worst']
        lines.append('| %d | %s | %d | %.2f | %.2f | %s | %.2f | %s |' % (
            r['level'], r['roll'], r['hunt'], r['base']['sustain'], w['sustain'],
            'never' if w['die'] == float('inf') else '%.1f' % w['die'], w['pressure'] / r['base']['pressure'],
            ', '.join(w['stack']['mods'])))
    return '\n'.join(lines)


def fmt(n):
    return '{:,}'.format(int(round(n)))


def report(nums, detail=False):
    lines = ['| Level | Set | Price | Hunt / level | Power | Reward | Gold solo / curve | Gold party / curve |',
             '|---|---|---|---|---|---|---|---|']
    for row in nums['levels']:
        for s in row['sets']:
            lines.append('| %d | %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f |' % (
                row['level'], s['name'], fmt(s['price']), s['e']['ratio'], s['e']['power'], s['e']['reward'],
                s['solo']['ratio'], s['party']['ratio']))
        if detail:
            lines.append('level %d: curve %s an hour, goblin %s, coffer %s, rerolls %s' % (
                row['level'], fmt(row['hunt']), fmt(row['goblin']), fmt(row['coffer']),
                ', '.join(fmt(x) for x in row['rerolls'])))
            for s in row['sets']:
                e = s['e']
                lines.append('  %s: extras %.3f quantity %.1f rarity %.1f experience %.1f goblin %.1f%% coffer %.1f%% '
                             'seconds %d mods %.2f' % (s['name'], e['extras'], e['quantity'], e['rarity'],
                                                       e['experience'], e['gilded'], e['coffer'], e['seconds'],
                                                       e['mods']))
    return '\n'.join(lines)


def main(argv):
    nums = numbers()
    surv = survival_rows(nums)
    errors = problems(nums) + survival_problems(surv)
    if '--check' in argv:
        for e in errors:
            print('FAIL ' + e)
        print('wandering paths model: %d problems' % len(errors))
        return 1 if errors else 0
    print(report(nums, '--detail' in argv))
    print()
    print(survival_report(surv))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
