#!/usr/bin/env python3
"""Tests of tools/ci/check_spell_fx.py: the rule on synthetic data, the committed tables, and two real probe runs
(the effects pass of O457: Dawnpiercer shows the gold comet and no longer the blue arcane blast).

    python3 -I tools/ci/check_spell_fx_test.py
"""
import os
import shutil
import sys
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_spell_fx as c  # noqa: E402


class Rule(unittest.TestCase):
    TAGS = {1: ('fire_thing', 'fire'), 2: ('ice_thing', 'ice'), 3: ('smoke', 'any'), 4: ('holy_thing', 'holy')}
    SPELLS = {10: ('Test Fire', 'fire'), 11: ('Test Holy', 'holy')}

    def test_same_element_and_any_pass(self):
        errors, used = c.violations({10: {1, 3}}, self.SPELLS, self.TAGS, {})
        self.assertEqual(errors, [])
        self.assertEqual(used, set())

    def test_another_element_fails(self):
        errors, _ = c.violations({10: {2}}, self.SPELLS, self.TAGS, {})
        self.assertEqual(len(errors), 1)
        self.assertIn('Test Fire', errors[0])
        self.assertIn('ice', errors[0])

    def test_old_holy_blast_would_fail(self):
        # the blue arcane blast 810 on a holy spell was the first row of the review
        tags = dict(self.TAGS)
        tags[810] = ('blast_magical', 'arcane')
        errors, _ = c.violations({11: {810}}, self.SPELLS, tags, {})
        self.assertEqual(len(errors), 1)

    def test_allow_row_passes_and_is_used(self):
        errors, used = c.violations({11: {1}}, self.SPELLS, self.TAGS, {(11, 1): 'a holy fire'})
        self.assertEqual(errors, [])
        self.assertEqual(used, {(11, 1)})

    def test_untagged_effect_fails(self):
        errors, _ = c.violations({10: {99}}, self.SPELLS, self.TAGS, {})
        self.assertEqual(len(errors), 1)
        self.assertIn('no element tag', errors[0])

    def test_spell_without_element_is_skipped(self):
        errors, _ = c.violations({77: {2}}, self.SPELLS, self.TAGS, {})
        self.assertEqual(errors, [])

    def test_cancel_puff_is_not_a_cast_effect(self):
        lines = ['ME\t3\t0\t0\t0\t0\t0\t', 'CANCEL\tno chi', 'ME\t3\t0\t0\t0\t0\t0\t', 'ME\t12\t0\t0\t0\t0\t0\t']
        self.assertEqual(c.parse_probe(lines), [3, 12])


