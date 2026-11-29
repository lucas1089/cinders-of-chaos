#!/usr/bin/env python3
"""python3 -I server/tools/check_xmas_decor_test.py : check_xmas_decor.py on a stand-in map (O792).

A field of sand with an east-west wall, a north-south wall, a pillar, a door, stairs, a house tile and a one tile way. Good rows:
a garland on each wall side, a tree against the pillar, a 2x2 tree against the wall, an arch on open floor. Each refusal names the
row: an unknown key, a wall row on the wrong side or with no street in front, a tree on open floor, a tree that closes the one tile
way, a footprint over the house or the stairs, a row next to the door, a spawn centre, two rows on one tile, no tile. The rows and
ids readers refuse bad lines; the committed config and ids files read. No base server needed (numpy for otbm.py)."""
import contextlib, io, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))
import check_xmas_decor as X  # noqa: E402
import install_content_areas as IC  # noqa: E402
import map_guard_testkit as K  # noqa: E402
import otbm  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


SAND, WALL_H, WALL_V, PILLAR, DOOR, STAIRS = 100, 1050, 1051, 1052, 1209, 1385
KINDS = X.Kinds({SAND}, {WALL_H, WALL_V, PILLAR, DOOR}, {DOOR, STAIRS}, {WALL_H}, {WALL_V})
IDS = {'garland_h': dict(id=48606, w=1, h=1, fw=1, fh=1, kind='wall', side='h', lit=True),
       'garland_v': dict(id=48607, w=1, h=1, fw=1, fh=1, kind='wall', side='v', lit=True),
       'tree': dict(id=48608, w=1, h=2, fw=1, fh=1, kind='solid', side='', lit=False),
       'big_tree': dict(id=48609, w=2, h=2, fw=2, fh=2, kind='solid', side='', lit=True),
       'arch': dict(id=48610, w=2, h=2, fw=2, fh=1, kind='arch', side='', lit=False)}


def tiles():
    t = {(x, y, 7): [K.item(SAND)] for y in range(10, 31) for x in range(10, 41)}
    for x in range(12, 20):                                    # east-west wall on y 12, street south of it
        t[(x, 12, 7)] = [K.item(SAND), K.item(WALL_H)]
    for y in range(14, 20):                                    # north-south wall on x 30, street east of it
        t[(30, y, 7)] = [K.item(SAND), K.item(WALL_V)]
    t[(16, 18, 7)] = [K.item(SAND), K.item(PILLAR)]
    t[(18, 13, 7)] = [K.item(SAND), K.item(WALL_V)]               # blocks the street in front of the wall tile (18, 12)
    t[(22, 16, 7)] = [K.item(SAND), K.item(DOOR)]
    t[(36, 12, 7)] = [K.item(SAND), K.item(STAIRS)]
    t[(25, 24, 7)] = K.tile_node((25, 24, 7), [K.item(SAND)], house=3)
    for x in range(10, 41):                                    # a one tile way along y 28 between walls
        t[(x, 27, 7)] = [K.item(SAND), K.item(WALL_H)]
        t[(x, 29, 7)] = [K.item(SAND), K.item(WALL_H)]
    return t


def world_of(root):
    mp = os.path.join(root, 'w.otbm')
    open(mp, 'wb').write(K.build(tiles()))
    return IC.World(otbm.load_otbm(mp))


def row(x, y, key, z=7):
    return dict(pos=(x, y, z), key=key, zone='test', line=0)


GOOD = [row(14, 12, 'garland_h'), row(30, 16, 'garland_v'), row(16, 19, 'tree'), row(14, 14, 'big_tree'),
        row(20, 22, 'arch')]
