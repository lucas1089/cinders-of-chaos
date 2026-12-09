#!/usr/bin/env python3
"""Swamp, water, lava and fire pieces chosen from the owner's sprite library as client items of pair 103 (O880; client/MANIFEST.md
"Library nature (O880)", server/README.md "Library nature (O880)").

    python3 -I gen_library_nature.py check [--src DIR ...]          # CI, no library: the table rules, the sums and the ids file; with
                                                                    #   --src also every thing of the library against the table and sums
    python3 -I gen_library_nature.py table --src DIR ... [--write]  # the table art_import/library_nature.csv and library_nature.sums
    python3 -I gen_library_nature.py ids [--check]                  # -> server/data/lib/chaos_library_nature_ids.lua
    python3 -I gen_library_nature.py wire [--check]                 # -> server/data/items/item_wire_nature.csv (the animated rows)
    python3 -I gen_library_nature.py build DAT SPR OUT --src DIR ...  # pair 102 (dat md5 PAIR102_DAT_MD5) -> OUT; any other refused
    python3 -I gen_library_nature.py live DAT SPR [--src DIR ...]   # a built pair holds every row at its id (with --src: pixel for pixel;
                                                                    #   pending while client_pair.PAIR_ASSETS < 103)

The library is the owner's (held or donated, owner 2026-12-04; "Pode importar pântano, água, lava e tochas da biblioteca", owner
2026-12-06); it is never in git and never sent anywhere. The volumes are read as gen_library_realms.py (O863) reads them, with its
readers: --src folders, a volume NNN is the pair `<stem>-NNN.dat` / `<stem>-NNN.sprz` (the stem without a suffix is volume 001), the
dat parsed as data at the table offset, the sprz read as zstd chunks of plain spr records. The repository keeps the table (one row
per item: the choice, the volume and thing id, where the thing starts and ends in its dat, the flag table it was written with, src =
the first 12 hex of the sha256 of the thing's sprite records, size, patterns, phases, flags) and the sums (the sha256 of the pictures
as imported).

The choice (seen by eye on contact sheets and on 11 x 11 test plots of every border set; each thing compared frame by frame with
every item of pair 102, and the ones the pair already holds left out: the dark water and its grass bank, the wall torches, the plain
lava, the mud ground's twin, the ferns; bright blue water, the soft overlay water whose every pixel is half transparent and the sets
that lack a piece left out too; the lily pads sat on bright blue water and were dropped after the preview):
  swamp  a bog, a moss cobble, a sandy mud (8 grounds, animated), a shallow bog water and a green slime, each with its 12 edge
         pieces, roots as a second edge of the moss over the bog, black water and green water (deep, they block), a
         hanging vine and a marsh bush
  water  deep water, a cold water (they block), a rotten boardwalk (five planks, walkable: the piers of a swamp)
  lava   a magma crust, an ember crust and an ash ground with their 12 edge pieces, a cooled lava and an ember rock, the lava with
         rocks (13 tiles that join one another, animated and lit, they block: an editor brush), a red lava (the
         open lava sea), lava falls and a lava crust (lit, they block)
  fire   four braziers, a fire pit and three open flames (lit, animated)
  banner thirteen standing banners that wave
The edge pieces were matched to the planner's 12 names (n e s w, outer corners cnw cne csw cse, inner corners dnw dne dse dsw) by
the overlap of their opaque pixels with an edge band of 12 pixels, the best match first, and checked on the test plots; the ids are
fixed below (BORDERS).

What is kept of a source thing: its size, every pattern (up to 4 x 4 for a ground, 5 x 1 for the cooled lava), every phase (one
duration, the first of the thing, 100 ms when it has none), its light and minimap colour, the dat flags bottom / top / clip /
blockmissile / fullground and the ground speed. Layers are drawn into one picture, pattern z 0 only. The house rules of the art:
alpha 0, 144 or 255 only (a soft foam, glow or flame pixel is snapped: under 64 cleared, under 192 to 144, the rest 255; the colour
of a cleared pixel cleared), a lone opaque pixel inside the tile (no neighbour of 8, not on the tile's edge) dropped as a stray, and
refused: a picture drawn with every second row empty (a mesh), a loop whose last phase does not lead back to the first (the jump from
the last to the first phase at most LOOP_SLACK times the biggest step between two phases plus 4), an empty picture. The walk rule is
ours, by kind: ground (group 1, walkable), void (water and lava: a ground that blocks), border (ONTOP, top order 1), solid decor
(notwalkable, blockpath) and flat decor (walkable; a fire pit and two flames keep blockpath).

Ids: the rows appended to pair 102 (46,031 items) at client ids 46032.., server id = client id + 4000. The table's otb flags carry no
FLAG_ANIMATION: the animated rows are listed in server/data/items/item_wire_nature.csv (`wire`), which the installer applies and the
install step `naturewire` (install_idle_loops.py --gate PAIR_LIBRARY_NATURE) follows, and check_item_wire.py --table-check holds to
the dat (the torch bug V43: an animated thing on a node without the flag cuts the map packet short).
Server step: server/tools/install_library_nature.py (install_all step `librarynature`, behind client_pair.PAIR_LIBRARY_NATURE = 103);
the area generator: areagen_config.lua `nature` (themes swamp_bog, lava_field); the map editor brushes: gen_editor_brushes.py.
Needs numpy and Pillow (the fx venv of CI) and, for --src, zstandard.
"""
import csv
import hashlib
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
import gen_library_realms as R  # noqa: E402  (the library readers of O863)
from gen_library_realms import (Library, LibraryError, Bad, parse_thing, fmt_of, fmt_text, src_digest, digest,  # noqa: E402
                                pair_frames, atlas_of, md5_of, lua_str, read_sums, volume_files)

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'library_nature.csv')
SUMS = os.path.join(ART, 'library_nature.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_library_nature_ids.lua')
WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_nature.csv')

