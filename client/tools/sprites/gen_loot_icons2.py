#!/usr/bin/env python3
"""The 32 x 32 icons of ten purchased item packs as new client items of pair 113: staffs, sigils, undead and demon loot, skulls
and bones, crafting materials, gems and ore, armour, potions and treasure (O914; client/MANIFEST.md "Pair 113", server/README.md
"Fire effects and item icons of pair 113 (O914)").

    python3 -I gen_loot_icons2.py table --src CAT=DIR ... [--write]   # the table art_import/loot_icons2.csv and
                                                  #   loot_icons2.sums from the packs (CAT one of CATEGORIES)
    python3 -I gen_loot_icons2.py check [--src CAT=DIR ...]            # CI, no pack: table rules, names, sums, ids file;
                                                  #   with --src also the table and every picture against the packs
    python3 -I gen_loot_icons2.py ids [--check]                       # -> server/data/lib/chaos_loot_icons2_ids.lua
    python3 -I gen_loot_icons2.py build DAT SPR OUT_DIR --src CAT=DIR ...  # a pair whose items end at 47422 (pair 112, or
                                                  #   pair 112 plus the O914 effects of gen_fire_fx.py) -> OUT_DIR
    python3 -I gen_loot_icons2.py live DAT SPR                         # the pair holds every row at its id, pixel for pixel;
                                                  #   pending while client_pair.PAIR_ASSETS < 113
    python3 -I gen_loot_icons2.py sheet OUT.png --dat D --spr S        # contact sheet of every item in an item slot on a pair
                                                  #   floor, 1x and 3x (never committed)

Owner 2026-12-07 (O914): ten purchased icon packs of one vendor (docs/CREDITS.md names them; this file does not). Licence:
commercial use and edits allowed; the source files may not be passed on or shipped so that a player can save the art, and no
AI use. So no picture of the packs is committed or sent to any service, and nothing of them feeds a style or rule learner. The
table names each source by `src`, the first 12 hex of the sha256 of its file (no file or pack name), and loot_icons2.sums holds
the digest of the picture as imported. Read by this local script only; nothing in the packs is run. The shipped client carries
this art in the encrypted pair (O827, O904).

What is taken (art_import/loot_icons2_names.csv names each icon in our words, English and pt-BR; `ref` says which one):
  staff     78: the 48 staffs and the 30 plain forms of those drawn with an element around them (ref N, Nn)
  sigil     48, undead 50 (with the two bonus icons), demon 50 (with the two bonus icons), bone 48, craft 48, gem 48 (ref N)
  armour    100 (ref NN or 100: the pack's 14_NN)
  potion    30 of the 1,100: ten colour families (the dark red is left out as a near twin of the red), three shapes each and
            no shape twice (ref C/NN: colour folder and shape)
  treasure  76 coins and loot from two sheets of the treasure pack: the large form of every key, coin, purse, ingot, sack,
            crown, jewel, cup and relic of the icon sheet, and the coin heaps and the spilled sack of the object sheet (ref
            S:X,Y,W,H, S a for the icon sheet and b for the object sheet). The chests are left for a later pair.
Not taken: the 16 px weapon pack, the backdrop copies of the icons (a `Background` folder is never read).

The cut: the alpha cut at 128 (0 / 255) and no colour under a clear pixel; nothing else changes (no mirror, no colour map, no
craft form). A treasure piece is cut from its sheet as the art inside its box (pixels joined within 2 px of the box's art), then
set on the 32 x 32 cell centred, its foot TREASURE_FOOT px over the cell's bottom. Two items that come out the same picture
are refused.

Dat flags (FLAGS): a crafting material, a gem or a bone stackable pickupable; the rest pickupable. Ids: client 47423.. after
the 47,422 items of pair 112, server id = client id + 4000. Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import csv
import glob
import hashlib
import io
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

TABLE = os.path.join(HERE, 'art_import', 'loot_icons2.csv')
SUMS = os.path.join(HERE, 'art_import', 'loot_icons2.sums')
NAMES = os.path.join(HERE, 'art_import', 'loot_icons2_names.csv')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_loot_icons2_ids.lua')

PAIR = 113                                           # client_pair.PAIR_FIRE_LOOT
EXPECT_ITEMS = 47422                                 # the last item of pair 112 (the O912 decor ends at 47422)
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL = 32
CATEGORIES = ('staff', 'sigil', 'undead', 'demon', 'bone', 'craft', 'gem', 'armour', 'potion', 'treasure')
COUNTS = {'staff': 78, 'sigil': 48, 'undead': 50, 'demon': 50, 'bone': 48, 'craft': 48, 'gem': 48, 'armour': 100, 'potion': 30,
          'treasure': 76}
FLAGS = {c: ('stackable pickupable' if c in ('craft', 'gem', 'bone') else 'pickupable') for c in CATEGORIES}
TREASURE_FOOT = 4
TREASURE_SHEETS = {'a': 'Icons', 'b': 'Objects'}    # the two sheets of the treasure pack, by file stem
COLUMNS = ('n', 'category', 'ref', 'key', 'client_id', 'server_id', 'name', 'name_pt', 'src', 'cut')
REF_RE = {'icon': re.compile(r'^(\d+)(n?)$'), 'armour': re.compile(r'^(\d{2,3})$'), 'potion': re.compile(r'^(\d+)/(\d\d)$'),
          'treasure': re.compile(r'^([ab]):(\d+),(\d+),(\d+),(\d+)$')}
ICON_RE = re.compile(r'^Icon(\d+)(_no_effect)?\.png$')
ARMOUR_RE = re.compile(r'^icons_14_(\d+)\.png$')
POTION_RE = re.compile(r'^Icons_12_(\d+)_(\d+)\.png$')


class PackError(Exception):
    pass


def ref_kind(cat):
    return cat if cat in ('armour', 'potion', 'treasure') else 'icon'


# -------------------------------------------------------------------------------------------------------- the names
def read_names(path=NAMES):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def name_errors(names):
    bad = []
    keys = [r['key'] for r in names]
    if len(set(keys)) != len(keys):
        bad.append('a key twice in the names')
    low = [r['name'].lower() for r in names]
    if len(set(low)) != len(low):
        bad.append('a name twice in the names')
    refs = [(r['category'], r['ref']) for r in names]
    if len(set(refs)) != len(refs):
        bad.append('a ref twice in the names')
    for r in names:
        if r['category'] not in CATEGORIES:
            bad.append('%s: category %r' % (r['key'], r['category']))
            continue
        if not REF_RE[ref_kind(r['category'])].match(r['ref']):
            bad.append('%s: ref %r' % (r['key'], r['ref']))
        if not re.fullmatch(r'[a-z0-9]+(_[a-z0-9]+)*', r['key']):
            bad.append('%s: a key of lower case words' % r['key'])
        if not r['name'] or not r['name'][0].isupper() or '"' in r['name'] or not r['name_pt'] or '"' in r['name_pt']:
            bad.append('%s: an English name in title case and a pt-BR name' % r['key'])
    for c in CATEGORIES:
        k = sum(1 for r in names if r['category'] == c)
        if k != COUNTS[c]:
            bad.append('%s: %d names, want %d' % (c, k, COUNTS[c]))
    pots = [r['ref'] for r in names if r['category'] == 'potion']
    if len({p.split('/')[1] for p in pots}) != len(pots):
        bad.append('potion: a shape twice')
    return bad


# -------------------------------------------------------------------------------------------------------- the packs
def file_src(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def prepare(a):
    """hard alpha: cut at 128 (0 / 255), no colour under a clear pixel"""
    a = np.array(a, dtype=np.uint8, copy=True)
    on = a[..., 3] >= 128
    a[..., 3] = np.where(on, 255, 0)
    a[~on] = 0
    return a


def parse_src(specs):
    out = {}
    for s in specs:
        cat, sep, d = s.partition('=')
        if not sep or cat not in CATEGORIES:
            raise PackError('--src %s: CAT=DIR expected, CAT one of %s' % (s, ', '.join(CATEGORIES)))
        if cat in out:
            raise PackError('a category twice in --src')
        out[cat] = d
    return out


def pngs(folder):
    return [p for p in sorted(glob.glob(os.path.join(folder, '**', '*.png'), recursive=True))
            if 'Background' not in os.path.normpath(p).split(os.sep)]


def scan_pack(cat, folder):
    """{ref: path} of the pack's icons (treasure: {sheet letter: path})"""
    out = {}
    for p in pngs(folder):
        b = os.path.basename(p)
        if cat == 'treasure':
            for k, stem in TREASURE_SHEETS.items():
                if b == stem + '.png':
                    out[k] = p
            continue
        if cat == 'armour':
            m = ARMOUR_RE.match(b)
            ref = m and '%02d' % int(m.group(1))
        elif cat == 'potion':
            m = POTION_RE.match(b)
            ref = m and '%d/%02d' % (int(m.group(1)), int(m.group(2)))
        else:
            m = ICON_RE.match(b)
            ref = m and '%d%s' % (int(m.group(1)), 'n' if m.group(2) else '')
        if not ref:
            continue
        if ref in out:
            raise PackError('%s: two files for icon %s' % (cat, ref))
        out[ref] = p
    return out


