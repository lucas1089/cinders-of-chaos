"""Tests of gen_footstep_sfx.py (O892): the reader of footsteplogic.lua's F.FILES, the csv rules on synthetic rows and
the committed files against footsteplogic.lua and docs/CREDITS.md."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_footstep_sfx as M  # noqa: E402

LOGIC = ("F.FILES = {\n"
         "  stone = { 'stone_1', 'stone_2' },\n"
         "  wood = { 'wood_1' },\n"
         "}\n")


def fake_ogg(rate=M.RATE, samples=6000):
    head = b'OggS' + b'\x00' * 24 + b'\x01vorbis' + b'\x00' * 4 + bytes([1]) + struct.pack('<I', rate) + b'\x00' * 20
    tail = b'OggS' + b'\x00\x04' + struct.pack('<q', samples) + b'\x00' * 20
    return head + tail


def row(name, data, rate=M.RATE, length=300):
    return {'file': name, 'freesound_id': '1', 'author': 'a', 'title': 't', 'licence': 'CC0 1.0', 'start_ms': '0',
            'length_ms': str(length), 'rate': str(rate), 'fade_in_ms': '5', 'level_db': '-14', 'level_made': '-14',
            'sha256': hashlib.sha256(data).hexdigest()}


class ReaderTest(unittest.TestCase):
    def test_files(self):
        self.assertEqual(M.logic_files(LOGIC), {'stone': ['stone_1', 'stone_2'], 'wood': ['wood_1']})

    def test_committed(self):
        rows = M.read_rows()
        logic = open(M.LOGIC, encoding='utf-8').read()
        errs, total = M.problems(rows, M.OUT, logic, open(M.CREDITS, encoding='utf-8').read())
        self.assertEqual(errs, [])
        self.assertLessEqual(total, M.MAX_BYTES)
        sets = M.logic_files(logic)
        self.assertEqual(len(sets), 12)
        self.assertEqual({r['file'] for r in rows}, {f for fs in sets.values() for f in fs})
        for r in rows:
            self.assertEqual(r['licence'], 'CC0 1.0', r['file'])
            self.assertLessEqual(int(r['length_ms']), M.MAX_STEP_MS, r['file'])


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def write(self, name, data):
        with open(os.path.join(self.d, name + '.ogg'), 'wb') as f:
            f.write(data)

    def test_rules(self):
        good = fake_ogg()
        bad_rate = fake_ogg(rate=44100)
        self.write('stone_1', good)
        self.write('stone_2', bad_rate)
        self.write('wood_1', good)
        rows = [row('stone_1', good), row('stone_2', bad_rate, rate=44100), row('wood_1', good, length=900)]
        errs = '\n'.join(M.problems(rows, self.d, LOGIC, None)[0])
        self.assertIn('stone_2: rate 44100', errs)
        self.assertIn('wood_1: a step of 900 ms', errs)
        self.assertIn('wood: 1 file(s) in F.FILES', errs)

    def test_sets(self):
        good = fake_ogg()
        self.write('stone_1', good)
        self.write('grass_1', good)
        rows = [row('stone_1', good), row('grass_1', good)]
        errs = '\n'.join(M.problems(rows, self.d, LOGIC, None)[0])
        self.assertIn('stone_2: in F.FILES of footsteplogic.lua, no csv row', errs)
        self.assertIn('grass_1: csv row in no class of footsteplogic.lua', errs)

    def test_credits(self):
        good = fake_ogg()
        self.write('stone_1', good)
        errs = '\n'.join(M.problems([row('stone_1', good)], self.d, None, 'nothing here')[0])
        self.assertIn('https://freesound.org/people/a/sounds/1/ is not in docs/CREDITS.md', errs)


if __name__ == '__main__':
    unittest.main()
