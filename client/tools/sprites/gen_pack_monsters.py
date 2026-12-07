#!/usr/bin/env python3
"""Two hunt monsters from two purchased top-down creature packs, outfits 3762-3763 of pair 109 (O909; client/MANIFEST.md "Pair 109"):
owner 2026-12-07, both accepted with a named exception "low, floating body".

    python3 -I gen_pack_monsters.py check                         # the table, the sums, the monster files and the map (no pack, no pair)
    python3 -I gen_pack_monsters.py looks [--check]               # server/data/monster/monster_pack_looks.csv from the files and the table
    python3 -I gen_pack_monsters.py ids --src DIR [--src DIR]     # src id, cell, frames of every sheet pair under the folders (author's aid)
    python3 -I gen_pack_monsters.py table --src DIR... [--write]  # measure the rows of MONSTERS, print (or write) the table and the sums
    python3 -I gen_pack_monsters.py sums --src DIR... --check     # the pack files give the committed table and sums
    python3 -I gen_pack_monsters.py build DAT SPR OUT_DIR --src DIR...   # pair 108 in (3,761 outfits, dat md5 c5e05677...), 2 outfits more out
    python3 -I gen_pack_monsters.py live DAT SPR                  # the pair holds every outfit at its id, as the sums say (pending below 109)
    python3 -I gen_pack_monsters.py preview OUT.mp4 --dat D --spr S [--beside LOOK]   # four directions, idle and walk, 2x (never committed)

Packs. docs/CREDITS.md names them and their vendor. Their licence allows use inside the finished game and forbids sharing the source
files and any AI use, so no pack picture is committed and none is ever sent to a web or AI service: committed are the table rows and the
sums. The pack files are read locally by this script only. `--src DIR` (repeatable) holds the unpacked packs in any layout. A character
is a PNG sheet whose file name ends with "_idle_without_shadow.png" (any case) and its sibling sheet with "walk" in place of "idle" in
the same folder. A sheet is 4 rows of square cells (the cell is the sheet height / 4), rows in the pack order south, north, west, east
(SHEET_ROW turns them to the engine order north, east, south, west), one frame a cell across. src: the first 12 hex digits of the sha256
of the idle sheet file, so no pack name is in the repository; two files with one src id are one character (a pack ships its sheets twice).

Craft (the house rules of O906 / O908). Hard alpha (the packs have 0 / 255 only; a cut at 128 all the same). The O887 drawing rules by
code, the first form of FORMS whose placed south idle loop has at most ALLOW rows off the craft bar (craft_check kind outfit_3), else the
form with the fewest (columns `craft`, `rows_off`): full = tone, outline, despeck, clumps; soft = tone, despeck, clumps; light = tone,
despeck; bare = despeck. The colour map of tone is one map for every frame, so the loops stay one picture that moves.

Angle and place: the named exception. Both packs are drawn straight down at the body (no oblique lean) and both creatures hover low
(owner 2026-12-07: "low, floating body"), so EXCEPTIONS names both keys with that reason: the O728 lean band is not asked of them and
nothing is sheared (lean 0.00), and in place of the O585 feet they take the O640 floaters row (FLOAT: centred on their box, the lowest
pixel on row 29 of the creature's tile). Every other rule of gen_drive_monsters.py's pack rows holds: 3x3 (TILES), scale 1.00 (the art
is at game size; a smaller scale only when a frame would not fit), idle as many phases as the pack's idle has frames, 4 to 8 (300 ms a
phase up to 4, 200 ms up to 8; the O533 rule: the idle moves), walk 8 of 100 ms, four directions of their own, the append of
gen_wst_outfits.build (old things byte identical, every slot read back).

The outfits go after the 3,761 outfits of pair 108 (O864 ends at 3761; pairs 100-108 added items and effects only): the row at line n
(0-based) is outfit 3762 + n. `build` takes pair 108 only (its outfit count and its dat md5).

Monsters. MONSTERS gives each key its monster of ours (our own English names, not the pack's); its file (server/data/monster/monsters/
chaos/) keeps a stand-in look of pair 108 (the look of the monster whose packs it takes), as the O841 file does: the monster spawns nowhere
before pair 109, and the install step `packmonsters` (server/tools/install_pack_monsters.py, behind client_pair.PAIR_PACK_MONSTERS = 109)
moves the file and the pool row to the new look and gives it the packs of server/data/monster/pack_hunt_swaps.csv. `looks [--check]`
writes server/data/monster/monster_pack_looks.csv (monster, stand-in look, new look). `live` passes a pair that has no outfit 3762 yet
while client_pair.PAIR_ASSETS is under PAIR (pending). Needs numpy and Pillow (the fx venv) for everything but `check`; `preview` needs
ffmpeg.
"""
import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_drive_monsters as D  # noqa: E402
import gen_pixellab_monsters as P  # noqa: E402
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'pack_monsters.csv')
SUMS = os.path.join(ART, 'pack_monsters.sums')
REPO = W.REPO
MONSTER_DIR = os.path.join(REPO, 'server', 'data', 'monster', 'monsters', 'chaos')
SWAPS = os.path.join(REPO, 'server', 'data', 'monster', 'pack_hunt_swaps.csv')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_pack_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 109                          # client_pair.PAIR_PACK_MONSTERS
OUTFITS_BEFORE = 3761               # pair 108: pair 99's 3,761 (the Realm War bosses 3759-3761, O864); pairs 100-108 added no outfit
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR108_DAT_MD5 = 'c5e056770bead910794fa50406a5c20f'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 108
TILES = 3
MIN_IDLE, MAX_IDLE = 4, 8
WALK, WALK_MS = 8, 100
IDLE_END = '_idle_without_shadow.png'
SHEET_ROW = (1, 3, 0, 2)            # engine direction (north, east, south, west) -> the pack sheet's row (south, north, west, east)
ALLOW = 3                           # craft_check's default: at most 3 rows off
CRAFT_KIND = 'outfit_3'
FORMS = ('full', 'soft', 'light', 'bare')
# (key, src, monster, level, file) in outfit order; key our own word, src the 12 hex of the idle sheet file
MONSTERS = (
    ('shardgolem', '15b94a66ea95', 'Riftshard Golem', 1650, 'riftshard_golem.xml'),
    ('gazehorror', 'b88d0deb5f17', 'Hollowgaze Horror', 1850, 'hollowgaze_horror.xml'),
)
# the named exception (owner 2026-12-07): key -> reason; such a key takes the floaters row and is not held to the O728 lean band
EXCEPTIONS = {
    'shardgolem': 'low, floating body',
    'gazehorror': 'low, floating body',
}
FLOAT = tuple(k for k, *_r in MONSTERS if k in EXCEPTIONS)
ROWS = tuple((c, k, 'pack') for k, c, _m, _l, _f in MONSTERS)
KEYS = tuple(k for k, *_r in MONSTERS)
HEADER = D.HEADER + ['craft', 'rows_off']


