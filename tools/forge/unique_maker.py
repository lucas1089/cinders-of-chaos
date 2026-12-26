#!/usr/bin/env python3
"""The numbers behind the Forge's maker of uniques (O1156). Reads only.

usage: python3 -I tools/forge/unique_maker.py open|suggest|judge < JSON   -> JSON
  open     every piece of the game packs that can carry a unique (its picture, kind, level, classes), the bosses with their level
  suggest  {"id", "level"}: the attributes of a new unique on that piece: the piece's own numbers at that level (install_gear_sets.py)
           raised by a quarter, and the extras of the unique of the same slot nearest in level, as item_packs_gear.py does (O867)
  judge    {"slot", "level", "classes", "gear", "near": [{"level", "gear"}]}: the build lab on a character of each class line wearing it, and
           on the first of them wearing each unique it is compared with
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'server', 'tools'))
sys.path.insert(1, HERE)


def pieces():
    import install_item_packs as IP
    import loot_icons2_gear as LG
    out = [dict(r, pair=100, weight=IP.weight(r)) for r in IP.gear_rows() if r['kind'] in IP.GEAR_KINDS]
    return out + [dict(r, pair=113, weight=LG.weight(r)) for r in LG.gear_rows()]


def slot_of(r):
    import item_packs_gear as PG
    return 'fist' if r['kind'] == 'fist' else PG.SLOT_OF[r['kind']]


# the class lines an extra is worth something to (a skill of a weapon they do not hold helps nobody)
USES = {'skillSword': 'WTP', 'skillAxe': 'WTP', 'skillClub': 'WTP', 'skillDist': 'R', 'skillFist': 'K', 'skillShield': 'WP', 'magicPoints': 'MNP', 'magiclevelpoints': 'MNP'}


def suggest(given):
    import install_gear_sets as GS
    import item_packs_gear as PG
    r = next(p for p in pieces() if p['server_id'] == given['id'])
    level, slot = given['level'], slot_of(r)
    stats = r['stats'] if r['kind'] == 'fist' or level == r['level'] else GS.stats_of(dict(r, level=level))
    own = dict(stats)
    attrs = [('weight', r['weight'])] + list(r['xml_head'])
    for k, v in stats:
        if isinstance(v, int) and k not in ('range', 'attackspeed', 'hitChance') and v > 0:
            v += max(1, int(v * 0.25 + 0.5))
        attrs.append((k, v))
    near = PG.pick_template(PG.template_uniques(PG.read(PG.XML), PG.read(PG.ITEMS_LUA)).get(slot, []), level)
    for k, v in near[3] if near else []:
        if k in PG.KEEP_FROM_TEMPLATE or k in own or k in ('attack', 'defense', 'armor', 'extradef', 'extraDef', 'set', 'archetype') or k.startswith('element'):
            continue
        if k.startswith('magic') and any(o.startswith('magic') for o in own):
            continue
        if not set(USES.get(k, 'WRMTKNP')) & set(given.get('lines') or 'WRMTKNP'):
            continue
        if k == 'mods' or k.startswith(('skill', 'magic', 'absorbPercent', 'critical', 'lifeLeech', 'manaLeech', 'speed')):
            attrs.append((k, v))
    return {'attributes': [{'key': k, 'value': str(v)} for k, v in attrs], 'slot': slot, 'from': near[2] if near else 0}


def judge(given):
    import build_lab as L

    def one(cls, level, gear):
        lab = L.Lab(cls, level)
        r = lab.run({'gear': {given['slot']: gear}})
        return {'class': cls, 'one': round(r['one'] / r['typical'][0], 3), 'five': round(r['five'] / r['typical'][1], 3), 'life': r['life'], 'value': r['value'], 'left': r['left']}
    rows = [one(c, given['level'], given['gear']) for c in given['classes']]
    return {'rows': rows, 'near': [one(given['classes'][0], n['level'], n['gear'])['value'] for n in given['near']]}


def main(argv):
    given = json.load(sys.stdin)
    if argv[0] == 'open':
        import item_packs_gear as PG
        out = {'pieces': [{'id': r['server_id'], 'name': r['name'], 'kind': r['kind'], 'slot': slot_of(r), 'level': r['level'], 'element': r['element'], 'classes': r['classes'], 'pair': r['pair'],
                           'taken': r['tier'] == 'unique'} for r in pieces()], 'bosses': PG.boss_list()}
    else:
        out = suggest(given) if argv[0] == 'suggest' else judge(given)
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
