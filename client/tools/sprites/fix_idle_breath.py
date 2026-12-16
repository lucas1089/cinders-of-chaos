#!/usr/bin/env python3
"""The idle breath of 52 of our monster outfits and 18 player looks made again, pair 122 (O1028; client/MANIFEST.md "Idle breath of pair 122 (O1028)").

    python3 -I fix_idle_breath.py check                 # every row: the committed idle frames are the new breath of the standing pictures,
                                                        #   the record names them, the pair 121 forms are kept and their sums differ
    python3 -I fix_idle_breath.py apply [KEY...]        # the idle frames of a row -> the new breath (in place, once)
    python3 -I fix_idle_breath.py tables                # each set's table and sums rows of the keys measured again (pair 121 forms kept)
    python3 -I fix_idle_breath.py build DAT SPR OUT_DIR  # any pair whose outfits of the rows are in their pair 121 form -> the outfits
                                                        #   rewritten in place (after the other pair 122 steps; client/MANIFEST.md)
    python3 -I fix_idle_breath.py live DAT SPR          # the pair holds every row as the sets' sums say (pair 121 form pending below 122)

Why. The idle of 4 phases of these sets was fun_costume_motion.breath_cycle with its old stretch of 1.4 rows: 0, 1, 1, 1 rows taller,
so the standing picture showed for one 300 ms phase and one picture a row taller for the other three (pattern A B B B). In the game
that reads as a twitch every 1.2 s, not a breath. The new breath (rows=fun_costume_motion.BREATH_ROWS, 2) is rest, half, full, half:
0, 1, 2, 1 rows taller (A B C B), three distinct pictures, the loop closes (phase 3 leads back into phase 0 by one row). The stretch is
nearest rows of the standing picture (morph: the bottom row, the feet, kept on its line; no new colour; hard alpha), so the O585 / O640
standing point, the O728 lean of the standing pictures and the palette stay as they were; the head rises 2 px at the full breath.

Sets (the redraw rows of each): art_import/apex_monsters (outfits 3734-3743, gen_apex_monsters.py, pair 84), art_import/drive_redraw
(the 26 redraw rows of 3561-3588, gen_drive_monsters.py, pair 81; the wolf and the crab are pack art with their own idle: untouched) and
art_import/owner_monsters (the Ghoul Shaman 3747, gen_owner_monsters.py, pair 94; its sheet-import makes the new breath too; worn by no
monster at pair 121, it moved to 3754 at pair 96, fixed anyway since it is free) and art_import/pixellab_monsters (gen_pixellab_monsters.py,
pair 74 / O728: one placed sheet a key, the idle rows of its 15 man-shaped keys; the nine SHEAR keys have PixelLab's own idle and stay).
Other sets whose idle is PixelLab's own or of 4 distinct pictures (oblique, relook, banana, realm, campaign) are not touched.

Player looks (PLAYER_ORDER, owner 2026-12-16: fixed too): the class redraws of 4 idle phases (art_import/class_redraw, gen_class_redraw.py,
O618, 600 ms a phase: Mystic 2060 / 2061, Elementalist 2062 / 2063, Templar 2067 / 2068) and the 12 fun costumes 3511-3522
(art_import/fun_costumes, gen_fun_costumes.py, pair 72, 500 ms a phase). One committed sheet a row; idle phases 1-3 made again from
phase 0. A class sheet: the art the breath (phases 1 and 3 come out as they were: only phase 2 changes), the colour template carried
by the same nearest rows with gen_class_redraw.template's zones laid again, the Templar addon overlays (halo, shards) drawn again by
gen_class_redraw's painters on the new art, so every layer lines up with the body in every phase; one mount pattern (no mounted
rows). A costume: the breath of its standing cell (feet on its row). The record names the sheet digest (12 hex of the PNG's sha256).
Pair 121 forms: a class sheet with idle phase 2 the picture of phase 1 (gen_class_redraw.pair121_sheet: the old breath was A B B B in
every layer), the costumes' digests in art_import/fun_costumes.pair121.sums; gen_class_redraw.py live and gen_fun_costumes.py live
take them while client_pair.PAIR_ASSETS is under 122.

Every row is applied once: art_import/idle_breath.csv holds the folder digest (fix_monster_craft.digest: 12 hex of the sha256 of every
picture of the folder) before and after; `apply` refuses a folder in neither form, and fix_monster_craft.py takes the after form of its
rows as fixed. The sets' tables and sums are measured again (`tables`; also class_redraw.sums and fun_costumes.sums); their pair 121 forms are kept as art_import/<set>.pair121.csv /
.sums and the sets' `live` take them while client_pair.PAIR_ASSETS is under PAIR (122). `build` rewrites the outfits in place
(gen_pixellab_monsters.rewrite_outfits: new sprite records appended, every other thing byte for byte). Needs numpy and Pillow.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
RECORD = os.path.join(ART, 'idle_breath.csv')
RECORD_HEADER = ['set', 'key', 'outfit', 'before', 'after']
PAIR = 122                          # client_pair.PAIR_IDLE_BREATH
OLD = 121                           # the pair whose form the .pairNNN files keep
DIRS = ('north', 'east', 'south', 'west')
STANDING = ('north.png', 'east.png', 'south.png', 'west.png')
IDLE = 4

# set -> (module, the folder of its pictures, the table and sums file names without the extension)
SETS = {
    'apex': ('gen_apex_monsters', 'apex_monsters', 'apex_monsters'),
    'drive': ('gen_drive_monsters', 'drive_redraw', 'drive_monsters'),
    'owner': ('gen_owner_monsters', 'owner_monsters', 'owner_monsters'),
    'pixellab': ('gen_pixellab_monsters', 'pixellab_monsters', 'pixellab_monsters'),   # one placed sheet a key (KEY.png)
}
ORDER = ('apex', 'drive', 'owner', 'pixellab')
SHEET_SETS = ('pixellab',)
# the player looks (one committed sheet a row, rewritten in place; the record names the sheet digest): the class redraws of 4 idle
# phases (gen_class_redraw.py, O618, 600 ms a phase; the art, colour template and addon layers of each phase) and the 12 fun costumes
# (gen_fun_costumes.py, pair 72, 500 ms a phase; the Dusk Moth and the Rune Seal have no idle group)
PLAYER_ORDER = ('classredraw', 'costume')


def module(set_):
    import importlib
    return importlib.import_module(SETS[set_][0])


def folder_of(set_, key, art=None):
    """the folder of a key's pictures, or its sheet file for a sheet set"""
    base = os.path.join(ART if art is None else art, SETS[set_][1], key)
    return base + '.png' if set_ in SHEET_SETS else base


