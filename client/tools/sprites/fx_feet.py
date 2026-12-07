#!/usr/bin/env python3
"""The O908 magic and O911 smoke pack effects put at the player's feet, the art as it is (O917; client pair 116).

    python3 -I fx_feet.py measure DAT SPR            # every effect on a pair: before / after, ground or air (prints)
    python3 -I fx_feet.py table DAT SPR [--write]    # the moved form from the pair's own art -> art_import/magic_fx.csv,
                                                     # smoke_fx.csv and their sums, then the ids files of both tools
    python3 -I fx_feet.py build DAT SPR OUT_DIR [--in-md5 MD5]   # the moves on pair 115 -> OUT_DIR (pair 116)
    python3 -I fx_feet.py check DAT SPR              # both tools' `live` and the feet rule on a pair (pending while
                                                     # client_pair.PAIR_ASSETS < PAIR)

Owner 2026-12-07 (O917): "eles tem que funcionar no pé do jogador. o efeito original está bom". The place only changes, never a
pixel of the art. The O908 / O911 rule put a ground effect's lowest row on y 30 of the target tile, 10 px under a body's feet,
and the fire walls with their middle on the tile's left edge; a plain send on the target tile drew most of them a tile or two
up and left, since only ChaosMagicFx / ChaosSmokeFx added the send offset.

The rule (offset(), used by gen_magic_fx.py and gen_smoke_fx.py when they cut, and here on the pair's own canvas):
  FEET      (16.5, 20): the stock body's standing point on its tile (gen_outfit_centre.TARGET, O585); `check` measures body
            OUTFIT on the pair and holds every effect that stands on the floor within TOL px of it
  centre    the art's alpha centre (all frames summed) on the tile middle (16, 16): a burst, flare or swirl in the air round
            the body; it keeps its place
  ground    the art's foot (the alpha-weighted centroid of the lowest GROUND_MASS of its mass, all frames: the base it rises
            from, the measure of gen_fire_fx.py O914) on FEET: spikes, a flame or a bolt that stands on the floor, a smoke
            that rises from it, a fire wall
  floor     the alpha centre on FEET: a flat ring spread round the feet
  retired   no rule: out (owner 2026-12-07, the six O908 fire effects); kept where pair 108 put it, not moved, never sent
  line      the alpha centre's x on FEET x and the floor line (the row over which all but LINE_SHARE of the mass lies) on FEET
            y: a puff or a ghost that sweeps across the tile, whose low tail would drag the foot sideways
The client draws an effect with its bottom-right tile on the tile it is sent to, so the canvas follows the moved art round the
target tile (gen_pack27_fx.bbox_tiles: it grows or shrinks by whole tiles, art never cut) and dx, dy is the send offset. The
offset is a row of pair_fixes/fx_send_offsets_extra.csv gated at PAIR (server/data/lib/chaos_fx_send_offsets.lua), so every
send of the id at a target tile, a plain one included, lands on it; ChaosMagicFx / ChaosSmokeFx add the old offset (dx0, dy0
of the ids files) only while config.lua chaosClientPair is below PAIR.

The tables: art_import/magic_fx.csv and smoke_fx.csv (and .sums) describe the moved form (pair 116); magic_fx.pair108.csv /
.sums and smoke_fx.pair111.csv / .sums keep the form pairs 108-115 hold, which `live` of both tools takes while
client_pair.PAIR_ASSETS < PAIR. `table` makes the moved rows from a pair in the old form: the strips of the pair, the art moved
by whole pixels (the cut's corner mx, my moves with it), nothing redrawn; a rebuild of the tools from the packs gives the same
rows (their offset() is this one).

`build` takes pair 115 only (IN_MD5; --in-md5 for a scratch pair), checks every effect is in the old form, writes the moved
strips to a temp folder (never kept) and replaces the changed ids in place through import_fx_art.py (new sprites appended, every
other dat entry byte-identical), then runs `check` on the result. Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import csv
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

PAIR = 116                                      # client_pair.PAIR_FX_FEET
IN_MD5 = 'PAIR115-DAT-MD5-NOT-SET'              # the dat md5 of pair 115: set it when pair 115 is on windows-assets
NEED_EFFECTS = 9308                             # pair 113 on: effects end at 9308 (O914)
FEET = (16.5, 20.0)                             # gen_outfit_centre.TARGET (O585)
MIDDLE = (16.0, 16.0)
GROUND_MASS = 0.12                              # gen_fire_fx.GROUND_MASS
LINE_SHARE = 0.01
TOL = 2                                         # px: a floor effect's point this close to body OUTFIT's feet
OUTFIT = 128
PLACES = ('centre', 'ground', 'floor', 'line', 'retired')
EXTRA = os.path.join(HERE, 'pair_fixes', 'fx_send_offsets_extra.csv')
REPORT = os.path.join(HERE, 'pair_fixes', 'fx_feet.csv')   # `table --write`: the measured points before and after, per effect
REPORT_FIELDS = ['id', 'name', 'place', 'verdict', 'shift_x', 'shift_y', 'w0', 'h0', 'dx0', 'dy0', 'w', 'h', 'dx', 'dy',
                 'target_x', 'target_y', 'sent_x', 'sent_y', 'plain_x', 'plain_y', 'after_x', 'after_y', 'reason']
OFFSETS = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_fx_send_offsets.lua')
WHY = {
    'centre': 'a burst in the air round the body: its alpha centre on the tile middle (16, 16), kept',
    'ground': "it stands on the floor: its foot on the body's feet",
    'floor': "a ring flat on the floor: its centre on the body's feet",
    'line': "it sweeps across the floor: its centre x and its floor line on the body's feet",
    'retired': 'out (owner 2026-12-07): its art stays in the pair in the pair 108 form, never sent, not moved',
}


# ----------------------------------------------------------------------------------------------------- the rule
def _w(frames):
    return sum(f[..., 3].astype('float64') for f in frames)


def centre(frames):
    """(x, y): the alpha centre of all frames summed, in frame pixels"""
    import numpy as np
    w = _w(frames)
    ys, xs = np.nonzero(w)
    return float((w[ys, xs] * (xs + 0.5)).sum() / w[ys, xs].sum()), float((w[ys, xs] * (ys + 0.5)).sum() / w[ys, xs].sum())


def foot(frames):
    """(x, y): the alpha-weighted centroid of the lowest rows that hold GROUND_MASS of the mass (gen_fire_fx.foot)"""
    import numpy as np
    w = _w(frames)
    rows = w.sum(axis=1)
    from_bottom = np.cumsum(rows[::-1]) / rows.sum()
    top = len(rows) - 1 - int(np.searchsorted(from_bottom, GROUND_MASS))
    band = w.copy()
    band[:top] = 0
    ys, xs = np.nonzero(band)
    return (float((band[ys, xs] * (xs + 0.5)).sum() / band[ys, xs].sum()),
            float((band[ys, xs] * (ys + 0.5)).sum() / band[ys, xs].sum()))


def floor_line(frames):
    """y (pixel centre) of the lowest row with all but LINE_SHARE of the mass at or above it"""
    import numpy as np
    rows = _w(frames).sum(axis=1)
    from_bottom = np.cumsum(rows[::-1]) / rows.sum()
    return len(rows) - 1 - int(np.searchsorted(from_bottom, LINE_SHARE)) + 0.5


def point(frames, place):
    """((x, y) measured in frame pixels, (x, y) where it goes on the target tile)"""
    if place == 'centre':
        return centre(frames), MIDDLE
    if place == 'ground':
        return foot(frames), FEET
    if place == 'floor':
        return centre(frames), FEET
    if place == 'line':
        return (centre(frames)[0], floor_line(frames)), FEET
    raise ValueError(place)


def offset(frames, place):
    """(ox, oy): where the frame's corner goes, from the target tile's corner"""
    (x, y), (tx, ty) = point(frames, place)
    return int(round(tx - x)), int(round(ty - y))


# ----------------------------------------------------------------------------------------------------- the two tools
def tools():
    import gen_magic_fx
    import gen_smoke_fx
    return (gen_magic_fx, gen_smoke_fx)


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return [r for r in csv.DictReader(f) if r['kind'] == 'effect']


def old_rows(mod):
    """the rows of the form pairs before PAIR hold (magic_fx.pair108.csv, smoke_fx.pair111.csv)"""
    return read_csv(mod.SPEC_OLD)


def old_sums(mod):
    out = {}
    for ln in open(mod.SUMS_OLD, encoding='utf-8'):
        if ln.strip():
            d, n = ln.split('  ', 1)
            out[n.strip()] = d
    return out


def displacement(t):
    d = t.flags.get('displacement') or (0, 0)
    return tuple(v - 65536 if v >= 32768 else v for v in d)


def origin(t, dx, dy, w=None, h=None):
    """(x, y) of the canvas's top-left pixel from the target tile's top-left when sent at target + dx, dy"""
    ddx, ddy = displacement(t)
    return (int(dx) + 1 - (w or t.w)) * 32 - ddx, (int(dy) + 1 - (h or t.h)) * 32 - ddy


def frames_of(t, spr):
    """the canvas of every phase (blank phases kept)"""
    from gen_fire_fx import render
    W = t.w * 32
    strip = render(t, spr, t.phases)
    return [strip[:, i * W:(i + 1) * W] for i in range(t.phases)]


def moved(mod, t, spr, old, new_place):
    """-> (row of the moved form, strip, (shift x, shift y) px, (old origin), (new origin)) of one effect from its canvas on
    a pair holding the old form"""
    import numpy as np
    import gen_pack27_fx as G
    fr = frames_of(t, spr)
    art = [f for f in fr if f[..., 3].any()]
    ox0, oy0 = origin(t, old['dx'], old['dy'])
    ox, oy = (ox0, oy0) if new_place == 'retired' else offset(art, new_place)
    if (ox, oy) == (ox0, oy0):                                 # in its place already: the canvas and the entry stay
        return dict(old, place=new_place), np.concatenate(fr, axis=1), (0, 0), (ox0, oy0), (ox0, oy0)
    left, top, right, bottom = G.bbox_tiles(art, (0, 0), (ox, oy))
    w, h = left + 1 + right, top + 1 + bottom
    assert w <= mod.MAX_TILES and h <= mod.MAX_TILES, (old['name'], 'too big', w, h)
    placed = [G.place(f, (0, 0), (ox, oy), left, top, w, h, old['name']) for f in fr]
    strip = np.concatenate(placed, axis=1)
    sx, sy = ox - ox0, oy - oy0
    row = dict(old)
    row.update(place=new_place, w=str(w), h=str(h), dx=str(right), dy=str(bottom), mx=str(int(old['mx']) + sx),
               my=str(int(old['my']) + sy))
    return row, strip, (sx, sy), (ox0, oy0), (ox - 32 * left, oy - 32 * top)


def new_places(mod):
    return {p[0]: p[4] for p in mod.PICKS}


def moved_form(dat, spr, need_old=True):
    """{tool: [(row, strip, shift, measured)]} of both tools from a pair in the old form"""
    out = {}
    for mod in tools():
        places = new_places(mod)
        sums = old_sums(mod)
        got = []
        for r in old_rows(mod):
            t = dat.effects[int(r['id']) - 1]
            if need_old:
                assert (t.w, t.h, t.phases) == (int(r['w']), int(r['h']), int(r['phases'])), (r['name'], 'not the old form')
                assert mod.digest(mod.render(t, spr, t.phases)) == sums[r['name']], (r['name'], 'pixels are not the old form')
            row, strip, shift, o0, o1 = moved(mod, t, spr, r, places[r['name']])
            got.append((row, strip, shift))
        out[mod] = got
    return out


# ----------------------------------------------------------------------------------------------------- measure
def measures(dat, spr, mod, rows, feet):
    """[(row, place, (x, y) on the target tile as sent at its dx, dy, error px against the place's target)] on a pair; the
    target of a floor place is `feet` (the body measured on the pair), of centre the tile middle"""
    out = []
    for r in rows:
        if r['place'] == 'retired':
            continue
        t = dat.effects[int(r['id']) - 1]
        art = [f for f in frames_of(t, spr) if f[..., 3].any()]
        (x, y), tgt = point(art, r['place'])
        ox, oy = origin(t, r['dx'], r['dy'])
        if r['place'] != 'centre':
            tgt = feet
        p = (x + ox, y + oy)
        out.append((r, r['place'], p, max(abs(p[0] - tgt[0]), abs(p[1] - tgt[1]))))
    return out


def body_feet(dat, spr):
    import gen_outfit_centre as OC
    return OC.direction_feet(dat.outfits[OUTFIT - 1], spr)[2]


def measure(dat_path, spr_path):
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    feet = body_feet(dat, spr)
    print('body %d feet on the pair: %s' % (OUTFIT, feet))
    print('%-5s %-20s %-6s  %-9s %-26s %-26s %s' % ('id', 'name', 'place', 'shift', 'before (as sent, foot/c)',
                                                   'plain send before', 'after (send offset)'))
    for mod in tools():
        places = new_places(mod)
        for r in old_rows(mod):
            t = dat.effects[int(r['id']) - 1]
            art = [f for f in frames_of(t, spr) if f[..., 3].any()]
            pl = places[r['name']]
            if pl == 'retired':
                print('%-5s %-20s retired, kept in the pair 108 form' % (r['id'], r['name']))
                continue
            (x, y), _ = point(art, pl)
            o = origin(t, r['dx'], r['dy'])
            p0 = origin(t, 0, 0)
            row, _s, sh, _o0, _o1 = moved(mod, t, spr, r, pl)
            print('%-5s %-20s %-6s  %+3d,%+3d   %6.1f,%6.1f d%s,%s %10.1f,%6.1f   %dx%d d%s,%s' % (
                r['id'], r['name'], pl, sh[0], sh[1], x + o[0], y + o[1], r['dx'], r['dy'], x + p0[0], y + p0[1],
                int(row['w']), int(row['h']), row['dx'], row['dy']))


# ----------------------------------------------------------------------------------------------------- table
def table(dat_path, spr_path, write):
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    form = moved_form(dat, spr)
    bad = []
    for mod, got in form.items():
        rows = [r for r, _s, _sh in got]
        texts = {mod.SPEC: mod.spec_text(rows), mod.SUMS: ''.join('%s  %s\n' % (mod.digest(s), r['name']) for r, s, _ in got)}
        for p, text in texts.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            if write:
                if have != text:
                    open(p, 'w', encoding='utf-8', newline='\n').write(text)
                    print('wrote', os.path.relpath(p, ROOT))
            elif have != text:
                bad.append(os.path.relpath(p, ROOT))
    rep = report_text(dat, spr, form)
    have = open(REPORT, encoding='utf-8', newline='').read() if os.path.exists(REPORT) else None
    if write:
        if have != rep:
            open(REPORT, 'w', encoding='utf-8', newline='\n').write(rep)
            print('wrote', os.path.relpath(REPORT, ROOT))
        for mod in tools():
            mod.ids(False)
        return 0
    if have != rep:
        bad.append(os.path.relpath(REPORT, ROOT))
    for b in bad:
        print('%s: not the moved form of this pair (fx_feet.py table --write after a wanted change)' % b)
    print('fx feet table: %s' % ('OK' if not bad else 'PROBLEMS'))
    return 1 if bad else 0


def report_text(dat, spr, form):
    """pair_fixes/fx_feet.csv: every effect's point (foot, centre or floor line by its place) on the target tile, in px from
    its target (the tile middle for centre, else body OUTFIT's feet on this pair): as ChaosMagicFx / ChaosSmokeFx sent it
    before (dx0, dy0), as a plain send drew it before, and after (the moved art at its send offset)"""
    feet = body_feet(dat, spr)
    o = io.StringIO()
    w = csv.DictWriter(o, fieldnames=REPORT_FIELDS, lineterminator='\n')
    w.writeheader()
    for mod, got in form.items():
        old = {r['name']: r for r in old_rows(mod)}
        for r, strip, (sx, sy) in got:
            if r['place'] == 'retired':
                continue
            r0 = old[r['name']]
            t = dat.effects[int(r['id']) - 1]
            pl = r['place']
            art0 = [f for f in frames_of(t, spr) if f[..., 3].any()]
            W = int(r['w']) * 32
            art1 = [strip[:, i * W:(i + 1) * W] for i in range(strip.shape[1] // W)]
            art1 = [f for f in art1 if f[..., 3].any()]
            (x0, y0), tgt = point(art0, pl)
            (x1, y1), _ = point(art1, pl)
            if pl != 'centre':
                tgt = feet
            s0, p0 = origin(t, r0['dx'], r0['dy']), origin(t, 0, 0)
            a1 = origin(t, r['dx'], r['dy'], int(r['w']), int(r['h']))
            f = lambda v: '%.1f' % v
            w.writerow(dict(id=r['id'], name=r['name'], place=pl, verdict='air, kept' if pl == 'centre' else 'ground, moved',
                            shift_x=sx, shift_y=sy, w0=r0['w'], h0=r0['h'], dx0=r0['dx'], dy0=r0['dy'], w=r['w'], h=r['h'],
                            dx=r['dx'], dy=r['dy'], target_x=f(tgt[0]), target_y=f(tgt[1]),
                            sent_x=f(x0 + s0[0] - tgt[0]), sent_y=f(y0 + s0[1] - tgt[1]),
                            plain_x=f(x0 + p0[0] - tgt[0]), plain_y=f(y0 + p0[1] - tgt[1]),
                            after_x=f(x1 + a1[0] - tgt[0]), after_y=f(y1 + a1[1] - tgt[1]), reason=WHY[pl]))
    return o.getvalue()


# ----------------------------------------------------------------------------------------------------- send offsets
def extra_rows(mod, rows):
    """[[id, dx, dy, pair_from, reason]]: every effect of the tool with a send offset, gated at PAIR"""
    out = []
    for r in rows:
        if (int(r['dx']), int(r['dy'])) == (0, 0) or r['place'] == 'retired':
            continue
        out.append([r['id'], r['dx'], r['dy'], str(PAIR), "O917 %s (%sx%s, pair %d, %s, place %s): the client draws the "
                    "bottom-right tile on the tile it is sent to; +%s,+%s tile puts the art on the target tile (%s)" % (
                        r['name'], r['w'], r['h'], PAIR, os.path.basename(mod.__file__), r['place'], r['dx'], r['dy'],
                        WHY[r['place']])])
    return out


def extra_text(mod, rows, path=EXTRA):
    """pair_fixes/fx_send_offsets_extra.csv with this tool's rows (its id block) put in, the others kept"""
    have = list(csv.reader(io.StringIO(open(path, encoding='utf-8', newline='').read())))
    keep = [r for r in have[1:] if not mod.FIRST <= int(r[0]) < mod.FIRST + len(rows)]
    o = io.StringIO()
    w = csv.writer(o, lineterminator='\n')
    w.writerow(have[0])
    w.writerows(sorted(keep + extra_rows(mod, rows), key=lambda r: int(r[0])))
    return o.getvalue()


def offsets_text(extra_csv):
    import gen_fx_send_offsets as SO
    with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8', newline='') as f:
        f.write(extra_csv)
    try:
        return SO.render(SO.offsets(), SO.extra(f.name))
    finally:
        os.unlink(f.name)


# ----------------------------------------------------------------------------------------------------- check
def feet_errors(dat, spr, feet=None):
    """[text] of every effect of the moved form whose point is more than TOL px off its target on this pair"""
    feet = body_feet(dat, spr) if feet is None else feet
    errs = []
    for mod in tools():
        for r, place, p, err in measures(dat, spr, mod, mod.read_spec(), feet):
            if err > TOL:
                errs.append('%s: its %s point stands at %.1f, %.1f, %.1f px off %s' % (
                    r['name'], place, p[0], p[1], err, 'the body\'s feet %.1f, %.1f' % tuple(feet) if place != 'centre'
                    else 'the tile middle'))
    return errs


def is_moved(dat, spr, mod):
    """True when the pair holds this tool's moved form: every effect at the size and the pixels of the moved table"""
    if len(dat.effects) < NEED_EFFECTS:
        return False
    sums = mod.read_sums()
    for r in mod.read_spec():
        t = dat.effects[int(r['id']) - 1]
        if (t.w, t.h, t.phases) != (int(r['w']), int(r['h']), int(r['phases'])) or \
                mod.digest(mod.render(t, spr, t.phases)) != sums.get(r['name']):
            return False
    return True


def check(dat_path, spr_path, pending_ok=None):
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    bad = 0
    for mod in tools():
        bad += mod.live(dat_path, spr_path, pending_ok=None if pending_ok else False, old_ok=pending_ok) != 0
    dat, spr = Dat(dat_path), Spr(spr_path)
    if not all(is_moved(dat, spr, m) for m in tools()):
        print('fx feet: %s' % ('pending (pair %d; the pair holds the old form)' % PAIR if pending_ok and not bad
                               else 'the pair does not hold the moved form'))
        return 1 if bad or not pending_ok else 0
    errs = feet_errors(dat, spr)
    for e in errs:
        print(e)
    print('fx feet: %s' % ('OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


# ----------------------------------------------------------------------------------------------------- build
def dat_md5(path):
    import hashlib
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def build(dat_path, spr_path, out, in_md5=None):
    from datspr import Dat, Spr
    want = in_md5 or IN_MD5
    got = dat_md5(dat_path)
    if got != want:
        sys.exit('refused: the input dat md5 is %s; this step takes pair 115 (md5 %s%s)' % (
            got, want, ', not set yet: --in-md5 for a scratch pair' if want == IN_MD5 and 'NOT-SET' in IN_MD5 else ''))
    if os.path.abspath(os.path.dirname(dat_path)) == os.path.abspath(out):
        sys.exit('refused: OUT_DIR must differ from the input folder')
    dat, spr = Dat(dat_path), Spr(spr_path)
    if len(dat.effects) < NEED_EFFECTS:
        sys.exit('refused: the pair has %d effects, this step needs %d or more' % (len(dat.effects), NEED_EFFECTS))
    try:
        form = moved_form(dat, spr)
    except AssertionError as e:
        sys.exit('refused: %s' % (e,))
    bad = []
    for mod, got_rows in form.items():
        sums = mod.read_sums()
        for r, s, _sh in got_rows:
            if mod.digest(s) != sums.get(r['name']):
                bad.append(r['name'])
    if bad:
        sys.exit('refused: the moved strips are not the committed sums: %s' % ', '.join(bad))
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    from PIL import Image
    import numpy as np
    with tempfile.TemporaryDirectory() as tmp:                             # the strips never stay on disk
        spec = os.path.join(tmp, 'import.csv')
        with open(spec, 'w', newline='') as fh:
            w = csv.writer(fh, lineterminator='\n')
            w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua',
                        'blank'])
            for mod, got_rows in form.items():
                olds = old_sums(mod)
                for r, s, _sh in got_rows:
                    if mod.digest(s) == olds[r['name']]:
                        continue                            # kept in place (air): its entry stays byte-identical
                    f = os.path.join(tmp, r['name'] + '.png')
                    Image.fromarray(np.ascontiguousarray(s)).save(f, optimize=False)
                    w.writerow([r['id'], 'effect', r['name'], f, r['w'], r['h'], r['phases'], r['ms'], r['dx'], r['dy'],
                                r['folder'], 'soft', '', '', ''])
        cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat_path, '--ours-spr', spr_path,
               '--out-dir', out, '--spec', spec, '--keep-donor-names', '--wide-missiles']
        if subprocess.run(cmd).returncode:
            sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):
        p = os.path.join(out, f)
        if os.path.exists(p):
            os.remove(p)
    nd = Dat(os.path.join(out, 'Tibia.dat'))
    for mod, got_rows in form.items():
        for r, _s, _sh in got_rows:
            a, b = dat.effects[int(r['id']) - 1], nd.effects[int(r['id']) - 1]
            assert a.anim == b.anim or (a.anim and b.anim and a.anim[3] == b.anim[3]), (r['name'], 'animation changed')
    return check(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['measure', 'table', 'build', 'check'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--in-md5')
    a = ap.parse_args(argv)
    if a.cmd == 'build':
        if len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR')
        return build(*a.rest, in_md5=a.in_md5)
    if len(a.rest) != 2:
        sys.exit('%s DAT SPR' % a.cmd)
    if a.cmd == 'measure':
        measure(*a.rest)
        return 0
    if a.cmd == 'table':
        return table(*a.rest, write=a.write)
    return check(*a.rest)


if __name__ == '__main__':
    sys.exit(main())
