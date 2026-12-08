#!/usr/bin/env python3
"""The six waterfall sets of the owner's sprite library as client items of pair 116 (O942; client/MANIFEST.md "Pair 116", server/README.md
"Library waterfalls (O942)").

    python3 -I gen_library_waterfalls.py check [--src DIR ...]          # CI, no library: the table rules, the sums, the ids and
                                                                        #   wire files; with --src also every thing of the library
    python3 -I gen_library_waterfalls.py table --src DIR ... [--write]  # art_import/library_waterfalls.csv and library_waterfalls.sums
    python3 -I gen_library_waterfalls.py ids [--check]                  # -> server/data/lib/chaos_library_waterfalls_ids.lua
    python3 -I gen_library_waterfalls.py wire [--check]                 # -> server/data/items/item_wire_waterfalls.csv
    python3 -I gen_library_waterfalls.py dups DAT SPR --src DIR ...     # chosen things whose pictures the pair already holds
    python3 -I gen_library_waterfalls.py build DAT SPR OUT --src DIR ...  # pair 115 (dat md5 PAIR115_DAT_MD5) -> OUT; others refused
    python3 -I gen_library_waterfalls.py live DAT SPR [--src DIR ...]   # a built pair holds every row at its id (with --src: pixel
                                                                        #   for pixel; pending while client_pair.PAIR_ASSETS < 116)

The library is the owner's (held or donated, owner 2026-12-04; "Pode importar todos", owner 2026-12-08); it is never in git and never
sent anywhere. The volumes are read with the readers of gen_library_realms.py (O863): --src folders, a volume NNN is the pair
`<stem>-NNN.dat` / `<stem>-NNN.sprz` (the stem without a suffix is volume 001), the dat parsed as data at the table offset, the sprz
read as zstd chunks of plain spr records. Two things the earlier library steps did not meet: volume 013 holds 64 x 64 px sprites
(Sprz.detect_cell finds the size from the records), and volume 005 holds a run of stray bytes before thing 18038 (Library(resync=True)
takes the next offset where the thing and the five after it parse). The repository keeps the table (one row per item: the choice, the
volume and thing id, where the thing starts and ends in its dat, the flag table it was written with, src = the first 12 hex of the
sha256 of the thing's sprite records, size, patterns, phases, flags) and the sums (the sha256 of the pictures as imported).

The six sets (seen by the owner on 6 s previews, 2026-12-08). A set's layout: a fall facing south (2 x 1 tiles) and one facing east
(1 x 2), the lip where the water leaves the top (south, east) and the foam where it lands (south, east, 2 x 2), and its pool water:
  classic    004: 40922-40927, three rock and water corners 40919-40921, the pool 004:17848 (walkable shallow water)
  curtain    005: a front-on curtain of 1 x 1 pieces, top 22431-22433 (left, middle, right), body 22434-22436, foam 22437-22438, the
             pool 005:6349 (deep)
  glacial    004: falls 33168 (south) and 33169 (east) of 2 x 2, foam 33171 (south) and 33170 (east), three white water overlays
             33165-33167 and four stream rocks 33172-33175
  jade       013 (64 px, halved): water 6539, falls 6542 / 6543, falls into a stream 6546 / 6547, foam clouds 6540 / 6541 and the
             foam strips 6544 / 6545 / 6548 / 6549
  night      009: 6170-6175, the pool 009:411 (deep); its twin with a glowing foam pillar in 003: 42736-42745
  swamp      001: 16489-16494; its green water (001:16484-16488) is in pair 103 already (gen_library_nature.py nat_greenwater)
Left out because the pair already holds the same pictures (`dups`): DUPLICATES below. A thing another library table holds is refused.

What is kept of a source thing: its size in tiles, every pattern, every phase (one duration, the first of the thing, 100 ms when it
has none), its light and minimap colour, the dat flags bottom / top / clip / blockmissile / fullground and the ground speed. Layers
are drawn into one picture, pattern z 0 only. A 64 px volume is halved to 32 px a tile by a 2 x 2 block filter (`halve`: a block is
drawn when two or more of its pixels are, in the most common of their colours, ties to the darker, and the most common of their alpha
levels, ties to the higher; no new colour). Then the house rules of gen_library_nature.prepare: alpha 0, 144 or 255 only, the colour
of a cleared pixel cleared, a lone opaque pixel inside the tile dropped; refused: a mesh picture, a loop that does not close, an empty
picture. The walk rule is ours, by kind: ground (group 1, walkable: the shallow pool), void (deep water, blocks), solid (the falls,
the rock corners and stream rocks: notwalkable, blockpath) and flat (lips, foam and white water: walkable).

Ids: the rows appended to pair 115 (48,418 items) at client ids 48419.., server id = client id + 4000. The table's otb flags carry no
FLAG_ANIMATION: the animated rows are listed in server/data/items/item_wire_waterfalls.csv (`wire`), which the installer applies and
the install step `waterfallswire` (install_idle_loops.py --gate PAIR_WATERFALLS) follows; check_item_wire.py --table-check holds it to
the dat. Server step: server/tools/install_library_waterfalls.py (install_all step `librarywaterfalls`, behind
client_pair.PAIR_WATERFALLS = 116); the map editor palette "Cinders waterfalls" (gen_editor_brushes.py). Needs numpy and Pillow (the
fx venv of CI) and, for --src, zstandard.
"""
import csv
import io
import os
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_library_realms import (Library, LibraryError, parse_thing, fmt_of, fmt_text, src_digest, digest,  # noqa: E402
                                pair_frames, atlas_of, md5_of, lua_str, read_sums)
