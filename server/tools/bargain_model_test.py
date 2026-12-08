"""Tests for bargain_model.py (O921): the tier of a level, the hardest stack read from the Lua core, the median class of
synthetic rows, the limits, and the shipped config passing --check.

Run: python3 -I server/tools/bargain_model_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bargain_model as M  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


# ---- the tier of a level
levels = [100, 150, 200, 300]
ok(M.tier_of(99, levels) == 1, 'under tier 1 still tier 1')
ok(M.tier_of(200, levels) == 3, 'level 200 opens tier 3')
ok(M.tier_of(5000, levels) == 4, 'the last tier')

# ---- the stacks from the Lua core
st = M.stacks()
ok(len(st['tiers']) == 25, 'a stack per tier')
t1, t15 = st['tiers'][0], st['tiers'][14]
ok(t1['cap'] == 3 and t15['cap'] == 4, 'cap 3 low, 4 from tier 10: %s %s' % (t1['cap'], t15['cap']))
ok(t15['damage'] > t1['damage'] > 1.0, 'the high tiers stack harder')
brands = [k for k in t15['picks'] if k.endswith('brand')]
ok(len(brands) == 1, 'one brand in the hardest stack: %s' % t15['picks'])
ok(st['levels'][0] == 100, 'tier 1 opens at level 100')

# ---- the median class of synthetic rows
t = {'median': {'sustain': 2.0},
     'rows': {'a': {'damage': 100.0, 'heal': 150.0, 'pool': 1000.0},
              'b': {'damage': 100.0, 'heal': 90.0, 'pool': 1000.0},
              'c': {'damage': 100.0, 'heal': 200.0, 'pool': 1000.0}}}
r = M.evaluate(500, t, 1.5)
ok(abs(r['sustain'] - 1.0) < 1e-9, 'the median of each class sustain: %s' % r['sustain'])
ok(r['die'] == float('inf'), 'the median class never dies')
r = M.evaluate(500, t, 2.0)
ok(abs(r['sustain'] - 0.75) < 1e-9, 'x2 damage: 0.75')
ok(abs(r['die'] - 1000.0 / 50.0) < 1e-9, 'x2 damage: seconds to die %s' % r['die'])
bad = M.check([{'level': 1, 'tier': 1, 'sustain': 0.5, 'die': 5.0}])
ok(len(bad) == 2, 'a wall fails both limits')
ok(M.check([]) != [], 'no rows fails')
ok(M.check([{'level': 1, 'tier': 1, 'sustain': 1.2, 'die': float('inf')}]) == [], 'a good row passes')

# ---- the shipped numbers
rows = M.run()
ok(len(rows) >= 6, 'hunting levels with a pack: %d' % len(rows))
ok(M.check(rows) == [], 'the shipped bargains pass: %s' % M.check(rows))

print('bargain_model_test: %s' % ('OK' if not fails else '%d failures' % fails))
sys.exit(1 if fails else 0)
