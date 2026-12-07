#!/usr/bin/env python3
"""Hunt monsters of levels 8-300 from nine purchased top-down monster packs, outfits 3764 and on of pair 115 (O916; client/MANIFEST.md
"Pair 115"): owner 2026-12-07 "Inclinar todos", every look sheared to the game's angle.

    python3 -I gen_pack_monsters2.py check                         # the table, the sums, the monster files and the map (no pack, no pair)
    python3 -I gen_pack_monsters2.py looks [--check]               # server/data/monster/monster_pack2_looks.csv from the files and the table
    python3 -I gen_pack_monsters2.py ids --src DIR [--src DIR]     # src id, cell, frames, the k each needs (author's aid; SKIPPED rows too)
    python3 -I gen_pack_monsters2.py table --src DIR... [--write]  # measure the rows of MONSTERS, print (or write) the table and the sums
    python3 -I gen_pack_monsters2.py sums --src DIR...             # the pack files give the committed table and sums
    python3 -I gen_pack_monsters2.py build DAT SPR OUT_DIR --src DIR...   # pair 114 in (3,763 outfits, dat md5 0b886508...), the rows out
    python3 -I gen_pack_monsters2.py live DAT SPR                  # the pair holds every outfit at its id, as the sums say (pending below 115)
    python3 -I gen_pack_monsters2.py preview OUT.mp4 --dat D --spr S [--beside LOOK]   # four directions, idle and walk (never committed)

Packs. docs/CREDITS.md names them and their vendor (the vendor of O909). Their licence allows use inside the finished game and forbids
sharing the source files and any AI use, so no pack picture is committed and none is ever sent to a web or AI service: committed are the
table rows and the sums. The pack files are read locally by this script only (gen_pack_monsters.py's reader, O909): a character is a PNG
sheet whose name ends with "_idle_without_shadow.png" and its "walk" sibling; 4 rows of square cells, south, north, west, east (turned to
the engine order). A row with no picture at all is drawn from the opposite side mirrored (columns `west` / `east` say `mirror`; every row
of these packs has its own pictures, so both say `own`). src: the first 12 hex digits of the sha256 of the idle sheet file.

Size. The 64 px packs become 2x2 outfits (the figures are 21 to 37 px tall), the two 128 px packs (the trees and the demons) 3x3. Scale
1.00: nothing is enlarged and nothing is made smaller (a frame that does not fit is an error). Hard alpha, no colour made.

Craft (the house rules of O906 / O908 / O909): the first form of gen_pack_monsters.FORMS whose placed south idle loop has at most ALLOW
rows off the craft bar of its size (craft_check kind outfit_2 or outfit_3), else the form with the fewest (columns `craft`, `rows_off`).

Angle (owner 2026-12-07 "Inclinar todos"). Every look is sheared by oblique_lean.py: each row above the feet line moves left by
floor(k (feet - y) + 0.5) px, the feet line of each direction from its standing picture, whole pixels only. k starts at oblique_lean.K
(0.25). The look must lean in the O728 band (9-26 px in south or east, oblique_lean.lean_ok): these figures are small (a 2x2 body of 21-37
px leans only 1-8 px at k 0.25: the band was fitted on 3x3 art of 60-90 px), so k rises by a hundredth while the band is not reached, up
to K_MAX (0.50; the stock looks of 30-40 px lean a median 15 px, a shear of about 0.5 on such a body). Column `lean` holds the k used.
A character whose south and east still miss the band at K_MAX is not taken: SKIPPED names each with its reason.

Frames. Idle: the pack's 4 idle pictures a direction, 300 ms a phase (the O533 rule: the idle moves). Walk: the pack's own walk, 6
pictures a direction, 100 ms a phase (the brief: "a walk of 8 or the pack's walk"). Place: the O585 / O640 standing point
(gen_pixellab_monsters.fit_at at the row's size), one whole pixel shift for every frame, the displacement the only flag. The append and
its checks are gen_wst_outfits.build (old things byte identical, every slot read back).

The outfits go after the 3,763 outfits of pair 114 (O909 ends at 3763; pairs 110-114 added items and effects only): the row at line n
(0-based) is outfit 3764 + n. `build` takes pair 114 only (its outfit count and its dat md5).

Monsters. MONSTERS gives each key its monster of ours (our own English names, not the pack's), its level and file; the file
(server/data/monster/monsters/chaos/pack2/) keeps a stand-in look of pair 114 (the look of the monster whose packs it takes), so it
spawns nowhere before pair 115; the install step `packmonsters2` (server/tools/install_pack_monsters2.py, behind
client_pair.PAIR_PACK_MONSTERS2 = 115) moves it to the new look and gives it the packs of server/data/monster/pack2_hunt_swaps.csv.
`looks [--check]` writes server/data/monster/monster_pack2_looks.csv. Needs numpy and Pillow (the fx venv) for everything but `check`;
`preview` needs ffmpeg.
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
import gen_pack_monsters as K  # noqa: E402
import gen_pixellab_monsters as P  # noqa: E402
import gen_wst_outfits as W  # noqa: E402
import oblique_lean as L  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'pack_monsters2.csv')
SUMS = os.path.join(ART, 'pack_monsters2.sums')
REPO = W.REPO
MONSTER_DIR = os.path.join(REPO, 'server', 'data', 'monster', 'monsters', 'chaos', 'pack2')
SWAPS = os.path.join(REPO, 'server', 'data', 'monster', 'pack2_hunt_swaps.csv')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_pack2_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 115                          # client_pair.PAIR_PACK_MONSTERS2
OUTFITS_BEFORE = 3763               # pair 114: pair 109's 3,763 (O909 3762-3763); pairs 110-114 added items and effects only
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR114_DAT_MD5 = '0b8865081aa818fe0d177bb8e20d34d3'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 114
K_MAX = 0.50                        # the steepest shear a look may take to reach the O728 band
IDLE = 4
WALK_MIN, WALK_MAX = 4, 8
WALK_MS = 100
ALLOW = K.ALLOW
FORMS = K.FORMS
LEVEL_MIN, LEVEL_MAX = 8, 300
HEADER = ['key', 'src', 'new', 'tiles', 'scale', 'lean', 'leans', 'disp', 'float', 'idle', 'idle_ms', 'walk', 'walk_ms', 'west', 'east',
          'idle_frames', 'walk_frames', 'craft', 'rows_off', 'colours', 'pixels']
# (key, src, tiles, monster, level, file) in outfit order; key our own word, src the 12 hex of the idle sheet file
MONSTERS = (
    ('raider', '2884939cf8fe', 2, 'Dustjaw Raider', 9, 'dustjaw_raider.xml'),
    ('skulker', '5497c2f0282d', 2, 'Dustjaw Skulker', 11, 'dustjaw_skulker.xml'),
    ('packleader', '07f27550900a', 2, 'Dustjaw Packleader', 14, 'dustjaw_packleader.xml'),
    ('pitcorpse', 'd05f9c33679e', 2, 'Pitdamp Corpse', 16, 'pitdamp_corpse.xml'),
    ('gravewalker', '37dfd118255a', 2, 'Gravemould Walker', 20, 'gravemould_walker.xml'),
    ('wraithling', 'f4da8d423fbd', 2, 'Barrow Wraithling', 21, 'barrow_wraithling.xml'),
    ('lurcher', '671401e98cc9', 2, 'Rotgut Lurcher', 22, 'rotgut_lurcher.xml'),
    ('rattler', 'b3fa511d3338', 2, 'Ashgrave Rattler', 24, 'ashgrave_rattler.xml'),
    ('sporeling', '07098963f707', 2, 'Bogcap Sporeling', 26, 'bogcap_sporeling.xml'),
    ('bogshambler', 'da6be9a42c5e', 2, 'Bogcap Shambler', 29, 'bogcap_shambler.xml'),
    ('mirecap', '866258be20ee', 2, 'Mirecap Elder', 32, 'mirecap_elder.xml'),
    ('mirebark', '1ffac92cb28b', 3, 'Mirebark Strider', 172, 'mirebark_strider.xml'),
    ('mossback', 'c96dc5150db6', 3, 'Mossback Elder', 182, 'mossback_elder.xml'),
    ('thornhide', '0ebaad6f3bd6', 3, 'Thornhide Ancient', 192, 'thornhide_ancient.xml'),
    ('verdigris', 'daa9be2cb3dc', 2, 'Verdigris Lich', 205, 'verdigris_lich.xml'),
    ('drownedshade', 'c031782f3993', 2, 'Drowned Shade', 215, 'drowned_shade.xml'),
    ('spearfiend', '0b3caaf4ca6b', 3, 'Sulphurhorn Spearfiend', 230, 'sulphurhorn_spearfiend.xml'),
    ('requiem', 'f6d7dc9eb047', 2, 'Requiem Lich', 250, 'requiem_lich.xml'),
    ('ravager', '2348fd0fc59f', 3, 'Sulphurhorn Ravager', 255, 'sulphurhorn_ravager.xml'),
    ('bloodkin', '50fc4466f206', 2, 'Brickhold Bloodkin', 270, 'brickhold_bloodkin.xml'),
    ('impaler', 'b6fe06227eb9', 3, 'Sulphurhorn Impaler', 280, 'sulphurhorn_impaler.xml'),
    ('nightblood', 'b5c69a4ccc8a', 2, 'Brickhold Nightblood', 285, 'brickhold_nightblood.xml'),
    ('haunt', '2ace6ab131ae', 2, 'Brickhold Haunt', 290, 'brickhold_haunt.xml'),
    ('thirster', '5c1253d77f8c', 2, 'Brickhold Thirster', 298, 'brickhold_thirster.xml'),
)
# characters of the packs not taken, and why (src -> reason)
SKIPPED = {
    '71df53a598a6': 'small winged imp (23 px): leans 5.4 south, 6.5 east at k 0.50',
    '0ae5f4574163': 'small winged imp (26 px): leans 6.3 south, 4.1 east at k 0.50',
    'e8a02f3c4b8c': 'small winged imp (27 px): leans 6.1 south, 5.0 east at k 0.50',
    '43ba02d8e22f': 'small sword skeleton (21 px): leans 5.3 south, 8.2 east at k 0.50',
    '659269709ac4': 'small sword skeleton (22 px): leans 5.7 south, 6.1 east at k 0.50',
    'dd33c66b60ad': 'lich with a staff held out: leans 8.8 south, 8.9 east at k 0.50',
}
ROWS = tuple((c, k) for k, c, *_r in MONSTERS)
KEYS = tuple(k for k, *_r in MONSTERS)
TILES_OF = {k: n for k, _c, n, *_r in MONSTERS}


def rows(path=TABLE):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    return W.read_sums(path)


def lean_rule(r, placed):
    """the O728 band in south or east, for every row"""
    bad = L.lean_problem(r['key'], placed)
    return [bad] if bad else []


def problems(table=None, sums=None, want=ROWS, first=FIRST_NEW, tiles=None):
    """the table: the rows of MONSTERS in order from outfit 3764, size, scale 1.00, a shear k of K to K_MAX, the displacement, 4 idle
    phases of 300 ms, the pack's walk (4 to 8) of 100 ms, the craft columns, the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    tiles = TILES_OF if tiles is None else tiles
    out = []
    if len(t) != len(want) or any((r['src'], r['key']) != w for r, w in zip(t, want)):
        out.append('the rows are not MONSTERS of gen_pack_monsters2.py, in its order')
    seen = set()
    for i, r in enumerate(t):
        k = r['key']
        if k in seen or not re.fullmatch(r'[a-z]+', k):
            out.append('%s: a key twice or not a lower-case word' % k)
        seen.add(k)
        if not re.fullmatch(r'[0-9a-f]{12}', r['src']):
            out.append('%s: src %s is not 12 hex digits' % (k, r['src']))
        if int(r['new']) != first + i:
            out.append('%s: new id %s, the row at line %d must be %d' % (k, r['new'], i, first + i))
        n = P.tiles_of_text(r['tiles'])
        if n != tiles.get(k):
            out.append('%s: size %s, MONSTERS gives %sx%s' % (k, r['tiles'], tiles.get(k), tiles.get(k)))
        if r['scale'] != '1.00':
            out.append('%s: scale %s, the art is placed at its own size (1.00)' % (k, r['scale']))
        ln = r.get('lean') or ''
        if not re.fullmatch(r'0\.\d\d', ln) or not L.K <= float(ln) <= K_MAX:
            out.append('%s: lean %s, every look is sheared by k %.2f to %.2f (owner: "Inclinar todos")' % (k, ln, L.K, K_MAX))
        d = P.disp_of_text(r['disp'])
        if d is None or d[0] > 0 or abs(d[0]) > 64 or abs(d[1]) > 64:
            out.append('%s: displacement %s, a negative x and |y| of 64 at most are wanted' % (k, r['disp']))
        if r['float'] != '0':
            out.append('%s: float %s, every one stands on its feet' % (k, r['float']))
        if (r['idle'], r['idle_ms']) != (str(IDLE), str(P.idle_ms_for(IDLE))):
            out.append('%s: idle %s of %s ms, %d of %d ms' % (k, r['idle'], r['idle_ms'], IDLE, P.idle_ms_for(IDLE)))
        if not WALK_MIN <= int(r['walk']) <= WALK_MAX or r['walk_ms'] != str(WALK_MS):
            out.append('%s: walk %s of %s ms, the pack\'s walk (%d to %d) of %d ms' % (k, r['walk'], r['walk_ms'], WALK_MIN, WALK_MAX, WALK_MS))
        if r['west'] not in ('own', 'mirror') or r['east'] not in ('own', 'mirror'):
            out.append('%s: west %s / east %s, own or mirror' % (k, r['west'], r['east']))
        if r.get('craft') not in FORMS or not (r.get('rows_off') or '').isdigit():
            out.append('%s: craft %s / rows_off %s, a form of FORMS and a count' % (k, r.get('craft'), r.get('rows_off')))
        if not (r['pixels'] or '').isdigit() or int(r['pixels']) < 1:
            out.append('%s: pixels %s' % (k, r['pixels']))
    if set(s) != {r['new'] for r in t}:
        out.append('pack_monsters2.sums and the table name other outfits (%s)' % ', '.join(sorted(set(s) ^ {r['new'] for r in t})))
    srcs = [c for _k, c, *_r in MONSTERS]
    if len(set(srcs)) != len(srcs) or set(srcs) & set(SKIPPED):
        out.append('MONSTERS: a src twice, or a src of SKIPPED taken')
    for c, why in SKIPPED.items():
        if not re.fullmatch(r'[0-9a-f]{12}', c) or not why.strip():
            out.append('SKIPPED: %s is no src or has no reason' % c)
    return out


