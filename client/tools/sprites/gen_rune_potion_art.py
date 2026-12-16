#!/usr/bin/env python3
"""Animated rune and potion looks of a purchased 32 px item pack (O846; joins client pair 95): 36 runes and the 12
Everfull potions animate in place.

    python3 -I gen_rune_potion_art.py make DAT SPR --src DIR [--write]   # pair 94: read the pack's GIFs (found by the
                                                  #   digest of the file, never by name), recolour where the table says,
                                                  #   the house rules on every frame; --write writes the sums, else the
                                                  #   sums must be what the pack and the pair give
    python3 -I gen_rune_potion_art.py build DAT SPR OUT_DIR --src DIR    # pair 94 -> OUT_DIR/Tibia.dat, Tibia.spr (pair 95)
    python3 -I gen_rune_potion_art.py live DAT SPR             # the pair holds every look at its item, pixel for pixel
                                                  #   (pair 95); the still form passes as pending while
                                                  #   client_pair.PAIR_ASSETS < 95
    python3 -I gen_rune_potion_art.py preview OUT.mp4 --dat D --spr S   # every look as the built pair draws it, 4x, names
                                                  #   under each (ffmpeg; never committed)
    python3 -I gen_rune_potion_art.py check                    # CI, no pair: table, sums, wire rows and the server's
                                                  #   rune and potion lists agree

Owner 2026-12-03 ("Podemos usar essas runas e pots"): a free 32 x 32 pack of animated items (docs/CREDITS.md). Its licence
allows use and edits in our game and forbids redistributing the files and any machine-learning use, and the repository is
public: no picture of the pack is committed or sent to a service. The table art_import/rune_potion_art.csv names each
source by `src`, the first 12 hex of the sha256 of its GIF file (no file or pack name), and art_import/rune_potion_art.sums
holds the digest of the still of pair 94 and of the frames that replace it.

The picks: every rune the vendors sell (server/data/lib/chaos_rune_supply.lua R.runes, by the element of its name: fields,
bombs, walls and missiles of one element in one colour family) and the 12 Everfull potions (potions_config.lua, health
red, mana blue, spirit purple, the four tiers in rising size). The pack has 32 runes for 36: the four walls that share
the Bastion stone (Pyrewall, Blightwall, Stormwall) and the poison bomb (Blight Seed, from the fire bomb) are recolours
(column `recolor` LO-HI:+D: every pixel of saturation 0.25 or more whose hue lies in LO..HI degrees turns D degrees, the
rest unchanged; the licence allows recolours). The unscribed rune, the support runes and the stock potions keep theirs.

In place: the same client id and the same server item; the flags stay byte for byte (light, stack, use); the entry gets
the GIF's phases (the pack's GIF merges held frames: frames and timing exactly as the pack plays them) and an animator
that runs on its own (async 1, loop 0, start 0), one duration a phase; the pack art is hard alpha already (0 / 255),
checked; colour under a transparent pixel is cleared. New sprite records are appended to the spr, every other entry and
record byte-identical.

Wire bytes: a thing with more than one phase is read with a phase byte, so the server nodes of these items need
FLAG_ANIMATION, but only once the client has pair 95: server/data/items/item_wire_runes.csv (install step `runepotionwire`,
server/tools/install_idle_loops.py --table ... --gate PAIR_RUNE_POTION; check_item_wire.py --table-check reads it too).

Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import colorsys
import csv
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

TABLE = os.path.join(HERE, 'art_import', 'rune_potion_art.csv')
SUMS = os.path.join(HERE, 'art_import', 'rune_potion_art.sums')
WIRE = os.path.join(REPO, 'server', 'data', 'items', 'item_wire_runes.csv')
RUNES_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_rune_supply.lua')
POTIONS_LUA = os.path.join(REPO, 'server', 'data', 'scripts', 'chaos', 'potions_config.lua')
PAIR = 95                                            # client_pair.PAIR_RUNE_POTION
SOURCE_PAIR = 94
SOURCE_DAT_MD5 = 'ab3455ba02c8c68584a1229b52626271'  # pair 94 (client_pair.PAIR_ASSETS_DAT_MD5, client/MANIFEST.md)
CELL = 32
ANIM_HEAD = (1, 0, 0)                                # async, loop forever, start at phase 0
COLUMNS = ('n', 'client_id', 'server_id', 'kind', 'name', 'src', 'recolor', 'frames', 'ms')
SAT_MIN = 0.25
MS_MIN, MS_MAX = 50, 2000


# -------------------------------------------------------------------------------------------------------------- table
def read_table(path=TABLE):
    with open(path, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r['n'], r['client_id'], r['server_id'], r['frames'] = (int(r[k]) for k in ('n', 'client_id', 'server_id', 'frames'))
        r['ms'] = [int(x) for x in r['ms'].split()]
    return rows


def table_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLUMNS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow(dict(r, ms=' '.join(str(x) for x in r['ms'])))
    return buf.getvalue()


def parse_recolor(text):
    """(lo, hi, delta) degrees of a `recolor` cell, or None for an empty one"""
    if not text:
        return None
    m = re.fullmatch(r'(\d{1,3})-(\d{1,3}):([+-]\d{1,3})', text)
    if not m:
        raise ValueError('recolor %r: LO-HI:+D expected' % text)
    lo, hi, d = int(m[1]), int(m[2]), int(m[3])
    if not (0 <= lo < hi <= 360 and -359 <= d <= 359 and d != 0):
        raise ValueError('recolor %r out of range' % text)
    return lo, hi, d


# ------------------------------------------------------------------------------------------------------------ the pack
def file_src(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]


def find_sources(src_dirs):
    """{src: path} of every .gif under the folders"""
    out = {}
    for d in src_dirs:
        for root, _dirs, files in os.walk(d):
            for f in sorted(files):
                if f.lower().endswith('.gif'):
                    p = os.path.join(root, f)
                    out.setdefault(file_src(p), p)
    return out


def gif_frames(path):
    """([RGBA 32 x 32 frames], [ms]) of a GIF as it plays (Pillow composes each frame); colour under alpha 0 cleared"""
    from PIL import Image
    im = Image.open(path)
    frames, ms = [], []
    for i in range(getattr(im, 'n_frames', 1)):
        im.seek(i)
        a = np.array(im.convert('RGBA'), np.uint8)
        a[a[..., 3] == 0] = 0
        frames.append(a)
        ms.append(int(im.info.get('duration', 100)))
    return frames, ms


def recolor(frame, spec):
    """the frame with every pixel of saturation >= SAT_MIN and hue in lo..hi turned by delta degrees"""
    if spec is None:
        return frame
    lo, hi, d = spec
    out = frame.copy()
    ys, xs = np.nonzero(frame[..., 3] > 0)
    for y, x in zip(ys, xs):
        r, g, b = (frame[y, x, :3] / 255.0).tolist()
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if s >= SAT_MIN and lo <= h * 360 <= hi:
            nr, ng, nb = colorsys.hsv_to_rgb(((h * 360 + d) % 360) / 360.0, s, v)
            out[y, x, :3] = [int(round(c * 255)) for c in (nr, ng, nb)]
    return out


def house_rules(frames, ms):
    """problems of a look: 32 x 32 RGBA, hard alpha, not empty, at least two phases that differ, sane timing"""
    bad = []
    if len(frames) < 2 or len(frames) != len(ms):
        bad.append('%d frames, %d durations' % (len(frames), len(ms)))
    for i, f in enumerate(frames):
        if f.shape != (CELL, CELL, 4):
            bad.append('frame %d is %s' % (i, f.shape))
            continue
        if not set(np.unique(f[..., 3]).tolist()) <= {0, 255}:
            bad.append('frame %d: soft alpha' % i)
        if not (f[..., 3] > 0).any():
            bad.append('frame %d empty' % i)
    if frames and all(np.array_equal(frames[0], f) for f in frames[1:]):
        bad.append('every frame the same: nothing moves')
    if any(not MS_MIN <= m <= MS_MAX for m in ms):
        bad.append('a duration outside %d-%d ms: %s' % (MS_MIN, MS_MAX, ms))
    return bad


def digest(frames):
    h = hashlib.sha256()
    for f in frames:
        f = np.ascontiguousarray(f, np.uint8)
        h.update(('%dx%d;' % (f.shape[1], f.shape[0])).encode())
        h.update(f.tobytes())
    return h.hexdigest()


def look(row, sources):
    """(frames, problems) of a table row from the pack"""
    p = sources.get(row['src'])
    if p is None:
        return [], ['item %d: no GIF with src %s in the pack folder' % (row['client_id'], row['src'])]
    frames, ms = gif_frames(p)
    frames = [recolor(f, parse_recolor(row['recolor'])) for f in frames]
    bad = ['item %d: %s' % (row['client_id'], b) for b in house_rules(frames, ms)]
    if len(frames) != row['frames'] or ms != row['ms']:
        bad.append('item %d: the GIF plays %d frames %s, the table says %d %s' % (row['client_id'], len(frames), ms,
                                                                               row['frames'], row['ms']))
    return frames, bad


# ----------------------------------------------------------------------------------------------------------- the pair
def file_md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def open_pair(dat, spr):
    import datspr
    return datspr.Dat(dat), datspr.Spr(spr)


def thing_canvas(t, spr, phase=0):
    from datspr import sprite_index
    a = spr.sprite(t.sprites[sprite_index(t, 0, 0, 0, 0, phase, 0, 0)])
    out = np.zeros((CELL, CELL, 4), np.uint8) if a is None else np.array(a, np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def holds(t):
    if (len(t.groups), t.w, t.h, t.layers, t.px, t.py, t.pz, t.phases) != (1, 1, 1, 1, 1, 1, 1, 1):
        return 'item %d: %dx%d, %d layers, patterns %dx%dx%d, %d phases (a 1x1 still of one of each expected)' % (
            t.id, t.w, t.h, t.layers, t.px, t.py, t.pz, t.phases)
    return None


def read_sums(path=SUMS):
    out = {}
    for ln in open(path, encoding='utf-8'):
        if ln.startswith('#') or not ln.strip():
            continue
        p = ln.split()
        out[int(p[0])] = (p[2], p[4])
    return out


def sums_text(lines):
    head = ('# rune and potion looks of pair %d (O846, gen_rune_potion_art.py make --write on pair %d, dat md5 %s)\n'
            '# client_id: sha256 of the still (pair %d, phase 0) and of the frames that replace it (gen_rune_potion_art.digest)\n'
            % (PAIR, SOURCE_PAIR, SOURCE_DAT_MD5, SOURCE_PAIR))
    return head + ''.join('%d before %s after %s\n' % ln for ln in lines)


def make(dat, spr, src_dirs, table=TABLE, source_md5=SOURCE_DAT_MD5):
    """(sums lines, {cid: frames}, problems) of every row on the source pair"""
    md5 = file_md5(dat)
    if md5 != source_md5:
        raise SystemExit('%s: dat md5 %s, the looks go on pair %d (%s)' % (dat, md5, SOURCE_PAIR, source_md5))
    d, s = open_pair(dat, spr)
    sources = find_sources(src_dirs)
    lines, drawn, bad = [], {}, []
    for r in read_table(table):
        cid = r['client_id']
        t = d.items[cid - 100]
        why = holds(t)
        if why:
            bad.append(why)
            continue
        frames, errs = look(r, sources)
        if errs:
            bad += errs
            continue
        drawn[cid] = frames
        lines.append((cid, digest([thing_canvas(t, s)]), digest(frames)))
    return lines, drawn, bad


def cmd_make(args):
    lines, _drawn, bad = make(args.dat, args.spr, args.src)
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    st = sums_text(lines)
    if args.write:
        open(SUMS, 'w', encoding='utf-8').write(st)
        print('wrote %s (%d lines)' % (SUMS, len(lines)))
        return 0
    stale = open(SUMS, encoding='utf-8').read() != st
    print('make: %d looks pass the house rules; sums %s' % (len(lines), 'STALE (run --write)' if stale else 'current'))
    return 1 if stale else 0


# ------------------------------------------------------------------------------------------------------------ build
def build(dat, spr, out_dir, src_dirs, table=TABLE, sums=SUMS, source_md5=SOURCE_DAT_MD5, log=print):
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    lines, drawn, bad = make(dat, spr, src_dirs, table, source_md5)
    if bad:
        raise SystemExit('the looks do not pass on this pair:\n' + '\n'.join(bad))
    want = read_sums(sums)
    got = {c: (b, a) for c, b, a in lines}
    if want != got:
        diff = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
        raise SystemExit('the looks differ from %s: %s' % (sums, diff[:8]))
    rows = {r['client_id']: r for r in read_table(table)}
    od, ospr = Dat(dat), Spr(spr)
    d = od.data
    ours = idt.parse_dat(d, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    newrecs, have, entries = [], {}, {}
    for cid in sorted(drawn):
        t = items[cid]
        if idt.entry_bytes('item', t.flags, t.groups) != d[t.raw[0]:t.raw[1]] or len(t.groups) != 1:
            raise SystemExit('item %d: one group that round-trips is expected; refusing' % cid)
        sids = []
        for cell in drawn[cid]:
            rec = iat.encode_sprite(cell)
            if rec is None:
                raise SystemExit('item %d: an empty frame' % cid)
            if rec not in have:
                newrecs.append(rec)
                have[rec] = ospr.count + len(newrecs)
            sids.append(have[rec])
        n = len(sids)
        durs = tuple(x for m in rows[cid]['ms'] for x in (m, m))
        g = dict(gtype=0, w=1, h=1, exact=32, layers=1, px=1, py=1, pz=1, phases=n, anim=(ANIM_HEAD, durs),
                 sprites=tuple(sids))
        entries[cid] = (t.raw, idt.entry_bytes('item', t.flags, [g]))
    out = bytearray()
    pos = 0
    for cid in sorted(entries, key=lambda c: entries[c][0][0]):
        (a, b), e = entries[cid]
        out += d[pos:a] + e
        pos = b
    out += d[pos:]
    os.makedirs(out_dir, exist_ok=True)
    dat_path, spr_path = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    with open(dat_path, 'wb') as f:
        f.write(out)
    idt.write_spr(spr_path, ospr.signature, ospr.m, ospr.count, newrecs)
    md, ms_ = Dat(dat_path), Spr(spr_path)
    assert md.counts == od.counts and ms_.count == ospr.count + len(newrecs)
    nt = idt.parse_dat(bytes(out), idt.OUR_KINDS)
    same = 0
    for cat in idt.CATS:
        assert len(nt[cat]) == len(ours[cat])
        for to, tn in zip(ours[cat], nt[cat]):
            if cat == 'item' and to.id in entries:
                assert tn.flags == to.flags, 'item %d: flags changed' % to.id
                continue
            assert bytes(out[tn.raw[0]:tn.raw[1]]) == d[to.raw[0]:to.raw[1]], (cat, to.id, 'entry changed')
            same += 1
    log('wrote %s (%s bytes, md5 %s), %s (%s bytes; %d sprite records appended, %d to %d); %d items animated in '
        'place, %d entries byte-identical' % (dat_path, f'{len(out):,}', hashlib.md5(out).hexdigest(), spr_path,
                                              f'{os.path.getsize(spr_path):,}', len(newrecs), ospr.count,
                                              ospr.count + len(newrecs), len(entries), same))
    probs, _pend = live(dat_path, spr_path, table, sums, pending_ok=False)
    if probs:
        raise SystemExit('live on the output:\n' + '\n'.join(probs))
    return dat_path, spr_path


# ------------------------------------------------------------------------------------------------------------- live
def live(dat, spr, table=TABLE, sums=SUMS, pending_ok=None):
    """(problems, pending items): every row's item in its animated form, pixel for pixel; the still form (one phase,
    the sums' `before` digest) counts as pending while pending_ok (default: client_pair.PAIR_ASSETS < PAIR)"""
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    d, s = open_pair(dat, spr)
    want = read_sums(sums)
    bad, pend = [], []
    import fix_fx_p122                  # O1034: an item in its fixed form of pair 122 is held by fix_fx_p122.py live
    fixed = fix_fx_p122.fixed_items(dat, spr)
    for r in read_table(table):
        cid = r['client_id']
        if not 100 <= cid < 100 + len(d.items):
            bad.append('item %d is not in the pair' % cid)
            continue
        if cid in fixed:
            continue
        t = d.items[cid - 100]
        before, after = want.get(cid, ('', ''))
        if t.phases == 1:
            if digest([thing_canvas(t, s)]) != before:
                bad.append('item %d: one phase and not the pair %d still' % (cid, SOURCE_PAIR))
            elif pending_ok:
                pend.append(cid)
            else:
                bad.append('item %d still has its one phase (pair %d form): the look is not in this pair' % (cid, SOURCE_PAIR))
            continue
        n = r['frames']
        if (len(t.groups), t.w, t.h, t.layers, t.px, t.py, t.pz, t.phases) != (1, 1, 1, 1, 1, 1, 1, n):
            bad.append('item %d: %dx%d, %d phases; the look is 1x1 of %d' % (cid, t.w, t.h, t.phases, n))
            continue
        durs = tuple(x for m in r['ms'] for x in (m, m))
        if t.anim is None or tuple(t.anim[:3]) != ANIM_HEAD or tuple(t.anim[3]) != durs:
            bad.append('item %d: animator %s, want %s and the table durations' % (cid, t.anim and t.anim[:3], ANIM_HEAD))
        if digest([thing_canvas(t, s, ph) for ph in range(n)]) != after:
            bad.append('item %d: the frames differ from the sums' % cid)
    return bad, pend


