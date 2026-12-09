#!/usr/bin/env python3
"""Two hunt monsters redrawn from our own monster art, outfits 3764-3765 of pair 118 (O948; client/MANIFEST.md "Pair 118"): owner
2026-12-09 "Coloca o Crimson Lich e o Stormguard no jogo".

    python3 -I gen_banana_monsters.py check                      # the table, the sums, the words, the pictures, the monsters and the map
    python3 -I gen_banana_monsters.py looks [--check]            # server/data/monster/monster_banana_looks.csv from the files and the table
    python3 -I gen_banana_monsters.py table [--write]            # measure the rows from the committed pictures, print (or write) table and sums
    python3 -I gen_banana_monsters.py build DAT SPR OUT_DIR      # pair 117 in (3,763 outfits, the O947 fixed outfits), 2 outfits more out
    python3 -I gen_banana_monsters.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 118)
    python3 -I gen_banana_monsters.py quality DAT SPR            # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_banana_monsters.py preview OUT.mp4 --dat D --spr S   # the looks in game at true size (never committed)

Art. Each monster was redrawn by an image model (Google's Gemini image model, "Nano Banana") from one of OUR committed monsters of O847
(art_import/oblique_monsters: the Ice Lich for the Crimson Lich, the Plague Warbringer for the Stormguard) and a prompt in our words
(art_import/banana_monsters_words.csv: key, monster, source key, the prompt as it was sent): the same skeleton, canvas (160 x 160) and
foot line as the source frames, so the figures keep the source's angle (lean 0.00, never sheared here). No third-party art went in or
came out. The model's sheets were cut by script into the frames (pixel grain cleaned, its 4 px blocks resolved to one px), then the
art pass by code: alpha cut at 128 (0 or 255 only), the Crimson Lich's robe (hue 300-4, saturation over 0.4) taken to ROBE_V of its
value and a step toward oxblood (the dark low-key body of CLAUDE.md "Monster art"; its gold accent and bone face kept), loose specks
dropped (fix_monster_craft.despeck), enclosed pinholes of up to 4 px filled, a lone pixel merged into its nearest 4-neighbour shade
within 20 luma (craft_check `lone`). sprite_quality.py fails both on the reference bar as it fails their sources (old art does not
reach it); craft_check.py outfit_3 passes both (south lean off its band as the sources', the O728 band held in east). The standing picture of a direction is its idle frame 0; idle 4 phases of 300 ms, walk 8 of 100 ms.
The Crimson Lich holds its staff in every frame, the Stormguard holds no weapon (its claws are the accent).

Size and rules are gen_oblique_monsters.py's (3x3 hunt monsters, the O585 / O640 standing point, the O728 lean band in south or east:
the Crimson Lich 9.7 east as the O947 Ice Lich, the Stormguard 22.1 east), the append of gen_wst_outfits.build. The outfits go after
the 3,763 outfits of pair 117 (O909 ends at 3763; O910-O947 added none): the row at line n (0-based) is outfit 3764 + n. `build` takes
pair 117 only: 3,763 outfits whose O947 outfits are the fixed form (fix_monster_craft.live with PAIR_ASSETS 117 finds no problem; the
pair 117 dat md5 is not known before the owner builds it).

Monsters. MONSTERS gives each key its monster file of ours (data/monster/monsters/chaos, tune_monsters.py BANANA_BAND: the Crimson Lich at
1050, the Stormguard at 1240) with a stand-in look of pair 117; they spawn nowhere until the install step `bananamonsters`
(server/tools/install_banana_monsters.py) runs at chaosClientPair >= 118 (client_pair.PAIR_BANANA_MONSTERS): it moves them to their
outfits and gives them the packs of server/data/monster/banana_hunt_swaps.csv. Needs numpy and Pillow (the fx venv) for everything but
`check` without pictures; `preview` needs ffmpeg.
"""
import contextlib
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_drive_monsters as D  # noqa: E402
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'banana_monsters.csv')
SUMS = os.path.join(ART, 'banana_monsters.sums')
ROOT = os.path.join(ART, 'banana_monsters')
WORDS = os.path.join(ART, 'banana_monsters_words.csv')
SOURCES = os.path.join(ART, 'oblique_monsters')
REPO = W.REPO
MONSTER_DIR = os.path.join(REPO, 'server', 'data', 'monster', 'monsters', 'chaos')
SWAPS = os.path.join(REPO, 'server', 'data', 'monster', 'banana_hunt_swaps.csv')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_banana_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 118                          # client_pair.PAIR_BANANA_MONSTERS
PAIR_BEFORE = 117                   # client_pair.PAIR_MONSTER_CRAFT: the input pair
OUTFITS_BEFORE = 3763               # pair 117: pair 109's 3,763 (O909 3762-3763); pairs 110-117 added no outfit (O947 rewrote in place)
FIRST_NEW = OUTFITS_BEFORE + 1
TILES = 3
ROBE_V = 0.62                       # the art pass: the Crimson Lich's robe value share
WORDS_HEADER = ['key', 'monster', 'source', 'prompt']
# key, monster, level (tune_monsters.py BANANA_BAND), file of ours, the O847 key it was redrawn from; in outfit order
MONSTERS = (
    ('crimsonlich', 'Crimson Lich', 1050, 'crimson_lich.xml', 'icelich'),
    ('stormguard', 'Stormguard', 1240, 'stormguard.xml', 'plaguebringer'),
)
ROWS = tuple((None, k, 'redraw') for k, *_r in MONSTERS)
KEYS = tuple(k for k, *_r in MONSTERS)
HEADER = D.HEADER


