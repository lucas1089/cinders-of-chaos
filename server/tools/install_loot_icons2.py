#!/usr/bin/env python3
"""Install the 576 item icons of client pair 113 (O914) into a base server: items.otb and items.xml.

usage: python3 -I install_loot_icons2.py DATA_DIR [--dry-run] [--table CSV]

The rows come from the table of client/tools/sprites/gen_loot_icons2.py (default
client/tools/sprites/art_import/loot_icons2.csv; the pictures are purchased icon packs of one vendor that are never in git,
docs/CREDITS.md): client ids 47423..47998, appended to pair 113 after the 47,422 items of pair 112, server id = client id + 4000
(51423..51998). The staffs and the armour pieces are gear since O1103 (loot_icons2_gear.py, README
"Staffs and armour of pair 113 (O1103)"), every other row is a plain item (README "Fire effects and item icons of pair 113 (O914)"):

  stackable   craft, gem, bone: stackable, pickupable, as their dat flags
  pickupable  staff, sigil, undead, demon, armour, potion, treasure: pickupable
The weight of a row is CATEGORY_WEIGHT of its category (hundredths of an oz).

1. items.otb: one node per row (install_pack_items.py's node rules).
2. items.xml: a block between two marker comments before </items> (article, name, weight, the numbers of a piece of gear), rewritten when the table changed;
   an id with an entry outside the block, or a name another item already has, stops it.
3. movements.xml and weapons.xml: the equip entries of the gear (slot, level, classes) and the wand entries of the staffs in marked
   blocks. Run after the vocations step: the lists name the Chaos classes.
Drops: forge_loot_config.lua (materials), chaos_item_packs.lua (gear). The pt-BR names are in data/lib/chaos_loot_icons2_ids.lua.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 113 client (client_pair.PAIR_FIRE_LOOT). While
config.lua's chaosClientPair is lower than 113 or missing the step prints a warning and writes nothing; from 113 on it installs.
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
import install_gear_sets as GS  # noqa: E402
import loot_icons2_gear as LG  # noqa: E402
import loot_uses  # noqa: E402
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_dark_tiles import xml_escape  # noqa: E402
from install_fist_weapons import replace_block  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'loot_icons2.csv')
XML_BEGIN = '\t<!-- Chaos item icons of pair 113 (server/tools/install_loot_icons2.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos item icons of pair 113 -->\n'
FIRST_CLIENT, LAST_CLIENT = 47423, 47998
SERVER_OFFSET = 4000
PICKUP, MOVE, STACK = 32, 64, 128
STACKABLE = ('craft', 'gem', 'bone')
# hundredths of an oz: a stock staff 2900, a stock gem 10, a stock potion 180, a stock plate armour about 12000 (these are
# looks without stats yet, so a piece of armour weighs as a light one)
CATEGORY_WEIGHT = {'staff': 2900, 'sigil': 300, 'undead': 400, 'demon': 400, 'bone': 300, 'craft': 150, 'gem': 250,
                   'armour': 1800, 'potion': 180, 'treasure': 500}


def table_rows(path=DEFAULT_TABLE):
    """the item rows of the table (an out section after a blank line is left out)"""
    with open(path, encoding='utf-8', newline='') as f:
        text = f.read()
    head = text.split('\n\n', 1)[0]
    return list(csv.DictReader(head.splitlines()))


def rows_of(path=DEFAULT_TABLE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape"""
    rows = []
    for r in table_rows(path):
        cat = r['category']
        assert cat in CATEGORY_WEIGHT, '%s: category %r' % (r['key'], cat)
        flags = PICKUP | MOVE | (STACK if cat in STACKABLE else 0)
        rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=cat, mode='new',
                         name=r['name'], name_pt=r['name_pt'], category=cat, otb_group=0, otb_flags=flags, top_order=0,
                         speed=0, light_level=0, light_color=0))
    assert len(rows) == last - first + 1, 'the item icon table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['name'] and r['name'][0].isupper() and '"' not in r['name'], '%s: a title case name' % r['key']
        assert r['name_pt'] and '"' not in r['name_pt'], '%s: a pt-BR name' % r['key']
    assert len({r['key'] for r in rows}) == len(rows), 'duplicate keys'
    assert len({r['name'].lower() for r in rows}) == len(rows), 'duplicate names'
    return rows


def gear_by_id():
    return {g['server_id']: g for g in LG.gear_rows()}


def article(name):
    return 'an' if name[0].lower() in 'aeiou' else 'a'


def xml_item(r, g=None, desc=None):
    head = 'id="%d" article="%s" name="%s"' % (r['server_id'], article(r['name']), xml_escape(r['name']))
    attrs = [('weight', LG.weight(g))] + g['xml_head'] + g['stats'] if g else [('weight', CATEGORY_WEIGHT[r['category']])]
    if desc:
        attrs.insert(0, ('description', xml_escape(desc)))
    return '\t<item %s>\n%s\t</item>\n' % (head, ''.join('\t\t<attribute key="%s" value="%s" />\n' % a for a in attrs))


def patch_xml(text, rows):
    gear, uses = gear_by_id(), loot_uses.uses()
    block = XML_BEGIN + ''.join(xml_item(r, gear.get(r['server_id']), uses.get(r['server_id'])) for r in rows) + XML_END
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: item icons start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the item icons block; nothing written' % sid)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: an item outside the block already has the name %s (loot_icons2_names.csv); nothing '
                         'written' % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: item icons block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: item icons block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: item icons block added (%d items)' % len(rows)


def patch_equip(text, what):
    """movements.xml (every piece) or weapons.xml (the staffs)"""
    gear = LG.gear_rows()
    if what == 'weapons.xml':
        gear = [g for g in gear if g['kind'] == 'wand']
    entry, root = (GS.weapon_entry, '</weapons>') if what == 'weapons.xml' else (LG.move_entries, '</movements>')
    block = XML_BEGIN + ''.join(entry(g) for g in gear) + XML_END
    new, note = replace_block(text, XML_BEGIN, XML_END, block, root, [g['server_id'] for g in gear], what)
    return new, note.replace('fist weapon block', 'item icons block')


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_FIRE_LOOT, 'looticons2')
    print(why)
    if not ok:
        return 0
    rows = rows_of(table)
    otb = os.path.join(data_dir, 'items', 'items.otb')
    xml = os.path.join(data_dir, 'items', 'items.xml')
    if not (os.path.exists(otb) and os.path.exists(xml)):
        print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
        return 1
    equip = [(os.path.join(data_dir, what[:-4], what), what) for what in ('movements.xml', 'weapons.xml')]
    for path, _what in equip:
        if not os.path.exists(path):
            print('not found:', path)
            return 1
    raw = open(otb, 'rb').read()
    new, c = patch_otb(raw, rows)
    n = verify_otb(new, rows)
    print('items.otb: %d nodes added, %d updated; verified (%d item nodes)' % (c['new'], c['updated'], n))
    text = open(xml, encoding='utf-8', errors='surrogateescape').read()
    new_text, note = patch_xml(text, rows)
    print(note)
    changed = []
    for path, what in equip:
        old = open(path, encoding='utf-8', errors='surrogateescape').read()
        fresh, note = patch_equip(old, what)
        print(note)
        if fresh != old:
            changed.append((path, fresh))
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            open(otb + '.bak', 'wb').write(raw)
        open(otb, 'wb').write(new)
    if new_text != text:
        open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new_text)
    for path, fresh in changed:
        open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(fresh)
    return 0


if __name__ == '__main__':
    sys.exit(main())
