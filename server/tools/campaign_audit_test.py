#!/usr/bin/env python3
"""Tests of the campaign phase 2 polish and audit (O968): tools/campaign_audit.py and the polish of
tools/world_campaign.py on a small campaign world, built in memory (about 10 s; needs luajit and numpy).
The full example is audited by `campaign_audit.py areaplan/world/examples/campaign_world.json --check` (CI line).
"""
import os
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


SMALL = {'schema': 'chaos-world/1', 'id': 'small_campaign', 'name': 'Small Campaign', 'seed': 11, 'origin': [40000, 40000], 'sea': 30, 'client_pair': 105, 'campaign': {'gap': 20, 'row_width': 260, 'continents': [{'id': 'terra', 'name': 'Terra', 'theme': 'earth', 'coast': 12, 'acts': [{'id': 'prologo', 'name': 'Prólogo', 'city': {'id': 'brenmoor', 'name': 'Acampamento de Brenmoor', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['forest']}, 'zones': [{'id': 'brenmoor_em_chamas', 'name': 'Brenmoor em chamas', 'level': [1, 5], 'biome': ['forest'], 'size': [90, 70], 'minutes': 20}, {'id': 'poco_de_brenmoor', 'name': 'Poço de Brenmoor', 'level': [10, 15], 'biome': ['cave'], 'size': [90, 70], 'floors': 2, 'boss': 'O Carniçal do Poço', 'minutes': 25}]}, {'id': 'ato1', 'name': 'Ato I', 'city': {'id': 'ostenvale', 'name': 'Ostenvale', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['forest'], 'wandering_paths': True}, 'zones': [{'id': 'campos_de_varn', 'name': 'Campos de Varn', 'level': [15, 35], 'biome': ['swamp_bog', 'marsh'], 'size': [90, 70], 'boss': 'O Sem Nome', 'minutes': 30}]}]}, {'id': 'inferno', 'name': 'Inferno', 'theme': 'hell', 'coast': 12, 'acts': [{'id': 'ato5', 'name': 'Ato V', 'city': {'id': 'bastiao', 'name': 'Bastião dos Irredentos', 'size': [64, 72], 'plaza': [40, 40], 'shops': 1, 'houses': 2, 'biome': ['hell_pit', 'waste']}, 'zones': [{'id': 'a_ferida', 'name': 'A Ferida', 'level': [300, 320], 'biome': ['hell_pit', 'waste'], 'size': [80, 64], 'minutes': 30}, {'id': 'trono_sem_rosto', 'name': 'Trono sem Rosto', 'level': [395, 400], 'biome': ['lava_field_cave', 'lava'], 'size': [80, 64], 'boss': 'Caelith', 'minutes': 40}]}]}]}}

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
plan = dict(spawns=[dict(zone='f1_n', count=3, pack=1), dict(zone='boss', count=2)])
p2 = WC.denser(plan, 1.5)
ok(p2['spawns'][0]['count'] == 5 and p2['spawns'][0]['pack'] == 2 and p2['spawns'][1]['count'] == 2,
   'denser grows the packs, not the boss room')
ok(plan['spawns'][0]['count'] == 3, 'denser copies the plan')
import random  # noqa: E402
names = WG.pick_monsters([140, 180], [], random.Random(1), k=3, in_band=True)
import area_plan_core as C  # noqa: E402
mons = C.monsters()
inside = [n for n in names if 140 * 0.8 <= mons[n.lower()]['level'] <= 180 * 1.2]
ok(len(inside) == 3, 'in_band: the monsters inside the band first (%s)' % names)
cap = WG.pick_monsters([35, 55], [], random.Random(1), k=2, ceiling=40)
ok(all(mons[n.lower()]['level'] <= 40 for n in cap), 'ceiling: no monster above it while k remain (%s)' % cap)
ok(WC.zone_decoration('lava_field') == 'dense' and WC.zone_decoration('forest') == 'normal', 'dense biomes')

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
ok(zr['trono_sem_rosto']['polish']['arena'] >= CA.ARENA_PIECES, 'the act boss arena holds its pillars and fires')
ok(zr['poco_de_brenmoor']['polish']['arena'] >= CA.ARENA_PIECES, 'a deep boss arena too')
b = zr['poco_de_brenmoor']['boss']['room']
ok(b[2] - b[0] + 1 >= WC.ARENA_MIN[0] and b[3] - b[1] + 1 >= WC.ARENA_MIN[1], 'the arena is at least ARENA_MIN')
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
# of an act whose link area stands on the floor of the continent before lies in that one's)
rects = [(rec['layout']['rect'], rec['z']) for rec in world['conts']]
far = [k for k, ai in world['owner'].items() if world['areas'][ai]['kind'] == 'land' and not world['areas'][ai].get('copy_of')
       and not any(z == k[2] and r[0] <= k[0] <= r[2] and r[1] <= k[1] <= r[3] for r, z in rects)]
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

print('campaign_audit_test: %s' % ('all passed' if not fails else '%d failure(s)' % len(fails)))
sys.exit(1 if fails else 0)
