#!/usr/bin/env python3
"""The three realm bosses of the Realm War, outfits 3759-3761 of pair 99 (O864; docs/GUERRA_DOS_REINOS.md section 8; client/MANIFEST.md
"Realm War bosses (O864)"): owner 2026-12-05 "Faça a arte dos dois bosses da guerra", the looks of the monster art rules of CLAUDE.md;
the third, the Chaos Angel, owner "coloca o anjo como terceiro boss da guerra".

    python3 -I gen_realm_bosses.py check [--src DIR ...]      # the table, the sums, the words, the pictures, the library row, the monsters
                                                              #   and the map; with --src also the library seraph built as the table says
    python3 -I gen_realm_bosses.py looks [--check]            # server/data/monster/monster_realmwar_looks.csv from the files and the table
    python3 -I gen_realm_bosses.py table --src DIR ... [--write]   # measure the rows (committed pictures and the library), print or write
                                                              #   the table, the sums and art_import/realm_bosses_library.csv
    python3 -I gen_realm_bosses.py build DAT SPR OUT_DIR --src DIR ...   # pair 98 in (3,758 outfits, its dat md5), 3 outfits more out
    python3 -I gen_realm_bosses.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 99)
    python3 -I gen_realm_bosses.py quality DAT SPR            # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_realm_bosses.py preview OUT.mp4 --dat D --spr S   # the looks in game at true size (never committed)

Art. Words only: the Lord of the Pit and the Chaos Angel are drawn by PixelLab from a description of ours (the Fallen Seraph is the
library outfit below), never from a picture of anyone else's (art_import/realm_bosses_words.csv: key, monster, PixelLab character id, the description). Recipe of CLAUDE.md "Monster art": create_character mode
standard, view oblique, 4 directions, size 112 (a boss). Big (owner 2026-12-05 "esses 3 são bosses, então faça eles grandes"): the four
standing pictures of each boss were drawn again at twice that size by edit_image_pro_flash on a 256 px canvas, our own 112 px picture
as the reference (new detail, not doubled pixels), so each outfit is 7x7 (224 px, Malgrath's size and the most a dat holds:
its exact size is one byte). Motion: animate_character mode v3 from those pictures (custom start frame), the wings and the horns named
in every frame: walk 8 and idle 4 a direction. The committed pictures are those results with
hard alpha and specks dropped; the standing picture of a direction is its idle frame 0. Fixes by code at import, none in the build
(lean 0.00): the Lord of the Pit's motion added fire, smoke and pale patches round the body, so a
pixel far from the colours of its standing picture or outside its grown outline is dropped. The O728 lean band is measured on the
pictures halved (DRAWN_AT): the Lord of the Pit keeps the shear back of its first drawing (k -0.3), inside the band.

The Fallen Seraph (Serafim Caido) is not drawn by us any more (owner 2026-12-05: "tire a espada", then "veja na biblioteca se temos
algo que possamos colocar no lugar desse anjo", choice A, "pode fazer o import com os efeitos"): outfit 974 of volume 050 of the owner's
sprite library (gen_library_realms.py's reader; held or donated, never in git, never sent anywhere), a 7x7 fallen angel with spread
wings, a hooded cloak and a scythe, 6 phases. art_import/realm_bosses_library.csv holds where it is (volume, outfit, the span of the
thing in its dat, the format, src = 12 hex of the sha256 of its sprite records); table and build read it with --src. The treatment by
code (owner "tire esse outline branco e coloque um preto, e veja o que mais ele precisa pra ficar mais com a cara do jogo"): the pale
outline black, the tan wings a dark plum ash, the teal cloak navy, the crimson scythe and eyes the one accent, one palette of PALETTE
colours; effect layers by code: the accent pulses over the loop, a dark crimson rim on the wing edges, embers rising round the body.
Idle is its 6 phases (200 ms), walk 8 of 100 ms on the same flap (WALK_PHASE); kept at its own oblique view (AS_DRAWN). The Lord of the Pit
(Senhor do Poco): a horned demon king of charcoal bone plates with lava red cracks (the throne of the words did not come out; the
second drawing, the first was a shapeless bone mass), one lava red accent. The Chaos Angel (Anjo do Caos): an angel taken by chaos, split down the middle, the left
half pale grey with one grey feathered wing, the right half charcoal demon with a horn, a claw and a torn wing stump, violet cracks on
the split, one violet accent; its motion added lightning, smoke and a loose feather, dropped as the Lord of the Pit's were, and its idle
is the four frames after v3's start frame (the start frame drew the wing smaller). All 7x7. Everything else is
gen_realm_bosses.py's and gen_drive_monsters.py's (standing point, hard alpha, idle 4 of 300 ms, walk 8 of 100 ms, the append of
gen_wst_outfits.build). The outfits go after the 3,758 outfits of pair 98 (O864 ends at 3758; O857 and O863 added items only). The
monster files keep their stand-in looks; the install step `realmwarbosses` (server/tools/install_monster_realmwar_looks.py) moves them
behind chaosClientPair >= 99 (client_pair.PAIR_REALM_BOSSES). Needs numpy and Pillow (the fx venv) for everything but `check` without
pictures; `preview` needs ffmpeg.
"""
import contextlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_drive_monsters as D  # noqa: E402
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'realm_bosses.csv')
SUMS = os.path.join(ART, 'realm_bosses.sums')
ROOT = os.path.join(ART, 'realm_bosses')
WORDS = os.path.join(ART, 'realm_bosses_words.csv')
REPO = W.REPO
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_realmwar_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 99                           # client_pair.PAIR_REALM_BOSSES
OUTFITS_BEFORE = 3758               # pair 98: pair 99's 3,758 (O864 ends at 3758); pairs 97 and 98 added items only
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR98_DAT_MD5 = 'd73c0e29f4962fdea116e77ec8c9815f'   # pair 98 as built for O863 (client/MANIFEST.md)
# key -> monster; in outfit order (hunt monsters first, then the world bosses)
MONSTERS = (
    ('seraph', 'Fallen Seraph'),
    ('pitlord', 'Lord of the Pit'),
    ('angel', 'Chaos Angel'),
)
POOLED_BY_STEP = {}
BOSSES = ('seraph', 'pitlord', 'angel')      # all 7x7 (owner 2026-12-05 "esses 3 são bosses, então faça eles grandes"; Malgrath's size)
BOSS_TILES = 7      # 224 px, the largest outfit a dat holds (its exact size is one byte), Malgrath's size
SCALED = {}
SCALE_RULE = 'a redraw is drawn at game size'
TILES_OF = {k: (BOSS_TILES if k in BOSSES else 3) for k, _m in MONSTERS}
# keys whose lean measure misses the O728 band as drawn at their oblique view
AS_DRAWN = {'seraph': 'library art kept at its own oblique view: the spread wings and the scythe move the measure'}
# keys taken from the owner's sprite library (owner 2026-12-05 "veja na biblioteca se temos algo que possamos colocar no lugar desse
# anjo", choice A, "pode fazer o import com os efeitos"): no picture of them is in git; the build reads the outfit from the library
# (--src) and draws the treatment and the effect layers by code (seraph_frames)
LIB_KEYS = ('seraph',)
LIB_CHOICE = {'seraph': ('050', 974)}
LIBRARY = os.path.join(ART, 'realm_bosses_library.csv')
LIB_FIELDS = ['key', 'vol', 'outfit', 'at', 'end', 'fmt', 'src']
ROWS = tuple((None, k, 'redraw') for k, _m in MONSTERS)
KEYS = tuple(k for k, _m in MONSTERS)
HEADER = D.HEADER


