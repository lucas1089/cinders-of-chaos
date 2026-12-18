"""Plateaus and cliffs over several floors with ramps (O744, server/README.md "Plateaus and cliffs (O744)").

Plan field `plateaus` (off by default, so a held plan keeps its bytes):

    "plateaus": {"count": 3, "size": [12, 18], "height": [1, 2], "ramps": [1, 2], "zones": ["ridge", "crags"]}

A plateau is a raised walkable region one floor up (z - 1) over a zone of floor 1, and for height 2 a second, smaller
tier on top of it (z - 2). Pieces, all from our tables (no new id):
  * the cliff: the biome's rock family (the view frame family, `mountain` 919 in the open biomes, `earth` in a cave)
    whose border set runs over any lower ground (`gravel` 4468-4479 for the mountain, `dirt_wall` for the earth). Our
    art has no cliff or ledge piece of its own (art_items.csv holds none), so the cliff is the generator's own mountain
    edge: the plateau's footprint is mountain ground on the floor below (the cliff face, not walkable) and the gravel
    pieces lie on the tiles round it (the cliff foot, blocking as the generator's rock edges are).
  * the top: the footprint again one floor up with the ground that lay under it; its outer ring is mountain again (the
    lip, closed except at the ramps) and the gravel pieces on the tiles inside the lip; the rest is walkable.
  * the ramps: our stair brush (O740, the rule of a plan's `stairs` connection): the stone stairs on the floor below
    lead up to the tile one step their way of the stairs ground 411 above; stepping on 411 goes down one step the
    other way of the stone stairs. Two headings (area_plan_core.STAIR_HEADINGS, O745): 3687 up north, cut into a south
    facing edge, and 3688 up west, cut into an east facing edge (the base items hold no stone stairs up east or south).
    A ramp is a notch three tiles wide in the cliff and in the lip, the stairs in its middle, the landing below it and
    the tile beyond the stairs ground clear.

O885: at client pair 104 or more in a biome of the sky island kit's grounds the faces are the kit's cliff blocks (2 x 2,
their tops the lip; the cells over them on the floor above stay unbuilt, the rest of the ring is the kit void under the
kit's cloud rim, so every edge of the top reads as an edge). Below it, and in any other biome, the O744 / O746 look.

O894: outside the kit look the cells a floor above hides one floor down (hidden_cliff) are cliff ground, so the cliff
foot's border set runs round them and the lip's north and west edges meet the floor below in view with an edge;
border_gaps counts every ground contact in view with no piece (0 on every plan).

Pure Python on the compiled tiles; area_plan_compile.py calls place_all after the buildings and before the teleports,
spawns and decoration, then qa on the final tiles.
"""
import csv
import os
import random

import area_plan_core as C
import client_pair
import map_tile_rules as MR

# O746: the cliff pieces of our own (client/tools/sprites/gen_cliff_art.py), used when the compile is told the client pair
# carries them (plan field plateaus.pair or compile_plan(client_pair=...) >= client_pair.PAIR_CLIFF); below it the O744 look
CLIFF_ART = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         'client', 'tools', 'sprites', 'art_import', 'cliff_art.csv')
LIP_FAM = 'cliff_lip'       # the pseudo family of the lip cells on a floor above (their border set is the art's lip)
# O885: the sky island kit's cliff blocks (client/tools/sprites/gen_sky_kit.py, family kit_cliff), the faces of a plateau in a
# biome of the kit grounds when the compile is told a pair of client_pair.PAIR_SKY_KIT or more; below it the O746 faces
SKY_KIT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       'client', 'tools', 'sprites', 'art_import', 'sky_kit.csv')
KIT_ROCK = 'kit_rock'       # O885: the pseudo family of the hidden footprint (the kit void ground, no border round it)
KIT_FACES = dict(s=('s', 's_1', 's_2', 's_3'), e=('e', 'e_1', 'e_2', 'e_3'), se=('se', 'se_1', 'se_2', 'se_round'))

D8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
CLEAR = 2           # tiles between a plateau (with its cliff foot) and a route, a building, a crossing or another plateau
WATER_CLEAR = 3     # tiles between a plateau's cliff foot and any water
ARRIVAL_CLEAR = 4   # Chebyshev tiles from the arrival
LEDGE = 4           # height 2: the upper tier lies LEDGE + 1 tiles inside the lower footprint
MIN_TOP = 12        # walkable tiles a tier needs on top
SHAPES = 4          # shapes tried per size
MIN_TWO = 17        # tiles a side of the lower footprint of a plateau of height 2 (validator and placing)
SPACING = 6         # columns between two ramps of one tier


class PlateauError(Exception):
    pass


def spec(plan):
    """the plan's `plateaus` with its defaults, or None when there are none"""
    p = plan.get('plateaus')
    if not p or not p.get('count'):
        return None
    rng_of = lambda v, d: (v, v) if isinstance(v, int) else tuple(v or d)
    return dict(count=p['count'], size=tuple(p.get('size', (12, 16))), height=rng_of(p.get('height'), (1, 1)),
                ramps=rng_of(p.get('ramps'), (1, 2)), zones=list(p.get('zones', ())), pair=p.get('pair', 0),
                pool=bool(p.get('pool')))


POOL_FAMS = ('lava', 'hell_lava', 'nat_lava', 'nat_redlava', 'p24_lava', 'water_deep')
POOL_IN = 3         # O1054: the pool of a ring plateau lies this many tiles inside the top's lip (a walkable ring of 2)


def pool_family(meta):
    """O1054: the blocking pool family of the biome for a ring plateau (lava first, then deep water), or None"""
    fams = meta['families']
    for f in POOL_FAMS:
        if f in fams and not fams[f].get('walk', True) and fams[f]['grounds'] and fams[f]['grounds'][0] is not None:
            return f
    return None