def cmd_live(args):
    bad, pend = live(args.dat, args.spr)
    for b in bad:
        print('FAIL', b)
    n = len(read_table())
    if pend and not bad:
        print('live: %d of %d items still in the pair %d form: pending (client_pair.PAIR_ASSETS < %d)' % (
            len(pend), n, SOURCE_PAIR, PAIR))
    print('live: %d items, %d problems' % (n, len(bad)))
    return 1 if bad else 0


# ---------------------------------------------------------------------------------------------------------- preview
def preview(out, dat, spr, table=TABLE, scale=4, tick=30, seconds=6):
    """an MP4 of every look as the pair draws it, the pair's own timing, names under each (never committed)"""
    from PIL import Image, ImageDraw
    d, s = open_pair(dat, spr)
    rows = read_table(table)
    cols, cw, ch = 8, CELL * scale + 24, CELL * scale + 30
    rws = (len(rows) + cols - 1) // cols
    W, H = cols * cw, rws * ch
    W, H = W + W % 2, H + H % 2
    looks = []
    for r in rows:
        t = d.items[r['client_id'] - 100]
        fr = [thing_canvas(t, s, ph) for ph in range(t.phases)]
        ms = list(r['ms']) if t.phases == len(r['ms']) else [1000] * t.phases
        looks.append((r, fr, ms))
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(seconds * 1000 // tick):
            now = k * tick
            img = Image.new('RGB', (W, H), (24, 22, 28))
            dr = ImageDraw.Draw(img)
            for i, (r, fr, ms) in enumerate(looks):
                total, at, ph = sum(ms), now % sum(ms), 0
                while at >= ms[ph]:
                    at -= ms[ph]
                    ph += 1
                x0, y0 = (i % cols) * cw + 12, (i // cols) * ch + 4
                pic = Image.fromarray(fr[ph], 'RGBA').resize((CELL * scale, CELL * scale), Image.NEAREST)
                img.paste(pic, (x0, y0), pic)
                dr.text((x0, y0 + CELL * scale + 2), r['name'][:22], fill=(220, 210, 190))
            img.save(os.path.join(tmp, 'f%05d.png' % k))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(1000 // tick), '-i',
                        os.path.join(tmp, 'f%05d.png'), '-vf', 'scale=-2:720,format=yuv420p', '-crf', '30', '-an', out],
                       check=True)
    print('wrote', out)


# ------------------------------------------------------------------------------------------------------------ check
def lua_runes(path=RUNES_LUA):
    """{server id: name} of R.runes"""
    text = open(path, encoding='utf-8').read()
    block = text[text.index('R.runes = {'):]
    block = block[:block.index('\n}')]
    return {int(m[1]): m[2] for m in re.finditer(r'\{id = (\d+), name = "([^"]+)"', block)}


def lua_potions(path=POTIONS_LUA):
    """{server id: (client id, name)} of the Everfull potions"""
    text = open(path, encoding='utf-8').read()
    return {int(m[1]): (int(m[2]), m[3]) for m in re.finditer(
        r'\{key = "\w+", id = (\d+), sourceId = \d+, clientId = (\d+), article = "\w+", name = "([^"]+)"', text)}


def wire_rows(path=WIRE):
    with open(path, newline='') as fh:
        return list(csv.DictReader(fh))


def check(table=TABLE, sums=SUMS, wire=WIRE, runes=None, potions=None):
    """problems of the committed files, without a pair"""
    bad = []
    rows = read_table(table)
    runes = lua_runes() if runes is None else runes
    potions = lua_potions() if potions is None else potions
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    for key in ('client_id', 'server_id'):
        if len({r[key] for r in rows}) != len(rows):
            bad.append('a %s twice' % key)
    srcs = {}
    for r in rows:
        cid, sid = r['client_id'], r['server_id']
        if r['kind'] == 'rune':
            if runes.get(sid) != r['name']:
                bad.append('item %d: server %d is %r in chaos_rune_supply.lua, the table says %r' % (cid, sid, runes.get(sid), r['name']))
        elif r['kind'] == 'potion':
            if potions.get(sid) != (cid, r['name']):
                bad.append('item %d: server %d is %s in potions_config.lua, the table says %s' % (cid, sid, potions.get(sid), (cid, r['name'])))
        else:
            bad.append('item %d: kind %r' % (cid, r['kind']))
        if not re.fullmatch(r'[0-9a-f]{12}', r['src']):
            bad.append('item %d: src %r (12 hex of the sha256 of the GIF file)' % (cid, r['src']))
        try:
            spec = parse_recolor(r['recolor'])
        except ValueError as e:
            bad.append('item %d: %s' % (cid, e))
            spec = None
        srcs.setdefault((r['src'], spec), []).append(cid)
        if len(r['ms']) != r['frames'] or r['frames'] < 2 or any(not MS_MIN <= m <= MS_MAX for m in r['ms']):
            bad.append('item %d: %d frames, durations %s' % (cid, r['frames'], r['ms']))
    for (src, spec), cids in sorted(srcs.items(), key=lambda kv: kv[1]):
        if len(cids) > 1:
            bad.append('items %s wear the same look (src %s, recolor %s): one look an item' % (cids, src, spec))
    sold = set(runes)
    missing = sorted(sold - {r['server_id'] for r in rows if r['kind'] == 'rune'})
    if missing:
        bad.append('runes the vendors sell with no look: %s' % missing)
    missing = sorted(set(potions) - {r['server_id'] for r in rows if r['kind'] == 'potion'})
    if missing:
        bad.append('Everfull potions with no look: %s' % missing)
    want = read_sums(sums)
    if sorted(want) != sorted(r['client_id'] for r in rows):
        bad.append('sums name %s, the table %s' % (sorted(want), sorted(r['client_id'] for r in rows)))
    wired = {}
    for w in wire_rows(wire):
        wired[int(w['client'])] = w
        if w['animation'] != '1' or w['group'] != '':
            bad.append('%s server %s: animation %s group %r (1 and empty: the looks have phases)'
                       % (os.path.basename(wire), w['server'], w['animation'], w['group']))
    for r in rows:
        w = wired.get(r['client_id'])
        if w is None or int(w['server']) != r['server_id']:
            bad.append('item %d: no row server %d in %s (the phase byte)' % (r['client_id'], r['server_id'], os.path.basename(wire)))
    extra = sorted(set(wired) - {r['client_id'] for r in rows})
    if extra:
        bad.append('%s names client ids without a look: %s' % (os.path.basename(wire), extra))
    return bad


def cmd_check(_args):
    bad = check()
    for b in bad:
        print('FAIL', b)
    print('check: %d looks, %d problems' % (len(read_table()), len(bad)))
    return 1 if bad else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make')
    m.add_argument('dat')
    m.add_argument('spr')
    m.add_argument('--src', nargs='+', required=True)
    m.add_argument('--write', action='store_true')
    b = sub.add_parser('build')
    b.add_argument('dat')
    b.add_argument('spr')
    b.add_argument('out_dir')
    b.add_argument('--src', nargs='+', required=True)
    lv = sub.add_parser('live')
    lv.add_argument('dat')
    lv.add_argument('spr')
    pv = sub.add_parser('preview')
    pv.add_argument('out')
    pv.add_argument('--dat', required=True)
    pv.add_argument('--spr', required=True)
    sub.add_parser('check')
    a = p.parse_args(argv)
    if a.cmd == 'make':
        return cmd_make(a)
    if a.cmd == 'build':
        build(a.dat, a.spr, a.out_dir, a.src)
        return 0
    if a.cmd == 'live':
        return cmd_live(a)
    if a.cmd == 'preview':
        preview(a.out, a.dat, a.spr)
        return 0
    return cmd_check(a)


if __name__ == '__main__':
    sys.exit(main())