def set_paths(set_, art=None):
    base = os.path.join(ART if art is None else art, SETS[set_][2])
    return base + '.csv', base + '.sums', base + '.pair%d.csv' % OLD, base + '.pair%d.sums' % OLD


def read_rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def table_rows(set_, art=None):
    """[(set, key, outfit)] of the redraw rows of a set's table (its pair 121 form when kept, so a row stays named after `tables`)"""
    t, _s, old_t, _os = set_paths(set_, art)
    rs = read_rows(old_t if os.path.exists(old_t) else t)
    if set_ in SHEET_SETS:      # the man-shaped keys (drawn at the angle, script breath); the SHEAR keys have PixelLab's own idle
        return [(set_, r['key'], int(r['new'])) for r in rs if r['key'] not in module(set_).SHEAR]
    return [(set_, r['key'], int(r['new'])) for r in rs if r['art'] == 'redraw']


def all_rows(art=None):
    return [x for s in ORDER for x in table_rows(s, art)]


def player_rows():
    """[(set, key, outfit)] of the player looks with a breath of 4: the class redraw rows (one row a look: its first look; the
    other looks of a row share the sheet) and the costumes"""
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    out = []
    for set_ in PLAYER_ORDER:
        if set_ == 'classredraw':
            out += [(set_, r['key'], C.looks_of(r)[0]) for r in C.rows() if C.n_idle(r) == IDLE]
        else:
            out += [(set_, r['key'], int(r['new'])) for r in FC.rows() if r['kind'] == 'costume' and int(r['idle']) == IDLE]
    return out


