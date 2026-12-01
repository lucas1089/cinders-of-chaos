#!/usr/bin/env python3
"""Tests of gen_editor_scenarios.py (O824): the concept table of the map editor's scenario panel.

    python3 -I server/tools/gen_editor_scenarios_test.py"""
import json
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
        kit_ids = {int(i) for g in kits.values() for i in g['ids']}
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
            self.assertEqual(G.main(['--out', out, '--check']), 1)
            self.assertEqual(G.main(['--out', out]), 0)
            self.assertEqual(G.main(['--out', out, '--check']), 0)
            with open(out, 'a', encoding='utf-8') as f:
                f.write(' ')
            self.assertEqual(G.main(['--out', out, '--check']), 1)
            with open(out, encoding='utf-8') as f:
                json.loads(f.read())


if __name__ == '__main__':
    unittest.main()
