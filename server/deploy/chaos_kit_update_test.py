#!/usr/bin/env python3
"""Tests for server/deploy/chaos_kit_update.sh and server/deploy/chaos_config_rates.py (docs/ADMIN_APP.md
"Atualizar servidor").

A throwaway "upstream" git repository (branch main) and its clone as the server's checkout; a kit folder with a server
folder (config.lua with a x10 XP table and rateExp = 10, data/, the engine tfs); stand-ins for curl (the GitHub API
and release downloads served from local files, https only), systemctl (unit state in files; an engine containing
BROKEN never comes online), the database client, ldd, and in the throwaway repository for backup.sh, install_all.py
(its lategame step is the real late_game.py: it puts back the release's x1 stages), publish_client_update.sh and
install_site.sh. Checks: check's key=value lines; the players' changelog written from the checkout;
apply's order (backup, stop, engine, install_all --no-sql, start,
--only sql, restart, Server Online); the XP rates kept; the old engine kept as tfs.antes-N; the client update
published; the download files replaced with NAME.prev, NAME.sha256 and downloads.json; the site installed when
website/ changed; the lock; the refusals (missing library, size, an unsafe tar entry, a dirty checkout); the automatic
rollback when the new engine does not come up; the manual rollback (engine, commit, downloads). The map master (a
windows-assets branch with world/ packed by the real tools/map_master.py from a tiny synthetic map): check's map lines,
the map replaced while the server is stopped and before install_all, the old map kept with a timestamp, the same
version skipped without a restart, a damaged part refused before anything stops, --no-map, the map put back by the
automatic and the manual rollback. O767: apply --at-save installs on the copy, waits for the daily save to stop the server
(the stop request file KIT/run/stop, no second restart), then swaps and starts; no save in time stops nothing; --reinstall
runs the install with nothing new.

usage: python3 -I server/deploy/chaos_kit_update_test.py
"""
import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
SCRIPT = os.path.join(HERE, 'chaos_kit_update.sh')
GHLIB = os.path.join(HERE, 'chaos_github.sh')
CTL = os.path.join(HERE, 'chaos-ctl.sh')
RATES = os.path.join(HERE, 'chaos_config_rates.py')
GUARD = os.path.join(HERE, 'chaos_guard_builds.py')
STAGE_SYNC = os.path.join(HERE, 'chaos_stage_sync.py')
LATE_GAME = os.path.join(REPO_ROOT, 'server', 'tools', 'late_game.py')
MAP_MASTER = os.path.join(REPO_ROOT, 'server', 'tools', 'map_master.py')
CHANGELOG = os.path.join(REPO_ROOT, 'server', 'tools', 'gen_changelog.py')
NAMES = os.path.join(REPO_ROOT, 'tools', 'ci', 'check_names.py')
sys.path.insert(0, os.path.join(REPO_ROOT, 'server', 'tools'))
import late_game  # noqa: E402
import map_master_test  # noqa: E402  (fake_map: a tiny synthetic OTBM)


def cfg_host(cfg):
    """The host of the url line of a curl config (exact match, not a substring)."""
    m = re.search(r'^url = "([^"]+)"', cfg, re.M)
    return urllib.parse.urlsplit(m.group(1)).hostname if m else None


CURL = r'''#!/usr/bin/env python3
# test stand-in (O530, a private repository): https only, the config on stdin (-K -). The releases API answers
# $STUB/releases.json (or the code of $STUB/api.code), an asset address answers 302 with a signed address, the signed
# address hands out $STUB/assets/NAME. Arguments and config lines are logged.
import json, os, re, shutil, sys

stub = os.environ['STUB']
args = sys.argv[1:]
cfg = sys.stdin.read() if '-K' in args else ''
open(os.path.join(stub, 'calls'), 'a').write('curl ' + ' '.join(args) + '\n')
open(os.path.join(stub, 'cfg.log'), 'a').write(cfg + '--\n')
if '--proto' not in args or args[args.index('--proto') + 1] != '=https':
    sys.stderr.write('curl stub: no --proto =https\n')
    sys.exit(2)
out = args[args.index('-o') + 1] if '-o' in args else None
m = re.search(r'url = "([^"]+)"', cfg)
if not m:
    sys.stderr.write('curl stub: no url in the config\n')
    sys.exit(2)
url = m.group(1)
def read(name, default=''):
    p = os.path.join(stub, name)
    return open(p).read() if os.path.exists(p) else default
if re.fullmatch(r'https://api\.github\.com/repos/owner/game/releases\?per_page=\d+', url):
    code = read('api.code', '200').strip()
    if out:
        shutil.copy(os.path.join(stub, 'releases.json'), out) if code == '200' else open(out, 'w').write('{}')
    sys.stdout.write(code)
    sys.exit(0)
m = re.fullmatch(r'https://api\.github\.com/repos/owner/game/releases/assets/(\d+)', url)
if m:
    sys.stdout.write(read('asset.code', '302').strip() + ' https://objects.example.org/signed/' + m.group(1) + '?sig=SIGNED')
    sys.exit(0)
m = re.fullmatch(r'https://objects\.example\.org/signed/(\d+)\?sig=SIGNED', url)
if m:
    names = json.loads(read('assets.map', '{}'))
    src = os.path.join(stub, 'assets', names.get(m.group(1), 'none'))
    if not os.path.exists(src):
        sys.exit(22)
    shutil.copy(src, out)
    sys.exit(0)
sys.stderr.write('curl stub: unexpected ' + url + '\n')
sys.exit(22)
'''

SYSTEMCTL = r'''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
args=()
for a in "$@"; do case "$a" in --quiet|--value) ;; *) args+=("$a") ;; esac; done
set -- "${args[@]}"
online() {
	if grep -q BROKEN "$KIT/server/tfs"; then
		rm -f "$STUB/active/$1"; echo "engine crashed" >> "$KIT/logs/server.log"
	else
		touch "$STUB/active/$1"; echo ">> Cinders of Chaos Server Online!" >> "$KIT/logs/server.log"
		if [ -n "${STUB_NOISY:-}" ]; then for i in $(seq 9000); do echo "a line of the engine log after the start, number $i"; done >> "$KIT/logs/server.log"; fi
	fi
}
case "$1" in
	is-active)
		# O767 --at-save: with KIT/run/stop written, the STUB_SAVE_AT-th question is after the daily save (the kit's
		# start-server.sh does not start the engine again: the unit ends)
		if [ -n "${STUB_SAVE_AT:-}" ] && [ -e "$KIT/run/stop" ] && [ -e "$STUB/active/$2" ]; then
			n=$(( $(cat "$STUB/savecount" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$STUB/savecount"
			if [ "$n" -ge "$STUB_SAVE_AT" ]; then rm -f "$STUB/active/$2" "$KIT/run/stop"; echo "save stop" >> "$STUB/calls"; fi
		fi
		if [ -e "$STUB/active/$2" ]; then echo active; else echo inactive; exit 3; fi ;;
	stop) rm -f "$STUB/active/$2" ;;
	start|restart) online "$2" ;;
	show) echo "" ;;
esac
'''
MYSQL = '#!/usr/bin/env bash\necho "mysql $*" >> "$STUB/calls"\necho 1\n'
LDD = '#!/usr/bin/env bash\nif [ -n "${STUB_LDD_MISSING:-}" ]; then echo "\tlibfoo.so.1 => not found"; else echo "\tstatically linked"; fi\n'
BACKUP = r'''#!/usr/bin/env bash
echo "backup $*" >> "$STUB/calls"
server=""
while [ $# -gt 0 ]; do case "$1" in --server-dir) server=$2; shift 2 ;; *) shift ;; esac; done
n=$(date +%s%N)
mkdir -p "$CHAOS_BACKUP_DIR/db" "$CHAOS_BACKUP_DIR/data"
echo dump | gzip > "$CHAOS_BACKUP_DIR/db/chaos-db-chaos-$n.sql.gz"
tar -C "$server" --exclude='*.otbm' -czf "$CHAOS_BACKUP_DIR/data/chaos-data-$n.tar.gz" config.lua data
'''
INSTALL = r'''import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import late_game
stub = os.environ['STUB']
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write('install %s\n' % ' '.join(sys.argv[2:]))
server = sys.argv[1]
if '--only' in sys.argv:
    sys.exit(0)
live = os.environ.get('STUB_LIVE')
if live and os.path.realpath(live) != os.path.realpath(server):
    # the running game writes while the install runs on the copy
    if os.environ.get('STUB_LIVE_WRITE'):
        with open(os.path.join(live, 'data', 'runtime.json'), 'w') as f:
            f.write('written by the game\n')
        os.remove(os.path.join(live, 'data', 'gone.txt'))
    if os.environ.get('STUB_LIVE_CONFLICT'):
        with open(os.path.join(live, 'data', 'shared.txt'), 'w') as f:
            f.write('the game\n')
    if os.environ.get('STUB_PAIR_CHANGE'):
        # a setting written into the live config.lua while the install runs on the copy (chaos-ctl.sh client-pair set)
        with open(os.path.join(live, 'config.lua'), 'a') as f:
            f.write('chaosClientPair = %s\n' % os.environ['STUB_PAIR_CHANGE'])
    if os.environ.get('STUB_RATE_CHANGE'):
        import subprocess
        subprocess.run([sys.executable, '-I', os.environ['STUB_RATES'], 'set', os.path.join(live, 'config.lua'),
                        os.environ['STUB_RATE_CHANGE']], check=True, stdout=subprocess.DEVNULL)
if os.environ.get('STUB_INSTALL_FAIL'):
    print('[FAILED] files')
    sys.exit(1)
if os.environ.get('STUB_LIVE_CONFLICT'):
    with open(os.path.join(server, 'data', 'shared.txt'), 'w') as f:
        f.write('the install\n')
cfg = os.path.join(server, 'config.lua')
text = open(cfg).read()
text, _ = late_game.patch_config(text, False)
text = re.sub(r'(?m)^rateExp = .*$', 'rateExp = 1', text)
open(cfg, 'w').write(text)
open(os.path.join(server, 'data', 'installed.txt'), 'w').write(open(os.path.join(here, 'version.txt')).read())
if os.path.exists(os.path.join(here, 'renames.txt')):
    # the learned spell renames of the spells step, for the sql step of a later run (install_all.py RENAME_SQL)
    open(os.path.join(server, 'data', 'chaos_rename_spells.sql'), 'w').write(open(os.path.join(here, 'renames.txt')).read())
if os.environ.get('STUB_SEEN_SERVER'):
    # the folder this install ran on
    open(os.environ['STUB_SEEN_SERVER'], 'w').write(os.path.realpath(server) + '\n')
print('[ok] files')
'''
PUBLISH = '#!/usr/bin/env bash\necho "publish $* site=${CHAOS_SITE_DIR:-} prefetched=${CHAOS_PREFETCHED_WIN_ZIP:-}" >> "$STUB/calls"\n'
SITE = '#!/usr/bin/env bash\necho "site $*" >> "$STUB/calls"\n'
BOTCTL = '''#!/usr/bin/env bash
if [ "$1" = wsbridge ] || [ "$1" = clientservices-impl ]; then
  echo "ctl $* rel=${CHAOS_INSTALLED_RELEASE:-}" >> "$STUB/calls"
  [ -z "${STUB_RS_FAIL:-}" ] || { echo "stub rust sync failed" >&2; exit 1; }
  exit 0
fi
echo "ctl $*" >> "$STUB/calls"
[ -z "${STUB_BOT_FAIL:-}" ]
'''

