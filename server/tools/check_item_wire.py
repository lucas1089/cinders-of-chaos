#!/usr/bin/env python3
"""Check that the server and the client agree on how many bytes every item takes in a game packet.

usage: python3 -I server/tools/check_item_wire.py ITEMS_OTB TIBIA_DAT [--examples N] [--write-table [CSV]]
       python3 -I server/tools/check_item_wire.py --table-check TIBIA_DAT [CSV] [--manifests DIR]

The server writes an item as client id, mark, then a count byte when its items.otb node is stackable (else a fluid
byte for a splash or fluid container), then a phase byte when the node has FLAG_ANIMATION
(protocolgame.cpp / networkmessage.cpp addItem). Our client (10.98, GameThingMarks, GameItemAnimationPhase) reads a
count byte when the dat thing is stackable or a quiver (market category 25; since base patch 0174 no hard-coded quiver
ids), else a fluid byte for fluid / splash, then a phase byte when the thing has more than one phase
(protocolgameparse.cpp getItem).
When the two differ for one item, every packet holding it (a container, a tile, an inventory slot) is cut short or
runs over for the client: "ProtocolGame parse message exception ... InputMessage eof reached" (2026-10-16: the gems'
own animated looks 33905.. on nodes without FLAG_ANIMATION, seen opening a Loot Bag that held gems; fixed in
install_gems.py). Run it on the installed server's items.otb and the client pair after any install or import.
Exit 1 when a node disagrees. Pure Python; the dat is read with client/tools/sprites/check_pair.py (the client's rules).

The fix lives in data/items/item_wire.csv (item_wire_table.py; install_all step itemwire, patch_item_wire.py; the item
installers apply it to their manifest rows): per node FLAG_ANIMATION on / off by the dat's phases, group splash / fluid by
the dat's flag. `--write-table` writes it from an installed items.otb and the pair (rows already in the table stay, with
their values worked out again; a node it cannot fix with the table, a stackable or quiver mismatch, is listed and exit 1).
Run it after a new pair, a prune / restore or a new item block, then commit the file. `--table-check` needs only the dat
(CI, live-pair job): every row is a pure function of the dat thing, so a stale row is found without a server.
The idle loop nodes of pair 92 (O787) are in their own table, data/items/item_wire_idle.csv (`--idle CSV`): the
install step `idleloops` applies it only once the client has pair 92, so `--table-check` holds its rows to the dat (a
thing of one phase is pending while client_pair.PAIR_ASSETS is older than PAIR_IDLE_LOOPS), applies it with the main table
to the manifest rows, and `--write-table` leaves its server ids out of item_wire.csv. The runes and Everfull potions
animated in pair 95 (O846) are a second gated table, data/items/item_wire_runes.csv (`--runes CSV`, gate PAIR_RUNE_POTION,
install step `runepotionwire`), held the same way, and the 512 animated item pack icons appended in pair 100 (O866) a
third, data/items/item_wire_packs.csv (`--packs CSV`, gate PAIR_ITEM_PACKS, applied by install_item_packs.py, step
`itempacks`): on an older pair their client things do not exist yet, which is pending, not stale.
The 146 animated art_items pieces that pair 102 puts back (O879: shores, water, ... blank and of one phase in pairs
51-101) are a fourth, override table, data/items/item_wire_restore.csv (`--restore CSV`, gate PAIR_ART_RESTORE, install step
`artrestorewire` after `itemwire`): its server ids stay in item_wire.csv with animation 0 (the blank look of pairs 51-101,
which the art_items installer and `itemwire` write), and the step turns FLAG_ANIMATION on from pair 102 only. Before the
gate the item_wire.csv rows are held to the dat; from the gate the override rows are, and the item_wire.csv rows they
override are not (no rewrite of item_wire.csv at the switch).
The 105 animated library nature pieces of pair 103 (O880) are a fifth, data/items/item_wire_nature.csv (`--nature CSV`, gate
PAIR_LIBRARY_NATURE, applied by install_library_nature.py, step `librarynature`, and kept by step `naturewire`).
The 18 animated sky island kit pieces of pair 104 (O885) are a sixth, data/items/item_wire_skykit.csv (`--skykit CSV`, gate
PAIR_SKY_KIT, applied by install_sky_kit.py, step `skykit`, and kept by step `skykitwire`).
The six lit pieces of the crypt kit of pair 105 (O886) are a seventh, data/items/item_wire_crypt.csv (`--crypt CSV`, gate
PAIR_CRYPT_KIT, applied by install_crypt_kit.py, step `cryptkit`): on an older pair their client things do not exist yet.
The 64 animated library waterfall pieces of pair 116 (O942) are an eighth, data/items/item_wire_waterfalls.csv (`--waterfalls
CSV`, gate PAIR_WATERFALLS, applied by install_library_waterfalls.py, step `librarywaterfalls`, and kept by step `waterfallswire`).
A missing row is not stale, so `--table-check` also checks the `new` rows of our item manifests (data/items/*.csv with
client_id, server_id, otb_group, otb_flags, mode and extra: what install_temple_art.py, install_decor_flames.py and the
other item installers write) with the table applied, as the installers apply it (V43, 2026-11-27: the temple torch
44544 / 48544 has 12 phases since pair 74 and its node no FLAG_ANIMATION; one torch on screen cut the map packet short
and the client drew the rest of the screen black). A manifest client id the dat lacks is counted, not failed.
"""
import argparse
import csv
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites'))

