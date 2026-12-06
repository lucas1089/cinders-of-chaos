#!/usr/bin/env python3
"""Tests of restore_art_items.py (O879) on a small synthetic pair, and of the committed id list and sums.

python3 -I client/tools/sprites/restore_art_items_test.py
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_pair_test as t  # noqa: E402
import prune_pair as pp  # noqa: E402
import prune_pair_test as ppt  # noqa: E402
import restore_art_items as ra  # noqa: E402


def quiet(msg):
    pass


def test_committed(c):
    ids = ra.restore_ids()
    t.expect(len(ids) == 502 and ids[0] == 33100 and ids[-1] == 33648, f'502 ids 33100-33648 (got {len(ids)})')
    sums = ra.read_sums()
    t.expect(sorted(sums) == ids, 'art_restore.sums has one line per id')
    t.expect(all(len(v) == 64 for v in sums.values()), 'sha256 digests')
    with open(os.path.join(ra.REPO, 'server', 'data', 'items', 'art_items.csv'), newline='', encoding='utf-8') as f:
        art = {int(r['client_id']) for r in csv.DictReader(f)}
    t.expect(set(ids) <= art, 'every restored id is an art_items client id')
    removed = pp.read_removed(os.path.join(HERE, 'pair51_removed.csv'))
    t.expect(not any(('item', i) in removed for i in ids), 'no restored id is still in pair51_removed.csv')
    import client_pair
    t.expect(client_pair.PAIR_ART_RESTORE == ra.PAIR, 'client_pair.PAIR_ART_RESTORE is the tool\'s pair')


def test_build_and_check(c):
    dat, spr, out, arch = ppt.pruned_with_archive(c, 'ra')
    grown = ppt.grown_pair(c, out, 'ra_grown')
    adat, aspr = os.path.join(arch, 'Tibia.dat'), os.path.join(arch, 'Tibia.spr')
    sums_path = os.path.join(c.dir, 'ra.sums')
    t.expect(ra.cmd_sums(adat, aspr, write=True, ids=[101], path=sums_path, log=quiet) == 0, 'sums written')
    t.expect(ra.cmd_sums(adat, aspr, ids=[101], path=sums_path, log=quiet) == 0, 'sums match the archive')
    sums = ra.read_sums(sums_path)
    # the original pair draws item 101 with the same records: its digest is the archive's
    t.expect(ra.pair_digests(dat, spr, [101])[101] == sums[101], 'the archive digest is the original pair\'s')
    gd, gs = os.path.join(grown, 'Tibia.dat'), os.path.join(grown, 'Tibia.spr')
    bad, pend = ra.check(gd, gs, [101], sums, pending_ok=True)
    t.expect(bad == [] and pend == [101], 'a pair before the restore is pending')
    bad, pend = ra.check(gd, gs, [101], sums, pending_ok=False)
    t.expect(bad and not pend, 'and a failure once the pair should have them')
    back = os.path.join(c.dir, 'ra_back')
    od, os_ = ra.build(gd, gs, back, adat, aspr, [101], sums, log=quiet)
    bad, pend = ra.check(od, os_, [101], sums, pending_ok=False)
    t.expect(bad == [] and pend == [], f'the built pair passes: {bad}')
    r = t.cp.check(od, os_, auras={2})
    t.expect(r.ok, f'built pair has no errors: {r.text()}')
    bad, _ = ra.check(od, os_, [101], {101: '0' * 64}, pending_ok=False)
    t.expect(bad and 'differs' in bad[0], 'a digest that differs fails')
    # an archive that holds an id blank cannot give sums
    try:
        ra.cmd_sums(adat, aspr, ids=[100], path=sums_path, log=quiet)
        t.expect(False, 'sums refuse a blank archive id')
    except pp.PruneError:
        pass


def main():
    c = t.Case()
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(c)
    if t.FAILS:
        print(f'{len(t.FAILS)} failed')
        return 1
    print('restore_art_items_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