PAIR = 103                    # client_pair.PAIR_LIBRARY_NATURE
PAIR102_DAT_MD5 = 'f757d780682c692736929f3567747e6f'   # pair 102: pair 101 (slash fx, O878) + the restored art items (O879)
EXPECT_ITEMS = 46031          # the items of pair 102
FIRST = 46032
SERVER_OFFSET = 4000
CELL = 32
DEFAULT_MS = 100
LOOP_SLACK = 1.5

SOLID, MISSILE, PATH, ONTOP, ANIM = 1, 2, 4, 1 << 13, 1 << 24
KINDS = ('ground', 'void', 'border', 'solid', 'flat')
ROLES = ('swamp', 'water', 'lava', 'fire', 'banner')
COPY_FLAGS = ('bottom', 'top', 'clip', 'blockmissile', 'fullground')
BORDER_NAMES = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
FIELDS = ['key', 'role', 'kind', 'family', 'piece', 'vol', 'src_id', 'at', 'end', 'fmt', 'client_id', 'server_id', 'name', 'w',
          'h', 'px', 'py', 'phases', 'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color',
          'src']


def _r(a, b):
    return list(range(a, b + 1))


# (family, role, kind, words of the name, [(volume, thing id), ...]); keys family_a, family_b, ...
CHOICE = [
    # ---- the swamp: grounds (the bog, moss, mud, bog water and slime have edge sets below)
    ('nat_bog', 'swamp', 'ground', 'bog', [('009', 3668)]),
    ('nat_moss', 'swamp', 'ground', 'moss cobble', [('003', 19069)]),
    ('nat_mud', 'swamp', 'ground', 'mud', [('003', i) for i in (39821, 39822, 39823, 39824, 39825, 39826, 39828, 39829)]),
    ('nat_bogwater', 'swamp', 'ground', 'bog water', [('009', 4160), ('009', 4173)]),
    ('nat_slime', 'swamp', 'ground', 'slime', [('001', 4209), ('001', 4210), ('001', 4211)]),
    ('nat_blackwater', 'swamp', 'void', 'black water', [('009', i) for i in _r(3520, 3529)]),
    ('nat_greenwater', 'swamp', 'void', 'green water', [('001', i) for i in _r(16484, 16488)]),
    # ---- the swamp: decoration
    ('nat_vine', 'swamp', 'solid', 'hanging vine', [('010', 6100)]),
    ('nat_bush', 'swamp', 'flat', 'marsh bush', [('010', 6102)]),
    # ---- water
    ('nat_deepwater', 'water', 'void', 'deep water', [('001', 24515)]),
    ('nat_coldwater', 'water', 'void', 'cold water', [('010', 5033), ('010', 5034)]),
    ('nat_boardwalk', 'water', 'ground', 'rotten boardwalk', [('009', i) for i in _r(3872, 3876)]),
    # ---- lava: grounds (the magma crust, the ember crust and the ash have edge sets below)
    ('nat_magma', 'lava', 'ground', 'magma crust', [('009', 4608)]),
    ('nat_crust', 'lava', 'ground', 'ember crust', [('010', 6488)]),
    ('nat_ash', 'lava', 'ground', 'ash', [('009', 3682)]),
    ('nat_cooled', 'lava', 'ground', 'cooled lava', [('001', 7360)]),
    ('nat_ember', 'lava', 'ground', 'ember rock', [('005', 17161)]),
    ('nat_lava', 'lava', 'void', 'molten', [('001', i) for i in _r(7361, 7373)]),
    ('nat_redlava', 'lava', 'void', 'red molten', [('005', 14558)]),
    # ---- lava: decoration
    ('nat_lavafall', 'lava', 'solid', 'fall', [('001', i) for i in _r(7381, 7386) + _r(13739, 13741)]),
    ('nat_lavacrust', 'lava', 'solid', 'crust slab', [('001', i) for i in _r(13736, 13738)]),
    # ---- fire
    ('nat_brazier', 'fire', 'solid', 'brazier', [('001', 22920), ('001', 23005), ('001', 23006), ('001', 23467)]),
    ('nat_firepit', 'fire', 'flat', 'pit', [('001', 11659)]),
    ('nat_flame', 'fire', 'flat', 'open flame', [('001', i) for i in _r(13940, 13942)]),
    # ---- banners
    ('nat_banner', 'banner', 'solid', 'standard', [('003', i) for i in (28456, 28459, 28460, 28461, 28462, 28463, 28464, 28465,
                                                                        28468, 28469, 28470, 28471, 28472)]),
]

