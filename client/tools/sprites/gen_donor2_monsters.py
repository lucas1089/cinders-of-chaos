#!/usr/bin/env python3
"""Seventeen hunt monsters of a second donated client, recoloured to our look, outfits 3779-3795 of pair 122 (O1062; client/MANIFEST.md
"Donor monsters of pair 122 (O1062)"). Owner 2026-12-21: "Pode colocar os melhores monstros no jogo, substituindo alguns e mudando as
cores deles", after the review of that client's sprites ("Temos permissão").

    python3 -I gen_donor2_monsters.py check                         # the table, the sums, the map (no donor files, no pair)
    python3 -I gen_donor2_monsters.py looks [--check]               # server/data/monster/monster_donor2_looks.csv from MONSTERS and the pool
    python3 -I gen_donor2_monsters.py table --dat D --spr S [--write]   # measure the rows of MONSTERS on the donor files, print (or write)
                                                                    # art_import/donor2_monsters.csv and donor2_monsters.sums
    python3 -I gen_donor2_monsters.py sums --dat D --spr S          # the donor files give the committed table and sums
    python3 -I gen_donor2_monsters.py build DAT SPR OUT_DIR --dat D --spr S   # pair 122 step 10: a pair of 3,778 outfits in, 17 more out
    python3 -I gen_donor2_monsters.py live DAT SPR                  # the pair holds every outfit at its id, as the sums say (pending below 122)
    python3 -I gen_donor2_monsters.py preview OUT_DIR --dat D --spr S [--pair DAT SPR]   # before / after sheets and an MP4 (never committed)

Source. The owner holds permission for the client's art (owner 2026-12-21). It never enters the repository: committed are this tool,
the table art_import/donor2_monsters.csv, art_import/donor2_monsters.sums and the prompts art_import/donor2_redraw_words.csv.
`--dat` / `--spr` name the donor files; `src` of a row is the first 12 hex digits of the sha256 of the donor outfit's pictures (every
group, direction and phase, in order), so the table names no file and no client.

Redraw (owner 2026-12-21 "Pode enviar", "Pode fazer"). The recoloured outfit is the only donor art that may go to the Gemini image
model, through gemini_redraw.py ref-donor2 / send --donor-dat --donor-spr (the walk phases 0, 2, 4, 6 a direction, the prompt of
donor2_redraw_words.csv), cut back onto this tool's canvas by gemini_redraw.py cut into REDRAW/KEY. `--redraw REDRAW` (table, sums,
build, preview) then takes the answer: each of the four walk frames held for two phases, the idle the first of them breathing (in south or east the one that leans most when the first is under the O728 band), the craft
forms again; the row's `redraw` is the first 12 hex of the sha256 of the cut frames ('-' without). The answers stay out of git like
the donor art (kept beside the donor files).

What is done to each donor outfit, all by code:
  * recolour (RECIPES, one per key) to our look (CLAUDE.md "Monster art"): a dark low-key body of one hue, its lightness ranked over
    every frame of the outfit and laid on a ramp from near black (shadows a little cooler, lights a little warmer), and one saturated
    accent hue on the parts the recipe names (a source hue range with a saturation and value floor, or the brightest share of the
    pixels). The same map for every frame, so the loops stay one picture that moves. Hard alpha stays hard (the donor art is 0 / 255);
  * the idle: the donor's idle when it shows two or more pictures, else the standing picture breathing (fun_costume_motion.breath_cycle,
    4 phases, BREATH_ROWS: rest, half, full, half, the feet on their row) - the O533 rule, the idle moves;
  * the walk: the donor's walk; a walk of fewer than 4 pictures gets each picture again one row lower at the passing step (the body
    sinks, the feet stay), so it shows 4 pictures; then 8 phases of 100 ms as every hunt monster of ours (gen_drive_monsters.WALK);
  * the O887 craft forms of gen_pack_monsters (full, soft, light, bare: the first whose south idle has at most 3 rows off the bar);
  * placed on a 3x3 outfit at scale 1.00 on the O585 standing point (gen_drive_monsters.fit3). Art that does not lean is sheared to
    the game's angle first (oblique_lean, k 0.25 down to 0.15: beasts and things may be sheared, CLAUDE.md "Monster art"); the O728
    band (9-26 px in south or east) holds for every row (LOW_BODY, for a flat body the band does not fit, is empty).

Pair. The outfits go after the 3,778 outfits of pair 122's step 4 (O1026 ends at 3778; no later step adds an outfit): the row at line n
(0-based) is outfit 3779 + n. `build` takes a pair of 3,778 outfits only and appends nothing but outfits and sprites (gen_wst_outfits
.build: old things byte identical, every slot read back). Server: install step `monsterdonor2looks` (server/tools/
install_monster_donor2_looks.py, behind client_pair.PAIR_DONOR2 = 122) moves each monster of MONSTERS from its look to the new one.
Needs numpy and Pillow (the fx venv) for everything but `check` and `looks`; `preview` needs ffmpeg for the MP4.
"""
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_drive_monsters as D  # noqa: E402
import gen_pack_monsters as K  # noqa: E402
import gen_pixellab_monsters as P  # noqa: E402
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'donor2_monsters.csv')
SUMS = os.path.join(ART, 'donor2_monsters.sums')
REPO = W.REPO
POOL = os.path.join(REPO, 'server', 'data', 'scripts', 'chaos', 'bounty_pool.lua')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_donor2_looks.csv')
MAP_HEADER = ['monster', 'look', 'new_look']
PAIR = 122                          # client_pair.PAIR_DONOR2
OUTFITS_BEFORE = 3778               # pair 121's 3,772 and the six owner outfits 3773-3778 of step 4 (O1026)
FIRST_NEW = OUTFITS_BEFORE + 1
IDLE = 4
WALK, WALK_MS = D.WALK, D.WALK_MS
MIN_WALK_PICTURES = 4
FORMS = K.FORMS
ALLOW = K.ALLOW

