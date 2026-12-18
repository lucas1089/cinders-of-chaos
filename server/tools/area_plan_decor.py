#!/usr/bin/env python3
"""Dressing of a compiled area (area_plan_compile.py; docs/MAP_GUIDE.md "Area planner", Decoration).

The area generator lays grounds, borders, walls and a light scatter. This pass adds the biome's decoration kit
(areaplan/decor_kits.json: stock 10.98 items measured on the pair, grouped by look and role) with placement rules
instead of a uniform scatter:
  * halls and boss rooms of a dungeon: pillars in mirrored rows, braziers beside the throne, statues in the corners;
  * wall decoration hung on the north and west walls of dungeon rooms (torches, candles, tapestries, banners), the
    light pieces as often as the plan's light asks;
  * light props against the walls (braziers, lava holes, glowing mushrooms, crystals);
  * corner pieces, wall-hugging props, clusters of 2-5 small items around an anchor piece, edging along paths;
  * floor detail on a gradient: dense along the walls, sparse in the middle so fights stay readable.
  * nothing else next to a quest chest (`clear_around`, run last): the reward chest is one tile, front facing, and stands
    alone; every decoration item, hung wall piece and loose scatter on the eight tiles around it is taken off again.
Rules: never on a protected tile (spawn, teleport, its landing, link, chest, NPC, boss, arrival), nothing blocking on a
route the area needs (the shortest walks from the arrival to every zone, spawn and special tile) or inside a planned
path, a blocking piece only where its walkable neighbours stay joined, one decoration item per tile. The QA of the
compiler checks afterwards that no walkable tile was cut off. `decoration` scales every rate, `light` the lights.
"""
import json, os, re

import area_plan_core as C

KITS_PATH = os.path.join(C.PLANDIR, 'decor_kits.json')
# the owner's decoration of client pair 26 (desert plants, the waypoint seal): merged only while the server switch
# ChaosOwnerArt.PAIR26 is on (server/data/lib/chaos_owner_art.lua; a client on an older pair has no such items)
OWNER_PATH = os.path.join(C.PLANDIR, 'decor_owner_art.json')
OWNER_SWITCH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'lib',
                            'chaos_owner_art.lua')
# the catacomb kit of the client pair 27 trial (sarcophagi, crypt hatches, the portal ring): merged after the owner's
# overlay only while ChaosAssetsArt.PAIR27 is on (server/data/lib/chaos_assets_art.lua; off while pair 27 is a trial)
ASSETS_PATH = os.path.join(C.PLANDIR, 'decor_assets_art.json')
ASSETS_SWITCH = os.path.join(os.path.dirname(OWNER_SWITCH), 'chaos_assets_art.lua')
# the harvest kit of client pair 33 (corn, pumpkins, tombstones, urns, coffins, ...; kits for the biomes harvest and
# harvest_crypt): merged last, only while ChaosHarvestArt.PAIR33 is on (server/data/lib/chaos_harvest_art.lua)
HARVEST_PATH = os.path.join(C.PLANDIR, 'decor_pack33_kit.json')
HARVEST_SWITCH = os.path.join(os.path.dirname(OWNER_SWITCH), 'chaos_harvest_art.lua')
DECOR = {'sparse': 0.55, 'normal': 1.0, 'dense': 1.5}
LIGHT = {'dark': 0.5, 'dim': 0.75, 'normal': 1.0, 'bright': 1.5}
# rates at "normal" (per candidate tile unless noted)
RATE = dict(floor_wall=0.14, floor_near=0.08, floor_mid=0.03, wall_side=0.07, corner=0.55, clusters_per100=1.9,
            path_edge=0.16, wall_spacing=4, light_floor_per100=1.1, light_small=0.012, hall_min=(11, 9))
# no lone centre piece (owner 2026-11-14, Hollow Crypt): in these kits an anchor of the `centre` list that got fewer
# than LONE_MIN_DETAILS `around` details is taken back. Other kits keep their bytes (every placed plan stays as it is).
LONE_KITS = ('hollow_crypt_clean',)
LONE_MIN_DETAILS = 2
_kits = None


def owner_on(path=OWNER_SWITCH):
    if not os.path.isfile(path):
        return False
    return re.search(r'^M\.PAIR26\s*=\s*true\b', open(path, encoding='utf-8').read(), re.M) is not None


def assets_on(path=ASSETS_SWITCH):
    if not os.path.isfile(path):
        return False
    return re.search(r'^M\.PAIR27\s*=\s*true\b', open(path, encoding='utf-8').read(), re.M) is not None


def harvest_on(path=HARVEST_SWITCH):
    if not os.path.isfile(path):
        return False
    return re.search(r'^M\.PAIR33\s*=\s*true\b', open(path, encoding='utf-8').read(), re.M) is not None


def merge_owner(k, extra):
    """decor_kits.json plus the owner's overlay: its groups, its kits (a `base` kit's rows plus `add` rows per
    category; with `replace`, the `add` rows replace the base kit's rows of those categories) and its biome mapping;
    the input is not changed"""
    out = json.loads(json.dumps(k))
    for name, g in extra['groups'].items():
        assert name not in out['groups'], 'group %s twice' % name
        out['groups'][name] = g
    for name, spec in extra['kits'].items():
        kit = json.loads(json.dumps(out['kits'][spec['base']]))
        for cat, rows in spec['add'].items():
            kit[cat] = list(rows) if spec.get('replace') else kit.get(cat, []) + rows
        out['kits'][name] = kit
    out['biome_kit'].update(extra['biome_kit'])
    return out


def kits():
    global _kits
    if _kits is None:
        _kits = json.load(open(KITS_PATH, encoding='utf-8'))
        if owner_on():
            _kits = merge_owner(_kits, json.load(open(OWNER_PATH, encoding='utf-8')))
        if assets_on():
            _kits = merge_owner(_kits, json.load(open(ASSETS_PATH, encoding='utf-8')))
        if harvest_on():
            _kits = merge_owner(_kits, json.load(open(HARVEST_PATH, encoding='utf-8')))
    return _kits


def kit_for(biome):
    k = kits()
    name = k['biome_kit'].get(biome)
    return (name, k['kits'][name]) if name else (None, None)


def all_ids():
    """every id of the kits (for the id check of the QA)"""
    k = kits()
    out = set()
    for g in k['groups'].values():
        out.update(g['ids'])
    out.update(k['brushes'].values())
    out.update(k['roof']['ground'])
    return out


