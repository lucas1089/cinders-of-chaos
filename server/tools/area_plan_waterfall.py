"""Waterfalls down the plateaus' cliffs (O943, server/README.md "Waterfalls (O943)").

Plan field `waterfalls` (off by default, and laid only when the compile is told client pair 116 or more, so a held plan
keeps its bytes below that pair):

    "waterfalls": {"count": 2, "set": "auto", "heading": "auto"}

The pieces are the six waterfall sets of client pair 116 (O942, data/lib/chaos_library_waterfalls_ids.lua), as
areagen_config.lua `waterfalls` lays them out (areagen_core.lua A.waterfallStack; `stack` here mirrors it and
area_plan_waterfall_test.py holds the two equal). The set: the plan's `set`, else the biome's (waterfalls.biomes: glacial on
ice, swamp green and jade in the swamps, night glow in caves and the sky), else classic.

Where: the river of a plan (O739 `water`) never meets a plateau (the plateaus keep WATER_CLEAR tiles off water), so a
waterfall brings its own water: one waterfall a plateau in turn, on a straight south (or east) face of the plateau's
lower tier, away from its ramps (on the sky island kit's cliff blocks of O885 the block's rim is the lip: no lip piece
and no stream, the floor above holds no tile there). On the floor above, the stream (the set's pool ground) lies on the
top tiles right behind the lip (the lip's inner edge, with an open top tile behind each), the lip pieces on the lip
tiles; the fall lies on the cliff face tiles of the floor below (they block already); the foam and two rows of pool
ground lie at the cliff's foot. The pool keeps the set's walkability (the classic and glacial pools are shallow and
walkable, the others block): a site whose pool or stream would cut a walkable tile off the routes, leave a walkable pool
tile out of reach or leave fewer than area_plan_plateau.MIN_TOP walkable tiles on the top, is refused and the next one
is tried.

Pure Python on the compiled tiles; area_plan_compile.py calls place_all right after the plateaus (area_plan_plateau.py) and
qa on the final tiles.
"""
import os
import re

import area_plan_plateau as PL
import client_pair

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AREAGEN = os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua')
HEADINGS = ('s', 'e')
CLEAR = 1           # tiles between a pool and a route of the plan, a building or a crossing

_cache = {}


class WaterfallError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ the config
def _tokens(text):
    text = re.sub(r'--[^\n]*', '', text)
    return re.findall(r'"(?:[^"\\]|\\.)*"|[A-Za-z_]\w*|-?\d+|[{}=,\[\]]', text)


def _value(tok, i):
    t = tok[i]
    if t == '{':
        pos, keyed = [], {}
        i += 1
        while tok[i] != '}':
            if tok[i] == '[':
                k, i = _value(tok, i + 1)
                i += 2      # ] =
                keyed[k], i = _value(tok, i)
            elif re.match(r'[A-Za-z_]\w*$', tok[i]) and tok[i + 1] == '=' and tok[i] not in ('true', 'false'):
                k = tok[i]
                keyed[k], i = _value(tok, i + 2)
            else:
                v, i = _value(tok, i)
                pos.append(v)
            if tok[i] == ',':
                i += 1
        if keyed and pos:
            raise WaterfallError('areagen_config.lua waterfalls: a table mixes keys and a list')
        return (keyed if keyed else pos), i + 1
    if t.startswith('"'):
        return t[1:-1], i + 1
    if t in ('true', 'false'):
        return t == 'true', i + 1
    return int(t), i + 1


def config(path=AREAGEN):
    """areagen_config.lua `waterfalls` as a dict (lists for the Lua lists, [] for an empty table)"""
    if path in _cache:
        return _cache[path]
    text = open(path, encoding='utf-8').read()
    at = text.find('\n\twaterfalls = {')
    if at < 0:
        raise WaterfallError('areagen_config.lua has no waterfalls table')
    start = text.index('{', at)
    depth, j = 0, start
    while True:
        ch = text[j]
        if ch == '-' and text[j:j + 2] == '--':
            j = text.index('\n', j)
            continue
        if ch == '"':
            j = text.index('"', j + 1)
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                break
        j += 1
    W, _ = _value(_tokens(text[start:j + 1]), 0)
    for s in W['sets'].values():
        for h in HEADINGS:
            if h in s and not isinstance(s[h].get('lips'), list):
                s[h]['lips'] = []
    _cache[path] = W
    return W


