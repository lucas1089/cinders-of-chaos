#!/usr/bin/env python3
"""Install the items put together in the Forge (O1075) into a base server: items.otb and items.xml.

usage: python3 -I install_forge_objects.py DATA_DIR [--dry-run] [--table CSV]

The rows are server/data/items/forge_objects.csv, written by client/tools/sprites/forge_objects.py from the objects of the Forge (its KINDS
give each kind its items.otb group, flags and top order; an animated item carries FLAG_ANIMATION). Server id = client id + 4000.

Every row waits for its own pair (column `pair`): below it, or with no config.lua chaosClientPair, the row is left out with a warning
(server/README.md "Client pair guard"). Same node rules as install_cliff_art.py: a node with the same bytes is left alone, one of the same
group and flags is replaced, any other node with that server id stops the script; items.otb.bak keeps the original the first time; the
written file is parsed again. items.xml: a block between two marker comments before </items>, rewritten when the table changed; an id with
an entry outside the block stops it. An empty table writes nothing. Idempotent.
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

DEFAULT_TABLE = os.path.join(os.path.dirname(HERE), 'data', 'items', 'forge_objects.csv')
XML_BEGIN = '\t<!-- Chaos objects of the Forge (server/tools/install_forge_objects.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos objects of the Forge -->\n'
SERVER_OFFSET = 4000


def rows_of(path=DEFAULT_TABLE):
    out = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            q = {k: int(r[k]) for k in ('server_id', 'client_id', 'pair', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color', 'weight')}
            q.update(key=r['key'], name=r['name'], kind=r['kind'], mode='new')
            assert q['server_id'] == q['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
            out.append(q)
    assert len({r['server_id'] for r in out}) == len(out) and len({r['key'] for r in out}) == len(out), 'an id or a key is there twice'
    return out


def xml_item(r):
    head = '\t<item id="%d" article="%s" name="%s"' % (r['server_id'], 'an' if r['name'][0].lower() in 'aeiou' else 'a', xml_escape(r['name']))
    return head + ('>\n\t\t<attribute key="weight" value="%d" />\n\t</item>\n' % r['weight'] if r['weight'] else ' />\n')


def patch_xml(text, rows):
    block = XML_BEGIN + ''.join(xml_item(r) for r in rows) + XML_END if rows else ''
    s = text.find(XML_BEGIN)
    e = text.find(XML_END, s) + len(XML_END) if s >= 0 else -1
    if s >= 0 and e < len(XML_END):
        raise SystemExit('items.xml: the Forge objects start marker has no end marker')
    outside = text[:s] + text[e:] if s >= 0 else text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        if r['server_id'] in taken or any(a <= r['server_id'] <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the Forge objects block; nothing written' % r['server_id'])
    if s >= 0:
        return text[:s] + block + text[e:]
    if not rows:
        return text
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:]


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
    data_dir, rows = args[0], []
    every = rows_of(table)
    for pair in sorted({r['pair'] for r in every}):
        ok, why = client_pair.allows(data_dir, pair, 'forgeobjects')
        print(why)
        if ok:
            rows += [r for r in every if r['pair'] == pair]
    if not rows:
        print('forge objects: nothing to install (%d in the table)' % len(every))
        return 0
    otb, xml = (os.path.join(data_dir, 'items', n) for n in ('items.otb', 'items.xml'))
    if not os.path.exists(otb) or not os.path.exists(xml):
        print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
        return 1
    with open(otb, 'rb') as f:
        raw = f.read()
    new, c = patch_otb(raw, rows)
    n = verify_otb(new, rows)
    print('items.otb: %d nodes added, %d updated; verified (%d item nodes)' % (c['new'], c['updated'], n))
    with open(xml, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    new_text = patch_xml(text, rows)
    print('items.xml: %s (%d items)' % ('up to date' if new_text == text else 'block written', len(rows)))
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            with open(otb + '.bak', 'wb') as f:
                f.write(raw)
        with open(otb, 'wb') as f:
            f.write(new)
    if new_text != text:
        with open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new_text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
