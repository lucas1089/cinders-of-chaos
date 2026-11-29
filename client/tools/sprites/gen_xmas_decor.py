#!/usr/bin/env python3
"""The Christmas decor of a purchased 32 px decoration pack as client items of pair 93 (O792; client/MANIFEST.md "Christmas decor
(O792)", server/README.md "Christmas decor (O792)").

    python3 -I gen_xmas_decor.py check [--src DIR]           # CI, no pack: the table rules, the sums and the ids file; with --src
                                                             #   also every picture of the pack against the table and the sums
    python3 -I gen_xmas_decor.py table --src DIR [--write]   # the table art_import/xmas_decor.csv and xmas_decor.sums from the pack
    python3 -I gen_xmas_decor.py ids [--check]               # -> server/data/lib/chaos_xmas_decor_ids.lua (key -> server id, size)
    python3 -I gen_xmas_decor.py build DAT SPR OUT --src DIR # pair 92 (dat md5 ffd3c876...) -> OUT/Tibia.dat, Tibia.spr; any other refused
    python3 -I gen_xmas_decor.py live DAT SPR [--src DIR]    # a built pair holds every design at its id (with --src: pixel for pixel)

The pack is never in git and never sent anywhere: this script reads it from DIR (catalog.json and the PNG files it names) on the
machine that builds the pair. The repository keeps the table (one row per item: the design, its size, footprint, kind and flags,
src = the first 12 hex of the sha256 of its picture file, no pack name) and the sums (the sha256 of the pictures as imported).

What becomes an item: every piece of every design of the catalog (500 designs, 658 pieces: a design along a wall has an east-west
piece `_h` and a north-south piece `_v`, a few stand against a north wall `_s`). The canvas is kept as drawn (1 x 1 to 6 x 6 tiles);
the catalog puts the footprint at the bottom right of the canvas and so does the dat: the item stands on the footprint's south-east
tile and the picture reaches up and left. A lit design takes its four lit frames as a four phase item animation (6 frames a second,
167 ms, synchronised; the lamps of a design twinkle in their own order inside the frames) and a small light of the lamp colour; the
off state, the optional glow and the optional ground shadow are not imported (soft alpha; the pictures read whole without them).
The pictures already have binary alpha; the import cuts at 128 all the same (hard alpha) and clears the colour of every transparent
pixel. Held to style_check where it applies to bought art: whole cells, binary alpha, not upscaled, no lone pixel and no speck of one
or two pixels (palette, outline and light are the pack's own, as for the other purchased sets).

Kinds by the catalog's blocking:
  solid         notwalkable, notmoveable, blockpath; items.otb group 0, SOLID | BLOCK_PATHFIND (the south-east tile blocks)
  walk_behind   arches: top, notmoveable; items.otb ONTOP, top order 3 (drawn over a creature walking under it, blocks nothing)
  wall_overlay  hangable, notmoveable; items.otb HANGABLE: placed on the wall's own tile, drawn after the wall, blocks nothing
A lit design adds FLAG_ANIMATION and the light (level 2, the colour of its first lamp in the 216 colour cube) in the dat and the otb.

Ids: 658 items appended to pair 92 (44,605 items) at client ids 44606-45263, server id = client id + 4000 (48606-49263, the decor
flames rule). Server step: server/tools/install_xmas_decor.py (install_all step `xmasdecor`, behind client_pair.PAIR_XMAS = 93); the
seasonal city layer: data/scripts/chaos/xmas_decor*.lua. Needs numpy and Pillow (the fx venv of CI).
"""
import csv
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import style_check as sc  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'xmas_decor.csv')
SUMS = os.path.join(ART, 'xmas_decor.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_xmas_decor_ids.lua')

PAIR = 93
PAIR92_DAT_MD5 = 'ffd3c876ae417f2eb688804abe203bcc'
EXPECT_ITEMS = 44605         # the items of pair 92 (the cliff pieces of pair 83 end at 44605; pairs 84-92 added no item)
FIRST = 44606
SERVER_OFFSET = 4000
CELL = 32
MS = 167                     # 6 frames a second (the catalog's fps)
LIGHT_LEVEL = 2
EXPECT_ROWS = 658

