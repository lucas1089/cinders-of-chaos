#!/usr/bin/env python3
"""The Sky and Hell floors and decoration chosen from the owner's sprite library as client items of pair 98 (O863; client/MANIFEST.md
"Library realms (O863)", server/README.md "Library realms (O863)").

    python3 -I gen_library_realms.py check [--src DIR ...]          # CI, no library: the table rules, the sums and the ids file; with
                                                                    #   --src also every thing of the library against the table and sums
    python3 -I gen_library_realms.py table --src DIR ... [--write]  # the table art_import/library_realms.csv and library_realms.sums
    python3 -I gen_library_realms.py ids [--check]                  # -> server/data/lib/chaos_library_realms_ids.lua
    python3 -I gen_library_realms.py build DAT SPR OUT --src DIR ...  # pair 97 (dat md5 PAIR97_DAT_MD5) -> OUT; any other refused
    python3 -I gen_library_realms.py live DAT SPR [--src DIR ...]   # a built pair holds every row at its id (with --src: pixel for pixel)

The library is the owner's (held or donated, owner 2026-12-04); it is never in git and never sent anywhere. This script reads it
from the folders given with --src on the machine that builds the pair: a volume NNN is the pair of files with the same stem,
`<stem>.dat` and `<stem>.sprz` (the sprites of a volume may lie in another --src folder than its dat), the stem ending in `-NNN`;
the one stem without such an ending is volume 001. Nothing in the folders is run: the dat is parsed as data (one thing at the
offset of the table) and the sprz is read as zstd chunks of plain spr records. The repository keeps the table (one row per item:
the choice, the volume and thing id it comes from, where the thing starts and ends in its dat and the flag table it was written
with, src = the first 12 hex of the sha256 of the thing's sprite records, size, patterns, phases, flags) and the sums (the sha256
of the pictures as imported).

The choice is the set the owner approved in the area previews of 2026-12-04 (v7, "Aprovado"):
  Sky   nine floors: misted white marble, cracked plaza stone, white marble with gold filigree (the temple), a holy gold mosaic,
        radiant gold blocks, blood-veined marble, a torn floor, gold plate (the roads), cloud stone; decoration: ruined marble
        walls, carved ivory walls, a fallen white column, marble blocks, gold piles, a holy fountain, banners, a gold obelisk, a
        sun idol, angel reliefs, a gold disc, great white feathers, cloud puffs and a holy wisp. The O857 pieces (the void, its
        faces, pillars, angels, blood, feathers, the halo and the altar) stay where they are (pair 97, gen_ruined_heaven.py).
  Hell  ten floors: lava (the sea; it blocks, like the O857 void), lava cobble with its 12 border pieces, cracked rock, a vein
        web, red obsidian, a bone floor, gore, blood lotus, a forge grate, thorns; decoration: dead trees, rock spikes, boulders,
        blood, vines, bone heaps, tombs, a torture wheel, a thorn bush, pyres, roots, a gate glow, flames, caltrops, smoke, a
        dragon skeleton, a blood spire, a blood crystal, a thorn spike, a lava splash, a skull pile, a tormented orb, a coffin,
        a blood altar and a demon seal.
The lava cobble's border pieces were matched to the planner's 12 names by the overlap of their opaque pixels with an edge band
of 12 pixels (n e s w, outer corners cnw cne csw cse, inner corners dnw dne dse dsw), the best match first; the ids are fixed below.

What is kept of a source thing: its size, every pattern (up to 4 x 4 for a ground), every phase (one duration, the first of the
thing, 100 ms when it has none), its light and minimap colour, the dat flags bottom / top / clip / blockmissile / fullground and
the ground speed. Layers are drawn into one picture, pattern z 0 only; the alpha is cut at 128 (hard alpha) and the colour of a
transparent pixel cleared. The walk rule is ours, by kind: ground (group 1, walkable even where the source was a sky that blocks),
void (the lava: a ground that blocks, SOLID), border (ONTOP, top order 1), solid decor (notwalkable, blockpath: everything
that stands up, also where the source let a player walk through a 3 x 3 obelisk) and flat decor (walkable; a flame, a gate glow
and an orb keep blockpath).

Ids: the rows appended to pair 97 (45,378 items) at client ids 45379.., server id = client id + 4000 (the decor flames rule).
Server step: server/tools/install_library_realms.py (install_all step `libraryrealms`, behind client_pair.PAIR_LIBRARY_REALMS =
98); the area generator: areagen_config.lua `realms` (themes sky_heaven, hell_pit). Needs numpy and Pillow (the fx venv of CI) and,
for --src, zstandard.
"""
import csv
import hashlib
import io
import os
import re
import shutil
import struct
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from datspr import TABLES, _DATA, DEFAULT_EXTRA  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'library_realms.csv')
SUMS = os.path.join(ART, 'library_realms.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_library_realms_ids.lua')