def rows(path=TABLE):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_pack_monsters.py').replace('drive_monsters.sums', 'pack_monsters.sums')
            .replace('O726', 'O909'))


_DRIVE_LEAN = D.lean_problems


def lean_problems(r, placed):
    """the O728 lean rule, but not for a key of EXCEPTIONS (the owner's named exception)"""
    return [] if r['key'] in EXCEPTIONS else _DRIVE_LEAN(r, placed)


class _ours(object):
    """gen_drive_monsters' lean rule and FLOAT list swapped for ours while its checks run on our rows"""

    def __enter__(self):
        self.old = (D.lean_problems, D.FLOAT)
        D.lean_problems, D.FLOAT = lean_problems, FLOAT

    def __exit__(self, *_a):
        D.lean_problems, D.FLOAT = self.old


def problems(table=None, sums=None, want=ROWS, first=FIRST_NEW):
    """the table: the rows of MONSTERS in order from outfit 3762, every rule of gen_drive_monsters.problems (art pack, never sheared,
    float of the exception), the craft columns, the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    with _ours():
        out = [_here(x) for x in D.problems(t, s, first, want)]
    for r in t:
        k = r['key']
        if r.get('art') != 'pack':
            out.append('%s: art %s, every row of O909 is a pack row' % (k, r.get('art')))
        if r.get('lean') != '0.00':
            out.append('%s: lean %s, the named exception is never sheared' % (k, r.get('lean')))
        if r.get('craft') not in FORMS or not (r.get('rows_off') or '').isdigit():
            out.append('%s: craft %s / rows_off %s, a form of FORMS and a count' % (k, r.get('craft'), r.get('rows_off')))
    for k in EXCEPTIONS:
        if k not in KEYS or not EXCEPTIONS[k].strip():
            out.append('EXCEPTIONS: %s is no key of MONSTERS or has no reason' % k)
    return out


# ---------------------------------------------------------------- the pack sheets

class SheetCharacter(object):
    """one character: id, its idle and walk sheet files; walk_src / west as gen_drive_monsters.Character"""

    def __init__(self, cid, idle, walk):
        self.id, self.idle, self.walk = cid, idle, walk
        self.walk_src, self.west, self.still_idle = 'walk', 'own', False


def discover(srcs):
    """[SheetCharacter] of every idle sheet with a walk sibling under the folders (read only), sorted by id"""
    found = {}
    for src in srcs:
        for root, dirs, files in sorted(os.walk(src)):
            dirs.sort()
            low = {f.lower(): f for f in files}
            for f in sorted(files):
                if not f.lower().endswith(IDLE_END):
                    continue
                w = low.get(f.lower()[:-len(IDLE_END)] + IDLE_END.replace('idle', 'walk'))
                if not w:
                    continue
                p = os.path.join(root, f)
                cid = W._sha12(p)
                if cid not in found:
                    found[cid] = SheetCharacter(cid, p, os.path.join(root, w))
    return [found[k] for k in sorted(found)]


def read_sheet(path):
    """{engine direction: [cells]} of a sheet of 4 rows of square cells, hard alpha (cut at 128, no colour under a clear pixel)"""
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert('RGBA'))
    h, w = a.shape[:2]
    c = h // 4
    if h % 4 or c < 16 or w % c:
        raise ValueError('%s: %dx%d px is not 4 rows of square cells' % (os.path.basename(path), w, h))
    out = {}
    for d in range(4):
        r = SHEET_ROW[d]
        out[d] = [D.G.cut(a[r * c:(r + 1) * c, i * c:(i + 1) * c]) for i in range(w // c)]
        if any(not f[..., 3].any() for f in out[d]):
            raise ValueError('%s: an empty cell in row %d' % (os.path.basename(path), r))
    return out


def load(ch):
    """{(group, direction): [arrays]} of a character, every frame on one canvas (the larger cell, centred across, on the bottom): the
    frames keep where the pack drew them, so a body that bobs still bobs"""
    import numpy as np
    raw = {}
    for g, path in (('idle', ch.idle), ('walk', ch.walk)):
        for d, lst in read_sheet(path).items():
            raw[(g, d)] = lst
    side = max(a.shape[0] for lst in raw.values() for a in lst)
    out = {}
    for k, lst in raw.items():
        res = []
        for a in lst:
            cv = np.zeros((side, side, 4), np.uint8)
            n = a.shape[0]
            o = (side - n) // 2
            cv[side - n:, o:o + n] = a
            res.append(cv)
        out[k] = res
    return out


def form(a, name):
    import craft_fix as F
    if name == 'full':
        return F.clumps(F.despeck(F.outline(F.tone(a))))
    if name == 'soft':
        return F.clumps(F.despeck(F.tone(a)))
    if name == 'light':
        return F.despeck(F.tone(a))
    return F.despeck(a)


def rows_off(placed):
    """the craft_check rows off of the placed south idle loop (kind outfit_3)"""
    import craft_fix as F
    return len(F.rows_off(placed[('idle', P.SOUTH)], CRAFT_KIND, ms=None))


def place(sel, key):
    """(scale in hundredths, (n, disp, shift), frames at that scale) of the selected frames: 1.00 down while a frame does not fit 3x3 (the
    floaters row for a key of FLOAT); nothing is sheared"""
    hund = int(round(D.scale_start(sel) * 100))
    fl = key in FLOAT
    while True:
        if hund < 20:
            raise ValueError('no scale of 0.20 or more fits a 3x3 outfit')
        frames = {kk: [D.resize(a, hund / 100.0) for a in lst] for kk, lst in sel.items()}
        if any(not a[..., 3].any() for lst in frames.values() for a in lst):
            raise ValueError('an empty frame after the scale')
        try:
            return hund, D.fit3(frames, fl), frames
        except ValueError:
            hund -= 1


def measure(ch, key, new):
    """(table row, placed frames {(group, direction): [canvas arrays]}) of a character: the craft form, the scale, the place"""
    full = load(ch)
    counts = {k: len(v) for k, v in full.items()}
    idle_p = max(MIN_IDLE, min(MAX_IDLE, max(counts[('idle', d)] for d in range(4))))
    sel0 = D.resample(full, idle_p, WALK)
    best = None
    for f in FORMS:
        sel = {kk: [form(a, f) for a in lst] for kk, lst in sel0.items()}
        hund, (n, disp, shift), frames = place(sel, key)
        placed = P.place_checked(frames, n, shift)
        off = rows_off(placed)
        if best is None or off < best[0]:
            best = (off, f, hund, n, disp, placed)
        if off <= ALLOW:
            break
    off, f, hund, n, disp, placed = best
    r = {'key': key, 'src': ch.id, 'art': 'pack', 'new': str(new), 'tiles': '%dx%d' % (n, n), 'scale': '%.2f' % (hund / 100.0),
         'lean': '0.00', 'disp': '%d:%d' % disp, 'float': '1' if key in FLOAT else '0', 'idle': str(idle_p),
         'idle_ms': str(D.idle_ms_for(idle_p)), 'walk': str(WALK), 'walk_ms': str(WALK_MS), 'walk_src': 'walk', 'west': 'own',
         'east': 'own', 'idle_frames': '/'.join(str(counts[('idle', d)]) for d in range(4)),
         'walk_frames': '/'.join(str(counts[('walk', d)]) for d in range(4)),
         'colours': str(D.colours(placed)), 'pixels': str(sum(P.opaque(a) for lst in placed.values() for a in lst)),
         'craft': f, 'rows_off': str(off)}
    return r, placed


def frame_problems(r, placed):
    with _ours():
        return [_here(x) for x in D.frame_problems(r, placed)]


def measured(srcs, want=ROWS, first=FIRST_NEW):
    """[(row, placed)] of the rows of `want` (src, key, art) from the pack sheets under `srcs`, ids from `first`"""
    packs = {c.id: c for c in discover(srcs)}
    out = []
    for i, (cid, key, _art) in enumerate(want):
        ch = packs.get(cid)
        if ch is None:
            raise SystemExit('no pack character %s (%s) under %s' % (cid, key, ', '.join(srcs) or 'no --src'))
        try:
            r, placed = measure(ch, key, first + i)
        except ValueError as e:
            raise SystemExit('character %s (%s): %s' % (cid, key, e))
        bad = frame_problems(r, placed)
        if bad:
            raise SystemExit('character %s (%s): %s' % (cid, key, '; '.join(bad[:5])))
        out.append((r, placed))
    return out


def pack_sums(ms):
    return {r['new']: W.spec_digest(D.groups_of(r, placed)) for r, placed in ms}


def table_text(rs):
    return ','.join(HEADER) + '\n' + ''.join(','.join(r[k] for k in HEADER) + '\n' for r in rs)


def sums_text(sums):
    return ('# sha256 of each outfit (shapes, animator, every sprite slot) by outfit id, written by gen_pack_monsters.py table --write (O909)\n'
            + ''.join('%s %s\n' % (k, sums[k]) for k in sorted(sums, key=int)))


def sums_problems(srcs, table=None, sums=None):
    """the pack files under `srcs` give the committed table and sums"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    ms = measured(srcs, tuple((r['src'], r['key'], r['art']) for r in t), int(t[0]['new']))
    out = []
    for (r, _p), old in zip(ms, t):
        diff = [k for k in HEADER if r[k] != old.get(k)]
        if diff:
            out.append('%s: the pack gives other %s than the table (run table --write)' % (old['key'], ', '.join(diff)))
    got = pack_sums(ms)
    for k in sorted(got, key=int):
        if got[k] != s.get(k):
            out.append('outfit %s: the pack gives another outfit than pack_monsters.sums' % k)
    return out


