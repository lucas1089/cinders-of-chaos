#!/usr/bin/env python3
"""python3 -I server/tools/install_identify_test.py : install_identify.py on a synthetic items.otb / items.xml (config, the two
nodes with their sources' looks and flags, a missing source, an id taken, idempotent, the dry run)."""
import os, struct, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_identify as T  # noqa: E402
from install_gems import scan, escape, attr, START, END, A_SERVERID, A_CLIENTID, FLAG_STACKABLE, FLAG_USEABLE  # noqa: E402


def item_node(sid, cid, flags=0):
    body = struct.pack('<I', flags) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', cid))
    return bytes([START]) + escape(bytes([0])) + escape(body) + bytes([END])


def otb(*nodes):
    return b'\0\0\0\0' + bytes([START, 0]) + escape(struct.pack('<I', 0)) + b''.join(nodes) + bytes([END])


class Identify(unittest.TestCase):
    def setUp(self):
        self.items = T.read_config()
        self.scroll, self.infinite = self.items
        self.base = otb(item_node(self.scroll['sourceId'], 11510, FLAG_STACKABLE), item_node(self.infinite['sourceId'], 46722, FLAG_USEABLE))

    def by(self, data):
        return {k[2]: k for k in scan(data)[0]}

    def test_config(self):
        self.assertEqual([i['id'] for i in self.items], [60421, 60422])

    def test_nodes(self):
        new, _, done = T.patch_otb(self.base, self.items)
        by = self.by(new)
        self.assertEqual((by[60421][3], by[60422][3], len(done)), (11510, 46722, 2))
        self.assertTrue(by[60421][5] & FLAG_STACKABLE)
        # a plain use, never "use with": the client looks 11510 and 46722 ask for no target
        self.assertFalse(by[60421][5] & FLAG_USEABLE or by[60422][5] & FLAG_USEABLE)
        self.assertFalse(by[60422][5] & FLAG_STACKABLE)
        self.assertEqual(T.patch_otb(new, self.items)[0], new)
        # an install of before O1204 has the flag: the next one takes it off
        old = otb(item_node(self.scroll['sourceId'], 11510, FLAG_STACKABLE), item_node(60421, 11510, FLAG_STACKABLE | FLAG_USEABLE))
        self.assertFalse(self.by(T.patch_otb(old, self.items)[0])[60421][5] & FLAG_USEABLE)

    def test_missing_source_and_taken_id(self):
        only = otb(item_node(self.scroll['sourceId'], 11510, FLAG_STACKABLE))
        new, notes, done = T.patch_otb(only, self.items)
        self.assertEqual([i['id'] for i in done], [60421])
        self.assertIn('WARNING', ' '.join(notes))
        with self.assertRaises(SystemExit):
            T.patch_otb(otb(item_node(self.scroll['sourceId'], 11510), item_node(60421, 5)), self.items)

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(d + '/items')
            otb_path, xml_path = d + '/items/items.otb', d + '/items/items.xml'
            open(otb_path, 'wb').write(self.base)
            open(xml_path, 'w').write('<items>\n</items>\n')
            self.assertEqual(T.main([d, '--dry-run']), 0)
            self.assertEqual(open(otb_path, 'rb').read(), self.base)
            self.assertEqual(T.main([d]), 0)
            once = open(otb_path, 'rb').read(), open(xml_path).read()
            self.assertEqual(once[1].count('scroll of identify"'), 2)
            self.assertEqual(T.main([d]), 0)
            self.assertEqual((open(otb_path, 'rb').read(), open(xml_path).read()), once)
            open(xml_path, 'w').write('<items>\n\t<item id="60421" name="x" />\n</items>\n')
            with self.assertRaises(SystemExit):
                T.main([d])


if __name__ == '__main__':
    unittest.main()
