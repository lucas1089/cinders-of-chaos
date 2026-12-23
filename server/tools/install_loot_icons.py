#!/usr/bin/env python3
"""Install the 196 loot icons of client pair 108 (O908) into a base server: items.otb, items.xml, and for the clubs the equip
entries in movements.xml and the weapon entries in weapons.xml.

usage: python3 -I install_loot_icons.py DATA_DIR [--dry-run] [--table CSV]

The rows come from the table of client/tools/sprites/gen_loot_icons.py (default client/tools/sprites/art_import/loot_icons.csv;
the pictures are free packs of one vendor that are never in git, docs/CREDITS.md): client ids 46574..46769, appended to pair 108
after the 46,573 items of pair 107, server id = client id + 4000 (50574..50769). Four kinds:

  club      a one- or two-handed club base: the equipment sets' numbers at its level (install_gear_sets.py `stats_of`, the
            pseudo set `packs_<element>` of install_item_packs.py: a piece is as strong as a set piece of its level, melee
            element share 35%), the sets' class rules (`classes_of`), an Equip / DeEquip pair and a melee weapon entry. The
            level comes from the table: hunt clubs (the plain look of a pair) 20-500, boss clubs (the lit look) 400-1200
  material  a loot material: stackable, pickupable, WEIGHT_MATERIAL
  relic     a magic relic: pickupable, WEIGHT_RELIC
  scroll    a scroll or a map: pickupable, WEIGHT_SCROLL

1. items.otb: one node per row (install_pack_items.py's node rules; a club multi-use like the stock club whose dat flags it
   copies; a material stackable, as its dat flags).
2. items.xml: a block between two marker comments before </items> (article, name, weight, and for a club its weapon type and
   numbers), rewritten when the table changed; an id with an entry outside the block, or a name a stock item already has, stops
   it.
3. movements.xml, 4. weapons.xml: the club entries in marked blocks. Run after the vocations step: the lists name the classes.
No drop, shop or recipe takes these items yet (README "Free packs of pair 108 (O908)" lists the ids); the pt-BR names are in
data/lib/chaos_loot_icons_ids.lua.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 108 client (client_pair.PAIR_FREE_PACKS). While
config.lua's chaosClientPair is lower than 108 or missing the step prints a warning and writes nothing; from 108 on it installs.
Idempotent.
"""
import csv
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import loot_uses  # noqa: E402
import install_gear_sets as GS  # noqa: E402
import install_item_packs  # noqa: E402,F401  (registers the pseudo sets packs_<element> in GS.SET_BY_KEY)
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_dark_tiles import xml_escape  # noqa: E402
from install_fist_weapons import replace_block as _replace_block  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'loot_icons.csv')
XML_BEGIN = '\t<!-- Chaos loot icons of pair 108 (server/tools/install_loot_icons.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos loot icons of pair 108 -->\n'
FIRST_CLIENT, LAST_CLIENT = 46574, 46769
SERVER_OFFSET = 4000
USEABLE, PICKUP, MOVE, STACK = 16, 32, 64, 128
ELEMENTS = ('fire', 'ice', 'energy', 'earth', 'holy', 'death')
TIERS = {'hunt': (20, 500), 'boss': (400, 1200)}

# kind -> (otb group, otb flags): a club as the stock club its dat flags copy (multi-use), a material stackable as its dat
# flags (import_art_things.OTB 'product'), the rest pickupable and moveable
KIND_OTB = {'club': (0, USEABLE | PICKUP | MOVE), 'material': (0, PICKUP | MOVE | STACK), 'relic': (0, PICKUP | MOVE),
            'scroll': (0, PICKUP | MOVE)}
CATEGORY_KIND = {'mace': 'club', 'loot': 'material', 'relic': 'relic', 'scroll': 'scroll'}
WEIGHT_MATERIAL, WEIGHT_RELIC, WEIGHT_SCROLL = 150, 600, 80   # hundredths of an oz (a stock gem 10, a stock scroll 80)
KIND_WEIGHT = {'material': WEIGHT_MATERIAL, 'relic': WEIGHT_RELIC, 'scroll': WEIGHT_SCROLL}


def table_rows(path=DEFAULT_TABLE):
    """the item rows of the table (the out section after the blank line is left out)"""
    with open(path, encoding='utf-8', newline='') as f:
        text = f.read()
    head = text.split('\n\n', 1)[0]
    return list(csv.DictReader(head.splitlines()))


