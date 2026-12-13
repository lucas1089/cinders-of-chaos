#!/usr/bin/env python3
"""Tests of map_spellcraft4_fx.py (O1002): the committed table and ids file are current, the rules catch a broken row, the
remap rule takes a Vol. 4 effect only when it scores higher by the margin, the hand rows win, the avoid words hold.

    python3 -I server/tools/map_spellcraft4_fx_test.py
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import map_spellcraft4_fx as T  # noqa: E402
import map_new_spell_pack_fx as M  # noqa: E402

CHECKS = 0


def ok(cond, msg):
    global CHECKS
    CHECKS += 1
    if not cond:
        print('FAIL:', msg)
        sys.exit(1)


def test_committed():
    ok(T.main(['--check']) == 0, 'the committed table and ids file are current and every rule holds')
    cat = T.catalog()
    base = list(csv.DictReader(open(M.TABLE, encoding='utf-8')))
    rows = T.assign(base_rows=base, cat=cat)
    ok(rows, 'some names take a Vol. 4 effect')
    hand = T.overrides()
    for r in rows:
        if r['name'] not in hand:
            ok(r['score'] >= T.MIN_SCORE and r['score'] >= r['was_score'] + T.MARGIN, r['name'] + ': scores higher by the margin')
        ok(not any(w in r['art'] for w in T.AVOID[r['role']]), r['name'] + ': no avoided word')
    for name, (art, _) in hand.items():
        got = [r for r in rows if r['name'] == name]
        if art == 'keep':
            ok(not got, name + ': a keep row keeps the O993 pick')
        else:
            ok(got and got[0]['art'] == art, name + ': a hand row wins')
    lua = open(T.OUT_LUA, encoding='utf-8').read()
    ok('pair = 122' in lua and 'ChaosSpellcraft4SpellIds' in lua, 'the ids file is of pair 122')


def test_problems():
    cat = T.catalog()
    base = list(csv.DictReader(open(M.TABLE, encoding='utf-8')))
    tags = M.tags()
    rows = T.assign(base_rows=base, cat=cat)
    ok(T.problems(rows, cat, base, tags) == [], 'no problem on the committed rows')
    r0 = dict(rows[0])
    dup = [r0, dict(r0, name=rows[1]['name'], role=rows[1]['role'], element=rows[1]['element'])]
    ok(any('taken by' in p for p in T.problems(dup, cat, base, tags)), 'an effect taken twice is caught')
    bad_el = next(n for n, e in cat.items() if e['kind'] == 'effect' and e['family'] == 'tile' and e['el'] not in ('any', 'fire'))
    fire_tile = next(r for r in base if r['role'] == 'tile' and r['element'] == 'fire')
    row = dict(fire_tile, was=fire_tile['art'], art=bad_el, id=cat[bad_el]['id'], was_score=0, score=0, reason='t')
    ok(any('tagged' in p for p in T.problems([row], cat, base, tags)), 'an effect of another element is caught')
    aura = next(n for n, e in cat.items() if e['family'] == 'aura' and e['el'] == 'fire')
    row = dict(fire_tile, was=fire_tile['art'], art=aura, id=cat[aura]['id'], was_score=0, score=0, reason='t')
    ok(any('the role tile takes' in p for p in T.problems([row], cat, base, tags)), 'a family the role does not take is caught')
    row = dict(fire_tile, role='hit', was=fire_tile['art'], art=aura, id=0, was_score=0, score=0, reason='t')
    ok(any('role or element differs' in p for p in T.problems([row], cat, base, tags)), 'a changed role is caught')


def test_rule():
    cat = {
        'sc4_quake_fissure': dict(kind='effect', id=10000, dx=1, dy=1, ms=900, el='earth', pool='sc4', family='tile',
                                  shape='tile', size=(1, 1)),
        'sc4_mending_bloom': dict(kind='effect', id=10001, dx=1, dy=1, ms=900, el='earth', pool='sc4', family='tile',
                                  shape='tile', size=(1, 1)),
    }
    old = M.catalogs()
    base = [r for r in csv.DictReader(open(M.TABLE, encoding='utf-8')) if r['name'] == 'nsf_warrior_quake']
    got = T.assign(base_rows=base, cat=cat, old_cat=old, hand={})
    ok(len(got) == 1 and got[0]['art'] == 'sc4_quake_fissure', 'a better fit takes the Vol. 4 effect')
    got = T.assign(base_rows=base, cat={'sc4_mending_bloom': cat['sc4_mending_bloom']}, old_cat=old, hand={})
    ok(got == [], 'an avoided word never takes an attack')
    got = T.assign(base_rows=base, cat=cat, old_cat=old, hand={'nsf_warrior_quake': ('keep', 'r')})
    ok(got == [], 'a keep row keeps the O993 pick')
    weak = dict(cat['sc4_quake_fissure'], el='any')
    got = T.assign(base_rows=base, cat={'sc4_zz_puff': weak}, old_cat=old, hand={})
    ok(got == [], 'a weak fit does not replace the O993 pick')


test_committed()
test_problems()
test_rule()
print('map_spellcraft4_fx_test: %d checks OK' % CHECKS)
