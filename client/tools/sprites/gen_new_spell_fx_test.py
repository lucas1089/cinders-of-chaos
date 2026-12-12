#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_new_spell_fx_test.py: the art core of the new spells (O982 lot 0) on synthetic specs in a temp
folder (ids by block, every recipe drawn with the look rules, the same bytes twice, refusals, the table / sums / ids round trip,
the server files' text, the pair plan of build_pair_new_spells.py with its pads and its refusal of another pair), then `check` on the
repository (passes with no rows). Needs numpy (the fx venv of CI)."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_new_spell_fx as G  # noqa: E402
import build_pair_new_spells as B  # noqa: E402
import numpy as np  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        print('FAIL', what)
        fails += 1


def row(name, kind='effect', recipe='burst', element='fire', **kw):
    r = {'name': name, 'kind': kind, 'recipe': recipe, 'element': element, 'w': 2, 'h': 2, 'phases': 8, 'ms': 100, 'seed': 3,
         'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'a test row'}
    if kind == 'missile':
        r.update(w=1, h=1, phases=2, recipe='orb')
    r.update(kw)
    return r


# the reservation
ok(G.FX_BEFORE == 9308 and G.MISSILES_BEFORE == 363 and G.PAIR == 121, 'pair 120 ends at 9308 / 363, the new pair is 121')
ok(G.NS.CFG['lines']['Warrior']['fx'] == (9309, 9372) and G.NS.CFG['lines']['Templar']['missiles'] == (412, 419),
   'the line blocks of the doc')
sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402
ok(client_pair.PAIR_NEW_SPELLS == G.PAIR and client_pair.PAIR_ASSETS >= G.PAIR, 'client_pair.PAIR_NEW_SPELLS is 121, on windows-assets')

# ids in block order, effects and missiles apart
rows = G.assign('Ranger', [row('nsf_ranger_a'), row('nsf_ranger_m', 'missile'), row('nsf_ranger_b', recipe='ring')])
ok([r['id'] for r in rows] == [9373, 372, 9374], 'ids from the Ranger blocks in spec order: %s' % [r['id'] for r in rows])
ok(G.row_errors('Ranger', rows) == [], 'sound rows pass: %s' % G.row_errors('Ranger', rows))
too_many = G.assign('Warrior', [row('nsf_warrior_m%d' % i, 'missile') for i in range(9)])
ok(any('outside the Warrior block' in b for b in G.row_errors('Warrior', too_many)), 'a ninth missile is past the block')
for bad, why in ((row('nsf_mystic_x'), 'another line\'s prefix'), (row('nsf_ranger_x', recipe='orb'), 'an effect as an orb'),
                 (row('nsf_ranger_x', element='wind'), 'an unknown element'), (row('nsf_ranger_x', phases=3), 'too few frames'),
                 (row('nsf_ranger_x', ms=20), 'too fast'), (row('nsf_ranger_x', dx=2), 'an offset off the canvas'),
                 (row('nsf_ranger_x', note=''), 'no note'), (row('nsf_ranger_x', 'missile', w=2), 'a wide missile')):
    ok(G.row_errors('Ranger', G.assign('Ranger', [bad])) != [], 'refused: ' + why)
ok(any('twice' in b for b in G.row_errors('Ranger', G.assign('Ranger', [row('nsf_ranger_a'), row('nsf_ranger_a')]))), 'a name twice')

# every recipe draws by the look rules, the same bytes twice, seeds differ
for rec in G.RECIPES:
    r = G.assign('Ranger', [row('nsf_ranger_' + rec) if rec != 'orb' else row('nsf_ranger_' + rec, 'missile')])[0]
    s = G.strip(r)
    ok(G.strip_errors(r, s) == [], '%s: %s' % (rec, G.strip_errors(r, s)))
    ok(G.digest(s) == G.digest(G.strip(r)), '%s: the same bytes twice' % rec)
    if rec == 'orb':
        ok(s.shape == (96, 96 * 2, 4), 'a missile strip holds 3 x 3 patterns of its frames')
    else:
        ok(s.shape == (64, 64 * 8, 4), '%s: frames side by side' % rec)
for el in G.ELEMENTS:
    ok(el in G.PALETTES and el in G.FALLBACK_BY_ELEMENT, '%s: a palette and a missile fallback' % el)
a = G.strip(G.assign('Ranger', [row('nsf_ranger_s', seed=1)])[0])
b = G.strip(G.assign('Ranger', [row('nsf_ranger_s', seed=2)])[0])
ok(G.digest(a) != G.digest(b), 'another seed draws other sparks')
soft = np.zeros((32, 64, 4), np.uint8)
soft[3, 3] = (9, 9, 9, 77)
ok(any('alpha' in e for e in G.strip_errors({'name': 'x', 'kind': 'effect', 'w': 1}, soft)), 'a soft alpha is refused')
held = np.zeros((32, 64, 4), np.uint8)
held[3, 40] = (9, 9, 9, 255)
ok(any('ends empty' in e for e in G.strip_errors({'name': 'x', 'kind': 'effect', 'w': 1}, held)), 'an effect that does not end empty')

# a synthetic spec folder: table, sums, check, then a change the check sees
with tempfile.TemporaryDirectory() as tmp:
    specs, art = os.path.join(tmp, 'specs'), os.path.join(tmp, 'art')
    os.makedirs(specs)
    for line in G.NS.CFG['line_order']:
        rows_txt = '[]'
        if line == 'Monk':
            rows_txt = repr([row('nsf_monk_palm', element='physical'), row('nsf_monk_orb', 'missile', element='fire')])
        open(os.path.join(specs, G.line_key(line) + '.py'), 'w').write('LINE = %r\nROWS = %s\n' % (line, rows_txt))
    G.write_tables(G.NS.CFG['line_order'], specs, art, quiet=True)
    ok(G.check(quiet=True, specs=specs, folder=art) == 0, 'the written tables pass check')
    got = G.all_rows(art)
    ok([(r['name'], r['id'], r['line']) for r in got] == [('nsf_monk_palm', 9629, 'Monk'), ('nsf_monk_orb', 404, 'Monk')],
       'the table holds the ids: %s' % [(r['name'], r['id']) for r in got])
    lua = G.lua_text(got)
    ok('nsf_monk_palm = {id = 9629, dx = 0, dy = 0, ms = 800, el = "physical", line = "Monk"}' in lua, 'the ids file names the effect')
    ok('nsf_monk_orb = {id = 404, fb = 4, el = "fire", line = "Monk"}' in lua, 'and the missile with its fallback')
    tags = G.tags_text(got, 'id,name,element\n3,CONST_ME_POFF,any\n9700,other,fire\n')
    ok(tags == 'id,name,element\n3,CONST_ME_POFF,any\n9629,nsf_monk_palm,physical\n9700,other,fire\n', 'the tags in id order: ' + tags)
    ok(G.tags_text([], tags) == 'id,name,element\n3,CONST_ME_POFF,any\n9700,other,fire\n', 'and taken out again')
    open(os.path.join(specs, 'monk.py'), 'a').write("ROWS[0]['seed'] = 9\n")
    ok(G.check(quiet=True, specs=specs, folder=art) == 1, 'a spec change the table does not hold fails check')
    os.remove(os.path.join(art, 'ranger.sums'))
    ok(G.check(quiet=True, specs=specs, folder=art) == 1, 'a missing sums file fails check')

    # the pair plan: each block from its fixed id, pads between and to the end
    steps = B.plan({'Monk': got})
    eff = [s for s in steps if s[0] == 'effect']
    mis = [s for s in steps if s[0] == 'missile']
    ok(len(eff) == 9756 - 9308 and len(mis) == 419 - 363, 'pair 121 always ends at effect 9756 and missile 419')
    ok(eff[9629 - 9309][1] == 'nsf_monk_palm' and mis[404 - 364][1] == 'nsf_monk_orb', 'the rows at their ids')
    ok(eff[0][2] is None and mis[-1][2] is None, 'the other places are blank pads')
    ok(B.counts_ok(9308, 363) and not B.counts_ok(9307, 363) and not B.counts_ok(9308, 364), 'only pair 120 is taken')
    misplaced = [dict(got[0], id=9630)]
    try:
        B.plan({'Monk': misplaced})
        ok(False, 'a row off its place is refused')
    except SystemExit:
        pass

ok(G.check(quiet=True) == 0, 'the repository passes check (no rows before the lots)')
if fails:
    sys.exit(1)
print('gen_new_spell_fx_test: ok')
