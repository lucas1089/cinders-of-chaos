"""Tests of gen_ambience.py (O891): the biome list reader, the csv rules and the file checks on synthetic data, the
committed loops against the logic."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ambience as G  # noqa: E402


def fake_ogg(channels=2, rate=G.RATE, seconds=30.0):
    """a byte string with the two facts ogg_info reads: the vorbis id header and the last page's granule"""
    head = b'OggS' + b'\x00' * 24 + b'\x01vorbis' + b'\x00' * 4 + bytes([channels]) + struct.pack('<I', rate) + b'\x00' * 20
    tail = b'OggS' + b'\x00\x04' + struct.pack('<q', int(seconds * rate)) + b'\x00' * 20
    return head + tail


def row(biome, data, **kw):
    r = {'file': 'amb_' + biome, 'biome': biome, 'seconds': '30.000', 'lufs': '-24.0', 'peak_db': '-9.0',
         'recipe': 'r1', 'sha256': hashlib.sha256(data).hexdigest()}
    r.update(kw)
    return r


class BiomesTest(unittest.TestCase):
    def test_reader(self):
        self.assertEqual(G.logic_biomes("A.BIOMES = { 'cave', 'sky' }\n"), ['cave', 'sky'])
        self.assertEqual(G.logic_biomes('nothing here'), [])

    def test_logic_and_recipes_agree(self):
        self.assertEqual(sorted(G.logic_biomes()), sorted(G.LOOPS))

    def test_lengths_in_range(self):
        for biome, (secs, _seed) in G.LOOPS.items():
            self.assertTrue(G.MIN_SECONDS <= secs <= G.MAX_SECONDS, biome)

    def test_committed_files_pass(self):
        errs, total = G.problems(G.read_rows())
        self.assertEqual(errs, [])
        self.assertLessEqual(total, G.MAX_BYTES)


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def put(self, biome, data):
        with open(os.path.join(self.d, 'amb_' + biome + '.ogg'), 'wb') as f:
            f.write(data)

    def run_rows(self, rows, biomes=('cave',)):
        return G.problems(rows, out_dir=self.d, biomes=list(biomes), want_recipe='r1')[0]

    def test_good(self):
        data = fake_ogg()
        self.put('cave', data)
        self.assertEqual(self.run_rows([row('cave', data)]), [])

    def test_hash_mono_rate_length(self):
        data = fake_ogg(channels=1, rate=44100, seconds=50)
        self.put('cave', data)
        errs = self.run_rows([row('cave', data, sha256='0' * 64, seconds='50.000')])
        joined = '\n'.join(errs)
        self.assertIn('sha256', joined)
        self.assertIn('want stereo', joined)
        self.assertIn('outside', joined)

    def test_loudness_and_peak(self):
        data = fake_ogg()
        self.put('cave', data)
        errs = '\n'.join(self.run_rows([row('cave', data, lufs='-18.0', peak_db='-1.0')]))
        self.assertIn('LUFS', errs)
        self.assertIn('peak', errs)

    def test_recipe_and_names(self):
        data = fake_ogg()
        self.put('cave', data)
        errs = '\n'.join(self.run_rows([row('cave', data, recipe='old', file='amb_x')]))
        self.assertIn('another version', errs)
        self.assertIn('must be amb_cave', errs)

    def test_missing_loop_and_stray_file(self):
        self.put('stray', fake_ogg())
        errs = '\n'.join(self.run_rows([], biomes=('cave',)))
        self.assertIn('cave: biome of ambiencelogic.lua has no loop', errs)
        self.assertIn('amb_stray.ogg: file has no csv row', errs)

    def test_unknown_biome(self):
        data = fake_ogg()
        self.put('moon', data)
        errs = '\n'.join(self.run_rows([row('moon', data)], biomes=('cave',)))
        self.assertIn('no recipe here', errs)
        self.assertIn('not in ambiencelogic.lua', errs)


if __name__ == '__main__':
    unittest.main()
