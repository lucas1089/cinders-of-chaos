#!/usr/bin/env python3
"""Items grouped by look and duplicate sprites, for the map editor's palette (O838). Local only.

    python3 -I mapeditor/tools/group_by_look.py DAT SPR [ITEMS_XML] --otb ITEMS_OTB --out DIR
            [--editor-data EDITOR/data/1098] [--lang en|pt] [--near-bits 6] [--group-bits 24]

Reads the client's pair (client/tools/sprites/datspr.py, the reader every sprite tool uses) and, per item, the
first frame of its look (phase 0, layer 0, the first pattern). For each look it keeps:
  - an exact key: sha256 of the drawn picture (size and RGBA bytes)
  - a perceptual hash of 128 bits (datspr.phash at 8: dhash and mean bits, picture cropped to its pixels)
  - a colour histogram of 64 bins (4 levels a channel, weighted by alpha); distance = half the L1 sum, 0..1
Then:
  - exact duplicate looks: the same picture under two item ids
  - near duplicate looks: hash distance <= --near-bits, histogram distance <= --near-hist, same footprint
    (w x h tiles) and a cropped size within 25% each way. Candidates come from 8 bands of 16 bits (two hashes within
    7 bits share at least one band), so no pair is missed and no all-pairs loop runs.
  - exact duplicate sprites: sprite records with the same pixels used by items (the raw record bytes)
  - look groups: a greedy leader pass over the items in id order (per footprint): an item joins the first group whose
    leader is within --group-bits and --group-hist, else it leads a new group. Same input, same groups.
Empty looks (no pixel) are left out.

Writes into --out only (never into the repo):
  look_groups.csv             group, size, client id, server id, name, footprint, bits and hist from the leader
  look_duplicates.csv         kind (exact / near), both items, bits, hist
  look_duplicate_sprites.csv  sprite ids with the same pixels and the items that use them
  look_groups_tilesets.json   palettes in the schema of the editor's tilesets.json ({category: {name: [server ids]}}):
                              "raw" > "Look groups" (every item of a group of 2+, group after group, biggest first) and
                              "Look duplicates" (exact and near duplicates side by side); --lang pt names them
                              "Grupos por aparência" and "Duplicados por aparência". Needs --otb (palette ids are
                              server ids; a client id with several server ids takes the lowest).
--editor-data DIR also merges those palettes into DIR/tilesets.json (mapeditor/tools/merge_brushes.py merge_tilesets:
only these two palettes are set, nothing else changes; idempotent). The editor's self-updater replaces tilesets.json,
so run it again after an update.

The pair never leaves the machine: no picture is written, sent or committed. Test: group_by_look_test.py (synthetic
pair). Docs: mapeditor/README.md "Look groups and duplicate sprites (O838)", docs/EDITOR_CENARIO.md (pt-BR)."""
import argparse
import csv
import hashlib
import json
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client', 'tools', 'sprites'))
sys.path.insert(0, HERE)
import datspr  # noqa: E402
import merge_brushes  # noqa: E402

HASH_SIZE = 8            # datspr.phash at 8: 64 dhash bits + 64 mean bits
BANDS = 8                # 8 bands of 16 bits: within 7 bits two hashes share a band
NAMES = {'en': ('Look groups', 'Look duplicates'),
         'pt': ('Grupos por aparência', 'Duplicados por aparência')}
CATEGORY = 'raw'
BUCKET_CAP = 4000        # a band bucket bigger than this (flat pictures) is not paired; counted in the summary


# ------------------------------------------------------------------------------------------------ id tables
def read_otb(path):
    """{client id: [server ids, sorted]} of an items.otb (root children; attribute 0x10 server id, 0x11 client id)"""
    data = open(path, 'rb').read()
    if len(data) < 6 or data[4] != 0xFE:
        raise SystemExit('%s: not an items.otb (no root node)' % path)
    out = {}
    i, depth, props, esc = 5, 0, None, False
    # depth 0 = inside the root node; a child starts at 0xFE with depth 0 and ends at its 0xFF
    while i < len(data):
        b = data[i]
        if esc:
            if props is not None and depth == 1:
                props.append(b)
            esc = False
        elif b == 0xFD:
            esc = True
        elif b == 0xFE:
            depth += 1
            if depth == 1:
                props = bytearray()
            i += 1
            continue
        elif b == 0xFF:
            if depth == 1 and props is not None:
                _otb_item(props, out)
                props = None
            depth -= 1
            if depth < 0:
                break
        elif props is not None and depth == 1:
            props.append(b)
        i += 1
    return {c: sorted(set(s)) for c, s in out.items()}


