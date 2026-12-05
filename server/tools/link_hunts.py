#!/usr/bin/env python3
"""Link two hunts of a map on foot: a hole in each and a cave one floor below joining them (O862, map editor patch
0102 "Link hunts (Ligar hunts)"; mapeditor/README.md "Link hunts and the teleport room (O862)").

The map editor knows the map, so it picks the hole spots: for each of the two areas (two hunt zones or the two parts of
a selection) it lists the tiles where a hole fits by the world generator's own rule (world_gen.joint_candidates: a bare
walkable tile, every neighbour bare and walkable, off the protection zone, the spawns and the floor changes), nearest
the other area first, and the tiles of the floor below that the cave may not cover (used or locked). This tool does the
rest the way world_gen.py links two hunts of a continent:

- the cave is world_gen.link_plan between the best spot of each area, one floor below, compiled by compile_or_fail
  (the planner's QA and the map tile audit, other seeds when one is refused);
- each end is the first spot of its list whose tile below is walkable and free in the cave, with a walkable tile south
  of it and no spawn there; the hole goes on the hunt tile, the ladder on the cave tile below it;
- the cave may not cover a busy tile of the floor below (refused, with the first ones named); its view frame is kept
  only where that floor is free.

It writes OUT_DIR/<id>.otbm at the map's own positions (import with no offset and the merge mode: the cave and frame
tiles are new tiles, a hole tile has no ground and only adds the hole to the hunt tile), OUT_DIR/<id>-plan.json and
OUT_DIR/result.json (holes, ladders, the cave's box, counts; "ok": false with "error" when refused).

A chain (O865, map editor patch 0107; mapeditor/README.md "Follow-ups 3 (O865)"): 2-8 areas linked in one run, a cave
between each area and the next. Each link is the pair above (its seed the request's + 7919 k, its id <id>_<k>). The
cave tiles of the links before it are busy for it (their view frames are not: a later cave takes a frame tile's
place), and a spot within 2 tiles of a hole made before it is dropped, so a middle area gets two holes apart; two
caves need about 17 tiles between the holes of a middle area. One OTBM holds every link; result.json lists the holes
and ladders link by link ("links": the count, "caves": each cave's box) and the plans are <id>_<k>-plan.json. A link
that fails refuses the whole chain, named.

usage: python3 -I server/tools/link_hunts.py REQUEST.json OUT_DIR

REQUEST (schema cinders-link-hunts/1, written by the editor's core editor/core/cinderslinkhunts.h):
  id, name, biome, level [lo, hi], seed, z (the hunts' floor), client_pair (optional),
  a, b: [[x, y], ...] the hole spots of each area on z, best first (at most 400),
  busy: {x0, y0, w, h, rows: ["0110...", ...]} the floor z + 1 round the cave, 1 = a tile the cave may not cover
REQUEST of a chain (schema cinders-link-hunts-chain/1): the same keys with links: [{a: [...], b: [...]}, ...] (1-7, in
  chain order: link k joins area k and area k + 1) in place of a and b; busy round every cave
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import areagen_export as AX  # noqa: E402
import world_gen as W  # noqa: E402

SCHEMA = 'cinders-link-hunts/1'
CHAIN_SCHEMA = 'cinders-link-hunts-chain/1'
MAX_LINKS = 7
HOLE_GAP = 3  # a spot nearer than this (the larger axis distance) to a hole made before it is dropped
RESULT_SCHEMA = 'cinders-link-hunts-result/1'
MAX_SPOTS = 400


class LinkError(Exception):
    pass


def request_errors(req):
    out = []
    if req.get('schema') != SCHEMA:
        out.append('schema must be %s' % SCHEMA)
    for k in ('id', 'name', 'biome'):
        if not isinstance(req.get(k), str) or not req.get(k):
            out.append('%s missing' % k)
    lv = req.get('level')
    if not (isinstance(lv, list) and len(lv) == 2 and all(isinstance(v, int) for v in lv) and 1 <= lv[0] <= lv[1] <= 2500):
        out.append('level must be [lo, hi] in 1-2500')
    if not isinstance(req.get('seed'), int) or not 1 <= req['seed'] <= 2000000000:
        out.append('seed must be 1-2000000000')
    if not isinstance(req.get('z'), int) or not 0 <= req['z'] <= 14:
        out.append('z must be 0-14 (the cave lies one floor below)')
    for k in ('a', 'b'):
        v = req.get(k)
        if not (isinstance(v, list) and v and all(isinstance(p, list) and len(p) == 2 for p in v)):
            out.append('%s must list the hole spots [x, y]' % k)
    busy = req.get('busy')
    if not (isinstance(busy, dict) and all(isinstance(busy.get(k), int) for k in ('x0', 'y0', 'w', 'h'))
            and isinstance(busy.get('rows'), list) and len(busy['rows']) == busy['h']
            and all(isinstance(r, str) and len(r) == busy['w'] for r in busy['rows'])):
        out.append('busy must be {x0, y0, w, h, rows} with h rows of w characters')
    return out


class Busy:
    """the floor below round the cave: busy() a tile the cave may not cover, known() inside the rows"""

    def __init__(self, b):
        self.x0, self.y0, self.w, self.h, self.rows = b['x0'], b['y0'], b['w'], b['h'], b['rows']

    def known(self, x, y):
        return self.x0 <= x < self.x0 + self.w and self.y0 <= y < self.y0 + self.h

    def busy(self, x, y):
        return not self.known(x, y) or self.rows[y - self.y0][x - self.x0] == '1'


def otbm_with_holes(name, area_id, tiles):
    """PC.otbm_bytes with one change: a tile whose ground is None has no ground attribute (a hole merged into a hunt
    tile of the map adds the hole only)"""
    root = AX.Node(0, struct.pack('<IHHII', 2, AX.MAP_W, AX.MAP_H, AX.ITEMS_MAJOR, AX.ITEMS_MINOR))
    md = root.add(AX.Node(2, AX._str_attr(1, 'Cinders of Chaos link cave: %s (%s)' % (name, area_id))
                          + AX._str_attr(11, '%s-spawn.xml' % area_id) + AX._str_attr(13, '%s-house.xml' % area_id)))
    keys = sorted(tiles, key=lambda t: (t[2], t[1] & 0xFF00, t[0] & 0xFF00, t[1], t[0]))
    cur_key, cur = None, None
    for k in keys:
        t = tiles[k]
        akey = (k[0] & 0xFF00, k[1] & 0xFF00, k[2])
        if akey != cur_key:
            cur_key = akey
            cur = md.add(AX.Node(4, struct.pack('<HHB', akey[0], akey[1], akey[2])))
        payload = bytes([k[0] & 0xFF, k[1] & 0xFF])
        if t.get('flags'):
            payload += bytes([PC.ATTR_TILE_FLAGS]) + struct.pack('<I', t['flags'])
        if t.get('ground'):
            payload += bytes([PC.ATTR_ITEM]) + struct.pack('<H', t['ground'])
        node = cur.add(AX.Node(5, payload))
        for iid, attrs in t['items']:
            p = struct.pack('<H', iid)
            if attrs.get('aid'):
                p += bytes([PC.ATTR_ACTION]) + struct.pack('<H', attrs['aid'])
            if attrs.get('uid'):
                p += bytes([PC.ATTR_UNIQUE]) + struct.pack('<H', attrs['uid'])
            if attrs.get('tele'):
                x, y, z = attrs['tele']
                p += bytes([PC.ATTR_TELE]) + struct.pack('<HHB', x, y, z)
            node.add(AX.Node(6, p))
    md.add(AX.Node(12))
    md.add(AX.Node(15))
    out = bytearray(b'\x00\x00\x00\x00')
    root.write(out)
    return bytes(out)


def link(req, log=print):
    """-> (result dict, tiles to write, the compiled plan); raises LinkError when refused"""
    errs = request_errors(req)
    if errs:
        raise LinkError('; '.join(errs))
    z = req['z']
    zc = z + 1
    cp = req.get('client_pair')
    cat = C.catalogue(client_pair=cp)
    hole, ladder = cat['items']['hole'], cat['items']['ladder']
    busy = Busy(req['busy'])
    spots = {k: [(int(p[0]), int(p[1]), z) for p in req[k][:MAX_SPOTS]] for k in ('a', 'b')}
    a0, b0 = spots['a'][0], spots['b'][0]
    plan = W.link_plan(dict(name=req['name']), req['id'], a0, b0, zc, req['biome'], req['seed'], list(req['level']))
    o = plan['origin']
    if o['x'] < 0 or o['y'] < 0 or o['x'] + plan['size'][0] > 65535 or o['y'] + plan['size'][1] > 65535:
        raise LinkError('the cave would leave the map (%d, %d)' % (o['x'], o['y']))
    if max(plan['size']) > 200:
        raise LinkError('the two areas are too far apart: the cave would be %d x %d, at most 200 a side'
                        % tuple(plan['size']))
    try:
        p, res = W.compile_or_fail(plan, cp, log)
    except (W.WorldError, PC.CompileError) as e:
        raise LinkError(str(e))
    covered = sorted(t for t in res['tiles'] if busy.busy(t[0], t[1]))
    if covered:
        raise LinkError('the cave would cover %d busy tile(s) of floor %d, first %s: clear them or move the areas'
                        % (len(covered), zc, ' '.join('%d,%d' % t[:2] for t in covered[:4])))
    ends = []
    for k in ('a', 'b'):
        got = None
        for t in spots[k]:
            bt = (t[0], t[1], zc)
            if bt in res['walk'] and W.free(res['tiles'], bt) and (bt[0], bt[1] + 1, zc) in res['walk'] \
                    and bt not in W.spawn_tiles(res):
                got = (t, bt)
                break
        if not got:
            raise LinkError('no hole spot of area %s lies over the cave' % k.upper())
        ends.append(got)
    tiles = {}
    for kk, t in res['tiles'].items():
        tiles[kk] = dict(ground=t['ground'], items=list(t['items']), flags=t.get('flags', 0))
    frame = 0
    for kk, t in sorted(res['frame'].items()):
        if kk not in tiles and not busy.busy(kk[0], kk[1]):
            tiles[kk] = dict(ground=t['ground'], items=list(t['items']), flags=t.get('flags', 0), frame=True)
            frame += 1
    for h, bt in ends:
        tiles[bt]['items'].append((ladder, {}))
        tiles[h] = dict(ground=None, items=[(hole, {})], flags=0)
    result = dict(schema=RESULT_SCHEMA, ok=True, id=req['id'], seed=p['seed'], z=z,
                  holes=[list(h) for h, _b in ends], ladders=[list(b) for _h, b in ends],
                  cave=[o['x'], o['y'], plan['size'][0], plan['size'][1], zc],
                  tiles=len(res['tiles']), frame=frame, hole_id=hole, ladder_id=ladder,
                  otbm='%s.otbm' % req['id'], error='')
    return result, tiles, p


def chain_errors(req):
    if req.get('schema') != CHAIN_SCHEMA:
        return ['schema must be %s' % CHAIN_SCHEMA]
    links = req.get('links')
    pair = dict(req, schema=SCHEMA, a=[[0, 0]], b=[[0, 0]])
    pair.pop('links', None)
    out = request_errors(pair)
    if not (isinstance(links, list) and 1 <= len(links) <= MAX_LINKS):
        out.append('links must list 1-%d links (a chain of 2-%d areas)' % (MAX_LINKS, MAX_LINKS + 1))
        return out
    for k, ln in enumerate(links):
        for side in ('a', 'b'):
            v = ln.get(side) if isinstance(ln, dict) else None
            if not (isinstance(v, list) and v and all(isinstance(p, list) and len(p) == 2 for p in v)):
                out.append('link %d: %s must list the hole spots [x, y]' % (k + 1, side))
    return out


def link_seed(seed, k):
    return (seed - 1 + 7919 * k) % 2000000000 + 1


def link_chain(req, log=print):
    """-> (result dict, tiles to write, the compiled plans); raises LinkError when a link is refused"""
    errs = chain_errors(req)
    if errs:
        raise LinkError('; '.join(errs))
    z, zc = req['z'], req['z'] + 1
    b0 = req['busy']
    rows = [list(r) for r in b0['rows']]
    tiles, results, plans, holes = {}, [], [], []

    def apart(p):
        return all(max(abs(p[0] - h[0]), abs(p[1] - h[1])) >= HOLE_GAP for h in holes)

    for k, ln in enumerate(req['links']):
        n = k + 1
        a = [p for p in ln['a'] if apart(p)]
        b = [p for p in ln['b'] if apart(p)]
        if not a or not b:
            raise LinkError('link %d: no hole spot of area %s lies apart from the holes made before it'
                            % (n, 'A' if not a else 'B'))
        busy = dict(b0, rows=[''.join(r) for r in rows])
        sub = dict(req, schema=SCHEMA, id='%s_%d' % (req['id'], n), name='%s %d' % (req['name'], n),
                   seed=link_seed(req['seed'], k), a=a, b=b, busy=busy)
        sub.pop('links', None)
        try:
            res, t, plan = link(sub, log)
        except LinkError as e:
            raise LinkError('link %d: %s' % (n, e))
        for kk, tile in t.items():
            tiles[kk] = tile
            # a cave tile is busy for the links after it; a frame tile is not (a later cave takes its place)
            if not tile.get('frame') and kk[2] == zc and b0['x0'] <= kk[0] < b0['x0'] + b0['w'] \
                    and b0['y0'] <= kk[1] < b0['y0'] + b0['h']:
                rows[kk[1] - b0['y0']][kk[0] - b0['x0']] = '1'
        holes.extend(res['holes'])
        results.append(res)
        plans.append(plan)
    first = results[0]
    result = dict(schema=RESULT_SCHEMA, ok=True, id=req['id'], seed=first['seed'], z=z, links=len(results),
                  holes=[h for r in results for h in r['holes']], ladders=[b for r in results for b in r['ladders']],
                  cave=first['cave'], caves=[r['cave'] for r in results], seeds=[r['seed'] for r in results],
                  tiles=sum(r['tiles'] for r in results), frame=sum(r['frame'] for r in results),
                  hole_id=first['hole_id'], ladder_id=first['ladder_id'], otbm='%s.otbm' % req['id'], error='')
    return result, tiles, plans


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    req_path, out = argv
    os.makedirs(out, exist_ok=True)
    try:
        with open(req_path, encoding='utf-8') as f:
            req = json.load(f)
    except (OSError, ValueError) as e:
        req, err = {}, 'the request could not be read: %s' % e
    else:
        err = ''
    result = None
    chain = isinstance(req, dict) and req.get('schema') == CHAIN_SCHEMA
    if not err:
        try:
            result, tiles, plan = link_chain(req) if chain else link(req)
        except LinkError as e:
            err = str(e)
    if err:
        result = dict(schema=RESULT_SCHEMA, ok=False, id=req.get('id', ''), error=err)
        print('ERROR ' + err)
    else:
        with open(os.path.join(out, result['otbm']), 'wb') as f:
            f.write(otbm_with_holes(req['name'], req['id'], tiles))
        for k, p in enumerate(plan if chain else [plan]):
            name = '%s_%d-plan.json' % (req['id'], k + 1) if chain else '%s-plan.json' % req['id']
            with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
                json.dump(p, f, indent=1, sort_keys=True)
        if chain:
            print('%d links' % result['links'])
        print('holes %s, ladders %s; cave %d x %d at %d, %d, %d (%d tiles, %d frame), seed %d'
              % (' '.join('%d,%d,%d' % tuple(h) for h in result['holes']),
                 ' '.join('%d,%d,%d' % tuple(b) for b in result['ladders']),
                 result['cave'][2], result['cave'][3], result['cave'][0], result['cave'][1], result['cave'][4],
                 result['tiles'], result['frame'], result['seed']))
    with open(os.path.join(out, 'result.json'), 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1, sort_keys=True)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