def on(client_pair_, W=None):
    """the waterfalls are laid: the compile was told a client pair of the waterfall sets or more (areagen_core.lua
    A.waterfallsOn)"""
    W = W or config()
    return client_pair_ is not None and client_pair_ >= W['pair']


def pick_set(W, biome, want=None):
    """areagen_core.lua A.waterfallSet"""
    if want and want in W['sets']:
        return want
    b = W['biomes'].get(biome) if biome else None
    if b and b in W['sets']:
        return b
    return W['default']


def stack(W, set_, heading, x, y, z, height, source=False):
    """areagen_core.lua A.waterfallStack: [(x, y, z, id, part)] in laying order; WaterfallError when the set, the heading or
    the height is not there. x, y, z: the face tile of the bottom floor, the last tile of the width"""
    S = W['sets'].get(set_)
    if not S:
        raise WaterfallError('no waterfall set %s' % set_)
    H = S.get(heading)
    if not H:
        raise WaterfallError('the set %s has no heading %s' % (set_, heading))
    lo, hi = W['heights']
    if not lo <= height <= hi:
        raise WaterfallError('height %d out of %d-%d' % (height, lo, hi))
    w = H['width']
    a0, b0 = (x, y) if heading == 's' else (y, x)
    out = []

    def put(a, b, zz, i, part):
        out.append(((a, b, zz) if heading == 's' else (b, a, zz)) + (i, part))
    for db in (1, 2):
        for i in range(1, w + 1):
            put(a0 - w + i, b0 + db, z, S['pool'], 'pool')
    top = z - height
    if source:
        for i in range(1, w + 1):
            put(a0 - w + 1 + i, b0 - 1, top, S['pool'], 'source')
    for k in range(height):
        if H.get('fall'):
            put(a0, b0, z - k, H['fall'], 'fall')
        else:
            for i in range(1, w + 1):
                put(a0 - w + i, b0, z - k, H['falls'][i - 1], 'fall')
    for i, lip in enumerate(H['lips'], 1):
        put(a0 - w + 1 + i, b0, top, lip, 'lip')
    if H.get('foam'):
        put(a0, b0 + 2, z, H['foam'], 'foam')
    else:
        for i in range(1, w + 1):
            put(a0 - w + i, b0 + 1, z, H['foams'][i - 1], 'foam')
    return out


def set_ids(W, set_):
    """every id of a set: (grounds, items, blocking items)"""
    S = W['sets'][set_]
    items, block = set(), set()
    for h in HEADINGS:
        H = S.get(h)
        if not H:
            continue
        falls = [H['fall']] if H.get('fall') else list(H['falls'])
        block |= set(falls)
        items |= set(falls) | set(H['lips']) | ({H['foam']} if H.get('foam') else set(H['foams']))
    return {S['pool']}, items, block


# ------------------------------------------------------------------------------------------------ the plan
def spec(plan):
    """the plan's `waterfalls` with its defaults, or None when there are none"""
    w = plan.get('waterfalls')
    if not w or not w.get('count'):
        return None
    return dict(count=w['count'], set=w.get('set', 'auto'), heading=w.get('heading', 'auto'))


