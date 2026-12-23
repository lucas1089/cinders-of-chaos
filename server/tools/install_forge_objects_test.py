#!/usr/bin/env python3
"""python3 -I server/tools/install_forge_objects_test.py : install_forge_objects.py (O1075) on synthetic server files: an empty table
writes nothing, each row waits for its own pair, nodes and items.xml block, a second run, a taken id, the install_all wiring."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_all as A  # noqa: E402
import install_forge_objects as T  # noqa: E402
from install_gems import scan  # noqa: E402
from install_dark_tiles import node_bytes  # noqa: E402

HEAD = 'server_id,client_id,pair,key,name,name_pt,kind,otb_group,otb_flags,top_order,speed,light_level,light_color,weight\n'
ROWS = HEAD + '52490,48490,123,idol,ember idol,idolo,solid,0,16777221,0,0,5,206,0\n52491,48491,124,ring,ash ring,anel,pickup,0,96,0,0,0,0,150\n'


def node(sid, cid):
    return node_bytes(dict(otb_flags=0, server_id=sid, client_id=cid, otb_group=0, speed=0, light_level=0, light_color=0, top_order=0))


def read(path):
    with open(path, 'rb') as f:
        return f.read()


class Install(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.data = os.path.join(self.dir, 'data')
        os.makedirs(os.path.join(self.data, 'items'))
        self.put('data/items/items.otb', b'\0\0\0\0\xfe\0\0\0\0\0' + node(2400, 2400) + b'\xff')
        self.put('data/items/items.xml', b'<?xml version="1.0"?>\n<items>\n\t<item id="2400" name="x" />\n</items>\n')
        self.table = os.path.join(self.dir, 't.csv')
        self.put('t.csv', ROWS.encode())

    def put(self, name, raw):
        with open(os.path.join(self.dir, name), 'wb') as f:
            f.write(raw)

    def get(self):
        return [read(os.path.join(self.data, 'items', n)) for n in ('items.otb', 'items.xml')]

    def run_it(self, pair, *extra):
        self.put('config.lua', b'chaosClientPair = %d\n' % pair)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = T.main([self.data, '--table', self.table, *extra])
        return code, out.getvalue()

    def test_the_committed_table(self):
        T.rows_of()

    def test_every_row_waits_for_its_pair(self):
        old = self.get()
        code, out = self.run_it(122)
        self.assertEqual((code, self.get()), (0, old))
        self.assertEqual(out.count('WARNING'), 2)
        self.run_it(123, '--dry-run')
        self.assertEqual(self.get(), old)
        code, out = self.run_it(123)
        self.assertEqual((code, out.count('WARNING')), (0, 1))
        got = {k[2]: k[3:6] for k in scan(self.get()[0])[0]}
        self.assertEqual(got, {2400: (2400, 0, 0), 52490: (48490, 0, 16777221)})
        self.assertIn(b'\t<item id="52490" article="an" name="ember idol" />\n', self.get()[1])
        self.run_it(124)
        both = self.get()
        self.assertIn(b'<item id="52491" article="an" name="ash ring">\n\t\t<attribute key="weight" value="150" />', both[1])
        self.run_it(130)
        self.assertEqual(self.get(), both, 'a second run changes nothing')
        self.assertEqual(read(os.path.join(self.data, 'items', 'items.otb.bak')), old[0])

    def test_empty_table_and_taken_ids(self):
        self.put('t.csv', HEAD.encode())
        old = self.get()
        self.assertIn('nothing to install', self.run_it(200)[1])
        self.assertEqual(self.get(), old)
        self.put('t.csv', ROWS.encode())
        self.put('data/items/items.xml', b'<items>\n\t<item fromid="52000" toid="52500" name="x" />\n</items>\n')
        old = self.get()
        with self.assertRaises(SystemExit):
            self.run_it(123)
        self.assertEqual(self.get(), old)

    def test_the_wiring(self):
        self.assertGreater(A.STEPS.index('forgeobjects'), A.STEPS.index('librarywaterfalls'))
        self.assertIn('install_forge_objects.py', A.__doc__)
        self.assertTrue(callable(A.step_forgeobjects))


if __name__ == '__main__':
    unittest.main()