def _otb_item(props, out):
    j, sid, cid = 5, None, None     # group byte, u32 flags, then attributes (u8 kind, u16 length, payload)
    while j + 3 <= len(props):
        k = props[j]
        ln = struct.unpack_from('<H', props, j + 1)[0]
        v = bytes(props[j + 3:j + 3 + ln])
        if k == 0x10 and ln >= 2:
            sid = struct.unpack_from('<H', v)[0]
        elif k == 0x11 and ln >= 2:
            cid = struct.unpack_from('<H', v)[0]
        j += 3 + ln
    if sid and cid:
        out.setdefault(cid, []).append(sid)


ITEM_TAG = re.compile(r'<item\b([^>]*)>')
ATTR = re.compile(r'(\w+)="([^"]*)"')


def read_names(path):
    """{server id: name} from items.xml (id or fromid / toid)"""
    out = {}
    if not path:
        return out
    with open(path, encoding='latin-1') as f:
        text = f.read()
    for m in ITEM_TAG.finditer(text):
        a = dict(ATTR.findall(m.group(1)))
        name = a.get('name', '')
        try:
            if 'id' in a:
                out[int(a['id'])] = name
            elif 'fromid' in a and 'toid' in a:
                for s in range(int(a['fromid']), int(a['toid']) + 1):
                    out[s] = name
        except ValueError:
            continue
    return out


# ------------------------------------------------------------------------------------------------ features
def histogram(arr):
    """64 bins (4 levels a channel) of the opaque pixels weighted by alpha, summing to 1"""
    a = arr[:, :, 3].astype(np.float64).ravel() / 255.0
    q = (arr[:, :, :3] >> 6).astype(np.int64).reshape(-1, 3)
    idx = q[:, 0] * 16 + q[:, 1] * 4 + q[:, 2]
    h = np.bincount(idx, weights=a, minlength=64)
    s = h.sum()
    return h / s if s > 0 else h


