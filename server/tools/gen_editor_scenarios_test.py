#!/usr/bin/env python3
"""Tests of gen_editor_scenarios.py (O824): the concept table of the map editor's scenario panel.

    python3 -I server/tools/gen_editor_scenarios_test.py"""
import json
import re
import os
import sys
import tempfile
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_editor_scenarios as G  # noqa: E402

# the words the owner's request names, in English and pt-BR (accents as typed)
REQUIRED = {
    'cave': ['cave', 'caverna'], 'forest': ['forest', 'floresta'], 'desert': ['desert', 'deserto'],
    'swamp': ['swamp', 'pântano', 'mire'], 'lava': ['lava'], 'snow': ['snow', 'neve'],
    'grass': ['grass', 'grama', 'plains'], 'road': ['road', 'estrada', 'caminho', 'path'],
    'river': ['river', 'rio'], 'water': ['water', 'água'], 'ruins': ['ruins', 'ruínas'],
    'mountain': ['mountain', 'montanha'], 'beach': ['beach', 'praia'],
}


def fold(word):
    """the core's normalise(): lower case, accents dropped"""
    return ''.join(c for c in unicodedata.normalize('NFD', word.lower()) if unicodedata.category(c) != 'Mn')


def concept_of(data, word):
    """the core's conceptForWord(): the word, then without a plural s / es"""
    forms = [fold(word)]
    if len(forms[0]) > 3 and forms[0].endswith('s'):
        forms.append(forms[0][:-1])
    if len(forms[0]) > 4 and forms[0].endswith('es'):
        forms.append(forms[0][:-2])
    for form in forms:
        for c in data['concepts']:
            if any(fold(w) == form for w in c['words']):
                return c['key']
    return None


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = G.build()

    def test_committed_file_is_current(self):
        with open(G.OUT, encoding='utf-8') as f:
            self.assertEqual(f.read(), G.render(self.data))

    def test_required_words(self):
        for key, words in REQUIRED.items():
            for w in words:
                self.assertEqual(concept_of(self.data, w), key, w)
        # plurals as a prompt types them
        self.assertEqual(concept_of(self.data, 'cavernas'), 'cave')
        self.assertEqual(concept_of(self.data, 'florestas'), 'forest')

    def test_no_word_twice_and_no_joiner_clash(self):
        seen = {}
        for c in self.data['concepts']:
            for w in c['words']:
                f = fold(w)
                self.assertNotIn(f, seen, w)
                self.assertNotIn(f, self.data['joiners'])
                self.assertNotIn(f, self.data['stopwords'])
                seen[f] = c['key']
        for j in ('with', 'com', 'and', 'e'):
            self.assertIn(j, self.data['joiners'])

    def test_grounds_and_decor_come_from_our_tables(self):
        brushes = G.read_brush_grounds()
        areagen = G.read_areagen()
        kits = G.read_kits()
        trees = G.read_trees()
        tree_ids = {i for ids in trees.values() for i in ids}
        kit_ids = {int(i) for g in kits.values() for i in g['ids']} | {i for i, _block in G.read_pieces().values()}
        for c in self.data['concepts']:
            src, name = c['source'].split(':', 1)
            table = {'brush': brushes, 'family': areagen['families'], 'water': areagen['water']}[src]
            self.assertEqual(c['grounds'], table[name], c['key'])
            self.assertIn(c['role'], ('area', 'path', 'water', 'river'))
            self.assertTrue(c['grounds'])
            for g in c['decor']:
                self.assertTrue(0 < g['density'] <= 0.2, g)
                for i, w in g['items']:
                    self.assertTrue(i in kit_ids or i in tree_ids, (c['key'], i))
                    self.assertEqual(w, 1)
        keys = {c['key']: c for c in self.data['concepts']}
        self.assertEqual(keys['cave']['grounds'][0], [351, 6])
        self.assertEqual(keys['water']['grounds'], [[36456, 1]])
        self.assertEqual(keys['road']['role'], 'path')
        self.assertEqual(keys['river']['role'], 'river')
        # the water and the paths carry no decoration, trees block
        for k in ('water', 'river', 'road', 'lava', 'mountain'):
            self.assertEqual(keys[k]['decor'], [])
        self.assertTrue(all(g['block'] for g in keys['forest']['decor'] if g['name'].startswith('trees:')))

    def test_shore_and_below(self):
        shore = self.data['shore']
        self.assertEqual(len(shore), 19)
        for name in ('n', 'e', 's', 'w', 'ne', 'nw', 'se', 'sw', 'in_ns', 'in_ew', 'in_nsew', 'in_nse', 'in_ne'):
            self.assertIn(name, shore)
        self.assertEqual(shore['n'], 36495)
        keys = [c['key'] for c in self.data['concepts']]
        for k in (self.data['below']['open'], self.data['below']['solid'], self.data['pathBase']):
            self.assertIn(k, keys)
        self.assertEqual((self.data['below']['scale'], self.data['below']['smooth']), (7, 4))  # the cave preset

    def test_lua_reader(self):
        text = ('local C = {\n water = {\n  families = {\n   wd = {z = 1, grounds = {{9, 1}}}\n  },\n'
                '  shore = {n = 5, in_ns = 6}\n },\n families = {\n  a = {z = 2, grounds = {{1, 3}, {2, 1}}},\n'
                '  b = {z = 3, grounds = {{"named", 1}}}\n }\n}\n')
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'c.lua')
            with open(p, 'w', encoding='utf-8') as f:
                f.write(text)
            out = G.read_areagen(p)
        self.assertEqual(out['families'], {'a': [[1, 3], [2, 1]]})  # a named ground is not an id: skipped
        self.assertEqual(out['water'], {'wd': [[9, 1]]})
        self.assertEqual(out['shore'], {'n': 5, 'in_ns': 6})

    def test_refusals(self):
        with self.assertRaises(ValueError):
            G.build(brushes={})
        trees = G.read_trees()
        trees.pop('palm')
        with self.assertRaises(ValueError):
            G.build(trees=trees)

    def test_check_mode(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 's.json')
            th = os.path.join(d, 't.json')
            self.assertEqual(G.main(['--out', out, '--themes-out', th, '--check']), 1)
            self.assertEqual(G.main(['--out', out, '--themes-out', th]), 0)
            self.assertEqual(G.main(['--out', out, '--themes-out', th, '--check']), 0)
            with open(th, 'a', encoding='utf-8') as f:
                f.write(' ')
            self.assertEqual(G.main(['--out', out, '--themes-out', th, '--check']), 1)
            self.assertEqual(G.main(['--out', out, '--themes-out', th]), 0)
            with open(out, 'a', encoding='utf-8') as f:
                f.write(' ')
            self.assertEqual(G.main(['--out', out, '--themes-out', th, '--check']), 1)
            with open(out, encoding='utf-8') as f:
                json.loads(f.read())