# (key, donor outfit, our monster) in outfit order; key our own word. The monsters keep their names, levels and spawns; only the look moves.
MONSTERS = (
    ('irongargoyle', 451, 'Metal Gargoyle'),
    ('outcastwing', 609, 'Demon Outcast'),
    ('soulreaper', 157, 'Grim Reaper'),
    ('scytheknight', 690, 'Bone Knight'),
    ('reaperbull', 384, 'Minotaur Hunter'),
    ('cinderbeast', 455, 'Behemoth'),
    ('thornback', 296, 'Thornback Tortoise'),
    ('ragekraken', 209, 'Rage Squid'),
    ('bloodcrab', 221, 'Blood Crab'),
    ('duskspider', 616, 'Giant Spider'),
    ('venomspider', 518, 'Venom Spider'),
    ('legiontroll', 608, 'Troll Legionnaire'),
    ('bogtroll', 226, 'Swamp Troll'),
    ('bonehorror', 783, 'Bonebeast'),
    ('lancerbeetle', 954, 'Lancer Beetle'),
    ('stonegolem', 873, 'Stone Golem'),
    ('irongolem', 488, 'Worker Golem'),
)
# key -> the recolour: bh / bs body hue and saturation, bv the top of the body ramp (default 0.52), ah the accent hue, acc the accent
# pixels: (lo, hi, smin, vmin) a source hue range (lo > hi wraps through 0) with a saturation and value floor, or ('top', share)
RECIPES = {
    'irongargoyle': dict(bh=215, bs=0.18, ah=175, acc=(330, 30, 0.40, 0.25)),
    'outcastwing': dict(bh=290, bs=0.22, ah=20, acc=(260, 330, 0.30, 0.30)),
    'soulreaper': dict(bh=250, bs=0.12, ah=140, acc=('top', 0.04)),
    'scytheknight': dict(bh=230, bs=0.15, ah=190, acc=(255, 320, 0.30, 0.30)),
    'reaperbull': dict(bh=12, bs=0.38, ah=42, acc=(18, 60, 0.45, 0.50)),
    'cinderbeast': dict(bh=345, bs=0.20, ah=24, acc=(8, 55, 0.45, 0.40)),
    'thornback': dict(bh=165, bs=0.20, ah=50, acc=(20, 70, 0.30, 0.50)),
    'ragekraken': dict(bh=270, bs=0.30, ah=350, acc=(160, 220, 0.30, 0.30)),
    'bloodcrab': dict(bh=355, bs=0.50, bv=0.50, ah=10, acc=('top', 0.05)),
    'duskspider': dict(bh=260, bs=0.15, ah=75, acc=(40, 170, 0.40, 0.40)),
    'venomspider': dict(bh=200, bs=0.20, ah=130, acc=(40, 80, 0.40, 0.50)),
    'legiontroll': dict(bh=30, bs=0.15, ah=15, acc=(260, 330, 0.20, 0.30)),
    'bogtroll': dict(bh=105, bs=0.32, bv=0.45, ah=75, acc=('top', 0.03)),
    'bonehorror': dict(bh=40, bs=0.12, ah=160, acc=('top', 0.04)),
    'lancerbeetle': dict(bh=225, bs=0.20, ah=45, acc=(160, 200, 0.30, 0.40)),
    'stonegolem': dict(bh=30, bs=0.10, ah=195, acc=(170, 200, 0.20, 0.30)),
    'irongolem': dict(bh=220, bs=0.14, ah=28, acc=('top', 0.025)),
}
KEYS = tuple(k for k, _d, _m in MONSTERS)
HEADER = D.HEADER + ['donor', 'craft', 'rows_off', 'recolour', 'redraw']
WORDS = os.path.join(ART, 'donor2_redraw_words.csv')
REDRAW_WALK = 4                     # the walk phases 0, 2, 4, 6 a direction go to the model (gemini_redraw.donor2_picks)