# ---------------------------------------------------------------- the pack sheets

def read_sheet(path):
    """(gen_pack_monsters.read_sheet without its empty-cell refusal: {engine direction: [cells]}, {direction: 'own' | 'mirror'}): a
    direction whose row has no picture at all takes the opposite side's row mirrored (west from east, east from west; north and south
    have no opposite and must be drawn). A row with some empty cells but not all is refused."""
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert('RGBA'))
    h, w = a.shape[:2]
    c = h // 4
    if h % 4 or c < 16 or w % c:
        raise ValueError('%s: %dx%d px is not 4 rows of square cells' % (os.path.basename(path), w, h))
    out, how = {}, {}
    for d in range(4):
        r = K.SHEET_ROW[d]
        out[d] = [D.G.cut(a[r * c:(r + 1) * c, i * c:(i + 1) * c]) for i in range(w // c)]
        how[d] = 'own'
    for d, opp in ((1, 3), (3, 1)):
        if not any(f[..., 3].any() for f in out[d]) and all(f[..., 3].any() for f in out[opp]):
            out[d] = [np.ascontiguousarray(f[:, ::-1]) for f in out[opp]]
            how[d] = 'mirror'
    for d in range(4):
        if any(not f[..., 3].any() for f in out[d]):
            raise ValueError('%s: an empty cell in row %d' % (os.path.basename(path), K.SHEET_ROW[d]))
    return out, how


def load(ch):
    """({(group, direction): [arrays]} on one canvas (the larger cell, centred across, on the bottom), {'west': .., 'east': ..})"""
    import numpy as np
    raw, mir = {}, {}
    for g, path in (('idle', ch.idle), ('walk', ch.walk)):
        cells, how = read_sheet(path)
        for d, lst in cells.items():
            raw[(g, d)] = lst
            if how[d] == 'mirror':
                mir[d] = 'mirror'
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
    return out, {'west': mir.get(3, 'own'), 'east': mir.get(1, 'own')}


def rows_off(placed, n):
    import craft_fix as F
    return len(F.rows_off(placed[('idle', P.SOUTH)], 'outfit_%d' % n, ms=None))


def leaned(sel, n, k_max=K_MAX):
    """(k, (n, disp, shift), placed) of the frames sheared by the least k from L.K up to k_max (hundredths) whose placed look leans in
    the O728 band and fits n x n at the standing point; ValueError when none does"""
    side = max(a.shape[0] for lst in sel.values() for a in lst)
    room = int(k_max * side) + 2
    wide = {kk: [L.pad(a, room, room) for a in lst] for kk, lst in sel.items()}
    last = None
    for hund in range(int(round(L.K * 100)), int(round(k_max * 100)) + 1):
        try:
            sh = L.shear_frames(wide, hund / 100.0)
            got = P.fit_at(sh, False, n)
        except (L.LostPixel, ValueError) as e:
            last = str(e)
            continue
        placed = P.place_checked(sh, n, got[2])
        if L.lean_ok(placed):
            return hund / 100.0, got, placed
        last = 'leans %s px at k %.2f' % (L.lean_text(placed), hund / 100.0)
    raise ValueError('no k from %.2f to %.2f reaches the O728 band (%g-%g px in south or east) on %dx%d: %s'
                     % (L.K, k_max, L.LEAN[0], L.LEAN[1], n, n, last))


def measure(ch, key, new, n):
    """(table row, placed frames) of a character at n x n: the craft form, the shear, the place"""
    full, mir = load(ch)
    counts = {k: len(v) for k, v in full.items()}
    if any(counts[('idle', d)] != IDLE for d in range(4)):
        raise ValueError('the idle has %s pictures a direction, %d wanted' % ('/'.join(str(counts[('idle', d)]) for d in range(4)), IDLE))
    walk_p = counts[('walk', 0)]
    if any(counts[('walk', d)] != walk_p for d in range(4)) or not WALK_MIN <= walk_p <= WALK_MAX:
        raise ValueError('the walk has %s pictures a direction' % '/'.join(str(counts[('walk', d)]) for d in range(4)))
    best = None
    for f in FORMS:
        sel = {kk: [K.form(a, f) for a in lst] for kk, lst in full.items()}
        k, (_n, disp, _shift), placed = leaned(sel, n)
        off = rows_off(placed, n)
        if best is None or off < best[0]:
            best = (off, f, k, disp, placed)
        if off <= ALLOW:
            break
    off, f, k, disp, placed = best
    r = {'key': key, 'src': ch.id, 'new': str(new), 'tiles': '%dx%d' % (n, n), 'scale': '1.00', 'lean': '%.2f' % k,
         'leans': L.lean_text(placed), 'disp': '%d:%d' % disp, 'float': '0', 'idle': str(IDLE), 'idle_ms': str(P.idle_ms_for(IDLE)),
         'walk': str(walk_p), 'walk_ms': str(WALK_MS), 'west': mir['west'], 'east': mir['east'],
         'idle_frames': '/'.join(str(counts[('idle', d)]) for d in range(4)),
         'walk_frames': '/'.join(str(counts[('walk', d)]) for d in range(4)),
         'craft': f, 'rows_off': str(off), 'colours': str(D.colours(placed)),
         'pixels': str(sum(P.opaque(a) for lst in placed.values() for a in lst))}
    return r, placed


def frame_problems(r, placed):
    """gen_pixellab_monsters.sheet_problems (hard alpha, four directions of their own, an idle that moves, a walk of 4 or more pictures,
    the standing point) and the O728 band"""
    return P.sheet_problems(r, placed) + lean_rule(r, placed)


def measured(srcs, want=ROWS, first=FIRST_NEW, tiles=None):
    """[(row, placed)] of the rows of `want` (src, key) from the pack sheets under `srcs`, ids from `first`"""
    tiles = TILES_OF if tiles is None else tiles
    packs = {c.id: c for c in K.discover(srcs)}
    out = []
    for i, (cid, key) in enumerate(want):
        ch = packs.get(cid)
        if ch is None:
            raise SystemExit('no pack character %s (%s) under %s' % (cid, key, ', '.join(srcs) or 'no --src'))
        try:
            r, placed = measure(ch, key, first + i, tiles[key])
        except ValueError as e:
            raise SystemExit('character %s (%s): %s' % (cid, key, e))
        bad = frame_problems(r, placed)
        if bad:
            raise SystemExit('character %s (%s): %s' % (cid, key, '; '.join(bad[:5])))
        out.append((r, placed))
    return out


def groups_of(r, placed):
    return D.G.groups_of({'tiles': P.tiles_of_text(r['tiles']), 'idle': int(r['idle']), 'walk': int(r['walk']),
                          'idle_ms': int(r['idle_ms']), 'walk_ms': int(r['walk_ms']), 'placed': placed})


def pack_sums(ms):
    return {r['new']: W.spec_digest(groups_of(r, placed)) for r, placed in ms}


def table_text(rs):
    return ','.join(HEADER) + '\n' + ''.join(','.join(r[k] for k in HEADER) + '\n' for r in rs)


def sums_text(sums):
    return ('# sha256 of each outfit (shapes, animator, every sprite slot) by outfit id, written by gen_pack_monsters2.py table --write (O916)\n'
            + ''.join('%s %s\n' % (k, sums[k]) for k in sorted(sums, key=int)))


def sums_problems(srcs, table=None, sums=None):
    """the pack files under `srcs` give the committed table and sums"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    ms = measured(srcs, tuple((r['src'], r['key']) for r in t), int(t[0]['new']),
                  {r['key']: P.tiles_of_text(r['tiles']) for r in t})
    out = []
    for (r, _p), old in zip(ms, t):
        diff = [k for k in HEADER if r[k] != old.get(k)]
        if diff:
            out.append('%s: the pack gives other %s than the table (run table --write)' % (old['key'], ', '.join(diff)))
    got = pack_sums(ms)
    for k in sorted(got, key=int):
        if got[k] != s.get(k):
            out.append('outfit %s: the pack gives another outfit than pack_monsters2.sums' % k)
    return out


# ---------------------------------------------------------------- the monsters (the server map)

LOOK = K.LOOK
LEVEL = K.LEVEL
NAME = K.NAME


def level_range(lv):
    """the <level> of a monster of level lv: lv -+ max(2, lv // 10)"""
    d = max(2, lv // 10)
    return lv - d, lv + d


def file_look(f, folder=MONSTER_DIR):
    return K.file_look(f, folder)


def map_rows(table=None, folder=MONSTER_DIR):
    t = rows() if table is None else table
    by = {r['key']: int(r['new']) for r in t}
    return [(m, file_look(f, folder), by.get(k)) for k, _c, _n, m, _l, f in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_pack2_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_pack2_looks.csv is not up to date (run gen_pack_monsters2.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(table=None, folder=MONSTER_DIR, swaps=SWAPS):
    """every key's monster file of ours: the name of MONSTERS (each once), a level of 8-300, a stand-in look of pair 114 (not the new
    one), a <level> of level_range, no boss; every monster spawns in pack2_hunt_swaps.csv"""
    t = rows() if table is None else table
    by = {r['key']: r['new'] for r in t}
    out, seen = [], set()
    for k, _c, _n, m, lv, f in MONSTERS:
        if m in seen:
            out.append('%s is named twice' % m)
        seen.add(m)
        if not LEVEL_MIN <= lv <= LEVEL_MAX:
            out.append('%s: level %d, the set is of levels %d-%d' % (m, lv, LEVEL_MIN, LEVEL_MAX))
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            out.append('%s: no monster file %s' % (m, f))
            continue
        text = open(p, encoding='utf-8').read()
        n, lk, le = NAME.search(text), LOOK.search(text), LEVEL.search(text)
        if not n or n.group(1) != m:
            out.append('%s: %s names %s' % (m, f, n.group(1) if n else None))
        if not lk or int(lk.group(1)) > OUTFITS_BEFORE or lk.group(1) == by.get(k):
            out.append('%s: look %s, the file keeps a stand-in look of pair 114 (1-%d); outfit %s comes with `packmonsters2`'
                       % (m, lk.group(1) if lk else None, OUTFITS_BEFORE, by.get(k)))
        if not le or (int(le.group(1)), int(le.group(2))) != level_range(lv):
            out.append('%s: <level> %s, the rule is %d-%d' % ((m, le.groups() if le else None) + level_range(lv)))
        if re.search(r'<flag\s+(?:boss|rewardboss)="1"', text):
            out.append('%s: a hunt monster, no boss' % m)
    if os.path.exists(swaps):
        with open(swaps, newline='', encoding='utf-8') as fh:
            got = {r['new'] for r in csv.DictReader(fh)}
        for _k, _c, _n, m, _l, _f in MONSTERS:
            if m not in got:
                out.append('%s spawns in no hunt of pack2_hunt_swaps.csv' % m)
    else:
        out.append('server/data/monster/pack2_hunt_swaps.csv is missing')
    return out


# ---------------------------------------------------------------- the pair

def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, srcs, want=ROWS, first=FIRST_NEW, dat_md5=PAIR114_DAT_MD5, log=print, tiles=None):
    """pair 114 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 115 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 114)' % (n, first - 1))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 114 is %s' % (_md5(dat), dat_md5))
    ms = measured(srcs, want, first, tiles)
    for r, _p in ms:
        log('%s: outfit %s, %s k %s leans %s, idle %s / walk %s, craft %s (%s rows off), %s px' % (
            r['key'], r['new'], r['tiles'], r['lean'], r['leans'], r['idle'], r['walk'], r['craft'], r['rows_off'], r['pixels']))
    by = {r['new']: (r, placed) for r, placed in ms}
    return W.build(dat, spr, out_dir, None, table=[r for r, _p in ms], first=first, log=log,
                   specs_of=lambda r: groups_of(*by[r['new']]), flags_of=P.flags_of)


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def live(dat, spr, table=None, sums=None, first=FIRST_NEW, log=print, assets=None):
    """the pair holds every outfit at its id (gen_pixellab_monsters.live: the sums, the shape, the durations, the pixel count, the
    standing point, the O728 band). A pair whose outfits end at first - 1 passes as pending while client_pair.PAIR_ASSETS is under PAIR;
    from PAIR on it is a problem."""
    from datspr import Dat
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    n = len(Dat(dat).outfits)
    if n < int(t[-1]['new']):
        a = pair_assets() if assets is None else assets
        if a < PAIR and n == first - 1:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the pack monsters 2 come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the pack monsters 2 end at %s' % (n, t[-1]['new'])]
    out = P.live(dat, spr, table=t, sums=s, first=first, root=os.path.join(tempfile.gettempdir(), 'no-sheets-o916'),
                 log=log, accept_old=False, lean_check=lean_rule)
    return [x.replace('pixellab_monsters.sums', 'pack_monsters2.sums') for x in out]


# ---------------------------------------------------------------- the preview (never committed)

GROUND = K.GROUND
BESIDE = K.BESIDE
PER_PAGE = 3


def preview(out_mp4, dat_path, spr_path, table=None, log=print, ground=GROUND, beside=None):
    """OUT.mp4: the looks from the built pair as the client draws them (the displacement applied), at 2x on a real floor of the pair,
    PER_PAGE monsters a page, one row each: the four directions (north, east, south, west), each beside a stock outfit (the stand-in
    look of its file: the monster whose packs it takes, the stock player outfit BESIDE when that look is larger than 2x2, or
    `beside` for all); 4 s standing (idle), then 4 s walking in place.
    1280 x 720, 20 fps, H.264, yuv420p, faststart, no audio."""
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    from import_outfits import parse_body
    t = rows() if table is None else table
    d, sp = Dat(dat_path), Spr(spr_path)
    gtile = render_thing(d.items[ground - 100], sp).convert('RGB').resize((64, 64), Image.NEAREST)
    stand = {m: o for m, o, _nl in map_rows(t)}
    side = {}
    font = ImageFont.load_default(size=15)
    tmp = tempfile.mkdtemp(prefix='o916prev')
    fps, W_, H_, sc, ROW = 20, 1280, 720, 2, 224
    looks = []
    for r in t:
        n = P.tiles_of_text(r['tiles'])
        frames, _gs = P.outfit_frames(d, sp, int(r['new']), n)
        mon = [m for k, _c, _n, m, _l, _f in MONSTERS if k == r['key']]
        b = beside or (stand.get(mon[0]) if mon else None) or BESIDE
        if not beside and max(parse_body(d, d.outfit(b))[0].w, parse_body(d, d.outfit(b))[0].h) > 2:
            b = BESIDE              # a stand-in of 3x3 or more would cover the next column: the stock player outfit then
        if b not in side:
            side[b] = K.player_frames(d, sp, b)
        looks.append((r, n, P.disp_of_text(r['disp']), frames, b))
    count = 0
    for p0 in range(0, len(looks), PER_PAGE):
        page = looks[p0:p0 + PER_PAGE]
        for tt in range(fps * 8):
            ms = tt * 1000 // fps
            kind = 'idle' if ms < 4000 else 'walk'
            im = Image.new('RGB', (W_, H_), (24, 24, 28))
            for y in range(40, H_, 64):
                for x in range(0, W_, 64):
                    im.paste(gtile, (x, y))
            dr = ImageDraw.Draw(im)
            dr.rectangle([0, 0, W_, 39], fill=(24, 24, 28))
            dr.text((12, 12), 'pair 115, 2x, %s; beside each: the stock look it stands in for; columns north, east, south, west' % (
                'standing (idle)' if kind == 'idle' else 'walking'), font=font, fill=(235, 235, 235))
            for row, (r, n, disp, frames, b) in enumerate(page):
                pf = side[b]
                base_y = 40 + row * ROW
                ty = base_y + ROW - 64 - 8                     # the creature's tile (top left) at 2x
                dr.text((8, base_y + 6), '%s %s %s k %s leans %s; beside: look %d' % (r['new'], r['key'], r['tiles'], r['lean'], r['leans'], b),
                        font=font, fill=(250, 240, 200))
                for dd in range(4):
                    tx = 150 + dd * 290
                    lst = frames[(kind, dd)]
                    a = lst[(ms // int(r['idle_ms' if kind == 'idle' else 'walk_ms'])) % len(lst)]
                    img = Image.fromarray(a, 'RGBA').resize((a.shape[1] * sc, a.shape[0] * sc), Image.NEAREST)
                    im.paste(img, (tx - (n - 1) * 32 * sc - disp[0] * sc, ty - (n - 1) * 32 * sc - disp[1] * sc), img)
                    pl = pf.get((kind, dd)) or pf[('idle', dd)]
                    pa = pl[(ms // (100 if kind == 'walk' else 300)) % len(pl)]
                    pimg = Image.fromarray(pa, 'RGBA').resize((pa.shape[1] * sc, pa.shape[0] * sc), Image.NEAREST)
                    im.paste(pimg, (tx + 128 - (pa.shape[1] - 32) * sc, ty - (pa.shape[0] - 32) * sc), pimg)
            im.save(os.path.join(tmp, 'f%05d.png' % count))
            count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-c:v', 'libx264', '-crf', '30', '-an', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    log('preview: %s, %d frames' % (out_mp4, count))
    return out_mp4


# ---------------------------------------------------------------- command line

def ids(srcs, log=print):
    """every character under the folders: src, cell, frames, and the k it needs at its cell's size (2x2 for 64 px, 3x3 above)"""
    for c in K.discover(srcs):
        try:
            full, _m = load(c)
            n = 2 if full[('idle', 0)][0].shape[0] <= 64 else 3
            sel = {kk: [K.form(a, 'bare') for a in lst] for kk, lst in full.items()}
            k, _g, placed = leaned(sel, n)
            what = '%dx%d k %.2f leans %s' % (n, n, k, L.lean_text(placed))
        except ValueError as e:
            what = 'no: %s' % e
        log('%s %s %s' % (c.id, os.path.basename(c.idle)[:-len(K.IDLE_END)], what))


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
        print('pack_monsters2: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_pack2_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
    srcs = srcs_of(a)
    if cmd == 'ids' and srcs:
        ids(srcs)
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
        print('pack_monsters2 sums: %d problems' % len(p))
        return 1 if p else 0
    if cmd == 'build' and len(a) == 3 and srcs:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        new = build(a[0], a[1], a[2], srcs)
        p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'))
        for line in p:
            print('PROBLEM', line)
        print('built %d outfits %d to %d' % (len(new), new[0], new[-1]))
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
        preview(a[0], dat, spr, beside=int(bes) if bes else None)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
