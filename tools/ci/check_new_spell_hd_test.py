#!/usr/bin/env python3
"""The rules of check_new_spell_hd.py on small data, and the closed list of shared ids. No Lua, no pair."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_new_spell_hd as c  # noqa: E402

FIGURE, SUPPORT, SPLASH, OLD = ('e', 9000), ('m', 116), ('e', 10), ('e', 700)
NAMES = {1: 'Old Spell', 256: 'New Spell', 257: 'Second Spell'}
SHARED = {SPLASH: ('the hit area', {256})}
CASTS = {1: {OLD, SPLASH}, 256: {FIGURE, SUPPORT, SPLASH}, 257: {FIGURE}}

# the ids agreed on 2026-12-22, each sent by the old game too: SHARED may lose rows, never gain one
AGREED = ({('e', i) for i in (1, 3, 4, 10, 12, 13, 14, 15, 18, 21, 37, 40, 44, 389, 415, 452, 482, 530, 798, 3036)}
          | {('e', i) for i in (*range(492, 500), *range(508, 516))} | {('m', i) for i in (129, 136, 153, 173, 175, 180, 181)})


class Rules(unittest.TestCase):
    def cast(self, hd, casts=CASTS, shared=SHARED):
        return c.cast_errors(casts, hd, NAMES, shared)

    def test_clean(self):
        hd = {SPLASH, OLD}
        self.assertEqual(self.cast(hd), [])
        self.assertEqual(c.figure_errors({FIGURE: 'nsf_x'}, hd), [])
        self.assertEqual(c.old_errors(CASTS, hd, {SUPPORT: ('keep', c.REASON)}, {}, 2, {OLD}), [])

    def test_a_figure_back_in_the_map_fails(self):
        hd = {SPLASH, OLD, FIGURE}
        self.assertEqual(len(c.figure_errors({FIGURE: 'nsf_x'}, hd)), 1)
        self.assertEqual(self.cast(hd), ['New Spell (256) sends effect 9000, drawn in HD',
                                         'Second Spell (257) sends effect 9000, drawn in HD'])

    def test_a_support_missile_back_in_the_map_fails(self):
        self.assertEqual(self.cast({SPLASH, OLD, SUPPORT}), ['New Spell (256) sends missile 116, drawn in HD'])

    def test_a_shared_id_covers_only_its_spells(self):
        casts = dict(CASTS)
        casts[257] = {SPLASH}
        self.assertEqual(self.cast({SPLASH, OLD}, casts), ['Second Spell (257) sends effect 10, drawn in HD'])

    def test_a_stale_shared_row_fails(self):
        self.assertIn('no longer sent', self.cast({SPLASH, OLD}, {256: {FIGURE}})[0])
        self.assertIn('not in the HD map', self.cast({OLD})[0])

    def test_a_silent_spell_fails(self):
        casts = dict(CASTS)
        casts[257] = set()
        self.assertEqual(self.cast({SPLASH}, casts), ['Second Spell (257) sends nothing in the probe: it is not checked'])

    def test_old_effects_stay(self):
        hd = {SPLASH, OLD}
        self.assertIn('must stay HD', c.old_errors(CASTS, hd, {OLD: ('keep', c.REASON)}, {}, 2, set())[0])
        self.assertIn('under 2', c.old_errors(CASTS, {SPLASH}, {}, {}, 2, set())[0])
        self.assertEqual(c.old_errors(CASTS, {SPLASH, FIGURE}, {}, {}, 2, {OLD}), ['effect 700 of the old spells lost its HD sheet'])

    def test_a_row_kept_for_nobody_fails(self):
        table = {('m', 118): ('keep', c.REASON)}
        self.assertIn('none sends it', c.old_errors(CASTS, set(), table, {}, 0, set())[0])
        self.assertEqual(c.old_errors(CASTS, set(), table, {('m', 118): 'nsf_x'}, 0, set()), [])

    def test_the_engine_list_is_closed(self):
        self.assertEqual(c.engine_errors({801, 9}, {('e', 801)}, {801: 'fire'}), [])
        self.assertEqual(len(c.engine_errors({801}, {('e', 801)}, {})), 1)

    def test_the_one_byte_list_is_closed(self):
        hd = {('m', 36)}
        self.assertEqual(c.narrow_errors({36: {256}, 40: {257}}, hd, {36: {256}}), [])
        self.assertIn('[257] send missile 36', c.narrow_errors({36: {256, 257}}, hd, {36: {256}})[0])
        self.assertIn('no longer', c.narrow_errors({36: {256}}, set(), {36: {256}})[0])
        self.assertLessEqual(set(c.NARROW), {4, 5, 29, 31, 36})
        self.assertEqual(len(set().union(*c.NARROW.values())), 21)

    def test_ranges(self):
        self.assertEqual(c.ranges({1, 3, 4, 5}), '1 3-5')
        self.assertEqual(c.unranges('1 3-5'), {1, 3, 4, 5})

    def test_map_and_table_agree(self):
        table = {OLD: ('fire_burst', 'auto'), FIGURE: ('keep', c.REASON)}
        self.assertEqual(c.table_errors(table, {OLD}), [])
        self.assertEqual(len(c.table_errors(table, {OLD, FIGURE})), 1)
        self.assertEqual(len(c.table_errors(table, set())), 1)

    def test_scene_lines(self):
        self.assertEqual(c.sent(['SEND\te\t9', 'SEND\tm\t173', 'LATER\te\t40', 'ENG\t801', 'COND\tfire', '']),
                         {('e', 9), ('m', 173), ('e', 40)})

    def test_a_run_that_is_no_measure_fails(self):
        self.assertEqual(c.faults(['TABLE\t31', 'SCENE\t9']), [])
        self.assertEqual(c.faults(['TABLE\t31', 'ERR\tevent: x', 'SCENE\t9']), ['event: x'])
        self.assertEqual(len(c.faults(['TABLE\t0', 'SCENE\t0'])), 2)
        self.assertEqual(len(c.faults([''])), 2)

    def test_id_table_reader(self):
        text = ('X = {\n\tpair = 121,\n\teffects = {\n\t\tnsf_a = {id = 5, dx = 1},\n\t},\n\theads = {\n\t\tnsf_b = {src = "s",\n'
                '\t\t\tn = {id = 6, dx = 2},\n\t\t\tne = {id = 7, dx = 2},\n\t\t},\n\t},\n\tmissiles = {\n\t\tnsf_c = {id = 8, fb = 5},\n\t},\n}\n')
        self.assertEqual(c.read_figures(text), {('e', 5): 'nsf_a', ('e', 6): 'nsf_b n', ('e', 7): 'nsf_b ne', ('m', 8): 'nsf_c'})


class Committed(unittest.TestCase):
    def test_shared_is_closed(self):
        self.assertLessEqual(set(c.SHARED), AGREED)
        for key, (why, spells) in c.SHARED.items():
            self.assertTrue(why and spells and all(c.is_new(i) for i in spells), key)

    def test_the_paths_the_review_named(self):
        # after the server's missile table, a wolf far away, the plain energy hit swapped, a basic attack under the buff
        for key, sid in ((('m', 173), 319), (('m', 175), 311), (('m', 175), 320), (('m', 181), 301), (('m', 181), 303),
                         (('e', 798), 328), (('e', 40), 289), (('e', 4), 361)):
            self.assertIn(sid, c.SHARED[key][1], key)
        self.assertNotIn(328, c.SHARED[('e', 12)][1])

    def test_figure_tables_are_read_whole(self):
        figures = c.load_figures()
        ids = 0
        for name in c.FIGURES:
            with open(os.path.join(c.LIB, name), encoding='utf-8') as f:
                ids += sum(1 for line in f if '= {id = ' in line and not line.startswith('--'))
        self.assertEqual(len(figures), ids)
        self.assertIn(('e', 6027), figures)                                # a heading of the pack table
        self.assertIn(('m', 364), figures)                                 # the code art
        self.assertGreaterEqual(len(figures), 600)


if __name__ == '__main__':
    unittest.main()
