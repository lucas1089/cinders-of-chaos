#!/usr/bin/env python3
"""Tests of client/tools/gen_spell_previews.py (O890): the probe lines read into steps (effects on tiles, projectiles, the
combat area effect, the combat projectile at the run's distance, a cancel puff dropped, far tiles dropped, duplicates once,
the cap) and the Lua it writes (parses in luajit / lua5.3 when present, one row per spell, sorted). Synthetic lines only."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_spell_previews as g  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


lines = [
    'COMBAT\t0\t0\t1\t1\t1\tsingle\t0\t',
    'ANI\t161\t1\t1\t4\t1\t1\t1\t0\t',
    'ME\t453\t1\t1\t4\t1\t259\t',
    'ME\t453\t1\t1\t4\t1\t259\t',                     # a duplicate
    'ME\t37\t0\t0\t5\t0\t0\tcombat_area_37',           # the area effect: no tile
    'ANI\t5\t0\t0\t5\t0\t0\t0\t120\tcombat_distance',   # the combat projectile: caster to the target at the run's distance
    'ME\t99\t20\t0\t23\t0\t0\t',                       # too far
    'ME\t0\t0\t0\t3\t0\t0\t',                          # no effect
    'ME\tbad\t0\t0\t3\t0\t0\t',                        # not a number
    'CANCEL\ttoo far',
    'ME\t3\t-3\t0\t0\t0\t0\t',                         # the cancel puff
    'ME\t12\t-3\t0\t0\t0\t50\t',                       # a real effect after it stays
    'RESULT\ttrue\ttrue',
]
steps, cancel = g.parse(lines, 3)
check(cancel, 'the run cancelled')
check(steps[0] == ('m', 161, 1, 1, 4, 1, 0), 'projectile with its own ends: %r' % (steps[0],))
check(steps[1] == ('e', 453, 4, 1, 259), 'effect on its tile from the caster, its delay')
check(steps[2] == ('a', 37, 0), 'area effect')
check(steps[3] == ('m', 5, 0, 0, 3, 0, 120), 'combat projectile to the run distance: %r' % (steps[3],))
check(('e', 3, 0, 0, 0) not in steps, 'cancel puff dropped')
check(steps[-1] == ('e', 12, 0, 0, 50), 'an effect after the cancel kept')
check(len(steps) == 5, 'duplicate, far, zero and bad lines dropped: %d' % len(steps))

many = ['ME\t%d\t0\t0\t1\t0\t0\t' % (i + 1) for i in range(100)]
check(len(g.parse(many, 3)[0]) == g.MAX_STEPS, 'capped at MAX_STEPS')

data = {300: ('B spell', {'d': 3, 's': [('e', 7, 1, 0, 0)]}), 200: ('A spell', {'d': 1, 's': [('m', 2, 0, 0, 1, 0, 0), ('a', 9, 100)]})}
text = g.render(data)
check(text.index('[200]') < text.index('[300]'), 'rows sorted by id')
check('{ "m", 2, 0, 0, 1, 0, 0 }' in text and '{ "a", 9, 100 }' in text, 'steps written')
check('dist = %d' % g.DIST in text, 'distance written')
for lua in ('luajit', 'lua5.3'):
    if testskip.which(lua):
        d = tempfile.mkdtemp()
        try:
            path = os.path.join(d, 'data.lua')
            with open(path, 'w') as f:
                f.write(text)
            out = subprocess.run([lua, '-e', 'dofile(arg and "' + path + '"); local n = 0 for _ in pairs(ChaosSpellPreviewData.spells) do n = n + 1 end print(n, #ChaosSpellPreviewData.spells[200].s)'],
                                 capture_output=True, text=True)
            check(out.stdout.split() == ['2', '2'], '%s reads the file: %r %r' % (lua, out.stdout, out.stderr))
        finally:
            shutil.rmtree(d)

# the probe does not read the wall clock: a second that ticks between two reads of one run gave Glacial Doom its cast
# effect again at 100 ms (CI, 2026-12-11). Run the real probe with a clock that ticks a second on every read (LUA_INIT runs
# before the probe) and with the plain clock: the same lines.
if testskip.which('lua5.3'):
    fx = g.fx
    spell = [s for s in fx.chaos_spells() if s['id'] == 146]
    check(len(spell) == 1, 'Glacial Doom found')
    if spell:
        root = fx.make_root()
        saved = os.environ.get('LUA_INIT')
        try:
            plain = fx.run_probe(root, spell[0], 'Elementalist', g.DIST)
            os.environ['LUA_INIT'] = ('local t0, n = os.time, 0; os.time = function(a) if a then return t0(a) end '
                                      'n = n + 1; return 1700000000 + n end')
            ticking = fx.run_probe(root, spell[0], 'Elementalist', g.DIST)
        finally:
            if saved is None:
                os.environ.pop('LUA_INIT', None)
            else:
                os.environ['LUA_INIT'] = saved
            shutil.rmtree(root, ignore_errors=True)
        check(plain == ticking, 'the probe gives the same lines under a ticking clock: %r / %r' % (plain[:4], ticking[:4]))
        check(g.parse(plain, g.DIST)[0] == [('e', 379, 0, 0, 0)], 'Glacial Doom: one cast effect: %r' % (g.parse(plain, g.DIST)[0],))

print('gen_spell_previews_test: %s' % ('ok' if not fails else '%d failures' % fails))
sys.exit(1 if fails else 0)