PAIR = 98                     # client_pair.PAIR_LIBRARY_REALMS
PAIR97_DAT_MD5 = 'dd2e417b2d939804f61adf1480388e97'   # the pair 97 build (gen_ruined_heaven.py build on pair 96)
EXPECT_ITEMS = 45378          # the items of pair 97
FIRST = 45379
SERVER_OFFSET = 4000
CELL = 32
RESYNC_SPAN, RESYNC_DEPTH = 300000, 5   # walk(resync=True): how far to look for the next thing, how many must parse after it
CELL_SAMPLES = 400     # records read to tell a 64 px volume from a 32 px one (Sprz.detect_cell)
DEFAULT_MS = 100

SOLID, MISSILE, PATH, ONTOP, ANIM = 1, 2, 4, 1 << 13, 1 << 24
KINDS = ('ground', 'void', 'border', 'solid', 'flat')
COPY_FLAGS = ('bottom', 'top', 'clip', 'blockmissile', 'fullground')
BORDER_NAMES = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
FIELDS = ['key', 'role', 'kind', 'family', 'piece', 'vol', 'src_id', 'at', 'end', 'fmt', 'client_id', 'server_id', 'name', 'w',
          'h', 'px', 'py', 'phases', 'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color',
          'src']

# (family, role, kind, words of the name, [(volume, thing id), ...]); a family of one role, keys family_a, family_b, ...
CHOICE = [
    # ---- the Sky: floors
    ('heaven_marble', 'sky', 'ground', 'misted marble', [('004', 43189), ('004', 43212)]),
    ('heaven_plaza', 'sky', 'ground', 'cracked plaza stone', [('005', 8241)]),
    ('heaven_temple', 'sky', 'ground', 'gilded marble', [('001', 16391), ('001', 16392), ('001', 16398)]),
    ('heaven_holy', 'sky', 'ground', 'holy mosaic', [('010', 4709), ('010', 4711)]),
    ('heaven_light', 'sky', 'ground', 'radiant gold block', [('004', 45900), ('004', 45901), ('004', 45903)]),
    ('heaven_blood', 'sky', 'ground', 'blood veined marble', [('001', 22685), ('001', 22683)]),
    ('heaven_fissure', 'sky', 'ground', 'torn floor', [('001', 22554)]),
    ('heaven_gold', 'sky', 'ground', 'gold plate', [('008', 320)]),
    ('heaven_cloud', 'sky', 'ground', 'cloud stone', [('004', 43200)]),
    # ---- the Sky: decoration
    ('heaven_mwall', 'sky', 'solid', 'ruined marble wall', [('004', 35110), ('004', 35139), ('004', 35138), ('004', 35136)]),
    ('heaven_ornwall', 'sky', 'solid', 'carved ivory wall', [('003', 10035), ('003', 10038), ('003', 10026)]),
    ('heaven_column', 'sky', 'solid', 'fallen white column', [('003', 28895)]),
    ('heaven_blocks', 'sky', 'solid', 'marble blocks', [('004', 39397), ('004', 39399)]),
    ('heaven_goldpile', 'sky', 'solid', 'gold pile', [('004', 45017), ('004', 45019)]),
    ('heaven_fountain', 'sky', 'solid', 'holy fountain', [('001', 13879)]),
    ('heaven_banner', 'sky', 'solid', 'banner', [('004', 17557), ('004', 17560)]),
    ('heaven_obelisk', 'sky', 'solid', 'gold obelisk', [('004', 1856)]),
    ('heaven_sun', 'sky', 'solid', 'sun idol', [('004', 15423)]),
    ('heaven_relief', 'sky', 'solid', 'angel relief', [('004', 50052), ('004', 50053)]),
    ('heaven_disc', 'sky', 'solid', 'gold disc', [('004', 50070)]),
    ('heaven_feather', 'sky', 'flat', 'great white feather', [('009', 5929), ('009', 5930)]),
    ('heaven_cloudpuff', 'sky', 'flat', 'cloud puff', [('004', 32904), ('004', 32905), ('003', 13270)]),
    ('heaven_wisp', 'sky', 'flat', 'holy wisp', [('004', 37175)]),
    # ---- Hell: floors
    ('hell_lava', 'hell', 'void', 'lava', [('001', 24120)]),
    ('hell_base', 'hell', 'ground', 'lava cobble', [('004', 34102)]),
    ('hell_crack', 'hell', 'ground', 'cracked rock', [('001', 22557)]),
    ('hell_net', 'hell', 'ground', 'vein web', [('001', 22592)]),
    ('hell_obsidian', 'hell', 'ground', 'red obsidian', [('010', 4654)]),
    ('hell_bone', 'hell', 'ground', 'bone floor', [('001', 22699)]),
    ('hell_gore', 'hell', 'ground', 'gore floor', [('001', 22731)]),
    ('hell_lotus', 'hell', 'ground', 'blood lotus floor', [('001', 22763)]),
    ('hell_forge', 'hell', 'ground', 'forge grate', [('001', 22611)]),
    ('hell_thorn', 'hell', 'ground', 'thorn floor', [('001', 22853)]),
    # ---- Hell: decoration
    ('hell_tree', 'hell', 'solid', 'dead tree', [('001', i) for i in range(13317, 13324)]),
    ('hell_spike', 'hell', 'solid', 'rock spike', [('001', i) for i in range(13512, 13517)]),
    ('hell_boulder', 'hell', 'solid', 'smouldering boulder', [('009', 3643), ('009', 3644)]),
    ('hell_bones', 'hell', 'solid', 'bone heap', [('009', i) for i in range(3621, 3627)]),
    ('hell_tomb', 'hell', 'solid', 'tomb', [('009', i) for i in (3630, 3631, 3634, 3636, 3638)]),
    ('hell_wheel', 'hell', 'solid', 'torture wheel', [('009', 3641)]),
    ('hell_thornbush', 'hell', 'solid', 'thorn bush', [('009', 3642)]),
    ('hell_pyre', 'hell', 'solid', 'burning pyre', [('009', 3657), ('009', 3658)]),
    ('hell_root', 'hell', 'solid', 'root', [('009', 3659), ('009', 3665)]),
    ('hell_caltrop', 'hell', 'solid', 'iron caltrops', [('009', 3698), ('009', 3699), ('009', 3700)]),
    ('hell_dragon', 'hell', 'solid', 'dragon skeleton', [('003', 16017)]),
    ('hell_spire', 'hell', 'solid', 'blood spire', [('004', 33493)]),
    ('hell_crystal', 'hell', 'solid', 'blood crystal', [('003', 9703)]),
    ('hell_tspike', 'hell', 'solid', 'thorn spike', [('003', 12961)]),
    ('hell_splash', 'hell', 'solid', 'lava splash', [('004', 31368)]),
    ('hell_skull', 'hell', 'solid', 'skull pile', [('006', 1775)]),
    ('hell_coffin', 'hell', 'solid', 'coffin', [('006', 442)]),
    ('hell_altar', 'hell', 'solid', 'blood altar', [('006', 562)]),
    ('hell_blood', 'hell', 'flat', 'blood pool', [('009', 3608), ('009', 3609), ('009', 3610)]),
    ('hell_vine', 'hell', 'flat', 'blood vine', [('009', 3611), ('009', 3612)]),
    ('hell_gate', 'hell', 'flat', 'gate glow', [('009', 3660)]),
    ('hell_flame', 'hell', 'flat', 'flame', [('009', 3666), ('009', 3667)]),
    ('hell_smoke', 'hell', 'flat', 'sulphur smoke', [('009', 3701), ('009', 3702)]),
    ('hell_orb', 'hell', 'flat', 'tormented orb', [('005', 5847)]),
    ('hell_seal', 'hell', 'flat', 'demon seal', [('001', 17757)]),
]
# the lava cobble's border pieces (volume 004), planner name -> thing id; drawn over a lower hell floor (the lava, the patches)
BORDER = ('hell_base', 'lava cobble edge', '004', {'n': 34103, 'e': 34090, 's': 34089, 'w': 34106, 'cnw': 34098, 'cne': 34099,
                                                    'csw': 34097, 'cse': 34096, 'dnw': 34095, 'dne': 34113, 'dse': 34092,
                                                    'dsw': 34093})
