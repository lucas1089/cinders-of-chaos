#!/usr/bin/env python3
"""The library drawing rules (O887, docs/SPRITE_CRAFT.md) applied to code-drawn art by code (O906; client pair 107).

Pure functions on RGBA pictures (H x W x 4 uint8) and a writer that puts changed things back into a pair in place. Used by
gen_ruined_heaven.py (its pair 107 form), gen_void_lip.py and gen_awakened_fx.py; tested by craft_fix_test.py.

    tone(a)               ramps turn hue: a colour map, the same for every picture (a colour gives the same colour everywhere,
                          so a ground, its borders and its void lips still join). Darks turn toward blue-violet and gain
                          saturation, lights turn toward warm and gain a little; mid tones stay. Bounded so the dead stone of
                          O859 stays dead: at most +0.11 saturation on the darkest shade, +0.035 on the lightest.
    outline(a)            selective outline: a near-black rim pixel takes the shade of the inside next to it (a dark shade of
                          the inner hue, lighter where the rim faces the light at the top left), never black.
    despeck(a, wrap)      a pixel that differs from all 8 neighbours by over 48 luma takes its neighbours' middle shade; a
                          visible pixel with no visible neighbour goes.
    clumps(a, wrap)       flat runs of 6 px or more get 2 x 1 / 2 x 2 clumps of the nearest other shade of the same hue in the
                          picture (5-40 luma away; else one step down its ramp) at seeded places (a function of the position mod
                          32 and the colour, so a tiling ground still tiles).
    rows_off(frames, kind) the craft_check rows off of a picture by its kind (the bar's band of its style).

Alpha never changes except where despeck drops a lone pixel; the glow level 144 of a lit piece is left alone. Needs numpy (the fx
venv of CI).
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import craft_check as cc  # noqa: E402

COOL = np.array([-0.62, -0.18, 1.0])      # rgb direction of a blue-violet tint (hue about 228)
WARM = np.array([1.0, 0.55, -0.55])       # and of a warm one (hue about 38)
DARK_SAT, LIGHT_SAT = 0.11, 0.035         # the most the tint adds at the darkest / lightest shade
MID_LO, MID_HI = 100.0, 168.0             # luma: below MID_LO the shade cools, above MID_HI it warms
SPAN = 90.0                               # luma over which the tint reaches its full amount
SHADES = 4                                # the outline's own dark shades: of the 4 most used colours
SAT_FULL = 0.35                           # a colour this saturated takes no tint (it has its own hue)


def luma(rgb):
    rgb = np.asarray(rgb, np.float64)
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def tone_colour(rgb):
    """the colour map of `tone` for an (N, 3) array of colours"""
    c = np.asarray(rgb, np.float64)
    L = luma(c)
    cool = np.clip((MID_LO - L) / SPAN, 0.0, 1.0)
    warm = np.clip((L - MID_HI) / SPAN, 0.0, 1.0)
    # a tint of the asked saturation: offset = sat * value along the direction, so a grey of value v gets saturation ~ sat
    v = np.maximum(c.max(-1), 1.0)
    sat = (c.max(-1) - c.min(-1)) / v
    keep = np.clip(1.0 - sat / SAT_FULL, 0.0, 1.0)     # a coloured material (blood, moss, gold) keeps its hue
    off = (cool * DARK_SAT * v * keep)[:, None] * COOL[None, :] + (warm * LIGHT_SAT * v * keep)[:, None] * WARM[None, :]
    out = c + off
    # keep the luma: shift all three channels by the luma lost or won
    out += (L - luma(out))[:, None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def tone(a):
    a = a.copy()
    m = a[..., 3] == 255
    if not m.any():
        return a
    cols, inv = np.unique(a[m][:, :3], axis=0, return_inverse=True)
    a[m, :3] = tone_colour(cols)[inv.ravel()]
    return a


def _nb(arr, dy, dx, wrap, fill):
    if wrap:
        return np.roll(np.roll(arr, dy, 0), dx, 1)
    return cc.shift(arr, dy, dx, fill)


def outline(a, lit_k=0.9, shade_k=0.42, black=40):
    """near-black rim pixels (max channel under `black`) take a dark shade of the inside next to them"""
    a = a.copy()
    al = a[..., 3]
    solid = al == 255
    rim = solid & ~cc.erode(solid)
    rgb = a[..., :3].astype(np.float64)
    blk = rim & (rgb.max(-1) < black)
    if not blk.any():
        return a
    src = solid & ~blk & (rgb.max(-1) >= black)
    s = np.zeros_like(rgb)
    n = np.zeros(al.shape)
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            w = 2.0 if max(abs(dy), abs(dx)) == 1 else 1.0
            s += _nb(np.where(src[..., None], rgb, 0.0), dy, dx, False, 0) * w
            n += _nb(src.astype(np.float64), dy, dx, False, 0) * w
    clear = ~solid
    lit = blk & (_nb(clear, 1, 0, False, True) | _nb(clear, 0, 1, False, True))      # open above or to the left
    k = np.where(lit, lit_k, shade_k)
    inside = np.where(n[..., None] > 0, s / np.maximum(n, 1)[..., None], np.array([70.0, 64.0, 74.0]))
    new = inside * k[..., None]
    mx = new.max(-1)
    new = np.where((mx < black + 4)[..., None], new * ((black + 4) / np.maximum(mx, 1))[..., None], new)
    # snap to a short set of shades: the picture's own colours (not black) and a dark shade of each of its most used colours,
    # so a palette piece stays a palette piece (a few new colours, not one per rim pixel)
    cols, cnt = np.unique(a[src][:, :3], axis=0, return_counts=True)
    if not len(cols):
        cols, cnt = np.array([[70, 64, 74]], np.uint8), np.array([1])
    top = cols[np.argsort(-cnt)[:SHADES]].astype(np.float64)
    extra = top * shade_k
    extra = np.where((extra.max(-1) < black + 4)[:, None], extra * ((black + 4) / np.maximum(extra.max(-1), 1))[:, None], extra)
    cand = np.concatenate([cols.astype(np.float64), np.rint(extra)])
    want = new[blk]
    j = ((want[:, None, :] - cand[None, :, :]) ** 2).sum(-1).argmin(1)
    a[blk, :3] = np.clip(cand[j], 0, 255).astype(np.uint8)
    return a


def despeck(a, wrap=False, t=48.0):
    a = a.copy()
    al = a[..., 3]
    solid = al == 255
    L = luma(a[..., :3])
    vis = al > 0
    if not wrap:
        vn = np.zeros(al.shape, np.int32)
        for dy, dx in cc.N8:
            vn += _nb(vis, dy, dx, False, False)
        lone = vis & (vn == 0)
        a[lone] = 0
        solid &= ~lone
    inner = solid if wrap else cc.erode(solid)
    diff = inner.copy()
    stack = []
    for dy, dx in cc.N8:
        nl = _nb(L, dy, dx, wrap, -1000.0)
        diff &= np.abs(nl - L) > t
        stack.append(nl)
    if not diff.any():
        return a
    ys, xs = np.nonzero(diff)
    H, W = L.shape
    for y, x in zip(ys, xs):
        cand = []
        for dy, dx in cc.N8:
            yy, xx = (y - dy) % H, (x - dx) % W
            if (wrap or (0 <= y - dy < H and 0 <= x - dx < W)) and a[yy, xx, 3] == 255:
                cand.append((float(L[yy, xx]), yy, xx))
        if cand:
            cand.sort()
            _l, yy, xx = cand[len(cand) // 2]
            a[y, x, :3] = a[yy, xx, :3]
    return a


def _hash(x, y, key):
    return ((x * 7 + y * 13 + key * 5 + (x * y) % 11) % 9)


def clumps(a, wrap=False, run=6, share=2):
    """break flat runs of `run` px or more: at seeded places a 2 px clump of the nearest other shade (by luma, same hue family)"""
    a = a.copy()
    solid = a[..., 3] == 255
    if not solid.any():
        return a
    rgb = a[..., :3].astype(np.int64)
    key = rgb[..., 0] << 16 | rgb[..., 1] << 8 | rgb[..., 2]
    K = np.where(solid, key, -1)
    H, W = K.shape
    cols = np.unique(K[K >= 0])
    if len(cols) < 2:
        return a
    crgb = np.stack([(cols >> 16) & 255, (cols >> 8) & 255, cols & 255], -1)
    cl = luma(crgb)
    ch, cs, _cv = cc.hsv(crgb.astype(np.uint8))
    grey = cs < 0.12
    nearest = {}
    for i, c in enumerate(cols):
        dl = np.abs(cl - cl[i])
        same = (grey & grey[i]) | (~grey & ~grey[i] & (np.abs(cc.hue_delta(ch, ch[i])) < 25))
        d = np.where(same & (dl >= 5) & (dl <= 40), dl + 0.2 * np.abs(crgb - crgb[i]).sum(-1), 1e9)
        d[i] = 1e9
        j = int(d.argmin())
        if d[j] < 1e8:
            nearest[int(c)] = crgb[j]
        else:       # no shade of its own hue in the picture: one step down the ramp (darker, the colour map's cooler turn)
            nearest[int(c)] = tone_colour(np.clip(crgb[i:i + 1] * 0.9, 0, 255))[0]
    # run lengths along each row (wrapping for a ground)
    Kx = np.concatenate([K, K, K], 1) if wrap else K
    brk = np.ones(Kx.shape, bool)
    brk[:, 1:] = Kx[:, 1:] != Kx[:, :-1]
    rid = np.cumsum(brk.ravel()).reshape(Kx.shape)
    rlen = np.bincount(rid.ravel())[rid]
    if wrap:
        rlen = rlen[:, W:2 * W]
    long_ = (rlen >= run) & (K >= 0)
    out = a.copy()
    for y in range(H):
        for x in range(W):
            if not long_[y, x] or _hash(x % 32, y % 32, int(K[y, x]) % 97) >= share:
                continue
            c = nearest.get(int(K[y, x]))
            if c is None:
                continue
            for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1)):
                yy, xx = y + dy, x + dx
                if wrap:
                    yy, xx = yy % H, xx % W
                elif not (yy < H and xx < W):
                    continue
                if (dy == 1 and _hash(x % 32, (y + 5) % 32, 3) >= 4):
                    continue
                if K[yy, xx] == K[y, x]:
                    out[yy, xx, :3] = c
    return out


def rows_off(frames, kind, bar=None, ms=None):
    """[(metric, value, lo, hi)] of the rows off of a picture (frames: one or more) by its craft kind"""
    bar = bar or cc.load_bar()
    res = cc.measure(list(frames), kind, ms=ms)
    if res is None:
        return []
    return [(m, v, lo, hi) for m, v, lo, hi, ok, _fix in cc.check(res, kind, bar) if not ok]


def kind_of(group, kind, w, h, phases=1):
    """the craft kind of a table row of the code-drawn sets (ground, border, wall, decor...)"""
    if group == 'ground':
        return 'liquid' if phases > 1 else 'ground'
    if group in ('border', 'face', 'voidlip'):
        return 'border'
    if phases > 1:
        return 'light'
    if kind == 'stump':
        return 'wall'
    if w * h > 1:
        return 'decor_multi'
    return 'decor_small'


# ------------------------------------------------------------------------------------------------ pair writer
def write_in_place(dat_path, spr_path, out_dir, change, log=print):
    """write a pair whose things are changed in place: `change(things, store) -> {(cat, id): TS}`; every other entry and every
    old sprite record stays byte for byte, new sprites are appended (anim_fixes.Store). Returns the edited map."""
    import anim_fixes as AF
    import import_donor_things as idt
    from datspr import Spr
    if os.path.abspath(os.path.dirname(os.path.abspath(dat_path))) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    d = open(dat_path, 'rb').read()
    spr = Spr(spr_path)
    if not (spr.u32count and spr.alpha):
        raise SystemExit('not an alpha u32 spr')
    things = idt.parse_dat(d, idt.OUR_KINDS)
    store = AF.Store(spr)
    edited = change(things, store)
    for (cat, tid), ts in edited.items():
        t = ts.orig
        if idt.entry_bytes(t.cat, t.flags, t.groups) != d[t.raw[0]:t.raw[1]]:
            raise SystemExit('%s %d: its entry does not round-trip; refusing' % (cat, tid))
    out_size = len(spr.m) + 4 * len(store.recs) + sum(len(r) for r in store.recs)
    os.makedirs(out_dir, exist_ok=True)
    st = os.statvfs(out_dir)
    if st.f_bavail * st.f_frsize < out_size + len(d) + (64 << 20):
        raise SystemExit('not enough disk space for the output pair')
    out = bytearray(d[:things['item'][0].raw[0]])
    for cat in AF.CATS:
        for t in things[cat]:
            ts = edited.get((cat, t.id))
            out += ts.entry() if ts else d[t.raw[0]:t.raw[1]]
    nd, ns = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    open(nd, 'wb').write(out)
    idt.write_spr(ns, spr.signature, spr.m, spr.count, store.recs)
    ms = Spr(ns)
    assert ms.count == spr.count + len(store.recs) and ms.signature == spr.signature
    nt = idt.parse_dat(bytes(out), idt.OUR_KINDS)
    same = 0
    for cat in AF.CATS:
        assert len(nt[cat]) == len(things[cat]), cat
        for to, tn in zip(things[cat], nt[cat]):
            if (cat, to.id) not in edited:
                assert out[tn.raw[0]:tn.raw[1]] == d[to.raw[0]:to.raw[1]], (cat, to.id, 'old entry changed')
                same += 1
    for sid, pix in store.pix.items():
        got = ms.sprite(sid)
        assert got is not None and (got == pix).all(), ('new sprite differs', sid)
    for sid in range(1, spr.count + 1):
        x, y = int(spr.offs[sid - 1]), int(ms.offs[sid - 1])
        assert (x == 0) == (y == 0), ('slot emptiness changed', sid)
        if x:
            n = 5 + int.from_bytes(spr.m[x + 3:x + 5], 'little')
            assert spr.m[x:x + n] == ms.m[y:y + n], ('old record changed', sid)
    log('wrote %s, %s: %d entries changed in place, %d byte-identical, %d sprite records appended, %d old records identical' % (
        nd, ns, len(edited), same, len(store.recs), spr.count))
    return edited
