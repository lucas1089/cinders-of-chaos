#!/usr/bin/env python3
"""The seven act bosses of the campaign drawn at the game's angle, outfits 3766-3772 of pair 120 (O966; client/MANIFEST.md "Pair 120").

    python3 -I gen_campaign_bosses.py check                      # the table, the sums, the words, the pictures, the bosses and the map
    python3 -I gen_campaign_bosses.py looks [--check]            # server/data/monster/monster_campaign_looks.csv from the files and the table
    python3 -I gen_campaign_bosses.py table [--write]            # measure the rows from the committed pictures, print (or write) table and sums
    python3 -I gen_campaign_bosses.py build DAT SPR OUT_DIR      # pair 119 in (3,765 outfits, its dat md5), 7 outfits more out (OUT_DIR new)
    python3 -I gen_campaign_bosses.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 120)
    python3 -I gen_campaign_bosses.py quality DAT SPR            # sprite_quality.py check --kind creature of every outfit
    python3 -I gen_campaign_bosses.py preview OUT.mp4 --dat D --spr S   # before (stand-in) and after, true size (never committed)

Art. Words only: each boss is drawn by PixelLab from a description of ours, never from a picture (art_import/campaign_bosses_words.csv:
key, monster, PixelLab character id, the description as it was sent). Recipe of CLAUDE.md "Monster art": create_character mode standard,
view oblique, 4 directions, size 112 (a boss is 4x4), so the figures stand at the game's angle as drawn. Several drawings a boss were
made and the one kept whose four standing pictures show the held part in every direction and lean near the O728 band. Motion:
animate_character mode v3 (a held weapon, a staff or wings: above about 92 px a template redraws them batch by batch), the gripping hand
named in the action, walk 8 a direction. The committed pictures are those results with hard alpha (alpha cut at 128); the standing
picture of a direction is its idle frame 0. IMPORT records what the import did on top, by code:
  shear   a row shear by k at import (oblique_lean.shear, feet line of idle frame 0) to bring south or east into 9-26 px: the Carnical
          -0.06 and Velkara -0.35 lean too far as drawn (the realm bosses' precedent: the Lord of the Pit at k -0.3), Grael +0.08 too
          little; the build itself never shears (table lean 0.00)
  idle    "code" where the v3 idle redrew the held part or the halo in another shape (Velkara's cross, Ithrael's halo, Malchior's spear,
          Caelith's flame ring, Grael's crest facing west): the standing picture with the upper body breathing down 0, 1, 2, 1 px
  clean   a direction whose frames carried a detached stray ring: every piece but the body dropped (Malchior walking north)

Bosses and acts (server/README.md "Act bosses of the campaign (O966)"): the Earth act, a ghoul of the well (yellow-green bile), the tithe
collector knight (gold) and the high priestess (violet); the burning Sky, the fallen seraph (pale blue-white fire) and the angel general
of the Scarlet Legion (scarlet); Hell, the demon smith lord (molten orange) and the faceless Flame Bearer (gold flame). Dark low-key
bodies, one accent hue each, on the edges.

Size and rules are gen_oblique_monsters.py's for its two 4x4 world bosses (the O585 / O640 standing point, hard alpha, idle 4 phases of
300 ms, walk 8 of 100 ms, the lean rule of O728 in south or east), the append of gen_wst_outfits.build (old things byte identical, every
slot read back). The outfits go after the 3,765 outfits of pair 119 (O948 ends at 3765; O954 slimmed the sprite records, no outfit):
the row at line n (0-based) is outfit 3766 + n. `build` takes pair 119 only (its outfit count and the dat md5 of
client_pair.PAIR_ASSETS_DAT_MD5 at 119).

Monsters. MONSTERS gives each key its boss file of ours (data/monster/monsters/chaos/campaign_bosses) with its stand-in look of pair 119
(campaign_bosses_config.lua `look`); the install step `campaignbossart` (server/tools/install_campaign_boss_art.py) moves them to the new
outfits at chaosClientPair >= 120 (client_pair.PAIR_CAMPAIGN_BOSSES). Needs numpy and Pillow (the fx venv) for everything but `check`
without pictures; `preview` needs ffmpeg.
"""
import contextlib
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
TABLE = os.path.join(ART, 'campaign_bosses.csv')
SUMS = os.path.join(ART, 'campaign_bosses.sums')
ROOT = os.path.join(ART, 'campaign_bosses')
WORDS = os.path.join(ART, 'campaign_bosses_words.csv')
REPO = W.REPO
BOSS_DIR = os.path.join(REPO, 'server', 'data', 'monster', 'monsters', 'chaos', 'campaign_bosses')
CONFIG = os.path.join(REPO, 'server', 'data', 'scripts', 'chaos', 'campaign_bosses_config.lua')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_campaign_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 120                          # client_pair.PAIR_CAMPAIGN_BOSSES
PAIR_BEFORE = 119                   # client_pair.PAIR_SLIM: the input pair
OUTFITS_BEFORE = 3765               # pair 119: pair 118's 3,765 (O948 3764-3765); O954 slimmed the records only
FIRST_NEW = OUTFITS_BEFORE + 1
PAIR119_DAT_MD5 = '2e68acf95b7b3810d7226dfad335b11e'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 119
TILES = 4                           # a boss is 4x4 (CLAUDE.md "Monster art")
WORDS_HEADER = ['key', 'monster', 'pixellab_id', 'description']
# key, boss (the campaign data's name), file under campaign_bosses, act (0 the prologue); in act order = outfit order
MONSTERS = (
    ('carnical', 'O Carniçal do Poço', 'o_carnical_do_poco.xml', 0),
    ('grael', 'Grael', 'grael.xml', 1),
    ('velkara', 'Velkara', 'velkara.xml', 2),
    ('ithrael', 'Ithrael', 'ithrael.xml', 3),
    ('malchior', 'Malchior', 'malchior.xml', 4),
    ('thraxas', 'Thraxas', 'thraxas.xml', 5),
    ('caelith', 'Caelith', 'caelith.xml', 6),
)
IMPORT = {
    'carnical': {'shear': -0.06},
    'grael': {'shear': 0.08, 'idle': ('west',)},
    'velkara': {'shear': -0.35, 'idle': ('north', 'east', 'south', 'west')},
    'ithrael': {'idle': ('north', 'east', 'south', 'west')},
    'malchior': {'idle': ('north', 'east', 'south', 'west'), 'clean': ('walk:north',)},
    'thraxas': {},
    'caelith': {'idle': ('north', 'east', 'south', 'west')},
}
LEAN = (9, 26)                      # the O728 band of south or east (oblique_lean.LEAN)
ROWS = tuple((None, k, 'redraw') for k, *_r in MONSTERS)
KEYS = tuple(k for k, *_r in MONSTERS)
HEADER = D.HEADER


