#!/usr/bin/env python3
"""python3 -I server/tools/gen_public_map_test.py: the public world map (gen_public_map.py, O1351) on a synthetic world of two continents
with a hunt copy, a secret place and bosses, the synthetic items and swatches of gen_bot_map_tiles_test.py. Needs numpy and Pillow."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_bot_map_tiles_test as T  # noqa: E402  (skips by itself without numpy and Pillow)
import gen_public_map as P  # noqa: E402

DATA = {'enabled': True, 'places': [
    {'id': 'city.ash', 'kind': 'city'}, {'id': 'hunt.road', 'kind': 'hunt'}, {'id': 'hunt.gone', 'kind': 'hunt'},
    {'id': 'boss.road', 'kind': 'boss'}, {'id': 'portal.raid', 'kind': 'dungeon'}, {'id': 'portal.roulettes', 'kind': 'portal'},
    {'id': 'portal.far', 'kind': 'portal'}, {'id': 'npc.banker', 'kind': 'npc', 'npc': 'Banker'}]}
MANIFEST = {'continents': [{'id': 'land', 'rect': [1000, 2000, 1039, 2039], 'z': 7}, {'id': 'sky', 'rect': [1100, 2000, 1109, 2009], 'z': 5}],
            'towns': [{'id': 1, 'name': 'Ash', 'temple': [1010, 2010, 7]}]}
CAMPAIGN = {'cities': [{'id': 'ash', 'name': 'Ash', 'temple': [1010, 2010, 7]}],
            'zones': [{'id': 'road', 'name': 'Road', 'start': [1020, 2020, 7], 'boss': {'name': 'First', 'at': [1030, 2030, 7]}},
                      {'id': 'throne', 'name': 'Throne', 'start': [1101, 2001, 5], 'boss': {'name': 'Last', 'at': [1105, 2005, 5]}}],
            'shops': [{'npc': 'Banker', 'city': 'ash', 'at': [1012, 2012, 7]}, {'npc': 'Smuggler', 'city': 'ash', 'at': [1013, 2012, 7]}],
            'npcs': [{'npc': 'Banker', 'city': 'ash', 'at': [1012, 2012, 7]}],
            'places': {'portal.court': {'spots': {'raid': [1015, 2015, 7], 'harvest': [1016, 2015, 7], 'far': [5000, 5000, 7]}},
                       'portal.roulettes': {'gate': [1017, 2015, 7], 'back': [1017, 2015, 8]}, 'tale.clue': [1003, 2003, 7]}}


class PublicMap(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.server, self.site = os.path.join(self.d, 'server'), os.path.join(self.d, 'site')
        self.world = os.path.join(self.server, 'data', 'world')
        os.makedirs(self.world)
        os.makedirs(self.site)
        self.atlas = os.path.join(self.d, 'atlas')
        T.make_atlas(self.atlas)
        os.makedirs(os.path.join(self.server, 'data', 'items'))
        T.make_items(os.path.join(self.server, 'data', 'items'))
        tiles = {(x, y, 7): dict(items=[T.GRASS]) for x in range(1000, 1040) for y in range(2000, 2040)}
        tiles.update({(x, y, 5): dict(items=[T.SAND]) for x in range(1100, 1110) for y in range(2000, 2010)})
        tiles.update({(x, y, 7): dict(items=[T.GRASS]) for x in range(1000, 1040) for y in range(3000, 3040)})     # a hunt's copy
        tiles[(40, 40, 9)] = dict(items=[T.GRASS])                                                               # an instance area
        with open(os.path.join(self.world, 'w.otbm'), 'wb') as f:
            f.write(T.town_bytes([(1, 'Ash', (1010, 2010, 7))], tiles))
        self.put('w.json', MANIFEST)
        self.put('w-campaign.json', CAMPAIGN)
        self.pointer = os.path.join(self.server, 'data', 'chaos_worldmap.json')

    def put(self, name, doc):
        with open(os.path.join(self.world, name), 'w') as f:
            json.dump(doc, f)

    def build(self, data=DATA, **kw):
        return P.build(self.server, self.site, self.pointer, data, swatches=self.atlas, levels=3, log=lambda s: None, **kw)

    def folders(self):
        return sorted(os.listdir(self.site))

    def test_only_what_the_public_may_see(self):
        state, doc = self.build()
        self.assertEqual(state, 'built')
        self.assertEqual(doc['bbox'], [1000, 2000, 1109, 2039])                 # no copy, no instance area
        self.assertEqual([f['z'] for f in doc['floors']], [5, 7])
        self.assertEqual(doc['towns'], [])
        self.assertEqual(doc['regions'], {'land': [1000, 2000, 1039, 2039, 7], 'sky': [1100, 2000, 1109, 2009, 5]})
        self.assertEqual(doc['places'], {'city.ash': [1010, 2010, 7], 'hunt.road': [1020, 2020, 7], 'boss.road': [1030, 2030, 7],
                                         'portal.raid': [1015, 2015, 7], 'portal.roulettes': [1017, 2015, 7], 'npc.banker@ash': [1012, 2012, 7]})
        with open(self.pointer) as f:
            text = f.read()
        self.assertEqual(json.loads(text), doc)
        folder = os.path.join(self.site, doc['url'])
        with open(os.path.join(folder, 'meta.json')) as f:
            public = f.read()
        for secret in ('throne', 'Last', 'Smuggler', 'tale', 'harvest', 'portal.far', self.d):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, public)
        self.assertRegex(doc['url'], r'^worldmap-[0-9a-f]{12}$')
        png = os.path.join(folder, '7', '2', '0', '0.png')
        self.assertEqual(T.px(png, 255, 255), (10, 200, 10, 255))
        self.assertEqual(os.stat(png).st_mode & 0o777, 0o644)
        self.assertEqual(os.stat(folder).st_mode & 0o777, 0o755)

    def test_same_world_is_not_drawn_again(self):
        _, doc = self.build()
        mark = os.path.join(self.site, doc['url'], 'mark')
        open(mark, 'w').close()
        more = copy.deepcopy(DATA)
        more['places'] = more['places'][:1]
        state, again = self.build(more)
        self.assertEqual((state, again['url'], list(again['places'])), ('current', doc['url'], ['city.ash']))      # the markers follow
        self.assertTrue(os.path.exists(mark))
        self.assertEqual(self.build(force=True)[0], 'built')
        self.assertFalse(os.path.exists(mark))

    def test_new_world_replaces_the_old_folder(self):
        _, doc = self.build()
        for n in ('botmap-' + 'a' * 32, 'revealmap', P.NEW + 'dead'):
            os.mkdir(os.path.join(self.site, n))
        land = copy.deepcopy(MANIFEST)
        land['continents'][0]['rect'] = [1000, 2000, 1020, 2020]
        self.put('w.json', land)
        state, new = self.build()
        self.assertEqual(state, 'built')
        self.assertNotEqual(new['url'], doc['url'])
        self.assertEqual(self.folders(), sorted(['botmap-' + 'a' * 32, 'revealmap', new['url']]))                 # only its own folders go
        self.assertNotIn('boss.road', new['places'])                                                              # off the drawn land

    def test_off_and_no_campaign_take_the_map_down(self):
        for change in ('off', 'none'):
            self.build()
            if change == 'none':
                os.remove(os.path.join(self.world, 'w-campaign.json'))
            self.assertEqual(self.build(dict(DATA, enabled=change != 'off')), (change, None))
            self.assertEqual(self.folders(), [])
            self.assertFalse(os.path.exists(self.pointer))

    def test_a_fault_leaves_the_map_in_use(self):
        _, doc = self.build()
        self.put('w.json', dict(MANIFEST, continents=[{'id': 'land', 'rect': [9000, 9000, 9001, 9001], 'z': 7}]))
        with self.assertRaises(P.G.TileError):
            self.build()
        self.assertEqual(self.folders(), [doc['url']])
        with open(self.pointer) as f:
            self.assertEqual(json.load(f), doc)

    def test_dry_run_writes_nothing(self):
        state, meta = self.build(dry=True)
        self.assertEqual((state, len(meta['floors']), self.folders(), os.path.exists(self.pointer)), ('dry-run', 2, [], False))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1] + ['PublicMap'], warnings='ignore')   # the map readers leave files to the garbage collector