SOLID, PATH, ONTOP, HANG, ANIM = 1, 4, 1 << 13, 1 << 16, 1 << 24
KINDS = {   # catalog blocking -> (our kind, dat flags, otb group, otb flags, top order)
    'solid': ('xmas_solid', 'notwalkable notmoveable blockpath', 0, SOLID | PATH, 0),
    'walk_behind': ('xmas_arch', 'top notmoveable', 0, ONTOP, 3),
    'wall_overlay': ('xmas_wall', 'hangable notmoveable', 0, HANG, 0),
}
FIELDS = ['key', 'design', 'family', 'orientation', 'client_id', 'server_id', 'name', 'w', 'h', 'fw', 'fh', 'phases', 'ms',
          'blocking', 'kind', 'flags', 'otb_group', 'otb_flags', 'top_order', 'light_level', 'light_color', 'src']
FAMILY_WORDS = {'A': 'gifts', 'B': 'trees', 'C': 'garlands', 'D': 'lights', 'E': 'wreaths', 'F': 'indoor', 'G': 'snow',
                'H': 'market'}


class PackError(Exception):
    pass


# ------------------------------------------------------------------------------------------------------------- the pack
def load_catalog(src):
    path = os.path.join(src, 'catalog.json')
    if not os.path.isfile(path):
        raise PackError('no catalog.json in %s' % src)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def piece_files(p):
    """the picture files of a piece in phase order: the four lit frames, or the one still picture"""
    return list(p['frames']) if p.get('frames') else [p['file']]


def key_of(p):
    f = os.path.basename(piece_files(p)[0])[:-4]
    return f[:-3] if f.endswith('_f0') else f


