#!/usr/bin/env python3
"""The void lips of the sky floors, drawn by code (O906; joins client pair 107): where a sky floor meets the dusky void of O857 the
floor ends in a broken rim of its own stone, cloud, blood, moss or ash over the open sky.

    python3 -I gen_void_lip.py check                    # table, sums, ids file, the pieces hold the rules and the craft bar
    python3 -I gen_void_lip.py table [--write]          # print (or write) art_import/void_lip.csv, .sums and the server ids file
    python3 -I gen_void_lip.py sheets OUT_DIR           # the pieces as PNG sheets (never committed)
    python3 -I gen_void_lip.py preview OUT_DIR          # before / after on a sample island: PNG and MP4 (ffmpeg; never committed)
    python3 -I gen_void_lip.py build DAT SPR OUT_DIR    # pair 106 + the 72 pieces appended (import_art_things.py)
    python3 -I gen_void_lip.py live DAT SPR             # the pair holds every piece at its id, pixel for pixel

Before this pair the void of O857 had faces only south and east of a floor (the broken underside that hangs, gen_ruined_heaven.py
face_piece): the floor's north and west edges, its outer corners and its bends simply stopped at the void tile. A void lip set is
the 12 border pieces in the planner's border order (n e s w cnw cne csw cse dnw dne dse dsw; areagen_core.lua borderPieces), laid
on the void tile by the floor family next to it:
  - the floor's own surface (gen_ruined_heaven.surface, or the stain floors' edge field) in a ragged band, narrow (3 px) on the sides
    where the O857 face hangs (n, w: the floor lies north or west of the void tile) so the face still shows, wide (6 px) on the
    others;
  - the face of O857 under it where the old set had one (n face_s_a, dne face_s_b, w face_e_a, dsw face_e_b, dnw inner, cnw outer),
    so one set replaces the old one on the void tile and nothing is laid twice;
  - a lit rim where the band faces the light (top left) and a dark shade of the material on the free edge, never black (the O887
    craft rules: borders carry their family's texture, the edge is ragged, black outline 0);
  - the O887 colour map of craft_fix.tone (the same as gen_ruined_heaven's pair 107 form), so the lips join their grounds.
Six sets: the five ruined heaven floors (sky_marble, sky_rot, sky_blood, sky_cloud, sky_ash) and one for the nine heaven floors of
O863 (misted ivory marble; the library floors keep their own pictures, the lip is ours).

Ids: 72 items appended to pair 106 (46,501 items, the crypt kit of pair 105 ends at 46501; pair 106 added effects only) at client
ids 46502-46573, server id = client id + 4000 (50502-50573). Server step: server/tools/install_void_lip.py (install_all step
`voidlip`, behind client_pair.PAIR_VOID_LIP = 107); the area generator lays the sets for the sky themes only with opts.clientPair
107 or more (areagen_config.lua `voidlip`): every older plan keeps its bytes. Since pair 104 the sky themes lie over the kit void
of O885, where these floors borrowed the kit's cloud rim; from pair 107 a floor lays its own lip over either void (the kit void
is the same dusky violet-grey). Needs numpy and Pillow (the fx venv of CI).
"""
import csv
import hashlib
import io
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_ruined_heaven as G  # noqa: E402
import craft_fix as F  # noqa: E402
from gen_cliff_art import wobble, grain, clean  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'void_lip.csv')
SUMS = os.path.join(ART, 'void_lip.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_void_lip_ids.lua')

PAIR = 107                   # client_pair.PAIR_VOID_LIP
PAIR106_DAT_MD5 = 'b884ff2993dbc92f4fc572c105acc269'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 106
EXPECT_ITEMS = 46501         # the items of pair 106
FIRST = 46502
SERVER_OFFSET = 4000
CELL = 32

LIP = G.LIP                                     # the planner's border piece order
SETS = ('sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash', 'heaven')
SET_WORDS = {'sky_marble': 'cracked sky marble', 'sky_rot': 'rotting gilded floor', 'sky_blood': 'blood-soaked marble',
             'sky_cloud': 'sickly cloud', 'sky_ash': 'ash-strewn marble', 'heaven': 'misted heaven marble'}
