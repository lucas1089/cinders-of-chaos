#!/usr/bin/env python3
"""Tests of gen_rot_realms.py (O1170): the tests of gen_two_realms_test.py on the land of rot and the blighted crypt, and that this lot
left the two older realms alone. CI uses the fx venv (numpy, Pillow)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_rot_realms as R  # noqa: E402
import gen_two_realms as T  # noqa: E402
import gen_two_realms_test as old  # noqa: E402


class Rot(old.Realms):
    tool, rules, pieces = R, R.Z, 135
    again = ('rl_meat_dne', 'rl_ash_n', 'tc_edge_w', 'tc_acid', 'rl_rock_corner', 'tc_stud', 'rl_boils')
    edges = ('rl_meat', 'rl_ash', 'tc_cobble', 'tc_moss', 'tc_acid', 'tc_edge')
    floor, moving = 'tc_flags', 'tc_stud'

    def test_the_older_realms_keep_their_plan(self):
        """the rules are shared by a copy of the module: the abyss and the heaven still have their own plan, mark and scenes"""
        self.assertIsNot(R.Z, T)
        self.assertEqual({o['key'][:3] for o, _h in T.plan()}, {'ab_', 'as_'})
        self.assertNotEqual(R.Z.FROM, T.FROM)
        self.assertEqual({o['key'][:3] for o in self.objs.values()}, {'rl_', 'tc_'})

    def test_the_scenes_use_the_pieces(self):
        for name, (text, ground, things) in R.SCENES.items():
            grid = R.Z._rows(text)
            self.assertEqual(len({len(r) for r in grid}), 1, name)
            for key in set(ground.values()) | {k for k, _x, _y in things}:
                self.assertIn(key, self.objs, name)


if __name__ == '__main__':
    unittest.main(defaultTest='Rot')
