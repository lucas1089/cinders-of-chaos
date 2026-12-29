#!/usr/bin/env python3
"""Tests of the fixed areas of a campaign world (O1290, world_fixed.py) on a small made-up world: the four plans land at the positions their
configs name, with ground under every arrival, a way out, their monsters; the campaign's own tiles keep their bytes; install_world.py lets these
boxes into the instance grids and nothing beside them. Needs luajit (the plans are compiled) and numpy."""
import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import install_world as IW  # noqa: E402
import world_fixed as F  # noqa: E402
import world_gen as WG  # noqa: E402
from world_extras import OtbmDoc  # noqa: E402

CHAOS = os.path.join(SERVER, 'data', 'scripts', 'chaos')
GRASS, EXIT = 4526, 47951


def named(file, plan):
    """the arrival a config names for a plan: at + arrival"""
    with open(os.path.join(CHAOS, file), encoding='utf-8') as f:
        text = f.read()
    text = text[text.index('"%s"' % plan):]
    at = [int(v) for v in re.search(r'at = \{x = (\d+), y = (\d+), z = (\d+)\}', text).groups()]
    off = [int(v) for v in re.search(r'arrival = \{(\d+), (\d+), (\d+)\}', text).groups()]
    return tuple(a + b for a, b in zip(at, off))


def world(out):
    tiles = {(x, y, 7): dict(ground=GRASS, items=[], flags=1) for x in range(40000, 40020) for y in range(40000, 40020)}
    w = dict(tiles=tiles, towns=[(1, 'Brenmoor', (40005, 40005, 7))])
    paths = {k: os.path.join(out, 'w' + v) for k, v in dict(otbm='.otbm', spawn='-spawn.xml', house='-house.xml', manifest='.json').items()}
    data = WG.world_otbm(tiles, {}, {}, w['towns'], 'a world', 'w-spawn.xml', 'w-house.xml')
    for k, raw in dict(otbm=data, spawn=WG.merged_spawns([]).encode(), house=WG.house_xml([]).encode(),
                       manifest=b'{"id": "w", "schema": "chaos-world/1"}').items():
        with open(paths[k], 'wb') as f:
            f.write(raw)
    return w, paths, data


class Fixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.w, cls.paths, cls.before = world(cls.tmp.name)
        cls.n = F.join(cls.w, cls.paths, log=lambda *_a: None)
        with open(cls.paths['otbm'], 'rb') as f:
            cls.after = f.read()
        cls.tiles = dict(OtbmDoc(cls.after).tiles())
        with open(cls.paths['manifest'], encoding='utf-8') as f:
            cls.rows = {r['id']: r for r in json.load(f)['fixed']}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_world_keeps_its_bytes(self):
        cut = self.before.index(bytes([0xFE, WG.T_TOWNS]))
        self.assertEqual(self.n, len(IW.FIXED))
        self.assertTrue(self.after.startswith(self.before[:cut]) and self.after.endswith(self.before[cut:]))
        self.assertEqual({p for p in self.tiles if p[0] >= 40000}, set(self.w['tiles']))

    def test_every_config_arrives_on_ground(self):
        for file, plan in (('memorial_config.lua', 'capital_memorial'), ('chronicle_config.lua', 'chronicle_cinderscar_breach'),
                           ('chronicle_config.lua', 'chronicle_ossuary_stair'), ('idlehall_config.lua', 'idle_hall')):
            row, at = self.rows[plan], named(file, plan)
            self.assertEqual(tuple(row['arrival']), at, plan)
            self.assertTrue(self.tiles[at][2], plan)
            self.assertTrue(any(isinstance(i, dict) and i.get('a') == EXIT for i in self.tiles[tuple(row['exit'])][2]), plan)

    def test_the_monsters(self):
        root = ET.parse(self.paths['spawn']).getroot()
        at = [(int(s.get('centerx')) + int(m.get('x')), int(s.get('centery')) + int(m.get('y')), int(s.get('centerz'))) for s in root for m in s]
        self.assertEqual(len(at), sum(r['monsters'] for r in self.rows.values()))
        self.assertGreater(len(at), 100)
        self.assertEqual([p for p in at if p not in self.tiles], [])

    def test_the_installer(self):
        world = IW.find_world(self.tmp.name)
        bad, keys = IW.check_map(world)
        self.assertEqual((bad, IW.grid_overlap(keys)), ([], []))
        x1, y1, x2, _y2 = IW.fixed_box(IW.fixed_plan('chronicle/capital_memorial')[1])
        one = [x | y << 16 | 7 << 32 for x, y in ((x1, y1), (x2 + 1, y1))]
        self.assertEqual([n for _name, n, _box in IW.grid_overlap(one)][:1], [1], 'only the tile beside the box is refused')

    def test_two_areas_on_one_tile(self):
        with tempfile.TemporaryDirectory() as out:
            w, paths, data = world(out)
            w['tiles'][tuple(self.rows['idle_hall']['arrival'])] = dict(ground=GRASS, items=[], flags=0)
            with self.assertRaises(F.FixedError):
                F.join(w, paths, log=lambda *_a: None)
            with open(paths['otbm'], 'rb') as f:
                self.assertEqual(f.read(), data)


if __name__ == '__main__':
    unittest.main()
