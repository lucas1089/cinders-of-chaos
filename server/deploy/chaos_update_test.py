#!/usr/bin/env python3
"""Tests for server/deploy/chaos_update.sh (docs/LAUNCH.md "Updating the live server").

Runs the real script against a throwaway git repository with release tags, a small server folder and stubs: systemctl
(a fake unit state in files), and the repo's backup.sh, install_all.py, chaos_watchdog.py and chaos_health.py replaced
by small stand-ins in the throwaway repository. Checks the order (backup before the dry run, stop before the install, a
dump of the stopped server, start last), the refusals (dirty checkout, a branch instead of a tag, engine patches without
--engine, a failed backup, an unfinished update), --check-only, --at-save with the restart held off, the Lua error
check and the rollback (checkout, data archive with the map and logs carried over, the old engine).

usage: python3 -I server/deploy/chaos_update_test.py
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'chaos_update.sh')

SYSTEMCTL = r'''#!/usr/bin/env bash
# test stand-in: unit state is a file per active unit in $STUB/active
echo "systemctl $*" >> "$STUB/calls"
args=()
for a in "$@"; do case "$a" in --quiet|--value|--kill-whom=*) ;; *) args+=("$a") ;; esac; done
set -- "${args[@]}"
case "$1" in
	is-active)
		# "deactivating" (the engine still saves the players) is not active, as in systemd
		if [ "$2" = chaos-server ] && [ -e "$STUB/saving" ]; then exit 3; fi
		[ -e "$STUB/active/$2" ] ;;
	stop)
		# waits for the engine to go, and takes the place of a restart that is pending, as in systemd
		while [ "$2" = chaos-server ] && [ -e "$STUB/saving" ]; do sleep 0.1; done
		rm -f "$STUB/active/$2" ;;
	start)
		if [ "$2" = chaos-server ] && [ -e "$STUB/active/$2" ]; then echo "start did nothing: already active" >> "$STUB/calls"; fi
		touch "$STUB/active/$2"
		if [ "$2" = chaos-server ] && [ -n "${STUB_LUA_ERROR:-}" ]; then echo "Lua Script Error: [Test] boom" >> "$STUB/server.log"; fi
		if [ "$2" = chaos-server ]; then echo "map loaded" >> "$STUB/server.log"; fi ;;
	daemon-reload)
		# the "daily save": the engine stops by itself once the update's drop-in is there
		if [ -n "${STUB_SAVE_ON_RELOAD:-}" ] && ls "$STUB"/run/*/50-chaos-update.conf >/dev/null 2>&1; then
			rm -f "$STUB/active/chaos-server"
			echo "ENGINE saved and gone" >> "$STUB/calls"
		fi
		# somebody else restarts the unit meanwhile (the Restart button of the admin app): the engine saves for 3 s, then
		# systemd starts the old one again
		if [ -n "${STUB_FOREIGN_RESTART:-}" ] && [ ! -e "$STUB/once" ] && ls "$STUB"/run/*/50-chaos-update.conf >/dev/null 2>&1; then
			touch "$STUB/once" "$STUB/saving"
			( sleep 3; echo "ENGINE saved and gone" >> "$STUB/calls"; rm -f "$STUB/saving" ) >/dev/null 2>&1 &
		fi ;;
	show)
		# show -p PROP UNIT
		case "$3" in
			Result) echo "${STUB_RESULT:-success}" ;;
			*) echo "" ;;
		esac ;;
	kill) ;;
esac
'''

BACKUP = r'''#!/usr/bin/env bash
# test stand-in for server/tools/backup.sh
echo "backup $*" >> "$STUB/calls"
[ -z "${STUB_BACKUP_FAIL:-}" ] || exit 1
server=""; data=1
while [ $# -gt 0 ]; do case "$1" in --server-dir) server=$2; shift 2 ;; --no-data) data=0; shift ;; *) shift ;; esac; done
n=$(date +%s%N)
mkdir -p "$CHAOS_BACKUP_DIR/db" "$CHAOS_BACKUP_DIR/data"
echo dump | gzip > "$CHAOS_BACKUP_DIR/db/chaos-db-chaos-$n.sql.gz"
if [ "$data" = 1 ] && [ -n "$server" ]; then
	tar -C "$server" --exclude='*.otbm' --exclude='data/logs' --exclude='data/reports' -czf "$CHAOS_BACKUP_DIR/data/chaos-data-$n.tar.gz" config.lua data
fi
sleep 0.05
'''

INSTALL = r'''import os, shutil, sys
stub = os.environ['STUB']
here = os.path.dirname(os.path.abspath(__file__))
server = sys.argv[1]
dry = '--dry-run' in sys.argv
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write('install %s\n' % ('dry' if dry else 'real'))
with open(os.path.join(stub, 'tmpdir-dry' if dry else 'tmpdir-real'), 'w') as f:
    f.write(os.environ.get('TMPDIR', 'none'))
if os.environ.get('STUB_NO_ROOM') and dry:
    sys.exit('not enough disk space for the dry run: STUB')
if os.environ.get('STUB_INSTALL_FAIL') and not dry:
    sys.exit(1)
if not dry:
    shutil.copytree(os.path.join(here, '..', 'data', 'scripts'), os.path.join(server, 'data', 'scripts'), dirs_exist_ok=True)
print('[ok] files - 1 file(s) %s' % ('would change' if dry else 'changed'))
'''

WATCHDOG = 'def ask_status(host, port, timeout):\n    return True\n'
HEALTH = 'print("ok   service chaos-server")\n'


def run(cmd, cwd=None, env=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if check and r.returncode != 0:
        raise AssertionError('%s failed:\n%s' % (cmd, r.stdout))
    return r


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)
    if mode:
        os.chmod(path, mode)


def read(path):
    with open(path) as f:
        return f.read()


class World:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix='chaos_update_test_')
        r = self.root
        self.stub = os.path.join(r, 'stub')
        os.makedirs(os.path.join(self.stub, 'active'))
        os.makedirs(os.path.join(self.stub, 'run'))
        write(os.path.join(self.stub, 'bin', 'systemctl'), SYSTEMCTL, 0o755)
        write(os.path.join(self.stub, 'calls'), '')
        for unit in ('chaos-server', 'chaos-health.timer', 'chaos-watchdog.timer', 'chaos-backup.timer'):
            write(os.path.join(self.stub, 'active', unit), '')
        self.env = dict(os.environ, STUB=self.stub, PATH=os.path.join(self.stub, 'bin') + os.pathsep + os.environ['PATH'],
                        GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org', GIT_COMMITTER_NAME='t',
                        GIT_COMMITTER_EMAIL='t@example.org', GIT_CONFIG_NOSYSTEM='1', HOME=r)
        # the "upstream" repository with release v1
        self.origin = os.path.join(r, 'origin')
        o = self.origin
        run(['git', 'init', '-q', o], env=self.env)
        write(os.path.join(o, '.gitignore'), '__pycache__/\n*.pyc\n')
        write(os.path.join(o, 'server/tools/backup.sh'), BACKUP, 0o755)
        write(os.path.join(o, 'server/tools/install_all.py'), INSTALL)
        write(os.path.join(o, 'server/tools/chaos_watchdog.py'), WATCHDOG)
        write(os.path.join(o, 'server/tools/chaos_health.py'), HEALTH)
        write(os.path.join(o, 'server/data/scripts/chaos/a.lua'), '-- v1\n')
        self.commit('v1')
        # the checkout on the game server, and the server folder installed from v1
        self.repo = os.path.join(r, 'repo')
        run(['git', 'clone', '-q', o, self.repo], env=self.env)
        run(['git', '-C', self.repo, 'checkout', '-q', '--detach', 'v1'], env=self.env)
        self.server = os.path.join(r, 'server')
        write(os.path.join(self.server, 'config.lua'), 'serverName = "test"\n')
        write(os.path.join(self.server, 'data/scripts/chaos/a.lua'), '-- v1\n')
        write(os.path.join(self.server, 'data/world/map.otbm'), 'map v1\n')
        write(os.path.join(self.server, 'data/logs/old.log'), 'log\n')
        write(os.path.join(self.server, 'tfs'), 'engine v1\n', 0o755)
        self.envfile = os.path.join(r, 'chaos.env')
        write(self.envfile, 'CHAOS_DB_NAME=chaos\nCHAOS_BACKUP_DIR=%s\n' % os.path.join(r, 'backups'))
        self.state = os.path.join(r, 'state')

    def commit(self, tag):
        run(['git', '-C', self.origin, 'add', '-A'], env=self.env)
        run(['git', '-C', self.origin, 'commit', '-q', '-m', tag], env=self.env)
        run(['git', '-C', self.origin, 'tag', tag], env=self.env)

    def release(self, tag, files):
        for path, text in files.items():
            write(os.path.join(self.origin, path), text)
        self.commit(tag)

    def update(self, *args, extra_env=None, input_text=None):
        env = dict(self.env, **(extra_env or {}))
        cmd = ['bash', SCRIPT, '--repo', self.repo, '--server', self.server, '--env', self.envfile, '--state-dir',
               self.state, '--log', os.path.join(self.stub, 'server.log'), '--dropin-dir', os.path.join(self.stub, 'run'),
               '--boot-timeout', '20'] + list(args)
        write(os.path.join(self.stub, 'calls'), '')
        r = subprocess.run(cmd, env=env, input=input_text if input_text is not None else '', stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
        self.out = r.stdout
        self.calls = read(os.path.join(self.stub, 'calls')).splitlines()
        return r.returncode

    def head(self):
        return run(['git', '-C', self.repo, 'rev-parse', 'HEAD'], env=self.env).stdout.strip()

    def tag(self, tag):
        return run(['git', '-C', self.origin, 'rev-parse', tag + '^{commit}'], env=self.env).stdout.strip()

    def state_value(self, key):
        for line in read(os.path.join(self.state, 'state')).splitlines():
            if line.startswith(key + '='):
                return line[len(key) + 1:]
        return None

    def index(self, prefix):
        for i, c in enumerate(self.calls):
            if c.startswith(prefix):
                return i
        raise AssertionError('no call %r in %r\n%s' % (prefix, self.calls, self.out))

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


FAILS = []


def check(cond, what, w=None):
    if not cond:
        FAILS.append(what)
        print('FAIL: ' + what)
        if w is not None:
            print(w.out)


def test_update_and_rollback():
    w = World()
    try:
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n', 'server/data/scripts/chaos/b.lua': '-- new in v2\n',
                         'server/data/patchnotes/2026-11-01.md': '# Week\n'})
        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 0, 'update v2 exits 0 (got %d)' % rc, w)
        check(w.head() == w.tag('v2'), 'checkout at v2 after the update', w)
        check('WARNING: the unit chaos-server runs the game server as root' in w.out and 'server-user fix' in w.out,
              'the update warns when the unit runs as root (no User=)', w)
        check(read(os.path.join(w.server, 'data/scripts/chaos/a.lua')) == '-- v2\n', 'v2 installed')
        order = [w.index('backup --save-service chaos-server'), w.index('install dry'),
                 w.index('systemctl stop chaos-server'), w.index('backup --no-data'), w.index('install real'),
                 w.index('systemctl start chaos-server')]
        check(order == sorted(order), 'order: backup, dry run, stop, dump, install, start %r' % order, w)
        check(w.index('systemctl stop chaos-health.timer') > w.index('systemctl stop chaos-server'),
              'timers held only once the server is down', w)
        check(any(c == 'systemctl start chaos-backup.timer' for c in w.calls), 'timers started again', w)
        check(w.state_value('deployed') == w.tag('v2') and w.state_value('previous') == w.tag('v1'),
              'state: deployed v2, previous v1', w)
        check('a patch note for players is included' in w.out, 'patch note noticed', w)
        check(os.path.isfile(w.state_value('data_archive') or '/nonexistent'), 'pre-update data archive recorded', w)

        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 0 and 'nothing to do' in w.out and not any(c.startswith('backup') for c in w.calls),
              'second run of the same tag does nothing', w)

        write(os.path.join(w.server, 'data/logs/new.log'), 'after update\n')
        rc = w.update('--rollback', '--now', '--yes')
        check(rc == 0, 'rollback exits 0 (got %d)' % rc, w)
        check(w.head() == w.tag('v1'), 'checkout back at v1', w)
        check(read(os.path.join(w.server, 'data/scripts/chaos/a.lua')) == '-- v1\n', 'v1 data back')
        check(not os.path.exists(os.path.join(w.server, 'data/scripts/chaos/b.lua')), 'the file v2 added is gone')
        check(read(os.path.join(w.server, 'data/world/map.otbm')) == 'map v1\n', 'map carried over')
        check(os.path.isfile(os.path.join(w.server, 'data/logs/new.log')), 'logs carried over')
        check(any(n.startswith('data.before-rollback-') for n in os.listdir(w.server)), 'replaced data kept aside')
        check(w.index('backup --save-service') < w.index('systemctl stop chaos-server'), 'rollback backs up first', w)
        check('Rollback to the last backup' in w.out, 'rollback points to the database restore', w)
        check(w.state_value('deployed') == w.tag('v1') and w.state_value('previous') == '', 'state after rollback', w)

        rc = w.update('--rollback', '--now', '--yes')
        check(rc == 1 and 'nothing recorded' in w.out, 'a second rollback refuses', w)
    finally:
        w.close()


def test_refusals():
    w = World()
    try:
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n'})
        write(os.path.join(w.repo, 'stray.txt'), 'x')
        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 1 and 'untracked' in w.out and not w.calls, 'dirty checkout refused', w)
        os.remove(os.path.join(w.repo, 'stray.txt'))

        rc = w.update('--ref', 'v2', '--yes')
        check(rc == 1 and '--at-save' in w.out, 'no timing refused', w)

        branch = run(['git', '-C', w.origin, 'branch', '--show-current'], env=w.env).stdout.strip()
        rc = w.update('--ref', 'origin/' + branch, '--now', '--yes')
        check(rc == 1 and 'not a tag' in w.out, 'a branch is refused without --untagged', w)

        rc = w.update('--ref', 'v2', '--now', '--yes', extra_env={'STUB_BACKUP_FAIL': '1'})
        check(rc == 1 and 'backup failed' in w.out, 'failed backup stops', w)
        check(w.head() == w.tag('v1') and not any(c.startswith('install') for c in w.calls)
              and not any('stop chaos-server' in c for c in w.calls), 'nothing changed after a failed backup', w)

        rc = w.update('--ref', 'v2', '--now', input_text='no\n')
        check(rc == 1 and w.head() == w.tag('v1') and not any('stop chaos-server' in c for c in w.calls),
              'a "no" at the question puts the checkout back', w)

        rc = w.update('--ref', 'v2', '--check-only')
        check(rc == 0 and w.head() == w.tag('v1') and 'install dry' in w.calls
              and not any(c.startswith('backup') or 'stop' in c for c in w.calls), 'check only changes nothing', w)

        # the copy of the dry run: on the disk (/var/tmp), or where CHAOS_WORK_DIR says; the installer's refusal reaches the operator
        check(read(os.path.join(w.stub, 'tmpdir-dry')) == '/var/tmp', 'the dry run copies to /var/tmp', w)
        room = os.path.join(w.root, 'room')
        os.makedirs(room)
        rc = w.update('--ref', 'v2', '--now', '--yes', extra_env={'STUB_NO_ROOM': '1', 'CHAOS_WORK_DIR': room})
        check(read(os.path.join(w.stub, 'tmpdir-dry')) == room and room in w.out, 'CHAOS_WORK_DIR moves the copy', w)
        check(rc == 1 and 'not enough disk space for the dry run: STUB' in w.out and 'the dry run failed (the reason is above)' in w.out,
              'no room for the dry run: the reason is shown', w)
        logs = [n for n in sorted(os.listdir(w.state)) if n.startswith('update-') and n.endswith('.log')]
        check(logs and 'not enough disk space for the dry run: STUB' in read(os.path.join(w.state, logs[-1])), 'and is in the log of the run', w)
        check(w.head() == w.tag('v1') and 'install real' not in w.calls and not any('stop chaos-server' in c for c in w.calls),
              'nothing installed, the game not stopped, the checkout put back', w)

        rc = w.update('--ref', 'v2', '--now', '--yes', extra_env={'STUB_INSTALL_FAIL': '1'})
        check(rc == 1 and 'stays down' in w.out and w.state_value('status') == 'installing', 'failed install', w)
        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 1 and 'stopped during the install' in w.out, 'unfinished update refused until rollback', w)
        rc = w.update('--rollback', '--now', '--yes')
        check(rc == 0 and w.head() == w.tag('v1'), 'rollback after a failed install', w)
    finally:
        w.close()


def salt_lines(w):
    return [l for l in read(w.envfile).splitlines() if l.startswith('CHAOS_MC_SALT=')]


def test_mc_salt():
    """CHAOS_MC_SALT (/ipallow, server/README.md "Multi-client"): made once in --env by an update, never replaced, never printed"""
    w = World()
    try:
        before = read(w.envfile)
        os.chmod(w.envfile, 0o644)
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n'})
        rc = w.update('--ref', 'v2', '--check-only')
        check(rc == 0 and read(w.envfile) == before, 'check only: the env file is left alone', w)
        rc = w.update('--ref', 'v2', '--now', '--yes')
        lines = salt_lines(w)
        check(rc == 0 and len(lines) == 1 and re.fullmatch(r'CHAOS_MC_SALT=[0-9a-f]{64}', lines[0]) is not None,
              'an env file of an old example gets one CHAOS_MC_SALT of 64 hex digits: %r' % lines, w)
        salt = lines[0].split('=', 1)[1] if lines else 'none'
        check(read(w.envfile).startswith(before), 'the other lines are kept as they were', w)
        check(stat.S_IMODE(os.stat(w.envfile).st_mode) == 0o600, 'the env file is mode 600', w)
        check(salt not in w.out and 'CHAOS_MC_SALT made once' in w.out, 'the update says so, without the value', w)
        check(w.index('install real') < w.index('systemctl start chaos-server'), 'made before the start that reads it', w)
        w.release('v3', {'server/data/scripts/chaos/a.lua': '-- v3\n'})
        rc = w.update('--ref', 'v3', '--now', '--yes')
        check(rc == 0 and salt_lines(w) == lines and 'CHAOS_MC_SALT made once' not in w.out, 'the next update keeps it', w)
        write(w.envfile, before + 'CHAOS_MC_SALT=\n')
        w.release('v4', {'server/data/scripts/chaos/a.lua': '-- v4\n'})
        rc = w.update('--ref', 'v4', '--now', '--yes')
        lines = salt_lines(w)
        check(rc == 0 and len(lines) == 1 and re.fullmatch(r'CHAOS_MC_SALT=[0-9a-f]{64}', lines[0]) is not None,
              'the empty line of the new example is filled, one line: %r' % lines, w)
        own = 'CHAOS_MC_SALT=the-owners-own-value-of-forty-characters\n'
        write(w.envfile, before + own)
        w.release('v5', {'server/data/scripts/chaos/a.lua': '-- v5\n'})
        rc = w.update('--ref', 'v5', '--now', '--yes')
        check(rc == 0 and read(w.envfile) == before + own, 'a value already there is never replaced', w)
        # the new file cannot be written beside the old one (here a directory in the way; on the VPS a full disk): the
        # old file stays whole, nothing is left behind, the update goes on
        stub_bin = os.path.join(w.stub, 'bin')
        write(os.path.join(stub_bin, 'mktemp'), '#!/bin/sh\ncase $1 in */chaos.env.salt.*) ;; *) exec "$(PATH=/usr/bin:/bin command -v mktemp)" "$@" ;; esac\n'
              'd="$(dirname "$1")/chaos.env.salt.blocked"\nmkdir -p "$d"\necho "$d"\n', 0o755)
        write(w.envfile, before)
        w.release('v5b', {'server/data/scripts/chaos/a.lua': '-- v5b\n'})
        rc = w.update('--ref', 'v5b', '--now', '--yes')
        os.remove(os.path.join(stub_bin, 'mktemp'))
        os.rmdir(os.path.join(w.root, 'chaos.env.salt.blocked'))
        check(rc == 0 and read(w.envfile) == before and 'it is left as it was' in w.out,
              'a failed write of the new file: the old one is whole, the update goes on', w)
        check(not [n for n in os.listdir(w.root) if n.startswith('chaos.env.salt.')], 'no partial copy is left behind', w)
        # the rename fails: the old file is unchanged and the full copy with the salt stays, mode 600, its path told
        write(os.path.join(stub_bin, 'mv'), '#!/bin/sh\nfor a; do last=$a; done\ncase $last in */chaos.env) exit 1 ;; esac\n'
              'exec "$(PATH=/usr/bin:/bin command -v mv)" "$@"\n', 0o755)
        w.release('v5c', {'server/data/scripts/chaos/a.lua': '-- v5c\n'})
        rc = w.update('--ref', 'v5c', '--now', '--yes')
        os.remove(os.path.join(stub_bin, 'mv'))
        kept = [n for n in os.listdir(w.root) if n.startswith('chaos.env.salt.')]
        copy = read(os.path.join(w.root, kept[0])) if len(kept) == 1 else ''
        check(rc == 0 and read(w.envfile) == before and 'the full copy with the salt is' in w.out and 'mv ' in w.out,
              'a failed rename: the old file is unchanged and the update says where the full copy is', w)
        check(len(kept) == 1 and copy.startswith(before) and re.search(r'^CHAOS_MC_SALT=[0-9a-f]{64}$', copy, re.M) is not None
              and stat.S_IMODE(os.stat(os.path.join(w.root, kept[0])).st_mode) == 0o600
              and copy.split('CHAOS_MC_SALT=', 1)[1].strip() not in w.out,
              'the copy is kept whole, mode 600, its salt not printed: %r' % kept, w)
        for n in kept:
            os.remove(os.path.join(w.root, n))
        # an env file behind a link: the real file gets the salt, the link stays
        real = os.path.join(w.root, 'real.env')
        write(real, before)
        os.remove(w.envfile)
        os.symlink(real, w.envfile)
        w.release('v5d', {'server/data/scripts/chaos/a.lua': '-- v5d\n'})
        rc = w.update('--ref', 'v5d', '--now', '--yes')
        check(rc == 0 and os.path.islink(w.envfile) and re.search(r'^CHAOS_MC_SALT=[0-9a-f]{64}$', read(real), re.M) is not None
              and read(real).startswith(before), 'a linked env file: the link stays, the real file gets the salt', w)
        os.remove(w.envfile)
        os.remove(real)
        write(w.envfile, before)
        os.remove(w.envfile)
        w.release('v6', {'server/data/scripts/chaos/a.lua': '-- v6\n'})
        rc = w.update('--ref', 'v6', '--now', '--yes', extra_env={'CHAOS_BACKUP_DIR': os.path.join(w.root, 'backups')})
        check(rc == 0 and not os.path.exists(w.envfile) and 'CHAOS_MC_SALT not made' in w.out,
              'no env file: a note, no file made, the update goes on', w)
    finally:
        w.close()


def test_engine_and_at_save():
    w = World()
    try:
        w.release('v2', {'server/src-patches/0099-test.patch': 'patch\n', 'server/data/scripts/chaos/a.lua': '-- v2\n'})
        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 1 and '--engine' in w.out and w.head() == w.tag('v1'), 'engine patches need --engine', w)

        engine = os.path.join(w.root, 'tfs-v2')
        write(engine, 'engine v2\n', 0o755)
        rc = w.update('--ref', 'v2', '--at-save', '--yes', '--engine', engine,
                      extra_env={'STUB_SAVE_ON_RELOAD': '1', 'STUB_LUA_ERROR': '1'})
        check(rc == 2, 'Lua errors after the start give exit 2 (got %d)' % rc, w)
        check('Lua Script Error' in w.out, 'the error lines are shown', w)
        check(read(os.path.join(w.server, 'tfs')) == 'engine v2\n', 'new engine installed')
        check(os.stat(os.path.join(w.server, 'tfs')).st_mode & stat.S_IXUSR, 'engine executable')
        check(not os.path.exists(os.path.join(w.stub, 'run', 'chaos-server.service.d', '50-chaos-update.conf')),
              'drop-in removed after the stop', w)
        check(w.index('ENGINE saved and gone') < w.index('systemctl stop chaos-server') < w.index('backup --no-data'),
              '--at-save stops the unit only once the engine is gone by itself', w)

        rc = w.update('--rollback', '--now', '--yes')
        check(rc == 0 and read(os.path.join(w.server, 'tfs')) == 'engine v1\n', 'rollback puts the old engine back', w)

        w.release('v3', {'server/data/scripts/chaos/a.lua': '-- v3\n'})
        rc = w.update('--ref', 'v3', '--at-save', '--yes', '--engine', engine, extra_env={'STUB_SAVE_ON_RELOAD': '1', 'STUB_RESULT': 'signal'})
        check(rc == 1 and 'a crash' in w.out and w.head() == w.tag('v1') and 'install real' not in w.calls,
              'a crash while waiting installs nothing and starts the old release', w)
        check(os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')), 'server started again after the crash', w)
    finally:
        w.close()


def test_rollback_guard_builds():
    """the rollback restores the old config.lua; the client update published meanwhile stays, so its build must stay in
    clientGuardBuilds (else the server refuses every player with the current client)"""
    w = World()
    try:
        cfg = os.path.join(w.server, 'config.lua')
        manifest = os.path.join(w.root, 'site/updates/live/manifest.json')
        write(cfg, 'serverName = "test"\nclientGuardBuilds = "45, 46"\n')
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n'})
        env = {'CHAOS_SITE_DIR': os.path.join(w.root, 'site')}
        rc = w.update('--ref', 'v2', '--now', '--yes', extra_env=env)
        check(rc == 0, 'guard builds: update (got %d)' % rc, w)
        # the new client: build 47 listed on this server, 48 only in the published manifest
        write(cfg, read(cfg).replace('"45, 46"', '"45, 46, 47"'))
        write(manifest, '{"payload": "{\\"version\\": 90, \\"min_package\\": 48}"}')
        rc = w.update('--rollback', '--now', '--yes', extra_env=env)
        check(rc == 0 and 'clientGuardBuilds = "45, 46, 47, 48"' in read(cfg), 'guard builds: kept by the rollback: ' + read(cfg), w)
    finally:
        w.close()


def test_foreign_restart():
    """--at-save while somebody else restarts the unit: "deactivating" (the engine saves) is not "stopped". The dump and the
    install wait for the engine to be gone, and the restart that is pending does not start the old engine on them"""
    w = World()
    try:
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n'})
        rc = w.update('--ref', 'v2', '--at-save', '--yes', extra_env={'STUB_FOREIGN_RESTART': '1'})
        check(rc == 0, 'the update goes on after a foreign restart (got %d)' % rc, w)
        gone = w.index('ENGINE saved and gone')
        check(gone < w.index('backup --no-data') < w.index('install real') < w.index('systemctl start chaos-server'),
              'no dump of the stopped server and no install before the engine is gone', w)
        check('start did nothing: already active' not in w.calls, 'the update starts the unit, the pending restart did not', w)

        # the same moment at the start of an update "now": the unit is not active, but the engine still saves
        w.release('v3', {'server/data/scripts/chaos/a.lua': '-- v3\n'})
        write(os.path.join(w.stub, 'saving'), '')
        later = subprocess.Popen(['bash', '-c', 'sleep 6; echo "ENGINE saved and gone" >> "$1/calls"; rm -f "$1/saving"', 'x', w.stub])
        rc = w.update('--ref', 'v3', '--now', '--yes')
        later.wait()
        check(rc == 0 and w.index('ENGINE saved and gone') < w.index('backup --no-data') < w.index('install real')
              and 'start did nothing: already active' not in w.calls, '--now waits for an engine that is still saving (got %d)' % rc, w)
    finally:
        w.close()


def test_long_updates():
    """an update of many commits and of many files (a real one holds hundreds): `git log | head` and `echo | grep -q` under
    pipefail ended the script with status 141 and no message, or read "no" for a kind of change that is there"""
    w = World()
    try:
        for i in range(120):
            run(['git', '-C', w.origin, 'commit', '-q', '--allow-empty', '-m', 'Commit number %03d with a subject of the usual length' % i],
                env=w.env)
        w.release('v2', {'server/data/scripts/chaos/a.lua': '-- v2\n'})
        for i in range(3):
            rc = w.update('--ref', 'v2', '--check-only')
            check(rc == 0 and 'install dry' in w.calls, 'check only over 121 commits, run %d (got %d)' % (i + 1, rc), w)
        lines = [l for l in w.out.splitlines() if 'Commit number' in l]
        check(len(lines) == 29 and 'Commit number 119' in lines[0], 'the newest 30 commits are listed (%d)' % len(lines), w)
        rc = w.update('--ref', 'v2', '--now', '--yes')
        check(rc == 0 and 'install real' in w.calls and w.state_value('deployed') == w.tag('v2'),
              'an update of 121 commits is installed (got %d)' % rc, w)

        # 2,000 changed files, about 300 KB of names: every kind of change is still seen
        name = 'website/overlay/plugins/chaos/a-folder-with-a-long-name-%s/file-%04d.txt'
        files = {name % ('x' * 90, i): '%d\n' % i for i in range(2000)}
        files.update({'server/src-patches/0099-test.patch': 'patch\n', 'server/sql/chaos_test.sql': '-- sql\n',
                      'client/overlay/modules/a/a.lua': '-- a\n'})
        w.release('v3', files)
        bad = 0
        for _ in range(6):
            rc = w.update('--ref', 'v3', '--check-only')
            bad += not (rc == 1 and 'pass it with --engine' in w.out)
        check(bad == 0, 'an engine patch in a long list of files asks for --engine every time (missed %d of 6)' % bad, w)
        engine = os.path.join(w.root, 'tfs-v3')
        write(engine, 'engine v3\n', 0o755)
        rc = w.update('--ref', 'v3', '--check-only', '--engine', engine)
        check(rc == 0 and '2003 file(s) changed' in w.out and all(t in w.out for t in (
            '- ENGINE: server/src-patches/ changed', '- database: server/sql/ changed', '- client files: publish',
            '- website: deploy it')), 'every kind of change of the long list is named (got %d)' % rc, w)

        # hundreds of stray files: the refusal still says so
        for i in range(2000):
            write(os.path.join(w.repo, 'a-stray-folder-with-a-long-name', 'x' * 90 + '-%04d.txt' % i), 'x')
        rc = w.update('--ref', 'v3', '--check-only')
        check(rc == 1 and 'uncommitted or untracked files (above)' in w.out, 'a long list of stray files is refused with the reason (got %d)' % rc, w)
    finally:
        w.close()


def main():
    for t in (test_update_and_rollback, test_refusals, test_mc_salt, test_engine_and_at_save, test_rollback_guard_builds,
              test_foreign_restart, test_long_updates):
        t()
    if FAILS:
        print('%d check(s) failed' % len(FAILS))
        return 1
    print('chaos_update.sh: all checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
