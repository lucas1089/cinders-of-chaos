#!/usr/bin/env python3
"""Install the 658 Christmas decor items of client pair 93 (O792) into a base server: items.otb and items.xml, so the seasonal city
layer (data/scripts/chaos/xmas_decor.lua) and the map editor can place them.

usage: python3 -I install_xmas_decor.py DATA_DIR [--dry-run] [--table CSV]

The rows come from the table of client/tools/sprites/gen_xmas_decor.py (default client/tools/sprites/art_import/xmas_decor.csv;
the pictures are a purchased pack that is never in git): client ids 44606..45263, appended to pair 93 after the 44,605 items of
pair 92, server id = client id + 4000 (48606..49263, the decor flames rule). Three kinds by the pack's blocking:
  solid         items.otb group 0, SOLID | BLOCK_PATHFIND (the tile the item stands on blocks; not moveable, not pickupable)
  walk_behind   arches: ONTOP, top order 3 (drawn over a creature under it, block nothing)
  wall_overlay  HANGABLE: on a wall's own tile, block nothing
A lit design (four phases) has FLAG_ANIMATION and a light (level 2, the colour of its lamps). items.xml gives each an article and
an English name ("small red present", "fir wreath with red bow") and nothing else: decor, not loot.

Same node rules as install_cliff_art.py: a node already there with the same bytes is left alone, one of the same group and flags is
replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the written file is
parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten when the table
changed; an id with an entry outside the block stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 93 client (client_pair.PAIR_XMAS). While config.lua's
chaosClientPair is lower than 93 or missing the step prints a warning and writes nothing; from 93 on it installs. Idempotent.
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
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'xmas_decor.csv')
XML_BEGIN = '\t<!-- Chaos Christmas decor of pair 93 (server/tools/install_xmas_decor.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos Christmas decor of pair 93 -->\n'
FIRST_CLIENT, LAST_CLIENT = 44606, 45263
SERVER_OFFSET = 4000
SOLID, PATH, ONTOP, HANG, ANIM = 1, 4, 1 << 13, 1 << 16, 1 << 24
KINDS = {'solid': ('xmas_solid', SOLID | PATH, 0), 'walk_behind': ('xmas_arch', ONTOP, 3), 'wall_overlay': ('xmas_wall', HANG, 0)}


def rows_of(path=DEFAULT_TABLE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=r['kind'], mode='new',
                             name=r['name'], size='%sx%s' % (r['w'], r['h']), otb_group=int(r['otb_group']),
                             otb_flags=int(r['otb_flags']), top_order=int(r['top_order']), speed=0,
                             light_level=int(r['light_level']), light_color=int(r['light_color']), blocking=r['blocking'],
                             phases=int(r['phases']), extra='family=xmas|design=%s' % r['design'],
                             ex=dict(family='xmas', design=r['design'])))
    assert len(rows) == last - first + 1, 'the xmas decor table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        kind, flags, top = KINDS[r['blocking']]
        lit = r['phases'] == 4
        assert r['kind'] == kind and r['otb_group'] == 0 and r['top_order'] == top, '%s: kind of a %s piece' % (r['key'], r['blocking'])
        assert r['otb_flags'] == flags | (ANIM if lit else 0), '%s: otb flags of a %s piece' % (r['key'], r['blocking'])
        assert (r['light_level'] > 0) == lit, '%s: a light only on a lit design' % r['key']
        assert r['name'] and r['name'] == r['name'].lower(), '%s: a lower case name' % r['key']
    assert len({r['key'] for r in rows}) == len(rows), 'duplicate keys'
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
            raise SystemExit('items.xml: Christmas decor start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the Christmas decor block; nothing written' % sid)
    # the engine finds a loot item by its name (any case): a decor piece of a stock item's name breaks that loot (O794)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: a stock item already has the name %s (gen_xmas_decor.py STOCK_CLASH); nothing written'
                         % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: Christmas decor block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: Christmas decor block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: Christmas decor block added (%d items)' % len(rows)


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_XMAS, 'xmasdecor')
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