# ---------------------------------------------------------------- the library outfit (LIB_KEYS)

class LibError(Exception):
    pass


def _lib():
    import gen_library_realms as L
    return L


def lib_rows(path=LIBRARY):
    import csv
    if not os.path.exists(path):
        return []
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def lib_text(rs):
    return ','.join(LIB_FIELDS) + '\n' + ''.join(','.join(str(r[k]) for k in LIB_FIELDS) + '\n' for r in rs)


def lib_problems(rs=None):
    """art_import/realm_bosses_library.csv: one row per key of LIB_KEYS in order, the volume and outfit of LIB_CHOICE, where the thing
    starts and ends in its dat, a format the library reader knows, src = 12 hex"""
    import re
    rs = lib_rows() if rs is None else rs
    out = []
    if [r['key'] for r in rs] != list(LIB_KEYS):
        out.append('art_import/realm_bosses_library.csv: the keys are not LIB_KEYS, in their order')
    for r in rs:
        want = LIB_CHOICE.get(r['key'])
        if want and (r['vol'], r['outfit']) != (want[0], str(want[1])):
            out.append('%s: volume %s outfit %s, LIB_CHOICE gives %s %s' % (r['key'], r['vol'], r['outfit'], want[0], want[1]))
        if not (r['at'].isdigit() and r['end'].isdigit() and int(r['at']) < int(r['end'])):
            out.append('%s: at %s and end %s are not a thing span' % (r['key'], r['at'], r['end']))
        try:
            _lib().fmt_of(r['fmt'])
        except Exception:
            out.append('%s: format %s is not one of the library reader' % (r['key'], r['fmt']))
        if not re.fullmatch(r'[0-9a-f]{12}', r['src'] or ''):
            out.append('%s: src %s is not 12 hex' % (r['key'], r['src']))
    return out


