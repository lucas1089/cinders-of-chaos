#!/usr/bin/env python3
"""Tests of tools/realm_war_model.py (O864): the mirror of the core, the rate and week maths on made-up numbers, the
simulation's determinism, a failing rule caught, both interpreters giving the same numbers, the config's zone boxes and
boss point held to the Frontier manifest (server/tools/areaplan/realm_frontier/manifest.json)."""
import copy
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realm_war_model as M  # noqa: E402

FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL ' + what)


def main():
    n = M.load()
    cfg = n['cfg']

    # the real configs pass
    res = M.checks(n)
    check(all(ok for ok, _ in res), 'the committed configs pass: %r' % [t for ok, t in res if not ok])
    check(len(res) >= 50, 'enough checks: %d' % len(res))

    # both interpreters print the same numbers
    for exe in ('luajit', 'lua5.3'):
        if shutil.which(exe):
            check(M.load(exe) == n, 'realm_war_numbers.lua gives the same numbers in %s' % exe)

    # the mirror on hand-made cases
    check(M.content_points(cfg, 'rift', 0) == cfg['points']['rift']['lo'], 'rift below the range is lo')
    check(M.content_points(cfg, 'rift', 99) == cfg['points']['rift']['hi'], 'rift above the range is hi')
    check(M.content_points(cfg, 'pinnacle', 3) == cfg['points']['pinnacle'], 'a flat source')
    check(M.content_points(cfg, 'nothing', 3) == 0, 'an unknown source is 0')
    check(M.dr(cfg, 0, 1200) == 1200 and M.dr(cfg, 1200, 1200) == 600 and M.dr(cfg, 2400, 100) == 20,
          'the daily falloff bands 1.0 / 0.5 / 0.2')
    check(M.dr(cfg, 1100, 200) == 100 + 50, 'a gain across a band edge')
    check(M.bar_move(cfg, 0, 0) == 0 and M.bar_move(cfg, 1e9, 0) == cfg['bar']['maxWeek'], 'bar move 0 and its cap')
    check(M.owner(cfg, 'hell', 59) == 'hell' and M.owner(cfg, 'hell', 60) == 'sky' and M.owner(cfg, '', -60) == 'hell',
          'owner hysteresis at +-60')
    check(round(M.per_capita(cfg, 1000, 10, 'sky', 'sky'), 6) == 110 and M.per_capita(cfg, 1000, 0, 'hell', 'sky') == 1000,
          'per capita with the loser bonus and no active player')

    # rates: hunting follows the kills; the week caps
    r = M.rates(n, 2000)
    check(set(r) == set(M.MAIN + M.EXTRA), 'every source has a rate')
    check(M.week_points(n, 1000, 1000) == cfg['weekCap'], 'a huge week is capped')
    check(M.week_points(n, 0, 1000) == 0, 'no hours, no points')
    w7 = M.week_points(n, 7, 1000)
    check(w7 == 7000, 'one hour a day at 1000 is 7000 (under the first band): %r' % w7)

    # a failing rule is caught
    bad = copy.deepcopy(n)
    bad['cfg']['points']['pinnacle'] = 600
    check(any(not ok and 'pinnacle' in t for ok, t in M.checks(bad)), 'a source paying too much fails')
    bad = copy.deepcopy(n)
    bad['cfg']['bar']['ref'] = 5000
    check(any(not ok and 'bar.ref' in t for ok, t in M.checks(bad)), 'a stale bar.ref fails')
    bad = copy.deepcopy(n)
    bad['cfg']['rewards']['victory']['goldHours'] = 3
    check(any(not ok and 'victory chest' in t for ok, t in M.checks(bad)), 'a fat chest fails')
    bad = copy.deepcopy(n)
    bad['vectors']['content'][0][2] += 1
    check(any(not ok and 'mirror: content' in t for ok, t in M.checks(bad)), 'a drifted Lua core fails the mirror')
    bad = copy.deepcopy(n)
    bad['cfg']['enabled'] = True
    check(any(not ok and 'switch' in t for ok, t in M.checks(bad)), 'the switch on fails (ships off)')
    bad = copy.deepcopy(n)
    bad['pinnacle'] = [dict(b, health=b['health'] * 2) for b in n['pinnacle']]
    check(any(not ok and 'boss:' in t for ok, t in M.checks(bad)), 'a boss health off the pinnacle curve fails')

    # the simulation is deterministic and fair
    a = M.simulate(n, 0.3)
    check(a == M.simulate(n, 0.3), 'the simulation is the same twice')
    check(a[2] == 'sky' and a[1] > 0, 'the smaller side at 30/70 is sky')
    rng = M.Rng(864)
    xs = [rng.next() for _ in range(1000)]
    check(all(0 < x < 1 for x in xs) and 0.45 < sum(xs) / len(xs) < 0.55, 'the generator is uniform enough')

    # the config's zones against the Frontier manifest
    man = json.load(open(os.path.join(HERE, 'areaplan', 'realm_frontier', 'manifest.json'), encoding='utf-8'))
    mz = {z['id']: z for z in man['zones']}
    check(len(n['zoneList']) == len(mz) == cfg['zones'] == 9, 'nine zones')
    for z in n['zoneList']:
        m = mz.get(z['key'])
        check(m is not None, 'zone %s is in the manifest' % z['key'])
        if not m:
            continue
        ox, oy, oz = m['origin']
        sx, sy = m['size']
        want = [ox, oy, ox + sx - 1, oy + sy - 1, oz, oz + m['floors'] - 1]
        check(z['box'] == want, 'zone %s box %r, the manifest says %r' % (z['key'], z['box'], want))
        check(z['name'] == m['name'], 'zone %s name' % z['key'])
        if z['bossAt']:
            at = z['bossAt']
            for side in ('sky', 'hell'):
                spawns = [s['at'] for s in m['sides'][side]['spawns']]
                check(at in spawns, 'zone %s boss point %r is a spawn point of the %s version' % (z['key'], at, side))
            b = z['box']
            check(b[0] <= at[0] <= b[2] and b[1] <= at[1] <= b[3] and b[4] <= at[2] <= b[5], 'boss point in the box')
    check(sum(1 for z in n['zoneList'] if z['boss']) == cfg['bossZones'] == 1, 'one boss zone')

    print('realm_war_model_test: %d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
