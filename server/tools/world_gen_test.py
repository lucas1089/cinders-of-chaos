#!/usr/bin/env python3
"""Tests of the world generator (O855, server/tools/world_gen.py; server/README.md "World generator (O855)").

A small seed world (two continents, a small city and three hunts each) is built and written: no QA error, every
walkable tile of a continent reached from its temple, nothing of the other continent reached without the travel
portals, the hunts of a continent joined on foot by their link caves (holes and ladders), every hunt of degree 1-3,
the teleport room portals pointing at the hunts' arrivals, the map tile audit and the house audit clean, the house XML
valid and held to the house tiles and doors of the OTBM, the towns read back, beds from a synthetic items.xml, the same
bytes for the same seed and other bytes for another, the continents apart, the Sky's art gate, the spec checks, the
profile knobs, the example spec and the progress lines of the editor's New world (O856).

Phase 2 (O860): the NPCs of each city (temple, shops, banker, travel, teleport room keeper, and the guide and supplier of
the NPC hall) with their XML, Lua and spawns, the quest room and its chest (action id and storage of the reserved
blocks, the quest script), the teleport room's portals to the quest room and the NPC hall, the roads between the city
and its hunts, the land between the areas blended with its border pieces, the features switched off giving the O855
world byte for byte, and a Sky world on its art pair (O857).

Campaign mode (O962, section 8): a small campaign built and audited (zones in order and on foot, two cities on Terra,
act entries, boss rooms, waypoints, zone copies, the Guia das Sendas spot, the same bytes twice); the full example checked
without a build. Needs luajit (the area generator) and numpy (the audits);
about two minutes.
"""
import copy
import hashlib
import json
import os
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import otbm  # noqa: E402
import world_gen as WG  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


SMALL = {"schema": "chaos-world/1", "id": "small_world", "name": "Small World", "seed": 7, "sea": 20,
         "continents": [
             {"id": "terra", "name": "Terra", "theme": "earth", "coast": 10,
              "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2}, "sewer": {"size": [36, 30]},
              "hunts": {"count": 3, "size": [48, 44], "level": [8, 120], "gap": 14}},
             {"id": "inferno", "name": "Inferno", "theme": "hell", "coast": 10,
              "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2}, "sewer": {"size": [36, 30]},
              "hunts": {"count": 3, "size": [48, 44], "level": [600, 1500], "gap": 14}}]}

ITEMS_XML = '''<?xml version="1.0"?>
<items>
	<item id="100" name="void" />
	<item id="7801" name="bed">
		<attribute key="type" value="bed" />
		<attribute key="partnerDirection" value="south" />
	</item>
	<item id="7802" name="bed">
		<attribute key="type" value="bed" />
		<attribute key="partnerDirection" value="north" />
	</item>
</items>
'''
log = lambda *_a: None

# ---- O988: the town names of the OTBM in plain ASCII (the database towns table refused a latin-1 byte)
ok(WG.town_name('Bastião dos Irredentos') == 'Bastiao dos Irredentos', 'a town name loses its accents in the OTBM')
ok(WG.town_name('Céu') == 'Ceu' and WG.town_name('Plain') == 'Plain', 'plain names stay')

# ---- O988: a blocking piece on a walkable tile: dropped, or cleared where it cut a part off
import world_campaign as WCM  # noqa: E402
_t = {(x, y, 7): {'ground': 351, 'items': [], 'flags': 0} for x in range(40) for y in range(6)}
for y in range(6):
    _t[(5, y, 7)]['items'] = [(5633, {})]        # a dirt wall across the corridor: 34 x 6 tiles beyond it
    _t[(30, y, 7)]['items'] = [(4468, {})]       # and a gravel edge: 9 x 6 beyond that (a pocket)
_t[(1, 0, 7)]['items'] = [(4468, {})]            # a gravel edge in the open
_w = set(_t)
_dr, _cl = WCM.reopen_blocked(_t, _w, {5633, 4468}, [(0, 1, 7)], (0, 0, 0, 0, 0, 0), soft={4468})
ok(len(_cl) == 1 and next(iter(_cl))[0] == 5, 'one wall tile cleared to join the far part (%s)' % sorted(_cl))
ok((1, 0, 7) in _dr and (1, 0, 7) not in _w, 'the gravel edge in the open is no longer walkable')
ok(all((x, y, 7) in _w for x in range(6, 30) for y in range(6)), 'the far part stays walkable')
ok(not any((x, y, 7) in _w for x in range(31, 40) for y in range(6)), 'a pocket of %d tiles or fewer beyond gravel is dropped' % WCM.POCKET)
ok(not any(i == 5633 for k in _cl for i, _a in _t[k]['items']), 'the cleared tile lost its wall piece')
_t2 = {(x, 0, 7): {'ground': 351, 'items': [(4471, {})] if x == 3 else [], 'flags': 0} for x in range(8)}
_w2 = set(_t2)
_dr2, _cl2 = WCM.reopen_blocked(_t2, _w2, {4471}, [(0, 0, 7)], (0, 0, 0, 0, 0, 0), keep=[(3, 0, 7)])
ok((3, 0, 7) in _w2 and _cl2 == {(3, 0, 7)} and _t2[(3, 0, 7)]['items'] == [], 'a tile of a laid way keeps walkable, its piece off')
ok(WCM.reopen_blocked(_t, _w, set(), [(0, 1, 7)], (0, 0, 0, 0, 0, 0)) == (set(), set()), 'no blocking ids: nothing')

# ---- the spec checks, the schema, the example
ok(WG.load_schema()['$id'] == WG.SCHEMA_ID, 'the world schema loads')
ok(WG.spec_errors(SMALL) == [], 'the small spec is valid')
ex = json.load(open(os.path.join(WG.WORLD_DIR, 'examples', 'three_realms.json'), encoding='utf-8'))
ok(WG.spec_errors(ex) == [] and [c['theme'] for c in ex['continents']] == ['earth', 'sky', 'hell'],
   'the example names Terra (earth), Ceu (sky) and Inferno (hell) and is valid')
bad = json.loads(json.dumps(SMALL))
bad['continents'][0]['theme'] = 'water'
bad['continents'][1]['id'] = 'terra'
errs = WG.spec_errors(bad)
ok(any('theme' in e for e in errs), 'an unknown theme is refused')
bad['continents'][0]['theme'] = 'earth'
ok(any('share an id' in e for e in WG.spec_errors(bad)), 'two continents with one id are refused')
bad = json.loads(json.dumps(SMALL))
bad['continents'][0]['hunts']['level'] = [300, 100]
ok(any('upside down' in e for e in WG.spec_errors(bad)), 'an upside-down level band is refused')
try:
    WG.build_world(bad, log=log)
    ok(False, 'build_world refuses a bad spec')
except WG.WorldError:
    pass

# ---- the profile knobs: read defensively, nonsense ignored
k = WG.profile_knobs({'hunt': {'size': {'median': 64}, 'degree': {'mean': 2.2}}, 'streets': {'width': 4},
                      'houses': {'size': {'p50': 49}}, 'links': {'spacing': 18}, 'other': 'x'})
ok(k == {'hunt_size': 64, 'loops': k.get('loops'), 'street': 4, 'house_side': 9, 'gap': 18} and 0 < k['loops'] < 0.8,
   'profile knobs: hunt size, degree, street width, house size, link spacing (%s)' % k)
ok(WG.profile_knobs({'hunt': {'size': 'big'}, 'streets': {'width': 99}}) == {} and WG.profile_knobs(None) == {},
   'a profile with odd values or none keeps the defaults')

# ---- the level bands and the graph rules
bands = WG.level_bands(8, 300, 10)
ok(bands[0][0] == 8 and bands[-1][1] == 300 and all(a[0] <= b[0] for a, b in zip(bands, bands[1:])),
   'the bands rise from the lowest to the highest level')
ok(all(len(C.tier_window(*b)[0]) <= 2 for b in WG.level_bands(8, 2500, 12)), 'every band inside one or two tiers')
import random  # noqa: E402
slots = [(x, y) for x in range(4) for y in range(4) if (x, y) != (2, 2)]
edges, deg = WG.hunt_graph(slots, random.Random(5), 0.5)
dist = WG.graph_dist(len(slots), edges)
ok(len(dist) == len(slots) and all(1 <= d <= 3 for d in deg), 'the hunt graph is connected, degrees 1-3')

# ---- the Sky's art gate (O857): the art biome from its pair on, the stock biomes and a gap before
cat = C.catalogue()
th = WG.THEMES['sky']
cont = {'id': 'ceu', 'theme': 'sky', 'hunts': {}}
b, gaps = WG.biome_for(th, cont, cat, 96, 'city', random.Random(1))
ok(b == th['city'] and gaps and 'sky_marble' in gaps[0] and '407' in gaps[0],
   'Sky before the art pair: the stock city biome and the art gap named (%s)' % b)
fake = dict(cat, biomes=dict(cat['biomes'], sky_ruin=dict(cat['biomes']['hall'])))
b, gaps = WG.biome_for(th, cont, fake, 97, 'hunt', random.Random(1))
ok(b == 'sky_ruin' and not gaps, 'Sky from the art pair on, once the biome is in the catalogue: the art biome')
b, gaps = WG.biome_for(th, cont, cat, 120, 'hunt', random.Random(1))
ok(b in th['hunts'] and gaps, 'Sky on a new pair without the biome in our tables: the stock biomes and the gap')
# O863: the library realms from pair 98 on: heaven for the Sky, hell for Hell; Hell below 98 has no art and no note
fake98 = dict(cat, biomes=dict(cat['biomes'], **{n: dict(cat['biomes']['hall']) for n in
                                                ('sky_ruin', 'sky_heaven', 'sky_heaven_hall', 'hell_pit', 'hell_pit_cave',
                                                 'hell_hall')}))