def rows(path=TABLE):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    return W.read_sums(path)


def recipe_text(rc):
    acc = rc['acc']
    a = 'top%g' % acc[1] if acc[0] == 'top' else '%d-%d:%g:%g' % acc
    return 'b%d/%g/%g a%d %s' % (rc['bh'], rc['bs'], rc.get('bv', 0.52), rc['ah'], a)


def _here(x):
    return (x.replace('gen_drive_monsters.py', 'gen_donor2_monsters.py').replace('drive_monsters.sums', 'donor2_monsters.sums')
            .replace('pack_monsters.sums', 'donor2_monsters.sums').replace('O726', 'O1062').replace('O909', 'O1062'))


def problems(table=None, sums=None, first=FIRST_NEW):
    """the table: the rows of MONSTERS in order from outfit 3779, every rule of gen_drive_monsters.problems (3x3, displacement, idle,
    walk of 8 at 100 ms, scale, art pack), never sheared, a craft form and its rows off, the donor id and recipe of MONSTERS / RECIPES"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    want = tuple((r.get('src'), k, 'pack') for r, (k, _d, _m) in zip(t, MONSTERS)) if len(t) == len(MONSTERS) else ()
    out = []
    if len(t) != len(MONSTERS) or [r['key'] for r in t] != list(KEYS):
        out.append('the rows are not MONSTERS of gen_donor2_monsters.py, in its order')
    with _ours():
        out += [_here(x) for x in D.problems(t, s, first, want or None) if 'ROWS of' not in x]
    for r, (k, did, _m) in zip(t, MONSTERS):
        if r.get('donor') != str(did):
            out.append('%s: donor %s, MONSTERS says %d' % (k, r.get('donor'), did))
        if r.get('recolour') != recipe_text(RECIPES[k]):
            out.append('%s: recolour %s, RECIPES says %s (run table --write)' % (k, r.get('recolour'), recipe_text(RECIPES[k])))
        if r.get('craft') not in FORMS or not (r.get('rows_off') or '').isdigit():
            out.append('%s: craft %s / rows_off %s, a form of FORMS and a count' % (k, r.get('craft'), r.get('rows_off')))
    for r, k in zip(t, KEYS):
        rd = r.get('redraw') or ''
        if rd != '-' and not (len(rd) == 12 and all(c in '0123456789abcdef' for c in rd)):
            out.append('%s: redraw %r, 12 hex digits or -' % (k, rd))
    out += words_problems()
    for k in KEYS:
        if k not in RECIPES:
            out.append('%s: no recipe in RECIPES' % k)
    if len(set(d for _k, d, _m in MONSTERS)) != len(MONSTERS) or len(set(m for _k, _d, m in MONSTERS)) != len(MONSTERS):
        out.append('MONSTERS: a donor outfit or a monster twice')
    return out


def words_problems(path=WORDS):
    """the prompts: a row per key of MONSTERS in its order, the monster's name, a prompt that keeps the reference's frames"""
    import csv
    if not os.path.exists(path):
        return ['%s is missing' % os.path.basename(path)]
    with open(path, encoding='utf-8', newline='') as f:
        rs = list(csv.DictReader(f))
    out = []
    if [(r['key'], r['monster']) for r in rs] != [(k, m) for k, _d, m in MONSTERS]:
        out.append('%s: the rows are not MONSTERS, in its order' % os.path.basename(path))
    for r in rs:
        if 'magenta' not in r['prompt'] or 'same pose, frames, size and pixel grid' not in r['prompt']:
            out.append('%s: the prompt must keep the reference (magenta cells, same pose, frames, size and pixel grid)' % r['key'])
    return out


# ---------------------------------------------------------------- colour

def _hsv(rgb):
    import numpy as np
    c = rgb.astype(np.float64) / 255.0
    mx, mn = c.max(-1), c.min(-1)
    df = mx - mn
    h = np.zeros_like(mx)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    m = df > 1e-9
    i = m & (mx == r)
    h[i] = ((g - b)[i] / df[i]) % 6
    i = m & (mx == g) & (mx != r)
    h[i] = (b - r)[i] / df[i] + 2
    i = m & (mx == b) & (mx != r) & (mx != g)
    h[i] = (r - g)[i] / df[i] + 4
    s = np.where(mx > 0, df / np.maximum(mx, 1e-9), 0.0)
    return h * 60.0, s, mx


def _rgb(h, s, v):
    import numpy as np
    h = (h % 360.0) / 60.0
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = np.zeros(h.shape + (3,))
    for k, (a, b, c) in enumerate(((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))):
        m = i == k
        out[..., 0][m], out[..., 1][m], out[..., 2][m] = a[m], b[m], c[m]
    return np.clip(np.round(out * 255), 0, 255).astype(np.uint8)


def _in_range(h, lo, hi):
    return ((h >= lo) & (h <= hi)) if lo <= hi else ((h >= lo) | (h <= hi))


def accent_mask(a, rc, v_top=None):
    """the accent pixels of one picture by the recipe (v_top: the value over which a pixel is among the brightest share)"""
    m = a[..., 3] > 0
    h, s, v = _hsv(a[..., :3])
    acc = rc['acc']
    if acc[0] == 'top':
        return m & (v >= v_top)
    lo, hi, smin, vmin = acc
    return m & _in_range(h, lo, hi) & (s >= smin) & (v >= vmin)


def recolour_all(frames, rc):
    """{key: [pictures]} -> the same, recoloured by one map for every picture (the body ramp from the body pixels of all of them)"""
    import numpy as np
    pics = [a for lst in frames.values() for a in lst]
    vals = np.concatenate([_hsv(a[..., :3])[2][a[..., 3] > 0] for a in pics])
    v_top = np.quantile(vals, 1 - rc['acc'][1]) if rc['acc'][0] == 'top' else None
    body_vals = np.concatenate([_hsv(a[..., :3])[2][(a[..., 3] > 0) & ~accent_mask(a, rc, v_top)] for a in pics])
    acc_vals = np.concatenate([_hsv(a[..., :3])[2][accent_mask(a, rc, v_top)] for a in pics])
    lo, hi = np.quantile(body_vals, 0.02), np.quantile(body_vals, 0.98)
    alo, ahi = (acc_vals.min(), acc_vals.max()) if acc_vals.size else (0.0, 1.0)

    def one(a):
        out = a.copy()
        m = a[..., 3] > 0
        if not m.any():
            return out
        v = _hsv(a[..., :3])[2]
        acc = accent_mask(a, rc, v_top)
        body = m & ~acc
        t = np.clip((v[body] - lo) / max(hi - lo, 1e-6), 0, 1)
        out[..., :3][body] = _rgb(rc['bh'] + 18 * (0.5 - t), rc['bs'] * (1 - 0.35 * t), 0.07 + rc.get('bv', 0.52) * t ** 1.05)
        if acc.any():
            ta = np.clip((v[acc] - alo) / max(ahi - alo, 1e-6), 0, 1)
            out[..., :3][acc] = _rgb(rc['ah'] + 8 * (ta - 0.5), 0.85 * (1 - 0.25 * ta), 0.55 + 0.45 * ta)
        out[..., :3][~m] = 0
        return out
    return {k: [one(a) for a in lst] for k, lst in frames.items()}


# ---------------------------------------------------------------- the donor outfit

def donor_frames(dat, spr, did):
    """{(group, engine direction): [64x64 pictures]} of a donor outfit (layer 0): idle = the idle group's phases, or the walk's first
    phase when it has none; walk = the walk group's phases"""
    from import_outfits import parse_body, frame
    th = dat.outfit(did)
    if th is None:
        raise SystemExit('the donor files have no outfit %d' % did)
    gs = parse_body(dat, th)
    walk = gs[-1]
    idle = gs[0] if len(gs) > 1 else None
    out = {}
    for d in range(4):
        out[('walk', d)] = [frame(walk, spr, d, 0, 0, ph) for ph in range(walk.phases)]
        out[('idle', d)] = ([frame(idle, spr, d, 0, 0, ph) for ph in range(idle.phases)] if idle is not None
                            else [out[('walk', d)][0]])
    return out


