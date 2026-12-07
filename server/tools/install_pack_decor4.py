#!/usr/bin/env python3
"""Install the 219 decorations of seven object packs of client pair 114 (O915) into a base server: items.otb and items.xml,
so the map editor and the mappers can lay them.

usage: python3 -I install_pack_decor4.py DATA_DIR [--dry-run] [--table CSV]

The rows come from the table of client/tools/sprites/gen_pack_decor4.py (default client/tools/sprites/art_import/pack_decor4.csv;
the pictures are 32 px object packs of one vendor that are never in git, docs/CREDITS.md): client ids 48200..48418, appended to
pair 114 after blank items that pad the O914 icons of pair 113 (ending at 47998), server id = client id + 4000 (52200..52418,
past the tier 2 gear of server ids 52000..52194). The kinds:
  solid    SOLID | PATH: claw growths, tooth spires and pits, graves, coffins, trees, huts, totems, statues, crystals, chests,
           cauldrons, pews, the altar
  flat     walkable: eggs, eye pods, maws in the ground, small bones and plants, pentacles, candles, stained glass
A piece too big for 4x4 tiles is cut in parts a, b, .. (column `part`, offsets ox / oy from the anchor); a mapper lays the parts
side by side. An animated piece (phases > 1: the ten cauldrons, the chapel statues, candles, candelabra and altar) carries
FLAG_ANIMATION, so the server writes the phase byte the client reads (server/README.md "Item wire bytes"). A glowing piece
carries its light level and colour. items.xml gives each an article and its English name and nothing else: decor, not loot; the
chests are decoration too, not containers. The pt-BR names are in data/lib/chaos_pack_decor4_ids.lua.

Same node rules as install_pack_items.py: a node already there with the same bytes is left alone, one of the same group and
flags is replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the
written file is parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten
when the table changed; an id with an entry outside the block, or a name an item outside the block already has, stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 114 client (client_pair.PAIR_PACK_DECOR4).
While config.lua's chaosClientPair is lower than 114 or missing the step prints a warning and writes nothing; from 114 on it
installs. Nothing on the server places these items by itself. Idempotent.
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
from item_wire_table import adjust_rows  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_decor4.csv')
XML_BEGIN = '\t<!-- Chaos decor of seven object packs of pair 114 (server/tools/install_pack_decor4.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos decor of seven object packs of pair 114 -->\n'
FIRST_CLIENT = 48200
SERVER_OFFSET = 4000
SOLID, MISSILE, PATH, ANIM = 1, 2, 4, 1 << 24
KINDS = ('solid', 'flat')
FAMILIES = ('cursed', 'undead', 'swamp', 'cave', 'treasure', 'cauldron', 'chapel')


def otb_rule(kind, flags_text, phases):
    """(group, otb flags, top order) a row must have: the rule of gen_pack_decor4.otb_of"""
    toks = {t.split(':')[0] for t in flags_text.split()}
    f = 0
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    if 'blockmissile' in toks:
        f |= MISSILE
    if phases > 1:
        f |= ANIM
    return 0, f, 0


def table_rows(path=DEFAULT_TABLE):
    """the item rows of the table (an out section after a blank line is left out)"""
    with open(path, encoding='utf-8', newline='') as f:
        text = f.read()
    return list(csv.DictReader(text.split('\n\n', 1)[0].splitlines()))


def rows_of(path=DEFAULT_TABLE, first=FIRST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape"""
    rows = []
    for r in table_rows(path):
        rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=r['kind'], mode='new',
                         name=r['name'], name_pt=r['name_pt'], size='%sx%s' % (r['w'], r['h']), otb_group=int(r['otb_group']),
                         otb_flags=int(r['otb_flags']), top_order=int(r['top_order']), speed=0,
                         light_level=int(r['light_level']), light_color=int(r['light_color']), phases=int(r['phases']),
                         ms=int(r['ms']), flags=r['flags'], family=r['family'], part=r['part'],
                         extra='family=%s|part=%s' % (r['family'], r['part']), ex=dict(family=r['family'], part=r['part'])))
    assert rows, 'the pack decor 4 table is empty'
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['kind'] in KINDS, '%s: unknown kind %s' % (r['key'], r['kind'])
        assert r['family'] in FAMILIES, '%s: unknown family %s' % (r['key'], r['family'])
        assert (r['otb_group'], r['otb_flags'], r['top_order']) == otb_rule(r['kind'], r['flags'], r['phases']), (
            '%s: otb group / flags / top order of a %s piece' % (r['key'], r['kind']))
        assert (r['kind'] == 'solid') == bool(r['otb_flags'] & SOLID), '%s: only solid decor blocks' % r['key']
        assert r['phases'] >= 1 and (r['ms'] > 0) == (r['phases'] > 1), '%s: a phase time on an animated piece only' % r['key']
        assert 0 <= r['light_level'] <= 10 and 0 <= r['light_color'] <= 215, '%s: light' % r['key']
        assert r['name'] and r['name'] == r['name'].lower() and '"' not in r['name'], '%s: a lower case name' % r['key']
        assert r['name_pt'] and '"' not in r['name_pt'], '%s: a pt-BR name' % r['key']
    assert len({r['key'] for r in rows}) == len(rows) and len({r['name'] for r in rows}) == len(rows), 'duplicate keys or names'
    return adjust_rows(rows)


def article(name):
    return 'an' if name[0] in 'aeiou' else 'a'


def xml_item(r):
    return '\t<item id="%d" article="%s" name="%s" />\n' % (r['server_id'], article(r['name']), xml_escape(r['name']))


def patch_xml(text, rows):
    block = XML_BEGIN + ''.join(xml_item(r) for r in rows) + XML_END
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: pack decor 4 start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the pack decor 4 block; nothing written' % sid)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: an item outside the block already has the name %s (gen_pack_decor4.py names); nothing '
                         'written' % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: pack decor 4 block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: pack decor 4 block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: pack decor 4 block added (%d items)' % len(rows)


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_PACK_DECOR4, 'packdecor4')
    print(why)
    if not ok:
        return 0
    rows = rows_of(table)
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
