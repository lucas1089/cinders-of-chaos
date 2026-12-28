#!/usr/bin/env python3
"""The looks of the 29 jewelry loot bases (10 rings, 19 necklaces; server/data/lib/chaos_jewelry.lua `J.bases`) as the
32 px atlas art_import/jewelry.png (29 x 1 tiles, in `look` order) and the things file art_import/jewelry.csv
(client ids 38612..38640; client/MANIFEST.md "Jewelry looks (pair 35)").

python3 -I gen_jewelry_art.py build [--check] [--preview DIR]
python3 -I gen_jewelry_art.py pair DAT SPR OUT     # pair 125 with the looks of CODE redrawn in place (redraw_items.py)
python3 -I gen_jewelry_art.py live DAT SPR         # the pair draws the 29 looks (CODE: pending while PAIR_ASSETS < 126)

Nine looks (PIXELLAB, owner 2026-11-02) are PixelLab pictures committed as art_import/jewelry_pixellab/<server id>.png.
The other twenty (CODE) are drawn by jewelry_code_art.py (O1241, owner 2026-12-28 "arte do amuleto muito ruim"): the
cuts of a free icon set they wore since pair 35 did not show what the item's name says. Ids, flags and names stay.

`build` writes the atlas and the things file, no source sheet is needed. `build --check` (CI) compares both with the
committed files, and PICKS with chaos_jewelry.lua (server id, client id, order). `--preview DIR` writes the looks at 4x
on a light and a dark ground. Deterministic.

Flags: `copy:<stock client id>` (the base item's own look of pair 34: pickupable, moveable and the rest as before);
mode replace with the server id, so the importer's manifest maps the stock item to its new look. The server points
the items at the new looks with server/tools/patch_base_jewelry.py (install step `jewelry`)."""
import argparse, csv, io, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import jewelry_code_art

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ART = os.path.join(HERE, 'art_import')
ATLAS = os.path.join(ART, 'jewelry.png')
THINGS = os.path.join(ART, 'jewelry.csv')
LIB = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_jewelry.lua')
FIRST_CLIENT_ID = 38612   # after the last item of pair 34 (38611)

# server id, things name, stock client id (flags copied from it)
PICKS = (
    (2168, 'life ring', 3052),              # PIXELLAB: silver band, green heart
    (2166, 'power ring', 3050),             # CODE: gold, big ruby
    (2207, 'sword ring', 3091),             # PIXELLAB: steel band, sword crest
    (2208, 'axe ring', 3092),               # PIXELLAB: bronze band, axe crest
    (2209, 'club ring', 3093),              # PIXELLAB: dark iron band, garnet
    (2214, 'ring of healing', 3098),        # PIXELLAB: white gold band, pink gem
    (6300, 'death ring', 6299),             # CODE: iron, skull with green eyes
    (18408, 'prismatic ring', 16114),       # CODE: silver, stone of six colours
    (28691, 'ring of temptation', 26035),   # CODE: gold, red apple
    (26808, 'butterfly ring', 24152),       # CODE: gold, blue butterfly
    (2172, 'bronze amulet', 3056),          # CODE: bronze disc with a star
    (2200, 'protection amulet', 3084),      # CODE: blue shield, silver cross
    (2161, 'strange talisman', 3045),       # CODE: cord, bone triangle, violet eye
    (2170, 'silver amulet', 3054),          # CODE: crescent moon, blue gem
    (2201, 'dragon necklace', 3085),        # CODE: dragon's eye
    (2198, 'elven amulet', 3082),           # CODE: silver chain, leaf
    (2199, 'garlic necklace', 3083),        # CODE: cord, bulbs
    (7887, 'terra amulet', 814),            # PIXELLAB: bronze chain, emerald in leaves
    (7888, 'glacier amulet', 815),          # PIXELLAB: silver chain, ice crystal
    (7889, 'lightning pendant', 816),       # PIXELLAB: gold chain, lightning bolt
    (7890, 'magma amulet', 817),            # PIXELLAB: dark chain, magma drop
    (24851, 'onyx pendant', 22195),         # CODE: gold, black stone
    (15403, 'necklace of the deep', 13990), # CODE: blue chain, shell and pearl
    (18402, 'gill necklace', 16108),        # CODE: cord, fin
    (18407, 'prismatic necklace', 16113),   # CODE: silver chain, stone of six colours
    (27652, 'exotic amulet', 24996),        # CODE: gold chain, three feathers
    (26807, 'foxtail amulet', 24151),       # CODE: gold chain, fox tail
    (27251, 'rainbow necklace', 24595),     # CODE: beads of six colours
    (27215, 'cobra amulet', 24559),         # CODE: gold cobra, green belly
)
# Owner 2026-11-02 ("a arte do necklace nao tem nada a ver com um necklace"; "substitua esses"; "se baseie mais nos outros
# itens que ficaram"; "aprovo as joias"): the sheet's loose gems, round eye, chain links and bare bands read as no necklace
# or ring. These nine looks are PixelLab pictures (create_image_pro 32 x 32, our own prompts, the themed gear set rings and
# amulets as the style image), committed as art_import/jewelry_pixellab/<server id>.png and used as they are (only the
# colour under fully transparent pixels is cleared). Job id and the recut candidate: art_import/jewelry_sources.csv.
# The other twenty are CODE since pair 126 (O1241).
PIXELLAB_DIR = os.path.join(ART, 'jewelry_pixellab')
PIXELLAB = (2168, 2207, 2208, 2209, 2214, 7887, 7888, 7889, 7890)
CODE = tuple(jewelry_code_art.ART)   # drawn by code
HEADER = ['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode',
          'server_id', 'extra']