BORDER_AFTER = 'hell_base'    # the border rows follow the lava cobble ground in the table


class LibraryError(Exception):
    pass


def choices():
    """the chosen things in table order: dicts of key, role, kind, family, piece, name, vol, src_id"""
    out = []
    for fam, role, kind, words, things in CHOICE:
        for k, (vol, tid) in enumerate(things):
            letter = 'abcdefghijklmnop'[k]
            out.append(dict(key='%s_%s' % (fam, letter), role=role, kind=kind, family=fam, piece=letter, vol=vol, src_id=tid,
                            name='%s realm %s %s' % ('heaven' if role == 'sky' else 'hell', words, letter)))
        if fam == BORDER_AFTER:
            bfam, bwords, bvol, ids = BORDER
            for nm in BORDER_NAMES:
                out.append(dict(key='%s_edge_%s' % (bfam, nm), role='hell', kind='border', family=bfam, piece='edge_' + nm,
                                vol=bvol, src_id=ids[nm], name='hell realm %s %s' % (bwords, nm)))
    return out


# ------------------------------------------------------------------------------------------------------------- the library
def volume_files(srcs, vol):
    """(dat path, sprz path) of volume vol in the --src folders"""
    def vol_of(stem):
        m = re.search(r'-(\d{3})$', stem)
        return m.group(1) if m else '001'
    dat = sprz = None
    for d in srcs:
        for name in sorted(os.listdir(d)):
            stem, ext = os.path.splitext(name)
            if vol_of(stem) != vol:
                continue
            if ext == '.dat' and dat is None:
                dat = os.path.join(d, name)
            elif ext == '.sprz' and sprz is None:
                sprz = os.path.join(d, name)
    if not dat or not sprz:
        raise LibraryError('volume %s: no .dat and .sprz pair in the --src folders' % vol)
    return dat, sprz


