#!/usr/bin/env python3
"""python3 -I server/tools/plan_xmas_decor_test.py : plan_xmas_decor.py on a stand-in town (O792 follow-up).

A walled field of sand with a street under an east-west wall, a north-south wall, a protection zone room (the temple) with a door,
a big square under a long wall, a counter, a door, a house tile, an NPC, a guard and a monster's place. The planner's rows pass
check_xmas_decor.check_rows; the same seed gives the same rows; the two 3 x 3 town trees stand in the squares; wall runs carry one design
along their length; indoor pieces stand in the protection zone room; the guard makes a `gates` zone; no blocking piece stands next
to the counter, within 2 of the NPC or the door, or narrows a street below 3 free tiles; the rows writer and reader agree; the
real pack table and ids give every pool. No base server needed."""
import contextlib, io, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))
import check_xmas_decor as X  # noqa: E402
import plan_xmas_decor as P  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


SAND, WALL_H, WALL_V, PILLAR, DOOR, COUNTER = 100, 1050, 1051, 1052, 1209, 1620
KINDS = X.Kinds({SAND}, {WALL_H, WALL_V, PILLAR, DOOR, COUNTER}, {DOOR}, {WALL_H}, {WALL_V})
BOX = (0, 0, 59, 49)
ZONES = (('temple', (4, 29, 16, 42)), ('market', (0, 0, 59, 20)), ('fountains', (31, 21, 59, 48)), ('outer', BOX))
NPC, GUARD, DOORP, COUNTERP, MONSTER = (12, 15, 7), (50, 47, 7), (40, 10, 7), (20, 11, 7), (8, 13, 7)


class World:
    def __init__(self, tiles):
        self.t = tiles

    def stack(self, p):
        t = self.t.get(p)
        return None if t is None else list(t['s'])

    def house(self, p):
        t = self.t.get(p)
        return bool(t and t['h'])

    def flags(self, p):
        t = self.t.get(p)
        return t['f'] if t else 0


def town():
    t = {(x, y, 7): dict(s=[SAND], h=0, f=0) for y in range(BOX[1], BOX[3] + 1) for x in range(BOX[0], BOX[2] + 1)}

    def put(x, y, i):
        t[(x, y, 7)]['s'].append(i)
    for x in range(60):
        put(x, 0, WALL_H)
        put(x, 49, WALL_H)
    for y in range(1, 49):
        put(0, y, WALL_V)
        put(59, y, WALL_V)
    for x in range(3, 50):                     # the street: an east-west wall on y 10, open south of it to y 20
        put(x, 10, WALL_H)
    for x in range(3, 57):                     # the square's north wall on y 21, open south of it
        put(x, 21, WALL_H)
    for y in range(22, 44):                    # a north-south wall on x 20 between the room and the square
        put(20, y, WALL_V)
    for x in range(4, 17):                     # the temple room: walls round x 4..16, y 29..42, protection zone floor
        put(x, 29, WALL_H)
        put(x, 42, WALL_H)
    for y in range(30, 42):
        put(4, y, WALL_V)
        put(16, y, WALL_V)
        for x in range(5, 16):
            t[(x, y, 7)]['f'] = 1
    t[(10, 42, 7)]['s'] = [SAND, DOOR]         # the temple door
    t[DOORP]['s'] = [SAND, DOOR]               # a door in the street wall
    put(COUNTERP[0], COUNTERP[1], COUNTER)     # a counter by the street wall
    t[(30, 15, 7)]['h'] = 7                    # a house tile in the street
    return t