def every_row(art=None):
    return all_rows(art) + player_rows()


# ---------------------------------------------------------------- the breath

def breath(stand):
    """the 4 idle pictures of a standing picture: rest, half, full, half (0, 1, 2, 1 rows taller, the feet row kept), hard alpha"""
    import oblique_lean as L
    from fun_costume_motion import breath_cycle, BREATH_ROWS
    return [L.hard(a) for a in breath_cycle(stand, IDLE, BREATH_ROWS)]


def _load(f):
    import numpy as np
    from PIL import Image
    return np.array(Image.open(f).convert('RGBA'))


def _save(f, a):
    from PIL import Image
    os.makedirs(os.path.dirname(f), exist_ok=True)
    Image.fromarray(a, 'RGBA').save(f)


def idle_files(path, d):
    return [os.path.join(path, 'idle', d, 'frame_%03d.png' % i) for i in range(IDLE)]


def sheet_row(set_, key):
    M = module(set_)
    return [r for r in M.rows() if r['key'] == key][0]


def new_sheet(set_, key, path):
    """the sheet of a sheet set with its idle cells made again from the first idle cell of each direction (the standing picture)"""
    M = module(set_)
    r = sheet_row(set_, key)
    a = _load(path)
    n, ni, nw = a.shape[1] // 128, int(r['idle']), int(r['walk'])
    cells = M.cells_of(a, n, ni, nw)
    placed = dict(cells)
    for d in range(4):
        placed[('idle', d)] = breath(cells[('idle', d)][0])
    return M.sheet_of(placed, n, ni, nw)


def new_idle(path, set_=None, key=None):
    """{file: picture} of a folder's idle frames made from its standing pictures (a sheet set: {sheet file: new sheet})"""
    if set_ in SHEET_SETS:
        return {path: new_sheet(set_, key, path)}
    out = {}
    for d, s in zip(DIRS, STANDING):
        for f, a in zip(idle_files(path, d), breath(_load(os.path.join(path, s)))):
            out[f] = a
    return out


def digest(path):
    if path.endswith('.png'):
        import hashlib
        return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]
    import fix_monster_craft as MC
    return MC.digest(path)


# ---------------------------------------------------------------- the record

def record_rows(path=None):
    path = RECORD if path is None else path
    return read_rows(path) if os.path.exists(path) else []


def record_text(rs):
    return ','.join(RECORD_HEADER) + '\n' + ''.join(','.join(r[k] for k in RECORD_HEADER) + '\n' for r in rs)


def after_of(set_, key, before):
    """the after digest of a row whose before is `before`, else None (fix_monster_craft takes it as its fixed form)"""
    for r in record_rows():
        if r['set'] == set_ and r['key'] == key and r['before'] == before:
            return r['after']
    return None


def apply(keys=(), art=None, record=None, log=print):
    """the idle frames of each row (all, or the keys named) in their old form -> the new breath; write the record"""
    record = RECORD if record is None else record
    have = {(r['set'], r['key']): r for r in record_rows(record)}
    out = []
    for set_, key, oid in all_rows(art):
        path = folder_of(set_, key, art)
        now = digest(path)
        r = have.get((set_, key))
        if keys and key not in keys:
            if r:
                out.append(r)
            continue
        if r and now == r['after']:
            log('%s %s: done already' % (set_, key))
            out.append(r)
            continue
        if r and now != r['before']:
            raise SystemExit('refused: %s %s is neither the pair %d form %s nor the new form %s (it is %s)'
                             % (set_, key, OLD, r['before'], r['after'], now))
        for f, a in new_idle(path, set_, key).items():
            _save(f, a)
        after = digest(path)
        out.append({'set': set_, 'key': key, 'outfit': str(oid), 'before': now, 'after': after})
        log('%s %s (%d): idle breath 0/1/2/1 rows, %s -> %s' % (set_, key, oid, now, after))
    for set_, key, oid in player_rows():
        path = player_path(set_, key)
        now = digest(path)
        r = have.get((set_, key))
        if keys and key not in keys:
            if r:
                out.append(r)
            continue
        if r and now == r['after']:
            log('%s %s: done already' % (set_, key))
            out.append(r)
            continue
        if r and now != r['before']:
            raise SystemExit('refused: %s %s is neither the pair %d form %s nor the new form %s (it is %s)'
                             % (set_, key, OLD, r['before'], r['after'], now))
        _a, new = player_new(set_, key)
        player_write(set_, key, new)
        after = digest(path)
        out.append({'set': set_, 'key': key, 'outfit': str(oid), 'before': now, 'after': after})
        log('%s %s (%d): idle breath 0/1/2/1 rows, %s -> %s' % (set_, key, oid, now, after))
    with open(record, 'w', encoding='utf-8', newline='') as f:
        f.write(record_text(out))
    return out


