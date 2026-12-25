#!/usr/bin/env python3
"""Failsafe of the live server (O830): the game comes back by itself whatever stops it. server/README.md "Failsafe (O830)".

chaos_watchdog.py runs `run()` first on every run of chaos-watchdog.timer (once a minute). What was already there stays:
chaos-server.service restarts a crash (Restart=always), chaos_crashlog.sh records it and alerts, the watchdog restarts a
hung engine. This adds, each part switched by /etc/chaos/failsafe.conf (KEY=VALUE lines, chaos-ctl.sh failsafe-set):

  db           the database unit (mariadb or mysql, the one installed) inactive or failed, or SELECT 1 failing twice in a
               row: restart the database (at most every 5 minutes). A game that spins against the dead database (systemd
               restarting it, or failed) is stopped and held; once SELECT 1 answers it is started again. A game that is up
               and answering is left alone (the engine reconnects). The hang restart waits while the database is down.
  companions   chaos-clientservices, chaos-wsbridge, chaos-cloudflared: when installed AND enabled but failed, or inactive
               after an unclean end (systemd Result is not "success": a clean stop by hand stays stopped), restart them;
               at most 3 times an hour and 5 minutes apart per unit.
  crashLoop    crashLoopCount (5) unclean stops (the crash records of chaos_crashlog.sh) within crashLoopMinutes (15):
               when an update was applied in the last 2 hours (chaos_update.sh state, status deployed) and autoRollback
               is on, `chaos_update.sh --rollback --now` in its own transient unit (the database is never touched by it).
               Never twice in a row: a second automatic rollback needs a newer update. Otherwise one loud alert per loop
               with the admin app path. While the database is down a crash loop never rolls back.
               On the Linux kit (--kit DIR) the crashes are the lines of DIR/crashes/crashes.log, the update state is
               chaos_kit_update.sh's (installed_at, prev_commit) and the rollback is its rollback (chaos-ctl.sh
               update-rollback --foreground). Its start-server.sh gives up after 5 crashes in a row and ends cleanly, so
               systemd leaves the unit stopped: that is a crash loop too, and without a rollback the unit is started
               again, at most once an hour, with the alert. A server stopped by hand stays stopped, and nothing is done
               while an update or a rollback runs. The unit is already stopped then, so a stop leaves no trace in
               systemd: the chaos-ctl.sh commands that need the server down touch failsafe.hold beside --state, and
               crashes older than that file start and roll back nothing.
  autoRollback on by default (owner 2026-12-02); failsafe-set autoRollback off turns it off.
  boot         once per boot (or the first run): every enabled chaos-* unit (timers; services that are not oneshot) and
               the database unit that is not active is started, and the run says which.
  disk         free space under diskMinFreeMB (1024) on the server folder, the log folder or the backup folder: compress
               the rotated console logs that are still plain (delaycompress leftovers) and run logrotate -f on the chaos
               logrotate file (at most once an hour), alert (at most every 6 hours). Nothing else is deleted: saves,
               backups and the database are never touched.

Every action goes to the watchdog log and to the state's action list (chaos-ctl.sh failsafe-status). Alerts go to
CHAOS_ALERT_WEBHOOK (the env file of the watchdog unit), in Portuguese.

usage: python3 -I server/tools/chaos_failsafe.py status [--conf F] [--state F] [paths]
       python3 -I server/tools/chaos_failsafe.py set KEY VALUE [--conf F]
       python3 -I server/tools/chaos_failsafe.py run [--dry-run] [--conf F] [--state F] [paths]
paths: --server DIR --log-dir DIR --backup-dir DIR --update-state FILE --repo DIR --logrotate FILE --unit UNIT --kit DIR
"""
import fcntl
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

DEFAULTS = {'db': 'on', 'companions': 'on', 'crashLoop': 'on', 'crashLoopCount': '5', 'crashLoopMinutes': '15',
            'autoRollback': 'on', 'boot': 'on', 'disk': 'on', 'diskMinFreeMB': '1024'}
