#!/usr/bin/env python3
"""The game numbers of the 78 staffs and 100 armour pieces of client pair 113 (O1103): they were looks without stats (O914).

usage: python3 -I loot_icons2_gear.py [--write | --check]

Input: the icon table of O914 (client/tools/sprites/art_import/loot_icons2.csv, categories staff and armour). Output, generated:
  server/data/items/loot_icons2_gear.csv     key, server_id, name, gear, fit, level, element, tier, use (as item_packs_gear.csv)
  server/data/lib/chaos_loot_icons2_gear.lua the same with classes and numbers, read by data/lib/chaos_item_packs.lua (loot)
The step `looticons2` (install_loot_icons2.py) writes the numbers, the equip entries and the wand entries. The hand pieces are fist
weapons: run install_fist_weapons.py --lua after a change, and keep monk_chi_core.lua `fistWeapons` (tests/fist_weapons_test.lua).

Rules (server/README.md "Staffs and armour of pair 113 (O1103)"), those of the pack items (item_packs_gear.py) wherever they fit:
  * gear kind by the last words of the name (GEAR_WORDS). The game has no glove slot, so a gauntlet, glove, bracer or arm guard is a
    fist weapon of the Monk line.
  * fit by the material in the name: cloth (casters), leather, padding or mail (Ranger, Thief, Monk), else plate (Warrior, Templar).
  * level: every kind (all fits together, so a plain tunic is never the best robe) is ordered by look and spread from 8 to 2400 on a logarithmic scale, rounded to 5; a "Dread", "Blazing" ...
    staff stands above the plain staff it is the stronger look of.
  * the numbers are the equipment sets' curves at that level (install_gear_sets.stats_of); a fist weapon's lie on the line through
    the plain tiers of fist_items.csv and fist_claws.csv.
  * tier: top 15% of a kind boss loot, the next 20% Cursed Chest loot, the rest monster loot. They share the chances the pack items
    already have (chaos_item_packs.lua), so a monster gives no more gear than before.
"""
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_gear_sets as GS  # noqa: E402
import install_item_packs as IP  # noqa: E402
import item_packs_gear as PG  # noqa: E402
import weapon_growth as WG  # noqa: E402

SERVER = os.path.dirname(HERE)
TABLE = os.path.join(os.path.dirname(SERVER), 'client', 'tools', 'sprites', 'art_import', 'loot_icons2.csv')
OUT = os.path.join(SERVER, 'data', 'items', 'loot_icons2_gear.csv')
LUA_OUT = os.path.join(SERVER, 'data', 'lib', 'chaos_loot_icons2_gear.lua')
PAIR = 113
LOW, HIGH = PG.LOW, PG.HIGH
MONK_LINE = ['Monk', 'Shadowfist', 'Iron Sage']
FIST_WEIGHT = 1500

GEAR_WORDS = [   # the first match wins
    ('fist', ('guard', 'sleeve', 'vambrace', 'gauntlet', 'glove', 'fist', 'bracer', 'arm wrap')),
    ('boots', ('shoe', 'boot', 'slipper', 'moccasin', 'sandal', 'sabaton')),
    ('legs', ('greaves', 'skirt', 'tassets', 'leggings', 'faulds', 'apron', 'legplates')),
    ('helmet', ('circlet', 'cowl', 'helm', 'bascinet', 'sallet', 'mask')),
    ('armor', ('tunic', 'gambeson', 'pauldron', 'shirt', 'hauberk', 'vest', 'cuirass', 'armour', 'plate', 'breastplate')),
]
CLOTH = ('cloth', 'linen', 'tunic', 'gambeson', 'circlet', 'apron', 'plague mask', 'battle skirt', 'orange faulds', 'red faulds')
MEDIUM = ('leather', 'padded', 'mail', 'bearskin', 'studded', 'brigand', 'lamellar', 'teal-belted', 'kettle', 'bone mask',
          'banded faulds')
