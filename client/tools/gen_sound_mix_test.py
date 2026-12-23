#!/usr/bin/env python3
"""Tests of the sound mix tools of O1036: gen_sound_levels.py (the level table), gen_effect_sounds.py (the spell sound of the
newer effects) and gen_event_sounds.py (the synthesised moments). With ffmpeg on the PATH the committed heavy and event
files are decoded again and their loudest 50 ms held to the tables.
  python3 -I client/tools/gen_sound_mix_test.py
"""
import os
import subprocess
import sys
import unittest
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_effect_sounds as E  # noqa: E402
import gen_event_sounds as V  # noqa: E402
import gen_sound_levels as L  # noqa: E402

MODULE = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound')


def loud50(path):
    import array
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-f', 's16le', '-'], capture_output=True,
                         check=True).stdout
    x = array.array('h', raw)
    rate = int(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=sample_rate', '-of', 'csv=p=0', path],
                              capture_output=True, text=True, check=True).stdout.split()[0])
    w = int(rate * 0.05)
    best, acc = 0.0, 0.0
    sq = [v * v / 1073741824.0 for v in x]
    for i, v in enumerate(sq):
        acc += v
        if i >= w:
            acc -= sq[i - w]
        if i >= w - 1:
            best = max(best, acc / w)
    import math
    return 10 * math.log10(best) if best > 0 else -120.0


class Levels(unittest.TestCase):
    def test_current(self):
        self.assertEqual(L.main(['--check']), 0)

    def test_every_key_is_a_file(self):
        for key in L.levels():
            self.assertTrue(os.path.isfile(os.path.join(MODULE, key + '.ogg')), key)

    def test_render_is_sorted_lua(self):
        text = L.render({'b/x': -12.04, 'a/y': -9.0})
        self.assertLess(text.index("'a/y'"), text.index("'b/x'"))
        self.assertIn("['b/x'] = -12.0,", text)
        self.assertTrue(text.rstrip().endswith('}'))

    @unittest.skipUnless(testskip.which('ffmpeg') and testskip.which('ffprobe'), 'no ffmpeg')
    def test_heavy_and_event_levels_measured(self):
        # the generators record what the files decode to (the window at the file's own rate)
        for name, level in L.HEAVY_LEVELS.items():
            got = loud50(os.path.join(MODULE, 'synth', name + '.ogg'))
            self.assertAlmostEqual(got, level, delta=0.4, msg=name)
        for name, level in V.LEVELS.items():
            got = loud50(os.path.join(MODULE, 'events', name + '.ogg'))
            self.assertAlmostEqual(got, level, delta=0.4, msg=name)


class EffectSounds(unittest.TestCase):
    def test_current(self):
        self.assertEqual(E.main(['--check']), 0)

    def test_rules(self):
        self.assertEqual(E.theme_of('m3_fire_burst', 'fire'), 'fire')
        self.assertEqual(E.theme_of('mega_glacier_breath_n', 'ice'), 'frost')
        self.assertEqual(E.theme_of('sc3_holy_heal_ring', 'holy'), 'healing')
        self.assertIsNone(E.theme_of('sl_sword_slash_n', 'physical'), 'a melee slash: the hit sounds')
        self.assertIsNone(E.theme_of('st_burn_loop', 'fire'), 'the status layer')
        self.assertIsNone(E.theme_of('donor_ice_aura_492', 'ice'), 'an aura')
        self.assertIsNone(E.theme_of('x_poof', 'any'), 'no element')

    def test_a_swapped_figure_keeps_the_sound_of_its_spell(self):
        # owner 2026-12-22, only the figure changes: (the id before, the id now)
        with open(E.CSV, newline='', encoding='utf-8') as f:
            tab = E.table(E.csv.DictReader(f))
        theme = {i: t for t, ids in tab.items() for i in ids}
        for old, new in ((9006, 8303), (8478, 8012), (8486, 7991), (9007, 7944)):
            self.assertEqual(theme.get(new), theme.get(old), (old, new))

    def test_table_and_ranges(self):
        rows = [{'id': str(i), 'name': 'm3_x', 'element': 'fire'} for i in (900, 901, 902, 905)]
        rows += [{'id': '10', 'name': 'old', 'element': 'fire'}, {'id': 'x', 'name': 'y', 'element': 'fire'}]
        tab = E.table(rows)
        self.assertEqual(tab, {'fire': [900, 901, 902, 905]}, 'ids up to 854 belong to game_visualfx')
        self.assertEqual(E.ranges(tab['fire']), [(900, 902), (905, 905)])
        self.assertIn('{ 900, 902 }, 905,', E.render(tab))


class EventSounds(unittest.TestCase):
    def test_check(self):
        self.assertEqual(V.check(), 0)

    def test_every_name_has_a_level(self):
        self.assertEqual(sorted(V.NAMES), sorted(V.LEVELS))


if __name__ == '__main__':
    unittest.main()