def lib_locate(lib, vol, outfit):
    """(at, end, format) of outfit `outfit` of a library volume: thing number items + outfit of the dat"""
    import struct
    L = _lib()
    d = lib.vol(vol)[0]
    ni = struct.unpack_from('<H', d, 4)[0]
    got = L.walk(d, {ni + int(outfit)})
    if ni + int(outfit) not in got:
        raise LibError('volume %s has no outfit %s' % (vol, outfit))
    return got[ni + int(outfit)]


def lib_group(lib, r):
    """group 0 of a table row's outfit, parsed at its offset, refused when it ends elsewhere or its sprites are not the src of the row"""
    L = _lib()
    d, sprz = lib.vol(r['vol'])
    q, _flags, groups = L.parse_thing(d, int(r['at']), L.fmt_of(r['fmt']))
    if q != int(r['end']):
        raise LibError('%s: outfit %s of volume %s ends at %d, the table says %s' % (r['key'], r['outfit'], r['vol'], q, r['end']))
    g = groups[0]
    if L.src_digest(sprz, g) != r['src']:
        raise LibError('%s: the sprites of outfit %s of volume %s are not src %s' % (r['key'], r['outfit'], r['vol'], r['src']))
    return g


def lib_table(srcs):
    """the rows of LIB_CHOICE read from the library"""
    L = _lib()
    lib = L.Library(srcs)
    out = []
    for k in LIB_KEYS:
        vol, oid = LIB_CHOICE[k]
        at, end, fmt = lib_locate(lib, vol, oid)
        g = L.parse_thing(lib.vol(vol)[0], at, fmt)[2][0]
        out.append({'key': k, 'vol': vol, 'outfit': str(oid), 'at': str(at), 'end': str(end), 'fmt': L.fmt_text(fmt),
                    'src': L.src_digest(lib.vol(vol)[1], g)})
    return out


# the treatment of the library seraph (owner "tire esse outline branco e coloque um preto, e veja o que mais ele precisa pra ficar
# mais com a cara do jogo"): the pale outline black, the tan wings a dark plum ash, the teal cloak navy, the crimson scythe and eyes
# the one accent; effect layers by code (CLAUDE.md "Effects are code layers"): the accent pulses over the loop, a dark crimson rim
# on the wing edges, embers rising round the body (alpha 0 or 255 only)
OUTLINE = (14, 12, 18)
ASH = ((24, 20, 30), (42, 36, 50), (64, 56, 74), (92, 82, 102), (128, 116, 136))
NAVY = ((14, 16, 28), (26, 32, 54), (42, 52, 82), (64, 78, 114), (98, 112, 150))
RIM = (96, 16, 30)
EMBERS = ((226, 70, 44), (190, 36, 34), (128, 20, 30))
PULSE = 0.3
N_EMBERS = 9


def _hsv(a):
    import numpy as np
    f = a[..., :3].astype(float) / 255
    mx, mn = f.max(2), f.min(2)
    d = mx - mn + 1e-9
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    h = np.zeros_like(mx)
    m = mx == r
    h[m] = ((g - b)[m] / d[m]) % 6
    m2 = (mx == g) & ~m
    h[m2] = ((b - r)[m2] / d[m2]) + 2
    m3 = ~m & ~m2
    h[m3] = ((r - g)[m3] / d[m3]) + 4
    return h / 6, np.where(mx > 0, (mx - mn) / (mx + 1e-9), 0), mx


