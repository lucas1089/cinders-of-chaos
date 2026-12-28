#!/usr/bin/env python3
"""Tests of the sent maps (O1145, server/tools/world_extras.py) on a small made-up campaign world: packing and its refusals, the slots, the joined
map file read back (the campaign's tiles byte for byte, the moved tiles, house ids, teleports, portals both ways, the signs), spawns, houses, manifest,
and the committed maps of server/tools/areaplan/world/extras/. Standard library and numpy (world_gen.py imports it)."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import world_extras as X  # noqa: E402
import world_gen as WG  # noqa: E402
from core.otbm_edit import OtbmDoc, read_houses, read_spawns  # noqa: E402

GRASS, WALL, DOOR = 4526, 1050, 1219
HOUSES = [{'id': 3, 'name': 'Casa do Porto', 'entry': [115, 210, 7], 'rent': 100}]
SPAWNS = [{'x': 120, 'y': 205, 'z': 7, 'r': 3, 'm': [['Rat', 0, 0, 60, 0, 2], ['Rat', 1, 1, 60, 0, 2]]}]
ENTRY, BACK = [103, 203, 7], [105, 203, 7]


def tiles():
    t = {(x, y, 7): [0, 0, [GRASS]] for x in range(100, 130) for y in range(200, 220)}
    t[(100, 200, 8)] = [0, 0, [GRASS]]
    for x in range(110, 114):
        for y in range(208, 212):
            t[(x, y, 7)] = [0, 3, [GRASS]]
    t[(113, 210, 7)] = [0, 3, [GRASS, {'i': DOOR, 'dr': 1}]]
    t[(101, 201, 7)] = [1, 0, [GRASS, {'i': 1387, 'to': [100, 200, 8]}]]
    t[(102, 201, 7)] = [0, 0, [GRASS, {'i': 1740, 'c': [{'i': 2148, 'n': 50}]}, {'i': 1429, 't': 'Olá, viajante'}]]
    return t


def pack(root, eid='ilha', **kw):
    a = dict(name='Ilha Perdida', name_en='Lost Isle', city='brenmoor', level=[50, 80], tiles=tiles(), spawns=SPAWNS, houses=HOUSES, entry=ENTRY, back=BACK)
    a.update(kw)
    files = X.pack(eid, root=root, **a)
    X.save(eid, files, root)
    return json.loads(files[eid + '.json'])


def world(out):
    ground = {(x, y, 7): dict(ground=GRASS, items=[], flags=1) for x in range(40000, 40040) for y in range(40000, 40040)}
    walk = set(ground)
    ground[(40010, 40010, 7)]['items'].append((WALL, {}))
    walk.discard((40010, 40010, 7))
    w = dict(spec=dict(id='campaign_world', name='Test', _seed=1), tiles=ground, walk=walk, areas=[], house_of={}, doors={}, houses=[dict(id=196)],
             towns=[(1, 'Brenmoor', (40005, 40005, 7))],
             conts=[dict(cities=[dict(id='brenmoor', name='Brenmoor', town=1, landing=(40020, 40020, 7), temple=(40005, 40005, 7),
                                      tp_portals=[dict(at=[40020, 40016, 7])])])])
    paths = {k: os.path.join(out, 'campaign_world' + v) for k, v in dict(otbm='.otbm', spawn='-spawn.xml', house='-house.xml', manifest='.json').items()}
    data = WG.world_otbm(w['tiles'], {}, {}, w['towns'], 'Cinders of Chaos generated world: Test (seed 1)', 'campaign_world-spawn.xml', 'campaign_world-house.xml')
    for k, raw in dict(otbm=data, spawn=WG.merged_spawns([]).encode(), house=WG.house_xml([]).encode(), manifest=b'{"id": "campaign_world"}').items():
        with open(paths[k], 'wb') as f:
            f.write(raw)
    return w, paths, data


class Extras(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root, self.out = os.path.join(self.tmp.name, 'extras'), os.path.join(self.tmp.name, 'out')
        os.makedirs(self.root)
        os.makedirs(self.out)

    def test_no_sent_map_changes_nothing(self):
        w, paths, data = world(self.out)
        self.assertEqual(X.join(w, paths, self.root), 0)
        with open(paths['otbm'], 'rb') as f:
            self.assertEqual(f.read(), data)

    def test_join(self):
        man = pack(self.root)
        second = pack(self.root, 'vale', name='Vale', name_en='Vale')
        self.assertEqual((man['slot'], second['slot']), (0, 1))
        self.assertEqual(pack(self.root)['slot'], 0)  # sent again: the same place
        w, paths, data = world(self.out)
        before = {p: copy.deepcopy(t) for p, t in OtbmDoc(data).tiles()}
        self.assertEqual(X.join(w, paths, self.root, log=lambda *_a: None), 2)
        with open(paths['otbm'], 'rb') as f:
            doc = OtbmDoc(f.read())
        self.assertEqual([t['name'] for t in doc.towns], ['Brenmoor'])
        after = dict(doc.tiles())
        moved = {p for p in before if after[p] != before[p]}
        self.assertEqual(len(moved), 4)  # a portal and a sign for each map, nothing else of the campaign
        with open(paths['manifest']) as f:
            rows = json.load(f)['extras']
        self.assertEqual([r['id'] for r in rows], ['ilha', 'vale'])
        at, entry = tuple(rows[0]['portal']), tuple(rows[0]['entry'])
        self.assertIn({'i': X.PORTAL, 'to': list(entry)}, after[at][2])
        self.assertIn('Nível 50-80', after[(at[0] + 1, at[1] - 1, 7)][2][1]['t'])
        self.assertGreater(max(abs(rows[1]['portal'][k] - at[k]) for k in (0, 1)), 2)
        dx, dy = man['offset']
        self.assertEqual(entry, (103 + dx, 203 + dy, 7))
        for p, t in tiles().items():
            got = after[(p[0] + dx, p[1] + dy, p[2])]
            self.assertEqual(got[0], t[0])
            self.assertEqual(got[1], 5000 if t[1] else 0)
            if p == tuple(BACK):
                self.assertEqual(got[2], [GRASS, {'i': X.PORTAL, 'to': [at[0], at[1] + 1, 7]}])
            elif p == (101, 201, 7):
                self.assertEqual(got[2][1]['to'], [100 + dx, 200 + dy, 8])
            else:
                self.assertEqual(got[2], t[2])
        self.assertEqual(len(after), len(before) + 2 * len(tiles()))
        with open(paths['spawn'], 'rb') as f:
            sp = read_spawns(f.read())
        self.assertEqual((len(sp), sp[0]['x'], sp[0]['m'][1][:3]), (2, 120 + dx, ['Rat', 1, 1]))
        with open(paths['house'], 'rb') as f:
            hs = read_houses(f.read())
        self.assertEqual([(h['id'], h['name'], h['entry']) for h in hs], [(5000, 'Casa do Porto', [115 + dx, 210 + dy, 7]), (5200, 'Casa do Porto', [115 + second['offset'][0], 210 + second['offset'][1], 7])])

    def test_a_city_with_no_room(self):
        pack(self.root)
        w, paths, _data = world(self.out)
        w['walk'] = {(40020, 40020, 7)}
        with self.assertRaisesRegex(X.ExtraError, 'Brenmoor não tem lugar'):
            X.join(w, paths, self.root)

    def test_refusals(self):
        def bad(words, **kw):
            with self.assertRaisesRegex(X.ExtraError, words):
                X.pack(kw.pop('eid', 'ilha'), root=self.root, **dict(dict(name='Ilha', name_en='Isle', city='brenmoor', level=[50, 80], tiles=tiles(), spawns=SPAWNS,
                                                                          houses=HOUSES, entry=ENTRY, back=BACK), **kw))
        put = lambda p, t: {**tiles(), p: t}
        bad('nome curto', eid='../ilha')
        bad('vazio', tiles={})
        bad('action id', tiles=put((104, 204, 7), [0, 0, [GRASS, {'i': 1740, 'c': [{'i': 2148, 'u': 5}]}]]))
        bad('Teleporte para fora', tiles=put((104, 204, 7), [0, 0, [GRASS, {'i': 1387, 'to': [9, 9, 7]}]]))
        bad('sem cadastro', tiles=put((104, 204, 7), [0, 9, [GRASS]]))
        bad('limite', tiles=put((2000, 200, 7), [0, 0, [GRASS]]))
        bad('fora do mapa', spawns=[{'x': 1, 'y': 1, 'z': 7, 'r': 1, 'm': [['Rat', 0, 0, 60, 0, 2]]}])
        bad('chegada não está', entry=[1, 1, 7])
        bad('mesmo tile', back=ENTRY)
        bad('nível', level=[80, 50])
        bad('cidade', city='nenhures')
        bad('name', name='x')

    def test_sent_again_houses_and_places_stay(self):
        def three(only=(3, 4, 5)):
            t = tiles()
            for hid, x in ((4, 116), (5, 122)):
                for y in range(208, 212):
                    t[(x, y, 7)] = [0, hid if hid in only else 0, [GRASS]]
            if 3 not in only:
                t = {p: [f, 0 if h == 3 else h, i] for p, (f, h, i) in t.items()}
            return t
        row = lambda hid, name, x: {'id': hid, 'name': name, 'entry': [x, 212, 7], 'rent': 0}
        rows = [dict(HOUSES[0]), row(4, 'Casa Dois', 116), row(5, 'Casa Tres', 122)]
        ids = lambda man, t: X.moved_tiles(man, t)[1]
        first = pack(self.root, tiles=three(), houses=rows)
        self.assertEqual(ids(first, three()), {3: 5000, 4: 5001, 5: 5002})
        # the first house is deleted: the others keep their numbers
        man = pack(self.root, tiles=three((4, 5)), houses=rows[1:])
        self.assertEqual(ids(man, three((4, 5))), {4: 5001, 5: 5002})
        # the last one is deleted and the editor gives its id to a new house somewhere else: a number of its own
        t = three((4,))
        for y in range(214, 217):
            t[(105, y, 7)] = [0, 5, [GRASS]]
        man = pack(self.root, tiles=t, houses=[rows[1], row(5, 'Casa Nova', 105)])
        self.assertEqual(ids(man, t), {4: 5001, 5: 5003})
        # a new name and a new entry on the same tiles is the same house
        man = pack(self.root, tiles=t, houses=[row(4, 'Casa Azul', 117), row(5, 'Casa Nova', 105)])
        self.assertEqual(ids(man, t), {4: 5001, 5: 5003})
        # twenty columns more in the west: nothing moves
        wide = {**t, **{(x, 205, 7): [0, 0, [GRASS]] for x in range(80, 100)}}
        man = pack(self.root, tiles=wide, houses=[row(4, 'Casa Azul', 117), row(5, 'Casa Nova', 105)])
        self.assertEqual(man['offset'], first['offset'])
        self.assertEqual(len(X.load_all(root=self.root)), 1)
        # out of its slot: refused while it has houses
        far = {**t, **{(x, 205, 7): [0, 0, [GRASS]] for x in range(130, 1000)}}
        with self.assertRaisesRegex(X.ExtraError, 'fora do lugar'):
            pack(self.root, tiles=far, houses=[row(4, 'Casa Azul', 117), row(5, 'Casa Nova', 105)])

    def test_the_place_of_a_map_taken_out_is_not_given_again(self):
        first = pack(self.root)
        shutil.rmtree(os.path.join(self.root, 'ilha'))
        self.assertEqual(pack(self.root, 'castelo')['slot'], 1)
        back = pack(self.root)
        self.assertEqual((back['slot'], back['offset'], back['houses']), (first['slot'], first['offset'], first['houses']))
        os.remove(os.path.join(self.root, X.PLACES))
        with self.assertRaisesRegex(X.ExtraError, 'falta em places.json'):
            X.load_all(root=self.root)

    def test_a_house_name_with_marks_of_xml(self):
        name = 'Casa & "Azul" <3'
        pack(self.root, houses=[dict(HOUSES[0], name=name)])
        w, paths, _data = world(self.out)
        X.join(w, paths, self.root, log=lambda *_a: None)
        self.assertEqual([h.get('name') for h in ET.parse(paths['house']).getroot()], [name])
        with self.assertRaisesRegex(X.ExtraError, 'caractere'):
            pack(self.root, houses=[dict(HOUSES[0], name='Casa\x07')])

    def test_a_changed_file_is_refused(self):
        pack(self.root)
        p = os.path.join(self.root, 'ilha', 'ilha.otbm.xz')
        with open(p, 'ab') as f:
            f.write(b'x')
        with self.assertRaisesRegex(X.ExtraError, 'mudou depois'):
            X.load_all(root=self.root)

    def test_two_maps_in_one_slot(self):
        pack(self.root)
        pack(self.root, 'vale')
        p = os.path.join(self.root, 'vale', 'vale.json')
        with open(p) as f:
            man = json.load(f)
        man['slot'], man['offset'] = 0, X.offset_for(X.box_of(tiles()), 0)
        with open(p, 'w') as f:
            json.dump(man, f)
        with self.assertRaisesRegex(X.ExtraError, 'mesmo lugar'):
            X.load_all(root=self.root)

    def test_the_region_is_free(self):
        sys.path.insert(0, os.path.join(X.ROOT, 'tools', 'ci'))
        import check_world_coords as CW
        x1, y1 = X.ORIGIN
        x2, y2 = x1 + X.COLS * X.SIDE - 1, y1 + X.ROWS * X.SIDE - 1
        self.assertLessEqual(max(x2, y2), 65535)
        for name, a, b, c, d, *_ in list(CW.GRIDS) + [('base',) + tuple(CW.BASE)]:
            self.assertFalse(a <= x2 and c >= x1 and b <= y2 and d >= y1, name)

    def test_committed_maps(self):
        X.load_all()


if __name__ == '__main__':
    unittest.main(verbosity=1)