from item_wire_table import FLAG_ANIMATION, GROUP_SPLASH, GROUP_FLUID, TABLE, adjust_rows, read_table, table_text  # noqa: E402

MANIFEST_DIR = os.path.join(os.path.dirname(HERE), 'data', 'items')
IDLE_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_idle.csv')   # the nodes of the idle loops (O787), gated by PAIR_IDLE_LOOPS
RUNE_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_runes.csv')  # the runes and Everfull potions of pair 95 (O846), PAIR_RUNE_POTION
PACK_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_packs.csv')  # the animated item pack icons of pair 100 (O866), PAIR_ITEM_PACKS
RESTORE_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_restore.csv')  # the art_items pieces put back in pair 102 (O879), override
NATURE_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_nature.csv')  # the animated library nature pieces of pair 103 (O880)
SKYKIT_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_skykit.csv')  # the animated sky island kit pieces of pair 104 (O885)
CRYPT_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_crypt.csv')  # the lit crypt kit pieces of pair 105 (O886), PAIR_CRYPT_KIT
WATERFALLS_TABLE = os.path.join(MANIFEST_DIR, 'item_wire_waterfalls.csv')  # the library waterfalls of pair 116 (O942), PAIR_WATERFALLS
MANIFEST_COLUMNS = ('client_id', 'server_id', 'otb_group', 'otb_flags', 'mode', 'extra')

FLAG_STACKABLE = 1 << 7
QUIVER_CATEGORY = 25   # the client's ItemQuiversMarketCategory


def server_bytes(group, flags):
    """(count or fluid byte, phase byte) the server sends after the mark"""
    sub = 1 if (flags & FLAG_STACKABLE or group in (GROUP_SPLASH, GROUP_FLUID)) else 0
    return sub, 1 if flags & FLAG_ANIMATION else 0


def client_bytes(cid, stackable, fluid, splash, market_category, phases):
    """(count or fluid byte, phase byte) the client reads after the mark"""
    quiver = market_category == QUIVER_CATEGORY
    sub = 1 if (stackable or quiver or fluid or splash) else 0
    return sub, 1 if phases > 1 else 0


def compare(nodes, things):
    """nodes: [(server id, client id, group, flags)]; things: {client id: (stackable, fluid, splash, market category,
    phases)}. Returns [(server id, client id, what)] for every node whose bytes differ or whose look is missing."""
    bad = []
    for sid, cid, group, flags in nodes:
        if not sid or not cid:
            continue
        t = things.get(cid)
        if t is None:
            bad.append((sid, cid, 'no client thing'))
            continue
        s = server_bytes(group, flags)
        c = client_bytes(cid, *t)
        if s != c:
            parts = []
            if s[0] != c[0]:
                parts.append('count/fluid byte: server %d, client %d' % (s[0], c[0]))
            if s[1] != c[1]:
                parts.append('phase byte: server %d, client %d (FLAG_ANIMATION %s, %d phases)'
                             % (s[1], c[1], 'set' if s[1] else 'missing', t[4]))
            bad.append((sid, cid, '; '.join(parts)))
    return bad


def wanted(things_row):
    """(animation 0/1, group or None) the table wants for a dat thing (stackable, fluid, splash, market category, phases)"""
    _stack, fluid, splash, _market, phases = things_row
    return (1 if phases > 1 else 0), (GROUP_SPLASH if splash else GROUP_FLUID if fluid else None)


def make_table(nodes, things, old):
    """([(server id, client id, animation, group)], [unfixable (server id, client id, what)]): a row for every node that
    disagrees and for every node already in the table (old: item_wire_table.read_table)"""
    rows, stuck = [], []
    for sid, cid, group, flags in nodes:
        if not sid or not cid or cid not in things:
            continue
        anim, grp = wanted(things[cid])
        have_anim = 1 if flags & FLAG_ANIMATION else 0
        listed = sid in old and old[sid][0] == cid
        fixed = (anim, grp if grp is not None else group)
        s = server_bytes(fixed[1], flags & ~FLAG_ANIMATION | (FLAG_ANIMATION if anim else 0))
        c = client_bytes(cid, *things[cid])
        if s != c:
            stuck.append((sid, cid, 'count/fluid byte: server %d, client %d (stackable, quiver or a group the table cannot set)'
                          % (s[0], c[0])))
            continue
        if listed or have_anim != anim or fixed[1] != group:
            rows.append((sid, cid, anim, grp))
    return rows, stuck