def file_src(src, rel):
    with open(os.path.join(src, rel), 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def light_colour(hexrgb):
    """the 216 colour cube index the client's light takes"""
    h = hexrgb.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return int(round(r / 51.0)) * 36 + int(round(g / 51.0)) * 6 + int(round(b / 51.0))


# names a stock item already has: the engine finds a loot item by its name, and a second item of that name breaks the loot of
# the monsters that drop it ("Non-unique loot item"; found by the O794 client check). install_xmas_decor.py refuses any other
STOCK_CLASH = {'angel figurine': 'christmas angel figurine', 'candy cane': 'christmas candy cane',
               'candy tree': 'christmas candy tree', 'snow globe': 'christmas snow globe', 'snowman': 'christmas snowman'}


def item_name(name):
    out = name.strip().lower()
    return STOCK_CLASH.get(out, out)


def rows_from_catalog(cat, src=None, first=FIRST):
    """the table rows of every piece of the catalog in catalog order (src: the pack folder, for the file digests)"""
    rows = []
    cid = first
    for d in sorted(cat['designs'], key=lambda d: int(d['index'])):
        kind, flags, group, otb, top = KINDS[d['blocking']]
        for p in d['pieces']:
            cw, ch = p['canvas']
            fw, fh = p['footprint']['tiles']
            lit = bool(p.get('frames'))
            lflags, ll, lc = flags, 0, 0
            if lit:
                otb_f = otb | ANIM
                pts = p.get('light_points') or []
                ll = LIGHT_LEVEL
                lc = light_colour(pts[0]['colour']) if pts else 215
                lflags = flags + ' light:%d:%d' % (ll, lc)
            else:
                otb_f = otb
            rows.append(dict(key=key_of(p), design=d['id'], family=FAMILY_WORDS.get(d['family'], d['family']),
                             orientation=p.get('orientation') or '', client_id=cid, server_id=cid + SERVER_OFFSET,
                             name=item_name(d['name']), w=cw // CELL, h=ch // CELL, fw=fw, fh=fh, phases=4 if lit else 1,
                             ms=MS if lit else 0, blocking=d['blocking'], kind=kind, flags=lflags, otb_group=group,
                             otb_flags=otb_f, top_order=top, light_level=ll, light_color=lc,
                             src=file_src(src, piece_files(p)[0]) if src else ''))
            cid += 1
    return rows


def pieces_by_key(cat):
    return {key_of(p): p for d in cat['designs'] for p in d['pieces']}


def prepare(a):
    """hard alpha (cut at 128), no colour under a transparent pixel"""
    a = np.array(a, dtype=np.uint8, copy=True)
    on = a[..., 3] >= 128
    a[..., 3] = np.where(on, 255, 0)
    a[~on] = 0
    return a


def frames_of(src, p):
    out = []
    for rel in piece_files(p):
        with Image.open(os.path.join(src, rel)) as im:
            out.append(prepare(np.asarray(im.convert('RGBA'))))
    return out


def digest(frames):
    a = np.ascontiguousarray(np.stack(frames))
    return hashlib.sha256(a.tobytes() + repr(a.shape).encode()).hexdigest()


def picture_problems(frames, row):
    """why the frames of a row break the import rules ([] = fine)"""
    out = []
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    if len(frames) != int(row['phases']):
        out.append('%d frames, want %s' % (len(frames), row['phases']))
    for k, a in enumerate(frames):
        if a.shape != (h, w, 4):
            out.append('frame %d is %s, want %dx%d' % (k, a.shape[:2], w, h))
            continue
        if not (a[..., 3] > 0).any():
            out.append('frame %d is empty' % k)
        if sc.upscaled(a):
            out.append('frame %d is upscaled' % k)
        ms = sc.measure(a)
        if ms['semi'] or ms['isolated'] or ms['specks']:
            out.append('frame %d: semi %d, lone pixels %d, specks %d' % (k, ms['semi'], ms['isolated'], ms['specks']))
    return out


# ------------------------------------------------------------------------------------------------------------- the table
def read_table(path=SPEC):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    out = []
    with open(path, encoding='utf-8') as f:
        for ln in f:
            h, k = ln.split()
            out.append((k, h))
    return out


def spec_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([r[k] for k in FIELDS])
    return out.getvalue()


def table_errors(rows, first=FIRST, expect=EXPECT_ROWS):
    errs = []
    if expect is not None and len(rows) != expect:
        errs.append('%d rows, want %d' % (len(rows), expect))
    if [int(r['client_id']) for r in rows] != list(range(first, first + len(rows))):
        errs.append('client ids are not %d.. in order' % first)
    if len({r['key'] for r in rows}) != len(rows):
        errs.append('a key repeats')
    for r in rows:
        k = r['key']
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['blocking'] not in KINDS:
            errs.append('%s: blocking %r' % (k, r['blocking']))
            continue
        kind, flags, group, otb, top = KINDS[r['blocking']]
        lit = int(r['phases']) == 4
        if int(r['phases']) not in (1, 4) or (int(r['ms']) == MS) != lit or (int(r['ms']) == 0) == lit:
            errs.append('%s: one phase, or four at %d ms' % (k, MS))
        want_flags = flags + (' light:%s:%s' % (r['light_level'], r['light_color']) if lit else '')
        want_otb = otb | (ANIM if lit else 0)
        if (r['kind'], r['flags'], int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])) != (kind, want_flags, group,
                                                                                                    want_otb, top):
            errs.append('%s: kind and flags of a %s piece' % (k, r['blocking']))
        if lit != (int(r['light_level']) == LIGHT_LEVEL) or (not lit and int(r['light_color'])) or not 0 <= int(r['light_color']) < 216:
            errs.append('%s: a light only on a lit design (level %d, a colour of the cube)' % (k, LIGHT_LEVEL))
        w, h, fw, fh = (int(r[x]) for x in ('w', 'h', 'fw', 'fh'))
        if not (1 <= w <= 6 and 1 <= h <= 6 and 1 <= fw <= min(w, 3) and 1 <= fh <= min(h, 3)):
            errs.append('%s: size %dx%d, footprint %dx%d' % (k, w, h, fw, fh))
        if r['orientation'] not in ('', 'h', 'v', 's'):
            errs.append('%s: orientation %r' % (k, r['orientation']))
        if (r['blocking'] == 'wall_overlay' and r['orientation'] not in ('h', 'v')) or \
                (r['orientation'] and not k.endswith('_' + r['orientation'])):
            errs.append('%s: a wall piece is _h or _v, an oriented piece ends in its side' % k)
        if not r['name'] or r['name'] != r['name'].lower() or '"' in r['name']:
            errs.append('%s: a lower case name' % k)
        if r['name'] in STOCK_CLASH:
            errs.append('%s: %r is the name of a stock item (STOCK_CLASH)' % (k, r['name']))
        if len(r['src']) != 12 or any(c not in '0123456789abcdef' for c in r['src']):
            errs.append('%s: src is 12 hex' % k)
    return errs


