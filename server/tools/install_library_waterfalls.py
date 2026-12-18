#!/usr/bin/env python3
"""Install the 64 waterfall pieces of the six waterfall sets chosen from the owner's sprite library (O942; client pair 116) into a
base server: items.otb and items.xml, so the map editor and a map can hold them.

usage: python3 -I install_library_waterfalls.py DATA_DIR [--dry-run] [--table CSV] [--wire CSV]

The rows come from the table of client/tools/sprites/gen_library_waterfalls.py (default
client/tools/sprites/art_import/library_waterfalls.csv; the pictures come from the library on the machine that builds the pair,
nothing of it is read here): client ids 48419..48482, appended to pair 116 after the 48,418 items of pair 115, server id = client id
+ 4000 (52419..52482). The kinds of the table:
  ground   items.otb group 1 (GROUND) with the source's ground speed: the classic set's shallow pool (walkable)
  void     a ground that blocks (group 1, SOLID): the deep pools of the curtain, night and jade sets
  solid    SOLID | PATH: every fall, the classic rock corners, the glacial stream rocks
  flat     walkable: lips, foam, white water, the glowing foam pillar
FLAG_ANIMATION comes from server/data/items/item_wire_waterfalls.csv, which must list exactly the rows of more than one phase (the
install step `waterfallswire` keeps the phase byte with the recorded pair, check_item_wire.py --waterfalls holds the table to the
dat). items.xml gives each an article and a name ("waterfall classic fall south", ...) and nothing else: decor, not loot.

Same node rules as install_library_nature.py: a node already there with the same bytes is left alone, one of the same group and
flags is replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the
written file is parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten
when the table changed; an id with an entry outside the block stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 116 client (client_pair.PAIR_WATERFALLS). While
config.lua's chaosClientPair is lower than 116 or missing the step prints a warning and writes nothing; from 116 on it installs.
Nothing on the server places these items by itself: they are laid by hand in the map editor (palette "Cinders waterfalls").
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
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_waterfalls.csv')
DEFAULT_WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_waterfalls.csv')
XML_BEGIN = '\t<!-- Chaos library waterfalls of pair 116 (server/tools/install_library_waterfalls.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos library waterfalls of pair 116 -->\n'
FIRST_CLIENT, LAST_CLIENT = 48419, 48482
SERVER_OFFSET = 4000
SOLID, MISSILE, PATH, ONTOP, ANIM = 1, 2, 4, 1 << 13, 1 << 24
KINDS = ('ground', 'void', 'solid', 'flat')
ROLES = ('waterfall ',)


def otb_rule(kind, flags_text):
    """(group, otb flags, top order) a row must have before the wire table: gen_library_nature.otb_of"""
    toks = {t.split(':')[0] for t in flags_text.split()}
    group = 1 if kind in ('ground', 'void') else 0
    f, top = 0, 0
    if kind == 'border':
        f, top = ONTOP, 1
    elif 'top' in toks:
        f, top = ONTOP, 3
    elif 'bottom' in toks and group == 0:
        f, top = ONTOP, 2
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    if 'blockmissile' in toks:
        f |= MISSILE
    return group, f, top


def rows_of(path=DEFAULT_TABLE, wire=DEFAULT_WIRE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape, with the wire table applied"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=r['kind'], mode='new',
                             name=r['name'], size='%sx%s' % (r['w'], r['h']), otb_group=int(r['otb_group']),
                             otb_flags=int(r['otb_flags']), top_order=int(r['top_order']), speed=int(r['speed']),
                             light_level=int(r['light_level']), light_color=int(r['light_color']), phases=int(r['phases']),
                             flags=r['flags'], extra='family=%s|piece=%s' % (r['family'], r['piece']),
                             ex=dict(family=r['family'], piece=r['piece'])))
    assert len(rows) == last - first + 1, 'the library waterfalls table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['kind'] in KINDS, '%s: unknown kind %s' % (r['key'], r['kind'])
        assert 1 <= r['phases'] <= 32, '%s: 1 to 32 phases' % r['key']
        assert (r['otb_group'], r['otb_flags'], r['top_order']) == otb_rule(r['kind'], r['flags']), (
            '%s: otb group / flags / top order of a %s piece' % (r['key'], r['kind']))
        assert (r['speed'] > 0) == (r['kind'] in ('ground', 'void')), '%s: a ground speed on a ground only' % r['key']
        assert r['name'].startswith(ROLES), '%s: the name must start with its role' % r['key']
    assert len({r['key'] for r in rows}) == len(rows) and len({r['name'] for r in rows}) == len(rows), 'duplicate keys or names'
    table = read_wire(wire)
    animated = {r['server_id'] for r in rows if r['phases'] > 1}
    listed = {sid for sid, (cid, anim, grp) in table.items() if anim == 1 and grp is None}
    assert listed == animated, 'item_wire_waterfalls.csv must list exactly the animated rows (%d listed, %d animated)' % (
        len(listed), len(animated))
    adjust_rows(rows, table)
    for r in rows:
        assert bool(r['otb_flags'] & ANIM) == (r['phases'] > 1), '%s: FLAG_ANIMATION exactly when animated' % r['key']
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
            raise SystemExit('items.xml: library waterfalls start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the library waterfalls block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: library waterfalls block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: library waterfalls block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: library waterfalls block added (%d items)' % len(rows)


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_WATERFALLS, 'librarywaterfalls')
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
