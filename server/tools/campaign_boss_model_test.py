#!/usr/bin/env python3
"""Tests of campaign_boss_model.py (O989): the hit base of a boss (no pace, no tier), the boss's own multipliers, the marked shares, the
committed state passes, a broken cap block and the pre-O989 Caelith file fail. Run: python3 -I server/tools/campaign_boss_model_test.py"""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import campaign_boss_model as CB  # noqa: E402
import survival_model as S  # noqa: E402

# Grael with every attack x 1.35 (strongest hit 500): over the sustain budget of a level 65-70 shield class
HARD_GRAEL = '''<monster name="Grael"><level min="80" max="80"/><attacks>
<attack name="melee" interval="2000" min="-240" max="-500"/>
<attack name="physical" interval="2000" chance="20" length="5" spread="3" min="-270" max="-450"></attack>
<attack name="physical" interval="2000" chance="15" range="7" target="1" min="-230" max="-380"></attack>
</attacks></monster>'''

# the Caelith file before O989 (strongest hit 1,130), the attacks only
OLD_CAELITH = '''<monster name="Caelith"><level min="400" max="400"/><attacks>
<attack name="melee" interval="2000" min="-560" max="-1130"/>
<attack name="fire" interval="2000" chance="20" length="7" spread="3" min="-610" max="-1020"></attack>
<attack name="holy" interval="2000" chance="15" range="7" radius="2" target="1" min="-580" max="-960"></attack>
<attack name="death" interval="2000" chance="15" radius="3" target="0" min="-540" max="-900"></attack>
</attacks></monster>'''


class Base(unittest.TestCase):
    def test_no_pace_no_tier(self):
        d = S.dump([400])
        self.assertAlmostEqual(CB.hit_base(d, 400, 'element'), 1 + CB.engine_bonus() * 400)
        boost = S.boost_percent(d['boost']['points'], 400)
        self.assertAlmostEqual(CB.hit_base(d, 400, 'melee'), (1 + CB.engine_bonus() * 400) * (1 + boost / 100.0))
        self.assertAlmostEqual(CB.engine_bonus(), 0.0015)

    def test_rolls(self):
        r = CB.rolls(OLD_CAELITH)
        self.assertEqual([a['name'] for a in r], ['melee', 'fire', 'holy', 'death'])
        self.assertEqual((r[0]['kind'], r[0]['lo'], r[0]['hi'], r[0]['rate']), ('melee', 560.0, 1130.0, 0.5))
        self.assertAlmostEqual(r[1]['rate'], 0.1)


class Mult(unittest.TestCase):
    def test_soft_enrage(self):
        spec = {'at': 240, 'perMin': 0.08, 'maxMult': 1.5}
        self.assertEqual(CB.soft_enrage(spec, 100), 1.0)
        self.assertAlmostEqual(CB.soft_enrage(spec, 360), 1.16)
        self.assertEqual(CB.soft_enrage(spec, 100000), 1.5)

    def test_malchior(self):
        p = CB.numbers()['profiles']['malchior']
        self.assertAlmostEqual(CB.boss_mult(p, slow=360), 1.16 * 1.36)
        self.assertEqual(CB.boss_mult(p, typical=True), 1.0)

    def test_debuff(self):
        p = CB.numbers()['profiles']['thraxas']
        self.assertAlmostEqual(CB.boss_mult(p, slow=360), 1 + 0.04 * 6)
        self.assertAlmostEqual(CB.boss_mult(p, typical=True), 1 + 0.04 * 3)

    def test_marked(self):
        n = CB.numbers()['profiles']
        self.assertEqual(max(CB.marked_shares(n['caelith'])), 0.55)
        self.assertEqual(max(CB.marked_shares(n['velkara'])), 0.4)  # the soak: missShare, above the lone player's total (O1188)


