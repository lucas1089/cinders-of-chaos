#!/usr/bin/env python3
"""python3 -I server/tools/install_craftlayer_test.py : install_craftlayer.py (O870) on a synthetic items.otb and
items.xml (the config read from the real chaos_craftlayer_config.lua): the ids, the stock stackable flag kept, runes
useable, idempotence, a changed config rewrites, a node on a first-version look moves, a clash stops, a missing source
skips with a warning, the items.xml block, the dry run; the sources: their own look each, the colour sets of the tiers,
and no source that another system of the repository already copies or shows (install_craftlayer.source_clashes on the
real server/data and server/tools)."""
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

# the sources and their stock looks (server id -> client id of the stock items.otb, the sprites read in the pair 100
# Tibia.dat / Tibia.spr with client/tools/sprites/datspr.py): full 32 px pictures, a colour per family, a shape per tier
LOOKS = {
    # flame: molten ruby shard, volcanic ruby shard, giant ruby, Infernal Ember Orb
    29513: 26857, 29519: 26863, 27187: 24531, 29601: 26945,
    # frost: frozen / glacial sapphire shard, giant sapphire, Frostheart Orb
    29509: 26853, 29515: 26859, 27185: 24529, 29605: 26949,
    # storm: twilight / eternal amethyst shard, giant amethyst, Eclipsed Essence Orb
    29512: 26856, 29518: 26862, 27290: 24634, 29603: 26947,
    # venom: verdant / primal jade shard, giant emerald, Verdant Core Orb
    29510: 26854, 29516: 26860, 27186: 24530, 29600: 26944,
    # vigor: Crystallised blood, Demon Blood, hexagonal ruby, Mega dragon heart
    27179: 24523, 27713: 25057, 27375: 24719, 27172: 24516,
    # fury: scorched / inferno citrine shard, giant topaz, Radiant Soul Orb
    29508: 26852, 29514: 26858, 27291: 24635, 29602: 26946,
    # runes: Ancient Glyph (vigor), stone of insight (insight), Seraphic Emblem (haste), Dawnforged Charged Stone
    # (cinders), Runic Frozen Crystal (rime), Myst Charged Stone (storms), Deep Stone (dusk), Dawnforged Emblem (wrath)
    29581: 26925, 23754: 21383, 29925: 27269, 29923: 27267, 27712: 25056, 29921: 27265, 26798: 24142, 29926: 27270,
}
sources = sorted({t['sourceId'] for t in items})
check(sources == sorted(LOOKS), 'the sources of the config are the looks of this test: %r' % sorted(set(sources) ^ set(LOOKS)))
check(len(set(LOOKS.values())) == len(LOOKS), 'every item has its own look')
check(not set(LOOKS.values()) & T.OLD_LOOKS, 'no first-version look (tiny gem, spell rune sprite) is used')
for fam in range(6):
    tier_src = [t['sourceId'] for t in ess[fam * 4:fam * 4 + 4]]
    check(len(set(tier_src)) == 4, 'family %d: four tiers, four looks' % (fam + 1))
check(not T.source_clashes(items, [(0, 0, sid, cid, 0, 0, []) for sid, cid in LOOKS.items()]),
      'no source is copied or shown by another system: %r' % T.source_clashes(items, [(0, 0, sid, cid, 0, 0, []) for sid, cid in LOOKS.items()]))
sids, cids = T.foreign_sources()
check(len(sids) > 25 and 7618 in sids, 'the scan finds the other systems\' sources (%d)' % len(sids))
check(len(cids) > 40 and 3030 in cids, 'the scan finds the other systems\' looks (%d)' % len(cids))
taken = sorted(sids)[0]
probe = [dict(items[0], sourceId=taken)]
check(T.source_clashes(probe) and 'already a source' in T.source_clashes(probe)[0], 'a taken source is named')
probe = [dict(items[0], sourceId=1)]
check(T.source_clashes(probe, [(0, 0, 1, 3030, 0, 0, [])]), 'a taken look is named')
# the first version's flame essence (small enchanted ruby, client 676) showed the Flawless ruby's stock look
probe = [dict(items[0], sourceId=7760)]
check(T.source_clashes(probe, [(0, 0, 7760, 676, 0, 0, [])]), 'the first-version gem look is caught')

# stock nodes with their real looks: stackable stones and gems, the stone of insight not stackable; an extra attribute kept
extra = attr(0x14, struct.pack('<H', 7))
STACK = set(LOOKS) - {23754}
base = otb([item_node(s, LOOKS[s], FLAG_STACKABLE if s in STACK else 0, 0, extra) for s in sources])

new, notes, wanted, skipped = T.patch_otb(base, items)
check(not skipped, 'nothing skipped')
check(T.verify_otb(new, items, wanted) == len(sources) + len(items), 'verified: every node added')
kids, _ = scan(new)
by = {k[2]: k for k in kids}
for t in items:
    k = by.get(t['id'])
    check(k is not None and k[3] == LOOKS[t['sourceId']], '%s copies the stock client id' % t['name'])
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

# a node of ours on a first-version look (the small enchanted ruby, client 676) moves to the new look
old = otb([item_node(s, LOOKS[s], FLAG_STACKABLE if s in STACK else 0, 0, extra) for s in sources] + [item_node(60001, 676)])
moved, notes_m, wanted_m, _ = T.patch_otb(old, items)
check(any('moved from the old look 676' in n for n in notes_m), 'the old look moves: %r' % notes_m[:2])
check({k[2]: k for k in scan(moved)[0]}[60001][3] == LOOKS[ess[0]['sourceId']], 'the moved node has the new look')
check(T.verify_otb(moved, items, wanted_m) == len(sources) + len(items), 'the moved file verified')

# a missing source skips that item with a warning
thin = otb([item_node(s, LOOKS[s], FLAG_STACKABLE if s in STACK else 0) for s in sources if s != 27172])
out, notes3, wanted3, skipped3 = T.patch_otb(thin, items)
check(skipped3 == [60020], 'the Searing Essence of Vigor (source 27172) skipped: %r' % skipped3)
check(any(n.startswith('WARNING') for n in notes3), 'a warning')
check(T.verify_otb(out, items, wanted3) == len(sources) - 1 + len(items) - 1, 'the rest verified')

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
