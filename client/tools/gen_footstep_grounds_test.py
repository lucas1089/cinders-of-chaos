"""Tests of gen_footstep_grounds.py (O892): the word rules on synthetic rows, the range writer, the ground filter and the
committed table (the same text, no clash, the classes of footsteplogic.lua)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_footstep_grounds as M  # noqa: E402


def cls(name, **kw):
    r = {'name': name}
    r.update(kw)
    return M.classify(r)[0]


class RulesTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(cls('thick lush grass'), 'grass')
        self.assertEqual(cls('Dark wooden plank floor'), 'wood')
        self.assertEqual(cls('fine sand'), 'sand')
        self.assertEqual(cls('fresh snow'), 'snow')
        self.assertEqual(cls('shallow water over pebbles'), 'water')
        self.assertEqual(cls('swamp mud a'), 'mud')
        self.assertEqual(cls('temple marble floor'), 'marble')
        self.assertEqual(cls('ruined heaven sickly cloud a'), 'cloud')
        self.assertEqual(cls('cracked obsidian floor'), 'lavarock')
        self.assertEqual(cls('Weathered stone brick floor'), 'stone')
        self.assertEqual(cls('Mud2 (Market Stalls)'), 'mud')

    def test_first_word_wins(self):
        self.assertEqual(cls('Grass Dirt Patch'), 'grass')
        self.assertEqual(cls('Stone Mud'), 'stone')
        self.assertEqual(cls('Mud Grass'), 'mud')

    def test_phrases(self):
        self.assertEqual(cls('Stone Path Horizontal'), 'stone')
        self.assertEqual(cls('water rotten boardwalk a'), 'wood')
        self.assertEqual(cls('heaven realm cloud stone'), 'cloud')
        self.assertEqual(cls('heaven realm gold plate'), 'metal')
        self.assertEqual(cls('lava ash'), 'lavarock')
        self.assertEqual(cls('ash soil'), 'dirt')
        self.assertEqual(cls('mossy cobblestone floor'), 'stone')

    def test_family_and_default(self):
        self.assertEqual(cls('Floors R0C1 (Autumn Graveyard)', extra='family=autumn_graveyard|variant=1'), 'dirt')
        self.assertEqual(cls('Dark navy pit floor', biome='cursed,deepsea,cave'), 'sand')
        self.assertEqual(M.classify({'name': 'Inset rim frame 1'}), ('stone', 'default'))

    def test_ground_filter(self):
        self.assertTrue(M.is_ground({'otb_group': '1'}))
        self.assertTrue(M.is_ground({'kind': 'ground'}))
        self.assertTrue(M.is_ground({'flags': 'ground:100 notmoveable'}))
        self.assertFalse(M.is_ground({'otb_group': '0', 'kind': 'decor'}))

    def test_ranges(self):
        self.assertEqual(M.ranges([5, 1, 2, 3, 9]), ['{1, 3}', '5', '9'])
        self.assertEqual(M.ranges([]), [])

    def test_clash(self):
        _index, clash = M.index_of([(7, 'grass', '', 'a.csv'), (7, 'stone', '', 'b.csv')])
        self.assertEqual(len(clash), 1)


class CommittedTest(unittest.TestCase):
    def test_table(self):
        entries = M.read_tables()
        index, clash = M.index_of(entries)
        self.assertEqual(clash, [])
        self.assertGreater(len(index), 500)
        self.assertEqual(open(M.OUT, encoding='utf-8').read(), M.render(index))
        self.assertEqual(M.logic_classes(open(M.LOGIC, encoding='utf-8').read()), M.CLASSES)
        counts = M.counts(index)
        for c in M.CLASSES:
            self.assertGreater(counts[c], 0, c)
        self.assertEqual(index[33300], 'grass')
        self.assertEqual(index[45264], 'marble')


if __name__ == '__main__':
    unittest.main()