BAD = [(row(20, 20, 'snowman'), 'unknown key'),
       (row(30, 15, 'garland_h'), 'no east-west wall'),
       (row(13, 12, 'garland_v'), 'no north-south wall'),
       (row(20, 21, 'garland_h'), 'no east-west wall'),
       (row(18, 12, 'garland_h'), 'not walkable street'),
       (row(34, 22, 'tree'), 'not against a wall'),
       (row(20, 28, 'tree'), 'cut'),
       (row(26, 25, 'big_tree'), 'house tile'),
       (row(37, 13, 'big_tree'), 'floor change'),
       (row(23, 17, 'tree'), 'next to it'),
       (row(21, 15, 'arch'), 'next to it'),
       (row(18, 20, 'arch'), 'spawn'),
       (row(50, 50, 'tree'), 'no tile')]


def main():
    root = tempfile.mkdtemp()
    w = world_of(root)
    spots = {(17, 20, 7)}
    check(X.check_rows(w, KINDS, spots, GOOD, IDS) == [], 'good rows pass: %s' % X.check_rows(w, KINDS, spots, GOOD, IDS))
    for r, want in BAD:
        bad = X.check_rows(w, KINDS, spots, GOOD + [r], IDS)
        check(len(bad) == 1 and want in bad[0], '%s refused with "%s": %s' % (r['key'], want, bad))
    # two rows on one tile: a second garland on the same wall, a tree on the big tree's footprint
    bad = X.check_rows(w, KINDS, spots, GOOD + [row(14, 12, 'garland_h')], IDS)
    check(len(bad) == 1 and 'already carries' in bad[0], 'second garland on a wall refused: %s' % bad)
    bad = X.check_rows(w, KINDS, spots, GOOD + [row(13, 13, 'tree')], IDS)
    check(len(bad) == 1 and 'taken by big_tree' in bad[0], 'tree on the big tree refused: %s' % bad)
    # a tree fine alone cuts the walk once another row stands beside it: the two close the gap between the pillar and the wall
    gap = [row(16, 17, 'tree'), row(16, 16, 'tree'), row(16, 15, 'tree')]
    check(X.check_rows(w, KINDS, spots, gap[:1], IDS) == [], 'one tree by the pillar passes')
    bad = X.check_rows(w, KINDS, spots, gap, IDS)
    check(any('not against a wall' in b for b in bad), 'trees in a line out from the pillar refused: %s' % bad)
    # readers
    cfg = os.path.join(root, 'cfg.lua')
    open(cfg, 'w').write('local C = {}\nC.rows = {\n  -- temple\n  {14, 12, 7, "garland_h", "temple"},\n'
                         '  {16, 19, 7, "tree", "temple"}, -- by the pillar\n}\nreturn C\n')
    rows = X.read_rows(cfg)
    check([r['pos'] for r in rows] == [(14, 12, 7), (16, 19, 7)] and rows[1]['zone'] == 'temple', 'rows read: %s' % rows)
    open(cfg, 'w').write('local C = {}\nC.rows = {\n  {14, 12, "garland_h", "temple"},\n}\nreturn C\n')
    try:
        X.read_rows(cfg)
        check(False, 'a row without z refused')
    except X.DecorError as e:
        check('not {x, y, z' in str(e), 'bad row named: %s' % e)
    open(cfg, 'w').write('local C = {}\nreturn C\n')
    try:
        X.read_rows(cfg)
        check(False, 'no rows block refused')
    except X.DecorError:
        pass
    ids = os.path.join(root, 'ids.lua')
    open(ids, 'w').write('local M = {}\nM.items = {\n  ["tree"] = {id = 48608, w = 1, h = 2, fw = 1, fh = 1, kind = "solid"},\n'
                         '  ["g_h"] = {id = 48606, w = 1, h = 1, fw = 1, fh = 1, kind = "wall", side = "h", lit = true},\n}\nreturn M\n')
    got = X.read_ids(ids)
    check(got['tree']['kind'] == 'solid' and got['g_h']['side'] == 'h' and got['g_h']['lit'], 'ids read: %s' % got)
    # the committed files
    real = X.read_ids()
    check(len(real) == 658 and min(v['id'] for v in real.values()) == 48606, 'committed ids: %d items' % len(real))
    rows = X.read_rows()
    check(len(rows) > 0, 'committed rows read')
    check(all(r['key'] in real for r in rows), 'every committed row names an item of the ids file')
    check(len({r['pos'] for r in rows}) == len(rows), 'no two committed rows on one tile')
    with contextlib.redirect_stdout(io.StringIO()):
        check(X.main(['--bogus']) == 1 and X.main([]) == 1, 'bad arguments refused')
    # keepClear boxes and the places scripts name
    keep = [(19, 21, 21, 23, 7, 'a portal row')]
    bad = X.check_rows(w, KINDS, spots, GOOD, IDS, keep)
    check(len(bad) == 1 and 'kept clear (a portal row)' in bad[0] and 'arch' in bad[0], 'arch in a keepClear box refused: %s' % bad)
    bad = X.check_rows(w, KINDS, spots, GOOD, IDS, (), {(15, 13, 7)})
    check(len(bad) == 2 and all('a script names (15,13,7)' in b for b in bad), 'rows next to a script place refused: %s' % bad)
    bad = X.check_rows(w, KINDS, spots, GOOD, IDS, [(30, 16, 31, 16, 7, 'front')])
    check(len(bad) == 1 and 'garland_v' in bad[0], 'a wall row whose front is kept clear refused: %s' % bad)
    open(cfg, 'w').write('local C = {}\nC.keepClear = {\n  {1, 2, 3, 4, 7, "why"}, -- a box\n}\nreturn C\n')
    check(X.read_keep(cfg) == [(1, 2, 3, 4, 7, 'why')], 'keepClear read')
    sp = os.path.join(root, 'data', 'scripts')
    os.makedirs(os.path.join(sp, 'tests'))
    open(os.path.join(sp, 'a_config.lua'), 'w').write('portal = {x = 32372, y = 32235, z = 6}\nlamp = {32382, 32249}\nprice = 12\n')
    open(os.path.join(sp, 'tests', 'b_test.lua'), 'w').write('{x = 32001, y = 32002}\n')
    open(os.path.join(sp, 'xmas_decor_config.lua'), 'w').write('{32003, 32004, 7}\n')
    check(X.script_spots(os.path.join(root, 'data')) == {(32372, 32235, 6), (32382, 32249, 7)},
          'script places read, tests and the xmas files left out: %s' % X.script_spots(os.path.join(root, 'data')))
    check(len(X.read_keep()) >= 3, 'committed keepClear boxes read')
    # O794: a ground that changes the floor (the depot's stairs down, items.xml fromid / toid with floorchange) is banned
    import struct
    from install_gems import escape, attr, START, END, A_SERVERID, A_CLIENTID

    def node(sid, group):
        body = struct.pack('<I', 0) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', sid))
        return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])
    idir = os.path.join(root, 'kinds', 'items')
    os.makedirs(idir)
    with open(os.path.join(idir, 'items.otb'), 'wb') as f:
        f.write(b'\x00\x00\x00\x00' + bytes([START, 0]) + escape(struct.pack('<I', 0))
                + b''.join(node(i, 1) for i in (SAND, 8282, 8283, 8284)) + bytes([END]))
    with open(os.path.join(idir, 'items.xml'), 'w') as f:
        f.write('<items>\n<item id="%d" name="sand"/>\n<item fromid="8282" toid="8283" name="stairs">\n'
                '\t<attribute key="floorchange" value="down"/>\n</item>\n<item id="8284" name="stone floor"/>\n</items>\n' % SAND)
    k = X.Kinds.from_data(os.path.join(root, 'kinds'))
    check({8282, 8283} <= k.grounds and {8282, 8283} <= k.banned, 'a floor changing ground of a fromid / toid range banned')
    check(SAND not in k.banned and 8284 not in k.banned, 'plain grounds not banned: %s' % sorted(k.banned))
    print('check_xmas_decor_test: %s' % ('FAILED %d' % failed if failed else 'ok'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