class ArtError(Exception):
    pass


def lib_bases(path=LIB):
    """[(server id, look, stock client id)] of chaos_jewelry.lua J.bases, rings then necklaces"""
    text = open(path, encoding='utf-8').read()
    block = text.partition('J.bases = {')[2].partition('\n}\n')[0]
    return [(int(a), int(b), int(c)) for a, b, c in
            re.findall(r'\{id = (\d+), level = \d+, name = "[^"]+", look = (\d+), stock = (\d+)\}', block)]


def things_text():
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(HEADER)
    for k, (sid, name, stock) in enumerate(PICKS):
        w.writerow(['jewelry_%d' % sid, 'item', 'look', name, 'jewelry', k * 32, 0, 1, 1, 1, 1, 'copy:%d' % stock,
                    'replace', sid, ''])
    return out.getvalue()


def pixellab_tile(sid):
    """the committed 32 px PixelLab look of a PIXELLAB pick"""
    a = np.array(Image.open(os.path.join(PIXELLAB_DIR, '%d.png' % sid)).convert('RGBA'))
    if a.shape != (32, 32, 4):
        raise ArtError('jewelry_pixellab/%d.png is %s, not 32 x 32' % (sid, a.shape[:2]))
    if set(np.unique(a[..., 3])) - {0, 255}:
        raise ArtError('jewelry_pixellab/%d.png has soft alpha' % sid)
    a = a.copy()
    a[a[..., 3] == 0] = 0
    return a


def atlas_picture():
    """the atlas (32 x 29*32 RGBA)"""
    return np.concatenate([pixellab_tile(p[0]) if p[0] in PIXELLAB else jewelry_code_art.tile(p[0]) for p in PICKS], axis=1)


def check_spec():
    """problems of PICKS against chaos_jewelry.lua"""
    out = []
    lib = lib_bases()
    if [s for s, _l, _k in lib] != [p[0] for p in PICKS]:
        out.append('PICKS and chaos_jewelry.lua J.bases name other server ids or another order')
    if [k for _s, _l, k in lib] != [p[2] for p in PICKS]:
        out.append('PICKS and chaos_jewelry.lua J.bases name other stock client ids')
    want = list(range(FIRST_CLIENT_ID, FIRST_CLIENT_ID + len(PICKS)))
    if [l for _s, l, _k in lib] != want:
        out.append('chaos_jewelry.lua looks are not %d..%d in order' % (want[0], want[-1]))
    if sorted(PIXELLAB + CODE) != sorted(p[0] for p in PICKS):
        out.append('PIXELLAB and CODE do not name every pick once')
    return out


def png_bytes(a):
    buf = io.BytesIO()
    Image.fromarray(a, 'RGBA').save(buf, format='PNG', optimize=False)
    return buf.getvalue()


