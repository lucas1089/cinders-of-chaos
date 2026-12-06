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
world byte for byte, and a Sky world on its art pair (O857). Needs luajit (the area generator) and numpy (the audits);
about two minutes.
"""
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
# which the default pair client_pair.PAIR_ASSETS carries from 99 on, now 100)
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

if FAILS:
    print('%d FAILED' % len(FAILS))
    sys.exit(1)
print('world_gen_test: all passed')
