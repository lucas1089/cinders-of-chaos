#!/usr/bin/env python3
"""Eleven monster outfits drawn at the game's angle, 3748-3758 of pair 96 (O847; client/MANIFEST.md "Oblique monsters (O847)"): owner
2026-12-04 "coloque os novos monstros no jogo", the looks of the monster art rules of CLAUDE.md (owner 2026-12-03).

    python3 -I gen_oblique_monsters.py check                      # the table, the sums, the words, the pictures, the monsters and the map
    python3 -I gen_oblique_monsters.py looks [--check]            # server/data/monster/monster_oblique_looks.csv from the files and the table
    python3 -I gen_oblique_monsters.py table [--write]            # measure the rows from the committed pictures, print (or write) table and sums
    python3 -I gen_oblique_monsters.py build DAT SPR OUT_DIR      # pair 95 in (3,747 outfits, its dat md5), 11 outfits more out (OUT_DIR new)
    python3 -I gen_oblique_monsters.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 96)
    python3 -I gen_oblique_monsters.py quality DAT SPR            # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_oblique_monsters.py preview OUT.mp4 --dat D --spr S   # the looks in game at true size (never committed)

Art. Words only: each monster is drawn by PixelLab from a description of ours, never from a picture (art_import/oblique_monsters_words.csv:
key, monster, PixelLab character id, the description). Recipe of CLAUDE.md "Monster art": create_character mode standard, view oblique, 4
directions (size 80 to 88 for a hunt monster, 112 for a boss), so the figures stand at the game's angle as drawn and the build never shears
(lean 0.00). The base first: the four standing pictures show the weapon in the hand and the wings alike; the Ice Lich's north staff was
moved onto the hand by code and given to PixelLab as the start frame. Motion: animate_character mode v3 with the held part named in every
frame (a template above about 92 px redraws a weapon or wings batch by batch): walk 8 and idle 4 a direction. Two looks were made in
scratch by code after the drawing: the Ghoul Shaman (shrunk to 0.78 by blocks and its blue taken toward grey teal, the height of the
owner's 3747) and the Ironbound Troll (its skin turned dark moss green, accent, mane and iron kept). The Plague Abomination walk lost the
stray bits PixelLab put round the head (8-connected parts in the top 40 % outside the first frame's outline). The committed pictures are
those results with hard alpha; the standing picture of a direction is its idle frame 0.

Size. A hunt monster is 3x3, a boss 4x4 (CLAUDE.md): TILES_OF gives each key its size, BOSSES the 4x4 ones. Everything else is
gen_drive_monsters.py's (the redraw rows of O726 / O729): the O585 / O640 standing point, hard alpha, idle 4 phases of 300 ms, walk 8 of
100 ms, the lean rule of O728 (9-26 px in south or east), the append of gen_wst_outfits.build (old things byte identical, every slot read
back). The outfits go after the 3,747 outfits of pair 95 (O841 ends at 3747; O846 changed items only): the row at line n (0-based) is
outfit 3748 + n. `build` takes pair 95 only (its outfit count and the dat md5 of client_pair.PAIR_ASSETS_DAT_MD5 at 95).

Monsters. MONSTERS gives each key the monster that wears it: six hunt monsters of the bounty pool that shared a look with others (Fury,
Elite Ice Witch, Greater Death Minion, Cobra Assassin, Lizard Magistrate on stock looks, the Ironbound Troll on a recolour), the Ice Lich
and the Plague Warbringer, the Ghoul Shaman (the owner's 3747 stays in the pair), and two world bosses (Kaelgor the Infernal Warlord,
Nyxareth the Void Archon). The monster files keep their committed looks; the install step `obliquemonsters`
(server/tools/install_monster_oblique_looks.py) moves them behind chaosClientPair >= 96 (client_pair.PAIR_OBLIQUE_MONSTERS). Needs numpy
and Pillow (the fx venv) for everything but `check` without pictures; `preview` needs ffmpeg.
"""
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_drive_monsters as D  # noqa: E402
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'oblique_monsters.csv')
SUMS = os.path.join(ART, 'oblique_monsters.sums')
ROOT = os.path.join(ART, 'oblique_monsters')
WORDS = os.path.join(ART, 'oblique_monsters_words.csv')
REPO = W.REPO
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_oblique_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 96                           # client_pair.PAIR_OBLIQUE_MONSTERS
OUTFITS_BEFORE = 3747               # pair 95: pair 94's 3,747 (O841 the Ghoul Shaman 3747); O846 animated items in place
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR95_DAT_MD5 = '970cf16805fb93251831a763cc1369c8'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 95
# key -> monster; in outfit order (hunt monsters first, then the world bosses)
MONSTERS = (
    ('fury', 'Fury'),
    ('icewitch', 'Elite Ice Witch'),
    ('deathminion', 'Greater Death Minion'),
    ('cobra', 'Cobra Assassin'),
    ('lizard', 'Lizard Magistrate'),
    ('troll', 'Ironbound Troll'),
    ('shaman', 'Ghoul Shaman'),
    ('icelich', 'Ice Lich'),
    ('plaguebringer', 'Plague Warbringer'),
    ('warlord', 'Kaelgor the Infernal Warlord'),
    ('voidwitch', 'Nyxareth the Void Archon'),
)
# hunt monsters the committed pool does not list yet: an earlier pair's install step gives them their packs and pool row
POOLED_BY_STEP = {'Ghoul Shaman': 'step ownermonsters of pair 94 (O841, owner_hunt_swaps.csv)'}
BOSSES = ('warlord', 'voidwitch')   # 4x4 (CLAUDE.md: a boss); every other key 3x3
TILES_OF = {k: (4 if k in BOSSES else 3) for k, _m in MONSTERS}
# keys drawn at the oblique view whose lean measure misses the O728 band (the measure reads the whole figure: a staff or an orb held out
# to one side, or wings spread on both, move it), judged right as drawn in the previews of 2026-12-03 ("eles estão no angulo certo?",
# then "não se esqueça do angulo" and the redraws seen); the band is not asked of them
# (O947: the Lizard Magistrate and the Ice Lich stood up by fix_monster_craft.py, inside the band since pair 117)
AS_DRAWN = {
    'warlord': 'wings spread to both sides: 7.2 south, -1.1 east',
    'voidwitch': 'the robe and the wand arm spread wide: within the band east (21.7), 43.6 south',
}
ROWS = tuple((None, k, 'redraw') for k, _m in MONSTERS)
KEYS = tuple(k for k, _m in MONSTERS)
HEADER = D.HEADER


