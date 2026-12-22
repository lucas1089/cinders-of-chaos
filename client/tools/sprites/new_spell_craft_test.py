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


def entry(name, dirs, status='pending', swap=None):
    return {'name': name, 'spell': '1 Test', 'status': status, 'swap': swap, 'dirs': dirs}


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

    def test_not_measured(self):
        got = {k: v for k, v in self.GOT.items() if k != ('effect', 1)}
        self.one(N.compare(self.LIST, self.SENT, got), 'effect 1', 'not measured')

    def test_swap_holds_in_both_orders(self):
        entries = {('missile', 3): entry('shot', {'w': OFF}, swap=4), ('missile', 4): entry('shot', {'n': OFF}, 'accepted', swap=3)}
        got = {('missile', 3): {'w': OFF}, ('missile', 4): {'n': OFF}}
        for now in (3, 4):
            self.assertEqual(N.compare(entries, {('missile', now): {'shot'}}, got), [])
        self.assertEqual(N.counts(entries, {('missile', 3): {'shot'}}), {'accepted': 0, 'review': 0, 'pending': 1})
        self.assertEqual(N.counts(entries, {('missile', 4): {'shot'}}), {'accepted': 1, 'review': 0, 'pending': 0})
        self.assertEqual(len(N.on_table(entries, {('missile', 3): {'shot'}, ('missile', 4): {'shot'}})), 2)
        self.assertEqual(len(N.on_table(entries, {('missile', 5): {'shot'}})), 2)
        # the swap counts under the same name only
        self.assertEqual(len(N.on_table({('missile', 4): entries[('missile', 4)]}, {('missile', 3): {'other'}})), 1)

    def test_accepted_is_not_everyone(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = N.verdict([], self.LIST, self.SENT, 'x')
        self.assertEqual(rc, 0)
        self.assertIn('accepted by the owner 0, under evaluation 0, pending 2', out.getvalue())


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

    def test_document(self):
        doc = 'x\n%s\n%s\n| efeito 2 | why |\n| míssil 3 | why |\n' % (N.BEGIN, N.END)
        self.assertEqual(len(N.doc_faults(doc, Rules.LIST)), 1)
        good = N.in_doc(doc, Rules.LIST)
        self.assertIn('oeste: `a` 1', good)
        self.assertEqual(N.doc_faults(good, Rules.LIST), [])
        self.assertEqual(len(N.doc_faults(good.replace('`a` 1', '`a` 9'), Rules.LIST)), 1)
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
        old = N.LIST, N.SENT, CC.load_bar, datspr.Dat, datspr.Spr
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
                N.LIST, N.SENT, CC.load_bar, datspr.Dat, datspr.Spr = old


class Committed(unittest.TestCase):
    def test_check(self):
        entries, sent, bad = N.static()
        self.assertEqual(bad, [])
        self.assertGreater(len(sent), 300)

    def test_accepted_only_by_the_owner(self):
        # the owner's decisions of 2026-12-22; an id joins this line only with a new one of theirs
        entries, _bad = N.read_list(N.read(N.LIST))
        self.assertEqual({k for k, e in entries.items() if e['status'] == 'accepted'}, {('missile', 299), ('missile', 338)})

    def test_either_order_of_the_swap(self):
        """the committed list holds on the sent table with 333 / 308 and with 338 / 299 in their place"""
        entries, sent, _bad = N.static()
        for a, b in ((333, 338), (308, 299)):
            now, then = ('missile', a), ('missile', b)
            if then in sent:
                now, then = then, now
            sent = {(then if k == now else k): v for k, v in sent.items()}
        self.assertEqual(N.on_table(entries, sent), [])
        self.assertEqual(sum(N.counts(entries, sent).values()), 26)


if __name__ == '__main__':
    unittest.main()
