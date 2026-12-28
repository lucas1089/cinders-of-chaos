#!/usr/bin/env python3
"""python3 -I server/tools/gen_revealed_map_test.py: the whole map as an explored client minimap (gen_revealed_map.py, O1219) on a
synthetic world map and items folder (made here, no real map). Needs numpy."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

warnings.simplefilter('ignore', ResourceWarning)   # the map readers of tools/map leave files to the garbage collector
try:
    import numpy as np
except ImportError:
    testskip.skip('numpy', 'numpy is needed (CI uses the fx venv):')
    sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))
import audit_map_synth as S  # noqa: E402
import gen_revealed_map as G  # noqa: E402

GRASS, NEWGROUND, WALL, COIN = 100, 101, 200, 400
DAY = 24 * 3600


class World(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.server = os.path.join(self.d, 'server')
        self.items = os.path.join(self.server, 'data', 'items')
        os.makedirs(os.path.join(self.server, 'data', 'world'))
        S.write_items(self.items, {
            GRASS: dict(name='grass', group=1), NEWGROUND: dict(name='new ground', group=1),
            WALL: dict(name='stone wall', flags=1, order=2), COIN: dict(name='coin', flags=32 | 64)})
        with open(os.path.join(self.server, 'config.lua'), 'w') as f:
            f.write('mapName = "world"\n')
        self.map = os.path.join(self.server, 'data', 'world', 'world.otbm')
        self.tiles = {(1000, 2000, 7): dict(items=[GRASS]), (1001, 2000, 7): dict(items=[GRASS, WALL]),
                      (1002, 2000, 7): dict(items=[NEWGROUND]), (1003, 2000, 7): dict(items=[GRASS, COIN]),
                      (1100, 2000, 8): dict(items=[GRASS])}
        self.write_map()
        self.colours = os.path.join(self.d, 'colours.txt')
        with open(self.colours, 'w') as f:
            f.write('# test\n100 24\n200-201 129\n')
        self.out, self.ptr = os.path.join(self.d, 'out'), os.path.join(self.d, 'ptr.json')

    def write_map(self):
        with open(self.map, 'wb') as f:
            f.write(S.map_bytes(self.tiles))

    def build(self, **kw):
        return G.build(self.map, self.items, self.out, self.ptr, colours=self.colours, **kw)

    def test_the_file_reads_back_as_an_explored_map(self):
        doc, made = self.build()
        self.assertTrue(made)
        with open(os.path.join(self.out, doc['name']), 'rb') as f:
            data = f.read()
        self.assertEqual((doc['size'], doc['sha256'], doc['name']), (len(data), hashlib.sha256(data).hexdigest(), doc['sha256'][:32] + '.otmm'))
        self.assertEqual((doc['tiles'], doc['blocks']), (5, 2))
        blocks = G.read_otmm(data)
        self.assertEqual(sorted(blocks), [(960, 1984, 7), (1088, 1984, 8)])

        def at(x, y, z):
            return blocks[(x // 64 * 64, y // 64 * 64, z)][(y % 64) * 64 + x % 64]
        self.assertEqual((at(1000, 2000, 7)['flags'], at(1000, 2000, 7)['color'], at(1000, 2000, 7)['ground']), (G.F_SEEN, 24, GRASS))
        wall = at(1001, 2000, 7)
        self.assertEqual((wall['flags'] & G.F_NOT_WALKABLE, wall['color']), (G.F_NOT_WALKABLE, 129))
        self.assertEqual(at(1002, 2000, 7)['color'], G.UNKNOWN_GROUND, 'a ground without a colour is no hole')
        self.assertEqual(at(1003, 2000, 7)['color'], 24, 'a dropped coin is not on the map')
        self.assertEqual((at(1004, 2000, 7)['flags'], at(1004, 2000, 7)['color']), (0, G.UNSEEN), 'no tile, nothing seen')
        self.assertEqual(int(sum(np.count_nonzero(b['flags'] & G.F_SEEN) for b in blocks.values())), 5)

    def test_the_same_world_makes_nothing_again(self):
        doc, _ = self.build(now=1000)
        again, made = self.build(now=2000)
        self.assertEqual((made, again), (False, doc))
        forced, made = self.build(now=3000, force=True)
        self.assertEqual((made, forced['sha256'], forced['built']), (True, doc['sha256'], 3000))
        os.remove(os.path.join(self.out, doc['name']))
        self.assertTrue(self.build()[1], 'a missing file is made again')
        with open(self.ptr, 'w') as f:
            f.write('{broken')
        self.assertTrue(self.build()[1], 'a broken pointer is no answer')
        self.assertEqual(G.read_pointer(self.ptr)['name'], doc['name'])

    def test_a_new_world_replaces_the_file_after_a_day(self):
        import time
        now = int(time.time())
        old, _ = self.build(now=now)
        os.utime(os.path.join(self.out, old['name']), (now - 9 * DAY, now - 9 * DAY))
        with open(os.path.join(self.out, 'other.txt'), 'w') as f:
            f.write('x')
        self.tiles[(1004, 2000, 7)] = dict(items=[GRASS])
        self.write_map()
        new, made = self.build(now=now)
        self.assertTrue(made and new['name'] != old['name'])
        self.assertIn(old['name'], os.listdir(self.out), 'clients may still be reading it')
        self.build(now=now + 2 * DAY, force=True)
        self.assertEqual(sorted(os.listdir(self.out)), sorted([new['name'], 'other.txt']))

    def test_the_command(self):
        cmd = [sys.executable, '-I', os.path.join(HERE, 'gen_revealed_map.py'), self.server, '--out', self.out, '--pointer', self.ptr]
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.splitlines()[0]), (0, 'revealmap=built'), r.stderr)
        self.assertEqual(subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines()[0], 'revealmap=current')
        with open(self.ptr) as f:
            self.assertEqual(json.load(f)['tiles'], 5)
        os.remove(self.map)
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertTrue(r.returncode == 1 and 'gen_revealed_map:' in r.stderr and 'Traceback' not in r.stderr, r.stderr)

    def test_the_committed_colours(self):
        c = G.read_colours()
        self.assertGreater(np.count_nonzero(c), 1000)


if __name__ == '__main__':
    unittest.main()
