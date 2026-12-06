"""Tests of gen_world_sfx.py (O888): the soundlogic reader, the csv rules and the file checks on synthetic data."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_world_sfx as G  # noqa: E402


def fake_ogg(channels=1, rate=22050, samples=11025):
    """a byte string with the two facts ogg_info reads: the vorbis id header and the last page's granule"""
    head = b'OggS' + b'\x00' * 24 + b'\x01vorbis' + b'\x00' * 4 + bytes([channels]) + struct.pack('<I', rate) + b'\x00' * 20
    tail = b'OggS' + b'\x00\x04' + struct.pack('<q', samples) + b'\x00' * 20
    return head + tail


def row(name, data, **kw):
    r = {'file': name, 'freesound_id': '123', 'author': 'someone', 'title': 't', 'licence': 'CC0 1.0',
         'start_ms': '0', 'length_ms': '500', 'rate': '22050', 'fade_in_ms': '5', 'lufs': '-16', 'lufs_made': '-16',
         'sha256': hashlib.sha256(data).hexdigest()}
    r.update(kw)
    return r


LOGIC = ("S.SETS.chest = { group = 'world', prio = 1, files = { 'world/chest_1', 'world/chest_2' } }\n"
         "S.SETS.hit = { group = 'combat', files = { 'hit_1' } }\n")


class WorldFilesTest(unittest.TestCase):
    def test_reads_world_sets_only(self):
        self.assertEqual(G.world_files(LOGIC), {'chest_1', 'chest_2'})

    def test_real_logic_matches_csv(self):
        names = {r['file'] for r in G.read_rows()}
        self.assertEqual(G.world_files(open(G.LOGIC, encoding='utf-8').read()), names)


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def put(self, name, data):
        with open(os.path.join(self.d, name + '.ogg'), 'wb') as f:
            f.write(data)

    def test_clean(self):
        a, b = fake_ogg(), fake_ogg(samples=9000)
        self.put('chest_1', a)
        self.put('chest_2', b)
        rows = [row('chest_1', a), row('chest_2', b)]
        credits = ' '.join(G.page_url(r) for r in rows)
        errs, total = G.problems(rows, self.d, LOGIC, credits)
        self.assertEqual(errs, [])
        self.assertEqual(total, len(a) + len(b))

    def test_each_fault(self):
        a = fake_ogg(channels=2)
        self.put('chest_1', a)
        self.put('stray', fake_ogg())
        rows = [row('chest_1', a, licence='CC-BY 4.0', rate='48000'), row('chest_1', a)]
        errs, _ = G.problems(rows, self.d, LOGIC, '')
        text = '\n'.join(errs)
        for want in ('two rows', 'licence', 'rate 48000', 'not in docs/CREDITS.md', '2 channel(s)',
                     'stray.ogg: file has no csv row', 'chest_2: in a world set'):
            self.assertIn(want, text)

    def test_hash_and_cache(self):
        a = fake_ogg(samples=60000)          # 2.7 s at 22050 Hz: decodes past the engine cache
        self.put('chest_1', a)
        errs, _ = G.problems([row('chest_1', a, sha256='0' * 64, length_ms='2400')], self.d)
        text = '\n'.join(errs)
        self.assertIn('sha256 differs', text)
        self.assertIn('over the engine cache', text)

    def test_missing_file(self):
        errs, _ = G.problems([row('chest_1', b'')], self.d)
        self.assertIn('chest_1: no file', errs)


class RulesTest(unittest.TestCase):
    def test_cache_limit_per_rate(self):
        self.assertLessEqual(G.decoded_bytes(1.1, 44100), G.MAX_CACHE_BYTES)
        self.assertLessEqual(G.decoded_bytes(2.2, 22050), G.MAX_CACHE_BYTES)
        self.assertGreater(G.decoded_bytes(2.3, 22050), G.MAX_CACHE_BYTES)

    def test_fade_out(self):
        self.assertEqual(G.fade_out_ms(200), 60)
        self.assertEqual(G.fade_out_ms(2000), 300)

    def test_every_row_cc0_and_credited(self):
        credits = open(G.CREDITS, encoding='utf-8').read()
        for r in G.read_rows():
            self.assertEqual(r['licence'], 'CC0 1.0')
            self.assertIn(G.page_url(r), credits)


if __name__ == '__main__':
    unittest.main()