# ---------------------------------------------------------------- the sets' tables

def measure_row(set_, key, oid):
    """(row, groups) of one key as its set measures it from the committed pictures"""
    M = module(set_)
    if set_ in SHEET_SETS:
        r = sheet_row(set_, key)
        _a, cells = M.read_sheet(r)
        r2, c2, p = M.built(r, cells)
        if p:
            raise SystemExit('%s: %s' % (key, '; '.join(p)))
        return r2, M.groups_of(r2, c2)
    want = ((None, key, 'redraw'),)
    if set_ == 'drive':
        (r, placed), = M.measured([], want, oid)
        return r, M.groups_of(r, placed)
    (r, placed), = M.measured(want=want, first=oid)
    if set_ == 'owner':
        with M._ours():
            return r, M.D.groups_of(r, placed)
    return r, M.D.groups_of(r, placed)


def tables(log=print):
    """each set: keep its pair 121 table and sums (once), then the rows of the keys measured again"""
    import shutil
    import gen_drive_monsters as D
    import gen_wst_outfits as W
    for set_ in ORDER:
        M = module(set_)
        table, sums, old_t, old_s = set_paths(set_)
        if not os.path.exists(old_t):
            shutil.copyfile(table, old_t)
            shutil.copyfile(sums, old_s)
        if set_ in SHEET_SETS:
            sheet_tables(set_, M, table, log)
            continue
        rs = D.rows(table)
        sm = W.read_sums(sums)
        for _s, k, oid in table_rows(set_):
            r2, groups = measure_row(set_, k, oid)
            for i, r in enumerate(rs):
                if r['key'] == k:
                    rs[i] = {h: r2[h] for h in D.HEADER}
            sm[str(oid)] = W.spec_digest(groups)
            log('%s %s: table row and sum measured again (idle %s, pixels %s)' % (set_, k, r2['idle_frames'], r2['pixels']))
        with open(table, 'w', encoding='utf-8', newline='') as f:
            f.write(D.table_text(rs))
        with open(sums, 'w', encoding='utf-8', newline='') as f:
            f.write(M.sums_text(sm))
    if PLAYER_ORDER:
        player_tables(log)


def sheet_tables(set_, M, table, log=print):
    """a sheet set: the src (sheet digest) and pixels of the keys measured again, then the set's own table from the sheets (sums)"""
    keys = {k for _s, k, _o in table_rows(set_)}
    rs = M.rows(table)
    for r in rs:
        if r['key'] in keys:
            _a, cells = M.read_sheet(r)
            r2, c2 = M.leaned(r, cells)
            r['src'] = M.digest12(r['key'])
            r['pixels'] = str(M.measure_cells(r2, c2)['pixels'])
            log('%s %s: src %s, pixels %s' % (set_, r['key'], r['src'], r['pixels']))
    with open(table, 'w', encoding='utf-8', newline='') as f:
        f.write(M.table_text(rs))
    bad = M.table_from_sheets(True)
    if bad:
        raise SystemExit('%s: %s' % (set_, '; '.join(bad)))


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    try:
        import client_pair
        return int(client_pair.PAIR_ASSETS)
    except Exception:
        return 0


