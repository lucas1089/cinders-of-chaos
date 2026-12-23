#!/usr/bin/env python3
"""python3 -I server/tools/loot_icons2_gear_test.py : the numbers of the staffs and armour of pair 113 (loot_icons2_gear.py, O1103):
the committed files are current, every icon has one row, kinds and fits by name, a stronger staff stands above its plain one, the
levels cover 8 to 2400, the numbers are the set curves', a gauntlet lies between the plain fist tiers. No base server needed."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_gear_sets as GS  # noqa: E402
import loot_icons2_gear as LG  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


check(LG.main(['--check']) == 0, 'the committed files are current')
src = {int(r['server_id']): r for r in LG.table_rows() if r['category'] in ('staff', 'armour')}
rows = LG.gear_rows()
check(len(rows) == 178 and {r['server_id'] for r in rows} == set(src), 'one row per staff and armour icon')
by = {r['name']: r for r in rows}
count = {}
for r in rows:
    count[r['kind']] = count.get(r['kind'], 0) + 1
check(count == {'wand': 78, 'helmet': 20, 'armor': 17, 'legs': 20, 'boots': 20, 'fist': 23}, 'the kinds (%s)' % count)
for name, kind, fit in (('Bronze Circlet', 'helmet', 'C'), ('Bearskin Cowl', 'helmet', 'M'), ('Steel Breastplate', 'armor', 'H'),
                        ('Crimson Pauldron', 'armor', 'H'), ('Linen Leggings', 'legs', 'C'), ('Steel Legplates', 'legs', 'H'),
                        ('Mailed Sleeve', 'fist', ''), ('Winged Sabaton', 'boots', '')):
    check((by[name]['kind'], by[name]['ex']['fit']) == (kind, fit), '%s: %s %s' % (name, kind, fit))
pairs = 0
for name, r in by.items():
    first, _, rest = name.partition(' ')
    if first.lower() in LG.GRAND and rest in by:
        pairs += 1
        check(r['level'] > by[rest]['level'], '%s stands above %s' % (name, rest))
check(pairs > 25, 'the pairs are compared (%d)' % pairs)
for kind in count:
    lv = sorted(r['level'] for r in rows if r['kind'] == kind)
    check(lv[0] <= 10 and lv[-1] == 2400, '%s: levels from the start to 2400' % kind)
    check({r['tier'] for r in rows if r['kind'] == kind} == {'hunt', 'boss', 'chest'}, '%s: every tier' % kind)
for r in rows:
    check(bool(r['stats']) and bool(r['classes'] or r['kind'] == 'boots'), '%s has numbers and classes' % r['name'])
    if r['kind'] == 'wand':
        check(r['wand'][0] < GS.curve('wand', r['level']) < r['wand'][1], '%s: the wand curve of its level' % r['name'])
        check(r['wand'][3] == r['element'], '%s: shoots its element' % r['name'])
fists = sorted((r['level'], dict(r['stats'])['attack']) for r in rows if r['kind'] == 'fist')
check([a for _, a in fists] == sorted(a for _, a in fists), 'gauntlets: the attack never falls')
check('itemid="51867" slot="shield"' in LG.move_entries(by['Emberforged Gauntlet']), 'a gauntlet goes in a hand')
print('loot_icons2_gear_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
