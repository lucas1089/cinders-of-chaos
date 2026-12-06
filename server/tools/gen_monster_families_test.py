"""Tests of gen_monster_families.py (O891): the word rules (no family from a word inside another word), the race and
look fallbacks, hand rows, the csv rules and the generated Lua, on synthetic names; the committed files pass."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_monster_families as G  # noqa: E402


class WordsTest(unittest.TestCase):
    def fam(self, name):
        return G.by_word(name)[0]

    def test_plain_words(self):
        self.assertEqual(self.fam('Skeleton'), 'undead')
        self.assertEqual(self.fam('Cave Spider'), 'insect')
        self.assertEqual(self.fam('Frost Dragon'), 'dragon')
        self.assertEqual(self.fam('Grave Ghost'), 'ghost')

    def test_no_word_inside_a_word(self):
        # moth in Behemoth, king in Choking, ember in Member: none of them is the family
        self.assertNotEqual(self.fam('Behemoth'), 'insect')
        self.assertNotEqual(self.fam('Gang Member'), 'fire')

    def test_family_order(self):
        # ghost comes before undead: a skeleton ghost is a ghost
        self.assertEqual(self.fam('Skeleton Ghost'), 'ghost')

    def test_no_rule(self):
        self.assertEqual(G.by_word('Qwzx'), (None, None))


class ProposeTest(unittest.TestCase):
    def test_race_look_and_hand(self):
        pool = [('Rat', 21), ('Qwzx', 21), ('Zzyq', 999), ('Hand Pick', 5)]
        files = {'Zzyq': 'fire', 'Hand Pick': ''}
        rows = {'hand pick': {'name': 'Hand Pick', 'family': 'golem', 'why': 'hand'}}
        names, out = G.propose(pool, files, rows)
        self.assertEqual(out['rat'][0], 'beast')
        self.assertEqual(out['qwzx'], ('beast', 'look:21'))
        self.assertEqual(out['zzyq'], ('fire', 'race:fire'))
        self.assertEqual(out['hand pick'], ('golem', 'hand'))


class ProblemsTest(unittest.TestCase):
    def test_rules(self):
        names = {'rat': 'Rat', 'bat': 'Bat'}
        rows = {'rat': {'name': 'Rat', 'family': 'beast', 'why': 'word:rat'},
                'gone': {'name': 'Gone', 'family': 'mars', 'why': ''}}
        errs = '\n'.join(G.problems(rows, names))
        self.assertIn('Bat: no row', errs)
        self.assertIn('Gone: row names no monster', errs)
        self.assertIn("family 'mars'", errs)
        self.assertIn('Gone: no why', errs)
        self.assertIn('family undead has no monster', errs)

    def test_lua_text(self):
        rows = {'rat': {'name': 'Rat', 'family': 'beast', 'why': 'w'}, 'a "b"': {'name': 'A "B"', 'family': 'beast', 'why': 'w'}}
        text = G.lua_text(rows)
        self.assertIn('\tbeast = {\n\t\t"a \\"b\\"",\n\t\t"rat",\n\t},', text)
        for fam in G.FAMILIES:
            self.assertIn('\t%s = {' % fam, text)

    def test_csv_round_trip(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, 'f.csv')
            rows = {'malgrath, the drowned crown': {'name': 'Malgrath, the Drowned Crown', 'family': 'undead', 'why': 'hand'}}
            G.write_rows(rows, p)
            self.assertEqual(G.read_rows(p), rows)
        finally:
            shutil.rmtree(d)


class CommittedTest(unittest.TestCase):
    def test_committed_files_pass(self):
        rows = G.read_rows()
        self.assertEqual(G.problems(rows, G.all_names()), [])
        self.assertEqual(G.read_text(G.LUA), G.lua_text(rows))


if __name__ == '__main__':
    unittest.main()