class FormRule(unittest.TestCase):
    """O686 phase 4: the same rule for the Forms of a spell (forms.csv, spell_fx_forms.csv)"""
    TAGS = {1: ('fire_thing', 'fire'), 2: ('ice_thing', 'ice'), 3: ('smoke', 'any')}
    SPELLS = {10: ('Test Fire', 'fire')}
    FORMS = {10: {(1, 1): 'SPLIT', (1, 2): 'SHIFT:ice', (2, 1): 'TWIN', (2, 2): 'ASCEND:weakest'}}

    def test_form_cases(self):
        f = c.form_cases(self.FORMS[10], 1, 1)
        self.assertEqual(f, [(10 + 32, '', None)])
        f = c.form_cases(self.FORMS[10], 1, 2)
        self.assertEqual(f, [(10 + 64, '', 'ice')])
        # Form II: a Form I that does not convert is held, the state carries both picks
        f = c.form_cases(self.FORMS[10], 2, 1)
        self.assertEqual(f, [(20 + 32 + 128, '', None)])

    def test_weakest_runs_six_elements(self):
        f = c.form_cases(self.FORMS[10], 2, 2)
        self.assertEqual([w for _, w, _ in f], list(c.WEAKEST))
        self.assertEqual([e for _, _, e in f], list(c.WEAKEST))

    def test_a_conversion_shows_its_element(self):
        # SHIFT:ice sending an ice effect passes, a fire effect fails
        ok, _ = c.form_violations({(10, 1, 2, '', 'ice'): {2, 3}}, self.SPELLS, self.TAGS, {}, self.FORMS)
        self.assertEqual(ok, [])
        bad, _ = c.form_violations({(10, 1, 2, '', 'ice'): {1}}, self.SPELLS, self.TAGS, {}, self.FORMS)
        self.assertEqual(len(bad), 1)
        self.assertIn('shows ice', bad[0])
        self.assertIn('SHIFT:ice', bad[0])

    def test_a_plain_form_shows_the_spells_element(self):
        bad, _ = c.form_violations({(10, 1, 1, '', None): {2}}, self.SPELLS, self.TAGS, {}, self.FORMS)
        self.assertEqual(len(bad), 1)
        self.assertIn('shows fire', bad[0])

    def test_a_plain_form_keeps_the_spells_reasons(self):
        bad, _ = c.form_violations({(10, 1, 1, '', None): {2}}, self.SPELLS, self.TAGS, {}, self.FORMS, {(10, 2): 'a cold fire'})
        self.assertEqual(bad, [])
        # a conversion does not: its element is another one
        bad, _ = c.form_violations({(10, 1, 2, '', 'ice'): {1}}, self.SPELLS, self.TAGS, {}, self.FORMS, {(10, 1): 'a fire'})
        self.assertEqual(len(bad), 1)

    def test_a_form_reason_passes_and_is_used(self):
        bad, used = c.form_violations({(10, 1, 2, '', 'ice'): {1}}, self.SPELLS, self.TAGS, {(10, 1, 2, 1): 'the burn stays'}, self.FORMS)
        self.assertEqual(bad, [])
        self.assertEqual(used, {(10, 1, 2, 1)})

    def test_untagged_effect_of_a_form_fails(self):
        bad, _ = c.form_violations({(10, 1, 1, '', None): {99}}, self.SPELLS, self.TAGS, {}, self.FORMS)
        self.assertEqual(len(bad), 1)
        self.assertIn('no element tag', bad[0])

    def test_tables(self):
        forms = c.load_forms()
        # O982: the new spell blocks (ids 256-444) come on top
        self.assertEqual(len([s for s in forms if s < 256 or s > 444]), 149)
        self.assertEqual(forms[201][(1, 2)], 'SHIFT:ice')
        elements = c.spell_elements()
        for (sid, tier, pick, eid), reason in c.load_form_allow().items():
            self.assertIn(sid, forms)
            self.assertGreater(len(reason.strip()), 10)


@unittest.skipIf(testskip.which('lua5.3') is None, 'lua5.3 not installed')
class FormProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = c.make_root()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def spell(self, sid):
        return next(s for s in c.chaos_spells() if s['id'] == sid)

    def test_witchfire_shifted_to_ice_shows_ice(self):
        # Witchfire Bolt (fire) with Form I SHIFT:ice: no fire effect is left
        tags = c.load_tags()
        ids = c.probe_spell(self.root, self.spell(201), 10 + 32 * 2)
        self.assertTrue(ids)
        for eid in ids:
            self.assertTrue(c.element_ok('ice', tags[eid][1]), 'effect %d is %s' % (eid, tags[eid]))

    def test_the_same_spell_without_the_form_shows_fire(self):
        tags = c.load_tags()
        ids = c.probe_spell(self.root, self.spell(201))
        self.assertTrue(any(tags[e][1] == 'fire' for e in ids))

    def test_weakest_follows_the_target(self):
        # Prismatic Rupture II2 ASCEND:weakest: the effects are those of the element the target resists least
        tags = c.load_tags()
        for el in ('earth', 'holy'):
            ids = c.probe_spell(self.root, self.spell(152), 20 + 32 + 128 * 2, el)
            for eid in ids:
                self.assertTrue(c.element_ok(el, tags[eid][1]), '%s: effect %d is %s' % (el, eid, tags[eid]))


