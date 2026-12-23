#!/usr/bin/env python3
"""python3 -I client/tools/sprites/forge_objects_test.py : the pair step of the Forge's objects (O1075): the rules of objects.json, the
sheets, the ids of the lots, the server table, and build / live / --trial on a synthetic pair. Needs numpy and Pillow."""
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402
import forge_objects as F  # noqa: E402
from datspr import Dat, Spr  # noqa: E402

ITEM = dict(key='ember_idol', cat='item', name='ember idol', name_pt='ídolo de brasa', kind='solid', w=1, h=2, frames=[3], ms=[120], patterns=[2, 1],
            light=[5, 206], minimap=192, offset=[8, 8], **{'from': 'teste'}, owner='2026-12-23 teste')
GROUND = dict(ITEM, key='ash_floor', name='ash floor', kind='ground', speed=110, h=1, frames=[1], ms=[100], patterns=[2, 2], light=None, offset=[0, 0])
OUTFIT = dict(key='ash_guard', cat='outfit', name='ash guard', name_pt='guarda de cinza', w=2, h=2, frames=[1, 4], ms=[300, 100], layers=2, offset=[-3, 6],
              **{'from': 'teste'}, owner='2026-12-23 teste')


class Objects(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.root = os.path.join(self.dir, 'art')
        self.table = os.path.join(self.dir, 'items', 'forge_objects.csv')
        os.makedirs(self.root)
        os.makedirs(os.path.dirname(self.table))
        self.lots([ITEM, GROUND, OUTFIT])

    def lots(self, objects, **kw):
        lot = dict(dict(pair=123, first_item=102, first_outfit=3), **kw)
        lot['objects'] = [self.sheet(copy.deepcopy(o), n) for n, o in enumerate(objects)]
        self.write(dict(lots=[lot]))

    def write(self, data):
        with open(os.path.join(self.root, 'objects.json'), 'w', encoding='utf-8') as f:
            f.write(F.text_of(data))
        try:
            text = F.table_text(data)
        except (KeyError, TypeError):
            return
        with open(self.table, 'w', encoding='utf-8', newline='') as f:
            f.write(text)

    def sheet(self, o, seed):
        w, h = F.sheet_size(o)
        r = np.random.default_rng(seed)
        a = np.zeros((h, w, 4), np.uint8)
        on = r.random((h, w)) < 0.3
        a[on] = np.concatenate([r.integers(0, 255, (on.sum(), 3)), np.full((on.sum(), 1), 255)], 1)
        path = os.path.join(self.root, o['key'] + '.png')
        Image.fromarray(a, 'RGBA').save(path)
        o['sha256'] = hashlib.sha256(F.read_bytes(path)).hexdigest()
        return o

    def problems(self):
        return F.problems(self.root, self.table)

    def test_the_committed_objects(self):
        self.assertEqual(F.problems(), [])

    def test_rules(self):
        self.assertEqual(self.problems(), [])
        good = F.read(self.root)
        for path, value, word in ((('key',), 'Ember', 'chave'), (('w',), 9, 'tamanho'), (('w',), True, 'tamanho'), (('frames',), [0], 'quadros'), (('ms',), [5], 'tempo'), (('kind',), 'x', 'tipo'),
                                  (('patterns',), [1], 'padr'), (('light',), [20, 1], 'luz'), (('minimap',), 216, 'minimapa'), (('offset',), [999, 0], 'deslocamento'), (('owner',), '', 'owner'),
                                  (('name',), 'a "b"', 'name'), (('sha256',), 'x', 'sheet'), (('frames',), [2], 'px')):
            d = copy.deepcopy(good)
            d['lots'][0]['objects'][0][path[0]] = value
            self.write(d)
            self.assertTrue(any(word in p for p in self.problems()), (path, value, self.problems()))
        d = copy.deepcopy(good)
        d['lots'][0]['objects'][1]['key'] = 'ember_idol'
        self.write(d)
        self.assertTrue(any('twice' in p for p in self.problems()))
        self.write(good)
        open(os.path.join(self.root, 'left.png'), 'w').close()
        self.assertEqual(self.problems(), ['left.png belongs to no object'])
        os.remove(os.path.join(self.root, 'left.png'))
        with open(os.path.join(self.dir, 'items', 'other.csv'), 'w') as f:
            f.write('server_id,name\n4103,x\n')
        self.assertEqual(self.problems(), ['ash_floor: server id 4103 is in other.csv'])

    def test_lots_follow_each_other(self):
        d = F.read(self.root)
        d['lots'].append(dict(pair=124, first_item=103, first_outfit=4, objects=[]))
        self.write(d)
        self.assertEqual(len(self.problems()), 1)
        d['lots'][1]['first_item'] = 104
        self.write(d)
        self.assertEqual(self.problems(), [])

    def test_the_server_table(self):
        rows = [r.split(',') for r in F.table_text(F.read(self.root)).splitlines()[1:]]
        self.assertEqual([r[:4] for r in rows], [['4102', '102', '123', 'ember_idol'], ['4103', '103', '123', 'ash_floor']])
        self.assertEqual(rows[0][7:], ['0', str(F.SOLID | F.PATH | F.ANIM), '0', '0', '5', '206', '0'])
        self.assertEqual(rows[1][7:], ['1', '0', '0', '110', '0', '0', '0'])

    def test_build_and_live_on_a_synthetic_pair(self):
        c = t.Case()
        self.addCleanup(shutil.rmtree, c.dir, True)
        base = t.good_parts()
        items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([1])])]
        dat, spr = c.pair(base[0], items, *base[2:5])
        n = Dat(dat).counts
        self.assertEqual(n[0], 101)
        self.lots([ITEM, GROUND, OUTFIT], first_outfit=n[1] + 1)
        quiet = lambda *_a: None  # noqa: E731
        out = os.path.join(self.dir, 'out')
        got = F.build(dat, spr, out, root=self.root, log=quiet)
        self.assertEqual(got, [('ember_idol', 102), ('ash_floor', 103), ('ash_guard', n[1] + 1)])
        new = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(new[0])
        self.assertEqual(d.counts, (103, n[1] + 1, n[2], n[3]))
        self.assertEqual(d.items[2].flags, dict(notwalkable=True, notmoveable=True, blockpath=True, light=(5, 206), displacement=(8, 8), animateAlways=True, minimap=192))
        self.assertEqual(d.outfit(n[1] + 1).flags, dict(displacement=(65533, 6)))
        self.assertEqual(F.live(*new, root=self.root, assets=123, log=quiet), [])
        self.assertEqual(F.live(dat, spr, root=self.root, assets=122, log=quiet), [], 'pending')
        self.assertEqual(len(F.live(dat, spr, root=self.root, assets=123, log=quiet)), 3)
        with self.assertRaises(SystemExit):
            F.build(dat, spr, out, root=self.root, log=quiet)
        self.assertTrue(cp.check(*new, auras={2}, old=(dat, spr)).ok)
        # another drawing at the same key is found
        o = F.read(self.root)['lots'][0]['objects'][0]
        self.sheet(o, 99)
        self.assertTrue(F.live(*new, root=self.root, assets=123, log=quiet))
        # an older pair: refused, padded with --trial
        self.lots([ITEM], first_item=110, first_outfit=n[1] + 1)
        with self.assertRaises(SystemExit):
            F.build(dat, spr, os.path.join(self.dir, 'o2'), root=self.root, log=quiet)
        self.assertEqual(F.build(dat, spr, os.path.join(self.dir, 'o3'), trial=True, root=self.root, log=quiet), [('ember_idol', 110)])
        self.assertFalse(any(any(q.sprites) for q in Dat(os.path.join(self.dir, 'o3', 'Tibia.dat')).items[2:10]))
        self.lots([ITEM], first_item=101, first_outfit=n[1] + 1)
        with self.assertRaises(SystemExit):
            F.build(dat, spr, os.path.join(self.dir, 'o4'), trial=True, root=self.root, log=quiet)
        self.assertEqual([f for f in os.listdir(self.dir) if f.startswith('forge_objects_')], [], 'no work folder left')


if __name__ == '__main__':
    unittest.main()