b, gaps = WG.biome_for(th, cont, fake98, 98, 'city', random.Random(1))
ok(b == 'sky_heaven' and not gaps, 'Sky at pair 98: the heaven city (%s)' % b)
b, gaps = WG.biome_for(th, cont, fake, 97, 'city', random.Random(1))
ok(b == 'sky_ruin' and not gaps, 'Sky at pair 97 keeps the ruined heaven city (%s)' % b)
hth = WG.THEMES['hell']
hcont = {'id': 'inferno', 'theme': 'hell', 'hunts': {}}
b, gaps = WG.biome_for(hth, hcont, fake98, 98, 'city', random.Random(1))
ok(b == 'hell_pit' and not gaps, 'Hell at pair 98: the hell city (%s)' % b)
b, gaps = WG.biome_for(hth, hcont, fake98, 98, 'hunt', random.Random(1))
ok(b in ('hell_pit', 'hell_pit_cave', 'hell_hall'), 'Hell at pair 98: a hell hunt (%s)' % b)
for cp in (None, 96, 97):
    b, gaps = WG.biome_for(hth, hcont, cat, cp, 'city', random.Random(1))
    ok(b == hth['city'] and not gaps, 'Hell at pair %s: the stock city, no note (%s %s)' % (cp, b, gaps))
ok(WG.road_family(hth, hcont, fake98, 98) == 'hell_obsidian' and WG.road_family(hth, hcont, cat, 97) == hth['road'],
   'Hell roads: obsidian at 98, the stock road before')