def preview(atlas, outdir):
    os.makedirs(outdir, exist_ok=True)
    z, pad, n = 4, 8, atlas.shape[1] // 32
    cols = 10
    rows = (n + cols - 1) // cols
    W, H = pad + cols * (32 * z + pad), 2 * rows * (32 * z + pad) + pad
    im = Image.new('RGBA', (W, H), (214, 200, 170, 255))
    im.paste(Image.new('RGBA', (W, H // 2), (40, 36, 34, 255)), (0, H // 2))
    for k in range(n):
        tile = Image.fromarray(atlas[:, k * 32:(k + 1) * 32]).resize((32 * z, 32 * z), Image.NEAREST)
        for half in (0, 1):
            x = pad + (k % cols) * (32 * z + pad)
            y = half * (H // 2) + pad + (k // cols) * (32 * z + pad)
            im.alpha_composite(tile, (x, y))
    p = os.path.join(outdir, 'jewelry.png')
    im.convert('RGB').save(p)
    print('preview', p)


def client_id(sid):
    return FIRST_CLIENT_ID + [p[0] for p in PICKS].index(sid)


def redraw(dat, spr, out):
    """the pair with the CODE looks in place: ids, flags and every other thing stay (redraw_items.py proves it)"""
    import redraw_items
    with tempfile.TemporaryDirectory() as tmp:
        args = ['--dat', dat, '--spr', spr, '--out-dir', out]
        for sid in CODE:
            png = os.path.join(tmp, '%d.png' % sid)
            Image.fromarray(jewelry_code_art.tile(sid), 'RGBA').save(png)
            args += ['--item', '%d=%s' % (client_id(sid), png)]
        return redraw_items.main(args)


def live(dat, spr, assets=None):
    """problems of a pair: a look that is not the atlas cell. The CODE looks wait for client_pair.PAIR_JEWELRY"""
    from datspr import Dat, Spr
    import import_donor_things as idt
    import import_art_things as iat
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    assets = client_pair.PAIR_ASSETS if assets is None else assets
    pending = assets < client_pair.PAIR_JEWELRY
    items = {t.id: t for t in idt.parse_dat(Dat(dat).data, idt.OUR_KINDS)['item']}
    sprites, out = Spr(spr), []
    for sid, name, _stock in PICKS:
        if pending and sid in CODE:
            continue
        t = items.get(client_id(sid))
        ids = [i for g in t.groups for i in g['sprites']] if t else []
        want = pixellab_tile(sid) if sid in PIXELLAB else jewelry_code_art.tile(sid)
        have = sprites.sprite(ids[0]) if len(ids) == 1 else None
        if have is None or not np.array_equal(have, iat.decoded(want)):
            out.append('item %d (%s) is not the picture of the atlas' % (client_id(sid), name))
    if pending:
        print('live: %d looks pending, they join pair %d, PAIR_ASSETS is %d' % (len(CODE), client_pair.PAIR_JEWELRY, assets))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--check', action='store_true', help='compare with the committed files, write nothing')
    b.add_argument('--preview', default=None, help='a folder for jewelry.png at 4x')
    for name in ('pair', 'live'):
        c = sub.add_parser(name)
        c.add_argument('dat')
        c.add_argument('spr')
        if name == 'pair':
            c.add_argument('out')
    a = ap.parse_args(argv)
    if a.cmd == 'pair':
        return redraw(a.dat, a.spr, a.out)
    if a.cmd == 'live':
        bad = live(a.dat, a.spr)
        print('\n'.join(bad) or 'live: ok')
        return 1 if bad else 0
    bad = check_spec()
    for x in bad:
        print('spec:', x)
    if bad:
        return 1
    things = things_text()
    try:
        atlas = atlas_picture()
    except ArtError as e:
        print('error:', e)
        return 1
    if a.check:
        stale = []
        if not os.path.exists(THINGS) or open(THINGS, encoding='utf-8').read() != things:
            stale.append(THINGS)
        if not os.path.exists(ATLAS) or not np.array_equal(np.array(Image.open(ATLAS).convert('RGBA')), atlas):
            stale.append(ATLAS)
        for path in stale:
            print('stale:', os.path.relpath(path, HERE))
        print('run: python3 -I gen_jewelry_art.py build' if stale else 'jewelry looks up to date')
        return 1 if stale else 0
    with open(ATLAS, 'wb') as f:
        f.write(png_bytes(atlas))
    with open(THINGS, 'w', encoding='utf-8', newline='') as f:
        f.write(things)
    print('atlas', ATLAS, atlas.shape[1], 'x', atlas.shape[0])
    print('things', THINGS)
    if a.preview:
        preview(atlas, a.preview)
    return 0


if __name__ == '__main__':
    sys.exit(main())