def load_png(path):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert('RGBA'))


def blob(mask, seed):
    """the pixels of mask joined to the seed pixels within 2 px (8-neighbours two steps away)"""
    h, w = mask.shape
    keep = np.zeros_like(mask)
    st = [tuple(p) for p in np.argwhere(seed & mask)]
    for y, x in st:
        keep[y, x] = True
    while st:
        y, x = st.pop()
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not keep[ny, nx]:
                    keep[ny, nx] = True
                    st.append((ny, nx))
    return keep


def treasure_cut(sheet, ref):
    """the piece of a treasure ref from its sheet, on a 32 x 32 cell (see the docstring)"""
    m = REF_RE['treasure'].match(ref)
    x, y, w, h = (int(v) for v in m.groups()[1:])
    a = prepare(sheet)
    seed = np.zeros(a.shape[:2], bool)
    seed[y:y + h, x:x + w] = True
    keep = blob(a[..., 3] > 0, seed)
    ys, xs = np.nonzero(keep)
    if not len(ys) or ys.min() < y or xs.min() < x or ys.max() >= y + h or xs.max() >= x + w:
        raise PackError('treasure %s: the art is not the box (art at %s..%s, %s..%s)' % (
            ref, xs.min() if len(xs) else '-', xs.max() if len(xs) else '-', ys.min() if len(ys) else '-',
            ys.max() if len(ys) else '-'))
    if w > CELL or h > CELL - TREASURE_FOOT:
        raise PackError('treasure %s: %dx%d does not fit the cell' % (ref, w, h))
    piece = a[y:y + h, x:x + w].copy()
    piece[~keep[y:y + h, x:x + w]] = 0
    out = np.zeros((CELL, CELL, 4), np.uint8)
    ox, oy = (CELL - w) // 2, CELL - TREASURE_FOOT - h
    out[oy:oy + h, ox:ox + w] = piece
    return out