SWITCHES = ('db', 'companions', 'crashLoop', 'autoRollback', 'boot', 'disk')
NUMBERS = {'crashLoopCount': (2, 50), 'crashLoopMinutes': (5, 240), 'diskMinFreeMB': (100, 1000000)}
COMPANIONS = ('chaos-clientservices', 'chaos-wsbridge', 'chaos-cloudflared')
DB_UNITS = ('mariadb', 'mysql')
DB_MISSES = 2                 # SELECT 1 failing this many runs in a row is a dead database
DB_RESTART_EVERY = 300
COMPANION_GAP = 300
COMPANION_PER_HOUR = 3
RECENT_UPDATE = 2 * 3600
DISK_ROTATE_EVERY = 3600
DISK_ALERT_EVERY = 6 * 3600
KEEP_ACTIONS = 30
KIT_GIVES_UP = 5              # start-server.sh of the Linux kit: 5 crashes in a row and it ends
KIT_START_EVERY = 3600
KIT_STOP_AFTER = 300          # it stops the kit's services and the database after its last line, then the unit is inactive
ROLLBACK_PATH = 'App admin: Comandos > Ações rápidas > Servidor > Versão do servidor > Mais > Voltar versão'
KIT_ROLLBACK_PATH = 'App admin: Painel > Atualizar servidor > Mais > Voltar à versão anterior'
PREFIX = 'Cinders of Chaos (failsafe): '
ROTATED_RE = re.compile(r'^[A-Za-z0-9_.-]+\.log-\d{8}(-\d+)?$')
CRASH_RE = re.compile(r'^crash-(\d{8}-\d{6})\.log$')
KIT_CRASH_RE = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (exit code |gave up )')

OPTS = {'--conf': '/etc/chaos/failsafe.conf', '--state': '/var/lib/chaos/watchdog.json', '--server': '/opt/chaos/server',
        '--log-dir': '/var/log/chaos', '--backup-dir': '', '--update-state': '/var/lib/chaos/deploy/state',
        '--repo': '/opt/chaos/repo', '--logrotate': '/etc/logrotate.d/chaos', '--unit': 'chaos-server',
        '--log': '', '--kit': ''}


# ------------------------------------------------------------------ settings and state
def load_conf(path):
    """The settings: DEFAULTS with the valid lines of the file on top (a bad line is ignored, never fatal)."""
    cfg = dict(DEFAULTS)
    try:
        with open(path, encoding='utf-8') as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, v = (s.strip() for s in line.split('=', 1))
                if valid(k, v):
                    cfg[k] = v
    except OSError:
        pass
    return cfg


def valid(key, value):
    if key in SWITCHES:
        return value in ('on', 'off')
    if key in NUMBERS:
        lo, hi = NUMBERS[key]
        return value.isdigit() and lo <= int(value) <= hi
    return False


def on(cfg, key):
    return cfg.get(key) == 'on'