def planner(seed=P.SEED, budgets=(70, 70, 4)):
    ids, table = X.read_ids(), P.read_table()
    w = World(town())
    return P.Planner(w, KINDS, {MONSTER, NPC, GUARD}, [NPC, GUARD], [GUARD], ids, table, [], set(), {}, {COUNTER},
                     box=BOX, seed=seed, budgets=budgets, zones=ZONES, arch_spots=(('fountains', 40, 30),)), w, ids, table


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def main():
    pl, w, ids, table = planner()
    rows = pl.plan()
    kinds = {ids[r['key']]['kind'] for r in rows}
    check(len(rows) > 60 and kinds == {'wall', 'solid', 'arch'}, 'rows of every kind: %d %s' % (len(rows), kinds))
    bad = X.check_rows(w, KINDS, {MONSTER, NPC, GUARD}, rows, ids)
    check(bad == [], 'every planned row passes check_rows: %s' % bad[:3])
    check(all(BOX[0] <= r['pos'][0] <= BOX[2] and BOX[1] <= r['pos'][1] <= BOX[3] and r['pos'][2] == 7 for r in rows),
          'rows inside the box')
    again = planner()[0].plan()
    check([(r['pos'], r['key']) for r in again] == [(r['pos'], r['key']) for r in rows], 'the same seed gives the same rows')
    other = planner(seed=5)[0].plan()
    check([(r['pos'], r['key']) for r in other] != [(r['pos'], r['key']) for r in rows], 'another seed gives other rows')
    grand = [r for r in rows if ids[r['key']]['fw'] == 3]
    check(len(grand) == 2 and all(r['zone'] in P.GRAND_ZONES for r in grand), 'the 3 x 3 town trees in the squares: %s' % grand)
    # wall lines: neighbouring wall pieces of a run share their design
    walls = {r['pos']: r['key'] for r in rows if ids[r['key']]['kind'] == 'wall'}
    same = sum(1 for p, k in walls.items() if walls.get((p[0] + 1, p[1], p[2])) == k or walls.get((p[0], p[1] + 1, p[2])) == k)
    check(same >= len(walls) // 3, 'wall runs carry a design along them: %d of %d' % (same, len(walls)))
    lit = sum(ids[r['key']]['lit'] for r in rows if ids[r['key']]['kind'] == 'wall')
    check(lit > 0, 'light lines on the walls')
    room = [r for r in rows if ids[r['key']]['kind'] == 'solid' and w.flags(r['pos']) & 1]
    check(room and any(table[r['key']]['family'] == 'indoor' for r in room), 'indoor pieces in the protection zone room')
    check(any(r['zone'] == 'gates' for r in rows), 'the guard makes a gates zone')
    check(len({table[r['key']]['design'] for r in rows}) >= len(rows) * 0.5, 'least-used designs first: many designs')
    for r in rows:
        it = ids[r['key']]
        if it['kind'] != 'solid':
            continue
        fp = X.footprint(r['pos'], it)
        check(all(cheb(q, COUNTERP) > 1 for q in fp), '%s not next to the counter' % (r,))
        check(all(cheb(q, NPC) > 2 and cheb(q, DOORP) > 2 and cheb(q, (10, 42)) > 2 for q in fp), '%s off the NPC and doors' % (r,))
    # the street rule on its own: a piece that leaves 2 free tiles is refused, 3 is fine
    tiles = {(x, y, 7): dict(s=[SAND], h=0, f=0) for y in range(0, 12) for x in range(0, 12)}
    for x in range(12):
        tiles[(x, 0, 7)]['s'].append(WALL_H)
        tiles[(x, 4, 7)]['s'].append(WALL_H)    # a street of 3 tiles between y 0 and y 4
    small = P.Planner(World(tiles), KINDS, set(), [], [], ids, table, [], set(), box=(0, 0, 11, 11), budgets=(0, 0, 0))
    tree = dict(fw=1, fh=1, kind='solid')
    check(small.extra_floor([(5, 1, 7)], tree) == 'the street in front gets narrow', 'a piece in a 3 tile street refused')
    check(small.extra_floor([(5, 5, 7)], tree) is None, 'a piece with 3 free tiles in front passes')
    check(small.extra_floor([(5, 7, 7)], tree) == 'not against the map', 'a piece on open floor refused')
    # NPCs and guards of a spawn file
    root = tempfile.mkdtemp()
    sp = os.path.join(root, 's.xml')
    open(sp, 'w').write('<spawns><spawn centerx="32300" centery="32200" centerz="7" radius="1">'
                        '<npc name="Grimros, The Guard" x="1" y="0" z="7"/><npc name="Isora" x="0" y="2" z="7"/>'
                        '<monster name="Rat" x="1" y="1" z="7"/><npc name="Far" x="0" y="0" z="6"/></spawn></spawns>')
    npcs, guards = P.npcs_of(sp)
    check(npcs == [(32300, 32202, 7), (32301, 32200, 7)] and guards == [(32301, 32200, 7)], 'NPCs and guards: %s %s' % (npcs, guards))
    # the rows writer and the checker's reader agree
    cfg = os.path.join(root, 'cfg.lua')
    open(cfg, 'w').write('local C = {}\nC.keepClear = {\n}\nC.rows = {\n\t{1, 2, 7, "x", "y"},\n}\n\nreturn C\n')
    P.write_rows(rows, cfg)
    back = X.read_rows(cfg)
    check([(r['pos'], r['key'], r['zone']) for r in back] == [(r['pos'], r['key'], r['zone']) for r in rows], 'rows written and read')
    check(open(cfg).read().endswith('}\n\nreturn C\n') and '\t-- temple' in open(cfg).read(), 'the block replaced, zone notes')
    lines = P.summary(rows, ids, table)
    check(lines[0].startswith('rows %d:' % len(rows)) and 'designs' in lines[1], 'summary: %s' % lines[:2])
    # the real table
    check(len(table) == 658 and all(set(v) == {'design', 'family', 'orientation', 'lit'} for v in table.values()), 'pack table read')
    pools = P.Pools(ids, table)
    check(len(pools.arch) == 8 and len(pools.p['treegrand']) == 2 and all(pools.wall[s]['lights'] for s in 'hv'), 'pools')
    with contextlib.redirect_stdout(io.StringIO()):
        check(P.main(['--bogus']) == 1 and P.main([]) == 1, 'bad arguments refused')
        check(P.main([os.path.join(root, 'nodata')]) == 1, 'no map refused')
    print('plan_xmas_decor_test: %s' % ('FAILED %d' % failed if failed else 'ok'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