def picture(cat, ref, path, sheet=None):
    if cat == 'treasure':
        return treasure_cut(load_png(path) if sheet is None else sheet, ref)
    a = load_png(path)
    if a.shape != (CELL, CELL, 4):
        raise PackError('%s %s: %s is not 32 x 32' % (cat, ref, a.shape[:2]))
    return prepare(a)


def cut_px(cat, path, pic):
    """the pixels the alpha cut took away (art pixels of the source minus the kept ones; a treasure piece: 0)"""
    if cat == 'treasure':
        return 0
    return int((load_png(path)[..., 3] > 0).sum() - (pic[..., 3] > 0).sum())


def digest(a):
    a = np.ascontiguousarray(a, np.uint8)
    return hashlib.sha256(('%dx%d;' % (a.shape[1], a.shape[0])).encode() + a.tobytes()).hexdigest()


def collect(srcs, names=None, log=None):
    """(rows, {key: picture}) of every named icon, in CATEGORIES then name order"""
    folders = parse_src(srcs)
    names = read_names() if names is None else names
    bad = name_errors(names)
    if bad:
        raise PackError('; '.join(bad[:5]))
    rows, drawn, seen = [], {}, {}
    for cat in CATEGORIES:
        if cat not in folders:
            raise PackError('no --src for %s' % cat)
        files = scan_pack(cat, folders[cat])
        sheets = {k: load_png(p) for k, p in files.items()} if cat == 'treasure' else {}
        for r in [r for r in names if r['category'] == cat]:
            key = r['ref'].split(':')[0] if cat == 'treasure' else r['ref']
            if key not in files:
                raise PackError('%s %s (%s): not in the pack folder' % (cat, r['ref'], r['key']))
            p = files[key]
            pic = picture(cat, r['ref'], p, sheets.get(key))
            if not (pic[..., 3] > 0).any():
                raise PackError('%s: an empty picture' % r['key'])
            d = digest(pic)
            if d in seen:
                raise PackError('%s: the same picture as %s' % (r['key'], seen[d]))
            seen[d] = r['key']
            rows.append(dict(category=cat, ref=r['ref'], key=r['key'], name=r['name'], name_pt=r['name_pt'], src=file_src(p),
                             cut=cut_px(cat, p, pic)))
            drawn[r['key']] = pic
    for i, r in enumerate(rows):
        r['n'] = i + 1
        r['client_id'] = FIRST + i
        r['server_id'] = FIRST + i + SERVER_OFFSET
    if log:
        for cat in CATEGORIES:
            log('loot icons 2 %-8s %3d items' % (cat, sum(1 for r in rows if r['category'] == cat)))
    return rows, drawn