# ---- the small world
with tempfile.TemporaryDirectory(prefix='world_gen_test_') as tmp:
    xml_path = os.path.join(tmp, 'items.xml')
    with open(xml_path, 'w') as f:
        f.write(ITEMS_XML)
    ok(WG.bed_pair(xml_path) == (7801, 7802) and WG.bed_pair(None) is None, 'the stock bed pair from an items.xml')
    w = WG.build_world(SMALL, items_xml=xml_path, log=log)
    paths, data = WG.write_world(w, os.path.join(tmp, 'a'), log=print)
    errs = [m for l, m in w['qa'] if l == 'ERROR']
    ok(not errs, 'no QA error: %s' % errs[:5])
    ok(w['audit'] == {}, 'the map tile audit and the house audit find nothing: %s' % w['audit'])
    tiles, walk = w['tiles'], w['walk']
    hole, ladder, portal = w['ids'][:3]
    # continents apart: the rectangles do not touch, no tile of one lies in the other's rectangle
    r0, r1 = w['conts'][0]['layout']['rect'], w['conts'][1]['layout']['rect']
    ok(r1[0] - r0[2] - 1 >= SMALL['sea'], 'the continents lie %d tiles of open sea apart' % (r1[0] - r0[2] - 1))
    cont_of = {k: w['areas'][a]['cont'] for k, a in w['owner'].items()}
    ok(all((r1[0] <= k[0] <= r1[2]) == (c == 1) for k, c in cont_of.items()), 'every tile lies in its own continent')
    for rec in w['conts']:
        ok(rec['reach']['unreached'] == 0 and rec['reach']['walkable'] > 1000 and rec['reach']['foreign'] == 0,
           '%s: every walkable tile reached from the temple, nothing of the other continent (%s)' % (rec['id'], rec['reach']))
        ok(rec['foot_connected'], '%s: the hunts reach each other on foot' % rec['id'])
        ok(all(1 <= h['degree'] <= 3 for h in rec['hunts']), '%s: degrees 1-3' % rec['id'])
        lo, hi = [c for c in SMALL['continents'] if c['id'] == rec['id']][0]['hunts']['level']
        ok(min(h['level'][0] for h in rec['hunts']) == max(8, lo) and max(h['level'][1] for h in rec['hunts']) == hi,
           '%s: the bands cover the continent band' % rec['id'])
        mons = C.monsters()
        for h in rec['hunts']:
            _t, plo, phi = C.tier_window(*h['level'])
            ok(h['monsters'] and all(plo <= mons[m.lower()]['level'] <= phi for m in h['monsters']),
               '%s: monsters of its band %s: %s' % (h['id'], h['level'], h['monsters']))
        # the teleport room: one portal per hunt and one to the sewer, each landing on the arrival of its area
        dest = {tuple(p['to']): p['target'] for p in rec['tp_portals']}
        ok(len(rec['tp_portals']) == len(rec['hunts']) + 3,
           '%s: a portal per hunt, the sewer, the quest room and the NPC hall' % rec['id'])
        kinds = sorted(p['kind'] for p in rec['tp_portals'])
        ok(kinds == sorted(['hunt'] * len(rec['hunts']) + ['sewer', 'quest', 'npc_hall']), '%s: portal kinds %s' % (rec['id'], kinds))
        ok(dest.get(tuple(rec['quest']['arrival'])) == rec['quest']['id'] and dest.get(tuple(rec['hall']['arrival'])) == rec['hall']['id'],
           '%s: the quest and hall portals land on their arrivals' % rec['id'])
        for h in rec['hunts']:
            ok(dest.get(tuple(h['arrival'])) == h['id'], '%s: a teleport room portal lands on its entrance' % h['id'])
        for p in rec['tp_portals']:
            ok(any(i == portal and a.get('tele') == tuple(p['to']) for i, a in tiles[tuple(p['at'])]['items']),
               'the portal item at %s carries its destination' % p['at'])
        # the links: a hole over the cave, a ladder under it, the ladder's way up walkable
        ok(len(rec['links']) == len(rec['edges']) and len(rec['links']) >= len(rec['hunts']) - 1,
           '%s: a link cave per graph edge' % rec['id'])
        for l in rec['links']:
            for h_, l_ in zip(l['holes'], l['ladders']):
                h_, l_ = tuple(h_), tuple(l_)
                ok(any(i == hole for i, _a in tiles[h_]['items']) and any(i == ladder for i, _a in tiles[l_]['items'])
                   and l_ == (h_[0], h_[1], h_[2] + 1) and (h_[0], h_[1] + 1, h_[2]) in walk,
                   '%s: hole %s over ladder %s, the way up walkable' % (l['id'], h_, l_))
        g = rec['grate']
        ok(any(i == hole for i, _a in tiles[tuple(g['hole'])]['items']), '%s: the sewer grate is a hole' % rec['id'])
    ok(len(w['travel']) == 2 and {t['target'] for t in w['travel']} == {'terra', 'inferno'},
       'a travel portal in each temple, to the other continent')
    # the written files: towns, house tiles, doors, house XML
    m = otbm.load_otbm(paths['otbm'])
    ok([(t[0], t[1], tuple(t[2])) for t in m.towns] == [(1, 'Terra', w['conts'][0]['temple']), (2, 'Inferno', w['conts'][1]['temple'])],
       'the towns and their temples read back: %s' % m.towns)
    root = ET.parse(paths['house']).getroot()
    rows = {int(h.get('houseid')): h.attrib for h in root.findall('house')}
    ok(len(rows) == 4 and set(rows) == {1, 2, 3, 4}, 'the house XML holds the 4 houses')
    import numpy as np  # noqa: E402
    hid = m.tiles['house'].astype(np.int64)
    for h in w['houses']:
        r = rows[h['id']]
        n = int((hid == h['id']).sum())
        ok(int(r['size']) == n == h['size'] and n >= 13, 'house %d: size %s, %d house tiles' % (h['id'], r['size'], n))
        e = (int(r['entryx']), int(r['entryy']), int(r['entryz']))
        ok(e in walk and e not in w['house_of'], 'house %d: the entry is walkable and outside' % h['id'])
        ok(int(r['townid']) in (1, 2) and int(r['rent']) > 0, 'house %d: town and rent' % h['id'])
        ok(any(k in w['house_of'] and w['house_of'][k] == h['id'] for k, _i in w['doors']),
           'house %d: a door with its door id on a house tile' % h['id'])
        ok(h['bed'] == [7801, 7802] and h['bed_spot'], 'house %d: the bed pair stands on its spot' % h['id'])
    ok(any(struct.pack('<HB', did_item, WG.ATTR_HOUSEDOOR) for (_t, did_item) in w['doors']), 'door ids written')
    # the spawn file merges every area
    sp = ET.parse(paths['spawn']).getroot()
    ok(len(sp.findall('spawn')) >= sum(len(a['res']['spawns']) for a in w['areas']), 'the spawn file holds every area')
    man = json.load(open(paths['manifest']))
    ok(man['schema'] == WG.SCHEMA_ID and len(man['continents']) == 2 and man['audit'] == {}, 'the manifest')
    notes = open(paths['notes']).read()
    ok('temple position' in notes and 'NPC spot' in notes and 'quest spot' in notes and 'teleport ' in notes
       and 'travel portal' in notes, 'the notes list the NPC spots, quest spots and teleport targets')
    # the same seed: the same bytes; another seed: others
    steps = []
    w2 = WG.build_world(SMALL, items_xml=xml_path, log=log, progress=lambda *a: steps.append(a))
    _p2, data2 = WG.write_world(w2, os.path.join(tmp, 'b'), audit=False, log=log, progress=lambda *a: steps.append(a))
    ok(data2 == data, 'the same spec and seed give the same OTBM bytes (with the progress lines of O856 on)')
    want = []
    for ci, rec in enumerate(w['conts']):
        want += [(ci, 2, 'city', 1, 1, rec['id'] + '_city'), (ci, 2, 'sewer', 1, 3, rec['id'] + '_sewer'),
                 (ci, 2, 'sewer', 2, 3, rec['id'] + '_npc_hall'), (ci, 2, 'sewer', 3, 3, rec['id'] + '_quest')]
        want += [(ci, 2, 'hunt', k + 1, len(rec['hunts']), h['id']) for k, h in enumerate(rec['hunts'])]
        want += [(ci, 2, 'link', k + 1, len(rec['links']), l['id']) for k, l in enumerate(rec['links'])]
    want += [(2, 2, 'merge', 1, 1, 'small_world'), (2, 2, 'write', 1, 1, 'small_world')]
    ok(steps == want, 'progress: one step before each area, then merge and write: %s' % steps[:4])
    ok(open(os.path.join(tmp, 'b', 'small_world-house.xml')).read() == open(paths['house']).read()
       and open(os.path.join(tmp, 'b', 'small_world-spawn.xml')).read() == open(paths['spawn']).read(),
       'and the same house and spawn files')
    w3 = WG.build_world(SMALL, seed=8, log=log)
    _p3, data3 = WG.write_world(w3, os.path.join(tmp, 'c'), audit=False, log=log)
    ok(data3 != data and not [m_ for l_, m_ in w3['qa'] if l_ == 'ERROR'], 'another seed: another world, also clean')
    ok(all(h['bed'] is None and h['bed_spot'] for h in w3['houses']) and any('beds' in g_ for g_ in w3['gaps']),
       'without an items.xml: the bed spots in the notes and the gap')

    # ================================================================ phase 2 (O860)
    # ---- 1. the NPCs: every role of every city, names in our words, files and spawns
    npcs = w['npcs']
    stock = set(C.npcs())
    for rec in w['conts']:
        roles = sorted(n['role'] for n in npcs if n['cont'] == rec['id'])
        ok(roles == sorted(['temple', 'shop', 'banker', 'travel', 'tproom', 'guide', 'supplier']),
           '%s: the NPC roles %s' % (rec['id'], roles))
    ok(len({n['name'].lower() for n in npcs}) == len(npcs) and not {n['name'].lower() for n in npcs} & stock,
       'the NPC names are unique and none is one of our NPCs')
    ok(all(tuple(n['at']) in walk and WG.plain(tiles, tuple(n['at'])) for n in npcs), 'every NPC stands on a bare walkable tile')
    cres0 = next(a for a in w['areas'] if a['id'] == w['conts'][0]['city'])['res']
    temple0 = next(r for r in cres0['buildings'] if r['kind'] == 'temple')
    pri = next(n for n in npcs if n['cont'] == 'terra' and n['role'] == 'temple')
    ok(tuple(pri['at']) in set(temple0['foot']), 'the priest stands in the temple')
    tr = next(n for n in npcs if n['cont'] == 'terra' and n['role'] == 'travel')
    ok([d['id'] for d in tr['destinations']] == ['inferno'] and tuple(tr['at']) in set(temple0['foot'])
       and (tr['destinations'][0]['x'], tr['destinations'][0]['y'], tr['destinations'][0]['z']) == w['conts'][1]['temple'],
       'the travel NPC stands in the temple and goes only to the other temple')
    shop = next(n for n in npcs if n['cont'] == 'terra' and n['role'] == 'shop')
    goods = WG.apothecary_goods()
    ok(shop['goods'] and all(goods[g['name'].lower()][2] == g['price'] for g in shop['goods']),
       'the shop sells at the Apothecary prices (no gold loop): %s' % shop['goods'][:2])
    shop_hell = next(n for n in npcs if n['cont'] == 'inferno' and n['role'] == 'shop')
    ok(len(shop_hell['goods']) > len(shop['goods']), 'a higher continent sells stronger potions')
    hall0 = next(a for a in w['areas'] if a['id'] == w['conts'][0]['hall']['id'])
    ok(all(tuple(n['at']) in hall0['res']['walk'] for n in npcs if n['cont'] == 'terra' and n['role'] in ('guide', 'supplier')),
       'the guide and the supplier stand in the NPC hall')
    nd = os.path.join(tmp, 'a', 'npc')
    for n in npcs:
        r = ET.parse(os.path.join(nd, n['name'] + '.xml')).getroot()
        ok(r.get('name') == n['name'] and r.get('script') == WG.npc_slug(n['name']) + '.lua', '%s: the NPC XML' % n['name'])
        lua = open(os.path.join(nd, 'scripts', WG.npc_slug(n['name']) + '.lua'), encoding='utf-8').read()
        ok('WORLD_NPC = ' in lua and 'chaos_world_npc.lua' in lua, '%s: the NPC script' % n['name'])
        if n['role'] in ('shop', 'supplier'):
            ok(any(p_.get('key') == 'shop_buyable' for p_ in r.iter('parameter')), '%s: a shop list' % n['name'])
    ok(os.path.exists(os.path.join(nd, 'scripts', 'chaos_world_npc.lua')), 'the shared NPC talk is written')
    spn = {e.get('name') for e in ET.parse(paths['spawn']).getroot().iter('npc')}
    ok(spn == {n['name'] for n in npcs}, 'the spawn file holds every NPC')
    # ---- 2 and 3. the quest rooms: the chest with its action id, the storage, the script
    for ci, rec in enumerate(w['conts']):
        q = rec['quest']
        ok(q['aid'] == WG.QUEST_ACTION_BLOCK[0] + ci and q['storage'] == WG.QUEST_STORAGE_BLOCK[0] + ci,
           '%s: the quest ids of the reserved blocks' % rec['id'])
        ok(any(i == q['chest_item'] and a.get('aid') == q['aid'] for i, a in tiles[tuple(q['chest'])]['items']),
           '%s: the quest chest carries its action id' % rec['id'])
        ok(q['reward']['items'] and all(isinstance(i, int) for i, _c, _n in q['reward']['items']),
           '%s: the reward items resolved to ids' % rec['id'])
        qa_ = next(a for a in w['areas'] if a['id'] == q['id'])
        ok(qa_['kind'] == 'quest' and tuple(q['chest']) in qa_['res']['tiles'] and qa_['res']['exit'], '%s: the quest room' % rec['id'])
    qs = open(paths['quests'], encoding='utf-8').read()
    ok('local QUESTS = {' in qs and str(WG.QUEST_ACTION_BLOCK[0]) in qs and str(WG.QUEST_STORAGE_BLOCK[0] + 1) in qs
       and '@QUESTS@' not in qs, 'the quest script names the action ids and storages')
    bad = json.loads(json.dumps(SMALL))
    bad['continents'][0]['quest'] = {'reward': {'items': [{'name': 'no such thing here'}]}}
    ok(any('quest.reward' in e for e in WG.spec_errors(bad)), 'a quest reward naming an unknown item is refused')
    # ---- 4. the roads: from the city to its neighbours, walkable, of the road family
    for rec in w['conts']:
        built = [r for r in rec['roads'] if r['tiles']]
        ok(built and all(r['joined'][0] or r['joined'][1] for r in built), '%s: roads %s' % (rec['id'], len(built)))
        ok(any(r['between'][0] == rec['city'] and r['joined'][0] for r in built), '%s: a road leaves the city' % rec['id'])
    ok(not [m_ for l_, m_ in w['qa'] if 'road' in m_], 'every road found its way: %s' % [m_ for l_, m_ in w['qa'] if 'road' in m_])
    # ---- 5. the land between the areas: the grounds of the areas, not one fill ground
    for rec in w['conts']:
        x1, y1, x2, y2 = rec['layout']['rect']
        land_g = {t['ground'] for k, t in tiles.items() if k[2] == rec['z'] and x1 <= k[0] <= x2 and y1 <= k[1] <= y2
                  and w['owner'].get(k) is not None and not any(k in a['res']['tiles'] or k in a['res']['frame']
                                                              for a in w['areas'] if a['cont'] == w['conts'].index(rec))}
        ok(len(land_g) > 1, '%s: the land takes several grounds (%d)' % (rec['id'], len(land_g)))

# ---- features off: the O855 world byte for byte (held before phase 2, at pair 96: before the Sky and Hell art of pairs 97 / 98,
# which the default pair client_pair.PAIR_ASSETS carries from 99 on, now 102)
O855_SMALL_SHA = '0c8d4aba2b752ddd161081484735d7a5d1766b469c4aaced1e62ae9669f6f148'
with tempfile.TemporaryDirectory(prefix='world_gen_test_') as tmp:
    xml_path = os.path.join(tmp, 'items.xml')
    with open(xml_path, 'w') as f:
        f.write(ITEMS_XML)
    off = dict(json.loads(json.dumps(SMALL)), features=False)
    ok(WG.spec_errors(off) == [] and WG.features_of(off) == {k: False for k in WG.FEATURES}, 'features false: all off')
    ok(WG.features_of(dict(SMALL, features={'roads': False})) == dict({k: True for k in WG.FEATURES}, roads=False),
       'one feature off, the others on')
    wo = WG.build_world(off, items_xml=xml_path, client_pair=96, log=log)
    po, do = WG.write_world(wo, os.path.join(tmp, 'off'), audit=False, log=log)
    ok(hashlib.sha256(do).hexdigest() == O855_SMALL_SHA, 'features off: the O855 bytes (%s)' % hashlib.sha256(do).hexdigest())
    ok(not wo['npcs'] and 'quests' not in po and 'npcs' not in po and all(r['quest'] is None for r in wo['conts']),
       'features off: no NPC, no quest')

