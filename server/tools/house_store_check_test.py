#!/usr/bin/env python3
"""Tests of house_store_check.py (O953 B): the blob reader, the kinds, the rescue plan and script, the refusals, the
status file; a fake database applies the rescue script (DELETE of the exact row, the gated INSERT) row by row."""
import io
import json
import os
import re
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import house_store_check as H  # noqa: E402

PICK, MOVE = H.FLAG_PICKUPABLE | H.FLAG_MOVEABLE, H.FLAG_MOVEABLE
FLAGS = {2160: PICK, 1988: PICK, 2148: PICK, 1714: 0, 1650: MOVE, 2598: PICK}   # coin, backpack, gold, fixed chest, chair


def flags(iid):
    return FLAGS.get(iid)


def item(iid, attrs=b'', children=None):
    """the engine's stream form of one item (IOMapSerialize saveItem)"""
    b = struct.pack('<H', iid) + attrs
    if children is not None:
        b += bytes([H.ATTR_CONTAINER_ITEMS]) + struct.pack('<I', len(children)) + b''.join(children)
    return b + b'\x00'


def tile(pos, items):
    return struct.pack('<HHBI', pos[0], pos[1], pos[2], len(items)) + b''.join(items)


def s(text):
    raw = text.encode()
    return struct.pack('<H', len(raw)) + raw


COUNT = lambda n: bytes([15, n])  # noqa: E731
TEXT = lambda t: bytes([6]) + s(t)  # noqa: E731
AID = lambda a: bytes([4]) + struct.pack('<H', a)  # noqa: E731


def custom(pairs):
    out = bytes([H.ATTR_CUSTOM]) + struct.pack('<Q', len(pairs))
    for k, v in pairs:
        out += s(k)
        if isinstance(v, bool):
            out += bytes([4, 1 if v else 0])
        elif isinstance(v, int):
            out += bytes([2]) + struct.pack('<q', v)
        elif isinstance(v, float):
            out += bytes([3]) + struct.pack('<d', v)
        else:
            out += bytes([1]) + s(v)
    return out


# the map: house 1 at 100..101,100,7, house 2 at 200,200,7, a plain tile 300,300,7
MAP = {(100, 100, 7): 1, (101, 100, 7): 1, (200, 200, 7): 2, (300, 300, 7): 0}
WORLD = (lambda pos: MAP.get(pos), {1, 2})


