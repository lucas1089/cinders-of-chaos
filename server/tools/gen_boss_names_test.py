"""Tests of gen_boss_names.py (O1045): the bosses it collects from the monster files and the boss configs (ours only,
stock names left out), the csv rules (a row per boss, no stray row, no two bosses with one pt-BR name, plain text, sorted)
and both generated Lua tables; the committed files pass."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_boss_names as G  # noqa: E402


def row(name, pt, why='test'):
    return {'name': name, 'pt': pt, 'why': why}


class CollectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bosses = G.collect()

    def test_monster_files_with_the_boss_flag(self):
        for name in ('the well ghoul', 'malgrath, the drowned crown', 'ascended malgrath', 'fallen seraph'):
            self.assertIn(name, self.bosses)

    def test_config_bosses_of_ours(self):
        # a base monster we renamed (boss spawns), an invasion title, a Trial guardian, the main quest boss, a rift theme
        for name in ('moloveth', 'ironbrow the gorer', 'tithe collector', 'vael ashmourn', 'crypt dreadknight', 'talath'):
            self.assertIn(name, self.bosses)

    def test_stock_names_left_alone(self):
        for name in ('apocalypse', 'prince skeletal', 'orc warlord', 'mad mage'):
            self.assertNotIn(name, self.bosses)

    def test_not_bosses(self):
        self.assertNotIn('treasure goblin', self.bosses)


class RowsTest(unittest.TestCase):
    bosses = {'the well ghoul': ('The Well Ghoul', 'monster file'), 'grael': ('Grael', 'monster file')}

    def test_complete(self):
        rows = [row('Grael', 'Grael'), row('The Well Ghoul', 'O Carniçal do Poço')]
        self.assertEqual(G.problems(rows, self.bosses), [])

    def test_missing_row(self):
        errs = G.problems([row('Grael', 'Grael')], self.bosses)
        self.assertTrue(any('The Well Ghoul' in e and 'no row' in e for e in errs), errs)

    def test_stray_row(self):
        rows = [row('Grael', 'Grael'), row('Rat', 'Rato'), row('The Well Ghoul', 'O Carniçal do Poço')]
        self.assertTrue(any('Rat is not a boss' in e for e in G.problems(rows, self.bosses)))

    def test_two_bosses_one_name(self):
        rows = [row('Grael', 'O Carniçal do Poço'), row('The Well Ghoul', 'O Carniçal do Poço')]
        self.assertTrue(any('two bosses would read the same' in e for e in G.problems(rows, self.bosses)))

    def test_dash_and_quote(self):
        for bad in ('O Carniçal — do Poço', 'O "Carniçal"'):
            rows = [row('Grael', 'Grael'), row('The Well Ghoul', bad)]
            self.assertTrue(any('dash, quote' in e for e in G.problems(rows, self.bosses)), bad)

    def test_empty_fields_and_order(self):
        self.assertTrue(G.problems([row('Grael', '')], self.bosses))
        rows = [row('The Well Ghoul', 'O Carniçal do Poço'), row('Grael', 'Grael')]
        self.assertIn('the rows are not sorted by name (lower case)', G.problems(rows, self.bosses))

    def test_render(self):
        rows = [row('Grael', 'Grael'), row('The Well Ghoul', 'O Carniçal do Poço')]
        srv = G.render_server(rows)
        cli = G.render_client(rows)
        self.assertIn('\t["the well ghoul"] = "O Carniçal do Poço",', srv)
        self.assertTrue(srv.rstrip().endswith('}'))
        self.assertIn('ChaosBossNames = {', cli)
        self.assertIn('  ["grael"] = "Grael",', cli)


class CommittedTest(unittest.TestCase):
    def test_committed_files_pass(self):
        self.assertEqual(G.main(['--check']), 0)

    def test_the_well_ghoul(self):
        rows = {r['name']: r['pt'] for r in G.read_rows()}
        self.assertEqual(rows['The Well Ghoul'], 'O Carniçal do Poço')
        self.assertEqual(rows['Malgrath, the Drowned Crown'], 'Malgrath, a Coroa Afogada')


if __name__ == '__main__':
    unittest.main()