def rows_of(path=DEFAULT_TABLE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape"""
    rows = []
    for r in table_rows(path):
        kind = r['kind']
        assert kind in KIND_OTB, '%s: kind %r' % (r['key'], kind)
        assert CATEGORY_KIND[r['category']] == kind, '%s: category %r is no %s' % (r['key'], r['category'], kind)
        group, flags = KIND_OTB[kind]
        rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=kind, mode='new',
                         name=r['name'], name_pt=r['name_pt'], category=r['category'], otb_group=group, otb_flags=flags,
                         top_order=0, speed=0, light_level=0, light_color=0, element=r['element'], fit=r['fit'],
                         tier=r['tier'], level=int(r['level']) if r['level'] else 0))
    assert len(rows) == last - first + 1, 'the loot icon table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['name'] and r['name'][0].isupper() and '"' not in r['name'], '%s: a title case name' % r['key']
        assert r['name_pt'] and '"' not in r['name_pt'], '%s: a pt-BR name' % r['key']
        if r['kind'] == 'club':
            assert r['element'] in ELEMENTS and r['fit'] in ('1', '2'), '%s: element and hands' % r['key']
            lo, hi = TIERS[r['tier']]
            assert lo <= r['level'] <= hi, '%s: level %d outside the %s band %d-%d' % (r['key'], r['level'], r['tier'], lo, hi)
    assert len({r['key'] for r in rows}) == len(rows), 'duplicate keys'
    assert len({r['name'].lower() for r in rows}) == len(rows), 'duplicate names'
    return rows


def gear_of(r):
    """a club row in install_gear_sets' shape: kind, level, ex (fit, set), classes, stats, xml_head"""
    g = {'key': r['key'], 'server_id': r['server_id'], 'name': r['name'], 'kind': 'club', 'level': r['level'],
         'element': r['element'], 'ex': {'fit': r['fit'], 'set': 'packs_' + r['element']}, 'classes': [], 'stats': [],
         'xml_head': []}
    g['classes'] = GS.classes_of(g)
    g['stats'] = GS.stats_of(g)
    g['xml_head'].append(('weaponType', GS.weapon_type('club')))
    if r['fit'] == '2':
        g['xml_head'].append(('slotType', 'two-handed'))
    return g


def weight(r, g=None):
    if r['kind'] == 'club':
        return GS.weight_of(g)
    return KIND_WEIGHT[r['kind']]


def article(name):
    return 'an' if name[0].lower() in 'aeiou' else 'a'


def xml_item(r, g=None):
    head = 'id="%d" article="%s" name="%s"' % (r['server_id'], article(r['name']), xml_escape(r['name']))
    desc = loot_uses.uses().get(r['server_id'])
    attrs = ([('description', desc)] if desc else []) + [('weight', weight(r, g))] + (g['xml_head'] + g['stats'] if g else [])
    body = ''.join('\t\t<attribute key="%s" value="%s" />\n' % (k, xml_escape(str(v))) for k, v in attrs)
    return '\t<item %s>\n%s\t</item>\n' % (head, body)


def patch_xml(text, rows, gears):
    block = XML_BEGIN + ''.join(xml_item(r, gears.get(r['key'])) for r in rows) + XML_END
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: loot icons start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the loot icons block; nothing written' % sid)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: an item outside the block already has the name %s (gen_loot_icons.py names); nothing '
                         'written' % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: loot icons block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: loot icons block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: loot icons block added (%d items)' % len(rows)


def replace_block(text, block, root, ids, what):
    try:
        new, note = _replace_block(text, XML_BEGIN, XML_END, block, root, ids, what)
    except SystemExit as e:
        raise SystemExit(str(e).replace('fist weapon block', 'loot icons block'))
    return new, note.replace('fist weapon block', 'loot icons block')


def patch_moves(text, clubs):
    block = XML_BEGIN + ''.join(GS.move_entries(g) for g in clubs) + XML_END
    return replace_block(text, block, '</movements>', [g['server_id'] for g in clubs], 'movements.xml')


def patch_weapons(text, clubs):
    ws = GS.weapon_rows(clubs)
    block = XML_BEGIN + ''.join(GS.weapon_entry(g) for g in ws) + XML_END
    return replace_block(text, block, '</weapons>', [g['server_id'] for g in ws], 'weapons.xml')


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    table = DEFAULT_TABLE
    if '--table' in args:
        i = args.index('--table')
        table = args[i + 1]
        del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_FREE_PACKS, 'looticons')
    print(why)
    if not ok:
        return 0
    rows = rows_of(table)
    gears = {r['key']: gear_of(r) for r in rows if r['kind'] == 'club'}
    clubs = [gears[r['key']] for r in rows if r['key'] in gears]
    paths = {'otb': os.path.join(data_dir, 'items', 'items.otb'), 'xml': os.path.join(data_dir, 'items', 'items.xml'),
             'moves': os.path.join(data_dir, 'movements', 'movements.xml'),
             'weapons': os.path.join(data_dir, 'weapons', 'weapons.xml')}
    for key in ('otb', 'xml'):
        if not os.path.exists(paths[key]):
            print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
            return 1
    for key in ('moves', 'weapons'):
        if not os.path.exists(paths[key]):
            print('not found:', paths[key])
            return 1
    raw = open(paths['otb'], 'rb').read()
    new, c = patch_otb(raw, rows)
    n = verify_otb(new, rows)
    print('items.otb: %d nodes added, %d updated; verified (%d item nodes)' % (c['new'], c['updated'], n))
    texts, news = {}, {}
    for key, fn, arg in (('xml', lambda t, a: patch_xml(t, rows, a), gears), ('moves', patch_moves, clubs),
                         ('weapons', patch_weapons, clubs)):
        texts[key] = open(paths[key], encoding='utf-8', errors='surrogateescape').read()
        news[key], note = fn(texts[key], arg)
        print(note)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(paths['otb'] + '.bak'):
            open(paths['otb'] + '.bak', 'wb').write(raw)
        open(paths['otb'], 'wb').write(new)
    for key in ('xml', 'moves', 'weapons'):
        if news[key] != texts[key]:
            open(paths[key], 'w', encoding='utf-8', errors='surrogateescape', newline='').write(news[key])
    return 0


if __name__ == '__main__':
    sys.exit(main())