class FakeDb:
    def __init__(self, rows, houses, players, inbox=None, online=0):
        self.rows = list(rows)                 # [(house_id, blob)]
        self.houses = houses                   # {id: (owner, name)}
        self.players = players                 # {guid: name}
        self.inbox = list(inbox or [])         # [(player, sid, pid, type, count, attrs)]
        self.online = online
        self.scripts = []

    def query(self, sql):
        if sql.startswith('SELECT `house_id`, HEX(`data`)'):
            return [[str(h), b.hex().upper()] for h, b in sorted(self.rows, key=lambda r: r[0])]
        if sql.startswith('SELECT `id`, `owner`, `name` FROM `houses`'):
            return [[str(i), str(o), n] for i, (o, n) in self.houses.items()]
        if sql.startswith('SELECT `id`, `name` FROM `players`'):
            return [[str(i), n] for i, n in self.players.items()]
        if sql.startswith('SELECT `player_id`, MAX(`sid`)'):
            out = {}
            for r in self.inbox:
                out[r[0]] = max(out.get(r[0], 0), r[1])
            return [[str(p), str(v)] for p, v in out.items()]
        if sql.startswith('SELECT COUNT(*) FROM `players_online`'):
            return [[str(self.online)]]
        if 'FROM `player_inboxitems` WHERE `player_id`' in sql:
            out = []
            for i, p, a, b in re.findall(r'SELECT (\d+), COUNT\(\*\) FROM `player_inboxitems` WHERE `player_id` = (\d+) '
                                         r'AND `sid` BETWEEN (\d+) AND (\d+)', sql):
                n = sum(1 for r in self.inbox if r[0] == int(p) and int(a) <= r[1] <= int(b))
                out.append([i, str(n)])
            return out
        raise AssertionError('unexpected query ' + sql)

    def script(self, sql, force=False):
        self.scripts.append(sql)
        lines = sql.strip().split('\n')
        assert lines[2] == 'START TRANSACTION;' and lines[-1] == 'COMMIT;', lines
        rows, inbox, ok = list(self.rows), list(self.inbox), 0
        for line in lines[3:-1]:
            m = re.match(r"DELETE FROM `tile_store` WHERE `house_id` = (\d+) AND `data` = UNHEX\('([0-9A-F]*)'\) LIMIT 1;$", line)
            if m:
                key = (int(m.group(1)), bytes.fromhex(m.group(2)))
                ok = 1 if key in rows else 0
                if ok:
                    rows.remove(key)
                continue
            if line == 'SET @chaos_hs_ok := ROW_COUNT();':
                continue
            if line.startswith('INSERT INTO `player_inboxitems`'):
                assert line.endswith('WHERE @chaos_hs_ok = 1;')
                if ok:
                    for p, sid, pid, t, c, a in re.findall(
                            r"SELECT (\d+) AS `p`, (\d+) AS `s`, (\d+) AS `q`, (\d+) AS `t`, (\d+) AS `c`, UNHEX\('([0-9A-F]*)'\) AS `a`", line):
                        inbox.append((int(p), int(sid), int(pid), int(t), int(c), bytes.fromhex(a)))
                continue
            raise AssertionError('unexpected line ' + line)
        self.rows, self.inbox = rows, inbox
        return []


def run(argv, db, world=WORLD, flags_fn=flags, server=None):
    with tempfile.TemporaryDirectory() as tmp:
        status = os.path.join(tmp, 'status.json')
        out = io.StringIO()
        with redirect_stdout(out):
            code = H.main([tmp, '--status', status] + argv, runner=db, world=world, flags=flags_fn,
                          server_check=lambda: list(server or []), environ={}, now=1000)
        st = None
        if os.path.isfile(status):
            with open(status, encoding='utf-8') as f:
                st = json.load(f)
    return code, out.getvalue(), st


def kv(text):
    return dict(line.split('=', 1) for line in text.splitlines() if '=' in line and not line.startswith('ORPHAN'))


class ReaderTests(unittest.TestCase):
    def test_header_and_items(self):
        blob = tile((100, 100, 7), [item(2160, COUNT(37)), item(1988, children=[item(2148, COUNT(5)), item(2598)])])
        pos, n, _p = H.read_header(blob)
        self.assertEqual((pos, n), ((100, 100, 7), 2))
        items = H.read_items(blob)
        self.assertEqual([i['id'] for i in items], [2160, 1988])
        self.assertEqual(items[0]['count'], 37)
        self.assertEqual(items[0]['attrs'], COUNT(37))
        self.assertEqual([k['id'] for k in items[1]['children']], [2148, 2598])
        self.assertEqual(items[1]['attrs'], b'')
        self.assertEqual(H.total(items), 4)

    def test_strings_custom_and_fixed(self):
        attrs = AID(1234) + TEXT('hello') + custom([('rarity', 3), ('name', 'x'), ('q', 1.5), ('bound', True)]) + COUNT(2)
        blob = tile((1, 2, 3), [item(2160, attrs)])
        it = H.read_items(blob)[0]
        self.assertEqual(it['attrs'], attrs)
        self.assertEqual(it['count'], 1)      # the count after a custom block is left to the engine

    def test_every_attribute_the_engine_writes(self):
        """a wrapped piece of furniture (unwrap id 43) and a rolled piece (rarity 42) do not stop the row"""
        kit = bytes([43]) + struct.pack('<H', 1650) + bytes([42]) + struct.pack('<i', 3) + bytes([41, 1, 39, 1, 40]) + bytes(15)
        items = H.read_items(tile((1, 2, 3), [item(2160, COUNT(5)), item(2598, kit)]))
        self.assertEqual([i['attrs'] for i in items], [COUNT(5), kit])
        out = H.analyse([(9, tile((900, 900, 7), [item(2160, COUNT(5)), item(2598, kit)]))], {9: (11, 'B')}, WORLD[0], WORLD[1], set(), flags, {11: 'Mira'})
        self.assertEqual([(r[3], r[4], r[5]) for r in out[0]['rescue']], [(2160, 5, COUNT(5)), (2598, 1, kit)])

    def test_fails_closed(self):
        good = tile((1, 1, 7), [item(2160, COUNT(3))])
        with self.assertRaises(H.ReadError):
            H.read_items(good + b'\x01')                         # bytes left over
        with self.assertRaises(H.ReadError):
            H.read_items(tile((1, 1, 7), [item(2160, bytes([99, 1]))]))   # unknown attribute
        with self.assertRaises(H.ReadError):
            H.read_items(good[:-2])                              # cut short
        with self.assertRaises(H.ReadError):
            H.read_header(b'\x01\x02')
        with self.assertRaises(H.ReadError):
            H.read_items(tile((1, 1, 7), [item(1988, children=[item(2148)])])[:-1])