# (family, set, words, volume, {planner name: thing id}); the rows follow the family's grounds in the table
BORDERS = [
    ('nat_bog', 'edge', 'bog edge', '009', {'n': 3669, 'e': 3670, 's': 3671, 'w': 3672, 'cnw': 3673, 'cne': 3674, 'csw': 3675,
                                           'cse': 3676, 'dnw': 3677, 'dne': 3678, 'dse': 3680, 'dsw': 3679}),
    ('nat_moss', 'edge', 'moss edge', '003', {'n': 19070, 'e': 19071, 's': 19072, 'w': 19073, 'cnw': 19074, 'cne': 19075,
                                             'csw': 19076, 'cse': 19077, 'dnw': 19078, 'dne': 19079, 'dse': 19081, 'dsw': 19080}),
    ('nat_moss', 'roots', 'root edge', '004', {'n': 29822, 'e': 29823, 's': 29821, 'w': 29824, 'cnw': 29828, 'cne': 29827,
                                              'csw': 29826, 'cse': 29825, 'dnw': 29832, 'dne': 29831, 'dse': 29829, 'dsw': 29830}),
    ('nat_mud', 'edge', 'mud edge', '003', {'n': 39830, 'e': 39833, 's': 39831, 'w': 39832, 'cnw': 39837, 'cne': 39836,
                                           'csw': 39835, 'cse': 39834, 'dnw': 39840, 'dne': 39841, 'dse': 39839, 'dsw': 39838}),
    ('nat_bogwater', 'edge', 'bog water edge', '009', {'n': 4161, 'e': 4162, 's': 4163, 'w': 4164, 'cnw': 4165, 'cne': 4166,
                                                      'csw': 4167, 'cse': 4168, 'dnw': 4169, 'dne': 4170, 'dse': 4172, 'dsw': 4171}),
    ('nat_slime', 'edge', 'slime edge', '001', {'n': 4212, 'e': 4213, 's': 4214, 'w': 4215, 'cnw': 4220, 'cne': 4221,
                                               'csw': 4222, 'cse': 4223, 'dnw': 4216, 'dne': 4217, 'dse': 4219, 'dsw': 4218}),
    ('nat_magma', 'edge', 'magma crust edge', '009', {'n': 4616, 'e': 4610, 's': 4612, 'w': 4614, 'cnw': 4613, 'cne': 4611,
                                                     'csw': 4615, 'cse': 4609, 'dnw': 4620, 'dne': 4619, 'dse': 4617, 'dsw': 4618}),
    ('nat_crust', 'edge', 'ember crust edge', '010', {'n': 6489, 'e': 6490, 's': 6491, 'w': 6492, 'cnw': 6495, 'cne': 6496,
                                                     'csw': 6494, 'cse': 6493, 'dnw': 6500, 'dne': 6499, 'dse': 6497, 'dsw': 6498}),
    ('nat_ash', 'edge', 'ash edge', '009', {'n': 3683, 'e': 3684, 's': 3685, 'w': 3686, 'cnw': 3687, 'cne': 3688, 'csw': 3689,
                                           'cse': 3690, 'dnw': 3691, 'dne': 3692, 'dse': 3694, 'dsw': 3693}),
]