# ---- 6. the Sky on its art pair (O857): the ruined heaven's biomes in every part, its borders held by the audit
SKY = {"schema": "chaos-world/1", "id": "sky_world", "name": "Sky World", "seed": 3, "sea": 20, "client_pair": 97,
       "continents": [
           {"id": "ceu", "name": "Ceu", "theme": "sky", "coast": 10,
            "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2}, "sewer": {"size": [36, 30]},
            "hunts": {"count": 2, "size": [48, 44], "level": [200, 600], "gap": 14}}]}
ok(WG.spec_errors(SKY) == [], 'the Sky spec is valid')
cat97 = C.catalogue(client_pair=97)
ok('sky_ruin' in cat97['biomes'] and 'sky_ruin' not in C.catalogue()['biomes'], 'the sky biomes only from pair 97 on')
with tempfile.TemporaryDirectory(prefix='world_gen_test_') as tmp:
    ws = WG.build_world(SKY, client_pair=97, log=log)
    ps, _ds = WG.write_world(ws, os.path.join(tmp, 'sky'), log=print)
    errs = [m for l, m in ws['qa'] if l == 'ERROR']
    ok(not errs and ws['audit'] == {}, 'the Sky world at pair 97 is clean: %s %s' % (errs[:3], ws['audit']))
    ok({a['plan']['biome'] for a in ws['areas']} <= {'sky_ruin', 'sky_hall', 'sky_rift'},
       'every Sky area takes a ruined heaven biome: %s' % sorted({a['plan']['biome'] for a in ws['areas']}))
    ok(not ws['conts'][0]['gaps'], 'no art gap at pair 97')

# ---- 7. the library realms (O863): a Sky and a Hell continent at pair 98 take heaven and hell, the audit holds them
REALMS = {"schema": "chaos-world/1", "id": "realms_world", "name": "Realms World", "seed": 5, "sea": 20, "client_pair": 98,
          "continents": [
              {"id": "ceu", "name": "Ceu", "theme": "sky", "coast": 10,
               "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2}, "sewer": {"size": [36, 30]},
               "hunts": {"count": 2, "size": [48, 44], "level": [200, 600], "gap": 14}},
              {"id": "inferno", "name": "Inferno", "theme": "hell", "coast": 10,
               "city": {"size": [64, 72], "plaza": [40, 40], "shops": 1, "houses": 2}, "sewer": {"size": [36, 30]},
               "hunts": {"count": 2, "size": [48, 44], "level": [600, 1000], "gap": 14}}]}
ok(WG.spec_errors(REALMS) == [], 'the realms spec is valid')
cat98 = C.catalogue(client_pair=98)
ok('hell_pit' in cat98['biomes'] and 'sky_heaven' in cat98['biomes'] and 'hell_pit' not in cat97['biomes'],
   'the realms biomes only from pair 98 on')
with tempfile.TemporaryDirectory(prefix='world_gen_test_') as tmp:
    wr = WG.build_world(REALMS, client_pair=98, log=log)
    WG.write_world(wr, os.path.join(tmp, 'realms'), log=log)
    errs = [m for l, m in wr['qa'] if l == 'ERROR']
    ok(not errs and wr['audit'] == {}, 'the realms world at pair 98 is clean: %s %s' % (errs[:3], wr['audit']))
    by = {}
    for a in wr['areas']:
        by.setdefault(a['cont'] if 'cont' in a else a['plan'].get('continent', '?'), set()).add(a['plan']['biome'])
    allb = {a['plan']['biome'] for a in wr['areas']}
    ok({'sky_heaven', 'hell_pit'} <= allb and allb <= {'sky_heaven', 'sky_heaven_hall', 'sky_ruin', 'sky_rift', 'hell_pit',
                                                     'hell_pit_cave', 'hell_hall'},
       'the areas take heaven and hell biomes: %s' % sorted(allb))
    ok(not any(c['gaps'] for c in wr['conts']), 'no art gap at pair 98')

# ---- 8. campaign mode (O962, new map phase 1; tools/world_campaign.py): acts in order, zones linked on foot, two cities
# on Terra, act entries and boss rooms recorded, waypoints, zone copies for the launch crowd, the Guia das Sendas NPC spot;
# O972: one land a continent, the descent from Terra down to Inferno (floor 8); O974: no act gate, act entries with signs
import world_campaign as WC  # noqa: E402
import world_continent as WCN  # noqa: E402

CAMPAIGN = {"schema": "chaos-world/1", "id": "small_campaign", "name": "Small Campaign", "seed": 11, "origin": [40000, 40000],
            "sea": 30, "client_pair": 105, "campaign": {"gap": 20, "row_width": 260, "continents": [
                {"id": "terra", "name": "Terra", "theme": "earth", "coast": 12, "acts": [
                    {"id": "prologo", "name": "Prólogo",
                     "city": {"id": "brenmoor", "name": "Acampamento de Brenmoor", "size": [64, 72], "plaza": [40, 40],
                              "shops": 1, "houses": 2, "biome": ["forest"]},
                     "zones": [{"id": "brenmoor_em_chamas", "name": "Brenmoor em chamas", "level": [1, 5], "biome": ["forest"],
                                "size": [90, 70], "minutes": 20},
                               {"id": "poco_de_brenmoor", "name": "Poço de Brenmoor", "level": [10, 15], "biome": ["cave"],
                                "size": [90, 70], "floors": 2, "boss": "The Well Ghoul", "minutes": 25}]},
                    {"id": "ato1", "name": "Ato I",
                     "city": {"id": "ostenvale", "name": "Ostenvale", "size": [64, 72], "plaza": [40, 40], "shops": 1,
                              "houses": 2, "biome": ["forest"], "wandering_paths": True},
                     "zones": [{"id": "campos_de_varn", "name": "Campos de Varn", "level": [15, 35],
                                "biome": ["swamp_bog", "marsh"], "size": [90, 70], "boss": "O Sem Nome", "minutes": 30}]}]},
                {"id": "inferno", "name": "Inferno", "theme": "hell", "z": 8, "coast": 12, "acts": [
                    {"id": "ato5", "name": "Ato V",
                     "city": {"id": "bastiao", "name": "Bastião dos Irredentos", "size": [64, 72], "plaza": [40, 40],
                              "shops": 1, "houses": 2, "biome": ["hell_pit", "waste"]},
                     "zones": [{"id": "a_ferida", "name": "A Ferida", "level": [300, 320], "biome": ["hell_pit", "waste"],
                                "size": [80, 64], "minutes": 30},
                               {"id": "trono_sem_rosto", "name": "Trono sem Rosto", "level": [395, 400],
                                "biome": ["lava_field_cave", "lava"], "size": [80, 64], "boss": "Caelith", "minutes": 40}]}]}]}}