def sites(rec, width, heading):
    """[(x, y)] the face tiles of the lower tier where a fall of that width and heading fits: a straight edge over the
    fall's tiles and the lip's (one further along), the tile behind it on the footprint, nothing of a ramp's notch; the
    middle of the edge first"""
    G = set(rec['foot'])
    z = rec['z']
    solid0 = set(rec['base']['solid'])
    lv1 = next((lv for lv in rec['levels'] if lv['level'] == 1), None)
    if lv1 is None:
        return []
    solid1 = set(lv1['solid'])
    out = []
    for x, y in sorted(G):
        a0, b0 = (x, y) if heading == 's' else (y, x)
        good = True
        for a in range(a0 - width + 1, a0 + 2):
            c = (a, b0) if heading == 's' else (b0, a)
            out_ = (c[0], c[1] + 1) if heading == 's' else (c[0] + 1, c[1])
            back = (c[0], c[1] - 1) if heading == 's' else (c[0] - 1, c[1])
            if c not in G or out_ in G or back not in G or (c[0], c[1], z) not in solid0 or (c[0], c[1], z - 1) not in solid1:
                good = False
                break
        if good:
            out.append((x, y))
    if not out:
        return []
    alongs = [(x if heading == 's' else y) for x, y in out]
    mid = (min(alongs) + max(alongs)) / 2.0
    return sorted(out, key=lambda t: (abs((t[0] if heading == 's' else t[1]) - mid), t[1], t[0]))


def place_all(plan, pres, biome, tiles, walk, special, avoid, E, Wn, info, reach_fn, link_edges, client_pair_=None):
    """lay the plan's waterfalls on its plateaus (pres: area_plan_plateau.place_all's result). Changes tiles and walk.
    -> dict(records, ids, grounds, block, prot, foot, special); None when the plan has none or the compile's client pair
    has no waterfall sets (nothing is changed then)"""
    sp = spec(plan)
    if not sp:
        return None
    W = config()
    if not on(client_pair_, W):
        info('waterfalls: the waterfall sets ride with client pair %d (compiled for %s): none laid' % (W['pair'], client_pair_))
        return None
    res = dict(records=[], ids=set(), grounds=set(), block=set(), prot=set(), foot=set(), special=set())
    recs = (pres or {}).get('records') or []
    if not recs:
        E('waterfalls: no plateau to fall from')
        return res
    set_ = pick_set(W, biome, None if sp['set'] == 'auto' else sp['set'])
    S = W['sets'][set_]
    heads = [h for h in HEADINGS if h in S] if sp['heading'] == 'auto' else [sp['heading']]
    heads = [h for h in heads if h in S]
    if not heads:
        E('waterfalls: the set %s has no heading %s' % (set_, sp['heading']))
        return res
    edges = list(link_edges) + list(pres['edges'])
    taken = set()
    for k in range(sp['count']):
        rec = recs[k % len(recs)]
        got, why = None, {}
        for h in heads:
            for x, y in sites(rec, S[h]['width'], h):
                got = _try(W, set_, h, x, y, rec, tiles, walk, special, avoid, taken, reach_fn, edges, why)
                if got:
                    break
            if got:
                break
        if not got:
            E('waterfall %d (set %s) on plateau %s: no straight cliff face for it (%s); make the plateau bigger or ask '
              'another heading' % (k + 1, set_, rec['id'], ', '.join('%s %d' % kv for kv in sorted(why.items(), key=lambda kv: -kv[1]))
                                   or 'no straight edge of %d tiles' % (S[heads[0]]['width'] + 1)))
            continue
        lay, new_walk, rec_w = got
        for x, y, z, i, part in lay:
            t = (x, y, z)
            if part in ('pool', 'source'):
                tiles[t] = dict(ground=i, items=[], flags=tiles[t]['flags'])
            else:
                tiles[t]['items'] = list(tiles[t]['items']) + [(i, {})]
        res['foot'] |= {t for t in walk if t not in new_walk}
        walk.clear()
        walk.update(new_walk)
        rec_w.update(id='w%d' % (k + 1), plateau=rec['id'], set=set_)
        res['records'].append(rec_w)
        cells = {(x, y, z) for x, y, z, _i, _p in lay}
        taken |= cells
        res['prot'] |= cells
        res['special'] |= cells
        info('waterfall: %s %s at %d,%d,%d down plateau %s' % (set_, rec_w['heading'], rec_w['face'][0], rec_w['face'][1],
                                                              rec_w['face'][2], rec['id']))
    g, it, bl = set_ids(W, set_)
    used = {i for r in res['records'] for _x, _y, _z, i, _p in r['lay']}
    res['ids'] = used
    res['grounds'] = g & used
    res['block'] = bl & used
    return res


