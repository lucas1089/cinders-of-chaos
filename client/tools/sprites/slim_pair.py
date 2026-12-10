#!/usr/bin/env python3
"""Slim a 10.98 Tibia.dat / Tibia.spr pair without changing what any thing draws (O954, pair 119 slim).

python3 -I slim_pair.py plan  DAT SPR [--retire RETIRED.csv]
python3 -I slim_pair.py build DAT SPR OUT_DIR [--retire RETIRED.csv]
python3 -I slim_pair.py check OLD.dat OLD.spr NEW.dat NEW.spr [--retire RETIRED.csv]

What `build` does, in this order of safety:
  (a) orphan records: a record no thing of the dat points at is not written (its sprite id becomes an empty slot).
  (b) duplicate records: records with the same bytes (colour key, size and pixel runs) are written once; every thing
      slot that pointed at a copy points at the lowest sprite id that holds those bytes, and the other copies become
      orphans (a). Shared records still work in the sprite shards (spr_shards.py), unlike two ids sharing one
      offset across shards.
  (c) empty records (no coloured pixel) would be dropped too and their slots set to 0; the client draws nothing for
      either. Pair 118 has none.
  (d) things of the retired list (CSV `kind,id,reason`, kind item / outfit / effect / missile): every sprite slot of
      the thing is set to 0 (the client draws nothing there); its dat entry keeps its size, flags, frame groups and
      phases. Default: no list, nothing retired.
Nothing else changes: the header (signature, counts), every thing id and every dat byte that is not a sprite id stay
as they were; sprite ids are not renumbered (the spr keeps its count, an id whose record went is an empty slot), so
the importers that append at count + 1 keep working. Records are copied byte for byte, in sprite id order.

`check` holds a built pair to its source: same header, the dat equal byte for byte outside the sprite arrays, every
sprite slot of every thing draws the same record bytes (retired things: every slot 0), every record of the new spr is
used by a thing, decodes, and is unique. Exit 1 on a problem.

`plan` prints the table of savings per category without writing. Pure Python (no numpy, no Pillow); the spr is
mapped, never loaded whole. Tests: slim_pair_test.py. client/MANIFEST.md "Pair 119 (slim, prepared)".
"""
import argparse
import collections
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_pair as cp  # noqa: E402
import prune_pair as pp  # noqa: E402

CATS = cp.CATS


class SlimError(Exception):
    pass


def load(dat_path, spr_path):
    data = open(dat_path, 'rb').read()
    sig, counts, things, end = cp.parse_dat(data)
    if end != len(data):
        raise SlimError(f'{dat_path}: {len(data) - end} bytes after the last missile')
    return data, sig, counts, things, pp.Spr(spr_path)


def read_retired(path):
    if not path:
        return {}
    return pp.read_removed(path)


def slots(data, things):
    """[(cat, thing, [(offset of the u32 sprite array in the dat, count)])] for every thing"""
    out = []
    for cat in CATS:
        for t in things[cat]:
            out.append((cat, t, pp.entry_layout(data, t)[1]))
    return out


def colored(rec):
    """number of coloured pixels of a record (bytes: colour key, u16 size, runs)"""
    p, e, n = 5, len(rec), 0
    while p + 4 <= e:
        _, c = struct.unpack_from('<HH', rec, p)
        p += 4 + 4 * c
        n += c
    return n