SET_PAL = {'sky_marble': 'wyrm', 'sky_rot': 'wyrm', 'sky_blood': 'wyrm', 'sky_cloud': 'rime', 'sky_ash': 'wyrm', 'heaven': 'blood'}
SET_SEED = {'sky_marble': 9811, 'sky_rot': 9821, 'sky_blood': 9831, 'sky_cloud': 9841, 'sky_ash': 9851, 'heaven': 9861}
# the O857 face of the old void set under each piece (areagen_config.lua sky.pieces.sky_void_face), None: no face
FACE_OF = {'n': 'face_s_a', 'dne': 'face_s_b', 'w': 'face_e_a', 'dsw': 'face_e_b', 'dnw': 'inner', 'cnw': 'outer'}
NARROW, WIDE = 3, 6          # band width (px) on a side where the face hangs / elsewhere
FIELDS = ['key', 'set', 'piece', 'client_id', 'server_id', 'name', 'face', 'flags', 'otb_group', 'otb_flags', 'top_order']
FLAGS = 'clip notmoveable'
ONTOP = 1 << 13


def pieces():
    out = []
    cid = FIRST
    for s in SETS:
        for p in LIP:
            out.append(dict(key='%s_voidlip_%s' % (s, p), set=s, piece=p, client_id=cid, server_id=cid + SERVER_OFFSET,
                            name='%s void lip %s' % ('ruined heaven ' + SET_WORDS[s] if s != 'heaven' else 'heaven marble',
                                                     G.LIP_WORDS[p]),
                            face=FACE_OF.get(p, ''), flags=FLAGS, otb_group=0, otb_flags=ONTOP, top_order=1))
            cid += 1
    return out


def table_errors(rows):
    errs = []
    if [int(r['client_id']) for r in rows] != list(range(FIRST, FIRST + len(rows))):
        errs.append('client ids are not %d.. in order' % FIRST)
    if len(rows) != len(SETS) * len(LIP):
        errs.append('%d rows, want %d' % (len(rows), len(SETS) * len(LIP)))
    if len({r['key'] for r in rows}) != len(rows) or len({r['name'] for r in rows}) != len(rows):
        errs.append('keys or names repeat')
    for r in rows:
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (r['key'], SERVER_OFFSET))
    return errs