# ------------------------------------------------------------------------------------------------------------- the ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_xmas_decor.py ids from client/tools/sprites/art_import/xmas_decor.csv. Do not edit.',
             '-- The Christmas decor items of client pair 93 (O792): key -> server id (client id + 4000), canvas w x h tiles, footprint',
             '-- fw x fh tiles (the item stands on its south-east tile), kind (solid / arch / wall), side (h: along an east-west wall',
             '-- or row, v: along a north-south one; s: against a north wall), lit (four phase twinkle). Read by data/scripts/chaos/xmas_decor_core.lua (the seasonal city',
             '-- layer) and server/tools/check_xmas_decor.py. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % int(rows[0]['server_id']), 'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    kinds = {'solid': 'solid', 'walk_behind': 'arch', 'wall_overlay': 'wall'}
    body = []
    for r in rows:
        parts = ['id = %d' % int(r['server_id']), 'w = %d' % int(r['w']), 'h = %d' % int(r['h']), 'fw = %d' % int(r['fw']),
                 'fh = %d' % int(r['fh']), 'kind = "%s"' % kinds[r['blocking']]]
        if r['orientation']:
            parts.append('side = "%s"' % r['orientation'])
        if int(r['phases']) > 1:
            parts.append('lit = true')
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


# ------------------------------------------------------------------------------------------------------------- commands
def check(src=None, quiet=False, spec=SPEC, sums=SUMS, ids=IDS_LUA, first=FIRST, expect=EXPECT_ROWS):
    say = (lambda *a: None) if quiet else print
    errs = []
    rows = read_table(spec) if os.path.exists(spec) else []
    errs += table_errors(rows, first, expect)
    have = read_sums(sums) if os.path.exists(sums) else []
    if [k for k, _h in have] != [r['key'] for r in rows]:
        errs.append('xmas_decor.sums names the keys of the table in its order')
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            errs.append('%s is stale (run gen_xmas_decor.py ids)' % os.path.relpath(ids, ROOT))
    if src:
        try:
            cat = load_catalog(src)
        except PackError as e:
            errs.append(str(e))
            cat = None
        if cat:
            want = rows_from_catalog(cat, src, first)
            if [[str(r[k]) for k in FIELDS] for r in want] != [[r[k] for k in FIELDS] for r in rows]:
                errs.append('the table is not the table of the pack (run gen_xmas_decor.py table --src DIR --write)')
            byk = pieces_by_key(cat)
            hs = dict(have)
            for r in rows:
                p = byk.get(r['key'])
                if p is None:
                    errs.append('%s: not in the pack' % r['key'])
                    continue
                fr = frames_of(src, p)
                errs += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
                if hs.get(r['key']) != digest(fr):
                    errs.append('%s: the pictures differ from the sums' % r['key'])
    for e in errs:
        print('FAIL', e)
    say('xmas decor: %d items%s, %s' % (len(rows), ' (pack read)' if src else '', 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(src, write, spec=SPEC, sums=SUMS, first=FIRST):
    cat = load_catalog(src)
    rows = rows_from_catalog(cat, src, first)
    byk = pieces_by_key(cat)
    bad = []
    lines = []
    for r in rows:
        fr = frames_of(src, byk[r['key']])
        bad += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
        lines.append('%s  %s\n' % (digest(fr), r['key']))
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if write:
        open(spec, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(sums, 'w', encoding='utf-8', newline='').write(''.join(lines))
        print('wrote %s and %s (%d items)' % (os.path.relpath(spec, ROOT), os.path.relpath(sums, ROOT), len(rows)))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


def cmd_ids(do_check, spec=SPEC, ids=IDS_LUA):
    text = ids_text(read_table(spec))
    if do_check:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != text:
            print('FAIL %s is stale (run gen_xmas_decor.py ids)' % os.path.relpath(ids, ROOT))
            return 1
        print('xmas decor ids: current')
        return 0
    open(ids, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(ids, ROOT))
    return 0


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        extra = 'family=xmas|design=%s' % r['design'] + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'xmas/%s' % r['key'], 0, 0, r['w'], r['h'], 1, r['phases'], r['flags'],
                    'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, src, want_md5=PAIR92_DAT_MD5, first=FIRST, expect=EXPECT_ITEMS, spec=SPEC, sums=SUMS, ids=IDS_LUA,
          expect_rows=EXPECT_ROWS):
    """pair 92 + every piece of the pack appended as new items (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 92 only (%s)' % (have, want_md5))
    if check(src, quiet=True, spec=spec, sums=sums, ids=ids, first=first, expect=expect_rows):
        sys.exit('refused: `check --src` fails (the table, the sums or the pack are not current)')
    rows = read_table(spec)
    cat = load_catalog(src)
    byk = pieces_by_key(cat)
    work = tempfile.mkdtemp(prefix='xmas_decor_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'xmas'))
        for r in rows:
            fr = frames_of(src, byk[r['key']])
            Image.fromarray(np.concatenate(fr, axis=1), 'RGBA').save(os.path.join(work, 'xmas', r['key'] + '.png'))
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
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), src, spec=spec, first=first, sums=sums)
    for b in bad:
        print('FAIL', b)
    print('xmas decor: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def pair_frames(s, g, w, h, ph):
    """the phases of a pair item put back together as w x h tile pictures (the inverse of import_art_things.tiles_of)"""
    import import_art_things as iat
    from datspr import sprite_index
    shp = iat.Shape(w, h, 1, 1, 1, ph)
    out = []
    for f in range(ph):
        img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
        for hh in range(h):
            for ww in range(w):
                sid = g['sprites'][sprite_index(shp, 0, 0, 0, 0, f, ww, hh)]
                if sid:
                    y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                    img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
        out.append(img)
    return out


def live(dat, spr, src=None, spec=SPEC, first=FIRST, sums=SUMS):
    """the pair holds every row at its id with its size, phases and flags, and its pictures are the ones of the sums file;
    with src also the pixels of every tile and phase against the pack; [] = fine"""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr, sprite_index
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    rows = read_table(spec)
    byk = pieces_by_key(load_catalog(src)) if src else {}
    want_sum = dict(read_sums(sums))
    bad = []
    for k, r in enumerate(rows):
        cid = first + k
        t = items.get(cid)
        if t is None or int(r['client_id']) != cid:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        w, h, ph = int(r['w']), int(r['h']), int(r['phases'])
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, w, h, 1, 1, 1, ph):
            bad.append('%s: item %d is not one %dx%d picture of %d phase(s)' % (r['key'], cid, w, h, ph))
            continue
        want = iat.item_flags(dict(flags=r['flags']), None)
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        if digest(pair_frames(s, g, w, h, ph)) != want_sum.get(r['key']):
            bad.append('%s: item %d pictures differ from %s' % (r['key'], cid, os.path.basename(sums)))
        if not byk:
            continue
        fr = frames_of(src, byk[r['key']])
        shp = iat.Shape(w, h, 1, 1, 1, ph)
        for f, img in enumerate(fr):
            for (ww, hh), tile in iat.tiles_of(img, w, h).items():
                sid = g['sprites'][sprite_index(shp, 0, 0, 0, 0, f, ww, hh)]
                got = s.sprite(sid) if sid else np.zeros((32, 32, 4), np.uint8)
                if not bool((got == iat.decoded(tile)).all()):
                    bad.append('%s: item %d phase %d tile %d,%d differs from the pack' % (r['key'], cid, f, ww, hh))
                    break
    return bad


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    src = None
    if '--src' in a:
        i = a.index('--src')
        src = a[i + 1]
        del a[i:i + 2]
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    try:
        if cmd == 'check' and len(a) == 1:
            return check(src)
        if cmd == 'table' and src:
            return cmd_table(src, '--write' in a)
        if cmd == 'ids':
            return cmd_ids('--check' in a)
        if cmd == 'build' and len(a) == 4 and src:
            return build(a[1], a[2], a[3], src)
        if cmd == 'live' and len(a) == 3:
            bad = live(a[1], a[2], src)
            for b in bad:
                print('FAIL', b)
            print('xmas decor live: %d items%s, %s' % (len(read_table()), ' (pixels read)' if src else '',
                                                       'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
    except PackError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
