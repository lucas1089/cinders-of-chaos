#!/usr/bin/env python3
"""tunnel_edge.py (O1136): the request the bridge gets, TLS, bytes both ways in order, the delay, the cut, a bridge that is down.
And the parts of the live run that must agree: tunnel_live.sh, tunnel_login.lua, tunnel-live.yml, the unit of the bridge."""
import os
import re
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import tunnel_edge as E  # noqa: E402

ASK = (b'GET /login HTTP/1.1\r\nHost: play.localtest\r\ncf-connecting-ip: 6.6.6.6\r\nCF-Pseudo-IPv4: 240.0.0.1\r\n'
       b'Upgrade: websocket\r\n\r\n')


def text(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as f:
        return f.read()


class Head(unittest.TestCase):
    def test_rewrite(self):
        lines = E.rewrite(ASK, '203.0.113.7').split(b'\r\n')
        self.assertEqual(lines[:3], [b'GET /login HTTP/1.1', b'Host: play.localtest', b'Upgrade: websocket'])
        self.assertEqual([x for x in lines if x.lower().startswith(b'cf-')], [b'CF-Connecting-IP: 203.0.113.7', b'CF-Ray: 0000000000000000-TST'])
        self.assertEqual(lines[-2:], [b'', b''])
        for bad in (b'POST /login HTTP/1.1\r\n\r\n', b'GET /login HTTP/1.0\r\n\r\n', b'GET login HTTP/1.1\r\n\r\n'):
            self.assertRaises(ValueError, E.rewrite, bad, '1.2.3.4')

    def test_loopback_only(self):
        self.assertEqual(E.address('127.0.0.1:8443'), ('127.0.0.1', 8443))
        for bad in ('0.0.0.0:8443', '10.0.0.1:1', '127.0.0.1', '127.0.0.1:70000'):
            self.assertRaises(Exception, E.address, bad)


class Live(unittest.TestCase):
    """the program itself in front of a fake bridge that answers 101 and echoes"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.crt, cls.key = os.path.join(cls.tmp.name, 'c'), os.path.join(cls.tmp.name, 'k')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=play.localtest',
                        '-addext', 'subjectAltName=DNS:play.localtest', '-keyout', cls.key, '-out', cls.crt], check=True, stderr=subprocess.DEVNULL)
        cls.heads = []
        cls.bridge = socket.create_server(('127.0.0.1', 0))
        threading.Thread(target=cls.echo_server, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.bridge.close()
        cls.tmp.cleanup()

    @classmethod
    def echo_server(cls):
        def one(c):
            with c:
                head = b''
                while b'\r\n\r\n' not in head:
                    head += c.recv(4096)
                cls.heads.append(head)
                c.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n')
                try:
                    while True:
                        data = c.recv(65536)
                        if not data:
                            return
                        c.sendall(data)
                except OSError:
                    pass
        while True:
            try:
                c, _ = cls.bridge.accept()
            except OSError:
                return
            threading.Thread(target=one, args=(c,), daemon=True).start()

    def edge(self, to, *more):
        p = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'tunnel_edge.py'), '--listen', '127.0.0.1:0', '--to', '127.0.0.1:%d' % to,
                              '--cert', self.crt, '--key', self.key, '--ip', '203.0.113.7', *more], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        m = re.fullmatch(r'edge: listening on 127\.0\.0\.1:(\d+)\n', p.stdout.readline())
        return p, int(m.group(1))

    def connect(self, port):
        ctx = ssl.create_default_context(cafile=self.crt)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        s = ctx.wrap_socket(socket.create_connection(('127.0.0.1', port), 10), server_hostname='play.localtest')
        self.addCleanup(s.close)
        s.sendall(ASK)
        head = b''
        while b'\r\n\r\n' not in head:
            head += s.recv(1)
        return s, head

    def test_relay_and_cut(self):
        p, port = self.edge(self.bridge.getsockname()[1])
        s, head = self.connect(port)
        self.assertTrue(head.startswith(b'HTTP/1.1 101 '))
        self.assertIn(b'CF-Connecting-IP: 203.0.113.7\r\n', self.heads[-1])
        self.assertNotIn(b'6.6.6.6', self.heads[-1])
        data = bytes(range(256)) * 2048
        threading.Thread(target=s.sendall, args=(data,), daemon=True).start()
        got = b''
        while len(got) < len(data):
            got += s.recv(65536)
        self.assertEqual(got, data)
        self.assertEqual(p.stdout.readline(), 'edge: /login 101\n')
        p.send_signal(signal.SIGUSR1)
        self.assertEqual(p.stdout.readline(), 'edge: cut 1\n')
        try:
            self.assertEqual(s.recv(1), b'')
        except OSError:
            pass
        self.assertTrue(self.connect(port)[1].startswith(b'HTTP/1.1 101 '), 'a new connection after the cut')

    def test_delay(self):
        _, port = self.edge(self.bridge.getsockname()[1], '--delay-ms', '60')
        s, _ = self.connect(port)
        t = time.monotonic()
        s.sendall(b'x')
        self.assertEqual(s.recv(1), b'x')
        self.assertGreaterEqual(time.monotonic() - t, 0.12)

    def test_bridge_down(self):
        with socket.create_server(('127.0.0.1', 0)) as free:
            closed = free.getsockname()[1]
        p, port = self.edge(closed)
        self.assertTrue(self.connect(port)[1].startswith(b'HTTP/1.1 502 '))
        self.assertEqual(p.stdout.readline(), 'edge: /login 502\n')


class Agree(unittest.TestCase):
    def test_the_words_the_script_reads(self):
        script, lua = text('tools', 'ci', 'tunnel_live.sh'), text('tools', 'ci', 'tunnel_login.lua')
        for word in ('waiting for the cut', 'refused ', 'entered ', 'moved ', 'login host ', 'ping '):
            self.assertIn('tunnel: ' + word.rstrip() if word.endswith(' ') else 'tunnel: ' + word, script)
            self.assertIn(word, lua)
        for state in ("T.finish('ok')", "T.finish('cut')", "'refused'", 'CHAOS_TUNNEL_CUT'):
            self.assertIn(state, lua)

    def test_the_unit_and_the_workflow(self):
        unit = re.search(r'^ExecStart=(.*)$', text('server', 'deploy', 'chaos-wsbridge.service'), re.M).group(1)
        self.assertIn('--listen 127.0.0.1:8099', unit)
        self.assertIn('--source 127.0.0.2', unit)
        flow = text('.github', 'workflows', 'tunnel-live.yml')
        self.assertIn('UL_PROXY_TRUSTED: 127.0.0.2', flow)
        self.assertIn('tools/ci/tunnel_login.lua game/modules/test_loottour/loottour.lua', flow)
        self.assertIn('UL_PROXY_TRUSTED', text('tools', 'ci', 'unity_live_check.sh'))


if __name__ == '__main__':
    unittest.main()
