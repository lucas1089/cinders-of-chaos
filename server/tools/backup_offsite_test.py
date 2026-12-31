#!/usr/bin/env python3
"""backup_offsite.sh with fakes (python3 -I server/tools/backup_offsite_test.py): the retention on the target never
deletes the newest database dump or the newest data archive there (audit 2026-12-19: a data archive is only written when
the data changed, so after CHAOS_BACKUP_REMOTE_KEEP quiet days the only one was deleted), for a local folder, an ssh
target (a fake ssh running the command here) and an rclone remote (a fake rclone over a folder, its filter rules first
match wins). Old copies of both kinds still go. Needs bash, find and flock; no network."""
import os
import shutil
import subprocess
import tempfile
import textwrap
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'backup_offsite.sh')
DAY = 86400

FAKE_RSYNC = """#!/bin/sh
# the last two arguments: file, target folder ([user@]host: dropped, the folder is here)
for a; do src=$dst; dst=$a; done
cp -p "$src" "${dst#*:}"
"""
FAKE_SSH = """#!/bin/sh
# drop the options, then the host; run the rest here
while [ $# -gt 0 ]; do
	case "$1" in -o|-i) shift 2 ;; -*) shift ;; *) break ;; esac
done
shift
exec sh -c "$*"
"""
FAKE_RCLONE = r'''#!/usr/bin/env python3
import fnmatch, os, shutil, sys, time
args = sys.argv[1:]
root = os.environ['FAKE_RCLONE_ROOT']
def path(remote):
    return os.path.join(root, remote.split(':', 1)[1])
rules, min_age, max_depth, pos = [], 0, None, []
i = 0
while i < len(args):
    a = args[i]
    if a in ('--config', '--retries'):
        i += 2; continue
    if a == '--max-depth':
        max_depth = int(args[i + 1]); i += 2; continue
    if a == '--filter':
        rules.append(args[i + 1]); i += 2; continue
    if a == '--include':
        rules += ['+ ' + args[i + 1], '- *']; i += 2; continue
    if a == '--min-age':
        min_age = int(args[i + 1].rstrip('d')) * 86400; i += 2; continue
    if a == '--files-only':
        i += 1; continue
    pos.append(a); i += 1
def wanted(rel):
    for r in rules:
        pat = r[2:]
        if pat.startswith('/'):
            if fnmatch.fnmatchcase('/' + rel, pat):
                return r[0] == '+'
        else:
            if fnmatch.fnmatchcase(os.path.basename(rel), pat) or fnmatch.fnmatchcase(rel, pat):
                return r[0] == '+'
    return True
cmd = pos[0]
if cmd == 'copyto':
    shutil.copy2(pos[1], path(pos[2]))
elif cmd == 'lsf':
    d = path(pos[1])
    for n in sorted(os.listdir(d)):
        if os.path.isfile(os.path.join(d, n)) and wanted(n):
            print(n)
elif cmd == 'delete':
    d = path(pos[1])
    for root_dir, dirs, files in os.walk(d):
        rel_dir = os.path.relpath(root_dir, d)
        depth = 1 if rel_dir == '.' else rel_dir.count(os.sep) + 2
        if max_depth is not None and depth >= max_depth:
            dirs[:] = []
        for n in files:
            rel = n if rel_dir == '.' else rel_dir + '/' + n
            p = os.path.join(root_dir, n)
            if wanted(rel) and time.time() - os.path.getmtime(p) > min_age:
                os.remove(p)
'''