def live_form(set_, assets=None):
    """(table rows, sums) a set's `live` holds a pair to: its pair 121 form while client_pair.PAIR_ASSETS is under PAIR, else None"""
    import gen_drive_monsters as D
    import gen_wst_outfits as W
    assets = pair_assets() if assets is None else assets
    _t, _s, old_t, old_s = set_paths(set_)
    if assets < PAIR and os.path.exists(old_t):
        return D.rows(old_t), W.read_sums(old_s)
    return None


def old_sum(set_, oid):
    import gen_wst_outfits as W
    _t, _s, _ot, old_s = set_paths(set_)
    return W.read_sums(old_s).get(str(oid)) if os.path.exists(old_s) else None


# ---------------------------------------------------------------- the player looks (one sheet a row)

def class_row(key):
    import gen_class_redraw as C
    return [r for r in C.rows() if r['key'] == key][0]


def costume_row(key):
    import gen_fun_costumes as FC
    return [r for r in FC.rows() if r['key'] == key][0]


def player_path(set_, key):
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    return C.sheet_path(key) if set_ == 'classredraw' else FC.sheet_path(key)


def _source_of(art, rows):
    """(source y, source x) of every pixel of breath_cycle(art, 4, rows)'s phases, -1 where clear: the same nearest rows carried to
    the other layers of a look (a picture of coordinates morphed with the art's alpha)"""
    import numpy as np
    from fun_costume_motion import breath_cycle
    h, w = art.shape[:2]
    co = np.zeros((h, w, 4), np.uint8)
    co[..., 0] = np.arange(h)[:, None]
    co[..., 1] = np.arange(w)[None, :]
    co[..., 3] = np.where(art[..., 3] > 0, 255, 0)
    out = []
    for m in breath_cycle(co, IDLE, rows):
        sy = np.where(m[..., 3] > 0, m[..., 0].astype(int), -1)
        sx = np.where(m[..., 3] > 0, m[..., 1].astype(int), -1)
        out.append((sy, sx))
    return out


def class_breath(r, s):
    """a class redraw sheet with idle phases 1-3 made again from phase 0 in every direction: the art the breath of the standing
    picture (rows BREATH_ROWS, gen_class_redraw.make_sheet's own breath), the colour template the same rows of the template of
    phase 0 with the zones of gen_class_redraw.template laid again over the new figure, the addon overlays (templar: halo and
    shards) drawn again by gen_class_redraw's own painters on the new art, so they sit on the head and shoulders of every phase"""
    import numpy as np
    import gen_class_redraw as C
    import oblique_lean as L
    from fun_costume_motion import breath_cycle, BREATH_ROWS
    out = s.copy()
    na, CE = C.n_addons(r), C.CELL
    for x in range(4):
        A, T = C.cell(s, 0, x, 0), C.cell(s, 1, x, 0)
        arts = [L.hard(a) for a in breath_cycle(A, IDLE, BREATH_ROWS)]
        for p, (art, (sy, sx)) in enumerate(zip(arts, _source_of(A, BREATH_ROWS))):
            if p == 0:
                continue
            on = sy >= 0
            acc = np.zeros(on.shape, bool)
            acc[on] = T[sy[on], sx[on], 3] > 0
            tpl = np.zeros_like(art)
            ys, xs = np.nonzero(art[..., 3] > 0)
            d = (xs + ys).astype(np.float64)
            d0, d1 = d.min(), d.max()
            for y, xx in zip(*np.nonzero(acc)):
                t = (xx + y - d0) / max(1.0, d1 - d0)
                tpl[y, xx] = next(c for lim, c in C.ZONES if t < lim) + (255,)
            cells = [(0, 0, art), (0, 1, tpl)]
            if na > 1:
                cells += [(y, 0, paint(art, x)) for y, paint in enumerate(C.ADDON_KINDS[r['addons']], 1)]
            for y, layer, c in cells:
                col = (y * 8 + layer * 4 + x) * CE
                out[p * CE:(p + 1) * CE, col:col + CE] = c
    return out