def flag_table(name):
    tab = dict(TABLES[name])
    kinds = dict(_DATA)
    for b, k in DEFAULT_EXTRA.items():
        tab[b] = 'x%d' % b
        kinds['x%d' % b] = k
    return tab, kinds


_TABS = {t: flag_table(t) for t in ('new', 'old')}
FORMATS = [(t, a, u, g) for t in ('new', 'old') for a in (True, False) for u in (True, False) for g in (False, True)]


def fmt_text(f):
    return '%s-a%d-u%d-g%d' % (f[0], f[1], f[2], f[3])


def fmt_of(text):
    m = re.match(r'^(new|old)-a([01])-u([01])-g([01])$', text or '')
    if not m:
        raise LibraryError('format %r' % text)
    return (m.group(1), m.group(2) == '1', m.group(3) == '1', m.group(4) == '1')


class Bad(Exception):
    pass


def parse_thing(d, pos, fmt):
    """(end, flags, groups) of the thing that starts at pos, written in format fmt (flag table, animator, u32 sprite ids, frame
    groups); groups: (w, h, layers, px, py, pz, phases, sprite ids, durations or None)"""
    tab, kinds = _TABS[fmt[0]]
    anim, u32, grp = fmt[1], fmt[2], fmt[3]
    flags = {}
    n = len(d)
    try:
        while True:
            if pos >= n:
                raise Bad('eof')
            b = d[pos]
            pos += 1
            if b == 0xFF:
                break
            nm = tab.get(b)
            if nm is None:
                raise Bad('flag %d' % b)
            k = kinds.get(nm)
            if k is None:
                flags[nm] = True
            elif k == 'u16':
                flags[nm] = struct.unpack_from('<H', d, pos)[0]
                pos += 2
            elif k == 'u16x2':
                flags[nm] = struct.unpack_from('<HH', d, pos)
                pos += 4
            elif k[0] == 'b':
                pos += int(k[1:])
                flags[nm] = True
            elif k == 'c16':
                pos += 1 + 16 * d[pos]
                flags[nm] = True
            elif k == 'market':
                ln = struct.unpack_from('<HHHH', d, pos)[3]
                pos += 8
                if ln > 200:
                    raise Bad('market')
                pos += ln + 4
                flags[nm] = True
        ng = 1
        if grp:
            ng = d[pos]
            pos += 1
            if not 1 <= ng <= 3:
                raise Bad('groups')
        groups = []
        for _g in range(ng):
            if grp:
                pos += 1
            w, h = d[pos], d[pos + 1]
            pos += 2
            if not (1 <= w <= 64 and 1 <= h <= 64):
                raise Bad('size')
            if w > 1 or h > 1:
                pos += 1
            L, px, py, pz, ph = d[pos:pos + 5]
            pos += 5
            if not (1 <= L <= 8 and 1 <= px <= 32 and 1 <= py <= 32 and 1 <= pz <= 16 and 1 <= ph <= 255):
                raise Bad('dims')
            durs = None
            if anim and ph > 1:
                pos += 6
                durs = struct.unpack_from('<' + 'II' * ph, d, pos)
                pos += 8 * ph
            ns = w * h * L * px * py * pz * ph
            if ns > 400000:
                raise Bad('sprites')
            if u32:
                sp = struct.unpack_from('<%dI' % ns, d, pos)
                pos += 4 * ns
            else:
                sp = struct.unpack_from('<%dH' % ns, d, pos)
                pos += 2 * ns
            groups.append((w, h, L, px, py, pz, ph, sp, durs))
    except (struct.error, IndexError, ValueError) as e:
        raise Bad(str(e))
    if pos > n:
        raise Bad('eof')
    return pos, flags, groups


