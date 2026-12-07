#!/usr/bin/env python3
"""The 32 x 32 icons of four free item packs as new client items of pair 108: clubs, loot materials, relics and scrolls (O908;
client/MANIFEST.md "Pair 108", server/README.md "Free packs of pair 108 (O908)").

    python3 -I gen_loot_icons.py table --src CAT=DIR ... [--write]   # the table art_import/loot_icons.csv and loot_icons.sums
                                                  #   from the packs (CAT one of mace, loot, relic, scroll)
    python3 -I gen_loot_icons.py check [--src CAT=DIR ...]            # CI, no pack: table rules, names, sums, ids file; with
                                                  #   --src also the table and every picture against the packs
    python3 -I gen_loot_icons.py ids [--check]                       # -> server/data/lib/chaos_loot_icons_ids.lua
    python3 -I gen_loot_icons.py build DAT SPR OUT_DIR --src CAT=DIR ...  # a pair whose items end at 46573 (pair 107, or pair
                                                  #   107 plus the O908 effects of gen_magic_fx.py) -> OUT_DIR
    python3 -I gen_loot_icons.py live DAT SPR                         # the pair holds every row at its id, pixel for pixel;
                                                  #   pending while client_pair.PAIR_ASSETS < 108
    python3 -I gen_loot_icons.py sheet OUT.png --dat D --spr S        # contact sheet of every item in an item slot on a pair
                                                  #   floor, 1x and 3x (never committed)

Owner 2026-12-06: four free packs of one vendor (docs/CREDITS.md names it; this file does not): 79 club icons (48 shapes, 31 of them
also drawn with an element around them; one of those plain forms is the same file as its element form, so 78 clubs), 48 loot
materials, 48 magic artifacts and 48 scrolls. Licence (read 2026-12-07): use and edits in a commercial game allowed, no
attribution needed; the source files may not be resold or passed on, nor shipped so that a player can save the art, nor used to
train or build any AI. So no picture of the packs is committed or sent to any service, and
nothing of them feeds a style or rule learner. The table names each source by `src`, the first 12 hex of the sha256 of its file (no
file or pack name) and loot_icons.sums holds the digest of the picture as imported. Read by this local script only; nothing in the
packs is run. The shipped client should carry this art in the encrypted pair (O827, O904).

Only the transparent PNGs are read (a pack folder may hold the same icons on a backdrop: never used). Each icon, in order:
  1. alpha cut at 128 (0 / 255), no colour under a clear pixel
  2. mirror: a picture lit from the right (craft_check lit_x above its kind's band) is flipped left to right (column `mirror`)
  3. desaturate: a picture above its kind's sat_mean band is pulled toward its luma to 0.97 of the band's top (column `desat`)
  4. the O887 craft rules by code (craft_fix.py), the first of FORMS whose result passes craft_check (at most ALLOW rows off;
     column `form`): full = tone, outline, despeck, clumps; soft = tone, despeck, clumps; light = tone, despeck; bare = despeck
  5. an icon no form brings inside the bar is left out (an `out` row with its rows off)
Craft kind: a club is `wear` (a weapon of the dat's market), the rest `item`.

Our words name every icon (art_import/loot_icons_names.csv, English and pt-BR): a club with an element form gets the plain shape
name and the element word ("Frost Crystalline Mace"); the clubs are gear (server: weapon type club, level by tier, element), the
loot icons stackable materials, the artifacts and scrolls plain pickupable items.

Dat flags: a club copies the stock club (client 3270, market data dropped), a material `stackable pickupable`, a relic or scroll
`pickupable`. Ids: client 46574.. after the 46,573 items of pair 107, server id = client id + 4000. Needs numpy and Pillow (the fx
venv of CI).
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

TABLE = os.path.join(HERE, 'art_import', 'loot_icons.csv')
SUMS = os.path.join(HERE, 'art_import', 'loot_icons.sums')
NAMES = os.path.join(HERE, 'art_import', 'loot_icons_names.csv')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_loot_icons_ids.lua')

PAIR = 108                                           # client_pair.PAIR_FREE_PACKS
EXPECT_ITEMS = 46573                                 # the last item of pair 107 (the void lips end at 46573)
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL = 32
ALLOW = 3                                            # craft_check's default: at most 3 rows off
CATEGORIES = ('mace', 'loot', 'relic', 'scroll')
CRAFT_KIND = {'mace': 'wear', 'loot': 'item', 'relic': 'item', 'scroll': 'item'}
KIND = {'mace': 'club', 'loot': 'material', 'relic': 'relic', 'scroll': 'scroll'}
FLAGS = {'mace': 'copy:3270', 'loot': 'stackable pickupable', 'relic': 'pickupable', 'scroll': 'pickupable'}
FORMS = ('full', 'soft', 'light', 'bare')
ELEMENTS = ('fire', 'ice', 'energy', 'earth', 'holy', 'death')
# level bands by tier (the clubs): a plain or single shape is a hunt drop, its element form a boss drop
TIER_BAND = {'hunt': (20, 500), 'boss': (400, 1200)}
COLUMNS = ('n', 'category', 'key', 'client_id', 'server_id', 'kind', 'name', 'name_pt', 'src', 'mirror', 'desat', 'form',
           'rows_off', 'element', 'fit', 'tier', 'level')
OUT_COLUMNS = ('category', 'key', 'src', 'why')
FILE_RE = re.compile(r'^Icon(\d+)(_no_effect)?\.png$')


class PackError(Exception):
    pass


# -------------------------------------------------------------------------------------------------------- the names
def read_names(path=NAMES):
    with open(path, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r['n'] = int(r['n'])
    return rows


def name_errors(names):
    bad = []
    keys = [r['key'] for r in names]
    if len(set(keys)) != len(keys):
        bad.append('a key twice in the names')
    low = [r['name'].lower() for r in names]
    if len(set(low)) != len(low):
        bad.append('a name twice in the names')
    for r in names:
        if r['category'] not in CATEGORIES:
            bad.append('%s: category %r' % (r['key'], r['category']))
        if not re.fullmatch(r'[a-z0-9]+(_[a-z0-9]+)*', r['key']):
            bad.append('%s: a key of lower case words' % r['key'])
        if not r['name'] or not r['name'][0].isupper() or '"' in r['name'] or not r['name_pt']:
            bad.append('%s: an English name in title case and a pt-BR name' % r['key'])
        if r['category'] == 'mace':
            if r['variant'] not in ('plain', 'effect', 'single') or r['element'] not in ELEMENTS or r['fit'] not in ('1', '2'):
                bad.append('%s: a club has a variant, an element and a fit' % r['key'])
        elif r['variant'] != 'single' or r['element'] or r['fit']:
            bad.append('%s: only a club has an element and a fit' % r['key'])
    return bad


def tier_level(r):
    """(tier, level) of a club name row: hunt for a plain or single shape (20..500 by its number), boss for an element form"""
    if r['category'] != 'mace':
        return '', ''
    tier = 'boss' if r['variant'] == 'effect' else 'hunt'
    lo, hi = TIER_BAND[tier]
    lv = lo + (hi - lo) * (r['n'] - 1) / 47.0
    return tier, int(5 * round(lv / 5.0))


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


def desaturate(a, top):
    """the picture pulled toward its luma so its sat_mean is 0.97 of `top` (unchanged when it is already under)"""
    import craft_check as cc
    import craft_fix as F
    res = cc.frame_metrics(a)
    if res is None or res['sat_mean'] <= top:
        return a, 0
    k = top / res['sat_mean'] * 0.97
    rgb = a[..., :3].astype(np.float64)
    L = F.luma(rgb)[..., None]
    out = a.copy()
    out[..., :3] = np.clip(np.rint(L + (rgb - L) * k), 0, 255).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out, 1


def form(a, name):
    import craft_fix as F
    if name == 'full':
        return F.clumps(F.despeck(F.outline(F.tone(a))))
    if name == 'soft':
        return F.clumps(F.despeck(F.tone(a)))
    if name == 'light':
        return F.despeck(F.tone(a))
    return F.despeck(a)


def craft(a, cat, bar=None):
    """-> (picture, mirror 0/1, desat 0/1, form or '', rows off): the steps of the docstring"""
    import craft_check as cc
    import craft_fix as F
    bar = bar or cc.load_bar()
    kind = CRAFT_KIND[cat]
    a = prepare(a)
    res = cc.frame_metrics(a)
    if res is None:
        return a, 0, 0, '', 99
    k = bar['kinds'][kind]
    band = k.get('styles', {}).get(cc.style_of(res), {}).get('check') or k['check']
    mirror = int(res.get('lit_x') is not None and band.get('lit_x', {}).get('hi') is not None
                 and res['lit_x'] > band['lit_x']['hi'])
    if mirror:
        a = np.ascontiguousarray(a[:, ::-1])
    top = band.get('sat_mean', {}).get('hi')
    desat = 0
    if top is not None:
        a, desat = desaturate(a, top)
    best = None
    for f in FORMS:
        b = form(a, f)
        off = len(F.rows_off([b], kind, bar))
        if best is None or off < best[2]:
            best = (b, f, off)
        if off <= ALLOW:
            return b, mirror, desat, f, off
    return best[0], mirror, desat, '', best[2]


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


def scan_pack(folder):
    """{(n, variant): path} of the transparent icons of a pack folder (variant plain / effect / single resolved later)"""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, '**', '*.png'), recursive=True)):
        parts = os.path.normpath(p).split(os.sep)
        if 'Background' in parts:
            continue
        m = FILE_RE.match(os.path.basename(p))
        if not m:
            continue
        key = (int(m.group(1)), 'plain' if m.group(2) else 'main')
        if key in out:
            raise PackError('%s: two files for icon %s' % (folder, key))
        out[key] = p
    return out


def load_png(path):
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert('RGBA'))
    if a.shape != (CELL, CELL, 4):
        raise PackError('%s: %s is not 32 x 32' % (os.path.basename(path), a.shape[:2]))
    return a


def digest(a):
    a = np.ascontiguousarray(a, np.uint8)
    return hashlib.sha256(('%dx%d;' % (a.shape[1], a.shape[0])).encode() + a.tobytes()).hexdigest()


def collect(srcs, names=None, log=None):
    """(rows, outs, {key: picture}) of every icon of the packs, in CATEGORIES then name order"""
    folders = parse_src(srcs)
    names = read_names() if names is None else names
    bad = name_errors(names)
    if bad:
        raise PackError('; '.join(bad[:5]))
    import craft_check as cc
    bar = cc.load_bar()
    rows, outs, drawn = [], [], {}
    for cat in CATEGORIES:
        if cat not in folders:
            raise PackError('no --src for %s' % cat)
        files = scan_pack(folders[cat])
        want = [r for r in names if r['category'] == cat]
        need = {(r['n'], 'plain' if r['variant'] == 'plain' else 'main') for r in want}
        for k in sorted(set(files) - need):         # a plain form the pack ships as the same file as its main one: one item
            if k[1] == 'plain' and (k[0], 'main') in files and file_src(files[k]) == file_src(files[(k[0], 'main')]):
                del files[k]
        if set(files) != need:
            raise PackError('%s: the pack has %d icons, the names %d (missing %s, extra %s)' % (
                cat, len(files), len(need), sorted(need - set(files))[:4], sorted(set(files) - need)[:4]))
        for r in want:
            p = files[(r['n'], 'plain' if r['variant'] == 'plain' else 'main')]
            pic, mirror, desat, f, off = craft(load_png(p), cat, bar)
            src = file_src(p)
            if not f:
                outs.append(dict(category=cat, key=r['key'], src=src, why='craft %d rows off' % off))
                continue
            tier, level = tier_level(r)
            rows.append(dict(category=cat, key=r['key'], kind=KIND[cat], name=r['name'], name_pt=r['name_pt'], src=src,
                             mirror=mirror, desat=desat, form=f, rows_off=off, element=r['element'], fit=r['fit'],
                             tier=tier, level=level))
            drawn[r['key']] = pic
    for i, r in enumerate(rows):
        r['n'] = i + 1
        r['client_id'] = FIRST + i
        r['server_id'] = FIRST + i + SERVER_OFFSET
    if log:
        for cat in CATEGORIES:
            k = sum(1 for r in rows if r['category'] == cat)
            o = sum(1 for r in outs if r['category'] == cat)
            m = sum(r['mirror'] for r in rows if r['category'] == cat)
            log('loot icons %-6s %3d kept, %2d out, %2d mirrored' % (cat, k, o, m))
    return rows, outs, drawn


# -------------------------------------------------------------------------------------------------------- the table
def read_all(path=TABLE):
    with open(path, newline='', encoding='utf-8') as fh:
        text = fh.read()
    head, _sep, tail = text.partition('\n\n')
    rows = list(csv.DictReader(io.StringIO(head)))
    for r in rows:
        for k in ('n', 'client_id', 'server_id', 'mirror', 'desat', 'rows_off'):
            r[k] = int(r[k])
        r['level'] = int(r['level']) if r['level'] else ''
    outs = list(csv.DictReader(io.StringIO(tail))) if tail.strip() else []
    return rows, outs


def read_table(path=TABLE):
    return read_all(path)[0]


def table_text(rows, outs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    buf.write('\n')
    w = csv.DictWriter(buf, OUT_COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(outs)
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
    head = ('# loot icons of pair %d (O908, gen_loot_icons.py table --write): sha256 of the picture as imported '
            '(gen_loot_icons.digest)\n' % PAIR)
    return head + ''.join('%s  %s\n' % (digest(drawn[r['key']]), r['key']) for r in rows)


def table_errors(rows, outs=(), names=None):
    names = read_names() if names is None else names
    by = {r['key']: r for r in names}
    bad = name_errors(names)
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    if [r['client_id'] for r in rows] != list(range(FIRST, FIRST + len(rows))):
        bad.append('client ids are not %d.. in order' % FIRST)
    keys = [r['key'] for r in rows] + [o['key'] for o in outs]
    if sorted(keys) != sorted(by):
        bad.append('every name row is a table row or an out row, once')
    order = [CATEGORIES.index(r['category']) if r['category'] in CATEGORIES else -1 for r in rows]
    if order != sorted(order) or -1 in order:
        bad.append('categories out of CATEGORIES order')
    for r in rows:
        k = r['key']
        nm = by.get(k)
        if nm is None:
            continue
        if r['server_id'] != r['client_id'] + SERVER_OFFSET:
            bad.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['category'] != nm['category'] or r['kind'] != KIND[nm['category']]:
            bad.append('%s: category or kind' % k)
        if (r['name'], r['name_pt'], r['element'], r['fit']) != (nm['name'], nm['name_pt'], nm['element'], nm['fit']):
            bad.append('%s: name, pt-BR name, element or fit differ from the names file' % k)
        if (r['tier'], r['level']) != tier_level(nm):
            bad.append('%s: tier / level %s %s, the rule gives %s' % (k, r['tier'], r['level'], tier_level(nm)))
        if not re.fullmatch(r'[0-9a-f]{12}', r['src']):
            bad.append('%s: src %r (12 hex of the sha256 of the file)' % (k, r['src']))
        if r['form'] not in FORMS or not 0 <= r['rows_off'] <= ALLOW or r['mirror'] not in (0, 1) or r['desat'] not in (0, 1):
            bad.append('%s: form %r, rows off %s (at most %d)' % (k, r['form'], r['rows_off'], ALLOW))
    for o in outs:
        if not re.fullmatch(r'[0-9a-f]{12}', o['src']) or not o['why'].startswith('craft '):
            bad.append('%s: an out row has its src and the reason' % o['key'])
    srcs = [r['src'] for r in rows] + [o['src'] for o in outs]
    if len(set(srcs)) != len(srcs):
        bad.append('two rows on one source file')
    return bad


# -------------------------------------------------------------------------------------------------------- ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_loot_icons.py ids from client/tools/sprites/art_import/loot_icons.csv. Do not edit.',
             '-- The loot icons of client pair %d (O908): key -> server id (client id + 4000), category (mace, loot, relic,' % PAIR,
             '-- scroll), kind (club, material, relic, scroll), the English name, its pt-BR name, and for a club its element,',
             '-- tier and level. The items exist in items.otb / items.xml only from chaosClientPair %d (install step' % PAIR,
             '-- `looticons`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % rows[0]['server_id'], 'M.last = %d' % rows[-1]['server_id'], '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % r['server_id'], 'category = "%s"' % r['category'], 'kind = "%s"' % r['kind'],
                 'name = %s' % lua_str(r['name']), 'namePt = %s' % lua_str(r['name_pt'])]
        if r['category'] == 'mace':
            parts += ['element = "%s"' % r['element'], 'tier = "%s"' % r['tier'], 'level = %d' % r['level']]
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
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
PACK_WORDS = ('craft' + 'pix', 'mace' + ' pixel', 'loot' + ' icons pixel', 'magic' + ' artifacts pixel', 'scroll' + ' pixel art')


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check(srcs=None, table=TABLE, sums=SUMS, ids=IDS_LUA):
    rows, outs = read_all(table)
    bad = table_errors(rows, outs)
    have = read_sums(sums) if os.path.exists(sums) else {}
    if list(have) != [r['key'] for r in rows]:
        bad.append('%s names the keys of the table in its order' % os.path.basename(sums))
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            bad.append('%s is stale (run gen_loot_icons.py ids)' % os.path.basename(ids))
    for p in (table, sums, NAMES, ids, os.path.abspath(__file__)):
        text = open(p, encoding='utf-8').read() if p and os.path.exists(p) else ''
        if names_pack(text):
            bad.append('%s names the packs' % os.path.basename(p))
        if p != os.path.abspath(__file__) and '.png' in text.lower():
            bad.append('%s names a picture file' % os.path.basename(p))
    if srcs:
        try:
            want, wouts, drawn = collect(srcs)
        except PackError as e:
            return bad + [str(e)]
        if table_text(want, wouts) != table_text(rows, outs):
            bad.append('the table is not the table of the packs (run gen_loot_icons.py table --src ... --write)')
        for r in want:
            if have.get(r['key']) != digest(drawn[r['key']]):
                bad.append('%s: the pictures differ from the sums' % r['key'])
    return bad


def cmd_check(a):
    bad = check(a.src)
    for b in bad:
        print('FAIL', b)
    rows, outs = read_all()
    print('loot icons check: %d items, %d out%s, %s' % (len(rows), len(outs), ' (packs read)' if a.src else '',
                                                       'OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def cmd_table(a):
    rows, outs, drawn = collect(a.src, log=print)
    bad = table_errors(rows, outs)
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if a.write:
        open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rows, outs))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(rows, drawn))
        print('wrote %s and %s (%d items, %d out)' % (os.path.relpath(TABLE, REPO), os.path.relpath(SUMS, REPO), len(rows),
                                                      len(outs)))
    else:
        sys.stdout.write(table_text(rows, outs))
    return 0


def cmd_ids(a):
    rows = read_table()
    text = ids_text(rows)
    if a.check:
        cur = open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else ''
        print('loot icons ids: %s' % ('current' if cur == text else 'stale (run gen_loot_icons.py ids)'))
        return 0 if cur == text else 1
    open(IDS_LUA, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(IDS_LUA, REPO))
    return 0


# -------------------------------------------------------------------------------------------------------- the pair
def file_md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def dat_flags(od, cat):
    import import_art_things as iat
    return iat.item_flags(dict(flags=FLAGS[cat]), od)


def pictures(rows, src_dirs, sums):
    """{key: picture} rebuilt from the packs, each held to the sums"""
    folders = parse_src(src_dirs)
    found = {}
    for d in folders.values():
        for p in sorted(glob.glob(os.path.join(d, '**', '*.png'), recursive=True)):
            if 'Background' not in os.path.normpath(p).split(os.sep):
                found.setdefault(file_src(p), p)
    import craft_check as cc
    bar = cc.load_bar()
    out = {}
    for r in rows:
        p = found.get(r['src'])
        if p is None:
            raise PackError('%s: no file with src %s in the pack folders' % (r['key'], r['src']))
        pic, _m, _d, _f, _o = craft(load_png(p), r['category'], bar)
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
    rows, outs = read_all(table)
    bad = table_errors(rows, outs) if table == TABLE else []
    if bad:
        raise SystemExit('refused: the table breaks its rules:\n' + '\n'.join(bad))
    drawn = pictures(rows, src_dirs, read_sums(sums))
    od, ospr = Dat(dat), Spr(spr)
    d = od.data
    ours = idt.parse_dat(d, idt.OUR_KINDS)
    if ours['item'][-1].id != expect:
        raise SystemExit('refused: the input has %d items, want %d (pair 107)' % (ours['item'][-1].id, expect))
    newrecs, have, blob = [], {}, bytearray()
    flags_of = {c: dat_flags(od, c) for c in CATEGORIES}
    for r in rows:
        rec = iat.encode_sprite(drawn[r['key']])
        if rec is None:
            raise SystemExit('%s: an empty picture' % r['key'])
        if rec not in have:
            newrecs.append(rec)
            have[rec] = ospr.count + len(newrecs)
        g = dict(gtype=0, w=1, h=1, exact=32, layers=1, px=1, py=1, pz=1, phases=1, anim=None, sprites=(have[rec],))
        blob += flags_of[r['category']] + idt.entry_bytes('item', [], [g])
    end = ours['item'][-1].raw[1]
    out = bytearray(d[:end]) + blob + d[end:]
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
        return ['the pair ends at item %d: the loot icons (%d..) are not in it' % (last, rows[0]['client_id'])], []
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
    print('loot icons live: %d items, %d problems' % (n, len(bad)))
    return 1 if bad else 0


# -------------------------------------------------------------------------------------------------------- sheet
FLOOR = 4526                                         # a grass ground of the base pair (preview only)


def sheet(out, dat, spr, table=TABLE, floor=FLOOR):
    """a contact sheet of every item as the pair draws it: on a floor tile at 1x, and in an item slot at 3x with its name"""
    from PIL import Image, ImageDraw
    from datspr import Dat, Spr
    d, s = Dat(dat), Spr(spr)
    rows = read_table(table)
    ground = Image.fromarray(thing_canvas(d.items[floor - 100], s), 'RGBA')
    cols, sc = 12, 3
    cw, ch = CELL * sc + 16, CELL * sc + 30
    nrow = (len(rows) + cols - 1) // cols
    W = cols * cw + 20
    strip_h = ((len(rows) + 39) // 40) * CELL + 40
    img = Image.new('RGB', (W, strip_h + nrow * ch + 20), (18, 16, 20))
    dr = ImageDraw.Draw(img)
    dr.text((10, 6), 'pair %d loot icons: %d items, 1x on a floor, then 3x in an item slot' % (PAIR, len(rows)), fill=(230, 220, 200))
    for j, r in enumerate(rows):
        x, y = 10 + (j % 40) * CELL, 24 + (j // 40) * CELL
        img.paste(ground, (x, y), ground)
        pic = Image.fromarray(thing_canvas(d.items[r['client_id'] - 100], s), 'RGBA')
        img.paste(pic, (x, y), pic)
    for j, r in enumerate(rows):
        x0, y0 = 10 + (j % cols) * cw, strip_h + (j // cols) * ch
        dr.rectangle([x0 + 2, y0 + 2, x0 + CELL * sc + 10, y0 + CELL * sc + 10], fill=(46, 42, 40), outline=(120, 104, 80))
        dr.rectangle([x0 + 4, y0 + 4, x0 + CELL * sc + 8, y0 + CELL * sc + 8], outline=(20, 18, 16))
        pic = Image.fromarray(thing_canvas(d.items[r['client_id'] - 100], s), 'RGBA').resize((CELL * sc, CELL * sc), Image.NEAREST)
        img.paste(pic, (x0 + 6, y0 + 6), pic)
        dr.text((x0 + 4, y0 + CELL * sc + 13), r['name'][:17], fill=(255, 250, 230))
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