class AnalyseTests(unittest.TestCase):
    def rows(self):
        return [
            (1, tile((100, 100, 7), [item(2160, COUNT(10))])),                          # fine
            (1, tile((150, 150, 7), [item(2160, COUNT(20))])),                          # tile gone
            (1, tile((300, 300, 7), [item(2598)])),                                    # plain tile now
            (1, tile((200, 200, 7), [item(1988, children=[item(2148, COUNT(9))])])),    # other house
            (9, tile((900, 900, 7), [item(1714, children=[item(2160, COUNT(1))])])),    # house gone, fixed chest
            (1, b'\x01'),                                                               # unreadable
        ]

    def test_kinds(self):
        out = H.analyse(self.rows(), {1: (10, 'Ash Row 1'), 9: (11, 'Gone')}, WORLD[0], WORLD[1], set())
        self.assertEqual([o['kind'] for o in out], ['TILE_GONE', 'TILE_GONE', 'OTHER_HOUSE', 'HOUSE_GONE', 'UNREADABLE'])
        self.assertEqual(out[2]['detail'], 'the tile is house 2 now')
        self.assertEqual(out[2]['items'], 2)
        self.assertIsNone(out[0]['rescue'])     # no flags: report only

    def test_house_in_xml_only_is_not_gone(self):
        rows = [(5, tile((100, 100, 7), [item(2160)]))]
        out = H.analyse(rows, {5: (10, 'x')}, WORLD[0], WORLD[1], {5})
        self.assertEqual(out[0]['kind'], 'OTHER_HOUSE')

    def test_rescue_plan(self):
        out = H.analyse(self.rows(), {1: (10, 'A'), 9: (11, 'B')}, WORLD[0], WORLD[1], set(), flags,
                        {10: 'Kael', 11: 'Mira'}, {10: 150})
        tg = out[0]['rescue']
        self.assertEqual(tg, [(10, 151, 0, 2160, 20, COUNT(20))])
        self.assertEqual([r[1] for r in out[1]['rescue']], [152])
        oh = out[2]['rescue']
        self.assertEqual([(r[1], r[2], r[3]) for r in oh], [(153, 0, 1988), (154, 153, 2148)])
        # the fixed chest stays with the map, its coin goes to Mira's mailbox (no inbox yet: sids from 101)
        self.assertEqual([(r[0], r[1], r[2], r[3]) for r in out[3]['rescue']], [(11, 101, 0, 2160)])
        self.assertIsNone(out[4]['rescue'])

    def test_rows_that_stay(self):
        rows = [(1, tile((150, 150, 7), [item(1650)])),                                  # furniture
                (1, tile((151, 150, 7), [item(1714)])),                                  # fixed item only
                (1, tile((152, 150, 7), [item(4444)])),                                  # not in items.otb
                (1, tile((153, 150, 7), [item(2160, bytes([99]))])),                     # items do not read
                (2, tile((154, 150, 7), [item(2160)])),                                  # no owner
                (3, tile((155, 150, 7), [item(2160)]))]                                  # owner deleted
        out = H.analyse(rows, {1: (10, 'A'), 2: (0, 'B'), 3: (77, 'C')}, WORLD[0], WORLD[1], {3}, flags, {10: 'Kael'})
        whys = [o['why'] for o in out]
        self.assertIn('furniture', whys[0])
        self.assertIn('nothing to move', whys[1])
        self.assertIn('not in items.otb', whys[2])
        self.assertIn('do not read', whys[3])
        self.assertEqual(whys[4], 'the house had no owner')
        self.assertIn('no character', whys[5])
        self.assertTrue(all(o['rescue'] is None for o in out))

    def test_script_shape(self):
        out = H.analyse(self.rows(), {1: (10, 'A'), 9: (11, 'B')}, WORLD[0], WORLD[1], set(), flags,
                        {10: 'Kael', 11: 'Mira'})
        sql = H.rescue_script(out)
        lines = sql.strip().split('\n')
        self.assertEqual(lines[2], 'START TRANSACTION;')
        self.assertEqual(lines[-1], 'COMMIT;')
        self.assertEqual(sql.count('COMMIT;'), 1)
        dels = [i for i, l in enumerate(lines) if l.startswith('DELETE')]
        ins = [i for i, l in enumerate(lines) if l.startswith('INSERT')]
        self.assertEqual(len(dels), 4)
        self.assertTrue(all(i < j for i, j in zip(dels, ins)))   # each row's DELETE before its items
        self.assertNotIn('TRUNCATE', sql.upper())
        self.assertNotIn('DELETE FROM `tile_store`;', sql)


