#!/usr/bin/env python3
"""Tests of the walk tour (O1133): the delay line of tools/ci/walk_tour.py on a local echo server, the reading of the client's log, the verdict and
the report. No client, no game server.

  python3 -I tools/ci/walk_tour_test.py
"""
import os
import socket
import sys
import threading
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import walk_tour as W  # noqa: E402


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


LOGIC = read('client', 'overlay', 'modules', 'test_walktour', 'walktourlogic.lua')
GOOD = ['walktour: net br', 'walktour: check ok br 220 lane at 1,2,7 monsters 0', 'walktour: check ok br 220 pack at 1,2,7 monsters 3',
        'walktour: walked br 220 lane steps 9 floors 0 server moved', 'walktour: walked br 220 pack steps 4 floors 0 server moved',
        'walktour: held br 220 lane ms 3000 stood 40 longest 20 stops 0 moved true', 'walktour: done ok']


class DelayLine(unittest.TestCase):
    def setUp(self):
        self.echo = socket.create_server(('127.0.0.1', 0))

        def serve():
            conn, _ = self.echo.accept()
            while True:
                data = conn.recv(65536)
                if not data:
                    conn.close()
                    return
                conn.sendall(data)
        threading.Thread(target=serve, daemon=True).start()
        self.line = W.DelayLine(self.echo.getsockname())
        self.sock = socket.create_connection(('127.0.0.1', self.line.port))
        self.sock.settimeout(10)

    def tearDown(self):
        self.sock.close()
        self.line.close()
        self.echo.close()

    def trip(self):
        start = time.monotonic()
        self.sock.sendall(b'x')
        self.sock.recv(1)
        return time.monotonic() - start

    def test_round_trip(self):
        self.line.net = (100, 0, 0, 0)
        self.assertGreaterEqual(self.trip(), 0.099)
        self.assertEqual(self.line.connections, 1)

    def test_order_is_kept(self):
        self.line.net = (10, 15, 0.2, 30)
        sent = b''.join(b'%05d' % i for i in range(120))

        def push():
            for i in range(0, len(sent), 5):
                self.sock.sendall(sent[i:i + 5])
                time.sleep(0.001)
        threading.Thread(target=push, daemon=True).start()
        got = b''
        while len(got) < len(sent):
            got += self.sock.recv(65536)
        self.assertEqual(got, sent)
        self.assertGreater(self.line.spikes, 0)

    def test_end_is_passed_on(self):
        self.sock.shutdown(socket.SHUT_WR)
        self.assertEqual(self.sock.recv(1), b'')


class Verdict(unittest.TestCase):
    def why(self, lines, planned=2, connections=1):
        return W.verdict(W.read_log(lines), planned, connections)

    def test_good(self):
        self.assertEqual(self.why(GOOD), [])

    def test_each_fault_fails(self):
        self.assertTrue(self.why(GOOD, planned=3))
        self.assertTrue(self.why(GOOD, connections=0))
        self.assertTrue(self.why(GOOD[:-1]))
        self.assertTrue(self.why(GOOD + ['walktour: check FAULT br 220 lane: own character at 1,1,7, the server has 1,2,7'], planned=2))
        self.assertTrue(self.why(['WARNING: [selfsync] own character was on 1,1,7, moved to the server\'s 1,2,7'] + GOOD))
        self.assertTrue(self.why(['ERROR: no creature found to move'] + GOOD))
        self.assertTrue(self.why(['ERROR: no thing at pos:1,1,7, stackpos:10'] + GOOD))
        self.assertTrue(self.why([r.replace('monsters 3', 'monsters 0') for r in GOOD]))
        self.assertTrue(self.why([r.replace('moved true', 'moved false') for r in GOOD]))

    def test_a_leg_nobody_walked_fails(self):
        for old, new in (('steps 4', 'steps 0'), ('pack steps 4 floors 0 server moved', 'pack steps 4 floors 0 server still')):
            self.assertEqual(self.why([r.replace(old, new) for r in GOOD]), ['nobody walked: br 220 pack'])
        self.assertEqual(self.why([r for r in GOOD if 'walked br 220 pack' not in r]), ['nobody walked: br 220 pack'])
        stairs = [r.replace('pack', 'stairs') for r in GOOD]
        self.assertEqual(self.why(stairs), ['no floor changed: br 220 stairs'])
        self.assertEqual(self.why([r.replace('stairs steps 4 floors 0', 'stairs steps 4 floors 1') for r in stairs]), [])

    def test_the_line_is_the_one_the_client_writes(self):
        self.assertIn("'walked %s steps %d floors %d server %s'", LOGIC)

    def test_report(self):
        facts = W.read_log(GOOD)
        args = types.SimpleNamespace(seed=1, speeds=[220], nets=['br'])
        page = W.report(facts, [], args, types.SimpleNamespace(spikes=4))
        self.assertIn('**PASS**', page)
        self.assertIn('| br | 220 | 1.3% | 20 ms | 0 |', page)
        self.assertIn('**FAIL**', W.report(facts, ['x'], args, types.SimpleNamespace(spikes=4)))


class Plan(unittest.TestCase):
    def test_names_agree(self):
        nets = LOGIC.split('L.NETS = {')[1].split('}')[0].replace("'", '').replace(' ', '').split(',')
        self.assertEqual(nets, list(W.NETS))

    def test_planned(self):
        self.assertEqual(W.planned_checks(['br'], [220], ['lane'], LOGIC), 4)
        self.assertGreater(W.planned_checks(list(W.NETS), [220, 450, 900], [], LOGIC), 400)

    def test_settle_is_longer_than_the_slowest_round_trip(self):
        settle = int(LOGIC.split('L.SETTLE_MS = ')[1].split()[0])
        self.assertGreater(settle, max(r + 2 * j + 2 * w for r, j, _, w in W.NETS.values()))

    def test_keys(self):
        self.assertEqual(W.key_changes(['Up', 'Left'], ['Up', 'Right']), (['Left'], ['Right']))

    def test_redact(self):
        self.assertEqual(W.redact('a secret1 b', {'CHAOS_LIVE_PASSWORD': 'secret1'}), 'a <removed> b')


class Wiring(unittest.TestCase):
    def test_test_only(self):
        self.assertNotIn('walk_stage', read('server', 'tools', 'install_all.py'))
        self.assertIn('[ "${UL_WALKTOUR:-0}" = 1 ] || return 0', read('tools', 'ci', 'unity_live_check.sh'))


if __name__ == '__main__':
    unittest.main()
