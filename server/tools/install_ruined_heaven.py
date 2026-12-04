#!/usr/bin/env python3
"""Install the 115 ruined heaven pieces of our own (O857; client pair 97) into a base server: items.otb and items.xml, so the area
generator's Sky continent and the map editor can hold them.

usage: python3 -I install_ruined_heaven.py DATA_DIR [--dry-run] [--table CSV]

The rows come from the table of client/tools/sprites/gen_ruined_heaven.py (default
client/tools/sprites/art_import/ruined_heaven.csv; the art is drawn by that script, nothing else is read): client ids 45264..45378,
appended to pair 97 after the 45,263 items of pair 96, server id = client id + 4000 (49264..49378, the decor flames rule). The kinds:
  ground   items.otb group 1 (GROUND), speed 100: the five sky grounds in three variants each, the marble in six (O858: d, e, f
           appended at the end of the table) (cracked marble, rotting gilded floor,
           blood-soaked marble, grey sickly cloud, ash-strewn marble)
  void     a ground that blocks (group 1, SOLID): the dusky open sky under the broken edge of the continent, two variants
  border   ONTOP, top order 1, block nothing: the 12 border pieces of each family in the planner's order and the 8 void edge faces
  decor    flat on the floor, block nothing (feathers, bloody feathers, gold rubble, blood, glass, chains, the broken halo)
  stump    SOLID | ONTOP, top order 2: pillars, the headless angel, the banner, the burnt altar, the reliquary, the walls and
           (O858) the fallen giant angel, the collapsed archway, the burnt throne, the broken spears, the shattered bell
The halo and the altar flicker in four phases (FLAG_ANIMATION) and carry a faint light (level 2). items.xml gives each an article
and a name ("ruined heaven cracked sky marble a", ...) and nothing else: decor, not loot; names start with "ruined heaven ".

Same node rules as install_cliff_art.py: a node already there with the same bytes is left alone, one of the same group and flags is
replaced, anything else with that server id stops the script; items.otb.bak keeps the original the first time; the written file is
parsed again and every node checked. items.xml: a block between two marker comments before </items>, rewritten when the table
changed; an id with an entry outside the block stops it.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 97 client (client_pair.PAIR_RUINED_HEAVEN). While
config.lua's chaosClientPair is lower than 97 or missing the step prints a warning and writes nothing; from 97 on it installs.
Nothing on the server places these items by itself: the area generator lays them when a plan asks for the sky families
(areagen_config.lua `sky`, pair 97). Idempotent.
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
from item_wire_table import adjust_rows  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'ruined_heaven.csv')
XML_BEGIN = '\t<!-- Chaos ruined heaven pieces of pair 97 (server/tools/install_ruined_heaven.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos ruined heaven pieces of pair 97 -->\n'
FIRST_CLIENT, LAST_CLIENT = 45264, 45378
SERVER_OFFSET = 4000
SOLID, ONTOP, ANIM = 1, 1 << 13, 1 << 24
# kind: (otb group, otb flags without the animation flag, top order, speed)
KINDS = {'ground': (1, 0, 0, 100), 'void': (1, SOLID, 0, 100), 'border': (0, ONTOP, 1, 0), 'decor': (0, 0, 0, 0),
         'stump': (0, SOLID | ONTOP, 2, 0)}


def rows_of(path=DEFAULT_TABLE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=r['kind'], mode='new',
                             name=r['name'], size='%sx%s' % (r['w'], r['h']), otb_group=int(r['otb_group']),
                             otb_flags=int(r['otb_flags']), top_order=int(r['top_order']), speed=int(r['speed']),
                             light_level=int(r['light_level']), light_color=int(r['light_color']), phases=int(r['phases']),
                             extra='family=ruinedheaven|group=%s|piece=%s' % (r['group'], r['piece']),
                             ex=dict(family='ruinedheaven', group=r['group'], piece=r['piece'])))
    assert len(rows) == last - first + 1, 'the ruined heaven table holds %d rows, want %d' % (len(rows), last - first + 1)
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
        assert r['name'].startswith('ruined heaven '), '%s: the name must start with "ruined heaven "' % r['key']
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
            raise SystemExit('items.xml: ruined heaven start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for r in rows:
        sid = r['server_id']
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the ruined heaven block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: ruined heaven block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: ruined heaven block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: ruined heaven block added (%d items)' % len(rows)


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_RUINED_HEAVEN, 'ruinedheaven')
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