def analyse(data, things, spr, retired):
    """-> dict with the canonical map and the numbers of plan()"""
    for cat, i in retired:
        lo = cp.FIRST[cat]
        if not (lo <= i < lo + len(things[cat])):
            raise SlimError(f'the retired list names {cat} {i}, which the dat does not hold')
    users = collections.defaultdict(set)          # sprite id -> categories of the kept things using it
    retired_only = set()
    for cat in CATS:
        for t in things[cat]:
            ret = (cat, t.id) in retired
            for g in t.groups:
                for sid in g.sprites:
                    if not sid or sid > spr.count:
                        continue
                    if ret:
                        retired_only.add(sid)
                    else:
                        users[sid].add(cat)
    retired_only -= set(users)

    def size(sid):
        o = spr.offs[sid - 1]
        return 0 if not o else 5 + struct.unpack_from('<H', spr.m, o + 3)[0]

    canon = {}                                   # used sprite id -> sprite id written (0: none)
    first_of = {}                                # record digest -> lowest used sprite id with those bytes
    dup_n = dup_b = empty_n = empty_b = 0
    kept_b = collections.Counter()
    kept_n = collections.Counter()
    for sid in sorted(users):
        rec = spr.record(sid)
        if rec is None:
            canon[sid] = sid                     # an empty slot stays an empty slot
            continue
        rec = bytes(rec)
        if colored(rec) == 0:
            canon[sid] = 0
            empty_n += 1
            empty_b += len(rec)
            continue
        h = hashlib.blake2b(rec, digest_size=20).digest()
        c = first_of.get(h)
        if c is not None and bytes(spr.record(c)) == rec:
            canon[sid] = c
            dup_n += 1
            dup_b += len(rec)
            continue
        first_of[h] = sid
        canon[sid] = sid
        k = '+'.join(sorted(users[sid]))
        kept_n[k] += 1
        kept_b[k] += len(rec)
    offsets = {}
    for sid in range(1, spr.count + 1):
        o = spr.offs[sid - 1]
        if o:
            offsets.setdefault(o, []).append(sid)
    orphan_n = orphan_b = 0
    retired_n = retired_b = 0
    for o, sids in offsets.items():
        if any(s in users for s in sids):
            continue
        b = 5 + struct.unpack_from('<H', spr.m, o + 3)[0]
        if any(s in retired_only for s in sids):
            retired_n += 1
            retired_b += b
        else:
            orphan_n += 1
            orphan_b += b
    return {
        'canon': canon, 'users': users, 'orphan': (orphan_n, orphan_b), 'duplicate': (dup_n, dup_b),
        'empty': (empty_n, empty_b), 'retired': (retired_n, retired_b), 'kept_n': kept_n, 'kept_b': kept_b,
        'records': len(offsets), 'record_bytes': sum(size(s[0]) for s in offsets.values()),
        'table_bytes': 8 + 4 * spr.count,
    }


def mb(b):
    return '%.1f MB' % (b / 1048576.0)


def plan_text(dat_path, spr_path, data, counts, things, spr, a, retired):
    lines = []
    n = {c: len(things[c]) for c in CATS}
    blank = {c: sum(1 for t in things[c] if not any(s for g in t.groups for s in g.sprites)) for c in CATS}
    lines.append(f'dat {dat_path}: {len(data)} bytes; items {n["item"]} (ids 100..{counts[0]}), outfits {n["outfit"]}, '
                 f'effects {n["effect"]}, missiles {n["missile"]}')
    lines.append('  things that draw nothing already: ' + ', '.join(f'{c} {blank[c]}' for c in CATS))
    lines.append(f'spr {spr_path}: {os.path.getsize(spr_path)} bytes; {spr.count} sprite ids, {a["records"]} records '
                 f'({mb(a["record_bytes"])}), address table {mb(a["table_bytes"])}')
    lines.append('category                        records        bytes')
    for name, key in (('(a) orphan records', 'orphan'), ('(b) duplicate records', 'duplicate'),
                      ('(c) empty records', 'empty'), ('(d) records of retired things', 'retired')):
        k, b = a[key]
        lines.append(f'  {name:<30}{k:>9} {b:>14}  {mb(b)}')
    saved = sum(a[k][1] for k in ('orphan', 'duplicate', 'empty', 'retired'))
    lines.append(f'  {"saved":<30}{"":>9} {saved:>14}  {mb(saved)}')
    lines.append('records kept, by the categories that use them:')
    for k in sorted(a['kept_b'], key=lambda k: -a['kept_b'][k]):
        lines.append(f'  {k:<30}{a["kept_n"][k]:>9} {a["kept_b"][k]:>14}  {mb(a["kept_b"][k])}')
    lines.append(f'retired things: {len(retired)}')
    lines.append(f'spr after: {os.path.getsize(spr_path) - saved} bytes ({mb(os.path.getsize(spr_path) - saved)})')
    return '\n'.join(lines)


def plan(dat_path, spr_path, retired_path=None, log=print):
    data, sig, counts, things, spr = load(dat_path, spr_path)
    try:
        retired = read_retired(retired_path)
        a = analyse(data, things, spr, retired)
        log(plan_text(dat_path, spr_path, data, counts, things, spr, a, retired))
        return a
    finally:
        spr.close()


