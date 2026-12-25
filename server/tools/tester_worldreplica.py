#!/usr/bin/env python3
"""The world walk offline as live walks it (O1008, server/README.md "World walk after O1007 (O1008)"; tests: tester_worldwalk_test.py).

`tester_worldwalk.py --hold` (O995) checks that a route and its legs exist: each leg by the engine's search FROM ITS WAYPOINT. The bot of a
live run does not stand on its waypoints: the helper's `path toward` walks a near goal to within one tile (pathTo maxD 1), the bot steps
an engine diagonal as two straight steps (tester_checks.RAID_DIRS), and a closed door opens only by a use from beside it. So --hold held
all 143 targets of live run 49117697622 while 13 walks from the Brenmoor temple failed there in 39-287 s.

HelperIO answers the bot's own walk (tester_worldwalk.walk_to, the same legs, replans, finish and around) as tester_helper.lua does on
the map of the run: `path toward` (H.towardCandidates, the tile checks, pathTo by tester_worldroute.engine_path with H.searchDist),
`path pos`, `campaign state` / `go`, `tile` (a door of the map file solid until used), the steps (a refused step on a tile that blocks),
the use of a door (reach one tile), a floor change of the route's jumps. Creatures are left out (an NPC stands on no tile here), unless
O1011 `creatures` is given: tiles a monster stands on, solid to the engine's search and to a step as in game, named by `tile`
(creature); after each step of the bot a monster within AGGRO_REACH moves onto a free tile beside it (a melee monster closes in, so a
pack surrounds the bot), and the bot kills the nearest within FIGHT_REACH every KILL_SECS seconds it waits (the fight of the rotation
and the helper's aim). Live runs 49142230795 / 49163868206 ended two walks among such packs "no path" where the empty replica walked through.

  python3 -I tester_worldwalk.py --walk SERVER_DIR [--from X,Y,Z] [--spawns] [REGION or TARGET KEY ...]

Standard library only (the router needs numpy).
"""
import math

import tester_checks as TX
import tester_worldroute as TWR


DIRS = {(0, -1): 0, (1, 0): 1, (0, 1): 2, (-1, 0): 3, (-1, 1): 4, (1, 1): 5, (-1, -1): 6, (1, -1): 7}
TOWARD_NEAR = 16          # H.TOWARD.near: a goal this near is its own leg
TOWARD_SHORTER = (14, 10, 6)
TOWARD_SIDES = (3, -3, 6, -6)
TOWARD_TRIES = 8          # the candidates the helper tries
FLOOR_REACH = 3           # tiles from the route's landing a floor change takes the bot (stairs one tile beside, a ladder below)
STEP_SECS = 0.35          # seconds a step takes in the replica's clock
HELPER_SECS = 0.3
FIGHT_REACH = 5           # O1011: tiles: the helper aims a tester at the nearest monster within 5 tiles
AGGRO_REACH = 4           # O1011: tiles: a monster this near the bot closes in on it
KILL_SECS = 8.0           # O1011: seconds of a wait the replica's bot takes to kill one monster
NAME = 'Replica'   # the walker's name in the walk's state


def toward_candidates(fr, dest, seed=0):
    """H.towardCandidates of tester_helper_core.lua"""
    dx, dy = dest[0] - fr[0], dest[1] - fr[1]
    if max(abs(dx), abs(dy)) <= TOWARD_NEAR:
        return [tuple(dest)]
    ln = math.sqrt(dx * dx + dy * dy)
    ux, uy = dx / ln, dy / ln
    turn = seed % len(TOWARD_SIDES)
    side = [0] + [TOWARD_SIDES[(i + turn) % len(TOWARD_SIDES)] for i in range(len(TOWARD_SIDES))]
    out, seen = [], set()
    for ln_ in TOWARD_SHORTER:
        for sd in side:
            x = math.floor(fr[0] + ux * ln_ - uy * sd + 0.5)
            y = math.floor(fr[1] + uy * ln_ + ux * sd + 0.5)
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y, fr[2]))
    return out