def write_conf(path, key, value):
    """KEY=VALUE replaces the KEY line in place (comments and other lines kept) or is appended; atomic, mode 0644."""
    if not valid(key, value):
        raise ValueError('%s=%s' % (key, value))
    lines = []
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        lines = ['# Cinders of Chaos failsafe (O830): chaos-ctl.sh failsafe-set KEY VALUE; server/README.md "Failsafe (O830)"']
    out, done = [], False
    for line in lines:
        if re.match(r'^\s*' + re.escape(key) + r'\s*=', line):
            if not done:
                out.append('%s=%s' % (key, value))
                done = True
            continue
        out.append(line)
    if not done:
        out.append('%s=%s' % (key, value))
    d = os.path.dirname(path) or '.'
    os.makedirs(d, exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def load_all(path):
    try:
        with open(path) as f:
            st = json.load(f)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def save_all(path, st):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(st, f)
    os.replace(tmp, path)


def read_update_state(path):
    """chaos_update.sh's state file (KEY=VALUE, the last line of a key wins)."""
    out = {}
    try:
        with open(path, errors='replace') as f:
            for line in f:
                if '=' in line:
                    k, v = line.rstrip('\n').split('=', 1)
                    out[k] = v
    except OSError:
        pass
    return out


def last_update(opts):
    """(epoch, time as text, target) of the last installed update while it can be rolled back, else (None, '', '')."""
    upd = read_update_state(opts['--update-state'])
    if opts['--kit']:
        # chaos_kit_update.sh: `time` and `status` are those of the last run, also of one that installed nothing
        ok, text, target = upd.get('prev_commit'), upd.get('installed_at', ''), upd.get('target_commit', '')
    else:
        ok, text, target = upd.get('status') == 'deployed' and upd.get('previous'), upd.get('time', ''), upd.get('target', '')
    at = local_epoch(text) if ok else None
    return (at, text, target) if at is not None else (None, '', '')


def local_epoch(text):
    try:
        return time.mktime(time.strptime(text.strip(), '%Y-%m-%d %H:%M:%S'))
    except (ValueError, OverflowError):
        return None


# ------------------------------------------------------------------ the machine (fakes in chaos_failsafe_test.py)
class System:
    def __init__(self, env=None, dry=False):
        self.env = os.environ if env is None else env
        self.dry = dry

    def systemctl(self, *args):
        try:
            return subprocess.run(['systemctl'] + list(args), capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.SubprocessError):
            return ''

    def show(self, unit, *props):
        out = self.systemctl('show', unit, '-p', ','.join(props))
        return dict(line.split('=', 1) for line in out.splitlines() if '=' in line)

    def is_enabled(self, unit):
        return self.systemctl('is-enabled', unit).strip()

    def act(self, verb, unit):
        """systemctl VERB UNIT; start / stop / restart do not wait for the job (the next run looks again)."""
        if self.dry:
            print('dry run: would run systemctl %s %s' % (verb, unit))
            return
        args = [verb, '--no-block', unit] if verb in ('start', 'stop', 'restart') else [verb, unit]
        self.systemctl(*args)

    def enabled_units(self):
        out = self.systemctl('list-unit-files', 'chaos-*', '--state=enabled', '--no-legend', '--plain')
        return [line.split()[0] for line in out.splitlines() if line.strip()]

    def db_ping(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import chaos_health  # the same SELECT 1 as the health alerts (password in a 0600 file, never on a command line)
        return chaos_health.System(self.env).db_ping()[0]

    def boot_id(self):
        try:
            with open('/proc/sys/kernel/random/boot_id') as f:
                return f.read().strip()
        except OSError:
            return ''

    def disk_free(self, path):
        try:
            return shutil.disk_usage(path).free, os.stat(path).st_dev
        except OSError:
            return None

    def crash_times(self, folder):
        out = []
        try:
            names = os.listdir(folder)
        except OSError:
            return out
        for n in names:
            m = CRASH_RE.match(n)
            if m:
                try:
                    out.append(time.mktime(time.strptime(m.group(1), '%Y%m%d-%H%M%S')))
                except (ValueError, OverflowError):
                    pass
        return out

    def kit_crashes(self, kit):
        """(crash times, the time start-server.sh gave up or None) from the kit's crashes/crashes.log: one line a crash,
        and one when it gave up, which counts only as the last line (a later crash means it was started again)."""
        out, gave_up = [], None
        try:
            with open(os.path.join(kit, 'crashes', 'crashes.log'), 'rb') as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 65536))
                lines = f.read().decode('utf-8', 'replace').splitlines()
        except OSError:
            return out, gave_up
        for line in lines:
            m = KIT_CRASH_RE.match(line)
            t = local_epoch(m.group(1)) if m else None
            if t is None:
                continue
            if m.group(2).startswith('gave'):
                gave_up = t
            else:
                out.append(t)
                gave_up = None
        return out, gave_up

    def stopped_at(self, unit):
        """When the unit went inactive, or None (it never did since the boot)."""
        try:
            us = int(self.show(unit, 'InactiveEnterTimestampMonotonic').get('InactiveEnterTimestampMonotonic', '0'))
        except ValueError:
            return None
        return time.time() - time.clock_gettime(time.CLOCK_MONOTONIC) + us / 1e6 if us else None

    def update_running(self, state):
        """An apply or a rollback of chaos_kit_update.sh holds the lock beside its state file."""
        try:
            with open(os.path.join(os.path.dirname(state), '.lock')) as f:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except OSError:
            pass
        return False

    def held_at(self, state):
        """When chaos-ctl.sh last stopped the server or began work on it (failsafe.hold beside the state file), else 0."""
        try:
            return os.stat(os.path.join(os.path.dirname(state), 'failsafe.hold')).st_mtime
        except OSError:
            return 0

    def rollback_kit(self, repo):
        """chaos_kit_update.sh rollback with the settings of the machine (chaos-ctl.sh reads /etc/chaos/ctl.conf and
        writes the update log), in a transient unit of its own as below."""
        return self.transient([os.path.join(repo, 'server', 'deploy', 'chaos-ctl.sh'), 'update-rollback', '--foreground'])

    def rollback(self, repo, server, ulog):
        """chaos_update.sh --rollback --now in a transient unit of its own: the watchdog run ends long before it does and
        must not take it down, and the update script stops the watchdog timer while it works."""
        return self.transient(['-p', 'StandardOutput=append:' + ulog, '-p', 'StandardError=append:' + ulog,
                               os.path.join(repo, 'server', 'deploy', 'chaos_update.sh'), '--repo', repo, '--server', server,
                               '--rollback', '--now', '--yes'])

    def transient(self, args):
        cmd = ['systemd-run', '--unit=chaos-failsafe-rollback-%d' % int(time.time()), '--collect', '--no-block'] + args
        if self.dry:
            print('dry run: would run ' + ' '.join(cmd))
            return True
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=60).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def logrotate(self, conf):
        if self.dry:
            print('dry run: would run logrotate -f ' + conf)
            return True
        try:
            return subprocess.run(['logrotate', '-f', conf], capture_output=True, text=True, timeout=600).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def compress_rotated(self, folder):
        """gzip the rotated logs still plain (NAME.log-YYYYMMDD): the .gz is written and synced first, the plain copy goes
        only after that. Never the live log, never anything else."""
        done = []
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            return done
        for n in names:
            src = os.path.join(folder, n)
            if not ROTATED_RE.match(n) or not os.path.isfile(src) or os.path.islink(src) or os.path.exists(src + '.gz'):
                continue
            if self.dry:
                print('dry run: would compress ' + src)
                continue
            tmp = src + '.gz.tmp'
            try:
                with open(src, 'rb') as fi, gzip.open(tmp, 'wb') as fo:
                    shutil.copyfileobj(fi, fo)
                with open(tmp, 'rb') as f:
                    os.fsync(f.fileno())
                os.replace(tmp, src + '.gz')
                os.unlink(src)
                done.append(n)
            except OSError:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
        return done

    def post(self, text):
        url = (self.env.get('CHAOS_ALERT_WEBHOOK') or '').strip()
        if not url:
            print('alert (no CHAOS_ALERT_WEBHOOK set): ' + text)
            return False
        if self.dry:
            print('dry run: would post ' + text)
            return True
        body = json.dumps({'content': (PREFIX + text)[:1900]}).encode()
        req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json',
                                                              'User-Agent': 'chaos-failsafe/1'})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return 200 <= r.status < 300
        except OSError:
            return False

    def log(self, path, text):
        line = time.strftime('%Y-%m-%d %H:%M:%S') + ' failsafe: ' + text
        print(line)
        if path and not self.dry:
            try:
                with open(path, 'a') as f:
                    f.write(line + '\n')
            except OSError:
                pass