GRAND = ('dread', 'charged', 'radiant', 'blazing', 'overgrown', 'frozen')
FINE = ('emberforged', 'ruby', 'horned', 'winged', 'rune', 'sigil', 'spiked', 'royal', 'tower', 'knight', 'warden', 'crested')
PLAIN = ('linen', 'cloth', 'wool', 'bandaged', 'worn', 'padded', 'leather', 'bronze', 'laced', 'strapped', 'soft', 'quilted')


ELEMENTS = [   # words of the key, the first match wins; else item_packs_gear.element_of
    ('fire', ('blazing', 'cinderbrand', 'hellbrand', 'pyreheart', 'briarflame', 'amber', 'harvest', 'ember', 'ruby', 'red_', 'orange',
              'jester')),
    ('ice', ('frozen', 'glacier', 'frost', 'tidecrown', 'rimeblade', 'deepwater', 'hoarfrost', 'pearl', 'sapphire', 'cobalt',
             'teal', 'wool')),
    ('energy', ('charged', 'storm', 'thunder', 'coilhorn', 'skyprism', 'starbloom', 'witchquartz', 'steel', 'rune', 'sigil')),
    ('earth', ('overgrown', 'ivy', 'moss', 'greenheart', 'vine', 'serpent', 'jade', 'rosethorn', 'thornqueen', 'plague', 'leather',
               'bearskin', 'brigand')),
    ('holy', ('radiant', 'dawn', 'sun', 'gold', 'moonsilver', 'legion', 'knight', 'warden', 'linen', 'circlet')),
    ('death', ('dread', 'blood', 'night', 'bone', 'skull', 'gore', 'hookmoon', 'crimson', 'spiked', 'wraith')),
]


def element_of(key):
    return next((e for e, words in ELEMENTS if any(w in key + '_' for w in words)), None) or PG.element_of(key)


def gear_of(name):
    low = name.lower()
    return next(g for g, words in GEAR_WORDS if any(re.search(r'\b%s' % w, low) or low.endswith(w) for w in words))


def fit_of(gear, name):
    if gear not in ('helmet', 'armor', 'legs'):
        return ''
    low = name.lower()
    return 'C' if any(w in low for w in CLOTH) else 'M' if any(w in low for w in MEDIUM) else 'H'


def look_of(key, name):
    low = name.lower()
    s = 2 * any(w in low for w in FINE) - 2 * any(w in low for w in PLAIN) + PG.hash01('look:' + key)
    first = low.split()[0]
    if first in GRAND:   # above the staff it is the stronger look of, whatever that one's score is
        s += 3
    return s


def assign(rows):
    out, tracks = [], {}
    for r in rows:
        if r['category'] not in ('staff', 'armour'):
            continue
        gear = 'wand' if r['category'] == 'staff' else gear_of(r['name'])
        g = {'key': r['key'], 'server_id': int(r['server_id']), 'name': r['name'], 'gear': gear, 'fit': fit_of(gear, r['name']),
             'element': '' if gear == 'fist' else element_of(r['key']), 'use': ''}
        out.append(g)
        tracks.setdefault(gear, []).append(g)
    for gs in tracks.values():
        gs.sort(key=lambda g: (look_of(g['key'], g['name']), g['key']))
        n = len(gs)
        nb, nc = int(round(n * 0.15)), int(round(n * 0.20))
        for i, g in enumerate(gs):
            g['level'] = PG.round5(LOW * (HIGH / float(LOW)) ** (i / float(n - 1)))
            up = n - 1 - i
            g['tier'] = 'boss' if up < nb else 'chest' if up < nb + nc else 'hunt'
    return out


