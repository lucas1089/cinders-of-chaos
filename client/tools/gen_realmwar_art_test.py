#!/usr/bin/env python3
"""Tests of gen_realmwar_art.py (O864): alpha 0 / 144 / 255 only, seamless tiles, the speck counts reached, the same bytes
twice, embers warm and feathers pale, the counts named by realmwarlogic.lua L.ART.

  python3 -I client/tools/gen_realmwar_art_test.py   (Pillow; CI uses the fx venv)
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_realmwar_art as G  # noqa: E402

LOGIC = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_realmwar', 'realmwarlogic.lua')


class ArtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made = G.images()

    def test_rules(self):
        self.assertEqual(G.problems(self.made), [])
        self.assertEqual(sorted(self.made), sorted(G.COUNTS))

    def test_deterministic(self):
        again = G.images()
        for name, img in self.made.items():
            self.assertEqual(img.tobytes(), again[name].tobytes(), name)

    def test_counts_reached(self):
        # every speck was placed: the minimum distance leaves room for the count
        for i, (name, kind, count, _size, dist) in enumerate(G.LAYERS):
            rng = G.Lcg(8640 + 53 * i)
            self.assertEqual(len(G.spots(rng, count, dist)), count, name)

    def test_sparse_and_not_empty(self):
        for name, img in self.made.items():
            opaque = sum(1 for a in img.getchannel('A').tobytes() if a)
            self.assertGreater(opaque, G.COUNTS[name] * 3, name)
            self.assertLess(opaque, G.SIZE * G.SIZE // 40, name + ': sparse')

    def test_warm_and_pale(self):
        for name, img in self.made.items():
            raw = img.tobytes()
            px = [raw[k:k + 4] for k in range(0, len(raw), 4) if raw[k + 3]]
            r = sum(p[0] for p in px) / len(px)
            b = sum(p[2] for p in px) / len(px)
            if name.startswith('ember'):
                self.assertGreater(r - b, 100, name + ': warm')
            else:
                self.assertGreater(b, 120, name + ': pale')

    def test_seamless(self):
        # a speck near an edge continues on the other side: the wrap of put() leaves no cut half
        img = G.Image.new('RGBA', (G.SIZE, G.SIZE), (0, 0, 0, 0))
        px = img.load()
        G.ember(px, G.Lcg(1), G.SIZE - 1, G.SIZE - 1, 2)
        self.assertEqual(px[0, 0][3], 255, 'the core wraps to the far corner')

    def test_logic_counts(self):
        with open(LOGIC, encoding='utf-8') as f:
            text = f.read()
        m = re.search(r'^L\.ART = \{(.*?)\}', text, re.M)
        self.assertIsNotNone(m)
        art = dict((k, int(v)) for k, v in re.findall(r'(\w+) = (\d+)', m.group(1)))
        self.assertEqual(art, G.COUNTS)


if __name__ == '__main__':
    unittest.main()