# ------------------------------------------------------------------------------------------------------------- drawing
def heaven_surface():
    """misted ivory marble (the `blood` palette's marble and cream): near clean, a faint mottle and a few grey veins"""
    cv = G.Canvas('blood')
    f = G.field(9862, 4)
    L = 236 + f // 120 + grain(9863) // 4
    cv.put(np.ones((CELL, CELL), bool), L, 'marble')
    vein = clean(np.abs(G.field(9864, 8)) < 26)
    cv.put(vein, np.full((CELL, CELL), 182) + grain(9865) // 3, 'marble')
    cv.put(clean(G.field(9866, 8) > 520), np.full((CELL, CELL), 205), 'cream')
    return cv


def surface(s):
    if s == 'heaven':
        return heaven_surface()
    if s in G.STAINS:
        return G.GROUND_FN[s]('a', edge_only=True)
    return G.surface(s)


def band_widths(piece):
    """band width of each side of the tile for a piece: narrow where the O857 face hangs (the floor north or west)"""
    return {'n': NARROW, 'w': NARROW, 'e': WIDE, 's': WIDE}


def lip_mask(seed, piece):
    """gen_ruined_heaven.lip_mask with the void lip's band widths (a ragged band, corners alone, bends rounded)"""
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    W = band_widths(piece)
    P = {side: W[side] + wobble(seed + k, 2 if W[side] > NARROW else 1, passes=4) for k, side in enumerate('nesw')}
    band = {'n': v < P['n'][u], 's': v > CELL - 1 - P['s'][u], 'w': u < P['w'][v], 'e': u > CELL - 1 - P['e'][v]}

    def block(a, b, ua, vb):
        ra = P[a][u] - 1 - vb + np.minimum(2, ua // 2)
        rb = P[b][v] - 1 - ua + np.minimum(2, vb // 2)
        return (ra >= 0) & (rb >= 0) & ~((ra < 3) & (rb < 3) & ((3 - ra) + (3 - rb) > 3))
    corner = {'cnw': block('n', 'w', u, v), 'cne': block('n', 'e', CELL - 1 - u, v),
              'csw': block('s', 'w', u, CELL - 1 - v), 'cse': block('s', 'e', CELL - 1 - u, CELL - 1 - v)}
    if piece in band:
        m = band[piece]
    elif piece in corner:
        m = corner[piece]
    else:
        a, b = piece[1], piece[2]
        m = band[a] | band[b]
        ia = {'n': v - P['n'][u], 's': (CELL - 1 - P['s'][u]) - v, 'w': u - P['w'][v], 'e': (CELL - 1 - P['e'][v]) - u}
        m |= (ia[a] >= 0) & (ia[b] >= 0) & (ia[a] + ia[b] < 3)
    return clean(m)


def lip_rgba(s, piece):
    """RGBA of the lip band alone (before the face and the craft map)"""
    src = surface(s)
    cv = G.Canvas(src.pal)
    m = lip_mask(SET_SEED[s], piece)
    u, v = cv.u, cv.v
    cv.L = np.where(m, src.L + (CELL - (u + v)) // 4, 0)
    cv.M = np.where(m, src.M, 0)
    cv.on = m.copy()
    p = np.pad(m, 1, mode='edge')
    edge = m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    tile_edge = (u == 0) | (u == CELL - 1) | (v == 0) | (v == CELL - 1)
    free = edge & ~tile_edge
    up_open = m & ~p[2:, 1:-1]          # the void below the band: the edge faces south
    left_open = m & ~p[1:-1, 2:]        # the void right of the band: the edge faces east
    facing_light = free & ~(up_open | left_open)        # the edge faces north or west: it catches the top-left light
    # one pixel in from a free edge: a lit lip where the edge faces the light, a shade where it faces away
    q = np.pad(free, 1)
    near_free = m & ~edge & (q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:])
    cv.shade(near_free & ~(np.roll(up_open, -1, 0) | np.roll(left_open, -1, 1)), 18)
    # the free edge itself: a dark shade of the material (deeper where it faces away from the light), never black
    cv.shade(free & facing_light, -46)
    cv.shade(free & ~facing_light, -88)
    return cv.render()


def frames_of(r):
    lip = lip_rgba(r['set'], r['piece'])
    out = np.zeros((CELL, CELL, 4), np.uint8)
    if r['face']:
        out = G.face_piece(r['face']).render()
    on = lip[..., 3] > 0
    out[on] = lip[on]
    a = F.tone(out)
    a = F.outline(a)
    return [a]


def draw_all():
    return {r['key']: frames_of(r) for r in pieces()}


# ------------------------------------------------------------------------------------------------------------- files
def digest(frames):
    h = hashlib.sha256()
    for a in frames:
        h.update(np.ascontiguousarray(a).tobytes() + repr(a.shape).encode())
    return h.hexdigest()


def spec_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([r[k] for k in FIELDS])
    return out.getvalue()


def sums_text(arts):
    return ''.join('%s  %s\n' % (digest(arts[r['key']]), r['key']) for r in pieces())


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_void_lip.py table --write from its table (art_import/void_lip.csv). Do not edit.',
             '-- The void lips of the sky floors of client pair 107 (O906): set -> piece -> server id (client id + 4000). A set',
             '-- holds the 12 border pieces in the planner order, laid on the void tile next to a floor of the set (the O857 face',
             '-- drawn in where the old void set had one). Read by server/tests/areagen_voidlip_test.lua against areagen_config.lua',
             '-- `voidlip`. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR, 'M.first = %d' % int(rows[0]['server_id']),
             'M.last = %d' % int(rows[-1]['server_id']), '', 'M.sets = {']
    body = []
    for s in SETS:
        parts = ['%s = %d' % (r['piece'], int(r['server_id'])) for r in rows if r['set'] == s]
        body.append('\t%s = {%s}' % (s, ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        w.writerow([r['key'], 'item', 'border', r['name'], 'void_lip/%s' % r['key'], 0, 0, 1, 1, 1, 1, r['flags'], 'new', '',
                    'family=void_lip|set=%s|piece=%s' % (r['set'], r['piece'])])
    return out.getvalue()


# ------------------------------------------------------------------------------------------------------------- the bar
def piece_problems(r, frames):
    out = []
    if len(frames) != 1:
        out.append('%d frames, want 1' % len(frames))
    a = frames[0]
    if a.shape != (CELL, CELL, 4):
        return out + ['size %s' % (a.shape,)]
    al = a[..., 3]
    if set(np.unique(al).tolist()) - {0, 255}:
        out.append('alpha is not 0/255')
    if (a[al == 0][:, :3] != 0).any():
        out.append('colour under transparent pixels')
    vis = al > 0
    if not (0 < vis.sum() < CELL * CELL):
        out.append('a border leaves part of the tile free')
    rgb = a[..., :3].astype(int)
    solid = al == 255
    rim = solid & ~F.cc.erode(solid)
    if (rim & (rgb.max(-1) < 40)).any():
        out.append('a black rim pixel (the O887 border rule: black outline 0)')
    off = F.rows_off(frames, 'border')
    if len(off) > 3:
        out.append('craft bar: %d rows off (%s)' % (len(off), ', '.join(m for m, *_ in off)))
    return out


def join_problems(arts):
    """a side piece repeats along its side: its two ends meet; the band of the lip continues across the tile edge"""
    out = []
    for s in SETS:
        for p, ax in (('n', 1), ('s', 1), ('e', 0), ('w', 0)):
            lip = lip_mask(SET_SEED[s], p)
            e0, e1 = (lip[:, 0], lip[:, -1]) if ax == 1 else (lip[0, :], lip[-1, :])
            if (e0 != e1).sum() > 2:
                out.append('%s %s: the band does not meet itself across the tile edge' % (s, p))
    return out


def check(quiet=False):
    say = (lambda *a: None) if quiet else print
    rows = pieces()
    errs = table_errors(rows)
    have = list(csv.DictReader(open(SPEC, encoding='utf-8'))) if os.path.exists(SPEC) else []
    if [[str(r[k]) for k in FIELDS] for r in rows] != [[r[k] for k in FIELDS] for r in have]:
        errs.append('art_import/void_lip.csv is not the table of the script (run gen_void_lip.py table --write)')
    if (open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else '') != ids_text(rows):
        errs.append('server/data/lib/chaos_void_lip_ids.lua is stale (run gen_void_lip.py table --write)')
    arts = draw_all()
    if any(digest(arts[k]) != digest(v) for k, v in draw_all().items()):
        errs.append('two draws differ')
    for r in rows:
        errs += ['%s: %s' % (r['key'], e) for e in piece_problems(r, arts[r['key']])]
    errs += join_problems(arts)
    if (open(SUMS, encoding='utf-8').read() if os.path.exists(SUMS) else '') != sums_text(arts):
        errs.append('art_import/void_lip.sums is stale (run gen_void_lip.py table --write)')
    if len({digest(a) for a in arts.values()}) != len(arts):
        errs.append('two pieces are the same picture')
    for e in errs:
        print('FAIL', e)
    say('void lip: %d pieces, %s' % (len(rows), 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(write):
    rows = pieces()
    if write:
        arts = draw_all()
        open(SPEC, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(arts))
        open(IDS_LUA, 'w', encoding='utf-8', newline='').write(ids_text(rows))
        print('wrote', os.path.relpath(SPEC, ROOT), os.path.relpath(SUMS, ROOT), 'and', os.path.relpath(IDS_LUA, ROOT))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


def cmd_sheets(out):
    os.makedirs(out, exist_ok=True)
    arts = draw_all()
    rows = pieces()
    sh = np.zeros((len(SETS) * CELL, len(LIP) * CELL, 4), np.uint8)
    for i, s in enumerate(SETS):
        for j, p in enumerate(LIP):
            sh[i * CELL:(i + 1) * CELL, j * CELL:(j + 1) * CELL] = arts['%s_voidlip_%s' % (s, p)][0]
    Image.fromarray(sh, 'RGBA').resize((sh.shape[1] * 4, sh.shape[0] * 4), Image.NEAREST).save(os.path.join(out, 'void_lip.png'))
    print('wrote', os.path.join(out, 'void_lip.png'), len(rows), 'pieces')
    return 0


def scene(lips, phase=0):
    """RGB of gen_ruined_heaven's sample island in the pair 107 form: its scene with the void tiles taking the void lip set of
    every floor family next to them (areagen_core.lua paintBorders: borderPieces of each higher family) instead of the faces"""
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import map_tile_rules as MR
    arts = G.draw_all('p107')
    fam, objs, W, H = G.sample_map()
    img = G.scene(phase, arts).astype(np.int64)
    base = np.zeros_like(img)
    # repaint the void tiles: the void ground, then the lips of each floor family round it (low z first)
    for (x, y), f in fam.items():
        if f != 'sky_void':
            continue
        pool = ''.join(k * n for k, n in G.GROUND_WEIGHT[f].items())
        tile = arts['sky_void_%s' % pool[G.mix(x, y) % len(pool)]][0][..., :3].astype(np.int64)
        for s in sorted(G.FAMILIES, key=lambda q: G.ZORDER[q]):
            near = {(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if fam.get((x + dx, y + dy)) == s}
            for nm in MR.border_pieces((0, -1) in near, (1, 0) in near, (0, 1) in near, (-1, 0) in near, (1, -1) in near,
                                       (-1, -1) in near, (1, 1) in near, (-1, 1) in near):
                a = lips['%s_voidlip_%s' % (s, nm)][0]
                al = a[..., 3:4].astype(np.int64)
                tile = (a[..., :3].astype(np.int64) * al + tile * (255 - al)) // 255
        base[y * CELL:(y + 1) * CELL, x * CELL:(x + 1) * CELL] = tile
        img[y * CELL:(y + 1) * CELL, x * CELL:(x + 1) * CELL] = tile
    # the objects again on top (a tall object of a floor tile may reach over a void tile)
    del base
    for key, x, y in sorted(objs, key=lambda o: (o[2], o[1])):
        a = arts[key][phase % len(arts[key])]
        h_, w_ = a.shape[:2]
        x1, y1 = (x + 1) * CELL, (y + 1) * CELL
        x0, y0 = x1 - w_, y1 - h_
        sx, sy = max(0, -x0), max(0, -y0)
        reg = img[max(0, y0):y1, max(0, x0):x1]
        a = a[sy:, sx:]
        al = a[..., 3:4].astype(np.int64)
        reg[...] = (a[..., :3].astype(np.int64) * al + reg * (255 - al)) // 255
    return np.clip(img, 0, 255).astype(np.uint8)


def cmd_preview(out):
    """before / after (pair 106 left: the faces only, pair 107 right: the void lips and the craft form) as PNG and MP4"""
    import subprocess
    os.makedirs(out, exist_ok=True)
    lips = draw_all()
    old = G.draw_all()
    tmp = tempfile.mkdtemp(prefix='vl_frames_', dir=out)
    try:
        for k in range(4):
            l, r_ = G.scene(k, old), scene(lips, k)
            im = np.concatenate([l, np.full((l.shape[0], 8, 3), 255, np.uint8), r_], 1)
            if k == 0:
                Image.fromarray(im, 'RGB').save(os.path.join(out, 'void_lip_scene.png'))
            for j in range(10):
                Image.fromarray(im, 'RGB').save(os.path.join(tmp, 'f%04d.png' % (k * 10 + j)))
        mp4 = os.path.join(out, 'void_lip.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-stream_loop', '5', '-framerate', '5', '-i',
                        os.path.join(tmp, 'f%04d.png'), '-vf', 'scale=iw*2:ih*2:flags=neighbor,pad=ceil(iw/2)*2:ceil(ih/2)*2',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-crf', '20', mp4], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('wrote', os.path.join(out, 'void_lip_scene.png'), 'and', mp4)
    return 0


# ------------------------------------------------------------------------------------------------------------- pair
def build(dat, spr, out_dir, want_md5=PAIR106_DAT_MD5, first=FIRST, expect=EXPECT_ITEMS):
    """pair 106 + the void lips appended as new items (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = G.md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 106 only (%s)' % (have, want_md5))
    if check(quiet=True):
        sys.exit('refused: `check` fails (the table, the sums or the ids file are not current)')
    rows = pieces()
    arts = draw_all()
    work = tempfile.mkdtemp(prefix='void_lip_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'void_lip'))
        for r in rows:
            Image.fromarray(arts[r['key']][0], 'RGBA').save(os.path.join(work, 'void_lip', r['key'] + '.png'))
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
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), first, assets=PAIR)
    for b in bad:
        print('FAIL', b)
    print('void lip: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def live(dat, spr, first=FIRST, log=print, assets=None):
    """the pair holds every piece at its id: one 1x1 picture, the dat flags and the pixels of the drawing; [] = fine. Pending (no
    problem) while client_pair.PAIR_ASSETS is under PAIR and the pair has no item of this step yet."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    a = client_pair.PAIR_ASSETS if assets is None else assets
    d, s = Dat(dat), Spr(spr)
    items = {t.id: t for t in idt.parse_dat(d.data, idt.OUR_KINDS)['item']}
    if a < PAIR and first not in items:
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the void lips come with pair %d)' % (first, a, PAIR))
        return []
    arts = draw_all()
    want = iat.item_flags(dict(flags=FLAGS), None)
    bad = []
    for k, r in enumerate(pieces()):
        cid = first + k
        t = items.get(cid)
        if t is None:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, 1, 1, 1, 1, 1, 1):
            bad.append('%s: item %d is not one 1x1 picture' % (r['key'], cid))
            continue
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, FLAGS))
        got = G.pair_frames(s, g, 1, 1, 1)[0]
        if not np.array_equal(iat.decoded(got), iat.decoded(arts[r['key']][0])):
            bad.append('%s: item %d differs from the drawing' % (r['key'], cid))
    return bad


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    if cmd == 'check' and len(a) == 1:
        return check()
    if cmd == 'table':
        return cmd_table('--write' in a)
    if cmd == 'sheets' and len(a) == 2:
        return cmd_sheets(a[1])
    if cmd == 'preview' and len(a) == 2:
        return cmd_preview(a[1])
    if cmd == 'build' and len(a) == 4:
        return build(a[1], a[2], a[3])
    if cmd == 'live' and len(a) == 3:
        bad = live(a[1], a[2])
        for b in bad:
            print('FAIL', b)
        print('void lip live: %d pieces, %s' % (len(pieces()), 'OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