# ---------------------------------------------------------------- the monsters (the server map)

LOOK = re.compile(r'<look\s+type="(\d+)"')
LEVEL = re.compile(r'<level\s+min="(\d+)"\s+max="(\d+)"')
NAME = re.compile(r'<monster\s+name="([^"]+)"')


def file_look(f, folder=MONSTER_DIR):
    p = os.path.join(folder, f)
    if not os.path.isfile(p):
        return None
    m = LOOK.search(open(p, encoding='utf-8').read())
    return int(m.group(1)) if m else None


def map_rows(table=None, folder=MONSTER_DIR):
    t = rows() if table is None else table
    by = {r['key']: int(r['new']) for r in t}
    return [(m, file_look(f, folder), by.get(k)) for k, _c, m, _l, f in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_pack_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_pack_looks.csv is not up to date (run gen_pack_monsters.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(table=None, folder=MONSTER_DIR, swaps=SWAPS):
    """every key's monster file of ours: the name of MONSTERS, a stand-in look of pair 108 (not the new one: the file spawns nowhere before
    pair 109), a <level> of the level +-20 (the late set's rule), no boss; every monster spawns in pack_hunt_swaps.csv"""
    t = rows() if table is None else table
    by = {r['key']: r['new'] for r in t}
    out = []
    for k, _c, m, lv, f in MONSTERS:
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            out.append('%s: no monster file %s' % (m, f))
            continue
        text = open(p, encoding='utf-8').read()
        n, lk, le = NAME.search(text), LOOK.search(text), LEVEL.search(text)
        if not n or n.group(1) != m:
            out.append('%s: %s names %s' % (m, f, n.group(1) if n else None))
        if not lk or int(lk.group(1)) > OUTFITS_BEFORE or lk.group(1) == by.get(k):
            out.append('%s: look %s, the file keeps a stand-in look of pair 108 (1-%d); outfit %s comes with `packmonsters`'
                       % (m, lk.group(1) if lk else None, OUTFITS_BEFORE, by.get(k)))
        if not le or (int(le.group(1)), int(le.group(2))) != (lv - 20, lv + 20):
            out.append('%s: <level> %s, the rule is %d-%d' % (m, le.groups() if le else None, lv - 20, lv + 20))
        if re.search(r'<flag\s+(?:boss|rewardboss)="1"', text):
            out.append('%s: a hunt monster, no boss' % m)
    if os.path.exists(swaps):
        with open(swaps, newline='', encoding='utf-8') as fh:
            got = {r['new'] for r in csv.DictReader(fh)}
        for _k, _c, m, _l, _f in MONSTERS:
            if m not in got:
                out.append('%s spawns in no hunt of pack_hunt_swaps.csv' % m)
    else:
        out.append('server/data/monster/pack_hunt_swaps.csv is missing')
    return out


# ---------------------------------------------------------------- the pair

def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, srcs, want=ROWS, first=FIRST_NEW, dat_md5=PAIR108_DAT_MD5, log=print):
    """pair 108 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 109 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 108)' % (n, first - 1))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 108 is %s' % (_md5(dat), dat_md5))
    ms = measured(srcs, want, first)
    for r, _p in ms:
        log('%s: outfit %s, %s idle %s / walk %s, craft %s (%s rows off), %s px' % (
            r['key'], r['new'], r['tiles'], r['idle'], r['walk'], r['craft'], r['rows_off'], r['pixels']))
    by = {r['new']: (r, placed) for r, placed in ms}
    return W.build(dat, spr, out_dir, None, table=[r for r, _p in ms], first=first, log=log,
                   specs_of=lambda r: D.groups_of(*by[r['new']]), flags_of=P.flags_of)


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def live(dat, spr, table=None, sums=None, first=FIRST_NEW, log=print, assets=None):
    """the pair holds every outfit at its id (gen_pixellab_monsters.live: the sums, the shape, the durations, the pixel count, the
    floaters row; the lean rule of EXCEPTIONS). A pair whose outfits end at first - 1 passes as pending while client_pair.PAIR_ASSETS is
    under PAIR; from PAIR on it is a problem."""
    from datspr import Dat
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    n = len(Dat(dat).outfits)
    if n < int(t[-1]['new']):
        a = pair_assets() if assets is None else assets
        if a < PAIR and n == first - 1:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the pack monsters come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the pack monsters end at %s' % (n, t[-1]['new'])]
    out = P.live(dat, spr, table=t, sums=s, first=first, root=os.path.join(tempfile.gettempdir(), 'no-sheets-o909'),
                 log=log, accept_old=False, lean_check=lean_problems)
    return [_here(x).replace('pixellab_monsters.sums', 'pack_monsters.sums') for x in out]


# ---------------------------------------------------------------- the preview (never committed)

GROUND = 33300                      # our lush grass (art_items.csv ground_lush_grass)
BESIDE = 128                        # a stock player outfit beside the monsters, for size


def player_frames(dat, spr, nid):
    """{(group, direction): [canvas array of each phase]} of a player outfit: layer 0 (no colour mask), no addon, the full sprite index
    (sprite = ((((((phase * pz + z) * py + y) * px + x) * layers + layer) * h + hh) * w + ww), x the direction)"""
    import numpy as np
    from import_outfits import parse_body
    out = {}
    for g, key in zip(parse_body(dat, dat.outfit(nid)), ('idle', 'walk')):
        for dd in range(4):
            lst = []
            for ph in range(g.phases):
                a = np.zeros((32 * g.h, 32 * g.w, 4), np.uint8)
                for hh in range(g.h):
                    for ww in range(g.w):
                        i = ((((ph * g.pz) * g.py) * g.px + dd % g.px) * g.layers * g.h + hh) * g.w + ww
                        sid = g.sprites[i]
                        tl = spr.sprite(sid) if sid else None
                        if tl is not None:
                            a[(g.h - 1 - hh) * 32:(g.h - hh) * 32, (g.w - 1 - ww) * 32:(g.w - ww) * 32] = tl
                lst.append(a)
            out[(key, dd)] = lst
    return out


def preview(out_mp4, dat_path, spr_path, table=None, log=print, ground=GROUND, beside=BESIDE):
    """OUT.mp4: each look from the built pair as the client draws it (the displacement applied), at 2x, on a real floor of the pair,
    beside a player outfit: 6 s standing (idle) and 6 s walking in place, facing north, east, south, west. 1280 x 720, 20 fps, H.264,
    yuv420p, faststart, no audio."""
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    t = rows() if table is None else table
    d, sp = Dat(dat_path), Spr(spr_path)
    gtile = render_thing(d.items[ground - 100], sp).convert('RGB').resize((64, 64), Image.NEAREST)
    pf = player_frames(d, sp, beside)
    font = ImageFont.load_default(size=16)
    tmp = tempfile.mkdtemp(prefix='o909prev')
    fps, W_, H_, sc = 20, 1280, 720, 2
    looks = []
    for r in t:
        n = P.tiles_of_text(r['tiles'])
        frames, _gs = P.outfit_frames(d, sp, int(r['new']), n)
        looks.append((r, n, P.disp_of_text(r['disp']), frames))
    count = 0
    for r, n, disp, frames in looks:
        idle_ms, walk_ms = int(r['idle_ms']), int(r['walk_ms'])
        for tt in range(fps * 12):
            ms = tt * 1000 // fps
            kind = 'idle' if ms < 6000 else 'walk'
            im = Image.new('RGB', (W_, H_), (24, 24, 28))
            for y in range(48, H_, 64):
                for x in range(0, W_, 64):
                    im.paste(gtile, (x, y))
            dr = ImageDraw.Draw(im)
            dr.rectangle([0, 0, W_, 47], fill=(24, 24, 28))
            dr.text((12, 14), 'outfit %s (%s) 2x: %s, beside player outfit %d' % (
                r['new'], r['key'], 'standing (idle)' if kind == 'idle' else 'walking', beside), font=font, fill=(235, 235, 235))
            for i, dd in enumerate(range(4)):
                tx, ty = 96 + i * 288, 48 + 64 * 5          # the creature's tile (top left) on the 64 px grid
                lst = frames[(kind, dd)]
                a = lst[(ms // (idle_ms if kind == 'idle' else walk_ms)) % len(lst)]
                img = Image.fromarray(a, 'RGBA').resize((a.shape[1] * sc, a.shape[0] * sc), Image.NEAREST)
                im.paste(img, (tx - (n - 1) * 32 * sc - disp[0] * sc, ty - (n - 1) * 32 * sc - disp[1] * sc), img)
                pl = pf[('walk' if kind == 'walk' else 'idle', dd)]
                pa = pl[(ms // 100) % len(pl)] if kind == 'walk' else pl[0]
                pimg = Image.fromarray(pa, 'RGBA').resize((pa.shape[1] * sc, pa.shape[0] * sc), Image.NEAREST)
                im.paste(pimg, (tx + 128 - (pa.shape[1] - 32) * sc, ty - (pa.shape[0] - 32) * sc), pimg)
                dr.text((tx, ty + 80), D.DIRS[dd], font=font, fill=(240, 240, 240))
            im.save(os.path.join(tmp, 'f%05d.png' % count))
            count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-c:v', 'libx264', '-crf', '28', '-an', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    log('preview: %s, %d frames' % (out_mp4, count))
    return out_mp4


# ---------------------------------------------------------------- command line

def srcs_of(a):
    out = []
    while '--src' in a:
        out.append(W.opt(a, '--src'))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems() + monster_problems() + write_map(check=True)
        for line in p:
            print('PROBLEM', line)
        print('pack_monsters: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_pack_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
    srcs = srcs_of(a)
    if cmd == 'ids' and srcs:
        for c in discover(srcs):
            sh = read_sheet(c.idle)
            print('%s idle %d frames, walk %d frames, cell %d px' % (c.id, len(sh[0]), len(read_sheet(c.walk)[0]), sh[0][0].shape[0]))
        return 0
    if cmd == 'table' and srcs:
        ms = measured(srcs)
        rs = [r for r, _p in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(pack_sums(ms)))
            print('wrote %s and %s' % (TABLE, SUMS))
        return 0
    if cmd == 'sums' and srcs:
        p = problems() + sums_problems(srcs)
        for line in p:
            print('PROBLEM', line)
        print('pack_monsters sums: %d problems' % len(p))
        return 1 if p else 0
    if cmd == 'build' and len(a) == 3 and srcs:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(a[0], a[1], a[2], srcs)
        p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'))
        for line in p:
            print('PROBLEM', line)
        print('built %d outfits %d to %d' % (len(ids), ids[0], ids[-1]))
        return 1 if p else 0
    if cmd == 'live' and len(a) == 2:
        p = live(*a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    if cmd == 'preview' and len(a) >= 1:
        dat, spr, bes = W.opt(a, '--dat'), W.opt(a, '--spr'), W.opt(a, '--beside')
        if not (dat and spr and len(a) == 1):
            print(__doc__)
            return 2
        preview(a[0], dat, spr, beside=int(bes) if bes else BESIDE)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