class AwakenedRule(unittest.TestCase):
    """O686 phase 7: the awakened version of a spell (awakened.csv, rank 20, both Forms, bit 9)"""
    TAGS = {1: ('fire_thing', 'fire'), 2: ('ice_thing', 'ice'), 3: ('smoke', 'any')}
    SPELLS = {10: ('Test Fire', 'fire')}
    AW = {10: 'PULSE'}

    def test_awaken_case_picks_forms_that_do_not_convert(self):
        kinds = {(1, 1): 'SHIFT:ice', (1, 2): 'SPLIT', (2, 1): 'ASCEND:weakest', (2, 2): 'TWIN'}
        state, weak, want = c.awaken_case(kinds)
        self.assertEqual(state, 20 + 32 * 2 + 128 * 2 + 512)
        self.assertEqual((weak, want), ('', None))

    def test_awaken_case_keeps_a_conversion_when_every_pick_converts(self):
        kinds = {(1, 1): 'SHIFT:ice', (1, 2): 'SHIFT:earth', (2, 1): 'ASCEND:weakest', (2, 2): 'ASCEND:holy'}
        state, weak, want = c.awaken_case(kinds)
        self.assertEqual(state, 20 + 32 + 128 + 512)
        self.assertEqual((weak, want), ('fire', 'fire'))

    def test_a_signature_of_the_spells_element_passes(self):
        sent = {10: ('', None, {1, 3})}
        self.assertEqual(c.awakened_violations(sent, self.SPELLS, self.TAGS, self.AW), [])

    def test_a_signature_of_another_element_fails(self):
        sent = {10: ('', None, {1, 2})}
        errors = c.awakened_violations(sent, self.SPELLS, self.TAGS, self.AW)
        self.assertEqual(len(errors), 1)
        self.assertIn('ice_thing', errors[0])
        self.assertIn('awakened Test Fire', errors[0])

    def test_a_reason_of_the_spell_is_kept(self):
        sent = {10: ('', None, {2})}
        self.assertEqual(c.awakened_violations(sent, self.SPELLS, self.TAGS, self.AW, {(10, 2): 'a frost and fire spell'}), [])

    def test_an_untagged_effect_fails(self):
        sent = {10: ('', None, {99})}
        self.assertIn('no element tag', c.awakened_violations(sent, self.SPELLS, self.TAGS, self.AW)[0])

    def test_every_spell_with_forms_has_a_row(self):
        self.assertEqual(set(c.load_awakened()), set(c.load_forms()))


class AwakenedProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = c.make_root()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_the_signature_sends_effects_after_the_cast(self):
        # Final Verdict (holy, Verdict Unbound: a line and a mark): the awakened cast sends an effect the plain Forms cast does not
        spell = next(s for s in c.chaos_spells() if s['id'] == 218)
        state, weak, want = c.awaken_case(c.load_forms()[218])
        awake = c.probe_spell(self.root, spell, state, weak)
        plain = c.probe_spell(self.root, spell, state - 512, weak)
        self.assertTrue(awake - plain, 'the awakened cast sends more than the Forms')
        tags = c.load_tags()
        for eid in awake:
            self.assertTrue(c.element_ok(want or 'holy', tags[eid][1]), 'effect %d is %s' % (eid, tags[eid]))