def walk(d, want, look=2, resync=False):
    """{item id: (start, end, format)} of the items in want: the things of the dat in order, each in the first format whose
    parse lets the next `look` things parse too (a volume mixes formats thing by thing). With resync, a thing that parses in no
    format is taken to start at the next offset (within RESYNC_SPAN bytes) where it parses and the next RESYNC_DEPTH things parse
    after it (a few volumes hold a run of stray bytes between two things: volume 005 at thing 18038); without, refused."""
    ni, no, ne, nm = struct.unpack_from('<HHHH', d, 4)
    total = (ni - 99) + no + ne + nm
    last = max(want)
    order = list(FORMATS)

    def ok_from(p, k, depth):
        if k >= total:
            return p == len(d)
        if depth == 0:
            return True
        for f in order:
            try:
                q = parse_thing(d, p, f)[0]
            except Bad:
                continue
            if ok_from(q, k + 1, depth - 1):
                return True
        return False
    def parses(p):
        for f in order:
            try:
                parse_thing(d, p, f)
                return True
            except Bad:
                continue
        return False

    def scan(p, k):
        """(start, end, format) of thing k at the first offset from p where it and the RESYNC_DEPTH things after it parse"""
        for p2 in range(p, min(len(d), p + RESYNC_SPAN)):
            for f in order[:4]:
                try:
                    q = parse_thing(d, p2, f)[0]
                except Bad:
                    continue
                if ok_from(q, k + 1, RESYNC_DEPTH):
                    return (p2, q, f)
        return None
    out = {}
    pos = 12
    for k in range(total):
        tid = 100 + k
        if tid > last:
            break
        for f in order:
            try:
                q = parse_thing(d, pos, f)[0]
            except Bad:
                continue
            if ok_from(q, k + 1, look):
                if tid in want:
                    out[tid] = (pos, q, f)
                pos = q
                if order[0] != f:
                    order.remove(f)
                    order.insert(0, f)
                break
        else:
            hit = None
            if resync:
                # the thing right before the stray bytes: it parses, the bytes after it parse in no format, and the scan
                # finds the next thing after them (the lookahead failed only on the stray bytes)
                for f in order:
                    try:
                        q = parse_thing(d, pos, f)[0]
                    except Bad:
                        continue
                    if not parses(q) and scan(q + 1, k + 1):
                        hit = (pos, q, f)
                        break
                if hit is None:
                    hit = scan(pos + 1, k)
            if hit is None:
                raise LibraryError('the dat does not parse at thing %d (offset %d)' % (tid, pos))
            if tid in want:
                out[tid] = hit
            pos = hit[1]
    return out


