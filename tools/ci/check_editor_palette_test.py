#!/usr/bin/env python3
"""Tests of check_editor_palette.py on synthetic tables: python3 -I tools/ci/check_editor_palette_test.py"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_editor_palette as c  # noqa: E402

PIECES = c.PIECES


def table():
    rows = ['client_id,server_id,key,kind,mode,name,size,otb_group,otb_flags,top_order,speed,light_level,light_color,extra',
            '1,100,ground_moss,ground,new,moss,1x1,1,0,0,150,0,0,']
    for n, p in enumerate(PIECES):
        rows.append('%d,%d,border_moss_%s,border,new,moss %s,1x1,0,8192,1,0,0,0,piece=%s' % (2 + n, 101 + n, p, p, p))
    rows.append('20,200,water_deep,water,new,deep,1x1,1,0,0,0,0,0,')
    return '\n'.join(rows) + '\n'


def good():
    order = ('n', 'e', 's', 'w', 'nw', 'ne', 'sw', 'se', 'in_nw', 'in_ne', 'in_se', 'in_sw')
    ids = {p: 101 + PIECES.index(p) for p in PIECES}
    brushes = {'borders': {'cinders_moss': [0] + [ids[p] for p in order]},
               'grounds': {'cinders moss': {'items': [[100, 100]], 'lookid': 100, 'zorder': 3600,
                                            'borders': [{'align': 'outer', 'border': 'cinders_moss', 'to': '*'}]}}}
    tilesets = {'terrain': {'Cinders': [100, 200]}, 'raw': {'Cinders border pieces': sorted(ids.values())}}
    return brushes, tilesets


class T(unittest.TestCase):
    def run_check(self, brushes, tilesets, csv_text=None, nature_text=None):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'a.csv'), 'w', encoding='utf-8') as f:
                f.write(csv_text or table())
            nature = None
            if nature_text:
                nature = os.path.join(d, 'n.csv')
                with open(nature, 'w', encoding='utf-8') as f:
                    f.write(nature_text)
            with open(os.path.join(d, 'cinders_brushes.json'), 'w') as f:
                json.dump(brushes, f)
            with open(os.path.join(d, 'cinders_tilesets.json'), 'w') as f:
                json.dump(tilesets, f)
            return c.check(d, os.path.join(d, 'a.csv'), nature=nature, skykit=None, crypt_kit=None, pack_tiles=None, pack_decor3=None,
                           pack_decor4=None, waterfalls=None, heaven=None, void_lip=None, realms=None, two_realms=None)

    def test_good(self):
        self.assertEqual(self.run_check(*good()), [])

    def test_sky(self):
        # the ruined heaven (O857), heaven (O863) and void lip (O906) brushes: the committed files pass; a piece out of
        # its palette, a brush missing a variant, a lip set short, a void lip set short are reported
        sky = c.read_sky()
        self.assertEqual(len(sky), 115 + 72 + 42)
        b0 = json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8'))
        t0 = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
        marble = 'cinders ruined heaven cracked sky marble'
        for mut, want in ((lambda b, t: t['raw'].__setitem__('Cinders sky void lips', t['raw']['Cinders sky void lips'][1:]),
                           'sky sky_sky_marble_voidlip_n'),
                          (lambda b, t: t['terrain'].__setitem__('Cinders heaven', t['terrain']['Cinders heaven'][1:]),
                           'sky sky_heaven_marble_a'),
                          (lambda b, t: b['grounds'][marble]['items'].pop(), 'sky family sky_marble: want one'),
                          (lambda b, t: b['borders']['cinders_sky_rot_lip'].__setitem__(3, b['borders']['cinders_sky_rot_lip'][4]),
                           'sky family sky_rot: no border set'),
                          (lambda b, t: b['borders']['cinders_heaven_voidedge'].__setitem__(1, b['borders']['cinders_heaven_voidedge'][2]),
                           'void lip set heaven')):
            b, t = json.loads(json.dumps(b0)), json.loads(json.dumps(t0))
            mut(b, t)
            with tempfile.TemporaryDirectory() as d:
                json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
                json.dump(b, open(os.path.join(d, 'cinders_brushes.json'), 'w'))
                probs = c.check(d)
            self.assertTrue(any(p.startswith(want) for p in probs), (want, probs[:3]))

    def test_committed_files_with_the_sky_kit(self):
        # the real files and tables: the kit cliff (kind cliff) fills only the slots of cinders_kit_cliff (O885)
        self.assertEqual(c.check(), [])
        with open(os.path.join(c.CINDERS, 'cinders_brushes.json')) as f:
            b = json.load(f)
        with open(os.path.join(c.CINDERS, 'cinders_tilesets.json')) as f:
            t = json.load(f)
        b['borders']['cinders_kit_cloud_rim'][1] = b['borders']['cinders_kit_cliff'][8]   # cse: the inner corner, one id
        with tempfile.TemporaryDirectory() as d:
            for name, obj in (('cinders_brushes.json', b), ('cinders_tilesets.json', t)):
                with open(os.path.join(d, name), 'w') as f:
                    json.dump(obj, f)
            probs = c.check(d)
        self.assertTrue(any('cinders_kit_cloud_rim slot 1' in p and 'cliff' in p for p in probs), probs)

    def test_committed_with_the_crypt_kit(self):
        # the committed files with art_items.csv and the crypt kit table of pair 105 (O886)
        self.assertEqual(c.check(), [])

    def test_crypt_piece_in_no_palette(self):
        with tempfile.TemporaryDirectory() as d:
            t = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
            t['raw']['Cinders crypt'] = t['raw']['Cinders crypt'][1:]
            json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
            json.dump(json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8')),
                      open(os.path.join(d, 'cinders_brushes.json'), 'w'))
            self.assertTrue(any(p.startswith('crypt kit ') and 'in no palette' in p for p in c.check(d)))

    def test_pack_tiles(self):
        # the pack tiles of pair 110 (O910): a piece out of its palette, a family brush missing a ground, an edge set short
        b0 = json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8'))
        t0 = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
        self.assertIn('Cinders wildwood', t0['terrain'])
        for mut, want in ((lambda b, t: t['raw'].__setitem__('Cinders wildwood', t['raw']['Cinders wildwood'][1:]),
                           'pack tile '),
                          (lambda b, t: b['grounds']['cinders wildwood grass']['items'].pop(), 'pack tile family wild_grass'),
                          (lambda b, t: b['borders']['cinders_deep_moss'].__setitem__(3, b['borders']['cinders_deep_moss'][4]),
                           'pack tile family deep_moss')):
            b, t = json.loads(json.dumps(b0)), json.loads(json.dumps(t0))
            mut(b, t)
            with tempfile.TemporaryDirectory() as d:
                json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
                json.dump(b, open(os.path.join(d, 'cinders_brushes.json'), 'w'))
                probs = c.check(d)
            self.assertTrue(any(p.startswith(want) for p in probs), (want, probs[:3]))
    def test_decor3_piece_in_no_palette(self):
        # the decor of pair 112 (O912): a piece dropped from its palette is reported, the committed files pass
        self.assertEqual(len(c.read_decor3()), 123)
        with tempfile.TemporaryDirectory() as d:
            t = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
            t['raw']['Cinders swamp decor'] = t['raw']['Cinders swamp decor'][1:]
            json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
            json.dump(json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8')),
                      open(os.path.join(d, 'cinders_brushes.json'), 'w'))
            probs = c.check(d)
            self.assertTrue(any(p.startswith('pack decor ') and 'in no palette' in p for p in probs), probs)
            self.assertEqual(len(probs), 1, probs)

    def test_waterfall_piece_in_no_palette(self):
        # the library waterfalls of pair 116 (O942): a piece dropped from the palette is reported, the committed files pass
        self.assertEqual(len(c.read_decor3(c.WATERFALLS)), 64)
        self.assertEqual(c.check(), [])
        with tempfile.TemporaryDirectory() as d:
            t = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
            t['raw']['Cinders waterfalls'] = t['raw']['Cinders waterfalls'][1:]
            json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
            json.dump(json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8')),
                      open(os.path.join(d, 'cinders_brushes.json'), 'w'))
            probs = c.check(d)
            self.assertTrue(any(p.startswith('pack decor wf_classic_corner_a') for p in probs), probs)
            self.assertEqual(len(probs), 1, probs)

    def test_decor4_piece_in_no_palette(self):
        # the decor of pair 114 (O915): a piece dropped from its palette is reported, the committed files pass
        self.assertEqual(len(c.read_decor3(c.PACK_DECOR4)), 219)
        self.assertEqual(c.check(), [])
        with tempfile.TemporaryDirectory() as d:
            t = json.load(open(os.path.join(c.CINDERS, 'cinders_tilesets.json'), encoding='utf-8'))
            t['raw']['Cinders chapel objects'] = t['raw']['Cinders chapel objects'][1:]
            json.dump(t, open(os.path.join(d, 'cinders_tilesets.json'), 'w'))
            json.dump(json.load(open(os.path.join(c.CINDERS, 'cinders_brushes.json'), encoding='utf-8')),
                      open(os.path.join(d, 'cinders_brushes.json'), 'w'))
            probs = c.check(d)
            self.assertTrue(any(p.startswith('pack decor praying_maiden_statue') for p in probs), probs)
            self.assertEqual(len(probs), 1, probs)

    def test_dead_border_id(self):
        b, t = good()
        b['borders']['cinders_moss'][3] = 9999
        self.assertTrue(any('9999' in p and 'not in art_items' in p for p in self.run_check(b, t)))

    def test_wrong_kind_in_slot(self):
        b, t = good()
        b['borders']['cinders_moss'][1] = 200
        self.assertTrue(any('not a border piece' in p for p in self.run_check(b, t)))

    def test_missing_piece(self):
        b, t = good()
        b['borders']['cinders_moss'][5] = b['borders']['cinders_moss'][6]
        self.assertTrue(any('lacks the pieces' in p for p in self.run_check(b, t)))

    def test_ground_without_brush(self):
        b, t = good()
        b['grounds'] = {}
        self.assertTrue(any('has no ground brush' in p for p in self.run_check(b, t)))

    def test_dead_palette_id_and_unlisted_item(self):
        b, t = good()
        t['terrain']['Cinders'] = [100, 4242]
        out = self.run_check(b, t)
        self.assertTrue(any('4242' in p for p in out))
        self.assertTrue(any('water_deep' in p and 'no palette' in p for p in out))

    def test_undefined_border_set(self):
        b, t = good()
        b['grounds']['cinders moss']['borders'][0]['border'] = 'nope'
        self.assertTrue(any('not defined' in p for p in self.run_check(b, t)))

    def run_dat(self, blank_cids, pending_ok, last=120):
        """check_dat on a synthetic pair (O879): the table's client ids moved to 101-120, items 100..last draw except
        blank_cids"""
        sys.path.insert(0, os.path.join(c.ROOT, 'client', 'tools', 'sprites'))
        import check_pair_test as cpt
        rows = table().splitlines()
        moved = [rows[0]] + [str(100 + int(r.split(',', 1)[0])) + ',' + r.split(',', 1)[1] for r in rows[1:]]
        items = [cpt.entry(b'', [cpt.group([0 if cid in blank_cids else 1])]) for cid in range(100, last + 1)]
        with tempfile.TemporaryDirectory() as d:
            dat = os.path.join(d, 'Tibia.dat')
            with open(dat, 'wb') as f:
                f.write(cpt.dat_bytes(items, [], [], []))
            with open(os.path.join(d, 'a.csv'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(moved) + '\n')
            b, t = good()
            with open(os.path.join(d, 'cinders_brushes.json'), 'w') as f:
                json.dump(b, f)
            with open(os.path.join(d, 'cinders_tilesets.json'), 'w') as f:
                json.dump(t, f)
            return c.check_dat(dat, d, os.path.join(d, 'a.csv'), pending_ok=pending_ok)

    def test_dat_all_draw(self):
        self.assertEqual(self.run_dat(set(), False), ([], []))

    def test_dat_blank_border_piece_and_water(self):
        # client id 104 is the third border piece (server id 103), client id 120 the deep water (server id 200)
        problems, pending = self.run_dat({104, 120}, False)
        self.assertEqual(pending, [])
        self.assertEqual(len(problems), 2, problems)
        self.assertTrue(any('border_moss_%s' % PIECES[2] in p and 'draws nothing' in p for p in problems))
        self.assertTrue(any('water_deep' in p for p in problems))

    def test_dat_blank_pending_before_the_pair(self):
        self.assertEqual(self.run_dat({104}, True), ([], [103]))

    def test_dat_pair_ends_before_the_ids(self):
        # a pair that ends at item 110: the last three border pieces (111-113) and the water (120) are not in it
        problems, _ = self.run_dat(set(), False, last=110)
        self.assertEqual(len(problems), 4, problems)
        self.assertTrue(any('water_deep' in p for p in problems))

    def test_dat_cli(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(['--dat']), 2)

    def test_committed_files(self):
        self.assertEqual(c.check(), [])

    # O880: the library nature table
    def nature(self):
        order = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
        rows = ['key,kind,family,piece,client_id,server_id', 'nat_bog_a,ground,nat_bog,a,1300,300',
                'nat_bog_b,void,nat_bog,b,1314,314', 'nat_vine_a,solid,nat_vine,a,1315,315']
        for k, n in enumerate(order):
            rows.append('nat_bog_edge_%s,border,nat_bog,edge_%s,%d,%d' % (n, n, 1301 + k, 301 + k))
        b, t = good()
        b['borders']['cinders_nat_bog_edge'] = [0] + list(range(301, 313))
        b['grounds']['cinders swamp bog'] = {'items': [[300, 100], [314, 100]], 'lookid': 300, 'zorder': 5100,
                                             'borders': [{'align': 'outer', 'border': 'cinders_nat_bog_edge', 'to': '*'}]}
        t['terrain']['Cinders nature'] = [300, 314]
        t['raw']['Cinders nature objects'] = [315]
        t['raw']['Cinders nature border pieces'] = list(range(301, 313))
        return b, t, '\n'.join(rows) + '\n'

    def test_nature_good(self):
        b, t, n = self.nature()
        self.assertEqual(self.run_check(b, t, nature_text=n), [])

    def test_nature_brush_without_a_ground(self):
        b, t, n = self.nature()
        b['grounds']['cinders swamp bog']['items'] = [[300, 100]]
        self.assertTrue(any('nature family nat_bog' in p for p in self.run_check(b, t, nature_text=n)))

    def test_nature_edge_set_short(self):
        b, t, n = self.nature()
        b['borders']['cinders_nat_bog_edge'][12] = 301
        self.assertTrue(any('nature edge set cinders_nat_bog_edge' in p for p in self.run_check(b, t, nature_text=n)))

    def test_nature_piece_in_no_palette(self):
        b, t, n = self.nature()
        t['raw']['Cinders nature objects'] = []
        self.assertTrue(any('315' in p and 'no palette' in p for p in self.run_check(b, t, nature_text=n)))

    def test_dat(self):
        sys.path.insert(0, os.path.join(c.ROOT, 'client', 'tools', 'sprites'))
        import check_pair_test as t
        with tempfile.TemporaryDirectory() as d:
            dat = os.path.join(d, 'Tibia.dat')
            with open(dat, 'wb') as f:
                f.write(t.dat_bytes([t.entry(b'', [t.group([1])]), t.entry(b'', [t.group([0])])], [], [], []))
            items = {5: {'client_id': '100', 'key': 'a'}, 6: {'client_id': '101', 'key': 'b'}, 7: {'client_id': '999', 'key': 'c'}}
            out = c.dat_problems(dat, items, {}, {}, {'raw': {'p': [5, 6, 7]}})
        self.assertEqual(len(out), 2)
        self.assertTrue('draws nothing' in out[0] and 'id 6' in out[0] and 'not in Tibia.dat' in out[1] and 'id 7' in out[1])


if __name__ == '__main__':
    unittest.main()
