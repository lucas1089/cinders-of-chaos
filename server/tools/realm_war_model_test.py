#!/usr/bin/env python3
"""Tests of tools/realm_war_model.py (O864): the mirror of the core, the rate and week maths on made-up numbers, the
simulation's determinism, a failing rule caught, both interpreters giving the same numbers, the config's zone boxes and
boss point held to the Frontier manifest (server/tools/areaplan/realm_frontier/manifest.json)."""
import copy
import json
import os
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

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
        if testskip.which(exe):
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

    # one source's credit (O864 phase 7: tester_checks.py closed_realmwar holds the live gain to it)
    lvl = cfg['minContentLevel']
    wk = {'week': 20261214, 'day': 20261216}
    fresh = dict(wk, dayAct=0, carry=0, capPts=0)
    rift15 = M.content_points(cfg, 'rift', 15)
    check(M.expected_gain(cfg, 'rift', 15, lvl, fresh, wk) == rift15, 'a fresh day pays the full source')
    check(M.expected_gain(cfg, 'rift', 15, lvl - 1, fresh, wk) == 0, 'under the content level nothing')
    check(M.expected_gain(cfg, 'waystone', 15, lvl, fresh, wk) == 0, 'a waystone below its range nothing')
    check(M.expected_gain(cfg, 'invasion', 0.5, lvl, fresh, wk) == int(cfg['points']['invasion'] * 0.5 + 0.5), 'an invasion share')
    late = dict(wk, dayAct=2400, carry=0.9, capPts=0)
    check(M.expected_gain(cfg, 'rift', 15, lvl, late, wk) == int(rift15 * 0.2 + 0.9 + 1e-9), 'the last band with the carry')
    check(M.expected_gain(cfg, 'rift', 15, lvl, dict(late, day=20261215), wk) == int(rift15 + 0.9 + 1e-9), 'a new war day clears the activity')
    check(M.expected_gain(cfg, 'rift', 15, lvl, dict(late, week=20261207), wk) == rift15, 'a new week clears everything')
    check(M.expected_gain(cfg, 'rift', 15, lvl, dict(fresh, capPts=cfg['weekCap'] - 7), wk) == 7, 'the weekly cap')
    check(M.expected_gain(cfg, 'rift', 15, lvl, dict(fresh, capPts=cfg['weekCap']), wk) == 0, 'at the cap nothing')
    lua = testskip.which('luajit', 'lua5.3')
    if lua:
        import subprocess
        code = ('dofile("data/scripts/chaos/realmwar_core.lua") local K = ChaosRealmWarCore '
                'local cfg = dofile("data/scripts/chaos/realmwar_config.lua") local out = {} '
                'for _, c in ipairs({{0, 0, 0}, {1100, 0.4, 0}, {2500, 0.95, 0}, {0, 0, 8990}, {1300, 0.5, 100}}) do '
                'local e = K.newEntry() e.week, e.day, e.dayAct, e.carry, e.capPts = 20261214, 20261216, c[1], c[2], c[3] '
                'local r = K.gain(cfg, e, K.contentPoints(cfg, "rift", 15), {week = 20261214, day = 20261216, kind = "activity"}) '
                'out[#out + 1] = tostring(r.gained) end io.write(table.concat(out, ","))')
        got = subprocess.run([lua, '-e', code], cwd=M.SERVER, capture_output=True, text=True, timeout=60).stdout.strip()
        mine = ','.join(str(M.expected_gain(cfg, 'rift', 15, lvl, dict(wk, dayAct=a, carry=b, capPts=c), wk))
                        for a, b, c in ((0, 0, 0), (1100, 0.4, 0), (2500, 0.95, 0), (0, 0, 8990), (1300, 0.5, 100)))
        check(got == mine, 'expected_gain equals the core K.gain: lua %s, model %s' % (got, mine))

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