def table_check(rows, things, pending=False):
    """problems of table rows (server id, client id, animation, group) against the dat things; pending: a gated table
    (item_wire_idle.csv) on a pair older than its gate, whose one-phase things are not stale yet"""
    bad = []
    for sid, cid, anim, grp in rows:
        t = things.get(cid)
        if t is None:
            if pending:   # a gated table of new items (item_wire_packs.csv) on a pair older than its gate
                continue
            bad.append('server %d / client %d: no client thing' % (sid, cid))
        elif pending and wanted(t) == (0, grp) and anim == 1:
            continue
        elif wanted(t) != (anim, grp):
            bad.append('server %d / client %d: table says animation %s group %s, the dat wants %s' % ((sid, cid, anim, grp) + (wanted(t),)))
    return bad


def manifest_paths(folder=MANIFEST_DIR):
    """the item manifests of the installers: CSV files of `folder` whose header has every MANIFEST_COLUMNS name"""
    out = []
    for path in sorted(glob.glob(os.path.join(folder, '*.csv'))):
        with open(path, newline='') as fh:
            head = next(csv.reader(fh), [])
        if all(c in head for c in MANIFEST_COLUMNS):
            out.append(path)
    return out


def manifest_check(paths, things, table):
    """(problems, rows checked, client ids the dat lacks) of the `new` rows of the manifests at `paths`, with `table`
    (item_wire_table.read_table) applied the way the installers apply it (read_manifest -> adjust_rows)"""
    from install_pack_items import read_manifest
    bad, n, missing = [], 0, 0
    for path in paths:
        rows = read_manifest(path)
        for r in rows:   # read_manifest applied the default table: start again from the manifest's own bytes
            r['otb_group'], r['otb_flags'] = r['otb_group_manifest'], r['otb_flags_manifest']
        adjust_rows(rows, table)
        for r in rows:
            if r['mode'] != 'new' or r['otb_flags'] is None:
                continue
            t = things.get(r['client_id'])
            if t is None:
                missing += 1
                continue
            n += 1
            s = server_bytes(r['otb_group'], r['otb_flags'])
            c = client_bytes(r['client_id'], *t)
            if s != c:
                bad.append('%s: server %d / client %d (%s): server sends %s, the client reads %s (count or fluid byte, phase byte);'
                           ' add the node to item_wire.csv (--write-table on an installed server)'
                           % (os.path.basename(path), r['server_id'], r['client_id'], r.get('key', ''), s, c))
    return bad, n, missing


def load_dat(dat_path):
    from check_pair import parse_dat
    _sig, _counts, things, _end = parse_dat(open(dat_path, 'rb').read())
    out = {}
    for t in things['item']:
        market = t.flag('market')
        phases = t.groups[0].phases if t.groups else 1
        out[t.id] = (t.flag('stackable') is not None, t.flag('fluid') is not None, t.flag('splash') is not None,
                     market[0] if market else None, phases)
    return out


