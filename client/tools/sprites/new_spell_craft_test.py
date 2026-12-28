#!/usr/bin/env python3
"""Tests of new_spell_craft.py (gate F2): the rules on synthetic lists and a synthetic pair, then the committed list. No pair is read."""
import contextlib
import copy
import io
import os
import sys
import tempfile
import types
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import new_spell_craft as N  # noqa: E402
import craft_check_test as T  # noqa: E402  (the pair in memory)

LUA = '''ChaosNewSpellPackIds = {
	pair = 121,
	effects = {
		nsf_monk_wave = {id = 10, dx = 1, dy = 1, ms = 900, el = "fire", src = "a"},
	},
	heads = {
		nsf_monk_wave = {src = "b",
			n = {id = 11, dx = 2, dy = 0, ms = 900, el = "fire"},
			ne = {id = 12, dx = 2, dy = 0, ms = 900, el = "fire"}},
	},
	missiles = {
		nsf_monk_dart = {id = 300, fb = 5, el = "any", src = "c"},
	},
}
'''
OFF = {'a': 1.0, 'b': 2.0, 'c': 3.0, 'd': 4.0}


def entry(name, dirs, status='pending'):
    return {'name': name, 'spell': '1 Test', 'status': status, 'dirs': dirs}


class Rules(unittest.TestCase):
    SENT = {('effect', 1): {'one'}, ('effect', 2): {'two'}, ('missile', 3): {'shot'}}
    LIST = {('effect', 2): entry('two', {'': OFF}), ('missile', 3): entry('shot', {'w': OFF})}
    GOT = {('effect', 1): {}, ('effect', 2): {'': OFF}, ('missile', 3): {'w': OFF}}

    def faults(self, entries=None, sent=None, **got):
        m = copy.deepcopy(self.GOT)
        m.update({('effect' if k[0] == 'e' else 'missile', int(k[1:])): v for k, v in got.items()})
        return N.compare(entries or self.LIST, sent or self.SENT, m)

    def one(self, faults, *words):
        self.assertEqual(len(faults), 1, faults)
        for w in words:
            self.assertIn(w, faults[0])

    def test_same_failures_pass(self):
        self.assertEqual(self.faults(), [])

    def test_new_figure(self):
        self.one(self.faults(e1={'': OFF}), 'effect 1', 'not on the list')

    def test_new_failure(self):
        self.one(self.faults(e2={'': dict(OFF, noise=9.0)}), 'effect 2', 'new noise')
        self.one(self.faults(e2={'': {k: v for k, v in dict(OFF, noise=9.0).items() if k != 'a'}}), 'new noise', 'gone a')
        self.one(self.faults(m3={'w': OFF, 'e': OFF}), 'missile 3 shot e', 'new failing direction')

    def test_worse_value(self):
        self.one(self.faults(e2={'': dict(OFF, a=1.5)}), 'a was 1 and is 1.5')
        self.assertEqual(self.faults(e2={'': dict(OFF, a=1.001)}), [])

    def test_stale(self):
        self.one(self.faults(e2={}), 'effect 2', 'fails no more')
        three = {**self.LIST, ('missile', 3): entry('shot', {'w': OFF, 'e': OFF, 's': OFF})}
        self.one(self.faults(entries=three, m3={'e': OFF, 'w': OFF}), 'missile 3 shot s', 'fails no more')
        gone = {**self.LIST, ('effect', 9): entry('gone', {'': OFF})}
        self.one(self.faults(entries=gone, e9={'': OFF}), 'effect 9', 'stale')

    def test_an_accepted_figure_that_fails_another_way_goes_back_to_review(self):
        old = {('effect', 2): entry('two', {'': OFF}, 'accepted'), ('missile', 3): entry('shot', {'w': OFF}, 'accepted')}
        for new, status in (({'w': OFF}, 'accepted'), ({'w': dict(OFF, a=1.001)}, 'accepted'), ({'w': dict(OFF, a=1.5)}, 'review'),
                            ({'e': OFF}, 'review'), ({'w': OFF, 'e': OFF}, 'review'), ({'w': dict(OFF, noise=9.0)}, 'review')):
            got, again = N.remeasure(old, {('effect', 2): {}, ('missile', 3): new})
            self.assertEqual(list(got), [('missile', 3)])                       # effect 2 fails no more: off the list
            self.assertEqual((got[('missile', 3)]['status'], again), (status, ['missile 3 shot'] if status == 'review' else []), new)
        self.assertEqual(old[('missile', 3)]['status'], 'accepted')

    def test_not_measured(self):
        got = {k: v for k, v in self.GOT.items() if k != ('effect', 1)}
        self.one(N.compare(self.LIST, self.SENT, got), 'effect 1', 'not measured')

    def test_other_name_is_stale(self):
        self.one(N.on_table({('missile', 3): entry('shot', {'w': OFF})}, {('missile', 3): {'other'}}), 'missile 3', 'stale')

    def test_accepted_is_not_everyone(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = N.verdict([], self.LIST, self.SENT, 'x')
        self.assertEqual(rc, 0)
        self.assertIn('accepted by the owner 0, under evaluation 0, pending 2', out.getvalue())


class Uses(unittest.TestCase):
    """the scripts against the measured names (gate F2): a copy of a small server/data with one fault at a time"""
    SENT = {('effect', 7503): {'thief_petals'}, ('effect', 8): {'monk_link_ice'}, ('missile', 300): {'thief_kunai'}}
    CONFIG = 'return {\n\tpetals = {id = 358, nsfx = "nsf_thief_petals", nsshot = "nsf_thief_kunai", fx = "blood"}, -- nsf_gone\n}\n'
    SPELL = 'local s = spec\nNewThief.fx(pos, s.nsfx, nil)\npos:sendMagicEffect(CONST_ME_BLOCKHIT)\nx("nsf_monk_link_" .. el)\n'
    PLAIN = 'local pos = p\npos:sendMagicEffect(3)\n'

    def faults(self, config=None, spell=None, plain=None):
        with tempfile.TemporaryDirectory() as d:
            for path, text in (('scripts/chaos/new_spells_thief_config.lua', config or self.CONFIG),
                               ('spells/chaos/samurai/petal.lua', spell or self.SPELL), ('scripts/chaos/old.lua', plain or self.PLAIN),
                               ('spells/chaos/spells_chaos.xml', '<instant spellid="358" name="P" script="chaos/samurai/petal.lua"/>')):
                p = os.path.join(d, path)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(text)
            texts = N.scripts(d)
            return N.uses(texts, N.new_spell_scripts(d, texts), self.SENT)

    def one(self, faults, *words):
        self.assertEqual(len(faults), 1, faults)
        for w in words:
            self.assertIn(w, faults[0])

    def test_same_names_pass(self):
        self.assertEqual(self.faults(), [])

    def test_swapped_for_a_number(self):
        # the review's case: the petals of spell 358 replaced by the blank effect 77
        bad = self.faults(config=self.CONFIG.replace('"nsf_thief_petals"', '77'))
        self.assertEqual(len(bad), 2, bad)
        self.assertIn('by number', bad[0])
        self.assertIn('nsf_thief_petals: measured, and no script names it', bad[1])
        for line in ('pos:sendMagicEffect(77)', 'pos:sendMagicEffect(77, player)', 'a:sendDistanceEffect(b, 300)',
                     'c:setParameter(COMBAT_PARAM_EFFECT, 77)', 'doAreaCombatHealth(p, 1, pos, area, -1, -2, 77, ORIGIN_SPELL)'):
            self.one(self.faults(spell='local s = spec\n%s\nx("nsf_monk_link_" .. el)\n' % line), 'petal.lua:2', 'by number')
        # a script that names nothing of ours is still the script of spell 358
        self.assertIn('petal.lua:1', self.faults(spell='pos:sendMagicEffect(77)\n')[0])

    def test_unmeasured_name(self):
        bad = self.faults(config=self.CONFIG.replace('nsf_thief_petals', 'nsf_thief_void'))
        self.assertEqual(len(bad), 2, bad)
        self.assertIn('nsf_thief_void is no measured effect', bad[0])
        self.one(self.faults(config=self.CONFIG.replace('fx = "blood"', 'nsshot = "nsf_thief_petals"')), 'no measured missile')
        self.assertTrue(self.faults(spell=self.SPELL.replace('monk_link_', 'monk_chain_')))

    def test_table_past_the_door(self):
        self.one(self.faults(plain='local t = ChaosNewSpellPackIds.effects\n'), 'old.lua:1', 'past chaos_new_spell_fx.lua')


class Files(unittest.TestCase):
    def test_sent_ids(self):
        self.assertEqual(N.sent_ids(LUA), {('effect', 10): {'monk_wave'}, ('effect', 11): {'monk_wave'}, ('effect', 12): {'monk_wave'},
                                           ('missile', 300): {'monk_dart'}})

    def test_list_round_trip(self):
        text = N.list_text(Rules.LIST)
        self.assertEqual(N.read_list(text), (Rules.LIST, []))
        self.assertTrue(N.read_list(text.replace('pending', 'fine'))[1])
        self.assertTrue(N.read_list(text + text.splitlines()[-1] + '\n')[1])
        self.assertTrue(N.read_list(text.replace('dir,', 'way,'))[1])
        entries, bad = N.read_list(text.replace(',w,', ',up,'))                 # named, and nothing after it trips on the row
        self.assertEqual((len(bad), list(entries)), (1, [('effect', 2)]))
        self.assertIn('missile 3: unknown kind, status or direction, or nothing off: missile pending up', bad[0])

    def test_not_finite(self):
        text = N.list_text(Rules.LIST)
        for v in ('nan', 'inf', '-inf'):
            self.assertIn('not finite', ' '.join(N.read_list(text.replace('a=1', 'a=' + v))[1]), v)
            for where in ('list', 'pair'):
                entries, got = copy.deepcopy(Rules.LIST), copy.deepcopy(Rules.GOT)
                (entries[('effect', 2)]['dirs'] if where == 'list' else got[('effect', 2)])['']['a'] = float(v)
                self.assertIn('not a finite number: a', ' '.join(N.compare(entries, Rules.SENT, got)), (v, where))

    def test_document(self):
        say = 'São **2 figuras enviadas** na lista: 1 efeitos e 1 mísseis.\n| Aceitas pelo dono | 0 |\n| Pendentes | 2 |'
        doc = '%s\n%s\n%s\n| efeito 2 | why |\n| míssil 3 | why |\n' % (say, N.BEGIN, N.END)
        self.assertEqual(len(N.doc_faults(doc, Rules.LIST)), 1)
        good = N.in_doc(doc, Rules.LIST)
        self.assertIn('oeste: `a` 1', good)
        self.assertEqual(N.doc_faults(good, Rules.LIST), [])
        self.assertEqual(len(N.doc_faults(good.replace('`a` 1', '`a` 9'), Rules.LIST)), 1)
        self.assertIn('Pendentes | 2', ' '.join(N.doc_faults(good.replace('Pendentes | 2', 'Pendentes | 21'), Rules.LIST)))
        self.assertIn('no reason', N.doc_faults(good.replace('| míssil 3 | why |', ''), Rules.LIST)[0])
        self.assertIn('not on the list', N.doc_faults(good + '| efeito 7 | why |\n', Rules.LIST)[0])


class Live(unittest.TestCase):
    """the command on a pair in memory: effects 1 (24 frames), 2 (a spark, then the drawing), 3 (blank), missile 1 (west fails)"""
    BAR = {'kinds': {'effect': {'check': {'phases': {'hi': 16}, 'colours': {'hi': 1}, 'ms': {'hi': 50}, 'art_h': {'hi': 5}}},
                     'missile': {'check': {k: {'hi': 24} for k in ('art_h', 'art_w')} | {'colours': {'hi': 1}, 'noise': {'hi': 0}}}}}

    def pair(self):
        ball, flat = T.shaded(r=11), np.zeros((32, 32, 4), np.uint8)
        flat[14:18, 4:28] = (120, 90, 60, 255)
        big = T.shaded(r=14)
        art = {(x, y): [flat] for x in range(3) for y in range(3)}
        art[(0, 1)] = [big]
        p = T.FakePair()
        p.add('e', {(0, 0): [ball] * 24}).add('e', {(0, 0): [T.dots(3), flat]}, ms=10).add('e', {(0, 0): [T.dots(0), T.dots(5)]})
        return p.add('m', art)

    def test_live(self):
        import craft_check as CC
        import datspr
        pair = self.pair()
        lua = ('\teffects = {\n\t\tnsf_long = {id = 1},\n\t\tnsf_spark = {id = 2},\n%s\t},\n\tmissiles = {\n\t\tnsf_shot = {id = 1},\n\t},\n')
        old = N.LIST, N.SENT, CC.load_bar, datspr.Dat, datspr.Spr, N.DOOR
        N.DOOR = None
        with tempfile.TemporaryDirectory() as d:
            try:
                N.LIST, N.SENT = os.path.join(d, 'l.csv'), os.path.join(d, 's.lua')
                CC.load_bar, datspr.Dat, datspr.Spr = lambda: self.BAR, lambda _p: pair, lambda _p: pair

                def run(entries, blank=''):
                    for path, text in ((N.LIST, N.list_text(entries)), (N.SENT, lua % blank)):
                        with open(path, 'w', encoding='utf-8', newline='\n') as f:
                            f.write(text)
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        rc = N.main(['live', 'DAT', 'SPR'])
                    return rc, out.getvalue()
                rc, out = run({})
                self.assertEqual(rc, 1)
                self.assertEqual(sorted(x.split(':')[0] for x in out.splitlines()[:-1]), ['FAIL  effect 1', 'FAIL  missile 1 w'])
                got = N.measure(pair, pair, [('effect', 1), ('missile', 1)], self.BAR)
                self.assertEqual(got[('effect', 1)]['']['phases'], 24)
                self.assertEqual(list(got[('missile', 1)]), ['w'])
                listed = {('effect', 1): entry('long', got[('effect', 1)]), ('missile', 1): entry('shot', got[('missile', 1)])}
                self.assertEqual(run(listed)[0], 0)
                rc, out = run(listed, '\t\tnsf_void = {id = 3},\n')
                self.assertEqual(rc, 1)
                self.assertIn('effect 3: fails and is not on the list: empty', out)
            finally:
                N.LIST, N.SENT, CC.load_bar, datspr.Dat, datspr.Spr, N.DOOR = old


class Layers(unittest.TestCase):
    """a table the door loads over the pack table swaps a figure: the new id is measured too"""

    def test_swapped_figure(self):
        import craft_check as CC
        import datspr
        pair = T.FakePair().add('e', {(0, 0): [T.shaded(r=11)] * 8}).add('e', {(0, 0): [T.dots(0)]})
        files = {'pack.lua': '\teffects = {\n\t\tnsf_a = {id = 1},\n\t},\n\tmissiles = {\n\t},\n',
                 'door.lua': 'pcall(dofile, "data/lib/more.lua")\n-- "data/lib/gone_ids.lua"\n',
                 'more.lua': 'pcall(dofile, "data/lib/new_ids.lua")\n',
                 'new_ids.lua': '\tpair = 122,\n\teffects = {\n\t\tnsf_a = {id = 2},\n\t},\n'}
        old = N.LIST, N.SENT, N.DOOR, N.PAIR, CC.load_bar, datspr.Dat, datspr.Spr
        with tempfile.TemporaryDirectory() as d:
            try:
                for n, text in dict(files, **{'l.csv': N.list_text({})}).items():
                    with open(os.path.join(d, n), 'w', encoding='utf-8', newline='\n') as f:
                        f.write(text)
                N.LIST, N.SENT, N.DOOR = (os.path.join(d, n) for n in ('l.csv', 'pack.lua', 'door.lua'))
                CC.load_bar, datspr.Dat, datspr.Spr = lambda: {'kinds': {'effect': {'check': {}}}}, lambda _p: pair, lambda _p: pair
                N.PAIR = 121
                self.assertEqual(N.sent_now(), {('effect', 1): {'a'}})
                N.PAIR = 122
                self.assertEqual(N.sent_now(), {('effect', 1): {'a'}, ('effect', 2): {'a'}})
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(N.main(['live', 'DAT', 'SPR']), 1)
                self.assertIn('effect 2: fails and is not on the list', out.getvalue())
            finally:
                N.LIST, N.SENT, N.DOOR, N.PAIR, CC.load_bar, datspr.Dat, datspr.Spr = old

    def test_the_real_door(self):
        names = {os.path.basename(p) for p in N.door_tables(N.DOOR)}
        self.assertLessEqual({'chaos_spellcraft4_spell_ids.lua', 'chaos_mega5_fx_ids.lua'}, names)


class Committed(unittest.TestCase):
    def test_check(self):
        entries, sent, bad = N.static()
        self.assertEqual(bad, [])
        self.assertGreater(len(sent), 300)

    def test_every_new_spell_is_read(self):
        texts = N.scripts(N.DATA)
        new = N.new_spell_scripts(N.DATA, texts)
        self.assertGreaterEqual(len([p for p in new if p.startswith('spells/chaos/') and not os.path.basename(p).startswith('_')]), 189)
        self.assertIn('spells/chaos/samurai/falling_petal_counter.lua', new)

    def test_accepted_only_by_the_owner(self):
        # the owner's decisions of 2026-12-22 and 2026-12-26 (9779, Hollow Momentum); an id joins this line only with a new one of theirs
        entries, _bad = N.read_list(N.read(N.LIST))
        effects = (7503, 7522, 7536, 7626, 8761, 8998, 9009, 9010, 9011, 9013, 9779)
        missiles = (269, 277, 279, 283, 294, 299, 301, 330, 338, 339, 353)
        self.assertEqual({k for k, e in entries.items() if e['status'] == 'accepted'},
                         {('effect', i) for i in effects} | {('missile', i) for i in missiles})


if __name__ == '__main__':
    unittest.main()