# -------------------------------------------------------------------------------------------------------- the table
def read_table(path=TABLE):
    with open(path, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ('n', 'client_id', 'server_id', 'cut'):
            r[k] = int(r[k])
    return rows


def table_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def read_sums(path=SUMS):
    out = {}
    with open(path, encoding='utf-8') as f:
        for ln in f:
            if ln.startswith('#') or not ln.strip():
                continue
            h, k = ln.split()
            out[k] = h
    return out


def sums_text(rows, drawn):
    head = ('# item icons of pair %d (O914, gen_loot_icons2.py table --write): sha256 of the picture as imported '
            '(gen_loot_icons2.digest)\n' % PAIR)
    return head + ''.join('%s  %s\n' % (digest(drawn[r['key']]), r['key']) for r in rows)


def table_errors(rows, names=None):
    names = read_names() if names is None else names
    by = {r['key']: r for r in names}
    bad = name_errors(names)
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    if [r['client_id'] for r in rows] != list(range(FIRST, FIRST + len(rows))):
        bad.append('client ids are not %d.. in order' % FIRST)
    if [r['key'] for r in rows] != [r['key'] for c in CATEGORIES for r in names if r['category'] == c]:
        bad.append('the rows are not the names in CATEGORIES order, once each')
    for r in rows:
        k = r['key']
        nm = by.get(k)
        if nm is None:
            continue
        if r['server_id'] != r['client_id'] + SERVER_OFFSET:
            bad.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if (r['category'], r['ref'], r['name'], r['name_pt']) != (nm['category'], nm['ref'], nm['name'], nm['name_pt']):
            bad.append('%s: category, ref, name or pt-BR name differ from the names file' % k)
        if not re.fullmatch(r'[0-9a-f]{12}', r['src']):
            bad.append('%s: src %r (12 hex of the sha256 of the file)' % (k, r['src']))
        if not 0 <= r['cut'] <= CELL * CELL:
            bad.append('%s: cut %s' % (k, r['cut']))
    srcs = [r['src'] for r in rows if r['category'] != 'treasure']
    if len(set(srcs)) != len(srcs):
        bad.append('two icons on one source file')
    if len({r['src'] for r in rows if r['category'] == 'treasure'}) > len(TREASURE_SHEETS):
        bad.append('treasure: more source sheets than %d' % len(TREASURE_SHEETS))
    return bad


# -------------------------------------------------------------------------------------------------------- ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_loot_icons2.py ids from client/tools/sprites/art_import/loot_icons2.csv. Do not edit.',
             '-- The item icons of client pair %d (O914): key -> server id (client id + 4000), category (one of %s,' % (
                 PAIR, ', '.join(CATEGORIES[:5])),
             '-- %s), the English name and its pt-BR name. The items exist in items.otb / items.xml only from' % (
                 ', '.join(CATEGORIES[5:])),
             '-- chaosClientPair %d (install step `looticons2`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.' % PAIR,
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % rows[0]['server_id'], 'M.last = %d' % rows[-1]['server_id'], '', 'M.items = {']
    body = []
    for r in rows:
        body.append('\t[%s] = {id = %d, category = "%s", name = %s, namePt = %s}' % (
            lua_str(r['key']), r['server_id'], r['category'], lua_str(r['name']), lua_str(r['name_pt'])))
    lines.append(',\n'.join(body))
    lines += ['}', '', '-- category -> {server ids in table order}', 'M.byCategory = {']
    cats = []
    for c in CATEGORIES:
        ids = [str(r['server_id']) for r in rows if r['category'] == c]
        if ids:
            cats.append('\t%s = {%s}' % (c, ', '.join(ids)))
    lines.append(',\n'.join(cats))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


