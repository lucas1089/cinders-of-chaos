#!/usr/bin/env python3
"""Hunt monster outfits drawn by the owner, from 3747 in pair 94 (O841; client/MANIFEST.md "Owner monsters (O841)"): owner 2026-12-02
"Arte nossa", the ghoul shaman with a walk of 8 frames a direction ("8 quadros").

    python3 -I gen_owner_monsters.py check                        # the table, the sums, the sources, the pictures, the monsters and the map
    python3 -I gen_owner_monsters.py looks [--check]              # server/data/monster/monster_owner_looks.csv from the files and the table
    python3 -I gen_owner_monsters.py sheet-import SHEET.png KEY   # a walk sheet (4 rows N E S W x 8 frames of 96 px) -> art_import/owner_monsters/KEY/
    python3 -I gen_owner_monsters.py table [--write]              # measure the rows from the committed pictures, print (or write) table and sums
    python3 -I gen_owner_monsters.py build DAT SPR OUT_DIR        # pair 93 in (3,746 outfits, dat md5 a705c576...), one outfit a row more out
    python3 -I gen_owner_monsters.py live DAT SPR                 # the pair holds every outfit at its id, as the sums say (pending below pair 94)
    python3 -I gen_owner_monsters.py quality DAT SPR              # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_owner_monsters.py preview OUT.mp4 --dat D --spr S   # standing and walking, four directions, 1x and 2x (never committed)

Art. The owner's own drawing (no third-party picture, no credit). The owner gave two frames a direction; the walk of 8 was made from them by
code and given as one sheet: 4 rows (north, east, south, west, the engine order) of 8 frames of 96 x 96 px, hard alpha. `sheet-import`
keeps that sheet as art_import/owner_monsters/<key>/sheet.png and writes the layout of art_import/drive_redraw from it: the standing
picture of a direction is its walk frame 0 (north.png, east.png, south.png, west.png), walk/<dir>/frame_000..007.png the 8 frames, and
idle/<dir>/frame_000..003.png a breath of 4 made by code from the standing picture (fun_costume_motion.breath_cycle, the idle of
oblique_lean.read_drop: rest, half, full, half, 0 / 1 / 2 / 1 rows taller, O1027; the O533 rule wants an idle that moves). `check` holds the
committed frames to the sheet (sheet_problems). art_import/owner_monsters_sources.csv names each key's monster, the owner's words and
date and the sha256 of its sheet (sources_problems).

Angle. The art is never sheared (lean 0.00, art `redraw`): it leans in the band of O728 as drawn (standing pictures north / east /
south / west 18.7 / 10.7 / 15.4 / 18.3 px; the rule is 9-26 in south or east). Were a later drawing outside the band, its key would go into
AS_DRAWN with the owner's word, the way LOW_BODY of gen_drive_monsters.py keeps a floor, and the band would not be asked of it.

Everything else is gen_drive_monsters.py's (the redraw rows of O726 / O729): the 3x3 canvas, the O585 / O640 standing point, hard alpha,
idle 4 phases of 300 ms, walk 8 of 100 ms, the append of gen_wst_outfits.build (old things byte identical, every slot read back). The
outfits go after the 3,746 outfits of pair 93 (O768 ends at 3746; O792 added items only): the row at line n (0-based) is outfit 3747 + n.
`build` takes pair 93 only (its outfit count and its dat md5).

Monsters. MONSTERS gives each key its monster; its file of ours (server/data/monster/monsters/chaos/) keeps a stand-in look of pair 93 (the
look of the monster whose packs it takes), as the O763 files do: the monster spawns nowhere before pair 94, and the install step
`ownermonsters` (server/tools/install_owner_monsters.py, behind client_pair.PAIR_GHOUL = 94) moves the file and the pool row to the new look
and gives it the packs of server/data/monster/owner_hunt_swaps.csv. `looks [--check]` writes server/data/monster/monster_owner_looks.csv
(monster, stand-in look, new look). `live` passes a pair that has no outfit 3747 yet while client_pair.PAIR_ASSETS is under PAIR (pending,
the CI job "Live sprite pair" runs on the windows-assets pair). Needs numpy and Pillow (the fx venv) for everything but `check` without
pictures; `preview` needs ffmpeg.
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
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'owner_monsters.csv')
SUMS = os.path.join(ART, 'owner_monsters.sums')
ROOT = os.path.join(ART, 'owner_monsters')
SOURCES = os.path.join(ART, 'owner_monsters_sources.csv')
SOURCES_HEADER = ['key', 'monster', 'owner_date', 'owner_words', 'sheet_sha256']
REPO = W.REPO
MONSTER_DIR = os.path.join(REPO, 'server', 'data', 'monster', 'monsters', 'chaos')
SWAPS = os.path.join(REPO, 'server', 'data', 'monster', 'owner_hunt_swaps.csv')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_owner_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 94                           # client_pair.PAIR_GHOUL
OUTFITS_BEFORE = 3746               # pair 93: pair 86's 3,746 (O768 3744-3746); pairs 87-93 changed things in place or added items
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR93_DAT_MD5 = 'a705c576f06f0440acd22550175a4e50'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 93
CELL = 96                           # px of a sheet cell
SHEET_WALK = 8                      # frames a direction in the sheet
IDLE = 4                            # the breath of oblique_lean.read_drop
# key -> monster, level, the file under server/data/monster/monsters/chaos; in outfit order
MONSTERS = (
    ('ghoulshaman', 'Ghoul Shaman', 1450, 'ghoul_shaman.xml'),
)
# keys the owner judged right as drawn although they miss the O728 band: key -> the owner's word (none today: the ghoul shaman leans 15.4
# px south and 10.7 east, inside 9-26)
AS_DRAWN = {}
ROWS = tuple((None, k, 'redraw') for k, _m, _l, _f in MONSTERS)
KEYS = tuple(k for k, _m, _l, _f in MONSTERS)
HEADER = D.HEADER


def rows(path=TABLE):
    return D.rows(path)


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_owner_monsters.py').replace('drive_monsters.sums', 'owner_monsters.sums')
            .replace('drive_redraw', 'owner_monsters').replace('O726', 'O841'))


_DRIVE_LEAN = D.lean_problems


def lean_problems(r, placed):
    """the O728 lean rule, but not for a key of AS_DRAWN (the owner's word); gen_drive_monsters' rule is swapped for this one while
    its measure, build and live run on our rows (_ours)"""
    return [] if r['key'] in AS_DRAWN else _DRIVE_LEAN(r, placed)


class _ours(object):
    def __enter__(self):
        D.lean_problems = lean_problems

    def __exit__(self, *_a):
        D.lean_problems = _DRIVE_LEAN


def problems(table=None, sums=None, root=None):
    """the table: the rows of ROWS in order from outfit 3747, every rule of gen_drive_monsters.problems, the pictures (redraw_problems),
    the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = [_here(x) for x in D.problems(t, s, FIRST_NEW, ROWS)]
    out += [_here(x) for x in D.redraw_problems(t, ROOT if root is None else root)]
    return out


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def sources_problems(path=None, root=None):
    """art_import/owner_monsters_sources.csv: one row per key of MONSTERS in order, its monster, the owner's date and words, the sha256 of
    the committed sheet"""
    path = SOURCES if path is None else path
    root = ROOT if root is None else root
    if not os.path.exists(path):
        return ['art_import/owner_monsters_sources.csv is missing']
    with open(path, newline='', encoding='utf-8') as f:
        rs = list(csv.DictReader(f))
    out = []
    if [r['key'] for r in rs] != list(KEYS):
        out.append('art_import/owner_monsters_sources.csv: the keys are not MONSTERS, in their order')
    by = {k: m for k, m, _l, _f in MONSTERS}
    for r in rs:
        k = r['key']
        if by.get(k) != r['monster']:
            out.append('%s: sources name %s, MONSTERS gives %s' % (k, r['monster'], by.get(k)))
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', r['owner_date'] or '') or not (r['owner_words'] or '').strip():
            out.append('%s: the owner\'s date (YYYY-MM-DD) and words are wanted' % k)
        sheet = os.path.join(root, k, 'sheet.png')
        if not os.path.isfile(sheet):
            out.append('%s: art_import/owner_monsters/%s/sheet.png is missing' % (k, k))
        elif _sha256(sheet) != r['sheet_sha256']:
            out.append('%s: sheet.png has sha256 %s, the sources say %s' % (k, _sha256(sheet), r['sheet_sha256']))
    return out


# ---------------------------------------------------------------- the sheet -> the redraw layout

def read_sheet(path):
    """{direction index: [8 pictures]} of a sheet of 4 rows x 8 frames of 96 px (hard alpha cut at 128, no colour under a clear pixel)"""
    import numpy as np
    from PIL import Image
    import oblique_lean as L
    a = np.array(Image.open(path).convert('RGBA'))
    if a.shape[:2] != (4 * CELL, SHEET_WALK * CELL):
        raise ValueError('%s: %dx%d px, a sheet of 4 x %d cells of %d px is %dx%d' % (
            path, a.shape[1], a.shape[0], SHEET_WALK, CELL, SHEET_WALK * CELL, 4 * CELL))
    out = {}
    for d in range(4):
        out[d] = [L.hard(a[d * CELL:(d + 1) * CELL, i * CELL:(i + 1) * CELL]) for i in range(SHEET_WALK)]
        if any(not f[..., 3].any() for f in out[d]):
            raise ValueError('%s: an empty cell in row %d' % (path, d))
    return out


def pictures_of_sheet(path):
    """{'stand': {d: picture}, 'idle': {d: [4]}, 'walk': {d: [8]}} (d the engine order index) of a sheet: standing = walk frame 0, idle the
    breath of 4 of the standing picture"""
    import oblique_lean as L
    from fun_costume_motion import breath_cycle, BREATH_ROWS
    walk = read_sheet(path)
    out = {'stand': {}, 'idle': {}, 'walk': {}}
    for d in range(4):
        out['walk'][d] = walk[d]
        out['stand'][d] = walk[d][0]
        out['idle'][d] = [L.hard(a) for a in breath_cycle(walk[d][0], IDLE, BREATH_ROWS)]
    return out


def _files(key, root):
    base = os.path.join(root, key)
    out = {}
    for d, dn in enumerate(D.DIRS):
        out[('stand', d)] = [os.path.join(base, D.STANDING[d])]
        out[('idle', d)] = [os.path.join(base, 'idle', dn, 'frame_%03d.png' % i) for i in range(IDLE)]
        out[('walk', d)] = [os.path.join(base, 'walk', dn, 'frame_%03d.png' % i) for i in range(SHEET_WALK)]
    return out


def sheet_import(sheet, key, root=None, log=print):
    """SHEET -> art_import/owner_monsters/KEY/: sheet.png (a copy), the standing pictures, idle and walk frames (the old ones go)"""
    from PIL import Image
    root = ROOT if root is None else root
    if key not in KEYS:
        raise SystemExit('refused: %s is no key of MONSTERS (%s)' % (key, ', '.join(KEYS)))
    try:
        pics = pictures_of_sheet(sheet)
    except ValueError as e:
        raise SystemExit('refused: %s' % e)
    dst = os.path.join(root, key)
    os.makedirs(root, exist_ok=True)
    tmproot = tempfile.mkdtemp(prefix='.import_', dir=root)
    try:
        os.makedirs(os.path.join(tmproot, key))
        shutil.copyfile(sheet, os.path.join(tmproot, key, 'sheet.png'))
        for (g, d), paths in _files(key, tmproot).items():
            lst = [pics['stand'][d]] if g == 'stand' else pics[g][d]
            for p, a in zip(paths, lst):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                Image.fromarray(a, 'RGBA').save(p)
        shutil.rmtree(dst, ignore_errors=True)
        os.replace(os.path.join(tmproot, key), dst)
    finally:
        shutil.rmtree(tmproot, ignore_errors=True)
    log('%s -> art_import/owner_monsters/%s: 4 standing pictures, idle %d, walk %d a direction; now `table --write`'
        % (sheet, key, IDLE, SHEET_WALK))
    return dst


def sheet_problems(root=None, keys=KEYS):
    """the committed frames of every key are the ones its sheet.png gives (pictures_of_sheet), and no other frame is there"""
    import numpy as np
    from PIL import Image
    root = ROOT if root is None else root
    out = []
    for key in keys:
        sheet = os.path.join(root, key, 'sheet.png')
        if not os.path.isfile(sheet):
            continue        # sources_problems names it
        try:
            pics = pictures_of_sheet(sheet)
        except ValueError as e:
            out.append('%s: %s' % (key, e))
            continue
        want = set()
        for (g, d), paths in _files(key, root).items():
            lst = [pics['stand'][d]] if g == 'stand' else pics[g][d]
            for p, a in zip(paths, lst):
                want.add(os.path.normpath(p))
                if not os.path.isfile(p):
                    out.append('%s: %s is missing (run sheet-import)' % (key, os.path.relpath(p, root)))
                elif not np.array_equal(np.array(Image.open(p).convert('RGBA')), a):
                    out.append('%s: %s is not the picture its sheet gives (run sheet-import)' % (key, os.path.relpath(p, root)))
        for dp, _dn, fs in os.walk(os.path.join(root, key)):
            for f in fs:
                p = os.path.normpath(os.path.join(dp, f))
                if f.endswith('.png') and p not in want and f != 'sheet.png':
                    out.append('%s: %s belongs to no frame of the sheet' % (key, os.path.relpath(p, root)))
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
    return [(m, file_look(f, folder), by.get(k)) for k, m, _l, f in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_owner_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_owner_looks.csv is not up to date (run gen_owner_monsters.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(table=None, folder=MONSTER_DIR, swaps=SWAPS):
    """every key's monster file of ours: the name of MONSTERS, a stand-in look of pair 93 (not the new one: the file spawns nowhere before
    pair 94), a <level> of the level +-20 (the late set's rule), no boss; every monster spawns in owner_hunt_swaps.csv"""
    t = rows() if table is None else table
    by = {r['key']: r['new'] for r in t}
    out = []
    for k, m, lv, f in MONSTERS:
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            out.append('%s: no monster file %s' % (m, f))
            continue
        text = open(p, encoding='utf-8').read()
        n, lk, le = NAME.search(text), LOOK.search(text), LEVEL.search(text)
        if not n or n.group(1) != m:
            out.append('%s: %s names %s' % (m, f, n.group(1) if n else None))
        if not lk or int(lk.group(1)) > OUTFITS_BEFORE or lk.group(1) == by.get(k):
            out.append('%s: look %s, the file keeps a stand-in look of pair 93 (1-%d); outfit %s comes with `ownermonsters`'
                       % (m, lk.group(1) if lk else None, OUTFITS_BEFORE, by.get(k)))
        if not le or (int(le.group(1)), int(le.group(2))) != (lv - 20, lv + 20):
            out.append('%s: <level> %s, the rule is %d-%d' % (m, le.groups() if le else None, lv - 20, lv + 20))
        if re.search(r'<flag\s+(?:boss|rewardboss)="1"', text):
            out.append('%s: a hunt monster, no boss' % m)
    if os.path.exists(swaps):
        with open(swaps, newline='', encoding='utf-8') as fh:
            got = {r['new'] for r in csv.DictReader(fh)}
        for _k, m, _l, _f in MONSTERS:
            if m not in got:
                out.append('%s spawns in no hunt of owner_hunt_swaps.csv' % m)
    else:
        out.append('server/data/monster/owner_hunt_swaps.csv is missing')
    return out


# ---------------------------------------------------------------- table, sums, pair

def measured(root=None, want=ROWS, first=FIRST_NEW):
    """[(row, placed)] of the rows from the committed pictures (gen_drive_monsters.measured: the lean rule of AS_DRAWN here)"""
    with _ours():
        return D.measured([], want, first, ROOT if root is None else root)


def built_problems(table=None, sums=None, root=None):
    """the rows built from the committed pictures: every frame rule, the row as the table has it, the outfit as the sums have it"""
    with _ours():
        return [_here(x) for x in D.redraw_built_problems(rows() if table is None else table, read_sums() if sums is None else sums,
                                                          ROOT if root is None else root)]


def table_text(rs):
    return D.table_text(rs)


def sums_text(sums):
    return D.sums_text(sums).replace('gen_drive_monsters.py', 'gen_owner_monsters.py').replace('(O726)', '(O841)')


def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, root=None, want=ROWS, first=FIRST_NEW, dat_md5=PAIR93_DAT_MD5, log=print):
    """pair 93 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 94 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 93)' % (n, first - 1))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 93 is %s' % (_md5(dat), dat_md5))
    with _ours():
        return D.build(dat, spr, out_dir, [], want=want, first=first, log=log, redraw=ROOT if root is None else root)


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def live(dat, spr, table=None, sums=None, first=FIRST_NEW, log=print, assets=None):
    """the pair holds every outfit at its id (gen_drive_monsters.live). A pair whose outfits end before `first` passes as pending while
    client_pair.PAIR_ASSETS is under PAIR (the windows-assets pair has no outfit of this step yet); from PAIR on it is a problem."""
    from datspr import Dat
    t = rows() if table is None else table
    n = len(Dat(dat).outfits)
    if n < int(t[-1]['new']):
        a = pair_assets() if assets is None else assets
        if a < PAIR and n == first - 1:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the owner monsters come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the owner monsters end at %s' % (n, t[-1]['new'])]
    with _ours():
        return [_here(x) for x in D.live(dat, spr, table=t, sums=read_sums() if sums is None else sums, first=first, log=log)]


# ---------------------------------------------------------------- the preview (never committed)

GROUND = 33300                      # our lush grass (server/data/items/art_items.csv ground_lush_grass; its flagstone 33378 has no sprite yet)


def preview(out_mp4, dat_path, spr_path, table=None, log=print, ground=GROUND):
    """OUT.mp4: each look from the built pair as the client draws it (the displacement applied), on our grass ground, at 1x (left) and
    2x (right, nearest neighbour): 6 s standing (idle) facing north, east, south, west; 6 s walking in place the four ways; then 16 s
    walking a square, 4 tiles a side (east, south, west, north), one tile per walk cycle of 8 phases. 1280 x 720, 20 fps,
    yuv420p, crf 30, no audio."""
    sys.path.insert(0, HERE)
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    import gen_pixellab_monsters as P
    t = rows() if table is None else table
    d, sp = Dat(dat_path), Spr(spr_path)
    gtile = render_thing(d.items[ground - 100], sp).convert('RGB')
    font = ImageFont.load_default(size=14)
    tmp = tempfile.mkdtemp(prefix='o841prev')
    fps, W_, H_ = 20, 1280, 720
    looks = []
    for r in t:
        n = P.tiles_of_text(r['tiles'])
        frames, _gs = P.outfit_frames(d, sp, int(r['new']), n)
        looks.append((r, n, P.disp_of_text(r['disp']), frames))
    count = 0
    for r, n, disp, frames in looks:
        idle_ms, walk_ms = int(r['idle_ms']) or 1000, int(r['walk_ms']) or 1000

        def pic(kind, dd, ms):
            lst = frames[(kind, dd)]
            return lst[(ms // (idle_ms if kind == 'idle' else walk_ms)) % len(lst)]
        for tt in range(fps * 28):
            ms = tt * 1000 // fps
            im = Image.new('RGB', (W_, H_), (24, 24, 28))
            dr = ImageDraw.Draw(im)
            for half, sc in ((0, 1), (1, 2)):
                x0 = half * 640
                g = gtile.resize((32 * sc, 32 * sc), Image.NEAREST)
                for y in range(40, H_, 32 * sc):
                    for x in range(x0, x0 + 640, 32 * sc):
                        im.paste(g, (x, y))
                dr.rectangle([x0, 0, x0 + 639, 39], fill=(24, 24, 28))
                if ms < 6000:
                    what = 'standing'
                elif ms < 12000:
                    what = 'walking in place'
                else:
                    what = 'walking'
                dr.text((x0 + 8, 10), '%s %s (outfit %s) %dx: %s' % (r['key'], '', r['new'], sc, what), font=font, fill=(235, 235, 235))
                place = []
                if ms < 12000:
                    kind = 'idle' if ms < 6000 else 'walk'
                    for i, dd in enumerate((0, 1, 2, 3)):
                        tx = x0 + (64 + i * 144 if sc == 1 else 32 + (i % 2) * 288)
                        ty = 40 + (200 if sc == 1 else 96 + (i // 2) * 288) + (n - 1) * 32 * sc
                        place.append((tx, ty, pic(kind, dd, ms), D.DIRS[dd]))
                else:
                    m2 = ms - 12000
                    side = 4 * 8 * walk_ms                  # 4 tiles, one tile a walk cycle
                    leg, into = divmod(m2 % (4 * side), side)
                    frac = into / float(side) * 4 * 32
                    dd = (1, 2, 3, 0)[leg]
                    bx, by = x0 + (176 if sc == 1 else 96), 40 + (160 if sc == 1 else 96)
                    corner = ((0, 0), (128, 0), (128, 128), (0, 128))[leg]
                    step = ((1, 0), (0, 1), (-1, 0), (0, -1))[leg]
                    tx = bx + (corner[0] + step[0] * frac) * sc
                    ty = by + (corner[1] + step[1] * frac) * sc + (n - 1) * 32 * sc
                    place.append((int(tx), int(ty), pic('walk', dd, m2), D.DIRS[dd]))
                for tx, ty, a, name in place:
                    img = Image.fromarray(a, 'RGBA')
                    if sc != 1:
                        img = img.resize((img.width * sc, img.height * sc), Image.NEAREST)
                    # the creature's tile is the bottom right tile of the outfit; the client draws it displaced by disp
                    ox = tx - (n - 1) * 32 * sc - disp[0] * sc
                    oy = ty - (n - 1) * 32 * sc - disp[1] * sc
                    im.paste(img, (ox, oy), img)
                    if ms < 12000:
                        dr.text((tx, ty + 32 * sc + 4), name, font=font, fill=(220, 220, 230))
            im.save(os.path.join(tmp, 'f%05d.png' % count))
            count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-c:v', 'libx264', '-crf', '30', '-an', '-pix_fmt', 'yuv420p', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    log('preview: %s, %d frames' % (out_mp4, count))
    return out_mp4


# ---------------------------------------------------------------- command line

def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems() + sources_problems() + sheet_problems() + monster_problems() + write_map(check=True)
        if not p:
            p += built_problems()
        for line in p:
            print('PROBLEM', line)
        print('owner_monsters: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_owner_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
    if cmd == 'sheet-import' and len(a) == 2:
        sheet_import(a[0], a[1])
        return 0
    if cmd == 'table':
        ms = measured()
        rs = [r for r, _p in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(D.pack_sums(ms)))
            print('wrote %s and %s' % (TABLE, SUMS))
        return 0
    if cmd == 'build' and len(a) == 3:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(*a)
        p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'))
        for line in p:
            print('PROBLEM', line)
        print('built %d outfits %d to %d' % (len(ids), ids[0], ids[-1]))
        return 1 if p else 0
    if cmd == 'live' and len(a) == 2:
        import fix_idle_breath as IB       # O1027: the pair 121 form of the old breath while PAIR_ASSETS is under 122
        form = IB.live_form('owner')
        p = live(*a, table=form[0], sums=form[1]) if form else live(*a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    if cmd == 'quality' and len(a) == 2:
        for key, code, text in D.quality(*a, table=rows()):
            print('==== %s (exit %d)\n%s' % (key, code, text.rstrip()))
        return 0
    if cmd == 'preview' and len(a) >= 1:
        dat, spr = W.opt(a, '--dat'), W.opt(a, '--spr')
        if not (dat and spr and len(a) == 1):
            print(__doc__)
            return 2
        preview(a[0], dat, spr)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