def boxes_overlap(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def campaign_bytes(spec, tmp, name, audit):
    wc = WG.build_world(spec, log=log)
    pc, dc = WG.write_world(wc, os.path.join(tmp, name), audit=audit, log=log)
    return wc, pc, dc


ok(WG.spec_errors(CAMPAIGN) == [] and WC.layout_errors(CAMPAIGN) == [], 'the small campaign spec is valid: %s %s' % (
    WG.spec_errors(CAMPAIGN), WC.layout_errors(CAMPAIGN)))
bad = json.loads(json.dumps(CAMPAIGN))
bad['origin'] = [32000, 32000]
ok(any('origin' in e for e in WG.spec_errors(bad)), 'a campaign below x / y %d is refused' % WC.CAMPAIGN_MIN)
bad = json.loads(json.dumps(CAMPAIGN))
bad['campaign']['continents'][0]['acts'][0]['zones'][1]['id'] = 'brenmoor_em_chamas'
ok(any('used twice' in e for e in WG.spec_errors(bad)), 'a zone id used twice is refused')
bad = json.loads(json.dumps(CAMPAIGN))
bad['campaign']['continents'][0]['acts'][0]['zones'][0]['copies'] = 3
ok(any('same copies' in e for e in WG.spec_errors(bad)), 'zones of one act with other copies are refused')
with tempfile.TemporaryDirectory(prefix='world_gen_test_') as tmp:
    wc, pc, dc = campaign_bytes(CAMPAIGN, tmp, 'camp', True)
    cam = wc['campaign']
    errs = [m for l, m in wc['qa'] if l == 'ERROR']
    ok(not errs and wc['audit'] == {}, 'the campaign world is clean (QA, map tile and house audits): %s %s' % (errs[:3], wc['audit']))
    # O974: the map faults the owner found on the renders (land cut against the black, two floors with no edge, stray
    # stair pieces, no ground, a ground as an item) are none on the campaign's floors
    ok(wc['faults'] and not any(wc['faults'].values()), 'no map fault on the campaign floors: %s' % wc['faults'])
    # run 50917783128: the engine drops a moveable item from a house tile at load ("Moveable item ... in house"): none is laid
    mov = WG.house_movables()
    ok({1615, 1650, 1651, 1652, 1653, 1732, 1733, 1734, 1735} <= mov, 'the moveable stock pieces: %s' % sorted(mov))
    ok(wc['house_of'] and not [t for t in wc['house_of'] if any(i in mov for i, _a in wc['tiles'][t]['items'])],
       'no moveable item on a house tile of the campaign')
    ft = {(0, 0, 7): dict(ground=3152, items=[(1650, {}), (7801, {})], flags=0), (1, 0, 7): dict(ground=3152, items=[(1615, {})], flags=0)}
    fw = set()
    ok(WG.drop_house_movables(ft, fw, list(ft)) == 2 and ft[(0, 0, 7)]['items'] == [(7801, {})] and fw == {(1, 0, 7)},
       'drop_house_movables: the chair and the table go, the bed stays, an emptied tile is walkable')
    import types
    import world_campaign as WC_
    ft = {(x, y, 7): dict(ground=3152 if x < 3 else 10766, items=[], flags=0) for x in range(6) for y in range(6)}
    fw = set(ft)
    fs = WG.Surface(ft, fw, [], 116, stock=True)
    fs.both = True
    f0 = WC_.world_faults(ft, fw, fs, {7})
    ok(f0['void_edge'][0] == 20 and f0['unbordered'][0] == 12, 'the fault check sees the edge and the plain cut: %s' % f0)
    new_ = WC_.seal_world(ft, fw, {}, [dict(z=7, layout=dict(rect=(0, 0, 5, 5)))],
                          [types.SimpleNamespace(ridge_ground=WC_.ROCK_FILL)], {7})
    painted_ = WC_.unify_floors(fs, ft, fw, {7}, set())
    f1 = WC_.world_faults(ft, fw, fs, {7})
    ok(len(new_) == 28 and len(painted_) == 18 and not any(v[0] for v in f1.values()),
       'sealed with rock, the smaller floor repainted: %d %d %s' % (len(new_), len(painted_), f1))
    # O976: a water tile beside land with no shore piece, a statue the client draws without its head, the land ending
    # in the black inside its continent; the shores laid by WCN.lay_shores, the statue swapped by WCN.LAYERED_SWAP
    wcfg = WG.audit_cfg(116)
    _sh, wtake, _every = WCN.shore_sets(wcfg)
    ft[(2, 2, 7)]['ground'] = min(wtake)
    fw.discard((2, 2, 7))
    ft[(4, 4, 7)]['items'].append((1452, {}))
    f2 = WC_.world_faults(ft, fw, fs, {7}, rects=[((-1, -1, 6, 6), 7)])
    ok(f2['no_shore'][0] == 1 and f2['cut_decor'][0] == 1 and f2['land_black'][0] == 28,
       'the fault check sees a bare shore, a two-layer statue and land against the black: %s' % f2)
    shored_ = WCN.lay_shores(ft, {7}, wcfg)
    ft[(4, 4, 7)]['items'] = [(WCN.LAYERED_SWAP.get(i, i), a) for i, a in ft[(4, 4, 7)]['items']]
    f3 = WC_.world_faults(ft, fw, fs, {7}, rects=[((0, 0, 5, 5), 7)])
    ok(shored_ == 1 and len(ft[(2, 2, 7)]['items']) == 1 and not any(v[0] for v in f3.values()),
       'the shore laid (an in-piece all round), the statue swapped: %d %s %s' % (shored_, ft[(2, 2, 7)]['items'], f3))
    # O980: a dungeon wall east and south of the mountain with no gravel (the small black triangle of the renders):
    # mountain_gap until cover_mountain gives every tile that draws a mountain square its pieces
    mt = {(x, y, 7): dict(ground=3152, items=[], flags=0) for x in range(6) for y in range(6)}
    for q in ((1, 1, 7), (2, 1, 7), (1, 2, 7), (2, 2, 7)):
        mt[q] = dict(ground=WCN.MOUNTAIN, items=[], flags=0)
    mt[(3, 2, 7)]['items'] = [(1050, {})]
    mt[(2, 3, 7)]['items'] = [(1049, {})]
    mt[(3, 3, 7)]['items'] = [(1053, {})]
    mw = {k for k, t in mt.items() if t['ground'] != WCN.MOUNTAIN and not t['items']}
    ms = WG.Surface(mt, mw, [], 116, stock=True)
    ms.both = True
    g0 = WC_.world_faults(mt, mw, ms, {7})
    covered_ = WCN.cover_mountain(ms, mt, {7})
    g1 = WC_.world_faults(mt, mw, ms, {7})
    ok(g0['mountain_gap'][0] >= 3 and covered_ >= 3 and g1['mountain_gap'][0] == 0 and g1['mountain_cut'][0] == 0
       and any(i in set(WCN.mountain_edge(ms).values()) for i, _a in mt[(3, 2, 7)]['items']),
       'the walls east and south of the mountain take its gravel: %s -> %d -> %s' % (
           g0['mountain_gap'], covered_, g1['mountain_gap']))
    # O980: the coast: a straight sea coast of 14 tiles, a spike of sand into the sea, the band one tile narrow;
    # coast_mend breaks the run and takes the spike, the shores are the band's kind
    art = WG.coast_art()
    ok(sorted(art) == ['earth', 'rock', 'sand', 'snow'] and all(
        len(d['pieces']) == 12 and len(d['shore']) == 19 for d in art.values()), 'four coast kinds with their pieces')
    ok([WCN.coast_kind_of(b) for b in ('forest', 'swamp_bog', 'cave', 'crypt', 'snow_field', 'desert', None)] ==
       ['sand', 'earth', 'rock', 'rock', 'snow', 'sand', 'sand'], 'the coast kind by the biome of the zone')
    deep = min(wtake)
    ct = {}
    for x in range(16):
        for y in range(14):
            if x >= 10:
                ct[(x, y, 7)] = dict(ground=deep, items=[], flags=0, sea=1)
            elif x >= 7:
                ct[(x, y, 7)] = dict(ground=art['rock']['ground'], items=[], flags=0, beach='rock')
            else:
                ct[(x, y, 7)] = dict(ground=3152, items=[], flags=0)
    ct[(10, 6, 7)] = dict(ground=art['rock']['ground'], items=[], flags=0, beach='rock')
    ct[(11, 6, 7)] = dict(ground=art['rock']['ground'], items=[], flags=0, beach='rock')
    ct[(9, 11, 7)] = dict(ground=3152, items=[], flags=0)
    cw = {k for k, t in ct.items() if not t.get('sea')}
    cs = WG.Surface(ct, cw, [], 116, stock=True)
    cs.both = True
    c0 = WC_.world_faults(ct, cw, cs, {7})
    ok(c0['coast_run'][0] >= 1 and c0['coast_notch'][0] >= 1 and c0['coast_thin'][0] == 1,
       'the fault check sees the straight coast, the spike and the thin band: %s %s %s' % (
           c0['coast_run'], c0['coast_notch'], c0['coast_thin']))
    mended_ = WCN.coast_mend(ct, cw, {7}, deep)
    ct[(9, 11, 7)] = dict(ground=art['rock']['ground'], items=[], flags=0, beach='rock')
    for k in sorted(ct):
        cs.lay(k)
    WCN.lay_shores(ct, {7}, wcfg)
    c1 = WC_.world_faults(ct, cw, cs, {7})
    rock_shore = set(art['rock']['shore'].values())
    ok(mended_ and not any(c1[k][0] for k in ('coast_run', 'coast_notch', 'coast_thin', 'no_shore')) and all(
        i in rock_shore for k, t in ct.items() if t.get('sea') for i, _a in t['items']),
       'mended: no run, no notch, the rock shore on the water: %d %s' % (len(mended_), {k: c1[k][0] for k in c1}))
    import numpy as np
    sq = np.zeros((40, 40), dtype=bool)
    sq[10:30, 8:32] = True
    inner_ = np.zeros_like(sq)
    inner_[2:38, 2:38] = True
    out_ = WCN.coast_outline(sq, np.zeros_like(sq), inner_, 7)
    solid_ = out_
    n4_ = WCN._n4(solid_)
    ok(not WCN.coast_runs(solid_, ~solid_ & inner_, WCN.COAST_RUN) and not (~solid_ & inner_ & (n4_ >= 3)).any()
       and not (solid_ & (n4_ <= 1)).any() and solid_.sum() > 300,
       'a square island made a coast with no straight run over %d and no notch: %d tiles' % (WCN.COAST_RUN, solid_.sum()))
    # the faster passes of the campaign audit: enclosed against a plain 4-way walk from the edge; a world_faults round
    # over `only` the tiles laid again finds what a whole pass finds
    import random as rnd_
    rr_ = rnd_.Random(367)
    same_ = True
    for _c in range(20):
        fr_ = np.array([[rr_.random() < 0.6 for _x in range(23)] for _y in range(17)])
        H_, W_ = fr_.shape
        seen_ = {(r, c) for r in range(H_) for c in range(W_) if fr_[r, c] and r in (0, H_ - 1) or fr_[r, c] and c in (0, W_ - 1)}
        st_ = list(seen_)
        while st_:
            r, c = st_.pop()
            for r2, c2 in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if 0 <= r2 < H_ and 0 <= c2 < W_ and fr_[r2, c2] and (r2, c2) not in seen_:
                    seen_.add((r2, c2))
                    st_.append((r2, c2))
        want_ = np.array([[bool(fr_[r, c]) and (r, c) not in seen_ for c in range(W_)] for r in range(H_)])
        got_ = WCN.enclosed(fr_)
        same_ = same_ and got_.dtype == bool and got_.shape == fr_.shape and (got_ == want_).all()
    ok(same_, 'enclosed: the free cells no 4-way walk joins to the edge')
    ot = {(x, y, 7): dict(ground=17625 if x < 3 else 36378, items=[], flags=0) for x in range(8) for y in range(6)}  # basalt, rock coast
    ow = set(ot)
    osurf = WG.Surface(ot, ow, [], 116, stock=True)
    osurf.both = True
    o0 = WC_.world_faults(ot, ow, osurf, {7}, keep=1 << 30, edges_only=True)
    o_todo = [tuple(p) for p in o0['no_piece'][1]]
    for k in o_todo[::2]:
        osurf.lay(k)
    o1 = WC_.world_faults(ot, ow, osurf, {7}, keep=1 << 30, edges_only=True)
    o2 = WC_.world_faults(ot, ow, osurf, {7}, keep=1 << 30, edges_only=True, only=o_todo)
    ok(o_todo and o1['no_piece'] == o2['no_piece'] and o1['no_piece'][0] < len(o_todo),
       'world_faults over the laid tiles only: the same no_piece as a whole pass: %s %s' % (o1['no_piece'], o2['no_piece']))
    # O1063 (owner's crop of Campos de Varn, 2026-12-21): the sea a few tiles wide round the land and the black past it
    # in the player's view; view_black counts it (a floor below showing through is no black), fill_view_black lays the
    # deep sea past the sea and the rock past the land
    vt = {}
    for x in range(-2, 8):
        for y in range(-2, 8):
            if 0 <= x < 6 and 0 <= y < 6:
                vt[(x, y, 7)] = dict(ground=3152, items=[], flags=0)
            elif x < 6:
                vt[(x, y, 7)] = dict(ground=deep, items=[], flags=0, sea=1)
    vt[(14, 12, 8)] = dict(ground=3152, items=[], flags=0)      # shows through at 13, 11 of floor 7
    vw = {k for k, t in vt.items() if t['ground'] == 3152 and k[2] == 7}
    vsurf = WG.Surface(vt, vw, [], 116, stock=True)
    vb = WC_.world_faults(vt, vw, vsurf, {7}, view=True)
    seen_ = (6 + 2 * WC_.VIEW_X) * (6 + 2 * WC_.VIEW_Y)
    ok(vb['view_black'][0] == seen_ - 8 * 10 - 1 and WC_.world_faults(vt, vw, vsurf, {7})['view_black'][0] == 0,
       'view_black: the black in view of the land, past the sea and its open east side: %s' % vb['view_black'][0])
    vnew = WC_.fill_view_black(vsurf, vt, vw, {}, [dict(z=7, layout=dict(rect=(0, 0, 5, 5)), theme='earth')],
                               [types.SimpleNamespace(ridge_ground=WCN.MOUNTAIN)], {7}, deep)
    sea_ = {k for k in vnew if vt[k]['ground'] == deep and vt[k].get('sea')}
    rock_ = {k for k in vnew if vt[k]['ground'] == WCN.MOUNTAIN}
    ok(len(vnew) == vb['view_black'][0] and sea_ | rock_ == vnew and (-5, 3, 7) in sea_ and (6, 3, 7) in rock_
       and (7, 3, 7) in rock_ and not WC_.view_black(vt, vw, {7}),
       'filled: the sea goes on past the sea, the rock past the land, no black left: %d sea %d rock' % (len(sea_), len(rock_)))
    # O1083: a black position whose neighbours all show the floor below has no tile to walk out from: it takes the ground
    # of the nearest tile
    it = {(x, y, 7): dict(ground=3152, items=[], flags=0) for x in range(3) for y in range(3)}
    iw = set(it)
    for x in range(-WC_.VIEW_X - 1, 4 + WC_.VIEW_X):
        for y in range(-WC_.VIEW_Y - 1, 4 + WC_.VIEW_Y):
            if (x, y, 7) not in it and (x, y) != (5, 1):
                it[(x, y, 8)] = dict(ground=3152, items=[], flags=0)
    it.pop((6, 2, 8), None)     # the other tile that would show at 5, 1
    isurf = WG.Surface(it, iw, [], 116, stock=True)
    ok(WC_.view_black(it, iw, {7}) == [(5, 1, 7)], 'one black position alone: %s' % WC_.view_black(it, iw, {7}))
    inew = WC_.fill_view_black(isurf, it, iw, {}, [dict(z=7, layout=dict(rect=(0, 0, 2, 2)), theme='earth')],
                               [types.SimpleNamespace(ridge_ground=WCN.MOUNTAIN)], {7}, deep)
    ok(inew == {(5, 1, 7)} and it[(5, 1, 7)]['ground'] == WCN.MOUNTAIN and not WC_.view_black(it, iw, {7}),
       'a black position alone is filled from the nearest tile: %s' % inew)
    # O1083: a long mud road over the rift floor (no edge between the two) turns to bare earth there and stays mud on
    # the grass; before, unify_floors left a road over its cap with a plain cut
    def road_world():
        rt = {(x, y, 7): dict(ground=25549 if x < 40 else 4526, items=[], flags=0) for x in range(80) for y in range(9)}
        rw = set(rt)
        rs = WG.Surface(rt, rw, [], 116, stock=True)
        rs.both = True
        for x in range(80):
            rs.carve((x, 4, 7), [11561])
        return rt, rw, rs
    rt, rw, rs = road_world()
    WC_.unify_floors(rs, rt, rw, {7}, set(), cap=50)
    ok(WC_.world_faults(rt, rw, rs, {7})['unbordered'][0] > 0, 'a road over the cap keeps its plain cut without the step')
    rt, rw, rs = road_world()
    rturn = WC_.road_over_rock(rs, rt)
    WC_.unify_floors(rs, rt, rw, {7}, set(), cap=50)
    ok(rturn == {(x, 4, 7) for x in range(42)} and rt[(0, 4, 7)]['ground'] == 36365 and rt[(60, 4, 7)]['ground'] == 11561
       and WC_.world_faults(rt, rw, rs, {7})['unbordered'][0] == 0,
       'the road is bare earth over the rift floor, mud on the grass, an edge everywhere: %d' % len(rturn))
    # a small cave patch beside the road pulled the road into the rock; two floors over the cap met with a plain cut
    def rock_world():
        rt = {(x, y, 7): dict(ground=9068 if x < 40 else 351, items=[], flags=0) for x in range(80) for y in range(20)}
        for x in range(30, 34):
            for y in range(5, 8):
                rt[(x, y, 7)]['ground'] = 351
        rw = set(rt)
        rs = WG.Surface(rt, rw, [], 116, stock=True)
        rs.both = True
        for x in range(80):
            rs.carve((x, 4, 7), [11561])
        return rt, rw, rs
    rt, rw, rs = rock_world()
    big = WC_.unify_floors
    try:
        WC_.unify_floors = lambda *a_, **k_: big(*a_[:5], cap=100)
        rj = WC_.join_floors(rs, rt, rw, {7}, set())
    finally:
        WC_.unify_floors = big
    ok(WC_.world_faults(rt, rw, rs, {7})['unbordered'][0] == 0 and rt[(5, 15, 7)]['ground'] in range(9068, 9074)
       and rt[(60, 15, 7)]['ground'] == 351 and rt[(40, 15, 7)]['ground'] == 36365 and rt[(39, 15, 7)]['ground'] != 36365,
       'two big floors with no edge between them: a strip of earth one tile wide')
    ok(rj and rt[(10, 4, 7)]['ground'] == 36365 and rt[(70, 4, 7)]['ground'] == 11561
       and rt[(31, 6, 7)]['ground'] in range(9068, 9074), 'the road stays a road past a patch that took the rock: %d' % len(rj))
    order = [z['id'] for c in CAMPAIGN['campaign']['continents'] for a in c['acts'] for z in a['zones']]
    ok([z['id'] for z in cam['zones']] == order, 'the zones in the order of the spec')
    ok([a['id'] for a in cam['acts']] == ['prologo', 'ato1', 'ato5'], 'the acts in order')
    for rec in wc['conts']:
        ok(len(rec['chain']) == len(rec['zones']) - 1 and all(c['on_foot'] for c in rec['chain']),
           '%s: each zone reached on foot from the one before: %s' % (rec['id'], rec['chain']))
        ok(rec['reach']['unreached'] == 0 and rec['reach']['foreign'] == 0, '%s: reach %s' % (rec['id'], rec['reach']))
    terra = [c for c in cam['cities'] if c['cont'] == 'terra']
    ok([c['id'] for c in terra] == ['brenmoor', 'ostenvale'] and len({c['town'] for c in cam['cities']}) == 3,
       'two cities on Terra, a town each: %s' % [c['id'] for c in terra])
    ok(len(wc['towns']) == 3 and all(any(t[2] == tuple(c['temple']) for t in wc['towns']) for c in cam['cities']),
       'every city temple is a town temple')
    # O974 (owner 2026-12-11): no gate between two acts: an open passage across the ridge, a sign with the next act's
    # level band at its end; nothing sealed, every act reached on foot from the first temple
    ok(cam['gates'] == [], 'no act gate: %s' % cam['gates'])
    en = cam['entries']
    ok([x['id'] for x in en] == ['prologo_to_ato1', 'ato1_to_ato5'] and [x['act'] for x in en] == ['ato1', 'ato5'],
       'an open passage into each act after the first: %s' % [x['id'] for x in en])
    ok(all(tuple(x['at']) in wc['walk'] for x in en), 'every act entry is walkable')
    ok(all(x['sign'] and x['sign_id'] == WCN.ACT_SIGN and
           any(i == WCN.ACT_SIGN for i, _a in wc['tiles'][tuple(x['sign'])]['items']) for x in en),
       'a sign at every act entry')
    bands = {a['id']: a['level'] for a in cam['acts']}
    ok(all(x['text'] == '%s: nível %d-%d' % (next(a['name'] for a in cam['acts'] if a['id'] == x['act']),
                                             bands[x['act']][0], bands[x['act']][1]) for x in en),
       'each sign names its act and level band: %s' % [x['text'] for x in en])
    ok(cam['continuous']['on_foot'] and cam['continuous']['sealed'] is False and cam['continuous']['land_spawns'] > 0 and
       cam['continuous']['roads'] > 0, 'one land a continent: on foot, nothing sealed, land spawns, roads: %s' % cam['continuous'])
    ok(wc['travel'] == [], 'no travel portal between the continents: they meet on foot')
    st = cam['stairs']
    ok([(x['id'], x['kind'], x['z']) for x in st] == [('link_inferno', 'down', [7, 8])] and st[0]['floors'] == 2,
       'the descent from Terra (floor 7) down to Inferno (floor 8): %s' % st)
    # boss rooms: a room box and the boss spot inside it, in the zone; the missing bosses as placeholders
    for z in cam['zones']:
        if z['boss']:
            r, at = z['boss']['room'], z['boss']['at']
            ok(r and r[0] <= at[0] <= r[2] and r[1] <= at[1] <= r[3] and at[2] == r[4]
               and z['box'][0] <= at[0] <= z['box'][2] and z['box'][1] <= at[1] <= z['box'][3],
               '%s: the boss room %s holds the boss spot %s' % (z['id'], r, at))
    # O966: the act bosses have their monster files and spawn in their rooms; a boss with no file stays a placeholder
    ok(cam['missing_bosses'] == ['O Sem Nome'] and
       all(z['boss']['missing'] and not z['boss']['spawn'] for z in cam['zones'] if z['boss'] and z['boss']['name'] == 'O Sem Nome'),
       'a boss with no monster file is a placeholder: %s' % cam['missing_bosses'])
    spawned = [z['id'] for z in cam['zones'] if z['boss'] and not z['boss']['missing'] and z['boss']['spawn']]
    ok(spawned == ['poco_de_brenmoor', 'trono_sem_rosto'], 'the act bosses with a monster file spawn in their rooms: %s' % spawned)
    # waypoints: one per zone, at its start (the camp), walkable
    ok([w_['zone'] for w_ in cam['waypoints']] == order and
       all(w_['at'] == z['start'] and tuple(w_['at']) in wc['walk'] for w_, z in zip(cam['waypoints'], cam['zones'])),
       'a waypoint per zone at its walkable start')
    # the place: nothing below CAMPAIGN_MIN, nothing on an instance grid or the live map
    ok(min(k[0] for k in wc['tiles']) >= WC.CAMPAIGN_MIN and min(k[1] for k in wc['tiles']) >= WC.CAMPAIGN_MIN,
       'every tile at x and y %d or more' % WC.CAMPAIGN_MIN)
    span = (min(k[0] for k in wc['tiles']), min(k[1] for k in wc['tiles']), max(k[0] for k in wc['tiles']),
            max(k[1] for k in wc['tiles']))
    ok(not [n for n, *gb in WC.INSTANCE_GRIDS if boxes_overlap(span, gb)], 'the world meets no instance grid')
    # copies: 8 for the prologue and act I, the same layout moved, every copy reached from its entry, 400 players
    by = {a['id']: a for a in wc['areas']}
    # the way on to the next act (the hole of a link between two acts, a gate portal, a travel portal) is in copy 0
    # only: a copy's players go back by the exit portal and take their hub's portal room (server/README.md)
    onward = {tuple(x['at']) for x in cam['entries']}
    for z in cam['zones']:
        n = 8 if z['act'] in ('prologo', 'ato1') else 4
        ok(len(z['copies']) == n and [c['copy'] for c in z['copies']] == list(range(n)), '%s: %d copies' % (z['id'], n))
        src = by[z['id']]['res']
        for c in z['copies'][1:]:
            res = by[c['area']]['res']
            dx, dy = c['dx'], c['dy']
            same = len(res['tiles']) == len(src['tiles']) and all(
                (k[0] + dx, k[1] + dy, k[2]) in res['tiles'] and
                res['tiles'][(k[0] + dx, k[1] + dy, k[2])]['ground'] == t['ground'] and
                (k in onward or
                 [i for i, _a in res['tiles'][(k[0] + dx, k[1] + dy, k[2])]['items']] == [i for i, _a in t['items']])
                for k, t in src['tiles'].items())
            ok(same and res['walk'] == {(k[0] + dx, k[1] + dy, k[2]) for k in src['walk']} and
               c['start'] == [z['start'][0] + dx, z['start'][1] + dy, z['start'][2]],
               '%s: the copy is the zone moved by %d,%d' % (c['area'], dx, dy))
        ok(all(c['reached'] for c in z['copies']), '%s: every copy reached on foot from its entry' % z['id'])
        boxes = [c['box'] for c in z['copies']]
        ok(not any(boxes_overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:]), '%s: no copy overlaps another' % z['id'])
        if z['act'] in ('prologo', 'ato1'):
            ok(z['capacity'] >= 400 and z['players_per_copy'] == WC.PLAYERS_PER_COPY,
               '%s: room for 400 players at once (%d)' % (z['id'], z['capacity']))
            ok(z['spawns_per_copy'] * 2 >= z['players_per_copy'] and all(c['spawns'] == z['spawns_per_copy'] for c in z['copies']),
               '%s: a spawn block per 2 players in every copy (%d blocks)' % (z['id'], z['spawns_per_copy']))
    # every copy has a portal from its hub's portal room when it is an act's first zone; no portal per hunt
    tp = {p['target'] for c in cam['cities'] for p in c['tp_portals']}
    firsts = [a['zones'][0] for a in cam['acts']]
    ok(all(c['area'] in tp for z in cam['zones'] if z['id'] in firsts for c in z['copies']),
       'the portal room of a city leads to every copy of its acts\' first zones')
    ok(not [t for t in tp if any(t == z['id'] or t.startswith(z['id'] + '_c') for z in cam['zones'] if z['id'] not in firsts)],
       'no portal into a zone other than an act\'s first one (no hunt teleport room)')
    ok(cam['hunt_teleport_room'] is False, 'campaign mode lays no hunt teleport room')
    hg = [n for n in cam['npcs'] if n['kind'] == 'wandering_paths']
    ok(len(hg) == 1 and hg[0]['city'] == 'ostenvale' and hg[0]['name'] == 'Guia das Sendas' and
       hg[0]['system'] == 'Sendas Errantes' and tuple(hg[0]['at']) in wc['walk'],
       'the Guia das Sendas NPC spot in Ostenvale: %s' % hg)
    # O987: the city objects the base map held (depot lockers, mailbox, crafting tables, dummies, roulettes)
    import gen_place_marks as GPM
    objs = cam['objects']
    ok(WC.object_faults(wc) == [], 'every city holds its objects: %s' % WC.object_faults(wc)[:4])
    for crec in cam['cities']:
        mine = [o for o in objs if o['city'] == crec['id']]
        kinds = {}
        for o in mine:
            kinds[o['kind']] = kinds.get(o['kind'], 0) + 1
        ok(kinds.get('mailbox') == 1 and kinds.get('crafting') == len(WC.CRAFT_ITEMS) and
           kinds.get('dummy') == WC.DUMMIES and kinds.get('depot_locker', 0) >= 1,
           '%s: mailbox, %d crafting tables, %d dummies, depot lockers: %s' % (
               crec['id'], len(WC.CRAFT_ITEMS), WC.DUMMIES, kinds))
        ok(all(o.get('depot') == crec['town'] for o in mine if o['kind'] == 'depot_locker'),
           '%s: the depot lockers carry the town id %d' % (crec['id'], crec['town']))
        ok(all(tuple(o['at']) not in wc['walk'] and
               any((o['at'][0] + dx, o['at'][1] + dy, o['at'][2]) in wc['walk']
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1)) for o in mine),
           '%s: every object blocks its own tile and has a walkable tile beside it' % crec['id'])
    roul = [o for o in objs if o['kind'] == 'roulette']
    ok(len(roul) == len(WC.ROULETTE_ITEMS) and len({o['city'] for o in roul}) == 1,
       'the %d roulettes stand in one city: %s' % (len(WC.ROULETTE_ITEMS), sorted({o['city'] for o in roul})))
    for o in roul:
        pl = cam['places'].get('roulette.%d' % o['aid'])
        ok(pl and [pl['lever']['x'], pl['lever']['y'], pl['lever']['z']] == list(o['at']) and
           len(pl['strip']) == WC.ROULETTE_ITEMS[o['aid']][1],
           'roulette %d: its lever and a strip of %d tiles in the world places' % (o['aid'], WC.ROULETTE_ITEMS[o['aid']][1]))
    levels = dict(WC.tale_levels())
    ok(len(levels) == 19 and levels['tale.cinderhold_1.elite'] == 8, 'the tale marks retain their own levels')
    for key, level in levels.items():
        zone = next((a for a in cam['zones'] if a['level'][0] <= level <= a['level'][1]), None)
        record = cam['places'].get(key)
        if zone is None:
            ok(record is None, '%s outside the level range must not spawn in an early zone' % key)
            continue
        ok(record and record['campaignZone'] == zone['name'], '%s has its own zone' % key)
        if record:
            t = tuple(record['pos'][k] for k in 'xyz')
            ok(t in wc['walk'] and WG.plain(wc['tiles'], t), '%s has a walkable, empty spot' % key)
    ok('brazier.main' in cam['places'], 'the Great Brazier has a place in the main city')
    find, fmax = GPM.read_config(open(GPM.CONFIG, encoding='utf-8').read())
    marks, missing = GPM.find_rows(otbm.load_otbm(pc['otbm']), find, fmax)
    ok(missing == [] and len(marks) >= sum(len(v) for v in find.values()),
       'every place mark action id is on the written map (%d rows, missing %s)' % (len(marks), missing))
    _hdr, rtiles, _probs = PC.read_otbm_full(open(pc['otbm'], 'rb').read())
    lk = [o for o in objs if o['kind'] == 'depot_locker'][0]
    ok(any(a.get('depot') == lk['depot'] for i, a in rtiles[tuple(lk['at'])]['items'] if i == lk['item']),
       'the depot id of a locker survives the map write and read')
    data = json.load(open(pc['campaign'], encoding='utf-8'))
    ok(data['schema'] == 'chaos-campaign/1' and data['entries'] == json.loads(json.dumps(cam['entries'])) and
       data['zones'][0]['copies'][1]['entry'] == cam['zones'][0]['copies'][1]['entry'],
       'the campaign file holds the act entries, zones and copies')
    # the same bytes for the same seed
    _w2, _p2, dc2 = campaign_bytes(CAMPAIGN, tmp, 'camp2', False)
    ok(dc2 == dc, 'the campaign world: the same bytes for the same seed')