class MainTests(unittest.TestCase):
    def db(self, **kw):
        rows = [(1, tile((100, 100, 7), [item(2160, COUNT(10))])),
                (1, tile((150, 150, 7), [item(1988, children=[item(2148, COUNT(9)), item(2598)])])),
                (1, tile((151, 150, 7), [item(1650)]))]
        return FakeDb(rows, {1: (10, 'Ash Row 1')}, {10: 'Kael'}, inbox=[(10, 120, 0, 2160, 1, b'')], **kw)

    def test_report(self):
        db = self.db()
        code, out, st = run([], db)
        self.assertEqual(code, 1)
        k = kv(out)
        self.assertEqual((k['house_store'], k['rows'], k['orphans'], k['orphan_items']), ('orphans', '3', '2', '4'))
        self.assertIn('ORPHAN TILE_GONE house=1 "Ash Row 1" owner=Kael(10) tile=150,150,7 items=3 (top=1)', out)
        self.assertEqual(st['orphans'], 2)
        self.assertEqual(st['time'], 1000)
        self.assertEqual(db.scripts, [])

    def test_clean(self):
        db = FakeDb([(1, tile((100, 100, 7), [item(2160)]))], {1: (10, 'A')}, {10: 'Kael'})
        code, out, st = run([], db)
        self.assertEqual(code, 0)
        self.assertEqual(kv(out)['house_store'], 'clean')
        self.assertEqual(st['orphans'], 0)

    def test_rescue_dry_run_writes_nothing(self):
        db = self.db()
        code, out, _st = run(['--rescue'], db)
        k = kv(out)
        self.assertEqual((k['house_store'], k['rescue_rows'], k['rescue_items']), ('rescue-plan', '1', '3'))
        self.assertIn('stays: item 1650 is furniture', out)
        self.assertEqual(db.scripts, [])
        self.assertEqual(code, 1)

    def test_rescue_write(self):
        db = self.db()
        code, out, st = run(['--rescue', '--write'], db)
        k = kv(out)
        self.assertEqual((k['house_store'], k['rescue_rows'], k['rescue_items']), ('rescued', '1', '3'))
        self.assertEqual(len(db.scripts), 1)
        self.assertEqual(len(db.rows), 2)                        # the moved row is gone, the furniture row stays
        new = [r for r in db.inbox if r[1] > 120]
        self.assertEqual([(r[1], r[2], r[3], r[4]) for r in new], [(121, 0, 1988, 1), (122, 121, 2148, 9), (123, 121, 2598, 1)])
        self.assertEqual(st['rescued'], 1)
        self.assertEqual(st['orphans'], 1)
        self.assertEqual(code, 1)                                # one orphan is left for a person
        # a second run finds nothing more to move
        code2, out2, _ = run(['--rescue', '--write'], db)
        self.assertEqual(kv(out2)['rescue_rows'], '0')
        self.assertEqual(len(db.scripts), 1)

    def test_row_gone_before_the_write_places_nothing(self):
        db = self.db()
        real = db.script

        def racing(sql, force=False):
            db.rows = [r for r in db.rows if r[0] != 1 or H.read_header(r[1])[0] != (150, 150, 7)]
            return real(sql, force)
        db.script = racing
        code, out, _st = run(['--rescue', '--write'], db)
        self.assertEqual([r for r in db.inbox if r[1] > 120], [])
        self.assertIn('rescue_skipped=1', out)

    def test_refused_while_running_or_online(self):
        db = self.db()
        code, out, _st = run(['--rescue', '--write'], db, server=['unit chaos-server is active'])
        self.assertEqual((code, kv(out)['house_store']), (1, 'refused'))
        self.assertEqual(db.scripts, [])
        db = self.db(online=2)
        code, out, _st = run(['--rescue', '--write'], db)
        self.assertEqual((code, kv(out)['house_store']), (1, 'refused'))
        self.assertEqual(db.scripts, [])

    def test_write_needs_rescue(self):
        code, out, _st = run(['--write'], self.db())
        self.assertEqual((code, kv(out)['house_store']), (1, 'refused'))

    def test_failed_script_rolls_back(self):
        db = self.db()
        db.script = lambda sql, force=False: ['ERROR 1062: duplicate']
        code, out, _st = run(['--rescue', '--write'], db)
        self.assertEqual(code, 3)
        self.assertIn('rolled back', out)
        self.assertEqual(len(db.rows), 3)