def fist_line():
    """(levels, attack before growth, defense) of the plain fist tiers"""
    pts = {}
    for fn in ('fist_items.csv', 'fist_claws.csv'):
        with open(os.path.join(SERVER, 'data', 'items', fn), encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                ex = dict(p.split('=', 1) for p in r['extra'].split('|') if '=' in p)
                if not ex.get('unique'):
                    pts[int(ex['level'])] = (int(ex['attack']), int(ex['defense']))
    lv = sorted(pts)
    return lv, [pts[x][0] for x in lv], [pts[x][1] for x in lv]


def gear_rows(path=OUT):
    """the rows in install_item_packs.gear_rows' shape; a fist weapon has kind `fist`, attack and defense"""
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    lv, atk, dfs = fist_line()
    out = []
    for g in rows:
        r = {'key': g['key'], 'server_id': int(g['server_id']), 'name': g['name'], 'kind': g['gear'], 'level': int(g['level']),
             'element': g['element'], 'tier': g['tier'], 'use': g['use'],
             'ex': {'fit': g['fit'], 'set': 'packs_' + g['element'] if g['element'] else ''}, 'xml_head': []}
        k = r['kind']
        if k == 'fist':
            r['classes'] = MONK_LINE
            r['stats'] = [('attack', WG.grown(GS.rnd(GS._line(lv, atk, r['level'])), r['level'])),
                          ('defense', GS.rnd(GS._line(lv, dfs, r['level'])))]
            r['xml_head'] = [('weaponType', 'shield')]
        else:
            r['classes'] = IP.STAFF_CLASSES if k == 'wand' else GS.classes_of(r)
            r['stats'] = GS.stats_of(r)
            if GS.weapon_type(k):
                r['xml_head'].append(('weaponType', GS.weapon_type(k)))
            if k in GS.SLOT:
                r['xml_head'].append(('slotType', GS.SLOT[k] if k != 'armor' else 'body'))
        out.append(r)
    return out


def weight(r):
    return FIST_WEIGHT if r['kind'] == 'fist' else GS.WEIGHT['rod'] if r['kind'] == 'wand' else GS.weight_of(r)


def move_entries(r):
    if r['kind'] != 'fist':
        return GS.move_entries(r)
    return GS.move_entries(dict(r, kind='shield'))   # slot shield: the engine reads it as both hands


def csv_text(gear):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=PG.FIELDS, lineterminator='\n')
    w.writeheader()
    for g in gear:
        w.writerow({k: g[k] for k in PG.FIELDS})
    return buf.getvalue()


def lua_text(rows):
    L = ['-- The staffs and armour of client pair 113 with their game numbers (server/tools/loot_icons2_gear.py, O1103). Generated; do',
         '-- not edit by hand. Read by data/lib/chaos_item_packs.lua: their drops share the pack items\' chances. Fields as in',
         '-- chaos_item_packs_gear.lua; kind "fist" is a fist weapon of the Monk line (also in chaos_fist_weapons.lua).',
         '', 'return {', '\tPAIR = %d,' % PAIR, '\tpieces = {']
    for r in rows:
        st = ', '.join('%s = %s' % (k, GS.lua_value(v)) for k, v in r['stats'])
        if r.get('wand'):
            st += (', ' if st else '') + 'wandMin = %d, wandMax = %d, mana = %d' % r['wand'][:3]
        L.append('\t\t{id = %d, key = "%s", kind = "%s", fit = "%s", level = %d, element = "%s", tier = "%s", use = "", name = "%s",'
                 % (r['server_id'], r['key'], r['kind'], r['ex']['fit'], r['level'], r['element'], r['tier'], r['name']))
        L.append('\t\t\tclasses = {%s}, stats = {%s}},' % (', '.join('"%s"' % c for c in r['classes']), st))
    return '\n'.join(L + ['\t}', '}', ''])


def table_rows(path=TABLE):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f.read().split('\n\n', 1)[0].splitlines()))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args not in (['--write'], ['--check']):
        print(__doc__)
        return 1
    text = csv_text(assign(table_rows()))
    if args == ['--write']:
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        open(LUA_OUT, 'w', encoding='utf-8', newline='').write(lua_text(gear_rows()))
        print('wrote', OUT, 'and', LUA_OUT)
        return 0
    stale = [p for p, want in ((OUT, lambda: text), (LUA_OUT, lambda: lua_text(gear_rows())))
             if not os.path.isfile(p) or open(p, encoding='utf-8').read() != want()]
    print('stale, run loot_icons2_gear.py --write: ' + ', '.join(stale) if stale else 'loot_icons2 gear up to date')
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main())