# the full example (campaign_world.json): checked without a build (a build takes minutes: python3 -I world_gen.py
# areaplan/world/examples/campaign_world.json --out DIR)
full = json.load(open(os.path.join(HERE, 'areaplan', 'world', 'examples', 'campaign_world.json'), encoding='utf-8'))
ok(WG.spec_errors(full) == [] and WC.layout_errors(full) == [], 'the campaign example is valid: %s %s' % (
    WG.spec_errors(full)[:3], WC.layout_errors(full)[:3]))
fc = full['campaign']['continents']
ok([c['theme'] for c in fc] == ['earth', 'sky', 'hell', 'earth'] and
   [len(c['acts']) for c in fc] == [3, 2, 2, 5] and sum(len(a['zones']) for c in fc for a in c['acts']) == 55 and
   [a.get('post') is True for c in fc for a in c['acts']] == [False] * 7 + [True] * 5,
   'the example: Terra (prologue, I, II), Ceu (III, IV), Inferno (V, VI), the Reaches (post chapters I to V), 55 zones')
# O1083: the Reaches cover 400 to 2500: each chapter opens where the one before ends, no level without a hunt, a boss at each end
rz = [(a, z) for a in fc[3]['acts'] for z in a['zones']]
ok(all(any(z['level'][0] <= lv <= z['level'][1] for _a, z in rz) for lv in range(400, 2501)),
   'every level from 400 to 2500 has a hunt of its band in the Reaches')
