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
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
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
    errors = problems(nums)
    if '--check' in argv:
        for e in errors:
            print('FAIL ' + e)
        print('wandering paths model: %d problems' % len(errors))
        return 1 if errors else 0
    print(report(nums, '--detail' in argv))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
