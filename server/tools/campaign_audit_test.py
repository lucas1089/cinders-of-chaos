#!/usr/bin/env python3
"""Tests of the campaign phase 2 polish and audit (O968): tools/campaign_audit.py and the polish of
tools/world_campaign.py on a small campaign world, built in memory (about 10 s; needs luajit and numpy).
The full example is audited by `campaign_audit.py areaplan/world/examples/campaign_world.json --check` (CI line).
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ci'))

import numpy as np  # noqa: E402

import campaign_audit as CA  # noqa: E402
import world_campaign as WC  # noqa: E402
import world_gen as WG  # noqa: E402

fails = []


def ok(cond, label):
    if not cond:
        fails.append(label)
        print('FAIL ' + label)


SMALL = {'schema': 'chaos-world/1', 'id': 'small_campaign', 'name': 'Small Campaign', 'seed': 11, 'origin': [40000, 40000], 'sea': 30, 'client_pair': 105, 'campaign': {'gap': 20, 'row_width': 260, 'continents': [{'id': 'terra', 'name': 'Terra', 'theme': 'earth', 'coast': 12, 'acts': [{'id': 'prologo', 'name': 'Prólogo', 'city': {'id': 'brenmoor', 'name': 'Acampamento de Brenmoor', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['forest']}, 'zones': [{'id': 'brenmoor_em_chamas', 'name': 'Brenmoor em chamas', 'level': [1, 5], 'biome': ['forest'], 'size': [148, 120], 'minutes': 20}, {'id': 'poco_de_brenmoor', 'name': 'Poço de Brenmoor', 'level': [10, 15], 'biome': ['cave'], 'size': [90, 70], 'floors': 2, 'boss': 'The Well Ghoul', 'minutes': 25}]}, {'id': 'ato1', 'name': 'Ato I', 'city': {'id': 'ostenvale', 'name': 'Ostenvale', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['forest'], 'wandering_paths': True}, 'zones': [{'id': 'campos_de_varn', 'name': 'Campos de Varn', 'level': [15, 35], 'biome': ['swamp_bog', 'marsh'], 'size': [148, 120], 'boss': 'O Sem Nome', 'minutes': 30}]}]}, {'id': 'inferno', 'name': 'Inferno', 'theme': 'hell', 'coast': 12, 'acts': [{'id': 'ato5', 'name': 'Ato V', 'city': {'id': 'bastiao', 'name': 'Bastião dos Irredentos', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['hell_pit', 'waste']}, 'zones': [{'id': 'a_ferida', 'name': 'A Ferida', 'level': [300, 320], 'biome': ['hell_pit', 'waste'], 'size': [80, 64], 'minutes': 30}, {'id': 'trono_sem_rosto', 'name': 'Trono sem Rosto', 'level': [395, 400], 'biome': ['lava_field_cave', 'lava'], 'size': [80, 64], 'boss': 'Caelith', 'minutes': 40}]}]}]}}

# ---------------------------------------------------------------------------------------- pieces
occ = np.zeros((9, 9), dtype=bool)
occ[4, 4] = True
import world_continent as WCN  # noqa: E402
d = WCN.dilate(occ, 3)
ok(d[4, 4] and d[4, 7] and d[1, 1] and not d[0, 0] and not d[4, 8], 'chessboard dilation by 3')
line = {(x, 0, 7) for x in range(5)}
ok(WC._one_region(line, ()), 'a row is one region')
ok(not WC._one_region(line, {(2, 0, 7)}), 'a piece in the middle cuts it')
res = dict(walk={(x, y, 7) for x in range(10) for y in range(10)}, tiles={}, spawns=[
    dict(x=2, y=2, z=7, count=3, monster='Rat')], boss=None)
for k in res['walk']:
    res['tiles'][k] = dict(ground=1, items=[], flags=0)
ok(len(WC.spawn_entries(res)) == 3, 'a spawn of 3 stands on 3 tiles')
ok(abs(WC.hunt_density(res) - 3.0) < 1e-9, '3 monsters on 100 tiles: 3.0')
# O1187: no pack on the landing of a stair
floor = {(x, y, 7) for x in range(40) for y in range(40)}
hall = dict(walk=set(floor), tiles={k: dict(ground=1, items=[], flags=0) for k in floor}, arrival=(1, 1, 7), npcs=[], boss=None,
            zrect=dict(boss=(30, 0, 39, 9, 7)), links=[dict(edges=[((20, 19, 7), (20, 20, 7))])], spawns=[
                dict(x=20 + dx, y=20 + dy, z=7, count=2, monster='Rat', spawntime=90) for dx, dy in ((0, 0), (7, 0), (-8, 0), (3, 5))] + [
                dict(x=36, y=36, z=7, count=2, monster='Rat', spawntime=90)])
ok(WC.landings_of(hall) == [(20, 20, 7)] and len(WC.landing_crowd(hall)) == 6, 'the monsters on the screen of a landing: %s' % WC.landing_crowd(hall))
ok(WC.clear_landings(hall) == 4 and not WC.landing_crowd(hall), 'every pack with a monster in range leaves the landing')
at = [(q['x'], q['y']) for q in hall['spawns']]
ok(len(hall['spawns']) == 5 and len(set(at)) == 5 and at[4] == (36, 36), 'no pack is lost, stacked or moved without need: %s' % at)
ok(not any(x >= 30 and y <= 9 for x, y in at), 'no pack moves into the boss room')
ok(WC.clear_landings(hall) == 0, 'a clear landing stays as it is')
tight = dict(hall, walk={t for t in floor if 14 <= t[0] <= 26 and 14 <= t[1] <= 26}, spawns=[dict(x=20, y=22, z=7, count=1, monster='Rat', spawntime=90)])
ok(WC.clear_landings(tight) == 0 and len(tight['spawns']) == 1 and WC.landing_crowd(tight), 'no room: the pack stays and the audit names it')
plan = dict(spawns=[dict(zone='f1_n', count=3, pack=1), dict(zone='boss', count=2)])
p2 = WC.denser(plan, 1.5)
ok(p2['spawns'][0]['count'] == 5 and p2['spawns'][0]['pack'] == 2 and p2['spawns'][1]['count'] == 2,
   'denser grows the packs, not the boss room')
ok(plan['spawns'][0]['count'] == 3, 'denser copies the plan')
p3 = WC.denser(dict(spawns=[dict(zone='f1_n', count=50, pack=1)]), 3)
ok([r['count'] for r in p3['spawns']] == [60, 60, 30], 'a row past the plan limit goes on in another row (O1110)')
import random  # noqa: E402
names = WG.pick_monsters([140, 180], [], random.Random(1), k=3, in_band=True)
import area_plan_core as C  # noqa: E402
mons = C.monsters()
inside = [n for n in names if 140 * 0.8 <= mons[n.lower()]['level'] <= 180 * 1.2]
ok(len(inside) == 3, 'in_band: the monsters inside the band first (%s)' % names)
cap = WG.pick_monsters([35, 55], [], random.Random(1), k=2, ceiling=40)
ok(all(mons[n.lower()]['level'] <= 40 for n in cap), 'ceiling: no monster above it while k remain (%s)' % cap)
ok(WC.zone_decoration('lava_field') == 'dense' and WC.zone_decoration('forest') == 'normal', 'dense biomes')

# the paving of a city (O1101) on a small field: two buildings, a tree in the way, a rock, a chest nobody may pave over
STREET, LAMPS = WC.street_grounds('earth', 105)
ok(STREET and LAMPS and WC.street_grounds('hell', 105)[0] and WC.street_grounds('hell', 105)[0] != STREET, 'a street ground and a lamp by theme')
GRASS, ROCK = 4526, 919
tree = min(WC.theme_decor(105))
field = {(x, y, 7): dict(ground=GRASS, items=[], flags=1) for x in range(40) for y in range(30)}
foot = {(x, y, 7) for x in range(3, 9) for y in range(3, 9)} | {(x, y, 7) for x in range(30, 36) for y in range(20, 26)}
rock = {(x, 14, 7) for x in range(4)}
for k in foot:
    field[k] = dict(ground=1, items=[(1111, {})], flags=1)
for k in rock:
    field[k] = dict(ground=ROCK, items=[], flags=0)
field[(20, 5, 7)]['items'] = [(tree, {})]
field[(20, 15, 7)]['items'] = [(tree, {})]
field[(6, 12, 7)]['items'] = [(1740, {'uid': 9})]
pave = dict(tiles=field, walk=set(field) - foot - rock - {(20, 5, 7), (20, 15, 7), (6, 12, 7)}, pz=set(),
            zrect={'plaza': (10, 8, 28, 22, 7)}, buildings=[
                dict(id='temple', kind='temple', foot=sorted(foot)[:36], outside=[(6, 9, 7)]),
                dict(id='shop', kind='shop', foot=sorted(foot)[36:], outside=[(29, 23, 7)])])
import copy  # noqa: E402
before, twin = copy.deepcopy(pave), copy.deepcopy(pave)
got = WC.pave_city(pave, 'earth', 105)
lamp_at = {k for k, _i in got['lamps']}
ok(got['square'] and len(lamp_at) == 4, 'a square with a lamp at each corner')
ok(all(field[k]['ground'] in STREET and not field[k]['items'] for k in got['tiles']), 'a street tile holds the street ground and nothing else')
ok(WC._one_region(set(got['tiles']), ()) and {(6, 9, 7), (29, 23, 7)} <= got['tiles'], 'every door is on one net of streets')
held = foot | rock | {(6, 12, 7)}
ok(all(field[k] == before['tiles'][k] for k in held) and not held & got['tiles'], 'no building, rock or item with an attribute is paved')
ok(pave['walk'] >= before['walk'] - lamp_at and not pave['walk'] & lamp_at, 'only the lamps stand in the way')
ok((20, 15, 7) in got['tiles'] and field[(20, 5, 7)]['items'], 'the tree on the square goes, one off the streets stays')
ok(WC.pave_city(twin, 'earth', 105) == got and twin == pave, 'the same streets twice')
near = copy.deepcopy(before)
c0 = (got['square'][0], got['square'][1], 7)
near['buildings'][1]['outside'].append(c0)
got2 = WC.pave_city(near, 'earth', 105)
ok(got2['square'] == got['square'] and len(got2['lamps']) == 3 and c0 in got2['tiles'] and c0 in near['walk'], 'no lamp on the step before a door')
# a ground border piece is no decoration: the land's dressing laid them loose on bare dirt
BP = WCN.border_pieces_all(105)
ok(len(BP) > 100 and not BP & {i for i in STREET}, 'the border pieces of every ground')

# the surface pass knows every snow ground of areaplan_build.lua addStock and the nature grounds of pair 103, each with its edge
src = open(os.path.join(ROOT, 'server', 'tools', 'areaplan_build.lua'), encoding='utf-8').read()
snow = {int(v) for m in re.findall(r'ipairs\(\{(658[01],[^}]*)\}', src) for v in re.findall(r'\d+', m)} | {670}
surf = WG.Surface({}, set(), [], 105, stock=True)
surf.both = True
ok(len(snow) > 20 and set(WG.SNOW_GROUNDS) == snow and {surf.fam.get(i) for i in snow} == {'st_snow'}, 'every snow variant is snow')
ok(all(surf.bordered('cave', f) for f in ('st_snow', 'nat_bog', 'nat_crust', 'nat_blackwater')), 'snow, bog, crust and black water have an edge to the land')
ok(surf.rules['cave']['nat_blackwater'] == 'cave_edge' and surf.rules['cave']['nat_lava'] == 'cave_over_lava',
   'the glowing edge is on the lava only, the black water takes plain stones')
ok('nat_bog' not in WG.Surface({}, set(), [], 98, stock=True).z, 'no nature ground below pair 103')

# monster summons discovery & expansion for onehit audit
smap_default = CA.monster_summons()
ok('Mechanical Fighter' in (smap_default.get('furious troll') or ()), 'stock summon: Furious Troll -> Mechanical Fighter')
ok('Pirate Skeleton' in (smap_default.get('captain bloodbeard') or ()), 'chaos XML summon: Captain Bloodbeard -> Pirate Skeleton')
ok(CA.expand_summons(['A', 'B'], {'a': ('B', 'C'), 'c': ('A', 'D')}) == ['A', 'B', 'C', 'D'],
   'expand_summons: transitive expansion with cycle guard and deduplication')
tmp_mon = tempfile.mkdtemp(prefix='campaign_summons_')
try:
    open(os.path.join(tmp_mon, 'xml_caller.xml'), 'w', encoding='utf-8').write(
        '<monster name="Test Caller"><summons maxSummons="2"><summon interval="2000" name="Summon One"/></summons></monster>')
    open(os.path.join(tmp_mon, 'lua_caller.lua'), 'w', encoding='utf-8').write(
        'local m = Game.createMonsterType("Lua Caller")\nmonster.summons = {{name = "Summon Two", chance = 10}}\n')
    smap_tmp = CA.monster_summons([tmp_mon])
    ok(smap_tmp.get('test caller') == ('Summon One',) and smap_tmp.get('lua caller') == ('Summon Two',),
       'monster_summons parses XML and Lua summon definitions')
finally:
    shutil.rmtree(tmp_mon, ignore_errors=True)

# ---------------------------------------------------------------------------------------- the small world
world = WG.build_world(SMALL, log=lambda *_a: None)
ok(not [m for lv, m in world['qa'] if lv == 'ERROR'], 'the small world builds without a QA error')
rows, bad = CA.audit(world, log=lambda *_a: None)
ok(len(rows) == 5, 'one row a zone')
want = {('campos_de_varn', 'boss'), ('a_ferida', 'hunt'), ('trono_sem_rosto', 'hunt')}
got = {(f.split(': ')[0], f.split(': ')[1]) for f in bad}
ok(got == want, 'only the expected failures of the small test world (a placeholder boss, two tiny zones): %s' % sorted(got))
ok(all(f.split(': hunt: ')[1].split(' ')[0] == 'small' for f in bad if ': hunt: ' in f), 'the tiny zones fail on size only')
cam = world['campaign']
zr = {z['id']: z for z in cam['zones']}
# O987: the city objects; a missing mailbox fails the audit
mb = [o for o in cam['objects'] if o['kind'] == 'mailbox'][0]
kept = list(world['tiles'][tuple(mb['at'])]['items'])
world['tiles'][tuple(mb['at'])]['items'] = [(i, a) for i, a in kept if i != mb['item']]
_rows, bad2 = CA.audit(world, log=lambda *_a: None)
ok([f for f in bad2 if f.startswith('objects: ') and mb['city'] in f and 'mailbox' in f],
   'a city without its mailbox fails on objects: %s' % [f for f in bad2 if f.startswith('objects')][:2])
world['tiles'][tuple(mb['at'])]['items'] = kept
# O1187: a pack on a landing of a zone fails the audit
low = next(a for a in world['areas'] if a['id'] in zr and a['res']['links'])
lx, ly, lz = WC.landings_of(low['res'])[0]
had = low['res']['spawns']
low['res']['spawns'] = had + [dict(had[0], x=lx, y=ly, z=lz, count=1)]
_rows, bad3 = CA.audit(world, log=lambda *_a: None)
ok([f for f in bad3 if f.startswith(low['id'] + ': landing: 1 monster(s)')], 'a monster on a landing fails: %s' % [f for f in bad3 if 'landing' in f])
low['res']['spawns'] = had
# onehit audit includes summons of zone monsters (e.g. Furious Troll -> Mechanical Fighter)
z_varn = zr['campos_de_varn']
orig_oh = CA.OneHit


class _SummonOneHit(orig_oh):
    def rows(self, pairs):
        res = super().rows(pairs)
        for nm, lv in pairs:
            if nm == 'Lethal Summon':
                res[(nm, lv)] = dict(name=nm, level=lv, share=0.95, frail='mystic', limit=0.70)
        return res


CA.OneHit = _SummonOneHit
try:
    host = z_varn['monsters'][0]
    _rows_s, bad_s = CA.audit(world, log=lambda *_a: None, summons={host: ('Lethal Summon',)})
    ok([f for f in bad_s if f.startswith('campos_de_varn: onehit: Lethal Summon ')],
       'zone monster summon exceeding onehit limit fails audit: %s' % [f for f in bad_s if 'onehit' in f])
    row_s = next(r for r in _rows_s if r['zone'] == 'campos_de_varn')
    ok(row_s['onehit'] == 0.95, 'zone row records worst onehit including summons: %s' % row_s['onehit'])
finally:
    CA.OneHit = orig_oh
# O1207: the stairs of a hunt for the quest guide are floor changes of the world, and the last ones lead to the boss's floor
_edges = WG.map_edges(world['tiles'], world['walk'], world['ids'])
for z_ in cam['zones']:
    st = z_['stairs']
    ok(len(st) == z_['floors'] - 1, '%s: %d stairs for %d floors' % (z_['id'], len(st), z_['floors']))
    for s_ in st:
        ok(any(e[0] == tuple(s_['down']) and e[1][2] == s_['up'][2] for e in _edges), '%s: %s leads down' % (z_['id'], s_['down']))
        ok(any(e[0] == tuple(s_['up']) and e[1][2] == s_['down'][2] for e in _edges), '%s: %s leads up' % (z_['id'], s_['up']))
deep_ = zr['poco_de_brenmoor']
_boss = deep_['boss']
_was, _low = _boss['at'], deep_['stairs'][-1]
_boss['at'] = [_low['room'][0], _low['room'][1], _low['up'][2]]
ok(CA.guide_fault(deep_) is None, 'a boss on the floor the stairs lead to is reached by the guide')
_boss['at'] = [_low['room'][2] + 1, _low['room'][1], _low['up'][2]]
ok(CA.guide_fault(deep_), 'a boss off that floor fails')
_boss['at'] = _was
ok(all(CA.guide_fault(z_) is None for z_ in cam['zones']), 'the guide reaches every boss of the small world')
ok(zr['trono_sem_rosto']['polish']['arena'] >= CA.ARENA_PIECES, 'the act boss arena holds its pillars and fires')
ok(zr['poco_de_brenmoor']['polish']['arena'] >= CA.ARENA_PIECES, 'a deep boss arena too')
b = zr['poco_de_brenmoor']['boss']['room']
_bp = [a['plan']['boss'] for a in world['areas'] if (a.get('plan') or {}).get('boss')]
ok(_bp and all(x.get('respawn') == WC.BOSS_RESPAWN for x in _bp), 'every act boss respawns in BOSS_RESPAWN: %s' % _bp)
ok(b[2] - b[0] + 1 >= WC.ARENA_MIN[0] and b[3] - b[1] + 1 >= WC.ARENA_MIN[1], 'the arena is at least ARENA_MIN')
# an act boss respawns even with a player beside its spot (src-patch 0041 keeps the stock block, which restarts the
# timer while a player stands within spawnMinPlayerDistance; only an ignorespawnblock monster spawns anyway): every
# boss the campaign world names, found by its monster file's name
_here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_here, 'areaplan', 'world', 'examples', 'campaign_world.json'), encoding='utf-8') as _fh:
    _names = set(re.findall(r'"boss":\s*"([^"]+)"', _fh.read()))
_files = {}
for _root, _dirs, _fns in os.walk(os.path.join(_here, '..', 'data', 'monster')):
    for _fn in _fns:
        if _fn.endswith('.xml'):
            with open(os.path.join(_root, _fn), encoding='utf-8') as _fh:
                _t = _fh.read()
            _m = re.search(r'<monster\s+name="([^"]+)"', _t)
            if _m and _m.group(1) in _names:
                _files[_m.group(1)] = _t
ok(len(_names) >= 8 and set(_files) == _names, 'every campaign boss has a monster file: %s' % sorted(_names - set(_files)))
for _n, _t in sorted(_files.items()):
    ok('<flag ignorespawnblock="1"/>' in _t, 'the act boss %s ignores the spawn block' % _n)
areas = {a['id']: a for a in world['areas']}
pl = cam['places']
for name in ('portal.descent.main', 'portal.raid.main', 'xmas.tree'):
    t = tuple(pl.get(name) or ())
    ok(len(t) == 3 and t in world['walk'], 'the place %s is a walkable tile of the world' % name)
ok(len({tuple(pl[n]) for n in ('portal.descent.main', 'portal.raid.main', 'xmas.tree') if n in pl}) == 3, 'three plaza places apart')
gath = [n for n in pl if n.startswith('gather.')]
ok(len(gath) == 8, 'the eight gathering grounds of professions_config.lua: %d' % len(gath))
ok(len([n for n in pl if n.startswith('rumour.')]) == 2, 'the two rumour grounds')
for n in gath:
    c = pl[n]['center']
    ok((c['x'], c['y'], c['z']) in world['walk'], 'the ground %s stands on a walkable tile' % n)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_places as WPL
der = WPL.derive({'towns': []}, cam)
ok(der.get('portal.descent.main', {}).get('x') == pl['portal.descent.main'][0], 'world_places reads the campaign places')
ok(all(a['plan'].get('roof') is False for a in world['areas'] if a['kind'] == 'zone'), 'no roof over a campaign zone')
roofs = sum(a['res'].get('roof_tiles', 0) or 0 for a in world['areas'] if a['kind'] == 'zone')
ok(roofs == 0, 'no roof tile')
ok(world['land'] > 0, 'the continents have land')
# O972: the land is one piece a continent (the world QA) and lies inside a continent's rectangle on its floor (the land
# of an act whose link area stands on the floor of the continent before lies in that one's). O1216: the sea a player sees
# from the coast may pass the rectangle by a few tiles, never a tile one can stand on
rects = [(rec['layout']['rect'], rec['z']) for rec in world['conts']]
far = [k for k, ai in world['owner'].items() if world['areas'][ai]['kind'] == 'land' and not world['areas'][ai].get('copy_of')
       and not any(z == k[2] and r[0] - e <= k[0] <= r[2] + e and r[1] - e <= k[1] <= r[3] + e
                   for e in (0 if k in world['walk'] else 4,) for r, z in rects)]
ok(not far, 'the land keeps inside the continents (%d out, first %s)' % (len(far), far[:1]))

# ---------------------------------------------------------------------------------------- NPCs
npcs = world['npcs']
cities = cam['cities']
for c in cities:
    roles = {n['role'] for n in npcs if n['city'] == c['id']}
    ok({'temple', 'banker', 'shop'} <= roles, '%s: priest, banker and shopkeeper (%s)' % (c['id'], sorted(roles)))
    kinds = {n['kind'] for n in c['npcs']}
    ok({'apothecary', 'gambler', 'loot_buyer', 'broker', 'quest'} <= kinds, '%s: the plaza NPCs (%s)' % (c['id'], sorted(kinds)))
    ok(('wandering_paths' in kinds) == (c['id'] == 'ostenvale'), '%s: the Guia das Sendas only where named' % c['id'])
    ok(not any(n['role'] in ('travel', 'boat', 'carpet') for n in npcs if n['city'] == c['id']), '%s: no travel NPC' % c['id'])
    spots = [tuple(n['at']) for n in c['npcs']] + [tuple(n['at']) for n in npcs if n['city'] == c['id']]
    ok(len(spots) == len(set(spots)), '%s: one NPC a spot' % c['id'])
    ok(all(s in world['walk'] for s in spots), '%s: every NPC on walkable ground' % c['id'])
    # O1197: one waypoint seal on the plaza, its nine tiles free, and no exit portal that only leads to the temple
    seal = WC.seal_tiles(c)
    ok(len(seal) == 9 and all(t in world['walk'] for t in seal) and not set(seal) & set(spots), '%s: a free 3 x 3 seal' % c['id'])
    ok(sum(len(world['tiles'][t]['items']) for t in seal) == 1 and any(i == WC.WAYPOINT_SEAL for t in seal for i, _a in world['tiles'][t]['items']),
       '%s: the seal and nothing else on its tiles' % c['id'])
    res_c = next(a['res'] for a in world['areas'] if a['id'] == c['area'])
    ok(not res_c.get('exit') and not any(a.get('aid') == 47951 for t in res_c['tiles'] for _i, a in world['tiles'].get(t, {'items': ()})['items']),
       '%s: no exit portal in the city' % c['id'])
for z in cam['zones']:   # O1197: a seal beside the start of every copy, never under an arrival
    for cp in z['copies']:
        seal = WC.seal_tiles(cp)
        ok(len(seal) == 9 and all(t in world['walk'] for t in seal) and tuple(cp['start']) not in seal
           and max(abs(cp['waypoint'][0] - cp['start'][0]), abs(cp['waypoint'][1] - cp['start'][1])) <= WC.SEAL_START
           and any(i == WC.WAYPOINT_SEAL for t in seal for i, _a in world['tiles'][t]['items']), '%s: the seal at the start' % cp['area'])
        ok(not any(a.get('tele') for t in next(x['res'] for x in world['areas'] if x['id'] == cp['area'])['tiles']
                   for _i, a in world['tiles'].get(t, {'items': ()})['items']), '%s: no exit portal beside the seal (O1216)' % cp['area'])
ok(not [p for c in cam['cities'] for p in c['tp_portals']], 'no portal to a hunt or a quarter in a city (O1216)')
# O1216 (owner 2026-12-28): the portals of the systems in one court of the first city, the tables of every city together
ok(sorted(pl['portal.court']['spots']) == sorted(k for r in WC.SQ.PORTALS for k in r), 'the portal court holds every portal')
ok(not WC.object_faults(world), 'object_faults is empty on the small world: %s' % WC.object_faults(world)[:3])
ok(all(len({tuple(o['at']) for o in cam['objects'] if o['city'] == c['id'] and o['kind'] == 'crafting'}
           & set(WC.square_plan(areas[c['area']]['res'], c is cam['cities'][0])['tables'])) == 7 for c in cam['cities']), 'seven tables in the bays of every city')
ok(all(any(a.get('aid') == 47951 for _i, a in world['tiles'][tuple(e)]['items']) for e in cam['exits']), 'every way back named is a portal of the map')
# run 50917783128: no moveable item on a house tile (the engine drops it at load: "Moveable item ... in house")
_mov = WG.house_movables()
ok(world['house_of'] and not [t for t in world['house_of'] if any(i in _mov for i, _a in world['tiles'][t]['items'])],
   'no moveable item on a house tile of the small world')
# O1030: our NPCs in their stalls of the market, behind a counter, the sign at the door
ok(not [f for f in bad if f.startswith('shops: ')], 'the stalls of the small world pass: %s' % [f for f in bad if f.startswith('shops')][:3])
ok(not WC.shop_faults(world), 'shop_faults is empty on the small world: %s' % WC.shop_faults(world)[:3])
lv_small = WC.city_levels(SMALL)
ok([c for c, _l in lv_small] == ['brenmoor', 'ostenvale', 'bastiao'] and [l for _c, l in lv_small] == [1, 15, 300],
   'the city levels in play order: %s' % lv_small)
for i, c in enumerate(cities):
    rows_c = WC.city_shop_rows(lv_small, i, c['id'] == 'ostenvale')
    ok(sorted(sh['npc'] for sh in c['shops']) == sorted(r[0] for r in rows_c), '%s: a stall per row of SHOP_NPCS' % c['id'])
    ok(any(z['id'] == 'market' for z in areas[c['area']]['plan']['zones']), '%s: a market zone' % c['id'])
    for sh in c['shops']:
        if sh.get('post'):
            continue
        ok(sh['text'].count('\n') == 1 and sh['sign'] is not None, '%s: %s has a sign in pt-BR and English' % (c['id'], sh['npc']))
    # run 50917783128: the main quest giver stands on an open post of the market, no 1-tile stall door to funnel a crowd
    post = [sh for sh in c['shops'] if sh['npc'] == 'Warden Ysolde']
    ok(len(post) == 1 and post[0].get('post') and post[0]['stall'] is None and
       not any(r['id'] == WC.stall_id('Warden Ysolde') for r in areas[c['area']]['res']['buildings']),
       '%s: Warden Ysolde on an open post, no stall' % c['id'])
    # O1216 (owner: "npc no meio do nada"): in the yard of a house of hers, in line with its door, the sign on it
    home = next((r for r in areas[c['area']]['res']['buildings'] if r['id'] == post[0].get('house')), None)
    ok(home is not None and tuple(post[0]['at']) in {tuple(q) for q in home['yard']} and home['door'][0][0] == post[0]['at'][0]
       and post[0]['sign'], '%s: Warden Ysolde before her house' % c['id'])
    free = [q for q in WC.post_ring(tuple(post[0]['at'])) if q in world['walk'] and WG.plain(world['tiles'], q)]
    ok(len(free) >= WC.POST_OPEN, '%s: %d free tiles round Warden Ysolde (at least %d)' % (c['id'], len(free), WC.POST_OPEN))
by_city = {c['id']: {sh['npc'] for sh in c['shops']} for c in cities}
ok({'Veyra the Apothecary', 'Mordecai Ashwager', 'Wandering Merchant', 'Keeper of Trials', 'Cantor Velith',
    'Ascendant Oracle', 'Pathwarden'} <= by_city['ostenvale'], 'Ostenvale (level 15) holds the NPCs whose content starts there')
ok({'Archivist Maelis', 'Elder Bramwyn'} <= by_city['brenmoor'] and
   'Keeper of Trials' not in by_city['brenmoor'], 'the first city holds the tales (level 8), not the Trials')
# O1194: the first city keeps to what a new character needs; an NPC the menu covers stands from the second city on
ok(not set(WC.MENU_NPCS) & by_city['brenmoor'] and set(WC.MENU_NPCS) <= by_city['ostenvale'] | by_city['bastiao'],
   'the NPCs of MENU_NPCS stand from the second city on: %s' % sorted(set(WC.MENU_NPCS) & by_city['brenmoor']))
_bren = [c for c in cities if c['id'] == 'brenmoor'][0]
_pz = areas[_bren['area']]['res']['zrect']['plaza']
for sh in _bren['shops']:
    on = _pz[0] <= sh['at'][0] <= _pz[2] and _pz[1] <= sh['at'][1] <= _pz[3]
    ok(on == (sh['npc'] in WC.FIRST_PLAZA), '%s stands %s the plaza of the first city' % (sh['npc'], 'on' if on else 'off'))
_menu = open(os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_topbar', 'topbar_tree.lua'), encoding='utf-8').read()
ok(all("'%s'" % m in _menu for m, _at in WC.MENU_NPCS.values() if m), 'the menu has the window of every NPC of MENU_NPCS')
_only = open(os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_topbar', 'topbarlogic.lua'), encoding='utf-8').read()
_only = _only[_only.index('T.NPC_ONLY'):].split('}')[0]
ok(not [m for m, _at in WC.MENU_NPCS.values() if m and "'%s'" % m in _only], 'no NPC the menu cannot stand for leaves the first city')
ok({'Keeper of the Pinnacle', 'Archivist Odrenna'} <= by_city['bastiao'], 'the deepest city holds the level 500+ NPCs')
ost = [c for c in cities if c['id'] == 'ostenvale'][0]
# O1030: every NPC a config names stands on the world, in a city at most its start level
lv = WC.npc_levels()
ok(lv['Archivist Maelis'][0] == 8 and lv['Cantor Velith'][0] == 50 and lv['Keeper of the Pinnacle'][0] >= 1800,
   'npc_levels.lua: the start levels of the configs (%s)' % {k: lv[k] for k in ('Archivist Maelis', 'Cantor Velith')})
ok(not WC.npc_level_faults(world), 'every config NPC stands on the small world: %s' % WC.npc_level_faults(world)[:3])
ok([f for f in WC.npc_level_faults(world, dict(lv, Nobody=(1, 'test'))) if f.startswith('Nobody')],
   'an NPC with no stall fails')
ok([f for f in WC.npc_level_faults(world, dict(lv, **{'Keeper of Trials': (5, 'test')})) if 'Keeper of Trials' in f],
   'an NPC in a city above its start level fails')
# O1119: the tales of the campaign name the zones, monsters and bosses of the world
tz = {'campaign': {'zones': [{'name': 'A', 'level': [10, 20], 'monsters': ['Boar'], 'boss': {'name': 'King'}},
                             {'name': 'B', 'level': [40, 50], 'monsters': ['Wolf']}]}}
tf = lambda *row: WC.tale_faults(tz, [row])  # noqa: E731
ok(not tf('t', 10, 'A', 'hunt', ['Boar', 'Wolf']) and not tf('t', 10, 'A', 'boss', ['King']) and not tf('t', 10, 'A', '-', []),
   'a tale the world can hold')
ok('no zone' in tf('t', 10, 'C', '-', [])[0] and 'no hunt holds Bear' in tf('t', 10, 'A', 'hunt', ['Boar', 'Bear'])[0] and
   'start at 40' in tf('t', 10, 'B', 'hunt', ['Wolf'])[0] and 'not the boss' in tf('t', 10, 'B', 'boss', ['King'])[0],
   'a zone, a monster, a level and a boss the world does not have fail')
ok(len(WC.tale_targets()) > 60 and all(z and lv for _k, lv, z, _t, _m in WC.tale_targets()), 'tale_targets.lua: a zone and level a row')
ok(WC.npc_home([('a', 1), ('b', 80), ('c', 300)], 100) == 1 and WC.npc_home([('a', 1), ('b', 80)], 8) == 0,
   'npc_home: the last city at most the start level')
sh0 = ost['shops'][0]
sg = tuple(sh0['sign'])
keep_sign = list(world['tiles'][sg]['items'])
world['tiles'][sg]['items'] = [(i, a) for i, a in keep_sign if i != sh0['sign_id']]
ok([f for f in WC.shop_faults(world) if sh0['npc'] in f and 'no sign' in f], 'a stall without its sign fails')
world['tiles'][sg]['items'] = keep_sign
keep_text = sh0['text']
sh0['text'] = 'Botica'
ok([f for f in WC.shop_faults(world) if 'English text' in f], 'a sign without its English line fails')
sh0['text'] = keep_text
stall = [r for r in areas[ost['area']]['res']['buildings'] if r['id'] == sh0['stall']][0]
keep_feat = stall['features']
stall['features'] = [f for f in keep_feat if not f['what'].startswith('counter')]
ok([f for f in WC.shop_faults(world) if 'no counter between %s' % sh0['npc'] in f], 'a stall without its counter fails')
stall['features'] = keep_feat
far = tuple(sh0['talk'][0])
sh0['talk'].append([far[0] + 9, far[1] + 9, far[2]])
ok([f for f in WC.shop_faults(world) if 'out of talk range' in f], 'a talk tile out of range fails')
sh0['talk'].pop()
ys = [sh for sh in ost['shops'] if sh.get('post')][0]
ring = [q for q in WC.post_ring(tuple(ys['at'])) if q in world['walk']]
keep_walk = set(ring)
for q in ring[:WC.POST_OPEN // 2]:
    world['walk'].discard(q)
ok([f for f in WC.shop_faults(world) if 'Warden Ysolde' in f and 'a funnel' in f],
   'a quest giver walled in to a narrow way fails (run 50917783128)')
world['walk'] |= keep_walk
ok(not [f for f in WC.shop_faults(world) if 'Warden Ysolde' in f], 'and passes again once open')
grass = sorted(WC.wild_grounds(world.get('client_pair')))
ok(grass, 'wild grounds known')
wtile = next(t for t in sorted(world['walk']) if t in set(areas[ost['area']]['res']['tiles']) and
             world['tiles'][t]['ground'] in set(grass))
n0 = ost['npcs'][0]
keep_at = n0['at']
n0['at'] = list(wtile)
got = WC.shop_faults(world)
ok([f for f in got if n0['name'] in f and 'outside a building' in f] and [f for f in got if 'wild ground' in f],
   'an NPC on the grass of the city fails twice: %s' % got[:2])
WC.OUTDOOR_NPCS[n0['name']] = 'test'
got = WC.shop_faults(world)
ok(not [f for f in got if 'outside a building' in f] and [f for f in got if 'wild ground' in f],
   'a named outdoor NPC may stand outside, never on wild ground')
del WC.OUTDOOR_NPCS[n0['name']]
n0['at'] = keep_at
# the streets of the cities (O1101): the ground outside every door of the first floor is paved, and the pieces of a ground's
# border lie on no tile of the land's dressing
for c_ in cities:
    r_ = areas[c_['area']]['res']
    st_ = set(WC.street_grounds({'bastiao': 'hell'}.get(c_['id'], 'earth'), world.get('client_pair'))[0])
    paved = {k for k, t in r_['tiles'].items() if t['ground'] in st_}
    bad = [b_['id'] for b_ in r_['buildings'] if b_.get('outside') and not any(tuple(q) in paved for q in b_['outside'])]
    ok(len(paved) > 150 and not bad, '%s: every door opens on a street (%d tiles, off it: %s)' % (c_['id'], len(paved), bad))
# the market is a square: no tree, bush or kit decoration between its stalls
ores = areas[ost['area']]['res']
mz = ores['zrect']['market']
mfoot = {tuple(k) for r in ores['buildings'] for k in r.get('foot') or ()}
mt = next(k for k in ((x, y, mz[4]) for x in range(mz[0], mz[2] + 1) for y in range(mz[1], mz[3] + 1))
          if k not in mfoot and k in world['tiles'])
keep_mt = list(world['tiles'][mt]['items'])
world['tiles'][mt]['items'] = keep_mt + [(min(WC.market_decor(world.get('client_pair'))), {})]
ok([f for f in WC.shop_faults(world) if 'holds decoration outside its stalls' in f], 'a bush in the market fails')
world['tiles'][mt]['items'] = keep_mt
# the Wandering Merchant stands in his stall: the town areas of the world places name it as merchantSpots
der2 = WPL.derive({'towns': []}, cam)
mer = {c['id']: [list(sh['at']) for sh in c['shops'] if sh['npc'] == 'Wandering Merchant'] for c in cities}
spots = lambda a: [[p['x'], p['y'], p['z']] for p in (a or {}).get('merchantSpots') or ()]
ok(mer['brenmoor'] and spots(der2.get('invasion.main')) == mer['brenmoor'] and
   spots(der2.get('invasion.cinderhold')) == mer['brenmoor'], 'the main town area holds the merchant stall')
ok(mer['ostenvale'] and spots(der2.get('invasion.thornmere')) == mer['ostenvale'], 'the second stop: the second city')
# SHOP_NPCS against the runtime placers: the towns where each NPC is placed (one source of the town lists)
import re as _re  # noqa: E402
SCR = os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos')
svc = open(os.path.join(SCR, 'service_npcs_config.lua'), encoding='utf-8').read()
for row in WC.SHOP_NPCS:
    if row[6] == 'service_npcs_config.lua':
        ok(row[0] in svc and row[1] == 'level', '%s: a service NPC placed by its level' % row[0])
    ok(row[1] in ('all', 'level') and (row[1] == 'all' or row[0] in lv), '%s: placed in every city or by a known level' % row[0])
    ok(row[3] in WC.SIGN_IDS, '%s: a sign item of the base sign series' % row[0])
ok(set(lv) <= {r[0] for r in WC.SHOP_NPCS}, 'every NPC of npc_levels.lua has a SHOP_NPCS row: %s' % sorted(set(lv) - {r[0] for r in WC.SHOP_NPCS}))
ok(len({WC.stall_id(r[0]) for r in WC.SHOP_NPCS}) == len(WC.SHOP_NPCS), 'one stall id an NPC')
# generated shops: no gold loop against the NPCs of this repository
import check_npc_prices as P  # noqa: E402
import item_prices_base as IB  # noqa: E402
tmp = tempfile.mkdtemp(prefix='campaign_npc_')
try:
    WG.write_world(world, tmp, audit=False) if 'audit' in WG.write_world.__code__.co_varnames else WG.write_world(world, tmp)
    data = os.path.join(tmp, 'data')
    shutil.copytree(os.path.join(ROOT, 'server', 'data', 'npc'), os.path.join(data, 'npc'))
    for f in os.listdir(os.path.join(tmp, 'npc')):
        src = os.path.join(tmp, 'npc', f)
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(data, 'npc', f))
    ok(not P.loops(IB.shops(data), P.table_prices()), 'the generated shops make no gold loop')
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# parallel campaign compilation (when fork is available) gives the exact same world as serial CINDERS_PLAN_JOBS=1
import multiprocessing as _mp  # noqa: E402
if 'fork' in _mp.get_all_start_methods():
    old_jobs = os.environ.get('CINDERS_PLAN_JOBS')
    os.environ['CINDERS_PLAN_JOBS'] = '2' if WG.compile_jobs() == 1 else '1'
    try:
        WG._compile_cache.clear()
        world2 = WG.build_world(SMALL, log=lambda *_a: None)
        ok(world2['tiles'] == world['tiles'] and world2['walk'] == world['walk']
           and world2['qa'] == world['qa'] and world2['campaign'] == world['campaign'],
           'parallel and serial campaign builds produce identical tiles, walk, qa and campaign data')
    finally:
        if old_jobs is None:
            os.environ.pop('CINDERS_PLAN_JOBS', None)
        else:
            os.environ['CINDERS_PLAN_JOBS'] = old_jobs

print('campaign_audit_test: %s' % ('all passed' if not fails else '%d failure(s)' % len(fails)))
sys.exit(1 if fails else 0)