ok(all(0 <= b['zones'][-1]['level'][1] - a['zones'][0]['level'][0] <= 10 for b, a in zip(fc[3]['acts'], fc[3]['acts'][1:])),
   'a chapter opens at the level the one before ends')
ok(all(z['level'][0] >= y['level'][0] for (_a, y), (_b, z) in zip(rz, rz[1:])), 'the hunts of the Reaches climb')
ok(all([bool(z.get('boss')) for z in a['zones']] == [False] * (len(a['zones']) - 1) + [True] for a in fc[3]['acts']),
   'the last hunt of every chapter holds its boss, no other one does')
# O1083: no act's land lies across the way between two areas of another act (chapter III was in two parts, its copies too)
import world_continent as WCN  # noqa: E402
_mt = {k: dict(act=k[0], grids=[0]) for k in ('a1', 'a2', 'b1')}
_bx = dict(a1=(0, 0, 40, 40), a2=(200, 0, 240, 40), b1=(100, 60, 140, 100))
ok(WCN.cut_ways(_bx, _mt, dict(a1=None, a2='a1', b1=None), ['a1', 'a2', 'b1']) == [('a2', 'a1', 'b1')],
   'an area of another act nearer to the way than its own ends cuts it')
ok(WCN.cut_ways(dict(_bx, b1=(100, 160, 140, 200)), _mt, dict(a1=None, a2='a1', b1=None), ['a1', 'a2', 'b1']) == [],
   'an area further off does not')