class HelperIO:
    """the io of tester_worldwalk.walk_to on the map of the router (see the module text)"""

    def __init__(self, router, at, name=NAME, creatures=None):
        self.r, self.pos, self.clock, self.name = router, tuple(at), 0.0, name
        self.creatures, self.fought, self.killed = set(creatures or ()), 0.0, []
        self.cmds, self.refused, self.opened = [], [], set()
        self.flee_log, self.recent, self.recent_n = [], [], 0

    def free(self, p):
        if p in self.creatures:
            return False
        return self.r.walkable(p) or (p in self.r.doors and p in self.opened)

    def alive(self):
        return True

    def now(self):
        return self.clock

    def nearby(self, reach):
        """Same-floor Chebyshev square, independent of the number of spawns on other maps."""
        x, y, z = self.pos
        return [(i, j, z) for i in range(x - reach, x + reach + 1)
                for j in range(y - reach, y + reach + 1) if (i, j, z) in self.creatures]

    async def sleep(self, s):
        self.clock += s
        if not self.creatures:
            return
        self.fought += s
        while self.fought >= KILL_SECS:   # O1011: the bot fights the nearest monster in reach while it waits
            self.fought -= KILL_SECS
            near = self.nearby(FIGHT_REACH)
            if not near:
                self.fought = 0.0
                return
            c = min(near, key=lambda c: (TWR.cheb(c, self.pos), c))
            self.creatures.discard(c)
            self.killed.append(c)

    def plan(self, t, p):
        pass

    async def chase(self, on):
        return True

    def _dirs(self, goal, maxd):
        p = TWR.engine_path(self.free, self.pos, goal, maxd, TWR.search_dist(self.pos, goal))
        if p is None:
            return None
        out, prev = [], self.pos
        for q in p:
            out.append(DIRS[(q[0] - prev[0], q[1] - prev[1])])
            prev = q
        return out

    def _floor(self, goal):
        """a floor change of the route: from a tile within one of the bot to the route's landing `goal` (else a landing within
        FLOOR_REACH of it; the real helper walks on from there by floorWay)"""
        best = None
        for dx in (0, -1, 1):
            for dy in (0, -1, 1):
                b = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
                for q in self.r.jumps.get(b) or []:
                    if q[2] == goal[2] and TWR.cheb(q, goal) <= FLOOR_REACH and (best is None or TWR.cheb(q, goal) < TWR.cheb(best, goal)):
                        best = q
        return best

    async def helper(self, command, kind, wait=4.0):
        self.cmds.append(command)
        self.clock += HELPER_SECS
        w = command.split()
        me = list(self.pos)
        if w[0] == 'campaign':
            if len(w) >= 5 and w[1] == 'go':
                self.pos = (int(w[2]), int(w[3]), int(w[4]))
            return {'pos': list(self.pos)}
        if w[0] == 'tile':
            p = tuple(int(v) for v in w[1:4])
            return {'x': p[0], 'y': p[1], 'z': p[2], 'solid': p in self.r.doors and p not in self.opened, 'creature': p in self.creatures,
                    'pz': False}
        if w[0] in ('bag', 'info', 'explore'):
            return {'pos': me, 'ground': True}
        if w[0] != 'path' or len(w) < 5:
            return {'err': 'unknown'}
        goal = (int(w[2]), int(w[3]), int(w[4]))
        if goal[2] != self.pos[2]:
            q = self._floor(goal)
            if q is None:
                return {'pos': me, 'err': 'another floor'}
            self.pos = q
            if TWR.cheb(q, goal) > 1:   # the landing beside the route's: the walk on to it on the new floor
                dirs = self._dirs(goal, 1)
                if dirs:
                    await self.walk(TX.raid_path_steps(dirs, diagonal=True))
            return {'pos': list(self.pos), 'here': True, 'dist': TWR.cheb(self.pos, goal), 'path': []}
        d = TWR.cheb(goal, self.pos)
        if w[1] == 'pos':
            if d <= 1:
                return {'pos': me, 'dist': d, 'here': True, 'path': []}
            dirs = self._dirs(goal, 1)
            return {'pos': me, 'dist': d, 'path': dirs} if dirs else {'pos': me, 'err': 'no path'}
        if d == 0:
            return {'pos': me, 'dist': 0, 'here': True, 'path': []}
        for i, c in enumerate(toward_candidates(self.pos, goal, len(self.cmds))):
            if i >= TOWARD_TRIES:
                break
            if not self.free(c):
                continue
            dirs = self._dirs(c, 1 if c == goal else 0)
            if dirs:   # the helper's pathTo: an empty path (already within one) is "no path" too
                return {'pos': me, 'dist': d, 'path': dirs}
        return {'pos': me, 'dist': d, 'err': 'no path'}

    def close_in(self):
        """O1011: every monster within AGGRO_REACH of the bot and not beside it moves onto the free tile beside the bot nearest to it"""
        if not self.creatures:
            return
        x, y, z = self.pos
        # Snapshot in coordinate order before moving any monster.
        for c in self.nearby(AGGRO_REACH):
            if TWR.cheb(c, self.pos) <= 1:
                continue
            ring = [(x + dx, y + dy, z) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]
            ring = [p for p in ring if self.r.walkable(p) and p not in self.creatures]
            if not ring:
                return
            self.creatures.discard(c)
            self.creatures.add(min(ring, key=lambda p: (TWR.cheb(p, c), p)))

    async def walk(self, steps):
        done = 0
        for i, (dx, dy) in enumerate(steps):
            self.clock += STEP_SECS
            n = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
            if not self.free(n):
                self.refused.append((self.pos, n))
                return done, i
            self.pos = n
            done += 1
            self.close_in()
        return done, None

    async def step(self, dx, dy):
        n = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        self.clock += STEP_SECS
        if self.free(n):
            self.pos = n
            self.close_in()
        return True

    async def use_at(self, pos, cid, stack=0, wait=1.5):
        self.clock += wait
        p = tuple(pos)
        if p in self.r.doors and p[2] == self.pos[2] and TWR.cheb(p, self.pos) <= 1:
            self.opened.add(p)
        return []