def costume_breath(fr):
    """a costume's cells with its idle phases made again from phase 0: the breath of the standing picture, hard alpha (no new colour:
    nearest rows), the feet on row 63"""
    out = dict(fr)
    for d in range(4):
        for p, a in enumerate(breath(fr[('idle', d, 0)])):
            out[('idle', d, p)] = a
    return out


def player_new(set_, key):
    """(the committed sheet as read, the sheet made again) of a player row: arrays for a class row, cell dicts for a costume"""
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    if set_ == 'classredraw':
        r = class_row(key)
        s = C.read_sheet(r)
        return s, class_breath(r, s)
    fr = FC.read_sheet(costume_row(key))
    return fr, costume_breath(fr)


def player_same(a, b):
    import numpy as np
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(np.array_equal(a[k], b[k]) for k in a)
    return np.array_equal(a, b)


def player_write(set_, key, new):
    import gen_fun_costumes as FC
    from PIL import Image
    if set_ == 'classredraw':
        Image.fromarray(new).save(player_path(set_, key), optimize=True)
    else:
        FC.write_sheet(costume_row(key), new)


def player_tables(log=print):
    """the class redraw sums and the costume sums from the sheets; the costumes' pair 121 sums kept once"""
    import shutil
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    if not os.path.exists(FC.PAIR121_SUMS):
        shutil.copyfile(FC.SUMS, FC.PAIR121_SUMS)
    with open(C.SUMS, 'w', encoding='utf-8') as f:
        f.write(C.sums_text())
    with open(FC.SUMS, 'w', encoding='utf-8', newline='') as f:
        f.write(FC.sums_text())
    log('class_redraw.sums and fun_costumes.sums written (fun_costumes.pair121.sums kept)')


def player_problems(rows, rec):
    import gen_fun_costumes as FC
    out = []
    old = FC.read_sums(FC.PAIR121_SUMS)
    if not os.path.exists(FC.PAIR121_SUMS):
        out.append('costume: the pair %d form fun_costumes.pair121.sums is missing (run tables)' % OLD)
    sums = FC.read_sums()
    for (set_, key, oid), r in zip(rows, rec):
        a, b = player_new(set_, key)
        if not player_same(a, b):
            out.append('%s %s: the idle is not the new breath of the standing picture (run apply)' % (set_, key))
        if digest(player_path(set_, key)) != r['after']:
            out.append('%s %s: the sheet is not the recorded after form %s' % (set_, key, r['after']))
        if set_ == 'costume' and sums.get(str(oid)) in (None, old.get(str(oid))):
            out.append('%s %s: the sum of outfit %d is the pair %d one (run tables)' % (set_, key, oid, OLD))
    return out


def class_specs(d, look, r, s):
    """[(Group, tiles)] of a class look: its own groups as the pair has them, every sprite slot from sheet s"""
    import gen_class_redraw as C
    from datspr import sprite_index
    from import_outfits import parse_body
    out, row0 = [], 0
    for g in parse_body(d, d.outfit(look)):
        tiles = [None] * len(g.sprites)
        for ph in range(g.phases):
            for y in range(g.py):
                for x in range(g.px):
                    for layer in range(g.layers):
                        c = C.cell(s, layer, x, row0 + ph, y)
                        for hh in range(g.h):
                            for ww in range(g.w):
                                tiles[sprite_index(g, x, y, 0, layer, ph, ww, hh)] = \
                                    c[(1 - hh) * 32:(2 - hh) * 32, (1 - ww) * 32:(2 - ww) * 32].copy()
        out.append((g, tiles))
        row0 += g.phases
    return out


