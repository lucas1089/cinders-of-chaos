#!/usr/bin/env python3
"""The three realm bosses of the Realm War, outfits 3759-3761 of pair 99 (O864; docs/GUERRA_DOS_REINOS.md section 8; client/MANIFEST.md
"Realm War bosses (O864)"): owner 2026-12-05 "Faça a arte dos dois bosses da guerra", the looks of the monster art rules of CLAUDE.md;
the third, the Chaos Angel, owner "coloca o anjo como terceiro boss da guerra".

    python3 -I gen_realm_bosses.py check                      # the table, the sums, the words, the pictures, the monsters and the map
    python3 -I gen_realm_bosses.py looks [--check]            # server/data/monster/monster_realmwar_looks.csv from the files and the table
    python3 -I gen_realm_bosses.py table [--write]            # measure the rows from the committed pictures, print (or write) table and sums
    python3 -I gen_realm_bosses.py build DAT SPR OUT_DIR      # pair 98 in (3,758 outfits, its dat md5), 3 outfits more out (OUT_DIR new)
    python3 -I gen_realm_bosses.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 99)
    python3 -I gen_realm_bosses.py quality DAT SPR            # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_realm_bosses.py preview OUT.mp4 --dat D --spr S   # the looks in game at true size (never committed)

Art. Words only: each boss is drawn by PixelLab from a description of ours, never from a picture of anyone else's (art_import/
realm_bosses_words.csv: key, monster, PixelLab character id, the description). Recipe of CLAUDE.md "Monster art": create_character mode
standard, view oblique, 4 directions, size 112 (a boss). Big (owner 2026-12-05 "esses 3 são bosses, então faça eles grandes"): the four
standing pictures of each boss were drawn again at twice that size by edit_image_pro_flash on a 256 px canvas, our own 112 px picture
as the reference (new detail, not doubled pixels), so each outfit is 7x7 (224 px, Malgrath's size and the most a dat holds:
its exact size is one byte); the seraph's four views together are 234 px tall, so it alone is fitted at scale 0.95 by the block
filter (SCALED). The seraph's sword (owner
"só corrije agora a espada do seraphim"): one long blade, the hilt gripped in the right hand, the crossguard above the fist, the
point down, the same in all four views. Motion: animate_character mode v3 from those pictures (custom start frame), the halo, the
wings, the sword and the horns named in every frame: walk 8 and idle 4 a direction. The committed pictures are those results with
hard alpha and specks dropped; the standing picture of a direction is its idle frame 0. Fixes by code at import, none in the build
(lean 0.00): the seraph's drawn halo wandered between frames, so it is cleared and one gold ring is drawn above the head by code (an
effect layer, CLAUDE.md), bobbing with the head; the Lord of the Pit's motion added fire, smoke and pale patches round the body, so a
pixel far from the colours of its standing picture or outside its grown outline is dropped. The O728 lean band is measured on the
pictures halved (DRAWN_AT): the Lord of the Pit keeps the shear back of its first drawing (k -0.3), inside the band; the seraph's
long sword moves the south measure out of it (AS_DRAWN, as the warlord of O847).

The Fallen Seraph (Serafim Caido): a giant angel in near-black plate, dark feather wings with gold bones, a broad gold sword point
down, a gold halo, one gold accent. The Lord of the Pit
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
SCALED = {'seraph': 'its four views together are 234 px tall (the west wing tips over the head, the south sword point under the feet): '
                    'the block filter brings it to 224 px'}
SCALE_RULE = 'a redraw is drawn at game size'
TILES_OF = {k: (BOSS_TILES if k in BOSSES else 3) for k, _m in MONSTERS}
# keys whose lean measure misses the O728 band as drawn at the oblique view: the seraph's long sword held point down moves the south measure
# (as the warlord of O847)
AS_DRAWN = {'seraph': 'the long sword held point down moves the south measure'}
ROWS = tuple((None, k, 'redraw') for k, _m in MONSTERS)
KEYS = tuple(k for k, _m in MONSTERS)
HEADER = D.HEADER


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
    if r['key'] in BOSSES:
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
    out += [_here(x) for x in D.redraw_problems(t, ROOT if root is None else root)]
    return out


def words_problems(path=None, keys=KEYS):
    """art_import/realm_bosses_words.csv: one row per key of MONSTERS in order, its monster, a PixelLab id and the description as it
    was sent (gen_drive_monsters.words_problems without the "dark fantasy" ending of O618: these follow CLAUDE.md "Monster art")"""
    path = WORDS if path is None else path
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
    if cmd == 'check':
        p = problems() + words_problems() + monster_problems() + write_map(check=True)
        if not p:
            p += built_problems()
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
        ms = measured()
        rs = [r for r, _p in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(pack_sums(ms)))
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
        p = live(*a)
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