def rows(path=TABLE):
    return D.rows(path)


def read_sums(path=SUMS):
    return W.read_sums(path)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_campaign_bosses.py').replace('drive_monsters.sums', 'campaign_bosses.sums')
            .replace('drive_redraw_words', 'campaign_bosses_words').replace('O729_KEYS', 'MONSTERS')
            .replace('drive_redraw', 'campaign_bosses').replace('O726', 'O966'))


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
    """the table: the rows of ROWS in order from outfit 3766, every rule of gen_drive_monsters.problems (4x4), the pictures
    (redraw_problems), the sums naming the same outfits"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    with tiles():
        out = [_here(y) for y in D.problems(t, s, FIRST_NEW, ROWS)]
    out += [_here(x) for x in D.redraw_problems(t, ROOT if root is None else root)]
    return out + lean_problems(root=root)


def lean_problems(keys=KEYS, root=None):
    """the O728 rule: the standing picture of south or east leans 9-26 px (oblique_lean.lean); needs numpy and Pillow, else nothing"""
    try:
        import numpy as np
        from PIL import Image
        import oblique_lean as L
    except ImportError:
        return []
    out = []
    for k in keys:
        ls = []
        for d in ('south', 'east'):
            p = os.path.join(ROOT if root is None else root, k, d + '.png')
            if not os.path.isfile(p):
                return []
            ls.append(L.lean(np.array(Image.open(p).convert('RGBA'))) or 0.0)
        if not any(LEAN[0] <= x <= LEAN[1] for x in ls):
            out.append('%s: the standing pictures lean %.1f (south) and %.1f (east), the O728 band is %d-%d px in one of them'
                       % (k, ls[0], ls[1], LEAN[0], LEAN[1]))
    return out


def words_problems(path=None):
    """art_import/campaign_bosses_words.csv: one row per key of MONSTERS in order, its boss, a PixelLab character id and the description
    as it was sent (our words: no other game, check_names.py)"""
    path = WORDS if path is None else path
    if not os.path.exists(path):
        return ['art_import/campaign_bosses_words.csv is missing']
    with open(path, newline='', encoding='utf-8') as f:
        rd = csv.DictReader(f)
        head, ws = rd.fieldnames, list(rd)
    if head != WORDS_HEADER:
        return ['art_import/campaign_bosses_words.csv: the header is %s, wanted %s' % (head, WORDS_HEADER)]
    out = []
    if [w['key'] for w in ws] != list(KEYS):
        out.append('art_import/campaign_bosses_words.csv: the keys are not MONSTERS, in their order')
    by = {k: m for k, m, _f, _a in MONSTERS}
    for w in ws:
        if by.get(w['key']) != w['monster']:
            out.append('%s: words for %s, MONSTERS gives %s' % (w['key'], w['monster'], by.get(w['key'])))
        if not re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', w['pixellab_id'] or ''):
            out.append('%s: pixellab_id %s is not a PixelLab character id' % (w['key'], w['pixellab_id']))
        if len((w['description'] or '').split()) < 12:
            out.append('%s: the description is missing or too short' % w['key'])
    return out


LOOK = re.compile(r'<look\s+type="(\d+)"')
NAME = re.compile(r'<monster\s+name="([^"]+)"')
CFG_LOOK = re.compile(r'name\s*=\s*"([^"]+)"[^\n]*?look\s*=\s*(\d+)')


def file_look(f, folder=BOSS_DIR):
    p = os.path.join(folder, f)
    if not os.path.isfile(p):
        return None
    m = LOOK.search(open(p, encoding='utf-8').read())
    return int(m.group(1)) if m else None


def config_looks(path=CONFIG):
    """{boss name: stand-in look} of campaign_bosses_config.lua"""
    return {m.group(1): int(m.group(2)) for m in CFG_LOOK.finditer(open(path, encoding='utf-8').read())}


def map_rows(table=None, folder=BOSS_DIR):
    """[(boss, the stand-in look of its file, the outfit of pair 120)]"""
    t = rows() if table is None else table
    by = {r['key']: int(r['new']) for r in t}
    return [(m, file_look(f, folder), by.get(k)) for k, m, f, _a in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def write_map(check=False, path=MAP):
    """write monster_campaign_looks.csv, or with check compare it; returns the problem lines"""
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_campaign_looks.csv is not up to date (run gen_campaign_bosses.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


def monster_problems(table=None, folder=BOSS_DIR, config=CONFIG):
    """every key's boss file: the name of MONSTERS, a boss flag, the stand-in look of campaign_bosses_config.lua, a look of pair 119
    (not the new one: the file draws the stand-in below pair 120)"""
    t = rows() if table is None else table
    by = {r['key']: r['new'] for r in t}
    cfg = config_looks(config)
    out = []
    for k, m, f, _a in MONSTERS:
        p = os.path.join(folder, f)
        if not os.path.isfile(p):
            out.append('%s: no boss file %s' % (m, f))
            continue
        text = open(p, encoding='utf-8').read()
        n, lk = NAME.search(text), LOOK.search(text)
        if not n or n.group(1) != m:
            out.append('%s: %s names %s' % (m, f, n.group(1) if n else None))
        if not lk or int(lk.group(1)) > OUTFITS_BEFORE or lk.group(1) == by.get(k):
            out.append('%s: look %s, the file keeps a stand-in look of pair 119 (1-%d); outfit %s comes with `campaignbossart`'
                       % (m, lk.group(1) if lk else None, OUTFITS_BEFORE, by.get(k)))
        elif cfg.get(m) != int(lk.group(1)):
            out.append('%s: look %s, campaign_bosses_config.lua gives %s' % (m, lk.group(1), cfg.get(m)))
        if not re.search(r'<flag\s+isboss="1"', text):
            out.append('%s: an act boss has the boss flag' % m)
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
    return D.sums_text(sums).replace('gen_drive_monsters.py', 'gen_campaign_bosses.py').replace('(O726)', '(O966)')


def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, root=None, want=ROWS, first=FIRST_NEW, dat_md5=PAIR119_DAT_MD5, log=print):
    """pair 119 in (its outfits end at first - 1, its dat md5 `dat_md5`; None skips the md5, the test's synthetic pair) -> pair 120 in
    OUT_DIR: one outfit per row. Returns the new ids."""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair %d)' % (n, first - 1, PAIR_BEFORE))
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair %d is %s' % (_md5(dat), PAIR_BEFORE, dat_md5))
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
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the act bosses come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the act bosses end at %s' % (n, t[-1]['new'])]
    s = read_sums() if sums is None else sums
    out = []
    for i, r in enumerate(t):
        with tiles():
            out += [_here(x) for x in D.live(dat, spr, table=[r], sums=s, first=first + i, log=lambda *_: None)]
    log('live: %d outfits %s to %s checked, %d problems' % (len(t), t[0]['new'], t[-1]['new'], len(out)))
    return out


def preview(out_mp4, dat_path, spr_path, table=None, log=print, scale_looks=(128, 136)):
    """OUT.mp4: every boss as the client draws it, true size, on a stone floor of the pair (item 431): its stand-in look (before) and its
    new outfit (after) side by side, one column pair a boss, one row a direction, idle 5 s then walking 5 s; then 4 s of a scene with the
    seven bosses in a row beside two player outfits (`scale_looks`) for scale. ffmpeg, nearest x2, crf 30."""
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    P = D.P
    t = rows() if table is None else table
    d, sp = Dat(dat_path), Spr(spr_path)
    font = ImageFont.load_default(size=11)
    ground = render_thing(d.items[431 - 100], sp).convert('RGB')
    olds = dict((m, lk) for m, lk, _n in map_rows(t))

    def frames_any(look):
        """(tiles, {(group, direction): [canvas]}, displacement) of any outfit of the pair: width x height tiles, layer 0, first addon
        and mount pattern, the dat displacement as a signed pair"""
        import numpy as np
        from import_outfits import parse_body
        t_ = d.outfit(look)
        gs = parse_body(d, t_)
        n = max(max(g.w, g.h) for g in gs)
        out = {}
        for g, key in zip(gs, ('idle', 'walk')):
            for dd in range(4):
                x = dd if g.px == 4 else 0
                lst = []
                for ph in range(g.phases):
                    a = np.zeros((32 * n, 32 * n, 4), np.uint8)
                    for hh in range(g.h):
                        for ww in range(g.w):
                            i = ((((ph * g.pz) * g.py) * g.px + x) * g.layers * g.h + hh) * g.w + ww
                            sid = g.sprites[i]
                            tl = sp.sprite(sid) if sid else None
                            if tl is not None:
                                a[(n - 1 - hh) * 32:(n - hh) * 32, (n - 1 - ww) * 32:(n - ww) * 32] = tl
                    lst.append(a)
                out[(key, dd)] = lst
        if ('walk', 0) not in out:
            for dd in range(4):
                out[('walk', dd)] = out[('idle', dd)]
        dx, dy = t_.flags.get('displacement', (0, 0))
        return n, out, (dx - 65536 if dx > 32767 else dx, dy - 65536 if dy > 32767 else dy)

    def ascii_(text):
        import unicodedata
        return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()

    data = []
    for r, (_k, m, _f, _a) in zip(t, MONSTERS):
        on, ofr, odisp = frames_any(olds[m])
        data.append((ascii_(m), olds[m], on, ofr, odisp, int(r['new']), 4, P.outfit_frames(d, sp, int(r['new']), 4)[0],
                     P.disp_of_text(r['disp'])))
    tmp = tempfile.mkdtemp(prefix='o966prev')
    fps, X0, LAB, cell = 20, 54, 26, 160
    W_, H_ = X0 + cell * 2 * len(data) + 64, LAB + cell * 4
    W_ += W_ % 2
    H_ += H_ % 2

    def pick(fr, kind, dd, ms, per):
        if fr is None:
            return None
        lst = fr.get((kind, dd)) or fr.get(('idle', dd)) or fr.get(('walk', dd))
        if not lst:
            return None
        return lst[(ms // per) % len(lst)]

    def put(im, a, tx, ty, n, disp):
        if a is None:
            return
        img = Image.fromarray(a, 'RGBA')
        im.paste(img, (tx - (n - 1) * 32 - disp[0], ty - (n - 1) * 32 - disp[1]), img)

    def tile_floor(im, y0):
        for y in range(y0, im.size[1] - 31, 32):
            for x in range(0, im.size[0] - 31, 32):
                im.paste(ground, (x, y))

    count = 0
    for tt in range(fps * 10):
        ms = tt * 1000 // fps
        kind = 'idle' if ms < 5000 else 'walk'
        im = Image.new('RGB', (W_, H_), (24, 24, 28))
        dr = ImageDraw.Draw(im)
        tile_floor(im, LAB)
        for c, (m, ol, on, ofr, odisp, nl, nn, nfr, disp) in enumerate(data):
            dr.text((X0 + 2 * c * cell + 2, 2), '%s' % m, font=font, fill=(235, 235, 235))
            dr.text((X0 + 2 * c * cell + 2, 13), 'before %d / after %d' % (ol, nl), font=font, fill=(200, 200, 200))
        for row, dd in enumerate((0, 1, D.SOUTH, 3)):
            dr.text((4, LAB + row * cell + cell // 2 - 6), D.DIRS[dd], font=font, fill=(200, 200, 210))
            for c, (m, ol, on, ofr, odisp, nl, nn, nfr, disp) in enumerate(data):
                ty = LAB + row * cell + cell - 40
                tx = X0 + 2 * c * cell + cell - 96
                put(im, pick(ofr, kind, dd, ms, 300 if kind == 'idle' else 100), tx, ty, on, odisp)
                put(im, pick(nfr, kind, dd, ms, 300 if kind == 'idle' else 100), tx + cell, ty, nn, disp)
        im.save(os.path.join(tmp, 'f%05d.png' % count))
        count += 1
    # the scene: the seven bosses on a pair floor beside two player outfits
    for tt in range(fps * 4):
        ms = tt * 1000 // fps
        im = Image.new('RGB', (W_, H_), (24, 24, 28))
        dr = ImageDraw.Draw(im)
        tile_floor(im, 0)
        x = 96
        for pl in scale_looks:
            pn, pfr, pdisp = frames_any(pl)
            put(im, pick(pfr, 'idle', D.SOUTH, ms, 300), x, 300, pn, pdisp)
            x += 64
        for (m, ol, on, ofr, odisp, nl, nn, nfr, disp) in data:
            x += 150
            put(im, pick(nfr, 'idle', D.SOUTH, ms, 300), x, 300, nn, disp)
            dr.text((x - 60, 320), m, font=font, fill=(240, 240, 240))
        im.save(os.path.join(tmp, 'f%05d.png' % count))
        count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-vf', 'scale=-2:720:flags=neighbor', '-c:v', 'libx264', '-crf', '30', '-an', '-pix_fmt', 'yuv420p', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    log('preview: %s, %d frames' % (out_mp4, count))
    return out_mp4


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems() + words_problems() + monster_problems() + write_map(check=True)
        if not p:
            p += built_problems()
        for line in p:
            print('PROBLEM', line)
        print('campaign_bosses: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = monster_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_campaign_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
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
        preview(a[0], dat, spr)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