def player_changes(d, sp, log=print):
    """{outfit: (flag bytes, flags, specs)} of the player looks in their pair 121 form; a look already new is left, any other refuses"""
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    from import_outfits import encode_flags
    changes = {}
    sums, old = FC.read_sums(), FC.read_sums(FC.PAIR121_SUMS)
    for set_, key, oid in player_rows():
        looks = C.looks_of(class_row(key)) if set_ == 'classredraw' else [oid]
        for look in looks:
            if len(d.outfits) < look:
                raise SystemExit('refused: the pair has %d outfits, %s is outfit %d' % (len(d.outfits), key, look))
            if set_ == 'classredraw':
                r = class_row(key)
                s = C.read_sheet(r)
                if C.look_differs(d, sp, look, r, s) == 0:
                    log('%d (%s): new already' % (look, key))
                    continue
                if C.look_differs(d, sp, look, r, C.pair121_sheet(r, s)) != 0:
                    raise SystemExit('refused: look %d (%s) is neither the pair %d form nor the new one: another pair' % (look, key, OLD))
                specs = class_specs(d, look, r, s)
            else:
                r = costume_row(key)
                got = FC.digest(d, sp, look)
                if got == sums.get(str(look)):
                    log('%d (%s): new already' % (look, key))
                    continue
                if got != old.get(str(look)):
                    raise SystemExit('refused: outfit %d (%s) is neither the pair %d form nor the new one: another pair' % (look, key, OLD))
                specs = FC.groups_of(r, FC.read_sheet(r))
                if FC.spec_digest(specs) != sums.get(str(look)):
                    raise SystemExit('refused: the sheet of %s is not the one of fun_costumes.sums (run tables)' % key)
            t = d.outfit(look)
            fb = encode_flags(t, d.extra)[0] if t.flags else b''
            changes[look] = (fb, dict(t.flags), specs)
    return changes


def player_live(d, sp, a):
    """(problems, pending, checked) of the player looks"""
    import gen_class_redraw as C
    import gen_fun_costumes as FC
    out, pending, n = [], 0, 0
    sums, old = FC.read_sums(), FC.read_sums(FC.PAIR121_SUMS)
    for set_, key, oid in player_rows():
        looks = C.looks_of(class_row(key)) if set_ == 'classredraw' else [oid]
        for look in looks:
            n += 1
            if len(d.outfits) < look:
                out.append('outfit %d (%s): the pair has %d outfits' % (look, key, len(d.outfits)))
                continue
            if set_ == 'classredraw':
                r = class_row(key)
                s = C.read_sheet(r)
                new = C.look_differs(d, sp, look, r, s) == 0
                was = not new and C.look_differs(d, sp, look, r, C.pair121_sheet(r, s)) == 0
            else:
                got = FC.digest(d, sp, look)
                new, was = got == sums.get(str(look)), got == old.get(str(look))
            if new:
                continue
            if a < PAIR and was:
                pending += 1
                continue
            out.append('outfit %d (%s): neither the new breath of its sheet nor%s the pair %d form' % (
                look, key, '' if a < PAIR else ' (from pair %d)' % PAIR, OLD))
    return out, pending, n


# ---------------------------------------------------------------- check, build, live

def problems():
    """every row: the idle frames are the breath of the standing pictures, the folder in its recorded after form, the pair 121
    forms kept with a sum that differs (the sets' own check holds the table rows and sums to the pictures)"""
    import numpy as np
    import gen_wst_outfits as W
    out = []
    rows = all_rows()
    rec = record_rows()
    if [(r['set'], r['key'], r['outfit']) for r in rec] != [(s, k, str(o)) for s, k, o in rows + player_rows()]:
        return ['art_import/idle_breath.csv does not name the redraw rows of the sets and the player looks in order (run apply)']
    out += player_problems(player_rows(), rec[len(rows):])
    for (set_, key, oid), r in zip(rows, rec):
        path = folder_of(set_, key)
        if set_ in SHEET_SETS:      # the new sheet of the sheet's own breath cells is the sheet itself
            if not np.array_equal(_load(path), new_sheet(set_, key, path)):
                out.append('%s %s: the idle cells are not the new breath of the standing picture (run apply)' % (set_, key))
        for f, a in ({} if set_ in SHEET_SETS else new_idle(path)).items():
            if not os.path.isfile(f) or not np.array_equal(_load(f), a):
                out.append('%s %s: %s is not the new breath of its standing picture (run apply)' % (set_, key, os.path.relpath(f, path)))
                break
        if digest(path) != r['after']:
            out.append('%s %s: the pictures are not the recorded after form %s' % (set_, key, r['after']))
        _t, sums, old_t, old_s = set_paths(set_)
        if not (os.path.exists(old_t) and os.path.exists(old_s)):
            out.append('%s: the pair %d form %s is missing (run tables)' % (set_, OLD, os.path.basename(old_t)))
            continue
        if W.read_sums(sums).get(str(oid)) in (None, old_sum(set_, oid)):
            out.append('%s %s: the sum of outfit %d is the pair %d one (run tables)' % (set_, key, oid, OLD))
    return out


