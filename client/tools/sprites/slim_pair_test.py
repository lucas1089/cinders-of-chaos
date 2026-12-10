#!/usr/bin/env python3
"""Tests of slim_pair.py on a small synthetic pair (no real pair needed).

python3 -I client/tools/sprites/slim_pair_test.py
"""
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402
import slim_pair as sp  # noqa: E402

LOG = []


def quiet(msg):
    LOG.append(msg)


A = t.record({0: (1, 2, 3, 255), 1: (4, 5, 6, 255)})
B = t.record({10: (9, 9, 9, 255)})
C = t.record({20: (7, 8, 9, 128)})
D = t.record({30: (50, 60, 70, 255), 31: (50, 60, 70, 255)})
EMPTY = b'\xff\x00\xff' + struct.pack('<HHH', 4, 1024, 0)     # one transparent run, no coloured pixel


def parts():
    """sprites: 1 A, 2 B, 3 A (copy of 1), 4 orphan C, 5 empty slot, 6 B (copy of 2), 7 empty record, 8 D, 9 orphan A copy,
    10 C (retired item only)"""
    recs = [A, B, A, C, None, B, EMPTY, D, A, C]
    items = [t.entry(bytes([17]), [t.group([1])]),                                              # 100
             t.entry(bytes([22]) + struct.pack('<HH', 3, 200), [t.group([3, 6], phases=2)]),   # 101 copies
             t.entry(b'', [t.group([10, 8], phases=2)])]                                                   # 102 (retire test)
    outfits = [t.entry(b'', [t.group([2, 7] * 4, layers=2, px=4, gtype=0),
                             t.group([6, 1] * 8, layers=2, px=4, phases=2, gtype=1)], outfit=True)]
    effects = [t.entry(b'', [t.group([8, 5, 3], phases=3)])]
    missiles = [t.entry(b'', [t.group([2] * 9, px=3, py=3)])]
    return recs, items, outfits, effects, missiles


def built(c, retire=None):
    dat, spr = c.pair(*parts())
    out = os.path.join(c.dir, 'out%d' % len(os.listdir(c.dir)))
    sp.build(dat, spr, out, retire, log=quiet)
    return dat, spr, os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')


def retire_csv(c, rows):
    p = os.path.join(c.dir, 'retire%d.csv' % len(os.listdir(c.dir)))
    with open(p, 'w', encoding='utf-8') as f:
        f.write('kind,id,reason\n')
        for k, i in rows:
            f.write(f'{k},{i},test\n')
    return p


def test_plan(c):
    dat, spr = c.pair(*parts())
    a = sp.plan(dat, spr, log=quiet)
    t.expect(a['orphan'][0] == 2, f'two orphan records (4, 9): {a["orphan"]}')
    t.expect(a['duplicate'][0] == 2, f'two duplicate records (3, 6): {a["duplicate"]}')
    t.expect(a['empty'][0] == 1, f'one empty record (7): {a["empty"]}')
    t.expect(a['canon'][3] == 1 and a['canon'][6] == 2 and a['canon'][7] == 0, 'copies point at the lowest id')


def test_build(c):
    dat, spr, nd, ns = built(c)
    t.expect(os.path.getsize(ns) < os.path.getsize(spr), 'the slim spr is smaller')
    t.expect(os.path.getsize(nd) == os.path.getsize(dat), 'the dat keeps its size')
    _, counts, things, _ = cp.parse_dat(open(nd, 'rb').read())
    _, ocounts, _, _ = cp.parse_dat(open(dat, 'rb').read())
    t.expect(counts == ocounts, 'header unchanged')
    t.expect(things['item'][1].groups[0].sprites == (1, 2), 'copies 3 and 6 point at 1 and 2')
    t.expect(things['outfit'][0].groups[0].sprites[:2] == (2, 0), 'the empty record becomes slot 0')
    s = sp.pp.Spr(ns)
    t.expect(s.count == 10, 'sprite ids are not renumbered: the count stays')
    held = [i for i in range(1, 11) if s.offs[i - 1]]
    t.expect(held == [1, 2, 8, 10], f'records kept: 1, 2, 8, 10 (got {held})')
    s.close()
    probs = sp.check(dat, spr, nd, ns, log=quiet)
    t.expect(not probs, f'check passes: {probs}')
    r = cp.check(nd, ns, auras=set(), monsters={})
    t.expect(r.ok, f'check_pair has no errors: {r.text()}')


def test_retire(c):
    rc = retire_csv(c, [('item', 102)])
    dat, spr, nd, ns = built(c, rc)
    _, _, things, _ = cp.parse_dat(open(nd, 'rb').read())
    t.expect(things['item'][2].groups[0].sprites == (0, 0), 'retired item draws nothing, entry kept')
    s = sp.pp.Spr(ns)
    held = [i for i in range(1, 11) if s.offs[i - 1]]
    t.expect(held == [1, 2, 8], f'the retired item\'s own record 10 goes, 8 stays (effect): {held}')
    s.close()
    t.expect(not sp.check(dat, spr, nd, ns, rc, log=quiet), 'check passes with the retired list')
    t.expect(sp.check(dat, spr, nd, ns, log=quiet), 'check without the list sees the blank item')
    try:
        sp.build(dat, spr, os.path.join(c.dir, 'bad'), retire_csv(c, [('item', 999)]), log=quiet)
        t.expect(False, 'a retired id the dat does not hold is refused')
    except sp.SlimError:
        pass


def test_check_catches(c):
    dat, spr, nd, ns = built(c)
    # a thing pointed at another record
    data = bytearray(open(nd, 'rb').read())
    _, _, things, _ = cp.parse_dat(bytes(data))
    pos = sp.pp.entry_layout(bytes(data), things['item'][0])[1][0][0]
    struct.pack_into('<I', data, pos, 2)
    bad = os.path.join(c.dir, 'bad.dat')
    open(bad, 'wb').write(data)
    probs = sp.check(dat, spr, bad, ns, log=quiet)
    t.expect(any('item 100' in p for p in probs), f'a changed sprite slot is found: {probs}')
    # a flag byte changed
    data = bytearray(open(nd, 'rb').read())
    data[12] = 16
    open(bad, 'wb').write(data)
    probs = sp.check(dat, spr, bad, ns, log=quiet)
    t.expect(probs and 'outside' in probs[0], f'a dat change outside the sprite arrays is found: {probs}')


def test_deterministic(c):
    _, _, d1, s1 = built(c)
    _, _, d2, s2 = built(c)
    same = all(open(a, 'rb').read() == open(b, 'rb').read() for a, b in ((d1, d2), (s1, s2)))
    t.expect(same, 'two builds give the same bytes')


def test_idempotent(c):
    _, _, nd, ns = built(c)
    out = os.path.join(c.dir, 'again')
    sp.build(nd, ns, out, log=quiet)
    t.expect(open(os.path.join(out, 'Tibia.spr'), 'rb').read() == open(ns, 'rb').read(),
             'slimming a slim pair changes nothing')


def main():
    for name in sorted(k for k in globals() if k.startswith('test_')):
        c = t.Case()
        try:
            globals()[name](c)
        finally:
            shutil.rmtree(c.dir, ignore_errors=True)
    if t.FAILS:
        print('slim_pair_test: %d failures' % len(t.FAILS))
        return 1
    print('slim_pair_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