class MapTests(unittest.TestCase):
    def test_load_map_and_house_file(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest(testskip.skip('numpy', 'the picture cases'))
        import audit_map_synth as S
        with tempfile.TemporaryDirectory() as tmp:
            world = os.path.join(tmp, 'data', 'world')
            os.makedirs(world)
            tiles = {(100, 100, 7): dict(items=[351], house=1), (101, 100, 7): dict(items=[351], house=1),
                     (300, 300, 7): dict(items=[351])}
            S.write_map(os.path.join(world, 'm.otbm'), tiles, 'm-house.xml')
            S.write_houses(os.path.join(world, 'm-house.xml'), [dict(id=1, name='A', entry=(100, 99, 7)),
                                                                  dict(id=4, name='B', entry=(5, 5, 7))])
            with open(os.path.join(tmp, 'config.lua'), 'w') as f:
                f.write('mapName = "m"\n')
            args = H.make_parser().parse_args([tmp])
            map_file, houses, _otb, status = H.server_paths(tmp, args)
            self.assertEqual(map_file, os.path.join(world, 'm.otbm'))
            self.assertEqual(status, os.path.join(tmp, 'data', H.STATUS_NAME))
            self.assertEqual(H.read_xml_houses(houses), {1, 4})
            house_at, ids = H.load_map(map_file)
            self.assertEqual(ids, {1})
            self.assertEqual((house_at((100, 100, 7)), house_at((300, 300, 7)), house_at((5, 5, 5))), (1, 0, None))


if __name__ == '__main__':
    unittest.main()
