#!/usr/bin/env python3
"""Kit crash alert test (B14, python3 -I server/tools/kit_crash_alert_test.py): verifies that the Linux kit's
start-server.sh invokes chaos_crashlog.sh on an unclean exit, keeps CHAOS_ALERT_WEBHOOK out of the engine's
environment, does not alert on a clean stop, and restarts within the 7 s B14 budget even with a dead webhook."""
import http.server
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
START_SCRIPT = os.path.join(REPO, 'tools', 'linux', 'server', 'start-server.sh')
CRASHLOG = os.path.join(HERE, 'chaos_crashlog.sh')

FAKE_ADMIN = "#!/bin/sh\nexit 0\n"


class KitCrashAlertTest(unittest.TestCase):
    def make_kit(self, tfs_body, webhook=''):
        tmp = tempfile.mkdtemp(prefix='kit-crash-test-')
        self.addCleanup(shutil.rmtree, tmp)
        os.makedirs(os.path.join(tmp, 'mariadb', 'bin'))
        os.makedirs(os.path.join(tmp, 'database', 'mysql'))
        os.makedirs(os.path.join(tmp, 'server', 'tools'))
        os.makedirs(os.path.join(tmp, 'logs'))
        os.makedirs(os.path.join(tmp, 'run'))
        for name in ('mariadbd', 'mariadb-admin'):
            p = os.path.join(tmp, 'mariadb', 'bin', name)
            with open(p, 'w') as f:
                f.write(FAKE_ADMIN)
            os.chmod(p, 0o755)
        shutil.copy2(START_SCRIPT, os.path.join(tmp, 'start-server.sh'))
        os.chmod(os.path.join(tmp, 'start-server.sh'), 0o755)
        shutil.copy2(CRASHLOG, os.path.join(tmp, 'server', 'tools', 'chaos_crashlog.sh'))
        os.chmod(os.path.join(tmp, 'server', 'tools', 'chaos_crashlog.sh'), 0o755)
        tfs = os.path.join(tmp, 'server', 'tfs')
        with open(tfs, 'w') as f:
            f.write(tfs_body)
        os.chmod(tfs, 0o755)
        with open(os.path.join(tmp, 'database', 'chaos-setup-done.txt'), 'w') as f:
            f.write('done\n')
        with open(os.path.join(tmp, 'chaos.env'), 'w') as f:
            f.write(
                'CHAOS_DB_NAME=chaos\n'
                'CHAOS_MC_SALT=' + ('a' * 64) + '\n'
                'CHAOS_CLIENTSERVICES=0\n'
                f'CHAOS_ALERT_WEBHOOK={webhook}\n'
            )
        with open(os.path.join(tmp, 'logs', 'server.log'), 'w') as f:
            f.write('sample log line\n')
        return tmp

    def test_crash_writes_record_sends_webhook_and_hides_env(self):
        received = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                received.append(self.rfile.read(length).decode('utf-8'))
                self.send_response(204)
                self.end_headers()

            def log_message(self, fmt, *args):
                pass

        srv = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.server_close)

        tfs = """#!/bin/sh
echo "HOOK=${CHAOS_ALERT_WEBHOOK:-}" >> ../run/tfs-env.txt
if [ ! -f ../run/once ]; then
  touch ../run/once
  exit 137
fi
touch ../run/stop
exit 0
"""
        kit = self.make_kit(tfs, webhook=f'http://127.0.0.1:{port}/hook')
        t0 = time.monotonic()
        r = subprocess.run(['bash', os.path.join(kit, 'start-server.sh')], capture_output=True, text=True, timeout=30)
        took = time.monotonic() - t0
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertLessEqual(took, 7.0, f'crash restart took {took:.1f}s (> 7s B14 budget)')
        crashes = [n for n in os.listdir(os.path.join(kit, 'crashes')) if n.startswith('crash-')]
        self.assertEqual(len(crashes), 1, f'expected one crash-*.log, got {crashes}')
        rec = open(os.path.join(kit, 'crashes', crashes[0])).read()
        self.assertIn('result=signal code=killed status=9', rec)
        self.assertEqual(len(received), 1, 'expected one webhook POST')
        payload = json.loads(received[0])
        self.assertIn('signal killed 9', payload['content'])
        tfs_env = open(os.path.join(kit, 'run', 'tfs-env.txt')).read()
        self.assertNotIn(f'127.0.0.1:{port}', tfs_env)

    def test_clean_exit_does_not_alert(self):
        tfs = """#!/bin/sh
if [ ! -f ../run/once ]; then
  touch ../run/once
  exit 0
fi
touch ../run/stop
exit 0
"""
        kit = self.make_kit(tfs)
        r = subprocess.run(['bash', os.path.join(kit, 'start-server.sh')], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(kit, 'crashes')))

    def test_dead_webhook_stays_within_b14_budget(self):
        hole = socket.socket()
        hole.bind(('127.0.0.1', 0))
        hole.listen(1)
        self.addCleanup(hole.close)
        port = hole.getsockname()[1]
        tfs = """#!/bin/sh
if [ ! -f ../run/once ]; then
  touch ../run/once
  exit 1
fi
touch ../run/stop
exit 0
"""
        kit = self.make_kit(tfs, webhook=f'http://127.0.0.1:{port}/')
        t0 = time.monotonic()
        r = subprocess.run(['bash', os.path.join(kit, 'start-server.sh')], capture_output=True, text=True, timeout=30)
        took = time.monotonic() - t0
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertLessEqual(took, 7.0, f'dead-webhook restart took {took:.1f}s (> 7s B14 budget)')


if __name__ == '__main__':
    unittest.main()