def load(otb_path, dat_path):
    from install_gems import scan
    kids, _ = scan(open(otb_path, 'rb').read())
    nodes = [(k[2], k[3], k[4], k[5]) for k in kids]
    return nodes, load_dat(dat_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('files', nargs='*', help='ITEMS_OTB TIBIA_DAT (with --table-check: TIBIA_DAT [CSV])')
    ap.add_argument('--examples', type=int, default=40)
    ap.add_argument('--write-table', nargs='?', const=TABLE, metavar='CSV')
    ap.add_argument('--table-check', action='store_true')
    ap.add_argument('--manifests', default=MANIFEST_DIR, metavar='DIR', help='with --table-check: the folder of the item manifests')
    ap.add_argument('--idle', default=IDLE_TABLE, metavar='CSV', help='the idle loop table of pair 92 (O787); "" for none')
    ap.add_argument('--runes', default=RUNE_TABLE, metavar='CSV', help='the rune and potion table of pair 95 (O846); "" for none')
    ap.add_argument('--packs', default=PACK_TABLE, metavar='CSV', help='the item pack table of pair 100 (O866); "" for none')
    ap.add_argument('--restore', default=RESTORE_TABLE, metavar='CSV',
                    help='the override table of the art_items pieces of pair 102 (O879); "" for none')
    ap.add_argument('--nature', default=NATURE_TABLE, metavar='CSV', help='the library nature table of pair 103 (O880); "" for none')
    ap.add_argument('--skykit', default=SKYKIT_TABLE, metavar='CSV', help='the sky island kit table of pair 104 (O885); "" for none')
    ap.add_argument('--crypt', default=CRYPT_TABLE, metavar='CSV', help='the crypt kit table of pair 105 (O886); "" for none')
    ap.add_argument('--waterfalls', default=WATERFALLS_TABLE, metavar='CSV',
                    help='the library waterfalls table of pair 116 (O942); "" for none')
    a = ap.parse_args(argv)
    if a.table_check:
        if not 1 <= len(a.files) <= 2:
            ap.error('--table-check needs TIBIA_DAT [CSV]')
        path = a.files[1] if len(a.files) == 2 else TABLE
        table = read_table(path)
        things = load_dat(a.files[0])
        import client_pair
        over = read_table(a.restore) if a.restore else {}
        over_open = bool(over) and client_pair.PAIR_ASSETS >= client_pair.PAIR_ART_RESTORE
        bad = table_check([(s, c, an, g) for s, (c, an, g) in sorted(table.items()) if not (over_open and s in over)], things)
        for line in bad[:a.examples]:
            print(line)
        print('check_item_wire --table-check: %d rows, %d stale%s' % (
            len(table), len(bad), ', %d overridden by %s' % (len(set(table) & set(over)), os.path.basename(a.restore))
            if over_open else ''))
        seen = set(table)
        for gpath, gate, override in ((a.idle, 'PAIR_IDLE_LOOPS', False), (a.runes, 'PAIR_RUNE_POTION', False),
                                      (a.packs, 'PAIR_ITEM_PACKS', False), (a.restore, 'PAIR_ART_RESTORE', True),
                                      (a.nature, 'PAIR_LIBRARY_NATURE', False), (a.skykit, 'PAIR_SKY_KIT', False),
                                      (a.crypt, 'PAIR_CRYPT_KIT', False), (a.waterfalls, 'PAIR_WATERFALLS', False)):
            gated = read_table(gpath) if gpath else {}
            if not gated:
                continue
            pending = client_pair.PAIR_ASSETS < getattr(client_pair, gate)
            twice = sorted(set(gated) & (seen - set(table) if override else seen))
            seen |= set(gated)
            ibad = table_check([(s, c, an, g) for s, (c, an, g) in sorted(gated.items())], things, pending)
            ibad += ['server %d is in two tables' % s for s in twice]
            ibad += ['%s server %d: animation %d (the in-place animations have phases: 1)' % (os.path.basename(gpath), s, an)
                     for s, (_c, an, _g) in sorted(gated.items()) if an != 1]
            for line in ibad[:a.examples]:
                print(line)
            print('check_item_wire --table-check: %d gated rows (%s), %d stale%s' % (
                len(gated), os.path.basename(gpath), len(ibad), ', pending' if pending else ''))
            bad += ibad
            if not pending:   # the manifest rows get the phase byte with the pair that draws the animation
                table = dict(table)
                table.update(gated)
        mbad, n, missing = manifest_check(manifest_paths(a.manifests), things, table)
        for line in mbad[:a.examples]:
            print(line)
        print('check_item_wire --table-check: %d manifest rows, %d disagree, %d client ids not in this pair'
              % (n, len(mbad), missing))
        return 1 if bad or mbad else 0
    if len(a.files) != 2:
        ap.error('needs ITEMS_OTB TIBIA_DAT')
    nodes, things = load(*a.files)
    if a.write_table:
        old = read_table(a.write_table)
        idle = read_table(a.idle) if a.idle else {}
        idle.update(read_table(a.runes) if a.runes else {})
        idle.update(read_table(a.packs) if a.packs else {})
        idle.update(read_table(a.nature) if a.nature else {})
        idle.update(read_table(a.skykit) if a.skykit else {})
        idle.update(read_table(a.crypt) if a.crypt else {})
        idle.update(read_table(a.waterfalls) if a.waterfalls else {})
        nodes = [nd for nd in nodes if nd[0] not in idle]   # the idle loop, rune and potion nodes follow their own gated tables
        rows, stuck = make_table(nodes, things, old)
        for sid, cid, what in stuck[:a.examples]:
            print('server %d / client %d: %s' % (sid, cid, what))
        with open(a.write_table, 'w', newline='') as fh:
            fh.write(table_text(rows))
        print('check_item_wire: wrote %d rows to %s, %d nodes the table cannot fix' % (len(rows), a.write_table, len(stuck)))
        return 1 if stuck else 0
    bad = compare(nodes, things)
    for sid, cid, what in bad[:a.examples]:
        print('server %d / client %d: %s' % (sid, cid, what))
    if len(bad) > a.examples:
        print('... %d more' % (len(bad) - a.examples))
    print('check_item_wire: %d item nodes, %d disagree' % (len(nodes), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
