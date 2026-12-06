#!/usr/bin/env python3
"""The 502 art_items pieces that pair 51 retired, put back (O879, owner 2026-12-06 "Restaura os 502 pra deixar o editor
funcionando"): client ids 33100-33648, the grounds, border pieces, shores, water, docks, trees and stumps of the map
editor brushes and the area generator's water. Pair 51 blanked them (`prune_pair.py prune`, reason "unused art_items
art"); their rows moved from pair51_removed.csv to pair51_keep.csv, so no later prune drops them again.

    python3 -I restore_art_items.py sums --archive-dat A.dat --archive-spr A.spr [--write]
    python3 -I restore_art_items.py build DAT SPR OUT_DIR --archive-dat A.dat --archive-spr A.spr
    python3 -I restore_art_items.py check DAT SPR

The archive is the pair 51 removed-things pair (backup/removed-pair51.tar.xz on windows-assets: Tibia.dat, Tibia.spr of
the original ids). `build` runs `prune_pair.py restore` with the 502 ids (sprites appended, entries back at their ids)
and checks the output. `check` holds a pair against art_restore.sums (one line per id: client id and the sha256 of the
entry's frame geometry and sprite records, byte for byte as in the archive): every id draws and matches; a pair where
all 502 are still blank is pending while client_pair.PAIR_ASSETS < PAIR_ART_RESTORE. No picture is committed.
"""
import argparse
import csv
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
import check_pair as cp  # noqa: E402
import prune_pair as pp  # noqa: E402

KEEP = os.path.join(HERE, 'pair51_keep.csv')
SUMS = os.path.join(HERE, 'art_restore.sums')
TAG = 'O879'
PAIR = 102                       # client_pair.PAIR_ART_RESTORE


def restore_ids(keep=KEEP):
    """the client ids of the O879 rows of the keep file"""
    with open(keep, newline='', encoding='utf-8') as f:
        return sorted(int(r['id']) for r in csv.DictReader(f) if r['kind'] == 'item' and TAG in r['reason'])


def digest(t, spr):
    """sha256 of an item's frame groups (geometry) and the records its sprite ids point at, in slot order"""
    h = hashlib.sha256()
    for g in t.groups:
        h.update(struct.pack('<8B', g.w, g.h, g.exact or 0, g.layers, g.px, g.py, g.pz, g.phases))
        for s in g.sprites:
            rec = spr.record(s) if 0 < s <= spr.count else None
            h.update(struct.pack('<I', len(rec) if rec else 0))
            if rec:
                h.update(rec)
    return h.hexdigest()


def pair_digests(dat, spr_path, ids):
    """{id: digest or None for a blank item}"""
    _, _, things, _ = cp.parse_dat(open(dat, 'rb').read())
    items = things['item']
    spr = pp.Spr(spr_path)
    try:
        out = {}
        for i in ids:
            k = i - cp.FIRST['item']
            if not 0 <= k < len(items):
                raise pp.PruneError(f'the pair does not hold item {i}')
            out[i] = None if pp.is_blank(items[k]) else digest(items[k], spr)
        return out
    finally:
        spr.close()


def read_sums(path=SUMS):
    out = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.strip() and not line.startswith('#'):
                a, b = line.split()
                out[int(a)] = b
    return out


def sums_text(d):
    return ('# O879 restored art_items pieces: client id, sha256 of frame geometry and sprite records (restore_art_items.py)\n' +
            ''.join(f'{i} {d[i]}\n' for i in sorted(d)))


def cmd_sums(adat, aspr, write=False, ids=None, path=SUMS, log=print):
    ids = ids or restore_ids()
    d = pair_digests(adat, aspr, ids)
    empty = [i for i, v in d.items() if v is None]
    if empty:
        raise pp.PruneError(f'the archive holds {len(empty)} of the ids blank: {empty[:10]}')
    text = sums_text(d)
    have = open(path, encoding='utf-8').read() if os.path.isfile(path) else None
    if write:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        log(f'sums: {len(d)} ids written to {os.path.relpath(path, REPO)}')
        return 0
    if have != text:
        log(f'sums: {os.path.relpath(path, REPO)} is not the archive\'s (run with --write)')
        return 1
    log(f'sums: {len(d)} ids match the archive')
    return 0


def check(dat, spr, ids=None, sums=None, pending_ok=None):
    """(problems, pending): every id draws and matches its sum; all blank is pending while pending_ok
    (default: client_pair.PAIR_ASSETS < PAIR)"""
    ids = ids or restore_ids()
    want = read_sums() if sums is None else sums
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    d = pair_digests(dat, spr, ids)
    blank = [i for i in ids if d[i] is None]
    if len(blank) == len(ids):
        if pending_ok:
            return [], blank
        return [f'all {len(ids)} restored art items are blank in the pair (pair 102 not built on it)'], []
    bad = [f'item {i} is blank' for i in blank]
    bad += [f'item {i} differs from art_restore.sums' for i in ids if d[i] is not None and d[i] != want.get(i)]
    return bad, []


def build(dat, spr, out_dir, adat, aspr, ids=None, sums=None, log=print):
    ids = ids or restore_ids()
    pp.restore(dat, spr, adat, aspr, {('item', i) for i in ids}, out_dir, log=log)
    od, os_ = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    bad, _ = check(od, os_, ids, sums, pending_ok=False)
    if bad:
        raise pp.PruneError('check on the output: ' + '; '.join(bad[:10]))
    log(f'build: {len(ids)} items restored and checked; dat md5 {pp.md5_of(od)}, spr md5 {pp.md5_of(os_)}')
    return od, os_


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('sums')
    p.add_argument('--archive-dat', required=True)
    p.add_argument('--archive-spr', required=True)
    p.add_argument('--write', action='store_true')
    p = sub.add_parser('build')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('out_dir')
    p.add_argument('--archive-dat', required=True)
    p.add_argument('--archive-spr', required=True)
    p = sub.add_parser('check')
    p.add_argument('dat')
    p.add_argument('spr')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'sums':
            return cmd_sums(a.archive_dat, a.archive_spr, a.write)
        if a.cmd == 'build':
            build(a.dat, a.spr, a.out_dir, a.archive_dat, a.archive_spr)
            return 0
        bad, pend = check(a.dat, a.spr)
        for b in bad[:40]:
            print('FAIL', b)
        if pend:
            print(f'restored art items: all {len(pend)} blank: pending (client_pair.PAIR_ASSETS < {PAIR})')
        print(f'restored art items: {len(restore_ids())} ids, {len(bad)} problems')
        return 1 if bad else 0
    except (pp.PruneError, cp.DatError) as e:
        print(f'restore_art_items: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
