#!/usr/bin/env python3
"""Install the 535 item pack icons of client pair 100 (O866) into a base server: items.otb and items.xml, so the items exist for
the loot and unique pass, the map editor and the staff commands.

usage: python3 -I install_item_packs.py DATA_DIR [--dry-run] [--table CSV] [--wire CSV]

The rows come from the table of client/tools/sprites/gen_item_packs.py (default client/tools/sprites/art_import/item_packs.csv; the
pictures are 21 purchased packs that are never in git): client ids 45497..46031, appended to pair 100 after the 45,496 items of pair
99, server id = client id + 4000 (49497..50031). Each row has a kind (sword, greatsword, axe, club, maul, bow, crossbow, staff,
spellbook, shield, helmet, hat, armor, robe, legs, boots, amulet, ring, container, tool, light); the kind gives the items.otb node
(KIND_OTB: the group and flags of the stock item whose dat flags the client entry copies: melee weapons and tools multi-use, the
packs group container, everything pickupable and moveable) and the items.xml entry (KIND_XML: article, weight, slotType,
weaponType, low placeholder attack / defense / armor, a container size). The numbers are placeholders: they wait for the loot and
unique pass (ROADMAP O866), and nothing drops, sells or crafts these items yet. Names: English, title case, from the keys (the
table's `name`; gen_item_packs.NAME_CLASH renamed the ones a stock or Chaos item has).

The animated icons (512 of 535) have more than one phase, so their nodes need FLAG_ANIMATION (the client reads a phase byte):
server/data/items/item_wire_packs.csv lists them (server, client, animation 1) and is applied to the rows the way the other item
installers apply data/items/item_wire.csv (item_wire_table.adjust_rows). check_item_wire.py --table-check holds it to the dat
(`--packs`, gate PAIR_ITEM_PACKS).

Node rules as install_xmas_decor.py: a node already there with the same bytes is left alone, one of the same group and flags is
replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the written file is
parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten when the table
changed; an id with an entry outside the block, or a name a stock item already has (the engine finds a loot item by its name,
O794), stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 100 client (client_pair.PAIR_ITEM_PACKS). While
config.lua's chaosClientPair is lower than 100 or missing the step prints a warning and writes nothing; from 100 on it installs.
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
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_dark_tiles import xml_escape  # noqa: E402
from item_wire_table import adjust_rows, read_table as read_wire  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'item_packs.csv')
DEFAULT_WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_packs.csv')
XML_BEGIN = '\t<!-- Chaos item packs of pair 100 (server/tools/install_item_packs.py, do not edit by hand) -->\n'
XML_NOTE = ('\t<!-- O866: weight, slot and weapon type follow the stock item of each kind; attack, defense, armor and the container'
            ' size are low placeholders that wait for the loot and unique pass -->\n')
XML_END = '\t<!-- end of the Chaos item packs of pair 100 -->\n'
FIRST_CLIENT, LAST_CLIENT = 45497, 46031
SERVER_OFFSET = 4000
USEABLE, PICKUP, MOVE, ANIM = 16, 32, 64, 1 << 24
GROUP_CONTAINER = 2

# kind -> (otb group, otb flags): the stock item of import_art_things.OTB (melee weapons and multi-use tools useable)
KIND_OTB = {k: (0, USEABLE | PICKUP | MOVE) for k in ('sword', 'greatsword', 'axe', 'club', 'maul', 'tool')}
KIND_OTB.update({k: (0, PICKUP | MOVE) for k in ('bow', 'crossbow', 'staff', 'spellbook', 'shield', 'helmet', 'hat', 'armor',
                                                  'robe', 'legs', 'boots', 'amulet', 'ring', 'light')})
KIND_OTB['container'] = (GROUP_CONTAINER, PICKUP | MOVE)

# kind -> items.xml attributes in order (weight in hundredths of an oz, as the stock items; numbers of a low tier stock piece)
KIND_XML = {
    'sword': [('weight', 3500), ('attack', 14), ('defense', 10), ('weaponType', 'sword')],
    'greatsword': [('weight', 7000), ('attack', 20), ('defense', 10), ('weaponType', 'sword'), ('slotType', 'two-handed')],
    'axe': [('weight', 4000), ('attack', 15), ('defense', 8), ('weaponType', 'axe')],
    'club': [('weight', 4500), ('attack', 14), ('defense', 8), ('weaponType', 'club')],
    'maul': [('weight', 8000), ('attack', 20), ('defense', 8), ('weaponType', 'club'), ('slotType', 'two-handed')],
    'bow': [('weight', 3100), ('weaponType', 'distance'), ('slotType', 'two-handed'), ('ammoType', 'arrow'), ('range', 6)],
    'crossbow': [('weight', 4000), ('weaponType', 'distance'), ('slotType', 'two-handed'), ('ammoType', 'bolt'), ('range', 5)],
    'staff': [('weight', 2400), ('weaponType', 'wand')],
    'spellbook': [('weight', 1800), ('defense', 10), ('weaponType', 'shield')],
    'shield': [('weight', 5500), ('defense', 14), ('weaponType', 'shield')],
    'helmet': [('weight', 3200), ('armor', 4), ('slotType', 'head')],
    'hat': [('weight', 900), ('armor', 1), ('slotType', 'head')],
    'armor': [('weight', 9000), ('armor', 7), ('slotType', 'body')],
    'robe': [('weight', 2500), ('armor', 4), ('slotType', 'body')],
    'legs': [('weight', 5000), ('armor', 4), ('slotType', 'legs')],
    'boots': [('weight', 1500), ('armor', 1), ('slotType', 'feet')],
    'amulet': [('weight', 500), ('slotType', 'necklace')],
    'ring': [('weight', 100), ('slotType', 'ring')],
    'container': [('weight', 1800), ('containerSize', 20), ('slotType', 'backpack')],
    'tool': [('weight', 2000)],
    'light': [('weight', 500)],
}
PAIR_WORDS = ('boots', 'greaves', 'sabatons', 'slippers', 'sandals', 'clogs', 'wraps', 'shoes', 'tabi', 'legs', 'saddlebags')


def rows_of(path=DEFAULT_TABLE, wire=DEFAULT_WIRE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape, with the wire table applied"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            kind = r['kind']
            assert kind in KIND_OTB, '%s: kind %r' % (r['key'], kind)
            group, flags = KIND_OTB[kind]
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=kind, mode='new',
                             name=r['name'], category=r['category'], otb_group=group, otb_flags=flags, top_order=0, speed=0,
                             light_level=0, light_color=0, phases=int(r['frames'])))
    assert len(rows) == last - first + 1, 'the item pack table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['name'] and r['name'][0].isupper() and '"' not in r['name'], '%s: a title case name' % r['key']
    assert len({r['key'] for r in rows}) == len(rows), 'duplicate keys'
    assert len({r['name'].lower() for r in rows}) == len(rows), 'duplicate names'
    table = read_wire(wire)
    animated = {r['server_id'] for r in rows if r['phases'] > 1}
    listed = {sid for sid, (cid, anim, grp) in table.items() if anim == 1 and grp is None}
    assert listed == animated, 'item_wire_packs.csv must list exactly the animated rows (%d listed, %d animated)' % (
        len(listed), len(animated))
    adjust_rows(rows, table)
    for r in rows:
        assert bool(r['otb_flags'] & ANIM) == (r['phases'] > 1), '%s: FLAG_ANIMATION exactly when animated' % r['key']
    return rows


def article(name, kind):
    last = name.split()[-1].lower()
    if last in PAIR_WORDS:
        return 'a pair of'
    return 'an' if name[0].lower() in 'aeiou' else 'a'


def xml_item(r):
    head = 'id="%d" article="%s" name="%s"' % (r['server_id'], article(r['name'], r['kind']), xml_escape(r['name']))
    body = ''.join('\t\t<attribute key="%s" value="%s" />\n' % (k, xml_escape(str(v))) for k, v in KIND_XML[r['kind']])
    return '\t<item %s>\n%s\t</item>\n' % (head, body)


def patch_xml(text, rows):
    block = XML_BEGIN + XML_NOTE + ''.join(xml_item(r) for r in rows) + XML_END
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: item packs start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the item packs block; nothing written' % sid)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: an item outside the block already has the name %s (gen_item_packs.py NAME_CLASH); nothing '
                         'written' % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: item packs block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: item packs block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: item packs block added (%d items)' % len(rows)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    opts = {'--table': DEFAULT_TABLE, '--wire': DEFAULT_WIRE}
    for key in opts:
        if key in args:
            i = args.index(key)
            opts[key] = args[i + 1]
            del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_ITEM_PACKS, 'itempacks')
    print(why)
    if not ok:
        return 0
    rows = rows_of(opts['--table'], opts['--wire'])
    otb = os.path.join(data_dir, 'items', 'items.otb')
    xml = os.path.join(data_dir, 'items', 'items.xml')
    if not os.path.exists(otb) or not os.path.exists(xml):
        print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
        return 1
    raw = open(otb, 'rb').read()
    new, c = patch_otb(raw, rows)
    n = verify_otb(new, rows)
    print('items.otb: %d nodes added, %d updated; verified (%d item nodes)' % (c['new'], c['updated'], n))
    text = open(xml, encoding='utf-8', errors='surrogateescape').read()
    new_text, note = patch_xml(text, rows)
    print(note)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            open(otb + '.bak', 'wb').write(raw)
        open(otb, 'wb').write(new)
    if new_text != text:
        open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new_text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
