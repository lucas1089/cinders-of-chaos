#!/usr/bin/env python3
"""python3 -I server/tools/install_tree_jewels_test.py : install_tree_jewels.py (O949) on a synthetic items.otb and
items.xml (the config read from the real tree_jewels_config.lua): the 12 ids, the names and stats by grade, the stock look
kept and pickupable, idempotence, a missing stock node skips with a warning, a clash stops, the items.xml block (rewritten
on a change, an entry outside it stops), the dry run."""
import io, os, shutil, struct, sys, tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_tree_jewels as T  # noqa: E402
from install_gems import scan, escape, attr, START, END, A_SERVERID, A_CLIENTID, FLAG_PICKUPABLE, FLAG_MOVEABLE  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def item_node(sid, cid, flags=0, group=0):
    body = struct.pack('<I', flags) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', cid))
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def otb(nodes):
    root = bytes([START, 0]) + escape(struct.pack('<I', 0))
    return b'\x00\x00\x00\x00' + root + b''.join(nodes) + bytes([END])


items = T.read_config()
check(len(items) == 12, 'six kinds in two grades: %d' % len(items))
check([t['id'] for t in items] == list(range(60401, 60413)), 'ids 60401..60412')
check(items[0]['name'] == 'chipped blood jewel' and items[1]['name'] == 'flawless blood jewel', 'names: ' + items[0]['name'])
check(items[1]['plural'] == 'flawless blood jewels', 'plural')
check('+2 vitality' in items[0]['description'] and '+3 vitality' in items[1]['description'], 'the stats in the text')
check('level 100' in items[0]['description'] and 'level 700' in items[1]['description'], 'the drop level in the text')
check(len({t['sourceId'] for t in items}) == 12, 'every jewel its own look')

STOCK = sorted({t['sourceId'] for t in items})
LOOK = {sid: 5000 + i for i, sid in enumerate(STOCK)}


def world(skip=None):
    nodes = [item_node(sid, LOOK[sid], flags=0x1) for sid in STOCK if sid != skip]  # stock flag kept (block solid)
    return otb(nodes)


XML = '<?xml version="1.0"?>\n<items>\n\t<item id="100" name="void" />\n</items>\n'


def run(data, dry=False):
    out = io.StringIO()
    with redirect_stdout(out):
        rc = T.run(data, dry)
    return rc, out.getvalue()


tmp = tempfile.mkdtemp()
try:
    data = os.path.join(tmp, 'data')
    os.makedirs(os.path.join(data, 'items'))
    otb_path = os.path.join(data, 'items', 'items.otb')
    xml_path = os.path.join(data, 'items', 'items.xml')
    open(otb_path, 'wb').write(world())
    open(xml_path, 'w').write(XML)

    rc, out = run(data, dry=True)
    check(rc == 0 and 'dry run' in out, 'dry run')
    check(open(otb_path, 'rb').read() == world(), 'dry run writes nothing')

    rc, out = run(data)
    check(rc == 0, 'run: ' + out)
    kids, _ = scan(open(otb_path, 'rb').read())
    by = {k[2]: k for k in kids}
    for t in items:
        k = by.get(t['id'])
        check(k is not None and k[3] == LOOK[t['sourceId']], '%d keeps the stock look' % t['id'])
        if k:
            check(k[5] & FLAG_PICKUPABLE and k[5] & FLAG_MOVEABLE and k[5] & 0x1, '%d pickupable, stock flags kept' % t['id'])
    xml = open(xml_path).read()
    check(xml.count('<item id="604') == 12 and T.XML_BEGIN in xml, 'items.xml block')
    check(os.path.exists(otb_path + '.bak'), 'the original kept')

    first_otb, first_xml = open(otb_path, 'rb').read(), xml
    rc, out = run(data)
    check(rc == 0 and open(otb_path, 'rb').read() == first_otb and open(xml_path).read() == first_xml, 'idempotent')
    check('block up to date' in out, 'second run: up to date')

    # a changed text rewrites the block
    changed = [dict(t, weight=10) for t in items]
    out = io.StringIO()
    with redirect_stdout(out):
        T.run(data, items=changed)
    check('rewritten' in out.getvalue() and 'value="10"' in open(xml_path).read(), 'a change rewrites the block')

    # an entry outside the block stops the script
    open(xml_path, 'w').write(XML.replace('</items>', '\t<item id="60405" name="other" />\n</items>'))
    try:
        run(data)
        check(False, 'an entry outside the block stops')
    except SystemExit as e:
        check('60405' in str(e), 'the clash names the id')

    # a server id taken by another client id stops; nothing written
    open(xml_path, 'w').write(XML)
    open(otb_path, 'wb').write(otb([item_node(sid, LOOK[sid]) for sid in STOCK] + [item_node(60403, 9999)]))
    before = open(otb_path, 'rb').read()
    try:
        run(data)
        check(False, 'a taken server id stops')
    except SystemExit:
        check(open(otb_path, 'rb').read() == before, 'nothing written on a clash')

    # a missing stock node (install step looticons2 not run) skips its item with a warning
    open(otb_path, 'wb').write(world(skip=51748))
    open(xml_path, 'w').write(XML)
    rc, out = run(data)
    check(rc == 0 and 'WARNING' in out, 'a missing stock node warns')
    xml = open(xml_path).read()
    check('id="60401"' not in xml and 'id="60402"' in xml, 'the skipped items are not in items.xml')
finally:
    shutil.rmtree(tmp)

print('install_tree_jewels_test: %s' % ('OK' if not failed else '%d failures' % failed))
sys.exit(1 if failed else 0)
