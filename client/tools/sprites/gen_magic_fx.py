#!/usr/bin/env python3
"""Thirteen effects of a free magic effect pack appended to pair 107 (O908; client pair 108).

    python3 -I gen_magic_fx.py build DAT SPR OUT_DIR --src DIR            # pair 107 -> OUT_DIR (Tibia.dat, Tibia.spr; the cut
                                                                          # strips live in a temp folder only)
    python3 -I gen_magic_fx.py build DAT SPR OUT_DIR --src DIR --write    # also writes the table and the sums
    python3 -I gen_magic_fx.py check          # CI, no art, no pair: table rules, sums, ids file, tags, HD rows agree
    python3 -I gen_magic_fx.py ids [--check]  # server/data/lib/chaos_magic_fx_ids.lua, the tags of
                                              # server/data/spells/spell_fx_elements.csv, the keep rows of art_import/hd_fx_map.csv
    python3 -I gen_magic_fx.py live DAT SPR   # the pair holds every effect at its id, pixel for pixel (pending while
                                              # client_pair.PAIR_ASSETS < 108)
    python3 -I gen_magic_fx.py preview OUT.mp4 --dat D --spr S   # every effect at game size on a pair floor (ffmpeg; never
                                              # committed)

Owner 2026-12-06 (O908): the best of a free magic effect pack of one vendor (docs/CREDITS.md names it; this file does not). The
licence allows commercial game use and edits; it forbids passing the source files on, shipping them so a player can save the art,
and any AI training or development. So no picture is in the repository: committed are this script, the table
art_import/magic_fx.csv (one row per effect: our name, src = 12 hex of the sha256 of each frame file in order, the cut) and
art_import/magic_fx.sums (the digest of every built strip). The frames are read by this local script only; nothing is sent to any
service or fed to a style learner. The shipped client should carry this art in the encrypted pair (O827, O904).

Picks (PICKS): the explosion, the sun strike, the rising spikes, the fire burst and its flame loop, the four fire wall loops, the
golden hand of gold sparkles, two lightnings and the dark spiral. The ball animation and the icons are not used. The pack draws
at the game's own pixel size (no frame set is an upscale), so nothing is scaled; its frames are already hard alpha.

The cut (the house rules, the O733 rules of gen_wst_more_fx.py):
  alpha     0 / 144 / 255 (LO, HI of gen_spellcraft3_fx.py; the pack has 0 / 255), lone pixels removed (anim_fixes.isolated_px)
  colour    the pack's ramps are flat: the O887 colour map (craft_fix.tone: darks cool, lights warm, saturated colours kept)
  frames    in the pack's order, MS ms each; empty frames dropped; a one-shot whose last frame still holds more than END_SHARE
            of its peak art gets a blank last phase (it ends empty); a loop closes (the jump back to frame 0 at most
            LOOP_RATIO x the mean step)
  place     the O917 feet rule of fx_feet.py (owner 2026-12-07: the effect stands at the player's feet, the art unchanged):
            centre: the art's alpha centre of all frames on the tile middle (16, 16), an effect of the air; ground: the
            foot (centroid of the lowest 12% of the mass) on the body's feet FEET (16.5, 20); floor: the alpha centre on
            FEET (a ring on the floor); line: the centre x and the floor line on FEET (a sweeping effect). The canvas
            follows the art; dx, dy is the send offset (a row of fx_send_offsets_extra.csv gated at pair 115)
  out       a dither mesh (clean_pack_dither.mesh_mask, MESH_PX), art cut by the pack frame (EDGE_RUN px on its border, not
            for the FULL_FRAME firewalls), more than MAX_TILES tiles a side
The craft bar of an effect (craft_check kind `effect`) is printed by `build`; it is a hint, not a gate (three of the loops are
three frames, under the bar's phases band, as the pack draws them).

Input pair: pair 107 only (dat md5 IN_MD5, 9,267 effects, 363 missiles). New effects 9268.. dense, in table order; no missile.
Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import csv
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'magic_fx.csv')
SUMS = os.path.join(ART, 'magic_fx.sums')
SPEC_OLD = os.path.join(ART, 'magic_fx.pair108.csv')     # the form pairs 108-114 hold (O917: `live` takes it while pending)
SUMS_OLD = os.path.join(ART, 'magic_fx.pair108.sums')
HD_MAP = os.path.join(ART, 'hd_fx_map.csv')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_magic_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
EXTRA = os.path.join(HERE, 'pair_fixes', 'fx_send_offsets_extra.csv')     # O917: the send offsets of every send
OFFSETS = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_fx_send_offsets.lua')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

IN_MD5 = 'f74a77062a88ed78abebb1f0c0c87dbd'     # client_pair.PAIR_ASSETS_DAT_MD5 of pair 107
NEED_EFFECTS, NEED_MISSILES = 9267, 363
FIRST = NEED_EFFECTS + 1
PAIR = 108                                      # client_pair.PAIR_FREE_PACKS
FEET_PAIR = 115                                 # fx_feet.PAIR: the O917 form (client_pair.PAIR_FX_FEET)
PREFIX = 'mx_'
MS = 100
LO, HI, GLOW = 0.22, 0.6, 144
END_SHARE = 0.3
LOOP_RATIO = 2.5
MESH_PX = 100
EDGE_RUN = 8
MAX_TILES = 6
PLACES = ('centre', 'ground', 'floor', 'line', 'retired')     # fx_feet.PLACES (O917)
# O917 follow-up (owner 2026-12-07, "pode tirar esses efeitos de fogo, ficaram bem ruins"): the six fire effects of the
# pack are out. Their art stays in the pair at its ids in the pair 108 form (pairs are append-only), unmoved by pair 115;
# the ids file lists them under `retired` only, so ChaosMagicFx cannot send them; no tag, no send offset row. Nothing sent
# them before (no spell or system was wired to them), so no caller goes back to another effect.
RETIRED = ('mx_fire_burst', 'mx_fire_loop', 'mx_firewall_1', 'mx_firewall_2', 'mx_firewall_3', 'mx_firewall_4')
FULL_FRAME = ('mx_firewall_1', 'mx_firewall_2', 'mx_firewall_3', 'mx_firewall_4')   # fill their 64 px pack frame
TAGS_ALL = ('fire', 'ice', 'energy', 'earth', 'holy', 'death', 'any')
HD_REASON = 'O908: a free pack effect keeps its pixel art'

# (name, pack folder, frame files in order, loop, place, element tag, what it is for)
PICKS = [
    ('mx_explosion', 'Explosion', ['Explosion%d' % i for i in range(1, 10)], 0, 'centre', 'fire', 'a burst of fire and smoke'),
    ('mx_sun_strike', 'Sun_strike', ['Sun_strike%d' % i for i in (1, 2, 3, 5, 6, 7, 8)], 0, 'centre', 'fire',
     'a flare that opens into a burning ring'),
    ('mx_spikes', 'Spikes', ['Spikes%d' % i for i in range(1, 12)], 0, 'ground', 'earth', 'stone spikes rise and crumble'),
    ('mx_fire_burst', 'Fire', ['Fire%d' % i for i in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11)], 0, 'retired', 'fire',
     'a flame that flares up and dies'),
    ('mx_fire_loop', 'Fire', ['Fire4_cycle%d' % i for i in range(1, 5)], 1, 'retired', 'fire', 'a flame that keeps burning'),
    ('mx_firewall_1', 'Firewall', ['Firewall1_%d' % i for i in range(1, 4)], 1, 'retired', 'fire', 'a wall of fire, first look'),
    ('mx_firewall_2', 'Firewall', ['Firewall2_%d' % i for i in range(1, 4)], 1, 'retired', 'fire', 'a wall of fire, second look'),
    ('mx_firewall_3', 'Firewall', ['Firewall3_%d' % i for i in range(1, 4)], 1, 'retired', 'fire', 'a wall of fire, third look'),
    ('mx_firewall_4', 'Firewall', ['Firewall4_%d' % i for i in range(1, 4)], 1, 'retired', 'fire', 'a wall of fire, fourth look'),
    ('mx_midas', 'Midas_hand', ['Midas%d' % i for i in range(1, 9)], 0, 'centre', 'holy', 'a golden sweep that bursts into sparkles'),
    ('mx_lightning_arc', 'Lightning1', ['Lightning1_%d' % i for i in range(1, 13)], 0, 'centre', 'energy',
     'a crackling arc of lightning'),
    ('mx_lightning_strike', 'Lightning2', ['Lightning2_%d' % i for i in range(1, 11)], 0, 'ground', 'energy',
     'a bolt that strikes the floor'),
    ('mx_spiral', 'Spiral', ['Spiral%d' % i for i in range(1, 4)], 1, 'centre', 'death', 'a dark vortex that turns'),
]
FIELDS = ['kind', 'id', 'name', 'folder', 'frames', 'src', 'loop', 'place', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'mx', 'my',
          'tag', 'lone', 'craft', 'note']
STATIC = ['name', 'folder', 'loop', 'place', 'tag', 'note']


# ----------------------------------------------------------------------------------------------------- the art
def sha12(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def quant(f):
    import numpy as np
    out = f.copy()
    a = f[..., 3].astype(np.int32)
    out[..., 3] = np.where(a >= int(round(HI * 255)), 255, np.where(a >= int(round(LO * 255)), GLOW, 0)).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def clean(f):
    """-> (frame, lone pixels removed): the alpha levels, the lone pixels, the colour map"""
    import anim_fixes as AF
    import craft_fix as F
    q = quant(f)
    iso = AF.isolated_px(q)
    n = int(iso.sum())
    if n:
        q[iso] = 0
    return F.tone(q), n


def find_frames(src):
    """{folder/stem: path} of the PNG files under src"""
    out = {}
    for base, _dirs, files in os.walk(src):
        for f in sorted(files):
            if f.lower().endswith('.png'):
                out.setdefault(os.path.basename(base) + '/' + f[:-4], os.path.join(base, f))
    return out


def edge_run(f):
    import numpy as np
    a = f[..., 3] > 0
    best = 0
    for line in (a[0, :], a[-1, :], a[:, 0], a[:, -1]):
        if line.any():
            d = np.diff(np.concatenate([[0], line.astype(np.int8), [0]]))
            best = max(best, int((np.nonzero(d == -1)[0] - np.nonzero(d == 1)[0]).max()))
    return best


def step(a, b):
    import numpy as np
    u = (a[..., 3] > 0) | (b[..., 3] > 0)
    if not u.any():
        return 0.0
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2) > 12
    return float((d & u).sum() / u.sum())


def loop_ratio(frames):
    steps = [step(frames[i - 1], frames[i]) for i in range(1, len(frames))]
    m = sum(steps) / len(steps) if steps else 0
    return step(frames[-1], frames[0]) / max(1e-6, m)


def offset(frames, place):
    """(ox, oy): where the frame's corner goes, from the target tile's corner: the O917 feet rule of fx_feet.py"""
    import fx_feet
    return fx_feet.offset(frames, place)


def build_effect(pick, paths):
    """-> (row, strip uint8) of one pick, or raises AssertionError with the reason it is out"""
    import numpy as np
    import clean_pack_dither as cpd
    import gen_pack27_fx as G
    from PIL import Image
    name, folder, files, loop, place, tag, note = pick
    raw = [np.asarray(Image.open(paths[folder + '/' + f]).convert('RGBA')) for f in files]
    fr, lone = [], 0
    for a in raw:
        c, n = clean(a)
        fr.append(c)
        lone += n
    fr = [f for f in fr if f[..., 3].any()]
    assert fr, (name, 'no art')
    if name not in FULL_FRAME:
        assert max(edge_run(f) for f in fr) < EDGE_RUN, (name, 'clipped by the pack frame')
    assert sum(int(cpd.mesh_mask(f).sum()) for f in fr) < MESH_PX, (name, 'mesh')
    if loop and len(fr) >= 4:
        assert loop_ratio(fr) <= LOOP_RATIO, (name, 'the loop does not close')
    if place == 'retired':                    # O917: out, its art where pair 108 put it
        o = {r['name']: r for r in read_spec(SPEC_OLD)}[name]
        ox, oy = int(o['mx']), int(o['my'])
    else:
        ox, oy = offset(fr, place)
    left, top, right, bottom = G.bbox_tiles(fr, (0, 0), (ox, oy))
    w, h = left + 1 + right, top + 1 + bottom
    assert w <= MAX_TILES and h <= MAX_TILES, (name, 'too big', w, h)
    placed = [G.place(f, (0, 0), (ox, oy), left, top, w, h, name) for f in fr]
    peak = max(int((f[..., 3] > 0).sum()) for f in fr)
    if not loop and (fr[-1][..., 3] > 0).sum() > END_SHARE * peak:
        placed.append(np.zeros_like(placed[0]))
    strip = np.concatenate(placed, axis=1)
    import craft_fix as F
    off = F.rows_off(placed, 'effect', ms=MS)
    row = dict(kind='effect', name=name, folder=folder, frames=len(files),
               src=' '.join(sha12(paths[folder + '/' + f]) for f in files), loop=loop, place=place, w=w, h=h,
               phases=len(placed), ms=MS, dx=right, dy=bottom, mx=ox, my=oy, tag=tag, lone=lone,
               craft=' '.join(m for m, *_ in off), note=note)
    return row, strip


def digest(strip):
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(strip).tobytes() + repr(strip.shape).encode()).hexdigest()


def build_rows(src):
    paths = find_frames(src)
    out = []
    for i, p in enumerate(PICKS):
        miss = [f for f in p[2] if p[1] + '/' + f not in paths]
        if miss:
            sys.exit('%s: frames %s not found under %s' % (p[0], ', '.join(miss[:3]), src))
        try:
            row, strip = build_effect(p, paths)
        except AssertionError as e:
            sys.exit('refused: %s' % ' '.join(str(x) for x in e.args[0]) if e.args and isinstance(e.args[0], tuple) else
                     'refused: %s' % e)
        row['id'] = FIRST + i
        out.append((row, strip))
    return out


# ----------------------------------------------------------------------------------------------------- table
def spec_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows([{k: r[k] for k in FIELDS} for r in rows])
    n = len(rows)
    w.writerow(dict(kind='total', id=n, name='effects_%d_%d' % (FIRST, FIRST + n - 1)))
    return buf.getvalue()


def sums_text(pairs):
    return ''.join('%s  %s\n' % (digest(s), r['name']) for r, s in pairs)


def read_spec(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return [r for r in csv.DictReader(fh) if r['kind'] == 'effect']


def read_total(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return [int(r['id']) for r in csv.DictReader(fh) if r['kind'] == 'total']


def read_sums(path=None):
    return dict(l.strip().split('  ', 1)[::-1] for l in open(path or SUMS) if l.strip())


def table_errors(rows):
    errs = []
    if [int(r['id']) for r in rows] != list(range(FIRST, FIRST + len(rows))):
        errs.append('effect ids are not %d.. in order' % FIRST)
    want = [[str(x) for x in (p[0], p[1], p[3], p[4], p[5], p[6])] for p in PICKS]
    if [[r[k] for k in STATIC] for r in rows] != want:
        errs.append('the table does not list the picks of the script in order')
    for r in rows:
        srcs = r['src'].split()
        if len(srcs) != int(r['frames']) or any(not re.fullmatch(r'[0-9a-f]{12}', s) for s in srcs):
            errs.append('%s: src is one 12 hex digest a frame file' % r['name'])
        w, h, dx, dy, ph, ms = (int(r[k]) for k in ('w', 'h', 'dx', 'dy', 'phases', 'ms'))
        if not (1 <= w <= MAX_TILES and 1 <= h <= MAX_TILES and 0 <= dx < w and 0 <= dy < h):
            errs.append('%s: size or offset' % r['name'])
        if ms != MS or not 1 <= ph <= int(r['frames']) + 1 or (r['loop'] == '1' and ph > int(r['frames'])):
            errs.append('%s: phases or ms' % r['name'])
        if r['place'] not in PLACES or r['tag'] not in TAGS_ALL or not r['name'].startswith(PREFIX):
            errs.append('%s: place, tag or name' % r['name'])
    return errs


def dat_md5(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def import_spec(path, strips, pairs):
    from PIL import Image
    import numpy as np
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for r, s in pairs:
            f = os.path.join(strips, r['name'] + '.png')
            Image.fromarray(np.ascontiguousarray(s)).save(f, optimize=False)
            w.writerow(['', 'effect', r['name'], f, r['w'], r['h'], r['phases'], r['ms'], r['dx'], r['dy'], r['folder'],
                        'soft', '', '', ''])


def build(dat, spr, out, src, write):
    from datspr import Dat
    d = Dat(dat)
    if dat_md5(dat) != IN_MD5 or len(d.effects) != NEED_EFFECTS or len(d.missiles) != NEED_MISSILES:
        sys.exit('refused: the input pair is not pair 107 (dat md5 %s, %d effects, %d missiles; this step needs md5 %s with %d '
                 'effects and %d missiles)' % (dat_md5(dat), len(d.effects), len(d.missiles), IN_MD5, NEED_EFFECTS,
                                               NEED_MISSILES))
    del d
    pairs = build_rows(src)
    rows = [r for r, _ in pairs]
    errs = table_errors([{k: str(v) for k, v in r.items()} for r in rows])
    if errs:
        sys.exit('\n'.join(errs))
    for r in rows:
        print('  %-20s %d %dx%d %2d phases  craft rows off: %s' % (r['name'], r['id'], r['w'], r['h'], r['phases'],
                                                                   r['craft'] or 'none'))
    texts = {SPEC: spec_text(rows), SUMS: sums_text(pairs)}
    if write:
        for p, t in texts.items():
            open(p, 'w', newline='', encoding='utf-8').write(t)
            print('wrote', os.path.relpath(p, ROOT))
    else:
        bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='', encoding='utf-8').read() != t]
        if bad:
            sys.exit('the frames do not give the committed %s (run with --write after a wanted change)' % ', '.join(
                os.path.relpath(p, ROOT) for p in bad))
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as strips:                          # the cut art never stays on disk
        spec = os.path.join(strips, 'import.csv')
        import_spec(spec, strips, pairs)
        cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir',
               out, '--spec', spec, '--expect-first-effect', str(FIRST), '--keep-donor-names', '--wide-missiles']
        if subprocess.run(cmd).returncode:
            sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):                # this step's ids come from the table
        p = os.path.join(out, f)
        if os.path.exists(p):
            os.remove(p)
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


# ----------------------------------------------------------------------------------------------------- server files
def total_ms(r):
    return int(r['ms']) * int(r['phases'])


def lua_text(rows):
    n = len(rows)
    L = ['-- GENERATED by client/tools/sprites/gen_magic_fx.py from art_import/magic_fx.csv (O908). Do not edit by hand.',
         '-- Effects of a free magic effect pack (docs/CREDITS.md), drawn by client pair %d: %d effects at the ids %d..%d.' % (
             PAIR, n, FIRST, FIRST + n - 1),
         '-- dx, dy: the send offset (the bottom-right tile of the art is the target tile + dx, dy); ms: the whole play (one',
         '-- loop for a loop); el: the element tag; loop: it plays as long as it is sent again. Sent only through',
         '-- data/lib/chaos_magic_fx.lua, which sends nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosMagicFxIds = {',
         '\tpair = %d, first = %d, count = %d,' % (PAIR, FIRST, n),
         '\t-- O917: dx, dy are the pair %d form (art at the feet), sent by data/lib/chaos_fx_send_offsets.lua with every send of the' % FEET_PAIR,
         '\t-- id from that pair on; dx0, dy0 the form before (%s), which the lib adds itself below pair %d.' % (
             os.path.basename(SPEC_OLD), FEET_PAIR),
         '\tfeetPair = %d,' % FEET_PAIR,
         '\t-- O917 follow-up: out (owner 2026-12-07); their art stays in the pair at these ids, never sent',
         '\tretired = {%s},' % ', '.join('%s = %s' % (r['name'], r['id']) for r in rows if r['place'] == 'retired'),
         '\teffects = {']
    old = {r['name']: r for r in read_spec(SPEC_OLD)}
    for r in rows:
        if r['place'] == 'retired':
            continue
        o = old[r['name']]
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, dx0 = %s, dy0 = %s, ms = %d, el = "%s", loop = %s},  -- %s' % (
            r['name'], r['id'], r['dx'], r['dy'], o['dx'], o['dy'], total_ms(r), r['tag'], 'true' if r['loop'] == '1' else 'false',
            r['note']))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows):
    with open(TAGS, encoding='utf-8', newline='') as fh:
        keep = [l for l in fh.read().splitlines() if not (l.split(',')[1:2] and l.split(',')[1].startswith(PREFIX))]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['tag']) for r in rows if r['place'] != 'retired']
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def hd_text(rows):
    with open(HD_MAP, encoding='utf-8', newline='') as fh:
        lines = fh.read().splitlines()
    head, body = lines[0], [l for l in lines[1:] if not l.split(',')[8:9] == [HD_REASON]]
    mine = ['effect,%s,keep,%d,%d,0,0,normal,%s,%s/%s %sx%spx %sf' % (
        r['id'], max(1, min(8, max(int(r['w']), int(r['h'])))), total_ms(r), HD_REASON, r['tag'], r['place'],
        int(r['w']) * 32, int(r['h']) * 32, r['phases']) for r in rows]
    order = {'effect': 0, 'missile': 1}
    allr = body + mine
    allr.sort(key=lambda l: (order[l.split(',')[0]], int(l.split(',')[1])))
    return '\n'.join([head] + allr) + '\n'


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    import fx_feet
    ex = fx_feet.extra_text(sys.modules[__name__], rows)
    want = {LUA: lua_text(rows), TAGS: tags_text(rows), HD_MAP: hd_text(rows), EXTRA: ex, OFFSETS: fx_feet.offsets_text(ex)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_magic_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the vendor's name and the pack's title, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ('craft' + 'pix', 'magic' + ' sprite effects', 'magic' + '_effects')


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    errs = table_errors(rows)
    if not rows or read_total() != [len(rows)]:
        errs.append('magic_fx.csv: no rows, or the total row does not record the %d effects' % len(rows))
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('magic_fx.sums does not list the table names in order')
    for p in (SPEC, SUMS, LUA, os.path.abspath(__file__)):
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs:
        print(e)
    bad = ids(True) if rows else 1
    print('magic fx: %d effects %d..%d, %s' % (len(rows), FIRST, FIRST + len(rows) - 1, 'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def render(t, spr, ph):
    import numpy as np
    from import_vfx import render_back
    back = render_back(t, spr, 1)
    strip = np.concatenate([back[(f, 0, 0, 0)] for f in range(ph)], axis=1).copy()
    strip[strip[..., 3] == 0] = 0
    return strip


def live(dat_path, spr_path, pending_ok=None, old_ok=None):
    """the pair holds each effect at its id: size, phases, durations and the pixels of the sums. A pair that ends at effect
    9267 is pending while client_pair.PAIR_ASSETS < PAIR"""
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    if old_ok is None:
        import client_pair
        old_ok = client_pair.PAIR_ASSETS < FEET_PAIR
    dat = Dat(dat_path)
    rows = read_spec()
    n = len(rows)
    if len(dat.effects) == NEED_EFFECTS and pending_ok:
        print('magic fx live: pending (pair %d, the pair ends at effect %d)' % (PAIR, NEED_EFFECTS))
        return 0
    spr = Spr(spr_path)
    sums = read_sums()
    old, olds, n_old = {r['name']: r for r in read_spec(SPEC_OLD)}, read_sums(SUMS_OLD), 0
    errs = []
    if len(dat.effects) < FIRST + n - 1:
        errs.append('the pair has %d effects' % len(dat.effects))
    for r in rows if not errs else []:
        t = dat.effects[int(r['id']) - 1]
        o = old[r['name']]
        if old_ok and (t.w, t.h, t.phases) == (int(o['w']), int(o['h']), int(o['phases'])) and \
                digest(render(t, spr, t.phases)) == olds.get(r['name']) != sums.get(r['name']):
            r, sums_r = o, olds                             # the form before O917, pending until FEET_PAIR
            n_old += 1
        else:
            sums_r = sums
        ph, w, h = int(r['phases']), int(r['w']), int(r['h'])
        if (t.w, t.h, t.phases) != (w, h, ph):
            errs.append('%s: size or phases differ at %s' % (r['name'], r['id']))
            continue
        if ph > 1 and (t.anim is None or set(t.anim[3]) != {int(r['ms'])}):
            errs.append('%s: durations differ' % r['name'])
        if digest(render(t, spr, ph)) != sums_r.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs:
        print(e)
    print('magic fx live: %d effects at %d..%d, %s' % (n, FIRST, FIRST + n - 1, 'OK' if not errs else '%d problem(s)' % len(errs)) +
          (' (%d in the form before O917, pending until pair %d)' % (n_old, FEET_PAIR) if n_old else ''))
    return 1 if errs else 0


# ----------------------------------------------------------------------------------------------------- preview
FLOOR = 4526                                    # a grass ground of the base pair (preview only)
OUTFIT = 128                                    # a stock body standing on the target tile (preview only)


def preview(out, dat_path, spr_path, scale=2, seconds=6):
    """an MP4: each effect at game size (scaled `scale` x, nearest) playing on a 7 x 7 pair floor, a body on the target tile,
    the name below; then all of them at once (never committed)"""
    import numpy as np
    from PIL import Image, ImageDraw
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    rows = read_spec()
    from import_vfx import render_back
    floor = render_back(dat.items[FLOOR - 100], spr, 1)[(0, 0, 0, 0)]
    body = None
    try:
        body = render_back(dat.outfits[OUTFIT - 1], spr, 1).get((0, 2, 0, 0))
    except Exception:
        body = None
    looks = []
    for r in rows:
        t = dat.effects[int(r['id']) - 1]
        looks.append((r, [render(t, spr, 1 + f)[:, f * int(r['w']) * 32:] for f in range(int(r['phases']))]))
    G = 7
    base = np.zeros((G * 32, G * 32, 4), np.uint8)
    for y in range(G):
        for x in range(G):
            base[y * 32:(y + 1) * 32, x * 32:(x + 1) * 32] = floor
    tgt = (3, 3)

    def scene(items, now):
        img = Image.fromarray(base.copy(), 'RGBA')
        if body is not None:
            b = Image.fromarray(body, 'RGBA')
            img.alpha_composite(b, (tgt[0] * 32 + 32 - b.width, tgt[1] * 32 + 32 - b.height))
        for r, fr in items:
            ph = (now // int(r['ms'])) % len(fr) if r['loop'] == '1' else min(len(fr) - 1, now // int(r['ms']))
            f = Image.fromarray(np.ascontiguousarray(fr[ph]), 'RGBA')
            x = (tgt[0] + int(r['dx'])) * 32 + 32 - f.width
            y = (tgt[1] + int(r['dy'])) * 32 + 32 - f.height
            img.alpha_composite(f, (x, y)) if x >= 0 and y >= 0 else img.paste(f, (x, y), f)
        return img.resize((G * 32 * scale, G * 32 * scale), Image.NEAREST)

    tick = 50
    with tempfile.TemporaryDirectory() as tmp:
        k = 0
        W, H = 1280, 720
        for r, fr in looks:
            span = max(1500, int(r['ms']) * len(fr) + 500) if r['loop'] != '1' else 2000
            for now in range(0, span, tick):
                img = Image.new('RGB', (W, H), (16, 14, 18))
                sc = scene([(r, fr)], now)
                img.paste(sc, ((W - sc.width) // 2, 40))
                d = ImageDraw.Draw(img)
                d.text((20, 12), 'pair %d effect %s  %s  (%sx%s, %s phases, %s ms, game size x%d)' % (
                    PAIR, r['id'], r['name'], r['w'], r['h'], r['phases'], r['ms'], scale), fill=(230, 220, 200))
                d.text((20, H - 24), r['note'], fill=(200, 190, 170))
                img.save(os.path.join(tmp, 'f%05d.png' % k))
                k += 1
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(1000 // tick), '-i', os.path.join(tmp, 'f%05d.png'),
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-crf', '23', '-an', out],
                       check=True)
    print('wrote', out, os.path.getsize(out), 'bytes')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['build', 'check', 'ids', 'live', 'preview'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src')
    ap.add_argument('--dat')
    ap.add_argument('--spr')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src DIR')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src, a.write)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    if a.cmd == 'preview':
        if len(a.rest) != 1 or not a.dat or not a.spr:
            sys.exit('preview OUT.mp4 --dat D --spr S')
        preview(a.rest[0], a.dat, a.spr)
        return 0
    return check()


if __name__ == '__main__':
    sys.exit(main())