class Sprz:
    """an sprz file: a header, a chunk table and chunks (zstd or plain) of 1024 spr records each. A volume holds sprites of one
    size: 32 x 32 px, or 64 x 64 px in a few volumes (002 and 013 of the library); the header does not say which, so the size is
    read from the records (cell: given, or found by `detect_cell`). sprite() gives a cell x cell picture."""

    def __init__(self, path, cell=None):
        with open(path, 'rb') as f:
            self.d = f.read()
        mag, _sig, self.count, _z, self.per, n, self.codec = struct.unpack_from('<4sIIIIII', self.d, 0)
        if mag != b'SVZ1' or self.codec not in (0, 1) or self.per < 1:
            raise LibraryError('%s: not a sprite library file' % os.path.basename(path))
        self.ents = [struct.unpack_from('<QI', self.d, 28 + 12 * i) for i in range(n)]
        self._cache = {}
        if cell not in (None, 32, 64):
            raise LibraryError('a sprite is 32 or 64 px, not %r' % (cell,))
        self.cell = cell or self.detect_cell()

    def chunk(self, ci):
        c = self._cache.get(ci)
        if c is None:
            o, s = self.ents[ci]
            raw = self.d[o:o + s]
            if raw[:4] == b'\x28\xb5\x2f\xfd':
                import zstandard
                raw = zstandard.ZstdDecompressor().decompress(raw, max_output_size=1 << 28)
            k = min(self.per, self.count - ci * self.per)
            offs = struct.unpack_from('<%dI' % (k + 1), raw, 0)
            c = (raw, offs, 4 * (k + 1))
            if len(self._cache) > 8:
                self._cache.clear()
            self._cache[ci] = c
        return c

    def record(self, sid):
        """the spr record bytes of sprite sid (b'' when blank)"""
        if sid <= 0 or sid > self.count:
            return b''
        ci, j = divmod(sid - 1, self.per)
        raw, offs, base = self.chunk(ci)
        return raw[base + offs[j]:base + offs[j + 1]]

    @staticmethod
    def extent(r):
        """the pixel index one past the last drawn pixel of an spr record (0 when blank)"""
        if len(r) < 5:
            return 0
        end = min(len(r), 5 + struct.unpack_from('<H', r, 3)[0])
        p, px, last = 5, 0, 0
        while p + 4 <= end:
            t, cnt = struct.unpack_from('<HH', r, p)
            p += 4 + 4 * cnt
            px += t + cnt
            if cnt:
                last = px
        return last

    def detect_cell(self, samples=CELL_SAMPLES):
        """64 when a drawn record of the volume runs past pixel 1024 (a 32 px sprite never does; the records of a 64 px volume
        do as soon as they draw below row 16), else 32; at most `samples` records, spread over the whole volume"""
        if self.count < 1:
            return 32
        step = max(1, self.count // samples)
        for sid in range(1, self.count + 1, step):
            if self.extent(self.record(sid)) > 1024:
                return 64
        return 32

    def sprite(self, sid):
        """the cell x cell RGBA picture of sprite sid (zeros when blank)"""
        n = self.cell * self.cell
        r = self.record(sid)
        img = np.zeros((n, 4), np.uint8)
        if len(r) < 5:
            return img.reshape(self.cell, self.cell, 4)
        end = min(len(r), 5 + struct.unpack_from('<H', r, 3)[0])
        p, px = 5, 0
        while p + 4 <= end:
            t, cnt = struct.unpack_from('<HH', r, p)
            p += 4
            px += t
            if cnt:
                if px + cnt > n or p + 4 * cnt > len(r):
                    break
                img[px:px + cnt] = np.frombuffer(r, dtype=np.uint8, count=cnt * 4, offset=p).reshape(cnt, 4)
                p += cnt * 4
                px += cnt
        return img.reshape(self.cell, self.cell, 4)


class Library:
    def __init__(self, srcs, resync=False):
        self.srcs = list(srcs)
        self.resync = resync
        self._vols = {}

    def vol(self, v):
        if v not in self._vols:
            dat, sprz = volume_files(self.srcs, v)
            with open(dat, 'rb') as f:
                self._vols[v] = (f.read(), Sprz(sprz))
        return self._vols[v]

    def locate(self, v, ids):
        return walk(self.vol(v)[0], set(ids), resync=self.resync)

    def thing(self, row):
        """(flags, group 0) of a table row's thing, parsed at its offset; refused when it does not end where the table says"""
        d, _s = self.vol(row['vol'])
        at, end = int(row['at']), int(row['end'])
        try:
            q, flags, groups = parse_thing(d, at, fmt_of(row['fmt']))
        except Bad as e:
            raise LibraryError('%s: thing %s of volume %s does not parse at %d (%s)' % (row['key'], row['src_id'], row['vol'], at, e))
        if q != end:
            raise LibraryError('%s: thing %s of volume %s ends at %d, the table says %d' % (row['key'], row['src_id'], row['vol'],
                                                                                           q, end))
        return flags, groups[0]


def src_digest(sprz, g):
    h = hashlib.sha256()
    for sid in g[7]:
        r = sprz.record(sid) if sid else b''
        h.update(struct.pack('<I', len(r)) + r)
    return h.hexdigest()[:12]


def prepare(a):
    """hard alpha (cut at 128), no colour under a transparent pixel"""
    a = np.array(a, dtype=np.uint8, copy=True)
    on = a[..., 3] >= 128
    a[..., 3] = np.where(on, 255, 0)
    a[~on] = 0
    return a


def thing_frames(sprz, g):
    """{(pattern x, pattern y, phase): w x h tile picture} of group g, layers drawn into one, pattern z 0, hard alpha"""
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


def digest(frames):
    keys = sorted(frames, key=lambda k: (k[2], k[1], k[0]))
    a = np.ascontiguousarray(np.stack([frames[k] for k in keys]))
    return hashlib.sha256(a.tobytes() + repr(a.shape).encode()).hexdigest()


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


def otb_of(kind, flags_text, phases):
    """(group, otb flags, top order) of a row from its kind, its dat flags and its phases"""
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
    if phases > 1:
        f |= ANIM
    return group, f, top


def row_of(c, cid, at, end, fmt, flags, g, src):
    w, h, _L, px, py, _pz, ph = g[:7]
    durs = g[8]
    ms = (max(50, int(durs[0])) if durs else DEFAULT_MS) if ph > 1 else 0
    speed = int(flags.get('ground') or 100) if c['kind'] in ('ground', 'void') else 0
    fl = dat_flags(c['kind'], flags, speed)
    grp, of, top = otb_of(c['kind'], fl, ph)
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


def picture_problems(frames, row):
    out = []
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    n = int(row['px']) * int(row['py']) * int(row['phases'])
    if len(frames) != n:
        out.append('%d pictures, want %d' % (len(frames), n))
    for k, a in sorted(frames.items()):
        if a.shape != (h, w, 4):
            out.append('picture %s is %s, want %dx%d' % (k, a.shape[:2], w, h))
        elif not (a[..., 3] > 0).any():
            out.append('picture %s is empty' % (k,))
    return out


# ------------------------------------------------------------------------------------------------------------- the table
def read_table(path=SPEC):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    out = []
    with open(path, encoding='utf-8') as f:
        for ln in f:
            h, k = ln.split()
            out.append((k, h))
    return out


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
    for r in rows:
        k = r['key']
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS:
            errs.append('%s: kind %r' % (k, r['kind']))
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
        if (otb_of(r['kind'], r['flags'], ph) != (int(r['otb_group']), int(r['otb_flags']), int(r['top_order']))):
            errs.append('%s: otb group, flags and top order do not follow the kind and the flags' % k)
        lt = [t for t in toks if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%s:%s' % (r['light_level'], r['light_color']) if int(r['light_level']) else ''):
            errs.append('%s: the light columns are the light flag' % k)
        w, h, px, py = (int(r[x]) for x in ('w', 'h', 'px', 'py'))
        if not (1 <= w <= 3 and 1 <= h <= 5 and 1 <= px <= 4 and 1 <= py <= 4 and 1 <= ph <= 32):
            errs.append('%s: size %dx%d, patterns %dx%d, phases %d' % (k, w, h, px, py, ph))
        if ground and (w, h) != (1, 1) or r['kind'] == 'border' and (w, h) != (1, 1):
            errs.append('%s: a floor or border piece is one tile' % k)
        if not r['name'].startswith(('heaven realm ', 'hell realm ')) or r['name'] != r['name'].lower():
            errs.append('%s: the name starts with "heaven realm " or "hell realm ", lower case' % k)
        if not re.match(r'^[0-9a-f]{12}$', r['src']):
            errs.append('%s: src is 12 hex' % k)
        try:
            fmt_of(r['fmt'])
        except LibraryError:
            errs.append('%s: format %r' % (k, r['fmt']))
        if not (12 <= int(r['at']) < int(r['end'])):
            errs.append('%s: the thing starts after the header and ends after it starts' % k)
    return errs


# ------------------------------------------------------------------------------------------------------------- the ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_library_realms.py ids from client/tools/sprites/art_import/library_realms.csv.',
             '-- Do not edit. The Sky and Hell floors and decoration of the owner\'s sprite library in client pair 98 (O863): key ->',
             '-- server id (client id + 4000), canvas w x h tiles, group (ground / border / decor), family (heaven_* or hell_*), piece,',
             '-- walk (false: the item blocks its tile), lit (it carries a light), phases. Read by server/tests/areagen_realms_test.lua',
             '-- against areagen_config.lua `realms`. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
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


# ------------------------------------------------------------------------------------------------------------- commands
def library_rows_problems(lib, rows, sums):
    """every row's thing in the library: where the table says, the same sprite records, pictures by the rules and the sums"""
    errs = []
    want = rows_from_library(lib, int(rows[0]['client_id']) if rows else FIRST)
    if [[str(r[k]) for k in FIELDS] for r in want] != [[r[k] for k in FIELDS] for r in rows]:
        errs.append('the table is not the table of the library (run gen_library_realms.py table --src DIR --write)')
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


def check(srcs=None, quiet=False, spec=SPEC, sums=SUMS, ids=IDS_LUA, first=FIRST, expect=None):
    say = (lambda *a: None) if quiet else print
    errs = []
    rows = read_table(spec) if os.path.exists(spec) else []
    errs += table_errors(rows, first, expect)
    have = read_sums(sums) if os.path.exists(sums) else []
    if [k for k, _h in have] != [r['key'] for r in rows]:
        errs.append('library_realms.sums names the keys of the table in its order')
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            errs.append('%s is stale (run gen_library_realms.py ids)' % os.path.relpath(ids, ROOT))
    if srcs and rows:
        try:
            errs += library_rows_problems(Library(srcs), rows, have)
        except LibraryError as e:
            errs.append(str(e))
    for e in errs:
        print('FAIL', e)
    say('library realms: %d items%s, %s' % (len(rows), ' (library read)' if srcs else '', 'OK' if not errs else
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


def cmd_ids(do_check, spec=SPEC, ids=IDS_LUA):
    text = ids_text(read_table(spec))
    if do_check:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != text:
            print('FAIL %s is stale (run gen_library_realms.py ids)' % os.path.relpath(ids, ROOT))
            return 1
        print('library realms ids: current')
        return 0
    open(ids, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(ids, ROOT))
    return 0


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def atlas_of(frames, row):
    """one row of pictures per pattern (x first), one column per phase: the layout import_art_things.item_frames reads"""
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    px, py, ph = int(row['px']), int(row['py']), int(row['phases'])
    a = np.zeros((px * py * h, ph * w, 4), np.uint8)
    for p in range(px * py):
        for f in range(ph):
            a[p * h:(p + 1) * h, f * w:(f + 1) * w] = frames[(p % px, p // px, f)]
    return a


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        px, py = int(r['px']), int(r['py'])
        extra = 'family=%s|px=%d|py=%d' % (r['family'], px, py) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'realms/%s' % r['key'], 0, 0, r['w'], r['h'], px * py, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, want_md5=None, first=FIRST, expect=EXPECT_ITEMS, spec=SPEC, sums=SUMS, ids=IDS_LUA,
          expect_rows=None):
    """pair 97 + every row appended as a new item (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    want_md5 = PAIR97_DAT_MD5 if want_md5 is None else want_md5
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 97 only (%s)' % (have, want_md5))
    if check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, first=first, expect=expect_rows):
        sys.exit('refused: `check --src` fails (the table, the sums or the library are not current)')
    rows = read_table(spec)
    lib = Library(srcs)
    work = tempfile.mkdtemp(prefix='library_realms_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'realms'))
        for r in rows:
            _f, g = lib.thing(r)
            fr = thing_frames(lib.vol(r['vol'])[1], g)
            Image.fromarray(atlas_of(fr, r), 'RGBA').save(os.path.join(work, 'realms', r['key'] + '.png'))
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
    print('library realms: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1,
                                                          '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def pair_frames(s, g, w, h, px, py, ph):
    """the pictures of a pair item put back together per (pattern x, pattern y, phase)"""
    from import_donor_things import sprite_index
    out = {}
    for f in range(ph):
        for y in range(py):
            for x in range(px):
                img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
                for hh in range(h):
                    for ww in range(w):
                        sid = g['sprites'][sprite_index(g, x, y, 0, 0, f, ww, hh)]
                        if sid:
                            y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                            img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
                out[(x, y, f)] = img
    return out


def live(dat, spr, srcs=None, spec=SPEC, first=FIRST, sums=SUMS):
    """the pair holds every row at its id with its size, patterns, phases and flags, and its pictures are the ones of the sums
    file; with srcs also the pixels against the library; [] = fine"""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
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
            return cmd_ids('--check' in a)
        if cmd == 'build' and len(a) == 4 and srcs:
            return build(a[1], a[2], a[3], srcs)
        if cmd == 'live' and len(a) == 3:
            bad = live(a[1], a[2], srcs or None)
            for b in bad:
                print('FAIL', b)
            print('library realms live: %d items%s, %s' % (len(read_table()), ' (library read)' if srcs else '',
                                                           'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
    except LibraryError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