class Hunts(unittest.TestCase):
    """the full hunt section (O845): themes, recipes, monsters of the bounty pool"""

    @classmethod
    def setUpClass(cls):
        cls.data = G.build()
        cls.hunts = cls.data['hunts']

    def test_themes_and_recipes(self):
        keys = {c['key'] for c in self.data['concepts']}
        self.assertEqual({t['key'] for t in self.hunts['themes']},
                         {'dragon', 'volcano', 'ice', 'desert', 'forest', 'undead', 'swamp', 'orc'})
        self.assertEqual([r['key'] for r in self.hunts['recipes']],
                         ['ridge', 'jagged', 'flat', 'twin', 'crater', 'ramps', 'stairs', 'cave', 'dense', 'lake',
                          'boss'])
        self.assertIn('caca', self.hunts['words'])
        self.assertIn('nivel', self.hunts['levelWords'])
        self.assertEqual(self.hunts['stairs'], {'north': 3687, 'west': 3688, 'top': 411})
        self.assertEqual(self.hunts['rock'], 'mountain')
        for t in self.hunts['themes']:
            for k in t['base'] + [t['top'], t['tunnel'], t['liquid']]:
                self.assertIn(k, keys, t['key'])
            self.assertTrue(t['decor'] and t['caveDecor'] and t['topDecor'], t['key'])

    def test_monsters_come_from_the_pool(self):
        pool = dict(G.read_pool())
        for t in self.hunts['themes']:
            self.assertGreaterEqual(len(t['monsters']), 2, t['key'])
            self.assertLessEqual(len(t['monsters']), G.HUNT_MONSTERS, t['key'])
            levels = [m['level'] for m in t['monsters']]
            self.assertEqual(levels, sorted(levels), t['key'])
            for m in t['monsters']:
                self.assertEqual(pool.get(m['name']), m['level'], m['name'])
        dragon = next(t for t in self.hunts['themes'] if t['key'] == 'dragon')
        self.assertTrue(all(re.search(r'\b(Dragon|Drake|Wyrm)', m['name']) for m in dragon['monsters']))

    def test_monster_menu_is_the_whole_pool(self):
        pool = G.read_pool()
        menu = self.hunts['monsters']
        self.assertEqual(len(menu), len(set(pool)))
        self.assertEqual({(m['name'], m['level']) for m in menu}, set(pool))
        self.assertEqual([m['level'] for m in menu], sorted(m['level'] for m in menu))

    def test_decor_comes_from_the_kits(self):
        kits = G.read_kits()
        for t in self.hunts['themes']:
            for part in ('decor', 'caveDecor', 'topDecor'):
                for g in t[part]:
                    self.assertEqual([i for i, _w in g['items']], [int(i) for i in kits[g['name']]['ids']])
                    self.assertEqual(g['block'], bool(kits[g['name']]['block']))

    def test_theme_monsters_spread(self):
        pool = [('M%d Dragon' % i, i) for i in range(1, 101)] + [('Rat', 4)]
        got = G.theme_monsters(['Dragon'], pool, limit=5)
        self.assertEqual([m['level'] for m in got], [1, 26, 51, 75, 100])
        self.assertEqual(G.theme_monsters(['Rat'], pool), [{'name': 'Rat', 'level': 4}])

    def test_refusals(self):
        kits = G.read_kits()
        keys = {c['key'] for c in self.data['concepts']}
        with self.assertRaises(ValueError):
            G.build_hunts(kits, [('Rat', 4)], keys)          # a theme without monsters
        pool = G.read_pool()
        with self.assertRaises(ValueError):
            G.build_hunts({}, pool, keys)                    # a decor group missing
        with self.assertRaises(ValueError):
            G.build_hunts(kits, pool, keys - {'lava'})        # a concept missing
        old = G.RECIPES
        try:
            G.RECIPES = old + [{'key': 'x', 'words': ['dragon'], 'chip': '+x'}]
            with self.assertRaises(ValueError):
                G.build_hunts(kits, pool, keys)              # a word twice
        finally:
            G.RECIPES = old

    def test_pool_reader(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'pool.lua')
            with open(p, 'w', encoding='utf-8') as f:
                f.write('return {\n\thunt = {\n\t\t{name = "Rat", level = 4, exp = 5},\n'
                        '\t\t{name = "Old Dragon", level = 300, exp = 9},\n\t},\n'
                        '\tbosses = {\n\t\t{name = "Big", level = 900},\n\t},\n}\n')
            self.assertEqual(G.read_pool(p), [('Rat', 4), ('Old Dragon', 300)])