class AwakenedKit(unittest.TestCase):
    """O711: the awakened cast at client pair 76 sends the kit of the element it shows (data/lib/chaos_awakened_look.lua)"""
    KIT = {5354: ('fire', 'single'), 5359: ('ice', 'single'), 5360: ('ice', 'circle')}
    SPELLS = {10: ('Test Fire', 'fire')}
    AW = {10: 'PULSE'}

    def test_the_kit_file_is_read(self):
        kit = c.load_kit()
        self.assertEqual(len(kit), 88)
        self.assertEqual(kit[5354], ('fire', 'single'))
        self.assertEqual(kit[5393], ('arcane', 'wave'))
        self.assertEqual(kit[5394], ('fire', 'line'))
        self.assertEqual(kit[5441], ('arcane', 'wave'))
        heads = c.load_kit_headings()
        self.assertEqual(heads[5393], 'east')
        self.assertEqual([heads[i] for i in (5394, 5395, 5396)], ['north', 'south', 'west'])

    def test_heading_violations(self):
        kit = {5357: ('fire', 'line'), 5354: ('fire', 'single'), 5394: ('fire', 'line'), 5395: ('fire', 'line'), 5359: ('ice', 'line')}
        heads = {5357: 'east', 5354: 'east', 5394: 'north', 5395: 'south', 5359: 'east'}
        east = {1: ('', None, {5357}), 2: ('', None, {5354}), 3: ('', None, {7})}
        good = {1: ('', None, {5394}), 2: ('', None, {5354}), 3: ('', None, {7})}
        self.assertEqual(c.heading_violations(east, good, 'north', kit, heads), [])
        self.assertEqual(len(c.heading_violations(east, {**good, 1: ('', None, {5357})}, 'north', kit, heads)), 1)   # still east
        self.assertEqual(len(c.heading_violations(east, {**good, 1: ('', None, {5395})}, 'north', kit, heads)), 1)   # the wrong heading
        self.assertEqual(len(c.heading_violations(east, {**good, 1: ('', None, {5359})}, 'north', kit, heads)), 1)   # another element
        self.assertEqual(len(c.heading_violations(east, {**good, 2: ('', None, {5394})}, 'north', kit, heads)), 1)   # a single has no heading
        self.assertEqual(len(c.heading_violations(east, {**good, 3: ('', None, {5354})}, 'north', kit, heads)), 1)   # a kit where none was

    def test_the_kit_of_the_shown_element_passes(self):
        errors, nokit = c.kit_violations({10: ('', None, {1})}, {10: ('', None, {5354, 3})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual((errors, nokit), ([], []))

    def test_the_kit_of_another_element_fails(self):
        errors, _ = c.kit_violations({}, {10: ('', None, {5359})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(len(errors), 1)
        self.assertIn('shows fire', errors[0])

    def test_a_conversion_shows_the_kit_of_the_new_element(self):
        errors, _ = c.kit_violations({}, {10: ('', 'ice', {5359})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(errors, [])
        errors, _ = c.kit_violations({}, {10: ('', 'ice', {5354})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(len(errors), 1)

    def test_the_kit_is_sent_once_a_cast(self):
        errors, _ = c.kit_violations({}, {10: ('', 'ice', {5359, 5360})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(len(errors), 1)
        self.assertIn('once', errors[0])

    def test_a_spell_with_effects_and_no_kit_is_listed(self):
        _, nokit = c.kit_violations({10: ('', None, {1})}, {10: ('', None, {1})}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(nokit, ['Test Fire'])
        _, nokit = c.kit_violations({10: ('', None, set())}, {10: ('', None, set())}, self.SPELLS, self.AW, self.KIT)
        self.assertEqual(nokit, [])

    def test_awaken_conv_case_picks_the_converting_forms(self):
        kinds = {(1, 1): 'SPLIT', (1, 2): 'SHIFT:ice', (2, 1): 'TWIN', (2, 2): 'SEEK'}
        state, weak, want = c.awaken_conv_case(kinds)
        self.assertEqual((state, weak, want), (20 + 32 * 2 + 128 * 1 + 512, '', 'ice'))
        self.assertIsNone(c.awaken_conv_case({(1, 1): 'SPLIT', (1, 2): 'CHAIN', (2, 1): 'TWIN', (2, 2): 'SEEK'}))
        state, weak, want = c.awaken_conv_case({(1, 1): 'SPLIT', (1, 2): 'SHIFT:ice', (2, 1): 'TWIN', (2, 2): 'ASCEND:weakest'})
        self.assertEqual((weak, want), ('fire', 'fire'))

    def test_allow_rows_name_awakened_spells(self):
        names = {s['name'] for s in c.chaos_spells()}
        for name, reason in c.NOKIT_ALLOWED.items():
            self.assertIn(name, names)
            self.assertTrue(reason.strip())


class AwakenedKitProbe(unittest.TestCase):
    """the real probe at pair 76 (tools/ci/spell_fx_probe.lua, 8th argument): below it the cast is as before"""

    @classmethod
    def setUpClass(cls):
        cls.root = c.make_root()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_witchfire_converted_to_ice_sends_the_ice_kit_at_pair_76_only(self):
        # Witchfire Bolt (fire) with a Form that shifts it to ice: the kit of ice, once; below pair 76 no kit effect
        forms = c.load_forms()
        sid = next(s['id'] for s in c.chaos_spells() if s['name'] == 'Witchfire Bolt')
        case = c.awaken_conv_case(forms[sid])
        self.assertIsNotNone(case)
        state, weak, want = case
        spell = next(s for s in c.chaos_spells() if s['id'] == sid)
        kit = c.load_kit()
        low = c.probe_spell(self.root, spell, state, weak, 75)
        high = c.probe_spell(self.root, spell, state, weak, c.KIT_PAIR)
        self.assertFalse([i for i in low if i in kit], 'pair 75: no kit effect')
        sent = [i for i in high if i in kit]
        self.assertEqual(len(sent), 1, 'pair 76: the kit once')
        self.assertEqual(kit[sent[0]][0], want)


class Tables(unittest.TestCase):
    def test_tags(self):
        tags = c.load_tags()
        self.assertGreater(len(tags), 80)
        for eid, (name, el) in tags.items():
            self.assertTrue(el == c.ANY or el in c.ELEMENTS, 'effect %d: element %s' % (eid, el))
            self.assertTrue(name, 'effect %d has a name' % eid)

    def test_allow_rows_are_sound(self):
        tags = c.load_tags()
        elements = c.spell_elements()
        for (sid, eid), reason in c.load_allow().items():
            self.assertIn(sid, elements)
            self.assertIn(eid, tags)
            self.assertGreater(len(reason.strip()), 10)
            self.assertFalse(c.element_ok(elements[sid][1], tags[eid][1]), 'row %d / %d allows what the rule allows' % (sid, eid))

    def test_spelldata_has_elements(self):
        elements = c.spell_elements()
        self.assertGreater(len(elements), 80)
        self.assertEqual(elements[214][0], 'Dawnpiercer')
        self.assertEqual(elements[214][1], 'holy')

    def test_chaos_spells_read(self):
        spells = c.chaos_spells()
        self.assertGreater(len(spells), 150)
        by = {s['id']: s for s in spells}
        self.assertEqual(by[214]['name'], 'Dawnpiercer')
        self.assertIn('Ranger', by[214]['vocs'])


@unittest.skipIf(testskip.which('lua5.3') is None, 'lua5.3 not installed')
class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = c.make_root()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def spell(self, sid):
        return next(s for s in c.chaos_spells() if s['id'] == sid)

    def test_dawnpiercer_shows_the_gold_comet(self):
        ids = c.probe_spell(self.root, self.spell(214))
        self.assertIn(4293, ids)
        self.assertNotIn(810, ids)

    def test_crypt_collapse_has_no_fire_blast(self):
        ids = c.probe_spell(self.root, self.spell(119))
        self.assertNotIn(809, ids)
        self.assertIn(4328, ids)

    def test_whirling_heel_is_not_holy(self):
        ids = c.probe_spell(self.root, self.spell(65))
        self.assertNotIn(641, ids)


class LivePair(unittest.TestCase):
    """O1033: the runs at the live pair (client_pair.py PAIR_ASSETS) and the open rows of spell_fx_live_open.csv"""

    def test_live_pair(self):
        self.assertGreaterEqual(c.live_pair(), 121)

    def test_split_open(self):
        errs = ['at pair 121: Tear in the Weave (231, death) sends ab_arcane_clock (5300, arcane): another element',
                'at pair 121: Void Palm (404) Form I3 SHIFT:fire sends sc3_void_crater (8995, death) but shows fire',
                'at pair 121: X (9, fire): effect 77 has no element tag in spell_fx_elements.csv']
        left, used = c.split_open(errs, {(231, 5300): 'r', (404, 8995): 'r', (1, 1): 'r'})
        self.assertEqual(used, {(231, 5300), (404, 8995)})
        self.assertEqual(len(left), 1)

    def test_open_rows(self):
        # O1039: every open row was fixed; the file stays with its header (the list may only shrink) and reads empty
        rows = c.load_live_open()
        self.assertEqual(rows, {})
        for key, reason in rows.items():
            self.assertTrue(reason.startswith('open (O1033)'), key)


if __name__ == '__main__':
    unittest.main()