def _try(W, set_, h, x, y, rec, tiles, walk, special, avoid, taken, reach_fn, edges, why):
    z = rec['z']
    try:
        lay = stack(W, set_, h, x, y, z, 1, source=True)
    except WaterfallError:
        return None
    if rec.get('kit'):      # O885 faces: the block's own rim is the lip, the floor above holds no tile over it
        lay = [q for q in lay if q[4] not in ('lip', 'source')]
    S = W['sets'][set_]

    def no(what):
        why[what] = why.get(what, 0) + 1
        return None
    for x_, y_, z_, _i, part in lay:
        t = (x_, y_, z_)
        if t not in tiles or t in taken:
            return no('off the built tiles')
        if part in ('pool', 'source', 'foam') and t in special:
            return no('a ramp or a special tile')
        if part in ('pool', 'foam') and any((t[0] + dx, t[1] + dy, z) in avoid for dx in range(-CLEAR, CLEAR + 1)
                                            for dy in range(-CLEAR, CLEAR + 1)):
            return no('a route, a building or a crossing')
        if part == 'pool' and (t[0], t[1], z - 1) in tiles:
            return no('under the top')
        if part == 'source':
            back = (t[0], t[1] - 1, t[2]) if h == 's' else (t[0] - 1, t[1], t[2])
            if back not in walk or back in special:
                return no('no open top behind the lip')
        if part == 'fall' and t in walk:
            return no('an open face')
    new_walk = set(walk)
    for x_, y_, z_, _i, part in lay:
        if part in ('pool', 'source'):
            (new_walk.add if S['poolWalk'] else new_walk.discard)((x_, y_, z_))
    if new_walk != walk:
        before = set(reach_fn(walk, edges))
        after = reach_fn(new_walk, edges)
        if [t for t in before if t in new_walk and t not in after]:
            return no('cuts the way')
        if [t for t in new_walk - walk if t not in after]:
            return no('a pool out of reach')
        for lv in rec['levels']:
            if len([t for t in lv['walk'] if t in new_walk]) < PL.MIN_TOP:
                return no('too little top left')
    face = (x, y, z)
    return lay, new_walk, dict(heading=h, face=face, width=S[h]['width'], pool_walk=bool(S['poolWalk']), lay=lay)


# ------------------------------------------------------------------------------------------------ QA
def qa(records, tiles, walk, dist, E):
    """QA of the waterfalls on the final tiles: every piece where it was laid, the falls on blocking tiles, the pool and
    the stream as walkable as their set says and, when walkable, reached"""
    for rec in records:
        label = 'waterfall %s (%s %s on plateau %s)' % (rec['id'], rec['set'], rec['heading'], rec['plateau'])
        for x, y, z, i, part in rec['lay']:
            t = (x, y, z)
            got = tiles.get(t)
            if got is None:
                E('%s: tile %s is gone' % (label, t))
                break
            if part in ('pool', 'source'):
                if got['ground'] != i:
                    E('%s: the %s at %s lost its ground %d' % (label, part, t, i))
                    break
                if (t in walk) != rec['pool_walk']:
                    E('%s: the %s at %s is %s walkable' % (label, part, t, 'not' if rec['pool_walk'] else 'now'))
                    break
                if t in walk and t not in dist:
                    E('%s: the %s at %s cannot be reached' % (label, part, t))
                    break
            elif i not in [j for j, _a in got['items']]:
                E('%s: the %s at %s lost its piece %d' % (label, part, t, i))
                break
            elif part == 'fall' and t in walk:
                E('%s: the fall at %s stands on a walkable tile' % (label, t))
                break


def manifest_of(rec):
    return dict(id=rec['id'], plateau=rec['plateau'], set=rec['set'], heading=rec['heading'], face=list(rec['face']),
                pool_walkable=rec['pool_walk'], pieces=len(rec['lay']))
