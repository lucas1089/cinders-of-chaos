#!/usr/bin/env python3
"""The idle breath of 52 of our monster outfits made again, pair 122 (O1028; client/MANIFEST.md "Idle breath of pair 122 (O1028)").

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
Other sets whose idle is PixelLab's own or of 4 distinct pictures (oblique, relook, banana, realm, campaign) are not touched; fun_costume_motion's
default stretch stays 1.4 so the class redraws and the costumes keep their bytes.

Every row is applied once: art_import/idle_breath.csv holds the folder digest (fix_monster_craft.digest: 12 hex of the sha256 of every
picture of the folder) before and after; `apply` refuses a folder in neither form, and fix_monster_craft.py takes the after form of its
rows as fixed. The sets' tables and sums are measured again (`tables`); their pair 121 forms are kept as art_import/<set>.pair121.csv /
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


# ---------------------------------------------------------------- check, build, live

def problems():
    """every row: the idle frames are the breath of the standing pictures, the folder in its recorded after form, the pair 121
    forms kept with a sum that differs (the sets' own check holds the table rows and sums to the pictures)"""
    import numpy as np
    import gen_wst_outfits as W
    out = []
    rows = all_rows()
    rec = record_rows()
    if [(r['set'], r['key'], r['outfit']) for r in rec] != [(s, k, str(o)) for s, k, o in rows]:
        return ['art_import/idle_breath.csv does not name the redraw rows of the sets in order (run apply)']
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
    log('live: %d outfits checked, %d pending (pair %d form, PAIR_ASSETS %d), %d problems' % (len(rows), pending, OLD, a, len(out)))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems()
        for line in p:
            print('PROBLEM', line)
        print('idle_breath: %d rows, %d problems' % (len(all_rows()), len(p)))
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