def rows(path=TABLE):
    return D.rows(path)


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_banana_monsters.py').replace('drive_monsters.sums', 'banana_monsters.sums')
            .replace('drive_redraw_words', 'banana_monsters_words').replace('O729_KEYS', 'MONSTERS')
            .replace('drive_redraw', 'banana_monsters').replace('O726', 'O948'))


@contextlib.contextmanager
def tiles(n=TILES):
    """gen_drive_monsters' outfit size set to n x n while the block runs (fit, scale and the size rule read D.TILES)"""
    old = D.TILES
    D.TILES = n
    try:
        yield
    finally:
        D.TILES = old


def problems(table=None, sums=None, root=None):
    """the table: the rows of ROWS in order from outfit 3764, every rule of gen_drive_monsters.problems (3x3), the pictures
    (redraw_problems), the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    with tiles():
        out = [_here(y) for y in D.problems(t, s, FIRST_NEW, ROWS)]
    out += [_here(x) for x in D.redraw_problems(t, ROOT if root is None else root)]
    return out


def words_problems(path=None, sources=None):
    """art_import/banana_monsters_words.csv: one row per key of MONSTERS in order, its monster, the O847 key it was redrawn from (a folder
    of art_import/oblique_monsters) and the prompt as it was sent (our words: no other game, check_names.py)"""
    path = WORDS if path is None else path
    sources = SOURCES if sources is None else sources
    if not os.path.exists(path):
        return ['art_import/banana_monsters_words.csv is missing']
    with open(path, newline='', encoding='utf-8') as f:
        rd = csv.DictReader(f)
        head, ws = rd.fieldnames, list(rd)
    out = []
    if head != WORDS_HEADER:
        out.append('art_import/banana_monsters_words.csv: the header is %s, wanted %s' % (head, WORDS_HEADER))
        return out
    if [w['key'] for w in ws] != list(KEYS):
        out.append('art_import/banana_monsters_words.csv: the keys are not MONSTERS, in their order')
    by = {k: (m, s) for k, m, _l, _f, s in MONSTERS}
    for w in ws:
        m, s = by.get(w['key'], (None, None))
        if w['monster'] != m or w['source'] != s:
            out.append('%s: words for %s from %s, MONSTERS gives %s from %s' % (w['key'], w['monster'], w['source'], m, s))
        if not os.path.isfile(os.path.join(sources, w['source'] or '-', 'south.png')):
            out.append('%s: source %s is no folder of art_import/oblique_monsters' % (w['key'], w['source']))
        if len((w['prompt'] or '').split()) < 8:
            out.append('%s: the prompt is missing or too short' % w['key'])
    return out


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
    """[(monster, the stand-in look of its file, the outfit of pair 118)]"""
    t = rows() if table is None else table
    by = {r['key']: int(r['new']) for r in t}
    return [(m, file_look(f, folder), by.get(k)) for k, m, _l, f, _s in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_banana_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_banana_looks.csv is not up to date (run gen_banana_monsters.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(table=None, folder=MONSTER_DIR, swaps=SWAPS):
    """every key's monster file of ours: the name of MONSTERS, a stand-in look of pair 117 (not the new one: the file spawns nowhere
    before pair 118), a <level> of the level +-20 (the late set's rule), no boss; every monster spawns in banana_hunt_swaps.csv"""
    t = rows() if table is None else table
    by = {r['key']: r['new'] for r in t}
    out = []
    for k, m, lv, f, _s in MONSTERS:
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            out.append('%s: no monster file %s' % (m, f))
            continue
        text = open(p, encoding='utf-8').read()
        n, lk, le = NAME.search(text), LOOK.search(text), LEVEL.search(text)
        if not n or n.group(1) != m:
            out.append('%s: %s names %s' % (m, f, n.group(1) if n else None))
        if not lk or int(lk.group(1)) > OUTFITS_BEFORE or lk.group(1) == by.get(k):
            out.append('%s: look %s, the file keeps a stand-in look of pair 117 (1-%d); outfit %s comes with `bananamonsters`'
                       % (m, lk.group(1) if lk else None, OUTFITS_BEFORE, by.get(k)))
        if not le or (int(le.group(1)), int(le.group(2))) != (lv - 20, lv + 20):
            out.append('%s: <level> %s, the rule is %d-%d' % (m, le.groups() if le else None, lv - 20, lv + 20))
        if re.search(r'<flag\s+(?:boss|rewardboss)="1"', text):
            out.append('%s: a hunt monster, no boss' % m)
    if os.path.exists(swaps):
        with open(swaps, newline='', encoding='utf-8') as fh:
            got = {r['new'] for r in csv.DictReader(fh)}
        for _k, m, _l, _f, _s in MONSTERS:
            if m not in got:
                out.append('%s spawns in no hunt of banana_hunt_swaps.csv' % m)
    else:
        out.append('server/data/monster/banana_hunt_swaps.csv is missing')
    return out


def built_problems(table=None, sums=None, root=None):
    """the rows built from the committed pictures: every frame rule, the row as the table has it, the outfit as the sums have it"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = []
    for r in t:
        with tiles():
            out += [_here(x) for x in D.redraw_built_problems([r], s, ROOT if root is None else root)]
    return out


def measured(root=None, want=ROWS, first=FIRST_NEW):
    """[(row, placed)] of the rows of `want`"""
    out = []
    for i, w in enumerate(want):
        with tiles():
            out += D.measured([], (w,), first + i, ROOT if root is None else root)
    return out


def table_text(rs):
    return D.table_text(rs)


def sums_text(sums):
    return D.sums_text(sums).replace('gen_drive_monsters.py', 'gen_banana_monsters.py').replace('(O726)', '(O948)')


def input_problems(dat, spr, first=FIRST_NEW, craft=True):
    """the input pair is pair 117: `first` - 1 outfits, and (craft) the O947 outfits in their fixed form"""
    from datspr import Dat
    n = len(Dat(dat).outfits)
    if n != first - 1:
        return ['the input pair has %d outfits, this step needs %d (pair %d)' % (n, first - 1, PAIR_BEFORE)]
    if craft:
        import fix_monster_craft as MC
        p = MC.live(dat, spr, log=lambda *_: None, assets=PAIR_BEFORE)
        if p:
            return ['the input pair is not pair %d (fix_monster_craft.py live: %s)' % (PAIR_BEFORE, p[0])]
    return []


def build(dat, spr, out_dir, root=None, want=ROWS, first=FIRST_NEW, craft=True, log=print):
    """pair 117 in (input_problems; craft False skips the O947 check, the test's synthetic pair) -> pair 118 in OUT_DIR: one outfit per
    row. Returns the new ids."""
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    bad = input_problems(dat, spr, first, craft)
    if bad:
        raise SystemExit('refused: ' + bad[0])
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
        if a < PAIR and n <= first - 1:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the Crimson Lich and the Stormguard come with pair %d)'
                % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the banana monsters end at %s' % (n, t[-1]['new'])]
    s = read_sums() if sums is None else sums
    out = []
    for i, r in enumerate(t):
        with tiles():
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
        print('banana_monsters: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_banana_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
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
        D.preview(a[0], dat, spr, table=rows(), with_look=None)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
