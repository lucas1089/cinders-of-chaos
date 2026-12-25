#!/usr/bin/env python3
"""Tests for chaos_failsafe.py (O830) and its wiring in chaos_watchdog.py, with fakes for systemctl, the database probe,
the update state, the crash records and df: the database down (restarted before the game, the game held and started
again once SELECT 1 answers, the hang check paused), the companion units (installed and enabled only, rate limit), the
crash loop (with and without a recent update, autoRollback on / off, never twice in a row, never while the database is
down), the same on the Linux kit (the crash lines of the real start-server.sh, which gives up after 5 and leaves the unit
stopped: chaos_kit_update.sh's rollback, else a start once an hour, always an alert), the boot check, the disk guard
(compresses rotated logs, runs logrotate, never deletes a save, a backup or the database), the settings file, the status
lines, a part that throws.
Run: python3 -I server/tools/chaos_failsafe_test.py"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chaos_failsafe as F  # noqa: E402
import chaos_watchdog as W  # noqa: E402

checks = 0


def ok(cond, what):
    global checks
    checks += 1
    if not cond:
        print('FAIL: ' + what)
        sys.exit(1)


class Fake:
    """systemctl, the database, the disk, the crash records, the rollback and the webhook of one machine."""

    def __init__(self):
        self.units = {}
        self.calls = []
        self.pings = []
        self.posts = []
        self.crashes = []
        self.bid = 'boot-1'
        self.free = {}
        self.rollbacks = []
        self.stopped = None
        self.updating = False
        self.hold = 0
        self.rotations = 0
        self.compressions = 0
        self.logs = []

    def unit(self, name, active='active', sub='running', kind='simple', enabled='enabled', load='loaded'):
        self.units[name] = {'LoadState': load, 'ActiveState': active, 'SubState': sub, 'Type': kind, 'enabled': enabled,
                            'Result': 'success'}

    @staticmethod
    def key(u):
        return u[:-len('.service')] if u.endswith('.service') else u

    def show(self, unit, *props):
        u = self.units.get(self.key(unit))
        if u is None:
            return {'LoadState': 'not-found', 'ActiveState': 'inactive', 'SubState': 'dead', 'Type': ''}
        return {p: u[p] for p in props if p in u}

    def is_enabled(self, unit):
        u = self.units.get(self.key(unit))
        return u['enabled'] if u else ''

    def act(self, verb, unit):
        self.calls.append('%s %s' % (verb, unit))
        u = self.units.get(self.key(unit))
        if u is None:
            return
        if verb in ('start', 'restart'):
            u['ActiveState'], u['SubState'] = 'active', 'running'
        elif verb == 'stop':
            u['ActiveState'], u['SubState'] = 'inactive', 'dead'

    def enabled_units(self):
        return [n + ('' if n.endswith('.timer') else '.service') for n, u in self.units.items()
                if n.startswith('chaos-') and u['enabled'] == 'enabled']

    def db_ping(self):
        return self.pings.pop(0) if self.pings else True

    def boot_id(self):
        return self.bid

    def disk_free(self, path):
        return self.free.get(path, 50 * 1024 ** 3), hash(path)

    def crash_times(self, folder):
        return list(self.crashes)

    def rollback(self, repo, server, ulog):
        self.rollbacks.append((repo, server, ulog))
        return True

    def rollback_kit(self, repo):
        self.rollbacks.append(('kit', repo))
        return True

    def kit_crashes(self, kit):
        return F.System(env={}).kit_crashes(kit)

    def stopped_at(self, unit):
        return self.stopped

    def held_at(self, state):
        return self.hold

    def update_running(self, state):
        return self.updating

    def logrotate(self, conf):
        self.rotations += 1
        return True

    def compress_rotated(self, folder):
        self.compressions += 1
        return ['server.log-20261130']

    def post(self, text):
        self.posts.append(text)
        return True

    def log(self, path, text):
        self.logs.append(text)


def machine():
    m = Fake()
    m.unit('chaos-server')
    m.unit('mariadb')
    m.unit('chaos-clientservices')
    m.unit('chaos-watchdog.timer', kind='')
    m.unit('chaos-backup.service', active='inactive', sub='dead', kind='oneshot')
    return m


def opts(tmp, **kw):
    o = dict(F.OPTS)
    for d in ('server', 'logs', 'backups'):
        os.makedirs(os.path.join(tmp, d), exist_ok=True)
    o.update({'--server': os.path.join(tmp, 'server'), '--log-dir': os.path.join(tmp, 'logs'),
              '--backup-dir': os.path.join(tmp, 'backups'), '--update-state': os.path.join(tmp, 'deploy-state'),
              '--conf': os.path.join(tmp, 'failsafe.conf'), '--log': os.path.join(tmp, 'logs', 'watchdog.log'),
              '--repo': '/opt/chaos/repo'})
    o.update(kw)
    return o


def cfg(**kw):
    c = dict(F.DEFAULTS)
    c.update(kw)
    return c


def stamp(t):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t))


def write_update(path, t, status='deployed', previous='abc123'):
    with open(path, 'w') as f:
        f.write('deployed=def456\nprevious=%s\ntarget=def456\nstatus=%s\ntime=%s\n' % (previous, status, stamp(t)))


NOW = time.mktime(time.strptime('2026-12-01 12:00:00', '%Y-%m-%d %H:%M:%S'))

with tempfile.TemporaryDirectory() as tmp:
    o = opts(tmp)

    # ---- settings
    c = F.load_conf(o['--conf'])
    ok(c == F.DEFAULTS and c['autoRollback'] == 'on' and c['db'] == 'on', 'no file: the defaults, autoRollback on (owner 2026-12-02)')
    with open(o['--conf'], 'w') as f:
        f.write('# mine\nautoRollback=on\ndb=maybe\ncrashLoopCount=1\nrm -rf /=on\ndisk = off\n')
    c = F.load_conf(o['--conf'])
    ok(c['autoRollback'] == 'on' and c['db'] == 'on' and c['crashLoopCount'] == '5' and c['disk'] == 'off',
       'valid lines read, bad values and unknown keys ignored: %r' % c)
    F.write_conf(o['--conf'], 'autoRollback', 'off')
    text = open(o['--conf']).read()
    ok('autoRollback=off' in text and 'autoRollback=on' not in text and '# mine' in text and 'disk = off' in text,
       'set replaces the line in place and keeps the rest')
    F.write_conf(o['--conf'], 'crashLoopMinutes', '30')
    ok(F.load_conf(o['--conf'])['crashLoopMinutes'] == '30', 'set appends a new key')
    for k, v in (('autoRollback', 'yes'), ('crashLoopCount', '1'), ('crashLoopCount', '5;rm'), ('nope', 'on')):
        try:
            F.write_conf(o['--conf'], k, v)
            ok(False, 'set refuses %s=%s' % (k, v))
        except ValueError:
            ok(True, 'set refuses %s=%s' % (k, v))
    os.remove(o['--conf'])

    # ---- 1. the database
    m = machine()
    m.units['mariadb'].update(ActiveState='failed', SubState='failed')
    m.units['chaos-server'].update(ActiveState='activating', SubState='auto-restart')
    st, game_ok = F.run(m, cfg(), {}, o, NOW)
    ok(not game_ok, 'database unit failed: the game may not be restarted')
    ok(m.calls[:3] == ['reset-failed mariadb', 'restart mariadb', 'stop chaos-server'],
       'database failed: reset, restart the database first, then hold the spinning game: %r' % m.calls)
    ok(st['held_for_db'] and any('reiniciando mariadb' in p for p in m.posts), 'held and alerted')
    m.calls.clear()
    m.units['mariadb'].update(ActiveState='inactive')   # restarted but not up yet
    st, game_ok = F.run(m, cfg(), st, o, NOW + 60)
    ok(not game_ok and 'restart mariadb' not in m.calls and 'start chaos-server' not in m.calls,
       'a minute later: no second database restart (5 min apart), the game stays held: %r' % m.calls)
    st, game_ok = F.run(m, cfg(), st, o, NOW + 360)
    ok('restart mariadb' in m.calls and 'start chaos-server' not in m.calls, 'after 5 min: one more database restart')
    m.calls.clear()
    m.pings = [True]
    st, game_ok = F.run(m, cfg(), st, o, NOW + 420)
    ok(game_ok and m.calls == ['start chaos-server'] and not st['held_for_db'],
       'database answers: the game is started again: %r' % m.calls)
    # SELECT 1 failing: once is not enough, twice is
    m = machine()
    m.pings = [False]
    st, game_ok = F.run(m, cfg(), {}, o, NOW)
    ok(not game_ok and m.calls == [] and st['db_misses'] == 1, 'one SELECT 1 miss: wait, nothing restarted')
    m.pings = [False]
    st, game_ok = F.run(m, cfg(), st, o, NOW + 60)
    ok(m.calls == ['restart mariadb'], 'second miss in a row: restart the database; an answering game is left alone: %r' % m.calls)
    m.pings = [True]
    st, game_ok = F.run(m, cfg(), st, o, NOW + 120)
    ok(game_ok and st['db_misses'] == 0 and 'start chaos-server' not in m.calls, 'answers again: count reset, no game start (not held)')
    # db off: never touched, and a held game is released
    m = machine()
    m.units['mariadb'].update(ActiveState='failed')
    st, game_ok = F.run(m, cfg(db='off'), {'held_for_db': True, 'boot_id': 'boot-1'}, o, NOW)
    ok(game_ok and m.calls == ['start chaos-server'], 'db watch off: no database restart, the held game is started: %r' % m.calls)
    # mysql instead of mariadb
    m = machine()
    del m.units['mariadb']
    m.unit('mysql', active='inactive', sub='dead')
    st, _ = F.run(m, cfg(), {}, o, NOW)
    ok('restart mysql' in m.calls and st['db_unit'] == 'mysql', 'the mysql unit when that one is installed')

    # ---- the watchdog pauses the hang check while the database is down, and keeps the failsafe state
    sp = os.path.join(tmp, 'watchdog.json')
    with open(sp, 'w') as f:
        json.dump({'misses': 2, 'held_for_db': True, 'actions': [['x', 'y']]}, f)
    W.unit_uptime = lambda unit: 9999
    W.failsafe_pass = lambda full, opts, dry: (full, False)
    asked = []
    W.ask_status = lambda *a: asked.append(1) or False
    W.main(['--state', sp, '--log', os.path.join(tmp, 'logs', 'crashes', 'watchdog.log')])
    full = json.load(open(sp))
    ok(not asked and full['misses'] == 0 and full['held_for_db'] and full['actions'] == [['x', 'y']],
       'database down: no status probe, no hang restart, the failsafe keys survive: %r' % full)

    def boom(*a, **k):
        raise RuntimeError('bug')
    import importlib
    W2 = importlib.reload(W)
    F.run, real_run = boom, F.run
    full, game_ok = W2.failsafe_pass({'misses': 1}, {'--conf': '/nonexistent', '--unit': 'chaos-server', '--repo': '/r',
                                                     '--server': '/s', '--log': os.path.join(tmp, 'wd.log'), '--state': os.path.join(tmp, 'w.json')}, True)
    F.run = real_run
    ok(game_ok and full == {'misses': 1}, 'a failsafe that throws never stops the hang watchdog')
    ok('failsafe pass failed' in open(os.path.join(tmp, 'wd.log')).read(), 'and it is logged')
    # a part that throws never stops the other parts
    m = machine()
    m.crash_times = boom
    m.units['chaos-clientservices'].update(ActiveState='failed')
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok('restart chaos-clientservices' in m.calls and any('crashLoop failed' in x for x in m.logs),
       'crash part throws: logged, the companions still run')

    # ---- 2. companion units
    m = machine()
    m.unit('chaos-wsbridge', active='failed', sub='failed')
    m.unit('chaos-cloudflared', active='inactive', sub='dead', enabled='disabled')
    m.units['chaos-clientservices'].update(ActiveState='inactive', Result='exit-code')
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok(m.calls == ['restart chaos-clientservices', 'reset-failed chaos-wsbridge', 'restart chaos-wsbridge'],
       'inactive (unclean) / failed enabled companions restarted; a disabled one (cloudflared) left alone: %r' % m.calls)
    m2 = machine()
    m2.units['chaos-clientservices'].update(ActiveState='inactive', Result='success')
    F.run(m2, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok(m2.calls == [], 'a companion stopped cleanly by hand stays stopped: %r' % m2.calls)
    ok(any('chaos-wsbridge estava failed' in a[1] for a in st['actions']), 'each restart is in the action list')
    calls = []
    t = NOW
    for i in range(12):
        m.calls.clear()
        m.units['chaos-wsbridge'].update(ActiveState='failed')
        t += 60
        st, _ = F.run(m, cfg(), st, o, t)
        calls += [c for c in m.calls if c == 'restart chaos-wsbridge']
    ok(len(calls) == 2, 'a unit failing every minute: restarted at most every 5 min (2 in the next 12 min): %d' % len(calls))
    for i in range(60):
        m.units['chaos-wsbridge'].update(ActiveState='failed')
        t += 60
        m.calls.clear()
        st, _ = F.run(m, cfg(), st, o, t)
        calls += [c for c in m.calls if c == 'restart chaos-wsbridge']
    ok(len(calls) <= 15, 'never more than 3 an hour: %d in 72 min' % len(calls))
    ok(sum('limite de reinícios' in p for p in m.posts) >= 1, 'the rate limit is said')
    m = machine()
    m.unit('chaos-wsbridge', active='failed')
    st, _ = F.run(m, cfg(companions='off'), {'boot_id': 'boot-1'}, o, NOW)
    ok('restart chaos-wsbridge' not in m.calls, 'companions off: nothing restarted')

    # ---- 3. crash loop
    up = o['--update-state']
    m = machine()
    m.crashes = [NOW - 60 * i for i in range(5)]
    write_update(up, NOW - 3600)
    st, _ = F.run(m, cfg(autoRollback='off'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and st['loop_alerted'] and any('volta automática desligada' in p and 'Voltar versão' in p
                                                      and 'chaos-ctl.sh rollback now' in p for p in m.posts),
       'loop after an update, autoRollback off: no rollback, one loud alert with the admin app path: %r' % m.posts)
    n = len(m.posts)
    st, _ = F.run(m, cfg(autoRollback='off'), st, o, NOW + 60)
    ok(len(m.posts) == n, 'the alert is posted once per loop')
    m.crashes = []
    st, _ = F.run(m, cfg(), st, o, NOW + 120)
    ok(not st['loop_alerted'], 'the loop ends: a later loop alerts again')
    # autoRollback on
    m = machine()
    m.crashes = [NOW - 60 * i for i in range(5)]
    st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
    ok(len(m.rollbacks) == 1 and m.rollbacks[0][0] == '/opt/chaos/repo' and m.rollbacks[0][2].endswith('update.log'),
       'loop after an update, autoRollback on: one rollback: %r' % m.rollbacks)
    ok(any('voltando à versão anterior' in p for p in m.posts), 'the rollback is alerted')
    st['loop_alerted'] = False
    st, _ = F.run(m, cfg(autoRollback='on'), st, o, NOW + 600)
    ok(len(m.rollbacks) == 1 and any('nenhuma outra' in p for p in m.posts), 'never twice in a row for the same update')
    write_update(up, NOW + 700)
    m.crashes = [NOW + 800 + 30 * i for i in range(5)]
    st, _ = F.run(m, cfg(autoRollback='on'), st, o, NOW + 1000)
    ok(len(m.rollbacks) == 2, 'a newer update that loops again may roll back again')
    # crashes from before the update do not count for a rollback
    m = machine()
    write_update(up, NOW - 120)
    m.crashes = [NOW - 60 * i for i in range(5)]
    st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and st['loop_alerted'], 'only 3 crashes since the update: alert, no rollback')
    # no recent update / rolled back already / update running
    for when, status, prev, why in ((NOW - 3 * 3600, 'deployed', 'abc', 'update 3 h ago'),
                                    (NOW - 600, 'rolled-back', '', 'already rolled back'),
                                    (NOW - 600, 'installing', 'abc', 'update still installing')):
        m = machine()
        write_update(up, when, status, prev)
        m.crashes = [NOW - 60 * i for i in range(6)]
        st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
        ok(not m.rollbacks and st['loop_alerted'], why + ': no rollback, an alert')
    os.remove(up)
    m = machine()
    m.crashes = [NOW - 60 * i for i in range(6)]
    st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and any('nenhuma atualização' in p for p in m.posts), 'no update state (kit or never updated): alert only')
    # four crashes are not a loop; old crashes are outside the window
    m = machine()
    write_update(up, NOW - 600)
    m.crashes = [NOW - 60 * i for i in range(4)] + [NOW - 3600]
    st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and not m.posts and st['crash_count'] == 4, '4 crashes in 15 min: nothing')
    # the database down: never a rollback
    m = machine()
    m.units['mariadb'].update(ActiveState='failed')
    m.crashes = [NOW - 60 * i for i in range(6)]
    st, _ = F.run(m, cfg(autoRollback='on'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and any('banco fora do ar: sem voltar' in p for p in m.posts), 'crash loop with the database down: no rollback')
    m = machine()
    m.crashes = [NOW - 60 * i for i in range(6)]
    st, _ = F.run(m, cfg(autoRollback='on', crashLoop='off'), {'boot_id': 'boot-1'}, o, NOW)
    ok(not m.rollbacks and not m.posts, 'crashLoop off: nothing')

    # ---- 3b. crash loop on the Linux kit: start-server.sh gives up after 5 crashes and exits 0, systemd leaves the unit
    # stopped (Restart=on-failure). The end of the real script with an engine that dies writes the records
    kit = os.path.join(tmp, 'kit')
    os.makedirs(os.path.join(kit, 'server'))
    os.makedirs(os.path.join(kit, 'run'))
    with open(os.path.join(kit, 'server', 'tfs'), 'w') as f:
        f.write('#!/bin/bash\nexit 139\n')
    os.chmod(os.path.join(kit, 'server', 'tfs'), 0o755)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../tools/linux/server/start-server.sh')) as f:
        script = f.read()
    r = subprocess.run(['bash', '-c', 'set -uo pipefail\nROOT="$1" RUN="$1/run"\nsleep() { :; }\nstop_svc() { :; }\nstop_db() { :; }\n'
                        + script[script.index('\ncrashes=0\n'):], 'start-server', kit], capture_output=True, text=True)
    with open(os.path.join(kit, 'crashes', 'crashes.log')) as f:
        records = f.read()
    ok(r.returncode == 0 and records.count('exit code 139') == 5, 'start-server.sh: 5 crashes, then exit 0: %r' % (r.stdout + r.stderr))
    clog = os.path.join(kit, 'crashes', 'crashes.log')

    def kit_machine(crash_every=5, end=NOW, gave_up=True):
        """the kit's records moved to END, the unit stopped right after them; no database unit (it runs in the kit)"""
        with open(clog, 'w') as f:
            for i in range(5):
                f.write('%s exit code 139\n' % stamp(end - crash_every * (4 - i)))
            f.write(''.join('%s %s\n' % (stamp(end), line[20:]) for line in records.splitlines()[5:] if gave_up))
        k = machine()
        del k.units['mariadb']
        k.units['chaos-server'].update(ActiveState='inactive', SubState='dead')
        k.stopped = end + 4
        return k

    ko = dict(o, **{'--kit': kit, '--update-state': os.path.join(tmp, 'kit-state')})

    def kit_update(t, **more):
        rows = {'status': 'ok', 'prev_commit': 'abc123', 'target_commit': 'def456', 'time': stamp(NOW), 'installed_at': stamp(t)}
        rows.update(more)
        with open(ko['--update-state'], 'w') as f:
            f.write(''.join('%s=%s\n' % x for x in rows.items()))

    # no update: one alert and one start, never a second one in the same hour
    m = kit_machine()
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(m.calls == ['start chaos-server'] and len(m.posts) == 1 and st['crash_count'] == 5 and not m.rollbacks,
       'the kit gave up: started once, one alert: %r %r' % (m.calls, m.posts))
    ok('5 vezes seguidas' in m.posts[0] and clog in m.posts[0] and 'de novo' in m.posts[0], 'the alert says what happened: %r' % m.posts)
    m2 = kit_machine(end=NOW + 90)
    for i in range(50):
        st, _ = F.run(m2, cfg(), st, ko, NOW + 120 + 60 * i)
    ok(m2.calls == [] and m2.posts == [], 'it gave up again: no second start within the hour, no second alert: %r %r' % (m2.calls, m2.posts))
    for i in range(20):
        st, _ = F.run(m2, cfg(), st, ko, NOW + 3600 + 60 * i)
    ok(m2.calls == ['start chaos-server'] and len(m2.posts) == 1, 'an hour later: one more start, with its alert: %r %r' % (m2.calls, m2.posts))
    # a server that takes minutes to come up and dies: the five are not inside the window, the stop is still seen
    m = kit_machine(crash_every=1200)
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(m.calls == ['start chaos-server'] and len(m.posts) == 1, 'five crashes in 80 minutes: %r' % m.calls)
    # stopped by hand: right after a crash, or long after the last time it gave up
    m = kit_machine(crash_every=1200, gave_up=False)
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(m.calls == [] and m.posts == [], 'stopped by hand after a crash: stays stopped: %r %r' % (m.calls, m.posts))
    m = kit_machine()
    m.stopped = NOW + 7200
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 7230)
    ok(m.calls == [] and m.posts == [], 'started again and stopped by hand later: stays stopped: %r' % m.calls)
    # after an update: its rollback, once; the next loop only starts it
    m = kit_machine()
    kit_update(NOW - 600)
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(m.rollbacks == [('kit', '/opt/chaos/repo')] and m.calls == [] and len(m.posts) == 1 and 'voltando' in m.posts[0],
       'the kit after an update: chaos_kit_update.sh rollback: %r %r' % (m.rollbacks, m.posts))
    st, _ = F.run(m, cfg(), st, ko, NOW + 90)
    ok(len(m.rollbacks) == 1 and m.calls == ['start chaos-server'], 'never two rollbacks for one update: %r %r' % (m.rollbacks, m.calls))
    m = kit_machine()
    st, _ = F.run(m, cfg(autoRollback='off'), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(not m.rollbacks and m.calls == ['start chaos-server'] and 'update-rollback' in m.posts[0] and 'Atualizar servidor' in m.posts[0],
       'autoRollback off: the alert has the kit\'s way back: %r' % m.posts)
    # the updater at work starts, checks and rolls back by itself
    m = kit_machine()
    m.updating = True
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(not m.rollbacks and m.calls == [] and m.posts == [], 'an update is running: hands off: %r' % m.calls)
    # the owner stops it, or a command works on it (launch-wipe), after the kit gave up: nothing starts, nothing rolls back
    m = kit_machine()
    kit_update(NOW - 600)
    m.hold = NOW + 10
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    st, _ = F.run(m, cfg(), st, ko, NOW + 7200)
    ok(not m.rollbacks and m.calls == [] and m.posts == [], 'held by the owner: hands off: %r %r' % (m.calls, m.rollbacks))
    m = kit_machine(end=NOW + 100)
    m.hold = NOW + 10
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 130)
    ok(m.rollbacks or m.calls == ['start chaos-server'], 'crashes after the hold count again: %r' % m.calls)
    # a run that installed nothing (status ok, a new time) is no update; a rolled back one is none either
    for more, why in ((dict(installed_at=stamp(NOW - 3 * 3600)), 'installed 3 h ago, the daily run after it changed nothing'),
                      (dict(prev_commit=''), 'rolled back by hand'), (dict(installed_at=''), 'rolled back by itself')):
        m = kit_machine()
        kit_update(NOW - 600, **more)
        st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
        ok(not m.rollbacks and m.calls == ['start chaos-server'], why + ': no rollback: %r' % m.rollbacks)
    # the unit still up (it crashed fewer times in a row): the same count as on the other layout
    m = kit_machine(gave_up=False)
    m.units['chaos-server'].update(ActiveState='active', SubState='running')
    kit_update(NOW - 600)
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, ko, NOW + 30)
    ok(len(m.rollbacks) == 1 and m.calls == [], 'five crashes in the window with the unit up: the rollback: %r' % m.rollbacks)
    lines = dict(x.split('=', 1) for x in F.status_lines(m, cfg(), st, ko))
    ok(lines['kit'] == kit and lines['crashes_window'] == '0' and 'update_time' in lines, 'status: the kit is watched: %r' % lines)
    # the real probes: the lock of the updater, a stop time of a unit that never stopped
    s = F.System(env={})
    lock = os.path.join(tmp, '.lock')
    ok(not s.update_running(ko['--update-state']), 'no lock file: no update runs')
    with open(lock, 'w') as f:
        import fcntl
        ok(not s.update_running(ko['--update-state']), 'a free lock')
        fcntl.flock(f, fcntl.LOCK_EX)
        ok(s.update_running(ko['--update-state']), 'a held lock is an update at work')
    ok(s.held_at(ko['--update-state']) == 0, 'no hold file')
    open(os.path.join(tmp, 'failsafe.hold'), 'w').close()
    ok(abs(s.held_at(ko['--update-state']) - time.time()) < 5, 'the hold file beside the state')
    s.show = lambda unit, *props: {'InactiveEnterTimestampMonotonic': '0'}
    ok(s.stopped_at('chaos-server') is None, 'never stopped since the boot')
    s.show = lambda unit, *props: {'InactiveEnterTimestampMonotonic': str(int((time.clock_gettime(time.CLOCK_MONOTONIC) - 60) * 1e6))}
    ok(abs(s.stopped_at('chaos-server') - (time.time() - 60)) < 2, 'stopped a minute ago')
    # the watchdog hands the kit's paths on
    got = {}
    F.run, real_run = (lambda sysm, c, full, fo: got.update(fo) or (full, True)), F.run
    W2.failsafe_pass({}, {'--conf': '/nonexistent', '--unit': 'chaos-server', '--repo': '/r', '--server': '/k/server', '--log': '/x/crashes/w.log', '--state': '/s/w.json',
                          '--kit': '/k', '--update-state': '/s/state'}, True)
    F.run = real_run
    ok(got.get('--kit') == '/k' and got.get('--update-state') == '/s/state', 'chaos_watchdog.py --kit --update-state: %r' % got)

    # ---- 4. boot
    m = machine()
    m.units['chaos-server'].update(ActiveState='inactive', SubState='dead')
    m.units['mariadb'].update(ActiveState='inactive', SubState='dead')
    m.pings = []
    m.unit('chaos-wsbridge', active='inactive', sub='dead')
    m.units['chaos-watchdog.timer'].update(ActiveState='inactive')
    m.unit('chaos-helpai', active='inactive', sub='dead', enabled='disabled')
    m.unit('chaos-discordbot-sync.service', active='inactive', sub='dead', kind='oneshot')
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-0'}, o, NOW)
    ok('restart mariadb' in m.calls, 'boot: the stopped database is restarted by the database part')
    ok('start chaos-watchdog.timer' in m.calls and 'start chaos-wsbridge.service' in m.calls,
       'boot: enabled timers and services that are down are started: %r' % m.calls)
    ok('start chaos-server.service' not in m.calls, 'boot: the game waits while the database does not answer yet')
    ok(not any('helpai' in c for c in m.calls) and not any('backup' in c or 'discordbot-sync' in c for c in m.calls),
       'boot: disabled units and oneshot services are left alone')
    ok(st['boot_id'] == 'boot-1' and any('depois do boot' in p for p in m.posts), 'boot: reported once')
    m.calls.clear()
    m.units['chaos-wsbridge'].update(ActiveState='inactive')
    m.units['chaos-wsbridge']['enabled'] = 'disabled'
    st, _ = F.run(m, cfg(), st, o, NOW + 60)
    ok(not any(c.startswith('start ') and 'timer' in c for c in m.calls), 'same boot: no second boot check')
    m = machine()
    m.units['chaos-server'].update(ActiveState='inactive', SubState='dead')
    st, _ = F.run(m, cfg(), {}, o, NOW)
    ok('start chaos-server.service' in m.calls, 'first run ever with the database up: the enabled game is started')
    m = machine()
    m.units['chaos-server'].update(ActiveState='inactive', SubState='dead')
    st, _ = F.run(m, cfg(boot='off'), {}, o, NOW)
    ok(m.calls == [] and st['boot_id'] == 'boot-1', 'boot off: nothing started')
    m = machine()
    m.units['chaos-server'].update(ActiveState='inactive', SubState='dead')
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok(m.calls == [], 'same boot, game stopped by hand: left stopped')

    # ---- 5. disk
    m = machine()
    m.free[o['--log-dir']] = 200 * 1024 * 1024
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok(m.compressions == 1 and m.rotations == 1 and any('pouco disco livre' in p for p in m.posts) and 'logs' in st['disk_low'],
       'low disk: compress, logrotate -f, alert')
    st, _ = F.run(m, cfg(), st, o, NOW + 600)
    ok(m.rotations == 1 and sum('pouco disco livre' in p for p in m.posts) == 1, 'rotation once an hour, alert every 6 hours')
    st, _ = F.run(m, cfg(), st, o, NOW + 3700)
    ok(m.rotations == 2 and sum('pouco disco livre' in p for p in m.posts) == 1, 'an hour later: rotate again, no new alert')
    m = machine()
    st, _ = F.run(m, cfg(), {'boot_id': 'boot-1'}, o, NOW)
    ok(m.rotations == 0 and not m.posts and st['disk_low'] == '', 'enough disk: nothing')
    m = machine()
    m.free[o['--log-dir']] = 1
    st, _ = F.run(m, cfg(disk='off'), {'boot_id': 'boot-1'}, o, NOW)
    ok(m.rotations == 0, 'disk off: nothing')
    # the real compression: plain rotated logs only, nothing deleted without its .gz
    logs = os.path.join(tmp, 'realogs')
    os.makedirs(logs)
    files = {'server.log': b'live', 'server.log-20261130': b'old console ' * 100, 'backup.log-20261129': b'b',
             'server.log-20261128.gz': gzip.compress(b'x'), 'chaos-db-20261130.sql.gz': b'dump',
             'world.otbm': b'map', 'notes.txt': b'n'}
    for n, b in files.items():
        with open(os.path.join(logs, n), 'wb') as f:
            f.write(b)
    done = F.System(env={}).compress_rotated(logs)
    names = sorted(os.listdir(logs))
    ok(sorted(done) == ['backup.log-20261129', 'server.log-20261130'], 'only rotated plain logs compressed: %r' % done)
    ok(gzip.open(os.path.join(logs, 'server.log-20261130.gz')).read() == files['server.log-20261130'], 'the content is kept')
    ok(all(n in names for n in ('server.log', 'server.log-20261128.gz', 'chaos-db-20261130.sql.gz', 'world.otbm', 'notes.txt'))
       and open(os.path.join(logs, 'server.log'), 'rb').read() == b'live', 'the live log, dumps, saves and others untouched')
    ok(len(names) == len(files), 'no file lost: %r' % names)

    # ---- the real crash record reader
    cd = os.path.join(tmp, 'crashes')
    os.makedirs(cd)
    for n in ('crash-20261201-115900.log', 'crash-20261201-115800.log', 'crash-bad.log', 'watchdog.log'):
        open(os.path.join(cd, n), 'w').close()
    ts = sorted(F.System(env={}).crash_times(cd))
    ok(len(ts) == 2 and ts[1] - ts[0] == 60 and ts[1] == NOW - 60, 'crash records read by their stamp: %r' % ts)

    # ---- status
    m = machine()
    m.unit('chaos-wsbridge', active='failed')
    write_update(up, time.time() - 600)
    F.write_conf(o['--conf'], 'autoRollback', 'on')
    st = {'actions': [['2026-12-01 11:00:00', 'a%d' % i] for i in range(15)], 'held_for_db': True, 'db_last': 'no',
          'last_run': '2026-12-01 12:00:00'}
    kv = dict(l.split('=', 1) for l in F.status_lines(m, F.load_conf(o['--conf']), st, o))
    ok(kv['autoRollback'] == 'on' and kv['db_unit'] == 'mariadb' and kv['held_for_db'] == 'yes' and kv['update_recent'] == 'yes'
       and kv['chaos-wsbridge'] == 'failed,enabled' and kv['chaos-cloudflared'] == 'not-installed' and kv['actions'] == '10'
       and kv['action_1'].endswith('a14') and kv['watchdog_timer'] == 'enabled,active' and kv['failsafe'] == 'on'
       and kv['crash_limit'] == '5' and kv['disk_1'].startswith(o['--server']), 'status lines: %r' % kv)
    # main: set and status through the command line
    r = F.main(['set', 'autoRollback', 'off', '--conf', o['--conf']])
    ok(r == 0 and F.load_conf(o['--conf'])['autoRollback'] == 'off', 'main set')
    ok(F.main(['set', 'autoRollback', 'perhaps', '--conf', o['--conf']]) == 2, 'main set refuses a bad value')
    ok(F.main(['status', '--bogus', 'x']) == 2, 'main refuses an unknown option')

print('chaos_failsafe_test: %d checks OK' % checks)