def build(dat, spr, out_dir, log=print):
    """a pair holding the rows in their pair 121 form -> the same pair in OUT_DIR with every row's outfit rewritten (its new breath);
    one already new is left; any other refuses. Returns the ids rewritten."""
    import gen_drive_monsters as D
    import gen_pixellab_monsters as P
    import gen_wst_outfits as W
    from datspr import Dat, Spr
    d, sp = Dat(dat), Spr(spr)
    changes = {}
    for set_, key, oid in all_rows():
        _t, sums, _ot, _os = set_paths(set_)
        new, old = W.read_sums(sums).get(str(oid)), old_sum(set_, oid)
        if len(d.outfits) < oid:
            raise SystemExit('refused: the pair has %d outfits, %s is outfit %d' % (len(d.outfits), key, oid))
        got = W.digest(d, sp, oid)
        if got == new:
            log('%d (%s): new already' % (oid, key))
            continue
        if got != old:
            raise SystemExit('refused: outfit %d (%s) is neither the pair %d form nor the new one: another pair' % (oid, key, OLD))
        r2, groups = measure_row(set_, key, oid)
        if W.spec_digest(groups) != new:
            raise SystemExit('refused: %s does not build as the sums say (run tables)' % key)
        fb, fl = P.flags_of(r2)
        changes[oid] = (fb, fl, groups)
    changes.update(player_changes(d, sp, log))
    if not changes:
        log('nothing to do: every outfit has the new breath already, nothing written')
        return []
    log('%d outfits rewritten in place' % len(changes))
    D.P.rewrite_outfits(dat, spr, out_dir, changes, log=log)
    return sorted(changes)


def live(dat, spr, log=print, assets=None):
    """every row's outfit as its set's sums have it; while client_pair.PAIR_ASSETS is under PAIR its pair 121 form passes as pending"""
    import gen_wst_outfits as W
    from datspr import Dat, Spr
    a = pair_assets() if assets is None else assets
    out, pending, rows = [], 0, all_rows()
    d, sp = Dat(dat), Spr(spr)
    for set_, key, oid in rows:
        _t, sums, _ot, _os = set_paths(set_)
        if len(d.outfits) < oid:
            out.append('outfit %d (%s): the pair has %d outfits' % (oid, key, len(d.outfits)))
            continue
        got = W.digest(d, sp, oid)
        if got == W.read_sums(sums).get(str(oid)):
            continue
        if a < PAIR and got == old_sum(set_, oid):
            pending += 1
            continue
        out.append('outfit %d (%s): neither the new breath of %s nor%s the pair %d form' % (
            oid, key, os.path.basename(sums), '' if a < PAIR else ' (from pair %d)' % PAIR, OLD))
    po, pp, pn = player_live(d, sp, a)
    out, pending = out + po, pending + pp
    log('live: %d outfits checked, %d pending (pair %d form, PAIR_ASSETS %d), %d problems' % (len(rows) + pn, pending, OLD, a, len(out)))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems()
        for line in p:
            print('PROBLEM', line)
        print('idle_breath: %d rows, %d problems' % (len(every_row()), len(p)))
        return 1 if p else 0
    if cmd == 'apply':
        apply(tuple(a))
        return 0
    if cmd == 'tables':
        tables()
        return 0
    if cmd == 'build' and len(a) == 3:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(*a)
        if ids:
            p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'), assets=PAIR)
            for line in p:
                print('PROBLEM', line)
            print('built: %d outfits rewritten in place (%d to %d)' % (len(ids), ids[0], ids[-1]))
            return 1 if p else 0
        return 0
    if cmd == 'live' and len(a) == 2:
        p = live(*a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