def pool_cells(lv):
    """O1054: (level, cells) of the pool of a ring plateau: the top level's built cells POOL_IN inside its edge, off the
    stairs of that level by 2"""
    L = max(lv)
    d = lv[L]
    P = erode(d['built'], POOL_IN) - ring(d['stairs_top'] | d['stairs_low'], 2) - d['stairs_top'] - d['stairs_low']
    # a ragged shore: about two in five cells of the pool's own edge, picked by position, stay ground (no square pool)
    P = P - {c for c in rim(P) if (c[0] * 73 + c[1] * 151) % 5 < 2}
    P = erode(P, 0)
    if P:
        P = max(_groups(P), key=lambda g: (len(g), min(g)))
        # no lone corner: a pool cell keeps two pool sides
        P = {c for c in P if sum((c[0] + dx, c[1] + dy) in P for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 2}
    return L, set(P)


def cliff_art(palette, path=CLIFF_ART):
    """the server ids of one palette of the O746 cliff pieces -> dict(face={piece: id}, lip={border piece name: id})"""
    out = dict(face={}, lip={})
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['palette'] != palette:
                continue
            if r['piece'].startswith('lip_'):
                out['lip'][r['piece'][4:]] = int(r['server_id'])
            else:
                out['face'][r['piece']] = int(r['server_id'])
    return out


def cliff_palette(cfam):
    """the art's palette of a cliff family: brown earth for the cave's earth, grey stone otherwise"""
    return 'earth' if cfam == 'earth' else 'stone'


def art_on(sp, client_pair_=None):
    """the compile draws the O746 cliff pieces: the pair it was told (the compile option over the plan field) has them"""
    pair = client_pair_ if client_pair_ is not None else (sp or {}).get('pair', 0)
    return bool(pair) and pair >= client_pair.PAIR_CLIFF


def kit_on(sp, meta, client_pair_=None):
    """O885: the faces are the sky island kit's cliff blocks: the pair the compile was told has the kit and the biome lays
    the kit grounds (the sky isle, or a sky theme with the kit overlay)"""
    pair = client_pair_ if client_pair_ is not None else (sp or {}).get('pair', 0)
    return bool(pair) and pair >= client_pair.PAIR_SKY_KIT and 'kit_marble' in (meta.get('families') or {})


def kit_cliffs(path=SKY_KIT):
    """the server ids of the kit's cliff blocks -> {piece: id}"""
    out = {}
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['family'] == 'kit_cliff':
                out[r['piece']] = int(r['server_id'])
    return out


def kit_face_pieces(F, blocked=()):
    """the kit's cliff blocks (O885) a footprint F wants on the floor below it -> {cell of F: piece}. A block is 2 x 2:
    its top lies on the tile up and left, where the floor above is drawn, and its face on the cell. The cell's south (S) and
    east (E) neighbours pick it as cliff_face_pieces does: S out E in the south face (its west end where the west neighbour
    is out), S in E out the east face (its north end where the north neighbour is out), both out the outer corner, both in
    the inner corner; four variants by position. The ends are blocks of their own, so nothing spills beside F."""
    F = set(F)
    faces = {}
    for x, y in sorted(F, key=lambda t: (t[1], t[0])):
        if (x + 1, y + 1) in F:
            continue
        s, e = (x, y + 1) in F, (x + 1, y) in F
        var = (x * 7 + y * 13) % 4
        if not s and e:
            faces[(x, y)] = 's_end_w' if (x - 1, y) not in F else KIT_FACES['s'][var]
        elif s and not e:
            faces[(x, y)] = 'e_end_n' if (x, y - 1) not in F else KIT_FACES['e'][var]
        elif not s:
            faces[(x, y)] = KIT_FACES['se'][var]
        else:
            faces[(x, y)] = 'in_se'
    return faces


# ------------------------------------------------------------------------------------------------ shapes
def shape(rng, w, h, wander=None):
    """a footprint of w x h tiles: rows whose west and east edges wander by a tile, the corners cut, never round or
    square; the last rows only narrow downwards and the first ones only widen (no one tile spike) -> {(dx, dy)}"""
    if w < 5 or h < 5:
        raise PlateauError('a plateau is at least 5 x 5 tiles')
    lim = wander or max(1, w // 6)
    left, right = [], []
    lo, hi = rng.randint(0, 1), w - 1 - rng.randint(0, 1)
    for _y in range(h):
        lo = min(lim, max(0, lo + rng.choice((-1, 0, 0, 1))))
        hi = max(w - 1 - lim, min(w - 1, hi + rng.choice((-1, 0, 0, 1))))
        left.append(lo)
        right.append(hi)
    med = lambda v: [sorted(v[max(0, y - 1):y + 2])[len(v[max(0, y - 1):y + 2]) // 2] for y in range(len(v))]
    left, right = med(left), med(right)         # no edge that steps out for one row only
    cut = [rng.randint(1, 2) for _k in range(4)]     # nw, ne, sw, se corner cuts
    for k in range(2):
        left[k] += max(0, cut[0] - k)
        right[k] -= max(0, cut[1] - k)
        left[h - 1 - k] += max(0, cut[2] - k)
        right[h - 1 - k] -= max(0, cut[3] - k)
    tail = max(3, h // 3)
    for y in range(h - tail, h):            # narrowing towards the south edge (the ramps' side)
        left[y] = max(left[y], left[y - 1])
        right[y] = min(right[y], right[y - 1])
    for y in range(min(3, h) - 2, -1, -1):  # widening from the north edge
        left[y] = max(left[y], left[y + 1])
        right[y] = min(right[y], right[y + 1])
    moved = True
    while moved:            # a row that steps out past both its neighbours steps back
        moved = False
        for y in range(1, h - 1):
            if left[y] < min(left[y - 1], left[y + 1]):
                left[y], moved = min(left[y - 1], left[y + 1]), True
            if right[y] > max(right[y - 1], right[y + 1]):
                right[y], moved = max(right[y - 1], right[y + 1]), True
    return {(x, y) for y in range(h) for x in range(left[y], right[y] + 1)}


def ring(cells, d=1):
    """the cells within Chebyshev d of `cells` and not in it"""
    out = set()
    for x, y in cells:
        for dx in range(-d, d + 1):
            for dy in range(-d, d + 1):
                out.add((x + dx, y + dy))
    return out - set(cells)


def rim(cells):
    """the cells of `cells` with a neighbour outside it"""
    cells = set(cells)
    return {(x, y) for x, y in cells if any((x + dx, y + dy) not in cells for dx, dy in D8)}


def erode(cells, k):
    """the cells whose square of radius k lies inside `cells`"""
    cells = set(cells)
    return {(x, y) for x, y in cells
            if all((x + dx, y + dy) in cells for dx in range(-k, k + 1) for dy in range(-k, k + 1))}


def _axes(h):
    """(step up, step along the edge) of a ramp heading"""
    f = C.STAIR_HEADINGS[h][1]
    return f, (-f[1], f[0])


def ramp_spots(cells, h='n'):
    """(x, y) of the cells where a ramp of heading h fits: an edge facing away from the way up (south for 'n', east
    for 'w') flat over five tiles, two rows deep over the three middle ones and the lip behind it whole"""
    cells = set(cells)
    (fx, fy), (lx, ly) = _axes(h)
    out = []
    for x, y in sorted(cells, key=lambda t: (t[1], t[0])):
        along = [(x + i * lx, y + i * ly) for i in range(-2, 3)]
        if all(c in cells and (c[0] - fx, c[1] - fy) not in cells and (c[0] + fx, c[1] + fy) in cells for c in along) \
                and all((c[0] + 2 * fx, c[1] + 2 * fy) in cells for c in along) \
                and all((c[0] + 3 * fx, c[1] + 3 * fy) in cells for c in along[1:4]):
            out.append((x, y))
    return out


def _rh(r):
    """((x, y), heading) of a ramp given as (x, y) (up north) or (x, y, heading)"""
    return (r[0], r[1]), (r[2] if len(r) > 2 else 'n')


def notch(r):
    (x, y), h = _rh(r)
    _f, (lx, ly) = _axes(h)
    return {(x - lx, y - ly), (x, y), (x + lx, y + ly)}


def levels_of(G, ramps1, G2=None, ramps2=()):
    """the solid (cliff ground) and built cells of each level, relative: level 0 = the base floor, 1 = z - 1, 2 = z - 2.
    -> {level: dict(solid, built, stairs_low, stairs_top)}; built None on level 0 (the base floor's own tiles)"""
    N1 = set().union(*[notch(r) for r in ramps1]) if ramps1 else set()
    N2 = set().union(*[notch(r) for r in ramps2]) if ramps2 else set()
    c1 = {_rh(r)[0] for r in ramps1}
    c2 = {_rh(r)[0] for r in ramps2}
    heads = dict(_rh(r) for r in list(ramps1) + list(ramps2))
    lv = {0: dict(solid=set(G) - N1, built=None, stairs_low=c1, stairs_top=set(), heads=heads, face=set(G) - N1),
          1: dict(solid=(rim(G) - N1) | ((set(G2) - N2) if G2 else set()), built=set(G),
                  stairs_low=c2, stairs_top=c1, heads=heads, face=(set(G2) - N2) if G2 else set())}
    if G2:
        lv[2] = dict(solid=rim(G2) - N2, built=set(G2), stairs_low=set(), stairs_top=c2, heads=heads, face=set())
    return lv


def under(cells):
    """O894: the cells a floor above hides one floor down: it is drawn one tile up and left, so the tile (x, y) of the
    floor above covers (x - 1, y - 1) below"""
    return {(x - 1, y - 1) for x, y in cells}


def hidden_cliff(lv):
    """O894: per level the cells hidden under the floor above that are not cliff yet -> {level: cells}. They become
    cliff ground, so the ring past them, the tiles next to the lip in view, takes the cliff's border pieces: the lip's
    north and west edges meet the floor below with an edge, as the faces do on the south and east. Never a stairs cell;
    on a floor above only the tiles the level builds."""
    out = {}
    for L, d in lv.items():
        up = lv.get(L + 1)
        if not up or not up['built']:
            continue
        h = under(up['built']) - d['solid'] - d['stairs_low'] - d['stairs_top']
        if L:
            h &= d['built']
        out[L] = h
    return out


def cliff_face_pieces(F, blocked=()):
    """the cliff pieces of O746 (gen_cliff_art.py) a footprint F wants on the floor below it -> (faces, ends):
    faces {cell of F: piece}, ends {cell next to F: [piece]}. A tile of F shows its rock when its south-east neighbour is
    not in F (the floor above is drawn 32 px up and left); its south (S) and east (E) neighbours pick the piece:
    S out E in a south face, S in E out an east face, both out the outer corner, both in the inner corner. Where a
    south face ends on the west (its west neighbour out) its end spills onto that tile (outer_sw); where an east face
    ends on the north, onto the tile north of it (outer_ne). The two variants of a face alternate by position. No end
    goes on a tile of `blocked` (the stairs)."""
    F = set(F)
    blocked = set(blocked)
    faces, ends = {}, {}
    for x, y in sorted(F, key=lambda t: (t[1], t[0])):
        if (x + 1, y + 1) in F:
            continue
        s, e = (x, y + 1) in F, (x + 1, y) in F
        var = 'ab'[(x * 7 + y * 13) % 2]
        faces[(x, y)] = ('face_s_' + var if e else 'outer_se') if not s else ('inner_se_' + var if e else 'face_e_' + var)
        if not s and (x - 1, y) not in F and (x - 1, y) not in blocked:
            ends.setdefault((x - 1, y), []).append('outer_sw')
        if not e and (x, y - 1) not in F and (x, y - 1) not in blocked:
            ends.setdefault((x, y - 1), []).append('outer_ne')
    return faces, ends


def pieces_for(cell, fam_at, bd):
    """the border piece ids a cell wants from every higher family round it (map_tile_rules.border_pieces, our
    generator's rule; a family over this one or over any), lower families first -> (ids, cliff piece ids); None when
    a set the cell needs is not whole in our tables"""
    x, y = cell
    f = fam_at(cell)
    near = {}
    for dx, dy in D8:
        g = fam_at((x + dx, y + dy))
        if g and g != f and bd['fz'].get(g, 0) > bd['fz'].get(f, 0):
            near.setdefault(g, set()).add((dx, dy))
    ids, cliff = [], []
    for g in sorted(near, key=lambda g: (bd['fz'][g], g)):
        setname = bd['rules'].get((g, f)) or bd['rules'].get((g, '*'))
        if not setname:
            continue
        names = bd['pieces'].get(setname)
        if names is None:
            return None
        m = near[g]
        got = [names[n] for n in MR.border_pieces((0, -1) in m, (1, 0) in m, (0, 1) in m, (-1, 0) in m, (1, -1) in m,
                                                  (-1, -1) in m, (1, 1) in m, (-1, 1) in m)]
        ids += got
        if g == bd['cfam'] or g == LIP_FAM:
            cliff += got
    return ids, cliff


# ------------------------------------------------------------------------------------------------ placing
def cliff_of(meta, mats):
    """(family, ground id, {piece name: id}) of the cliff: the view frame family when its border set runs over any
    lower ground and is whole in our tables, else the mountain"""
    fr = (meta.get('frame') or {}).get('family')
    for fam in (fr, 'mountain'):
        if not fam:
            continue
        setname = mats.get('over_any', {}).get(fam)
        d = mats['families'].get(fam)
        if setname and d and not d['walk'] and setname in mats.get('pieces', {}):
            return fam, d['grounds'][0], mats['pieces'][setname]
    raise PlateauError('the biome has no cliff family (a blocking rock whose border set runs over any ground)')


def place_all(plan, zrect, walk, tiles, special, avoid, arrival, meta, mats, kit, seed, E, Wn, reach_fn, link_edges,
              client_pair_=None):
    """place and stamp every plateau. Changes tiles and walk. avoid: tiles a plateau and its cliff foot keep CLEAR from
    (routes, buildings, crossings); reach_fn(walk, edges) -> {tile: steps}.
    -> dict(records, edges, extra (tiles above the plan's floors), foot (the base footprints and cliff feet, for the
    outline), special, prot, skip_border (the stairs on the floor below), open_ok (the stairs grounds above, open to
    the south), top (zone -> walkable tiles on top), ids (pieces and grounds laid))"""
    sp = spec(plan)
    res = dict(records=[], edges=[], extra=set(), foot=set(), special=set(), prot=set(), skip_border=set(), open_ok=set(),
               top={}, ids=set(), grounds=set(), cliff=dict(family=None, ground=None))
    if not sp:
        return res
    stairs_up = {h: kit['brushes'][key] for h, (key, _s) in C.STAIR_HEADINGS.items()}
    stairs_ground = kit['brushes']['stairs_down_ground']
    try:
        cfam, cground, names = cliff_of(meta, mats)
    except PlateauError as e:
        E('plateaus: %s' % e)
        return res
    border_ids = {i for s_ in (meta['sets'].values() if isinstance(meta['sets'], dict) else []) for i in s_}
    fam_of = {}
    for f, d in meta['families'].items():
        for g in d['grounds']:
            if g is not None:
                fam_of.setdefault(g, f)
    fz = {f: d['z'] for f, d in meta['families'].items()}
    fz.setdefault(cfam, mats['families'][cfam]['z'])
    rules = {(r_['over'], r_['under']): r_['set'] for r_ in meta['borders']}
    rules.setdefault((cfam, '*'), mats['over_any'][cfam])
    bd = dict(cfam=cfam, cground=cground, fam_of=fam_of, fz=fz, rules=rules, pieces=mats.get('pieces', {}),
              fwalk={f: d.get('walk', True) for f, d in meta['families'].items()}, border_ids=border_ids, used=set(), art=None)
    if art_on(sp, client_pair_):     # O746: our cliff faces below, our lip set on the floors above
        art = cliff_art(cliff_palette(cfam))
        if kit_on(sp, meta, client_pair_):      # O885: the kit's cliff blocks as the faces and the lip (see _stamp_sets)
            art = dict(art, face=kit_cliffs(), kit=True, lip={})
            cground = meta['families']['kit_void']['grounds'][0]
            bd['cground'] = cground
            bd['fz'][KIT_ROCK] = -1
        bd['art'] = art
        bd['fz'][LIP_FAM] = bd['fz'][cfam]
        bd['rules'][(LIP_FAM, '*')] = 'cliff_lip_' + cliff_palette(cfam)
        bd['pieces'] = dict(bd['pieces'], **{'cliff_lip_' + cliff_palette(cfam): art['lip']})
    if sp['pool']:      # O1054: the pool family of a ring plateau
        pf = pool_family(meta)
        if pf:
            bd['pool'], bd['pool_ground'] = pf, meta['families'][pf]['grounds'][0]
            bd['fam_ground'] = {f: d['grounds'][0] for f, d in meta['families'].items() if d['grounds']}
        else:
            Wn('plateaus: the biome has no pool ground (lava or deep water); the plateaus have no pool')
    water = {k for k, t in tiles.items() if (fam_of.get(t['ground']) or '').startswith('water')}
    pick = sp['zones'] or [z['id'] for z in sorted(plan['zones'], key=lambda z: z['id'])
                           if z['floor'] == 1 and z.get('role', 'hunt') not in ('boss', 'camp') and not z.get('pz')]
    pick = sorted(pick, key=lambda zid: (-(zrect[zid][2] - zrect[zid][0] + 1) * (zrect[zid][3] - zrect[zid][1] + 1), zid)) \
        if not sp['zones'] else pick
    if not pick:
        E('plateaus: no zone to put them in (floor 1, not the boss room, the camp or a protection zone)')
        return res
    bad = {}            # tile -> why a plateau keeps off it

    def keep_off(cells, why, d):
        for t in cells:
            for dx in range(-d, d + 1):
                for dy in range(-d, d + 1):
                    bad.setdefault((t[0] + dx, t[1] + dy, t[2]), why)
    keep_off(avoid, 'a route, a building or a crossing', CLEAR)
    keep_off(special, 'a special tile', 2)
    keep_off(water, 'water', WATER_CLEAR)
    for k in range(sp['count']):
        zid = pick[k % len(pick)]
        rng = random.Random(seed * 389 + k * 7919 + 11)
        height = rng.randint(*sp['height'])
        lo, hi = sp['size']
        w = rng.randint(lo, hi)
        h = rng.randint(max(lo, w - 3), min(hi, w + 3))
        floor_ = max(lo - 2, 5 if height == 1 else MIN_TWO)
        rec = None
        tries, why = [], {}
        while rec is None and min(w, h) >= floor_:
            for _shape_try in range(SHAPES):
                G = shape(random.Random(rng.random()), w, h, 1 if height == 2 else None)
                G2 = None
                if height == 2:
                    G2 = erode(G, LEDGE)
                    G2 = max(_groups(G2), key=len) if G2 else set()
                    if len(erode(G2, 2)) < MIN_TOP:     # the upper tier: its lip, its cliff foot and room on top
                        why['no room for the upper tier'] = why.get('no room for the upper tier', 0) + 1
                        continue
                rec = _site(k, zid, height, G, G2, zrect[zid], walk, tiles, bad, arrival, bd, sp, rng,
                            res, reach_fn, link_edges, stairs_up, stairs_ground, why)
                if rec is not None:
                    break
            tries.append('%dx%d' % (w, h))
            if w >= h and w - 2 >= floor_:      # the longer side first, then both
                w -= 2
            elif h - 2 >= floor_:
                h -= 2
            else:
                w, h = w - 2, h - 2
        if rec is None:
            E('plateau %d (height %d) in zone %s: no room for it (tried %s); make the zone bigger, the plateau smaller or '
              'keep the routes and buildings off its middle; places refused: %s' % (k + 1, height, zid, ', '.join(tries),
                                                                  ', '.join('%s %d' % kv for kv in sorted(why.items(), key=lambda kv: -kv[1]))))
            continue
        res['records'].append(rec)
        for c in rec['clear']:
            bad.setdefault(c, 'plateau %s' % rec['id'])
    used = {stairs_up[r_['heading']] for rec_ in res['records'] for r_ in rec_['ramps']}
    kit = bool(bd['art'] and bd['art'].get('kit'))
    res['ids'] |= {cground, stairs_ground} | (set() if kit else set(names.values())) | bd['used'] | (used or {stairs_up['n']})
    res['grounds'] |= {cground, stairs_ground}
    res['cliff'] = dict(family=cfam, ground=cground,
                        art=('kit' if bd['art'].get('kit') else cliff_palette(cfam)) if bd['art'] else None,
                        lip_ids=sorted(bd['art']['lip'].values()) if bd['art'] else [])
    return res


def _groups(cells):
    cells, out = set(cells), []
    while cells:
        s = cells.pop()
        g, st = {s}, [s]
        while st:
            x, y = st.pop()
            for dx, dy in D8:
                n = (x + dx, y + dy)
                if n in cells:
                    cells.discard(n)
                    g.add(n)
                    st.append(n)
        out.append(g)
    return out


def _spaced(s, o):
    """two ramps (x, y, heading) far enough apart: SPACING tiles along one edge or 3 across it; two headings SPACING"""
    if s[2] != o[2]:
        return max(abs(s[0] - o[0]), abs(s[1] - o[1])) >= SPACING
    a, b = (0, 1) if s[2] == 'n' else (1, 0)
    return abs(s[a] - o[a]) >= SPACING or abs(s[b] - o[b]) >= 3


def _choose_ramps(spots, want, landing_ok, arrival):
    """greedy: the spots (x, y, heading) nearest the arrival first, spaced (_spaced)"""
    spots = [s for s in spots if landing_ok(s)]
    spots.sort(key=lambda s: ((s[0] - arrival[0]) ** 2 + (s[1] - arrival[1]) ** 2, s[1], s[0], C.STAIR_ORDER.index(s[2])))
    out = []
    for s in spots:
        if all(_spaced(s, o) for o in out):
            out.append(s)
        if len(out) >= want:
            break
    return out


def all_spots(cells):
    """ramp_spots of every heading as (x, y, heading)"""
    return [(x, y, h) for h in C.STAIR_ORDER for x, y in ramp_spots(cells, h)]


def _site(k, zid, height, Gl, G2l, zr, walk, tiles, bad, arrival, bd, sp, rng, res, reach_fn, link_edges,
          stairs_up, stairs_ground, why):
    x1, y1, x2, y2, z = zr
    gw = max(x for x, _y in Gl) + 1
    gh = max(y for _x, y in Gl) + 1
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    pos = [(bx, by) for by in range(y1 - 2, y2 + 3 - gh + 1) for bx in range(x1 - 2, x2 + 3 - gw + 1)]
    jit = {p: rng.random() for p in pos}
    pos.sort(key=lambda p: ((p[0] + gw / 2.0 - cx) ** 2 + (p[1] + gh / 2.0 - cy) ** 2 + jit[p], p[1], p[0]))
    want = rng.randint(*sp['ramps'])
    kitm = bool(bd.get('art') and bd['art'].get('kit'))
    Gx = set(Gl) if kitm else set(Gl) | under(Gl)      # O894: the cells the top hides on the floor below join the cliff
    ring1l, ring2l = ring(Gx, 1), ring(Gx, 2)
    reach0 = None
    for bx, by in pos:
        A = lambda c, zz=z: (bx + c[0], by + c[1], zz)
        G = {(bx + x, by + y) for x, y in Gl}
        cells = [A(c) for c in sorted(Gx)] + [A(c) for c in ring1l]
        if any(c not in tiles for c in cells):
            why['off the built tiles'] = why.get('off the built tiles', 0) + 1
            continue
        fams = {bd['fam_of'].get(tiles[c]['ground']) for c in cells}
        if None in fams or any(not bd['fwalk'].get(f, True) or f.startswith('water') for f in fams):
            why['rock, water or a ground of no family'] = why.get('rock, water or a ground of no family', 0) + 1
            continue
        if any(A(c) in bad for c in ring2l) or any(A(c) in bad for c in Gl):
            why['near a route, building, water or plateau'] = why.get('near a route, building, water or plateau', 0) + 1
            continue
        if any(max(abs(c[0] - arrival[0]), abs(c[1] - arrival[1])) < ARRIVAL_CLEAR and c[2] == arrival[2] for c in cells):
            why['near the arrival'] = why.get('near the arrival', 0) + 1
            continue
        if any((bx + x, by + y, z - 1) in tiles for x, y in Gl):
            why['floor above taken'] = why.get('floor above taken', 0) + 1
            continue
        G2 = {(bx + x, by + y) for x, y in G2l} if G2l else None
        if G2 is not None and any((x, y, z - 2) in tiles for x, y in G2):
            why['no room for the upper tier'] = why.get('no room for the upper tier', 0) + 1
            continue
        # ramps of the lower tier: the three tiles beyond the stairs on the base floor walkable and off the bad tiles
        back = lambda s, d: (s[0] - d * C.STAIR_HEADINGS[s[2]][1][0], s[1] - d * C.STAIR_HEADINGS[s[2]][1][1])
        ok1 = lambda s: all(back(s, d) + (z,) in walk and back(s, d) + (z,) not in bad for d in (1, 2, 3))
        r1 = _choose_ramps(all_spots(G), want, ok1, arrival)
        if len(r1) < sp['ramps'][0]:
            why['no clear edge for a ramp'] = why.get('no clear edge for a ramp', 0) + 1
            continue
        r2 = ()
        if G2 is not None:
            band = (G - rim(G)) - set(G2)
            ok2 = lambda s: all(back(s, d) in band for d in (1, 2))
            r2 = _choose_ramps(all_spots(G2), want, ok2, arrival)
            if len(r2) < sp['ramps'][0]:
                why['no ramp to the upper tier'] = why.get('no ramp to the upper tier', 0) + 1
                continue
        lv = levels_of(G, r1, G2, r2)
        st = None
        if sp.get('pool') and bd.get('pool') and not kitm:     # O1054: a ring round a pool on the top
            PL_, P = pool_cells(lv)
            if len(P) >= 4:
                st = _stamp_sets(lv, G, z, walk, tiles, bd, pool=(PL_, P))
            if st is None:
                why['no pool fits on top'] = why.get('no pool fits on top', 0) + 1
                continue
        else:
            st = _stamp_sets(lv, G, z, walk, tiles, bd)
        if st is None:
            why['a ramp tile not walkable'] = why.get('a ramp tile not walkable', 0) + 1
            continue
        new_walk, edges, check, _plan = st
        if any(sum(1 for t in check if t[2] == z - L) < MIN_TOP for L in lv if L):
            why['too little room on top'] = why.get('too little room on top', 0) + 1
            continue
        if reach0 is None:
            reach0 = set(reach_fn(walk, link_edges + res['edges']))
        dist = reach_fn(new_walk, link_edges + res['edges'] + edges)
        foot0 = {A(c) for c in Gx} | {A(c) for c in ring1l}
        lost = [t for t in reach0 if t in new_walk and t not in dist]
        if lost or any(t not in dist for t in check):
            why['cuts the way'] = why.get('cuts the way', 0) + 1
            continue
        return _commit(k, zid, height, lv, G, G2, r1, r2, z, st, walk, tiles, bd, stairs_up, stairs_ground, res,
                       foot0, {A(c) for c in ring2l} | foot0)
    return None


def _stamp_sets(lv, G, z, walk, tiles, bd, pool=None):
    """the tiles of the plateau, the walkable tiles after it and the tiles that must be reached; None when a ramp's
    tiles do not come out walkable or a border set is missing"""
    new_walk = set(walk)
    plan = {}       # (x, y, z) -> dict(ground, items, walk[, stairs])
    edges, check = [], []
    fam_of, cfam, cground = bd['fam_of'], bd['cfam'], bd['cground']
    # O885, the kit's cliff blocks: a block is 2 x 2, its face on a visible footprint tile and its top on the tile up and left,
    # where the floor above draws that same footprint tile, so the block's top is the lip. On a floor above the cells over
    # a block are left unbuilt (the block's top, its gold rim, shows there and nothing is past it to step on); the rest of
    # the ring is the kit void (it blocks) and takes the kit's cloud rim from the top's grounds by the generator's own rule,
    # so every edge of a top is drawn: the rim and the dusk void on the north and west, the rimmed block tops and their
    # faces on the south and east. A visible face tile keeps its own ground under the block (its open corners show it), the hidden footprint is the kit
    # void (it blocks) with no border round it, and no cliff foot is laid round the footprint
    kit = bool(bd.get('art') and bd['art'].get('kit'))
    vis = {L: kit_face_pieces(d['face']) for L, d in lv.items()} if kit else {}
    # O894 (not the kit, whose lip is its blocks and void): the cells under the floor above join the cliff
    hide = {} if kit else hidden_cliff(lv)
    for L, h in hide.items():
        lv[L]['solid'] = lv[L]['solid'] | h
    for L, d in sorted(lv.items()):
        zz = z - L
        kitlip = set()
        if kit and L:
            lip = d['solid'] - d['face']
            d['built'] = d['built'] - (lip & set(vis[L - 1]))
            kitlip = lip - set(vis[L - 1])
        solid = d['solid']
        foot = set(G) | hide.get(0, set())
        area = (foot | ring(foot, 1)) if L == 0 else d['built']
        stairs = d['stairs_top'] | d['stairs_low']

        lipc = (solid - d['face'] - hide.get(L, set())) if (L and bd.get('art') and not kit) else set()

        pc = pool[1] if pool and pool[0] == L else set()
        swap = {}       # O1054: a ground round the pool with no edge over it takes the top's ground that has one
        if pc:
            pf = bd['pool']
            ruled = lambda f: bool(bd['rules'].get((f, pf)) or bd['rules'].get((f, '*')))
            count = {}
            for c in d['built'] - pc - solid:
                f = fam_of.get(tiles[(c[0], c[1], z)]['ground'])
                if f and ruled(f) and bd['fwalk'].get(f, True):
                    count[f] = count.get(f, 0) + 1
            if not count:
                return None
            best = max(sorted(count), key=lambda f: count[f])
            for c in ring(pc, 1) & (d['built'] - solid):
                f = fam_of.get(tiles[(c[0], c[1], z)]['ground'])
                if not (f and ruled(f)):
                    swap[c] = best

        def fam_at(c, L=L, zz=zz, solid=solid, area=area, stairs=stairs, lipc=lipc, kitlip=kitlip, pc=pc, swap=swap):
            if c in pc:
                return bd['pool']
            if c in swap:
                return swap[c]
            if c in lipc:
                return LIP_FAM
            if c in kitlip:
                return 'kit_void'
            if c in solid:
                if kit and c in vis.get(L, {}):     # a face tile keeps its own ground under the block
                    return fam_of.get(tiles[(c[0], c[1], z)]['ground'])
                return KIT_ROCK if kit else cfam
            if L == 0:
                t = tiles.get((c[0], c[1], zz))
                return fam_of.get(t['ground']) if t else None
            if c not in area or c in d['stairs_top']:
                return None
            return fam_of.get(tiles[(c[0], c[1], z)]['ground'])
        for c in sorted(area):
            t = (c[0], c[1], zz)
            ground = tiles[(c[0], c[1], z)]['ground']
            if c in kitlip:     # O885: the void lip with the cloud rim of the top's grounds
                got = pieces_for(c, fam_at, bd)
                if got is None:
                    return None
                plan[t] = dict(ground=cground, items=got[0], walk=False, lip=True)
                continue
            if c in pc:      # O1054: the pool of a ring plateau, with the top's edge laid over it
                got = pieces_for(c, fam_at, bd)
                if got is None:
                    return None
                for dx, dy in D8:
                    g = fam_at((c[0] + dx, c[1] + dy))
                    if g and g != bd['pool'] and not (bd['rules'].get((g, bd['pool'])) or bd['rules'].get((g, '*'))):
                        return None     # a ground round the pool with no edge over it: no pool on this plateau
                plan[t] = dict(ground=bd['pool_ground'], items=got[0], walk=False, pool=True)
                continue
            if c in solid:
                own = kit and c in vis.get(L, {})
                plan[t] = dict(ground=tiles[(c[0], c[1], z)]['ground'] if own else cground, items=[], walk=False)
                continue
            if c in d['stairs_top']:
                plan[t] = dict(ground=None, items=[], walk=True, stairs='top')
                continue
            if c in d['stairs_low']:
                plan[t] = dict(ground=ground, items=[], walk=True, stairs='low')
                continue
            got = pieces_for(c, fam_at, bd)
            if got is None:
                return None
            pcs, cliff = got
            base_walk = (t in walk) if L == 0 else True
            if c in swap:
                ground = bd['fam_ground'][swap[c]]
            plan[t] = dict(ground=ground, items=pcs, walk=base_walk and not cliff)
    if bd.get('art'):        # O746: the face pieces on the visible face tiles, the ends beside them
        for L, d in lv.items():
            zz = z - L
            if kit:
                faces, ends = vis[L], {}
            else:
                faces, ends = cliff_face_pieces(d['face'], d['stairs_low'] | d['stairs_top'])
            for c, piece in faces.items():
                plan[(c[0], c[1], zz)]['items'] = [bd['art']['face'][piece]]
                plan[(c[0], c[1], zz)]['face'] = piece
            for c, pcs in ends.items():
                q = plan.get((c[0], c[1], zz))
                if q is not None and not q.get('stairs'):
                    q['items'] = list(q['items']) + [bd['art']['face'][pc] for pc in pcs]
    for t, p in plan.items():
        if p['walk']:
            new_walk.add(t)
        else:
            new_walk.discard(t)
    for L, d in lv.items():
        zz = z - L
        for x, y in d['stairs_top']:
            fx, fy = C.STAIR_HEADINGS[d['heads'][(x, y)]][1]
            low, top = (x, y, zz + 1), (x, y, zz)
            up, down = (x + fx, y + fy, zz), (x - fx, y - fy, zz + 1)
            for need in (low, top, up, down, (x - 2 * fx, y - 2 * fy, zz + 1)):
                if need not in new_walk:
                    return None
            edges += [(low, up), (top, down)]
    for t, p in plan.items():
        if t[2] < z and p['walk']:
            check.append(t)
    return new_walk, edges, check, plan


def _commit(k, zid, height, lv, G, G2, r1, r2, z, st, walk, tiles, bd, stairs_up, stairs_ground, res, foot0,
            clear):
    new_walk, edges, check, plan = st
    pid = 'p%d' % (k + 1)
    for t, p in sorted(plan.items()):
        if p.get('stairs') == 'top':
            tiles[t] = dict(ground=stairs_ground, items=[], flags=0)
        elif p.get('stairs') == 'low':
            tiles[t] = dict(ground=p['ground'], items=[(stairs_up[lv[0]['heads'][t[:2]]], {})], flags=0)
        elif t[2] == z:     # the border pieces again; a tile that stays walkable keeps its own decoration
            keep = [it for it in tiles[t]['items'] if it[0] not in bd['border_ids']] if p['walk'] else []
            tiles[t] = dict(ground=p['ground'], items=[(i, {}) for i in p['items']] + keep, flags=tiles[t]['flags'])
        else:
            tiles[t] = dict(ground=p['ground'], items=[(i, {}) for i in p['items']], flags=0)
    for p in plan.values():
        bd['used'].update(p['items'])
    res['foot'] |= foot0 & walk     # the outline keeps the tiles that were walkable before the cliff took them
    walk.clear()
    walk.update(new_walk)
    res['edges'] += edges
    ramps = []
    for L, d in sorted(lv.items()):
        zz = z - L
        for x, y in sorted(d['stairs_top']):
            h = d['heads'][(x, y)]
            fx, fy = C.STAIR_HEADINGS[h][1]
            r = dict(level=L, low=(x, y, zz + 1), top=(x, y, zz), up=(x + fx, y + fy, zz), down=(x - fx, y - fy, zz + 1),
                     landing=(x - 2 * fx, y - 2 * fy, zz + 1), heading=h)
            ramps.append(r)
            res['special'].update((r['low'], r['top'], r['up'], r['down'], r['landing']))
            res['skip_border'].add(r['low'])
            res['open_ok'].add(r['top'])
    above = {t for t in plan if t[2] < z}
    res['extra'] |= above
    if bd.get('art') and bd['art'].get('kit'):     # O885: the top runs to its edge, the unbuilt lip past it
        res['open_ok'] |= {t for t in above if plan[t]['walk'] and any((t[0] + dx, t[1] + dy, t[2]) not in plan for dx, dy in D8)}
        res['skip_border'] |= {t for t, p in plan.items() if not p['walk'] and not p.get('stairs') and not p.get('lip')}
    res['prot'] |= set(plan) - set(check)
    top_walk = sorted(t for t in check)
    res['top'].setdefault(zid, []).extend(top_walk)
    levels = []
    for L, d in sorted(lv.items()):
        if L == 0:
            continue
        zz = z - L
        levels.append(dict(level=L, z=zz, built=sorted((x, y, zz) for x, y in d['built']),
                           solid=sorted((x, y, zz) for x, y in d['solid']),
                           walk=sorted(t for t in top_walk if t[2] == zz)))
    xs = [x for x, _y in G]
    ys = [y for _x, y in G]
    rec = dict(id=pid, zone=zid, height=height, z=z, rect=(min(xs), min(ys), max(xs), max(ys)), foot=sorted(G),
               upper=sorted(G2) if G2 else None, levels=levels, ramps=ramps, clear=clear,
               base=dict(solid=sorted((x, y, z) for x, y in lv[0]['solid']),
                         feet=sorted(t for t in plan if t[2] == z and plan[t]['items'] and t[:2] not in lv[0]['solid'])),
               faces=sorted((t, plan[t]['face'], plan[t]['items'][0]) for t in plan if plan[t].get('face')),
               kit=bool(bd.get('art') and bd['art'].get('kit')))
    pool_t = sorted(t for t, p in plan.items() if p.get('pool'))
    if pool_t:
        rec['pool'] = pool_t     # O1054: the pool of a ring plateau (only then in the record: a held plan keeps its bytes)
    return rec


# ------------------------------------------------------------------------------------------------ QA
def qa(records, tiles, walk, dist, avoid_sets, E, Wn, info, stairs_up, stairs_ground, cliff_ground):
    """QA of the plateaus on the final tiles. avoid_sets: {what: tiles} a plateau and its cliff foot keep off (water,
    crossings, buildings). stairs_up: {heading: stone stairs id} (an int: the north stairs). info(text) adds an INFO
    line"""
    if not isinstance(stairs_up, dict):
        stairs_up = {'n': stairs_up}
    owner = {}
    for rec in records:
        label = 'plateau %s (zone %s, height %d)' % (rec['id'], rec['zone'], rec['height'])
        foot = set((x, y, rec['z']) for x, y in rec['foot'])
        for what, cells in avoid_sets.items():
            hit = sorted(t for t in rec['clear'] if t in cells)
            if hit:
                E('%s: its cliff lies on or next to %s at %s' % (label, what, hit[0]))
        for t in rec['clear']:
            if t in owner and owner[t] != rec['id'] and t in foot:
                E('%s overlaps plateau %s at %s' % (label, owner[t], t))
                break
        for t in rec['clear']:
            owner.setdefault(t, rec['id'])
        own = {t for t, _p, _i in rec.get('faces', ())} if rec.get('kit') else set()     # O885: a face keeps its ground
        for t in rec['base']['solid']:
            if (tiles.get(t, {}).get('ground') != cliff_ground and t not in own) or t in walk:
                E('%s: the cliff face at %s is not the cliff ground' % (label, t))
                break
        for t, piece, pid in rec.get('faces', ()):     # O746: every visible face tile shows its piece
            if pid not in [i for i, _a in tiles.get(t, {}).get('items', [])]:
                E('%s: the cliff face at %s lost its piece %s' % (label, t, piece))
                break
        for lv in rec['levels']:
            built = set(lv['built'])
            z = lv['z']
            for t in sorted(built):
                if t not in tiles:
                    E('%s: floor z %d misses its tile %s' % (label, z, t))
                    break
                edge = any((t[0] + dx, t[1] + dy, z) not in tiles for dx, dy in D8)
                if edge and t in walk and tiles[t]['ground'] != stairs_ground and not rec.get('kit'):
                    E('%s: the cliff ring of z %d is open at %s' % (label, z, t))
            out = [t for t in lv['walk'] if t in walk and t not in dist]
            if out:
                E('%s: %d tile(s) on top (z %d) cannot be reached (first %s)' % (label, len(out), z, out[0]))
            if len([t for t in lv['walk'] if t in walk]) < MIN_TOP:
                E('%s: only %d walkable tile(s) on top at z %d' % (label, len(lv['walk']), z))
        for r in rec['ramps']:
            low, top = tiles.get(r['low']), tiles.get(r['top'])
            if not low or [i for i, _a in low['items']] != [stairs_up.get(r.get('heading', 'n'))]:
                E('%s: the ramp at %s holds %s, not the stone stairs alone' % (label, r['low'], low and [i for i, _a in low['items']]))
            if not top or top['ground'] != stairs_ground or top['items']:
                E('%s: the ramp top at %s is not the bare stairs ground' % (label, r['top']))
            beyond, below = ('north', 'south') if r.get('heading', 'n') == 'n' else ('west', 'east')
            for what, t in (('the tile %s of the ramp top' % beyond, r['up']), ('the tile %s of the ramp' % below, r['down']),
                            ('the ramp\'s landing', r['landing'])):
                if t not in walk:
                    E('%s: the ramp at %s runs into a wall: %s %s is not walkable' % (label, r['low'], what, t))
                elif t not in dist:
                    E('%s: %s %s cannot be reached' % (label, what, t))
            if r['low'] not in dist:
                E('%s: the ramp at %s cannot be reached' % (label, r['low']))
            info('ramp: plateau %s at %d,%d,%d up to z %d' % (rec['id'], r['low'][0], r['low'][1], r['low'][2], r['top'][2]))


def manifest_of(rec, dist):
    steps = [dist[t] for lv in rec['levels'] for t in lv['walk'] if t in dist]
    return dict(id=rec['id'], zone=rec['zone'], height=rec['height'], z=rec['z'], rect=list(rec['rect']),
                footprint=len(rec['foot']), top=[dict(z=lv['z'], tiles=len(lv['built']), walkable=len(lv['walk']))
                                                 for lv in rec['levels']],
                ramps=[dict(low=list(r['low']), top=list(r['top']), climb=C.CLIMB[r.get('heading', 'n')]) for r in rec['ramps']],
                entry_to_top=min(steps) if steps else None, **({'pool': len(rec['pool'])} if rec.get('pool') else {}))


def border_gaps(result, skip_ids=()):
    """O894: every ground to ground contact in view whose lower tile carries no piece of the higher family's border set,
    lip tiles included -> [(lower tile, higher tile, lower family, higher family)]. In view: a floor above is drawn one
    tile up and left per floor, so each screen cell shows the tile of the highest floor over it, and two screen cells
    side by side meet in view whatever floors their tiles lie on (the lip of a top over the floor below). The higher
    family's set is the compile's rule (`result['borders']`), on a floor above our cliff art's lip set too for the cliff;
    a tile with an id of skip_ids (the stone stairs, O744) takes no border and gives none, nor a building's walled tile
    (the compile's rule). Seen from the plan's first floor: its tiles and the floors above it (plateau tops, the floors
    above of buildings); a deeper floor of the plan only with its own tiles (the floor over it covers the view)."""
    b = result['borders']
    fam, rules, fz = b['family'], b['rules'], b['z']
    tiles = result['tiles']
    oz = result['origin'][2]
    skip, walled = set(skip_ids), b.get('walled') or set()
    out = set()
    for zb in range(oz, oz + b.get('floors', 1)):
        shown = {}
        for z in sorted({k[2] for k in tiles if k[2] == zb or (zb == oz and k[2] < oz)}, reverse=True):
            k = zb - z          # the higher floors last: they draw over the lower ones
            for x, y, zz in tiles:
                if zz == z:
                    shown[(x - k, y - k)] = (x, y, z)
        for c, a in shown.items():
            A = tiles[a]
            fa = fam.get(A['ground'])
            ida = {i for i, _a in A['items']}
            if fa is None or ida & skip or a in walled:
                continue
            for dx, dy in D8:
                n = shown.get((c[0] + dx, c[1] + dy))
                if n is None or n in walled:
                    continue
                B = tiles[n]
                fb = fam.get(B['ground'])
                if fb is None or fb == fa or fz.get(fb, 0) <= fz.get(fa, 0) or {i for i, _a in B['items']} & skip:
                    continue
                s = rules.get((fb, fa)) or rules.get((fb, '*'))
                if not s:
                    continue
                if fb == b.get('cliff') and b.get('art_lip') and a[2] < oz:
                    s = set(s) | set(b['art_lip'])
                if not ida & s:
                    out.add((a, n, fa, fb))
    return sorted(out)