class Themes(unittest.TestCase):
    """the theme palettes (O836): cinders_themes.json in the editor's tilesets format"""

    @classmethod
    def setUpClass(cls):
        cls.data = G.build_themes()
        cls.palettes = cls.data[G.THEME_CATEGORY]

    def test_committed_file_is_current(self):
        with open(G.THEMES_OUT, encoding='utf-8') as f:
            self.assertEqual(f.read(), G.render(self.data))

    def test_one_palette_per_area_theme_and_kit(self):
        themes = G.read_area_themes()
        kits, _ = G.read_kit_table()
        names = set(self.palettes)
        self.assertEqual(list(self.data), [G.THEME_CATEGORY])
        for t in themes:
            self.assertIn(G.THEME_PREFIX + 'area ' + t, names)
        for k in kits:
            self.assertIn(G.THEME_PREFIX + 'kit ' + k, names)
        self.assertIn(G.THEME_PREFIX + 'area grounds', names)
        self.assertEqual(len(names), len(themes) + len(kits) + 1)
        for name, ids in self.palettes.items():
            self.assertTrue(name.startswith(G.THEME_PREFIX), name)
            self.assertGreaterEqual(len(ids), 2, name)
            self.assertLessEqual(len(ids), G.THEME_LIMIT, name)
            self.assertEqual(len(ids), len(set(ids)), name + ': an id twice')
            self.assertTrue(all(isinstance(i, int) and 0 < i < 65536 for i in ids), name)

    def test_ids_come_from_the_tables(self):
        areagen = G.read_areagen()
        kits, groups = G.read_kit_table()
        family_ids = {i for g in areagen['families'].values() for i, _ in g}
        for name, t in G.read_area_themes().items():
            ids = self.palettes[G.THEME_PREFIX + 'area ' + name]
            n = len(t['families'])
            # the grounds first, each the top ground of its family, then the theme's items
            self.assertTrue(set(ids[:n]) <= family_ids, name)
            self.assertTrue(set(ids[n:]) <= set(t['items']), name)
        for name in kits:
            ids = self.palettes[G.THEME_PREFIX + 'kit ' + name]
            known = {int(i) for g in groups.values() for i in g['ids']}
            self.assertTrue(set(ids) <= known, name)

    def test_dark_variant_left_out(self):
        text = ('local C = {\n themes = {\n  -- a test theme\n  t1 = {\n   floor = "a", rock = "b",\n'
                '   patches = {{family = "c", share = 0.1, radius = {2, 3}}},\n'
                '   decor = {share = 0.1, scatter = {{11, 4}, {12, 1}},\n'
                '    clusters = {{per1000 = 5, size = {3, 6}, radius = 2, items = {{13, 2}, {11, 1}}}}},\n'
                '   lights = {per100 = 2, spacing = 6, items = {{14, 3}}},\n'
                '   dark = {patches = {{family = "z", share = 0.1}}, decor = {scatter = {{99, 9}, {"named", 1}}}}\n'
                '  },\n  t2 = {floor = "a", decor = {scatter = {{15, 1}}}}\n }\n}\n')
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'c.lua')
            with open(p, 'w', encoding='utf-8') as f:
                f.write(text)
            out = G.read_area_themes(p)
        self.assertEqual(sorted(out), ['t1', 't2'])
        self.assertEqual(out['t1']['families'], ['a', 'b', 'c'])
        # sizes and radii are not items; the dark block's ids are not read
        self.assertEqual(out['t1']['items'], {11: 5, 12: 1, 13: 2, 14: 3})
        areagen = {'families': {'a': [[1, 1], [2, 5]], 'b': [[3, 1]], 'c': [[4, 1]]}}
        pal = G.build_themes(areagen=areagen, area_themes=out, kits=({}, {}))[G.THEME_CATEGORY]
        self.assertEqual(pal[G.THEME_PREFIX + 'area t1'], [2, 3, 4, 11, 14, 13, 12])
        self.assertEqual(pal[G.THEME_PREFIX + 'area t2'], [2, 15])

    def test_kit_order_and_refusals(self):
        kits = {'k': {'floor': [['g1', 1], ['g2', 3]], 'hall': {'pillar': ['g3']}, 'rates': {'floor': 0.2}}}
        groups = {'g1': {'ids': [7, 8]}, 'g2': {'ids': [5, 6]}, 'g3': {'ids': [9, 5]}}
        areagen = {'families': {'a': [[1, 1]]}}
        pal = G.build_themes(areagen=areagen, area_themes={}, kits=(kits, groups))[G.THEME_CATEGORY]
        self.assertEqual(pal[G.THEME_PREFIX + 'kit k'], [5, 6, 7, 8, 9])  # g2 (3), then g1 and g3 (1) by name
        with self.assertRaises(ValueError):
            G.build_themes(areagen=areagen, area_themes={}, kits=({'k': {'floor': [['nope', 1]]}}, groups))
        with self.assertRaises(ValueError):
            G.build_themes(areagen=areagen, area_themes={'t': {'families': ['missing'], 'items': {1: 1}}},
                           kits=({}, {}))


if __name__ == '__main__':
    unittest.main()
