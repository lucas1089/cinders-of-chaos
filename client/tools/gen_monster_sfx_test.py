"""Tests of gen_monster_sfx.py (O891): the soundlogic reader of the monster sets, the csv rules on synthetic rows and
the committed files against soundlogic.lua and docs/CREDITS.md."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_monster_sfx as M  # noqa: E402
import gen_world_sfx as G  # noqa: E402

LOGIC = ("S.FAMILIES = { 'undead', 'ghost' }\n"
         "S.IDLE_FAMILIES = { 'ghost' }\n")


def fake_ogg(rate=M.RATE, samples=11025):
    head = b'OggS' + b'\x00' * 24 + b'\x01vorbis' + b'\x00' * 4 + bytes([1]) + struct.pack('<I', rate) + b'\x00' * 20
    tail = b'OggS' + b'\x00\x04' + struct.pack('<q', samples) + b'\x00' * 20
    return head + tail


class FilesTest(unittest.TestCase):
    def test_reader(self):
        self.assertEqual(M.monster_files(LOGIC), {'undead_attack', 'undead_hurt', 'undead_death', 'ghost_attack',
                                                  'ghost_hurt', 'ghost_death', 'ghost_idle'})

    def test_committed(self):
        rows = G.read_rows(M.CSV)
        errs, total = M.problems(rows, M.OUT, open(M.LOGIC, encoding='utf-8').read(),
                                 open(M.CREDITS, encoding='utf-8').read())
        self.assertEqual(errs, [])
        self.assertLessEqual(total, M.MAX_BYTES)
        self.assertEqual({r['file'] for r in rows}, M.monster_files(open(M.LOGIC, encoding='utf-8').read()))
        for r in rows:
            self.assertEqual(r['licence'], 'CC0 1.0', r['file'])


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_rate_and_sets(self):
        data = fake_ogg(rate=44100)
        with open(os.path.join(self.d, 'undead_attack.ogg'), 'wb') as f:
            f.write(data)
        r = {'file': 'undead_attack', 'freesound_id': '1', 'author': 'a', 'title': 't', 'licence': 'CC0 1.0',
             'start_ms': '0', 'length_ms': '500', 'rate': '44100', 'fade_in_ms': '5', 'lufs': '-16', 'lufs_made': '-16',
             'sha256': hashlib.sha256(data).hexdigest()}
        errs = '\n'.join(M.problems([r], self.d, LOGIC, None)[0])
        self.assertIn('rate 44100', errs)
        self.assertIn('ghost_idle: a monster set of soundlogic.lua, no csv row', errs)


if __name__ == '__main__':
    unittest.main()