def _ramp(t, ramp):
    import numpy as np
    R = np.array(ramp, float)
    t = np.clip(t, 0, 1) * (len(R) - 1)
    i = np.minimum(np.floor(t).astype(int), len(R) - 2)
    f = (t - i)[..., None]
    return np.rint(R[i] * (1 - f) + R[i + 1] * f).astype(np.uint8)


def treat(im):
    """the treatment of one library frame (hard alpha in, hard alpha out): (picture, accent mask)"""
    import numpy as np
    im = im.copy()
    a = im[..., 3] > 0
    h, s, v = _hsv(im)
    near = np.zeros_like(a)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= ~np.roll(np.roll(a, dy, 0), dx, 1)
    neutral = (im[..., :3].max(2).astype(int) - im[..., :3].min(2)) < 14
    outline = a & near & (neutral | (s < 0.28)) & (v > 0.45)
    wing = a & ~outline & (h > 0.06) & (h < 0.17) & (s > 0.15)
    im[wing, :3] = _ramp((v[wing] - 0.25) / 0.7, ASH)
    cloak = a & ~outline & (h > 0.42) & (h < 0.62) & (s > 0.2)
    im[cloak, :3] = _ramp(v[cloak] / 0.75, NAVY)
    pale = a & ~outline & (s < 0.3) & (v > 0.68)
    im[pale, :3] = ASH[4]
    im[outline, :3] = OUTLINE
    edge = np.zeros_like(a)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        edge |= np.roll(np.roll(outline | ~a, dy, 0), dx, 1)
    rim = wing & edge
    im[rim, :3] = RIM
    h2, s2, v2 = _hsv(im)
    accent = a & ~outline & ((h2 > 0.9) | (h2 < 0.03)) & (s2 > 0.4) & (v2 > 0.2)
    return im, accent


def effects(im, accent, t, seed, box):
    """the effect layers at loop time t in [0, 1): the accent pulse and the embers (deterministic, the loop closes)"""
    import math
    import numpy as np
    im = im.copy()
    k = 1 + PULSE * math.sin(2 * math.pi * t)
    im[accent, :3] = np.clip(np.rint(im[accent, :3].astype(float) * k), 0, 255).astype(np.uint8)
    rs = np.random.RandomState(seed)
    x0, y0, x1, y1 = box
    H, W_ = im.shape[:2]
    for _i in range(N_EMBERS):
        bx, off, wob = rs.randint(x0 + 8, max(x0 + 9, x1 - 8)), rs.rand(), rs.rand() * 6.28
        life = (t + off) % 1.0
        if life > 0.85:
            continue
        y = int(round(y1 - 6 - (y1 - y0) * 0.9 * life))
        x = int(round(bx + 2 * math.sin(2 * math.pi * life * 2 + wob)))
        col = EMBERS[0 if life < 0.3 else 1 if life < 0.6 else 2]
        for dy in (0, 1):
            for dx in (0, 1):
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W_ and im[yy, xx, 3] == 0:
                    im[yy, xx] = (col[0], col[1], col[2], 255)
    return im


PALETTE = 48      # colours of the treated body before the effect layers (a short palette reads better at 1x)


