#!/usr/bin/env python3
"""Install the 115 crypt kit pieces of our own (O886; client pair 105) into a base server: items.otb and items.xml, so the area
generator's crypt hunts, the crypt doors and the map editor can hold them.

usage: python3 -I install_crypt_kit.py DATA_DIR [--dry-run] [--table CSV] [--wire CSV]

The rows come from the table of client/tools/sprites/gen_crypt_kit.py (default client/tools/sprites/art_import/crypt_kit.csv; the
art is drawn by that script or taken from its committed PixelLab drops, nothing else is read): client ids 46363..46477, appended
to pair 105 after the 46,362 items of pair 104, server id = client id + 4000 (50363..50477). The kinds:
  ground       items.otb group 1 (GROUND), speed 100: grave earth, cobble, flagstones and blood-soaked stone, three variants each (blood and earth six)
  border       ONTOP, top order 1, block nothing: the 12 border pieces of each family in the planner's order
  decor        flat on the floor, block nothing (bones, blood, sigils, the ritual circle, cobwebs, chains, the floor candle)
  stump        SOLID | ONTOP, top order 2: the statue, sarcophagi, the altar, the ossuary shelf, coffin, columns, urns, brazier
  wall         SOLID | MISSILE | PATH | ONTOP, top order 2: the stone and ossuary walls (h, v, corner, pole, ends)
  door_closed  SOLID | MISSILE | ONTOP, top order 2: the closed door, iron door and gate (crypt_doors.lua opens them)
  door_open    ONTOP, top order 2, walkable: the open states
  hang_s/e     HANG: the wall sconces, hung on a south or an east wall
The six lit pieces (candles, candelabrum, brazier, both sconces, the floor candle) flicker in four phases and carry a light; their
FLAG_ANIMATION follows server/data/items/item_wire_crypt.csv, which must list exactly them (check_item_wire.py --crypt). items.xml
gives each an article and a name ("crypt grave earth a", ...) and nothing else: decor, not loot; names start with "crypt ".

Same node rules as install_ruined_heaven.py: a node already there with the same bytes is left alone, one of the same group and
flags is replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the
written file is parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten
when the table changed; an id with an entry outside the block stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 105 client (client_pair.PAIR_CRYPT_KIT). While
config.lua's chaosClientPair is lower than 105 or missing the step prints a warning and writes nothing; from 105 on it installs.
Nothing places these items by itself: the area generator lays them in crypt hunts from pair 105 (areagen_config.lua `cryptkit`).
Idempotent.
"""
import csv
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
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'crypt_kit.csv')
DEFAULT_WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_crypt.csv')
XML_BEGIN = '\t<!-- Chaos crypt kit of pair 105 (server/tools/install_crypt_kit.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos crypt kit of pair 105 -->\n'
FIRST_CLIENT, LAST_CLIENT = 46363, 46477
SERVER_OFFSET = 4000
SOLID, MISSILE, PATH, ONTOP, HANG, ANIM = 1, 2, 4, 1 << 13, 1 << 16, 1 << 24
# kind: (otb group, otb flags without the animation flag, top order, speed)
KINDS = {'ground': (1, 0, 0, 100), 'border': (0, ONTOP, 1, 0), 'decor': (0, 0, 0, 0), 'stump': (0, SOLID | ONTOP, 2, 0),
         'wall': (0, SOLID | MISSILE | PATH | ONTOP, 2, 0), 'door_closed': (0, SOLID | MISSILE | ONTOP, 2, 0),
         'door_open': (0, ONTOP, 2, 0), 'hang_s': (0, HANG, 0, 0), 'hang_e': (0, HANG, 0, 0)}


def rows_of(path=DEFAULT_TABLE, wire=DEFAULT_WIRE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape, the wire table applied"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=r['kind'], mode='new',
                             name=r['name'], size='%sx%s' % (r['w'], r['h']), otb_group=int(r['otb_group']),
                             otb_flags=int(r['otb_flags']), top_order=int(r['top_order']), speed=int(r['speed']),
                             light_level=int(r['light_level']), light_color=int(r['light_color']), phases=int(r['phases']),
                             extra='family=cryptkit|group=%s|piece=%s' % (r['group'], r['piece']),
                             ex=dict(family='cryptkit', group=r['group'], piece=r['piece'])))
    assert len(rows) == last - first + 1, 'the crypt kit table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['kind'] in KINDS, '%s: unknown kind %s' % (r['key'], r['kind'])
        group, flags, top, speed = KINDS[r['kind']]
        lit = r['phases'] == 4
        assert r['phases'] in (1, 4), '%s: one phase, or four for a lit piece' % r['key']
        assert (r['otb_group'], r['top_order'], r['speed']) == (group, top, speed), '%s: group / top order / speed of a %s' % (
            r['key'], r['kind'])
        assert r['otb_flags'] == flags | (ANIM if lit else 0), '%s: otb flags of a %s piece' % (r['key'], r['kind'])
        assert (r['light_level'] > 0) == lit, '%s: a light only on a lit piece' % r['key']
        assert r['name'].startswith('crypt '), '%s: the name must start with "crypt "' % r['key']
    assert len({r['key'] for r in rows}) == len(rows) and len({r['name'] for r in rows}) == len(rows), 'duplicate keys or names'
    table = read_wire(wire)
    animated = {r['server_id'] for r in rows if r['phases'] > 1}
    listed = {sid for sid, (cid, anim, grp) in table.items() if anim == 1 and grp is None}
    assert listed == animated, 'item_wire_crypt.csv must list exactly the lit rows (%d listed, %d lit)' % (len(listed), len(animated))
    adjust_rows(rows, table)
    for r in rows:
        assert bool(r['otb_flags'] & ANIM) == (r['phases'] > 1), '%s: FLAG_ANIMATION exactly when lit' % r['key']
    return rows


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
            raise SystemExit('items.xml: crypt kit start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for r in rows:
        sid = r['server_id']
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the crypt kit block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: crypt kit block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: crypt kit block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: crypt kit block added (%d items)' % len(rows)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    opts = {'--table': DEFAULT_TABLE, '--wire': DEFAULT_WIRE}
    for k in list(opts):
        if k in args:
            i = args.index(k)
            opts[k] = args[i + 1]
            del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_CRYPT_KIT, 'cryptkit')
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