# -------------------------------------------------------------------------------------------------------- check
# the vendor's name and the packs' titles, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ('craft' + 'pix', 'staff' + ' icons', 'sigil' + ' icons', 'loot' + ' icons pixel', 'skull' + ' and bone',
              'crafting' + ' material icons', 'gems' + ' icons', 'armor' + ' icons', 'potion' + ' icons', 'treasure' + ' pixel')


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check(srcs=None, table=TABLE, sums=SUMS, ids=IDS_LUA):
    rows = read_table(table)
    bad = table_errors(rows)
    have = read_sums(sums) if os.path.exists(sums) else {}
    if list(have) != [r['key'] for r in rows]:
        bad.append('%s names the keys of the table in its order' % os.path.basename(sums))
    if len(set(have.values())) != len(have):
        bad.append('%s: two items with the same picture' % os.path.basename(sums))
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            bad.append('%s is stale (run gen_loot_icons2.py ids)' % os.path.basename(ids))
    for p in (table, sums, NAMES, ids, os.path.abspath(__file__)):
        text = open(p, encoding='utf-8').read() if p and os.path.exists(p) else ''
        if names_pack(text):
            bad.append('%s names the packs' % os.path.basename(p))
        if p != os.path.abspath(__file__) and '.png' in text.lower():
            bad.append('%s names a picture file' % os.path.basename(p))
    if srcs:
        try:
            want, drawn = collect(srcs)
        except PackError as e:
            return bad + [str(e)]
        if table_text(want) != table_text(rows):
            bad.append('the table is not the table of the packs (run gen_loot_icons2.py table --src ... --write)')
        for r in want:
            if have.get(r['key']) != digest(drawn[r['key']]):
                bad.append('%s: the pictures differ from the sums' % r['key'])
    return bad


def cmd_check(a):
    bad = check(a.src)
    for b in bad:
        print('FAIL', b)
    print('loot icons 2 check: %d items%s, %s' % (len(read_table()), ' (packs read)' if a.src else '',
                                                  'OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def cmd_table(a):
    rows, drawn = collect(a.src, log=print)
    bad = table_errors(rows)
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if a.write:
        open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rows))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(rows, drawn))
        print('wrote %s and %s (%d items)' % (os.path.relpath(TABLE, REPO), os.path.relpath(SUMS, REPO), len(rows)))
    else:
        sys.stdout.write(table_text(rows))
    return 0


def cmd_ids(a):
    rows = read_table()
    text = ids_text(rows)
    if a.check:
        cur = open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else ''
        print('loot icons 2 ids: %s' % ('current' if cur == text else 'stale (run gen_loot_icons2.py ids)'))
        return 0 if cur == text else 1
    open(IDS_LUA, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(IDS_LUA, REPO))
    return 0


# -------------------------------------------------------------------------------------------------------- the pair
def dat_flags(od, cat):
    import import_art_things as iat
    return iat.item_flags(dict(flags=FLAGS[cat]), od)


def pictures(rows, src_dirs, sums):
    """{key: picture} rebuilt from the packs, each held to the sums"""
    folders = parse_src(src_dirs)
    out, cache = {}, {}
    scans = {c: scan_pack(c, d) for c, d in folders.items()}
    for r in rows:
        files = scans.get(r['category'])
        if files is None:
            raise PackError('no --src for %s' % r['category'])
        key = r['ref'].split(':')[0] if r['category'] == 'treasure' else r['ref']
        p = files.get(key)
        if p is None or file_src(p) != r['src']:
            raise PackError('%s: no file with src %s for ref %s' % (r['key'], r['src'], r['ref']))
        if r['category'] == 'treasure' and p not in cache:
            cache[p] = load_png(p)
        pic = picture(r['category'], r['ref'], p, cache.get(p))
        if digest(pic) != sums.get(r['key']):
            raise PackError('%s: the pack picture differs from the table / sums' % r['key'])
        out[r['key']] = pic
    return out


