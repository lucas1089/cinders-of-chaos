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
import forge_objects as F
import forge_recipes as R  # noqa: E402
from datspr import Dat, Spr  # noqa: E402

ITEM = dict(key='ember_idol', cat='item', name='ember idol', name_pt='ídolo de brasa', kind='solid', w=1, h=2, frames=[3], ms=[120], patterns=[2, 1],
            light=[5, 206], minimap=192, offset=[8, 8], **{'from': 'teste'}, owner='2026-12-23 teste')
BURST = dict(key='ash_burst', cat='effect', name='ash burst', name_pt='estouro de cinza', w=2, h=1, frames=[3], ms=[80], headings=4, dx=1, dy=0, element='fire',
             **{'from': 'teste'}, owner='2026-12-23 teste')
SPIKE = dict(BURST, key='ash_spike', cat='missile', name='ash spike', w=1, h=1, frames=[2], dx=0)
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
        for name in os.listdir(self.root):
            os.remove(os.path.join(self.root, name))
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
        self.assertEqual(F.problems(repo=F.REPO), [])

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

    def test_side_fits_the_size_byte(self):
        # O1172: an item of 8 tiles broke the pair build, 32 x 8 does not fit in the size byte
        for o in (ITEM, OUTFIT):
            self.assertTrue(any('7 tiles' in q for q in F.object_errors(dict(o, w=8))))
            self.assertFalse(any('tiles' in q for q in F.object_errors(dict(o, w=7, h=7))))

    def test_effects_and_projectiles(self):
        c = t.Case()
        self.addCleanup(shutil.rmtree, c.dir, True)
        dat, spr = c.pair(*t.good_parts()[:5])
        n = Dat(dat).counts
        quiet = lambda *_a: None  # noqa: E731
        first = dict(first_item=n[0] + 1, first_outfit=n[1] + 1, first_effect=n[2] + 1, first_missile=n[3] + 1)
        self.lots([SPIKE, BURST, ITEM, dict(BURST, key='ash_ring', name='ash ring', headings=1)], **first)
        self.assertEqual(self.problems(), [])
        out = os.path.join(self.dir, 'fx')
        self.assertEqual(F.build(dat, spr, out, root=self.root, log=quiet), [('ash_spike', n[3] + 1), ('ash_burst', n[2] + 1), ('ember_idol', n[0] + 1), ('ash_ring', n[2] + 5)])
        new = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        self.assertEqual(Dat(new[0]).counts, (n[0] + 1, n[1], n[2] + 5, n[3] + 1))
        self.assertTrue(cp.check(*new, auras={2}, old=(dat, spr)).ok)
        self.sheet(F.read(self.root)['lots'][0]['objects'][1], 77)
        self.assertTrue(any('differs' in q for q in F.live(*new, root=self.root, assets=123, log=quiet)), 'another drawing is found')
        self.lots([BURST], **dict(first, first_effect=n[2] + 4, first_missile=n[3] + 3))
        with self.assertRaises(SystemExit):
            F.build(dat, spr, os.path.join(self.dir, 'x'), root=self.root, log=quiet)
        F.build(dat, spr, os.path.join(self.dir, 'y'), trial=True, root=self.root, log=quiet)
        self.assertEqual(Dat(os.path.join(self.dir, 'y', 'Tibia.dat')).counts, (n[0], n[1], n[2] + 7, n[3] + 2))
        self.assertEqual(sorted(os.listdir(os.path.join(self.dir, 'y'))), ['Tibia.dat', 'Tibia.spr'], 'nothing but the pair')
        for k, v, word in (('headings', 3, 'direções'), ('element', 'x', 'elemento'), ('dx', 2, 'centro'), ('frames', [2, 2], 'quadros')):
            self.assertTrue(any(word in q for q in F.object_errors(dict(BURST, **{k: v}))), k)
        self.assertTrue(any('3 tiles' in q for q in F.object_errors(dict(SPIKE, w=4))))

    def test_the_effect_files(self):
        data = dict(lots=[dict(pair=123, first_item=1, first_outfit=1, first_effect=10443, first_missile=447, objects=[BURST, SPIKE])])
        got = F.fx_files(data, F.REPO)
        self.assertEqual(sorted(got), sorted([F.FX_LUA, F.FX_TAGS, F.FX_HD, F.FX_WIDE]))
        self.assertIn('ash_burst = {id = 10443, dirs = 4, dx = 1, dy = 0, ms = 240, el = "fire", pair = 123},', got[F.FX_LUA])
        self.assertIn('\n10446,fo_ash_burst_w,fire\n', got[F.FX_TAGS])
        self.assertIn('\t[447] = 4,\n', got[F.FX_WIDE])
        self.assertEqual(sum(F.HD_REASON in q for q in got[F.FX_HD].splitlines()), 5)
        none = F.fx_files(dict(lots=[]), F.REPO)
        now = F.read_bytes(os.path.join(F.REPO, F.FX_TAGS)).decode().splitlines(True)
        self.assertEqual(none[F.FX_TAGS], ''.join(q for q in now if ',' + F.FX_PREFIX not in q), 'the other rows stay as they are')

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

    def test_recipes(self):
        """an item made from an item of the pair: no picture in the folder, drawn at the build, held by its pixels"""
        c = t.Case()
        self.addCleanup(shutil.rmtree, c.dir, True)
        base = t.good_parts()
        dat, spr = c.pair(base[0], [t.entry(bytes([17]), [t.group([1])])] * 2, *base[2:5])
        first = Dat(dat).counts[1] + 1
        pair = (Dat(dat), Spr(spr))
        plain = R.sheet_of(*pair, 100)[0]
        o = dict(GROUND, key='cold_floor', name='cold floor', w=1, h=1, frames=[1], ms=[120], patterns=[1, 1], recipe=dict(item=100, colour=dict(tint='2040c0', much=100), paint=[[0, 0, 2, 'ffffff']]))
        sheet = R.render(*pair, o['recipe'])[0]
        self.assertEqual(sheet[0, 1].tolist(), [255] * 4)
        self.assertFalse(np.array_equal(sheet, plain))
        self.assertEqual(R.paint(plain, R.runs(plain, sheet)).tolist(), sheet.tolist())
        o['sha256'] = F.digest_of(sheet)
        def lot(q):
            for name in os.listdir(self.root):
                os.remove(os.path.join(self.root, name))
            self.write(dict(lots=[dict(pair=123, first_item=102, first_outfit=first, objects=[q])]))
        lot(o)
        self.assertEqual(self.problems(), [])
        quiet = lambda *_a: None  # noqa: E731
        out = os.path.join(self.dir, 'r')
        self.assertEqual(F.build(dat, spr, out, root=self.root, log=quiet), [('cold_floor', 102)])
        new = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        self.assertEqual(F.live(*new, root=self.root, assets=123, log=quiet), [])
        np.testing.assert_array_equal(R.sheet_of(Dat(new[0]), Spr(new[1]), 102)[0], sheet)
        lot(dict(o, sha256='0' * 64))
        with self.assertRaises(SystemExit):
            F.build(dat, spr, os.path.join(self.dir, 'r2'), root=self.root, log=quiet)
        self.assertTrue(F.live(*new, root=self.root, assets=123, log=quiet))
        lot(dict(o, recipe=dict(item=102)))
        self.assertTrue(any('earlier pair' in p for p in self.problems()))
        for bad in (dict(item=100, colour=dict(hue=181)), dict(item=100, edge=dict(piece='x')), dict(item=100, paint=[[0, 0, 0, '']]), dict(item=5), dict(item=100, more=1)):
            self.assertTrue(F.object_errors(dict(o, recipe=bad)), bad)

    def test_edges_meet(self):
        """the 12 pieces: a side starts and ends on its line, a bend is its two sides, a corner lies in its corner"""
        for seed in range(6):
            m = {p: R.edge_mask(p, seed, 3, 9) for p in R.PIECES}
            self.assertEqual({int(m[p][:, k].sum()) for p in 'ns' for k in (0, 31)} | {int(m[p][k].sum()) for p in 'ew' for k in (0, 31)}, {9})
            for p in ('dnw', 'dne', 'dse', 'dsw'):
                self.assertTrue((m[p] >= (m[p[1]] | m[p[2]])).all())
                self.assertTrue((m['c' + p[1:]] <= (m[p[1]] & m[p[2]])).all())
            self.assertFalse(m['cnw'][12:].any() or m['cnw'][:, 12:].any())


if __name__ == '__main__':
    unittest.main()