from gen_library_nature import prepare, mesh, loop_jump, dat_flags, otb_of  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'library_waterfalls.csv')
SUMS = os.path.join(ART, 'library_waterfalls.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_library_waterfalls_ids.lua')
WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_waterfalls.csv')
OTHER_TABLES = [os.path.join(ART, 'library_realms.csv'), os.path.join(ART, 'library_nature.csv')]

PAIR = 116                    # client_pair.PAIR_WATERFALLS
PAIR115_DAT_MD5 = '601bae9e5aea8fa4b44866f6704d0f3f'   # pair 115 (client_pair.PAIR_ASSETS_DAT_MD5 before this step)
EXPECT_ITEMS = 48418          # the items of pair 115
FIRST = 48419
SERVER_OFFSET = 4000
CELL = 32
DEFAULT_MS = 100
LOOP_SLACK = 1.5

ANIM = 1 << 24
KINDS = ('ground', 'void', 'solid', 'flat')
SETS = ('classic', 'curtain', 'glacial', 'jade', 'night', 'nightglow', 'swamp')
FIELDS = ['key', 'role', 'kind', 'family', 'piece', 'vol', 'src_id', 'at', 'end', 'fmt', 'cell', 'client_id', 'server_id', 'name',
          'w', 'h', 'px', 'py', 'phases', 'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level',
          'light_color', 'src']

