#!/usr/bin/env python3
"""Tests of gen_editor_brushes.py (O514): python3 -I server/tools/gen_editor_brushes_test.py

 - the committed files are what the generator writes, the JSON has the schema the editor reads
 - every id is a pack item of the right kind (server/data/items/art_items.csv), every ground has its 12 pieces,
   every palette id appears once, every ground family has a brush
 - the mapping of our 12 pieces to the editor's 12 slots:
     * the table the area planner uses (areaplan_build.lua) is the one the generator writes
     * the editor's selection rule (editor_pieces below: the rule of the upstream editor's 256-entry neighbour table,
       checked against that table when this test was written: 0 of 256 patterns differ) against our own
       ChaosAreaGenCore.borderPieces on all 256 patterns of the 8 neighbours, in LuaJIT and Lua 5.3
     * the shape of the art: with Pillow and numpy, the opaque part of each piece of the committed art sheet shows
       where the higher ground lies
"""
import itertools
import json
import re
import os
import subprocess
import sys
import unittest
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_editor_brushes as g  # noqa: E402

ROOT = g.ROOT
SERVER = os.path.join(ROOT, 'server')

# neighbour order of the editor's mask: bit 0..7 = nw, n, ne, w, e, sw, s, se
BITS = ('nw', 'n', 'ne', 'w', 'e', 'sw', 's', 'se')
SIDES_OF = {'n': {'n'}, 'e': {'e'}, 's': {'s'}, 'w': {'w'},
            'dnw': {'n', 'w'}, 'dne': {'n', 'e'}, 'dse': {'s', 'e'}, 'dsw': {'s', 'w'}}


def editor_pieces(mask):
    """The pieces the upstream editor puts on a tile whose neighbours in `mask` are the higher ground.

    Read from its BrushStore::computeBorderItems with the table TerrainBorderAlignment::kBorderTypes (one entry of up
    to four slots per mask) and written as a rule, which reproduces all 256 entries:
      - exactly two sides that meet (n+w, n+e, s+e, s+w): the inner corner d.. of that pair, nothing else of the sides
      - any other sides: one edge n / e / s / w per side
      - a diagonal neighbour whose two sides are both not the higher ground: the outer corner c.. of it
    """
    v = {name: bool(mask >> i & 1) for i, name in enumerate(BITS)}
    n, e, s, w = v['n'], v['e'], v['s'], v['w']
    pairs = (('dnw', n, w), ('dne', n, e), ('dse', s, e), ('dsw', s, w))
    out = []
    if n + e + s + w == 2 and any(a and b for _, a, b in pairs):
        out += [name for name, a, b in pairs if a and b]
    else:
        out += [name for name, on in (('n', n), ('e', e), ('s', s), ('w', w)) if on]
    for name, diag, a, b in (('cnw', v['nw'], n, w), ('cne', v['ne'], n, e), ('csw', v['sw'], s, w),
                             ('cse', v['se'], s, e)):
        if diag and not a and not b:
            out.append(name)
    return out


