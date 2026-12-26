#!/usr/bin/env python3
"""Tests of the mechanisms of a sent map (O1147, server/tools/map_mechs.py): every kind accepted, one refusal of each rule, the chest's worth against
the hunting gold, the move to the world, a map packed, joined and installed, and the Lua file read by the server's own rules."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'tools', 'ci')]
import install_world as IW  # noqa: E402
import map_mechs as MM  # noqa: E402
import testskip  # noqa: E402
import world_extras_test as XT  # noqa: E402

X = XT.X
TILES = XT.tiles()
ITEM = next(i for i, g in sorted(MM.prices().items()) if g == 10)   # a cheap thing an NPC buys


def mechs():
    return [
        dict(k='lever', n=1, at=[101, 203, 7], id=1945),
        dict(k='wall', n=2, tiles=[[104, 206, 7, 1050], [105, 206, 7, 1050]], levers=[1], ordered=False, secs=60),
        dict(k='chest', n=3, at=[102, 201, 7], id=1740, i=0, u=12345, level=50, gold=1000, items=[[ITEM, 5]]),
        dict(k='door', n=4, at=[108, 206, 7], id=1209, inside=[108, 205, 7], outside=[108, 207, 7], need=dict(item=[2089, 1], take=True)),
        dict(k='door', n=5, at=[109, 206, 7], id=1209, inside=[109, 205, 7], outside=[109, 207, 7], need=dict(chest=3)),
        dict(k='door', n=6, at=[120, 206, 7], id=1209, inside=[120, 205, 7], outside=[120, 207, 7], need=dict(level=60)),
        dict(k='passage', n=7, at=[106, 203, 7], id=1740, to=[100, 200, 8]),
        dict(k='trap', n=8, tiles=[[101, 215, 7], [102, 215, 7]], pct=10, element='fire', secs=3),
        dict(k='ambush', n=9, tiles=[[104, 215, 7]], m=[['Rat', 4], ['Wolf', 4]], r=2, secs=300),
    ]


class Rules(unittest.TestCase):
    def test_every_kind(self):
        self.assertEqual({m['k'] for m in mechs()}, set(MM.KINDS))
        self.assertEqual(MM.errors(mechs(), TILES, 50), [])
        self.assertEqual(MM.errors([], TILES, 50), [])

    def test_refusals(self):
        def said(which, **kw):
            rows = mechs()
            m = next(m for m in rows if m["n"] == which)
            m.update(kw)
            return ' | '.join(t for t, _p in MM.errors(rows, TILES, 50))
        for n, kw, text in (
                (1, dict(k='bomb'), 'tipo desconhecido'), (1, dict(n=2), 'número repetido'), (1, dict(id=None), 'falta o objeto'), (1, dict(script='x'), 'campo que o servidor'),
                (1, dict(at=[9, 9, 7]), 'fora do mapa'), (1, dict(at=[112, 209, 7]), 'dentro de uma casa'), (1, dict(at=[102, 201, 7]), 'usam o mesmo tile'),
                (2, dict(levers=[]), '1 a 10 alavancas'), (2, dict(levers=[7]), 'não existe mais'), (2, dict(levers=[7]), 'Alavanca 1 não abre nada'), (2, dict(secs=5), '10 a 3600'),
                (2, dict(tiles=[[104, 206, 7]]), 'precisa de 1 a 60'), (2, dict(tiles=[[104, 206, 7, 0]]), 'sem nada que feche'), (2, dict(ordered=1), 'ordem'),
                (3, dict(gold=0, items=[]), 'está vazio'), (3, dict(items=[[2160, 1]]), 'não pode ir em um baú'), (3, dict(i=12), 'sem número próprio'), (3, dict(level=49), 'abaixo de 50'),
                (3, dict(gold=MM.chest_limit(50) - 49), 'O limite deste nível é'), (3, dict(items=[[ITEM, 101]]), 'de 1 a 100'),
                (4, dict(need={}), 'escolha o que abre'), (4, dict(need=dict(level=5, chest=3)), 'escolha o que abre'), (4, dict(need=dict(item=[2089, 1])), 'item de 1 a 100'),
                (4, dict(inside=None), 'dois lados'), (5, dict(need=dict(chest=1)), 'o baú que abre não existe'), (7, dict(to=[1, 2]), 'falta a saída'),
                (8, dict(pct=31), '1 a 30%'), (8, dict(element='void'), 'elemento'), (8, dict(secs=0), 'volta a funcionar'),
                (9, dict(m=[['Rat', 9]]), 'chama de 1 a 8'), (9, dict(m=[['Rat', 5], ['Wolf', 4]]), 'chama de 1 a 8'), (9, dict(secs=299), 'a cada 5 minutos'), (9, dict(r=9), 'até 5 tiles')):
            self.assertIn(text, said(n, **kw), (n, kw))
        self.assertEqual(said(3, gold=MM.chest_limit(50) - 50), '')
        two = mechs() + [dict(mechs()[2], n=10, at=[103, 210, 7])]
        self.assertIn('repete o número de outro baú', MM.errors(two, TILES, 50)[0][0])
        self.assertIn('inválidos', MM.errors({'a': 1}, TILES, 50)[0][0])
        self.assertIn('limite', MM.errors([{}] * 201, TILES, 50)[0][0])

    def test_things_that_move(self):
        flags = {1740: 0b1101100, 1050: 1, 1945: 0, 1209: 1}
        got = MM.loose(mechs(), flags.get)
        self.assertEqual([(t.split(':')[0], p) for t, p in got], [('Baú 3', [102, 201, 7]), ('Passagem secreta 7', [106, 203, 7])])
        self.assertEqual([p for _t, p in MM.loose(mechs(), {1050: 64}.get)], [[104, 206, 7], [105, 206, 7]])
        self.assertEqual(MM.loose(mechs(), {1740: 9}.get), [])

    def test_gold(self):
        self.assertEqual((MM.hour_gold(1), MM.hour_gold(100), MM.hour_gold(9999)), (19000, 164000, 1970000))
        self.assertEqual(MM.hour_gold(200), 391500)
        self.assertNotIn(2160, MM.prices())  # a coin
        self.assertGreater(len(MM.prices()), 1000)

    def test_the_blocks_are_the_servers(self):
        cfg = MM._read('scripts/chaos/map_mechs_config.lua')
        self.assertIn('perMap = %d, maps = %d' % (MM.CHESTS, X.COLS * X.ROWS), cfg)
        for e in MM.ELEMENTS:
            self.assertIn('%s = {"%s"' % (e, e), cfg)

    def test_moved(self):
        a = mechs()
        b = MM.moved(a, 1000, 20)
        self.assertEqual(a, mechs())
        self.assertEqual((b[0]['at'], b[1]['tiles'][0], b[3]['inside'], b[6]['to'], b[7]['tiles'][1]),
                         ([1101, 223, 7], [1104, 226, 7, 1050], [1108, 225, 7], [1100, 220, 8], [1102, 235, 7]))


class World(unittest.TestCase):
    def test_from_the_map_to_the_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = os.path.join(tmp, 'extras'), os.path.join(tmp, 'out')
            os.makedirs(root)
            os.makedirs(out)
            with self.assertRaisesRegex(X.ExtraError, 'vale'):
                XT.pack(root, mechs=[dict(mechs()[2], gold=10 ** 8)])
            XT.pack(root, 'vale')
            man = XT.pack(root, mechs=mechs())
            self.assertEqual(X.main(['check', root]), 0)
            w, paths, _data = XT.world(out)
            self.assertEqual(X.join(w, paths, root, log=lambda *_a: None), 2)
            with open(paths['manifest'], encoding='utf-8') as f:
                world = json.load(f)
            data = MM.data_of('campaign_world', world)
            self.assertEqual([(m['id'], m['slot'], m['level'], len(m['mechs'])) for m in data['maps']], [('ilha', man['slot'], 50, 9)])
            dx, dy = man['offset']
            self.assertEqual(data['maps'][0]['mechs'][0]['at'], [101 + dx, 203 + dy, 7])
            self.assertIsNone(MM.data_of('campaign_world', {}))
            lib = os.path.join(tmp, 'mechs.lua')
            with open(lib, 'w', encoding='utf-8') as f:
                f.write(IW.mechs_lua(data))
            code = ('dofile("scripts/chaos/map_mechs_core.lua") local K = ChaosMapMechsCore local d = dofile(arg[1]) local cfg = dofile("scripts/chaos/map_mechs_config.lua") '
                    'assert(not K.index(d, "other")) local i = K.index(d, "campaign_world") local u, s = 0, 0 for _ in pairs(i.use) do u = u + 1 end for _ in pairs(i.step) do s = s + 1 end '
                    'local c for _, m in ipairs(d.maps[1].mechs) do if m.k == "chest" then c = m end end '
                    'print(i.count, u, s, #i.walls, K.storage(cfg, c), K.taken(c, 12345), d.maps[1].mechs[4].need.take)')
            for lua in ('luajit', 'lua5.3'):
                if testskip.which(lua):
                    run = os.path.join(tmp, 'run.lua')
                    with open(run, 'w', encoding='utf-8') as f:
                        f.write(code)
                    got = subprocess.run([lua, run, lib], cwd=MM.DATA, capture_output=True, text=True)
                    self.assertEqual(got.stdout.split(), ['9', '6', '3', '1', str(7103500 + 12 * man['slot']), 'true', 'true'], got.stderr)

    def test_an_untouched_map_has_no_mechs(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertNotIn('mechs', XT.pack(tmp))
            self.assertNotIn('mechs', copy.deepcopy(XT.pack(tmp, mechs=[])))


if __name__ == '__main__':
    unittest.main()