def look(thing, spr):
    """(exact key, hash, histogram, cropped w, cropped h) of an item's first frame; None for an empty look"""
    img = datspr.render_thing(thing, spr)
    arr = np.asarray(img)
    al = arr[:, :, 3] > 0
    if not al.any():
        return None
    ys, xs = np.where(al)
    key = hashlib.sha256(b'%dx%d' % img.size + arr.tobytes()).hexdigest()
    return (key, datspr.phash(img, size=HASH_SIZE), histogram(arr),
            int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def bits(a, b):
    return bin(a ^ b).count('1')


def hist_dist(a, b):
    return float(np.abs(a - b).sum() / 2.0)


def size_close(a, b):
    return all(max(x, y) <= 1.25 * min(x, y) for x, y in ((a[3], b[3]), (a[4], b[4])))


def popcounts(words, word):
    """bit distance of a 128-bit hash (two u64) to every row of words (n x 2 u64)"""
    x = np.bitwise_xor(words, np.array(word, dtype=np.uint64))
    return np.bitwise_count(x).sum(axis=1)


def split(h):
    return (h >> 64) & 0xFFFFFFFFFFFFFFFF, h & 0xFFFFFFFFFFFFFFFF


# ------------------------------------------------------------------------------------------------ analysis
def analyse(dat, spr, near_bits=6, near_hist=0.15, group_bits=24, group_hist=0.30):
    """the whole analysis on a parsed pair: dict with looks, exact, near, sprite_dups, groups, skipped"""
    looks = {}
    for t in dat.items:
        f = look(t, spr)
        if f is not None:
            looks[t.id] = (f, (t.w, t.h))
    ids = sorted(looks)

    # exact duplicate looks
    by_key = {}
    for i in ids:
        by_key.setdefault(looks[i][0][0], []).append(i)
    exact = [v for _, v in sorted(by_key.items(), key=lambda kv: kv[1][0]) if len(v) > 1]
    first_of = {}
    for v in exact:
        for i in v:
            first_of[i] = v[0]

    # near duplicate looks: band buckets, one representative per exact picture
    reps = [i for i in ids if first_of.get(i, i) == i]
    buckets = {}
    for i in reps:
        h = looks[i][0][1]
        for b in range(BANDS):
            buckets.setdefault((b, (h >> (16 * b)) & 0xFFFF), []).append(i)
    pairs, skipped = set(), 0
    for key in sorted(buckets):
        v = buckets[key]
        if len(v) < 2:
            continue
        if len(v) > BUCKET_CAP:
            skipped += 1
            continue
        for x in range(len(v)):
            for y in range(x + 1, len(v)):
                pairs.add((v[x], v[y]))
    near = []
    for a, b in sorted(pairs):
        fa, fb = looks[a], looks[b]
        if fa[1] != fb[1] or not size_close(fa[0], fb[0]):
            continue
        d = bits(fa[0][1], fb[0][1])
        if d > near_bits:
            continue
        hd = hist_dist(fa[0][2], fb[0][2])
        if hd <= near_hist:
            near.append((a, b, d, round(hd, 4)))

    # exact duplicate sprites among the sprites items use
    users = {}
    for t in dat.items:
        for sid in set(t.sprites):
            if sid:
                users.setdefault(sid, set()).add(t.id)
    by_rec = {}
    for sid in sorted(users):
        if sid > spr.count:
            continue
        o = int(spr.offs[sid - 1])
        if not o:
            continue
        sz = struct.unpack_from('<H', spr.m, o + 3)[0]
        if sz == 0:
            continue
        by_rec.setdefault(hashlib.sha256(spr.m[o + 5:o + 5 + sz]).digest(), []).append(sid)
    sprite_dups = []
    for v in sorted((v for v in by_rec.values() if len(v) > 1), key=lambda v: v[0]):
        sprite_dups.append((v, sorted(set().union(*(users[s] for s in v)))))

    # look groups: greedy leaders per footprint, in id order
    groups = []                     # [leader, [(id, bits, hist)]]
    leaders = {}                    # footprint -> (list of group index, list of (hi, lo), list of hist)
    for i in ids:
        f, fp = looks[i]
        L = leaders.setdefault(fp, ([], [], []))
        joined = None
        if L[0]:
            words = np.array(L[1], dtype=np.uint64)
            d = popcounts(words, split(f[1]))
            hs = np.abs(np.array(L[2]) - f[2]).sum(axis=1) / 2.0
            ok = np.nonzero((d <= group_bits) & (hs <= group_hist))[0]
            if len(ok):
                k = int(ok[0])
                joined = L[0][k]
                groups[joined][1].append((i, int(d[k]), round(float(hs[k]), 4)))
        if joined is None:
            L[0].append(len(groups))
            L[1].append(split(f[1]))
            L[2].append(f[2])
            groups.append([i, [(i, 0, 0.0)]])
    groups = [g for g in groups if len(g[1]) > 1]
    groups.sort(key=lambda g: (-len(g[1]), g[0]))
    return {'looks': looks, 'exact': exact, 'near': near, 'sprite_dups': sprite_dups, 'groups': groups,
            'skipped': skipped}


# ------------------------------------------------------------------------------------------------ output
def server_of(otb, cid):
    s = otb.get(cid) if otb else None
    return s[0] if s else None


def palettes(res, otb, lang='en'):
    """{"raw": {groups name: [server ids], duplicates name: [server ids]}}; client ids without a server id dropped"""
    def sids(cids):
        out, seen = [], set()
        for c in cids:
            s = server_of(otb, c)
            if s is not None and s not in seen:
                seen.add(s)
                out.append(s)
        return out
    gname, dname = NAMES[lang]
    group_ids = [i for g in res['groups'] for i, _, _ in g[1]]
    dup_ids = []
    for v in res['exact']:
        dup_ids += v
    for a, b, _, _ in res['near']:
        dup_ids += [a, b]
    return {CATEGORY: {gname: sids(group_ids), dname: sids(dup_ids)}}


def write_csv(path, header, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)


def write_out(res, out, otb, names, lang='en'):
    os.makedirs(out, exist_ok=True)

    def sid(c):
        s = server_of(otb, c)
        return '' if s is None else s

    def name(c):
        s = server_of(otb, c)
        return names.get(s, '') if s is not None else ''
    rows = []
    for n, g in enumerate(res['groups'], 1):
        for i, d, hd in g[1]:
            fp = res['looks'][i][1]
            rows.append((n, len(g[1]), i, sid(i), name(i), '%dx%d' % fp, d, hd))
    write_csv(os.path.join(out, 'look_groups.csv'),
              ('group', 'size', 'client_id', 'server_id', 'name', 'footprint', 'bits', 'hist'), rows)
    rows = []
    for v in res['exact']:
        for b in v[1:]:
            rows.append(('exact', v[0], sid(v[0]), name(v[0]), b, sid(b), name(b), 0, 0.0))
    for a, b, d, hd in res['near']:
        rows.append(('near', a, sid(a), name(a), b, sid(b), name(b), d, hd))
    write_csv(os.path.join(out, 'look_duplicates.csv'),
              ('kind', 'client_a', 'server_a', 'name_a', 'client_b', 'server_b', 'name_b', 'bits', 'hist'), rows)
    write_csv(os.path.join(out, 'look_duplicate_sprites.csv'), ('sprite_ids', 'client_ids'),
              [(' '.join(map(str, v)), ' '.join(map(str, u))) for v, u in res['sprite_dups']])
    pal = None
    if otb:
        pal = palettes(res, otb, lang)
        with open(os.path.join(out, 'look_groups_tilesets.json'), 'w', encoding='utf-8', newline='') as f:
            f.write(json.dumps(pal, indent=1, ensure_ascii=True) + '\n')
    return pal


def merge_into_editor(data_dir, pal):
    path = os.path.join(data_dir, 'tilesets.json')
    stock = merge_brushes.load(path)
    return merge_brushes.write_if_changed(path, merge_brushes.dump(merge_brushes.merge_tilesets(stock, pal)))


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dat')
    ap.add_argument('spr')
    ap.add_argument('items_xml', nargs='?')
    ap.add_argument('--otb', help='the server items.otb (server id of each client id); needed for the palette')
    ap.add_argument('--out', required=True)
    ap.add_argument('--editor-data', help="the editor's data/1098 folder: merge the palettes into its tilesets.json")
    ap.add_argument('--lang', choices=sorted(NAMES), default='en')
    ap.add_argument('--near-bits', type=int, default=6)
    ap.add_argument('--near-hist', type=float, default=0.15)
    ap.add_argument('--group-bits', type=int, default=24)
    ap.add_argument('--group-hist', type=float, default=0.30)
    a = ap.parse_args(argv)
    if not 0 <= a.near_bits < BANDS:
        raise SystemExit('--near-bits must be 0..%d (the band search finds every pair within 7 bits)' % (BANDS - 1))
    if a.editor_data and not a.otb:
        raise SystemExit('--editor-data needs --otb (the palette lists server ids)')
    out = os.path.abspath(a.out)
    if out == ROOT or out.startswith(ROOT + os.sep):
        raise SystemExit('--out is inside the repository: the results come from the pair and stay out of git')
    dat = datspr.Dat(a.dat)
    spr = datspr.Spr(a.spr)
    otb = read_otb(a.otb) if a.otb else None
    names = read_names(a.items_xml)
    res = analyse(dat, spr, a.near_bits, a.near_hist, a.group_bits, a.group_hist)
    pal = write_out(res, out, otb, names, a.lang)
    print('%d looks, %d groups of 2+ (%d items), %d exact duplicate sets, %d near pairs, %d duplicate sprite sets%s'
          % (len(res['looks']), len(res['groups']), sum(len(g[1]) for g in res['groups']), len(res['exact']),
             len(res['near']), len(res['sprite_dups']),
             ', %d crowded hash buckets skipped' % res['skipped'] if res['skipped'] else ''))
    if pal is None:
        print('no --otb: look_groups_tilesets.json not written (the palette needs server ids)')
    elif a.editor_data:
        ch = merge_into_editor(a.editor_data, pal)
        print('tilesets.json %s' % ('changed' if ch else 'unchanged'))
    print('written to %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