def quantize(pics):
    """the pictures mapped to one palette of PALETTE colours (median cut over all of them), alpha kept"""
    import numpy as np
    from PIL import Image
    on = [p[..., 3] > 0 for p in pics]
    px = np.concatenate([p[m][:, :3] for p, m in zip(pics, on)])
    strip = Image.fromarray(px.reshape(1, -1, 3))
    pal = strip.quantize(PALETTE, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = []
    for p, m in zip(pics, on):
        q = Image.fromarray(np.ascontiguousarray(p[..., :3])).quantize(palette=pal, dither=Image.Dither.NONE).convert('RGB')
        a = p.copy()
        a[..., :3] = np.where(m[..., None], np.array(q), 0)
        out.append(a)
    return out


IDLE_OF = 6       # the library outfit flaps in 6 phases: idle 6 (200 ms), walk 8 (100 ms) on the same flap
WALK_PHASE = (0, 1, 1, 2, 3, 4, 4, 5)


def seraph_frames(lib, r):
    """{('idle' | 'walk', direction): [frames]} of the library seraph, treated, with the effect layers"""
    import numpy as np
    L = _lib()
    g = lib_group(lib, r)
    fr = L.thing_frames(lib.vol(r['vol'])[1], g)
    ph = g[6]
    out = {}
    tr = {(d, f): treat(fr[(d, 0, f)]) for d in range(4) for f in range(ph)}
    keys = sorted(tr)
    qs = quantize([tr[k][0] for k in keys])
    tr = {k: (q, tr[k][1]) for k, q in zip(keys, qs)}
    for d in range(4):
        base = [tr[(d, f % ph)] for f in range(ph)]
        al = np.zeros_like(base[0][0][..., 3], bool)
        for im, _a in base:
            al |= im[..., 3] > 0
        ys, xs = np.nonzero(al)
        box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        out[('idle', d)] = [effects(*base[(f * ph) // IDLE_OF], t=f / IDLE_OF, seed=11 + d, box=box) for f in range(IDLE_OF)]
        out[('walk', d)] = [effects(*base[WALK_PHASE[f] % ph], t=f / 8.0, seed=11 + d, box=box) for f in range(8)]
    return out


def export_root(srcs, out_root, lrows=None):
    """a picture root for measure and build: the committed folders of the drawn keys copied, every LIB_KEYS folder drawn from the
    library (standing picture = idle frame 0); returns out_root"""
    import shutil
    from PIL import Image
    L = _lib()
    lib = L.Library(srcs)
    for k in KEYS:
        if k not in LIB_KEYS:
            shutil.copytree(os.path.join(ROOT, k), os.path.join(out_root, k))
    by = {r['key']: r for r in (lib_rows() if lrows is None else lrows)}
    for k in LIB_KEYS:
        if k not in by:
            raise LibError('%s has no row in art_import/realm_bosses_library.csv (run table --src DIR --write)' % k)
        fr = seraph_frames(lib, by[k])
        d0 = os.path.join(out_root, k)
        for (grp, d), lst in fr.items():
            gd = os.path.join(d0, grp, ('north', 'east', 'south', 'west')[d])
            os.makedirs(gd, exist_ok=True)
            for i, a in enumerate(lst):
                Image.fromarray(a).save(os.path.join(gd, 'frame_%03d.png' % i))
        for d, name in enumerate(D.STANDING):
            Image.fromarray(fr[('idle', d)][0]).save(os.path.join(d0, name))
    return out_root


def rows(path=TABLE):
    return D.rows(path)


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_realm_bosses.py').replace('drive_monsters.sums', 'realm_bosses.sums')
            .replace('drive_redraw_words', 'realm_bosses_words').replace('O729_KEYS', 'MONSTERS')
            .replace('drive_redraw', 'realm_bosses').replace('O726', 'O864'))


_DRIVE_LEAN = D.lean_problems


DRAWN_AT = 2      # the bosses are drawn at twice the 112 size of a 4x4 boss (7x7 outfit): the O728 band in px is measured at that size


def lean_problems(r, placed):
    """the O728 lean rule, but not for a key of AS_DRAWN; a boss is measured on its frames shrunk by DRAWN_AT (the band is in px of
    the art size the rule was set for)"""
    if r['key'] in AS_DRAWN:
        return []
    if r['key'] in BOSSES and r['key'] not in LIB_KEYS:     # library art is at game size
        placed = {g: [D.shrink(a, DRAWN_AT) for a in lst] for g, lst in placed.items()}
    return _DRIVE_LEAN(r, placed)


@contextlib.contextmanager
def tiles(n):
    """gen_drive_monsters' outfit size set to n x n and its lean rule swapped for this one (AS_DRAWN) while the block runs (fit,
    scale and the size rule read D.TILES)"""
    old, old_max, had_ty = D.TILES, D.P.MAX_TILES, n in D.P.TY
    D.TILES = n
    D.P.MAX_TILES = max(old_max, n)
    D.P.TY.setdefault(n, D.P.TY[4])     # a big boss stands where a 4x4 one does on its tile
    D.lean_problems = lean_problems
    try:
        yield
    finally:
        D.TILES = old
        D.P.MAX_TILES = old_max
        if not had_ty:
            del D.P.TY[n]
        D.lean_problems = _DRIVE_LEAN


SIZE_RULE = 'every outfit of O864 is'
DISP_RULE = 'a negative x and |y| of 64 at most are wanted'


def problems(table=None, sums=None, root=None):
    """the table: the rows of ROWS in order from outfit 3759, every rule of gen_drive_monsters.problems with each row's own size
    (TILES_OF), the pictures (redraw_problems), the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    with tiles(BOSS_TILES):             # the size range reaches the bosses' size while the rules read it
        out = [x for x in (_here(y) for y in D.problems(t, s, FIRST_NEW, ROWS)) if SIZE_RULE not in x and DISP_RULE not in x
               and not (SCALE_RULE in x and x.split(':')[0] in SCALED)]
        for r in t:                     # the displacement of a big outfit: x from 0 to -(32 n - 32), |y| of 64 at most
            n, d = D.P.tiles_of_text(r['tiles']), D.P.disp_of_text(r['disp'])
            if d is None or not (n and -(32 * n - 32) <= d[0] <= 0) or abs(d[1]) > 64:
                out.append('%s: displacement %s, x from 0 to -%d and |y| of 64 at most are wanted' % (r['key'], r['disp'], 32 * (n or 1) - 32))
        for r in t:
            n = TILES_OF.get(r['key'], 3)
            if D.P.tiles_of_text(r['tiles']) != n:
                out.append('%s: size %s, TILES_OF gives %dx%d' % (r['key'], r['tiles'], n, n))
    if root is None:                    # the committed folders hold the drawn keys only; a library key is a row of LIBRARY
        out += [_here(x) for x in D.redraw_problems([r for r in t if r['key'] not in LIB_KEYS], ROOT)]
        out += lib_problems()
    else:
        out += [_here(x) for x in D.redraw_problems(t, root)]
    return out


def words_problems(path=None, keys=KEYS):
    """art_import/realm_bosses_words.csv: one row per key of MONSTERS in order, its monster, a PixelLab id and the description as it
    was sent (gen_drive_monsters.words_problems without the "dark fantasy" ending of O618: these follow CLAUDE.md "Monster art")"""
    path = WORDS if path is None else path
    keys = tuple(k for k in keys if k not in LIB_KEYS)      # a library key was not drawn from words
    return [_here(x) for x in D.words_problems(path, keys, MONSTERS) if 'dark fantasy' not in x]


def map_rows(table=None, old=None):
    """[(monster, the look the repository gives it, the look of pair 99)]"""
    t = rows() if table is None else table
    have = D.G.old_looks() if old is None else old
    by = {r['key']: int(r['new']) for r in t}
    return [(m, have.get(m), by.get(k)) for k, m in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_realmwar_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_realmwar_looks.csv is not up to date (run gen_realm_bosses.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(old=None, levels=None):
    """every monster of MONSTERS: known (a file of ours or a row of the committed bounty pool, whose look is one of pair 98), once; a 3x3
    key goes to a hunt monster of the pool, a boss key (BOSSES) to a monster that is none"""
    have = D.G.old_looks() if old is None else old
    lv = D.P.pool_levels() if levels is None else levels
    out, seen = [], set()
    for k, m in MONSTERS:
        if m in seen:
            out.append('%s is picked twice' % m)
        seen.add(m)
        if m not in have:
            out.append('%s has no monster file of ours and no row of the bounty pool' % m)
        elif not 1 <= int(have[m]) <= OUTFITS_BEFORE:
            out.append('%s: committed look %s, a look of pair 98 (1-%d)' % (m, have[m], OUTFITS_BEFORE))
        if k in BOSSES and m in lv:
            out.append('%s is a hunt monster of the bounty pool: a 7x7 look goes to a boss' % m)
        if k not in BOSSES and m not in lv and m not in POOLED_BY_STEP:
            out.append('%s is not a hunt monster of the bounty pool' % m)
    return out


def _one(r):
    return ((None, r['key'], 'redraw'),)


def built_problems(table=None, sums=None, root=None):
    """the rows built from the committed pictures, each at its own size: every frame rule, the row as the table has it, the outfit as the
    sums have it"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = []
    for r in t:
        if root is None and r['key'] in LIB_KEYS:
            continue                    # no picture of it in git: check --src builds it
        with tiles(TILES_OF.get(r['key'], 3)):
            out += [_here(x) for x in D.redraw_built_problems([r], s, ROOT if root is None else root)]
    return out


def measured(root=None, want=ROWS, first=FIRST_NEW):
    """[(row, placed)] of the rows of `want`, each measured at its own size"""
    out = []
    for i, w in enumerate(want):
        with tiles(TILES_OF.get(w[1], 3)):
            out += D.measured([], (w,), first + i, ROOT if root is None else root)
    return out


def table_text(rs):
    return D.table_text(rs)


def sums_text(sums):
    return D.sums_text(sums).replace('gen_drive_monsters.py', 'gen_realm_bosses.py').replace('(O726)', '(O864)')


def _md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, root=None, want=ROWS, first=FIRST_NEW, dat_md5=PAIR98_DAT_MD5, log=print):
    """pair 98 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 99 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 98)' % (n, first - 1))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 98 is %s' % (_md5(dat), dat_md5))
    ms = measured(root, want, first)
    by = {r['new']: (r, placed) for r, placed in ms}
    with tiles(BOSS_TILES):
        return W.build(dat, spr, out_dir, None, table=[r for r, _p in ms], first=first, log=log,
                       specs_of=lambda r: D.groups_of(*by[r['new']]), flags_of=D.P.flags_of)


def pack_sums(ms):
    """gen_drive_monsters.pack_sums with the size range reaching the bosses' size"""
    with tiles(BOSS_TILES):
        return D.pack_sums(ms)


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
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the realm bosses come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the realm bosses end at %s' % (n, t[-1]['new'])]
    s = read_sums() if sums is None else sums
    out = []
    for i, r in enumerate(t):
        with tiles(TILES_OF.get(r['key'], 3)):
            out += [_here(x) for x in D.live(dat, spr, table=[r], sums=s, first=first + i, log=lambda *_: None)]
    log('live: %d outfits %s to %s checked, %d problems' % (len(t), t[0]['new'], t[-1]['new'], len(out)))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    srcs = D.srcs_of(a)
    if cmd == 'check':
        p = problems() + words_problems() + monster_problems() + write_map(check=True)
        if not p:
            p += built_problems()
        if not p and srcs:
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    root = export_root(srcs, tmp)
                except (LibError, _lib().LibraryError) as e:
                    p.append(str(e))
                else:
                    p += built_problems(root=root)
        for line in p:
            print('PROBLEM', line)
        print('realm_bosses: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_realmwar_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
    if cmd == 'table':
        if not srcs:
            print('table needs the library: --src DIR (the volume of %s)' % ', '.join('%s %s' % v for v in LIB_CHOICE.values()))
            return 2
        lr = lib_table(srcs)
        if '--write' in a:
            open(LIBRARY, 'w', encoding='utf-8', newline='').write(lib_text(lr))
        with tempfile.TemporaryDirectory() as tmp:
            ms = measured(export_root(srcs, tmp, lr))
        rs = [r for r, _p in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(pack_sums(ms)))
            print('wrote %s, %s and %s' % (TABLE, SUMS, LIBRARY))
        return 0
    if cmd == 'build' and len(a) == 3:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        if not srcs:
            print('build needs the library: --src DIR')
            return 2
        with tempfile.TemporaryDirectory() as tmp:
            ids = build(*a, root=export_root(srcs, tmp))
        p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'))
        for line in p:
            print('PROBLEM', line)
        print('built %d outfits %d to %d' % (len(ids), ids[0], ids[-1]))
        return 1 if p else 0
    if cmd == 'live' and len(a) == 2:
        import fix_monster_craft as MC     # O947: the pair 116 form of the fixed outfits while PAIR_ASSETS is under 117
        form = MC.live_form('realm')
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
        with tiles(BOSS_TILES):
            D.preview(a[0], dat, spr, table=rows(), with_look=None)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