class Dresser:
    def __init__(self, tiles, walk, zones, kind, biome, protected, keep_clear, corridor, plain_ids, wall_kind, rng,
                 decoration='normal', light='normal', boss=None, style=None, tops=None):
        self.tiles, self.walk, self.zones, self.kind = tiles, walk, zones, kind
        self.halls_done = False
        self.reach, self.setcount, self.set_at, self.setlog = None, {}, [], None     # O1054 set pieces
        self.townlog = None      # O1054 towns
        self.protected, self.keep_clear, self.corridor = protected, keep_clear, corridor
        self.plain_ids, self.wall_kind, self.rng, self.boss = plain_ids, wall_kind, rng, boss
        self.dm = DECOR.get(decoration, 1.0)
        self.lm = LIGHT.get(light, 1.0)
        self.kit_name, self.kit = kit_for(biome)
        self.groups = kits()['groups']
        self.placed = []          # (tile, id, group, category)
        self.blocked = set()      # tiles a blocking piece took
        self.counts = {}
        self.fixed = {}
        self.fixed_groups = {g for cat in ('wall_h', 'wall_v', 'light_wall_h', 'light_wall_v')
                             for g, _w in (self.kit or {}).get(cat, [])}
        for gs in ((self.kit or {}).get('hall') or {}).values():
            self.fixed_groups.update(gs)
        self.zone_of = {}
        for z in zones:
            x1, y1, x2, y2, zz = z['rect']
            for y in range(y1, y2 + 1):
                for x in range(x1, x2 + 1):
                    self.zone_of.setdefault((x, y, zz), z)
        # O745: the walkable tops of a zone's plateaus (O744) dress with the zone: its kit at its density. The ramps,
        # their landings and the tile beyond each stairs ground are protected tiles; the lip and the gravel inside it
        # are not walkable, so nothing stands there
        self.tops = {}
        for z in zones:
            cells = sorted(t for t in (tops or {}).get(z['id'], ()) if t not in self.zone_of)
            if cells:
                self.tops[z['id']] = cells
                for t in cells:
                    self.zone_of[t] = z
        self.dist = self._wall_distance()
        self.style, self.style_rates, self.style_sizes = None, {}, None
        if style and self.kit:
            # a style profile (O743, area_plan_style.py): its kit groups, density and clusters
            import area_plan_style as ST
            ST.apply_dresser(self, style)

    # ------------------------------------------------------------------------------------------------ helpers
    def _wall_distance(self, cap=6):
        """steps (8 neighbours) from each walkable tile to the nearest tile that is not walkable"""
        dist = {}
        frontier = []
        for t in self.walk:
            if any((t[0] + dx, t[1] + dy, t[2]) not in self.walk for dx, dy in C.D8):
                dist[t] = 1
                frontier.append(t)
        d = 1
        while frontier and d < cap:
            d += 1
            nxt = []
            for t in frontier:
                for dx, dy in C.D8:
                    n = (t[0] + dx, t[1] + dy, t[2])
                    if n in self.walk and n not in dist:
                        dist[n] = d
                        nxt.append(n)
            frontier = nxt
        for t in self.walk:
            dist.setdefault(t, cap)
        return dist

    def occupied(self, t):
        return any(i not in self.plain_ids for i, _a in self.tiles[t]['items'])

    def pick_group(self, rows):
        rows = [r for r in rows if r[0] in self.groups]
        if not rows:
            return None
        total = sum(w for _g, w in rows)
        v = self.rng.random() * total
        for g, w in rows:
            v -= w
            if v < 0:
                return g
        return rows[-1][0]

    def clear(self, t):
        """take the generator's loose decoration off a tile, for a set piece (throne, braziers, pillars)"""
        if t in self.walk and t not in self.protected and t in self.tiles:
            self.tiles[t]['items'] = [it for it in self.tiles[t]['items'] if it[0] in self.plain_ids]

    def free(self, t):
        return t in self.walk and t not in self.protected and t in self.tiles and not self.occupied(t)

    def clear_around(self, centers, keep_ids):
        """take everything but the ids in keep_ids (grounds' borders, wall pieces, the chest) and items with attributes
        (portals, teleports, anything an action id marks) off the eight tiles around each centre; a blocking piece that
        goes makes its tile walkable again. -> number of items taken off. The decoration lists and counters follow."""
        ring = {(c[0] + dx, c[1] + dy, c[2]) for c in centers for dx, dy in C.D8} - set(centers)
        gone = 0
        for t in sorted(ring):
            if t not in self.tiles:
                continue
            items = self.tiles[t]['items']
            kept = [it for it in items if it[0] in keep_ids or it[1]]
            if len(kept) == len(items):
                continue
            gone += len(items) - len(kept)
            self.tiles[t]['items'] = kept
        if not gone:
            return 0
        placed, dropped = [], []
        for p in self.placed:
            t, iid, _g, _c = p
            (dropped if t in ring and t in self.tiles and all(i != iid for i, _a in self.tiles[t]['items']) else placed).append(p)
        self.placed = placed
        for t, _iid, g, cat in dropped:
            self.counts[cat] = self.counts.get(cat, 1) - 1
            if not self.counts[cat]:
                del self.counts[cat]
            if self.groups[g]['block'] and t in self.blocked:
                self.blocked.discard(t)
                self.walk.add(t)
        return gone

    def withdraw(self, t):
        """take back what put() placed last on tile t (a centre piece): the item, the block, the counters"""
        for n in range(len(self.placed) - 1, -1, -1):
            pt, iid, g, cat = self.placed[n]
            if pt != t:
                continue
            del self.placed[n]
            items = self.tiles[t]['items']
            for k in range(len(items) - 1, -1, -1):
                if items[k][0] == iid:
                    del items[k]
                    break
            self.counts[cat] = self.counts.get(cat, 1) - 1
            if not self.counts[cat]:
                del self.counts[cat]
            if self.groups[g]['block'] and t in self.blocked:
                self.blocked.discard(t)
                self.walk.add(t)
            return True
        return False

    def can_block(self, t, spacing=1, lanes=True):
        # set pieces of a hall may stand on a route: a blocking piece is only placed where its neighbours stay
        # joined, so the route bends round it
        if not self.free(t) or (lanes and t in self.keep_clear) or t in self.corridor:
            return False
        if spacing and any((t[0] + dx, t[1] + dy, t[2]) in self.blocked for dx in range(-spacing, spacing + 1)
                           for dy in range(-spacing, spacing + 1) if dx or dy):
            return False
        # a 2x2 sprite draws over its north-west neighbours: keep it off the tiles in front of protected ones
        if any((t[0] + dx, t[1] + dy, t[2]) in self.protected for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1),
                                                                             (1, 0), (0, 1), (1, 1))):
            return False
        return _simple(self.walk, t)

    def put(self, t, group, cat, iid=None):
        g = self.groups[group]
        if iid is not None:
            pass        # O1054 set pieces: one look per group inside a piece
        elif group in self.fixed_groups:
            # one look per area for hung cloth, banners and hall pieces (one tapestry colour, one pillar); the
            # _h and _v groups of one kind list their colours in the same order and share the pick
            stem = group[:-2] if group[-2:] in ('_h', '_v') else group
            k = self.fixed.setdefault('idx:' + stem, self.rng.randrange(len(g['ids'])))
            iid = g['ids'][k % len(g['ids'])]
        else:
            iid = g['ids'][self.rng.randrange(len(g['ids']))]
        self.tiles[t]['items'].append((iid, {}))
        if g['block']:
            self.walk.discard(t)
            self.blocked.add(t)
        self.placed.append((t, iid, group, cat))
        self.counts[cat] = self.counts.get(cat, 0) + 1
        return True

    def try_block(self, t, rows, cat, spacing=1):
        if not self.can_block(t, spacing):
            return False
        g = self.pick_group(rows)
        if not g:
            return False
        if not self.groups[g]['block']:
            return self.free(t) and self.put(t, g, cat)
        return self.put(t, g, cat)

    def covers_protected(self, t, group):
        """a sprite wider or taller than a tile draws over its west and north neighbours"""
        if self.groups[group]['size'] < 2:
            return False
        return any((t[0] + dx, t[1] + dy, t[2]) in self.protected for dx, dy in ((-1, 0), (0, -1), (-1, -1)))

    def try_flat(self, t, rows, cat):
        g = self.pick_group([r for r in rows if r[0] in self.groups and not self.groups[r[0]]['block']])
        if g and self.free(t) and not self.covers_protected(t, g):
            return self.put(t, g, cat)
        return False

    def chance(self, p):
        return self.rng.random() < p

    def rate(self, key):
        """RATE[key] times the kit's own factor for it (kit "rates")"""
        if key in self.style_rates:
            return self.style_rates[key]
        return RATE[key] * (self.kit.get('rates') or {}).get(key, 1.0)

    # ------------------------------------------------------------------------------------------------ passes
    def halls(self):
        if self.halls_done:
            return
        self.halls_done = True
        hall = (self.kit or {}).get('hall')
        if not hall or self.kind != 'dungeon':
            return
        mw, mh = RATE['hall_min']
        for z in self.zones:
            if z['shape'] != 'room':
                continue
            x1, y1, x2, y2, zz = z['rect']
            w, h = x2 - x1 + 1, y2 - y1 + 1
            is_boss = z['role'] == 'boss'
            if not is_boss and (max(w, h) < mw or min(w, h) < mh) and self.dm < 1.4:
                continue
            if 'hall_pillar' not in self.fixed:
                self.fixed['hall_pillar'] = self.pick_group([[g, 1] for g in hall['pillar']])
            pillar = self.fixed['hall_pillar']
            # mirrored rows along the long side, two tiles in from the walls, every 4 tiles
            pairs = []
            if w >= h:
                xs = list(range(x1 + 2, x2 - 1, 4))
                off = (x2 - 2 - xs[-1]) // 2 if xs else 0
                pairs = [((x + off, y1 + 2, zz), (x + off, y2 - 2, zz)) for x in xs]
            else:
                ys = list(range(y1 + 2, y2 - 1, 4))
                off = (y2 - 2 - ys[-1]) // 2 if ys else 0
                pairs = [((x1 + 2, y + off, zz), (x2 - 2, y + off, zz)) for y in ys]
            for a, b in pairs:
                self.clear(a)
                self.clear(b)
                if self.can_block(a, 1, False) and self.can_block(b, 1, False):
                    self.put(a, pillar, 'hall pillars')
                    self.put(b, pillar, 'hall pillars')
            # statues in the four inner corners, mirrored
            if 'hall_statue' not in self.fixed:
                self.fixed['hall_statue'] = self.pick_group([[g, 1] for g in hall.get('statue', [])])
            statue = self.fixed['hall_statue']
            if statue:
                cs = [(x1 + 1, y1 + 1, zz), (x2 - 1, y1 + 1, zz), (x1 + 1, y2 - 1, zz), (x2 - 1, y2 - 1, zz)]
                for a, b in ((cs[0], cs[1]), (cs[2], cs[3])):
                    if self.can_block(a, 1, False) and self.can_block(b, 1, False):
                        self.put(a, statue, 'hall statues')
                        self.put(b, statue, 'hall statues')
            if is_boss and self.boss:
                bx, by, bz = self.boss
                throne = self.pick_group([[g, 1] for g in hall.get('throne', [])])
                for dy in (-2, -1):
                    t = (bx, by + dy, bz)
                    self.clear(t)
                    if throne and self.free(t):
                        self.put(t, throne, 'throne')
                        break
                brazier = self.pick_group([[g, 1] for g in hall.get('brazier', [])])
                for dx, dy in ((2, -2), (3, -1), (2, -1), (3, -2), (2, 0)):
                    a, b = (bx - dx, by + dy, bz), (bx + dx, by + dy, bz)
                    self.clear(a)
                    self.clear(b)
                    if brazier and self.can_block(a, 0, False) and self.can_block(b, 0, False):
                        self.put(a, brazier, 'braziers')
                        self.put(b, brazier, 'braziers')
                        break

    def wall_decor(self):
        if self.kind != 'dungeon' or not self.kit.get('wall_h'):
            return
        spacing = max(2, int(round(RATE['wall_spacing'] / max(0.5, self.dm))))
        runs = {'h': [], 'v': []}
        for t, kind in self.wall_kind.items():
            if t not in self.tiles or self.occupied_wall(t):
                continue
            if kind == 'horizontal':
                room = (t[0], t[1] + 1, t[2])
                if room in self.walk and room in self.zone_of and room not in self.corridor:
                    runs['h'].append(t)
            elif kind == 'vertical':
                room = (t[0] + 1, t[1], t[2])
                if room in self.walk and room in self.zone_of and room not in self.corridor:
                    runs['v'].append(t)
        for d in ('h', 'v'):
            last = {}
            n = 0
            key = (lambda t: (t[2], t[1], t[0])) if d == 'h' else (lambda t: (t[2], t[0], t[1]))
            for t in sorted(runs[d], key=key):
                line = (t[2], t[1]) if d == 'h' else (t[2], t[0])
                pos = t[0] if d == 'h' else t[1]
                if line in last and pos - last[line] < spacing:
                    continue
                last[line] = pos
                n += 1
                lights = self.kit.get('light_wall_' + d) or []
                if lights and self.chance(min(0.9, 0.5 * self.lm)):
                    g = self.pick_group(lights)
                    cat = 'wall lights'
                else:
                    g = self.pick_group(self.kit['wall_' + d])
                    cat = 'wall decor'
                if g:
                    self.put(t, g, cat)

    def occupied_wall(self, t):
        # a wall tile carries its wall piece and borders; anything else (a hung item already) counts
        return any(i not in self.plain_ids and i not in self.wall_ids for i, _a in self.tiles[t]['items'])

    def light_props(self):
        rows = self.kit.get('light_floor') or []
        if not rows:
            return
        for z in self.zones:
            cells = [t for t in self.zone_cells(z) if self.dist[t] in (1, 2)]
            want = int(round(len(list(self.zone_cells(z))) / 100.0 * self.rate('light_floor_per100') * self.lm))
            self.rng.shuffle(cells)
            made = 0
            for t in cells:
                if made >= want:
                    break
                if any(max(abs(t[0] - p[0]), abs(t[1] - p[1])) < 5 and p[2] == t[2]
                       for p, _i, _g, c in self.placed if c in ('light props', 'braziers')):
                    continue
                if self.try_block(t, rows, 'light props', 1):
                    made += 1

    def rhythm(self, routes, step=6):
        """O1054: paired light pieces at a fixed step on both edges of every path (the owner's reference maps: an
        avenue reads as built when its braziers or pillars come in pairs, the same distance apart). routes: one ordered
        centre line per path, [(tile, (dx, dy))] with the heading of the line at that tile. A pair goes down only when
        both of its tiles are free edge tiles (next to a wall or a drop), so the way between stays open; one look per area"""
        rows = [r for r in (self.kit.get('light_floor') or []) if r[0] in self.groups and self.groups[r[0]]['block']]
        if not rows:
            return 0
        group = self.fixed.setdefault('rhythm', self.pick_group(rows))
        made = 0
        for line in routes:
            inside = [k for k, (t, _d) in enumerate(line) if t not in self.zone_of]
            if len(inside) < step + 2:
                continue
            for k in inside[step // 2::step]:
                t, (dx, dy) = line[k]
                pair = []
                for sx, sy in ((-dy, dx), (dy, -dx)):
                    edge, c = None, t
                    for _ in range(8):
                        c = (c[0] + sx, c[1] + sy, c[2])
                        if c not in self.walk:
                            break
                        edge = c
                    if edge and edge != t and self.dist.get(edge) == 1:
                        pair.append(edge)
                if len(pair) != 2 or any(not self.free(e) or e in self.protected or e in self.zone_of for e in pair):
                    continue
                if any(abs(e[0] - p[0]) <= 1 and abs(e[1] - p[1]) <= 1 and e[2] == p[2] for e in pair for p in self.protected):
                    continue
                if not all(_simple(self.walk, e) for e in pair):
                    continue
                for e in pair:
                    self.put(e, group, 'rhythm')
                made += 1
        return made

    def _can_set(self, t):
        """a set piece of the alcoves or the arena may take t: free, walkable, not on or next to a protected tile, and
        its neighbours stay joined"""
        if t not in self.walk or not self.free(t):
            return False
        if any((t[0] + dx, t[1] + dy, t[2]) in self.protected for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            return False
        return _simple(self.walk, t)

    def alcoves(self, step=5):
        """O1054: the same short set of pieces in every bay along the walls of a room (the owner's reference temples and
        tombs: a wall piece, a light, a wall piece, again and again). One set per area, drawn from the biome kit's wall
        pieces and its lights; along every straight run of edge tiles of a zone (a wall on one side), a bay every
        `step` tiles. A bay goes down whole or not at all"""
        side = [r for r in (self.kit.get('wall_side') or []) if r[0] in self.groups and self.groups[r[0]]['size'] < 2]
        lights = [r for r in (self.kit.get('light_floor') or []) if r[0] in self.groups and self.groups[r[0]]['size'] < 2]
        if not side:
            return 0
        if 'alcove' not in self.fixed:
            a = self.pick_group(side)
            rest = [r for r in side if r[0] != a] or side
            b = self.pick_group(rest)
            mid = self.pick_group(lights) if lights else a
            self.fixed['alcove'] = [a, mid, b]
        seq = self.fixed['alcove']
        made = 0
        for z in self.zones:
            x1, y1, x2, y2, zz = z['rect']
            runs = []
            for wx, wy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                lines = {}
                for y in range(y1, y2 + 1):
                    for x in range(x1, x2 + 1):
                        t = (x, y, zz)
                        if t in self.walk and (x + wx, y + wy, zz) not in self.walk and self.zone_of.get(t) is z:
                            key, pos = (y, wy) if wy else (x, wx)
                            lines.setdefault(key, []).append(x if wy else y)
                for key, ps in lines.items():
                    ps.sort()
                    run = [ps[0]]
                    for q in ps[1:] + [None]:
                        if q is not None and q == run[-1] + 1:
                            run.append(q)
                            continue
                        if len(run) >= len(seq) + 2:
                            runs.append([((v, key, zz) if wy else (key, v, zz)) for v in run])
                        if q is not None:
                            run = [q]
            for run in sorted(runs):
                for k in range(1, len(run) - len(seq), step):
                    bay = run[k:k + len(seq)]
                    if len(bay) < len(seq) or not all(self._can_set(t) for t in bay):
                        continue
                    placed = []
                    for t, g in zip(bay, seq):
                        if not self._can_set(t):
                            break
                        self.put(t, g, 'alcoves')
                        placed.append(t)
                    if len(placed) != len(seq):
                        for t in placed:
                            self.withdraw(t)
                        continue
                    made += 1
        return made

    def arena(self, ring=8):
        """O1054: a ring of lights round the boss, mirror-symmetric (the owner's reference arenas: braziers in a ring
        round the altar), round the most open tile of the boss room. The points come in orbits of the square's symmetry
        (the axes, the diagonals, the pairs between); an orbit goes down only whole, so the ring stays a mirror image.
        Radius: one tile inside the nearest wall on the four axes from that tile, at least 3. A dungeon boss room
        that halls() dresses (mirrored pillars and statues) is left to it"""
        if not self.boss:
            return 0
        rows = [r for r in (self.kit.get('light_floor') or []) if r[0] in self.groups and self.groups[r[0]]['block']
                and self.groups[r[0]]['size'] < 2]
        if not rows:
            return 0
        z = self.zone_of.get(self.boss)
        if z and z['shape'] == 'room' and self.kind == 'dungeon' and (self.kit or {}).get('hall'):
            return 0    # halls() dresses a dungeon boss room with mirrored pillars and statues already
        cells = [t for t in self.zone_cells(z)] if z else []
        if not cells:
            return 0
        # the ring stands round the most open tile of the boss room (the room's middle when it is open), not round the
        # boss: a throne boss stands by a wall
        bz = self.boss[2]

        def axes(t):
            out = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = 0
                while (t[0] + dx * (n + 1), t[1] + dy * (n + 1), t[2]) in self.walk and n < 12:
                    n += 1
                out.append(n)
            return out
        mx = sorted(t[0] for t in cells)[len(cells) // 2]
        my = sorted(t[1] for t in cells)[len(cells) // 2]
        mine = {pt for pt, _i, _g, _c in self.placed}

        def orbits_of(t):
            r = min(min(axes(t)), 7) - 1
            d = int(round(r * 0.7071))
            a, b = int(round(r * 0.866)), int(round(r * 0.5))
            out = []
            for ox, oy in {4: [(r, 0)], 8: [(r, 0), (d, d)], 12: [(r, 0), (a, b)], 16: [(r, 0), (d, d), (a, b)]}[ring]:
                pts = sorted({(sx * u, sy * v) for u, v in ((ox, oy), (oy, ox)) for sx in (1, -1) for sy in (1, -1)})
                out.append([(t[0] + u, t[1] + v, bz) for u, v in pts])
            return out

        def fits(tiles):
            # before the clear: walkable, not on or by a protected tile, not a piece of ours, the walk stays joined
            return all(q in self.walk and q not in mine and _simple(self.walk, q)
                       and not any((q[0] + dx, q[1] + dy, q[2]) in self.protected for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                       for q in tiles)
        open_ = [t for t in cells if min(axes(t)) >= 4]
        if not open_:
            return 0
        # the centre whose ring goes down most whole, then the most open, then the nearest the room's middle
        best = max(open_, key=lambda t: (sum(len(o) for o in orbits_of(t) if fits(o)), min(min(axes(t)), 7),
                                        -(abs(t[0] - mx) + abs(t[1] - my)), t))
        made = 0
        group = self.fixed.setdefault('arena', self.pick_group(rows))
        for tiles in orbits_of(best):
            if not fits(tiles):
                continue
            for t in tiles:
                self.clear(t)     # the generator's loose detail makes way for the ring, as for the hall pillars
            placed = []
            for t in tiles:
                if not self._can_set(t):
                    break
                self.put(t, group, 'arena')
                placed.append(t)
            if len(placed) != len(tiles):
                for t in placed:
                    self.withdraw(t)
                continue
            made += len(tiles)
        return made

    # ------------------------------------------------------------------------------------------------ set pieces (O1054)
    def _lay(self, pieces, cat, near_ok=False):
        """O1054: put a set piece, [(tile, group)], whole or not at all. Every tile free and off the paths; unless near_ok
        (guards at a door or a bridge end) also off the lanes and not next to a protected tile. With a blocking piece
        every tile the walk reached before is still reached after (self.reach, set by the compiler), else it all goes
        back. -> None when laid, else why not"""
        if any(g is None or g not in self.groups for _t, g in pieces):
            return 'no piece of that kind in the kit'
        if len({t for t, _g in pieces}) != len(pieces):
            return 'two pieces on one tile'
        block = [t for t, g in pieces if self.groups[g]['block']]
        mine = {pt for pt, _i, _g, _c in self.placed}
        for t, g in pieces:
            # the generator's loose walkable detail (grass, pebbles) makes way; a piece of a pass before does not
            if t not in self.walk or t in self.protected or t not in self.tiles or t in mine:
                return 'a tile is taken or off the floor'
            if not near_ok and (t in self.corridor or self.covers_protected(t, g)):
                return 'a tile is on a path or the piece would hide a special tile'
            if not near_ok and (t in self.keep_clear and t in block or any(
                    (t[0] + dx, t[1] + dy, t[2]) in self.protected for dx in (-1, 0, 1) for dy in (-1, 0, 1))):
                return 'too near a spawn, a door, a way or a special tile'
        before = self.reach() if block and self.reach else None
        loose = {t: list(self.tiles[t]['items']) for t, _g in pieces}
        look = {}
        for t, g in pieces:
            self.clear(t)
            if g not in look:
                look[g] = self.groups[g]['ids'][self.rng.randrange(len(self.groups[g]['ids']))]
            self.put(t, g, cat, look[g])
        if block and (before is not None and (before - set(block)) - self.reach() or
                      before is None and not all(_simple(self.walk, t) for t in block)):
            for t, _g in pieces:
                self.withdraw(t)
                self.tiles[t]['items'] = loose[t]
            return 'it would cut a way'
        return None

    def _centres(self, need, avoid, spread):
        """open tiles of the zones (no boss room, off the paths) where a square of radius `need` is all walkable, the
        zone with the fewest set pieces first, then the most open, then the nearest the zone's middle; none closer
        than `spread` to a set piece laid before"""
        out = []
        for z in self.zones:
            if z['role'] == 'boss':
                continue
            x1, y1, x2, y2, _zz = z['rect']
            mx, my = (x1 + x2) // 2, (y1 + y2) // 2
            for t in self.zone_cells(z):
                if self.dist.get(t, 0) > need and t not in self.corridor and self.zone_of.get(t) is z:
                    out.append((self.setcount.get(z['id'], 0), -self.dist[t], abs(t[0] - mx) + abs(t[1] - my), t, z))
        out.sort(key=lambda r: r[:4])
        return [(t, z) for _n, _d, _m, t, z in out
                if all(max(abs(t[0] - a[0]), abs(t[1] - a[1])) >= spread or t[2] != a[2] for a in avoid)]

    def _log(self, kind, z, t, n):
        self.setcount[z['id']] = self.setcount.get(z['id'], 0) + 1
        self.setlog['placed'].append(dict(kind=kind, zone=z['id'], at=list(t), pieces=n))
        self.set_at.append(t)

    def _lights(self):
        rows = [r for r in (self.kit.get('light_floor') or []) if r[0] in self.groups and self.groups[r[0]]['block']
                and self.groups[r[0]]['size'] < 2 and self.groups[r[0]]['light']]
        return self.pick_group(rows) if rows else 'coal_basin'

    def _shape(self, kind, c, flip=False):
        """[(tile, group)] of a set piece round centre c (gallery: flip turns it from west-east to north-south)"""
        f = self.fixed
        P = (lambda dx, dy: (c[0] + dy, c[1] + dx, c[2])) if flip else (lambda dx, dy: (c[0] + dx, c[1] + dy, c[2]))
        crack = 'cracks'
        if kind == 'shrine':     # a statue on a cracked patch, a light at each corner of the patch
            light = f.setdefault('shrine_light', self._lights())
            return [(P(0, 0), f.setdefault('shrine_statue', 'statues'))] + \
                [(P(dx, dy), crack) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy] + \
                [(P(dx, dy), light) for dx in (-2, 2) for dy in (-2, 2)]
        if kind == 'plaza':      # a focal statue ringed by four pillars on the axes, a diamond of cracked tiles
            return [(P(0, 0), 'guardians')] + \
                [(P(dx, dy), crack) for dx in range(-2, 3) for dy in range(-2, 3) if 0 < abs(dx) + abs(dy) <= 2] + \
                [(P(dx, dy), f.setdefault('plaza_pillar', self.pick_group([['stone_pillars', 1], ['marble_pillar', 1]])))
                 for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3))]
        if kind == 'gallery':    # two rows of statues, each with a cracked patch on the aisle, a lit altar at the head
            light = f.setdefault('gallery_light', self._lights())
            out = []
            for x in (-2, 0, 2):
                for s in (-1, 1):
                    out += [(P(x, 2 * s), 'statues'), (P(x, s), crack)]
            return out + [(P(4, 0), 'altars'), (P(4, -2), light), (P(4, 2), light)]
        raise ValueError(kind)

    def set_pieces(self, spec, bridges=(), doors=()):
        """O1054 small set pieces (docs/MAP_GUIDE.md "Lessons from the owner's reference pictures": shrine of four,
        guards at the crossing, statue gallery, plazas with a centre, treasure spots). spec: the plan's `set_pieces`.
        bridges: the bridge tiles of the water pass; doors: [(door tiles, outside tiles)] of the walled buildings.
        Placements and refusals go to self.setlog (the manifest)"""
        self.setlog = dict(placed=[], refused=[])
        if not self.kit:
            self.setlog['refused'].append(dict(kind='all', why='the biome has no decoration kit'))
            return self.setlog
        # the largest first: a gallery needs the most room
        for kind, key, need, spread, default in (('gallery', 'galleries', 2, 16, 0), ('plaza', 'plazas', 2, 16, 0),
                                                 ('shrine', 'shrines', 2, 14, 1)):
            want = spec.get(key, default)
            got = 0
            for c, z in self._centres(need, self.set_at, spread):
                if got >= want:
                    break
                if any(max(abs(c[0] - a[0]), abs(c[1] - a[1])) < spread and c[2] == a[2] for a in self.set_at):
                    continue
                for flip in ((False, True) if kind == 'gallery' else (False,)):
                    if kind == 'gallery' and not all(     # the aisle stays open from end to end
                            (c[0] + (0 if flip else dx), c[1] + (dx if flip else 0), c[2]) in self.walk for dx in range(-3, 4)):
                        continue
                    pieces = self._shape(kind, c, flip)
                    if self._lay(pieces, 'set pieces') is None:
                        if kind == 'gallery':     # the aisle stays a lane: no later blocking piece on it
                            self.keep_clear.update((c[0] + (0 if flip else dx), c[1] + (dx if flip else 0), c[2])
                                                   for dx in range(-3, 4))
                        self._log(kind, z, c, len(pieces))
                        got += 1
                        break
            if got < want:
                self.setlog['refused'].append(dict(kind=kind, wanted=want, laid=got,
                                                   why='no open spot left in the zones (off the paths, spawns and other set pieces)'))
        if spec.get('guards', True):
            self._guards(bridges, doors)
        self._treasure(spec.get('treasure', 2))
        return self.setlog

    def _guards(self, bridges, doors):
        """a pair of guardian statues at each end of a bridge and on both sides of a building's door (one look per area)"""
        g = self.fixed.setdefault('guard', self.pick_group([['guardians', 1], ['statues', 1]]))
        ends = []
        left = set(bridges)
        while left:
            part, todo = set(), [left.pop()]
            while todo:
                t = todo.pop()
                part.add(t)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (t[0] + dx, t[1] + dy, t[2])
                    if n in left:
                        left.discard(n)
                        todo.append(n)
            xs, ys, z = [t[0] for t in part], [t[1] for t in part], min(part)[2]
            xa, xb, ya, yb = min(xs), max(xs), min(ys), max(ys)
            # two tiles past the bridge's end (the tiles next to a crossing stay clear), beside its width
            for k in (-1, 1):       # each end: two tiles past it, else three
                if xb - xa >= yb - ya:
                    ends.append(('bridge', [[(x, ya - 1, z), (x, yb + 1, z)] for x in ((xa - 2, xa - 3) if k < 0 else (xb + 2, xb + 3))]))
                else:
                    ends.append(('bridge', [[(xa - 1, y, z), (xb + 1, y, z)] for y in ((ya - 2, ya - 3) if k < 0 else (yb + 2, yb + 3))]))
        for door, outside in doors:
            if not door or not outside:
                continue
            hx, hy = outside[0][0] - door[0][0], outside[0][1] - door[0][1]
            px, py = abs(hy), abs(hx)
            row = sorted(outside, key=lambda t: t[0] * px + t[1] * py)
            a, b = row[0], row[-1]
            ends.append(('door', [[(a[0] - px, a[1] - py, a[2]), (b[0] + px, b[1] + py, b[2])]]))
        for kind, pairs in sorted(ends, key=lambda e: (e[0], e[1])):
            for pair in pairs:
                why = self._lay([(t, g) for t in pair], 'guards', near_ok=True)
                if not why:
                    break
            if why:
                self.setlog['refused'].append(dict(kind='guards', at=[list(t) for t in pair], by=kind, why=why))
            else:
                self.setlog['placed'].append(dict(kind='guards', by=kind, at=[list(t) for t in pair], pieces=2))

    def _treasure(self, want):
        """crates and a barrel in a nook (a tile walled on five sides or more) off the paths, spawns and lanes, one a
        zone first; small rewards for looking around, nothing to pick up"""
        nooks = []
        for t in sorted(self.walk):
            z = self.zone_of.get(t)
            if not z or z['role'] == 'boss' or t in self.corridor:
                continue
            walls = sum(1 for dx, dy in C.D8 if (t[0] + dx, t[1] + dy, t[2]) not in self.walk)
            if walls >= 5:
                nooks.append((self.setcount.get(z['id'], 0), -walls, t, z))
        got, used = 0, []
        for _n, _w, t, z in sorted(nooks, key=lambda r: r[:3]):
            if got >= want:
                break
            if any(max(abs(t[0] - a[0]), abs(t[1] - a[1])) < 8 and t[2] == a[2] for a in used + self.set_at):
                continue
            if self._lay([(t, 'crates')], 'treasure'):
                continue
            n = 1
            for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                if self._lay([((t[0] + dx, t[1] + dy, t[2]), 'barrels')], 'treasure') is None:
                    n = 2
                    break
            used.append(t)
            self._log('treasure', z, t, n)
            got += 1
        if got < want:
            self.setlog['refused'].append(dict(kind='treasure', wanted=want, laid=got, why='no free nook left'))

    # ------------------------------------------------------------------------------------------------ towns (O1054)
    TOWN_GAPS = ('carpets: no carpet piece in the catalogues, the furnished rooms keep their prefab floors',
                 'tilled fields and fences: no tilled soil or fence piece, a hedge of bushes rings each garden',
                 'cut logs and woodpiles: no log piece, crates and barrels stand in the yards',
                 'well and fountain: no well or fountain piece, a stone circle with barrels is the well, a statue the square',
                 'trail grounds: no ground changes after the border pass, loose stones or cracks mark the trails')

    def town(self, spec, buildings=(), shore=()):
        """O1054 towns (docs/MAP_GUIDE.md "A village round a square", "Desert town of ruined walls"): a square with a
        focal statue, trails from every door to the square or a path, crossing braziers (ruins), a landmark, a well,
        hedged gardens, yards of crates and barrels against the houses, flowers on the shores of a lake. spec: the plan's
        `town`; buildings: the building records; shore: walkable tiles beside deep water. -> self.townlog (the manifest)"""
        style = spec.get('style', 'village')
        log = self.townlog = dict(style=style, zones=[], placed=[], refused=[], gaps=list(self.TOWN_GAPS))
        if not self.kit:
            log['refused'].append(dict(kind='all', why='the biome has no decoration kit'))
            return log
        recs = [r for r in buildings if r.get('door') and r.get('outside')]
        zids = spec.get('zones') or sorted({r['zone'] for r in buildings})
        zs = [z for z in self.zones if z['id'] in zids]
        log['zones'] = [z['id'] for z in zs]
        for zid in sorted(set(zids) - {z['id'] for z in zs}):
            log['refused'].append(dict(kind='zone', zone=zid, why='no such zone'))
        if not zs:
            log['refused'].append(dict(kind='all', why='no town zone: name zones or place buildings'))
            return log
        mid = lambda z: ((z['rect'][0] + z['rect'][2]) // 2, (z['rect'][1] + z['rect'][3]) // 2)

        def place(kind, z, t, pieces, near_ok=False):
            why = self._lay(pieces, 'town', near_ok)
            if why is None:
                self.setcount[z['id']] = self.setcount.get(z['id'], 0) + 1
                self.set_at.append(t)
                log['placed'].append(dict(kind=kind, zone=z['id'], at=list(t), pieces=len(pieces)))
            return why

        def spots(need, spread, key):
            return sorted(((t, z) for t, z in self._centres(need, self.set_at, spread) if z in zs), key=key)

        def refuse(kind, why, **kw):
            log['refused'].append(dict(kind=kind, why=why, **kw))

        # the square: the plaza shape near the middle of each town zone
        squares = []
        if spec.get('square', True):
            for z in zs:
                m = mid(z)
                for c, cz in spots(2, 10, lambda r: (abs(r[0][0] - m[0]) + abs(r[0][1] - m[1]), r[0])):
                    if cz is z and place('square', z, c, self._shape('plaza', c)) is None:
                        squares.append(c)
                        break
                else:
                    refuse('square', 'no open spot of 5 x 5 tiles near the middle', zone=z['id'])
        target = set(self.corridor) | {t for t, _i, _g, c in self.placed if c == 'town'}
        # trails: the shortest walk from each door to the square, a path or an earlier trail, at most 40 tiles
        inside = {t for r in buildings for t in r.get('interior', ())} | {t for r in buildings for t in r.get('door', ())}
        trail_g = 'cracks' if style == 'ruins' else 'pebbles'
        ends = []
        for r in sorted(recs, key=lambda r: r['id']):
            if r['zone'] not in zids:
                continue
            start = [t for t in r['outside'] if t in self.walk]
            prev, todo, hit = {t: None for t in start}, list(start), None
            for t in todo:
                if t in target:
                    hit = t
                    break
                n_ = 0
                p = t
                while prev[p] is not None:
                    p, n_ = prev[p], n_ + 1
                if n_ >= 40:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (t[0] + dx, t[1] + dy, t[2])
                    if n in self.walk and n not in prev and n not in inside:
                        prev[n] = t
                        todo.append(n)
            if hit is None:
                refuse('trail', 'no square, path or trail within 40 tiles of the door', building=r['id'])
                continue
            way, p = [], prev[hit]
            while p is not None and prev[p] is not None:
                way.append(p)
                p = prev[p]
            laid = sum(1 for t in way if t not in self.protected and self._lay([(t, trail_g)], 'town', near_ok=True) is None)
            self.keep_clear.update(way)
            target.update(way)
            ends.append(hit)
            log['placed'].append(dict(kind='trail', building=r['id'], at=list(r['outside'][0]), pieces=laid))
        # crossing braziers (ruins): a light beside the tile where a trail meets the square or a path
        if spec.get('braziers', style == 'ruins'):
            light = self._lights()
            for e in ends:
                for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
                    t = (e[0] + dx, e[1] + dy, e[2])
                    if t in self.corridor or t in self.keep_clear or not self.zone_of.get(t) in zs:
                        continue
                    if self._lay([(t, light)], 'town', near_ok=True) is None:
                        log['placed'].append(dict(kind='brazier', zone=self.zone_of[t]['id'], at=list(t), pieces=1))
                        break
        # the landmark: a shrine at the far end of the town from its square
        if spec.get('landmark', True):
            far = squares[0] if squares else mid(zs[0])
            for c, z in spots(2, 10, lambda r: (-abs(r[0][0] - far[0]) - abs(r[0][1] - far[1]), r[0])):
                if place('landmark', z, c, self._shape('shrine', c)) is None:
                    break
            else:
                refuse('landmark', 'no open spot of 5 x 5 tiles left')
        # the well: a stone circle with a barrel each side, near a square
        if spec.get('well', True):
            near = squares[0] if squares else mid(zs[0])
            for c, z in spots(1, 6, lambda r: (abs(max(abs(r[0][0] - near[0]), abs(r[0][1] - near[1])) - 6), r[0])):
                if place('well', z, c, [(c, 'stone_circle'), ((c[0] - 1, c[1], c[2]), 'barrels'),
                                        ((c[0] + 1, c[1], c[2]), 'barrels')]) is None:
                    break
            else:
                refuse('well', 'no open spot of 3 x 3 tiles left')
        # gardens: a hedge of bushes 5 x 4 with a gate in the south side, plants and flowers in two rows inside
        want, got = spec.get('gardens', 1), 0
        for c, z in spots(2, 8, lambda r: (self.setcount.get(r[1]['id'], 0), -self.dist[r[0]], r[0])):
            if got >= want:
                break
            if any(max(abs(c[0] - a[0]), abs(c[1] - a[1])) < 8 and c[2] == a[2] for a in self.set_at):
                continue
            pieces = [((c[0] + dx, c[1] + dy, c[2]), 'bushes' if abs(dx) == 2 or dy in (-2, 1) else
                       'plants' if dy == -1 else 'flowers')
                      for dy in (-2, -1, 0, 1) for dx in range(-2, 3) if (dx, dy) != (0, 1)]
            if place('garden', z, c, pieces) is None:
                self.keep_clear.update((c[0] + dx, c[1] + dy, c[2]) for dx in (-1, 0, 1) for dy in (-1, 0, 2))
                got += 1
        if got < want:
            refuse('garden', 'no open spot of 5 x 4 tiles left', wanted=want, laid=got)
        # yards: a crate and a barrel against a wall of each house, three tiles or more from its door
        if spec.get('yards', True):
            outs = [t for r in buildings for t in r.get('outside', ())]
            for r in sorted(recs, key=lambda r: r['id']):
                if r['zone'] not in zids:
                    continue
                x1, y1, x2, y2, z = r['rect']
                ring = [(x, y, z) for x in range(x1, x2 + 1) for y in (y1 - 1, y2 + 1)] + \
                       [(x, y, z) for y in range(y1, y2 + 1) for x in (x1 - 1, x2 + 1)]
                done = None
                for t in sorted(ring):
                    if t in self.corridor or t in target or any(max(abs(t[0] - o[0]), abs(t[1] - o[1])) < 3 and t[2] == o[2] for o in outs):
                        continue
                    for n in ((t[0] + 1, t[1], z), (t[0], t[1] + 1, z)):
                        if n in ring and n not in self.corridor and n not in target and self._lay(
                                [(t, 'crates'), (n, 'barrels')], 'town', near_ok=True) is None:
                            done = t
                            break
                    if done:
                        break
                if done:
                    log['placed'].append(dict(kind='yard', building=r['id'], at=list(done), pieces=2))
                else:
                    refuse('yard', 'no free tile along the walls', building=r['id'])
        # the pond: flowers (dry grass in ruins) on the shore of a lake in the town
        if spec.get('pond', True):
            flower = 'dry_grass' if style == 'ruins' else 'flowers'
            n, used = 0, []
            for t in sorted(shore):
                if n >= 8 or self.zone_of.get(t) not in zs or t in self.corridor or t in self.keep_clear:
                    continue
                if any(max(abs(t[0] - a[0]), abs(t[1] - a[1])) < 2 for a in used):
                    continue
                if self._lay([(t, flower)], 'town') is None:
                    used.append(t)
                    n += 1
            if n:
                log['placed'].append(dict(kind='pond', at=list(used[0]), pieces=n))
            else:
                refuse('pond', 'no lake shore in the town zones')
        return log

    def zone_cells(self, z):
        x1, y1, x2, y2, zz = z['rect']
        return [(x, y, zz) for y in range(y1, y2 + 1) for x in range(x1, x2 + 1) if (x, y, zz) in self.walk] + \
            [t for t in self.tops.get(z['id'], ()) if t in self.walk]

    def corners(self):
        rows = self.kit.get('corner') or []
        if not rows:
            return
        for t in sorted(self.walk):
            if t not in self.zone_of or t in self.corridor:
                continue
            n = (t[0], t[1] - 1, t[2]) not in self.walk
            s = (t[0], t[1] + 1, t[2]) not in self.walk
            w = (t[0] - 1, t[1], t[2]) not in self.walk
            e = (t[0] + 1, t[1], t[2]) not in self.walk
            corner = 'nw' if n and w else 'ne' if n and e else 'sw' if s and w else 'se' if s and e else None
            if not corner or not self.chance(self.rate('corner') * self.dm):
                continue
            use = [r for r in rows if r[0] != 'cobweb_corner' or corner == 'nw']
            g = self.pick_group(use)
            if not g:
                continue
            if self.groups[g]['block']:
                if self.can_block(t, 1):
                    self.put(t, g, 'corners')
            elif self.free(t) and not self.covers_protected(t, g):
                self.put(t, g, 'corners')

    def wall_side(self):
        rows = self.kit.get('wall_side') or []
        for t in sorted(self.walk):
            if self.dist.get(t) != 1 or t not in self.zone_of or t in self.corridor:
                continue
            if self.chance(self.rate('wall_side') * self.dm):
                self.try_block(t, rows, 'wall props', 1)

    def clusters(self):
        anchors = self.kit.get('centre') or []
        around = self.kit.get('around') or []
        for z in self.zones:
            cells = self.zone_cells(z)
            if z['role'] in ('boss',) and self.kind == 'dungeon':
                continue
            want = int(round(len(cells) / 100.0 * self.rate('clusters_per100') * self.dm))
            cand = [t for t in cells if self.dist.get(t) in (2, 3)]
            self.rng.shuffle(cand)
            made = 0
            for t in cand:
                if made >= want:
                    break
                if any(max(abs(t[0] - p[0]), abs(t[1] - p[1])) < 5 and p[2] == t[2] for p, _i, _g, c in self.placed
                       if c == 'clusters'):
                    continue
                if not self.try_block(t, anchors, 'clusters', 1):
                    continue
                if self.style_sizes:
                    import area_plan_style as ST
                    k = ST.pick_weighted(self.rng, self.style_sizes)
                else:
                    k = self.rng.randint(2, 5)
                ring = [(t[0] + dx, t[1] + dy, t[2]) for dx in range(-2, 3) for dy in range(-2, 3) if dx or dy]
                self.rng.shuffle(ring)
                got = 0
                for n in ring:
                    if k <= 0:
                        break
                    if self.try_flat(n, around, 'cluster detail'):
                        k -= 1
                        got += 1
                if got < LONE_MIN_DETAILS and self.kit_name in LONE_KITS:
                    # a centre piece with no detail round it stands alone in the room (owner 2026-11-14, Hollow
                    # Crypt): take it back, the tile stays free for the floor detail pass
                    self.withdraw(t)
                    continue
                made += 1

    def path_edges(self):
        rows = self.kit.get('path_edge') or []
        for t in sorted(self.corridor):
            if t in self.walk and self.dist.get(t) == 1 and self.chance(self.rate('path_edge') * self.dm):
                self.try_flat(t, rows, 'path edging')

    def floor_detail(self):
        rows = self.kit.get('floor') or []
        small = self.kit.get('light_small') or []
        for t in sorted(self.walk):
            d = self.dist.get(t, 6)
            p = self.rate('floor_wall') if d == 1 else self.rate('floor_near') if d == 2 else self.rate('floor_mid')
            if small and d <= 2 and self.chance(RATE['light_small'] * self.lm):
                self.try_flat(t, small, 'small lights')
            elif self.chance(p * self.dm):
                self.try_flat(t, rows, 'floor detail')

    def run(self, wall_ids):
        self.wall_ids = wall_ids
        if not self.kit:
            return self
        self.halls()
        self.wall_decor()
        self.light_props()
        self.corners()
        self.wall_side()
        self.clusters()
        self.path_edges()
        self.floor_detail()
        return self


def _simple(walk, t):
    """removing tile t keeps its walkable neighbours joined (one group around it)"""
    ring = [(t[0] + dx, t[1] + dy, t[2]) in walk for dx, dy in C.D8]
    groups, seen = 0, set()
    for k in range(8):
        if ring[k] and k not in seen:
            groups += 1
            stack = [k]
            seen.add(k)
            while stack:
                a = stack.pop()
                for b in range(8):
                    if ring[b] and b not in seen and abs(C.D8[a][0] - C.D8[b][0]) <= 1 and abs(C.D8[a][1] - C.D8[b][1]) <= 1:
                        seen.add(b)
                        stack.append(b)
    return groups <= 1


def lanes(walk, start, targets, links=(), teleports=()):
    """the tiles of one shortest walk from start to each target (over links and teleports): kept free of blocking
    decoration so every place the area needs stays reachable on the same route"""
    dist = C.tile_reach(walk, start, links, teleports)
    back = {}
    for hole, landing, up in links:
        back.setdefault(landing, []).append(hole)
        if up:
            back.setdefault(up, []).append(landing)
    for a, b in teleports:
        back.setdefault(b, []).append(a)
    out = set()
    for t in targets:
        if t not in dist:
            continue
        cur = t
        while cur != start and cur not in out:
            out.add(cur)
            d = dist[cur]
            prev = None
            for dx, dy in C.D8:
                n = (cur[0] + dx, cur[1] + dy, cur[2])
                if dist.get(n) == d - 1:
                    prev = n
                    break
            if prev is None:
                for n in back.get(cur, []):
                    if dist.get(n) == d - 1:
                        prev = n
                        break
            if prev is None:
                break
            cur = prev
        out.add(start)
    return out


def check_kits(items_otb, items_xml, dat, log=print):
    """every kit id against the live items and the pair: known, a sprite, blocking as the kit says, light where the
    group says, not pickupable; the stair brush floor changes, the roof is a ground"""
    import re, sys
    sys.path.insert(0, os.path.join(C.ROOT, 'tools', 'map'))
    from itemdb import ItemDB
    db = ItemDB(items_otb, items_xml, dat)
    xml = open(items_xml, encoding='latin-1').read()

    def floorchange(i):
        m = re.search(r'<item id="%d"[^>]*>(.*?)</item>' % i, xml, re.S)
        if m:
            return re.search(r'key="floorchange" value="(\w+)"', m.group(1))
        for m in re.finditer(r'<item fromid="(\d+)" toid="(\d+)"[^>]*>(.*?)</item>', xml, re.S):
            if int(m.group(1)) <= i <= int(m.group(2)):
                return re.search(r'key="floorchange" value="(\w+)"', m.group(3))
        return None
    bad = 0
    things = db.dat.items
    k = kits()
    for name, g in sorted(k['groups'].items()):
        for i in g['ids']:
            why = []
            c = int(db.cid[i]) if db.known[i] else 0
            if not c or c - 100 >= len(things):
                why.append('no client sprite')
            else:
                f = things[c - 100].flags
                block = bool(int(db.flags[i]) & 1 or 'notwalkable' in f)
                if block != g['block']:
                    why.append('blocks' if block else 'does not block')
                if g['light'] and not f.get('light', (0, 0))[0] and not any(
                        things[int(db.cid[j]) - 100].flags.get('light', (0, 0))[0] for j in g['ids'] if j != i):
                    why.append('gives no light')
                if 'pickupable' in f:
                    why.append('pickupable')
            if why:
                bad += 1
                log('%6d %-22s BAD: %s' % (i, name, '; '.join(why)))
    b = k['brushes']
    fc = floorchange(b['stairs_down_ground'])
    if not fc or fc.group(1) != 'down':
        bad += 1
        log('%6d stairs ground BAD: no floorchange down' % b['stairs_down_ground'])
    for h, (key, _step) in sorted(C.STAIR_HEADINGS.items()):    # O745: one stone stairs per heading of the brush
        fc = floorchange(b[key])
        if not fc or fc.group(1) != C.CLIMB[h]:
            bad += 1
            log('%6d stone stairs BAD: no floorchange %s' % (b[key], C.CLIMB[h]))
    for i in k['roof']['ground']:
        if not (db.group[i] == 1 or 'ground' in things[int(db.cid[i]) - 100].flags):
            bad += 1
            log('%6d roof BAD: not a ground' % i)
    n = sum(len(g['ids']) for g in k['groups'].values())
    log('%d kit ids in %d groups, %d problem(s)' % (n, len(k['groups']), bad))
    return bad == 0