FAILS = []


def check(cond, what, out=''):
    if not cond:
        FAILS.append(what)
        print('FAIL: ' + what)
        if out:
            print(out[-3000:])


def write(path, data, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb' if isinstance(data, bytes) else 'w') as f:
        f.write(data)
    if mode:
        os.chmod(path, mode)


def read(path):
    with open(path) as f:
        return f.read()


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


class World:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix='chaos_kit_update_test_')
        r = self.root
        self.stub = os.path.join(r, 'stub')
        os.makedirs(os.path.join(self.stub, 'active'))
        os.makedirs(os.path.join(self.stub, 'assets'))
        for name, body in (('curl', CURL), ('systemctl', SYSTEMCTL), ('mariadb', MYSQL), ('ldd', LDD)):
            write(os.path.join(self.stub, 'bin', name), body, 0o755)
        # O530: the repository is private; every run has the token of the VPS in a root-only file
        self.token = 'github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRsTuVwXyZ0123456789aBcDeFgHiJkLmNoPqRsTuVwXyZ01234'
        self.tokenfile = os.path.join(r, 'github.token')
        write(self.tokenfile, self.token + '\n', 0o600)
        self.kit = os.path.join(r, 'kit')
        self.server = os.path.join(self.kit, 'server')
        self.env = dict(os.environ, STUB=self.stub, KIT=self.kit,
                        PATH=os.path.join(self.stub, 'bin') + os.pathsep + os.environ['PATH'],
                        GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org', GIT_COMMITTER_NAME='t',
                        GIT_COMMITTER_EMAIL='t@example.org', GIT_CONFIG_NOSYSTEM='1', HOME=r)
        for k in list(self.env):
            if k.startswith('CHAOS_') or k == 'SUDO_USER':
                del self.env[k]
        # upstream, branch main
        self.origin = os.path.join(r, 'origin')
        o = self.origin
        self.git('init', '-q', '-b', 'main', o)
        write(os.path.join(o, '.gitignore'), '__pycache__/\n')
        write(os.path.join(o, 'server/tools/backup.sh'), BACKUP, 0o755)
        write(os.path.join(o, 'server/tools/install_all.py'), INSTALL)
        shutil.copy(LATE_GAME, os.path.join(o, 'server/tools/late_game.py'))
        shutil.copy(MAP_MASTER, os.path.join(o, 'server/tools/map_master.py'))
        shutil.copy(CHANGELOG, os.path.join(o, 'server/tools/gen_changelog.py'))
        os.makedirs(os.path.join(o, 'tools/ci'))
        shutil.copy(NAMES, os.path.join(o, 'tools/ci/check_names.py'))
        os.makedirs(os.path.join(o, 'server/deploy'))
        shutil.copy(RATES, os.path.join(o, 'server/deploy/chaos_config_rates.py'))
        shutil.copy(GUARD, os.path.join(o, 'server/deploy/chaos_guard_builds.py'))
        shutil.copy(STAGE_SYNC, os.path.join(o, 'server/deploy/chaos_stage_sync.py'))
        shutil.copy(SCRIPT, os.path.join(o, 'server/deploy/chaos_kit_update.sh'))
        shutil.copy(GHLIB, os.path.join(o, 'server/deploy/chaos_github.sh'))
        write(os.path.join(o, 'server/deploy/publish_client_update.sh'), PUBLISH, 0o755)
        write(os.path.join(o, 'website/install_site.sh'), SITE, 0o755)
        write(os.path.join(o, 'server/deploy/chaos-ctl.sh'), BOTCTL, 0o755)
        write(os.path.join(o, 'website/page.txt'), 'v1\n')
        write(os.path.join(o, 'server/tools/version.txt'), 'v1\n')
        self.commit('v1')
        self.git('-C', o, 'config', 'uploadpack.allowFilter', 'true')
        self.repo = os.path.join(r, 'repo')
        self.git('clone', '-q', o, self.repo)
        # the kit
        stages = late_game.stages_lua([(lo, hi, m * 10) for lo, hi, m in late_game.STAGES],
                                      '-- Chaos XP rate x10 (chaos-ctl.sh xp-rate)\n' + late_game.STAGES_MARK)
        write(os.path.join(self.server, 'config.lua'),
              'serverName = "test"\nclientGuardBuilds = "45, 46"\nrateExp = 10\nrateLoot = 2\n' + stages + '\nmapName = "map"\n')
        write(os.path.join(self.server, 'data/world/map.otbm'), 'map\n')
        write(os.path.join(self.server, 'data/gone.txt'), 'the game removes this\n')
        write(os.path.join(self.server, 'data/shared.txt'), 'before\n')
        write(os.path.join(self.server, 'data/logs/server.log'), 'a log line\n')
        write(os.path.join(self.server, 'tfs'), 'engine 46\n', 0o755)
        os.makedirs(os.path.join(self.kit, 'logs'))
        write(os.path.join(self.kit, 'logs/server.log'), 'Server Online (an old start)\n')
        self.envfile = os.path.join(self.kit, 'chaos.env')
        write(self.envfile, 'CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\nCHAOS_DB_PORT=3307\nCHAOS_BACKUP_DIR=%s\n'
              % os.path.join(r, 'backups'))
        write(os.path.join(self.stub, 'active', 'chaos-server'), '')
        # the site: live client update 46, downloads of 46
        self.site = os.path.join(r, 'site')
        write(os.path.join(self.site, 'updates/live/manifest.json'), json.dumps({'payload': json.dumps({'version': 46})}))
        self.dl = os.path.join(self.site, 'dl')
        write(os.path.join(self.dl, 'CindersOfChaos-Client-Windows.zip'), 'old windows\n')
        write(os.path.join(self.dl, 'CindersOfChaos-Client-Linux.tar.gz'), 'old linux\n')
        self.siteenv = os.path.join(r, 'site.env')
        write(self.siteenv, 'CHAOS_SITE_URL=https://example.org\n')
        self.state = os.path.join(r, 'state')
        self.releases = []

    def git(self, *args, cwd=None):
        r = subprocess.run(['git'] + list(args), cwd=cwd, env=self.env, capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError('git %s: %s' % (args, r.stderr))
        return r.stdout.strip()

    def commit(self, msg):
        self.git('-C', self.origin, 'add', '-A')
        self.git('-C', self.origin, 'commit', '-q', '-m', msg)

    def push(self, msg, files):
        for path, text in files.items():
            write(os.path.join(self.origin, path), text)
        self.commit(msg)

    def map_master(self, otbm, damage=False):
        """packs OTBM (bytes) with tools/map_master.py into world/ of the branch windows-assets of the upstream (a
        branch of its own, as the real one); damage: one part changed after its checksum was written"""
        a = os.path.join(self.root, 'assets')
        if not os.path.isdir(a):
            self.git('init', '-q', '-b', 'windows-assets', a)
            write(os.path.join(a, 'things/big.bin'), os.urandom(200000))  # never fetched by the kit
        src = os.path.join(self.root, 'sent.otbm')
        write(src, otbm)
        r = subprocess.run([sys.executable, '-I', MAP_MASTER, 'pack', src, os.path.join(a, 'world'), '--part-size',
                            '3000'], capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError('map_master.py pack: ' + r.stdout + r.stderr)
        if damage:
            p = os.path.join(a, 'world', 'map-master.otbm.xz.part00')
            b = bytearray(open(p, 'rb').read())
            b[50] ^= 0x77
            write(p, bytes(b))
        self.git('-C', a, 'add', '-A')
        self.git('-C', a, 'commit', '-q', '-m', 'map master')
        self.git('-C', a, 'push', '-q', '--force', self.origin, 'HEAD:refs/heads/windows-assets')

    def release(self, n, engine, entries=None, size_lie=False):
        """a winpkg-N release with the server package (engine text) and both client packages"""
        a = os.path.join(self.stub, 'assets')
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz') as t:
            for name, data in (entries or [('CindersOfChaos-Server-Linux/server/tfs', engine.encode()),
                                           ('CindersOfChaos-Server-Linux/server/lib/libfmt.so.8.1.1',
                                            ('fmt of %s\n' % engine.strip()).encode()),
                                           ('CindersOfChaos-Server-Linux/server/lib/libfmt.so.8', '->libfmt.so.8.1.1'),
                                           ('CindersOfChaos-Server-Linux/server/pad.bin', os.urandom(1100000))]):
                info = tarfile.TarInfo(name)
                if isinstance(data, str) and data.startswith('->'):
                    info.type = tarfile.SYMTYPE
                    info.linkname = data[2:]
                    t.addfile(info)
                    continue
                info.size = len(data)
                info.mode = 0o755
                t.addfile(info, io.BytesIO(data))
        assets = {'CindersOfChaos-Server-Linux.tar.gz': buf.getvalue(),
                  'CindersOfChaos-Client-Windows.zip': os.urandom(1100000),
                  'CindersOfChaos-Client-Linux.tar.gz': os.urandom(1100000)}
        meta = []
        amap_path = os.path.join(self.stub, 'assets.map')
        amap = json.loads(read(amap_path)) if os.path.exists(amap_path) else {}
        for name, data in assets.items():
            write(os.path.join(a, name), data)
            aid = 1000 + len(amap)
            amap[str(aid)] = name
            meta.append({'id': aid, 'name': name, 'size': len(data) + (7 if size_lie else 0),
                         'digest': 'sha256:' + hashlib.sha256(data).hexdigest()})
        write(amap_path, json.dumps(amap))
        self.releases.insert(0, {'tag_name': 'winpkg-%d' % n, 'draft': False, 'assets': meta,
                                 'body': 'Packages.\n\nClient build %d, built with the official key.\n' % n})
        self.releases.insert(0, {'tag_name': 'nightly', 'draft': False, 'assets': meta})
        write(os.path.join(self.stub, 'releases.json'), json.dumps(self.releases))

    def run(self, *args, extra=None, ctl=False):
        env = dict(self.env, CHAOS_REPO=self.repo, CHAOS_KIT_DIR=self.kit, CHAOS_RELEASE_REPO='owner/game',
                   CHAOS_KIT_STATE=self.state, CHAOS_WORK_DIR=self.root, CHAOS_BOOT_TIMEOUT='10',
                   CHAOS_SITE_DIR=self.site, CHAOS_SITE_ENV=self.siteenv, CHAOS_MYSQL='mariadb',
                   CHAOS_ENV=self.envfile, CHAOS_LOG=os.path.join(self.kit, 'logs/server.log'),
                   CHAOS_SYSTEMD_DIR=os.path.join(self.root, 'systemd'), CHAOS_GITHUB_TOKEN_FILE=self.tokenfile)
        env.update(extra or {})
        write(os.path.join(self.stub, 'calls'), '')
        if ctl:
            env.update(CHAOS_CTL_NO_SUDO='1', CHAOS_CTL_CONF=os.path.join(self.root, 'none.conf'),
                       CHAOS_UPDATE_LOG=os.path.join(self.root, 'update.log'))
            cmd = ['bash', CTL] + list(args)
        else:
            cmd = ['bash', SCRIPT] + list(args)
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=180)
        self.out = r.stdout + r.stderr
        self.calls = read(os.path.join(self.stub, 'calls')).splitlines()
        return r.returncode

    def kv(self):
        d = {}
        for line in self.out.splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                d.setdefault(k, v)
        return d

    def pos(self, prefix):
        for i, c in enumerate(self.calls):
            if c.startswith(prefix.split(' ')[0] + ' ') and all(part in c for part in prefix.split(' ')[1:]):
                return i
        return -1

    def state_value(self, key):
        for line in read(os.path.join(self.state, 'state')).splitlines():
            if line.startswith(key + '='):
                return line[len(key) + 1:]
        return None


def test_rates_tool():
    tmp = tempfile.mkdtemp(prefix='chaos_rates_test_')
    try:
        cfg = os.path.join(tmp, 'config.lua')
        write(cfg, '-- stock comment\nrateExp = 5\n' + late_game.stages_lua(late_game.STAGES, late_game.STAGES_MARK) + '\n')

        def rates(*a):
            r = subprocess.run([sys.executable, '-I', RATES] + list(a), capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr
        rc, out = rates('show', cfg)
        check(rc == 0 and 'xp=x1' in out and 'rateExp=5' in out, 'rates: show x1', out)
        rc, out = rates('set', cfg, '10')
        check(rc == 0 and 'xp=x10 set' in out, 'rates: set 10', out)
        rc, out = rates('show', cfg)
        check('xp=x10' in out and 'stage_first=%d' % (late_game.STAGES[0][2] * 10) in out, 'rates: show x10', out)
        check('-- stock comment' in read(cfg), 'rates: other comments stay')
        check(any(n.startswith('config.lua.before-xp-') for n in os.listdir(tmp)), 'rates: a backup of config.lua')
        for bad in ('0', '101', 'x', '1;2'):
            rc, out = rates('set', cfg, bad)
            check(rc != 0, 'rates: set %r refused' % bad)
        saved = os.path.join(tmp, 's.json')
        rates('save', cfg, saved)
        text, _ = late_game.patch_config(read(cfg), False)  # what install_all's lategame step does
        write(cfg, text.replace('rateExp = 5', 'rateExp = 1'))
        rc, out = rates('show', cfg)
        rc, out = rates('restore', cfg, saved)
        check('rateExp=5' in out and 'x10' in out, 'rates: restore says what came back', out)
        rc, out = rates('show', cfg)
        check('xp=x10' in out and 'rateExp=5' in out, 'rates: restored x10 and rateExp', out)
        rc, out = rates('reset', cfg)
        rc, out = rates('show', cfg)
        check('xp=x1' in out, 'rates: reset to x1', out)
        write(cfg, read(cfg).replace('multiplier = %d' % late_game.STAGES[0][2], 'multiplier = %d' % (late_game.STAGES[0][2] + 1), 1))
        check('xp=custom' in rates('show', cfg)[1], 'rates: a hand-made table is custom')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_flow():
    w = World()
    try:
        w.release(47, 'engine 47\n')
        w.push('Fix the bank NPC\n\nlonger text', {'server/tools/version.txt': 'v2\n', 'website/page.txt': 'v2\n',
                                                    'server/tools/clientservices.py': '# services v2\n',
                                                    'tools/linux/server/start-server.sh': '#!/bin/sh\n# start v2\n'})
        rc = w.run('check')
        d = w.kv()
        check(rc == 0, 'check runs', w.out)
        check(d.get('branch') == 'main' and d.get('behind') == '1' and d.get('ahead') == '0', 'check: one commit behind', w.out)
        check(any(l.startswith('commit=') and l.endswith('Fix the bank NPC') for l in w.out.splitlines()),
              'check: the commit subject', w.out)
        check(d.get('installed_release') == 'unknown' and d.get('latest_release') == '47', 'check: releases', w.out)
        check(d.get('needs_engine') == 'yes' and d.get('needs_client') == 'yes' and d.get('published_client') == '46',
              'check: engine and client needed', w.out)
        check(d.get('needs_downloads') == 'yes' and d.get('website_changed') == 'yes', 'check: downloads, site', w.out)
        check(d.get('update_available') == 'yes' and d.get('running') == 'no', 'check: update available', w.out)
        check(d.get('runs_as_root') == 'yes', 'check: runs_as_root=yes when the unit has no User= (server-user fix)', w.out)
        check(d.get('map_master') == 'none' and d.get('installed_map') == '0' and d.get('needs_map') == 'no',
              'check: no map master branch', w.out)
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') != w.git('-C', w.origin, 'rev-parse', 'HEAD'),
              'check changes no checkout')

        # O530: no token and a private repository (GitHub answers 404): check names the cause, apply refuses with it
        write(os.path.join(w.stub, 'api.code'), '404')
        nofile = {'CHAOS_GITHUB_TOKEN_FILE': os.path.join(w.root, 'no-token')}
        rc = w.run('check', extra=nofile)
        d = w.kv()
        check(rc == 0 and d.get('github_error') == 'private-repo' and d.get('latest_release') == 'unknown'
              and d.get('needs_engine') == 'unknown', 'check without a token: github_error=private-repo', w.out)
        rc = w.run('apply', extra=nofile)
        check(rc == 1 and 'RESULT failed' in w.out and 'private-repo' in w.out and 'github-token-set' in w.out,
              'apply without a token: refused with private-repo', w.out)
        check(not any(c.startswith('systemctl stop') for c in w.calls), 'apply without a token: nothing stopped')
        write(os.path.join(w.stub, 'api.code'), '401')
        rc = w.run('check')
        check(w.kv().get('github_error') == 'token-refused', 'check with a refused token: github_error=token-refused', w.out)
        os.remove(os.path.join(w.stub, 'api.code'))
        rc = w.run('check')
        check(rc == 0 and 'github_error' not in w.kv() and w.kv().get('latest_release') == '47', 'check with the token: no error', w.out)

        # the lock: a second run is refused while one holds it
        os.makedirs(w.state, exist_ok=True)
        with open(os.path.join(w.state, '.lock'), 'w') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            rc = w.run('apply')
            check(rc != 0 and 'another update' in w.out, 'apply: refused while locked', w.out)
            rc = w.run('update-apply', ctl=True)
            check(rc != 0 and 'update-running' in w.out, 'chaos-ctl update-apply: refused while running', w.out)
            rc = w.run('check')
            check(w.kv().get('running') == 'yes', 'check: running=yes while locked', w.out)
        check('systemctl stop chaos-server' not in w.calls, 'locked: nothing stopped')

        # a missing library: refused before anything stops
        rc = w.run('apply', extra={'STUB_LDD_MISSING': '1'})
        check(rc == 1 and 'RESULT failed' in w.out and 'libraries' in w.out, 'apply: missing library refused', w.out)
        check(not any(c.startswith('systemctl stop') for c in w.calls), 'missing library: the server keeps running')

        old_engine = read(os.path.join(w.server, 'tfs'))
        rc = w.run('apply')
        out = w.out
        check(rc == 0 and 'RESULT ok' in out, 'apply: ok', out)
        steps = [l.split()[1] for l in out.splitlines() if l.startswith('STEP ')]
        check(steps == ['%d/10' % i for i in range(1, 11)], 'apply: ten steps %r' % steps, out)
        check('no map master' in out, 'apply: no map master, the map stays', out)
        order = [w.pos('backup'), w.pos('install --no-sql'), w.pos('systemctl stop chaos-server'),
                 w.pos('systemctl start chaos-server'), w.pos('install --only sql'), w.pos('systemctl restart chaos-server'),
                 w.pos('publish'), w.pos('site')]
        check(all(i >= 0 for i in order) and order == sorted(order), 'apply: order backup, install (on the copy, the '
              'server running), stop, start, sql, restart, publish, site %r' % order, '\n'.join(w.calls))
        check(os.path.isdir(w.server + '.old') and not os.path.exists(w.server + '.new'),
              'apply: the replaced folder kept as server.old, no staging folder left')
        check(read(os.path.join(w.server + '.old', 'tfs')) == old_engine, 'apply: server.old is the folder before')
        check(read(os.path.join(w.server, 'data/logs/server.log')) == 'a log line\n',
              'apply: the logs carried into the new folder')
        check(w.state_value('old_server') == w.server + '.old', 'state: old_server')
        check(any('--mysql mariadb' in c for c in w.calls if c.startswith('install')), 'install_all gets --mysql')
        check(all('--proto =https' in c for c in w.calls if c.startswith('curl')), 'curl: https only')
        check(read(os.path.join(w.server, 'tfs')) == 'engine 47\n', 'apply: new engine installed')
        check(read(os.path.join(w.server, 'tfs.antes-47')) == old_engine, 'apply: old engine kept as tfs.antes-47')
        check(os.path.islink(os.path.join(w.server, 'lib', 'libfmt.so.8'))
              and os.readlink(os.path.join(w.server, 'lib', 'libfmt.so.8')) == 'libfmt.so.8.1.1',
              'apply: the engine libraries (server/lib, links kept) installed with the engine')
        check(read(os.path.join(w.server, 'lib', 'libfmt.so.8.1.1')).startswith('fmt of'),
              'apply: the library files come from the package')
        cfg = read(os.path.join(w.server, 'config.lua'))
        check('rateExp = 10' in cfg and 'multiplier = %d' % (late_game.STAGES[0][2] * 10) in cfg
              and 'Chaos XP rate x10' in cfg, 'apply: the x10 rates survive install_all', cfg)
        check('clientGuardBuilds = "45, 46, 47"' in cfg and 'client build 47: added' in out,
              'apply: the client build of the release is accepted before the server starts (O1126)', cfg)
        check('restored: rateExp=10' in out, 'apply: says the rates were restored', out)
        check(read(os.path.join(w.server, 'data/installed.txt')) == 'v2\n', 'apply: install_all of the new commit')
        cl = json.loads(read(os.path.join(w.server, 'data/changelog/changelog.json')))
        check([(e['text'], e['tags']) for e in cl['entries']] == [('Fix the bank NPC', ['website'])]
              and cl['published'] == 46, 'apply: the changelog written from the checkout (subject only)', cl)
        check('changelog: 1 entries' in out, 'apply: the changelog line', out)
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == w.git('-C', w.origin, 'rev-parse', 'HEAD'),
              'apply: checkout at origin/main')
        check(w.git('-C', w.repo, 'rev-parse', '--abbrev-ref', 'HEAD') == 'main', 'apply: on branch main')
        check(any(c.startswith('publish -- winpkg-47') and 'site=' + w.site in c for c in w.calls),
              'apply: client update published with the site setting', '\n'.join(w.calls))
        win = os.path.join(w.dl, 'CindersOfChaos-Client-Windows.zip')
        check(read(win + '.prev') == 'old windows\n', 'downloads: old file kept as .prev')
        check(sha(win) == sha(os.path.join(w.stub, 'assets', 'CindersOfChaos-Client-Windows.zip')), 'downloads: new file')
        check(read(win + '.sha256').split()[0] == sha(win), 'downloads: .sha256 next to it')
        dj = json.load(open(os.path.join(w.dl, 'downloads.json')))
        check(dj.get('release') == 47 and dj['files']['CindersOfChaos-Client-Linux.tar.gz']['size'] == 1100000,
              'downloads.json: release and sizes %r' % dj)
        check(not [n for n in os.listdir(w.dl) if n.startswith('.')], 'downloads: no temporary files left')
        check(any(c.startswith('site ') for c in w.calls), 'apply: the site installed (website/ changed)')
        check(w.state_value('installed_release') == '47' and w.state_value('status') == 'ok', 'state: release 47, ok')
        check(read(os.path.join(w.server, 'tools', 'clientservices.py')) == '# services v2\n',
              'apply: the kit gets clientservices.py it lacked (an older kit)')
        check(read(os.path.join(w.kit, 'start-server.sh')) == '#!/bin/sh\n# start v2\n'
              and os.access(os.path.join(w.kit, 'start-server.sh'), os.X_OK), 'apply: start-server.sh brought up to date')
        check('kit helper files: 2 updated' in w.out, 'apply: says how many helper files changed', w.out)
        check(not [n for n in os.listdir(w.root) if n.startswith('chaos-kit-update.')], 'apply: work folder removed')

        rc = w.run('check')
        d = w.kv()
        check(d.get('behind') == '0' and d.get('needs_engine') == 'no' and d.get('update_available') == 'no'
              and d.get('downloads_release') == '47' and d.get('last_status') == 'ok', 'check after apply: current', w.out)

        # nothing new: no restart
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not any(c.startswith('systemctl stop') or c.startswith('systemctl restart') for c in w.calls),
              'apply with nothing new: no restart', w.out)
        check(w.run('apply', '--bogus') != 0, 'apply: unknown option refused')
        check(w.state_value('site_commit') == w.git('-C', w.repo, 'rev-parse', 'HEAD'), 'state: the site commit')

        # the checkout moved by hand (git reset): the site still counts from its own commit
        w.push('Site text', {'website/page.txt': 'v3\n'})
        w.git('-C', w.repo, 'fetch', '--quiet', 'origin', '+refs/heads/main:refs/remotes/origin/main')
        w.git('-C', w.repo, 'reset', '--quiet', '--hard', 'origin/main')
        w.run('check')
        check(w.kv().get('website_changed') == 'yes', 'check: a site change behind a hand reset', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads')
        check(rc == 0 and any(c.startswith('site ') for c in w.calls), 'apply: the site installed after a hand reset', w.out)
        check(w.state_value('site_commit') == w.git('-C', w.repo, 'rev-parse', 'HEAD'), 'state: the site commit moves')
        w.run('check')
        check(w.kv().get('website_changed') == 'no', 'check: the site current', w.out)
        check(not any(c.startswith('ctl ') for c in w.calls), 'no Discord bot unit: the bot is left alone', w.calls)

        # the Discord bot follows the update when its unit is installed; a failure is a warning
        write(os.path.join(w.root, 'systemd', 'chaos-discordbot.service'), '[Unit]\n')
        w.push('Bot fix', {'server/deploy/discord_bot/bot.py': '# v2\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'ctl discord-bot install' in w.calls and 'discord bot: code up to date' in w.out,
              'apply: discord-bot install after the update', w.out)
        w.push('Bot fix 2', {'server/deploy/discord_bot/bot.py': '# v3\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_BOT_FAIL': '1'})
        check(rc == 3 and 'RESULT warn' in w.out and 'discord-bot' in w.out, 'apply: a failed bot install is a warning', w.out)
        os.remove(os.path.join(w.root, 'systemd', 'chaos-discordbot.service'))

        # the beta's explored map (O1254) follows every update once its script is installed; a failure is a warning
        reveal = os.path.join(w.server, 'data/scripts/chaos/revealmap.lua')
        write(reveal, '-- x\n')
        w.push('Map', {'server/deploy/discord_bot/bot.py': '# v4\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'ctl revealmap-build' in w.calls and 'revealed map: up to date' in w.out,
              'apply: revealmap-build after the update', w.out)
        w.push('Map 2', {'server/deploy/discord_bot/bot.py': '# v5\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_BOT_FAIL': '1'})
        check(rc == 3 and 'RESULT warn' in w.out and 'revealmap' in w.out, 'apply: a failed revealmap-build is a warning', w.out)
        os.remove(reveal)

        # the world map of the website (O1351) too, once the tool is in the repository
        w.push('World map', {'server/tools/gen_public_map.py': '# x\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'ctl worldmap-build' in w.calls and 'world map of the site: up to date' in w.out,
              'apply: worldmap-build after the update', w.out)
        w.push('World map 2', {'server/deploy/discord_bot/bot.py': '# v6\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_BOT_FAIL': '1'})
        check(rc == 3 and 'RESULT warn' in w.out and 'worldmap' in w.out, 'apply: a failed worldmap-build is a warning', w.out)

        # a broken engine: rolled back automatically
        good_commit = w.git('-C', w.repo, 'rev-parse', 'HEAD')
        w.release(48, 'BROKEN engine 48\n')
        w.push('Break it', {'server/tools/version.txt': 'v3\n'})
        rc = w.run('apply', '--no-client', '--no-downloads')
        check(rc == 2 and 'RESULT rolled-back' in w.out, 'broken engine: rolled back (exit 2)', w.out)
        check(read(os.path.join(w.server, 'tfs')) == 'engine 47\n', 'rollback: engine 47 back')
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == good_commit, 'rollback: previous commit')
        check(read(os.path.join(w.server, 'data/installed.txt')) == 'v2\n', 'rollback: data/ from the backup')
        check('rateExp = 10' in read(os.path.join(w.server, 'config.lua')), 'rollback: config.lua of before')
        check(os.path.exists(os.path.join(w.server, 'data/world/map.otbm')), 'rollback: the map carried over')
        check(w.state_value('installed_release') == '47' and w.state_value('status') == 'rolled-back',
              'state after the rollback')
        check(os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')), 'rollback: the server runs')

        # a good release again, then the manual rollback (engine, commit, downloads)
        w.release(49, 'engine 49\n')
        w.push('Fix it', {'server/tools/version.txt': 'v4\n'})
        rc = w.run('apply', '--no-client')
        check(rc == 0 and read(os.path.join(w.server, 'tfs')) == 'engine 49\n', 'apply 49', w.out)
        rc = w.run('update-rollback', ctl=True)
        check(rc == 0 and 'started' in w.out, 'chaos-ctl update-rollback starts', w.out)
        for _ in range(200):
            if 'RESULT' in read(os.path.join(w.root, 'update.log')):
                break
            subprocess.run(['sleep', '0.1'])
        log = read(os.path.join(w.root, 'update.log'))
        check('RESULT ok' in log, 'manual rollback: ok', log)
        check(read(os.path.join(w.server, 'tfs')) == 'engine 47\n', 'manual rollback: engine 47', log)
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == good_commit, 'manual rollback: commit')
        dj = json.load(open(os.path.join(w.dl, 'downloads.json')))
        check(dj.get('release') == 47, 'manual rollback: downloads of 47 back')
        # downloads on their own: the site serves 47 while 49 is out (the signed client update was published by hand)
        rc = w.run('downloads', '--bogus')
        check(rc != 0, 'downloads refuses an unknown option', w.out)
        installed_before = w.state_value('installed_release')
        rc = w.run('downloads')
        check(rc == 0 and 'RESULT ok: the site' in w.out and 'release 49 now' in w.out, 'downloads: replaced by 49', w.out)
        dj = json.load(open(os.path.join(w.dl, 'downloads.json')))
        check(dj.get('release') == 49, 'downloads: downloads.json says 49', dj)
        check(sha(win) == sha(os.path.join(w.stub, 'assets', 'CindersOfChaos-Client-Windows.zip')),
              'downloads: the newest zip is in place')
        check(not any(c.startswith(('systemctl', 'publish', 'site')) for c in w.calls) ,
              'downloads: no restart, no client update, no site install', '\n'.join(w.calls))
        check(w.state_value('installed_release') == installed_before, 'downloads: the installed server release is untouched')
        # Cloudflare R2 on (O1138): the new files go there too; when it fails the page keeps this machine's files
        r2env, r2log = os.path.join(w.root, 'r2.env'), os.path.join(w.root, 'r2.calls')
        fake = os.path.join(w.repo, 'server/deploy/r2_downloads.py')
        write(fake, 'import sys\nopen(%r, "a").write(" ".join(sys.argv[1:]) + "\\n")\nsys.exit(int(open(%r).read()))\n' % (r2log, r2log + '.rc'))
        for on, rcode in (('no', '0'), ('yes', '0'), ('yes', '1')):
            write(r2env, 'CHAOS_R2_ON=%s\n' % on)
            write(r2log + '.rc', rcode)
            rc = w.run('downloads', '--force', extra={'CHAOS_R2_ENV': r2env})
            check(rc == 0 and json.load(open(os.path.join(w.dl, 'downloads.json')))['release'] == 49, 'R2 %s %s: the downloads are in place' % (on, rcode), w.out)
            check(('WARN: R2 did not take' in w.out) == (rcode == '1') and ('on R2 too' in w.out) == (on == 'yes' and rcode == '0'), 'R2 %s %s: the log' % (on, rcode), w.out)
        calls = read(r2log).splitlines()
        check(len(calls) == 2 and calls[0] == '--env %s --dl %s push' % (r2env, os.path.realpath(w.dl)), 'R2: called only when on', calls)
        os.unlink(fake)
        rc = w.run('downloads')
        check(rc == 0 and 'already' in w.out and 'RESULT ok' in w.out, 'downloads: nothing to do when current', w.out)
        before = sha(win)
        rc = w.run('downloads', '--force')
        check(rc == 0 and 'release 49 now' in w.out and sha(win) == before, 'downloads --force replaces the same release', w.out)
        rc = w.run('update-downloads', ctl=True)
        check(rc == 0 and 'started' in w.out, 'chaos-ctl update-downloads starts', w.out)
        for _ in range(200):
            if 'RESULT' in read(os.path.join(w.root, 'update.log')):
                break
            subprocess.run(['sleep', '0.1'])
        check('RESULT ok' in read(os.path.join(w.root, 'update.log')), 'chaos-ctl update-downloads: ok')
        rc = w.run('update-downloads', ';reboot', ctl=True)
        check(rc != 0, 'chaos-ctl update-downloads refuses other arguments', w.out)
        rc = w.run('rollback')
        check(rc != 0 and 'nothing recorded' in w.out, 'a second rollback has nothing to go back to', w.out)
        rc = w.run('update-status', ctl=True)
        check('status=ok' in w.out and 'running=no' in w.out, 'chaos-ctl update-status', w.out)

        # refusals of the download
        w.release(50, 'engine 50\n', size_lie=True)
        rc = w.run('apply')
        check(rc == 1 and 'refused' in w.out and not any(c.startswith('systemctl stop') for c in w.calls),
              'a size that differs from GitHub is refused', w.out)
        w.release(51, '', entries=[('../evil', b'x'), ('CindersOfChaos-Server-Linux/server/tfs', b'engine 51\n'),
                                   ('pad', os.urandom(1100000))])
        rc = w.run('apply')
        check(rc == 1 and 'unsafe path' in w.out, 'an unsafe tar entry is refused', w.out)
        check(not os.path.exists(os.path.join(w.root, 'evil')), 'nothing written outside')
        write(os.path.join(w.repo, 'server/tools/version.txt'), 'local change\n')
        rc = w.run('apply')
        check(rc == 1 and 'changed files' in w.out, 'a dirty checkout is refused', w.out)
        # O530 over the whole flow: the API questions carried the token on curl's stdin, the signed addresses did not,
        # and the token was on no command line and in no output
        cfgs = [c for c in read(os.path.join(w.stub, 'cfg.log')).split('--\n') if c.strip()]
        api = [c for c in cfgs if cfg_host(c) == 'api.github.com' and w.token in c]
        cdn = [c for c in cfgs if cfg_host(c) == 'objects.example.org']
        check(len(api) > 5 and cdn and all('Authorization' not in c for c in cdn),
              'the token goes to the API on stdin, never to the signed addresses (%d, %d)' % (len(api), len(cdn)))
        check(len([c for c in cfgs if cfg_host(c) == 'api.github.com' and 'Authorization' not in c]) >= 1,
              'a run without a token sent no Authorization line')
        check(w.token not in ''.join(w.calls) and w.token not in w.out, 'the token is on no command line and in no output')
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_map():
    w = World()
    try:
        target = os.path.join(w.server, 'data/world/map.otbm')
        old_map = read(target)
        w.release(47, 'engine 47\n')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0, 'map: a first apply without a map master', w.out)

        m1 = map_master_test.fake_map('edited', 11, size=7000)
        w.map_master(m1)
        rc = w.run('check')
        d = w.kv()
        check(rc == 0 and d.get('map_master') == '1' and d.get('installed_map') == '0' and d.get('needs_map') == 'yes'
              and d.get('update_available') == 'yes', 'map: check sees version 1', w.out)
        big = w.git('-C', w.origin, 'rev-parse', 'windows-assets:things/big.bin')
        missing = w.git('-C', w.repo, 'rev-list', '--objects', '--missing=print', 'origin/windows-assets')
        check('?' + big in missing.split(), 'map: the other files of the branch are not fetched', missing)

        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        out = w.out
        check(rc == 0 and 'RESULT ok' in out and 'map master 1' in out, 'map: apply installs version 1', out)
        missing = w.git('-C', w.repo, 'rev-list', '--objects', '--missing=print', 'origin/windows-assets')
        check('?' + big in missing.split(), 'map: apply fetches only world/', missing)
        new = open(target, 'rb').read()
        check(new.endswith(m1[-2000:]), 'map: the map is the master', out)
        hdr = map_master_test.M.read_header(new)
        check(map_master_test.M.file_names(hdr).get('spawn') == 'map-spawn.xml', 'map: the header names map-spawn.xml')
        backups = os.listdir(os.path.join(w.kit, 'map-backups'))
        check(len(backups) == 1 and backups[0].startswith('map.otbm.')
              and read(os.path.join(w.kit, 'map-backups', backups[0])) == old_map, 'map: the old map kept %r' % backups)
        order = [w.pos('backup'), w.pos('install --no-sql'), w.pos('systemctl stop chaos-server'),
                 w.pos('systemctl start chaos-server')]
        check(all(i >= 0 for i in order) and order == sorted(order)
              and w.pos('install --only sql') == -1 and w.pos('systemctl restart chaos-server') == -1,
              'map: backup, install, stop, start (no sql/second restart) %r' % order)
        i_map = out.find('map master version 1 in place')
        check(0 <= i_map < out.find('install_all.py (every step') < out.find('stopping chaos-server'),
              'map: replaced on the staging copy before install_all and before the stop', out)
        check(w.state_value('map_version') == '1', 'map: state map_version')
        rc = w.run('check')
        check(w.kv().get('needs_map') == 'no' and w.kv().get('installed_map') == '1', 'map: check after apply', w.out)

        # the same version: nothing restarted
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'version 1 already' in w.out and not any(c.startswith('systemctl stop') for c in w.calls),
              'map: the same version is skipped, no restart', w.out)

        # a damaged part: refused before anything stops
        w.map_master(map_master_test.fake_map('edited', 12, size=7000), damage=True)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 1 and 'map master was refused' in w.out and not any(c.startswith('systemctl stop') for c in w.calls),
              'map: a damaged master refused, the server keeps running', w.out)
        check(open(target, 'rb').read() == new, 'map: the map stays after a refusal')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', '--no-map')
        check(rc == 0 and 'skipped (--no-map)' in w.out, 'map: --no-map', w.out)

        # version 3 with a broken engine: the automatic rollback puts version 1 back
        m3 = map_master_test.fake_map('edited', 13, size=7000)
        w.map_master(m3)
        w.release(48, 'BROKEN engine 48\n')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 2 and 'the folder before the update is back' in w.out, 'map: rolled back with the engine', w.out)
        check(open(target, 'rb').read() == new, 'map: version 1 back after the rollback')
        check(json.load(open(target + '.master.json'))['version'] == 1, 'map: the marker of version 1 back')

        # a good engine: version 3 in; the manual rollback puts version 1 back
        w.release(49, 'engine 49\n')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and open(target, 'rb').read().endswith(m3[-2000:]), 'map: version 3 installed', w.out)
        rc = w.run('rollback')
        check(rc == 0 and open(target, 'rb').read() == new, 'map: the manual rollback puts version 1 back', w.out)
        rc = w.run('check')
        check(w.kv().get('installed_map') == '1' and w.kv().get('needs_map') == 'yes', 'map: check after the rollback',
              w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_staging():
    """the install on the staging copy: what the game writes meanwhile, a conflict, a failing install, the legacy path"""
    w = World()
    try:
        w.release(47, 'engine 47\n')
        w.push('Staging', {'server/tools/version.txt': 'v2\n'})
        live = w.server
        old_engine = read(os.path.join(live, 'tfs'))
        start_commit = w.git('-C', w.repo, 'rev-parse', 'HEAD')

        # the install fails on the copy: the server is never stopped, the checkout goes back, nothing is left over
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_INSTALL_FAIL': '1'})
        check(rc == 1 and 'RESULT failed' in w.out and 'staging copy' in w.out, 'staging: a failing install refused', w.out)
        check(not any(c.startswith('systemctl stop') or c.startswith('systemctl restart') for c in w.calls),
              'staging: a failing install never stops the server', '\n'.join(w.calls))
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == start_commit
              and w.git('-C', w.repo, 'rev-parse', '--abbrev-ref', 'HEAD') == 'main', 'staging: the checkout is back')
        check(not os.path.exists(live + '.new') and not os.path.exists(live + '.old'), 'staging: no copy left')
        check(read(os.path.join(live, 'tfs')) == old_engine and os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')),
              'staging: the live server is as it was and runs')
        check(w.run('rollback') != 0 and 'nothing recorded' in w.out, 'staging: a refused update leaves nothing to roll back')

        # the game changes a file the install does not touch, removes one, and the owner changes the XP rate meanwhile
        seen = os.path.join(w.root, 'seen')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site',
                   extra={'STUB_LIVE': live, 'STUB_LIVE_WRITE': '1', 'STUB_RATE_CHANGE': '5', 'STUB_RATES': RATES,
                          'STUB_SEEN_SERVER': seen})
        check(rc == 0 and 'RESULT ok' in w.out, 'staging: apply ok', w.out)
        check(read(seen).strip() == os.path.realpath(live + '.new'), 'staging: install_all ran on the copy', read(seen))
        check(read(os.path.join(live, 'data/runtime.json')) == 'written by the game\n',
              'staging: a file the game wrote meanwhile is in the new folder', w.out)
        check(not os.path.exists(os.path.join(live, 'data/gone.txt')), 'staging: a file the game removed stays removed')
        cfg = read(os.path.join(live, 'config.lua'))
        check('Chaos XP rate x5' in cfg and 'rateExp = 10' in cfg, 'staging: the XP rate set meanwhile is kept', cfg)
        check(any(n.startswith('config.lua.before-xp-') for n in os.listdir(live)),
              'staging: the backup the rate change wrote is in the new folder')
        check(read(os.path.join(live, 'data/installed.txt')) == 'v2\n' and read(os.path.join(live, 'tfs')) == 'engine 47\n',
              'staging: the install is in the new folder')
        check(read(os.path.join(live + '.old', 'tfs')) == old_engine, 'staging: server.old holds the old engine')

        # a later update that fails on the copy leaves the rollback point of this one alone
        w.push('Another change', {'server/tools/version.txt': 'v2b\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_INSTALL_FAIL': '1'})
        check(rc == 1 and w.state_value('old_server') == live + '.old' and os.path.isdir(live + '.old'),
              'staging: a failed copy keeps the earlier rollback point', w.out)
        w.git('-C', w.repo, 'reset', '--quiet', '--hard', 'HEAD')

        # the manual rollback renames the old folder back
        rc = w.run('rollback')
        check(rc == 0 and 'the folder before the update is back' in w.out, 'staging: rollback swaps back', w.out)
        check(read(os.path.join(live, 'tfs')) == old_engine and not os.path.exists(live + '.old'),
              'staging: rollback: the old folder is the live one')
        check(read(os.path.join(live, 'data/logs/server.log')) == 'a log line\n', 'staging: rollback: logs carried back')
        check(w.state_value('old_server') == '', 'staging: rollback clears old_server')
        w.git('-C', w.repo, 'reset', '--quiet', '--hard', 'HEAD')

        # both the game and the install change the same file: refused, the server started again, nothing changed
        before = w.git('-C', w.repo, 'rev-parse', 'HEAD')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site',
                   extra={'STUB_LIVE': live, 'STUB_LIVE_CONFLICT': '1'})
        check(rc == 1 and 'RESULT failed' in w.out and 'conflict data/shared.txt' in w.out, 'staging: a conflict is refused', w.out)
        check(read(os.path.join(live, 'data/shared.txt')) == 'the game\n' and read(os.path.join(live, 'tfs')) == old_engine,
              'staging: a conflict leaves the live folder as the game has it')
        check(w.pos('systemctl stop') >= 0 and w.pos('systemctl start') > w.pos('systemctl stop'),
              'staging: a conflict stops and starts the server again', '\n'.join(w.calls))
        check(os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')), 'staging: the server runs after a conflict')
        check(not os.path.exists(live + '.new') and not os.path.exists(live + '.old'), 'staging: no folders left after a conflict')
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == before, 'staging: the checkout is back after a conflict')

        # a setting other than the XP rate written into config.lua meanwhile: refused, and the line names the key and
        # says what to do (O486: the owner set the client pair during the install and read only "changed since the copy")
        before = w.git('-C', w.repo, 'rev-parse', 'HEAD')
        cfg_before = read(os.path.join(live, 'config.lua'))
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site',
                   extra={'STUB_LIVE': live, 'STUB_PAIR_CHANGE': '63'})
        check(rc == 1 and 'RESULT failed' in w.out and '(chaosClientPair)' in w.out and 'Run the update again' in w.out,
              'staging: a config.lua key changed meanwhile is refused by name', w.out)
        check(read(os.path.join(live, 'config.lua')) == cfg_before + 'chaosClientPair = 63\n',
              'staging: the live config.lua keeps the key that was set')
        check(os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')), 'staging: the server runs after the refusal')
        check(not os.path.exists(live + '.new') and not os.path.exists(live + '.old'), 'staging: no folders left after the refusal')
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == before, 'staging: the checkout is back after the refusal')
        # (the next apply below starts from the config.lua of now, key included, and goes through)

        # CHAOS_STAGING=0: the install with the server stopped, as before; the rollback from the archive
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'CHAOS_STAGING': '0'})
        check(rc == 0 and 'RESULT ok' in w.out, 'staging off: apply ok', w.out)
        order = [w.pos('backup'), w.pos('systemctl stop chaos-server'), w.pos('install --no-sql'),
                 w.pos('systemctl start chaos-server')]
        check(all(i >= 0 for i in order) and order == sorted(order)
              and w.pos('install --only sql') == -1 and w.pos('systemctl restart chaos-server') == -1,
              'staging off: server/sql unchanged skips --only sql and second restart %r' % order, '\n'.join(w.calls))
        check(not os.path.exists(live + '.old') and read(os.path.join(live, 'tfs')) == 'engine 47\n',
              'staging off: no second folder, the engine replaced in place')
        w.release(48, 'BROKEN engine 48\n')
        w.push('Break it', {'server/tools/version.txt': 'v3\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'CHAOS_STAGING': '0'})
        check(rc == 2 and 'RESULT rolled-back' in w.out and 'restored from' in w.out, 'staging off: rolled back from the archive', w.out)
        check(read(os.path.join(live, 'tfs')) == 'engine 47\n', 'staging off: the engine back')

        # staging on, a broken engine: the swap is undone by renaming the folders
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 2 and 'RESULT rolled-back' in w.out and 'the folder before the update is back' in w.out,
              'staging: a broken engine rolls back by swapping the folders', w.out)
        check(read(os.path.join(live, 'tfs')) == 'engine 47\n' and read(os.path.join(live, 'data/installed.txt')) == 'v2b\n',
              'staging: the old folder runs again')
        failed = [n for n in os.listdir(w.kit) if n.startswith('server.failed-')]
        check(len(failed) == 1, 'staging: the failed folder is kept for the next update to remove %r' % failed)
        # the next update removes it, and the old folder of the update before
        w.release(49, 'engine 49\n')
        w.push('Fix it', {'server/tools/version.txt': 'v4\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not [n for n in os.listdir(w.kit) if n.startswith('server.failed-')],
              'staging: the next update removes the failed folder', w.out)
        check(not os.path.exists(live + '.old.gone') and read(os.path.join(live + '.old', 'tfs')) == 'engine 47\n',
              'staging: one old folder, no .gone left')
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_deployed():
    """O547: new code is decided by the commit last deployed (state deployed_commit), not by the checkout's HEAD"""
    w = World()
    try:
        w.release(47, 'engine 47\n')
        w.push('First', {'server/tools/version.txt': 'first\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'RESULT ok' in w.out, 'O547: first apply', w.out)

        # O547: new code is what the last install did not have, not what the checkout's HEAD says
        def restarted():
            return any(c.startswith(('systemctl stop', 'systemctl restart')) for c in w.calls)

        def set_state(**kv):
            lines = [l for l in read(os.path.join(w.state, 'state')).splitlines()
                     if l.split('=', 1)[0] not in kv]
            lines += ['%s=%s' % (k, v) for k, v in kv.items() if v is not None]
            write(os.path.join(w.state, 'state'), '\n'.join(lines) + '\n')

        deployed = w.state_value('deployed_commit')
        head = w.git('-C', w.repo, 'rev-parse', 'HEAD')
        check(deployed == head, 'O547: apply records deployed_commit', deployed)
        rc = w.run('check')
        d = w.kv()
        check(d.get('deployed_commit') == head[:len(d.get('deployed_commit', 'x'))] and 'note' not in d
              and d.get('update_available') == 'no', 'O547 check: deployed = HEAD = remote, no note, no update', w.out)
        # HEAD == remote == deployed: no restart, as before
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not restarted() and 'the server is up to date' in w.out
              and not any(c.startswith('install') for c in w.calls), 'O547: HEAD == remote == deployed: nothing runs', w.out)
        # a checkout moved by hand to a commit that was never installed (git pull)
        w.push('New server script', {'server/tools/version.txt': 'v2b\n'})
        w.git('-C', w.repo, 'pull', '--quiet', '--ff-only', 'origin', 'main')
        check(w.git('-C', w.repo, 'rev-parse', 'HEAD') == w.git('-C', w.origin, 'rev-parse', 'HEAD'), 'O547: checkout pulled by hand')
        rc = w.run('check')
        d = w.kv()
        check(d.get('behind') == '0' and d.get('deployed_commit') == deployed[:len(d.get('deployed_commit', 'x'))]
              and d.get('update_available') == 'yes' and 'ahead of what is deployed' in d.get('note', ''),
              'O547 check: HEAD == remote, deployed older: note and update_available=yes', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'RESULT ok' in w.out and 'never installed' in w.out
              and any(c.startswith('install') and '--no-sql' in c for c in w.calls) and restarted()
              and 'no new code' not in w.out, 'O547: HEAD == remote but deployed older: install_all runs, the server restarts', w.out)
        check(w.state_value('deployed_commit') == w.git('-C', w.repo, 'rev-parse', 'HEAD'), 'O547: deployed_commit moves to HEAD')
        check(w.state_value('prev_commit') == deployed, 'O547: the rollback goes to the deployed commit, not the pulled HEAD',
              w.state_value('prev_commit') or '')
        head_now = w.git('-C', w.repo, 'rev-parse', 'HEAD')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not restarted(), 'O547: the next run has nothing new', w.out)
        # the result never claims a commit that was not installed
        check('no new code: nothing installed' in w.out and 'RESULT ok: server on %s' % head_now[:7] in w.out,
              'O547: the no-install result names the deployed commit and says nothing was installed', w.out)
        w.git('-C', w.repo, 'reset', '--quiet', '--hard', deployed)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not restarted() and 'is not what runs' in w.out and 'RESULT ok: server on %s' % head_now[:7] in w.out
              and w.state_value('deployed_commit') == head_now, 'O547: a checkout behind the deployed commit: result says it is not what runs', w.out)
        w.git('-C', w.repo, 'reset', '--quiet', '--hard', head_now)
        # an empty deployed_commit (first run, an old state file)
        set_state(deployed_commit=None)
        rc = w.run('check')
        check(w.kv().get('deployed_commit') == 'none' and w.kv().get('update_available') == 'no',
              'O547 check: empty deployed_commit, HEAD == remote, a release recorded: no update', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not restarted(), 'O547: empty deployed_commit, HEAD == remote, release recorded: no restart', w.out)
        set_state(deployed_commit=None, installed_release=None)
        rc = w.run('check')
        check(w.kv().get('update_available') == 'yes', 'O547 check: empty deployed_commit, no release recorded: update', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and any(c.startswith('install') and '--no-sql' in c for c in w.calls) and restarted()
              and w.state_value('deployed_commit') == w.git('-C', w.repo, 'rev-parse', 'HEAD'),
              'O547: empty deployed_commit and no release recorded: new code, installed, recorded', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_bot_changes_wait():
    """the Discord bot's change list follows the installed commit: a sync while the staged install runs, and after it
    failed, still names the old one; the new one only after the update is live"""
    w = World()
    try:
        data = os.path.join(w.root, 'botdata')
        os.makedirs(data)
        sync = [sys.executable, '-I', os.path.join(HERE, 'discord_bot', 'changes_export.py'), 'changes', '--repo', w.repo,
                '--data', data, '--state', os.path.join(w.state, 'state')]

        def exported():
            d = json.loads(read(os.path.join(data, 'changes.json')))
            return d['head'], [x['bug'] for x in d['fixes']]
        w.release(47, 'engine 47\n')
        w.push('First', {'server/tools/version.txt': 'first\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        old = w.state_value('deployed_commit')
        subprocess.run(sync, check=True, capture_output=True)
        check(rc == 0 and exported() == (old, []), 'bot changes: the installed commit', w.out)
        mark = "if os.environ.get('STUB_INSTALL_FAIL'):"
        check(INSTALL.count(mark) == 1, 'bot changes: the install stub has its hook place')
        # the install itself runs the timer's command, as the timer would meanwhile, and keeps what it wrote
        hook = ("import shutil, subprocess\nif '--only' not in sys.argv:\n    subprocess.run(%r, check=True)\n"
                "    shutil.copy(%r, %r)\n" % (sync, os.path.join(data, 'changes.json'), os.path.join(data, 'during.json')))
        w.push('Chest opens\n\nFixes-Discord-Bug: 1', {'server/data/scripts/chaos/chest.lua': 'return 1\n',
                                                       'server/tools/install_all.py': INSTALL.replace(mark, hook + mark)})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_INSTALL_FAIL': '1'})
        during = json.loads(read(os.path.join(data, 'during.json')))
        check(rc != 0 and during['head'] == old and during['fixes'] == [],
              'bot changes: a sync during the staged install names the old commit', w.out)
        subprocess.run(sync, check=True, capture_output=True)
        check(exported() == (old, []), 'bot changes: nothing new after the failed update')
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        subprocess.run(sync, check=True, capture_output=True)
        check(rc == 0 and exported() == (w.git('-C', w.origin, 'rev-parse', 'HEAD'), [1]),
              'bot changes: the fix is named once the update is live', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_at_save():
    """O767: --at-save waits for the daily save to stop the unit (KIT/run/stop), --reinstall installs with nothing new"""
    w = World()
    try:
        os.makedirs(os.path.join(w.kit, 'run'))
        stopreq = os.path.join(w.kit, 'run', 'stop')
        w.release(47, 'engine 47\n')
        w.push('At save', {'server/tools/version.txt': 'v2\n'})
        fast = {'CHAOS_SAVE_POLL': '0', 'CHAOS_SAVE_WAIT': '50'}
        start_commit = w.git('-C', w.repo, 'rev-parse', 'HEAD')

        # no save within the wait: nothing stopped, nothing changed, the stop request gone
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', '--at-save',
                   extra=dict(fast, CHAOS_SAVE_WAIT='3'))
        check(rc == 1 and 'RESULT failed' in w.out and 'server save did not stop' in w.out, 'at-save: no save, refused', w.out)
        check(not any(c.startswith(('systemctl stop', 'systemctl restart', 'save stop')) for c in w.calls)
              and os.path.exists(os.path.join(w.stub, 'active', 'chaos-server')), 'at-save: no save, the server keeps running',
              '\n'.join(w.calls))
        check(not os.path.exists(stopreq), 'at-save: no save, the stop request is removed')
        check(not os.path.exists(w.server + '.new') and w.git('-C', w.repo, 'rev-parse', 'HEAD') == start_commit,
              'at-save: no save, no copy left, checkout back')
        check(read(os.path.join(w.server, 'tfs')) == 'engine 46\n', 'at-save: no save, the old engine stays')

        # the save comes: the install on the copy first, then the save stops the unit, then the swap and the start
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', '--at-save', extra=dict(fast, STUB_SAVE_AT='3'))
        check(rc == 0 and 'RESULT ok' in w.out and 'stopped at the server save' in w.out, 'at-save: applied at the save', w.out)
        order = [w.pos('install --no-sql'), w.pos('save stop'), w.pos('systemctl start chaos-server'),
                 w.pos('install --only sql'), w.pos('systemctl restart chaos-server')]
        check(all(i >= 0 for i in order) and order == sorted(order), 'at-save: install, save stop, start, sql, restart %r' % order,
              '\n'.join(w.calls))
        check(read(os.path.join(w.server, 'tfs')) == 'engine 47\n' and not os.path.exists(stopreq),
              'at-save: new engine, no stop request left')

        # --reinstall: nothing new, the install runs all the same (a raised client pair)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and not any(c.startswith('install') for c in w.calls), 'reinstall: without it nothing runs', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', '--reinstall')
        check(rc == 0 and '--reinstall' in w.out and any(c.startswith('install') and '--no-sql' in c for c in w.calls),
              'reinstall: install_all runs with nothing new', w.out)
        check(w.run('apply', '--bogus') == 1 and '--at-save' in w.out, 'apply: an unknown flag names the flags', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_rollback_guard_builds():
    """a rollback puts the config.lua of before back, but the client update that was published stays: its build must stay
    in clientGuardBuilds, else the server refuses every player with the current client"""
    for staging in ('1', '0'):
        w = World()
        try:
            extra = {'CHAOS_STAGING': staging}
            cfg = os.path.join(w.server, 'config.lua')

            def builds():
                m = re.search(r'^clientGuardBuilds = "([^"]*)"', read(cfg), re.M)
                return m.group(1) if m else None

            def published(n, **more):
                write(os.path.join(w.site, 'updates/live/manifest.json'),
                      json.dumps({'payload': json.dumps(dict({'version': n, 'min_package': n}, **more))}))
            w.release(47, 'engine 47\n')
            w.push('Fix', {'server/tools/version.txt': 'v2\n'})
            rc = w.run('apply', '--no-downloads', '--no-site', extra=extra)
            check(rc == 0 and builds() == '45, 46, 47', 'guard builds (staging %s): apply adds 47' % staging, w.out)
            published(47)
            rc = w.run('rollback', extra=extra)
            check(rc == 0 and builds() == '45, 46, 47' and read(os.path.join(w.server, 'tfs')) == 'engine 46\n',
                  'guard builds (staging %s): the rollback keeps the published build (%s)' % (staging, builds()), w.out)
            check(w.out.index('clientGuardBuilds') < w.out.index('waiting for "Server Online"'),
                  'guard builds (staging %s): put back before the start' % staging, w.out)

            # the automatic rollback: a client published without the server knowing (config.lua without its build), its
            # exe newer than its min_package
            write(cfg, read(cfg).replace('"45, 46, 47"', '"45, 46"'))
            published(47, native={'package': 48})
            w.release(49, 'BROKEN engine 49\n')
            w.push('Break it', {'server/tools/version.txt': 'v3\n'})
            rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra=extra)
            check(rc == 2 and builds() == '45, 46, 47, 48',
                  'guard builds (staging %s): the automatic rollback too (%s)' % (staging, builds()), w.out)

            # an empty list accepts every build: it stays empty
            write(cfg, read(cfg).replace('"45, 46, 47, 48"', '""'))
            rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra=extra)
            check(rc == 2 and builds() == '', 'guard builds (staging %s): an empty list stays empty (%s)' % (staging, builds()), w.out)
        finally:
            shutil.rmtree(w.root, ignore_errors=True)


def test_whole_release():
    """O1168: a run that still builds (or that failed) holds only the server package, or the parts of its jobs: not the newest release"""
    w = World()
    try:
        w.release(47, 'engine 47\n')
        w.release(48, 'engine 48\n')
        whole = json.dumps(w.releases)

        def latest(change):
            rels = json.loads(whole)
            change(next(r for r in rels if r['tag_name'] == 'winpkg-48'))
            write(os.path.join(w.stub, 'releases.json'), json.dumps(rels))
            w.run('check')
            return w.kv().get('latest_release')
        part = [{'id': 9, 'name': 'client.tar', 'size': 5}]
        check(latest(lambda r: None) == '48', 'a whole release is the newest', w.out)
        check(latest(lambda r: r.update(body='Being built', assets=r['assets'][:1])) == '47', 'only the server package: not yet', w.out)
        check(latest(lambda r: r.update(assets=r['assets'][:2])) == '47', 'no Linux client: not yet', w.out)
        check(latest(lambda r: r.update(body='Being built', assets=r['assets'] + part)) == '47', 'the parts of a run that goes on: not yet', w.out)
        check(latest(lambda r: r.update(assets=r['assets'] + part)) == '48', 'a part the last job could not delete hides nothing', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_downloads_together():
    """O1168: the packages of the page are always of one release: after a cut download, and after the rollback of an update that did not touch them"""
    w = World()
    win, linux = 'CindersOfChaos-Client-Windows.zip', 'CindersOfChaos-Client-Linux.tar.gz'

    def page():
        d = json.loads(read(os.path.join(w.dl, 'downloads.json')))
        same = all(sha(os.path.join(w.dl, n)) == d['files'][n]['sha256'] for n in (win, linux))
        return d['release'], same, sorted(n for n in os.listdir(w.dl) if n.startswith('.'))
    try:
        w.release(47, 'engine 47\n')
        w.run('apply', '--no-client', '--no-site')
        check(page() == (47, True, []), 'downloads: release 47: %s' % (page(),), w.out)
        w.release(48, 'engine 48\n')
        asset = os.path.join(w.stub, 'assets', linux)
        os.rename(asset, asset + '.cut')
        w.run('apply', '--no-client', '--no-site')
        check(page() == (47, True, []), 'downloads: the second one cut, nothing changed: %s' % (page(),), w.out)
        os.rename(asset + '.cut', asset)
        w.run('downloads')
        check(page() == (48, True, []), 'downloads: taken again: %s' % (page(),), w.out)
        w.push('Only a commit', {'server/tools/version.txt': 'v9\n'})
        w.run('apply', '--no-client', '--no-site')
        w.run('rollback')
        check(page() == (48, True, []) and 'did not change the downloads' in w.out, 'rollback of a commit: the downloads stay: %s' % (page(),), w.out)
        w.release(49, 'engine 49\n')
        w.run('apply', '--no-client', '--no-site')
        w.run('rollback')
        check(page() == (48, True, []), 'rollback of release 49: 48 is back: %s' % (page(),), w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_rejected():
    """what a rollback took away is remembered (state rejected_commit, rejected_release): `check` says rejected=yes while the
    branch head and the newest release are still those, so the daily update does not install it again"""
    w = World()
    try:
        opts = ('--no-client', '--no-downloads', '--no-site')

        def rejected():
            w.run('check')
            return w.kv().get('rejected'), w.kv().get('update_available')
        check(rejected()[0] == 'no', 'rejected: no before anything ran', w.out)
        w.release(47, 'BROKEN engine 47\n')
        w.push('Bad', {'server/tools/version.txt': 'bad\n'})
        rc = w.run('apply', *opts)
        check(rc == 2 and rejected() == ('yes', 'yes'), 'rejected: after an automatic rollback (%d)' % rc, w.out)
        check(not w.state_value('installed_at'), 'installed_at: no update runs after a rollback (chaos_failsafe.py reads it)', w.out)
        w.push('A fix', {'server/tools/version.txt': 'v3\n'})
        check(rejected() == ('no', 'yes'), 'rejected: a new commit is worth a try', w.out)
        rc = w.run('apply', *opts)
        check(rc == 2 and rejected()[0] == 'yes', 'rejected: the fix failed too (%d)' % rc, w.out)
        w.release(48, 'engine 48\n')
        check(rejected() == ('no', 'yes'), 'rejected: a new release is worth a try', w.out)
        rc = w.run('apply', *opts)
        check(rc == 0 and rejected() == ('no', 'no') and not w.state_value('rejected_commit'), 'rejected: gone after a good update', w.out)
        at = w.state_value('installed_at')
        check(re.match(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$', at or ''), 'installed_at: the time of the installed update: %r' % at)
        time.sleep(1.1)
        rc = w.run('apply', *opts)
        check(rc == 0 and w.state_value('installed_at') == at != w.state_value('time'),
              'installed_at: a run that installs nothing does not move it', w.out)
        rc = w.run('update-rollback', '--foreground', ctl=True)
        log = read(os.path.join(w.root, 'update.log'))
        check(rc == 0 and 'RESULT ok: rolled back' in log and 'started' not in w.out,
              'chaos-ctl update-rollback --foreground waits for the end (%d)' % rc, w.out + log)
        check(rejected() == ('yes', 'yes'), 'rejected: a rollback by hand counts too', w.out)
        rc = w.run('apply', *opts)
        check(rc == 0 and rejected() == ('no', 'no'), 'rejected: Atualizar servidor by hand installs it all the same (%d)' % rc, w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_noisy_log():
    """a server that is online and writes a lot right after (400 KB): `tail | grep -q` under pipefail read "not online"
    for as long as it waited, and rolled a good update back"""
    w = World()
    try:
        w.release(47, 'engine 47\n')
        w.push('Noisy', {'server/tools/version.txt': 'v2\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'STUB_NOISY': '1', 'CHAOS_BOOT_TIMEOUT': '3'})
        check(rc == 0 and 'RESULT ok' in w.out, 'a noisy log after "Server Online" is still online (got %d)' % rc, w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_shallow():
    # a shallow checkout whose fetched branch got cut off from HEAD (live 2026-11-29): check and apply deepen it
    w = World()
    try:
        w.release(47, 'engine 47\n')
        shutil.rmtree(w.repo)
        w.git('clone', '-q', '--depth', '1', 'file://' + w.origin, w.repo)
        w.git('-C', w.repo, 'remote', 'set-url', 'origin', w.origin)
        for i in range(3):
            w.push('Later change %d' % i, {'website/page.txt': 'v%d\n' % (i + 3)})
        w.git('-C', w.repo, 'fetch', '-q', '--depth', '1', 'file://' + w.origin, '+refs/heads/main:refs/remotes/origin/main')
        cut = w.git('-C', w.repo, 'rev-list', '--count', 'origin/main..HEAD')
        check(cut == '1', 'shallow: the setup cuts the branch off from HEAD (%s)' % cut)
        rc = w.run('check')
        d = w.kv()
        check(rc == 0 and d.get('ahead') == '0' and d.get('behind') == '3', 'shallow: check deepens, ahead=0 behind=3', w.out)
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check('not on origin/main' not in w.out, 'shallow: apply is not refused', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_speed_optimizations():
    """Update speedups: single changelog, single Windows zip download across Steps 8+9, sql skipped unless
    server/sql/ changed, and staging skips tfs.antes-* while keeping *.otbm.bak."""
    w = World()
    try:
        write(os.path.join(w.server, 'tfs.antes-45'), 'stale engine\n', 0o755)
        bak_path = os.path.join(w.server, 'data/world/map.otbm.bak')
        write(bak_path, 'base map\n')
        bak_ino = os.stat(bak_path).st_ino
        w.release(47, 'engine 47\n')
        w.push('First release', {'server/tools/version.txt': 'v2\n'})
        rc = w.run('apply')
        check(rc == 0 and 'RESULT ok' in w.out, 'speed: first apply ok', w.out)
        check(w.out.count('changelog:') == 1, 'speed: changelog runs once per apply', w.out)
        check(w.out.count('download CindersOfChaos-Client-Windows.zip') == 1
              and 'reuse CindersOfChaos-Client-Windows.zip' in w.out,
              'speed: Windows client zip downloaded once across Steps 8 and 9', w.out)
        check(any(c.startswith('publish -- winpkg-47') and 'prefetched=' in c and not c.endswith('prefetched=')
                  for c in w.calls),
              'speed: publish_client_update receives CHAOS_PREFETCHED_WIN_ZIP', '\n'.join(w.calls))
        check(not os.path.exists(os.path.join(w.server, 'tfs.antes-45')),
              'speed: staging excludes old tfs.antes-* backups')
        check(os.path.isfile(bak_path) and os.stat(bak_path).st_ino == bak_ino,
              'speed: staging hardlinks data/world/*.otbm.bak')

        # Non-SQL code change skips --only sql and the second TFS restart
        w.push('Lua only tweak', {'server/tools/version.txt': 'v3\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'RESULT ok' in w.out, 'speed: non-sql apply ok', w.out)
        check('skipping --only sql and second restart' in w.out
              and w.pos('install --only sql') == -1 and w.pos('systemctl restart chaos-server') == -1
              and w.pos('systemctl start chaos-server') >= 0,
              'speed: unchanged server/sql/ skips --only sql and second restart', w.out)

        # Changing server/sql/ triggers --only sql and systemctl restart again
        w.push('Add sql table', {'server/sql/chaos_speed_test.sql': '-- test table\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site')
        check(rc == 0 and 'RESULT ok' in w.out, 'speed: sql change apply ok', w.out)
        order = [w.pos('systemctl start chaos-server'), w.pos('install --only sql'), w.pos('systemctl restart chaos-server')]
        check(all(i >= 0 for i in order) and order == sorted(order),
              'speed: server/sql/ change runs start -> --only sql -> restart %r' % order, '\n'.join(w.calls))

        # a release that renames or retires spells changes only the SQL the spells step writes: it runs too, once
        for staging in ('1', '0'):
            w.push('Retire a spell', {'server/tools/renames.txt': '-- renames, staging %s\n' % staging})
            rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'CHAOS_STAGING': staging})
            order = [w.pos('systemctl start chaos-server'), w.pos('install --only sql'), w.pos('systemctl restart chaos-server')]
            check(rc == 0 and all(i >= 0 for i in order) and order == sorted(order),
                  'the spell renames changed (staging %s): --only sql runs %r' % (staging, order), w.out + '\n'.join(w.calls))
            w.push('Something else', {'server/tools/version.txt': 'after the renames, %s\n' % staging})
            rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra={'CHAOS_STAGING': staging})
            check(rc == 0 and w.pos('install --only sql') == -1, 'the spell renames did not change (staging %s): no --only sql' % staging, w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


def test_rust_services_sync():
    """O1305: chaos_kit_update.sh apply and rollback sync in-use Rust services (wsbridge-rs, clientservices-rs)
    to the exact release number; absent services are untouched; sync failures warn without failing the update."""
    w = World()
    try:
        sysd = os.path.join(w.root, 'sysd')
        os.makedirs(sysd)
        extra = {'CHAOS_SYSTEMD_DIR': sysd}

        # 1) Neither service installed: apply succeeds and does NOT invoke wsbridge or clientservices-impl
        w.release(47, 'engine 47\n')
        w.push('Release 47', {'server/tools/version.txt': 'v47\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra=extra)
        check(rc == 0 and 'RESULT ok' in w.out, 'rust sync (absent): apply ok', w.out)
        check(not any(c.startswith('ctl wsbridge') or c.startswith('ctl clientservices-impl') for c in w.calls),
              'rust sync (absent): must not touch absent Rust services', '\n'.join(w.calls))

        # 2) Both services in use: apply to 48 updates both to rel=48; rollback to 47 restores both to rel=47
        write(os.path.join(sysd, 'chaos-wsbridge.service'), '[Unit]\nDescription=wb\n')
        write(os.path.join(w.kit, 'bin', 'wsbridge-rs'), '#!/bin/sh\necho wb\n', 0o755)
        write(os.path.join(sysd, 'chaos-clientservices.service.d', '10-rust.conf'), '[Service]\nExecStart=/x\n')

        w.release(48, 'engine 48\n')
        w.push('Release 48', {'server/tools/version.txt': 'v48\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site', extra=extra)
        check(rc == 0 and 'RESULT ok' in w.out and w.state_value('installed_release') == '48',
              'rust sync (apply 48): ok', w.out)
        check('ctl wsbridge rebuild rel=48' in w.calls,
              'rust sync (apply 48): wsbridge synced to 48', '\n'.join(w.calls))
        check('ctl clientservices-impl rebuild rel=48' in w.calls,
              'rust sync (apply 48): clientservices-rs synced to 48', '\n'.join(w.calls))

        rc = w.run('rollback', extra=extra)
        check(rc == 0 and 'RESULT ok' in w.out and w.state_value('installed_release') == '47',
              'rust sync (rollback 47): ok', w.out)
        check('ctl wsbridge rebuild rel=47' in w.calls,
              'rust sync (rollback 47): wsbridge rolled back to 47', '\n'.join(w.calls))
        check('ctl clientservices-impl rebuild rel=47' in w.calls,
              'rust sync (rollback 47): clientservices-rs rolled back to 47', '\n'.join(w.calls))

        # 3) Sync failure during apply warns and keeps the server update green (RESULT warn, rc=3, installed_release=49)
        w.release(49, 'engine 49\n')
        w.push('Release 49', {'server/tools/version.txt': 'v49\n'})
        rc = w.run('apply', '--no-client', '--no-downloads', '--no-site',
                   extra=dict(extra, STUB_RS_FAIL='1'))
        check(rc == 3 and 'RESULT warn' in w.out and w.state_value('installed_release') == '49',
              'rust sync (failure): apply finishes with warn, does not fail or roll back', w.out)
        check('WARN: wsbridge-rs sync to winpkg-49 failed' in w.out
              and 'WARN: clientservices-rs sync to winpkg-49 failed' in w.out,
              'rust sync (failure): warnings logged for both services', w.out)
    finally:
        shutil.rmtree(w.root, ignore_errors=True)


# the test functions, the slowest first (test_flow ~9 s, test_staging, test_map, test_deployed ~6 s of ~33 s in all,
# 2026-12-18): each is a process of its own (every World is a temporary folder of its own), the output printed in this order
TESTS = ('test_flow', 'test_whole_release', 'test_downloads_together', 'test_staging', 'test_map', 'test_deployed', 'test_bot_changes_wait', 'test_at_save', 'test_speed_optimizations',
         'test_rust_services_sync', 'test_rollback_guard_builds', 'test_rejected', 'test_noisy_log', 'test_shallow', 'test_rates_tool')
TEST_TIMEOUT = 600  # seconds for one test function; a stuck one fails instead of hanging the run


def run_one(name, timeout=TEST_TIMEOUT):
    """`this file --one NAME`: (exit status, output). The output goes to a file, not a pipe: a process a test leaves
    behind would hold a pipe open. Past the timeout the test process is killed and the run gets a FAIL line"""
    with tempfile.TemporaryFile('w+') as out:
        try:
            code = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--one', name],
                                  stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            code = None
        out.seek(0)
        text = out.read()
    if code is None:
        text += '%sFAIL: %s: still running after %d s, killed\n' % ('' if not text or text.endswith('\n') else '\n',
                                                                    name, timeout)
        code = 1
    return code, text


def main(argv=()):
    argv = list(argv)
    if argv[:1] == ['--one']:
        if len(argv) != 2 or argv[1] not in TESTS:
            print('usage: chaos_kit_update_test.py [--one NAME], NAME one of: ' + ' '.join(TESTS))
            return 2
        globals()[argv[1]]()
        return 1 if FAILS else 0
    if argv:
        print('usage: chaos_kit_update_test.py [--one NAME]')
        return 2
    missing = sorted(n for n in globals() if n.startswith('test_') and n not in TESTS)
    check(not missing, 'every test function is in TESTS (else it never runs): %s' % ' '.join(missing))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(4, os.cpu_count() or 1)) as pool:
        jobs = [(name, pool.submit(run_one, name)) for name in TESTS]
        for name, job in jobs:
            code, out = job.result()
            sys.stdout.write(out)
            if code != 0:
                # an exception (its traceback is above) or the FAIL lines of the checks
                FAILS.extend([name] * max(1, sum(1 for line in out.splitlines() if line.startswith('FAIL: '))))
                print('%s: exit status %d' % (name, code))
    print('chaos_kit_update_test: %d failures' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