# ------------------------------------------------------------------ one run
class Run:
    def __init__(self, sysm, cfg, st, opts, now):
        self.sys, self.cfg, self.st, self.opts, self.now = sysm, cfg, st, opts, now
        self.alerts = []

    def note(self, text, alert=False):
        acts = self.st.setdefault('actions', [])
        acts.append([time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.now)), text])
        del acts[:-KEEP_ACTIONS]
        self.sys.log(self.opts['--log'], text)
        if alert:
            self.alerts.append(text)

    def state(self, unit):
        p = self.sys.show(unit, 'LoadState', 'ActiveState', 'SubState', 'Type')
        return p.get('LoadState', ''), p.get('ActiveState', ''), p.get('SubState', ''), p.get('Type', '')

    def db_unit(self):
        for u in DB_UNITS:
            if self.state(u)[0] == 'loaded':
                return u
        return ''

    # -- 1. the database
    def db(self):
        """True when the game may be (re)started now: the database answers, or there is none to watch."""
        st, game = self.st, self.opts['--unit']
        unit = self.db_unit() if on(self.cfg, 'db') else ''
        st['db_unit'] = unit
        if not unit:
            st['db_misses'] = 0
            st['db_last'] = 'unknown'
            self.release(game, 'database watch off or no database unit here')
            return True
        load, active, sub, _ = self.state(unit)
        if active in ('activating', 'reloading', 'deactivating'):
            st['db_last'] = active
            return False
        if active == 'active':
            ok = self.sys.db_ping()
            st['db_misses'] = 0 if ok else int(st.get('db_misses', 0)) + 1
        else:
            ok = False
            st['db_misses'] = DB_MISSES
        st['db_last'] = 'yes' if ok else 'no'
        if ok:
            self.release(game, 'the database answers again')
            return True
        if st['db_misses'] < DB_MISSES:
            return False
        if self.now - float(st.get('db_restart_at', 0)) >= DB_RESTART_EVERY:
            if active == 'failed':
                self.sys.act('reset-failed', unit)
            self.sys.act('restart', unit)
            st['db_restart_at'] = self.now
            why = 'unit %s' % (active or 'unknown') if active != 'active' else 'SELECT 1 sem resposta %d vezes' % st['db_misses']
            self.note('banco de dados fora do ar (%s): reiniciando %s' % (why, unit), alert=True)
        _, gactive, gsub, _ = self.state(game)
        if not st.get('held_for_db') and (gactive == 'failed' or gsub == 'auto-restart' or gactive == 'activating'):
            self.sys.act('stop', game)
            st['held_for_db'] = True
            self.note('jogo parado (%s/%s) até o banco responder: sem reinícios em vão' % (gactive, gsub))
        return False

    def release(self, game, why):
        if self.st.get('held_for_db'):
            self.st['held_for_db'] = False
            self.sys.act('start', game)
            self.note('%s: iniciando %s' % (why, game), alert=True)

    # -- 2. companion units
    def companions(self):
        if not on(self.cfg, 'companions'):
            return
        book = self.st.setdefault('companions', {})
        limited = self.st.setdefault('companion_limited', {})
        for u in COMPANIONS:
            load, active, sub, _ = self.state(u)
            if load != 'loaded' or self.sys.is_enabled(u) != 'enabled':
                continue
            if active not in ('inactive', 'failed'):
                limited.pop(u, None)
                continue
            if active == 'inactive' and self.sys.show(u, 'Result').get('Result', '') in ('success', ''):
                continue  # a clean stop (systemctl stop, the admin app's service button) is the owner's choice
            times = [t for t in book.get(u, []) if self.now - t < 3600]
            if len(times) >= COMPANION_PER_HOUR or (times and self.now - max(times) < COMPANION_GAP):
                if not limited.get(u):
                    limited[u] = True
                    self.note('%s continua %s: limite de reinícios (3 por hora, 5 min entre eles), espera' % (u, active),
                              alert=True)
                book[u] = times
                continue
            if active == 'failed':
                self.sys.act('reset-failed', u)
            self.sys.act('restart', u)
            times.append(self.now)
            book[u] = times
            self.note('%s estava %s: reiniciado' % (u, active))

    # -- 3. crash loop
    def crash_loop(self, db_ok):
        st, cfg = self.st, self.cfg
        if not on(cfg, 'crashLoop'):
            st['crash_count'] = 0
            return
        limit, window = int(cfg['crashLoopCount']), int(cfg['crashLoopMinutes']) * 60
        kit = self.opts['--kit']
        every, down = crash_records(self.sys, self.opts), self.kit_gave_up()
        crashes = [t for t in every if t >= self.now - window]
        st['crash_count'] = len(crashes)
        if len(crashes) < limit and not down:
            st['loop_alerted'] = False
            return
        if kit and every and self.sys.held_at(self.opts['--state']) >= every[-1]:
            return  # stopped or worked on by the owner since the last crash: it stays as they left it
        if kit and self.sys.update_running(self.opts['--update-state']):
            return  # the updater starts the server, checks it and rolls back by itself
        fell = 'caiu %d vezes em %d min' % (len(crashes), window // 60)
        if down:
            fell = 'caiu %d vezes seguidas e ficou parado (o start-server.sh do kit desistiu)' % KIT_GIVES_UP
            crashes, limit = every[-KIT_GIVES_UP:], min(limit, KIT_GIVES_UP)
        if not db_ok:
            if not st.get('loop_alerted'):
                st['loop_alerted'] = True
                self.note('o jogo caiu %d vezes em %d min com o banco fora do ar: sem voltar versão' % (len(crashes), window // 60),
                          alert=True)
            return
        way = KIT_ROLLBACK_PATH if kit else ROLLBACK_PATH
        ut, when, target = last_update(self.opts)
        recent = ut is not None and self.now - ut <= RECENT_UPDATE
        since_update = [t for t in crashes if ut is not None and t >= ut]
        if recent and len(since_update) >= limit and on(cfg, 'autoRollback'):
            last = float(st.get('auto_rollback_at', 0))
            if last and ut <= last:
                again = self.start_kit() if down else ''
                if again or not st.get('loop_alerted'):
                    st['loop_alerted'] = True
                    self.note('o jogo continua caindo (%s) e já houve uma volta automática: nenhuma outra. '
                              'Veja o log.%s %s' % (fell, again, way), alert=True)
                return
            if kit:
                ok = self.sys.rollback_kit(self.opts['--repo'])
            else:
                ok = self.sys.rollback(self.opts['--repo'], self.opts['--server'],
                                       os.path.join(self.opts['--log-dir'], 'update.log'))
            st['auto_rollback_at'] = self.now
            st['auto_rollback_from'] = target
            st['loop_alerted'] = True
            again = self.start_kit() if down and not ok else ''
            self.note('o jogo %s depois da atualização de %s: %s (o banco não é mexido; '
                      'log: chaos-ctl.sh update-log)%s' % (fell, when,
                                                         'voltando à versão anterior' if ok else 'a volta automática NÃO começou',
                                                         again), alert=True)
            return
        again = self.start_kit() if down else ''
        if again or not st.get('loop_alerted'):
            st['loop_alerted'] = True
            if recent and not on(cfg, 'autoRollback'):
                tail = ('volta automática desligada: se foi a atualização de %s, volte a versão. %s '
                        '(ou: sudo %s/server/deploy/chaos-ctl.sh %s)'
                        % (when, way, self.opts['--repo'], 'update-rollback' if kit else 'rollback now'))
            elif recent:
                tail = ('nem todas as quedas são depois da atualização de %s: sem volta automática. Se foi ela, volte a versão. %s'
                        % (when, way))
            else:
                tail = 'nenhuma atualização nas últimas 2 horas: veja os registros em %s.' % (
                    os.path.join(kit, 'crashes', 'crashes.log') if kit else '/var/log/chaos/crashes')
            self.note('ATENÇÃO: o jogo %s. %s%s' % (fell, tail, again), alert=True)

    def kit_gave_up(self):
        """The kit's start-server.sh gave up and the unit is stopped since then (a later stop by hand is the owner's)."""
        if not self.opts['--kit']:
            return False
        gave_up = self.sys.kit_crashes(self.opts['--kit'])[1]
        if gave_up is None or self.state(self.opts['--unit'])[1] not in ('inactive', 'failed'):
            return False
        stopped = self.sys.stopped_at(self.opts['--unit'])
        return stopped is not None and -5 <= stopped - gave_up <= KIT_STOP_AFTER

    def start_kit(self):
        """Start the unit the kit gave up on, at most once an hour; what the alert says about it."""
        if self.now - float(self.st.get('kit_start_at', 0)) < KIT_START_EVERY:
            return ''
        self.st['kit_start_at'] = self.now
        self.sys.act('start', self.opts['--unit'])
        return ' O jogo foi iniciado de novo (no máximo uma vez por hora).'

    # -- 4. boot
    def boot(self, db_ok):
        bid = self.sys.boot_id()
        if self.st.get('boot_id') == bid and bid:
            return
        self.st['boot_id'] = bid
        if not on(self.cfg, 'boot'):
            return
        self.st['boot_check_at'] = self.now
        names = list(self.sys.enabled_units())
        dbu = self.db_unit()
        if dbu and self.sys.is_enabled(dbu) == 'enabled':
            names.insert(0, dbu + '.service')
        started, skipped = [], []
        for n in names:
            if '@' in n or not (n.endswith('.service') or n.endswith('.timer')):
                continue
            load, active, sub, kind = self.state(n)
            if load != 'loaded' or active in ('active', 'activating', 'reloading'):
                continue
            if n.endswith('.service') and kind == 'oneshot':
                continue
            if n[:-len('.service')] == self.opts['--unit'] and not db_ok:
                skipped.append(n)
                continue
            if active == 'failed':
                self.sys.act('reset-failed', n)
            self.sys.act('start', n)
            started.append(n)
        if started:
            self.note('depois do boot, iniciadas as unidades ligadas que estavam paradas: ' + ', '.join(started), alert=True)
        else:
            self.note('conferência do boot: todas as unidades ligadas estão no ar'
                      + (' (o jogo espera o banco)' if skipped else ''))

    # -- 5. disk
    def disk(self):
        if not on(self.cfg, 'disk'):
            self.st['disk_low'] = ''
            return
        limit = int(self.cfg['diskMinFreeMB']) * 1024 * 1024
        low, seen = [], set()
        for p in disk_paths(self.opts):
            r = self.sys.disk_free(p)
            if r is None or r[1] in seen:
                continue
            seen.add(r[1])
            if r[0] < limit:
                low.append('%s %d MB' % (p, r[0] // (1024 * 1024)))
        self.st['disk_low'] = ', '.join(low)
        if not low:
            return
        if self.now - float(self.st.get('disk_rotate_at', 0)) >= DISK_ROTATE_EVERY:
            self.st['disk_rotate_at'] = self.now
            gz = self.sys.compress_rotated(self.opts['--log-dir'])
            ok = self.sys.logrotate(self.opts['--logrotate'])
            self.note('pouco disco (%s): %d log(s) girado(s) compactado(s), logrotate -f %s'
                      % (', '.join(low), len(gz), 'ok' if ok else 'falhou'))
        if self.now - float(self.st.get('disk_alert_at', 0)) >= DISK_ALERT_EVERY:
            self.st['disk_alert_at'] = self.now
            self.note('pouco disco livre: %s (mínimo %s MB). Os logs foram compactados; saves, backups e o banco não são '
                      'apagados. Libere espaço: app admin, Comandos > Ações rápidas > Sistema (VPS) > Saúde e espaço > '
                      'Limpar sobras' % (', '.join(low), self.cfg['diskMinFreeMB']), alert=True)


def crash_records(sysm, opts):
    """The times of the unclean stops: the records of chaos_crashlog.sh and, on the Linux kit, the lines of its own file."""
    out = list(sysm.crash_times(os.path.join(opts['--log-dir'], 'crashes')))
    if opts['--kit']:
        out += sysm.kit_crashes(opts['--kit'])[0]
    return sorted(out)


def disk_paths(opts):
    out = []
    for p in (opts['--server'], opts['--log-dir'], opts['--backup-dir'] or os.environ.get('CHAOS_BACKUP_DIR', '')
              or '/var/backups/chaos'):
        if p and os.path.isdir(p) and p not in out:
            out.append(p)
    return out


def guarded(sysm, opts, name, fn, default=None):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 - the watchdog must keep running whatever one part does
        sysm.log(opts['--log'], 'part %s failed: %s: %s' % (name, type(e).__name__, e))
        return default


def run(sysm, cfg, st, opts, now=None):
    """One failsafe pass. Returns (state, game_ok): game_ok False means the database is down or not sure yet, so the
    hang watchdog must not restart the game this run. Each part is guarded: one that fails never stops the others."""
    r = Run(sysm, cfg, st, opts, time.time() if now is None else now)
    db_ok = guarded(sysm, opts, 'db', r.db, True)
    guarded(sysm, opts, 'boot', lambda: r.boot(db_ok))
    guarded(sysm, opts, 'companions', r.companions)
    guarded(sysm, opts, 'crashLoop', lambda: r.crash_loop(db_ok))
    guarded(sysm, opts, 'disk', r.disk)
    st['last_run'] = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(r.now))
    for a in r.alerts:
        sysm.post(a)
    return st, db_ok


def status_lines(sysm, cfg, st, opts):
    out = ['failsafe=' + ('on' if any(on(cfg, k) for k in SWITCHES if k != 'autoRollback') else 'off')]
    for k in ('db', 'companions', 'crashLoop', 'autoRollback', 'boot', 'disk'):
        out.append('%s=%s' % (k, cfg[k]))
    out.append('crash_limit=%s' % cfg['crashLoopCount'])
    out.append('crash_minutes=%s' % cfg['crashLoopMinutes'])
    now = time.time()
    window = int(cfg['crashLoopMinutes']) * 60
    out.append('crashes_window=%d' % len([t for t in crash_records(sysm, opts) if t >= now - window]))
    upd = read_update_state(opts['--update-state'])
    ut = last_update(opts)[0]
    out.append('update_recent=' + ('yes' if ut is not None and now - ut <= RECENT_UPDATE else 'no'))
    out.append('update_time=' + upd.get('installed_at' if opts['--kit'] else 'time', ''))
    out.append('kit=' + opts['--kit'])
    out.append('last_auto_rollback=' + (time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(float(st['auto_rollback_at'])))
                                        if st.get('auto_rollback_at') else 'never'))
    dbu = ''
    for u in DB_UNITS:
        if sysm.show(u, 'LoadState').get('LoadState') == 'loaded':
            dbu = u
            break
    out.append('db_unit=' + (dbu or 'none'))
    out.append('db_state=' + (sysm.show(dbu, 'ActiveState').get('ActiveState', '') if dbu else 'none'))
    out.append('db_answers=' + str(st.get('db_last', 'unknown')))
    out.append('held_for_db=' + ('yes' if st.get('held_for_db') else 'no'))
    for u in COMPANIONS:
        p = sysm.show(u, 'LoadState', 'ActiveState')
        if p.get('LoadState') != 'loaded':
            v = 'not-installed'
        else:
            v = '%s,%s' % (p.get('ActiveState', ''), sysm.is_enabled(u) or 'unknown')
        out.append('%s=%s' % (u, v))
    for i, p in enumerate(disk_paths(opts), 1):
        r = sysm.disk_free(p)
        out.append('disk_%d=%s %s' % (i, p, ('%d MB' % (r[0] // (1024 * 1024))) if r else 'unknown'))
    out.append('disk_low=' + str(st.get('disk_low', '')))
    out.append('watchdog_timer=%s,%s' % (sysm.is_enabled('chaos-watchdog.timer') or 'unknown',
                                         sysm.show('chaos-watchdog.timer', 'ActiveState').get('ActiveState', '') or 'unknown'))
    out.append('last_run=' + str(st.get('last_run', 'never')))
    out.append('boot_check=' + str(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(float(st['boot_check_at'])))
                                   if st.get('boot_check_at') else 'never'))
    acts = st.get('actions', [])[-10:]
    out.append('actions=%d' % len(acts))
    for i, a in enumerate(reversed(acts), 1):
        out.append('action_%d=%s %s' % (i, a[0], a[1]))
    return out


def parse(argv):
    opts = dict(OPTS)
    rest, dry = [], False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--dry-run':
            dry = True
        elif a in opts and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 1
        elif a.startswith('--'):
            return None, None, None
        else:
            rest.append(a)
        i += 1
    if not opts['--log']:
        opts['--log'] = os.path.join(opts['--log-dir'], 'crashes', 'watchdog.log')
    return opts, rest, dry


def main(argv, sysm=None):
    opts, rest, dry = parse(argv)
    if opts is None or not rest:
        print(__doc__)
        return 2
    cmd = rest[0]
    if cmd == 'set':
        if len(rest) != 3 or not valid(rest[1], rest[2]):
            print('failsafe-set KEY VALUE: KEY one of %s (on | off) or %s' % (', '.join(SWITCHES), ', '.join(
                '%s (%d-%d)' % (k, v[0], v[1]) for k, v in NUMBERS.items())), file=sys.stderr)
            return 2
        write_conf(opts['--conf'], rest[1], rest[2])
        print('%s=%s' % (rest[1], rest[2]))
        print('conf=' + opts['--conf'])
        return 0
    sysm = sysm or System(dry=dry)
    cfg = load_conf(opts['--conf'])
    st = load_all(opts['--state'])
    if cmd == 'status' and len(rest) == 1:
        print('\n'.join(status_lines(sysm, cfg, st, opts)))
        return 0
    if cmd == 'run' and len(rest) == 1:
        st, _ = run(sysm, cfg, st, opts)
        if not dry:
            save_all(opts['--state'], st)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