def _distinct(lst):
    seen = []
    for a in lst:
        if not any(a.shape == b.shape and (a == b).all() for b in seen):
            seen.append(a)
    return len(seen)


def sink(a, rows=1):
    """the picture with its body one row lower and its feet on their row (fun_costume_motion.morph at a height of h - rows)"""
    import fun_costume_motion as F
    h = F.bbox(a)[3] - F.bbox(a)[1] + 1
    return F.morph(a, 1.0, (h - rows) / float(h))


def motion(frames):
    """the idle and walk this tool shows: an idle that moves (the donor's of 2+ pictures, else a breath of 4) and a walk of 4+ pictures"""
    import fun_costume_motion as F
    import numpy as np  # noqa: F401
    out = {}
    for d in range(4):
        idle = frames[('idle', d)]
        out[('idle', d)] = [D.G.cut(a) for a in (idle if _distinct(idle) >= 2 else F.breath_cycle(idle[0], IDLE, F.BREATH_ROWS))]
        walk = frames[('walk', d)]
        if _distinct(walk) < MIN_WALK_PICTURES:
            walk = [b for a in walk for b in (a, sink(a))]
        out[('walk', d)] = [D.G.cut(a) for a in walk]
    return out


def place(sel):
    """(k, n, disp, shift, frames): the pictures at scale 1.00 on a 3x3 outfit; art that does not lean is sheared to the game's angle
    first (oblique_lean, k from L.K down to L.K_MIN while the figure fits), as gen_drive_monsters does for its pack rows"""
    import oblique_lean as L
    if any(max(a.shape[:2]) > 32 * D.TILES for lst in sel.values() for a in lst):
        raise ValueError('a picture is over 3x3')
    if L.leaning(sel):
        n, disp, shift = D.fit3(sel, False)
        return 0.0, n, disp, shift, sel
    side = max(a.shape[0] for lst in sel.values() for a in lst)
    room = int(L.K * side) + 2
    wide = {kk: [L.pad(a, room, room) for a in lst] for kk, lst in sel.items()}
    got = []

    def fits(fr):
        try:
            got[:] = [D.fit3(fr, False)]
            return True
        except ValueError:
            return False
    frames, k = L.lean_frames(wide, fits=fits)
    n, disp, shift = got[0]
    return k, n, disp, shift, frames