def build(dat_path, spr_path, out_dir, retired_path=None, log=print):
    data, sig, counts, things, spr = load(dat_path, spr_path)
    try:
        retired = read_retired(retired_path)
        a = analyse(data, things, spr, retired)
        canon = a['canon']
        out = bytearray(data)
        for cat, t, sl in slots(data, things):
            ret = (cat, t.id) in retired
            for pos, n in sl:
                old = struct.unpack_from(f'<{n}I', data, pos)
                new = [0 if (ret or not s) else canon.get(s, s) for s in old]
                struct.pack_into(f'<{n}I', out, pos, *new)
        written = sorted(set(v for v in canon.values() if v and spr.offs[v - 1]))
        os.makedirs(out_dir, exist_ok=True)
        od, osp = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
        with open(od + '.tmp', 'wb') as f:
            f.write(out)
        pp.write_spr(osp + '.tmp', spr.signature, spr.count, written, spr)
        os.replace(od + '.tmp', od)
        os.replace(osp + '.tmp', osp)
        log(plan_text(dat_path, spr_path, data, counts, things, spr, a, retired))
        log(f'wrote {od} ({os.path.getsize(od)} bytes, md5 {pp.md5_of(od)})')
        log(f'wrote {osp} ({os.path.getsize(osp)} bytes, md5 {pp.md5_of(osp)}), {len(written)} records')
        return od, osp
    finally:
        spr.close()


def check(old_dat, old_spr, new_dat, new_spr, retired_path=None, log=print):
    """-> list of problems (empty: the new pair draws every kept thing exactly as the old one)"""
    retired = read_retired(retired_path)
    od, osig, ocounts, othings, ospr = load(old_dat, old_spr)
    nd, nsig, ncounts, nthings, nspr = load(new_dat, new_spr)
    probs = []
    try:
        if (osig, ocounts) != (nsig, ncounts) or len(od) != len(nd):
            return [f'dat header or size changed: {osig:#x} {ocounts} {len(od)} -> {nsig:#x} {ncounts} {len(nd)}']
        if (ospr.signature, ospr.count) != (nspr.signature, nspr.count):
            return [f'spr signature or count changed: {ospr.count} -> {nspr.count}']
        merged = bytearray(od)
        nslots = slots(nd, nthings)
        for _, _, sl in nslots:
            for pos, n in sl:
                merged[pos:pos + 4 * n] = nd[pos:pos + 4 * n]
        if bytes(merged) != nd:
            return ['the dat differs outside the sprite arrays']
        used = set()
        for cat, t, sl in nslots:
            ret = (cat, t.id) in retired
            for pos, n in sl:
                olds = struct.unpack_from(f'<{n}I', od, pos)
                news = struct.unpack_from(f'<{n}I', nd, pos)
                for o, s in zip(olds, news):
                    if ret:
                        if s:
                            probs.append(f'{cat} {t.id}: retired but draws sprite {s}')
                        continue
                    if s:
                        used.add(s)
                    a = ospr.record(o) if o and o <= ospr.count else None
                    if a is not None and colored(a) == 0:
                        a = None
                    b = nspr.record(s) if s and s <= nspr.count else None
                    if (a is None) != (b is None) or (a is not None and bytes(a) != bytes(b)):
                        probs.append(f'{cat} {t.id}: sprite {o} -> {s} draws differently')
                    if len(probs) > 50:
                        return probs
        seen = {}
        for sid in range(1, nspr.count + 1):
            o = nspr.offs[sid - 1]
            if not o:
                continue
            if sid not in used:
                probs.append(f'spr record {sid} is used by no thing')
                continue
            rec = bytes(nspr.record(sid))
            if not cp.decode_ok(rec, 5, len(rec), 4):
                probs.append(f'spr record {sid} does not decode')
            h = hashlib.blake2b(rec, digest_size=20).digest()
            if h in seen:
                probs.append(f'spr records {seen[h]} and {sid} are equal')
            seen[h] = sid
            if len(probs) > 50:
                break
        log(f'check: {sum(len(v) for v in nthings.values())} things, {len(used)} sprite ids drawn, '
            f'{len(seen)} records, {len(retired)} retired, {len(probs)} problems')
        return probs
    finally:
        ospr.close()
        nspr.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('--retire')
    p = sub.add_parser('build')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('out_dir')
    p.add_argument('--retire')
    p = sub.add_parser('check')
    for k in ('old_dat', 'old_spr', 'new_dat', 'new_spr'):
        p.add_argument(k)
    p.add_argument('--retire')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'plan':
            plan(a.dat, a.spr, a.retire)
        elif a.cmd == 'build':
            build(a.dat, a.spr, a.out_dir, a.retire)
        else:
            probs = check(a.old_dat, a.old_spr, a.new_dat, a.new_spr, a.retire)
            for line in probs:
                print('PROBLEM', line)
            return 1 if probs else 0
    except (SlimError, pp.PruneError, cp.DatError) as e:
        print('error:', e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