# O1083: an act passage never begins in a pocket of land the rock closes round (nobody could reach the next act)
import numpy as _np  # noqa: E402


def _ridge(pocket):
    """act 0 west, act 1 east of a two tile ridge at x 40-41; with pocket, rock round a 5 x 5 room at the ridge, y 28-32"""
    g = WCN.Grid(0, 7, (0, 0, 79, 59))
    X, _Y = _np.meshgrid(_np.arange(80), _np.arange(60))
    g.lab[:] = (X >= 41).astype(_np.int16)
    g.kind[:] = 2
    g.kind[(X == 40) | (X == 41)] = 3
    if pocket:
        g.kind[18:43, 33:40] = 1
        g.kind[28:33, 35:40] = 2
    ts = {(x, y, 7): dict(ground=106, items=[], flags=0) for x in range(80) for y in range(60)}
    return g, ts, {k for k in ts if g.kind[k[1], k[0]] == 2}


for _p in (False, True):
    _g, _ts, _w = _ridge(_p)
    _ap = WCN.act_passage(_ts, _w, {}, _g, 0, 1, (37, 30), 0, 1)
    ok(_ap is not None and len(C.tile_reach(_w, _ap['way'][0], (), [])) > 4000,
       'the passage joins the open land of both acts%s' % (' past the pocket' if _p else ''))
_lay = WCN.grow_layout(dict(full, _seed=full['seed']), WC.districts_of, WC.DISTRICT_SIZE, WCN.continent_knobs(WCN.load_profile()))
ok(WCN.cut_ways(_lay['boxes'], _lay['meta'], _lay['anchor'], _lay['order']) == [], 'every act of the campaign world is one piece')
ok(WC.layout_errors(full) == [], 'the layout of the campaign world: %s' % WC.layout_errors(full)[:2])
for lo, hi in ((700, 999), (1000, 1249), (1250, 1499), (1500, 1749), (1750, 1999), (2000, 2249), (2250, 2500)):
    ok(sum(1 for _a, z in rz if z['level'][0] <= hi and z['level'][1] >= lo) >= 3, 'three hunts or more in %d-%d' % (lo, hi))
mlv = C.monsters()
ok(all(z['level'][0] - 60 <= mlv[m.lower()]['level'] <= z['level'][1] + 60 for a, z in rz if a['id'] != 'confins1' for m in z['monsters']),
   'every monster of chapters II to V is of its hunt\'s band: %s' % [
       (z['id'], m) for a, z in rz if a['id'] != 'confins1' for m in z['monsters']
       if not z['level'][0] - 60 <= mlv[m.lower()]['level'] <= z['level'][1] + 60][:4])
# O1052: the post-campaign act (The Reaches): last, three copies, a spawn block per 4 players, old hunts' monsters
dfl = WC.act_defaults(full)
ok(dfl['confins1'] == (WC.POST_COPIES, 0.25) and dfl['prologo'][0] == 8 and
   dfl[full['campaign']['continents'][2]['acts'][-1]['id']][0] == WC.LAST_COPIES == 3,
   'post act: 3 copies; the last story act 3 copies (150 players, 1 copy refused the 51st): %s' % dfl)
ok(all(z.get('monsters') and z.get('from') for a in full['campaign']['continents'][3]['acts'] for z in a['zones']),
   'every zone of the Reaches names its old hunt and its monsters')
bad = copy.deepcopy(full)
bad['campaign']['continents'].insert(0, bad['campaign']['continents'].pop())
ok(any('first act is a post-campaign act' in e for e in WC.campaign_errors(bad)), 'a post act first is refused')
bad = copy.deepcopy(full)
bad['campaign']['continents'][3]['acts'].append(copy.deepcopy(bad['campaign']['continents'][0]['acts'][0]))
bad['campaign']['continents'][3]['acts'][-1]['id'] = 'late_story'
ok(any('late_story come after a post-campaign act' in e for e in WC.campaign_errors(bad)), 'a story act after a post act is refused')
bad = copy.deepcopy(full)
z0 = bad['campaign']['continents'][3]['acts'][0]['zones'][0]
z0['monsters'] = [z0['monsters'][0], z0['monsters'][0].upper()]
ok(any('monster named twice' in e for e in WC.campaign_errors(bad)), 'a monster named twice in a zone is refused')
ok([c['name'] for _c, _a, c in WC.city_specs(full)] == ['Acampamento de Brenmoor', 'Ostenvale', 'O Mirante',
                                                         'Bastião dos Irredentos', 'Marco das Cinzas', 'Vigia de Vidro',
                                                         'Último Farol'], 'the example cities')
ost = next(c for _c, _a, c in WC.city_specs(full) if c['id'] == 'ostenvale')
ok(ost['houses'] >= 100 and len(WC.districts_of(ost)) >= 2 and ost.get('wandering_paths'),
   'Ostenvale: %d houses in a core and %d districts, the Guia das Sendas' % (ost['houses'], len(WC.districts_of(ost))))
ad = WC.act_defaults(full)
ok([ad[a]['copies'] if isinstance(ad[a], dict) else ad[a][0] for a in ('prologo', 'ato1', 'ato2', 'ato3', 'ato6')] == [8, 8, 4, 2, 3],
   'copies: prologue and act I 8, act II 4, later 2, the endgame 3')
ok(all(WC.zone_copies(full, a, z) * WC.PLAYERS_PER_COPY >= 100 for c in fc for a in c['acts'] for z in a['zones']),
   'the example: every zone holds 100 players at once')
ok(all(WC.zone_copies(full, a, z) * WC.PLAYERS_PER_COPY >= 400 for c in fc for a in c['acts'][:2] if c['id'] == 'terra'
       for z in a['zones']), 'the example: every prologue and act I zone holds 400 players')
ok(WC.missing_bosses(full) == [], 'the example\'s bosses all have a monster file (O966, O1083): %s' % WC.missing_bosses(full))

if FAILS:
    print('%d FAILED' % len(FAILS))
    sys.exit(1)
print('world_gen_test: all passed')
