#!/usr/bin/env python3
"""Tests of forge_data.py (O1149) on synthetic rows: the SELECT script, the report, the line and its way back.
  python3 -I server/tools/forge_data_test.py
"""
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import forge_data as fd  # noqa: E402

NOW = 1791000000 + 1800
ROWS = ['pl\t138\t137\t8\t3\t900', 'pl\t139\t137\t8\t0\t300', 'pn\t2', 'hu\tAshen Caves\t36000\t900', 'hu\tFrost\\tHold\t60\t3', 'da\tAshen Caves\t7', 'da\tnear Cinderhold\t2',
        'ki\tCinder Imp\t5', 'fi\tGrimjaw\t9\t0\t4', 'ca\t4\tBrutal Strike\t70', 'on\t300-499\t4\t7200', 'go\tfaucet\tloot\t300-499\t9000', 'go\tsink\tsupplies\t300-499\t2100', 'zz\tx']


class ForgeData(unittest.TestCase):
    def server(self, d):
        for p, t in (('data/chaos_poi.lua', 'return {marks = {\n\t{k = "hunt", x = 1100, y = 1101, z = 8, n = "Ashen Caves", r = 1},\n\t{k = "hunt", x = 5, y = 6, z = 7, n = "Bone \\"Pits\\""},\n\t{k = "shop", x = 1, y = 1, z = 7, n = "T"},\n}}\n'),
                     ('data/world/chaos_world.json', '{"name": "Cinders Campaign", "map_sha256": "ab12"}'), ('config.lua', 'mapName = "campaign"\n'),
                     ('data/scripts/chaos/telemetry_config.lua', 'x = {\n\tplaceCell = 16,\n}\n')):
            q = os.path.join(d, p)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            with open(q, 'w', encoding='utf-8') as f:
                f.write(t)
        return d

    def test_sql(self):
        s = fd.build_sql(7, NOW)
        self.assertEqual(s.count(';'), 9)
        self.assertEqual(set(re.findall(r"SELECT '(\w\w)'", s)), set(fd.parse([])))
        for word in ('player', 'account', 'name', 'UPDATE', 'DELETE', 'INSERT'):
            self.assertNotIn(word, s)
        day = 1791000000 // 86400 * 86400 - 6 * 86400
        self.assertEqual(s.count('`at` >= %d ' % day) + s.count('`at` >= %d)' % day), 3, 'the day tables start at the day')
        for bad in (0, 91, 'x'):
            self.assertRaises(ValueError, fd.build_sql, bad, NOW)

    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            r = fd.report(fd.parse(ROWS), 7, NOW, self.server(d))
        self.assertEqual(r['world'], {'name': 'Cinders Campaign', 'map': 'campaign', 'sha': 'ab12'})
        self.assertEqual((r['cell'], r['allSquares'], r['squares'][0]), (16, 2, [138, 137, 8, 3, 900]))
        self.assertEqual(r['hunts'], [['Ashen Caves', 36000, 900, 7, [1100, 1101, 8]], ['Frost Hold', 60, 3, 0, None], ['Bone "Pits"', 0, 0, 0, [5, 6, 7]]])
        self.assertEqual((r['bosses'], r['casts'], r['killers'], r['played']), ([['Grimjaw', 9, 0, 4]], [[4, 'Brutal Strike', 70]], [['Cinder Imp', 5]], [['300-499', 4, 7200]]))
        self.assertEqual(r['economy'], [['faucet', 'loot', '300-499', 9000], ['sink', 'supplies', '300-499', 2100]])
        self.assertIn('Chefes que apareceram: 1, sem nenhuma vitória: 1', fd.summary(r))

    def test_line(self):
        d = fd.report(fd.parse(ROWS), 7, NOW, '/nowhere')
        line = fd.pack(d)
        self.assertEqual(fd.unpack(line), d)
        broken = 'Saúde do jogo\n' + '\n'.join(line[i:i + 60] for i in range(0, len(line), 60)) + '\nTerminou: 3 s'
        self.assertEqual(fd.unpack(broken), d, 'copied with the words round it, cut into lines')
        for text, why in (('', 'none'), ('olá', 'none'), (line[:80], 'cut'), (line[:-3], 'cut'), (line.replace(line[40], '+' if line[40] != '+' else 'a', 1), 'cut'), (fd.pack({'v': 2}), 'none')):
            with self.assertRaises(ValueError) as e:
                fd.unpack(text)
            self.assertEqual(str(e.exception), why)
        with self.assertRaises(ValueError) as e:
            fd.unpack(fd.pack({'v': 1, 'x': ' ' * (fd.MOST + 10)}))
        self.assertEqual(str(e.exception), 'big')

    def test_size(self):
        d = fd.report(fd.parse([]), 7, NOW, '/nowhere')
        d['squares'] = [[(i * 7919) % 900, (i * 104729) % 900, i % 15, (i * 31) % 13, (i * 137) % 9000] for i in range(fd.SQUARES)]
        self.assertLess(len(fd.pack(d)), 95000, 'the line fits a clipboard')


if __name__ == '__main__':
    unittest.main()
