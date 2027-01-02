#!/usr/bin/env python3
"""Tests of merge_brushes.py on a synthetic editor data folder: python3 -I mapeditor/tools/merge_brushes_test.py"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge_brushes as m  # noqa: E402

STOCK_BRUSHES = {
    'borders': {'1': [0, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]},
    'grounds': {'grass': {'zorder': 3500, 'lookid': 4526, 'items': [[4526, 100]], 'borders': [], 'friends': []}},
    'walls': {'w': {}}, 'doors': {}, 'doodads': {}, 'carpets': {}, 'tables': {},
}
STOCK_TILESETS = {'terrain': {'Nature': [4526]}, 'raw': {'Others2': [1]}, 'item': {'Tools': [2]}}
OURS_B = {
    'borders': {'cinders_moss': [0] + list(range(100, 112))},
    'grounds': {'cinders moss': {'zorder': 3600, 'lookid': 99, 'items': [[99, 100]],
                                 'borders': [{'align': 'outer', 'border': 'cinders_moss', 'to': '*'}],
                                 'friends': []}},
}
OURS_T = {'terrain': {'Cinders': [99]}, 'raw': {'Cinders objects': [200]}}


def write(d, name, obj):
    with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = os.path.join(self.tmp.name, 'data')
        self.frag = os.path.join(self.tmp.name, 'frag')
        os.makedirs(self.data)
        os.makedirs(self.frag)
        write(self.data, 'brushes.json', STOCK_BRUSHES)
        write(self.data, 'tilesets.json', STOCK_TILESETS)
        write(self.frag, 'cinders_brushes.json', OURS_B)
        write(self.frag, 'cinders_tilesets.json', OURS_T)

    def run_merge(self):
        return m.main([self.data, '--fragments', self.frag, '--kits', os.path.join(self.frag, 'decor_kits.json')])

    def read(self, name):
        with open(os.path.join(self.data, name), encoding='utf-8') as f:
            return json.load(f)

    def test_merge_keeps_stock_and_adds_ours(self):
        self.assertEqual(self.run_merge(), 0)
        b, t = self.read('brushes.json'), self.read('tilesets.json')
        self.assertEqual(b['grounds']['grass'], STOCK_BRUSHES['grounds']['grass'])
        self.assertEqual(b['borders']['1'], STOCK_BRUSHES['borders']['1'])
        self.assertEqual(b['grounds']['cinders moss'], OURS_B['grounds']['cinders moss'])
        self.assertEqual(b['borders']['cinders_moss'], OURS_B['borders']['cinders_moss'])
        for k in ('walls', 'doors', 'doodads', 'carpets', 'tables'):
            self.assertIn(k, b)
        self.assertEqual(t['terrain']['Nature'], [4526])
        self.assertEqual(t['terrain']['Cinders'], [99])
        self.assertEqual(t['raw']['Cinders objects'], [200])
        self.assertEqual(t['item'], {'Tools': [2]})

    def test_idempotent(self):
        self.run_merge()
        with open(os.path.join(self.data, 'brushes.json'), 'rb') as f:
            first = f.read()
        self.run_merge()
        with open(os.path.join(self.data, 'brushes.json'), 'rb') as f:
            self.assertEqual(f.read(), first)

    def test_a_new_run_replaces_our_old_entries(self):
        self.run_merge()
        new = json.loads(json.dumps(OURS_B))
        new['grounds']['cinders moss']['zorder'] = 3700
        write(self.frag, 'cinders_brushes.json', new)
        self.run_merge()
        self.assertEqual(self.read('brushes.json')['grounds']['cinders moss']['zorder'], 3700)

    def test_refuses_a_stock_ground_item(self):
        bad = json.loads(json.dumps(OURS_B))
        bad['grounds']['cinders moss']['items'] = [[4526, 100]]
        write(self.frag, 'cinders_brushes.json', bad)
        with self.assertRaises(SystemExit) as e:
            self.run_merge()
        self.assertIn('stock ground', str(e.exception))
        self.assertNotIn('cinders moss', self.read('brushes.json')['grounds'])

    def test_refuses_a_stock_key(self):
        bad = json.loads(json.dumps(OURS_B))
        bad['borders']['1'] = bad['borders'].pop('cinders_moss')
        bad['grounds']['cinders moss']['borders'][0]['border'] = '1'
        write(self.frag, 'cinders_brushes.json', bad)
        with self.assertRaises(SystemExit):
            self.run_merge()

    def test_missing_file(self):
        os.remove(os.path.join(self.data, 'tilesets.json'))
        with self.assertRaises(SystemExit):
            self.run_merge()

    def test_real_fragments_merge_into_a_stock_like_folder(self):
        self.assertEqual(m.main([self.data]), 0)
        b = self.read('brushes.json')
        self.assertEqual(sum(1 for n in b['grounds'] if n.startswith('cinders ')), 83)   # 12 art grounds (O514), 17 nature (O880), 6 sky kit (O885), 4 crypt kit (O886), 4 pack tiles (O910), 6 ruined heaven (O857), 9 heaven (O863), 9 abyss and astral heaven (O1121), 7 rot and blighted crypt (O1170), 9 community grounds (O1357)
        # the scenario panel's concept table (O824) is copied as it is
        with open(os.path.join(m.FRAGMENTS, 'cinders_scenarios.json'), encoding='utf-8') as f:
            want = f.read()
        out = os.path.join(self.data, 'cinders', 'cinders_scenarios.json')
        with open(out, encoding='utf-8') as f:
            self.assertEqual(f.read(), want)
        self.assertEqual(m.main([self.data]), 0)  # idempotent
        with open(out, encoding='utf-8') as f:
            self.assertEqual(f.read(), want)
        # the rule tools' files (O839): the auto rules, the sketch palette and the planner's decoration kits
        for src, name in ((os.path.join(m.FRAGMENTS, 'cinders_autorules.json'), 'cinders_autorules.json'),
                          (os.path.join(m.FRAGMENTS, 'cinders_sketch.json'), 'cinders_sketch.json'),
                          (m.KITS, 'decor_kits.json'),
                          (os.path.join(m.FRAGMENTS, 'cinders_waterfalls.json'), 'cinders_waterfalls.json')):
            with open(src, encoding='utf-8') as f, open(os.path.join(self.data, 'cinders', name), encoding='utf-8') as g:
                self.assertEqual(g.read(), f.read(), name)

    def test_rule_files(self):
        # none there: skipped, no cinders folder
        self.assertEqual(self.run_merge(), 0)
        self.assertFalse(os.path.exists(os.path.join(self.data, 'cinders')))
        rules = {'schema': 'cinders-autorules/1', 'groups': [{'name': 'g', 'rules': []}]}
        sketch = {'schema': 'cinders-sketch/1', 'colours': [{'colour': '#112233', 'brush': 'cinders moss'}]}
        kits = {'kits': {'crypt': {'hung': [1]}}, 'groups': {}}
        falls = {'schema': 'cinders-waterfalls/1', 'sets': [{'key': 'classic'}]}
        write(self.frag, 'cinders_waterfalls.json', falls)
        write(self.frag, 'cinders_autorules.json', rules)
        write(self.frag, 'cinders_sketch.json', sketch)
        write(self.frag, 'decor_kits.json', kits)
        self.assertEqual(self.run_merge(), 0)
        for name, want in (('cinders_autorules.json', rules), ('cinders_sketch.json', sketch),
                           ('decor_kits.json', kits), ('cinders_waterfalls.json', falls)):
            with open(os.path.join(self.data, 'cinders', name), encoding='utf-8') as f:
                text = f.read()
            with open(os.path.join(self.frag, name), encoding='utf-8') as f:
                self.assertEqual(text, f.read(), name)  # copied as it is
            self.assertEqual(json.loads(text), want)
        self.assertEqual(self.run_merge(), 0)  # idempotent
        # a bad file stops the run before anything is written
        before = self.read('brushes.json')
        write(self.data, 'brushes.json', STOCK_BRUSHES)
        for name, bad in (('cinders_autorules.json', {'schema': 'x', 'groups': []}),
                          ('cinders_sketch.json', {'schema': 'cinders-sketch/1', 'colours': []}),
                          ('decor_kits.json', {'kits': {}}),
                          ('cinders_waterfalls.json', {'schema': 'cinders-waterfalls/1', 'sets': []})):
            good = json.load(open(os.path.join(self.frag, name), encoding='utf-8'))
            write(self.frag, name, bad)
            with self.assertRaises(SystemExit):
                self.run_merge()
            self.assertEqual(self.read('brushes.json'), STOCK_BRUSHES, name)
            write(self.frag, name, good)
        self.assertEqual(self.run_merge(), 0)
        self.assertEqual(self.read('brushes.json'), before)

    def test_scenarios_optional_and_checked(self):
        self.assertEqual(self.run_merge(), 0)
        self.assertFalse(os.path.exists(os.path.join(self.data, 'cinders')))
        write(self.frag, 'cinders_scenarios.json', {'concepts': []})
        with self.assertRaises(SystemExit):
            self.run_merge()

    def test_theme_palettes(self):
        # no themes file: no theme palette, nothing else changes
        self.assertEqual(self.run_merge(), 0)
        self.assertNotIn('collection', self.read('tilesets.json'))
        write(self.frag, 'cinders_themes.json', {'collection': {'Cinders theme: area a': [1, 2],
                                                                 'Cinders theme: kit b': [3]}})
        self.assertEqual(self.run_merge(), 0)
        t = self.read('tilesets.json')
        self.assertEqual(t['collection'], {'Cinders theme: area a': [1, 2], 'Cinders theme: kit b': [3]})
        self.assertEqual(t['terrain']['Nature'], [4526])
        # a theme gone from the table leaves no stale palette; a stock collection stays
        t['collection']['Stock set'] = [7]
        write(self.data, 'tilesets.json', t)
        write(self.frag, 'cinders_themes.json', {'collection': {'Cinders theme: area a': [1]}})
        self.assertEqual(self.run_merge(), 0)
        self.assertEqual(self.read('tilesets.json')['collection'], {'Stock set': [7], 'Cinders theme: area a': [1]})
        # refusals: a name without the prefix, ids that are not server ids
        for bad in ({'collection': {'Mine': [1]}}, {'collection': {'Cinders theme: x': ['a']}}, {'collection': [1]}):
            write(self.frag, 'cinders_themes.json', bad)
            with self.assertRaises(SystemExit):
                self.run_merge()

    def test_real_theme_palettes(self):
        self.assertEqual(m.main([self.data]), 0)
        with open(os.path.join(m.FRAGMENTS, 'cinders_themes.json'), encoding='utf-8') as f:
            want = json.load(f)
        t = self.read('tilesets.json')
        for cat, palettes in want.items():
            for name, ids in palettes.items():
                self.assertEqual(t[cat][name], ids)


if __name__ == '__main__':
    unittest.main()
