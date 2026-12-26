#!/usr/bin/env python3
"""restore.sh --kit DIR with fakes (python3 -I server/tools/restore_kit_test.py): verifies that the Linux kit
(/opt/chaos-trial) can run --replace and --into via restore.sh --kit DIR even though stopping chaos-server stops
the kit's portable MariaDB. Needs bash, gzip and flock; no real database."""
import gzip
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'restore.sh')

GOOD_DUMP = """-- MariaDB dump
CREATE TABLE `accounts` (`id` int);
CREATE TABLE `players` (`id` int);
CREATE TABLE `player_items` (`player_id` int);
CREATE TABLE `houses` (`id` int);
CREATE TABLE `guilds` (`id` int);
INSERT INTO `accounts` VALUES (1);
-- Dump completed on 2027-01-01 00:00:00
"""

FAKE_MARIADBD = r'''#!/usr/bin/env python3
import os, signal, sys, time
sock = ""
pidf = ""
logf = os.environ['FAKE_KIT_LOG']
with open(logf, 'a') as f:
    f.write("mariadbd " + " ".join(sys.argv[1:]) + "\n")
for a in sys.argv[1:]:
    if a.startswith('--socket='):
        sock = a.split('=', 1)[1]
    elif a.startswith('--pid-file='):
        pidf = a.split('=', 1)[1]
if sock:
    with open(sock, 'w') as f:
        f.write(str(os.getpid()))
if pidf:
    with open(pidf, 'w') as f:
        f.write(str(os.getpid()))
if os.environ.get('FAKE_CHECK_FD9') == '1':
    try:
        os.fstat(9)
        with open(logf, 'a') as f:
            f.write("fd9_leaked\n")
    except OSError:
        with open(logf, 'a') as f:
            f.write("fd9_closed\n")
stop = False
def handler(sig, frame):
    global stop
    if os.environ.get('FAKE_IGNORE_SHUTDOWN') != '1':
        stop = True
signal.signal(signal.SIGTERM, handler)
while not stop and (not sock or os.path.exists(sock) or os.environ.get('FAKE_IGNORE_SHUTDOWN') == '1'):
    time.sleep(0.05)
with open(logf, 'a') as f:
    f.write("mariadbd_exit\n")
'''

FAKE_MARIADB_ADMIN = r'''#!/usr/bin/env python3
import os, signal, sys
sock = ""
cmd = ""
logf = os.environ['FAKE_KIT_LOG']
for a in sys.argv[1:]:
    if a.startswith('--socket='):
        sock = a.split('=', 1)[1]
    elif a in ('ping', 'shutdown'):
        cmd = a
if cmd == 'ping':
    sys.exit(0 if (sock and os.path.exists(sock)) else 1)
if cmd == 'shutdown':
    with open(logf, 'a') as f:
        f.write("admin_shutdown\n")
    if os.environ.get('FAKE_IGNORE_SHUTDOWN') == '1':
        sys.exit(0)
    if sock and os.path.exists(sock):
        try:
            pid = int(open(sock).read().strip())
            os.remove(sock)
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
    sys.exit(0)
sys.exit(1)
'''

FAKE_MARIADB = r'''#!/usr/bin/env python3
import os, re, sys
logf = os.environ['FAKE_KIT_LOG']
args = sys.argv[1:]
query = ""
for i, a in enumerate(args):
    if a == '-e' and i + 1 < len(args):
        query = args[i + 1]
with open(logf, 'a') as f:
    f.write("mariadb " + (query if query else "STDIN:" + args[-1]) + "\n")
if not query:
    data = sys.stdin.read()
    if os.environ.get('FAKE_FAIL_LOAD') == '1' or 'BROKEN_SQL' in data:
        sys.exit(1)
    sys.exit(0)
if 'FROM mysql.user' in query:
    print("1")
elif 'SCHEMATA WHERE SCHEMA_NAME' in query:
    if "SCHEMA_NAME='chaos_drill'" in query:
        print("0")
    else:
        print("1")
elif 'DEFAULT_CHARACTER_SET_NAME' in query:
    print("CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
elif 'FROM information_schema.TABLES WHERE TABLE_SCHEMA' in query and 'TABLE_TYPE' in query:
    print("5")
elif 'FROM information_schema.TRIGGERS' in query:
    print("0")
elif 'FROM information_schema.TABLES WHERE TABLE_SCHEMA' in query and 'TABLE_NAME' in query:
    print("1")
elif 'SELECT COUNT(*) FROM' in query and '.accounts' in query:
    print("1")
elif 'SELECT COUNT(*) FROM' in query:
    print("1")
elif 'MAX(lastlogin)' in query:
    print("-")
else:
    pass
'''


class RestoreKitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='restore-kit-test-')
        self.addCleanup(shutil.rmtree, self.tmp)
        self.kit = os.path.join(self.tmp, 'kit')
        os.makedirs(os.path.join(self.kit, 'mariadb', 'bin'))
        os.makedirs(os.path.join(self.kit, 'database', 'mysql'))
        os.makedirs(os.path.join(self.kit, 'run'))
        self.backups = os.path.join(self.tmp, 'backups')
        os.makedirs(self.backups)
        self.log = os.path.join(self.tmp, 'kit.log')
        for name, body in (
            ('mariadbd', FAKE_MARIADBD),
            ('mariadb-admin', FAKE_MARIADB_ADMIN),
            ('mariadb', FAKE_MARIADB),
        ):
            p = os.path.join(self.kit, 'mariadb', 'bin', name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(self.kit, 'chaos.env'), 'w') as f:
            f.write(
                f"CHAOS_DB_NAME=chaos\nCHAOS_DB_USER=chaos\nCHAOS_BACKUP_DIR={self.backups}\n"
            )
        self.dump = os.path.join(self.tmp, 'good.sql.gz')
        with gzip.open(self.dump, 'wt') as f:
            f.write(GOOD_DUMP)

    def run_restore(self, *args, extra_env=None):
        env = os.environ.copy()
        env['FAKE_KIT_LOG'] = self.log
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ['bash', SCRIPT, '--kit', self.kit, *args],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def read_log(self):
        if not os.path.exists(self.log):
            return ''
        with open(self.log) as f:
            return f.read()

    def test_replace_starts_temp_db_and_shuts_down(self):
        r = self.run_restore('--replace', self.dump, extra_env={'FAKE_CHECK_FD9': '1'})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.read_log()
        self.assertIn('--skip-networking', log)
        self.assertIn('fd9_closed', log)
        self.assertNotIn('fd9_leaked', log)
        self.assertIn('DROP DATABASE IF EXISTS `chaos`; CREATE DATABASE `chaos`', log)
        self.assertIn('admin_shutdown', log)
        self.assertIn('mariadbd_exit', log)

    def test_replace_fails_nonzero_when_temp_db_refuses_to_stop(self):
        r = self.run_restore(
            '--replace',
            self.dump,
            extra_env={'FAKE_IGNORE_SHUTDOWN': '1', 'CHAOS_RESTORE_SHUTDOWN_WAIT': '1'},
        )
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('did not stop', r.stderr)
        self.assertNotIn('Start the game', r.stdout)
        # kill the lingering fake mariadbd and remove kept temp dir
        import re, signal
        m = re.search(r'pid (\d+)', r.stderr)
        if m:
            try:
                os.kill(int(m.group(1)), signal.SIGKILL)
            except ProcessLookupError:
                pass
        m2 = re.search(r'keeping (\S+)\.', r.stderr)
        if m2 and os.path.isdir(m2.group(1)):
            shutil.rmtree(m2.group(1), ignore_errors=True)

    def test_replace_refuses_when_kit_pid_running(self):
        with open(os.path.join(self.kit, 'run', 'server.pid'), 'w') as f:
            f.write(str(os.getpid()))
        r = self.run_restore('--replace', self.dump)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('is running', r.stderr)
        self.assertEqual(self.read_log(), '')

    def test_replace_shuts_down_temp_db_on_load_failure(self):
        r = self.run_restore('--replace', self.dump, extra_env={'FAKE_FAIL_LOAD': '1'})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('the dump does not load', r.stderr)
        log = self.read_log()
        self.assertIn('admin_shutdown', log)
        self.assertIn('mariadbd_exit', log)
        self.assertNotIn('DROP DATABASE IF EXISTS `chaos`', log)

    def test_into_reuses_live_kit_socket(self):
        live_sock = os.path.join(self.kit, 'run', 'mariadb.sock')
        with open(live_sock, 'w') as f:
            f.write('0')
        with open(os.path.join(self.kit, 'run', 'socket.txt'), 'w') as f:
            f.write(live_sock + '\n')
        r = self.run_restore('--into', 'chaos_drill', self.dump)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.read_log()
        self.assertNotIn('mariadbd ', log)
        self.assertNotIn('admin_shutdown', log)
        self.assertIn('CREATE DATABASE `chaos_drill`', log)


if __name__ == '__main__':
    unittest.main()
