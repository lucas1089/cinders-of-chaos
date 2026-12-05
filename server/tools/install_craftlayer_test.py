#!/usr/bin/env python3
"""python3 -I server/tools/install_craftlayer_test.py : install_craftlayer.py (O870) on a synthetic items.otb and
items.xml (the config read from the real chaos_craftlayer_config.lua): the ids, the stock stackable flag kept, runes
useable, idempotence, a changed config rewrites, a clash stops, a missing source skips with a warning, the items.xml
block, the dry run."""
import io, os, shutil, struct, sys, tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_craftlayer as T  # noqa: E402
from install_gems import scan, escape, attr, START, END, A_SERVERID, A_CLIENTID, FLAG_STACKABLE, FLAG_USEABLE  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def item_node(sid, cid, flags=0, group=0, extra=b''):
    body = struct.pack('<I', flags) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', cid)) + extra
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def otb(nodes):
    root = bytes([START, 0]) + escape(struct.pack('<I', 0))
    return b'\x00\x00\x00\x00' + root + b''.join(nodes) + bytes([END])


items = T.read_config()
ess = [t for t in items if t['kind'] == 'essence']
runes = [t for t in items if t['kind'] == 'rune']
check(len(ess) == 24, 'six families in four tiers: %d' % len(ess))
check(len(runes) == 8, 'eight runes: %d' % len(runes))
check([t['id'] for t in ess] == list(range(60001, 60025)), 'essence ids 60001..60024')
check([t['id'] for t in runes] == list(range(60031, 60039)), 'rune ids 60031..60038')
check(ess[1]['name'] == 'Lucid Essence of Flame' and ess[1]['plural'] == 'Lucid Essences of Flame', 'essence names')
check(runes[0]['name'] == 'Rune of Vigor' and runes[0]['plural'] == 'Runes of Vigor', 'rune names')
check('Maximum Health +60' in runes[0]['description'], 'rune description names its effect: ' + runes[0]['description'])
check('Rare' in ess[-1]['description'] and 'Magic' in ess[0]['description'], 'the essence rarity in the text')

# stock nodes: stackable gems (one not stackable), rune stones not stackable; an extra attribute kept
sources = sorted({t['sourceId'] for t in items})
extra = attr(0x14, struct.pack('<H', 7))
STACK = {7759, 7760, 7761, 7762}
base = otb([item_node(s, s - 100, FLAG_STACKABLE if s in STACK else 0, 0, extra) for s in sources])

new, notes, wanted, skipped = T.patch_otb(base, items)
check(not skipped, 'nothing skipped')
check(T.verify_otb(new, items, wanted) == len(sources) + len(items), 'verified: every node added')
kids, _ = scan(new)
by = {k[2]: k for k in kids}
for t in items:
    k = by.get(t['id'])
    check(k is not None and k[3] == t['sourceId'] - 100, '%s copies the stock client id' % t['name'])
    check(k is not None and bool(k[5] & FLAG_STACKABLE) == (t['sourceId'] in STACK), '%s keeps the stock stackable flag' % t['name'])
    if t['kind'] == 'rune':
        check(k is not None and k[5] & FLAG_USEABLE, '%s is useable' % t['name'])
    check(extra in new[k[0]:k[1]] if k else False, '%s keeps the extra attribute' % t['name'])

again, notes2, _, _ = T.patch_otb(new, items)
check(again == new, 'a second run changes nothing')
check(all('present' in n for n in notes2), 'a second run reports every node present')

# a changed config replaces the node
changed = [dict(t) for t in items]
changed[0]['sourceId'] = sources[-1]
try:
    T.patch_otb(new, changed)
    check(False, 'a node of another client id must stop the script')
except SystemExit as e:
    check('already belongs' in str(e), 'clash text: %s' % e)

# a missing source skips that item with a warning
thin = otb([item_node(s, s - 100, FLAG_STACKABLE if s in STACK else 0) for s in sources if s != 2156])
out, notes3, wanted3, skipped3 = T.patch_otb(thin, items)
check(len(skipped3) == 4, 'the vigor family (source 2156) skipped: %r' % skipped3)
check(any(n.startswith('WARNING') for n in notes3), 'a warning')
check(T.verify_otb(out, items, wanted3) == len(sources) - 1 + len(items) - 4, 'the rest verified')

# items.xml
XML = '<?xml version="1.0"?>\n<items>\n\t<item id="2160" name="crystal coin" />\n</items>\n'
x1, n1 = T.patch_xml(XML, items)
check('crafting layer block added' in n1, n1)
check(x1.count('<item id="600') == len(items), 'every item has an entry')
check('name="Searing Essence of Fury"' in x1 and 'name="Rune of Wrath"' in x1, 'names in the block')
x2, n2 = T.patch_xml(x1, items)
check(x2 == x1 and 'up to date' in n2, 'idempotent')
x3, n3 = T.patch_xml(x1, items[:-1])
check('rewritten' in n3 and 'Rune of Wrath' not in x3, 'a changed list rewrites the block')
try:
    T.patch_xml(XML.replace('</items>', '\t<item id="60031" name="x" />\n</items>'), items)
    check(False, 'an id outside the block must stop the script')
except SystemExit as e:
    check('outside' in str(e), 'outside text: %s' % e)
try:
    T.patch_xml(XML.replace('</items>', '\t<item fromid="60000" toid="60010" name="x" />\n</items>'), items)
    check(False, 'a range outside the block must stop the script')
except SystemExit:
    pass

# the whole run on a data folder, dry run first
tmp = tempfile.mkdtemp(prefix='craftlayer_test_')
try:
    os.makedirs(os.path.join(tmp, 'items'))
    open(os.path.join(tmp, 'items', 'items.otb'), 'wb').write(base)
    open(os.path.join(tmp, 'items', 'items.xml'), 'w').write(XML)
    with redirect_stdout(io.StringIO()):
        check(T.run(tmp, dry=True) == 0, 'dry run')
    check(open(os.path.join(tmp, 'items', 'items.otb'), 'rb').read() == base, 'dry run writes nothing')
    with redirect_stdout(io.StringIO()):
        check(T.run(tmp) == 0, 'run')
    check(open(os.path.join(tmp, 'items', 'items.otb'), 'rb').read() == new, 'the run writes the patched otb')
    check(os.path.exists(os.path.join(tmp, 'items', 'items.otb.bak')), 'a backup')
    check(open(os.path.join(tmp, 'items', 'items.xml')).read() == x1, 'the run writes the xml block')
    with redirect_stdout(io.StringIO()):
        T.run(tmp)
    check(open(os.path.join(tmp, 'items', 'items.otb'), 'rb').read() == new, 'a second run keeps the bytes')
finally:
    shutil.rmtree(tmp)

print('install_craftlayer_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