# (set, volume, [(piece, kind, thing id), ...]); key wf_<set>_<piece>, name "waterfall <set> <piece words>"
CHOICE = [
    ('classic', '004', [('corner_a', 'solid', 40919), ('corner_b', 'solid', 40920), ('corner_c', 'solid', 40921),
                        ('fall_s', 'solid', 40922), ('fall_e', 'solid', 40923), ('lip_s', 'flat', 40924),
                        ('lip_e', 'flat', 40925), ('foam_s', 'flat', 40926), ('foam_e', 'flat', 40927),
                        ('pool', 'ground', 17848)]),
    ('curtain', '005', [('top_l', 'flat', 22431), ('top_m', 'flat', 22432), ('top_r', 'flat', 22433),
                        ('body_l', 'solid', 22434), ('body_m', 'solid', 22435), ('body_r', 'solid', 22436),
                        ('foam_a', 'flat', 22437), ('foam_b', 'flat', 22438), ('pool', 'void', 6349)]),
    ('glacial', '004', [('white_a', 'flat', 33165), ('white_b', 'flat', 33166), ('white_c', 'flat', 33167),
                        ('fall_s', 'solid', 33168), ('fall_e', 'solid', 33169), ('foam_e', 'flat', 33170),
                        ('foam_s', 'flat', 33171), ('rock_a', 'solid', 33172), ('rock_b', 'solid', 33173),
                        ('rock_c', 'solid', 33174), ('rock_d', 'solid', 33175)]),
    ('jade', '013', [('water', 'void', 6539), ('foam_a', 'flat', 6540), ('foam_b', 'flat', 6541), ('fall_s', 'solid', 6542),
                     ('fall_e', 'solid', 6543), ('strip_a', 'flat', 6544), ('strip_b', 'flat', 6545),
                     ('stream_s', 'solid', 6546), ('stream_e', 'solid', 6547), ('strip_c', 'flat', 6548),
                     ('strip_d', 'flat', 6549)]),
    ('night', '009', [('fall_s', 'solid', 6170), ('fall_e', 'solid', 6171), ('lip_s', 'flat', 6172), ('lip_e', 'flat', 6173),
                      ('foam_s', 'flat', 6174), ('foam_e', 'flat', 6175), ('pool', 'void', 411)]),
    ('nightglow', '003', [('fall_s', 'solid', 42736), ('fall_e', 'solid', 42737), ('lip_s', 'flat', 42738),
                          ('lip_e', 'flat', 42739), ('pillar', 'flat', 42740), ('fall2_s', 'solid', 42741),
                          ('fall2_e', 'solid', 42742), ('lip2_s', 'flat', 42743), ('lip2_e', 'flat', 42744),
                          ('foam', 'flat', 42745)]),
    ('swamp', '001', [('fall_s', 'solid', 16489), ('fall_e', 'solid', 16490), ('lip_s', 'flat', 16491),
                      ('lip_e', 'flat', 16492), ('foam_s', 'flat', 16493), ('foam_e', 'flat', 16494)]),
]

# (volume, thing id): pictures the pair already holds (found by `dups` on pair 115), left out of the choice
DUPLICATES = set()

WORDS = {'s': 'south', 'e': 'east', 'l': 'left', 'm': 'middle', 'r': 'right'}


def piece_words(piece):
    return ' '.join(WORDS.get(p, p) for p in piece.split('_'))


def choices():
    """the chosen things in table order: dicts of key, role, kind, family, piece, name, vol, src_id"""
    out = []
    for st, vol, pieces in CHOICE:
        for piece, kind, tid in pieces:
            if (vol, tid) in DUPLICATES:
                continue
            out.append(dict(key='wf_%s_%s' % (st, piece), role='waterfall', kind=kind, family='wf_' + st, piece=piece, vol=vol,
                            src_id=tid, name='waterfall %s %s' % (st, piece_words(piece))))
    return out


# ------------------------------------------------------------------------------------------------------------- pictures
def halve(a):
    """a 2 x 2 block filter that keeps hard alpha and the palette: a block is drawn when two or more of its pixels are, in the most
    common of their colours (ties: the darker) and the most common of their alpha levels 144 / 255 (ties: the higher)"""
    a = np.asarray(a, dtype=np.uint8)
    lv = np.where(a[..., 3] < 64, 0, np.where(a[..., 3] < 192, 144, 255))
    h, w = a.shape[0] // 2, a.shape[1] // 2
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            px = [(tuple(int(c) for c in a[2 * y + dy, 2 * x + dx, :3]), int(lv[2 * y + dy, 2 * x + dx]))
                  for dy in (0, 1) for dx in (0, 1) if lv[2 * y + dy, 2 * x + dx]]
            if len(px) < 2:
                continue
            cols = [p[0] for p in px]
            als = [p[1] for p in px]
            col = max(set(cols), key=lambda c: (cols.count(c), -sum(c), c))
            al = max(set(als), key=lambda v: (als.count(v), v))
            out[y, x] = col + (al,)
    return out


