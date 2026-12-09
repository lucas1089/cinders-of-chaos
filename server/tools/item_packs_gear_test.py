#!/usr/bin/env python3
"""python3 -I server/tools/item_packs_gear_test.py : item_packs_gear.py (O867) on the committed table: the fit, element and use rules,
levels per track inside 8-2400 (containers, tools and lights up to 600), the tier shares (boss 15 %, chest 20 %, the rest hunt), the 44
uniques spread over 250-2400, the committed csv current, every unique block (chaos_items.xml, ChaosUniqueItems, unique_passives_config,
unique_flavor_pt.tsv) once and on its piece, put_block idempotent, deterministic. No base server needed."""
import csv, io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import item_packs_gear as T  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


# the rules
check(T.fit_of({'key': 'ember_greatsword', 'kind': 'greatsword'}) == '2', 'a greatsword is two-handed')
check(T.fit_of({'key': 'thin_sword', 'kind': 'sword'}) == '1', 'a sword is one-handed')
check(T.fit_of({'key': 'fox_helmet', 'kind': 'helmet'}) == 'M', 'a fox helmet is medium')
check(T.fit_of({'key': 'iron_helmet', 'kind': 'helmet'}) == 'H', 'a plain helmet is heavy')
check(T.fit_of({'key': 'candle_legs', 'kind': 'legs'}) == 'C', 'candle legs are cloth')
check(T.fit_of({'key': 'old_ring', 'kind': 'ring'}) == '', 'a ring has no fit')
check(T.element_of('frost_axe') == T.element_of('frost_axe') and T.element_of('frost_axe') in T.ELEMENTS, 'an element')
check(T.use_of({'key': 'leather_pouch', 'kind': 'container'}) == 'container:8', 'a pouch holds 8')
check(T.use_of({'key': 'travel_saddlebags', 'kind': 'container'}) == 'container:24', 'saddlebags hold 24')
check(T.use_of({'key': 'old_rope', 'kind': 'tool'}) == 'tool:rope', 'a rope is a rope')
check(T.use_of({'key': 'iron_pickaxe', 'kind': 'tool'}) == 'tool:pick', 'a pickaxe is a pick')
check(T.use_of({'key': 'brass_lantern', 'kind': 'light'}) == 'decor', 'a light is decor')
check(T.round5(3) == T.LOW and T.round5(402) == 400, 'round5')
check(T.band_of(100) == T.band_of(1) and T.band_of(101) != T.band_of(100), 'model bands')
check(T.bosses_near(1000, [('A', 500), ('B', 900), ('C', 1500), ('D', 2000)]) == ['B', 'C'], 'bosses 0.6-1.6 x the level')
check(T.bosses_near(10, [('A', 500), ('B', 900), ('C', 1500)]) == ['A', 'B'], 'at least the two closest bosses')

# the committed table
rows = T.read_table()
gear = T.assign(rows)
check(len(gear) == 535 and gear[0]['server_id'] == 49497 and gear[-1]['server_id'] == 50031, '535 rows, 49497-50031')
check(T.assign(rows) == gear, 'assign is deterministic')
check(T.csv_text(gear) == open(T.OUT, encoding='utf-8').read(), 'item_packs_gear.csv is current')
tiers = {}
for g in gear:
    tiers[g['tier']] = tiers.get(g['tier'], 0) + 1
    top = 600 if g['gear'] not in T.SLOT_OF else T.HIGH
    check(T.LOW <= g['level'] <= top, 'level in range: %s %d' % (g['key'], g['level']))
    if g['gear'] not in T.SLOT_OF:
        check(g['tier'] == 'hunt', 'a container, tool or light is hunt loot: ' + g['key'])
    if g['use'].startswith('container:'):
        check(int(g['use'].split(':')[1]) in (8, 12, 20, 24), 'a stock container size: ' + g['key'])
check(tiers.get('unique') == len(T.UNIQUES) + len(T.ELEMENT_UNIQUES) == 61, '61 uniques (44 of O867, 17 of O873 item 5)')
# O873 item 5: the element build uniques keep their track level and get their element
for k, row in T.ELEMENT_UNIQUES.items():
    g = [x for x in gear if x['key'] == k][0]
    check(g['tier'] == 'unique' and g['element'] == row[1], 'an element build unique: ' + k)
    check(row[0] in 'WRMTKNP' and len(row[0]) == 1, 'one class line: ' + k)
check(len({(r[0], r[1]) for r in T.ELEMENT_UNIQUES.values()}) == len(T.ELEMENT_UNIQUES), 'one per line and element')
geared = [g for g in gear if g['gear'] in T.SLOT_OF and g['tier'] != 'unique']
share = lambda t: sum(1 for g in geared if g['tier'] == t) / float(len(geared))
check(0.12 <= share('boss') <= 0.18 and 0.17 <= share('chest') <= 0.23, 'boss about 15 %, chest about 20 %')
us = sorted(g['level'] for g in gear if g['key'] in T.UNIQUES)
check(us[0] == T.UNIQUE_LOW and us[-1] == T.HIGH, 'uniques spread 250-2400')
for k in T.UNIQUES:
    check(any(g['key'] == k and g['tier'] == 'unique' for g in gear), 'a unique key is in the table: ' + k)

# the blocks
texts = T.new_texts(gear)
for path, text in texts.items():
    check(open(path, encoding='utf-8').read() == text, os.path.basename(path) + ' is current')
xml = texts[T.XML]
check(xml.count(T.XML_BEGIN) == 1 and xml.count(T.XML_END) == 1, 'one xml block')
lua = texts[T.ITEMS_LUA]
block = lua[lua.find(T.LUA_BEGIN):lua.find(T.LUA_END)]
ids = [int(i) for i in re.findall(r'id = (\d+)', block)]
uids = sorted(g['server_id'] for g in gear if g['tier'] == 'unique')
check(sorted(ids) == uids, 'ChaosUniqueItems holds every pack unique once')
check(block.count('pair = %d' % T.PAIR) == 61 and block.count('bossOnly = true') == 61, 'pair-gated, boss only')
pas = texts[T.PASSIVES]
pblock = pas[pas.find(T.LUA_BEGIN):pas.find(T.LUA_END)]
check(sorted(int(i) for i in re.findall(r'\[(\d+)\] = ', pblock)) == uids, 'a passive for every pack unique')
check('lowlife' not in pblock and 'nova' not in pblock, 'no copied nova or low-life passive')
pt = [ln.split('\t')[0] for ln in texts[T.PT].splitlines() if ln[:1].isdigit()]
check(len(pt) == len(set(pt)), 'one pt-BR flavour row per id')
check(all(str(i) in pt for i in uids), 'a pt-BR flavour for every pack unique')
twice = T.put_block(T.put_block('a</items>', 'B\n', 'E\n', 'x\n', '</items>'), 'B\n', 'E\n', 'x\n', '</items>')
check(twice == 'aB\nx\nE\n</items>', 'put_block once, then in place')

if failed:
    print('item_packs_gear_test: %d failure(s)' % failed)
    sys.exit(1)
print('item_packs_gear_test: OK')