# low, wide bodies the O728 band does not fit (the lean measure of a flat crawler: the stock crabs and spiders read 0 to 7 px, as
# gen_drive_monsters.LOW_BODY): sheared at k 0.25 like every other, they keep at least this lean in south or east
LOW_BODY = {}   # every donor monster of O1062 reaches the band once sheared


def lean_problems(r, placed):
    """the O728 rule: 9-26 px in south or east, or the floor of LOW_BODY for a low, wide body"""
    import oblique_lean as L
    low = LOW_BODY.get(r['key'])
    if low is None:
        bad = L.lean_problem(r['key'], placed)
        return [bad] if bad else []
    ln = L.leans(placed)
    if max(v or 0 for v in (ln[L.SOUTH], ln[L.EAST])) >= low:
        return []
    return ['%s: lean %s px, a low body keeps %g px (O728)' % (r['key'], L.lean_text(placed), low)]


class _ours(object):
    """gen_drive_monsters' lean rule and FLOAT list swapped for ours while its checks run on our rows"""

    def __enter__(self):
        self.old = (D.lean_problems, D.FLOAT)
        D.lean_problems, D.FLOAT = lean_problems, ()

    def __exit__(self, *_a):
        D.lean_problems, D.FLOAT = self.old


def redraw_frames(redraw, key):
    """{direction: [4 frames]} of the cut Gemini answer of a key (gemini_redraw.py cut into REDRAW/KEY: DIRECTION/frame_NNN.png),
    None when the folder has none"""
    import gemini_redraw as GR
    d = os.path.join(redraw, key)
    if not os.path.isdir(d):
        return None
    by = GR.read_frames(d)
    if sorted(by) != sorted(GR.DIRS) or any(len(v) != REDRAW_WALK for v in by.values()):
        raise ValueError('%s: the redraw needs %d frames in each of %s' % (d, REDRAW_WALK, ', '.join(GR.DIRS)))
    return by


def _sha12_redraw(by):
    import hashlib
    h = hashlib.sha256()
    for name in sorted(by):
        for a in by[name]:
            h.update(name.encode())
            h.update(a.tobytes())
    return h.hexdigest()[:12]