def thing_frames(sprz, g):
    """{(pattern x, pattern y, phase): w x h tile picture at 32 px a tile} of group g: layers drawn into one (pattern z 0) at the
    volume's sprite size, a 64 px volume halved, then the house rules (prepare)"""
    w, h, L, px, py, pz, ph, sp, _d = g
    S = sprz.cell
    if S not in (32, 64):
        raise LibraryError('a volume of %d px sprites' % S)
    out = {}
    for f in range(ph):
        for y in range(py):
            for x in range(px):
                img = np.zeros((h * S, w * S, 4), np.uint8)
                for layer in range(L):
                    for hy in range(h):
                        for wx in range(w):
                            k = ((((((f * pz) * py + y) * px + x) * L + layer) * h + hy) * w + wx)
                            sid = sp[k] if k < len(sp) else 0
                            if not sid:
                                continue
                            s = sprz.sprite(sid)
                            oy, ox = (h - 1 - hy) * S, (w - 1 - wx) * S
                            m = s[..., 3] > 0
                            img[oy:oy + S, ox:ox + S][m] = s[m]
                if S == 64:
                    img = halve(img)
                out[(x, y, f)] = prepare(img)
    return out


def picture_problems(frames, row):
    out = []
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    px, py, ph = int(row['px']), int(row['py']), int(row['phases'])
    if len(frames) != px * py * ph:
        return ['%d pictures, want %d' % (len(frames), px * py * ph)]
    for k, a in sorted(frames.items()):
        if a.shape != (h, w, 4):
            out.append('picture %s is %s, want %dx%d' % (k, a.shape[:2], w, h))
        elif not (a[..., 3] > 0).any():
            out.append('picture %s is empty' % (k,))
        elif not set(np.unique(a[..., 3]).tolist()) <= {0, 144, 255}:
            out.append('picture %s has an alpha other than 0 / 144 / 255' % (k,))
        elif mesh(a):
            out.append('picture %s is drawn with every second row empty' % (k,))
    if not out:
        jump, step = loop_jump(frames, px, py, ph)
        if jump > LOOP_SLACK * step + 4:
            out.append('the loop does not close (last to first %.1f, biggest step %.1f)' % (jump, step))
    return out


# ------------------------------------------------------------------------------------------------------------- rows
def row_of(c, cid, at, end, fmt, flags, g, src, cell):
    w, h, _L, px, py, _pz, ph = g[:7]
    durs = g[8]
    ms = (max(50, int(durs[0])) if durs else DEFAULT_MS) if ph > 1 else 0
    speed = int(flags.get('ground') or 100) if c['kind'] in ('ground', 'void') else 0
    fl = dat_flags(c['kind'], flags, speed)
    grp, of, top = otb_of(c['kind'], fl)
    ll, lc = (tuple(flags['light']) if flags.get('light') else (0, 0))
    return dict(c, client_id=cid, server_id=cid + SERVER_OFFSET, at=at, end=end, fmt=fmt_text(fmt), cell=cell, w=w, h=h, px=px,
                py=py, phases=ph, ms=ms, flags=fl, otb_group=grp, otb_flags=of, top_order=top, speed=speed, light_level=ll,
                light_color=lc, src=src)


def rows_from_library(lib, first=FIRST):
    cs = choices()
    found = {}
    for v in sorted({c['vol'] for c in cs}):
        found[v] = lib.locate(v, [c['src_id'] for c in cs if c['vol'] == v])
    rows = []
    for k, c in enumerate(cs):
        hit = found[c['vol']].get(c['src_id'])
        if hit is None:
            raise LibraryError('%s: thing %d of volume %s is not in its dat' % (c['key'], c['src_id'], c['vol']))
        at, end, fmt = hit
        d, sprz = lib.vol(c['vol'])
        _q, flags, groups = parse_thing(d, at, fmt)
        rows.append(row_of(c, first + k, at, end, fmt, flags, groups[0], src_digest(sprz, groups[0]), sprz.cell))
    return rows