def choices():
    """the chosen things in table order: dicts of key, role, kind, family, piece, name, vol, src_id"""
    out = []
    for fam, role, kind, words, things in CHOICE:
        for k, (vol, tid) in enumerate(things):
            letter = 'abcdefghijklmnop'[k]
            out.append(dict(key='%s_%s' % (fam, letter), role=role, kind=kind, family=fam, piece=letter, vol=vol, src_id=tid,
                            name='%s %s %s' % (role, words, letter)))
        for bfam, bset, bwords, bvol, ids in BORDERS:
            if bfam != fam:
                continue
            for nm in BORDER_NAMES:
                out.append(dict(key='%s_%s_%s' % (bfam, bset, nm), role=role, kind='border', family=bfam,
                                piece='%s_%s' % (bset, nm), vol=bvol, src_id=ids[nm], name='%s %s %s' % (role, bwords, nm)))
    return out


# ------------------------------------------------------------------------------------------------------------- pictures
def prepare(a):
    """alpha 0 / 144 / 255 (under 64 cleared, under 192 to 144), no colour under a cleared pixel, a lone opaque pixel inside the
    tile (no neighbour of 8, not on the canvas edge) dropped"""
    a = np.array(a, dtype=np.uint8, copy=True)
    al = a[..., 3]
    out = np.where(al < 64, 0, np.where(al < 192, 144, 255)).astype(np.uint8)
    a[..., 3] = out
    a[out == 0] = 0
    on = out > 0
    p = np.pad(on, 1)
    nb = sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
             for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0))
    lone = on & (nb == 0)
    lone[0, :] = lone[-1, :] = False
    lone[:, 0] = lone[:, -1] = False
    a[lone] = 0
    return a


def thing_frames(sprz, g):
    """{(pattern x, pattern y, phase): w x h tile picture} of group g, layers drawn into one (source alpha over), pattern z 0, then
    the house rules (prepare)"""
    w, h, L, px, py, pz, ph, sp, _d = g
    if sprz.cell != CELL:
        raise LibraryError('a volume of %d px sprites: this step takes %d px volumes only' % (sprz.cell, CELL))
    out = {}
    for f in range(ph):
        for y in range(py):
            for x in range(px):
                img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
                for layer in range(L):
                    for hy in range(h):
                        for wx in range(w):
                            k = ((((((f * pz) * py + y) * px + x) * L + layer) * h + hy) * w + wx)
                            sid = sp[k] if k < len(sp) else 0
                            if not sid:
                                continue
                            s = sprz.sprite(sid)
                            oy, ox = (h - 1 - hy) * CELL, (w - 1 - wx) * CELL
                            m = s[..., 3] > 0
                            img[oy:oy + CELL, ox:ox + CELL][m] = s[m]
                out[(x, y, f)] = prepare(img)
    return out


def mesh(a):
    """a picture drawn with every second row empty: inside its drawn rows, empty rows between two drawn ones are 30 % or more"""
    rows = (a[..., 3] > 0).any(axis=1)
    idx = np.nonzero(rows)[0]
    if len(idx) < 5:
        return False
    r = rows[idx[0]:idx[-1] + 1]
    gaps = sum(1 for i in range(1, len(r) - 1) if not r[i] and r[i - 1] and r[i + 1])
    return gaps >= max(3, 0.3 * len(r))


def loop_jump(frames, px, py, ph):
    """(jump from the last phase to the first, biggest step between two phases), mean abs difference over the patterns"""
    def d(a, b):
        return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
    if ph < 2:
        return 0.0, 0.0
    steps, jump = [], 0.0
    for y in range(py):
        for x in range(px):
            for f in range(ph - 1):
                steps.append(d(frames[(x, y, f)], frames[(x, y, f + 1)]))
            jump = max(jump, d(frames[(x, y, ph - 1)], frames[(x, y, 0)]))
    return jump, max(steps)


