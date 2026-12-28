#!/usr/bin/env python3
"""Install the Scroll of Identify and the store's Infinite Scroll of Identify into a base server (O1176; README
"Unidentified items (O1176)").

usage: python3 -I install_identify.py DATA_DIR [--dry-run]

Everything is read from server/data/lib/chaos_identify_config.lua (`items`: id, sourceId, weight, article, name, plural,
description), the file the Lua side uses too.

1. data/items/items.otb: per item a copy of the node `sourceId` (its look and its flags; stackable as the source is, because
   the client reads a count by the look) with the new server id. A node already there with the same bytes is left alone, one
   with other bytes is replaced, an id that belongs to another look stops the script (nothing is written). A source that is
   missing (the infinite scroll's comes with the item icons of client pair 108) skips that item with a warning; the Lua side
   offers no item without its node.
2. data/items/items.xml: the entries between two marker comments before </items>.

Idempotent: a second run changes nothing.
"""
import os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from install_gems import (scan, escape, attr, xml_escape, START, END, A_SERVERID, FLAG_PICKUPABLE, FLAG_MOVEABLE,  # noqa: E402
                          FLAG_USEABLE)

CONFIG = os.path.join(os.path.dirname(HERE), 'data', 'lib', 'chaos_identify_config.lua')
XML_BEGIN = '\t<!-- Chaos identify scrolls (server/tools/install_identify.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos identify scrolls -->\n'


def read_config(path=CONFIG):
    items = []
    for body in re.findall(r'(?m)^\t\t\w+ = \{(id = .*)\},?$', open(path, encoding='utf-8').read()):
        row = {k: int(v) for k, v in re.findall(r'\b(\w+) = (\d+)', body)}
        row.update(re.findall(r'\b(\w+) = "([^"]*)"', body))
        items.append(row)
    assert len(items) == 2 and all({'id', 'sourceId', 'weight', 'article', 'name', 'plural', 'description'} <= set(r)
                                   for r in items), 'chaos_identify_config.lua: items incomplete'
    return items


def node(source, sid):
    # FLAG_USEABLE is "use with": the engine refuses a plain use of such an item. The client asks for a target only when its
    # own look says so (multiuse), and neither scroll look does, so the flag would leave the scroll dead (O1204)
    flags = (source[5] | FLAG_PICKUPABLE | FLAG_MOVEABLE) & ~FLAG_USEABLE
    body = struct.pack('<I', flags)
    for k, v in source[6]:
        body += attr(k, struct.pack('<H', sid) if k == A_SERVERID else v)
    return bytes([START]) + escape(bytes([source[4]])) + escape(body) + bytes([END])


def patch_otb(data, items):
    """(new bytes, notes, the items whose node is there)"""
    notes, done = [], []
    for it in items:
        kids, root_end = scan(data)
        by = {k[2]: k for k in kids}
        source, old = by.get(it['sourceId']), by.get(it['id'])
        if source is None:
            notes.append('WARNING: items.otb has no item %d, the look of %s: not installed' % (it['sourceId'], it['name']))
            continue
        want = node(source, it['id'])
        if old is None:
            data = data[:root_end] + want + data[root_end:]
            notes.append('items.otb: %s added (server id %d)' % (it['name'], it['id']))
        elif old[3] != source[3]:
            raise SystemExit('items.otb: server id %d already belongs to client id %s; nothing written' % (it['id'], old[3]))
        elif data[old[0]:old[1]] != want:
            data = data[:old[0]] + want + data[old[1]:]
            notes.append('items.otb: %s updated' % it['name'])
        else:
            notes.append('items.otb: %s present' % it['name'])
        done.append(it)
    sids = [k[2] for k in scan(data)[0]]
    assert len(sids) == len(set(sids)), 'duplicate server ids in items.otb'
    return data, notes, done


def patch_xml(text, items):
    block = ''.join('\t<item id="%d" article="%s" name="%s" plural="%s">\n\t\t<attribute key="description" value="%s" />\n'
                    '\t\t<attribute key="weight" value="%d" />\n\t</item>\n'
                    % (i['id'], i['article'], xml_escape(i['name']), xml_escape(i['plural']), xml_escape(i['description']),
                       i['weight']) for i in items)
    block = XML_BEGIN + block + XML_END if items else ''
    s, e = text.find(XML_BEGIN), text.find(XML_END)
    if s >= 0 and e < s:
        raise SystemExit('items.xml: start marker without end marker')
    outside = text[:s] + text[e + len(XML_END):] if s >= 0 else text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for i in items:
        if re.search(r'<item\s+id="%d"' % i['id'], outside) or any(a <= i['id'] <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry; nothing written' % i['id'])
    if s >= 0:
        return text[:s] + block + text[e + len(XML_END):]
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:]


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    otb, xml = (os.path.join(args[0], 'items', n) for n in ('items.otb', 'items.xml'))
    for path in (otb, xml):
        if not os.path.exists(path):
            print('not found:', path)
            return 1
    raw = open(otb, 'rb').read()
    new, notes, done = patch_otb(raw, read_config())
    text = open(xml, encoding='utf-8', errors='surrogateescape', newline='').read()
    new_text = patch_xml(text, done)
    print('\n'.join(notes))
    print('items.xml: %s' % ('up to date' if new_text == text else 'entries written'))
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