def rows(path=TABLE):
    return D.rows(path)


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_oblique_monsters.py').replace('drive_monsters.sums', 'oblique_monsters.sums')
            .replace('drive_redraw_words', 'oblique_monsters_words').replace('O729_KEYS', 'MONSTERS')
            .replace('drive_redraw', 'oblique_monsters').replace('O726', 'O847'))


_DRIVE_LEAN = D.lean_problems


# the rows of AS_DRAWN as pair 116 holds them (by their src), held to the rule only from pair 117 on (fix_monster_craft.py, O947)
AS_DRAWN_PAIR116 = {'lizard': 'ea3e58c06f22', 'icelich': '083651011afc'}


def lean_problems(r, placed):
    """the O728 lean rule, but not for a key of AS_DRAWN (nor a row of AS_DRAWN_PAIR116 in its pair 116 form)"""
    if r['key'] in AS_DRAWN or AS_DRAWN_PAIR116.get(r['key']) == r.get('src'):
        return []
    return _DRIVE_LEAN(r, placed)


@contextlib.contextmanager
def tiles(n):
    """gen_drive_monsters' outfit size set to n x n and its lean rule swapped for this one (AS_DRAWN) while the block runs (fit,
    scale and the size rule read D.TILES)"""
    old = D.TILES
    D.TILES = n
    D.lean_problems = lean_problems
    try:
        yield
    finally:
        D.TILES = old
        D.lean_problems = _DRIVE_LEAN


SIZE_RULE = 'every outfit of O847 is'


def problems(table=None, sums=None, root=None):
    """the table: the rows of ROWS in order from outfit 3748, every rule of gen_drive_monsters.problems with each row's own size
    (TILES_OF), the pictures (redraw_problems), the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = [x for x in (_here(y) for y in D.problems(t, s, FIRST_NEW, ROWS)) if SIZE_RULE not in x]
    for r in t:
        n = TILES_OF.get(r['key'], 3)
        if D.P.tiles_of_text(r['tiles']) != n:
            out.append('%s: size %s, TILES_OF gives %dx%d' % (r['key'], r['tiles'], n, n))
    out += [_here(x) for x in D.redraw_problems(t, ROOT if root is None else root)]
    return out


def words_problems(path=None, keys=KEYS):
    """art_import/oblique_monsters_words.csv: one row per key of MONSTERS in order, its monster, a PixelLab id and the description as it
    was sent (gen_drive_monsters.words_problems without the "dark fantasy" ending of O618: these follow CLAUDE.md "Monster art")"""
    path = WORDS if path is None else path
    return [_here(x) for x in D.words_problems(path, keys, MONSTERS) if 'dark fantasy' not in x]


def map_rows(table=None, old=None):
    """[(monster, the look the repository gives it, the look of pair 96)]"""
    t = rows() if table is None else table
    have = D.G.old_looks() if old is None else old
    by = {r['key']: int(r['new']) for r in t}
    return [(m, have.get(m), by.get(k)) for k, m in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_oblique_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_oblique_looks.csv is not up to date (run gen_oblique_monsters.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(old=None, levels=None):
    """every monster of MONSTERS: known (a file of ours or a row of the committed bounty pool, whose look is one of pair 95), once; a 3x3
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
            out.append('%s: committed look %s, a look of pair 95 (1-%d)' % (m, have[m], OUTFITS_BEFORE))
        if k in BOSSES and m in lv:
            out.append('%s is a hunt monster of the bounty pool: a 4x4 look goes to a boss' % m)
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
    return D.sums_text(sums).replace('gen_drive_monsters.py', 'gen_oblique_monsters.py').replace('(O726)', '(O847)')


def _md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, root=None, want=ROWS, first=FIRST_NEW, dat_md5=PAIR95_DAT_MD5, log=print):
    """pair 95 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 96 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 95)' % (n, first - 1))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 95 is %s' % (_md5(dat), dat_md5))
    ms = measured(root, want, first)
    by = {r['new']: (r, placed) for r, placed in ms}
    return W.build(dat, spr, out_dir, None, table=[r for r, _p in ms], first=first, log=log,
                   specs_of=lambda r: D.groups_of(*by[r['new']]), flags_of=D.P.flags_of)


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
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the oblique monsters come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the oblique monsters end at %s' % (n, t[-1]['new'])]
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
        print('oblique_monsters: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_oblique_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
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
        import fix_monster_craft as MC     # O947: the pair 116 form of the fixed outfits while PAIR_ASSETS is under 117
        form = MC.live_form('oblique')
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
        D.preview(a[0], dat, spr, table=rows(), with_look=None)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