def picture_problems(frames, row):
    out = []
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    px, py, ph = int(row['px']), int(row['py']), int(row['phases'])
    if len(frames) != px * py * ph:
        out.append('%d pictures, want %d' % (len(frames), px * py * ph))
        return out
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
def dat_flags(kind, flags, speed):
    """our dat flags of a row (10.98 names) from its kind and the source thing's flags"""
    out = []
    if kind in ('ground', 'void'):
        out.append('ground:%d' % speed)
    for nm in COPY_FLAGS:
        if flags.get(nm) and not (nm == 'fullground' and kind not in ('ground', 'void')):
            out.append(nm)
    if kind == 'void':
        out.append('notwalkable')
    if kind in ('border', 'solid', 'flat'):
        out.append('notmoveable')
    if kind == 'solid':
        out += ['notwalkable', 'blockpath']
    elif kind == 'flat' and flags.get('blockpath'):
        out.append('blockpath')
    if flags.get('light'):
        out.append('light:%d:%d' % tuple(flags['light']))
    if isinstance(flags.get('minimap'), int):
        out.append('minimap:%d' % flags['minimap'])
    return ' '.join(out)


def otb_of(kind, flags_text):
    """(group, otb flags, top order) of a row from its kind and its dat flags; FLAG_ANIMATION comes from the wire table"""
    toks = {t.split(':')[0] for t in flags_text.split()}
    group = 1 if kind in ('ground', 'void') else 0
    f, top = 0, 0
    if kind == 'border':
        f, top = ONTOP, 1
    elif 'top' in toks:
        f, top = ONTOP, 3
    elif 'bottom' in toks and group == 0:
        f, top = ONTOP, 2
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    if 'blockmissile' in toks:
        f |= MISSILE
    return group, f, top


