#!/usr/bin/env python3
"""python3 -I server/tools/tree_jewels_model_test.py : tree_jewels_model.py (O949) on synthetic builds and the real config:
the char stat curve, the value rule, the best loadout picks the class's own stat and pays the socket points, every
limit fails on a build made to break it, the jewel point cap, the pity rule; then the real --check passes."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tree_jewels_model as M  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


bal = M.read_balance()
check(bal['levels'] == [500, 1000], 'levels')
check(0 < bal['minValueGain'] < bal['maxValueGain'] < 0.2, 'value limits in order')
check(bal['survivalWeight'] == 0.5, 'survival weight as the keystone model')

data = M.numbers([500])
eff, cfg = data['effects'], data['jewels']
check(abs(M.char_stat(eff, 60, 'strength') - 48) < 1e-9, 'strength at the knee: 80% of 60')
check(abs(M.char_stat(eff, 120, 'strength') - 60) < 1e-9, 'strength at the cap: 60')
check(M.char_stat(eff, 200, 'strength') < 60 + (200 - 120) * 12 / 60, 'past the cap the soft cap')
check(data['sockets'] == 40, 'forty sockets')
check(data['pity']['derived'] == cfg['pity']['n'], 'pity n derived')

ZERO = {k: 0 for k in ('strength', 'intelligence', 'dexterity', 'vitality', 'spirit', 'absorbPhysical', 'absorbAllElements',
                       'attackSpeed', 'incrementPhysical', 'multiIncrement', 'incrementHealth')}
warrior = {'primary': ['strength', 'vitality'], 'secondary': ['dexterity', 'attackSpeed']}
mystic = {'primary': ['intelligence', 'spirit'], 'secondary': ['absorbAllElements']}


def row(**kw):
    full = dict(ZERO, **kw)
    short = dict(full)
    return {'id': 'x', 'full': full, 'short': short}


v0, d0, s0 = M.value(eff, bal, warrior, dict(ZERO))
v1, d1, s1 = M.value(eff, bal, warrior, dict(ZERO, strength=10))
check(d1 > d0 and s1 == s0, 'strength is damage for a strength class')
v2, d2, s2 = M.value(eff, bal, mystic, dict(ZERO, strength=10))
check(d2 == M.damage(eff, mystic, dict(ZERO)), 'strength is nothing for an intelligence class')
check(M.survival(eff, bal, dict(ZERO, absorbPhysical=200)) == M.survival(eff, bal, dict(ZERO, absorbPhysical=75)),
      'absorb past maxAbsorb is nothing')

g, dg, sg, load = M.best_loadout(eff, bal, mystic, row(intelligence=20, vitality=20, absorbPhysical=75,
                                                     absorbAllElements=75), cfg['kinds'], 3)
check(set(load) <= {'sage', 'blood', 'well'}, 'a capped mystic takes no ward: ' + '+'.join(load))
check(g > 0, 'the loadout is worth something')
# the socket points: a short build far below the full one loses
r = row(intelligence=60)
r['short'] = dict(r['full'], intelligence=0)
g2, _d, _s, _l = M.best_loadout(eff, bal, mystic, r, cfg['kinds'], 3)
check(g2 < 0, 'the points the sockets cost are paid')

# every limit fails on a build made to break it
nobad = dict(bal, classBand=False)
rows = [('warrior', 500, 'big', 0.5, 0.5, 0.5, ['wrath'])]
bad, _med = M.problems(nobad, data, rows)
text = '\n'.join(bad)
check('value' in text and 'damage' in text and 'survival' in text, 'value, damage and survival limits')
rows = [('warrior', 1000, 'flat', 0.0, 0.0, 0.0, ['wrath'])]
bad, med = M.problems(nobad, data, rows)
check(med == 0.0 and any('not worth its socket' in b for b in bad), 'the median gain floor')
heavy = dict(data, jewels=dict(cfg, kinds=[dict(cfg['kinds'][0], stats=[{'vitality': 9}, {'vitality': 9}])]))
bad, _ = M.problems(nobad, heavy, [('warrior', 1000, 'ok', 0.02, 0.0, 0.0, ['blood'])])
check(any('points over' in b for b in bad), 'the jewel point cap')
off = dict(data, jewels=dict(cfg, pity=dict(cfg['pity'], n=5)))
bad, _ = M.problems(nobad, off, [('warrior', 1000, 'ok', 0.02, 0.0, 0.0, ['blood'])])
check(any('pity n 5' in b for b in bad), 'a pity n that is not derived')

# the real check
check(M.main(['--check']) == 0, 'tree_jewels_model.py --check')
check(M.main(['--check', '--today']) == 0, 'tree_jewels_model.py --check --today')

print('tree_jewels_model_test: %s' % ('OK' if not failed else '%d failures' % failed))
sys.exit(1 if failed else 0)