def library(srcs):
    return Library(srcs, resync=True)


# ------------------------------------------------------------------------------------------------------------- the table
def read_table(path=SPEC):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def spec_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([r[k] for k in FIELDS])
    return out.getvalue()


def other_things(paths=None):
    """(volume, thing id) of every row of the other library tables"""
    out = set()
    for p in OTHER_TABLES if paths is None else paths:
        if os.path.exists(p):
            out |= {(r['vol'], int(r['src_id'])) for r in read_table(p)}
    return out


def table_errors(rows, first=FIRST, expect=None, others=None):
    errs = []
    cs = choices()
    if expect is None:
        expect = len(cs)
    if len(rows) != expect:
        errs.append('%d rows, want %d' % (len(rows), expect))
    if [int(r['client_id']) for r in rows] != list(range(first, first + len(rows))):
        errs.append('client ids are not %d.. in order' % first)
    want = [(c['key'], c['role'], c['kind'], c['family'], c['piece'], c['vol'], str(c['src_id']), c['name']) for c in cs]
    have = [(r['key'], r['role'], r['kind'], r['family'], r['piece'], r['vol'], r['src_id'], r['name']) for r in rows]
    if have != want:
        errs.append('the rows are not the choice of the script in its order (run table --src DIR --write)')
    if len({r['name'] for r in rows}) != len(rows) or len({r['key'] for r in rows}) != len(rows):
        errs.append('a key or a name repeats')
    if len({(r['vol'], r['src_id']) for r in rows}) != len(rows):
        errs.append('a library thing is chosen twice')
    taken = other_things() if others is None else others
    for r in rows:
        if (r['vol'], int(r['src_id'])) in taken:
            errs.append('%s: thing %s of volume %s is in another library table already' % (r['key'], r['src_id'], r['vol']))
    for r in rows:
        k = r['key']
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS or r['role'] != 'waterfall' or r['family'][3:] not in SETS:
            errs.append('%s: kind %r, role %r, family %r' % (k, r['kind'], r['role'], r['family']))
            continue
        if r['cell'] not in ('32', '64'):
            errs.append('%s: the source sprite size is 32 or 64' % k)
        ph = int(r['phases'])
        if (ph > 1) != (int(r['ms']) > 0):
            errs.append('%s: a duration only with more than one phase' % k)
        toks = r['flags'].split()
        names = [t.split(':')[0] for t in toks]
        if len(set(names)) != len(names):
            errs.append('%s: a flag twice' % k)
        ground = r['kind'] in ('ground', 'void')
        if ground != (names[:1] == ['ground'] and toks[0] == 'ground:%s' % r['speed']):
            errs.append('%s: a ground and only a ground starts with ground:speed' % k)
        if ('notwalkable' in names) != (r['kind'] in ('void', 'solid')):
            errs.append('%s: only deep water and solid pieces block' % k)
        if r['kind'] == 'solid' and 'blockpath' not in names:
            errs.append('%s: a solid piece blocks the path' % k)
        if '_fall' in k and r['kind'] != 'solid':
            errs.append('%s: a fall blocks' % k)
        if otb_of(r['kind'], r['flags']) != (int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])):
            errs.append('%s: otb group, flags and top order do not follow the kind and the flags' % k)
        if int(r['otb_flags']) & ANIM:
            errs.append('%s: FLAG_ANIMATION comes from item_wire_waterfalls.csv, not from the table' % k)
        lt = [t for t in toks if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%s:%s' % (r['light_level'], r['light_color']) if int(r['light_level']) else ''):
            errs.append('%s: the light columns are the light flag' % k)
        w, h, px, py = (int(r[x]) for x in ('w', 'h', 'px', 'py'))
        if not (1 <= w <= 2 and 1 <= h <= 2 and 1 <= px <= 4 and 1 <= py <= 4 and 1 <= ph <= 32):
            errs.append('%s: size %dx%d, patterns %dx%d, phases %d' % (k, w, h, px, py, ph))
        if ground and (w, h) != (1, 1):
            errs.append('%s: water is one tile' % k)
        if not r['name'].startswith('waterfall ') or r['name'] != r['name'].lower():
            errs.append('%s: the name starts with "waterfall", lower case' % k)
        if not re.match(r'^[0-9a-f]{12}$', r['src']):
            errs.append('%s: src is 12 hex' % k)
        try:
            fmt_of(r['fmt'])
        except LibraryError:
            errs.append('%s: format %r' % (k, r['fmt']))
        if not (12 <= int(r['at']) < int(r['end'])):
            errs.append('%s: the thing starts after the header and ends after it starts' % k)
    return errs


# ------------------------------------------------------------------------------------------------------------- generated files
def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_library_waterfalls.py ids from',
             '-- client/tools/sprites/art_import/library_waterfalls.csv. Do not edit. The six waterfall sets of the owner\'s sprite',
             '-- library in client pair 116 (O942): key -> server id (client id + 4000), canvas w x h tiles, group (ground / decor),',
             '-- family (wf_<set>), piece, walk (false: the item blocks its tile), lit (it carries a light), phases.',
             '-- Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % int(rows[0]['server_id']), 'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    body = []
    for r in rows:
        group = 'ground' if r['kind'] in ('ground', 'void') else 'decor'
        parts = ['id = %d' % int(r['server_id']), 'w = %d' % int(r['w']), 'h = %d' % int(r['h']), 'group = "%s"' % group,
                 'family = "%s"' % r['family'], 'piece = "%s"' % r['piece']]
        if r['kind'] in ('void', 'solid'):
            parts.append('walk = false')
        if int(r['light_level']):
            parts.append('lit = true')
        if int(r['phases']) > 1:
            parts.append('phases = %d' % int(r['phases']))
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def wire_text(rows):
    """server/data/items/item_wire_waterfalls.csv: server, client, animation 1, no group, for every row of more than one phase"""
    lines = ['server,client,animation,group']
    for r in rows:
        if int(r['phases']) > 1:
            lines.append('%d,%d,1,' % (int(r['server_id']), int(r['client_id'])))
    return '\n'.join(lines) + '\n'


def _stale(path, text):
    cur = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else ''
    return cur != text


# ------------------------------------------------------------------------------------------------------------- commands
def library_rows_problems(lib, rows, sums):
    """every row's thing in the library: where the table says, the same sprite records, pictures by the rules and the sums"""
    errs = []
    want = rows_from_library(lib, int(rows[0]['client_id']) if rows else FIRST)
    if [[str(r[k]) for k in FIELDS] for r in want] != [[r[k] for k in FIELDS] for r in rows]:
        errs.append('the table is not the table of the library (run gen_library_waterfalls.py table --src DIR --write)')
    hs = dict(sums)
    for r in rows:
        try:
            _f, g = lib.thing(r)
        except LibraryError as e:
            errs.append(str(e))
            continue
        fr = thing_frames(lib.vol(r['vol'])[1], g)
        errs += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
        if hs.get(r['key']) != digest(fr):
            errs.append('%s: the pictures differ from the sums' % r['key'])
    return errs


def check(srcs=None, quiet=False, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE, first=FIRST, expect=None, others=None):
    say = (lambda *a: None) if quiet else print
    errs = []
    rows = read_table(spec) if os.path.exists(spec) else []
    errs += table_errors(rows, first, expect, others)
    have = read_sums(sums) if os.path.exists(sums) else []
    if [k for k, _h in have] != [r['key'] for r in rows]:
        errs.append('library_waterfalls.sums names the keys of the table in its order')
    if ids is not None and rows and _stale(ids, ids_text(rows)):
        errs.append('%s is stale (run gen_library_waterfalls.py ids)' % os.path.relpath(ids, ROOT))
    if wire is not None and rows and _stale(wire, wire_text(rows)):
        errs.append('%s is stale (run gen_library_waterfalls.py wire)' % os.path.relpath(wire, ROOT))
    if srcs and rows:
        try:
            errs += library_rows_problems(library(srcs), rows, have)
        except LibraryError as e:
            errs.append(str(e))
    for e in errs:
        print('FAIL', e)
    say('library waterfalls: %d items%s, %s' % (len(rows), ' (library read)' if srcs else '', 'OK' if not errs else
                                                '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(srcs, write, spec=SPEC, sums=SUMS, first=FIRST):
    lib = library(srcs)
    rows = rows_from_library(lib, first)
    bad, lines = [], []
    for r in rows:
        _f, g = lib.thing(r)
        fr = thing_frames(lib.vol(r['vol'])[1], g)
        bad += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
        lines.append('%s  %s\n' % (digest(fr), r['key']))
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if write:
        open(spec, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(sums, 'w', encoding='utf-8', newline='').write(''.join(lines))
        print('wrote %s and %s (%d items)' % (os.path.relpath(spec, ROOT), os.path.relpath(sums, ROOT), len(rows)))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


def cmd_gen(do_check, path, text, what):
    if do_check:
        if _stale(path, text):
            print('FAIL %s is stale (run gen_library_waterfalls.py %s)' % (os.path.relpath(path, ROOT), what))
            return 1
        print('library waterfalls %s: current' % what)
        return 0
    open(path, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(path, ROOT))
    return 0


def dups(dat, spr, srcs, log=print):
    """[(key, client id of the pair item with the same pictures)] for every chosen thing (the table is not needed): a pair item of the
    same size, patterns and phases whose every picture equals the import's"""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    lib = library(srcs)
    d, s = Dat(dat), Spr(spr)
    items = idt.parse_dat(d.data, idt.OUR_KINDS)['item']
    shape = {}
    for t in items:
        g = t.groups[0]
        if len(t.groups) == 1 and g['layers'] == 1:
            shape.setdefault((g['w'], g['h'], g['px'], g['py'], g['phases']), []).append(t)
    out = []
    rows = rows_from_library(lib)
    for r in rows:
        _f, g = lib.thing(r)
        fr = {k: iat.decoded(v) for k, v in thing_frames(lib.vol(r['vol'])[1], g).items()}
        key = (int(r['w']), int(r['h']), int(r['px']), int(r['py']), int(r['phases']))
        first = fr[(0, 0, 0)]
        for t in shape.get(key, []):
            tg = t.groups[0]
            one = pair_frames(s, tg, key[0], key[1], 1, 1, 1)[(0, 0, 0)]
            if not (one == first).all():
                continue
            if all((v == fr[k]).all() for k, v in pair_frames(s, tg, *key).items()):
                out.append((r['key'], t.id))
                log('%s (volume %s thing %s): the pair holds it as item %d' % (r['key'], r['vol'], r['src_id'], t.id))
                break
    log('dups: %d of %d chosen things are in the pair' % (len(out), len(rows)))
    return out


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        px, py = int(r['px']), int(r['py'])
        extra = 'family=%s|px=%d|py=%d' % (r['family'], px, py) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'waterfalls/%s' % r['key'], 0, 0, r['w'], r['h'], px * py, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, want_md5=None, first=FIRST, expect=EXPECT_ITEMS, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE,
          expect_rows=None, others=None):
    """pair 115 + every row appended as a new item (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    want_md5 = PAIR115_DAT_MD5 if want_md5 is None else want_md5
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 115 only (%s)' % (have, want_md5))
    if check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=first, expect=expect_rows, others=others):
        sys.exit('refused: `check --src` fails (the table, the sums or the library are not current)')
    rows = read_table(spec)
    lib = library(srcs)
    work = tempfile.mkdtemp(prefix='library_waterfalls_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'waterfalls'))
        for r in rows:
            _f, g = lib.thing(r)
            fr = thing_frames(lib.vol(r['vol'])[1], g)
            Image.fromarray(atlas_of(fr, r), 'RGBA').save(os.path.join(work, 'waterfalls', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        open(things, 'w', newline='').write(things_text(rows))
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(first), '--expect-items', str(expect), '--server-offset', str(SERVER_OFFSET)]
        old_argv = sys.argv
        sys.argv = argv
        try:
            iat.main()
        finally:
            sys.argv = old_argv
            iat._atlas.clear()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), srcs, spec=spec, first=first, sums=sums)
    for b in bad:
        print('FAIL', b)
    print('library waterfalls: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1,
                                                              '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def live(dat, spr, srcs=None, spec=SPEC, first=FIRST, sums=SUMS, log=print, assets=None):
    """the pair holds every row at its id with its size, patterns, phases and flags, and its pictures are the ones of the sums
    file; with srcs also the pixels against the library; [] = fine. Pending (no problem) while client_pair.PAIR_ASSETS is under
    PAIR and the pair has no item of this step yet."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    a = client_pair.PAIR_ASSETS if assets is None else assets
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    if a < PAIR and first not in items:
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the waterfalls come with pair %d)' % (first, a, PAIR))
        return []
    rows = read_table(spec)
    lib = library(srcs) if srcs else None
    want_sum = dict(read_sums(sums))
    bad = []
    for k, r in enumerate(rows):
        cid = first + k
        t = items.get(cid)
        if t is None or int(r['client_id']) != cid:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        w, h, px, py, ph = (int(r[x]) for x in ('w', 'h', 'px', 'py', 'phases'))
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, w, h, 1, px, py, ph):
            bad.append('%s: item %d is not one %dx%d picture of %dx%d patterns and %d phase(s)' % (r['key'], cid, w, h, px, py, ph))
            continue
        want = iat.item_flags(dict(flags=r['flags']), None)
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        got = pair_frames(s, g, w, h, px, py, ph)
        if digest(got) != want_sum.get(r['key']):
            bad.append('%s: item %d pictures differ from %s' % (r['key'], cid, os.path.basename(sums)))
        if lib is None:
            continue
        _f, sg = lib.thing(r)
        fr = thing_frames(lib.vol(r['vol'])[1], sg)
        if any(not bool((got[key] == iat.decoded(fr[key])).all()) for key in fr):
            bad.append('%s: item %d differs from the library' % (r['key'], cid))
    return bad


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    srcs = []
    while '--src' in a:
        i = a.index('--src')
        srcs.append(a[i + 1])
        del a[i:i + 2]
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    try:
        if cmd == 'check' and len(a) == 1:
            return check(srcs or None)
        if cmd == 'table' and srcs:
            return cmd_table(srcs, '--write' in a)
        if cmd == 'ids':
            return cmd_gen('--check' in a, IDS_LUA, ids_text(read_table()), 'ids')
        if cmd == 'wire':
            return cmd_gen('--check' in a, WIRE, wire_text(read_table()), 'wire')
        if cmd == 'dups' and len(a) == 3 and srcs:
            dups(a[1], a[2], srcs)
            return 0
        if cmd == 'build' and len(a) == 4 and srcs:
            return build(a[1], a[2], a[3], srcs)
        if cmd == 'live' and len(a) == 3:
            bad = live(a[1], a[2], srcs or None)
            for b in bad:
                print('FAIL', b)
            print('library waterfalls live: %d items%s, %s' % (len(read_table()), ' (library read)' if srcs else '',
                                                               'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
    except LibraryError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