class Check(unittest.TestCase):
    def test_committed_passes(self):
        self.assertEqual(CB.problems(), [])

    def test_cap_block(self):
        n = copy.deepcopy(CB.numbers())
        n['cfg']['hitCap']['enabled'] = False
        self.assertTrue(any('enabled' in b for b in CB.problems(n)))
        n = copy.deepcopy(CB.numbers())
        n['cfg']['hitCap']['share'] = 0.5
        self.assertTrue(any('not campaign_boss_balance_config.lua' in b for b in CB.problems(n)))
        n = copy.deepcopy(CB.numbers())
        del n['cfg']['hitCap']
        self.assertEqual(CB.problems(n), ['campaign_bosses_config.lua has no hitCap block'])

    def test_old_caelith_fails(self):
        nums = CB.numbers()
        boss = next(b for b in nums['cfg']['bosses'] if b['name'] == 'Caelith')
        real = CB.xml_text
        try:
            CB.xml_text = lambda b: OLD_CAELITH if b['name'] == 'Caelith' else real(b)
            row = CB.boss_row(boss, nums['profiles']['caelith'], nocap=True)
            self.assertGreater(row['med']['topHealth'], nums['bal']['limits']['medianHit'])
            self.assertGreater(row['hardest']['topHealth'], 0.55)  # the frailest class: the O981 c live hit was 57%
            capped = CB.boss_row(boss, nums['profiles']['caelith'])
            self.assertLessEqual(capped['hardest']['topCappedHealth'], 0.40 + 1e-9)
        finally:
            CB.xml_text = real

    def test_committed_caelith(self):
        nums = CB.numbers()
        boss = next(b for b in nums['cfg']['bosses'] if b['name'] == 'Caelith')
        row = CB.boss_row(boss, nums['profiles']['caelith'])
        self.assertLessEqual(row['med']['topHealth'], 0.25)
        self.assertLessEqual(row['markMax'], 0.60)
        self.assertGreater(row['kill'], 120)
        self.assertLess(row['kill'], 180)


class Sustain(unittest.TestCase):
    def grael(self):
        return [x for x in CB.sustain_rows() if x['boss'] == 'Grael']

    def test_reproduces_ac7(self):
        # live run AC7 (the 370 file): level 70 Mystic, Grael in 87 s after the coffers' 22 s, 23 potions a minute, mana at least 10%
        my = next(x for x in self.grael() if x['level'] == 70 and x['class'] == 'mystic')
        self.assertAlmostEqual(my['kill'], 87 + 22, delta=5)
        used = (my['drain'] - 23 * 150 / 60.0) * my['kill'] / 2160.0  # the live pool
        self.assertAlmostEqual(used, 0.90, delta=0.08)

    def test_committed_grael_sustains(self):
        rows = self.grael()
        self.assertEqual(sorted({x['level'] for x in rows}), [65, 70])
        self.assertIn('mystic', {x['class'] for x in rows})
        for x in rows:
            self.assertLessEqual(x['drain'], x['budget'], x)
        s = CB.numbers()['bal']['sustain']['grael']
        self.assertEqual(s['potion'], [115, 185])  # the strong mana potion: the best below level 80
        self.assertAlmostEqual(s['liveScale'], 0.46)
        self.assertAlmostEqual(s['killScale'], 0.51)

    def test_harder_grael_fails(self):
        real = CB.xml_text
        try:
            CB.xml_text = lambda b: HARD_GRAEL if b['name'] == 'Grael' else real(b)
            self.assertTrue(any('shield pays' in b for b in CB.problems()))
        finally:
            CB.xml_text = real

    def test_report_rows_never_fail(self):
        rows = [x for x in CB.sustain_rows() if x['report']]
        self.assertEqual(sorted({x['boss'] for x in rows}), ['Caelith', 'Ithrael', 'Malchior', 'Thraxas', 'Velkara'])
        self.assertFalse(any('shield pays' in b for b in CB.problems()))

    def test_missing_boss(self):
        import copy
        n = copy.deepcopy(CB.numbers())
        n['bal']['sustain'] = {'nobody': n['bal']['sustain']['grael']}
        self.assertEqual([x.get('missing') for x in CB.sustain_rows(n)], [True])

if __name__ == '__main__':
    unittest.main()