def redrawn(r, placed, by):
    """the row and placed frames with the Gemini redraw in place of the recoloured pictures: the four walk frames (phases 0, 2, 4, 6)
    each held for two phases, the idle the first walk frame breathing (BREATH_ROWS; south or east: the one that leans most when the first is under the O728 band), the O887 forms on the result; the placement,
    lean and canvas are those of the recoloured build (the redraw was cut back onto that canvas, never sheared)"""
    import numpy as np
    import fun_costume_motion as F
    import gemini_redraw as GR
    import oblique_lean as L
    canvas = placed[('walk', 0)][0].shape
    base = {}
    for d, name in enumerate(GR.DIRS):
        fr = [np.ascontiguousarray(a, np.uint8) for a in by[name]]
        if any(a.shape != canvas for a in fr):
            raise ValueError('%s: the redraw frames are not on the %s canvas' % (r['key'], canvas))
        for a in fr:
            a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
            a[a[..., 3] == 0] = 0
        base[('walk', d)] = [fr[i // 2] for i in range(WALK)]
        stand = 0   # the first walk frame; in south or east, when it stands under the O728 band, the one that leans most
        if d in (1, 2) and L.lean(fr[0]) < L.LEAN[0]:
            stand = max(range(len(fr)), key=lambda i: (round(L.lean(fr[i]), 1), -i))
        base[('idle', d)] = F.breath_cycle(fr[stand], IDLE, F.BREATH_ROWS)
    best = None
    for f in FORMS:
        cand = {kk: [K.form(a, f) for a in lst] for kk, lst in base.items()}
        off = K.rows_off(cand)
        if best is None or off < best[0]:
            best = (off, f, cand)
        if off <= ALLOW:
            break
    off, f, out = best
    out = _stand_on_rule(r, out)
    r = dict(r, idle=str(IDLE), idle_ms=str(D.idle_ms_for(IDLE)), craft=f, rows_off=str(off), colours=str(D.colours(out)),
             pixels=str(sum(P.opaque(a) for lst in out.values() for a in lst)), redraw=_sha12_redraw(by))
    return r, out


def _shift(a, dx, dy):
    import numpy as np
    out = np.zeros_like(a)
    h, w = a.shape[:2]
    ys, xs = np.nonzero(a[..., 3] > 0)
    if len(xs) and (xs.min() + dx < 0 or ys.min() + dy < 0 or xs.max() + dx >= w or ys.max() + dy >= h):
        raise ValueError('the redraw would leave its canvas when moved onto the standing point')
    out[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = a[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
    return out


def _stand_on_rule(r, placed):
    """every frame moved by one whole pixel shift so the outfit stands on the O585 point (gen_pixellab_monsters.measure_cells), as
    the recoloured build does: the cut aligns the redraw's feet to the reference frames, the standing measure is the outfit's own"""
    for _ in range(3):
        m = P.measure_cells(r, placed)
        dx, dy = int(round(P.TX - m['stand'][0])), int(round(m['want_y'] - m['stand'][1]))
        if not dx and not dy:
            break
        placed = {kk: [_shift(a, dx, dy) for a in lst] for kk, lst in placed.items()}
    return placed


def measure(dat, spr, key, did, new, redraw=None):
    """(table row, placed frames) of one donor outfit; with redraw (a folder of cut Gemini answers, REDRAW/KEY) its redraw"""
    raw = donor_frames(dat, spr, did)
    src = _sha12_frames(raw)
    full = motion(recolour_all(raw, RECIPES[key]))
    counts = {k: len(v) for k, v in full.items()}
    idle_p = max(D.MIN_IDLE, min(D.MAX_IDLE, max(counts[('idle', d)] for d in range(4))))
    sel0 = D.resample(full, idle_p, WALK)
    best = None
    for f in FORMS:
        sel = {kk: [K.form(a, f) for a in lst] for kk, lst in sel0.items()}
        k, n, disp, shift, frames = place(sel)
        placed = P.place_checked(frames, n, shift)
        off = K.rows_off(placed)
        if best is None or off < best[0]:
            best = (off, f, k, n, disp, placed)
        if off <= ALLOW:
            break
    off, f, k, n, disp, placed = best
    r = {'key': key, 'src': src, 'art': 'pack', 'new': str(new), 'tiles': '%dx%d' % (n, n), 'scale': '1.00',
         'lean': '%.2f' % k, 'disp': '%d:%d' % disp, 'float': '0', 'idle': str(idle_p), 'idle_ms': str(D.idle_ms_for(idle_p)),
         'walk': str(WALK), 'walk_ms': str(WALK_MS), 'walk_src': 'walk', 'west': 'own', 'east': 'own',
         'idle_frames': '/'.join(str(len(raw[('idle', d)])) for d in range(4)),
         'walk_frames': '/'.join(str(len(raw[('walk', d)])) for d in range(4)),
         'colours': str(D.colours(placed)), 'pixels': str(sum(P.opaque(a) for lst in placed.values() for a in lst)),
         'donor': str(did), 'craft': f, 'rows_off': str(off), 'recolour': recipe_text(RECIPES[key]), 'redraw': '-'}
    by = redraw_frames(redraw, key) if redraw else None
    if by is not None:
        r, placed = redrawn(r, placed, by)
    return r, placed


def _sha12_frames(raw):
    import hashlib
    h = hashlib.sha256()
    for k in sorted(raw):
        h.update(repr(k).encode())
        for a in raw[k]:
            h.update(a.tobytes())
    return h.hexdigest()[:12]


def frame_problems(r, placed):
    with _ours():
        return [_here(x) for x in D.frame_problems(r, placed)]


def measured(dat_path, spr_path, first=FIRST_NEW, keys=None, check_frames=True, redraw=None):
    """[(row, placed)] of the rows of MONSTERS (or the keys named) from the donor files"""
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    out = []
    for i, (key, did, _m) in enumerate(MONSTERS):
        if keys and key not in keys:
            continue
        try:
            r, placed = measure(dat, spr, key, did, first + i, redraw)
        except ValueError as e:
            raise SystemExit('donor outfit %d (%s): %s' % (did, key, e))
        bad = frame_problems(r, placed) if check_frames else []
        if bad:
            raise SystemExit('donor outfit %d (%s): %s' % (did, key, '; '.join(bad[:5])))
        out.append((r, placed))
    return out


def donor_sums(ms):
    return {r['new']: W.spec_digest(D.groups_of(r, placed)) for r, placed in ms}


def table_text(rs):
    return ','.join(HEADER) + '\n' + ''.join(','.join(r[k] for k in HEADER) + '\n' for r in rs)


def sums_text(sums):
    return ('# sha256 of each outfit (shapes, animator, every sprite slot) by outfit id, written by gen_donor2_monsters.py table --write (O1062)\n'
            + ''.join('%s %s\n' % (k, sums[k]) for k in sorted(sums, key=int)))


def sums_problems(dat, spr, table=None, sums=None, redraw=None):
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    ms = measured(dat, spr, int(t[0]['new']), redraw=redraw)
    out = []
    for (r, _p), old in zip(ms, t):
        diff = [k for k in HEADER if r[k] != old.get(k)]
        if diff:
            out.append('%s: the donor files give other %s than the table (run table --write)' % (old['key'], ', '.join(diff)))
    got = donor_sums(ms)
    for k in sorted(got, key=int):
        if got[k] != s.get(k):
            out.append('outfit %s: the donor files give another outfit than donor2_monsters.sums' % k)
    return out


# ---------------------------------------------------------------- the server map

def pool_looks(path=POOL):
    """{monster: look} of the committed bounty pool"""
    text = open(path, encoding='utf-8').read()
    return {m.group(1): int(m.group(2)) for m in re.finditer(r'\{name = "((?:[^"\\]|\\.)*)",[^}]*?\blook = (\d+)', text)}


def map_rows(table=None, pool=None):
    t = rows() if table is None else table
    have = pool_looks() if pool is None else pool
    by = {r['key']: int(r['new']) for r in t}
    return [(m, have.get(m), by.get(k)) for k, _d, m in MONSTERS]


def map_text(rows_):
    return ','.join(MAP_HEADER) + '\n' + ''.join('%s,%s,%s\n' % r for r in rows_)


def map_problems(table=None, pool=None):
    out = []
    for m, old, new in map_rows(table, pool):
        if old is None:
            out.append('%s is not in the bounty pool' % m)
        if new is None:
            out.append('%s: no row in donor2_monsters.csv' % m)
    return out


def write_map(check=False, path=MAP):
    text = map_text(map_rows())
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/monster/monster_donor2_looks.csv is not up to date (run gen_donor2_monsters.py looks)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


# ---------------------------------------------------------------- the pair

def build(dat, spr, out_dir, donor_dat, donor_spr, first=FIRST_NEW, log=print, redraw=None):
    """a pair of first - 1 outfits in -> one outfit per row in OUT_DIR; the donor files must give the committed table and sums"""
    from datspr import Dat
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair 122 after step 4)' % (n, first - 1))
    ms = measured(donor_dat, donor_spr, first, redraw=redraw)
    t = rows()
    for (r, _p), old in zip(ms, t):
        if any(r[k] != old.get(k) for k in HEADER):
            raise SystemExit('refused: %s is not the committed row (run table --write and commit)' % r['key'])
    sums = read_sums()
    for k, v in donor_sums(ms).items():
        if sums.get(k) != v:
            raise SystemExit('refused: outfit %s is not the one of donor2_monsters.sums' % k)
    for r, _p in ms:
        log('%s: outfit %s, %s idle %s / walk %s, craft %s (%s rows off), %s px' % (
            r['key'], r['new'], r['tiles'], r['idle'], r['walk'], r['craft'], r['rows_off'], r['pixels']))
    by = {r['new']: (r, placed) for r, placed in ms}
    return W.build(dat, spr, out_dir, None, table=[r for r, _p in ms], first=first, log=log,
                   specs_of=lambda r: D.groups_of(*by[r['new']]), flags_of=P.flags_of)


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def live(dat, spr, table=None, sums=None, first=FIRST_NEW, log=print, assets=None):
    """the pair holds every outfit at its id (gen_pixellab_monsters.live). A pair whose outfits end before is pending while
    client_pair.PAIR_ASSETS is under PAIR."""
    from datspr import Dat
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    n = len(Dat(dat).outfits)
    if n < int(t[-1]['new']):
        a = pair_assets() if assets is None else assets
        if a < PAIR:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the donor monsters come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the donor monsters end at %s' % (n, t[-1]['new'])]
    out = P.live(dat, spr, table=t, sums=s, first=first, root=os.path.join(tempfile.gettempdir(), 'no-sheets-o1062'),
                 log=log, accept_old=False, lean_check=lean_problems)
    return [_here(x).replace('pixellab_monsters.sums', 'donor2_monsters.sums') for x in out]


# ---------------------------------------------------------------- the preview (never committed)

def preview(out_dir, donor_dat, donor_spr, pair=None, log=print, redraw=None):
    """before / after sheets of the four standing pictures (2x), and an MP4 of the idle and walk of every monster on a pair floor"""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr
    os.makedirs(out_dir, exist_ok=True)
    dd, ds = Dat(donor_dat), Spr(donor_spr)
    ms = measured(donor_dat, donor_spr, check_frames=False, redraw=redraw)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
    except OSError:
        font = ImageFont.load_default()
    ground = None
    if pair:
        from datspr import render_thing
        pd, psp = Dat(pair[0]), Spr(pair[1])
        g = render_thing(pd.items[K.GROUND - 100], psp)
        ground = np.array(g.convert('RGBA')) if g is not None else None
    cw = 96 * 2
    half = (len(ms) + 1) // 2
    for part, chunk in enumerate((ms[:half], ms[half:])):
        im = Image.new('RGBA', (cw * 8 + 30, (cw + 24) * len(chunk)), (40, 37, 34, 255))
        dr = ImageDraw.Draw(im)
        for i, (r, placed) in enumerate(chunk):
            raw = donor_frames(dd, ds, int(r['donor']))
            for d in range(4):
                before = Image.fromarray(raw[('idle', d)][0]).resize((128, 128), Image.NEAREST)
                im.alpha_composite(before, (d * cw + 32, i * (cw + 24) + 24 + 64))
                a = placed[('idle', d)][0]
                after = Image.fromarray(a).resize((cw, cw), Image.NEAREST)
                if ground is not None:
                    tile = Image.fromarray(ground).resize((64, 64), Image.NEAREST)
                    for tx in range(3):
                        for ty in range(3):
                            im.alpha_composite(tile, (cw * 4 + 30 + d * cw + tx * 64, i * (cw + 24) + 24 + ty * 64))
                im.alpha_composite(after, (cw * 4 + 30 + d * cw, i * (cw + 24) + 24))
            dr.text((6, i * (cw + 24) + 4), '%s  %s -> %s (outfit %s, %s)' % (r['donor'], r['key'],
                    dict((k, m) for k, _d, m in MONSTERS)[r['key']], r['new'], r['craft']), font=font, fill=(235, 225, 210, 255))
        p = os.path.join(out_dir, 'donor2_before_after_%d.png' % (part + 1))
        im.save(p)
        log('wrote %s' % p)
    if shutil.which('ffmpeg'):
        frames_dir = tempfile.mkdtemp(prefix='donor2_mp4_')
        cols = 6
        rws = (len(ms) + cols - 1) // cols
        for t in range(48):
            im = Image.new('RGBA', (cols * cw, rws * cw), (40, 37, 34, 255))
            for i, (r, placed) in enumerate(ms):
                x0, y0 = (i % cols) * cw, (i // cols) * cw
                if ground is not None:
                    tile = Image.fromarray(ground).resize((64, 64), Image.NEAREST)
                    for tx in range(3):
                        for ty in range(3):
                            im.alpha_composite(tile, (x0 + tx * 64, y0 + ty * 64))
                d = (t // 12) % 4
                grp = 'walk' if (t // 24) % 2 else 'idle'
                lst = placed[(grp, (2, 1, 0, 3)[d])]
                a = lst[(t * 100 // (100 if grp == 'walk' else int(r['idle_ms']))) % len(lst)]
                im.alpha_composite(Image.fromarray(a).resize((cw, cw), Image.NEAREST), (x0, y0))
            im.convert('RGB').save(os.path.join(frames_dir, 'f%03d.png' % t))
        mp4 = os.path.join(out_dir, 'donor2_monsters.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '10', '-stream_loop', '2', '-i',
                        os.path.join(frames_dir, 'f%03d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', mp4], check=True)
        shutil.rmtree(frames_dir, ignore_errors=True)
        log('wrote %s' % mp4)


# ---------------------------------------------------------------- main

def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems() + map_problems() + write_map(check=True)
        for line in p:
            print('PROBLEM', line)
        print('donor2_monsters: %d rows, %d problems' % (len(rows()), len(p)))
        return 1 if p else 0
    if cmd == 'looks':
        p = map_problems() + write_map(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        print('monster_donor2_looks: %d rows, %d problems' % (len(MONSTERS), len(p)))
        return 1 if p else 0
    ddat, dspr, rd = W.opt(a, '--dat'), W.opt(a, '--spr'), W.opt(a, '--redraw')
    if cmd == 'table' and ddat and dspr:
        ms = measured(ddat, dspr, redraw=rd)
        rs = [r for r, _p in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(donor_sums(ms)))
            print('wrote %s and %s' % (TABLE, SUMS))
        return 0
    if cmd == 'sums' and ddat and dspr:
        p = problems() + sums_problems(ddat, dspr, redraw=rd)
        for line in p:
            print('PROBLEM', line)
        print('donor2_monsters sums: %d problems' % len(p))
        return 1 if p else 0
    if cmd == 'build' and len(a) == 3 and ddat and dspr:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(a[0], a[1], a[2], ddat, dspr, redraw=rd)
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
    if cmd == 'preview' and len(a) >= 1 and ddat and dspr:
        pair = None
        if '--pair' in a:
            i = a.index('--pair')
            pair = (a[i + 1], a[i + 2])
            del a[i:i + 3]
        preview(a[0], ddat, dspr, pair, redraw=rd)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