class OffsiteRetention(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='offsite-test-')
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        for name, body in (('rsync', FAKE_RSYNC), ('ssh', FAKE_SSH), ('rclone', FAKE_RCLONE)):
            p = os.path.join(self.bin, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        self.dir = os.path.join(self.tmp, 'backups')
        os.makedirs(os.path.join(self.dir, 'db'))
        os.makedirs(os.path.join(self.dir, 'data'))
        self.target = os.path.join(self.tmp, 'target')
        os.makedirs(self.target)
        self.rconf = os.path.join(self.tmp, 'rclone.conf')
        open(self.rconf, 'w').close()

    def file(self, folder, name, days_old):
        p = os.path.join(folder, name)
        with open(p, 'w') as f:
            f.write(name)
        t = time.time() - days_old * DAY
        os.utime(p, (t, t))
        return p

    def fill(self):
        """local: a dump of today and the one data archive of 40 days ago; target: older copies of both kinds"""
        self.file(os.path.join(self.dir, 'db'), 'chaos-db-chaos-20261219-030000.sql.gz', 0)
        self.file(os.path.join(self.dir, 'data'), 'chaos-data-20261109-030000.tar.gz', 40)
        for name, age in (('chaos-db-chaos-20261101-030000.sql.gz', 48), ('chaos-db-chaos-20261210-030000.sql.gz', 9),
                          ('chaos-data-20261001-030000.tar.gz', 79), ('chaos-data-20261109-030000.tar.gz', 40)):
            self.file(self.target, name, age)
        # the data archive went on an earlier run
        with open(os.path.join(self.dir, '.offsite_sent'), 'w') as f:
            f.write('chaos-data-20261109-030000.tar.gz\n')

    def run_offsite(self, **env):
        e = dict(os.environ, PATH=self.bin + os.pathsep + os.environ['PATH'], CHAOS_BACKUP_DIR=self.dir,
                 CHAOS_BACKUP_REMOTE_KEEP='30', CHAOS_BACKUP_REMOTE='', CHAOS_BACKUP_RSYNC='',
                 FAKE_RCLONE_ROOT=self.tmp, CHAOS_RCLONE_CONFIG=self.rconf)
        e.update(env)
        r = subprocess.run(['bash', SCRIPT], env=e, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def check_target(self):
        self.assertEqual(sorted(os.listdir(self.target)), [
            'chaos-data-20261109-030000.tar.gz',             # the only recent data archive: older than 30 days, kept
            'chaos-db-chaos-20261210-030000.sql.gz',          # 9 days
            'chaos-db-chaos-20261219-030000.sql.gz'])         # sent now

    def test_local_folder_keeps_the_newest_of_each_kind(self):
        self.fill()
        self.run_offsite(CHAOS_BACKUP_RSYNC=self.target)
        self.check_target()

    def test_ssh_target_keeps_the_newest_of_each_kind(self):
        self.fill()
        self.run_offsite(CHAOS_BACKUP_RSYNC='backup@host.invalid:' + self.target)
        self.check_target()

    def test_rclone_remote_keeps_the_newest_of_each_kind(self):
        self.fill()
        self.run_offsite(CHAOS_BACKUP_REMOTE='fake:target')
        self.check_target()

    def test_only_old_dumps_the_newest_stays(self):
        """the server stopped writing dumps: every copy there is old, the newest one stays"""
        self.file(os.path.join(self.dir, 'db'), 'chaos-db-chaos-20261001-030000.sql.gz', 79)
        with open(os.path.join(self.dir, '.offsite_sent'), 'w') as f:
            f.write('chaos-db-chaos-20261001-030000.sql.gz\n')
        self.file(self.target, 'chaos-db-chaos-20260901-030000.sql.gz', 109)
        self.file(self.target, 'chaos-db-chaos-20261001-030000.sql.gz', 79)
        self.file(self.target, 'other-file', 200)
        self.run_offsite(CHAOS_BACKUP_RSYNC=self.target)
        self.assertEqual(sorted(os.listdir(self.target)), ['chaos-db-chaos-20261001-030000.sql.gz', 'other-file'])

    def test_target_folder_with_glob_characters(self):
        """a [ or * in the target path does not let the newest go (it is compared as a string)"""
        odd = os.path.join(self.tmp, 'off[site]*')
        os.rename(self.target, odd)
        self.target = odd
        self.fill()
        self.run_offsite(CHAOS_BACKUP_RSYNC=self.target)
        self.check_target()

    def test_keep_zero_deletes_nothing(self):
        self.fill()
        before = sorted(os.listdir(self.target))
        self.run_offsite(CHAOS_BACKUP_RSYNC=self.target, CHAOS_BACKUP_REMOTE_KEEP='0')
        self.assertEqual(sorted(os.listdir(self.target)), sorted(before + ['chaos-db-chaos-20261219-030000.sql.gz']))

    def test_rclone_preserves_subdirectory_archives(self):
        self.fill()
        sub = os.path.join(self.target, 'archive')
        os.makedirs(sub)
        self.file(sub, 'chaos-db-old.sql.gz', 90)
        self.run_offsite(CHAOS_BACKUP_REMOTE='fake:target')
        self.assertEqual(sorted(os.listdir(self.target)), [
            'archive',
            'chaos-data-20261109-030000.tar.gz',
            'chaos-db-chaos-20261210-030000.sql.gz',
            'chaos-db-chaos-20261219-030000.sql.gz'])
        self.assertTrue(os.path.isfile(os.path.join(sub, 'chaos-db-old.sql.gz')),
                        'old archive in subdirectory must be preserved')

    def _install_fake_age(self, fail=False):
        marker = os.path.join(self.tmp, 'age_called')
        body = (
            '#!/bin/sh\n'
            f'echo called >> "{marker}"\n'
            'out=""\n'
            'while [ $# -gt 0 ]; do\n'
            '  case "$1" in -o) out=$2; shift 2 ;; -r|-R) shift 2 ;; *) src=$1; shift ;; esac\n'
            'done\n'
            'printf "partial-encrypted-bytes" > "$out"\n'
            + ('exit 1\n' if fail else 'cat "$src" >> "$out"\nexit 0\n')
        )
        p = os.path.join(self.bin, 'age')
        with open(p, 'w') as f:
            f.write(body)
        os.chmod(p, 0o755)
        return marker

    def test_encrypted_copy_blocks_when_free_space_below_reserve(self):
        """O1335: encrypted off-site copy checks disk reserve before writing on the backup volume."""
        self.fill()
        marker = self._install_fake_age(fail=False)
        gib = 1024 * 1024 * 1024
        e = dict(os.environ, PATH=self.bin + os.pathsep + os.environ['PATH'], CHAOS_BACKUP_DIR=self.dir,
                 CHAOS_BACKUP_REMOTE_KEEP='30', CHAOS_BACKUP_REMOTE='', CHAOS_BACKUP_RSYNC=self.target,
                 CHAOS_BACKUP_AGE_RECIPIENT='age1testrecipient',
                 CHAOS_BACKUP_SIM_DISK=f'{20 * gib}:{4 * gib}')
        r = subprocess.run(['bash', SCRIPT], env=e, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('insufficient free space', r.stderr)
        self.assertFalse(os.path.exists(marker), 'age must not run when disk reserve fails')
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith('.offsite-tmp.')], [])
        self.assertNotIn('chaos-db-chaos-20261219-030000.sql.gz.age', os.listdir(self.target))

    def test_encrypted_copy_cleans_temp_on_encrypt_failure(self):
        """O1335: encrypted off-site copy writes to a .partial temp file and removes it on failure."""
        self.fill()
        marker = self._install_fake_age(fail=True)
        gib = 1024 * 1024 * 1024
        e = dict(os.environ, PATH=self.bin + os.pathsep + os.environ['PATH'], CHAOS_BACKUP_DIR=self.dir,
                 CHAOS_BACKUP_REMOTE_KEEP='30', CHAOS_BACKUP_REMOTE='', CHAOS_BACKUP_RSYNC=self.target,
                 CHAOS_BACKUP_AGE_RECIPIENT='age1testrecipient',
                 CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{50 * gib}')
        r = subprocess.run(['bash', SCRIPT], env=e, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(marker))
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith('.offsite-tmp.')], [])
        self.assertNotIn('chaos-db-chaos-20261219-030000.sql.gz.age', os.listdir(self.target))

    def test_encrypted_copy_succeeds_with_enough_space_and_cleans_temp(self):
        """O1335: encrypted off-site copy succeeds when space >= reserve and removes temp dir afterwards."""
        self.fill()
        self._install_fake_age(fail=False)
        gib = 1024 * 1024 * 1024
        self.run_offsite(CHAOS_BACKUP_RSYNC=self.target,
                         CHAOS_BACKUP_AGE_RECIPIENT='age1testrecipient',
                         CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{50 * gib}')
        self.assertIn('chaos-db-chaos-20261219-030000.sql.gz.age', os.listdir(self.target))
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith('.offsite-tmp.')], [])


if __name__ == '__main__':
    unittest.main()