def build(dat, spr, out_dir, src_dirs, table=TABLE, sums=SUMS, expect=EXPECT_ITEMS, log=print):
    """every row appended as a new item after item `expect`; every other byte stays. Returns (dat path, spr path)."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    rows = read_table(table)
    bad = table_errors(rows) if table == TABLE else []
    if bad:
        raise SystemExit('refused: the table breaks its rules:\n' + '\n'.join(bad))
    drawn = pictures(rows, src_dirs, read_sums(sums))
    od, ospr = Dat(dat), Spr(spr)
    d = od.data
    ours = idt.parse_dat(d, idt.OUR_KINDS)
    if ours['item'][-1].id != expect:
        raise SystemExit('refused: the input has %d items, want %d (pair 112)' % (ours['item'][-1].id, expect))
    newrecs, have, blob_ = [], {}, bytearray()
    flags_of = {c: dat_flags(od, c) for c in CATEGORIES}
    for r in rows:
        rec = iat.encode_sprite(drawn[r['key']])
        if rec is None:
            raise SystemExit('%s: an empty picture' % r['key'])
        if rec not in have:
            newrecs.append(rec)
            have[rec] = ospr.count + len(newrecs)
        g = dict(gtype=0, w=1, h=1, exact=32, layers=1, px=1, py=1, pz=1, phases=1, anim=None, sprites=(have[rec],))
        blob_ += flags_of[r['category']] + idt.entry_bytes('item', [], [g])
    end = ours['item'][-1].raw[1]
    out = bytearray(d[:end]) + blob_ + d[end:]
    struct.pack_into('<H', out, 4, rows[-1]['client_id'])
    os.makedirs(out_dir, exist_ok=True)
    dat_path, spr_path = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    with open(dat_path, 'wb') as f:
        f.write(out)
    idt.write_spr(spr_path, ospr.signature, ospr.m, ospr.count, newrecs)
    nt = idt.parse_dat(bytes(out), idt.OUR_KINDS)
    same = 0
    for cat in idt.CATS:
        old_list, new_list = ours[cat], nt[cat]
        assert len(new_list) == len(old_list) + (len(rows) if cat == 'item' else 0), cat
        for to, tn in zip(old_list, new_list):
            assert bytes(out[tn.raw[0]:tn.raw[1]]) == d[to.raw[0]:to.raw[1]], (cat, to.id, 'entry changed')
            same += 1
    log('wrote %s (%s bytes, md5 %s), %s (%d sprite records appended after %d); %d items %d..%d appended, %d old entries '
        'byte-identical' % (dat_path, f'{len(out):,}', hashlib.md5(out).hexdigest(), spr_path, len(newrecs), ospr.count,
                            len(rows), rows[0]['client_id'], rows[-1]['client_id'], same))
    import check_pair as cp
    rep = cp.check(dat_path, spr_path, old=(dat, spr), new_only=True, auras=set(), monsters={})
    if not rep.ok:
        raise SystemExit('the append-only guard of check_pair fails:\n' + rep.text())
    log('check_pair append-only guard: OK')
    probs, _pend = live(dat_path, spr_path, table, sums, pending_ok=False)
    if probs:
        raise SystemExit('live on the output:\n' + '\n'.join(probs[:20]))
    log('live on the output: OK')
    return dat_path, spr_path


def thing_canvas(t, spr):
    from datspr import sprite_index
    sid = t.sprites[sprite_index(t, 0, 0, 0, 0, 0, 0, 0)]
    a = spr.sprite(sid) if sid else None
    out = np.zeros((CELL, CELL, 4), np.uint8) if a is None else np.array(a, np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def live(dat, spr, table=TABLE, sums=SUMS, pending_ok=None):
    """(problems, pending): every row's item at its id, 1 x 1, one phase, the dat flags of its category, the picture of the
    sums; a pair that ends before the first row is pending while pending_ok (default: client_pair.PAIR_ASSETS < PAIR)"""
    import import_donor_things as idt
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    raw = {t.id: t for t in ours['item']}
    rows = read_table(table)
    want = read_sums(sums)
    last = ours['item'][-1].id
    if last < rows[0]['client_id']:
        if pending_ok:
            return [], [r['client_id'] for r in rows]
        return ['the pair ends at item %d: the item icons (%d..) are not in it' % (last, rows[0]['client_id'])], []
    bad = []
    flags_of = {c: dat_flags(d, c) for c in CATEGORIES}
    for r in rows:
        cid = r['client_id']
        if cid > last:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        t = d.items[cid - 100]
        if (len(t.groups), t.w, t.h, t.layers, t.px, t.py, t.pz, t.phases) != (1, 1, 1, 1, 1, 1, 1, 1):
            bad.append('%s: item %d is %dx%d of %d phases, want 1x1 of 1' % (r['key'], cid, t.w, t.h, t.phases))
            continue
        if idt.flag_bytes(raw[cid].flags) != flags_of[r['category']]:
            bad.append('%s: item %d has other dat flags than its category' % (r['key'], cid))
        if digest(thing_canvas(t, s)) != want.get(r['key']):
            bad.append('%s: item %d picture differs from the sums' % (r['key'], cid))
    return bad, []


def cmd_live(a):
    bad, pend = live(a.dat, a.spr)
    for b in bad:
        print('FAIL', b)
    n = len(read_table())
    if pend and not bad:
        print('live: the pair has none of the %d items: pending (client_pair.PAIR_ASSETS < %d)' % (n, PAIR))
    print('loot icons 2 live: %d items, %d problems' % (n, len(bad)))
    return 1 if bad else 0


# -------------------------------------------------------------------------------------------------------- sheet
FLOOR = 4526                                         # a grass ground of the base pair (preview only)


def sheet(out, dat, spr, table=TABLE, floor=FLOOR):
    """a contact sheet of every item as the pair draws it: on a floor tile at 1x, and in an item slot at 2x with its name"""
    from PIL import Image, ImageDraw
    from datspr import Dat, Spr
    d, s = Dat(dat), Spr(spr)
    rows = read_table(table)
    ground = Image.fromarray(thing_canvas(d.items[floor - 100], s), 'RGBA')
    cols, sc = 16, 2
    cw, ch = CELL * sc + 14, CELL * sc + 26
    nrow = (len(rows) + cols - 1) // cols
    W = max(cols * cw + 20, 40 * CELL + 20)
    strip_h = ((len(rows) + 39) // 40) * CELL + 40
    img = Image.new('RGB', (W, strip_h + nrow * ch + 20), (18, 16, 20))
    dr = ImageDraw.Draw(img)
    dr.text((10, 6), 'pair %d item icons: %d items, 1x on a floor, then 2x in an item slot' % (PAIR, len(rows)),
            fill=(230, 220, 200))
    for j, r in enumerate(rows):
        x, y = 10 + (j % 40) * CELL, 24 + (j // 40) * CELL
        img.paste(ground, (x, y), ground)
        pic = Image.fromarray(thing_canvas(d.items[r['client_id'] - 100], s), 'RGBA')
        img.paste(pic, (x, y), pic)
    for j, r in enumerate(rows):
        x0, y0 = 10 + (j % cols) * cw, strip_h + (j // cols) * ch
        dr.rectangle([x0 + 2, y0 + 2, x0 + CELL * sc + 10, y0 + CELL * sc + 10], fill=(46, 42, 40), outline=(120, 104, 80))
        pic = Image.fromarray(thing_canvas(d.items[r['client_id'] - 100], s), 'RGBA').resize((CELL * sc, CELL * sc), Image.NEAREST)
        img.paste(pic, (x0 + 6, y0 + 6), pic)
        dr.text((x0 + 2, y0 + CELL * sc + 12), r['name'][:12], fill=(255, 250, 230))
    img.save(out)
    print('wrote', out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('table')
    t.add_argument('--src', nargs='+', required=True)
    t.add_argument('--write', action='store_true')
    c = sub.add_parser('check')
    c.add_argument('--src', nargs='+')
    i = sub.add_parser('ids')
    i.add_argument('--check', action='store_true')
    b = sub.add_parser('build')
    b.add_argument('dat')
    b.add_argument('spr')
    b.add_argument('out_dir')
    b.add_argument('--src', nargs='+', required=True)
    lv = sub.add_parser('live')
    lv.add_argument('dat')
    lv.add_argument('spr')
    sh = sub.add_parser('sheet')
    sh.add_argument('out')
    sh.add_argument('--dat', required=True)
    sh.add_argument('--spr', required=True)
    a = p.parse_args(argv)
    try:
        if a.cmd == 'table':
            return cmd_table(a)
        if a.cmd == 'check':
            return cmd_check(a)
        if a.cmd == 'ids':
            return cmd_ids(a)
        if a.cmd == 'build':
            build(a.dat, a.spr, a.out_dir, a.src)
            return 0
        if a.cmd == 'live':
            return cmd_live(a)
        sheet(a.out, a.dat, a.spr)
        return 0
    except PackError as e:
        print('refused:', e)
        return 1


if __name__ == '__main__':
    sys.exit(main())