def lua_pieces(lua):
    """ChaosAreaGenCore.borderPieces for all 256 masks, run by the interpreter `lua`"""
    code = ('dofile("data/scripts/chaos/areagen_core.lua")\n'
            'for m = 0, 255 do\n'
            ' local function b(i) return math.floor(m / 2 ^ i) % 2 == 1 end\n'
            ' local r = ChaosAreaGenCore.borderPieces(b(1), b(4), b(6), b(3), b(2), b(0), b(7), b(5))\n'
            ' print(m .. " " .. table.concat(r, " "))\n'
            'end\n')
    p = subprocess.run([lua, '-e', code], cwd=SERVER, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise AssertionError('%s failed: %s' % (lua, p.stderr[:400]))
    out = {}
    for line in p.stdout.splitlines():
        parts = line.split()
        out[int(parts[0])] = parts[1:]
    assert len(out) == 256
    return out


def coverage(pieces):
    """(sides covered, outer corners) of a piece set"""
    sides, corners = set(), set()
    for p in pieces:
        if p in SIDES_OF:
            sides |= SIDES_OF[p]
        else:
            corners.add(p)
    return sides, corners


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Generated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = g.read_items()
        cls.planner = g.planner_z()
        cls.out = g.outputs(cls.rows, cls.planner)
        # the pack part (art_items.csv); the crypt kit part of O886 is checked by the class Crypt
        cls.brushes = json.loads(g.render(g.build_brushes(cls.rows, cls.planner)))
        cls.tilesets = json.loads(g.render(g.build_tilesets(cls.rows)))
        cls.by_id = {r['id']: r for r in cls.rows}
        cls.nrows = g.read_nature()
        cls.nat_id = {r['id']: r for r in cls.nrows + g.read_skykit()}
        # the brushes of the art table (O514); the nature brushes of O880 are held by class Nature, the sky kit's of
        # O885 by class SkyKit
        cls.art_grounds = {n: gr for n, gr in cls.brushes['grounds'].items() if gr['lookid'] in cls.by_id}
        cls.art_borders = {k: v for k, v in cls.brushes['borders'].items()
                           if not k.startswith('cinders_nat_') and not k.startswith('cinders_kit_')}

    def test_committed_files_are_current(self):
        for name, text in self.out.items():
            with open(os.path.join(g.OUT_DIR, name), encoding='utf-8', newline='') as f:
                self.assertEqual(f.read(), text, name + ' is out of date: run gen_editor_brushes.py')

    def test_schema(self):
        b = self.brushes
        self.assertEqual(sorted(b), ['borders', 'grounds'])
        for key, arr in self.art_borders.items():
            self.assertTrue(key.startswith('cinders_'))
            self.assertEqual(len(arr), 13)
            self.assertEqual(arr[0], 0)
            self.assertTrue(all(isinstance(i, int) and i > 0 for i in arr[1:]))
            self.assertEqual(len(set(arr[1:])), 12, key)
        for name, gr in self.art_grounds.items():
            self.assertTrue(name.startswith('cinders '))
            self.assertEqual(sorted(gr), ['borders', 'friends', 'hate_friends', 'items', 'lookid', 'optional',
                                          'solo_optional', 'zorder'])
            self.assertEqual(gr['items'], [[gr['lookid'], 100]])
            self.assertEqual(len(gr['borders']), 1)
            blk = gr['borders'][0]
            self.assertEqual((blk['align'], blk['to']), ('outer', '*'))
            self.assertIn(blk['border'], b['borders'])
        # a tie is settled by the editor's name order (one ground owns the border, the other gets none): the planner
        # has one, dense grass and fresh snow, which never touch
        by_z = {}
        for name, gr in self.art_grounds.items():
            by_z.setdefault(gr['zorder'], []).append(name)
        ties = sorted(sorted(v) for v in by_z.values() if len(v) > 1)
        self.assertEqual(ties, [['cinders dense grass', 'cinders fresh snow']])

    def test_every_ground_family_has_a_brush(self):
        grounds = [r for r in self.rows if r['kind'] == 'ground']
        self.assertEqual(len(grounds), 12)
        self.assertEqual(len(self.art_grounds), len(grounds))
        have = {gr['lookid'] for gr in self.art_grounds.values()}
        self.assertEqual(have, {r['id'] for r in grounds})
        self.assertEqual(len(self.art_borders), len(grounds))

    def test_ids_are_pack_items_of_the_right_kind(self):
        for key, arr in self.art_borders.items():
            short = key[len('cinders_'):]
            for slot, i in zip(g.SLOTS, arr[1:]):
                r = self.by_id.get(i)
                self.assertIsNotNone(r, '%s slot %s: id %d is not in art_items.csv' % (key, slot, i))
                self.assertEqual(r['kind'], 'border')
                self.assertEqual(r['key'], 'border_%s_%s' % (short, g.PIECE_OF[slot]))
        for gr in self.art_grounds.values():
            self.assertEqual(self.by_id[gr['lookid']]['kind'], 'ground')
        for cat, palettes in self.tilesets.items():
            for name, ids in palettes.items():
                self.assertEqual(len(ids), len(set(ids)), name + ' lists an id twice')
                for i in ids:
                    self.assertTrue(i in self.by_id or i in self.nat_id, '%s: id %d' % (name, i))

    def test_palettes(self):
        t = self.tilesets
        kinds = lambda ids: {self.by_id[i]['kind'] for i in ids}  # noqa: E731
        self.assertEqual(kinds(t['terrain']['Cinders']), {'ground', 'water', 'shore'})
        self.assertEqual(kinds(t['raw']['Cinders objects']), {'lake', 'dock', 'tree', 'stump'})
        self.assertEqual(kinds(t['raw']['Cinders border pieces']), {'border'})
        want = {k: sum(1 for r in self.rows if r['kind'] == k) for k in
                ('ground', 'water', 'shore', 'lake', 'dock', 'tree', 'stump', 'border')}
        self.assertEqual(len(t['terrain']['Cinders']), want['ground'] + want['water'] + want['shore'])
        self.assertEqual(len(t['raw']['Cinders objects']), want['lake'] + want['dock'] + want['tree'] + want['stump'])
        self.assertEqual(len(t['raw']['Cinders border pieces']), want['border'])

    def test_z_order_over_stock_grounds(self):
        # the stock grounds of the editor at the pin: dirt 1000, sand 3000, grass 3500: ours draw over dirt and sand
        z = {name: gr['zorder'] for name, gr in self.art_grounds.items()}
        for name, v in z.items():
            self.assertGreater(v, 3000, name)
        self.assertGreaterEqual(min(z.values()), 3050)
        for short, v in self.planner.items():
            ours = z['cinders ' + next(r['name'] for r in self.rows if r['key'] == 'ground_' + short)]
            self.assertEqual(ours, v, 'the planner and the editor disagree on ' + short)


class Nature(unittest.TestCase):
    """the brushes of the library nature grounds of client pair 103 (O880)"""
    @classmethod
    def setUpClass(cls):
        cls.nrows = g.read_nature()
        cls.z, cls.weights, cls.rules = g.nature_config()
        out = g.outputs()
        cls.brushes = json.loads(out['cinders_brushes.json'])
        cls.tilesets = json.loads(out['cinders_tilesets.json'])
        cls.by_id = {r['id']: r for r in cls.nrows}
        cls.grounds = {n: gr for n, gr in cls.brushes['grounds'].items() if gr['lookid'] in cls.by_id}
        cls.borders = {k: v for k, v in cls.brushes['borders'].items() if k.startswith('cinders_nat_')}

    def test_one_brush_a_family(self):
        fams = {r['family'] for r in self.nrows if r['kind'] in ('ground', 'void')}
        self.assertEqual(len(self.grounds), len(fams))
        self.assertEqual(len(fams), 17)
        for name, gr in self.grounds.items():
            fam = self.by_id[gr['lookid']]['family']
            self.assertEqual(sorted(i for i, _c in gr['items']),
                             sorted(r['id'] for r in self.nrows if r['family'] == fam and r['kind'] in ('ground', 'void')),
                             name + ': every ground of the family')
            self.assertEqual(gr['zorder'], self.z[fam], name + ': the area generator z')
            self.assertTrue(all(c > 0 for _i, c in gr['items']))

    def test_edge_sets(self):
        self.assertEqual(len(self.borders), 9)
        for key, arr in self.borders.items():
            self.assertEqual((len(arr), arr[0], len(set(arr[1:]))), (13, 0, 12), key)
            bset = key[len('cinders_'):]
            for slot, i in zip(g.SLOTS, arr[1:]):
                r = self.by_id[i]
                self.assertEqual((r['kind'], '%s_%s' % (r['family'], r['piece'])), ('border', '%s_%s' % (bset, slot)), key)

    def test_rules_follow_the_generator(self):
        moss = self.grounds['cinders swamp moss cobble']['borders']
        self.assertEqual([(b['border'], b['to']) for b in moss],
                         [('cinders_nat_moss_roots', 'cinders swamp bog'), ('cinders_nat_moss_edge', '*')])
        for name, gr in self.grounds.items():
            fam = self.by_id[gr['lookid']]['family']
            self.assertEqual(bool(gr['borders']), fam in self.rules, name)
            for b in gr['borders']:
                self.assertIn(b['border'], self.borders)
        water = [gr for gr in self.grounds.values() if self.by_id[gr['lookid']]['kind'] == 'void']
        self.assertTrue(water and all(gr['zorder'] < 1000 for gr in water), 'deep water and lava under the stock dirt')

    def test_palettes(self):
        t = self.tilesets
        self.assertEqual(sorted(t['terrain']['Cinders nature'] + t['raw']['Cinders nature objects'] +
                                t['raw']['Cinders nature border pieces']), sorted(self.by_id))
        self.assertEqual({self.by_id[i]['kind'] for i in t['raw']['Cinders nature border pieces']}, {'border'})


class SkyKit(unittest.TestCase):
    """the brushes of the sky island kit of client pair 104 (O885)"""
    @classmethod
    def setUpClass(cls):
        cls.krows = g.read_skykit()
        cls.z, cls.weights, cls.rules = g.skykit_config()
        out = g.outputs()
        cls.brushes = json.loads(out['cinders_brushes.json'])
        cls.tilesets = json.loads(out['cinders_tilesets.json'])
        cls.by_id = {r['id']: r for r in cls.krows}
        cls.grounds = {n: gr for n, gr in cls.brushes['grounds'].items() if gr['lookid'] in cls.by_id}
        cls.borders = {k: v for k, v in cls.brushes['borders'].items() if k.startswith('cinders_kit_')}

    def test_one_brush_a_family(self):
        fams = [r for r in self.krows if r['kind'] in ('ground', 'void')]
        self.assertEqual(len(fams), 6)
        self.assertEqual(len(self.grounds), 6)
        for name, gr in self.grounds.items():
            r = self.by_id[gr['lookid']]
            self.assertEqual(gr['items'], [[r['id'], 100]], name)
            self.assertEqual(gr['zorder'], self.z[r['family']], name + ': the area generator z')
        self.assertLess(self.grounds['cinders sky isle dusk sky void']['zorder'], 1000, 'the void under the stock dirt')

    def test_edge_sets(self):
        self.assertEqual(sorted(self.borders), ['cinders_kit_cliff', 'cinders_kit_cloud_lip', 'cinders_kit_cloud_rim',
                                                'cinders_kit_goldpath_lip', 'cinders_kit_grass_edge',
                                                'cinders_kit_olive_edge'])
        for key in ('cinders_kit_cloud_lip', 'cinders_kit_cloud_rim', 'cinders_kit_goldpath_lip',
                    'cinders_kit_grass_edge', 'cinders_kit_olive_edge'):
            arr = self.borders[key]
            self.assertEqual((len(arr), arr[0], len(set(arr[1:]))), (13, 0, 12), key)
            for slot, i in zip(g.SLOTS, arr[1:]):
                r = self.by_id[i]
                self.assertEqual((r['kind'], '%s_%s' % (r['family'], r['piece'])), ('border', '%s_%s' % (key[8:], slot)))

    def test_cliff(self):
        arr = self.borders['cinders_kit_cliff']
        self.assertEqual((len(arr), arr[0]), (13, 0))
        piece = {}
        for slot, x in zip(g.SLOTS, arr[1:]):
            ids = [v[0] for v in x['variants']] if isinstance(x, dict) else [x]
            if isinstance(x, dict):
                self.assertEqual(sum(v[1] for v in x['variants']), 100, slot)
            piece[slot] = [self.by_id[i]['piece'] for i in ids]
            self.assertTrue(all(self.by_id[i]['family'] == 'kit_cliff' for i in ids))
        self.assertEqual(piece['s'][0], 's')
        self.assertEqual(piece['e'][0], 'e')
        self.assertEqual(piece['dse'][0], 'se')
        self.assertEqual(piece['cse'], ['in_se'])
        self.assertEqual((piece['dsw'], piece['dne']), (['s_end_w'], ['e_end_n']))
        for slot in ('n', 'w', 'cnw', 'cne', 'csw', 'dnw'):
            self.assertTrue(all(p.startswith('top') for p in piece[slot]), slot)
        marble = self.grounds['cinders sky isle ashen marble terrace']['borders']
        self.assertEqual([(b['align'], b['border'], b['to']) for b in marble],
                         [('outer', 'cinders_kit_cloud_rim', 'cinders sky isle dusk sky void'),
                          ('inner', 'cinders_kit_cliff', 'cinders sky isle dusk sky void')])

    def test_rules_follow_the_generator(self):
        grass = self.grounds['cinders sky isle withered gold grass']['borders']
        self.assertEqual([(b['border'], b['to']) for b in grass],
                         [('cinders_kit_cloud_rim', 'cinders sky isle dusk sky void'), ('cinders_kit_grass_edge', '*')])
        self.assertEqual(self.grounds['cinders sky isle dusk sky void']['borders'], [])

    def test_palettes(self):
        t = self.tilesets
        self.assertEqual(sorted(t['terrain']['Cinders sky kit'] + t['raw']['Cinders sky kit objects'] +
                                t['raw']['Cinders sky kit cliff'] + t['raw']['Cinders sky kit border pieces']),
                         sorted(self.by_id))
        self.assertEqual(len(t['raw']['Cinders sky kit border pieces']), 81)
        self.assertEqual(len(t['raw']['Cinders sky kit cliff']), 20)


class Sky(unittest.TestCase):
    """the ruined heaven (O857, pair 97), the heaven floors (O863, pair 98) and the void lips (O906, pair 107)"""
    @classmethod
    def setUpClass(cls):
        cls.hrows, cls.lrows, cls.rrows = g.read_heaven(), g.read_void_lip(), g.read_realms()
        cls.z, cls.weights, cls.lips, cls.under = g.sky_config()
        out = g.outputs()
        cls.brushes = json.loads(out['cinders_brushes.json'])
        cls.tilesets = json.loads(out['cinders_tilesets.json'])
        ids = {r['id'] for r in cls.hrows + cls.rrows}
        cls.grounds = {n: gr for n, gr in cls.brushes['grounds'].items() if gr['lookid'] in ids}
        cls.text = open(g.AREAGEN, encoding='utf-8').read()

    def test_one_brush_a_family(self):
        self.assertEqual(len(self.grounds), 6 + 9)
        fams = {}
        for r in self.hrows + self.rrows:
            if r.get('group', r['kind']) == 'ground':
                fams.setdefault(r['family'], set()).add(r['id'])
        self.assertEqual(len(fams), 15)
        for fam, ids in fams.items():
            gr = [v for v in self.grounds.values() if {i for i, _w in v['items']} == ids]
            self.assertEqual(len(gr), 1, fam)
            self.assertEqual(gr[0]['zorder'], self.z[fam], fam + ': the area generator z')
            self.assertEqual(gr[0]['items'], [[i, 100 * w] for i, w in self.weights[fam]], fam)
        self.assertEqual(self.grounds['cinders ruined heaven open sky']['borders'], [])
        self.assertLess(self.grounds['cinders ruined heaven open sky']['zorder'], 1000, 'the void under the stock dirt')

    def test_lips_follow_the_generator(self):
        # the 12 lip pieces of each floor in the editor's slots: the pieces of areagen_config.lua sky.pieces <fam>_lip
        block = self.text[self.text.index('\n\tsky = {'):self.text.index('\n\tvoidlip = {')]
        for fam in ('sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash'):
            m = re.search(r'%s_lip = \{([^}]*)\}' % fam, block)
            want = {k: int(v) for k, v in re.findall(r'([a-z]+) = (\d+)', m.group(1))}
            arr = self.brushes['borders']['cinders_%s_lip' % fam]
            self.assertEqual(dict(zip(g.SLOTS, arr[1:])), want, fam)

    def test_void_lips_follow_the_generator(self):
        block = self.text[self.text.index('\n\tvoidlip = {'):]
        self.assertEqual(self.under, ['sky_void', 'kit_void'])
        for bset in ('sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash', 'heaven'):
            m = re.search(r'%s_voidedge = \{([^}]*)\}' % bset, block)
            want = {k: int(v) for k, v in re.findall(r'([a-z]+) = (\d+)', m.group(1))}
            arr = self.brushes['borders']['cinders_%s_voidedge' % bset]
            self.assertEqual(dict(zip(g.SLOTS, arr[1:])), want, bset)
        voids = ['cinders ruined heaven open sky', 'cinders sky isle dusk sky void']
        marble = self.grounds['cinders ruined heaven cracked sky marble']['borders']
        self.assertEqual([(b['align'], b['border'], b['to']) for b in marble],
                         [('outer', 'cinders_sky_marble_voidedge', voids[0]),
                          ('outer', 'cinders_sky_marble_voidedge', voids[1]), ('outer', 'cinders_sky_marble_lip', '*')])
        self.assertEqual(len(self.lips), 14)
        for fam, bset in self.lips.items():
            gr = [v for v in self.grounds.values() if self.weights[fam][0][0] == v['lookid']]
            self.assertEqual([(b['border'], b['to']) for b in gr[0]['borders'][:2]],
                             [('cinders_%s_voidedge' % bset, v) for v in voids], fam)

    def test_palettes(self):
        t = self.tilesets
        have = (t['terrain']['Cinders ruined heaven'] + t['raw']['Cinders ruined heaven objects'] +
                t['raw']['Cinders ruined heaven border pieces'])
        self.assertEqual(sorted(have), sorted(r['id'] for r in self.hrows))
        self.assertEqual(t['raw']['Cinders sky void lips'], list(range(50502, 50574)))
        self.assertEqual(sorted(t['terrain']['Cinders heaven'] + t['raw']['Cinders heaven objects']),
                         sorted(r['id'] for r in self.rrows))
        self.assertEqual(len(t['terrain']['Cinders heaven']), 16)


class Mapping(unittest.TestCase):
    def test_table_is_the_planners(self):
        with open(g.PLANNER, encoding='utf-8') as f:
            text = f.read()
        for slot, piece in (('cnw', 'outer_nw'), ('cne', 'outer_ne'), ('csw', 'outer_sw'), ('cse', 'outer_se'),
                            ('dnw', 'inner_nw'), ('dne', 'inner_ne'), ('dsw', 'inner_sw'), ('dse', 'inner_se')):
            self.assertIn('%s = get("%s")' % (slot, piece), text)
        pack_piece = {'outer_nw': 'nw', 'outer_ne': 'ne', 'outer_sw': 'sw', 'outer_se': 'se', 'inner_nw': 'in_nw',
                      'inner_ne': 'in_ne', 'inner_sw': 'in_sw', 'inner_se': 'in_se'}
        for k, v in pack_piece.items():
            self.assertIn('%s = "%s"' % (k, v), text)
        want = {'n': 'n', 'e': 'e', 's': 's', 'w': 'w', 'cnw': 'nw', 'cne': 'ne', 'csw': 'sw', 'cse': 'se',
                'dnw': 'in_nw', 'dne': 'in_ne', 'dse': 'in_se', 'dsw': 'in_sw'}
        self.assertEqual(g.PIECE_OF, want)
        self.assertEqual(g.SLOTS, ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw'))

    def test_editor_rule_agrees_with_borderpieces(self):
        interpreters = [i for i in ('luajit', 'lua5.3') if testskip.which(i)]
        self.assertTrue(interpreters, 'no luajit or lua5.3')
        for lua in interpreters:
            ours = lua_pieces(lua)
            same = differ = 0
            for mask in range(256):
                ed, ar = editor_pieces(mask), ours[mask]
                if sorted(ed) == sorted(ar):
                    same += 1
                    continue
                differ += 1
                sides = sum(1 for k in ('n', 'e', 's', 'w') if mask >> BITS.index(k) & 1)
                # by design, on three or four sides only: the editor puts an edge per side, the generator the inner
                # corner of a pair of sides and an edge for the rest. Same sides and same corners covered.
                self.assertGreaterEqual(sides, 3, 'mask %s: %s vs %s' % (format(mask, '08b'), ed, ar))
                self.assertEqual(coverage(ed), coverage(ar), 'mask %s' % format(mask, '08b'))
            self.assertEqual(same + differ, 256)
            self.assertEqual(differ, 80, lua)

    def test_every_mask_one_to_four_pieces_and_only_ours(self):
        for mask in range(256):
            ed = editor_pieces(mask)
            self.assertLessEqual(len(ed), 4)
            self.assertEqual(len(ed) == 0, mask == 0)
            self.assertTrue(set(ed) <= set(g.SLOTS))
        # every piece of every mask lands on an id of the ground's own set
        brushes = g.build_brushes(g.read_items(), g.planner_z())
        for arr in brushes['borders'].values():
            for mask in range(256):
                for p in editor_pieces(mask):
                    self.assertGreater(arr[1 + g.SLOTS.index(p)], 0)


STRAY = 6  # pixels of a 256 pixel band: the art has a stray transparent pixel here and there


class ArtShape(unittest.TestCase):
    """The opaque part of a piece is the higher ground: the piece named n has the higher ground to the north, so its
    transparent part (the lower ground showing) is at the south. Read from the committed art sheet."""

    @classmethod
    def setUpClass(cls):
        try:
            import numpy  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            raise unittest.SkipTest(testskip.skip('numpy and Pillow', 'the art shape check'))
        art = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import')
        import csv
        from PIL import Image
        import numpy as np
        cls.np = np
        cls.cells = {}
        sheets = {}
        with open(os.path.join(art, 'things.csv'), encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                if r['key'].startswith('border_') and r['atlas'] == 'grounds':
                    if 'grounds' not in sheets:
                        sheets['grounds'] = np.array(Image.open(os.path.join(art, 'grounds.png')).convert('RGBA'))
                    x, y = int(r['x']), int(r['y'])
                    cls.cells[r['key']] = sheets['grounds'][y:y + 32, x:x + 32, 3] < 128

    def bands(self, key):
        t = self.cells[key]
        # the middle of each side (the corners belong to two sides)
        return {'n': int(t[:8, 8:24].sum()), 's': int(t[24:, 8:24].sum()), 'w': int(t[8:24, :8].sum()),
                'e': int(t[8:24, 24:].sum())}

    def test_pieces(self):
        shorts = [s for s, _, _ in g.families(g.read_items())]
        self.assertEqual(len(shorts), 12)
        # Only the families whose rim is cut out of the tile (transparent pixels along it) can be read from the alpha
        # channel; the others paint the rim into an opaque tile and are checked by eye (server/README.md "Editor
        # brushes (O514)").
        cut = [s for s in shorts
               if all(self.cells['border_%s_%s' % (s, p)].sum() >= 20 for p in ('n', 's', 'e', 'w'))]
        self.assertGreaterEqual(len(cut), 2, cut)
        for short in cut:
            def b(piece):
                return self.bands('border_%s_%s' % (short, piece))
            # edges: lower ground shows on the far side only
            for piece, far, others in (('n', 's', 'nwe'), ('s', 'n', 'swe'), ('e', 'w', 'nse'), ('w', 'e', 'nsw')):
                v = b(piece)
                self.assertGreater(v[far], 0, '%s %s' % (short, piece))
                for o in others:
                    if o != piece:
                        self.assertLessEqual(v[o], STRAY, '%s %s: transparent on the side of the higher ground'
                                             % (short, piece))
            # outer corners: the higher ground on two sides, the lower one shows on the two others
            for piece, high, low in (('nw', 'nw', 'se'), ('ne', 'ne', 'sw'), ('sw', 'sw', 'ne'), ('se', 'se', 'nw')):
                v = b(piece)
                for k in high:
                    self.assertLessEqual(v[k], STRAY, '%s %s' % (short, piece))
                for k in low:
                    self.assertGreater(v[k], 0, '%s %s' % (short, piece))
            # inner corners: nearly the whole tile is the higher ground; a bite, when there is one, is at the corner
            # away from the named one
            for piece in ('in_nw', 'in_ne', 'in_sw', 'in_se'):
                t = self.cells['border_%s_%s' % (short, piece)]
                self.assertLess(t.sum(), 0.04 * t.size, '%s %s' % (short, piece))
                if t.sum():
                    ys, xs = self.np.nonzero(t)
                    far_y = 'n' if piece[3] == 's' else 's'
                    far_x = 'w' if piece[4] == 'e' else 'e'
                    cy = ys.mean() < 16
                    cx = xs.mean() < 16
                    self.assertEqual(('n' if cy else 's', 'w' if cx else 'e'), (far_y, far_x),
                                     '%s %s: the bite is not at the far corner' % (short, piece))


class Crypt(unittest.TestCase):
    """the crypt kit of pair 105 (O886) in the committed files: four ground brushes of three variants each, the 12 lip pieces
    in the editor's slot order, the z of areagen_config.lua `cryptkit`, every piece in the crypt palettes"""
    @classmethod
    def setUpClass(cls):
        cls.crows = g.read_crypt()
        out = g.outputs()
        cls.brushes = json.loads(out['cinders_brushes.json'])
        cls.tilesets = json.loads(out['cinders_tilesets.json'])

    def test_brushes(self):
        by_id = {r['id']: r for r in self.crows}
        for fam, z in g.CRYPT_Z.items():
            key = g.BORDER_PREFIX + fam
            arr = self.brushes['borders'][key]
            for slot, i in zip(g.SLOTS, arr[1:]):
                self.assertEqual((by_id[i]['family'], by_id[i]['piece']), (fam, 'lip_' + slot), key)
            gr = [v for v in self.brushes['grounds'].values() if v['borders'] and v['borders'][0]['border'] == key]
            self.assertEqual(len(gr), 1, fam)
            want = ['ground_' + v for v in ('abcdef' if fam in g.CRYPT_SIX else 'abc')]
            self.assertEqual([by_id[i]['piece'] for i, _w in gr[0]['items']], want)
            self.assertEqual(sum(w for _i, w in gr[0]['items']), 100)
            self.assertEqual(gr[0]['zorder'], z)

    def test_z_is_the_area_generators(self):
        text = open(os.path.join(ROOT_DIR, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua'), encoding='utf-8').read()
        block = text[text.index('\tcryptkit = {'):]
        for fam, z in g.CRYPT_Z.items():
            m = re.search(r'\b%s = \{z = (\d+)' % fam, block)
            self.assertIsNotNone(m, fam)
            self.assertEqual(int(m.group(1)), z, fam)

    def test_palettes(self):
        t = self.tilesets
        have = set(t['terrain'][g.CRYPT_PALETTE]) | set(t['raw'][g.CRYPT_PALETTE]) | set(t['raw'][g.CRYPT_PALETTE + ' border pieces'])
        self.assertEqual(have, {r['id'] for r in self.crows})
        self.assertEqual({r['group'] for r in self.crows if r['id'] in t['terrain'][g.CRYPT_PALETTE]}, {'ground'})


class Decor3(unittest.TestCase):
    """the decor of pair 112 (O912) in the committed files: no brush, every piece in the raw palette of its family once"""
    def test_palettes(self):
        drows = g.read_decor3()
        self.assertEqual(len(drows), 123)
        raw = json.loads(g.outputs()['cinders_tilesets.json'])['raw']
        for fam in g.DECOR3_FAMILIES:
            self.assertEqual(raw[g.DECOR3_PALETTE % fam], [r['id'] for r in drows if r['family'] == fam], fam)
        names = [g.DECOR3_PALETTE % f for f in g.DECOR3_FAMILIES]
        seen = [i for n in names for i in raw[n]]
        self.assertEqual(sorted(seen), sorted(r['id'] for r in drows))
        self.assertEqual(sorted(seen), list(range(51300, 51423)))


class Decor4(unittest.TestCase):
    """the decor of pair 114 (O915) in the committed files: no brush, every piece in the raw palette of its family once"""
    def test_palettes(self):
        drows = g.read_decor4()
        self.assertEqual(len(drows), 219)
        raw = json.loads(g.outputs()['cinders_tilesets.json'])['raw']
        for fam in g.DECOR4_FAMILIES:
            self.assertEqual(raw[g.DECOR4_PALETTE % fam], [r['id'] for r in drows if r['family'] == fam], fam)
        names = [g.DECOR4_PALETTE % f for f in g.DECOR4_FAMILIES]
        self.assertFalse(set(names) & {g.DECOR3_PALETTE % f for f in g.DECOR3_FAMILIES})
        seen = [i for n in names for i in raw[n]]
        self.assertEqual(sorted(seen), list(range(52200, 52419)))



class Waterfalls(unittest.TestCase):
    """the library waterfalls of pair 116 (O942) in the committed files: no brush, every piece in the raw palette once"""
    def test_palette(self):
        wrows = g.read_waterfalls()
        self.assertEqual(len(wrows), 64)
        raw = json.loads(g.outputs()['cinders_tilesets.json'])['raw']
        self.assertEqual(raw[g.WATERFALLS_PALETTE], list(range(52419, 52483)))
        others = [i for n, ids in raw.items() if n != g.WATERFALLS_PALETTE for i in ids]
        self.assertFalse(set(others) & set(raw[g.WATERFALLS_PALETTE]))
        brushes = g.outputs()['cinders_brushes.json']
        self.assertNotIn('52419', brushes)

if __name__ == '__main__':
    unittest.main(verbosity=1)