def row_of(c, cid, at, end, fmt, flags, g, src):
    w, h, _L, px, py, _pz, ph = g[:7]
    durs = g[8]
    ms = (max(50, int(durs[0])) if durs else DEFAULT_MS) if ph > 1 else 0
    speed = int(flags.get('ground') or 100) if c['kind'] in ('ground', 'void') else 0
    fl = dat_flags(c['kind'], flags, speed)
    grp, of, top = otb_of(c['kind'], fl)
    ll, lc = (tuple(flags['light']) if flags.get('light') else (0, 0))
    return dict(c, client_id=cid, server_id=cid + SERVER_OFFSET, at=at, end=end, fmt=fmt_text(fmt), w=w, h=h, px=px, py=py,
                phases=ph, ms=ms, flags=fl, otb_group=grp, otb_flags=of, top_order=top, speed=speed, light_level=ll,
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
        rows.append(row_of(c, first + k, at, end, fmt, flags, groups[0], src_digest(sprz, groups[0])))
    return rows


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


def table_errors(rows, first=FIRST, expect=None):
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
    for r in rows:
        k = r['key']
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS or r['role'] not in ROLES:
            errs.append('%s: kind %r, role %r' % (k, r['kind'], r['role']))
            continue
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
            errs.append('%s: only the void and solid decor block' % k)
        if r['kind'] == 'solid' and 'blockpath' not in names:
            errs.append('%s: solid decor blocks the path' % k)
        if otb_of(r['kind'], r['flags']) != (int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])):
            errs.append('%s: otb group, flags and top order do not follow the kind and the flags' % k)
        if int(r['otb_flags']) & ANIM:
            errs.append('%s: FLAG_ANIMATION comes from item_wire_nature.csv, not from the table' % k)
        lt = [t for t in toks if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%s:%s' % (r['light_level'], r['light_color']) if int(r['light_level']) else ''):
            errs.append('%s: the light columns are the light flag' % k)
        w, h, px, py = (int(r[x]) for x in ('w', 'h', 'px', 'py'))
        if not (1 <= w <= 3 and 1 <= h <= 3 and 1 <= px <= 5 and 1 <= py <= 4 and 1 <= ph <= 32):
            errs.append('%s: size %dx%d, patterns %dx%d, phases %d' % (k, w, h, px, py, ph))
        if ground and (w, h) != (1, 1) or r['kind'] == 'border' and (w, h) != (1, 1):
            errs.append('%s: a floor or border piece is one tile' % k)
        if not r['name'].startswith(r['role'] + ' ') or r['name'] != r['name'].lower():
            errs.append('%s: the name starts with its role, lower case' % k)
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
    lines = ['-- Generated by client/tools/sprites/gen_library_nature.py ids from client/tools/sprites/art_import/library_nature.csv.',
             '-- Do not edit. The swamp, water, lava and fire pieces of the owner\'s sprite library in client pair 103 (O880): key ->',
             '-- server id (client id + 4000), canvas w x h tiles, group (ground / border / decor), family (nat_*), piece, walk',
             '-- (false: the item blocks its tile), lit (it carries a light), phases. Read by server/tests/areagen_nature_test.lua',
             '-- against areagen_config.lua `nature`. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % int(rows[0]['server_id']), 'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    body = []
    for r in rows:
        group = {'ground': 'ground', 'void': 'ground', 'border': 'border'}.get(r['kind'], 'decor')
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
    """server/data/items/item_wire_nature.csv: server, client, animation 1, no group, for every row of more than one phase"""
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
        errs.append('the table is not the table of the library (run gen_library_nature.py table --src DIR --write)')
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


def check(srcs=None, quiet=False, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE, first=FIRST, expect=None):
    say = (lambda *a: None) if quiet else print
    errs = []
    rows = read_table(spec) if os.path.exists(spec) else []
    errs += table_errors(rows, first, expect)
    have = read_sums(sums) if os.path.exists(sums) else []
    if [k for k, _h in have] != [r['key'] for r in rows]:
        errs.append('library_nature.sums names the keys of the table in its order')
    if ids is not None and rows and _stale(ids, ids_text(rows)):
        errs.append('%s is stale (run gen_library_nature.py ids)' % os.path.relpath(ids, ROOT))
    if wire is not None and rows and _stale(wire, wire_text(rows)):
        errs.append('%s is stale (run gen_library_nature.py wire)' % os.path.relpath(wire, ROOT))
    if srcs and rows:
        try:
            errs += library_rows_problems(Library(srcs), rows, have)
        except LibraryError as e:
            errs.append(str(e))
    for e in errs:
        print('FAIL', e)
    say('library nature: %d items%s, %s' % (len(rows), ' (library read)' if srcs else '', 'OK' if not errs else
                                            '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(srcs, write, spec=SPEC, sums=SUMS, first=FIRST):
    lib = Library(srcs)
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
            print('FAIL %s is stale (run gen_library_nature.py %s)' % (os.path.relpath(path, ROOT), what))
            return 1
        print('library nature %s: current' % what)
        return 0
    open(path, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(path, ROOT))
    return 0


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        px, py = int(r['px']), int(r['py'])
        extra = 'family=%s|px=%d|py=%d' % (r['family'], px, py) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'nature/%s' % r['key'], 0, 0, r['w'], r['h'], px * py, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, want_md5=None, first=FIRST, expect=EXPECT_ITEMS, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE,
          expect_rows=None):
    """pair 102 + every row appended as a new item (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    want_md5 = PAIR102_DAT_MD5 if want_md5 is None else want_md5
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 102 only (%s)' % (have, want_md5))
    if check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=first, expect=expect_rows):
        sys.exit('refused: `check --src` fails (the table, the sums or the library are not current)')
    rows = read_table(spec)
    lib = Library(srcs)
    work = tempfile.mkdtemp(prefix='library_nature_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'nature'))
        for r in rows:
            _f, g = lib.thing(r)
            fr = thing_frames(lib.vol(r['vol'])[1], g)
            Image.fromarray(atlas_of(fr, r), 'RGBA').save(os.path.join(work, 'nature', r['key'] + '.png'))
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
    print('library nature: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1,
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
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the library nature comes with pair %d)' % (first, a, PAIR))
        return []
    rows = read_table(spec)
    lib = Library(srcs) if srcs else None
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
        if cmd == 'build' and len(a) == 4 and srcs:
            return build(a[1], a[2], a[3], srcs)
        if cmd == 'live' and len(a) == 3:
            bad = live(a[1], a[2], srcs or None)
            for b in bad:
                print('FAIL', b)
            print('library nature live: %d items%s, %s' % (len(read_table()), ' (library read)' if srcs else '',
                                                           'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
    except LibraryError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
