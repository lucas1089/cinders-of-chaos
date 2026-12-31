#!/usr/bin/env python3
"""Tests for server/deploy/chaos-ctl.sh (docs/ADMIN_APP.md).

Runs the real script as the current user (CHAOS_CTL_NO_SUDO=1) against a throwaway server folder and stubs for
systemctl and mysql: the status lines, the remote.cmd lines each command queues, the refusals (a bad number, a bad tag, a
second line in a broadcast, a key that is not one ssh public key line, an unknown command) and that a refused command
queues nothing. Only refused install-admin inputs are run, and adduser / visudo / install are stubs too, so the test
never creates a user or touches sudoers.

The settings file (/etc/chaos/ctl.conf, here CHAOS_CTL_CONF): its keys are used, the environment wins, unknown keys and
unsafe values are ignored and never run, a file writable by group or others is ignored as a whole. A missing unit stops
start / stop / restart with exit 5 and "unit-not-found". With a live engine pid file, save signals that pid (never the
unit's main process). CHAOS_DB_SOCKET and CHAOS_MYSQL reach the database client;
a missing client exits 127 with "mysql-not-found".

Tester bots (testers start | stop | status | report | cleanup, with a stub testers.py): the refusals (development key
allowed in config.lua, no key file, a key file readable by others, N over 150, a helper not loaded without --restart),
the helper copied into data/scripts and removed by stop, the run in its own process group that stop ends, the key file
path and never a key or the database password on a command line, cleanup waiting after a stop, --yes for deleting.

The admin commands of 2026-10-21: xp-rate (show, set with and without restart, reset, refusals), backups, health,
cleanup (lists, then removes only old work folders, srvNN and engine backups beyond the newest 2), account-create /
account-password (the password from stdin, a PBKDF2 hash to the database client on stdin, never on a command line),
gm-logs (the command log of one staff member newest first, the audit rows, no link out of the folder, a quote
escaped), and the kit's update-check / update-apply / update-status refusals and settings.

The live spectator (2026-10-23): spectate NAME refuses bad names and queues nothing for them, queues "spectate NAME" once
per 5 s, waits for a fresh snapshot of that name, runs the renderer (a stub) with the name as one argument, keeps one
view at a time (busy, exit 75) and one every 0.8 s, answers no-answer for an old snapshot; spectate-pair status and its
refusals (no git checkout, a bad branch).
The live cast (phase 2): cast NAME refuses bad names, is off without castPort (or with a port out of range), queues
"cast NAME", runs the relay (a stub reading stdin to its end) with the port and the name as one argument, queues
"caststop" when it ends, and keeps one cast at a time (busy, exit 75).

Progress metrics (O253): metrics [--json] runs one fixed read-only query against chaos_progress_metrics (stub mysql),
pipes the rows to server/tools/progress_metrics.py, prints text or one JSON line, answers {"ok": false, "error": ...} with
exit 1 when the table or the database is missing, and refuses any argument (nothing reaches the shell or the SQL).

Discord (discord-set / -enable / -disable / -test / -status): the webhook URL only on stdin and only if it matches the
strict pattern (hosts, id and token lengths, no extra path or query, no second line), never on a command line (curl gets
it as a config line on its stdin), never in any output; /etc/chaos/discord.env created mode 600, rewritten in place of the
old line only, CHAOS_SITE_URL filled from the site env, empty input removes a line, a channel name outside the list (or
with shell characters) refused; enable installs the units and the logrotate file, disable stops the timer; test reports
the HTTP code per channel; status shows yes/no and the last 4 id digits, masks a token in log and queue lines.

Login with Google or Discord (oauth-status / -set / -test, O903): the client id and secret only on stdin ("ID SECRET" or
two lines), checked per provider, never echoed, never on a command line (curl gets them as config lines on its stdin);
oauth.env created mode 640, lines replaced in place; status shows yes/no, the redirect URI from the site address; test
reads invalid_grant as "the keys are right", invalid_client as wrong, and checks the site's provider list.

Donations (pay-status / -set / -test / -enable / -disable, O413): a value only on stdin, one line, checked per NAME
(providers from a fixed list, never mock; https site URL; tokens by charset and length), never echoed; payments.env made
from the example (mode 640), the line replaced in place, the payer salt made once; status shows yes/no and the webhook
URLs, masks e-mails and tokens in log lines; test sends the secrets to curl on its stdin, calls the env's PayPal host
and the webhook pages (401 = ok); enable installs the unit with the real paths.

Engine rebuild (engine-build status | start | log, engine-build-token-set, O436): a fake curl plays the GitHub API. The token
only on stdin, one line, a real shape, checked at GitHub before it is kept (401 and 404 save nothing), mode 600, never in any
output and never on a command line (curl gets it as a config line on its stdin); start dispatches windows-package.yml on the
branch with the live client build and allow_dev_key false, finds the run, refuses while one is queued or in progress;
status parses state, jobs, failed step, release and newer-than-installed; the client build rule (never backwards, the same
number only while the client program is unchanged since the live client's commit, a new number with a note, the pending
number becoming the baseline once live); API errors.

Timezone guard (timezone, timezone set, O439): a fake timedatectl and TZ as the process zone; UTC is WRONG with exit 1 and the
zone, offset, expected zone and fix; the right name with the wrong offset (and the reverse) is WRONG; set calls timedatectl
set-timezone with the expected zone (CHAOS_TIMEZONE of the env file, a bad value ignored), prints the result and the restart
note, never restarts; refusals set nothing.

Launch check (launch-check, O440): the wiring of server/deploy/launch_check.py with a stub mysql and a stub for the checkout
tool: five count queries (only SELECT COUNT), the payments facts of pay-status, the flags --json / --max-players / --launch,
exit 1 on a FAIL, a table or the database missing fails its own line and nothing crashes, no key, password or token in any
output, nothing changed on disk, arguments refused before anything runs.

Automatic daily update (auto-update, O767): a fake GitHub API (CI runs, releases, the three workflow dispatches), a real
git origin with client_pair.py at three pairs, fakes for chaos_kit_update.sh, publish_client_update.sh and systemctl;
status and the save time (default, the game's, set, over midnight), on / off writing the timers; the prep: CI pending or
red starts nothing, nothing changed starts nothing, an engine patch starts one Windows build, at most once a day, a
running build is left alone, the admin app for its own paths, a changed client program gives a new client number for the
Windows build and the Android APK (address and site), no public address no APK; the save: nothing new, red CI skipped
with a DM, the kit update with --at-save and a wait past the save, the previous release noted when today's build is not
done, the pair raised only to the published client's pair, --reinstall for it at the next save, publish-apk of the live
build, --now, a rolled-back update with the server started again and a DM, the log, no token anywhere.

Cloudflare tunnel (wsbridge, cf-tunnel-setup / -status / -firewall, O826): stubs for systemctl, curl, cloudflared, sshd, the
bridge's build.sh and the firewall script; the bridge built when missing and trusted in config.lua, the token only on stdin
(mode 600, never printed or on a command line), the edge check, the firewall only when there is none.

Failsafe (failsafe-status / -set / -install, O830): the status lines of chaos_failsafe.py with the paths of the settings, set
writes one line and refusals write nothing, install copies the watchdog unit and timer and the database drop-in only when they
differ, reloads systemd only then, enables the timer and restarts nothing.

Every test_* function runs in a process of its own (this file with --one NAME), several at once while main()'s own
checks run; their output is printed in the list's order. --one NAME runs one of them alone.

usage: python3 -I server/deploy/chaos_ctl_test.py [--one test_NAME]
"""
import datetime
import gzip
import json
import os
import shutil
import re
import stat
import subprocess
import sys
import tempfile
import time
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'chaos-ctl.sh')

SYSTEMCTL = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  *LoadState*) if [ -n "${STUB_NOUNIT:-}" ]; then echo not-found; else echo loaded; fi ;;
  *StandardOutput*) [ -n "${STUB_SVCLOG:-}" ] && echo "append:$STUB_SVCLOG" || echo journal ;;
  list-unit-files*) printf 'chaos-backup.timer enabled\nchaos-helpai.service enabled\nchaos-server.service enabled\napache2.service enabled\nssh.service enabled\n' ;;
  is-active*) if [ -n "${STUB_NOUNIT:-}" ]; then echo inactive; exit 4; else echo active; fi ;;
  # as systemd does, in the zone of the caller (a machine on America/Sao_Paulo prints -03)
  show*) TZ="${TZ:-America/Sao_Paulo}" date -d @1792476001 '+%a %Y-%m-%d %H:%M:%S %Z' ;;
  *) [ -z "${STUB_NOUNIT:-}" ] || { echo "Failed to $1 $2.service: Unit $2.service not found." >&2; exit 5; } ;;
esac
exit 0
'''
MYSQL = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
# where it connects (never the password line)
grep -E '^(socket|host|port)=' "${1#--defaults-extra-file=}" | sed 's/^/  cnf /' >> "$STUB/calls"
case " $* " in *" -e "*) ;; *) cat > "$STUB/stdin" ;; esac
case "$*" in
  *"FROM accounts"*) echo "${STUB_ACCOUNTS:-0}" ;;
  *"SELECT id FROM players WHERE"*) echo "${STUB_PID:-}" ;;
  *"FROM players_online WHERE player_id"*) echo "${STUB_ONLINE:-0}" ;;
  *"DISTINCT player_name"*) echo Gma; echo "Bad;Name" ;;
  *chaos_admin_log*) printf '2026-10-21 10:00\\tGma\\tplayers.kick\\tBob\\tok\\tdone\\n' ;;
  *COUNT*) echo 7 ;;
  *players_online*) printf 'Bob\\t120\\t3\\n' ;;
esac
'''
RECORD = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case "$(basename "$0") $*" in
  "apt-get -s"*) printf 'Inst libfoo [1] (2 Debian)\nInst php8.3-fpm [3] (4 Ubuntu)\nConf libfoo\n' ;;
  dpkg-query*) printf 'libapache2-mod-php 2:8.3+93ubuntu2\nlibapache2-mod-php8.3 8.3.6-0ubuntu0.24.04.13\nphp8.2-fpm \n' ;;
  apt-get*) echo "stub apt-get $*" ;;
  journalctl*) echo "journal line" ;;
esac
'''
NOOP = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
echo "stub $(basename "$0") must not run" >&2
exit 1
'''

failures = 0


def fake_tfs(path):
    """A process named tfs: a copy of bash (a multi-call coreutils will not run a renamed sleep).
    Run it as [path, '-c', 'sleep N; :'] so bash stays the process and SIGUSR1 ends it."""
    shutil.copy(testskip.which('bash'), path)
    os.chmod(path, 0o755)


def check(cond, label):
    global failures
    if not cond:
        failures += 1
        print('FAIL', label)


# the test functions main() runs beside its own checks, the slowest first (test_journey ~37 s, test_testers ~18 s,
# test_auto_update ~14 s of ~140 s in all, 2026-12-18): each is a process of its own, the output printed in this order
TESTS = ('test_journey', 'test_testers', 'test_auto_update', 'test_engine_build', 'test_admin_commands', 'test_launch_check',
         'test_discord_bot', 'test_help_ai', 'test_server_user', 'test_discord', 'test_pay', 'test_health_balance', 'test_cf_tunnel', 'test_site_cloudflare', 'test_r2',
         'test_botmap', 'test_minievent_status', 'test_metrics', 'test_botcheck_top', 'test_newplayer', 'test_feedback',
         'test_pay_refund', 'test_oauth', 'test_github_private', 'test_pair_key', 'test_hardening_status', 'test_timezone',
         'test_house_fix', 'test_house_store_check', 'test_launch_wipe', 'test_world', 'test_world_fetch',
         'test_realmwar_swap', 'test_revealmap', 'test_spawn_data', 'test_failsafe', 'test_season_builds', 'test_backup_timer')


TEST_TIMEOUT = 600  # seconds for one test function (the slowest takes ~40 s); a stuck one fails instead of hanging the run


def run_one(name, timeout=TEST_TIMEOUT):
    """`this file --one NAME`: (exit status, output). The output goes to a file, not a pipe: a test leaves processes
    behind (a fake engine's sleep 600, the background commands of chaos-ctl.sh) that would hold a pipe open. Past the
    timeout the test process is killed (what it started may live on) and the run gets a FAIL line with its output"""
    with tempfile.TemporaryFile('w+') as out:
        try:
            code = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--one', name],
                                  stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            code = None
        out.seek(0)
        text = out.read()
    if code is None:
        text += '%sFAIL %s: still running after %d s, killed\n' % ('' if not text or text.endswith('\n') else '\n',
                                                                   name, timeout)
        code = 1
    return code, text


def start_tests():
    """the TESTS through run_one, at most as many at once as there are cores (4 at least: they wait on their bash
    children most of the time); returns [(name, future of run_one)]"""
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(max_workers=max(4, os.cpu_count() or 1))
    jobs = [(name, pool.submit(run_one, name)) for name in TESTS]
    pool.shutdown(wait=False)
    return jobs


def test_backup_timer():
    """chaos-ctl.sh backup (kit-safe, pipefail) and backup-timer on|off|status|check-stale (O1335):
    1) on the Linux kit without a running engine PID, backup sends no --save-service/--save-pid signal;
    2) a failing backup.sh exits non-zero (| tail -n 30 does not hide the failure);
    3) backup-timer on installs service+timer with real kit paths, schedule outside 05:00-08:10 and Persistent=false;
    4) check-stale sends at most one Discord DM per day when newest backup is > 24 h old, and clears on recovery."""
    import getpass
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        kit = os.path.join(tmp, 'opt-chaos-trial')
        sysd = os.path.join(tmp, 'sysd')
        bdir = os.path.join(tmp, 'backups')
        botdata = os.path.join(tmp, 'botdata')
        for d in (stub, os.path.join(repo, 'server', 'tools'), os.path.join(repo, 'server', 'deploy'),
                  os.path.join(kit, 'server'), os.path.join(kit, 'run'), sysd, os.path.join(bdir, 'db'), botdata):
            os.makedirs(d, exist_ok=True)
        for u in ('chaos-backup.service', 'chaos-backup.timer'):
            shutil.copy(os.path.join(HERE, u), os.path.join(repo, 'server', 'deploy', u))
        with open(os.path.join(kit, 'start-server.sh'), 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(os.path.join(kit, 'start-server.sh'), 0o755)
        with open(os.path.join(kit, 'chaos.env'), 'w') as f:
            f.write('CHAOS_DB_NAME=chaos\n')
        bsh = os.path.join(repo, 'server', 'tools', 'backup.sh')
        with open(bsh, 'w') as f:
            f.write('#!/usr/bin/env bash\necho "backup_args=$*" >> "$STUB/calls"\n'
                    '[ ! -f "$STUB/backup.fail" ] || { echo "dump failed" >&2; exit 1; }\necho "backup ok"\n')
        os.chmod(bsh, 0o755)
        sc = os.path.join(stub, 'systemctl')
        with open(sc, 'w') as f:
            f.write('''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  *is-enabled*) [ -f "$STUB/bt.enabled" ] && { echo enabled; exit 0; } || { echo disabled; exit 1; } ;;
  *is-active*) [ -f "$STUB/bt.enabled" ] && { echo active; exit 0; } || { echo inactive; exit 3; } ;;
  *enable*) touch "$STUB/bt.enabled" ;;
  *disable*) rm -f "$STUB/bt.enabled" ;;
  *show*) echo "Tue 2026-12-30 09:15:00 -03" ;;
esac
exit 0
''')
        os.chmod(sc, 0o755)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_KIT_DIR=kit, CHAOS_ROOT=kit, CHAOS_SERVER_DIR=os.path.join(kit, 'server'),
                   CHAOS_REPO=repo, CHAOS_ENV=os.path.join(kit, 'chaos.env'),
                   CHAOS_PID_FILE=os.path.join(kit, 'run', 'server.pid'),
                   CHAOS_LOG=os.path.join(kit, 'logs', 'server.log'),
                   CHAOS_BACKUP_DIR=bdir, CHAOS_SYSTEMD_DIR=sysd,
                   CHAOS_BOT_DATA=botdata, CHAOS_BOT_USER=getpass.getuser(),
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'))

        def run(*args, extra=None):
            e = dict(env, **extra) if extra else env
            return subprocess.run(['bash', SCRIPT] + list(args), env=e, capture_output=True, text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def dms():
            ob = os.path.join(botdata, 'outbox')
            return sorted(os.listdir(ob)) if os.path.isdir(ob) else []

        # 1) Kit without running engine PID: backup passes NO --save-service and NO --save-pid
        r = run('backup')
        check(r.returncode == 0 and 'backup_args=\n' in calls(),
              'kit backup without engine PID must send no signal: rc=%d calls=%r' % (r.returncode, calls()))
        check('--save-service' not in calls() and '--save-pid' not in calls(),
              'kit backup without engine PID must never pass --save-service: ' + calls())

        # 2) Failing backup.sh must exit non-zero (| tail -n 30 must not mask exit code)
        open(os.path.join(stub, 'backup.fail'), 'w').close()
        r = run('backup')
        os.unlink(os.path.join(stub, 'backup.fail'))
        check(r.returncode != 0, 'backup failure must propagate non-zero exit code (not hidden by tail)')

        # 3) backup-timer on installs service + timer with real kit paths, schedule outside 05:00-08:10, Persistent=false
        r = run('backup-timer', 'on')
        check(r.returncode == 0 and 'backup_timer=on' in r.stdout, 'backup-timer on: ' + r.stdout + r.stderr)
        svc_txt = open(os.path.join(sysd, 'chaos-backup.service')).read()
        tmr_txt = open(os.path.join(sysd, 'chaos-backup.timer')).read()
        check(('EnvironmentFile=' + os.path.join(kit, 'chaos.env')) in svc_txt, 'service uses kit chaos.env: ' + svc_txt)
        check(('ExecStart=' + os.path.join(repo, 'server', 'deploy', 'chaos-ctl.sh') + ' backup') in svc_txt,
              'service runs chaos-ctl.sh backup: ' + svc_txt)
        check('ExecStopPost=-' in svc_txt and 'backup-timer check-stale' in svc_txt,
              'service runs check-stale via ExecStopPost: ' + svc_txt)
        check('OnCalendar=*-*-* 02,09,15,21:15:00' in tmr_txt and 'Persistent=false' in tmr_txt,
              'timer avoids 05:00-08:10 and disables Persistent on kit: ' + tmr_txt)
        r = run('backup-timer', 'status')
        check(r.returncode == 0 and 'installed=yes' in r.stdout and 'enabled=yes' in r.stdout,
              'backup-timer status: ' + r.stdout)

        # 4) check-stale: corrupt dump does NOT count as fresh; intact fresh -> no DM; SERVICE_RESULT!=success -> DM even with fresh dump;
        #    > 24 h -> outbox fail does not mark day -> recovery sends 1 DM -> same day no 2nd DM -> next day 1 DM -> fresh clears
        import gzip
        bad_dump = os.path.join(bdir, 'db', 'chaos-db-chaos-20261230-091600.sql.gz')
        with open(bad_dump, 'wb') as f:
            f.write(b'truncated-not-gzip')
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'stale=yes' in r.stdout and 'corrupt_backups=1' in r.stdout and len(dms()) == 1,
              'corrupt recent dump must NOT count as fresh: ' + r.stdout + r.stderr)
        os.unlink(bad_dump)
        for x in dms():
            os.unlink(os.path.join(botdata, 'outbox', x))
        if os.path.exists(os.path.join(bdir, '.stale-alert.day')):
            os.unlink(os.path.join(bdir, '.stale-alert.day'))

        dump = os.path.join(bdir, 'db', 'chaos-db-chaos-20261230-091500.sql.gz')
        with gzip.open(dump, 'wb') as f:
            f.write(b'-- dump\nSELECT 1;\n-- Dump completed on 2026-12-30\n')
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'stale=no' in r.stdout and 'last_run=ok' in r.stdout and not dms(),
              'fresh intact backup: no stale alert: ' + r.stdout)

        # Failed backup unit (SERVICE_RESULT=exit-code) MUST alert even when a fresh intact dump exists
        r = run('backup-timer', 'check-stale', extra={'SERVICE_RESULT': 'exit-code', 'EXIT_STATUS': '1'})
        check(r.returncode == 0 and 'stale=no' in r.stdout and 'last_run=failed' in r.stdout
              and 'alert=sent' in r.stdout and len(dms()) == 1,
              'failed SERVICE_RESULT must alert even with fresh intact dump: ' + r.stdout + r.stderr)
        r = run('backup-timer', 'check-stale', extra={'SERVICE_RESULT': 'exit-code', 'EXIT_STATUS': '1'})
        check(r.returncode == 0 and 'alert=already-sent-today' in r.stdout and len(dms()) == 1,
              'failed SERVICE_RESULT same day: does not repeat DM: ' + r.stdout)
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and not os.path.exists(os.path.join(bdir, '.fail-alert.day')),
              'successful run clears .fail-alert.day')
        for x in dms():
            os.unlink(os.path.join(botdata, 'outbox', x))

        old_t = time.time() - 26 * 3600
        os.utime(dump, (old_t, old_t))
        # Outbox unavailable: must report alert=failed (exit != 0), log error, and NOT mark .stale-alert.day
        r = run('backup-timer', 'check-stale', extra={'CHAOS_BOT_DATA': os.path.join(tmp, 'no-botdata')})
        check(r.returncode != 0 and 'stale=yes' in r.stdout and 'alert=failed' in r.stdout
              and 'alert=sent' not in r.stdout and r.stderr.strip() != ''
              and not os.path.exists(os.path.join(bdir, '.stale-alert.day')) and not dms(),
              'stale backup with unavailable outbox must fail honestly without marking day: rc=%d out=%r err=%r'
              % (r.returncode, r.stdout, r.stderr))
        # Outbox recovered on the same day: now delivers once and marks .stale-alert.day
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'stale=yes' in r.stdout and 'alert=sent' in r.stdout and len(dms()) == 1,
              'stale backup (>24h) after outbox recovery: sends 1 DM: ' + r.stdout + r.stderr)
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'alert=already-sent-today' in r.stdout and len(dms()) == 1,
              'stale backup same day: does not repeat DM: ' + r.stdout)
        with open(os.path.join(bdir, '.stale-alert.day'), 'w') as f:
            f.write('2020-01-01\n')
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'alert=sent' in r.stdout and len(dms()) == 2,
              'stale backup next day: sends 1 reminder DM: ' + r.stdout)
        os.utime(dump, None)
        r = run('backup-timer', 'check-stale')
        check(r.returncode == 0 and 'stale=no' in r.stdout and not os.path.exists(os.path.join(bdir, '.stale-alert.day')),
              'fresh backup clears stale alert stamp: ' + r.stdout)

        r = run('backup-timer', 'off')
        check(r.returncode == 0 and 'backup_timer=off' in r.stdout, 'backup-timer off: ' + r.stdout)


def main(argv=()):
    global failures
    argv = list(argv)
    if argv[:1] == ['--one']:
        if len(argv) != 2 or argv[1] not in TESTS:
            print('usage: chaos_ctl_test.py [--one NAME], NAME one of: ' + ' '.join(TESTS))
            return 2
        globals()[argv[1]]()
        return 1 if failures else 0
    if argv:
        print('usage: chaos_ctl_test.py [--one NAME]')
        return 2
    jobs = start_tests()
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        os.makedirs(stub)
        os.makedirs(server)
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL), ('kitmysql', MYSQL), ('adduser', NOOP),
                           ('visudo', NOOP), ('install', NOOP), ('apt-get', RECORD), ('shutdown', RECORD), ('dpkg-query', RECORD),
                           ('journalctl', RECORD)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\nCHAOS_DB_NAME=chaos\nCHAOS_BACKUP_DIR=%s\n' % tmp)
        log = os.path.join(tmp, 'server.log')
        with open(log, 'w') as f:
            f.write('\n'.join('line %d' % i for i in range(100)) + "\nToday's Boosted Boss: deep terror\nLua Script Error: boom\n")
        conf = os.path.join(tmp, 'ctl.conf')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=env_file, CHAOS_LOG=log,
                   CHAOS_UPDATE_LOG=os.path.join(tmp, 'u.log'), CHAOS_REPO=os.path.join(tmp, 'repo'),
                   CHAOS_CTL_CONF=conf, CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_MYSQL='mysql')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)

        def run(*args, stdin=None, extra=None):
            e = dict(env, **(extra or {}))
            return subprocess.run(['bash', SCRIPT] + list(args), env=e, input=stdin, capture_output=True, text=True)

        def spool():
            p = os.path.join(server, 'remote.cmd')
            return open(p).read() if os.path.exists(p) else ''

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('status')
        out = dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)
        check(r.returncode == 0, 'status runs')
        check(out.get('service') == 'active', 'status: service')
        check(out.get('since') == 'Tue 2026-10-20 06:00:01 UTC', 'status: since in UTC: %s' % out.get('since'))
        check(out.get('players') == '7', 'status: players from the database')
        check(out.get('errors') == '1', 'status: one Lua error in the log')
        check(out.get('backup') == 'none', 'status: no backup yet')
        check(out.get('unit') == 'chaos-server' and out.get('unit_state') == 'loaded', 'status: unit and its state')
        check(out.get('pid') == '', 'status: no engine pid file')
        check('cnf host=127.0.0.1' in calls(), 'mysql: TCP host by default')
        check('secret' not in calls(), 'the database password is never on a command line')

        r = run('logs', '5')
        check(r.stdout.count('\n') == 5, 'logs 5: five lines')
        check(run('logs', 'x').returncode != 0, 'logs: N must be a number')
        check(run('logs', '9999').stdout.count('\n') <= 102, 'logs: capped')
        r = run('errors')
        check('Lua Script Error' in r.stdout and 'line 3' not in r.stdout, 'errors: only the error lines')
        check('terror' not in r.stdout, 'errors: whole words, a boss named deep terror is no error')
        check('Bob' in run('players').stdout, 'players: from players_online')
        check("WHEN 1 THEN 'Mystic'" in calls() and "WHEN 19 THEN 'Iron Sage'" in calls(),
              'players: the class name, not the vocation id')

        # the class names cover every vocation of docs/CLASSES.md and the server's vocation files, with the same names
        r = run('vocations')
        vocs = dict(l.split('=', 1) for l in r.stdout.splitlines())
        repo = os.path.dirname(os.path.dirname(HERE))
        xml_vocs = {}
        for name in os.listdir(os.path.join(repo, 'server', 'data', 'XML')):
            if name.startswith('chaos_vocations') and name.endswith('.xml'):
                text = open(os.path.join(repo, 'server', 'data', 'XML', name)).read()
                for m in re.finditer(r'<vocation\s+id="(\d+)"[^>]*?\sname="([^"]+)"', text):
                    xml_vocs[m.group(1)] = m.group(2)
        check(len(xml_vocs) >= 20, 'vocation files found: %d' % len(xml_vocs))
        for vid, vname in xml_vocs.items():
            check(vocs.get(vid) == vname, 'vocations: id %s is %r, not %r' % (vid, vname, vocs.get(vid)))
        check(vocs.get('0') == 'None', 'vocations: 0 is None')
        classes = open(os.path.join(repo, 'docs', 'CLASSES.md')).read()
        doc_ids = set(re.findall(r'^ *\| (\d+) \| [A-Z][a-z]', classes, re.M))
        doc_ids |= set(re.findall(r'(\d+) (?:Necromancer|Lich|Bone Lord) \(', classes))
        check(len(doc_ids) >= 20, 'docs/CLASSES.md vocation ids found: %d' % len(doc_ids))
        for vid in sorted(doc_ids, key=int):
            check(vid in vocs, 'vocations: docs/CLASSES.md id %s has a name' % vid)
        for vid, vname in vocs.items():
            check(vid == '0' or re.search(r'\b%s\b' % re.escape(vname), classes), 'vocations: %s is in docs/CLASSES.md' % vname)

        check(run('broadcast', 'Back', 'in', '5').returncode == 0, 'broadcast queues')
        check(run('kick', 'Bob').returncode == 0, 'kick queues')
        check(run('close').returncode == 0 and run('open').returncode == 0, 'close and open queue')
        check(spool() == 'broadcast Back in 5\nkick Bob\nclose\nopen\n',
              'remote.cmd holds exactly those lines: ' + repr(spool()))
        before = spool()
        check(run('broadcast', 'a\nsave').returncode != 0, 'a second line inside a broadcast is refused')
        check(run('broadcast').returncode != 0, 'broadcast without text is refused')
        check(spool() == before, 'refused commands queue nothing')

        r = run('restart', '0')
        check(r.returncode == 0 and 'systemctl restart chaos-server' in calls(), 'restart now')
        check(run('restart', 'abc').returncode != 0, 'restart: seconds must be a number')
        check(run('restart', '5000').returncode != 0, 'restart: at most 900 seconds')
        check(run('save').returncode == 0 and 'kill -s SIGUSR1' in calls(), 'save sends SIGUSR1')
        check(run('update', '--bad;x', 'now').returncode != 0, 'update: a bad tag is refused')
        check(run('update', 'v1..2', 'now').returncode != 0, 'update: ".." in a tag is refused')
        check(run('update', 'v1.2', 'later').returncode != 0, 'update: now or at-save')
        check(run('rollback').returncode != 0, 'rollback: now or at-save')
        # the work folder of ctl.conf reaches the update: its dry run makes the temporary copy there
        fake = os.path.join(tmp, 'work-repo', 'server', 'deploy', 'chaos_update.sh')
        os.makedirs(os.path.dirname(fake))
        with open(fake, 'w') as f:
            f.write('#!/usr/bin/env bash\necho "work=$CHAOS_WORK_DIR args=$*"\n')
        os.chmod(fake, 0o755)
        with open(os.path.join(tmp, 'work.conf'), 'w') as f:
            f.write('CHAOS_WORK_DIR=/srv/room\n')
        wlog = os.path.join(tmp, 'work.log')
        r = run('update', 'v1.2', 'now', extra={'CHAOS_REPO': os.path.join(tmp, 'work-repo'), 'CHAOS_UPDATE_LOG': wlog,
                                                'CHAOS_CTL_CONF': os.path.join(tmp, 'work.conf')})
        for _ in range(100):
            if os.path.exists(wlog) and os.path.getsize(wlog):
                break
            time.sleep(0.1)
        check(r.returncode == 0 and open(wlog).read() == 'work=/srv/room args=--ref v1.2 --now --yes\n',
              'update passes the work folder on: ' + r.stdout + r.stderr + open(wlog).read())
        check(run('bogus').returncode != 0, 'unknown command')
        check('usage: chaos-ctl.sh' in run('help').stdout, 'help prints the usage')

        # publish-update: release tags only, settings of ctl.conf passed on, runs in the background into publish-log
        plog = os.path.join(tmp, 'publish.log')
        pdir = os.path.join(tmp, 'repo', 'server', 'deploy')
        os.makedirs(pdir, exist_ok=True)
        pub = os.path.join(pdir, 'publish_client_update.sh')
        with open(pub, 'w') as f:
            f.write('#!/usr/bin/env bash\necho "args $*"\necho "site=${CHAOS_SITE_DIR:-} key=${CHAOS_UPDATE_KEY:-}"\n')
        os.chmod(pub, 0o755)
        pe = {'CHAOS_PUBLISH_LOG': plog, 'CHAOS_SITE_DIR': '/srv/site'}
        for bad in (('publish-update',), ('publish-update', '/tmp/x.zip'), ('publish-update', 'a;b'),
                    ('publish-update', 'v1..2'), ('publish-update', 'winpkg-46', '--version', 'x'),
                    ('publish-update', 'winpkg-46', '--key', '/tmp/k')):
            check(run(*bad, extra=pe).returncode != 0, 'publish-update refuses %r' % (bad,))
        r = run('publish-update', 'winpkg-46', '--min-package', '11', extra=pe)
        check(r.returncode == 0 and 'publish-log' in r.stdout, 'publish-update starts: ' + r.stdout + r.stderr)
        for _ in range(50):
            if os.path.exists(plog) and 'site=' in open(plog).read():
                break
            time.sleep(0.1)
        out = run('publish-log', extra=pe).stdout
        check('args --min-package 11 -- winpkg-46' in out and 'site=/srv/site key=' in out,
              'publish-update passes the tag, the options and the settings: ' + out)

        # publish-apk (O313 step 8): the Android app update, release tags only, same background log
        for bad in (('publish-apk',), ('publish-apk', '/tmp/x.apk'), ('publish-apk', 'a;b'), ('publish-apk', 'v1..2'),
                    ('publish-apk', 'android-31', 'android-32'), ('publish-apk', '--min-version-code', 'x'),
                    ('publish-apk', 'android-31', '--key', '/tmp/k')):
            check(run(*bad, extra=pe).returncode != 0, 'publish-apk refuses %r' % (bad,))
        for argv, want in ((('android-31',), 'args --apk android-31'),
                           (('android-31', '--min-version-code', '30'), 'args --apk android-31 --apk-min-version-code 30'),
                           (('--remove',), 'args --no-apk'),
                           (('--min-version-code', '31'), 'args --apk-min-version-code 31')):
            r = run('publish-apk', *argv, extra=pe)
            check(r.returncode == 0 and 'publish-log' in r.stdout, 'publish-apk %r starts: %s' % (argv, r.stdout + r.stderr))
            for _ in range(50):
                if os.path.exists(plog) and 'site=' in open(plog).read():
                    break
                time.sleep(0.1)
            out = run('publish-log', extra=pe).stdout
            check(want in out and 'site=/srv/site' in out, 'publish-apk %r passes %r: %s' % (argv, want, out))

        # publish-unity (O433 phase 16): the Unity client channel, release tags only, same background log
        for bad in (('publish-unity',), ('publish-unity', '/tmp/x.zip'), ('publish-unity', 'a;b'), ('publish-unity', 'v1..2'),
                    ('publish-unity', 'unity-3', 'unity-4'), ('publish-unity', 'unity-3', '--version', 'x'),
                    ('publish-unity', 'unity-3', '--min-package', '13'), ('publish-unity', 'unity-3', '--key', '/tmp/k')):
            check(run(*bad, extra=pe).returncode != 0, 'publish-unity refuses %r' % (bad,))
        for argv, want in ((('unity-3',), 'args --unity -- unity-3'),
                           (('unity-3', '--version', '7'), 'args --unity --version 7 -- unity-3')):
            r = run('publish-unity', *argv, extra=pe)
            check(r.returncode == 0 and 'publish-log' in r.stdout, 'publish-unity %r starts: %s' % (argv, r.stdout + r.stderr))
            for _ in range(50):
                if os.path.exists(plog) and 'site=' in open(plog).read():
                    break
                time.sleep(0.1)
            out = run('publish-log', extra=pe).stdout
            check(want in out and 'site=/srv/site' in out, 'publish-unity %r passes %r: %s' % (argv, want, out))

        # catalog and panel: a thread plays the engine and answers what the script queued
        import threading

        def engine(kind):
            seen = len(spool())  # only a line queued after this call counts

            def go():
                for _ in range(40):
                    time.sleep(0.1)
                    m = re.findall(r'^(catalog .*|panel (\d+) .*)$', spool()[seen:], re.M)
                    if kind == 'catalog' and any(x[0].startswith('catalog ') for x in m):
                        open(os.path.join(server, 'remote.catalog'), 'w').write('{"categories":[]}')
                        return
                    if kind == 'panel' and any(x[0].startswith('panel ') for x in m):
                        rid = [x[1] for x in m if x[0].startswith('panel ')][-1]
                        with open(os.path.join(server, 'remote.result'), 'w') as f:
                            f.write('{"rid":%s,"ok":true,"message":"done"}\n' % rid)
                        return
            t = threading.Thread(target=go)
            t.start()
            return t

        before = spool()
        t = engine('catalog')
        r = run('catalog', 'Gma')
        t.join()
        check(r.returncode == 0 and r.stdout.strip() == '{"categories":[]}', 'catalog prints the answer: ' + r.stdout)
        check(spool() == before + 'catalog Gma\n', 'catalog queues one line')
        t = engine('panel')
        r = run('panel', 'Gma', 'players.kick', '{"player":"Bob"}')
        t.join()
        check(r.returncode == 0 and '"message":"done"' in r.stdout, 'panel prints its answer: ' + r.stdout)
        check(re.search(r'panel \d{9} players\.kick\|Gma\|\{"player":"Bob"\}\n$', spool()) is not None, 'panel queues its line')
        before = spool()
        for bad in (('catalog', 'x'), ('catalog', 'Gma;x'), ('panel', 'Gma', 'a b', '{}'), ('panel', 'Gma', '../x', '{}'),
                    ('panel', 'Gma', 'a.b', '[]'), ('panel', 'Gma', 'a.b', '{' + 'x' * 950 + '}'), ('panel', 'G', 'a.b', '{}')):
            check(run(*bad).returncode != 0, 'refused: %r' % (bad[:3],))
        check(spool() == before, 'refused panel commands queue nothing')

        # reload-files / reload-file (O312): the config names on disk, the panel action server.reload_file with one bare name
        cdir = os.path.join(server, 'data', 'scripts', 'chaos')
        os.makedirs(cdir, exist_ok=True)
        for fname in ('pace_config.lua', 'arena_config.lua', 'arena_core.lua', 'Bad_config.lua', 'x-y_config.lua', 'notes.txt'):
            open(os.path.join(cdir, fname), 'w').write('return {}\n')
        r = run('reload-files')
        check(r.returncode == 0 and r.stdout.split() == ['arena_config', 'pace_config'], 'reload-files lists only config names: ' + r.stdout + r.stderr)
        check(run('reload-files', 'x').returncode != 0, 'reload-files takes no argument')
        before = spool()
        t = engine('panel')
        r = run('reload-file', 'Gma', 'pace_config')
        t.join()
        check(r.returncode == 0 and '"message":"done"' in r.stdout, 'reload-file prints the panel answer: ' + r.stdout + r.stderr)
        check(re.search(r'panel \d{9} server\.reload_file\|Gma\|\{"file":"pace_config"\}\n$', spool()) is not None,
              'reload-file queues the panel action with the bare name')
        t = engine('panel')
        r = run('reload-file', 'Gma')
        t.join()
        check(re.search(r'panel \d{9} server\.reload_file\|Gma\|\{"file":""\}\n$', spool()) is not None, 'reload-file without a name lists')
        before = spool()
        for bad in (('reload-file',), ('reload-file', 'Gma', '../pace_config'), ('reload-file', 'Gma', 'pace_config.lua'),
                    ('reload-file', 'Gma', 'Pace_config'), ('reload-file', 'Gma', 'a;b'), ('reload-file', 'Gma', 'a b'),
                    ('reload-file', 'Gma', 'a"b'), ('reload-file', 'Gma', '$(id)'), ('reload-file', 'Gma', 'a\nb'),
                    ('reload-file', 'Gma', '/etc/passwd'), ('reload-file', 'Gma', 'a', 'b'), ('reload-file', 'x', 'a_config'),
                    ('reload-file', 'Gma;x', 'a_config'), ('reload-file', 'Gma', 'a' * 70)):
            check(run(*bad).returncode != 0, 'reload-file refuses %r' % (bad,))
        check(spool() == before, 'refused reload-file queues nothing')

        # spectate: the name checked, "spectate NAME" queued (again only after 5 s), a fresh snapshot of that name
        # awaited, the renderer (a stub) run with the name as one argument; busy, no answer; spectate-pair
        spstate = os.path.join(tmp, 'spstate')
        tools = os.path.join(tmp, 'repo', 'server', 'tools')
        os.makedirs(tools, exist_ok=True)
        with open(os.path.join(tools, 'spectate_render.py'), 'w') as f:
            f.write('import json, sys\nprint(json.dumps({"ok": True, "args": sys.argv[1:]}))\n')
        spe = {'CHAOS_SPECTATE_STATE': spstate, 'CHAOS_SPECTATE_PAIR': os.path.join(tmp, 'pair')}
        before = spool()
        for bad in (('spectate',), ('spectate', 'ab'), ('spectate', 'Bob;ls'), ('spectate', '$(id)'), ('spectate', 'Bob '),
                    ('spectate', 'Bo  b'), ('spectate', '1Bob'), ('spectate', 'Bob', 'Ann'), ('spectate', 'Bob\nsave')):
            check(run(*bad, extra=spe).returncode != 0, 'spectate refuses %r' % (bad[1:],))
        check(spool() == before, 'a refused spectate queues nothing')

        def spect_engine(name):
            def go():
                for _ in range(60):
                    time.sleep(0.1)
                    if ('spectate %s\n' % name) in spool():
                        with open(os.path.join(server, 'remote.spectate'), 'w') as f:
                            f.write('{"v":1,"online":true,"watch":"%s","t":%d}' % (name, int(time.time())))
                        return
            t = threading.Thread(target=go)
            t.start()
            return t

        t = spect_engine("Sir O'Neil")
        r = run('spectate', "Sir O'Neil", extra=spe)
        t.join()
        check(r.returncode == 0 and r.stdout.startswith('{"ok": true'), 'spectate prints the answer: ' + r.stdout + r.stderr)
        args = json.loads(r.stdout)['args'] if r.returncode == 0 else []
        check(args[:1] == ['render'] and "Sir O'Neil" in args and '--watch' in args, 'the name is one argument: %r' % args)
        check(os.path.join(server, 'remote.spectate') in args and os.path.join(tmp, 'pair', 'Tibia.spr') in args,
              'the snapshot and the pair: %r' % args)
        check(spool() == before + "spectate Sir O'Neil\n", 'spectate queues its line')
        check(oct(os.stat(spstate).st_mode & 0o777) == oct(0o700), 'the state folder is private')
        # the first view may have waited longer than 0.8 s for the engine's answer: stamp a view of right now, so the
        # second one must wait (the limiter reads the stamp, not how long the first view took)
        with open(os.path.join(spstate, 'last'), 'w') as f:
            f.write(str(int(time.time() * 1000)))
        t0 = time.time()
        r = run('spectate', "Sir O'Neil", extra=spe)
        check(r.returncode == 0, 'a second view at once: ' + r.stderr)
        check(spool() == before + "spectate Sir O'Neil\n", 'within 5 s the watch is not queued again')
        check(time.time() - t0 >= 0.5, 'at most one view every 0.8 s')
        import fcntl
        with open(os.path.join(spstate, 'lock'), 'w') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            r = run('spectate', "Sir O'Neil", extra=spe)
        check(r.returncode == 75 and '"busy"' in r.stdout, 'one view at a time: busy, exit 75: ' + r.stdout)
        with open(os.path.join(server, 'remote.spectate'), 'w') as f:
            f.write('{"v":1,"online":true,"watch":"Ann Other","t":1}')
        os.utime(os.path.join(server, 'remote.spectate'), (1, 1))
        r = run('spectate', 'Ann Other', extra=spe)
        check(r.returncode == 1 and '"no-answer"' in r.stdout, 'an old snapshot is no answer: ' + r.stdout)
        check(spool().endswith('spectate Ann Other\n'), 'another name is queued at once')
        r = run('spectate-pair', 'status', extra=spe)
        check(r.returncode == 0 and 'branch=windows-assets' in r.stdout and 'fetching=no' in r.stdout
              and '"info"' in r.stdout, 'spectate-pair status: ' + r.stdout + r.stderr)
        for bad in (('spectate-pair', 'nope'), ('spectate-pair', 'fetch', 'x'), ('spectate-pair', 'log', 'x')):
            check(run(*bad, extra=spe).returncode != 0, 'spectate-pair refuses %r' % (bad[1:],))
        r = run('spectate-pair', 'fetch-now', extra=spe)
        check(r.returncode != 0 and 'no git checkout' in r.stderr, 'fetch-now needs the git checkout: ' + r.stderr)
        r = run('spectate-pair', 'fetch-now', extra=dict(spe, CHAOS_PAIR_BRANCH='a..b'))
        check(r.returncode != 0 and 'bad CHAOS_PAIR_BRANCH' in r.stderr, 'a bad branch is refused')

        # cast: the name checked, the port from config.lua, "cast NAME" queued, the relay (a stub that reads stdin to
        # its end) run in the foreground with the name as one argument, "caststop" queued after; busy; port off
        with open(os.path.join(tools, 'cast_relay.py'), 'w') as f:
            f.write('import json, sys\nsys.stdin.read()\nprint(json.dumps({"t": "end", "args": sys.argv[1:]}))\n')
        os.makedirs(os.path.join(tmp, 'pair'), exist_ok=True)
        for fn in ('Tibia.dat', 'Tibia.spr'):
            open(os.path.join(tmp, 'pair', fn), 'wb').close()
        cfg_lua = os.path.join(server, 'config.lua')
        had_cfg = open(cfg_lua).read() if os.path.exists(cfg_lua) else None
        before = spool()
        for bad in (('cast',), ('cast', 'ab'), ('cast', 'Bob;ls'), ('cast', '$(id)'), ('cast', 'Bob '), ('cast', 'Bo  b'),
                    ('cast', '1Bob'), ('cast', 'Bob', 'Ann'), ('cast', 'Bob\ncaststop')):
            check(run(*bad, extra=spe).returncode != 0, 'cast refuses %r' % (bad[1:],))
        r = run('cast', 'Bob', extra=spe)
        check(r.returncode != 0 and '"cast-off"' in r.stdout, 'no castPort: the cast is off: ' + r.stdout)
        check(spool() == before, 'a refused cast queues nothing')
        with open(cfg_lua, 'a') as f:
            f.write('\ncastPort = 7179 -- the live cast\n')
        r = run('cast', "Sir O'Neil", extra=spe, stdin='')
        args = json.loads(r.stdout)['args'] if r.returncode == 0 and r.stdout.startswith('{') else []
        check(r.returncode == 0 and "Sir O'Neil" in args and args[args.index('--port') + 1] == '7179',
              'cast runs the relay with the port and the name as one argument: %r %s' % (args, r.stderr))
        check(os.path.join(tmp, 'pair', 'Tibia.dat') in args and '--max-seconds' in args, 'the pair and the limit')
        check(spool() == before + "cast Sir O'Neil\ncaststop\n", 'cast queues its line, then caststop: %r'
              % spool()[len(before):])
        r = run('cast', 'Bob', extra=dict(spe, CHAOS_CAST_PORT='70000'))
        check(r.returncode != 0 and '"cast-off"' in r.stdout, 'a port out of range is off')
        with open(os.path.join(spstate, 'cast.lock'), 'w') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            r = run('cast', 'Bob', extra=spe)
        check(r.returncode == 75 and '"busy"' in r.stdout, 'one cast at a time: busy, exit 75: ' + r.stdout)
        if had_cfg is None:
            os.remove(cfg_lua)
        else:
            with open(cfg_lua, 'w') as f:
                f.write(had_cfg)

        for bad in ('not a key', 'ssh-rsa AAAA\nssh-rsa BBBB', 'ssh-rsa AAAA; rm -rf /', ''):
            r = run('install-admin', '-', stdin=bad)
            check(r.returncode != 0, 'install-admin refuses %r' % bad[:20])
        check('adduser' not in calls() and 'visudo' not in calls(), 'a refused key creates no user')

        # ---- errors: per server start, identical lines counted once, older starts only on request
        runs_log = os.path.join(tmp, 'runs.log')
        with open(runs_log, 'w') as f:
            f.write('Starting the game server (2026-10-16 07:00:00). Ctrl+C or ./stop-server.sh stops it.\n'
                    '>> Loading config\n'
                    + 'MySQL error: Lost connection to server during query\n' * 56
                    + 'Starting the game server (2026-10-20 08:00:01). Ctrl+C or ./stop-server.sh stops it.\n'
                    '>> Loading config\nServer Online\n'
                    + ('Lua Script Error: [Event Interface]\ndata/events/scripts/player.lua:Player@onLook\n'
                       'attempt to index a nil value\nnormal line\n') * 3
                    + '[2026-10-20 09:15:02] Exception: bad thing\n[2026-10-20 09:16:40] Exception: bad thing\n'
                    + ('Lua Script Error: [Main Interface]\nin a timer event called from:\n(Unknown scriptfile)\n'
                       'data/scripts/chaos/x.lua:7: attempt to call a nil value\nstack traceback:\n'
                       '\t[C]: in function \'f\'\n') * 2)
        awks = []
        for name in ('mawk', 'gawk', 'busybox'):
            path = subprocess.run(['bash', '-c', 'command -v ' + name], capture_output=True, text=True).stdout.strip()
            if path:
                d = os.path.join(tmp, 'awk-' + name)
                os.makedirs(d)
                if name == 'busybox':
                    with open(os.path.join(d, 'awk'), 'w') as f:
                        f.write('#!/bin/sh\nexec %s awk "$@"\n' % path)
                    os.chmod(os.path.join(d, 'awk'), 0o755)
                else:
                    os.symlink(path, os.path.join(d, 'awk'))
                awks.append((name, d))
        check(awks, 'an awk to test with')
        for name, d in awks:
            extra = {'CHAOS_LOG': runs_log, 'PATH': d + ':' + env['PATH']}
            r = run('errors', extra=extra)
            lines = r.stdout.splitlines()
            check(r.returncode == 0, '%s errors runs: %s' % (name, r.stderr))
            check(lines[:1] == ['@run 2026-10-20 08:00:01 current'], '%s errors: the current start first: %r' % (name, lines[:1]))
            check('3x Lua Script Error: [Event Interface] | data/events/scripts/player.lua:Player@onLook | '
                  'attempt to index a nil value' in lines, '%s errors: a Lua error with its two lines, counted: %r' % (name, lines))
            check('2x Exception: bad thing [2026-10-20 09:16:40]' in lines, '%s errors: timestamps kept apart: %r' % (name, lines))
            check('2x Lua Script Error: [Main Interface] | in a timer event called from: | (Unknown scriptfile) | '
                  'data/scripts/chaos/x.lua:7: attempt to call a nil value' in lines,
                  '%s errors: a timer error keeps its message, not the traceback: %r' % (name, lines))
            check(not any('MySQL' in l for l in lines), '%s errors: an older start is hidden by default' % name)
            check(lines[-1:] == ['@older 1'], '%s errors: says one older start had errors: %r' % (name, lines[-1:]))
            r = run('errors', 'all', extra=extra)
            check('@run 2026-10-16 07:00:00' in r.stdout and '56x MySQL error: Lost connection to server during query' in r.stdout,
                  '%s errors all: the older start, counted: %r' % (name, r.stdout))
            check(r.stdout.index('2026-10-16') < r.stdout.index('2026-10-20 08'), '%s errors all: oldest first' % name)
            r = run('errors', '1', extra=extra)
            check(r.stdout.count('x ') == 1 and 'timer event' in r.stdout, '%s errors 1: only the newest entry' % name)
            out = dict(l.split('=', 1) for l in run('status', extra=extra).stdout.splitlines() if '=' in l)
            check(out.get('errors') == '7', '%s status: errors since the last start: %r' % (name, out.get('errors')))
        check(run('errors', 'x').returncode != 0, 'errors: N must be a number')

        # ---- errors clear: a marker line, the list counts only what comes after it; the log keeps every line
        cleared_log = os.path.join(tmp, 'cleared.log')
        shutil.copy(runs_log, cleared_log)
        r = run('errors', 'clear', extra={'CHAOS_LOG': cleared_log})
        check(r.returncode == 0 and 'cleared' in r.stdout, 'errors clear: ' + r.stdout + r.stderr)
        with open(cleared_log) as f:
            kept = f.read()
        check('56x' not in kept and kept.count('MySQL error') == 56 and 'list cleared by the owner' in kept,
              'errors clear: the log keeps every line, a marker appended')
        with open(cleared_log, 'a') as f:
            f.write('[2026-10-20 10:00:00] Exception: after the clear\n')
        for name, d in awks:
            extra = {'CHAOS_LOG': cleared_log, 'PATH': d + ':' + env['PATH']}
            lines = run('errors', extra=extra).stdout.splitlines()
            check(lines == ['@run 2026-10-20 08:00:01 current', '1x Exception: after the clear [2026-10-20 10:00:00]',
                            '@older 0'], '%s errors after a clear: only the new error: %r' % (name, lines))
            r = run('errors', 'all', extra=extra)
            check('MySQL' not in r.stdout and 'bad thing' not in r.stdout and 'after the clear' in r.stdout,
                  '%s errors all after a clear: nothing older: %r' % (name, r.stdout))
            out = dict(l.split('=', 1) for l in run('status', extra=extra).stdout.splitlines() if '=' in l)
            check(out.get('errors') == '1', '%s status after a clear: %r' % (name, out.get('errors')))
        check(run('errors', 'clear', 'x').returncode != 0, 'errors clear takes nothing more')

        # ---- vps, services, service, service-log (2026-10-22)
        out = dict(l.split('=', 1) for l in run('vps').stdout.splitlines() if '=' in l)
        for k in ('host', 'kernel', 'load', 'cpus', 'mem_total_mb', 'disk_free_gb', 'upgrades', 'reboot_required',
                  'reboot_at'):
            check(k in out, 'vps info: %s' % k)
        check(out.get('upgrades') == '2', 'vps info: the pending packages: %r' % out.get('upgrades'))
        check(out.get('php_upgrades') == '1', 'vps info: the pending PHP packages: %r' % out.get('php_upgrades'))
        check(out.get('php') == 'libapache2-mod-php8.3 8.3.6-0ubuntu0.24.04.13', 'vps info: the PHP package: %r' % out.get('php'))
        vlog = os.path.join(tmp, 'vps-upgrade.log')
        r = run('vps', 'upgrade', extra={'CHAOS_VPS_LOG': vlog})
        check(r.returncode == 0 and 'started' in r.stdout, 'vps upgrade: ' + r.stdout + r.stderr)
        for _ in range(50):
            if os.path.exists(vlog) and 'done (exit 0)' in open(vlog).read():
                break
            time.sleep(0.1)
        text = open(vlog).read()
        check('stub apt-get update' in text and 'stub apt-get -y' in text and 'force-confold' in text
              and 'done (exit 0)' in text, 'vps upgrade: update, then upgrade keeping config files: ' + text)
        check(not os.path.exists(vlog + '.pid'), 'vps upgrade: the pid file is gone when it ends')
        r = run('vps', 'upgrade-log', '5', extra={'CHAOS_VPS_LOG': vlog})
        check('done (exit 0)' in r.stdout, 'vps upgrade-log: ' + r.stdout)
        before = spool()
        r = run('vps', 'reboot', '5')
        check(r.returncode == 0 and 'shutdown -r +5' in calls(), 'vps reboot 5: ' + r.stdout + r.stderr)
        check(spool()[len(before):].startswith('broadcast The server machine restarts in 5 minute(s)'),
              'vps reboot: players are warned: %r' % spool()[len(before):])
        for bad in (('vps', 'reboot'), ('vps', 'reboot', '0'), ('vps', 'reboot', '61'), ('vps', 'reboot', '5;x'),
                    ('vps', 'nope')):
            check(run(*bad).returncode != 0, 'refused: %r' % (bad,))
        r = run('vps', 'reboot-cancel')
        check(r.returncode == 0 and 'shutdown -c' in calls(), 'vps reboot-cancel: ' + r.stdout + r.stderr)
        r = run('services')
        check(r.stdout.splitlines() == ['apache2.service active enabled', 'chaos-backup.timer active enabled',
                                        'chaos-helpai.service active enabled', 'chaos-server.service active enabled'], 'services: ' + r.stdout + r.stderr)
        r = run('service', 'chaos-helpai', 'restart')
        check(r.returncode == 0 and 'systemctl restart chaos-helpai' in calls(), 'service restart: ' + r.stdout + r.stderr)
        r = run('service', 'apache2', 'restart')
        check(r.returncode == 0 and 'systemctl restart apache2' in calls(), 'service restart apache2: ' + r.stdout + r.stderr)
        for bad in (('service', 'sshd', 'stop'), ('service', 'chaos-helpai', 'enable'), ('service', 'chaos-x;rm', 'stop'),
                    ('service', '../chaos-x', 'stop'), ('service', 'chaos-helpai'), ('service-log', 'ssh'),
                    ('service', 'apache2x', 'restart'), ('service', 'php8.3-fpm;x', 'restart')):
            check(run(*bad).returncode != 0, 'refused: %r' % (bad,))
        check('systemctl stop sshd' not in calls() and 'enable chaos' not in calls(), 'a refused service runs nothing')
        svclog = os.path.join(tmp, 'helpai.log')
        with open(svclog, 'w') as f:
            f.write('\n'.join('helpai %d' % i for i in range(30)) + '\n')
        r = run('service-log', 'chaos-helpai', '3', extra={'STUB_SVCLOG': svclog})
        check(r.stdout.splitlines()[1:] == ['helpai 27', 'helpai 28', 'helpai 29'], 'service-log: its file: ' + r.stdout)
        r = run('service-log', 'chaos-backup.timer')
        check('journal line' in r.stdout and 'journalctl -u chaos-backup.timer -n 60' in calls(),
              'service-log: the journal without a file: ' + r.stdout)

        # ---- the settings file (/etc/chaos/ctl.conf): sudo drops the environment, so the app only sees this file
        def status(extra=None):
            r = run('status', extra=extra)
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l), r

        def write_conf(text, mode=0o644):
            with open(conf, 'w') as f:
                f.write(text)
            os.chmod(conf, mode)

        marker = os.path.join(tmp, 'pwned')
        write_conf('# the Linux kit\nCHAOS_UNIT=chaos-trial\nCHAOS_DB_SOCKET="/opt/chaos-trial/run/mariadb.sock"\n'
                   'CHAOS_MYSQL=kitmysql\nCHAOS_LOG=$(touch %s)\nCHAOS_ROOT=/a b\nPATH=/evil\nnot a line\n' % marker)
        env.pop('CHAOS_MYSQL')
        out, r = status()
        check(out.get('unit') == 'chaos-trial', 'ctl.conf: CHAOS_UNIT is used: %r' % out.get('unit'))
        check(not os.path.exists(marker), 'ctl.conf: a value is never run')
        check(r.stderr.count('ignored') == 4, 'ctl.conf: the unsafe lines are ignored with a warning: ' + r.stderr)
        check(out.get('errors') == '1', 'ctl.conf: an ignored CHAOS_LOG keeps the log of the environment')
        check('kitmysql' in calls() and 'cnf socket=/opt/chaos-trial/run/mariadb.sock' in calls(),
              'ctl.conf: CHAOS_MYSQL and CHAOS_DB_SOCKET reach the database client')
        out, _ = status({'CHAOS_UNIT': 'from-env'})
        check(out.get('unit') == 'from-env', 'the environment wins over ctl.conf')
        r = run('restart', '0')
        check(r.returncode == 0 and 'systemctl restart chaos-trial' in calls(), 'ctl.conf: restart uses its unit')
        out, _ = status({'SUDO_USER': 'someone'})
        check(out.get('unit') == 'chaos-server', 'CHAOS_CTL_CONF is not honoured under sudo')
        write_conf('CHAOS_UNIT=chaos-trial\n', 0o664)
        out, r = status()
        check(out.get('unit') == 'chaos-server' and 'writable' in r.stderr, 'a group-writable ctl.conf is ignored')
        os.remove(conf)
        env['CHAOS_MYSQL'] = 'mysql'

        r = run('players', extra={'CHAOS_MYSQL': os.path.join(tmp, 'no-such-client')})
        check(r.returncode == 127 and 'mysql-not-found' in r.stderr and 'CHAOS_MYSQL' in r.stderr,
              'no database client: exit 127 and mysql-not-found: ' + r.stderr)
        out, _ = status({'CHAOS_MYSQL': os.path.join(tmp, 'no-such-client')})
        check(out.get('players') == '?' and out.get('service') == 'active', 'no database client: status still answers')

        # ---- a unit that does not exist (systemctl exit 5): a clear message, nothing run
        before = calls()
        for args in (('start',), ('stop',), ('restart', '0'), ('restart', '30')):
            r = run(*args, extra={'STUB_NOUNIT': '1'})
            check(r.returncode == 5 and 'unit-not-found' in r.stderr and 'CHAOS_UNIT' in r.stderr,
                  'no unit: %s says unit-not-found (exit %d): %s' % (args[0], r.returncode, r.stderr))
        new = calls()[len(before):]
        check('systemctl start' not in new and 'systemctl restart' not in new and 'systemctl stop' not in new,
              'no unit: nothing started or stopped')
        out, _ = status({'STUB_NOUNIT': '1'})
        check(out.get('unit_state') == 'not-found', 'status: unit_state=not-found')

        # ---- the engine pid file of the Linux kit: save signals the engine itself, never start-server.sh
        tfs = os.path.join(tmp, 'tfs')
        fake_tfs(tfs)
        pidf = os.path.join(tmp, 'server.pid')
        proc = subprocess.Popen([tfs, '-c', 'sleep 30; :'])
        try:
            with open(pidf, 'w') as f:
                f.write('%d\n' % proc.pid)
            out, _ = status({'CHAOS_PID_FILE': pidf})
            check(out.get('pid') == str(proc.pid), 'status: the engine pid')
            before = calls()
            r = run('save', extra={'CHAOS_PID_FILE': pidf, 'STUB_NOUNIT': '1'})
            check(r.returncode == 0 and 'save requested' in r.stdout, 'save with the pid file: ' + r.stderr)
            check(proc.wait(timeout=5) == -10, 'save sent SIGUSR1 to the engine pid')
            check('SIGUSR1' not in calls()[len(before):], 'save with the pid file does not signal the unit')
        finally:
            if proc.poll() is None:
                proc.kill()
        with open(pidf, 'w') as f:
            f.write('%d\n' % os.getpid())
        out, _ = status({'CHAOS_PID_FILE': pidf})
        check(out.get('pid') == '', 'a pid that is not the engine (tfs) is not used')
    missing = sorted(n for n in globals() if n.startswith('test_') and n not in TESTS)
    check(not missing, 'every test function is in TESTS (else it never runs): %s' % ' '.join(missing))
    for name, job in jobs:
        code, out = job.result()
        sys.stdout.write(out)
        if code != 0:
            # an exception (its traceback is above) or the FAIL lines of the checks
            failures += max(1, sum(1 for line in out.splitlines() if line.startswith('FAIL ')))
            print('%s: exit status %d' % (name, code))
    print('chaos_ctl_test: %d failures' % failures)
    return 1 if failures else 0


def test_admin_commands():
    """xp-rate, backups, health, cleanup, accounts and the refusals of the kit's update commands"""
    import shutil
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'deploy'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(HERE, 'chaos_config_rates.py'), os.path.join(repo, 'server', 'deploy'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'late_game.py'), os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'client_pair.py'), os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'patch_wide_spell_ids.py'), os.path.join(repo, 'server', 'tools'))
        # no network: clientservices-impl would take the released program of the newest winpkg-* instead of the build stub
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL), ('curl', '#!/bin/sh\nexit 7\n')):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        sys.path.insert(0, os.path.join(repo_root, 'server', 'tools'))
        import late_game
        os.makedirs(os.path.join(server, 'data'))
        cfg = os.path.join(server, 'config.lua')
        with open(cfg, 'w') as f:
            f.write('rateExp = 5\npasswordHashIterations = 2000\n'
                    + late_game.stages_lua(late_game.STAGES, late_game.STAGES_MARK) + '\n')
        env_file = os.path.join(tmp, 'chaos.env')
        bdir = os.path.join(tmp, 'backups')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\nCHAOS_BACKUP_DIR=%s\n' % bdir)
        work = os.path.join(tmp, 'work')
        os.makedirs(work)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql',
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_WORK_DIR=work,
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)

        def run(*args, stdin=None, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                                  capture_output=True, text=True)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('xp-rate')
        check(r.returncode == 0 and 'xp=x1' in r.stdout and 'rateExp=5' in r.stdout,
              'xp-rate: shows x1: ' + r.stdout + r.stderr)
        r = run('xp-rate', 'set', '10')
        check(r.returncode == 0 and 'next restart' in r.stdout, 'xp-rate set 10: ' + r.stdout + r.stderr)
        check('xp=x10' in run('xp-rate', 'show').stdout, 'xp-rate: x10 after set')
        check('systemctl restart' not in calls(), 'xp-rate set without restart does not restart')
        r = run('xp-rate', 'reset', 'restart')
        check(r.returncode == 0 and 'systemctl restart chaos-server' in calls(), 'xp-rate reset restart: ' + r.stderr)
        check('xp=x1' in run('xp-rate', 'show').stdout, 'xp-rate: x1 after reset')
        for bad in (('xp-rate', 'set', '0'), ('xp-rate', 'set', '101'), ('xp-rate', 'set', '5;x'),
                    ('xp-rate', 'set', '5', 'now'), ('xp-rate', 'bogus'), ('xp-rate', 'reset', 'x')):
            check(run(*bad).returncode != 0, 'xp-rate refuses %r' % (bad,))

        # client-pair: the record of the shipped client's sprite pair in config.lua (server/README.md "Client pair guard")
        r = run('client-pair')
        check(r.returncode == 0 and 'chaosClientPair=missing' in r.stdout, 'client-pair: missing by default: ' + r.stdout + r.stderr)
        r = run('client-pair', 'set', '55')
        check(r.returncode == 0 and 'chaosClientPair=55' in run('client-pair', 'show').stdout, 'client-pair set 55: ' + r.stdout + r.stderr)
        check(run('client-pair', 'set', '54').returncode != 0 and 'chaosClientPair=55' in run('client-pair', 'show').stdout,
              'client-pair: lowering refused')
        check(run('client-pair', 'set', '56').returncode == 0 and 'chaosClientPair=56' in run('client-pair', 'show').stdout,
              'client-pair set 56')
        check('rateExp = 5' in open(cfg).read(), 'client-pair leaves the rest of config.lua alone')
        for bad in (('client-pair', 'set'), ('client-pair', 'set', 'x'), ('client-pair', 'set', '5;x'), ('client-pair', 'set', '1000'),
                    ('client-pair', 'set', '5', '6'), ('client-pair', 'bogus')):
            check(run(*bad).returncode != 0, 'client-pair refuses %r' % (bad,))
        # a running kit update: the pair is not written (the update would refuse its swap ten minutes later, O486)
        import fcntl
        pair_kstate = os.path.join(tmp, 'pair-kstate')
        os.makedirs(pair_kstate)
        with open(os.path.join(pair_kstate, '.lock'), 'w') as lockf:
            fcntl.flock(lockf, fcntl.LOCK_EX)
            r = run('client-pair', 'set', '57', extra={'CHAOS_KIT_STATE': pair_kstate})
            check(r.returncode != 0 and 'update-running' in r.stderr
                  and 'chaosClientPair=56' in run('client-pair', 'show').stdout,
                  'client-pair set waits for a running kit update: ' + r.stdout + r.stderr)
            check(run('client-pair', 'show', extra={'CHAOS_KIT_STATE': pair_kstate}).returncode == 0,
                  'client-pair show works while an update runs')
            fcntl.flock(lockf, fcntl.LOCK_UN)
        r = run('client-pair', 'set', '57', extra={'CHAOS_KIT_STATE': pair_kstate})
        check(r.returncode == 0 and 'chaosClientPair=57' in run('client-pair', 'show').stdout,
              'client-pair set once the update ended: ' + r.stdout + r.stderr)

        # widespellids-*: the 16-bit spell ids switch of config.lua (O982, server/tools/patch_wide_spell_ids.py)
        r = run('widespellids-status')
        check(r.returncode == 0 and r.stdout.strip() == 'chaosWideSpellIds=missing', 'widespellids-status: missing: ' + r.stdout + r.stderr)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('widespellids-on')
        check(r.returncode == 0 and 'chaosWideSpellIds=true' in r.stdout and 'next restart' in r.stdout, 'widespellids-on: ' + r.stdout + r.stderr)
        check('chaosWideSpellIds = true' in open(cfg).read() and 'rateExp = 5' in open(cfg).read(), 'widespellids-on writes the key, the rest stays')
        check('systemctl restart' not in calls(), 'widespellids-on without restart does not restart')
        r = run('widespellids-off', 'restart')
        check(r.returncode == 0 and 'chaosWideSpellIds=false' in r.stdout and 'systemctl restart chaos-server' in calls(),
              'widespellids-off restart: ' + r.stdout + r.stderr)
        check(run('widespellids-status').stdout.strip() == 'chaosWideSpellIds=false', 'widespellids-status: false')
        for bad in (('widespellids-status', 'x'), ('widespellids-on', 'now'), ('widespellids-on', 'restart', 'x')):
            check(run(*bad).returncode != 0, 'widespellids refuses %r' % (bad,))
        with open(os.path.join(pair_kstate, '.lock'), 'w') as lockf:
            fcntl.flock(lockf, fcntl.LOCK_EX)
            r = run('widespellids-on', extra={'CHAOS_KIT_STATE': pair_kstate})
            check(r.returncode != 0 and 'update-running' in r.stderr, 'widespellids-on waits for a running update: ' + r.stdout + r.stderr)
            check(run('widespellids-status', extra={'CHAOS_KIT_STATE': pair_kstate}).returncode == 0, 'widespellids-status works while an update runs')
            fcntl.flock(lockf, fcntl.LOCK_UN)

        # beta-mode: the `enabled` line of beta_mode_config.lua (sed --follow-symlinks, backup, checked), restart on request
        sdir = os.path.join(server, 'data', 'scripts', 'chaos')
        os.makedirs(sdir)
        real = os.path.join(tmp, 'real_beta_mode_config.lua')
        shutil.copy(os.path.join(repo_root, 'server', 'data', 'scripts', 'chaos', 'beta_mode_config.lua'), real)
        bfile = os.path.join(sdir, 'beta_mode_config.lua')
        os.symlink(real, bfile)  # a symlinked file keeps its link (sed --follow-symlinks)
        open(os.path.join(stub, 'calls'), 'w').close()  # the restarts of the xp-rate checks are history
        r = run('beta-mode')
        check(r.returncode == 0 and 'beta_mode=off' in r.stdout, 'beta-mode: off by default: ' + r.stdout + r.stderr)
        before = open(real).read()
        r = run('beta-mode', 'on')
        check(r.returncode == 0 and 'beta_mode=on' in r.stdout and 'next restart' in r.stdout, 'beta-mode on: ' + r.stdout + r.stderr)
        check(os.path.islink(bfile), 'beta-mode on: the symlink is kept')
        check('beta_mode=on' in run('beta-mode', 'status').stdout, 'beta-mode: on after on')
        after = open(real).read()
        check(after == before.replace('enabled = false,', 'enabled = true,', 1), 'beta-mode on: only the enabled line changed')
        check(open(bfile + '.before-beta').read() == before, 'beta-mode on: a backup of the file before')
        check('systemctl restart' not in calls(), 'beta-mode on without restart does not restart')
        r = run('beta-mode', 'on')
        check(r.returncode == 0 and 'unchanged' in r.stdout, 'beta-mode on twice is a no-op: ' + r.stdout)
        r = run('beta-mode', 'off', 'restart')
        check(r.returncode == 0 and 'systemctl restart chaos-server' in calls(), 'beta-mode off restart: ' + r.stderr)
        check(open(real).read() == before, 'beta-mode off: back to the original text')
        for bad in (('beta-mode', 'maybe'), ('beta-mode', 'on', 'now'), ('beta-mode', 'status', 'x'), ('beta-mode', 'off', 'restart', 'x')):
            check(run(*bad).returncode != 0, 'beta-mode refuses %r' % (bad,))

        # clientservices-impl: python by default; rust builds first (a failed build changes nothing), adds the systemd
        # drop-in and restarts; python removes it; rebuild only while on
        csroot = os.path.join(tmp, 'csroot')
        sysd = os.path.join(tmp, 'sysd')
        cbuild_dir = os.path.join(repo, 'server', 'services', 'clientservices-rs')
        os.makedirs(cbuild_dir, exist_ok=True)
        with open(os.path.join(cbuild_dir, 'build.sh'), 'w') as f:
            f.write('#!/bin/sh\n[ ! -f "$0.fail" ] || { echo cargo failed >&2; exit 3; }\nmkdir -p "$(dirname "$1")"\n'
                    'echo "$(cat "$1" 2>/dev/null)x" > "$1"; chmod 755 "$1"\n')
        csx = {'CHAOS_ROOT': csroot, 'CHAOS_SYSTEMD_DIR': sysd, 'CHAOS_CS_SETTLE': '0'}
        drop = os.path.join(sysd, 'chaos-clientservices.service.d', '10-rust.conf')
        r = run('clientservices-impl', extra=csx)
        check(r.returncode == 0 and 'clientservices_impl=python' in r.stdout and 'binary=missing' in r.stdout,
              'clientservices-impl: python by default: ' + r.stdout + r.stderr)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('clientservices-impl', 'rust', extra=csx)
        check(r.returncode == 0 and 'clientservices_impl=rust' in r.stdout, 'clientservices-impl rust: ' + r.stdout + r.stderr)
        dtext = open(drop).read() if os.path.exists(drop) else ''
        check('ExecStart=\n' in dtext and 'ExecStart=%s/bin/clientservices-rs %s/data/chaos_clientservices.json --host 0.0.0.0 --port 8090\n'
              % (csroot, server) in dtext, 'clientservices-impl rust: the drop-in resets and sets ExecStart: ' + dtext)
        check(os.access(os.path.join(csroot, 'bin', 'clientservices-rs'), os.X_OK), 'clientservices-impl rust: the binary is installed')
        check('systemctl daemon-reload' in calls() and 'systemctl restart chaos-clientservices' in calls(),
              'clientservices-impl rust: reload and restart')
        check('clientservices_impl=rust' in run('clientservices-impl', 'status', extra=csx).stdout and
              'binary=present' in run('clientservices-impl', extra=csx).stdout, 'clientservices-impl: status says rust')
        r = run('clientservices-impl', 'rebuild', extra=csx)
        check(r.returncode == 0 and open(os.path.join(csroot, 'bin', 'clientservices-rs')).read().count('x') == 2,
              'clientservices-impl rebuild: builds again while on: ' + r.stderr)
        open(os.path.join(cbuild_dir, 'build.sh.fail'), 'w').close()
        r = run('clientservices-impl', 'rebuild', extra=csx)
        check(r.returncode != 0 and os.path.exists(drop), 'clientservices-impl: a failed build leaves the switch as it was')
        r = run('clientservices-impl', 'python', extra=csx)
        check(r.returncode == 0 and 'clientservices_impl=python' in r.stdout and not os.path.exists(drop),
              'clientservices-impl python: the drop-in is removed: ' + r.stdout + r.stderr)
        r = run('clientservices-impl', 'rust', extra=csx)
        check(r.returncode != 0 and not os.path.exists(drop), 'clientservices-impl rust: a failed build writes no drop-in')
        os.remove(os.path.join(cbuild_dir, 'build.sh.fail'))
        r = run('clientservices-impl', 'rebuild', extra=csx)
        check(r.returncode == 0 and 'nothing to rebuild' in r.stdout, 'clientservices-impl rebuild: nothing while python')
        r = run('clientservices-impl', 'rust', extra=dict(csx, STUB_NOUNIT='1'))
        check(r.returncode != 0 and 'unit-not-found' in r.stderr and not os.path.exists(drop),
              'clientservices-impl rust: no unit installed is refused')
        for bad in (('clientservices-impl', 'go'), ('clientservices-impl', 'rust', 'x'), ('clientservices-impl', 'status', 'x')):
            check(run(*bad, extra=csx).returncode != 0, 'clientservices-impl refuses %r' % (bad,))

        os.makedirs(os.path.join(bdir, 'db'))
        with open(os.path.join(bdir, 'db', 'chaos-db-chaos-1.sql.gz'), 'w') as f:
            f.write('x')
        r = run('backups')
        check(r.returncode == 0 and 'dir=' + bdir in r.stdout and 'chaos-db-chaos-1.sql.gz' in r.stdout,
              'backups lists the dumps: ' + r.stdout + r.stderr)

        # cleanup: old work folders, srvNN, engine backups beyond the newest 2
        old = os.path.join(work, 'chaos-publish.abc')
        os.makedirs(old)
        os.utime(old, (time.time() - 3 * 86400,) * 2)
        fresh = os.path.join(work, 'chaos-kit-update.new')
        os.makedirs(fresh)
        os.makedirs(os.path.join(work, 'srv46'))
        os.makedirs(os.path.join(work, 'keepme'))
        for i, n in enumerate((44, 45, 46, 47)):
            p = os.path.join(server, 'tfs.antes-%d' % n)
            with open(p, 'w') as f:
                f.write('e')
            os.utime(p, (time.time() - (10 - i) * 3600,) * 2)
        r = run('health')
        out = dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)
        check(r.returncode == 0 and out.get('database') == 'ok' and out.get('cleanup', '').startswith('4 item'),
              'health: database and cleanup count: ' + r.stdout + r.stderr)
        check('web' in out and 'disk' in out, 'health: web and disk lines')
        r = run('cleanup')
        check(r.returncode == 0 and r.stdout.count('would remove') == 4 and os.path.exists(old),
              'cleanup lists only: ' + r.stdout)
        r = run('cleanup', '--yes')
        check(r.returncode == 0 and not os.path.exists(old) and not os.path.exists(os.path.join(work, 'srv46')),
              'cleanup --yes removes: ' + r.stdout + r.stderr)
        check(os.path.exists(fresh) and os.path.exists(os.path.join(work, 'keepme')), 'cleanup keeps fresh and other folders')
        left = sorted(n for n in os.listdir(server) if n.startswith('tfs.antes-'))
        check(left == ['tfs.antes-46', 'tfs.antes-47'], 'cleanup keeps the newest two engine backups: %r' % left)
        check(run('cleanup', 'now').returncode != 0, 'cleanup refuses other arguments')

        # accounts: the password from stdin, a PBKDF2 hash to the database on stdin, never on a command line
        r = run('account-create', 'Newbie1', stdin='hunter22secret\n')
        check(r.returncode == 0 and 'created' in r.stdout, 'account-create: ' + r.stdout + r.stderr)
        with open(os.path.join(stub, 'stdin')) as f:
            sql = f.read()
        check(sql.startswith("INSERT INTO accounts (name, password, type, creation) VALUES ('Newbie1', "
                             "'pbkdf2-sha256$2000$"), 'account-create: a PBKDF2 hash with the configured iterations: ' + sql)
        check('hunter22secret' not in calls() + sql, 'the password is never on a command line or in the SQL')
        r = run('account-create', 'Newbie1', stdin='hunter22secret\n', extra={'STUB_ACCOUNTS': '1'})
        check(r.returncode != 0 and 'account-exists' in r.stderr, 'account-create: an existing account is refused')
        r = run('account-password', 'Newbie1', stdin='another-pass\n', extra={'STUB_ACCOUNTS': '1'})
        with open(os.path.join(stub, 'stdin')) as f:
            sql = f.read()
        check(r.returncode == 0 and "UPDATE accounts SET password = 'pbkdf2-sha256$" in sql,
              'account-password: ' + r.stdout + r.stderr)
        check("UPDATE chaos_account_oauth SET password_set = 1 WHERE account_id = (SELECT id FROM accounts WHERE name = 'Newbie1')" in calls(),
              'account-password: an account made by Google or Discord has its own password from here on')
        check(run('account-password', 'Ghost', stdin='another-pass\n').returncode != 0, 'account-password: no such account')
        for bad, pw in ((('account-create', "a'b"), 'hunter22'), (('account-create', 'ab'), 'hunter22'),
                        (('account-create', 'Okname'), 'short'), (('account-create', 'Okname'), 'x' * 70),
                        (('account-create', 'Okname', 'extra'), 'hunter22'), (('account-create', 'Okname'), '')):
            check(run(*bad, stdin=pw + '\n').returncode != 0, 'account refuses %r / %d characters' % (bad, len(pw)))

        # gm-set: staff group and account type, only for an offline character; the name is quoted for SQL
        r = run('gm-set', "Sir O'Neil", '6', extra={'STUB_PID': '42'})
        check(r.returncode == 0 and 'group 6' in r.stdout, 'gm-set: ' + r.stdout + r.stderr)
        c = calls()
        check("name = 'Sir O''Neil'" in c and 'SET group_id = 6 WHERE id = 42' in c and 'a.type = 6 WHERE p.id = 42' in c,
              'gm-set: quoted name, group and account type: ' + c)
        r = run('gm-set', 'Bob', '4', extra={'STUB_PID': '42', 'STUB_ONLINE': '1'})
        check(r.returncode != 0 and 'online' in r.stderr, 'gm-set: an online character is refused')
        r = run('gm-set', 'Ghost', '4')
        check(r.returncode != 0 and 'character-not-found' in r.stderr, 'gm-set: no such character')
        for bad in (('gm-set', 'Bob', '7'), ('gm-set', 'Bob', '0'), ('gm-set', 'Bob'), ('gm-set', 'Bob;x', '4'),
                    ('gm-set', 'Bob', '4', 'x'), ('gm-set', 'ab', '4')):
            check(run(*bad, extra={'STUB_PID': '42'}).returncode != 0, 'gm-set refuses %r' % (bad,))

        # gm-logs: the base command logs and the admin panel's audit rows, a validated name, no other file
        logs = os.path.join(server, 'data', 'logs')
        os.makedirs(logs)
        with open(os.path.join(logs, 'Gm Ana commands.log'), 'w') as f:
            f.write(''.join('[21/10/2026 10:%02d] Gm Ana: /i %d\n' % (i, i) for i in range(10)))
        with open(os.path.join(tmp, 'secret.txt'), 'w') as f:
            f.write('do not show\n')
        os.symlink(os.path.join(tmp, 'secret.txt'), os.path.join(logs, 'Evil commands.log'))
        r = run('gm-logs', '3', 'Gm Ana')
        out = r.stdout
        check(r.returncode == 0 and '@staff\nGm Ana\nGma\n' in out, 'gm-logs: staff from the files and the table: ' + out + r.stderr)
        check('Bad;Name' not in out, 'gm-logs: odd names from the table are dropped')
        check('@commands Gm Ana\n[21/10/2026 10:09] Gm Ana: /i 9\n[21/10/2026 10:08]' in out and '10:06' not in out,
              'gm-logs: the newest 3 lines, newest first: ' + out)
        check("@panel\n2026-10-21 10:00\tGma\tplayers.kick" in out and "WHERE player_name = 'Gm Ana'" in calls(),
              'gm-logs: the audit rows of that player')
        check('Gm Ana commands.log' in out.split('@files')[1], 'gm-logs: the file list')
        r = run('gm-logs', 'Evil')
        check('do not show' not in r.stdout, 'gm-logs: a link out of the folder is not read')
        r = run('gm-logs', "O'Neil")
        check(r.returncode == 0 and "player_name = 'O''Neil'" in calls(), 'gm-logs: a quote in the name is escaped')
        for bad in (('gm-logs', '../x'), ('gm-logs', 'a/b'), ('gm-logs', 'Gm', 'Two'), ('gm-logs', 'x;y')):
            check(run(*bad).returncode != 0, 'gm-logs refuses %r' % (bad,))
        r = run('gm-logs')
        check(r.returncode == 0 and 'LIMIT 60' in calls() and '@panel' in r.stdout, 'gm-logs: all staff, 60 rows')

        # the kit's update commands: only for the kit, only whitelisted options
        r = run('update-check')
        check(r.returncode != 0 and 'kit-not-found' in r.stderr, 'update-check without a kit says so: ' + r.stderr)
        kit = {'CHAOS_KIT_DIR': tmp}
        kup = os.path.join(repo, 'server', 'deploy', 'chaos_kit_update.sh')
        with open(kup, 'w') as f:
            f.write('#!/usr/bin/env bash\necho "kit $* branch=${CHAOS_UPDATE_BRANCH:-} server=$CHAOS_SERVER_DIR"\n')
        os.chmod(kup, 0o755)
        r = run('update-check', extra=dict(kit, CHAOS_UPDATE_BRANCH='beta'))
        check(r.returncode == 0 and 'kit check branch=beta server=' + server in r.stdout,
              'update-check runs the kit script: ' + r.stdout + r.stderr)
        for bad in (('update-apply', '--yes'), ('update-apply', ';reboot'), ('update-check', 'x'),
                    ('update-rollback', 'x'), ('update-downloads', '--yes'), ('update-downloads', ';reboot')):
            check(run(*bad, extra=kit).returncode != 0, 'refused: %r' % (bad,))
        r = run('update-downloads', '--force', extra=kit)
        check(r.returncode == 0 and 'started' in r.stdout, 'update-downloads --force starts: ' + r.stdout + r.stderr)
        r = run('update', 'v1', 'now', extra=kit)
        check(r.returncode != 0 and 'kit-layout' in r.stderr, 'update TAG on the kit points to update-apply')
        r = run('rollback', 'at-save', extra=kit)
        check(r.returncode != 0 and 'kit-layout' in r.stderr, 'rollback at-save on the kit is refused')
        r = run('update-status', extra=dict(kit, CHAOS_KIT_STATE=os.path.join(tmp, 'kstate')))
        check(r.returncode == 0 and 'running=no' in r.stdout and 'status=' in r.stdout,
              'update-status: ' + r.stdout + r.stderr)
        r = run('site-install', extra={'CHAOS_SITE_ENV': os.path.join(tmp, 'nope.env')})
        check(r.returncode != 0, 'site-install without a site settings file is refused')
        r = run('site-log', extra={'CHAOS_SITE_LOG': os.path.join(tmp, 'no-site.log')})
        check(r.returncode == 0 and 'no site install log yet' in r.stdout, 'site-log without a log: ' + r.stdout + r.stderr)
        r = run('publish-log', extra={'CHAOS_PUBLISH_LOG': os.path.join(tmp, 'no-publish.log')})
        check(r.returncode == 0 and 'no publish log yet' in r.stdout, 'publish-log without a log: ' + r.stdout + r.stderr)
        # update-log (admin app Logs > Updates, O591): never an error for a log that is not there, a plain line for an empty
        # one, the log itself, and the private repository hint for a bare GitHub 404 (the run truncates its log at every start)
        ulog = os.path.join(tmp, 'update-test.log')
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'no update log yet' in r.stdout and 'no update was run' in r.stdout,
              'update-log without a log: ' + r.stdout + r.stderr)
        open(ulog, 'w').close()
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'update log is empty' in r.stdout, 'update-log empty: ' + r.stdout + r.stderr)
        with open(ulog, 'w') as f:
            f.write('step 1 ok\nstep 2 ok\n')
        r = run('update-log', '1', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and r.stdout.strip() == 'step 2 ok', 'update-log 1: the last line only: ' + r.stdout)
        with open(ulog, 'w') as f:
            f.write('fetching\ndownload failed (exit code: 22): curl: (22) The requested URL returned error: 404\n')
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'error: 404' in r.stdout and 'github-token-set' in r.stdout,
              'update-log with a bare 404 adds the hint: ' + r.stdout + r.stderr)
        with open(ulog, 'w') as f:
            f.write('private-repo: GitHub says 404 and no GitHub token is saved\n')
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'hint:' not in r.stdout, 'update-log with a reason word adds no hint: ' + r.stdout)
        with open(ulog, 'w') as f:
            f.write('downloaded 340404123 bytes\nsha256 4041a2 ok\nRESULT ok\n')
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'hint:' not in r.stdout, 'update-log: a number that holds 404 adds no hint: ' + r.stdout)
        with open(ulog, 'w') as f:
            f.write('< HTTP/2 404\n')
        r = run('update-log', extra={'CHAOS_UPDATE_LOG': ulog})
        check(r.returncode == 0 and 'github-token-set' in r.stdout, 'update-log: HTTP/2 404 adds the hint: ' + r.stdout)
        check(run('update-log', 'x', extra={'CHAOS_UPDATE_LOG': ulog}).returncode != 0, 'update-log refuses a bad N')

        # areas-publish: the map inbox into CHAOS_DL_DIR/areas-TOKEN (a stub area_inbox.py), a token kept in a 600 file
        atool = os.path.join(repo, 'server', 'tools')
        os.makedirs(atool, exist_ok=True)
        dl = os.path.join(tmp, 'dl')
        os.makedirs(dl)
        asite = os.path.join(tmp, 'site.env')
        with open(asite, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.example.org   # the site\n')
        astate = os.path.join(tmp, 'astate')
        aextra = {'CHAOS_DL_DIR': dl, 'CHAOS_SITE_ENV': asite, 'CHAOS_AREAS_STATE': astate}
        r = run('areas-publish', extra=aextra)
        check(r.returncode != 0 and 'area_inbox.py' in r.stderr, 'areas-publish without the tool is refused: ' + r.stderr)
        with open(os.path.join(atool, 'area_inbox.py'), 'w') as f:
            f.write('import os, sys\n'
                    'with open(os.environ["STUB"] + "/acalls", "a") as c: c.write(" ".join(sys.argv[1:]) + "\\n")\n'
                    'if os.environ.get("STUB_AFAIL"): print("boom"); sys.exit(1)\n'
                    'out = sys.argv[2]\nos.makedirs(out + "/mire")\n'
                    'open(out + "/list.txt", "w").write("mire|pending|50-140|Mire\\n")\n'
                    'open(out + "/mire/mire.otbm", "w").write("x")\n')
        for bad in (('areas-publish', '--yes'), ('areas-publish', ';reboot'), ('areas-publish', '../x')):
            check(run(*bad, extra=aextra).returncode != 0, 'areas-publish refuses %r' % (bad,))
        r = run('areas-publish', extra=aextra)
        check(r.returncode == 0 and 'areas-published: 1 area(s)' in r.stdout, 'areas-publish runs: ' + r.stdout + r.stderr)
        tok = open(os.path.join(astate, 'token')).read().strip()
        check(re.fullmatch(r'[0-9a-f]{32}', tok) is not None, 'the token is 32 hex digits: ' + tok)
        check(stat.S_IMODE(os.stat(os.path.join(astate, 'token')).st_mode) == 0o600, 'the token file is mode 600')
        check('url=https://www.example.org/dl/areas-%s/' % tok in r.stdout, 'the url is printed: ' + r.stdout)
        check(os.path.isfile(os.path.join(dl, 'areas-' + tok, 'mire', 'mire.otbm')) and
              os.path.isfile(os.path.join(dl, 'areas-' + tok, 'list.txt')), 'the files are in dl/areas-TOKEN')
        check(stat.S_IMODE(os.stat(os.path.join(dl, 'areas-' + tok)).st_mode) == 0o755, 'the folder is readable by the web server')
        check([n for n in os.listdir(dl) if n.startswith('.areas')] == [], 'no temporary folder is left')
        acalls = open(os.path.join(stub, 'acalls')).read()
        check('--assets' not in acalls, 'no pictures unless asked')
        r = run('areas-publish', extra=aextra)
        check(open(os.path.join(astate, 'token')).read().strip() == tok, 'a second run keeps the token')
        r = run('areas-publish', '--pictures', extra=aextra)
        check('--assets' in open(os.path.join(stub, 'acalls')).read(), '--pictures passes the render inputs')
        r = run('areas-publish', extra=dict(aextra, STUB_AFAIL='1'))
        check(r.returncode != 0 and os.path.isfile(os.path.join(dl, 'areas-' + tok, 'list.txt')) and
              [n for n in os.listdir(dl) if n.startswith('.areas')] == [], 'a failed build leaves the published folder as it was')
        r = run('areas-publish', '--rotate', extra=aextra)
        tok2 = open(os.path.join(astate, 'token')).read().strip()
        check(r.returncode == 0 and tok2 != tok and os.path.isdir(os.path.join(dl, 'areas-' + tok2)) and
              not os.path.exists(os.path.join(dl, 'areas-' + tok)), '--rotate: a new token, the old folder is gone')


TESTERS_STUB = """import os, sys, time
with open(os.path.join(os.environ['STUB'], 'testers_calls'), 'a') as f:
    f.write(' '.join(sys.argv[1:]) + ' db=' + ('yes' if os.environ.get('CHAOS_DB_PASS') == 'secret' else 'no') + '\\n')
if sys.argv[1] == 'status':
    print('bots=%s' % os.environ.get('STUB_BOTS', '0'))
    print('minutes=2')
if sys.argv[1] == 'run':
    time.sleep(60)
"""


JOURNEY_STUB = """import os, sys
with open(os.path.join(os.environ['STUB'], 'journey_calls'), 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\\n')
if sys.argv[1] == 'list':
    print('bots=%s' % os.environ.get('STUB_BOTS', '0'))
if sys.argv[1] == 'env':
    print('export CHAOS_LIVE_ACCOUNT=tstbotabc')
    print('export CHAOS_LIVE_PASSWORD=pw_secret_123')
    print("export JOURNEY_CHARACTER='Tester Aaa'")
    print("export JOURNEY_CLASS='Warrior'")
"""

DOTNET_STUB = """#!/bin/bash
# records the arguments and whether the secrets came by the environment, then lives a little
{ echo "args: $*"; echo "pw_in_env=${CHAOS_LIVE_PASSWORD:+yes} key_in_env=${CHAOS_CLIENT_KEY:+yes}"; } >> "$STUB/dotnet_calls"
sleep 30
"""


def test_journey():
    """chaos-ctl.sh journey (O542): refusals, the bots started with the secrets only in the environment, status, stop, cleanup"""
    import time
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        state = os.path.join(tmp, 'tstate')
        jstate = os.path.join(tmp, 'jstate')
        os.makedirs(stub)
        os.makedirs(os.path.join(server, 'data', 'items'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL), ('dotnet', DOTNET_STUB)):
            pth = os.path.join(stub, name)
            with open(pth, 'w') as f:
                f.write(body)
            os.chmod(pth, 0o755)
        with open(os.path.join(repo, 'server', 'tools', 'testers.py'), 'w') as f:
            f.write(TESTERS_STUB)
        with open(os.path.join(repo, 'server', 'tools', 'journey_setup.py'), 'w') as f:
            f.write(JOURNEY_STUB)
        with open(os.path.join(repo, 'server', 'tools', 'journey_report.py'), 'w') as f:
            f.write('import sys\nprint("report of " + " ".join(sys.argv[1:]))\n')
        cfg = os.path.join(server, 'config.lua')
        with open(cfg, 'w') as f:
            f.write('clientGuardAllowDevKey = false\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        key = os.path.join(tmp, 'tester-client-key')
        dll = os.path.join(tmp, 'Core.LiveCheck.dll')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'server.log'), CHAOS_TESTER_KEY=key,
                   CHAOS_TESTER_STATE=state, CHAOS_TESTER_LOG=os.path.join(tmp, 'testers.log'), CHAOS_JOURNEY_STATE=jstate,
                   CHAOS_JOURNEY_DLL=dll, CHAOS_TESTERS_STOP_WAIT='0')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True, text=True, timeout=60)

        def read(name):
            pth = os.path.join(stub, name)
            return open(pth).read() if os.path.exists(pth) else ''

        for bad in (('0',), ('11',), ('3', '0'), ('3', '2000'), ('x',), ('3', '5', '5'), ('--level', '1'), ('--level', 'x'), ('--level', '5000')):
            check(run('journey', 'start', *bad).returncode != 0, 'journey start refused: %r' % (bad,))
        check(run('journey', 'fly').returncode != 0, 'journey: an unknown subcommand is refused')
        r = run('journey', 'start')
        check(r.returncode != 0 and 'read -rsp' in r.stderr, 'journey: no key file is refused: ' + r.stderr)
        with open(key, 'w') as f:
            f.write('ab' * 32 + '\n')
        os.chmod(key, 0o600)
        with open(cfg, 'w') as f:
            f.write('clientGuardAllowDevKey = true\n')
        r = run('journey', 'start')
        check(r.returncode != 0 and 'clientGuardAllowDevKey' in r.stderr, 'journey: the development key is refused')
        with open(cfg, 'w') as f:
            f.write('clientGuardAllowDevKey = false\n')
        r = run('journey', 'start')
        check(r.returncode != 0 and 'chaos_poi.lua' in r.stderr, 'journey: no map marks file is refused: ' + r.stderr)
        with open(os.path.join(server, 'data', 'chaos_poi.lua'), 'w') as f:
            f.write('return {marks = {}}\n')
        r = run('journey', 'start')
        check(r.returncode != 0 and ('journey-binary-missing' in r.stderr or 'journey-build-failed' in r.stderr), 'journey: no bot program is refused: ' + r.stderr)
        with open(dll, 'w') as f:
            f.write('stub')
        r = run('journey', 'start', extra={'STUB_BOTS': '2'})
        check(r.returncode != 0 and 'journey cleanup --yes first' in r.stderr, 'journey: characters left from an earlier run are refused: ' + r.stderr)
        r = run('journey', 'start', '2', '7', '--level', '12')
        check(r.returncode == 0 and 'journey bots started: 2 for 7 min or level 12' in r.stdout, 'journey start: ' + r.stdout + r.stderr)
        time.sleep(1.5)
        calls = read('journey_calls')
        check('setup --count 2 --server-dir ' + server + ' --state ' + jstate in calls and 'env --state ' + jstate + ' --index 0' in calls and '--index 1' in calls, 'journey: setup and one env call per bot: ' + calls)
        dn = read('dotnet_calls')
        check(dn.count('--journey-minutes 7') == 2 and '--journey' in dn and '--journey-minutes 7' in dn and '--journey-level 12' in dn and 'chaos_poi.lua' in dn and 'items.otb' in dn and '--class Warrior' in dn, 'journey: the bot programs got their arguments: ' + dn)
        check('--live-dir ' + os.path.join(server, 'data', 'chaos_botlive') in dn and dn.count('--live-dir') == 2, 'journey: the bots publish their state in the live folder (O727): ' + dn)
        check('pw_secret_123' not in dn and ('ab' * 32) not in dn and dn.count('pw_in_env=yes key_in_env=yes') == 2 and dn.count('--identity chaos --journey') == 2, 'journey: the password and the guard key reach the bots by the environment only: ' + dn)
        r = run('journey', 'start')
        check(r.returncode != 0 and 'already running' in r.stderr, 'journey: a second start while the bots run is refused: ' + r.stderr)
        r = run('journey', 'status')
        check('running=yes' in r.stdout, 'journey status: running: ' + r.stdout)
        with open(os.path.join(jstate, 'bot-0.json'), 'w') as f:
            f.write('{"name":"Tester Aaa","class":"Warrior","level":14,"minutes":3.5,"kills":40,"deaths":[{}],"stuck":[]}')
        r = run('journey', 'status')
        check('bot=Tester Aaa;Warrior;level=14;minutes=3.5;kills=40;deaths=1;stuck=0' in r.stdout, 'journey status: a bot line from its numbers: ' + r.stdout)
        r = run('journey', 'report')
        check(r.returncode == 0 and 'report of ' in r.stdout and 'bot-0.json' in r.stdout and '--model-dir' in r.stdout, 'journey report: ' + r.stdout + r.stderr)
        live = os.path.join(server, 'data', 'chaos_botlive')
        for name, src in (('tester-ccc.json', 'cs'), ('tester-ddd.json', 'py')):
            with open(os.path.join(live, name), 'w') as f:
                f.write('{"name":"x","src":"%s"}\n' % src)
        r = run('journey', 'stop')
        check(r.returncode == 0 and 'stopped' in r.stdout, 'journey stop: ' + r.stdout + r.stderr)
        check(not os.path.exists(os.path.join(live, 'tester-ccc.json')) and os.path.exists(os.path.join(live, 'tester-ddd.json')),
              'journey stop removes the files of the journey bots (src cs) and leaves the tester bots\'')
        r = run('journey', 'status')
        check('running=no' in r.stdout, 'journey status after stop: ' + r.stdout)
        r = run('journey', 'cleanup')
        check(r.returncode == 0 and 'nothing deleted' in r.stdout and 'cleanup --state ' + jstate + ' --dry-run' in read('testers_calls'), 'journey cleanup without --yes only lists: ' + r.stdout + r.stderr)
        r = run('journey', 'cleanup', '--yes')
        check(r.returncode == 0 and 'cleanup --state ' + jstate + ' --server-dir ' + server in read('testers_calls'), 'journey cleanup --yes deletes through testers.py cleanup: ' + r.stdout + r.stderr)
        check(run('journey', 'cleanup', '--now').returncode != 0, 'journey cleanup: an unknown flag is refused')


BOTMAP_TOOL_STUB = """import json, os, sys, time
with open(os.path.join(os.environ['STUB'], 'botmap_calls'), 'a') as f:
    f.write(' '.join(sys.argv[1:]) + '\\n')
if os.environ.get('STUB_BMFAIL'):
    print('boom')
    sys.exit(1)
a = sys.argv[1:]
if '--dry-run' in a:
    print('dry run: 2 floors, about 3 MB')
    sys.exit(0)
out = a[a.index('--out') + 1]
os.makedirs(out + '/7/0/0', exist_ok=True)
open(out + '/7/0/0/0.png', 'w').write('x')
open(out + '/meta.json', 'w').write('{}')
ptr = a[a.index('--pointer') + 1]
url = a[a.index('--url') + 1]
json.dump({'v': 1, 'url': url, 'built': int(time.time()), 'floors': [{'z': 7, 'tiles': 1}, {'z': 8, 'tiles': 1}]}, open(ptr, 'w'))
print('tiles written: 2 floors, about 3 MB')
"""


def test_minievent_status():
    """chaos-ctl.sh minievent-status (O829): the key=value lines of server/tools/minievent_status.py from data/chaos_minievents.json,
    no file, a broken file, the refusal of an argument"""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(server, 'data'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(HERE, '..', 'tools', 'minievent_status.py'), os.path.join(repo, 'server', 'tools', 'minievent_status.py'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL)):
            pth = os.path.join(stub, name)
            with open(pth, 'w') as f:
                f.write(body)
            os.chmod(pth, 0o755)
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'server.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET'):
            env.pop(k, None)

        def run(*args):
            return subprocess.run(['bash', SCRIPT] + list(args), env=env, capture_output=True, text=True, timeout=60)

        def kv(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)

        r = run('minievent-status')
        check(r.returncode == 0 and kv(r).get('file') == 'no' and kv(r).get('running') == 'none',
              'minievent-status: no file yet: ' + r.stdout + r.stderr)
        sf = os.path.join(server, 'data', 'chaos_minievents.json')
        with open(sf, 'w') as f:
            json.dump({'at': int(time.time()) - 20, 'now': 'Tue 22:31', 'enabled': True,
                       'running': {'kind': 'champion', 'name': 'Champion Hunt', 'phase': 'running', 'ends': '22:45', 'participants': 4,
                                   'staff': False},
                       'next': [{'when': 'Wed 00:30', 'kind': 'gathering', 'name': 'Gathering Race'}]}, f)
        k = kv(run('minievent-status'))
        check(k.get('file') == 'yes' and k.get('fresh') == 'yes' and k.get('enabled') == 'yes' and k.get('running') == 'champion'
              and k.get('participants') == '4' and k.get('next') == '1' and k.get('next_1') == 'Wed 00:30 gathering Gathering Race',
              'minievent-status: the lines: %r' % k)
        with open(sf, 'w') as f:
            f.write('{nope')
        check(kv(run('minievent-status')).get('file') == 'no', 'minievent-status: a broken file')
        check(run('minievent-status', 'x').returncode != 0, 'minievent-status takes no arguments')
        os.remove(os.path.join(repo, 'server', 'tools', 'minievent_status.py'))
        check(run('minievent-status').returncode != 0, 'minievent-status: no tool in the repository is an error')


REVEAL_TOOL_STUB = """import hashlib, json, os, sys
a = sys.argv[1:]
with open(os.path.join(os.environ['STUB'], 'calls'), 'a') as f:
    f.write('gen_revealed_map ' + ' '.join(a) + '\\n')
if os.environ.get('STUB_RMFAIL'):
    sys.exit('boom')
sha = hashlib.sha256(b'map').hexdigest()
open(os.path.join(a[a.index('--out') + 1], sha[:32] + '.otmm'), 'wb').write(b'map')
json.dump({'v': 1, 'name': sha[:32] + '.otmm', 'sha256': sha, 'size': 3, 'tiles': 9, 'built': 1}, open(a[a.index('--pointer') + 1], 'w'))
print('revealmap=built')
"""


def test_revealmap():
    """chaos-ctl.sh revealmap-build / revealmap-status (O1254): the file under the site and the pointer in the server's data
    folder, only while the real beta_config.lua says so; off deletes both; a failed build changes nothing; world-install and
    world-revert --write run it"""
    with tempfile.TemporaryDirectory() as tmp:
        stub, repo, server, site = (os.path.join(tmp, n) for n in ('stub', 'repo', 'server', 'site'))
        scripts = os.path.join(server, 'data', 'scripts', 'chaos')
        for d in (stub, scripts, site, os.path.join(repo, 'server', 'tools')):
            os.makedirs(d)
        tool = os.path.join(repo, 'server', 'tools', 'gen_revealed_map.py')
        with open(tool, 'w') as f:
            f.write(REVEAL_TOOL_STUB)
        with open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'beta_config.lua')) as f:
            beta = f.read()

        def config(text):
            with open(os.path.join(scripts, 'beta_config.lua'), 'w') as f:
                f.write(text)
        # python3 wrapper: this runner has no numpy, and the tool is a stub
        pywrap = '#!/bin/bash\nif [ "$1" = -I ] && [ "$2" = -c ] && [ "$3" = "import numpy" ]; then exit ${STUB_NONUMPY:-0}; fi\nexec %s "$@"\n' % testskip.which('python3')
        for name, body in (('systemctl', SYSTEMCTL), ('python3', pywrap)):
            with open(os.path.join(stub, name), 'w') as f:
                f.write(body)
            os.chmod(os.path.join(stub, name), 0o755)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'), CHAOS_SITE_DIR=site)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True, text=True, timeout=60)

        def kv(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)
        ptr = os.path.join(server, 'data', 'chaos_revealmap.json')
        out = os.path.join(site, 'revealmap')

        r = run('revealmap-status')
        check(r.returncode == 0 and kv(r).get('switch') == 'off' and kv(r).get('file') == 'no', 'revealmap-status: no beta config: ' + r.stdout + r.stderr)
        config(beta)
        r = run('revealmap-status')
        check(kv(r).get('switch') == 'on' and kv(r).get('file') == 'no', 'the real beta_config.lua is on, no file yet: ' + r.stdout)
        for bad in (('x',), ('--force', 'x')):
            check(run('revealmap-build', *bad).returncode != 0, 'revealmap-build refuses %r' % (bad,))
        r = run('revealmap-build', extra={'STUB_NONUMPY': '1'})
        check(r.returncode != 0 and 'revealmap-needs-numpy' in r.stderr, 'no numpy: named: ' + r.stderr)
        r = run('revealmap-build', extra={'CHAOS_SITE_DIR': os.path.join(tmp, 'nosite')})
        check(r.returncode != 0 and 'no site folder' in r.stderr, 'no site: named: ' + r.stderr)
        check(not os.path.exists(os.path.join(stub, 'calls')), 'a refusal ran nothing')

        r = run('revealmap-build')
        check(r.returncode == 0 and kv(r).get('revealmap') == 'built' and len(os.listdir(out)) == 1 and os.path.isfile(ptr)
              and stat.S_IMODE(os.stat(out).st_mode) == 0o755, 'revealmap-build: ' + r.stdout + r.stderr)
        k = kv(run('revealmap-status'))
        check(k.get('file') == 'yes' and k.get('tiles') == '9' and k.get('built', '') != '', 'status after a build: %r' % k)
        run('revealmap-build', '--force')
        with open(os.path.join(stub, 'calls')) as f:
            c = f.read()
        check('gen_revealed_map %s --out %s --pointer %s --force\n' % (server, out, ptr) in c, '--force is passed on: ' + c)
        r = run('revealmap-build', extra={'STUB_RMFAIL': '1'})
        check(r.returncode != 0 and 'unchanged' in r.stderr and os.path.isfile(ptr), 'a failed build leaves the file in use: ' + r.stderr)

        # launch: either switch off deletes the file and the pointer, and nothing else
        with open(os.path.join(out, 'keep.txt'), 'w') as f:
            f.write('x')
        for text in (beta.replace('\tenabled = true', '\tenabled = false'), beta.replace('\trevealMap = true', '\trevealMap = false')):
            check(text != beta, 'the switch is in beta_config.lua')
            config(beta)
            run('revealmap-build')
            config(text)
            r = run('revealmap-build')
            check(r.returncode == 0 and kv(r).get('revealmap') == 'off' and not os.path.exists(ptr) and os.listdir(out) == ['keep.txt'],
                  'off: the file and the pointer are deleted: ' + r.stdout + r.stderr)


def test_botmap():
    """chaos-ctl.sh botmap-build / botmap-status (O727): the tile folder named with a secret token under the site, the pointer in the server's data
    folder, a failed build leaving the map in use alone, --rotate, the refusals, the status lines and the page address"""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        site = os.path.join(tmp, 'site')
        bstate = os.path.join(tmp, 'bstate')
        os.makedirs(stub)
        os.makedirs(os.path.join(server, 'data'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        os.makedirs(site)
        with open(os.path.join(repo, 'server', 'tools', 'gen_bot_map_tiles.py'), 'w') as f:
            f.write(BOTMAP_TOOL_STUB)
        shutil.copy(os.path.join(HERE, '..', 'tools', 'bot_live.py'), os.path.join(repo, 'server', 'tools', 'bot_live.py'))
        # python3 wrapper: the CI runner of this test has no numpy / Pillow, the tool is a stub, so the dependency check of
        # botmap-build is answered yes and every other call goes to the real python3
        py3 = testskip.which('python3')
        pywrap = '#!/bin/bash\nif [ "$1" = -I ] && [ "$2" = -c ] && [ "$3" = "import numpy, PIL" ]; then exit 0; fi\nexec %s "$@"\n' % py3
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL), ('python3', pywrap)):
            pth = os.path.join(stub, name)
            with open(pth, 'w') as f:
                f.write(body)
            os.chmod(pth, 0o755)
        senv = os.path.join(tmp, 'site.env')
        with open(senv, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.example.org/   # the site\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'server.log'), CHAOS_SITE_DIR=site,
                   CHAOS_SITE_ENV=senv, CHAOS_BOTMAP_STATE=bstate)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BOTLIVE_DIR'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True, text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'botmap_calls')
            return open(p).read() if os.path.exists(p) else ''

        def status(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)

        # status before anything: no bots, no map, the page address from the site settings
        r = run('botmap-status')
        st = status(r)
        check(r.returncode == 0 and st.get('bots') == '0' and st.get('stale') == '0' and st.get('map') == 'no' and st.get('floors') == '0',
              'botmap-status: nothing yet: ' + r.stdout + r.stderr)
        check(st.get('page') == 'https://www.example.org/page?plugin=chaos&p=botmap', 'botmap-status: the staff page address: ' + r.stdout)
        # bots in the live folder: live and stale ones are counted
        live = os.path.join(server, 'data', 'chaos_botlive')
        os.makedirs(live)
        now = int(time.time())
        for name, age in (('Tester Abc', 5), ('Tester Bcd', 300), ('Tester Cde', 4000)):
            with open(os.path.join(live, 'tester-%s.json' % name[-3:].lower()), 'w') as f:
                f.write(json.dumps({'v': 1, 'name': name, 'class': 'Ranger', 'level': 5, 'pos': [1, 2, 7], 'goal': 'Hunt', 't': now - age, 'src': 'py'}) + '\n')
        r = run('botmap-status')
        check(status(r).get('bots') == '2' and status(r).get('stale') == '1', 'botmap-status: two bots, one stale, the old one dropped: ' + r.stdout)

        # refusals
        for bad in (('--levels',), ('--levels', '0'), ('--levels', '9'), ('--levels', 'x'), ('--floors', '7;id'), ('--floors', '1,2,'), ('--floors', '100'),
                    ('--yes',), ('../x',), ('--rotate', 'now')):
            check(run('botmap-build', *bad).returncode != 0, 'botmap-build refuses %r' % (bad,))
        check(run('botmap-status', 'x').returncode != 0, 'botmap-status takes no argument')
        check(calls() == '', 'a refused build ran nothing')
        r = run('botmap-build', extra={'CHAOS_REPO': os.path.join(tmp, 'norepo')})
        check(r.returncode != 0 and 'gen_bot_map_tiles.py' in r.stderr, 'no tool: named in the refusal: ' + r.stderr)

        # a dry run writes nothing
        r = run('botmap-build', '--dry-run', '--levels', '4', '--floors', '7,8')
        check(r.returncode == 0 and 'dry run: 2 floors' in r.stdout and '--dry-run' in calls() and '--floors 7,8' in calls() and '--levels 4' in calls(),
              'a dry run passes its options: ' + r.stdout + r.stderr + calls())
        check(os.listdir(site) == [] and not os.path.exists(bstate + '/token'), 'a dry run writes no folder and no token')

        # a build
        r = run('botmap-build')
        check(r.returncode == 0 and 'botmap-built:' in r.stdout, 'botmap-build: ' + r.stdout + r.stderr)
        tok = open(os.path.join(bstate, 'token')).read().strip()
        check(re.fullmatch(r'[0-9a-f]{32}', tok) is not None and stat.S_IMODE(os.stat(os.path.join(bstate, 'token')).st_mode) == 0o600,
              'the token: 32 hex digits, mode 600')
        dest = os.path.join(site, 'botmap-' + tok)
        check(os.path.isfile(os.path.join(dest, '7', '0', '0', '0.png')) and os.path.isfile(os.path.join(dest, 'meta.json')),
              'the tiles are in botmap-TOKEN under the site')
        check(stat.S_IMODE(os.stat(dest).st_mode) == 0o755 and stat.S_IMODE(os.stat(os.path.join(dest, 'meta.json')).st_mode) == 0o644,
              'readable by the web server')
        check([n for n in os.listdir(site) if n.startswith('.botmap')] == [], 'no temporary folder is left')
        c = calls()
        check('--url botmap-' + tok in c and '--out ' in c and '--pointer ' + os.path.join(bstate, 'pointer.new') in c and server in c,
              'the tool got the server, the url and the pointer: ' + c)
        ptr = os.path.join(server, 'data', 'chaos_botmap.json')
        check(os.path.isfile(ptr) and json.load(open(ptr))['url'] == 'botmap-' + tok and stat.S_IMODE(os.stat(ptr).st_mode) == 0o644,
              'the pointer is in the server data folder')
        check('page=https://www.example.org/page?plugin=chaos&p=botmap' in r.stdout, 'the build prints the staff page address: ' + r.stdout)
        r = run('botmap-status')
        st = status(r)
        check(st.get('map') == 'yes' and st.get('floors') == '2' and st.get('folder') == 'botmap-' + tok and st.get('built', '') != ''
              and st.get('size_mb', '') != '', 'status after a build: ' + r.stdout)
        check(tok not in r.stdout.replace('botmap-' + tok, ''), 'the token appears only inside the folder name')

        # a second build keeps the token; a failed one leaves the map in use alone
        r = run('botmap-build')
        check(r.returncode == 0 and open(os.path.join(bstate, 'token')).read().strip() == tok, 'a second build keeps the token')
        r = run('botmap-build', extra={'STUB_BMFAIL': '1'})
        check(r.returncode != 0 and 'unchanged' in r.stderr and os.path.isfile(os.path.join(dest, 'meta.json'))
              and [n for n in os.listdir(site) if n.startswith('.botmap')] == [] and json.load(open(ptr))['url'] == 'botmap-' + tok,
              'a failed build leaves the folder and the pointer as they were: ' + r.stdout + r.stderr)
        # --rotate
        r = run('botmap-build', '--rotate')
        tok2 = open(os.path.join(bstate, 'token')).read().strip()
        check(r.returncode == 0 and tok2 != tok and os.path.isdir(os.path.join(site, 'botmap-' + tok2)) and not os.path.exists(dest)
              and json.load(open(ptr))['url'] == 'botmap-' + tok2, '--rotate: a new token, the old folder is gone, the pointer follows')
        # no imaging libraries: a named refusal before anything is made
        broken = os.path.join(tmp, 'broken')
        os.makedirs(broken)
        with open(os.path.join(broken, 'python3'), 'w') as f:
            f.write('#!/bin/bash\nfor a in "$@"; do [ "$a" = "import numpy, PIL" ] && exit 1; done\nexec ' + testskip.which('python3') + ' "$@"\n')
        os.chmod(os.path.join(broken, 'python3'), 0o755)
        n0 = len(calls())
        r = run('botmap-build', extra={'PATH': broken + ':' + env['PATH']})
        check(r.returncode != 0 and 'botmap-needs-pillow' in r.stderr and len(calls()) == n0,
              'no numpy / Pillow: a named refusal, the tool did not run: ' + r.stderr)


def test_testers():
    """chaos-ctl.sh testers: refusals, the helper copied and removed, the run started and stopped, cleanup"""
    import signal
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        state = os.path.join(tmp, 'tstate')
        os.makedirs(stub)
        os.makedirs(os.path.join(server, 'data', 'scripts'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(repo, 'server', 'tools', 'testers.py'), 'w') as f:
            f.write(TESTERS_STUB)
        for name in ('tester_helper.lua', 'tester_helper_core.lua'):
            with open(os.path.join(repo, 'server', 'tools', name), 'w') as f:
                f.write('-- ' + name + '\nHELPER_VERSION = 7\n')
        cfg = os.path.join(server, 'config.lua')
        with open(cfg, 'w') as f:
            f.write('-- clientGuardAllowDevKey = true\nclientGuardAllowDevKey = false\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        key = os.path.join(tmp, 'tester-client-key')
        log = os.path.join(tmp, 'server.log')
        with open(log, 'w') as f:
            f.write('Loading config\nserver online\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql',
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=log, CHAOS_TESTER_KEY=key, CHAOS_TESTER_STATE=state,
                   CHAOS_TESTER_LOG=os.path.join(tmp, 'testers.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def tcalls():
            p = os.path.join(stub, 'testers_calls')
            return open(p).read() if os.path.exists(p) else ''

        helper = os.path.join(server, 'data', 'scripts', 'zz_tester_helper.lua')
        r = run('testers', 'start')
        check(r.returncode != 0 and 'read -rsp' in r.stderr and key in r.stderr,
              'testers: no key file, the read -rs command is shown: ' + r.stderr)
        with open(key, 'w') as f:
            f.write('ab' * 32 + '\n')
        os.chmod(key, 0o644)
        r = run('testers', 'start')
        check(r.returncode != 0 and 'readable by group or others' in r.stderr, 'testers: a readable key file is refused')
        os.chmod(key, 0o600)
        with open(cfg, 'a') as f:
            f.write('clientGuardAllowDevKey = true\n')
        r = run('testers', 'start')
        check(r.returncode != 0 and 'clientGuardAllowDevKey' in r.stderr, 'testers: the development key is refused')
        with open(cfg, 'w') as f:
            f.write('clientGuardAllowDevKey = false\n')
        for bad in (('151',), ('0',), ('5', '0'), ('5', '2000'), ('x',), ('5', '5', '5'), ('--restart', 'x'),
                    ('--restart', '5000')):
            check(run('testers', 'start', *bad).returncode != 0, 'testers start refused: %r' % (bad,))
        check(run('testers', 'fly').returncode != 0, 'testers: an unknown subcommand is refused')
        r = run('testers', 'start', '5', '2')
        check(r.returncode != 0 and 'helper-not-loaded' in r.stderr and '--restart' in r.stderr,
              'testers: a helper not loaded since the server start is refused: ' + r.stderr)
        check(not os.path.exists(helper), 'a refused start leaves no helper in data/scripts')
        check(tcalls() == '', 'nothing refused ran testers.py')

        with open(log, 'a') as f:
            f.write('[tester-helper] running (TEST ONLY)\n')
        r = run('testers', 'start', '5', '2')
        check(r.returncode != 0 and 'helper-not-loaded' in r.stderr, 'testers: an older helper copy without a version counts as not loaded')
        hv = '7'
        with open(log, 'a') as f:
            f.write('[tester-helper] running v%s (TEST ONLY)\n' % hv)
        r = run('testers', 'start', '5', '2')
        check(r.returncode == 0 and 'tester bots: 5 for 2 minutes' in r.stdout, 'testers start: ' + r.stdout + r.stderr)
        check(os.path.exists(helper) and os.path.exists(helper.replace('helper.lua', 'helper_core.lua')),
              'the helper is copied into data/scripts')
        pid = int(open(os.path.join(state, 'run.pid')).read())
        try:
            check(oct(os.stat(state).st_mode & 0o777) == '0o700', 'the state folder is root only')
            for _ in range(50):
                if 'run --key-file' in tcalls():
                    break
                time.sleep(0.1)
            calls = tcalls()
            check('setup --count 5 --server-dir ' + server in calls, 'setup of 5 testers: ' + calls)
            check('run --key-file %s --server-dir %s' % (key, server) in calls and '--minutes 2 --count 5' in calls,
                  'the run: the key file path, minutes, count: ' + calls)
            check('--scenarios ' in calls and 'server/tools/tester_scenarios.json' in calls,
                  'the run gets the coverage table: ' + calls)
            check('--keystones' not in calls, 'a plain start has no --keystones: ' + calls)
            live = os.path.join(server, 'data', 'chaos_botlive')
            check('--live-dir ' + live in calls, 'the run gets the folder of the bots\' live state (O727): ' + calls)
            check(os.path.isdir(live) and oct(os.stat(live).st_mode & 0o777) == '0o755', 'the live folder exists, readable by the web server')
            for name, src in (('tester-aaa.json', 'py'), ('tester-bbb.json', 'cs')):
                with open(os.path.join(live, name), 'w') as f:
                    f.write('{"name":"x","src":"%s"}\n' % src)
            check('--journey' not in calls, 'a plain start has no --journey: ' + calls)
            check('ab' * 32 not in calls and 'secret' not in calls, 'no key and no password on a command line')
            check('db=yes' in calls, 'the database settings reach testers.py by the environment')
            check(os.getpgid(pid) == pid, 'the run has its own process group')
            with open(log, 'a') as f:
                f.write('[tester-helper] testers online: 3\n[tester-helper] testers online: 4\n')
            r = run('testers', 'status', extra={'STUB_BOTS': '5'})
            out = dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)
            check(out.get('running') == 'yes' and out.get('pid') == str(pid) and out.get('bots') == '5'
                  and out.get('helper') == 'copied' and out.get('helper_loaded') == 'yes', 'testers status: ' + r.stdout)
            check(out.get('online_server') == '4', 'testers status: the helper\'s last console count: ' + r.stdout)
            r = run('testers', 'start', '5', '2')
            check(r.returncode != 0 and 'already running' in r.stderr, 'a second start is refused')
            # a wait of 5 s: the stop itself can take over a second on a slow runner, and the wait counts from the stop
            r = run('testers', 'cleanup', '--yes', extra={'CHAOS_TESTERS_STOP_WAIT': '5'})
            check(r.returncode == 0 and 'waiting' in r.stdout, 'cleanup right after a stop waits, then deletes: '
                  + r.stdout + r.stderr)
            check(not os.path.exists(helper), 'cleanup stopped the run and removed the helper')
            dead = False
            for _ in range(50):
                try:
                    os.kill(pid, 0)
                except OSError:
                    dead = True
                    break
                time.sleep(0.1)
            check(dead, 'stop ended the run')
        finally:
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass
        r = run('testers', 'stop')
        check(r.returncode == 0 and not os.path.exists(helper), 'stop when nothing runs is fine')
        live = os.path.join(server, 'data', 'chaos_botlive')
        check(not os.path.exists(os.path.join(live, 'tester-aaa.json')) and os.path.exists(os.path.join(live, 'tester-bbb.json')),
              'testers stop removes the files of the tester bots (src py) and leaves the journey bots\'')
        with open(os.path.join(state, 'stopped'), 'w') as f:
            f.write('%d\n' % (time.time() - 600))
        before = tcalls()
        r = run('testers', 'cleanup')
        check(r.returncode == 0 and 'cleanup --state %s --dry-run' % state in tcalls()[len(before):]
              and 'nothing deleted' in r.stdout, 'cleanup without --yes only lists: ' + r.stdout + r.stderr)
        before = tcalls()
        r = run('testers', 'cleanup', '--yes')
        new = tcalls()[len(before):]
        check(r.returncode == 0 and 'cleanup --state ' + state in new and '--dry-run' not in new,
              'cleanup --yes deletes: ' + new)
        check(run('testers', 'cleanup', '--all').returncode != 0, 'cleanup: an unknown option is refused')
        r = run('testers', 'report')
        check(r.returncode == 0 and 'report --state %s --log %s' % (state, log) in tcalls(), 'report reads the log')
        r = run('testers', 'log')
        check(r.returncode != 0 and 'no activity log yet' in r.stderr, 'log: none yet, refused')
        os.makedirs(os.path.join(state, 'runs'), exist_ok=True)
        for stamp, body in (('20261022-100000', 'old\n'), ('20261022-110000', ''.join('line %d\n' % i for i in range(300)))):
            with open(os.path.join(state, 'runs', 'run-%s.log' % stamp), 'w') as f:
                f.write(body)
        r = run('testers', 'log', '5')
        check(r.returncode == 0 and 'run-20261022-110000.log (300 lines)' in r.stdout and 'line 299' in r.stdout
              and 'line 294' not in r.stdout and 'old' not in r.stdout, 'log: the newest run, its last N lines:\n' + r.stdout)
        r = run('testers', 'log', '0')
        check(r.returncode != 0, 'log: N 0 refused')
        r = run('testers', 'log', 'x;id')
        check(r.returncode != 0, 'log: N not a number refused')

        # --keystones (O249): the run gets the flag; without it none; a wrong order of options is refused
        before = tcalls()
        r = run('testers', 'start', '2', '1', '--keystones', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'keystones and masteries first' in r.stdout, 'start --keystones: ' + r.stdout + r.stderr)
        pid = int(open(os.path.join(state, 'run.pid')).read())
        for _ in range(50):
            if 'run --key-file' in tcalls()[len(before):]:
                break
            time.sleep(0.1)
        new = tcalls()[len(before):]
        check('--scenarios' in new and new.split('--scenarios', 1)[1].split()[1:2] == ['--keystones'],
              'the run gets --keystones after the table: ' + new)
        r = run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        check(run('testers', 'start', '--keystones', 'x').returncode != 0, 'start: a word that is not a number is refused')

        # --journey (O654): fresh characters at --level in the temple of Cinderhold; the run gets the flag after the table; a run of its own
        for bad in (('--journey', '--checks'), ('--journey', '--closed'), ('--journey', '--keystones'), ('--level',), ('--level', 'x'),
                    ('--level', '0'), ('--level', '9999')):
            check(run('testers', 'start', '2', '1', *bad).returncode != 0, 'start refused: %r' % (bad,))
        for stubbots, setup_wanted in (('0', True), ('5', False)):
            before = tcalls()
            r = run('testers', 'start', '2', '1', '--journey', '--level', '12', extra={'STUB_BOTS': stubbots})
            check(r.returncode == 0 and 'levelling journey on foot from level 12' in r.stdout, 'start --journey: ' + r.stdout + r.stderr)
            pid = int(open(os.path.join(state, 'run.pid')).read())
            for _ in range(50):
                if 'run --key-file' in tcalls()[len(before):]:
                    break
                time.sleep(0.1)
            new = tcalls()[len(before):]
            check(('setup --count 2' in new and '--journey --levels 12' in new) == setup_wanted,
                  'the setup of journey characters (level 12, in the temple) only when none were made: ' + new)
            check('--scenarios' in new and new.split('--scenarios', 1)[1].split()[1:2] == ['--journey'],
                  'the run gets --journey after the table: ' + new)
            run('testers', 'stop')
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass

        # --checks (O110): the run gets the flag after the table; both flags together give both
        before = tcalls()
        r = run('testers', 'start', '2', '1', '--checks', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'system checks' in r.stdout, 'start --checks: ' + r.stdout + r.stderr)
        pid = int(open(os.path.join(state, 'run.pid')).read())
        for _ in range(50):
            if 'run --key-file' in tcalls()[len(before):]:
                break
            time.sleep(0.1)
        new = tcalls()[len(before):]
        check('--scenarios' in new and new.split('--scenarios', 1)[1].split()[1:2] == ['--checks'],
              'the run gets --checks after the table: ' + new)
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass

        # --guided (O820): 4 bots unless N is given, the flag after --live-dir; a run of its own; closed rows SKIP while the switch is off
        for bad in (('--guided', '--journey'), ('--guided', '--checks'), ('--guided', '--keystones'), ('--journey', '--guided')):
            r = run('testers', 'start', '2', '1', *bad)
            check(r.returncode != 0 and 'a run of its own' in r.stderr, 'start refused: %r: %s' % (bad, r.stderr))
        before = tcalls()
        r = run('testers', 'start', '--guided', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'tester bots: 4 for 60 minutes' in r.stdout and 'guided run' in r.stdout and 'closed test mode' not in r.stdout,
              'start --guided: 4 bots by default: ' + r.stdout + r.stderr)
        pid = int(open(os.path.join(state, 'run.pid')).read())
        for _ in range(50):
            if 'run --key-file' in tcalls()[len(before):]:
                break
            time.sleep(0.1)
        new = tcalls()[len(before):]
        check('--count 4 ' in new and new.split('--live-dir', 1)[1].split()[1:2] == ['--guided'] and '--closed' not in new,
              'the run gets --count 4 and --guided after the live folder: ' + new)
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass

        # closed test mode (O582): the switch file, off by default, and --closed only with it on
        flag = os.path.join(server, 'data', 'chaos_testers_closed')
        r = run('testers', 'closed', 'status')
        check(r.returncode == 0 and r.stdout.strip() == 'closed=off', 'closed status: off by default: ' + r.stdout + r.stderr)
        before = tcalls()
        r = run('testers', 'start', '2', '1', '--closed', extra={'STUB_BOTS': '5'})
        check(r.returncode != 0 and 'closed test mode is off' in r.stderr and not os.path.exists(helper)
              and not os.path.exists(os.path.join(state, 'run.pid')), 'start --closed with the switch off is refused: ' + r.stderr)
        check(tcalls() == before, 'nothing ran')
        check(run('testers', 'closed', 'maybe').returncode != 0 and run('testers', 'closed', 'on', 'x').returncode == 0,
              'closed: an unknown word is refused')
        r = run('testers', 'closed', 'on')
        check(r.returncode == 0 and r.stdout.startswith('closed=on') and open(flag).read().strip() == 'on', 'closed on: ' + r.stdout)
        check(oct(os.stat(flag).st_mode & 0o777) == '0o644', 'the server reads the switch: mode 644')
        check(run('testers', 'closed', 'status').stdout.strip() == 'closed=on', 'closed status: on')
        check(run('testers', 'status', extra={'STUB_BOTS': '5'}).stdout.count('closed=on') == 1, 'testers status shows the switch')
        before = tcalls()
        r = run('testers', 'start', '2', '1', '--closed', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'closed test mode' in r.stdout, 'start --closed with the switch on: ' + r.stdout + r.stderr)
        pid = int(open(os.path.join(state, 'run.pid')).read())
        for _ in range(50):
            if 'run --key-file' in tcalls()[len(before):]:
                break
            time.sleep(0.1)
        new = tcalls()[len(before):]
        check('--scenarios' in new and new.split('--scenarios', 1)[1].split()[1:2] == ['--closed'],
              'the run gets --closed after the table: ' + new)
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        # O820: a guided run with the switch on gets --closed by itself (its closed rows run); N given wins over the 4
        before = tcalls()
        r = run('testers', 'start', '3', '90', '--guided', '--restart', '300', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'tester bots: 3 for 90 minutes' in r.stdout and 'closed test mode' in r.stdout and 'guided run' in r.stdout,
              'start --guided with the switch on: ' + r.stdout + r.stderr)
        pid = int(open(os.path.join(state, 'run.pid')).read())
        for _ in range(50):
            if 'run --key-file' in tcalls()[len(before):]:
                break
            time.sleep(0.1)
        new = tcalls()[len(before):]
        check('--count 3 ' in new and '--closed' in new and '--guided' in new, 'the guided run gets --closed while the switch is on: ' + new)
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        r = run('testers', 'closed', 'off')
        check(r.returncode == 0 and r.stdout.startswith('closed=off') and open(flag).read().strip() == 'off', 'closed off: ' + r.stdout)
        check(run('testers', 'closed', 'status').stdout.strip() == 'closed=off', 'closed status: off again')
        with open(flag, 'w') as f:
            f.write(' ON \n')
        check(run('testers', 'closed', 'status').stdout.strip() == 'closed=on', 'the word on, any case')
        with open(flag, 'w') as f:
            f.write('onn\n')
        check(run('testers', 'closed', 'status').stdout.strip() == 'closed=off', 'anything but the word on is off')
        os.unlink(flag)

        # testers count as players (O797): a timed switch, off by default, an end time in the file, off by itself
        cflag = os.path.join(server, 'data', 'chaos_testers_counted')

        def kv(out):
            return dict(l.split('=', 1) for l in out.splitlines() if '=' in l and ' ' not in l.split('=', 1)[0])

        r = run('testers', 'counted', 'status')
        check(r.returncode == 0 and kv(r.stdout).get('counted') == 'off' and 'Contar como jogadores: desligado' in r.stdout
              and not os.path.exists(cflag), 'counted status: off by default: ' + r.stdout + r.stderr)
        check(run('testers', 'status', extra={'STUB_BOTS': '5'}).stdout.count('counted=off') == 1, 'testers status shows counted=off')
        for bad in (('on', '0'), ('on', '13'), ('on', 'x'), ('on', '4', '5'), ('maybe',), ('off', 'x')):
            r = run('testers', 'counted', *bad)
            check(r.returncode != 0 and not os.path.exists(cflag), 'counted %s is refused: %s' % (' '.join(bad), r.stderr))
        t0 = int(time.time())
        r = run('testers', 'counted', 'on')
        until = int(open(cflag).read().strip()) if os.path.exists(cflag) else 0
        check(r.returncode == 0 and kv(r.stdout).get('counted') == 'on' and t0 + 4 * 3600 <= until <= int(time.time()) + 4 * 3600,
              'counted on: 4 hours by default: ' + r.stdout + r.stderr)
        check(oct(os.stat(cflag).st_mode & 0o777) == '0o644', 'the server reads the counted switch: mode 644')
        check('Contar como jogadores: LIGADO, faltam ' in r.stdout and 'o recorde, a fila e as métricas nunca' in r.stdout,
              'counted on: the pt-BR line with the time left: ' + r.stdout)
        check(kv(r.stdout).get('counted_left_min') in ('240', '239'), 'counted on: 240 minutes left: ' + r.stdout)
        st = run('testers', 'status', extra={'STUB_BOTS': '5'}).stdout
        check(kv(st).get('counted') == 'on' and kv(st).get('counted_left_min') in ('240', '239'), 'testers status shows the switch: ' + st)
        r = run('testers', 'counted', 'on', '12')
        until = int(open(cflag).read().strip())
        check(r.returncode == 0 and until - int(time.time()) > 11 * 3600 + 3500, 'counted on 12: twelve hours')
        r = run('testers', 'counted', 'off')
        check(r.returncode == 0 and kv(r.stdout).get('counted') == 'off' and not os.path.exists(cflag), 'counted off removes the file')
        for text, label in ((str(int(time.time()) - 10), 'an end past'), (str(int(time.time()) + 14 * 3600), 'an end 14 h ahead'),
                            ('on', 'a word'), ('12x', 'a letter')):
            with open(cflag, 'w') as f:
                f.write(text + '\n')
            check(kv(run('testers', 'counted', 'status').stdout).get('counted') == 'off', label + ' is off')
        os.unlink(cflag)
        # start --counted: the run's minutes plus 15, the run's stop turns it off; at most 720 minutes
        r = run('testers', 'start', '2', '721', '--counted', extra={'STUB_BOTS': '5'})
        check(r.returncode != 0 and 'at most 720' in r.stderr and not os.path.exists(cflag), 'start --counted over 720 minutes is refused')
        r = run('testers', 'start', '2', '30', '--counted', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'counted as players' in r.stdout, 'start --counted: ' + r.stdout + r.stderr)
        until = int(open(cflag).read().strip()) if os.path.exists(cflag) else 0
        check(abs(until - (int(time.time()) + 45 * 60)) <= 5, 'start --counted: the switch ends at the run end plus 15 minutes')
        pid = int(open(os.path.join(state, 'run.pid')).read())
        r = run('testers', 'stop')
        check(r.returncode == 0 and not os.path.exists(cflag) and 'testers count as players: off' in r.stdout,
              "the run's stop turns the switch off: " + r.stdout)
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        # a switch the owner set by hand outlives a run without --counted
        run('testers', 'counted', 'on', '2')
        r = run('testers', 'start', '2', '1', extra={'STUB_BOTS': '5'})
        pid = int(open(os.path.join(state, 'run.pid')).read())
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        check(os.path.exists(cflag), "a stop of a run without --counted leaves the owner's switch on")
        # --counted on a switch already on: the run takes it over and its stop turns it off
        r = run('testers', 'start', '2', '1', '--counted', extra={'STUB_BOTS': '5'})
        pid = int(open(os.path.join(state, 'run.pid')).read())
        run('testers', 'stop')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        check(not os.path.exists(cflag), 'a run with --counted turns the switch off at its stop')

        # not loaded, with --restart: the restart countdown is queued, the bots wait for it
        with open(log, 'a') as f:
            f.write('Loading config\n')
        r = run('testers', 'start', '3', '1', '--restart', '5', extra={'STUB_BOTS': '5'})
        check(r.returncode == 0 and 'starting in 35 s' in r.stdout, 'start --restart: ' + r.stdout + r.stderr)
        check('The server restarts in 5 seconds' in open(os.path.join(server, 'remote.cmd')).read(),
              'the restart countdown is announced')
        pid = int(open(os.path.join(state, 'run.pid')).read())
        r = run('testers', 'stop')
        check(r.returncode == 0 and not os.path.exists(helper), 'stop removes the helper')
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass
        time.sleep(6)  # the stub restart countdown runs out inside the folder


METRICS_MYSQL = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case "$*" in
  *chaos_progress_metrics*)
    case "${STUB_METRICS_FAIL:-}" in
      table) echo "ERROR 1146 (42S02) at line 1: Table 'chaos.chaos_progress_metrics' doesn't exist" >&2; exit 1 ;;
      db) echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1 ;;
    esac
    cat "$STUB/metrics.tsv" ;;
esac
'''

# synthetic counters: no real player, name or account
METRICS_ROWS = [
    ('churn', '1-5', 'gone', 30), ('churn', '1-5', 'active', 10), ('churn', '6-10', 'gone', 5),
    ('churn', '6-10', 'active', 15), ('churn', '11-15', 'gone', 0), ('churn', '11-15', 'active', 0),
    ('churn', '101-150', 'gone', 1), ('churn', '101-150', 'active', 3),
    ('meta', 'churn_at', '', 1760000000), ('meta', 'churn_days', '', 14),
    ('death_area', 'Ember Caves', '6-10', 12), ('death_area', 'Ember Caves', '11-15', 3),
    ('death_area', 'Frost Hold', '6-10', 20),
    ('death_monster', 'Dragon', '11-15', 9), ('death_monster', 'Rat', '1-5', 40),
    ('session1', '5', '', 6), ('session1', '10', '', 2), ('session1', '30', '', 2), ('session1', 'inf', '', 1),
    ('ttl', '10', '10', 10), ('ttl', '10', '20', 10), ('ttl', '25', '60', 4),
    # O437 retention: one old cohort day (20089 = 2025-01-01, the day the counters began) so every window is over
    ('meta', 'retain_since', '', 20089), ('cohort', '20250101', '', 20), ('retain', 'd1', '20250101', 8),
    ('retain', 'd2_7', '20250101', 5), ('retain', 'd8_30', '20250101', 6), ('retain', 'in7', '20250101', 10),
    ('retain', 'in30', '20250101', 12),
]


FEEDBACK_MYSQL = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case " $* " in *" -e "*) ;; *) cat > "$STUB/stdin"; echo "STDIN: $(cat "$STUB/stdin")" >> "$STUB/calls" ;; esac
case "$*" in
  *"FROM chaos_reports"*) [ -z "${STUB_FB_FAIL:-}" ] || { echo "ERROR 2002 can't connect" >&2; exit 1; }
    cat "$STUB/feedback.tsv" ;;
esac
if grep -q "UPDATE chaos_reports" "$STUB/stdin" 2>/dev/null; then echo "${STUB_FB_ROWS:-1}"; fi
'''


NEWPLAYER_MYSQL = r'''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case "$*" in
  *"FROM \`chaos_survey\`"*)
    case "${STUB_NP_FAIL:-}" in
      table) echo "ERROR 1146 (42S02) at line 1: Table 'chaos.chaos_survey' doesn't exist" >&2; exit 1 ;;
      db) echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1 ;;
    esac
    cat "$STUB/survey.tsv" ;;
  *"FROM \`players\`"*)
    [ -z "${STUB_NP_FAIL:-}" ] || { echo "ERROR 2002 (HY000): Can't connect" >&2; exit 1; }
    cat "$STUB/funnel.tsv" ;;
esac
'''


def test_newplayer():
    """chaos-ctl.sh newplayer-funnel / survey (O374, server/tools/newplayer_report.py); synthetic rows only"""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'newplayer_report.py'), os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', NEWPLAYER_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(stub, 'funnel.tsv'), 'w') as f:
            f.write('0\t0\t1\t1\t1\t1\t0\t40\n2\t1\t1\t1\t5\t4\t2\t8\n3\t2\t0\t1\t0\t0\t0\t12\n')
        with open(os.path.join(stub, 'survey.tsv'), 'w') as f:
            f.write('20\tanswered\t4\t1\t21\t95\t1790000000\tWhere is the bank?\n20\tskipped\t0\t-1\t20\t60\t1790000000\t\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo,
                   CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_NP_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def reset():
            if os.path.exists(os.path.join(stub, 'calls')):
                os.unlink(os.path.join(stub, 'calls'))

        r = run('newplayer-funnel')
        check(r.returncode == 0 and 'Characters: 60' in r.stdout and 'last 30 days' in r.stdout,
              'newplayer-funnel: text, 30 days by default: ' + r.stdout + r.stderr)
        q = calls()
        check('GROUP BY `reach`' in q and '`rs`.`key` = 7102831' in q, 'newplayer-funnel: the grouped query: ' + q)
        for column in ('`name`', 'account', 'lastip', 'email'):
            check(column not in q, 'newplayer-funnel never reads ' + column)
        check('secret' not in q, 'newplayer-funnel: the password is not on a command line')
        reset()
        r = run('newplayer-funnel', '--days', '90', '--json')
        d = json.loads(r.stdout or '{}')
        check(r.returncode == 0 and d.get('ok') and d.get('days') == 90 and d.get('characters') == 60,
              'newplayer-funnel --json --days 90: ' + r.stdout)
        r = run('newplayer-funnel', '--pt')
        check(r.returncode == 0 and 'Personagens: 60' in r.stdout, 'newplayer-funnel --pt')
        reset()
        r = run('survey', '--pt')
        check(r.returncode == 0 and 'Pesquisa do nível 20: 1 responderam, 1 pularam' in r.stdout
              and 'Where is the bank?' in r.stdout, 'survey --pt: ' + r.stdout + r.stderr)
        q = calls()
        check('FROM `chaos_survey`' in q and 'account_id' not in q, 'survey: the query reads no account: ' + q)
        r = run('survey', '--json', '--texts', '5', '--days', '7')
        d = json.loads(r.stdout or '{}')
        check(r.returncode == 0 and d.get('answers') == 2 and d.get('days') == 7, 'survey --json: ' + r.stdout)
        r = run('survey', '--json', extra={'STUB_NP_FAIL': 'table'})
        check(r.returncode == 1 and json.loads(r.stdout or '{}') == {'ok': False, 'error': 'no-table'},
              'survey: no table: ' + r.stdout)
        r = run('newplayer-funnel', '--json', extra={'STUB_NP_FAIL': 'db'})
        check(r.returncode == 1 and json.loads(r.stdout or '{}') == {'ok': False, 'error': 'database'},
              'newplayer-funnel: database down: ' + r.stdout)
        reset()
        for args in (('newplayer-funnel', '--days'), ('newplayer-funnel', '--days', '0'), ('newplayer-funnel', '--days', '3651'),
                     ('newplayer-funnel', '--days', '1;id'), ('newplayer-funnel', '--days', '$(id)'),
                     ('newplayer-funnel', '--texts', '5'), ('newplayer-funnel', 'x'), ('survey', '--texts', '501'),
                     ('survey', '--texts', 'x'), ('survey', '--bogus'), ('survey', '--days', '99999')):
            r = run(*args)
            check(r.returncode != 0, 'refuses %r' % (args,))
        check(calls() == '', 'a refused call never reaches the database')


HEALTH_MYSQL = r'''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case " $* " in *" -e "*) q="$*" ;; *) q=$(cat); echo "STDIN: $q" >> "$STUB/calls" ;; esac
case "$q" in
  *chaos_telemetry_place*)
    [ "${STUB_FD_FAIL:-}" != table ] || { echo "ERROR 1146 (42S02): Table 'chaos.chaos_telemetry_place' doesn't exist" >&2; exit 1; }
    cat "$STUB/fd.tsv" ;;
  *chaos_telemetry_online*)
    case "${STUB_GH_FAIL:-}" in
      table) echo "ERROR 1146 (42S02) at line 1: Table 'chaos.chaos_telemetry_area' doesn't exist" >&2; exit 1 ;;
      db) echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1 ;;
    esac
    cat "$STUB/gh.tsv" ;;
  *"'sw'"*) [ -z "${STUB_BR_FAIL:-}" ] || exit 1; cat "$STUB/sw.tsv" ;;
  *chaos_telemetry_class*)
    [ "${STUB_BR_FAIL:-}" != table ] || { echo "ERROR 1146 (42S02): Table 'chaos.chaos_telemetry_class' doesn't exist" >&2; exit 1; }
    cat "$STUB/br.tsv" ;;
esac
'''


def test_health_balance():
    """chaos-ctl.sh game-health (O397) and balance-report (O398); synthetic rows only"""
    import getpass
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        sysd = os.path.join(tmp, 'systemd')
        baldir = os.path.join(tmp, 'balance')
        botdata = os.path.join(tmp, 'botdata')
        for d in (stub, os.path.join(repo, 'server', 'tools'), os.path.join(repo, 'server', 'deploy'),
                  os.path.join(server, 'data', 'scripts', 'chaos'), sysd, botdata):
            os.makedirs(d)
        for f in ('game_health.py', 'gold_alert_config.json', 'forge_data.py', 'newplayer_report.py', 'balance_report.py', 'balance_report_config.json'):
            shutil.copy(os.path.join(repo_root, 'server', 'tools', f), os.path.join(repo, 'server', 'tools'))
        for f in ('chaos-balance.service', 'chaos-balance.timer'):
            shutil.copy(os.path.join(HERE, f), os.path.join(repo, 'server', 'deploy'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', HEALTH_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        now = int(time.time())
        h = now - now % 3600
        with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
            f.write('on\t%d\t12\t120\t14\non\t%d\t12\t240\t25\nde\t%d\t4\n' % (h - 7200, h - 3600, h - 3600))
            f.write('hu\tAshen Caves\t40\t36000\t900\nhu\tRift\t3\t1200\t50\nda\tAshen Caves\t7\n')
            f.write('ec\tfaucet\tloot\t500000\t300\nec\tsink\tsupplies\t120000\t280\n')
            f.write('ga\t3\t360000\t30000000\t0\t0\t9000000\n')
            f.write('fn\t2\t1\t1\t1\t5\t4\t2\t8\nfn\t3\t2\t0\t1\t0\t0\t0\t12\n')
        with open(os.path.join(server, 'data', 'chaos_poi.lua'), 'w') as f:
            f.write('return {marks = {\n\t\t{k = "hunt", x = 1, y = 1, z = 7, n = "Bone Pits", r = 1},\n}}\n')
        with open(os.path.join(server, 'data', 'scripts', 'chaos', 'season_config.lua'), 'w') as f:
            f.write('return {seasons = {\n\t{\n\t\tid = 1,\n\t\tname = "Season of Ash",\n\t\ttag = "[S1]",\n'
                    '\t\tstart = 20261120,\n\t\tfinish = 20270219,\n\t\thour = 15\n\t}\n}}\n')
        # season 1 ended 3 days ago (the /season end override of the database wins over the file's dates)
        with open(os.path.join(stub, 'sw.tsv'), 'w') as f:
            f.write('sw\t1\t%d\t%d\n' % (now - 40 * 86400, now - 3 * 86400))
        rows = []
        need = 50 * 400 * 400 - 150 * 400 + 200
        for voc, mins in ((1, 30), (3, 45), (4, 20), (5, 31), (7, 29)):
            rows.append('hu\t300-499\t%d\t40\t36000\t%d\t100' % (voc, int(need / float(mins) * 600)))
            rows.append('cl\t300-499\t%d\t5\t1000000' % voc)
        rows.append('ca\t3\tArrow Rain\t900')
        with open(os.path.join(stub, 'br.tsv'), 'w') as f:
            f.write('\n'.join(rows) + '\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql',
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_SYSTEMD_DIR=sysd, CHAOS_BALANCE_DIR=baldir,
                   CHAOS_BOT_DATA=botdata, CHAOS_BOT_USER=getpass.getuser())
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_GH_FAIL',
                  'STUB_BR_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def reset():
            if os.path.exists(os.path.join(stub, 'calls')):
                os.unlink(os.path.join(stub, 'calls'))

        # ---- forge-data (O1149)
        with open(os.path.join(stub, 'fd.tsv'), 'w') as f:
            f.write('pl\t138\t137\t8\t3\t900\npn\t1\nhu\tAshen Caves\t36000\t900\nfi\tGrimjaw\t9\t0\t4\nca\t4\tBrutal Strike\t70\n')
        r = run('forge-data')
        check(r.returncode == 0 and re.match(r'^FORGE1:[0-9a-f]{8}:[A-Za-z0-9+/=]+:\n$', r.stdout), 'forge-data: one line: ' + r.stdout[:120] + r.stderr)
        q = calls()
        for column in ('player_id', 'account', 'lastip', '`name`', '`players`'):
            check(column not in q, 'forge-data never reads ' + column)
        check('secret' not in q, 'forge-data: the password is not on a command line')
        r = run('forge-data', '--days', '7', '--text')
        check(r.returncode == 0 and 'últimos 7 dias' in r.stdout and 'Caçadas: 2, 1 sem ninguém' in r.stdout and 'sem nenhuma vitória: 1' in r.stdout, 'forge-data --text: ' + r.stdout)
        r = run('forge-data', extra={'STUB_FD_FAIL': 'table'})
        check(r.returncode == 1 and r.stdout.strip() == 'forge-data: no-table', 'forge-data: no table: ' + r.stdout)
        reset()
        for args in (('forge-data', '--days'), ('forge-data', '--days', '0'), ('forge-data', '--days', '91'), ('forge-data', '--days', '1;id'), ('forge-data', 'x')):
            check(run(*args).returncode != 0, 'refuses %r' % (args,))
        check(calls() == '', 'a refused forge-data never reaches the database')
        # ---- game-health (O397)
        r = run('game-health', '--kv', '--pt')
        kv = r.stdout.splitlines()
        check(r.returncode == 0 and 'ok=1' in kv and 'days=7' in kv, 'game-health --kv: ' + r.stdout[:300] + r.stderr)
        check(sum(1 for x in kv if x.startswith('hour=')) == 7 * 24, 'game-health: one line per hour of 7 days')
        check('hunt_top=40 10.0 900 7 Ashen Caves' in kv and 'hunt_low=0 0.0 0 0 Bone Pits' in kv,
              'game-health: hunts, the installed markers included: %r' % [x for x in kv if x.startswith('hunt')])
        check('hunt_top=<5 0.3 50 0 Rift' in kv, 'game-health: small groups "<5"')
        check('gold_alert=high' in kv and 'gold_alert_class=100.0 300000 90000 Ranger' in kv, 'game-health: the gold alert with the class names: %r' % [x for x in kv if 'alert' in x])
        q = calls()
        check('chaos_telemetry_online' in q and 'GROUP BY `reach`' in q, 'game-health: one script, telemetry and funnel')
        for column in ('`name`', 'account', 'lastip', 'email'):
            check(column not in q, 'game-health never reads ' + column)
        check('secret' not in q, 'game-health: the password is not on a command line')
        reset()
        r = run('game-health', '--days', '30')
        check(r.returncode == 0 and 'Game health: the last 30 days' in r.stdout, 'game-health text: ' + r.stdout[:200])
        r = run('game-health', '--json')
        d = json.loads(r.stdout or '{}')
        check(r.returncode == 0 and d.get('ok') and d['hunts']['top'][0]['name'] == 'Ashen Caves', 'game-health --json')
        r = run('game-health', '--kv', extra={'STUB_GH_FAIL': 'table'})
        check(r.returncode == 1 and r.stdout.strip() == 'ok=0\nerror=no-table', 'game-health: no table: ' + r.stdout)
        r = run('game-health', '--json', extra={'STUB_GH_FAIL': 'db'})
        check(r.returncode == 1 and json.loads(r.stdout or '{}') == {'ok': False, 'error': 'database'},
              'game-health: database down')
        reset()
        for args in (('game-health', '--days'), ('game-health', '--days', '0'), ('game-health', '--days', '91'),
                     ('game-health', '--days', '1;id'), ('game-health', '--days', '$(id)'), ('game-health', 'x')):
            r = run(*args)
            check(r.returncode != 0, 'refuses %r' % (args,))
        check(calls() == '', 'a refused game-health never reaches the database')

        # ---- balance-report (O398)
        r = run('balance-report', '--pt', '--days', '30')
        check(r.returncode == 0 and r.stdout.startswith('# Relatório de equilíbrio: últimos 30 dias')
              and 'Ranger, nível 300-499: sobe de nível 50% mais devagar' in r.stdout,
              'balance-report --pt: ' + r.stdout[:600] + r.stderr)
        q = calls()
        check('chaos_telemetry_hunt' in q and 'player_id' not in q and '`name`' not in q, 'balance-report: aggregates only')
        check(not os.path.exists(baldir), 'nothing saved without --save')
        reset()
        r = run('balance-report', '--season', 'current', '--json')
        d = json.loads(r.stdout or '{}')
        check(r.returncode == 0 and d.get('title') == 'Season of Ash [S1]'
              and abs(d.get('until', 0) - (now - 3 * 86400)) < 5, 'balance-report --season current: '
              + r.stdout[:300] + r.stderr)
        check("'chaos_season_1_end'" in calls(), 'the season window reads the /season overrides')
        r = run('balance-report', '--season', '1', '--pt', '--dm')
        check(r.returncode == 0 and 'saved=%s/season-1.md' % baldir in r.stdout and 'dm=queued' in r.stdout,
              'balance-report --dm: ' + r.stdout[-300:] + r.stderr)
        check(os.path.exists(os.path.join(botdata, 'outbox', 'season-1.md')), 'the report waits in the bot outbox')
        r = run('balance-report', 'last')
        check(r.returncode == 0 and r.stdout.startswith('# Relatório de equilíbrio: Season of Ash'), 'balance-report last')
        r = run('balance-report', 'auto')
        check(r.returncode == 0 and 'nothing due' in r.stdout, 'auto: a saved season is not due again: ' + r.stdout + r.stderr)
        # O1313: the gold alert goes with the daily run: a DM while it is high, once a day, and never in the season report's way
        today = datetime.date.today().isoformat()
        box = os.path.join(botdata, 'outbox')
        note = os.path.join(box, 'gold-alert-%s.txt' % today)
        said = open(note, encoding='utf-8').read() if os.path.exists(note) else ''
        check('gold: high, dm=queued' in r.stdout and 'ALTO: 300' in said and 'suprimentos' in said and 'Ranger' in said, 'auto: the gold alert: ' + r.stdout + said)
        os.unlink(note)
        r = run('balance-report', 'auto')
        check(r.returncode == 0 and 'gold: already sent today' in r.stdout and not os.path.exists(note), 'auto: one gold alert a day: ' + r.stdout)
        day = os.path.join(baldir, 'gold-alert.day')
        with open(day, 'w') as f:
            f.write('2026-01-01\n')
        r = run('balance-report', 'auto', extra={'STUB_GH_FAIL': 'db'})
        check(r.returncode == 1 and 'gold: FAILED, could not be read' in r.stdout and 'nothing due' in r.stdout and not os.path.exists(note),
              'auto: no gold count, the season check runs: ' + r.stdout + r.stderr)
        r = run('balance-report', 'auto', extra={'CHAOS_BOT_DATA': os.path.join(tmp, 'nobot')})
        check(r.returncode == 0 and 'dm=no-bot' in r.stdout and open(day).read() == '2026-01-01\n', 'auto: without a bot the day is not used up: ' + r.stdout)
        gh_rows = open(os.path.join(stub, 'gh.tsv')).read()
        with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
            f.write(gh_rows.replace('30000000', '10000000'))
        r = run('balance-report', 'auto')
        check(r.returncode == 0 and 'gold: nothing to say' in r.stdout and not os.path.exists(note), 'auto: under the limit nothing is sent: ' + r.stdout)
        with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
            f.write(gh_rows)
        r = run('balance-report', 'auto')
        check('gold: high, dm=queued' in r.stdout and os.path.exists(note), 'auto: the next day it is sent again: ' + r.stdout)

        # one notice a day and none lost: what waits is kept, two runs at once, a day that cannot be marked, a run cut short
        def notices():
            return sorted(x for x in os.listdir(box) if 'gold' in x)

        def put(path, text):
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)

        def clean(marked=None):
            for x in notices():
                os.unlink(os.path.join(box, x))
            if os.path.exists(day):
                os.unlink(day)
            if marked:
                put(day, marked + '\n')
        mine = 'gold-alert-%s.txt' % today
        clean('2026-01-01')
        put(os.path.join(box, 'gold-alert-2026-01-01.txt'), 'the old one')
        r = run('balance-report', 'auto')
        check(notices() == ['gold-alert-2026-01-01.txt', mine] and open(os.path.join(box, 'gold-alert-2026-01-01.txt')).read() == 'the old one',
              'auto: a notice not delivered yet stays beside the new one: %r' % notices())
        for _ in range(4):
            clean()
            two = [subprocess.Popen(['bash', SCRIPT, 'balance-report', 'auto'], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(2)]
            said = [x.communicate(timeout=60)[0] for x in two]
            check(sorted('dm=queued' in x for x in said) == [False, True] and sum('already sent' in x for x in said) == 1 and notices() == [mine]
                  and [x.returncode for x in two] == [0, 0], 'auto: two at once, one notice: %r' % said)
        clean()
        os.mkdir(day + '.new')   # the marker cannot be written
        for _ in range(2):
            r = run('balance-report', 'auto')
            check(r.returncode == 1 and 'gold: FAILED' in r.stdout and 'nothing due' in r.stdout and notices() == ['.gold-alert-' + today] and not os.path.exists(day),
                  'auto: an unmarked day: said, not sent, kept: %r %s' % (notices(), r.stdout))
        os.rmdir(day + '.new')
        r = run('balance-report', 'auto', extra={'STUB_GH_FAIL': 'db'})
        check(r.returncode == 0 and notices() == [mine] and open(day).read() == today + '\n' and 'ALTO: 300' in open(note, encoding='utf-8').read(),
              'auto: the kept notice goes out next time, without a new count: %r %s' % (notices(), r.stdout))
        os.unlink(note)   # delivered
        check('already sent' in run('balance-report', 'auto').stdout and notices() == [], 'auto: and only once')
        for old, marked, want in (('2026-01-01', '2026-01-01', ['gold-alert-2026-01-01.txt', mine]), ('2026-01-02', '2026-01-01', ['gold-alert-2026-01-02.txt', mine]),
                                  (today, today, [mine])):
            clean(marked)
            put(os.path.join(box, '.gold-alert-' + old), 'cut short')
            r = run('balance-report', 'auto')
            check(r.returncode == 0 and notices() == want and open(os.path.join(box, 'gold-alert-%s.txt' % old)).read() == 'cut short' and open(day).read() == today + '\n',
                  'auto: stopped before the bot could see %s (marked %s): %r %s' % (old, marked, notices(), r.stdout))
        # cut before the outbox has the hidden file: the next run sends the saved text although the rate is low by then; a cut text is told as such
        old, end = '2026-01-02', '-- end of the notice --\n'
        with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
            f.write(gh_rows.replace('30000000', '10000000'))
        for text, hidden, want in (('ALTO: 1\nline 2\n' + end, None, 'ALTO: 1\nline 2\n'), ('ALTO: 1\nline 2\n' + end, 'ALT', 'ALTO: 1\nline 2\n'),
                                   ('ALTO: 1\nli', None, None), ('', None, None)):
            clean('2026-01-01')
            wait = os.path.join(baldir, 'gold-alert-%s.wait' % old)
            put(wait, text)
            if hidden:
                put(os.path.join(box, '.new-gold-alert'), hidden)
                put(os.path.join(box, '.gold-alert-' + old), hidden)
            r = run('balance-report', 'auto')
            got = open(os.path.join(box, 'gold-alert-%s.txt' % old), encoding='utf-8').read() if notices() == ['gold-alert-%s.txt' % old] else ''
            check(r.returncode == 0 and 'gold: nothing to say' in r.stdout and (got == want if want else got.startswith('Alerta de ouro de %s: ALTO.' % old))
                  and not os.path.exists(wait) and open(day).read() == old + '\n', 'auto: saved %r, cut before the outbox: %r %r %s' % (text, notices(), got, r.stdout))
            clean(old)
            check('nothing to say' in run('balance-report', 'auto').stdout and notices() == [], 'auto: and only once')
        # a real kill at each step, the rate low the next time: the notice comes once, whole
        src = open(SCRIPT, encoding='utf-8').read()
        for step in ('      gold_stage "$gday" || return 1\n', '        && mv -fT "$gbox/.new-gold-alert"', ' && rm -f "$gwait"', '      gold_send "$gday"\n',
                     '      mv -fT "$BOTDATA/outbox/.gold-alert-$1"'):
            check(src.count(step) == 1, 'the step is there once: ' + step)
            cut = os.path.join(os.path.dirname(SCRIPT), 'cut-%d-chaos-ctl.sh' % os.getpid())
            kill = 'kill -KILL $BASHPID'
            put(cut, src.replace(step, (' && ' + kill + step) if step.startswith(' && ') else ('        && ' + kill + ' \\\n' + step) if step.startswith('        &&') else kill + '\n' + step))
            clean()
            with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
                f.write(gh_rows)
            try:
                subprocess.run(['bash', cut, 'balance-report', 'auto'], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
            finally:
                os.unlink(cut)
            check(mine not in notices(), 'auto: killed before the bot could see it: ' + step)
            with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
                f.write(gh_rows.replace('30000000', '10000000'))
            r = run('balance-report', 'auto')
            check(r.returncode == 0 and notices() == [mine] and 'ALTO: 300' in open(note, encoding='utf-8').read(), 'auto: killed at %r: %r %s' % (step, notices(), r.stdout))
            os.unlink(note)
            r = run('balance-report', 'auto')
            check(r.returncode == 0 and notices() == [], 'auto: killed at %r, sent once: %s' % (step, r.stdout))
        # a read that fails, before or after a line came: said, nothing sent or marked, the text kept; a marked day that cannot be read sends no second one
        whole = 'ALTO: 1\nline 2\n' + end
        for step, sick in (('gsay=$(cat "$gwait")', 'gsay=$(false)'), ('gsay=$(cat "$gwait")', 'gsay=$(head -n 1 "$gwait"; false)'),
                           ('gmark=$(cat "$BALDIR/gold-alert.day")', 'gmark=$(false)')):
            check(src.count(step) == 1, 'the read is there once: ' + step)
            clean('2026-01-01')
            put(wait, whole)
            put(cut, src.replace(step, sick))
            try:
                r = subprocess.run(['bash', cut, 'balance-report', 'auto'], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
            finally:
                os.unlink(cut)
            kept = os.path.exists(wait) and open(wait).read() == whole or notices() == ['.gold-alert-' + old]
            check(r.returncode == 1 and 'could not be read' in r.stdout and kept and not [x for x in notices() if x.endswith('.txt')]
                  and open(day).read() == '2026-01-01\n', 'auto: %s: %r %s' % (sick, notices(), r.stdout))
            r = run('balance-report', 'auto')
            check(r.returncode == 0 and notices() == ['gold-alert-%s.txt' % old] and open(os.path.join(box, notices()[0])).read() == 'ALTO: 1\nline 2\n',
                  'auto: after %s the next run sends it whole: %r %s' % (sick, notices(), r.stdout))
        with open(os.path.join(stub, 'gh.tsv'), 'w') as f:
            f.write(gh_rows)
        clean()
        os.mkdir(os.path.join(box, '.new-gold-alert'))   # the notice cannot be put in the outbox
        put(os.path.join(box, '.new-gold-alert', 'x'), '')
        r = run('balance-report', 'auto')
        check(r.returncode == 1 and 'could not be put in the outbox' in r.stdout and not os.path.exists(day) and not os.path.exists(note), 'auto: not saved, not marked: ' + r.stdout)
        shutil.rmtree(os.path.join(box, '.new-gold-alert'))
        check('dm=queued' in run('balance-report', 'auto').stdout and notices() == [mine], 'auto: sent by the next run')
        os.unlink(os.path.join(baldir, 'season-1.md'))
        shutil.rmtree(os.path.join(botdata, 'outbox'))
        r = run('balance-report', 'auto')
        check(r.returncode == 0 and 'season 1 report saved' in r.stdout and 'dm=queued' in r.stdout,
              'auto: the ended season gets its report: ' + r.stdout + r.stderr)
        check(os.path.exists(os.path.join(baldir, 'season-1.md')) and
              os.path.exists(os.path.join(botdata, 'outbox', 'season-1.md')), 'auto: saved and queued')
        nobot = {'CHAOS_BOT_DATA': os.path.join(tmp, 'nobot')}
        r = run('balance-report', '--days', '7', '--save', extra=nobot)
        check(r.returncode == 0 and 'saved=%s/balance-' % baldir in r.stdout, 'balance-report --save')
        r = run('balance-report', '--days', '7', '--dm', extra=nobot)
        check(r.returncode == 0 and 'dm=no-bot' in r.stdout, 'no bot installed: said, not failed')
        r = run('balance-report', '--json', extra={'STUB_BR_FAIL': 'table'})
        check(r.returncode == 1 and json.loads(r.stdout or '{}') == {'ok': False, 'error': 'no-table'},
              'balance-report: no table: ' + r.stdout)
        r = run('balance-report', '--season', '9')
        check(r.returncode != 0 and 'no-season' in r.stderr, 'an unknown season')
        reset()
        r = run('balance-report', 'timer', 'on')
        check(r.returncode == 0 and os.path.exists(os.path.join(sysd, 'chaos-balance.timer')), 'timer on: ' + r.stderr)
        unit = open(os.path.join(sysd, 'chaos-balance.service')).read()
        check(repo + '/server/deploy/chaos-ctl.sh balance-report auto' in unit, 'timer on: the real repository path')
        check('enable --now chaos-balance.timer' in calls(), 'timer on: enabled')
        r = run('balance-report', 'timer', 'status')
        check('timer_installed=yes' in r.stdout and 'season-1.md' in r.stdout, 'timer status: ' + r.stdout)
        r = run('balance-report', 'timer', 'off')
        check(r.returncode == 0 and 'disable --now chaos-balance.timer' in calls(), 'timer off')
        reset()
        for args in (('balance-report', '--days', '0'), ('balance-report', '--days', '731'),
                     ('balance-report', '--days', '1;id'), ('balance-report', '--season', 'x'),
                     ('balance-report', '--season', '$(id)'), ('balance-report', '--days', '7', '--season', '1'),
                     ('balance-report', '--bogus'), ('balance-report', 'timer', 'maybe'), ('balance-report', 'last', 'x')):
            r = run(*args)
            check(r.returncode != 0, 'refuses %r' % (args,))
        check(calls() == '', 'a refused balance-report never reaches the database')


SEASON_MYSQL = r"""#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case " $* " in *" -e "*) q="$*" ;; *) q=$(cat); echo "STDIN: $q" >> "$STUB/calls" ;; esac
case "${STUB_SB_FAIL:-}" in
  table) echo "ERROR 1146 (42S02) at line 1: Table 'chaos.chaos_build_trends' doesn't exist" >&2; exit 1 ;;
  db) echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1 ;;
esac
case "$q" in
  *chaos_build_trends*) cat "$STUB/sb.tsv" ;;
esac
"""


def test_season_builds():
    """chaos-ctl.sh season-builds (O873 item 8, server/tools/season_balance_report.py); synthetic rows only. The script reads
    the repository (keystone_model.csv, rotation_named.csv, passivetree_data.lua): CHAOS_REPO is the real checkout, read only"""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', SEASON_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(stub, 'sb.tsv'), 'w') as f:
            f.write('trend\t1765000000\t4\tksBulwark+ksCleavingArc\t60\t100\t600\n'
                    'trend\t1765000000\t4\tarRampage\t40\t100\t400\n'
                    'div\t1765000000\t4\t100\t9\t600\t1\t3\ndiv\t1765000000\t0\t100\t9\t600\t1\t3\n')
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo_root,
                   CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_SB_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=120)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('season-builds', '--pt', '--notes')
        check(r.returncode == 0 and 'Equilíbrio de builds da temporada' in r.stdout and 'Keystones abaixo de 5%' in r.stdout,
              'season-builds --pt: ' + r.stdout[:400] + r.stderr)
        check('ksBulwark: 60% da linha' in r.stdout and 'Rascunho das notas do patch' in r.stdout, 'season-builds: shares, notes')
        check('acima da meta de 40%' in r.stdout, 'season-builds: the top share over the 40% target')
        q = calls()
        check('chaos_build_trends' in q and 'chaos_build_diversity' in q, 'season-builds: one script, both tables')
        for column in ('`name`', 'account', 'player_id', 'lastip', 'secret'):
            check(column not in q, 'season-builds never reads or shows ' + column)
        r = run('season-builds', '--json')
        d = json.loads(r.stdout or '{}')
        check(r.returncode == 0 and d.get('ok') and d['snapshot'] == 1765000000 and d['diversity'][0]['line'] == 'Warrior',
              'season-builds --json')
        r = run('season-builds', '--json', extra={'STUB_SB_FAIL': 'table'})
        check(r.returncode == 1 and json.loads(r.stdout or '{}') == {'ok': False, 'error': 'no-table'},
              'season-builds: no table: ' + r.stdout)
        r = run('season-builds', '--pt', extra={'STUB_SB_FAIL': 'db'})
        check(r.returncode == 1 and 'database' in r.stdout, 'season-builds: database down: ' + r.stdout)
        os.unlink(os.path.join(stub, 'calls'))
        for args in (('season-builds', '--bogus'), ('season-builds', '$(id)'), ('season-builds', '--pt', 'x;id')):
            r = run(*args)
            check(r.returncode != 0, 'refuses %r' % (args,))
        check(calls() == '', 'a refused season-builds never reaches the database')


def test_feedback():
    """chaos-ctl.sh feedback / feedback-close (and server/tools/feedback_format.py)"""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        for tool in ('feedback_format.py', 'feedback_discord.py'):
            shutil.copy(os.path.join(repo_root, 'server', 'tools', tool), os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', FEEDBACK_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        chat = 'Category: map\\nCharacter position: 1, 2, 3\\nLevel 120, Mystic\\nSent 2026-10-27 14:03:00'
        rows = [['12', '1793109780', '[map] Wall \\\\x missing\\nnear the gate', '1010', '990', '7', chat, 'open', '', 'Bobby'],
                ['11', '1793000000', '[suggestion] more depots\x07 \u202eplease', '5', '6', '7', '', 'closed', 'done; thanks', 'Al']]
        with open(os.path.join(stub, 'feedback.tsv'), 'w') as f:
            f.write(''.join('\t'.join(r) + '\n' for r in rows))
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo,
                   CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_BOT_DATA=os.path.join(tmp, 'bot'), CHAOS_BOT_USER='chaos-no-such-user')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_FB_FAIL', 'STUB_FB_ROWS'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def reset():
            if os.path.exists(os.path.join(stub, 'calls')):
                os.unlink(os.path.join(stub, 'calls'))

        r = run('feedback')
        check(r.returncode == 0, 'feedback runs: ' + r.stderr)
        q = calls()
        check("reason = 'bug'" in q and "status = 'open'" in q and '* 86400' in q and 'UNIX_TIMESTAMP() - 30 *' in q,
              'feedback: default query is open, 30 days: ' + q)
        for column in ('reporter_account', 'account', 'ip', 'email', 'reporter_id', 'target_id'):
            check(not re.search(r'\b%s\b' % column, q.split('mysql', 1)[-1].replace('chaos_reports', '')), 'feedback never selects ' + column)
        check('reporter_name' not in q, 'feedback: the name is not even selected without --names')
        check(r.stdout.splitlines()[0] == '#12 | 2026-10-27 14:03 UTC | map | open | pos 1010,990,7 | lvl 120 Mystic',
              'feedback: header line: ' + r.stdout)
        check('  Wall \\x missing near the gate' in r.stdout, 'feedback: text unescaped on one line: ' + r.stdout)
        check('Bobby' not in r.stdout and 'Al\n' not in r.stdout and 'from:' not in r.stdout, 'feedback: no names by default')
        check('#11 | ' in r.stdout and 'closed: done; thanks' in r.stdout, 'feedback: closed rows with the staff note')
        check('\x07' not in r.stdout and '\u202e' not in r.stdout and 'more depots please' in r.stdout,
              'feedback: control and bidi characters stripped')
        check(r.stdout.rstrip().endswith('-- 2 reports'), 'feedback: footer')
        check('secret' not in calls().replace('STDIN', ''), 'feedback: the database password is not on a command line')
        reset()
        r = run('feedback', '--names', '--all', '--days', '7', '--category', 'suggestion')
        q = calls()
        check(r.returncode == 0 and 'from: Bobby' in r.stdout and 'from: Al' in r.stdout, 'feedback --names prints names: ' + r.stdout)
        check('reporter_name FROM' in q and "status = 'open'" not in q and '- 7 * 86400' in q
              and "note LIKE '[suggestion] %'" in q, 'feedback options reach the query: ' + q)
        reset()
        check(run('feedback', '--category', 'all').returncode == 0 and 'note LIKE' not in calls(), 'feedback --category all')
        before = calls()
        for bad in (('--days',), ('--days', '0'), ('--days', 'x'), ('--days', '99999'), ('--days', '1;id'),
                    ('--category', "x' OR 1=1 --"), ('--category',), ('--category', 'map;id'), ('--bogus',), ('x',),
                    ('--days', '$(id)'), ('--names=1',)):
            r = run('feedback', *bad)
            check(r.returncode != 0, 'feedback refuses %r' % (bad,))
        check(calls() == before, 'feedback: a refused call never reaches the database')
        with open(os.path.join(stub, 'feedback.tsv'), 'w') as f:
            f.write('')
        check('No bug reports or suggestions.' in run('feedback').stdout, 'feedback: nothing to show')
        r = run('feedback', extra={'STUB_FB_FAIL': '1'})
        check(r.returncode != 0 and 'database-down' in r.stderr and 'No bug' not in r.stdout, 'feedback: database down is an error')

        # feedback-close
        reset()
        r = run('feedback-close', '12', 'fixed in the next update')
        check(r.returncode == 0 and r.stdout.strip() == 'closed #12', 'feedback-close: ' + r.stdout + r.stderr)
        sql = open(os.path.join(stub, 'stdin')).read()
        check("status = 'closed'" in sql and 'WHERE id = 12 AND reason = \'bug\' AND status = \'open\'' in sql,
              'feedback-close: the update: ' + sql)
        check('CONVERT(0x%s USING utf8mb4)' % 'fixed in the next update'.encode().hex() in sql, 'feedback-close: note as hex: ' + sql)
        reset()
        hostile = "x'; DROP TABLE chaos_reports; -- \\\\ \"\n\x07 \u202e ok"
        r = run('feedback-close', '7', hostile)
        sql = open(os.path.join(stub, 'stdin')).read()
        check(r.returncode == 0 and 'DROP' not in sql and "x'" not in sql and '\\' not in sql and '\x07' not in sql,
              'feedback-close: a hostile note never reaches the SQL as text: ' + sql)
        check(re.search(r"staff_note = CONVERT\(0x[0-9a-f]+ USING utf8mb4\) WHERE id = 7 ", sql), 'feedback-close: hex literal only: ' + sql)
        r = run('feedback-close', '007')
        sql = open(os.path.join(stub, 'stdin')).read()
        check(r.returncode == 0 and "staff_note = ''" in sql and 'WHERE id = 7 ' in sql, 'feedback-close: no note, 007 is 7: ' + sql)
        r = run('feedback-close', '12', extra={'STUB_FB_ROWS': '0'})
        check(r.returncode != 0 and 'feedback-not-found' in r.stderr, 'feedback-close: not open -> error: ' + r.stderr)
        reset()
        for bad in ((), ('x',), ('1;id',), ('-1',), ('1 OR 1=1',), ('1234567890',), ("1' OR '1",), ('$(id)',)):
            r = run('feedback-close', *bad)
            check(r.returncode != 0, 'feedback-close refuses %r' % (bad,))
        check(calls() == '', 'feedback-close: a refused call never reaches the database')

        # the Discord bot's bugs (its own store, feedback_discord.py) join the list and close in that store
        import sqlite3
        sys.path.insert(0, os.path.join(HERE, 'discord_bot'))
        import bot_core
        now = int(time.time())
        store = bot_core.Store(os.path.join(tmp, 'bot', 'bugs.sqlite3'), clock=lambda: now)
        for title, sev, status, count, age in (('Filtro do autoloot ignora raridade', 'medio', 'aberto', 2, 3600),
                                               ('Janela do inventario fecha', 'baixo', 'confirmado', 1, 7200),
                                               ('Ja corrigido', 'alto', 'corrigido', 1, 3600),
                                               ('Velho demais', 'alto', 'aberto', 1, 40 * 86400)):
            store.db.execute('INSERT INTO bugs(title, summary, severity, status, report_count, created_at, updated_at) '
                             'VALUES(?, ?, ?, ?, ?, ?, ?)', (title, 'resumo \x07\u202e dele', sev, status, count,
                                                             now - age, now - age))
        store.db.execute("INSERT INTO reports(bug_id, message_id, author_id, url, created_at) "
                         "VALUES(1, 555, 424242, 'https://discord.example/x', 0)")
        store.db.commit()
        store.close()
        with open(os.path.join(stub, 'feedback.tsv'), 'w') as f:
            f.write('\t'.join(rows[0]) + '\n')
        reset()
        if os.path.exists(os.path.join(stub, 'stdin')):
            os.unlink(os.path.join(stub, 'stdin'))
        r = run('feedback')
        lines = r.stdout.splitlines()
        check(r.returncode == 0 and lines[0].startswith('#12 | '), 'feedback: in-game reports first: ' + r.stdout + r.stderr)
        heads = [l for l in lines if l.startswith('#9000')]
        check(len(heads) == 2 and heads[0].startswith('#900000001 | ') and ' | discord | open | pos 0,0,0 | Discord #1 Médio 2 relatos'
              in heads[0] and heads[1].startswith('#900000002 | '), 'feedback: the open Discord bugs: ' + r.stdout)
        check('  Filtro do autoloot ignora raridade: resumo dele' in r.stdout, 'feedback: Discord text cleaned: ' + r.stdout)
        check('Ja corrigido' not in r.stdout and 'Velho demais' not in r.stdout, 'feedback: closed and old Discord bugs left out')
        check('424242' not in r.stdout and 'discord.example' not in r.stdout and '555' not in r.stdout,
              'feedback: no Discord author, message or link')
        check(r.stdout.rstrip().endswith('-- 3 reports'), 'feedback: the footer counts both: ' + r.stdout)
        r = run('feedback', '--all')
        check('#900000003 | ' in r.stdout and 'closed: Corrigido' in r.stdout, 'feedback --all: closed Discord bugs: ' + r.stdout)
        check('#9000' not in run('feedback', '--category', 'map').stdout, 'feedback --category: no Discord bugs')
        r = run('feedback-close', '900000001', 'arrumado no patch')
        check(r.returncode == 0 and r.stdout.strip() == 'closed #900000001 (Discord #1)', 'feedback-close Discord: ' + r.stdout + r.stderr)
        db = sqlite3.connect(os.path.join(tmp, 'bot', 'bugs.sqlite3'))
        st, note, fixed = db.execute('SELECT status, note, fixed_at FROM bugs WHERE id = 1').fetchone()
        db.close()
        check(st == 'corrigido' and note == 'arrumado no patch' and fixed, 'feedback-close Discord: marked Corrigido: %r' % ((st, note, fixed),))
        check('UPDATE chaos_reports' not in calls(), 'feedback-close Discord: chaos_reports untouched')
        r = run('feedback-close', '900000001')
        check(r.returncode != 0 and 'feedback-not-found' in r.stderr, 'feedback-close Discord: closed twice is an error')
        r = run('feedback-close', '900000099')
        check(r.returncode != 0 and 'feedback-not-found' in r.stderr, 'feedback-close Discord: unknown id is an error')
        check('#900000002 | ' in run('feedback').stdout and '#900000001 | ' not in run('feedback').stdout,
              'feedback: a closed Discord bug leaves the open list')

        # the bot's suggestions (O1162): the waiting and the accepted ones, never an author or a link; decided on Discord
        import suggest_core
        ideas = suggest_core.SuggestionStore(os.path.join(tmp, 'bot', 'suggestions.sqlite3'), clock=lambda: now)
        for n, status in ((1, 'nova'), (2, 'aceita'), (3, 'recusada')):
            sid = ideas.add({'title': 'Ideia %d' % n, 'summary': 'resumo \u202e dela'}, 7000 + n, 515151, 'https://discord.example/y')
            if status != 'nova':
                ideas.set_status(sid, status, 'nota')
        ideas.add_report(2, 7100, 616161)
        ideas.close()
        r = run('feedback')
        heads = [l for l in r.stdout.splitlines() if l.startswith('#8000')]
        check([h.split(' ')[0] for h in heads] == ['#800000002', '#800000001'] and ' | suggestion | open | pos 0,0,0 | Discord #2 Entra 2 pedidos' in heads[0],
              'feedback: the suggestions of Discord: ' + r.stdout + r.stderr)
        check('  Ideia 1: resumo dela' in r.stdout and '#900000002 | ' in r.stdout, 'feedback: suggestions after the bugs: ' + r.stdout)
        check('515151' not in r.stdout and 'discord.example' not in r.stdout, 'feedback: no author or link of a suggestion')
        r = run('feedback', '--all', '--category', 'suggestion')
        check('#800000003 | ' in r.stdout and 'closed: Não entra: nota' in r.stdout and '#9000' not in r.stdout, 'feedback --category suggestion: ' + r.stdout)
        r = run('feedback-close', '800000001')
        check(r.returncode != 0 and 'feedback-suggestion' in r.stderr, 'feedback-close: a suggestion is decided on Discord: ' + r.stderr)


def test_metrics():
    """chaos-ctl.sh metrics [--json]"""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'progress_metrics.py'),
                    os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', METRICS_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(stub, 'metrics.tsv'), 'w') as f:
            f.write(''.join('\t'.join(str(c) for c in row) + '\n' for row in METRICS_ROWS))
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo,
                   CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_METRICS_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('metrics', '--json')
        check(r.returncode == 0 and r.stdout.count('\n') == 1, 'metrics --json: one line: ' + r.stdout + r.stderr)
        try:
            d = json.loads(r.stdout)
        except ValueError:
            d = {}
            check(False, 'metrics --json: valid JSON: ' + r.stdout)
        check(d.get('ok') is True, 'metrics --json: ok')
        check('SELECT kind, k1, k2, n FROM chaos_progress_metrics' in calls(), 'metrics: the fixed query: ' + calls())
        check(d.get('churn', {}).get('days') == 14 and d['churn']['gone'] == 36 and d['churn']['active'] == 28,
              'metrics: churn totals: ' + str(d.get('churn')))
        bands = [b['band'] for b in d.get('churn', {}).get('bands', [])]
        check(bands == ['1-5', '6-10', '11-15', '101-150'], 'metrics: bands in level order: %r' % (bands,))
        check(d['churn']['bands'][0]['gonePct'] == 75.0, 'metrics: gone share of band 1')
        check([e['name'] for e in d.get('deathAreas', [])] == ['Frost Hold', 'Ember Caves']
              and d['deathAreas'][1]['deaths'] == 15 and d['deathAreas'][1]['topBand'] == '6-10', 'metrics: death areas')
        check([e['name'] for e in d.get('deathMonsters', [])] == ['Rat', 'Dragon'], 'metrics: death monsters')
        check(d.get('milestones', [{}])[0].get('medianMinutes') == 10.0 and d['milestones'][0]['characters'] == 20,
              'metrics: median time to level 10: ' + str(d.get('milestones')))
        check(d.get('firstSessionCharacters') == 11, 'metrics: first sessions')
        rt = d.get('retention', [{}])
        check(len(rt) == 1 and rt[0].get('day') == '2025-01-01' and rt[0].get('cohort') == 20 and rt[0].get('d1Pct') == 40.0
              and rt[0].get('in7Pct') == 50.0 and rt[0].get('in30Pct') == 60.0 and rt[0].get('d8_30Pct') == 30.0,
              'metrics: retention by creation day: ' + str(rt))
        check(d.get('retentionSince') == '2025-01-01' and [e['window'] for e in d.get('retentionAll', [])]
              == ['d1', 'd2_7', 'd8_30', 'in7', 'in30'] and d['retentionAll'][0]['pct'] == 40.0,
              'metrics: retention totals: ' + str(d.get('retentionAll')))
        r = run('metrics')
        check(r.returncode == 0 and 'Churn (gone = no login for 14 days; 36 gone, 28 active)' in r.stdout
              and 'Ember Caves' in r.stdout and 'level 10: 10 min' in r.stdout, 'metrics: text: ' + r.stdout + r.stderr)
        check('Retention by creation day' in r.stdout and '2025-01-01: 20 new, day 1 8 (40.0%)' in r.stdout,
              'metrics: text has the retention section: ' + r.stdout)
        r = run('metrics', '--json', extra={'STUB_METRICS_FAIL': 'table'})
        check(r.returncode == 1 and json.loads(r.stdout) == {'ok': False, 'error': 'no-table'},
              'metrics: no table: ' + r.stdout + r.stderr)
        r = run('metrics', '--json', extra={'STUB_METRICS_FAIL': 'db'})
        check(r.returncode == 1 and json.loads(r.stdout) == {'ok': False, 'error': 'database'},
              'metrics: no database: ' + r.stdout + r.stderr)
        with open(os.path.join(stub, 'metrics.tsv'), 'w') as f:
            f.write('')
        r = run('metrics', '--json')
        check(r.returncode == 0 and json.loads(r.stdout).get('empty') is True, 'metrics: an empty table: ' + r.stdout)
        before = calls()
        for bad in (('metrics', 'x'), ('metrics', '--json', 'x'), ('metrics', '--json;id'), ('metrics', '$(id)'),
                    ('metrics', '--top', '3'), ('metrics', "' OR 1=1 --")):
            r = run(*bad)
            check(r.returncode != 0, 'metrics refuses %r' % (bad,))
        check(calls() == before, 'metrics: a refused call never reaches the database')
        # a missing tool is told, not a traceback
        os.unlink(os.path.join(repo, 'server', 'tools', 'progress_metrics.py'))
        r = run('metrics', '--json')
        check(r.returncode != 0 and 'progress_metrics.py' in r.stderr, 'metrics: a missing tool is named: ' + r.stderr)


BOTDET_MYSQL = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
case "$*" in
  *chaos_botdet_scores*)
    case "${STUB_BOTDET_FAIL:-}" in
      table) echo "ERROR 1146 (42S02) at line 1: Table 'chaos.chaos_botdet_scores' doesn't exist" >&2; exit 1 ;;
      db) echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1 ;;
    esac
    cat "$STUB/botdet.tsv" ;;
esac
'''


def test_botcheck_top():
    """chaos-ctl.sh botcheck-top [N] (O722)"""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', BOTDET_MYSQL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        rows = [('Bota', 91, 1, 100, 95, 80, 90, 60, 5, '2026-11-22 03:00:00'), ('Bota', 88, 1, 100, 90, 80, 90, 60, 4, '2026-11-22 02:00:00'),
                ('Mira', 45, 0, 10, 60, 0, 30, 0, 0, '2026-11-22 01:00:00'), ('Tol', 12, 0, 0, 20, 0, 0, 0, 0, '2026-11-22 00:00:00')]
        with open(os.path.join(stub, 'botdet.tsv'), 'w') as f:
            f.write(''.join('\t'.join(str(c) for c in row) + '\n' for row in rows))
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=os.path.join(tmp, 'repo'),
                   CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'STUB_BOTDET_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('botcheck-top')
        lines = r.stdout.splitlines()
        check(r.returncode == 0 and lines[0].startswith('botcheck-top: the highest hour of each character'), 'botcheck-top: header: ' + r.stdout + r.stderr)
        check(len(lines) == 4 and ' 1. Bota' in lines[1] and 'total  91 FLAG' in lines[1] and 'route 100 rhythm 95' in lines[1],
              'botcheck-top: the highest hour first, flagged: ' + r.stdout)
        check(' 2. Mira' in lines[2] and 'FLAG' not in lines[2] and ' 3. Tol' in lines[3], 'botcheck-top: one line per character: ' + r.stdout)
        check('FROM chaos_botdet_scores WHERE hour_ts >= UNIX_TIMESTAMP() - 86400 ORDER BY total DESC, hour_ts DESC LIMIT 240' in calls(),
              'botcheck-top: the fixed query for 20: ' + calls())
        r = run('botcheck-top', '2')
        check(r.returncode == 0 and len(r.stdout.splitlines()) == 3 and 'Tol' not in r.stdout, 'botcheck-top 2 cuts the list: ' + r.stdout)
        check('LIMIT 24' in calls(), 'botcheck-top 2: the limit follows N')
        r = run('botcheck-top', extra={'STUB_BOTDET_FAIL': 'table'})
        check(r.returncode == 1 and 'no-table' in r.stderr, 'botcheck-top: no table is named: ' + r.stderr)
        r = run('botcheck-top', extra={'STUB_BOTDET_FAIL': 'db'})
        check(r.returncode == 1 and 'database' in r.stderr, 'botcheck-top: no database: ' + r.stderr)
        with open(os.path.join(stub, 'botdet.tsv'), 'w') as f:
            f.write('')
        r = run('botcheck-top')
        check(r.returncode == 0 and 'no scores in the last 24 hours' in r.stdout, 'botcheck-top: an empty table: ' + r.stdout)
        before = calls()
        for bad in (('botcheck-top', 'x'), ('botcheck-top', '0'), ('botcheck-top', '101'), ('botcheck-top', '1', '2'), ('botcheck-top', '1;id'),
                    ('botcheck-top', '$(id)'), ('botcheck-top', "' OR 1=1 --"), ('botcheck-top', '-5')):
            r = run(*bad)
            check(r.returncode != 0, 'botcheck-top refuses %r' % (bad,))
        check(calls() == before, 'botcheck-top: a refused call never reaches the database')


def test_discord():
    repo_root = os.path.dirname(os.path.dirname(HERE))
    token = 'AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-aBcD'
    hook = 'https://discord.com/api/webhooks/123456789012345678/' + token
    hook2 = 'https://canary.discord.com/api/webhooks/987654321098765432/' + token[::-1]
    curl = '''#!/usr/bin/env bash
echo "curl $*" >> "$STUB/calls"
cat > "$STUB/curl.stdin"
printf '%s' "${STUB_CURL_CODE:-204}"
[ "${STUB_CURL_CODE:-204}" != 000 ] || exit 6
'''
    mysql = '''#!/usr/bin/env bash
echo "mysql $*" >> "$STUB/calls"
case "$*" in *chaos_discord_queue*)
  printf '5\tchronicle\tfailed\t3\thttp 404 https://discord.com/api/webhooks/111111/SECRETTOKENSECRETTOKEN12\n' ;; esac
'''
    sysctl = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in is-enabled*) echo enabled ;; is-active*) echo active ;; esac
exit 0
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        site = os.path.join(tmp, 'site')
        sysd = os.path.join(tmp, 'systemd')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'deploy'))
        os.makedirs(os.path.join(site, 'plugins', 'chaos'))
        os.makedirs(sysd)
        for f in ('chaos-discord.service', 'chaos-discord.timer', 'chaos.logrotate'):
            shutil.copy(os.path.join(HERE, f), os.path.join(repo, 'server', 'deploy', f))
        open(os.path.join(site, 'plugins', 'chaos', 'discord_worker.php'), 'w').close()
        for name, body in (('curl', curl), ('mysql', mysql), ('systemctl', sysctl)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=dbsecret\n')
        site_env = os.path.join(tmp, 'site.env')
        with open(site_env, 'w') as f:
            f.write('CHAOS_SITE_URL=https://example.org/\n')
        denv = os.path.join(tmp, 'etc', 'discord.env')
        dlog = os.path.join(tmp, 'discord.log')
        with open(dlog, 'w') as f:
            f.write('12:00:00 discord: failed https://discord.com/api/webhooks/111111/SECRETTOKENSECRETTOKEN12\nline two\n')
        rotate = os.path.join(tmp, 'logrotate-chaos')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql',
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_DISCORD_ENV=denv, CHAOS_DISCORD_LOG=dlog,
                   CHAOS_DISCORD_USER=subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip(),
                   CHAOS_DISCORD_GROUP=subprocess.run(['id', '-gn'], capture_output=True, text=True).stdout.strip(),
                   CHAOS_SITE_ENV=site_env, CHAOS_SITE_DIR=site, CHAOS_SYSTEMD_DIR=sysd, CHAOS_LOGROTATE_FILE=rotate)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)
        seen = []  # every stdout / stderr of every run: the token must be in none of them

        def run(*args, stdin=None, extra=None):
            r = subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def text():
            return open(denv).read()

        # refusals: nothing is written, not even the file
        for bad in ('http://discord.com/api/webhooks/123456/' + token, 'https://evil.com/api/webhooks/123456/' + token,
                    'https://discord.com.evil.com/api/webhooks/123456/' + token,
                    'https://discord.com/api/webhooks/1234/' + token, 'https://discord.com/api/webhooks/123456/short',
                    hook + '?wait=true', hook + '/x', hook + ' extra', 'https://discord.com/api/webhooks/12a456/' + token,
                    'https://user@discord.com/api/webhooks/123456/' + token, 'https://discord.com/api/webhooks/123456/' + token + '\nFOO=1',
                    'javascript:alert(1)', '$(id)'):
            r = run('discord-set', 'records', stdin=bad + '\n')
            check(r.returncode != 0, 'discord-set refuses %r' % bad)
            check(not os.path.exists(denv), 'discord-set: a refused URL writes nothing: %r' % bad)
        r = run('discord-set', 'records', stdin='1567178340434059494\n')
        check(r.returncode != 0 and 'channel ID' in r.stderr and 'Guardar ajuste' in r.stderr and not os.path.exists(denv),
              'discord-set: a channel ID points to the bot setting: ' + r.stderr)
        for bad in ('records;id', 'Records', 'all', '', '../x', 'records bosses', '$(id)', 'RECORDS'):
            r = run('discord-set', bad, stdin=hook + '\n')
            check(r.returncode != 0 and not os.path.exists(denv), 'discord-set refuses the channel %r' % bad)
        check(run('discord-set', stdin=hook).returncode != 0, 'discord-set needs a channel')
        check(run('discord-set', 'records', 'extra', stdin=hook).returncode != 0, 'discord-set takes one argument')
        check(run('discord-set', 'records', hook).returncode != 0, 'discord-set: a URL on the command line is no input')
        check(run('discord-test', 'records;id').returncode != 0 and run('discord-test', 'a', 'b').returncode != 0,
              'discord-test refuses a bad channel')

        # set: created mode 600, the site url filled, only the one line replaced
        r = run('discord-set', 'records', stdin=hook + '\n')
        check(r.returncode == 0 and 'records saved' in r.stdout and token not in r.stdout + r.stderr, 'discord-set: ' + r.stdout + r.stderr)
        check('5678' in r.stdout and '123456789012345678' not in r.stdout, 'discord-set: only the last 4 digits of the id')
        check(stat.S_IMODE(os.stat(denv).st_mode) == 0o600, 'discord.env is mode 600: %o' % os.stat(denv).st_mode)
        check('CHAOS_DISCORD_WEBHOOK_RECORDS=' + hook + '\n' in text() and 'CHAOS_SITE_URL=https://example.org\n' in text(),
              'discord.env: the line and the site url: ' + repr(text()))
        r = run('discord-set', 'bosses', stdin=hook2 + '\r\n')
        check(r.returncode == 0 and 'WEBHOOK_BOSSES=' + hook2 + '\n' in text(), 'discord-set: a second channel (CRLF input): ' + r.stderr)
        with open(denv, 'a') as f:
            f.write('CHAOS_DISCORD_OFF=level,bazaar_list\n')
        before = text()
        r = run('discord-set', 'records', stdin='  ' + hook2 + '  \n')
        check(r.returncode == 0 and 'WEBHOOK_RECORDS=' + hook2 + '\n' in text() and hook + '\n' not in text(), 'discord-set: replaces the line')
        check(text().count('WEBHOOK_RECORDS') == 1 and 'WEBHOOK_BOSSES=' + hook2 in text() and 'CHAOS_DISCORD_OFF=level,bazaar_list' in text()
              and text().count('CHAOS_SITE_URL') == 1, 'discord-set: the other lines stay: ' + repr(text()))
        check(stat.S_IMODE(os.stat(denv).st_mode) == 0o600, 'discord.env still mode 600 after a rewrite')
        check(not [n for n in os.listdir(os.path.dirname(denv)) if n != 'discord.env'], 'discord-set: no temp file left')
        # a symlinked env file stays a symlink
        real = os.path.join(tmp, 'real.env')
        shutil.move(denv, real)
        os.symlink(real, denv)
        r = run('discord-set', 'players', stdin=hook + '\n')
        check(r.returncode == 0 and os.path.islink(denv) and 'WEBHOOK_PLAYERS=' + hook in open(real).read(), 'discord-set: a symlink is followed')
        os.unlink(denv)
        shutil.move(real, denv)
        # remove
        r = run('discord-set', 'players', stdin='\n')
        check(r.returncode == 0 and 'removed' in r.stdout and 'WEBHOOK_PLAYERS' not in text() and 'WEBHOOK_BOSSES' in text(), 'discord-set: empty input removes: ' + r.stderr)
        r = run('discord-set', 'bosses', stdin='')
        check(r.returncode == 0 and 'WEBHOOK_BOSSES' not in text(), 'discord-set: closed stdin removes')
        run('discord-set', 'bosses', stdin=hook2 + '\n')
        # a hand-edited file without a trailing newline and without the site url: the url gets its own line
        saved = text()
        with open(denv, 'w') as f:
            f.write('CHAOS_DISCORD_WEBHOOK_DEFAULT=' + hook)
        r = run('discord-set', 'status', stdin=hook2 + '\n')
        check(r.returncode == 0 and 'CHAOS_DISCORD_WEBHOOK_DEFAULT=' + hook + '\n' in text() and 'CHAOS_SITE_URL=https://example.org\n' in text(),
              'discord-set: no line glued onto an unterminated last line: ' + repr(text()))
        with open(denv, 'w') as f:
            f.write(saved)
        # a rejected URL leaves the file as it was
        before = text()
        check(run('discord-set', 'bosses', stdin='nonsense\n').returncode != 0 and text() == before, 'discord-set: a bad URL leaves the file')

        # status: yes / no, never the URL, masked log and queue
        r = run('discord-status')
        out = dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l and not l.startswith('12:'))
        check(r.returncode == 0 and out.get('channel_records') == 'yes id_end=5432' and out.get('channel_bosses') == 'yes id_end=5432'
              and out.get('channel_status') == 'no' and out.get('channel_default') == 'no', 'discord-status: channels: ' + r.stdout)
        check(out.get('off_kinds') == 'level,bazaar_list' and out.get('site_url') == 'https://example.org', 'discord-status: off kinds, site url')
        check(out.get('timer_installed') == 'no' and out.get('timer_enabled') == 'enabled' and out.get('timer_active') == 'active', 'discord-status: timer')
        check(re.search(r'env_file=600 ', r.stdout) is not None, 'discord-status: env file mode')
        check('@log' in r.stdout and 'line two' in r.stdout and '@queue' in r.stdout and 'chronicle\tfailed\t3' in r.stdout, 'discord-status: log and queue: ' + r.stdout)
        check('SECRETTOKEN' not in r.stdout and '/webhooks/111111/***' in r.stdout, 'discord-status: tokens in log and queue lines are masked')
        check('/api/webhooks/12345' not in r.stdout, 'discord-status: no saved URL')
        check(run('discord-status', 'x').returncode != 0, 'discord-status takes no argument')

        # test: one post per saved channel, the URL only on curl's stdin
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('discord-test')
        check(r.returncode == 0 and 'records=204 ok' in r.stdout and 'bosses=204 ok' in r.stdout and 'status' not in r.stdout, 'discord-test all: ' + r.stdout + r.stderr)
        check(calls().count('curl ') == 2 and 'teste do webhook records' in calls() and 'teste do webhook bosses' in calls(), 'discord-test: two posts: ' + calls())
        check('discord' not in calls().replace('chaos-discord', '').replace('teste do webhook', '') and token not in calls() and token[::-1] not in calls(),
              'discord-test: the URL is never in curl arguments')
        check('url = "' + hook2 + '"' in open(os.path.join(stub, 'curl.stdin')).read() or 'url = "' + hook + '"' in open(os.path.join(stub, 'curl.stdin')).read(),
              'discord-test: curl gets the URL as a config line on stdin')
        r = run('discord-test', 'records')
        check(r.returncode == 0 and r.stdout.strip() == 'records=204 ok', 'discord-test records: ' + r.stdout)
        r = run('discord-test', 'status')
        check(r.returncode != 0 and 'status=not-configured' in r.stdout, 'discord-test: a channel without a webhook')
        r = run('discord-test', 'bosses', extra={'STUB_CURL_CODE': '404'})
        check(r.returncode == 1 and 'bosses=404 fail' in r.stdout, 'discord-test: HTTP 404 fails: ' + r.stdout)
        r = run('discord-test', 'bosses', extra={'STUB_CURL_CODE': '000'})
        check(r.returncode == 1 and 'bosses=000 fail' in r.stdout, 'discord-test: no connection fails: ' + r.stdout)

        # enable / disable
        r = run('discord-enable')
        check(r.returncode == 0 and 'channels with a webhook: 2' in r.stdout, 'discord-enable: ' + r.stdout + r.stderr)
        check(os.path.isfile(os.path.join(sysd, 'chaos-discord.timer')) and os.path.isfile(os.path.join(sysd, 'chaos-discord.service'))
              and os.path.isfile(rotate), 'discord-enable: units and logrotate installed')
        c = calls()
        check(c.index('systemctl daemon-reload') < c.index('systemctl enable --now chaos-discord.timer'), 'discord-enable: daemon-reload, then enable --now')
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('discord-enable')
        check(r.returncode == 0 and 'already' in r.stdout and 'daemon-reload' not in calls() and 'enable --now chaos-discord.timer' in calls(), 'discord-enable twice: no reload')
        r = run('discord-disable')
        check(r.returncode == 0 and 'systemctl disable --now chaos-discord.timer' in calls(), 'discord-disable: ' + r.stderr)
        check(run('discord-enable', 'x').returncode != 0 and run('discord-disable', 'x').returncode != 0, 'enable / disable take no argument')
        r = run('discord-enable', extra={'CHAOS_SITE_DIR': os.path.join(tmp, 'nosite')})
        check(r.returncode != 0 and 'site-not-installed' in r.stderr, 'discord-enable: no site, no timer')

        check(not any(token in t or token[::-1] in t for t in seen), 'no output of any discord command holds a webhook token')
        check('webhooks' not in calls(), 'no command line (stubs) saw a webhook URL')


def test_pay():
    """pay-status | pay-set | pay-test | pay-enable | pay-disable (donations, O413; docs/PAYMENTS.md)"""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    mp_token = 'APP_USR-1234567890123456-110512-0a1b2c3d4e5f60718293a4b5c6d7e8f9-123456789'
    mp_secret = 'f00dfeedc0ffee1234567890abcdef0123456789abcdef0123456789abcdef01'
    pp_id = 'AaBbCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqRrSsTtUuVvWwXxYyZz0123456789_-AaBbCcDdEeFfGgHh'
    pp_secret = 'EeSsCcRrEeTt0123456789_-EeSsCcRrEeTt0123456789_-EeSsCcRrEeTt0123456789_-EeSsCcRr'
    secrets = (mp_token, mp_secret, pp_id, pp_secret)
    # curl: records its arguments and stdin; the code by URL (on stdin for the providers, on the line for the webhooks)
    curl = '''#!/usr/bin/env bash
echo "curl $*" >> "$STUB/calls"
in=""
case " $* " in *" -K - "*) in=$(cat) ;; esac
printf '%s\\n--\\n' "$in" >> "$STUB/curl.stdin"
out=""
while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done
case "$in" in
  *mercadopago*) [ -n "$out" ] && [ "$out" != /dev/null ] && printf '{"id":1,"site_id":"MLB","email":"x@y.z"}' > "$out"
                 printf '%s' "${STUB_MP_CODE:-200}" ;;
  *paypal*) printf '%s' "${STUB_PP_CODE:-200}" ;;
  *) printf '%s' "${STUB_HOOK_CODE:-401}" ;;
esac
'''
    sysctl = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  is-active*) [ -e "$STUB/active" ] && echo active || { echo inactive; exit 3; } ;;
  is-enabled*) [ -e "$STUB/enabled" ] && echo enabled || echo disabled ;;
  "enable --now"*) touch "$STUB/enabled" "$STUB/active" ;;
  "disable --now"*) rm -f "$STUB/enabled" "$STUB/active" ;;
esac
exit 0
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        site = os.path.join(tmp, 'site')
        sysd = os.path.join(tmp, 'systemd')
        for d in (stub, os.path.join(repo, 'server', 'deploy'), os.path.join(repo, 'website'),
                  os.path.join(site, 'plugins', 'chaos', 'pay'), sysd):
            os.makedirs(d)
        for f in ('chaos-payworker.service', 'chaos.logrotate'):
            shutil.copy(os.path.join(HERE, f), os.path.join(repo, 'server', 'deploy', f))
        shutil.copy(os.path.join(repo_root, 'website', 'payments.env.example'), os.path.join(repo, 'website'))
        open(os.path.join(site, 'plugins', 'chaos', 'pay', 'worker.php'), 'w').close()
        for name, body in (('curl', curl), ('systemctl', sysctl)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        site_env = os.path.join(tmp, 'site.env')
        with open(site_env, 'w') as f:
            f.write('CHAOS_SITE_URL=https://example.org/\n')
        penv = os.path.join(tmp, 'etc', 'payments.env')
        wlog = os.path.join(tmp, 'logs', 'payworker.log')
        os.makedirs(os.path.dirname(wlog))
        with open(wlog, 'w') as f:
            f.write('order 7: mercadopago charge 99, expires 12:00\nerror for donor@example.com token APP_USR-123-abc\n')
        user = subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip()
        group = subprocess.run(['id', '-gn'], capture_output=True, text=True).stdout.strip()
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_PAY_ENV=penv, CHAOS_PAY_USER=user, CHAOS_PAY_GROUP=group, CHAOS_PAYWORKER_LOG=wlog,
                   CHAOS_SITE_ENV=site_env, CHAOS_SITE_DIR=site, CHAOS_SYSTEMD_DIR=sysd,
                   CHAOS_LOGROTATE_FILE=os.path.join(tmp, 'logrotate-chaos'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin=None, extra=None):
            r = subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def text():
            return open(penv).read()

        def kv(out):
            d = {}
            for line in out.splitlines():
                if line.startswith('@'):
                    break
                if '=' in line:
                    k, v = line.split('=', 1)
                    d.setdefault(k, v)
            return d

        # refusals: nothing is written, not even the file
        for name, bad in (('CHAOS_PAY_PIX_PROVIDER', 'mock'), ('CHAOS_PAY_PIX_PROVIDER', 'paypal'),
                          ('CHAOS_PAY_PAYPAL_PROVIDER', 'mock'), ('CHAOS_PAYPAL_ENV', 'production'),
                          ('CHAOS_PAY_SITE_URL', 'http://example.org'), ('CHAOS_PAY_SITE_URL', 'https://example.org/?a=1'),
                          ('CHAOS_PAY_SITE_URL', 'https://user@example.org'), ('CHAOS_MP_ACCESS_TOKEN', 'abc'),
                          ('CHAOS_MP_ACCESS_TOKEN', mp_token + '$(id)'), ('CHAOS_MP_ACCESS_TOKEN', 'XX-' + mp_token[8:]),
                          ('CHAOS_PAYPAL_CLIENT_SECRET', 'short'), ('CHAOS_PAYPAL_WEBHOOK_ID', 'ab cd'),
                          ('CHAOS_PAY_PAYER_EMAIL', 'not an email'), ('CHAOS_PAYPAL_CATEGORY', 'GOODS'),
                          ('CHAOS_MP_WEBHOOK_SECRET', mp_secret + '\nCHAOS_PAY_ALLOW_MOCK=1')):
            r = run('pay-set', name, stdin=bad + '\n')
            check(r.returncode != 0, 'pay-set refuses %s=%r' % (name, bad))
            check(not os.path.exists(penv), 'pay-set: a refused value writes nothing: %r' % bad)
            check(bad not in r.stdout + r.stderr or len(bad) < 8, 'pay-set: a refused value is not echoed')
        for bad in ('CHAOS_PAY_ALLOW_MOCK', 'CHAOS_PAY_PAYER_SALT', 'CHAOS_PAY_LOG', 'x;id', ''):
            r = run('pay-set', bad, stdin='1\n')
            check(r.returncode != 0 and not os.path.exists(penv), 'pay-set refuses the name %r' % bad)
        check(run('pay-set', 'CHAOS_PAYPAL_ENV', 'live').returncode != 0 and not os.path.exists(penv),
              'pay-set: a value on the command line is no input')

        # the first save creates the file from the example, mode 640, with a random payer salt
        r = run('pay-set', 'CHAOS_MP_ACCESS_TOKEN', stdin=mp_token + '\n')
        check(r.returncode == 0 and 'CHAOS_MP_ACCESS_TOKEN saved' in r.stdout and 'created' in r.stdout
              and 'payer salt' in r.stdout, 'pay-set first save: ' + r.stdout + r.stderr)
        check(stat.S_IMODE(os.stat(penv).st_mode) == 0o640, 'payments.env is mode 640: %o' % os.stat(penv).st_mode)
        t = text()
        check('# Settings of the donation flow' in t and t.count('CHAOS_MP_ACCESS_TOKEN=') == 1
              and 'CHAOS_MP_ACCESS_TOKEN=' + mp_token + '\n' in t, 'pay-set: the example kept, the line replaced in place')
        salt = re.search(r'^CHAOS_PAY_PAYER_SALT=(\S+)$', t, re.M)
        check(salt is not None and len(salt.group(1)) >= 40, 'pay-set: payer salt made')
        r = run('pay-set', 'CHAOS_MP_WEBHOOK_SECRET', stdin=mp_secret + '\r\n')
        check(r.returncode == 0 and 'payer salt' not in r.stdout and re.search(r'^CHAOS_PAY_PAYER_SALT=(\S+)$', text(), re.M).group(1) == salt.group(1),
              'pay-set: the salt is made once and kept')
        for name, val in (('CHAOS_PAY_PIX_PROVIDER', 'mercadopago'), ('CHAOS_PAY_PAYPAL_PROVIDER', 'paypal'),
                          ('CHAOS_PAYPAL_CLIENT_ID', pp_id), ('CHAOS_PAYPAL_CLIENT_SECRET', pp_secret),
                          ('CHAOS_PAYPAL_WEBHOOK_ID', '1JE4291016473214C'), ('CHAOS_PAYPAL_ENV', 'live'),
                          ('CHAOS_PAY_PAYER_EMAIL', 'donor+{account}@example.org'), ('CHAOS_PAYPAL_CATEGORY', 'DIGITAL_GOODS')):
            r = run('pay-set', name, stdin='  ' + val + '  \n')
            check(r.returncode == 0 and name + ' saved' in r.stdout and name + '=' + val + '\n' in text(), 'pay-set %s: %s' % (name, r.stdout + r.stderr))
            check(val not in r.stdout + r.stderr, 'pay-set %s: the value is never echoed' % name)
            if name.endswith('_PROVIDER'):
                check('warning: site not installed' in r.stderr, 'pay-set %s: no menu_sync_cli.php, only a warning' % name)
        # B9 / L8: a provider switch runs the site's menu_sync_cli.php with the settings file; other keys do not
        mcli = os.path.join(site, 'plugins', 'chaos', 'pay', 'menu_sync_cli.php')
        open(mcli, 'w').close()
        php = os.path.join(stub, 'php')
        with open(php, 'w') as f:
            f.write('#!/usr/bin/env bash\n{ printf php; printf " [%s]" "$@"; printf " env=%s\\n" "$CHAOS_PAY_ENV"; } >> "$STUB/calls"\n'
                    '[ -z "$STUB_PHP_FAIL" ] || { echo "db down" >&2; exit 1; }\necho "donate_menu=hidden methods="\n')
        os.chmod(php, 0o755)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('pay-set', 'CHAOS_PAY_PIX_PROVIDER', stdin='off\n')
        c = calls()
        check(r.returncode == 0 and 'pay-set: donate_menu=hidden' in r.stdout
              and 'php [%s] [--site] [%s] env=%s' % (mcli, site, penv) in c, 'pay-set syncs the Donate menu: ' + r.stdout + r.stderr + c)
        r = run('pay-set', 'CHAOS_PAY_PIX_PROVIDER', stdin='mercadopago\n', extra={'STUB_PHP_FAIL': '1'})
        check(r.returncode == 0 and 'CHAOS_PAY_PIX_PROVIDER=mercadopago\n' in text()
              and 'Donate menu could not be updated: db down' in r.stderr, 'pay-set: a failed menu sync only warns: ' + r.stderr)
        open(os.path.join(stub, 'calls'), 'w').close()
        run('pay-set', 'CHAOS_PAYPAL_ENV', stdin='live\n')
        check('php' not in calls(), 'pay-set: a key other than a provider leaves the menu alone')
        os.remove(mcli)
        os.remove(php)
        check(text().count('CHAOS_PAYPAL_ENV=') == 1 and 'CHAOS_PAYPAL_ENV=sandbox' not in text(), 'pay-set: PAYPAL_ENV replaced')
        check(not [n for n in os.listdir(os.path.dirname(penv)) if n != 'payments.env'], 'pay-set: no temp file left')
        check(stat.S_IMODE(os.stat(penv).st_mode) == 0o640, 'payments.env still mode 640 after rewrites')
        r = run('pay-set', 'CHAOS_PAYPAL_CATEGORY', stdin='\n')
        check(r.returncode == 0 and 'emptied' in r.stdout and 'CHAOS_PAYPAL_CATEGORY=\n' in text(), 'pay-set: empty input empties the value')
        before = text()
        r = run('pay-set', 'CHAOS_PAYPAL_ENV', stdin='live\nCHAOS_PAY_ALLOW_MOCK=1\n')
        check(r.returncode != 0 and text() == before, 'pay-set: a second line is refused, nothing changed')
        # a hand-made duplicate line: the first is replaced, later ones go
        with open(penv, 'a') as f:
            f.write('CHAOS_PAYPAL_ENV=sandbox\n')
        run('pay-set', 'CHAOS_PAYPAL_ENV', stdin='sandbox\n')
        check(text().count('CHAOS_PAYPAL_ENV=') == 1, 'pay-set: duplicate lines collapse to one')
        run('pay-set', 'CHAOS_PAYPAL_ENV', stdin='live\n')
        # a running worker restarts after a save
        open(os.path.join(stub, 'active'), 'w').close()
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('pay-set', 'CHAOS_PAY_SITE_URL', stdin='https://donate.example.org/\n')
        check(r.returncode == 0 and 'systemctl restart chaos-payworker' in calls() and 'restarted' in r.stdout, 'pay-set restarts a running worker')
        os.remove(os.path.join(stub, 'active'))
        # a mode or owner gone wrong is put back
        os.chmod(penv, 0o666)
        run('pay-set', 'CHAOS_PAY_SITE_URL', stdin='\n')
        check(stat.S_IMODE(os.stat(penv).st_mode) == 0o640, 'pay-set puts mode 640 back')

        # status: yes / no, never a value; the webhook URLs from the site URL
        r = run('pay-status')
        out = kv(r.stdout)
        check(r.returncode == 0 and out.get('pix_provider') == 'mercadopago' and out.get('paypal_provider') == 'paypal'
              and out.get('paypal_env') == 'live' and out.get('mp_token') == 'live', 'pay-status: providers: ' + r.stdout + r.stderr)
        check(out.get('set_CHAOS_MP_ACCESS_TOKEN') == 'yes' and out.get('set_CHAOS_PAYPAL_CATEGORY') == 'no'
              and out.get('set_CHAOS_PAY_PAYER_SALT') == 'yes' and out.get('set_CHAOS_PAY_SITE_URL') == 'no', 'pay-status: set flags')
        check(out.get('paypal_category') == 'DONATION', 'pay-status: an empty category reads as the default')
        check(out.get('site_url') == 'https://example.org'
              and out.get('webhook_mercadopago') == 'https://example.org/chaos_pay_webhook.php?psp=mercadopago'
              and out.get('webhook_paypal') == 'https://example.org/chaos_pay_webhook.php?psp=paypal', 'pay-status: webhook URLs from site.env')
        check(out.get('env_file') == '640 %s:%s' % (user, group) and out.get('env_ok') == 'yes', 'pay-status: env file')
        check(out.get('site_installed') == 'yes' and out.get('worker_installed') == 'no' and out.get('worker_active') == 'inactive'
              and out.get('mock') == 'no', 'pay-status: worker and mock: ' + r.stdout)
        check('@log' in r.stdout and '@worker' in r.stdout and 'order 7: mercadopago charge 99' in r.stdout, 'pay-status: logs')
        check('donor@example.com' not in r.stdout and 'APP_USR-123' not in r.stdout, 'pay-status: e-mail and token masked in the log')
        check(run('pay-status', 'x').returncode != 0, 'pay-status takes no argument')
        run('pay-set', 'CHAOS_PAY_SITE_URL', stdin='https://donate.example.org/\n')
        out = kv(run('pay-status').stdout)
        check(out.get('webhook_paypal') == 'https://donate.example.org/chaos_pay_webhook.php?psp=paypal', 'pay-status: CHAOS_PAY_SITE_URL wins')

        # test: the providers with the secrets on curl's stdin, the webhooks unsigned
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('pay-test')
        check(r.returncode == 0 and 'pix=200 ok site=MLB token=live' in r.stdout and 'paypal=200 ok env=live' in r.stdout
              and 'webhook_pix=401 ok' in r.stdout and 'webhook_paypal=401 ok' in r.stdout, 'pay-test: ' + r.stdout + r.stderr)
        c = calls()
        check(not any(s in c for s in secrets), 'pay-test: no secret on a curl command line')
        cin = open(os.path.join(stub, 'curl.stdin')).read()
        check('url = "https://api.mercadopago.com/users/me"' in cin and 'Authorization: Bearer ' + mp_token in cin, 'pay-test: Mercado Pago on stdin')
        check('url = "https://api-m.paypal.com/v1/oauth2/token"' in cin and 'user = "%s:%s"' % (pp_id, pp_secret) in cin, 'pay-test: PayPal live host on stdin')
        check('https://donate.example.org/chaos_pay_webhook.php?psp=mercadopago' in c, 'pay-test: webhook URL called')
        r = run('pay-test', extra={'STUB_MP_CODE': '401', 'STUB_HOOK_CODE': '503'})
        check(r.returncode == 1 and 'pix=401 fail' in r.stdout and 'webhook_pix=503 fail' in r.stdout, 'pay-test: failures: ' + r.stdout)
        run('pay-set', 'CHAOS_PAYPAL_ENV', stdin='sandbox\n')
        run('pay-set', 'CHAOS_PAY_PAYPAL_PROVIDER', stdin='off\n')
        open(os.path.join(stub, 'curl.stdin'), 'w').close()
        r = run('pay-test')
        check(r.returncode == 0 and 'paypal=200 ok env=sandbox' in r.stdout and 'webhook_paypal=skipped' in r.stdout, 'pay-test: sandbox, provider off')
        check(re.search(r'^url = "https://api-m\.sandbox\.paypal\.com/v1/oauth2/token"$',
                        open(os.path.join(stub, 'curl.stdin')).read(), re.M) is not None, 'pay-test: sandbox host')
        check(run('pay-test', 'x').returncode != 0, 'pay-test takes no argument')

        # enable / disable
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('pay-enable')
        unit = os.path.join(sysd, 'chaos-payworker.service')
        check(r.returncode == 0 and 'chaos-payworker is on' in r.stdout and 'methods on: pix' in r.stdout, 'pay-enable: ' + r.stdout + r.stderr)
        ut = open(unit).read() if os.path.exists(unit) else ''
        check('--site ' + site + ' ' in ut and 'EnvironmentFile=-' + penv in ut and 'append:' + wlog in ut
              and 'ReadWritePaths=' + os.path.dirname(wlog) + '\n' in ut, 'pay-enable: unit with the real paths')
        check(os.path.isfile(os.path.join(tmp, 'logrotate-chaos')), 'pay-enable: logrotate installed')
        c = calls()
        check(c.index('systemctl daemon-reload') < c.index('systemctl enable --now chaos-payworker'), 'pay-enable: daemon-reload, then enable --now')
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('pay-enable')
        check(r.returncode == 0 and 'already' in r.stdout and 'daemon-reload' not in calls(), 'pay-enable twice: no reload')
        out = kv(run('pay-status').stdout)
        check(out.get('worker_installed') == 'yes' and out.get('worker_active') == 'active', 'pay-status after enable')
        r = run('pay-disable')
        check(r.returncode == 0 and 'systemctl disable --now chaos-payworker' in calls(), 'pay-disable: ' + r.stderr)
        r = run('pay-enable', extra={'CHAOS_SITE_DIR': os.path.join(tmp, 'nosite')})
        check(r.returncode != 0 and 'site-not-installed' in r.stderr, 'pay-enable: no site, no worker')
        check(run('pay-enable', 'x').returncode != 0 and run('pay-disable', 'x').returncode != 0, 'enable / disable take no argument')

        # a mock provider left in the file shows
        with open(penv, 'a') as f:
            f.write('CHAOS_PAY_PIX_PROVIDER=mock\n')
        out = kv(run('pay-status').stdout)
        check(out.get('mock') == 'yes' and out.get('pix_provider') == 'mock', 'pay-status: mock shows')

        check(not any(s in t for t in seen for s in secrets + (salt.group(1),)), 'no output of any pay command holds a secret')


def test_pay_refund():
    """pay-find [QUERY] | pay-refund ORDER_ID [AMOUNT_CENTS] [--already CENTS] --yes (O918): a fake php plays the site's refund_cli.php"""
    mp_token = 'APP_USR-1234567890123456-110512-0a1b2c3d4e5f60718293a4b5c6d7e8f9-123456789'
    # php: records its arguments, the settings file it was told and its temp folder; answers like refund_cli.php
    php = '''#!/usr/bin/env bash
{ printf 'php'; printf ' [%s]' "$@"; printf ' env=%s tmp=%s\\n' "$CHAOS_PAY_ENV" "$TMPDIR"; } >> "$STUB/calls"
[ -d "$TMPDIR" ] && echo "tmp=ok" >> "$STUB/calls"
case " $* " in
  *" --find "*) printf 'found=1\\norder=12 date=2026-12-01T14:03Z account=77 provider=mercadopago method=pix pack=coins500 amount_cents=4990 currency=BRL status=credited coins=1025 taken=0 refunded_cents=0 reversal=- balance=300 holds=no psp_id=123456789\\n' ;;
  *" --refund 13 "*) printf 'refund=refused reason=fully-refunded order=13\\ntext=the donation was already refunded in full\\n'; exit 1 ;;
  *" --refund "*) printf 'refund=ok order=12 provider=mercadopago refund_id=9001 refund_status=approved cents=4990 currency=BRL refunded_total=4990 left=0 sync=reversal\\nnote donor@example.com APP_USR-1234567890123456-x\\n' ;;
esac
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        site = os.path.join(tmp, 'site')
        os.makedirs(stub)
        os.makedirs(os.path.join(site, 'plugins', 'chaos', 'pay'))
        p = os.path.join(stub, 'php')
        with open(p, 'w') as f:
            f.write(php)
        os.chmod(p, 0o755)
        penv = os.path.join(tmp, 'payments.env')
        with open(penv, 'w') as f:
            f.write('CHAOS_MP_ACCESS_TOKEN=%s\n' % mp_token)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=tmp, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_PAY_ENV=penv, CHAOS_SITE_DIR=site)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)

        def run(*args, stdin=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=env, input=stdin, capture_output=True, text=True)

        def calls():
            c = os.path.join(stub, 'calls')
            out = open(c).read() if os.path.exists(c) else ''
            open(c, 'w').close()
            return out

        # no site yet: refused before php
        r = run('pay-find', '12')
        check(r.returncode != 0 and 'site-not-installed' in r.stderr and calls() == '', 'pay-find: no site, no php: ' + r.stderr)
        cli = os.path.join(site, 'plugins', 'chaos', 'pay', 'refund_cli.php')
        with open(cli, 'w') as f:
            f.write("<?php // an installed site of before --already\n")

        # find: the word as one argument, or on stdin (the app); the settings file passed by name, a private temp folder
        r = run('pay-find', 'Ash Walker')
        c = calls()
        check(r.returncode == 0 and 'found=1' in r.stdout and 'order=12 ' in r.stdout and 'holds=no' in r.stdout, 'pay-find: ' + r.stdout + r.stderr)
        check('[--site] [%s] [--find] [Ash Walker]' % site in c and 'env=' + penv in c and 'tmp=ok' in c, 'pay-find: the php call: ' + c)
        check('tmp=' + tempfile.gettempdir() + ' ' not in c, 'pay-find: never the shared temp folder')
        r = run('pay-find', stdin='  123456789 \n')
        check(r.returncode == 0 and '[--find] [123456789]' in calls(), 'pay-find: the word on stdin, trimmed')
        for bad in ('', ' ', "x'; id", 'a@b.c', 'x' * 65, '$(id)', '-rf'):
            r = run('pay-find', bad)
            check(r.returncode != 0 and calls() == '', 'pay-find refuses %r' % bad)
        check(run('pay-find', 'a', 'b').returncode != 0, 'pay-find: one word')

        # refund: --yes needed, numbers only, the amount optional
        r = run('pay-refund', '12')
        check(r.returncode != 0 and '--yes' in r.stderr and calls() == '', 'pay-refund without --yes does nothing')
        r = run('pay-refund', '12', '--yes')
        c = calls()
        check(r.returncode == 0 and 'refund=ok order=12' in r.stdout and 'sync=reversal' in r.stdout, 'pay-refund: ' + r.stdout + r.stderr)
        check('[--refund] [12] [--yes]' in c and '--cents' not in c and 'env=' + penv in c, 'pay-refund: the whole: ' + c)
        # a site older than --already would pay a repeated part twice: a part waits for the site, the whole goes
        r = run('pay-refund', '12', '990', '--already', '0', '--yes')
        check(r.returncode != 0 and 'site-outdated' in r.stderr and calls() == '', 'pay-refund: a part needs the new site: ' + r.stderr)
        with open(cli, 'w') as f:
            f.write("<?php $opts = getopt('', array('refund:', 'cents:', 'already:', 'yes'));\n")
        r = run('pay-refund', '12', '990', '--already', '0', '--yes')
        check(r.returncode == 0 and '[--refund] [12] [--cents] [990] [--already] [0] [--yes]' in calls(), 'pay-refund: a part names what was refunded')
        r = run('pay-refund', '12', '--already', '990', '--yes', '990')
        check(r.returncode == 0 and '[--cents] [990] [--already] [990]' in calls(), 'pay-refund: --already anywhere')
        r = run('pay-refund', '12', '990', '--yes')
        check(r.returncode == 0 and '[--refund] [12] [--cents] [990] [--yes]' in calls(), 'pay-refund: a part in cents')
        r = run('pay-refund', '--yes', '12', '990')
        check(r.returncode == 0 and '[--cents] [990]' in calls(), 'pay-refund: --yes anywhere')
        r = run('pay-refund', '13', '--yes')
        check(r.returncode == 1 and 'refund=refused reason=fully-refunded' in r.stdout, 'pay-refund: a refusal is exit 1')
        calls()
        for bad in (('x', '--yes'), ('0', '--yes'), ('12', '9,90', '--yes'), ('12', '0', '--yes'), ('12', '-5', '--yes'),
                    ('12', '1', '2', '--yes'), ('12;id', '--yes'), ('12345678901', '--yes'), ('12', '1234567890', '--yes'),
                    ('12', '990', '--yes', '--already'), ('12', '990', '--already', '--yes'), ('12', '990', '--already', '9,90', '--yes'),
                    ('12', '990', '--already', '-1', '--yes'), ('12', '990', '--already', '', '--yes')):
            r = run('pay-refund', *bad)
            check(r.returncode != 0 and calls() == '', 'pay-refund refuses %r' % (bad,))
        # masked: an e-mail or a token that slipped into the PHP output never shows
        r = run('pay-refund', '12', '--yes')
        check('donor@example.com' not in r.stdout and mp_token[:30] not in r.stdout and 'APP_USR-***' in r.stdout,
              'pay-refund: the output is masked: ' + r.stdout)
        check(mp_token not in calls(), 'no key on the php command line')


def test_engine_build():
    """engine-build status | start | log and engine-build-token-set (O436): a fake curl plays the GitHub API"""
    token = 'github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRsTuVwXyZ0123456789aBcDeFgHiJkLmNoPqRsTuVwXyZ01234'
    # curl: records its arguments and its stdin (the config line), answers like the GitHub API from files of $STUB
    curl = '''#!/usr/bin/env python3
import json, os, re, sys
stub = os.environ['STUB']
args = sys.argv[1:]
cfg = sys.stdin.read() if '-K' in args else ''
open(os.path.join(stub, 'calls'), 'a').write('curl ' + ' '.join(args) + '\\n')
open(os.path.join(stub, 'curl.stdin'), 'a').write(cfg + '\\n--\\n')
out = args[args.index('-o') + 1] if '-o' in args else None
data = args[args.index('-d') + 1] if '-d' in args else None
url = re.search(r'url = "([^"]+)"', cfg).group(1)
def read(name, default=''):
    p = os.path.join(stub, name)
    return open(p).read() if os.path.exists(p) else default
def answer(code, body=''):
    if out:
        open(out, 'w').write(body)
    sys.stdout.write(str(code))
    sys.exit(0)
if re.search(r'/actions/workflows/windows-package\\.yml/dispatches$', url) and data is not None:
    open(os.path.join(stub, 'dispatch.json'), 'a').write(data + '\\n')
    code = read('dispatch.code', '204').strip()
    if code == '204':
        runs = json.loads(read('runs.json', '{"workflow_runs": []}'))['workflow_runs']
        n = max([r['id'] for r in runs] + [100]) + 1
        runs.append({'id': n, 'run_number': n - 900, 'status': 'queued', 'conclusion': None, 'created_at': '2026-11-08T10:00:00Z',
                     'updated_at': '2026-11-08T10:00:00Z', 'head_sha': 'a1b2c3d4e5f6', 'html_url': 'https://github.com/o/r/actions/runs/%d' % n})
        open(os.path.join(stub, 'runs.json'), 'w').write(json.dumps({'workflow_runs': runs}))
    answer(code)
if re.search(r'/actions/workflows/windows-package\\.yml$', url):
    answer(read('token.code', '200').strip(), '{}')
if '/actions/workflows/windows-package.yml/runs?' in url:
    answer(read('runs.code', '200').strip(), read('runs.json', '{"workflow_runs": []}'))
if re.search(r'/actions/runs/\\d+/jobs', url):
    answer(200, read('jobs.json', '{"jobs": []}'))
if '/releases/tags/' in url:
    p = os.path.join(stub, 'release.json')
    answer(200 if os.path.exists(p) else 404, read('release.json', '{}'))
answer(404)
'''
    git_env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org', GIT_COMMITTER_NAME='t',
                   GIT_COMMITTER_EMAIL='t@example.org', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')

    def git(cwd, *a):
        r = subprocess.run(['git', '-C', cwd] + list(a), env=git_env, capture_output=True, text=True)
        assert r.returncode == 0, (a, r.stderr)
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        p = os.path.join(stub, 'curl')
        with open(p, 'w') as f:
            f.write(curl)
        os.chmod(p, 0o755)
        # the checkout and its origin: the client program under client/base-patches, the server under server/src-patches
        origin = os.path.join(tmp, 'origin.git')
        work = os.path.join(tmp, 'work')
        repo = os.path.join(tmp, 'repo')
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', origin], env=git_env, check=True)
        os.makedirs(os.path.join(work, 'client', 'base-patches'))
        os.makedirs(os.path.join(work, 'server', 'src-patches'))
        subprocess.run(['git', 'init', '-q', '-b', 'main', work], env=git_env, check=True)
        open(os.path.join(work, 'client', 'base-patches', '0001-a.patch'), 'w').write('a\n')
        open(os.path.join(work, 'server', 'src-patches', '0089-loot.patch'), 'w').write('a\n')
        git(work, 'add', '-A')
        git(work, 'commit', '-q', '-m', 'one')
        git(work, 'remote', 'add', 'origin', origin)
        git(work, 'push', '-q', 'origin', 'main')
        base = git(work, 'rev-parse', 'HEAD')
        subprocess.run(['git', 'clone', '-q', origin, repo], env=git_env, check=True)
        kstate = os.path.join(tmp, 'kit-state')
        site = os.path.join(tmp, 'site')
        os.makedirs(kstate)
        os.makedirs(os.path.join(site, 'updates', 'live'))
        tfile = os.path.join(tmp, 'etc', 'engine-build.token')

        def write_state(release=100, commit=base):
            with open(os.path.join(kstate, 'state'), 'w') as f:
                f.write('installed_release=%d\ndeployed_commit=%s\n' % (release, commit))

        def write_manifest(min_package):
            with open(os.path.join(site, 'updates', 'live', 'manifest.json'), 'w') as f:
                json.dump({'payload': json.dumps({'version': 90, 'min_package': min_package})}, f)

        def put(name, text):
            with open(os.path.join(stub, name), 'w') as f:
                f.write(text)

        def drop(name):
            if os.path.exists(os.path.join(stub, name)):
                os.remove(os.path.join(stub, name))

        def set_run(status, conclusion=None, run_id=101, number=101, created='2026-11-08T10:00:00Z', updated='2026-11-08T10:40:00Z'):
            put('runs.json', json.dumps({'workflow_runs': [{
                'id': run_id, 'run_number': number, 'status': status, 'conclusion': conclusion, 'created_at': created,
                'updated_at': updated, 'head_sha': 'a1b2c3d4e5f6', 'html_url': 'https://github.com/o/r/actions/runs/%d' % run_id}]}))

        write_state()
        write_manifest(30)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_KIT_STATE=kstate,
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_SITE_DIR=site, CHAOS_ENGINE_TOKEN_FILE=tfile, CHAOS_EB_WAIT='0',
                   GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR',
                  'CHAOS_UPDATE_BRANCH', 'CHAOS_RELEASE_REPO'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin=None):
            r = subprocess.run(['bash', SCRIPT] + list(args), env=env, input=stdin, capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def dispatches():
            p = os.path.join(stub, 'dispatch.json')
            return [json.loads(x) for x in open(p).read().splitlines()] if os.path.exists(p) else []

        def kv(out):
            d = {}
            for line in out.splitlines():
                if line.startswith('@'):
                    break
                if '=' in line:
                    k, v = line.split('=', 1)
                    d.setdefault(k, v)
            return d

        # no token yet: start is refused before GitHub is asked anything, status reads the public runs
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'token-missing' in r.stderr and not dispatches(), 'start without a token: ' + r.stderr)
        st = kv(run('engine-build').stdout)
        check(st.get('token') == 'no' and st.get('state') == 'none' and st.get('client_build') == '30'
              and st.get('installed_release') == '100' and st.get('release_newer') == 'no', 'status without runs: %s' % st)

        # engine-build-token-set: one line on stdin, a real shape, checked at GitHub, kept mode 600, never echoed
        for bad in ('ghp_short', 'not a token', token + '$(id)', 'github_pat_' + 'x' * 5):
            r = run('engine-build-token-set', stdin=bad + '\n')
            check(r.returncode != 0 and not os.path.exists(tfile), 'token-set refuses %r' % bad)
            check(bad not in r.stdout + r.stderr or len(bad) < 12, 'token-set: a refused value is not echoed')
        r = run('engine-build-token-set', stdin=token + '\nsecond\n')
        check(r.returncode != 0 and not os.path.exists(tfile), 'token-set: a second line is refused')
        check(run('engine-build-token-set', token).returncode != 0 and not os.path.exists(tfile),
              'token-set: a value on the command line is no input')
        put('token.code', '401')
        r = run('engine-build-token-set', stdin=token + '\n')
        check(r.returncode != 0 and 'token-refused' in r.stderr and not os.path.exists(tfile), 'token-set: GitHub 401 saves nothing: ' + r.stderr)
        put('token.code', '404')
        r = run('engine-build-token-set', stdin=token + '\n')
        check(r.returncode != 0 and 'no-access' in r.stderr and not os.path.exists(tfile), 'token-set: GitHub 404 saves nothing')
        drop('token.code')
        r = run('engine-build-token-set', stdin='  ' + token + '  \r\n')
        check(r.returncode == 0 and 'saved' in r.stdout and open(tfile).read() == token + '\n', 'token-set saves: ' + r.stdout + r.stderr)
        check(stat.S_IMODE(os.stat(tfile).st_mode) == 0o600, 'token file is mode 600: %o' % os.stat(tfile).st_mode)
        check(not [n for n in os.listdir(os.path.dirname(tfile)) if n != 'engine-build.token'], 'token-set: no temp file left')
        check('Authorization: Bearer ' + token in open(os.path.join(stub, 'curl.stdin')).read(), 'the token reaches curl on its stdin')
        check(kv(run('engine-build').stdout).get('token') == 'yes', 'status: token=yes')

        # start: the dispatch body, the client build rule, the run found
        r = run('engine-build', 'start')
        kvs = kv(r.stdout)
        check(r.returncode == 0 and kvs.get('started') == 'yes' and kvs.get('client_build') == '30'
              and kvs.get('run_id') == '101' and kvs.get('commit') == base[:7], 'start: ' + r.stdout + r.stderr)
        check(dispatches() == [{'ref': 'main', 'inputs': {'client_build': '30', 'allow_dev_key': 'false'}}],
              'start: ref main, client_build the live 30, allow_dev_key false: %s' % dispatches())
        check('start branch=main commit=%s client_build=30 run=101' % base[:7] in open(os.path.join(kstate, 'engine-build', 'log')).read(), 'start: logged')
        # a second start while the run is queued or running: refused, nothing dispatched again
        for state in ('queued', 'in_progress'):
            set_run(state, run_id=101)
            r = run('engine-build', 'start')
            check(r.returncode != 0 and 'build-running' in r.stderr and len(dispatches()) == 1, 'second start refused (%s): %s' % (state, r.stderr))

        # status of a running build, with its jobs
        put('jobs.json', json.dumps({'jobs': [
            {'name': 'server', 'status': 'completed', 'conclusion': 'success', 'steps': []},
            {'name': 'engine-linux', 'status': 'in_progress', 'conclusion': None,
             'steps': [{'name': 'Build the engine', 'status': 'in_progress', 'conclusion': None}]},
            {'name': 'publish', 'status': 'queued', 'conclusion': None, 'steps': []}]}))
        set_run('in_progress', created='2026-11-08T10:00:00Z')
        st = kv(run('engine-build').stdout)
        check(st.get('state') == 'in_progress' and st.get('run_id') == '101' and st.get('run_number') == '101'
              and st.get('job') == 'engine-linux' and st.get('step') == 'Build the engine' and st.get('jobs_done') == '1/3'
              and st.get('release_newer') == 'no' and int(st.get('elapsed_s', '0')) > 0 and st.get('url', '').startswith('https://github.com/'),
              'status in progress: %s' % st)

        # success: the release exists with the engine and is newer than the installed one
        put('release.json', json.dumps({'assets': [{'name': 'CindersOfChaos-Server-Linux.tar.gz'}]}))
        set_run('completed', 'success')
        st = kv(run('engine-build').stdout)
        check(st.get('state') == 'success' and st.get('release_tag') == 'winpkg-101' and st.get('release_ready') == 'yes'
              and st.get('release_newer') == 'yes' and st.get('finished') == '2026-11-08T10:40:00Z' and st.get('elapsed_s') == '2400',
              'status success: %s' % st)
        check(st.get('client_next') == '31' and st.get('client_changed') == 'no', 'status: client_next 31, the client program unchanged: %s' % st)
        write_state(release=101)
        check(kv(run('engine-build').stdout).get('release_newer') == 'no', 'status: the installed release is this one: not newer')
        write_state(release=100)
        put('release.json', json.dumps({'assets': [{'name': 'other.zip'}]}))
        st = kv(run('engine-build').stdout)
        check(st.get('release_ready') == 'no' and st.get('release_newer') == 'no', 'status: a release without the engine is not ready')
        drop('release.json')
        st = kv(run('engine-build').stdout)
        check(st.get('release_ready') == 'no' and st.get('release_newer') == 'no', 'status: no release yet')

        # failure and cancelled: the failed job and step
        put('jobs.json', json.dumps({'jobs': [
            {'name': 'engine-linux', 'status': 'completed', 'conclusion': 'failure',
             'steps': [{'name': 'Checkout', 'status': 'completed', 'conclusion': 'success'},
                       {'name': 'Compile the engine', 'status': 'completed', 'conclusion': 'failure'}]}]}))
        set_run('completed', 'failure')
        out = run('engine-build', 'log').stdout
        st = kv(out)
        check(st.get('state') == 'failure' and st.get('failed_job') == 'engine-linux' and st.get('failed_step') == 'Compile the engine'
              and st.get('release_newer') == 'no', 'status failure: %s' % st)
        check('@jobs' in out and 'engine-linux: failure' in out and 'step Compile the engine: failure' in out and '@history' in out
              and 'client_build=30' in out, 'log: jobs, failed step, history: ' + out)
        set_run('completed', 'cancelled')
        check(kv(run('engine-build').stdout).get('state') == 'failure', 'status: cancelled counts as failure (conclusion shows it)')
        check(kv(run('engine-build').stdout).get('conclusion') == 'cancelled', 'status: conclusion cancelled')

        # API trouble: state unknown, an error line, exit 1; refused start
        put('runs.code', '401')
        r = run('engine-build')
        check(r.returncode == 1 and kv(r.stdout).get('state') == 'unknown' and 'token-refused' in r.stdout, 'status 401: ' + r.stdout)
        put('runs.code', '500')
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'github-unreachable' in r.stderr and len(dispatches()) == 1, 'start with GitHub down: ' + r.stderr)
        drop('runs.code')

        # the client build rule
        n0 = len(dispatches())
        r = run('engine-build', 'start', '--client-build', '29')
        check(r.returncode != 0 and 'client-build-backwards' in r.stderr and len(dispatches()) == n0, 'a build number never goes backwards: ' + r.stderr)
        check(run('engine-build', 'start', '--client-build', '0').returncode != 0 and run('engine-build', 'start', '--client-build', '70000').returncode != 0
              and len(dispatches()) == n0, 'client build out of range refused')
        check(run('engine-build', 'start', '--client-build', 'x').returncode != 0 and run('engine-build', 'start', 'now').returncode != 0
              and len(dispatches()) == n0, 'bad start arguments refused')
        # a server-only change since the live client: the same number is fine
        open(os.path.join(work, 'server', 'src-patches', '0090-more.patch'), 'w').write('b\n')
        git(work, 'add', '-A')
        git(work, 'commit', '-q', '-m', 'server patch')
        git(work, 'push', '-q', 'origin', 'main')
        set_run('completed', 'success')
        r = run('engine-build', 'start')
        check(r.returncode == 0 and dispatches()[-1]['inputs']['client_build'] == '30', 'a server-only change keeps the live number: ' + r.stdout + r.stderr)
        # a client program change since the live client: the same number is refused, nothing dispatched
        open(os.path.join(work, 'client', 'base-patches', '0002-b.patch'), 'w').write('c\n')
        git(work, 'add', '-A')
        git(work, 'commit', '-q', '-m', 'client patch')
        git(work, 'push', '-q', 'origin', 'main')
        client_head = git(work, 'rev-parse', 'HEAD')
        set_run('completed', 'success', run_id=102, number=102)
        n0 = len(dispatches())
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'client-changed' in r.stderr and '--new-client' in r.stderr and len(dispatches()) == n0,
              'a changed client program refuses the live number: ' + r.stderr)
        st = kv(run('engine-build').stdout)
        check(st.get('client_changed') == 'yes' and st.get('client_next') == '31', 'status says the client program changed and the next number: %s' % st)
        # a running build is not asked about the client (no fetch while the app polls)
        set_run('in_progress', run_id=102, number=102)
        st = kv(run('engine-build').stdout)
        check('client_changed' not in st and st.get('client_next') == '31', 'status while running: client_next only: %s' % st)
        set_run('completed', 'success', run_id=102, number=102)
        # the new number with --new-client: live + 1, built, and put into clientGuardBuilds (old builds stay)
        os.makedirs(os.path.join(tmp, 'server'))
        cfg = os.path.join(tmp, 'server', 'config.lua')
        with open(cfg, 'w') as f:
            f.write('ip = "x"\nclientGuardMode = "enforce"\nclientGuardBuilds = "29, 30"\nclientGuardManifest = ""\n')
        # the kit update running: refused, nothing dispatched, nothing edited
        os.makedirs(kstate, exist_ok=True)
        import fcntl
        lockf = open(os.path.join(kstate, '.lock'), 'w')
        fcntl.flock(lockf, fcntl.LOCK_EX)
        r = run('engine-build', 'start', '--new-client')
        check(r.returncode != 0 and 'update-running' in r.stderr and len(dispatches()) == n0 and '31' not in open(cfg).read(),
              'a new number waits for a running kit update: ' + r.stderr)
        fcntl.flock(lockf, fcntl.LOCK_UN)
        lockf.close()
        check(run('engine-build', 'start', '--new-client', '--client-build', '31').returncode != 0 and len(dispatches()) == n0,
              '--new-client and --client-build together are refused')
        r = run('engine-build', 'start', '--new-client')
        check(r.returncode == 0 and dispatches()[-1]['inputs']['client_build'] == '31' and 'new_client=yes' in r.stdout
              and 'guard=added' in r.stdout and 'APK' in r.stdout, 'new client: ' + r.stdout + r.stderr)
        check('clientGuardBuilds = "29, 30, 31"' in open(cfg).read() and 'clientGuardMode = "enforce"' in open(cfg).read()
              and [n for n in os.listdir(os.path.dirname(cfg)) if n.startswith('config.lua.before-guard-')],
              'the guard list got 31, old builds stay, a backup was kept: ' + open(cfg).read())
        set_run('completed', 'success', run_id=103, number=103)
        n0 = len(dispatches())
        r = run('engine-build', 'start', '--client-build', '31')
        check(r.returncode == 0 and 'guard=present' in r.stdout and open(cfg).read().count('31') == 1,
              'a second start of 31 changes nothing in the list: ' + r.stdout + r.stderr)
        # an empty list accepts every build; a missing line is told
        with open(cfg, 'w') as f:
            f.write('clientGuardBuilds = ""\n')
        set_run('completed', 'success', run_id=104, number=104)
        check('guard=any' in run('engine-build', 'start', '--client-build', '31').stdout, 'an empty guard list is left alone')
        with open(cfg, 'w') as f:
            f.write('ip = "x"\n')
        set_run('completed', 'success', run_id=105, number=105)
        r = run('engine-build', 'start', '--client-build', '31')
        check('guard=missing' in r.stdout and 'by hand' in r.stdout and r.returncode == 0, 'no guard line: told to add it by hand: ' + r.stdout)
        os.remove(cfg)
        set_run('completed', 'success', run_id=106, number=106)
        check('guard=missing' in run('engine-build', 'start', '--client-build', '31').stdout, 'no config.lua: told')
        n0 = len(dispatches())
        set_run('completed', 'success', run_id=103, number=103)
        pend = os.path.join(kstate, 'engine-build', 'pending_client')
        check(open(pend).read().split() == ['31', client_head], 'the new number waits as pending until it is live')
        set_run('completed', 'success', run_id=103, number=103)
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'client-changed' in r.stderr, 'while 31 is not live the baseline stays: ' + r.stderr)
        check(open(pend).read().split()[0] == '31', 'the pending number is still 31')
        write_manifest(31)
        r = run('engine-build', 'start')
        check(r.returncode == 0 and dispatches()[-1]['inputs']['client_build'] == '31' and not os.path.exists(pend)
              and open(os.path.join(kstate, 'engine-build', 'client_exe_commit')).read().strip() == client_head,
              '31 live: the pending commit is the new baseline, the same number is fine again: ' + r.stdout + r.stderr)
        # no live client update: the number must be given
        os.remove(os.path.join(site, 'updates', 'live', 'manifest.json'))
        set_run('completed', 'success', run_id=104, number=104)
        n0 = len(dispatches())
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'client-build-unknown' in r.stderr and len(dispatches()) == n0, 'no live client: the number is required: ' + r.stderr)
        # no commit to compare with
        write_manifest(31)
        os.remove(os.path.join(kstate, 'state'))
        os.remove(os.path.join(kstate, 'engine-build', 'client_exe_commit'))
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'client-check-failed' in r.stderr and len(dispatches()) == n0, 'no baseline commit refuses: ' + r.stderr)
        write_state(commit=client_head)
        # O1126: the pair key of the VPS turns the encrypted build on, with a new client number
        keydir = os.path.join(tmp, 'pair_keys')
        os.makedirs(keydir)
        env['CHAOS_PAIR_KEY_DIR'] = keydir
        os.makedirs(os.path.join(work, 'server', 'tools'), exist_ok=True)
        with open(os.path.join(work, 'server', 'tools', 'client_pair.py'), 'w') as f:
            f.write('PAIR_ASSETS = 123\nPAIR_ASSETS_DAT_MD5 = "x"\n')
        git(work, 'add', '-A')
        git(work, 'commit', '-q', '-m', 'pair 123')
        git(work, 'push', '-q', 'origin', 'main')
        hjson = os.path.join(site, 'updates', 'live', 'hardening.json')
        check(kv(run('engine-build').stdout).get('encrypt_pair') == 'no', 'no pair key: an open build')
        with open(os.path.join(keydir, '123'), 'w') as f:
            f.write('ab' * 32 + '\n')
        st = kv(run('engine-build').stdout)
        check(st.get('encrypt_pair') == 'yes' and st.get('client_changed') == 'yes', 'the pair key asks for a new client: %s' % st)
        n1 = len(dispatches())
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'client-changed' in r.stderr and len(dispatches()) == n1, 'the live number is refused: ' + r.stderr)
        r = run('engine-build', 'start', '--new-client')
        check(r.returncode == 0 and 'encrypt_pair=yes' in r.stdout and dispatches()[-1]['inputs'] == {
            'client_build': '32', 'allow_dev_key': 'false', 'encrypt_pair': 'true', 'obfuscate': 'true'},
            'encrypted and obfuscated: %s %s' % (dispatches()[-1:], r.stderr))
        check('ab' * 8 not in r.stdout + r.stderr + calls(), 'the pair key is in no output')
        # live and encrypted: the same number again; without the key of the pair nothing is built
        with open(hjson, 'w') as f:
            json.dump({'format': 1, 'protections': {'pair_key': True}}, f)
        set_run('completed', 'success', run_id=120, number=120)
        r = run('engine-build', 'start')
        check(r.returncode == 0 and dispatches()[-1]['inputs'].get('encrypt_pair') == 'true'
              and dispatches()[-1]['inputs']['client_build'] == '31', 'an encrypted live client keeps its number: ' + r.stdout + r.stderr)
        os.remove(os.path.join(keydir, '123'))
        set_run('completed', 'success', run_id=121, number=121)
        n1 = len(dispatches())
        r = run('engine-build', 'start', '--new-client')
        check(r.returncode != 0 and 'pair-key-missing' in r.stderr and len(dispatches()) == n1, 'never back to open by accident: ' + r.stderr)
        os.remove(hjson)
        set_run('completed', 'success', run_id=104, number=104)
        n0 = len(dispatches())
        # GitHub refuses the dispatch
        for code, word in (('403', 'no-access'), ('422', 'workflow-refused'), ('401', 'token-refused'), ('500', 'dispatch-failed')):
            put('dispatch.code', code)
            r = run('engine-build', 'start')
            check(r.returncode != 0 and word in r.stderr and len(dispatches()) == n0 + (['403', '422', '401', '500'].index(code) + 1),
                  'dispatch %s -> %s: %s' % (code, word, r.stderr))
        drop('dispatch.code')
        # a hand-edited token file that is no token is never sent
        with open(tfile, 'w') as f:
            f.write('x"\nheader = "Evil: 1\n')
        r = run('engine-build', 'start')
        check(r.returncode != 0 and 'token-missing' in r.stderr, 'a file that is no token counts as no token: ' + r.stderr)
        check('Evil' not in open(os.path.join(stub, 'curl.stdin')).read(), 'its text never reached curl')
        # removing the token
        r = run('engine-build-token-set', stdin='\n')
        check(r.returncode == 0 and not os.path.exists(tfile) and 'removed' in r.stdout, 'token-set with nothing removes the file')

        # the token is in no output and in no process argument, ever
        check(not any(token in t or token[11:] in t for t in seen), 'no output of any engine-build command holds the token')
        check(token[11:] not in calls() and 'Bearer' not in calls() and 'github_pat' not in calls(), 'the token is never on a command line')
        check(run('engine-build', 'frobnicate').returncode != 0, 'engine-build: an unknown subcommand is refused')


def test_hardening_status():
    """hardening-status [FILE] (O828): the published client build's protections (hardening.json) and the server's Play
    Integrity switch, read only; no file, an unreadable file, the switch on with a verifier, the key file's mode only."""
    with tempfile.TemporaryDirectory() as tmp:
        site = os.path.join(tmp, 'site')
        server = os.path.join(tmp, 'server')
        cfgdir = os.path.join(server, 'data', 'scripts', 'chaos')
        os.makedirs(os.path.join(site, 'updates', 'live'))
        os.makedirs(cfgdir)
        env = dict(os.environ, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=os.path.join(tmp, 'repo'), CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_SITE_DIR=site, CHAOS_PLAY_INTEGRITY_KEY=os.path.join(tmp, 'pi.json'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)

        def run(*args):
            return subprocess.run(['bash', SCRIPT, 'hardening-status'] + list(args), env=env, capture_output=True,
                                  text=True, timeout=60)

        r = run()
        check(r.returncode == 0 and 'published=no' in r.stdout and 'server_play_integrity=unknown' in r.stdout
              and 'play_integrity_key=no' in r.stdout, 'hardening-status: nothing yet ' + r.stdout + r.stderr)
        live = os.path.join(site, 'updates', 'live', 'hardening.json')
        with open(live, 'w') as f:
            json.dump({'format': 1, 'client_build': 31, 'platform': 'windows', 'release_id': (31 << 32) | 5,
                       'protections': {'pair_key': True, 'pair_watermark': True, 'anti_debug': True}}, f)
        shutil.copy(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'playintegrity_config.lua'), cfgdir)
        r = run()
        out = r.stdout
        check(r.returncode == 0 and 'published=yes' in out and 'client_build=31' in out and 'release=build 31 run 5' in out,
              'hardening-status: the published build ' + out + r.stderr)
        check('anti_debug=on' in out and 'process_lock=off' in out and 'play_integrity=off' in out,
              'hardening-status: one line per measure ' + out)
        check('server_play_integrity=off' in out and 'server_play_integrity_mode=log' in out
              and 'server_play_integrity_verifier=no' in out, 'hardening-status: the repository defaults ' + out)
        cfg = os.path.join(cfgdir, 'playintegrity_config.lua')
        text = open(cfg).read().replace('enabled = false', 'enabled = true').replace('mode = "log"', 'mode = "enforce"')
        text = text.replace('verifier = ""', 'verifier = "python3 -I /opt/chaos/repo/server/deploy/play_integrity_verify.py one"')
        open(cfg, 'w').write(text)
        # a throwaway fixture, no real key: its marker must never reach the output
        fixture = {'private' + '_key': 'MARKER-NOT-PRINTED', 'client_email': 'a@b'}
        with open(env['CHAOS_PLAY_INTEGRITY_KEY'], 'w') as f:
            json.dump(fixture, f)
        os.chmod(env['CHAOS_PLAY_INTEGRITY_KEY'], 0o600)
        r = run()
        out = r.stdout
        check('server_play_integrity=on' in out and 'server_play_integrity_mode=enforce' in out
              and 'server_play_integrity_verifier=yes' in out and 'play_integrity_key=yes mode=600' in out,
              'hardening-status: switch on, verifier, key file ' + out)
        check('MARKER' not in out + r.stderr, 'hardening-status: the key file content is never printed')
        other = os.path.join(tmp, 'x.json')
        open(other, 'w').write('{not json')
        r = run(other)
        check(r.returncode == 0 and 'file=' + other in r.stdout and 'published=unreadable' in r.stdout,
              'hardening-status FILE: unreadable ' + r.stdout)
        check(run('a', 'b').returncode != 0, 'hardening-status: one FILE at most')
        # O1142: the test of the runtime protection, counted from the guard log and its rotated copies; never a name
        check('protected_logins=0' in run().stdout and 'protected_clean' not in run().stdout, 'hardening-status: no protected login')
        logs = os.path.join(server, 'data', 'logs')
        os.makedirs(logs)
        row = '[ClientGuard] %s 10:00:00 protected character=%s build=55 platform=windows now=clean worst=%s lock=%s\n'
        with open(os.path.join(logs, 'clientguard.log'), 'w') as f:
            f.write(row % ('2027-01-03', 'Tester One', 'clean', 'dacl+,extpoints+'))
            f.write('[ClientGuard] 2027-01-03 10:00:01 kicked ip=1.2.3.4 account=x character=Y build 7: old\n')
            f.write(row % ('2027-01-03', 'Tester Two', 'suspect:timing', 'dacl+,extpoints-'))
        with gzip.open(os.path.join(logs, 'clientguard.log-20270102.gz'), 'wt') as f:
            f.write(row % ('2027-01-02', 'Tester One', 'debugger:peb', 'dacl+,extpoints+'))
        out = run().stdout
        for want in ('protected_logins=3', 'protected_characters=2', 'protected_days=2', 'protected_last=2027-01-03',
                     'protected_builds=windows:55', 'protected_clean=1', 'protected_suspect=1', 'protected_debugger=1',
                     'protected_lock_failed=1 (extpoints)'):
            check(want in out.splitlines(), 'hardening-status: %s in %s' % (want, out))
        check('Tester' not in out and '1.2.3.4' not in out, 'hardening-status: no name and no address ' + out)


def test_pair_key():
    """pair-key-install N [FILE] [--replace] | pair-key-status (O827): the key of a sprite pair in a temporary
    CHAOS_PAIR_KEY_DIR, mode 600, one step, the fingerprint of client/tools/encrypt_pair.py, never the key on the output;
    refusals (not a key, a different key without --replace, a bad pair number). Throwaway keys only."""
    import hashlib
    import hmac
    import stat
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL)
        os.chmod(p, 0o755)
        kdir = os.path.join(tmp, 'etc', 'pair_keys')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=os.path.join(tmp, 'repo'), CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_PAIR_KEY_DIR=kdir)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)

        def run(*args, stdin=''):
            return subprocess.run(['bash', SCRIPT] + list(args), env=env, input=stdin, capture_output=True, text=True,
                                  timeout=60)

        def fp(key):
            return hmac.new(key, b'chaos-pair-fingerprint/v1', hashlib.sha256).hexdigest()[:16]

        k1 = bytes(range(32))
        k2 = bytes(range(1, 33))
        check(fp(k1) == 'a758746919ebbced', 'pair key: the fingerprint of encrypt_pair.py')
        r = run('pair-key-status')
        check(r.returncode == 0 and 'count=0' in r.stdout and 'dir=' + kdir in r.stdout, 'pair key: none yet ' + r.stdout)
        r = run('pair-key-install', '93', stdin=k1.hex().upper() + '\r\n')
        out = r.stdout + r.stderr
        check(r.returncode == 0 and fp(k1) in out, 'pair key: installed from stdin ' + out)
        check(k1.hex() not in out.lower(), 'pair key: the key is never printed')
        path = os.path.join(kdir, '93')
        check(open(path).read() == k1.hex() + '\n', 'pair key: the file holds the key in lower case')
        check(stat.S_IMODE(os.stat(path).st_mode) == 0o600, 'pair key: mode 600')
        check(stat.S_IMODE(os.stat(kdir).st_mode) == 0o700, 'pair key: folder mode 700')
        check([n for n in os.listdir(kdir) if n.startswith('.new')] == [], 'pair key: no temporary file left')
        # the same key again: nothing changes; another key: refused unless --replace
        r = run('pair-key-install', '93', stdin=k1.hex() + '\n')
        check(r.returncode == 0 and 'nothing changed' in r.stdout, 'pair key: same key again')
        r = run('pair-key-install', '93', stdin=k2.hex() + '\n')
        check(r.returncode != 0 and open(path).read() == k1.hex() + '\n', 'pair key: another key refused')
        check(k2.hex() not in (r.stdout + r.stderr).lower(), 'pair key: a refused key is not printed')
        r = run('pair-key-install', '93', '--replace', stdin=k2.hex() + '\n')
        check(r.returncode == 0 and open(path).read() == k2.hex() + '\n' and fp(k2) in r.stdout, 'pair key: --replace')
        # an uploaded file: 32 raw bytes, left where it is
        up = os.path.join(tmp, 'upload.key')
        with open(up, 'wb') as f:
            f.write(k1)
        r = run('pair-key-install', '94', up)
        check(r.returncode == 0 and fp(k1) in r.stdout and open(os.path.join(kdir, '94'), 'rb').read() == k1,
              'pair key: from a raw file ' + r.stdout + r.stderr)
        check(os.path.exists(up), 'pair key: the uploaded file is left for the owner to delete')
        # refusals: not a key, a bad pair number, a missing file, an empty stdin
        for args, stdin, label in ((('95',), 'zz' * 32 + '\n', 'not hex'), (('95',), 'ab' * 31 + '\n', 'short'),
                                   (('0',), k1.hex() + '\n', 'pair 0'), (('70000',), k1.hex() + '\n', 'pair too big'),
                                   (('x',), k1.hex() + '\n', 'pair not a number'),
                                   (('95', os.path.join(tmp, 'none')), '', 'no file'), (('95',), '', 'empty stdin')):
            r = run('pair-key-install', *args, stdin=stdin)
            check(r.returncode != 0, 'pair key: refused ' + label)
        check(not os.path.exists(os.path.join(kdir, '95')), 'pair key: nothing written for a refusal')
        check([n for n in os.listdir(kdir) if n.startswith('.new')] == [], 'pair key: no temporary file after refusals')
        # status: pair numbers and fingerprints, never a key
        with open(os.path.join(kdir, 'README'), 'w') as f:
            f.write('not a pair')
        r = run('pair-key-status')
        check(r.returncode == 0 and 'count=2' in r.stdout, 'pair key: status count ' + r.stdout)
        check('pair=93 fingerprint=%s mode=600' % fp(k2) in r.stdout, 'pair key: status of 93')
        check('pair=94 fingerprint=%s mode=600' % fp(k1) in r.stdout, 'pair key: status of 94')
        check(k1.hex() not in r.stdout and k2.hex() not in r.stdout, 'pair key: status never prints a key')
        check(run('pair-key-status', 'x').returncode != 0, 'pair key: status takes no argument')


def test_github_private():
    """github-token-set | github-token-status, admin-desktop-releases | admin-desktop-asset-url (O530, a private repository)"""
    token = 'github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRsTuVwXyZ0123456789aBcDeFgHiJkLmNoPqRsTuVwXyZ01234'
    # curl: a fake api.github.com. A private repository answers 404 to a call without the Authorization line.
    curl = '''#!/usr/bin/env python3
import json, os, re, sys
stub = os.environ['STUB']
args = sys.argv[1:]
cfg = sys.stdin.read() if '-K' in args else ''
open(os.path.join(stub, 'calls'), 'a').write('curl ' + ' '.join(args) + '\\n')
open(os.path.join(stub, 'curl.stdin'), 'a').write(cfg + '\\n--\\n')
out = args[args.index('-o') + 1] if '-o' in args else None
url = re.search(r'url = "([^"]+)"', cfg).group(1)
def read(name, default=''):
    p = os.path.join(stub, name)
    return open(p).read() if os.path.exists(p) else default
def answer(code, body=''):
    if out and out != '/dev/null':
        open(out, 'w').write(body)
    sys.stdout.write(str(code))
    sys.exit(0)
private = os.path.exists(os.path.join(stub, 'private'))
authed = 'Authorization: Bearer ' in cfg
if private and not authed:
    answer(404, '{}')
if re.search(r'/repos/o/r$', url):
    answer(read('repo.code', '200').strip(), '{}')
if re.search(r'/repos/o/r/branches/main$', url):
    answer(read('contents.code', '200').strip(), '{}')
if re.search(r'/actions/workflows/windows-package\\.yml$', url):
    answer(read('actions.code', '200').strip(), '{}')
if re.search(r'/repos/o/r/releases\\?per_page=\\d+$', url):
    answer(read('rel.code', '200').strip(), read('releases.json', '[]'))
m = re.search(r'/repos/o/r/releases/tags/(.+)$', url)
if m:
    for r in json.loads(read('releases.json', '[]')):
        if r['tag_name'] == m.group(1):
            answer(200, json.dumps(r))
    answer(404, '{}')
m = re.search(r'/repos/o/r/releases/assets/(\\d+)$', url)
if m:
    sys.stdout.write('302 https://objects.example.org/signed/' + m.group(1) + '?sig=SIGNED')
    sys.exit(0)
answer(404)
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        p = os.path.join(stub, 'curl')
        with open(p, 'w') as f:
            f.write(curl)
        os.chmod(p, 0o755)
        tfile = os.path.join(tmp, 'etc', 'github.token')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=os.path.join(tmp, 'repo'), CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_KIT_STATE=os.path.join(tmp, 'kit-state'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_SITE_DIR=os.path.join(tmp, 'site'),
                   CHAOS_GITHUB_TOKEN_FILE=tfile, CHAOS_RELEASE_REPO='o/r', GIT_CONFIG_GLOBAL='/dev/null',
                   GIT_CONFIG_SYSTEM='/dev/null')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR',
                  'CHAOS_UPDATE_BRANCH', 'CHAOS_ENGINE_TOKEN_FILE'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin=None, extra=None):
            r = subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def put(name, text):
            with open(os.path.join(stub, name), 'w') as f:
                f.write(text)

        def drop(name):
            if os.path.exists(os.path.join(stub, name)):
                os.remove(os.path.join(stub, name))

        def kv(out):
            d = {}
            for line in out.splitlines():
                if '=' in line:
                    k, v = line.split('=', 1)
                    d.setdefault(k, v)
            return d

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        # a public repository: nothing is needed
        st = kv(run('github-token-status').stdout)
        check(st.get('token') == 'no' and st.get('private') == 'no' and st.get('ready') == 'yes' and st.get('contents') == 'none',
              'status, public repository, no token: %s' % st)
        # the repository turns private
        put('private', '')
        r = run('github-token-status')
        st = kv(r.stdout)
        check(r.returncode == 0 and st.get('private') == 'yes' and st.get('ready') == 'no' and st.get('error', '').startswith('private-repo:')
              and 'github-token-set' in st.get('error', ''), 'status, private repository, no token: ' + r.stdout)
        # the admin app's questions get the word the app translates
        r = run('admin-desktop-releases')
        check(r.returncode != 0 and 'chaos-ctl: private-repo:' in r.stderr, 'admin-desktop-releases without a token: ' + r.stderr)
        r = run('admin-desktop-asset-url', 'admin-desktop-v0.4.2', 'cinders-admin.exe')
        check(r.returncode != 0 and 'private-repo' in r.stderr, 'admin-desktop-asset-url without a token: ' + r.stderr)
        r = run('engine-build')
        check(r.returncode == 1 and 'error=private-repo:' in r.stdout, 'engine-build status without a token on a private repository: ' + r.stdout)

        # github-token-set: one line on stdin, a real shape, Contents checked before it is kept
        for bad in ('ghp_short', 'not a token', token + '$(id)', 'github_pat_xx'):
            r = run('github-token-set', stdin=bad + '\n')
            check(r.returncode != 0 and not os.path.exists(tfile), 'github-token-set refuses %r' % bad)
        r = run('github-token-set', stdin=token + '\nsecond\n')
        check(r.returncode != 0 and not os.path.exists(tfile), 'a second line is refused')
        check(run('github-token-set', token).returncode != 0 and not os.path.exists(tfile), 'a value on the command line is no input')
        put('contents.code', '401')
        r = run('github-token-set', stdin=token + '\n')
        check(r.returncode != 0 and 'token-refused' in r.stderr and not os.path.exists(tfile), 'Contents 401 saves nothing: ' + r.stderr)
        put('contents.code', '404')
        r = run('github-token-set', stdin=token + '\n')
        check(r.returncode != 0 and 'no-access' in r.stderr and 'Contents read' in r.stderr and not os.path.exists(tfile),
              'Contents 404 saves nothing: ' + r.stderr)
        drop('contents.code')
        put('actions.code', '403')
        r = run('github-token-set', stdin='  ' + token + '  \r\n')
        check(r.returncode == 0 and open(tfile).read() == token + '\n' and 'Contents: ok' in r.stdout
              and 'Actions: no access' in r.stdout, 'a token without Actions is kept for the updates: ' + r.stdout + r.stderr)
        drop('actions.code')
        check(stat.S_IMODE(os.stat(tfile).st_mode) == 0o600, 'the token file is mode 600')
        r = run('github-token-set', stdin=token + '\n')
        check(r.returncode == 0 and 'Contents: ok. Actions: ok' in r.stdout, 'saved with both: ' + r.stdout)
        check('Authorization: Bearer ' + token in open(os.path.join(stub, 'curl.stdin')).read(), 'the token reaches curl on its stdin')
        st = kv(run('github-token-status').stdout)
        check(st.get('token') == 'yes' and st.get('private') == 'yes' and st.get('contents') == 'ok' and st.get('actions') == 'ok'
              and st.get('ready') == 'yes' and 'error' not in st, 'status with the token: %s' % st)
        put('contents.code', '404')
        st = kv(run('github-token-status').stdout)
        check(st.get('contents') == 'no-access' and st.get('ready') == 'no' and st.get('error', '').startswith('no-access:'),
              'status: a token that lost the repository: %s' % st)
        drop('contents.code')

        # the releases for the desktop app, through the token
        rels = [
            {'tag_name': 'winpkg-900', 'draft': False, 'assets': [{'id': 1, 'name': 'CindersOfChaos-Server-Linux.tar.gz', 'size': 5}]},
            {'tag_name': 'admin-desktop-v0.4.2', 'draft': False, 'assets': [
                {'id': 11, 'name': 'cinders-admin.exe', 'size': 100, 'browser_download_url': 'https://github.com/x/y'},
                {'id': 12, 'name': 'cinders-admin.exe.sig', 'size': 90}, {'id': 13, 'name': 'other.bin', 'size': 1}]},
            {'tag_name': 'admin-desktop-v0.5.0', 'draft': True, 'assets': []},
            {'tag_name': 'admin-desktop-v$(id)', 'draft': False, 'assets': []}]
        put('releases.json', json.dumps(rels))
        r = run('admin-desktop-releases')
        got = json.loads(r.stdout) if r.returncode == 0 else None
        check(got == [{'tag_name': 'admin-desktop-v0.4.2', 'draft': False, 'assets': [
            {'name': 'cinders-admin.exe', 'size': 100}, {'name': 'cinders-admin.exe.sig', 'size': 90}]},
            {'tag_name': 'admin-desktop-v0.5.0', 'draft': True, 'assets': []}],
              'admin-desktop-releases: only the admin-desktop releases, names and sizes, no addresses: ' + r.stdout + r.stderr)
        put('rel.code', '500')
        r = run('admin-desktop-releases')
        check(r.returncode != 0 and 'github-unreachable' in r.stderr, 'GitHub down: ' + r.stderr)
        drop('rel.code')
        check(run('admin-desktop-releases', 'x').returncode != 0, 'admin-desktop-releases takes no argument')

        # the signed address of one asset
        r = run('admin-desktop-asset-url', 'admin-desktop-v0.4.2', 'cinders-admin.exe.sig')
        check(r.returncode == 0 and r.stdout == 'https://objects.example.org/signed/12?sig=SIGNED\n', 'admin-desktop-asset-url: ' + r.stdout + r.stderr)
        cfgs = [c for c in open(os.path.join(stub, 'curl.stdin')).read().split('\n--\n') if 'releases/assets/12' in c]
        check(cfgs and 'Accept: application/octet-stream' in cfgs[0] and 'Authorization: Bearer ' + token in cfgs[0],
              'the asset question asks for the octet-stream with the token')
        r = run('admin-desktop-asset-url', 'admin-desktop-v0.4.2', 'other.bin')
        check(r.returncode != 0, 'a file that is not a cinders-admin file is refused')
        r = run('admin-desktop-asset-url', 'admin-desktop-v0.4.2', 'cinders-admin.zip')
        check(r.returncode != 0 and 'no-asset' in r.stderr, 'an asset the release lacks: ' + r.stderr)
        r = run('admin-desktop-asset-url', 'winpkg-900', 'cinders-admin.exe')
        check(r.returncode != 0 and 'admin-desktop-v' in r.stderr, 'only an admin-desktop tag')
        r = run('admin-desktop-asset-url', 'admin-desktop-v9.9.9', 'cinders-admin.exe')
        check(r.returncode != 0 and 'no-release' in r.stderr, 'a release that does not exist: ' + r.stderr)
        check(run('admin-desktop-asset-url', 'admin-desktop-v0.4.2').returncode != 0, 'two arguments are needed')

        # the old name writes the same file; the legacy setting still names the file
        os.remove(tfile)
        put('actions.code', '200')
        r = run('engine-build-token-set', stdin=token + '\n')
        check(r.returncode == 0 and open(tfile).read() == token + '\n', 'engine-build-token-set keeps the same token file: ' + r.stdout + r.stderr)
        legacy = os.path.join(tmp, 'etc', 'engine-build.token')
        r = run('github-token-set', stdin=token + '\n', extra={'CHAOS_GITHUB_TOKEN_FILE': '', 'CHAOS_ENGINE_TOKEN_FILE': legacy})
        check(r.returncode == 0 and os.path.exists(legacy), 'CHAOS_ENGINE_TOKEN_FILE still names the file: ' + r.stdout + r.stderr)

        # removing the token
        r = run('github-token-set', stdin='\n')
        check(r.returncode == 0 and not os.path.exists(tfile) and 'removed' in r.stdout, 'an empty line removes the file')
        st = kv(run('github-token-status').stdout)
        check(st.get('token') == 'no' and st.get('ready') == 'no', 'status after removing: %s' % st)

        # never in an output, never on a command line
        check(not any(token in t or token[11:] in t for t in seen), 'no output holds the token')
        check(token[11:] not in calls() and 'Bearer' not in calls(), 'the token is never on a command line')


def test_help_ai():
    """help-ai status | on | off | set-key | logs: Ember, the AI of the Help channel (server/tools/helpai.py)"""
    key = 'sk-ant-api03-' + 'Q' * 40
    key2 = 'sk-ant-api03-' + 'W' * 40
    sysctl = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  is-active*) [ -e "$STUB/active" ] && echo active || { echo inactive; exit 3; } ;;
  is-enabled*) [ -e "$STUB/enabled" ] && echo enabled || { echo disabled; exit 1; } ;;
  reenable*) touch "$STUB/enabled" ;;
  restart*) [ -n "${STUB_DIES:-}" ] || touch "$STUB/active" ;;
  disable*) rm -f "$STUB/active" "$STUB/enabled" ;;
  "show chaos-server -p User --value") echo "$STUB_USER" ;;
esac
exit 0
'''
    py = '''#!/usr/bin/env bash
echo "python $*" >> "$STUB/calls"
if [ "$1" = "-m" ] && [ "$2" = "venv" ]; then
  mkdir -p "$3/bin"
  printf '#!/usr/bin/env bash\\necho "pip $*" >> "$STUB/calls"\\n[ -z "${STUB_PIP_FAIL:-}" ]\\n' > "$3/bin/pip"
  printf '#!/usr/bin/env bash\\nexit 0\\n' > "$3/bin/python3"
  chmod +x "$3/bin/pip" "$3/bin/python3"
fi
exit 0
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub, repo = os.path.join(tmp, 'stub'), os.path.join(tmp, 'repo')
        sysd, server = os.path.join(tmp, 'systemd'), os.path.join(tmp, 'server')
        for d in (stub, sysd, server, os.path.join(repo, 'server', 'deploy', 'discord_bot'),
                  os.path.join(repo, 'server', 'tools'), os.path.join(tmp, 'etc')):
            os.makedirs(d)
        shutil.copy(os.path.join(HERE, 'chaos-helpai.service'), os.path.join(repo, 'server', 'deploy'))
        shutil.copy(os.path.join(HERE, 'discord_bot', 'requirements.txt'), os.path.join(repo, 'server', 'deploy', 'discord_bot'))
        shutil.copy(os.path.join(os.path.dirname(HERE), 'tools', 'helpai.py'), os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', sysctl), ('fakepython', py)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        me = subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip()
        envf, botenv = os.path.join(tmp, 'etc', 'helpai.env'), os.path.join(tmp, 'etc', 'discord-bot.env')
        venv, hlog = os.path.join(tmp, 'helpai-venv'), os.path.join(tmp, 'log', 'helpai.log')
        unitf = os.path.join(sysd, 'chaos-helpai.service')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, STUB_USER=me, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_HELPAI_ENV=envf, CHAOS_HELPAI_VENV=venv, CHAOS_HELPAI_LOG=hlog, CHAOS_HELPAI_WAIT='0',
                   CHAOS_BOT_ENV=botenv, CHAOS_BOT_PYTHON=os.path.join(stub, 'fakepython'), CHAOS_SYSTEMD_DIR=sysd,
                   CHAOS_LOGROTATE_FILE=os.path.join(tmp, 'logrotate-chaos'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin='', extra=None):
            r = subprocess.run(['bash', SCRIPT, 'help-ai'] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def kvs(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l and not l.startswith(('(', '@')))

        r = run()
        k = kvs(r)
        check(r.returncode == 0 and k.get('runs') == 'no' and k.get('key_set') == 'no' and k.get('state') == 'silent'
              and k.get('usd') == '', 'help-ai status before the setup: %s' % (r.stdout + r.stderr))
        r = run('on')
        check(r.returncode != 0 and 'no-key' in r.stderr and not os.path.exists(unitf) and not os.path.exists(venv),
              'help-ai on without a key changes nothing: %s' % (r.stdout + r.stderr))
        r = run('off')
        check(r.returncode == 0 and 'not installed' in r.stdout, 'help-ai off before the setup: %s' % (r.stdout + r.stderr))

        # the Discord bot's key is reused
        with open(botenv, 'w') as f:
            f.write('DISCORD_TOKEN=abc\nANTHROPIC_API_KEY=%s\n' % key)
        check(kvs(run()).get('bot_key') == 'yes', 'help-ai status sees the key of the Discord bot')
        r = run('on')
        check(r.returncode == 0 and 'copied from the Discord bot' in r.stdout and 'help-ai on: ok' in r.stdout,
              'help-ai on: %s' % (r.stdout + r.stderr))
        check(open(envf).read() == 'CHAOS_ANTHROPIC_API_KEY=%s\n' % key and os.stat(envf).st_mode & 0o777 == 0o600,
              'help-ai on writes the key file with mode 600')
        unit = open(unitf).read()
        for want in ('User=%s\n' % me, 'EnvironmentFile=-%s\n' % envf, 'ReadWritePaths=%s\n' % server,
                     'ExecStart=%s/bin/python3 -I %s/server/tools/helpai.py %s\n' % (venv, repo, server),
                     'append:%s\n' % hlog, 'PartOf=chaos-server.service\n', 'WantedBy=chaos-server.service\n'):
            check(want in unit, 'the unit of help-ai has %r:\n%s' % (want, unit))
        body = ''.join(l for l in unit.splitlines(True) if not l.startswith('#'))
        check('/opt/chaos' not in body and '/etc/chaos' not in body, 'no default path is left in the unit:\n%s' % body)
        c = calls()
        check(re.search(r'pip install .*-c \S*requirements\.txt anthropic', c) and 'systemctl reenable chaos-helpai' in c
              and 'systemctl restart chaos-helpai' in c, 'help-ai on installs the pinned library and starts: %s' % c)

        # again: nothing installed twice; the kit's own copy of the tool wins, the game unit's name is followed
        os.remove(os.path.join(stub, 'calls'))
        os.makedirs(os.path.join(server, 'tools'))
        shutil.copy(os.path.join(repo, 'server', 'tools', 'helpai.py'), os.path.join(server, 'tools'))
        r = run('on')
        check(r.returncode == 0 and 'key: already saved' in r.stdout and 'library: already installed' in r.stdout
              and 'pip ' not in calls() and '%s/tools/helpai.py %s\n' % (server, server) in open(unitf).read(),
              'help-ai on again: %s' % (r.stdout + r.stderr))

        with open(os.path.join(server, 'helpai.alive'), 'w') as f:
            f.write('{"t": %d, "state": "on"}' % time.time())
        with open(os.path.join(server, 'helpai.usage.json'), 'w') as f:
            f.write('{"month": "2026-12", "usd": 0.4321, "input": 9, "output": 3, "cache_write": 0, "cache_read": 0, "questions": 57}')
        with open(hlog, 'w') as f:
            f.write('Ember is on\nodd line with %s\n' % key)
        r = run('status')
        k = kvs(r)
        check((k.get('runs'), k.get('key_set'), k.get('unit_active'), k.get('unit_enabled'), k.get('state'), k.get('month'),
               k.get('questions'), k.get('usd')) == ('unit', 'yes', 'active', 'enabled', 'on', '2026-12', '57', '0.4321')
              and 'Ember is on' in r.stdout, 'help-ai status when it runs: %s' % (r.stdout + r.stderr))
        with open(os.path.join(server, 'helpai.alive'), 'w') as f:
            f.write('{"t": %d, "state": "on"}' % (time.time() - 100))
        check(kvs(run()).get('state') == 'silent', 'an old heartbeat is not "on"')
        r = run('logs', '1')
        check(r.returncode == 0 and 'odd line' in r.stdout and 'Ember is on' not in r.stdout, 'help-ai logs 1: %s' % r.stdout)
        check(run('logs', 'x').returncode != 0, 'help-ai logs wants a number')

        # the key by hand
        for bad in ('hello\n', key2 + '\nsecond line\n', 'sk-ant-short\n'):
            check(run('set-key', stdin=bad).returncode != 0 and key in open(envf).read(), 'help-ai set-key refuses %r' % bad[:12])
        with open(envf, 'a') as f:
            f.write('CHAOS_HELPAI_MONTHLY_USD=5\n')
        r = run('set-key', stdin='  %s \r\n' % key2)
        check(r.returncode == 0 and 'saved' in r.stdout and 'restarted' in r.stdout
              and sorted(open(envf).read().split()) == ['CHAOS_ANTHROPIC_API_KEY=' + key2, 'CHAOS_HELPAI_MONTHLY_USD=5']
              and os.stat(envf).st_mode & 0o777 == 0o600, 'help-ai set-key: %s' % (r.stdout + r.stderr))
        r = run('off')
        check(r.returncode == 0 and not os.path.exists(os.path.join(stub, 'enabled')) and key2 in open(envf).read(),
              'help-ai off keeps the key: %s' % (r.stdout + r.stderr))
        r = run('on', extra={'STUB_DIES': '1'})
        check(r.returncode != 0 and 'stopped right after the start' in r.stderr, 'a start that dies is an error: %s' % r.stderr)
        r = run('set-key', stdin='\n')
        check(r.returncode == 0 and 'removed' in r.stdout and open(envf).read() == 'CHAOS_HELPAI_MONTHLY_USD=5\n',
              'help-ai set-key with an empty line removes the key: %s' % (r.stdout + r.stderr))
        check(run('nope').returncode != 0, 'help-ai refuses an unknown word')
        everything = ''.join(seen) + calls()
        check(key not in everything and key2 not in everything, 'the key is in no output and on no command line')
        left = [f for f in os.listdir(os.path.join(tmp, 'etc')) if f not in ('helpai.env', 'discord-bot.env')]
        check(not left, 'no temporary key file is left: %r' % left)


def test_discord_bot():
    """discord-bot install | set | start | stop | restart | status | logs | patchnotes (server/deploy/discord_bot/)"""
    token = 'MTA1NzAxMjM0NTY3ODkwMTIz.GaBcDe.' + 'x' * 30
    key = 'sk-ant-api03-' + 'Z' * 40
    sysctl = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  is-active*) [ -e "$STUB/active" ] && echo active || { echo inactive; exit 3; } ;;
  is-enabled*) [ -e "$STUB/enabled" ] && echo enabled || echo disabled ;;
  enable*) touch "$STUB/enabled" ;;
  start*|restart*) touch "$STUB/active" ;;
  stop*) rm -f "$STUB/active" ;;
  show*) TZ="${TZ:-America/Sao_Paulo}" date -d @1792476001 '+%a %Y-%m-%d %H:%M:%S %Z' ;;
esac
exit 0
'''
    # CHAOS_BOT_PYTHON: -c checks pass, -m venv DIR makes DIR/bin/pip and DIR/bin/python3 stubs (no network, no pip)
    py = '''#!/usr/bin/env bash
echo "python $*" >> "$STUB/calls"
# STUB_NOVENV: no venv module until the apt-get stub put the package in
if [ "$1" = "-c" ] && [ -n "${STUB_NOVENV:-}" ] && [ ! -e "$STUB/venv_ok" ]; then exit 1; fi
if [ "$1" = "-m" ] && [ "$2" = "venv" ]; then
  mkdir -p "$3/bin"
  printf '#!/usr/bin/env bash\\necho "pip $*" >> "$STUB/calls"\\n[ -z "${STUB_PIP_FAIL:-}" ]\\n' > "$3/bin/pip"
  printf '#!/usr/bin/env bash\\nexit 0\\n' > "$3/bin/python3"
  chmod +x "$3/bin/pip" "$3/bin/python3"
fi
exit 0
'''
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        bsrc = os.path.join(repo, 'server', 'deploy', 'discord_bot')
        sysd = os.path.join(tmp, 'systemd')
        server = os.path.join(tmp, 'server')
        for d in (stub, bsrc, sysd, os.path.join(server, 'data')):
            os.makedirs(d)
        for f in ('bot.py', 'bot_core.py', 'suggest_core.py', 'announce_core.py', 'announcements.json', 'claude_client.py', 'changes_export.py', 'requirements.txt',
                  '.env.example'):
            shutil.copy(os.path.join(HERE, 'discord_bot', f), bsrc)
        shutil.copytree(os.path.join(HERE, 'discord_bot', 'cards'), os.path.join(bsrc, 'cards'))
        for f in ('chaos-discordbot.service', 'chaos-discordbot-sync.service', 'chaos-discordbot-sync.timer',
                  'chaos.logrotate'):
            shutil.copy(os.path.join(HERE, f), os.path.join(repo, 'server', 'deploy', f))
        # a git checkout (O385): the game's changes come from its history; a docs commit and merges are left out
        top = os.path.dirname(os.path.dirname(HERE))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        os.makedirs(os.path.join(repo, 'tools', 'ci'))
        shutil.copy(os.path.join(top, 'server', 'tools', 'gen_changelog.py'), os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(top, 'tools', 'ci', 'check_names.py'), os.path.join(repo, 'tools', 'ci'))
        genv = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org', GIT_COMMITTER_NAME='t',
                    GIT_COMMITTER_EMAIL='t@example.org', GIT_CONFIG_NOSYSTEM='1', HOME=tmp)

        def git(*a):
            return subprocess.run(['git', '-C', repo] + list(a), env=genv, capture_output=True, text=True,
                                  check=True).stdout.strip()

        def gcommit(path, msg):
            full = os.path.join(repo, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'a') as f:
                f.write(msg + '\n')
            git('add', '-A')
            git('commit', '-q', '-m', msg)

        git('init', '-q', '-b', 'main')
        gcommit('README.md', 'Start')
        gcommit('server/data/monster/dragon.xml', 'Dragons in the north (O999)\n\nThey guard the pass in '
                'server/data/monster/dragon.xml and drop scales.\n\nCo-Authored-By: someone')
        gcommit('docs/NOTES.md', 'Docs: a note')
        git('checkout', '-q', '-b', 'side')
        gcommit('client/overlay/modules/game_x/x.lua', 'Bigger bag window')
        git('checkout', '-q', 'main')
        gcommit('server/data/items/items.xml', 'Health potions heal more')
        git('merge', '-q', '--no-ff', '-m', 'Merge pull request #1 from side', 'side')
        aptget = '#!/usr/bin/env bash\necho "apt-get $*" >> "$STUB/calls"\n[ -n "${STUB_APT_FAIL:-}" ] && exit 100\ntouch "$STUB/venv_ok"\n'
        for name, body in (('systemctl', sysctl), ('fakepython', py), ('apt-get', aptget)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        me = subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip()
        envf = os.path.join(tmp, 'etc', 'discord-bot.env')
        botdir, data, blog = os.path.join(tmp, 'opt', 'bot'), os.path.join(tmp, 'var', 'bot'), os.path.join(tmp, 'bot.log')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_BOT_USER=me, CHAOS_BOT_ENV=envf, CHAOS_BOT_DIR=botdir, CHAOS_BOT_DATA=data, CHAOS_BOT_LOG=blog,
                   CHAOS_BOT_PYTHON=os.path.join(stub, 'fakepython'), CHAOS_BOT_WAIT='0', CHAOS_SYSTEMD_DIR=sysd,
                   CHAOS_LOGROTATE_FILE=os.path.join(tmp, 'logrotate-chaos'),
                   CHAOS_DEPLOY_STATE=os.path.join(tmp, 'deploy.state'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin=None, extra=None):
            r = subprocess.run(['bash', SCRIPT, 'discord-bot'] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def kvs(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l and not l.startswith(('(', '@')))

        # before the install: status works, start refuses, set refuses
        k = kvs(run('status'))
        check(k.get('installed') == 'no' and k.get('unit_installed') == 'no' and k.get('env_file') == 'missing'
              and k.get('set_DISCORD_TOKEN') == 'no', 'status before install: %s' % k)
        r = run('start')
        check(r.returncode != 0 and 'not-installed' in r.stderr, 'start before install is refused: ' + r.stderr)
        r = run('set', 'DISCORD_TOKEN', stdin=token + '\n')
        check(r.returncode != 0 and 'not-installed' in r.stderr and not os.path.exists(envf), 'set before install is refused')

        # no python3-venv: the install puts it in with apt-get; when apt-get fails, it stops with the hint
        r = run('install', extra={'STUB_NOVENV': '1', 'STUB_APT_FAIL': '1'})
        check(r.returncode != 0 and 'python3-venv-missing' in r.stderr and 'apt-get install -y -q python3-venv' in calls(),
              'no venv and apt-get fails: refused with the hint: ' + r.stderr)
        # install
        r = run('install', extra={'STUB_NOVENV': '1'})
        check(r.returncode == 0 and 'discord-bot install: ok' in r.stdout and 'missing settings: DISCORD_TOKEN' in r.stdout,
              'install: ' + r.stdout + r.stderr)
        check('installing python3-venv' in r.stdout, 'the install put python3-venv in first')
        for f in ('bot.py', 'bot_core.py', 'suggest_core.py', 'announce_core.py', 'announcements.json', 'claude_client.py'):
            check(os.path.exists(os.path.join(botdir, 'app', f)), 'install copies ' + f)
        check(sorted(os.listdir(os.path.join(botdir, 'app', 'cards'))) == sorted(os.listdir(os.path.join(HERE, 'discord_bot', 'cards'))),
              'install copies the cards of the scheduled posts')
        check(stat.S_IMODE(os.stat(envf).st_mode) == 0o600, 'the settings file is mode 600')
        check('DISCORD_TOKEN=' in open(envf).read(), 'the settings file starts from .env.example')
        unit = open(os.path.join(sysd, 'chaos-discordbot.service')).read()
        check('User=%s' % me in unit and 'EnvironmentFile=' + envf in unit and botdir + '/venv/bin/python3 -I ' + botdir + '/app/bot.py' in unit
              and 'ReadWritePaths=' + data in unit and 'append:' + blog in unit and 'User=chaosbot' not in unit and 'Group=chaosbot' not in unit,
              'the unit gets the configured user and paths: ' + unit)
        c = calls()
        check('python -m venv ' + botdir + '/venv' in c and 'pip install' in c and '-r ' + bsrc + '/requirements.txt' in c,
              'install makes the venv and installs the pinned requirements: ' + c)
        check('systemctl enable chaos-discordbot' in c and 'systemctl daemon-reload' in c and 'systemctl start' not in c,
              'install enables, does not start')
        check(os.path.exists(os.path.join(tmp, 'logrotate-chaos')), 'install adds the logrotate file')
        check(stat.S_IMODE(os.stat(data).st_mode) == 0o750, 'the data dir is mode 750')

        # O385: the sync unit and timer with the real paths, enabled; changes.json written at once
        sunit = open(os.path.join(sysd, 'chaos-discordbot-sync.service')).read()
        check(botdir + '/app/changes_export.py sync --repo ' + repo + ' --data ' + data + ' --server-data '
              + server + '/data' in sunit and 'ReadWritePaths=%s -%s/data/patchnotes %s' % (data, server, os.path.dirname(blog))
              in sunit and 'append:%s/discord-bot-sync.log' % os.path.dirname(blog) in sunit
              and '/opt/chaos' not in sunit and '/var/lib/chaos' not in sunit, 'the sync unit gets the paths: ' + sunit)
        check(' --site-launcher ' in sunit and '/plugins/chaos/assets/launcher' in sunit
              and '/plugins/chaos/assets' in sunit.split('ReadWritePaths=')[1].splitlines()[0]
              and ' --state ' + os.path.join(tmp, 'deploy.state') + '\n' in sunit,
              'the sync unit copies the launcher pictures to the site (O552): ' + sunit)
        check(os.path.exists(os.path.join(sysd, 'chaos-discordbot-sync.timer'))
              and 'systemctl enable --now chaos-discordbot-sync.timer' in c, 'the sync timer is installed and started')
        check(os.path.exists(os.path.join(botdir, 'app', 'changes_export.py')), 'install copies changes_export.py')
        check(os.path.isdir(os.path.join(server, 'data', 'patchnotes')), 'install makes SERVER/data/patchnotes')
        cpath = os.path.join(data, 'changes.json')
        check('changes: 3 game changes' in r.stdout, 'install runs the first sync: ' + r.stdout + r.stderr)
        ch = json.load(open(cpath, encoding='utf-8'))
        subjects = [x['subject'] for x in ch['commits']]
        check(sorted(subjects) == ['Bigger bag window', 'Dragons in the north', 'Health potions heal more'],
              'changes: game commits only, no docs, no merge, roadmap id cut: %s' % subjects)
        dragon = [x for x in ch['commits'] if x['subject'] == 'Dragons in the north'][0]
        check(dragon['body'] == 'They guard the pass in and drop scales.' and dragon['tags'] == ['content']
              and ch['head'] == git('rev-parse', 'HEAD'), 'changes: body without paths or trailers, head: %s' % dragon)
        st = os.stat(cpath)
        check(stat.S_IMODE(st.st_mode) == 0o640 and (st.st_uid, st.st_gid) == (os.stat(data).st_uid, os.stat(data).st_gid),
              'changes.json: mode 640, owner of the data dir')
        mtime = os.stat(cpath).st_mtime_ns

        # idempotent: nothing is redone, a changed file is copied
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('install')
        c = calls()
        check(r.returncode == 0 and 'requirements: already installed' in r.stdout and 'unit: already installed' in r.stdout
              and 'pip install' not in c and '-m venv' not in c and 'restart' not in c, 'install twice changes nothing: ' + r.stdout + c)
        check('sync timer: already installed' in r.stdout and 'daemon-reload' not in c
              and 'changes: 3 game changes (unchanged)' in r.stdout and os.stat(cpath).st_mtime_ns == mtime,
              'install twice: the sync unit and changes.json stay as they are: ' + r.stdout)
        with open(os.path.join(bsrc, 'bot.py'), 'a') as f:
            f.write('# changed\n')
        touch_active = open(os.path.join(stub, 'active'), 'w')
        touch_active.close()
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('install')
        check('systemctl restart chaos-discordbot' in calls() and 'pip install' not in calls()
              and open(os.path.join(botdir, 'app', 'bot.py')).read().endswith('# changed\n'),
              'new code is copied and the running bot restarted: ' + r.stdout)
        os.remove(os.path.join(stub, 'active'))
        r = run('install', extra={'STUB_PIP_FAIL': '1'})
        check(r.returncode == 0, 'pip is not run again for the same requirements')
        shutil.rmtree(os.path.join(botdir, 'venv'))
        r = run('install', extra={'STUB_PIP_FAIL': '1'})
        check(r.returncode != 0 and 'pip install failed' in r.stderr, 'a failed pip install fails the command')
        r = run('install')
        check(r.returncode == 0 and 'requirements: installed' in r.stdout, 'a missing venv is made again')
        r = run('install', 'x')
        check(r.returncode != 0, 'install takes no argument')

        # set: validated per name, mode 600, only that line replaced, never printed
        r = run('set', 'DISCORD_TOKEN', stdin=token + '\n')
        check(r.returncode == 0 and 'saved' in r.stdout and token not in r.stdout + r.stderr, 'set token: ' + r.stdout + r.stderr)
        check('not running' in r.stdout and 'restarted' not in r.stdout, 'set: a stopped bot is not started: ' + r.stdout)
        open(os.path.join(stub, 'active'), 'w').close()
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('set', 'DISCORD_BUGS_CHANNEL_ID', stdin='1567178340434059494\n')
        check(r.returncode == 0 and 'systemctl restart chaos-discordbot' in calls() and 'restarted' in r.stdout,
              'set: a running bot restarts with the new setting: ' + r.stdout + r.stderr)
        r = run('set', 'DISCORD_SUGGESTIONS_CHANNEL_ID', stdin='1567178340434059495\n')
        check(r.returncode == 0 and 'DISCORD_SUGGESTIONS_CHANNEL_ID=1567178340434059495' in open(envf).read(),
              'set: the suggestions channel (O1096): ' + r.stdout + r.stderr)
        os.remove(os.path.join(stub, 'active'))
        r = run('set', 'ANTHROPIC_API_KEY', stdin=key + '\n')
        check(r.returncode == 0 and key not in r.stdout + r.stderr, 'set key')
        body = open(envf).read()
        check(body.count('DISCORD_TOKEN=') == 1 and 'DISCORD_TOKEN=' + token in body and 'ANTHROPIC_API_KEY=' + key in body
              and stat.S_IMODE(os.stat(envf).st_mode) == 0o600, 'values in the file, mode 600, one line each')
        for name, bad in (('DISCORD_TOKEN', 'short'), ('DISCORD_TOKEN', token + '\nFOO=1'), ('ANTHROPIC_API_KEY', 'sk-xyz'),
                          ('DISCORD_OWNER_ID', 'abc'), ('DISCORD_OWNER_ID', '12'), ('DISCORD_BOT_MODEL', 'a b'),
                          ('DISCORD_OWNER_ID', '123456; id'), ('DISCORD_OWNER_ID', '$(id)')):
            before = open(envf).read()
            r = run('set', name, stdin=bad + '\n')
            check(r.returncode != 0 and open(envf).read() == before, 'set refuses %s=%r' % (name, bad))
        for bad in ('PATH', 'discord_token', 'DISCORD_TOKEN;id', '', 'A B'):
            r = run('set', bad, stdin='123456\n')
            check(r.returncode != 0, 'set refuses the name %r' % bad)
        check(run('set', 'DISCORD_OWNER_ID', '123456').returncode != 0, 'a value on the command line is no input')
        for name in ('DISCORD_OWNER_ID', 'DISCORD_BUGS_CHANNEL_ID'):
            check(run('set', name, stdin='111111111111111111\n').returncode == 0, 'set ' + name)

        # start needs all five settings
        r = run('start')
        check(r.returncode != 0 and 'config-missing: DISCORD_PATCH_CHANNEL_ID' in r.stderr and 'DISCORD_TOKEN' not in r.stderr
              and 'systemctl start' not in calls(), 'start names only the missing settings: ' + r.stderr)
        check(run('set', 'DISCORD_PATCH_CHANNEL_ID', stdin='222222222222222222\n').returncode == 0, 'set the last one')
        r = run('start')
        check(r.returncode == 0 and 'is active' in r.stdout and 'systemctl start chaos-discordbot' in calls(), 'start: ' + r.stdout + r.stderr)
        r = run('restart')
        check(r.returncode == 0 and 'systemctl restart chaos-discordbot' in calls(), 'restart')
        k = kvs(run('status'))
        check(k.get('installed') == 'yes' and k.get('unit_active') == 'active' and k.get('unit_enabled') == 'enabled'
              and k.get('set_DISCORD_TOKEN') == 'yes' and k.get('set_DISCORD_GUILD_ID') == 'no'
              and k.get('env_file', '').startswith('600') and k.get('model') == 'claude-sonnet-5-5', 'status after install: %s' % k)
        check(run('set', 'DISCORD_BOT_MODEL', stdin='claude-opus-5-5\n').returncode == 0
              and kvs(run('status')).get('model') == 'claude-opus-5-5', 'the model setting shows in status')
        check(run('set', 'DISCORD_BOT_MODEL', stdin='\n').returncode == 0 and '\nDISCORD_BOT_MODEL=' not in open(envf).read(),
              'an empty value removes the line')
        check(kvs(run('status')).get('patch_auto') == 'publish', 'patch_auto defaults to publish in status')
        for v in ('publish', 'off', 'preview'):
            check(run('set', 'DISCORD_BOT_PATCH_AUTO', stdin=v + '\n').returncode == 0
                  and kvs(run('status')).get('patch_auto') == v, 'DISCORD_BOT_PATCH_AUTO ' + v)
        for bad in ('auto', 'Publish', 'publish now', 'on'):
            check(run('set', 'DISCORD_BOT_PATCH_AUTO', stdin=bad + '\n').returncode != 0, 'DISCORD_BOT_PATCH_AUTO refuses ' + bad)
        # O951: the site address of the patch notes post, filled from the site settings by install, set by hand too
        check(kvs(run('status')).get('site_url') == '', 'no site url yet')
        senv = os.path.join(tmp, 'site.env')
        with open(senv, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.example.org   # PLACEHOLDER\n')
        r = run('install', extra={'CHAOS_SITE_ENV': senv})
        check(r.returncode == 0 and '\nDISCORD_BOT_SITE_URL=' not in '\n' + open(envf).read(), 'the placeholder is not copied: %r %r' % (r.stdout[-300:] + r.stderr[-300:], open(envf).read()[-300:]))
        with open(senv, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.cinders.example/\n')
        r = run('install', extra={'CHAOS_SITE_ENV': senv})
        check(r.returncode == 0 and 'site link: https://www.cinders.example' in r.stdout
              and kvs(run('status')).get('site_url') == 'https://www.cinders.example', 'install copies the site url: ' + r.stdout)
        check(oct(os.stat(envf).st_mode & 0o777) == '0o600' and 'DISCORD_TOKEN=' in open(envf).read(), 'env file kept, mode 600')
        r = run('install', extra={'CHAOS_SITE_ENV': senv})
        check('site link' not in r.stdout and ('\n' + open(envf).read()).count('\nDISCORD_BOT_SITE_URL=') == 1, 'copied once: %r %r' % (r.stdout[-300:] + r.stderr[-300:], open(envf).read()[-300:]))
        check(run('set', 'DISCORD_BOT_SITE_URL', stdin='https://jogo.cinders.example\n').returncode == 0
              and kvs(run('status')).get('site_url') == 'https://jogo.cinders.example', 'set the site url')
        check(kvs(run('status')).get('since') == 'Tue 2026-10-20 06:00:01 UTC', 'the bot start time in UTC')
        for bad in ('http://x.org', 'https://x.org/a b', 'https://x.org/?a=1', 'ftp://x'):
            check(run('set', 'DISCORD_BOT_SITE_URL', stdin=bad + '\n').returncode != 0, 'DISCORD_BOT_SITE_URL refuses ' + bad)
        k = kvs(run('status'))
        check(k.get('changes_file', 'missing') != 'missing' and 'sync_timer' in k, 'status: changes file and sync timer')
        r = run('stop')
        check(r.returncode == 0 and not os.path.exists(os.path.join(stub, 'active')), 'stop')
        r = run('start', extra={'STUB_NOPE': '1'})
        check(r.returncode == 0, 'start again')

        # logs: tokens and keys masked
        with open(blog, 'w') as f:
            f.write('line one\nlogin with %s\nkey %s\nlast\n' % (token, key))
        r = run('logs', '3')
        check(r.returncode == 0 and token not in r.stdout and key not in r.stdout and '***' in r.stdout and 'last' in r.stdout
              and 'line one' not in r.stdout, 'logs mask tokens and keys: ' + r.stdout)
        check('sk-ant-***' in run('logs').stdout, 'key masked as sk-ant-***')
        check(run('logs', 'x').returncode != 0 and run('logs', '1', '2').returncode != 0, 'logs refuses bad arguments')
        r = run('status')
        check(token not in r.stdout and key not in r.stdout and 'last' in r.stdout, 'status log tail is masked')
        check(run('nope').returncode != 0 and run('status', 'x').returncode != 0, 'unknown subcommand and arguments refused')

        # patchnotes: new files copied into SERVER/data/patchnotes, existing ones kept
        os.makedirs(os.path.join(data, 'patchnotes'))
        for n, t in (('2026-10-29.md', 'en'), ('2026-10-29.pt-br.md', 'pt')):
            open(os.path.join(data, 'patchnotes', n), 'w').write(t)
        gcommit('server/data/spells/spells.xml', 'Fireball hits harder')
        r = run('patchnotes')
        check('changes: 4 game changes' in r.stdout and json.load(open(cpath))['commits'][0]['subject'] == 'Fireball hits harder',
              'patchnotes refreshes changes.json after a new commit: ' + r.stdout + r.stderr)
        check(r.returncode == 0 and '2 files copied' in r.stdout and open(os.path.join(server, 'data', 'patchnotes', '2026-10-29.md')).read() == 'en',
              'patchnotes copies new notes: ' + r.stdout + r.stderr)
        open(os.path.join(server, 'data', 'patchnotes', '2026-10-29.md'), 'w').write('edited')
        r = run('patchnotes')
        check('0 files copied' in r.stdout and open(os.path.join(server, 'data', 'patchnotes', '2026-10-29.md')).read() == 'edited',
              'patchnotes never overwrites')

        joined = '\n'.join(seen)
        check(token not in joined and key not in joined, 'no output of any discord-bot command holds a token or a key')
        check(token not in calls() and key not in calls(), 'no command line (stubs) saw a token or a key')


SU_SYSTEMCTL = """#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  *LoadState*) echo loaded ;;
  *"-p User"*) cat "$STUB/unit_user" 2>/dev/null || echo root ;;
  *"-p Group"*) echo root ;;
  *"-p MainPID"*) echo 0 ;;
  daemon-reload) [ -n "${STUB_NORELOAD:-}" ] || sed -n 's/^User=//p' "$STUB_UNITFILE" | head -n 1 > "$STUB/unit_user" ;;
  is-active*) exit 0 ;;
  show*) echo "Tue 2026-10-20 06:00:01 UTC" ;;
esac
exit 0
"""
SU_STUBS = {
    'systemctl': SU_SYSTEMCTL,
    'ps': '#!/usr/bin/env bash\n# STUB_PROC_AFTER: the user of the process once the unit was started (a restart happened)\n'
          'if [ -n "${STUB_PROC_AFTER:-}" ] && grep -q "^systemctl start" "$STUB/calls" 2>/dev/null; then echo "  $STUB_PROC_AFTER"; '
          'else echo "  ${STUB_PROC_USER:-root}"; fi\n',
    'getent': '#!/usr/bin/env bash\necho "getent $*" >> "$STUB/calls"\n'
              'case "$1" in passwd) [ -e "$STUB/have_user" ] ;; group) [ -e "$STUB/have_group" ] ;; *) false ;; esac\n',
    'useradd': '#!/usr/bin/env bash\necho "useradd $*" >> "$STUB/calls"\ntouch "$STUB/have_user"\n',
    'chown': '#!/usr/bin/env bash\necho "chown $*" >> "$STUB/calls"\n[ -z "${STUB_CHOWN_FAIL:-}" ]\n',
    'runuser': '#!/usr/bin/env bash\necho "runuser $1 $2" >> "$STUB/calls"\nshift 3\nexec "$@"\n',
    'sleep': '#!/usr/bin/env bash\nexit 0\n',
    'systemd-analyze': '#!/usr/bin/env bash\necho "systemd-analyze $*" >> "$STUB/calls"\n'
                       '[ -z "${STUB_VERIFY_RC:-}" ] || { echo "unit.service: Unknown key name Bogus"; exit 1; }\n',
    'dbclient': '#!/usr/bin/env bash\necho "dbclient $*" >> "$STUB/calls"\n'
                '[ -z "${STUB_DBDOWN:-}" ] || exit 1\n'
                'case "$*" in *"SELECT COUNT(*) FROM mysql.user"*) echo "${STUB_DBADMIN:-0}" ;; '
                '*"SELECT 1"*) echo 1 ;; esac\n',
}


def test_server_user():
    """server-user status | fix | rollback | log (the engine ran as root: the unit gets User=chaos)"""
    unit_src = os.path.join(HERE, 'chaos-trial-server.service')
    repo_unit_src = os.path.join(HERE, 'chaos-server.service')
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        for name, body in SU_STUBS.items():
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        kit = os.path.join(tmp, 'kit')
        repo = os.path.join(tmp, 'repo')
        sysd = os.path.join(tmp, 'sysd')
        state = os.path.join(tmp, 'state')
        sulog = os.path.join(tmp, 'server-user.log')
        for d in ('server', 'database', 'run', 'logs', 'crashes', 'mariadb/bin'):
            os.makedirs(os.path.join(kit, d))
        os.makedirs(sysd)
        os.makedirs(os.path.join(repo, 'server', 'deploy'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        for d in (kit, repo, os.path.join(repo, 'server'), os.path.join(repo, 'server', 'deploy'), os.path.join(repo, 'server', 'tools')):
            os.chmod(d, 0o755)
        shutil.copy(unit_src, os.path.join(repo, 'server', 'deploy'))
        shutil.copy(repo_unit_src, os.path.join(repo, 'server', 'deploy'))
        with open(os.path.join(repo, 'server', 'deploy', 'chaos_kit_update.sh'), 'w') as f:
            f.write('#!/usr/bin/env bash\nexit 0\n')
        os.chmod(os.path.join(repo, 'server', 'deploy', 'chaos_kit_update.sh'), 0o755)
        with open(os.path.join(kit, 'start-server.sh'), 'w') as f:
            f.write('#!/bin/sh\n')
        os.chmod(os.path.join(kit, 'start-server.sh'), 0o755)
        with open(os.path.join(kit, 'chaos.env'), 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\nCHAOS_RSA_KEY_FILE="%s, key.pem,%s"\n'
                    % (os.path.join(kit, 'rsa', 'login-1.pem'), os.path.join(kit, 'etc', 'login-2.pem')))
        # the login keys: one in a folder of keys only (rsa_key.py gen), one beside another file, key.pem in the server folder
        os.makedirs(os.path.join(kit, 'rsa'))
        os.makedirs(os.path.join(kit, 'etc'))
        for k in ('rsa/login-1.pem', 'etc/login-2.pem', 'etc/other.txt', 'server/key.pem'):
            open(os.path.join(kit, k), 'w').close()
        os.chmod(os.path.join(kit, 'chaos.env'), 0o600)
        ufile = os.path.join(sysd, 'chaos-server.service')

        # the installed unit as the README's old step left it: the kit's unit with User=root (the owner of /opt/chaos-trial)
        def install_old():
            with open(unit_src) as f:
                body = f.read().replace('/opt/chaos-trial', kit).replace('User=chaos', 'User=root').replace('Group=chaos', 'Group=root')
            with open(ufile, 'w') as f:
                f.write(body)
            with open(os.path.join(stub, 'unit_user'), 'w') as f:
                f.write('root\n')
            return body

        old_body = install_old()
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_KIT_DIR=kit, CHAOS_ROOT=kit,
                   CHAOS_SERVER_DIR=os.path.join(kit, 'server'), CHAOS_REPO=repo, CHAOS_ENV=os.path.join(kit, 'chaos.env'),
                   CHAOS_LOG=os.path.join(kit, 'logs', 'server.log'), CHAOS_SYSTEMD_DIR=sysd, CHAOS_SERVER_USER_STATE=state,
                   CHAOS_SERVER_USER_LOG=sulog, CHAOS_MYSQL='dbclient', CHAOS_PID_FILE=os.path.join(kit, 'run', 'server.pid'),
                   CHAOS_UPDATE_LOG=os.path.join(tmp, 'u.log'), CHAOS_KIT_STATE=os.path.join(tmp, 'kstate'),
                   CHAOS_SERVER_USER='chaostest', STUB_UNITFILE=ufile)
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)

        def run(*args, extra=None, e=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(e or env, **(extra or {})), capture_output=True, text=True)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def reset_calls():
            open(os.path.join(stub, 'calls'), 'w').close()

        def kv(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)

        def unit_text():
            return open(ufile).read()

        # status before: a root unit, no chaos user
        r = run('server-user')
        st = kv(r)
        check(r.returncode == 0 and st.get('unit_user') == 'root' and st.get('layout') == 'kit' and st.get('runs_as_root') == 'yes'
              and st.get('user_exists') == 'no' and st.get('needs_fix') == 'yes' and st.get('target_user') == 'chaostest'
              and st.get('repo_root_owned') == 'yes' and st.get('db_admin') == 'no' and st.get('unit_backup') == 'no'
              and st.get('restart_needed') == 'no', 'server-user status before: ' + r.stdout + r.stderr)
        check(not any(c in calls() for c in ('useradd', 'chown ', 'daemon-reload')), 'server-user status changes nothing')
        check(run('server-user', 'status', 'x').returncode != 0 and run('server-user', 'nope').returncode != 0, 'server-user: bad arguments refused')
        check(run('server-user', 'fix', '--restart', '5').returncode != 0 and run('server-user', 'fix', '--restart', '9999').returncode != 0
              and run('server-user', 'fix', '--restart', 'x').returncode != 0 and run('server-user', 'fix', 'now').returncode != 0
              and 'useradd' not in calls(), 'server-user fix: the restart delay is 30 to 900 seconds')

        # refusals change nothing
        def untouched(label):
            check('useradd' not in calls() and 'chown ' not in calls() and 'daemon-reload' not in calls() and 'CREATE USER' not in calls()
                  and unit_text() == old_body and not os.path.exists(state + '/pending-backup'), label + ': nothing changed: ' + calls())

        reset_calls()
        os.chmod(os.path.join(repo, 'server'), 0o775)
        r = run('server-user', 'fix')
        check(r.returncode != 0 and 'repo-not-root-owned' in r.stderr, 'fix: a group-writable checkout is refused: ' + r.stderr)
        untouched('writable checkout')
        os.chmod(os.path.join(repo, 'server'), 0o755)
        os.chmod(kit, 0o750)
        r = run('server-user', 'fix')
        check(r.returncode != 0 and 'kit-not-traversable' in r.stderr, 'fix: a kit folder the user cannot enter is refused: ' + r.stderr)
        untouched('kit mode')
        os.chmod(kit, 0o755)
        os.rename(os.path.join(kit, 'run'), os.path.join(kit, 'run.real'))
        os.symlink(os.path.join(kit, 'run.real'), os.path.join(kit, 'run'))
        r = run('server-user', 'fix')
        check(r.returncode != 0 and 'symbolic link' in r.stderr, 'fix: a symbolic link in the way is refused: ' + r.stderr)
        untouched('symlink')
        os.unlink(os.path.join(kit, 'run'))
        os.rename(os.path.join(kit, 'run.real'), os.path.join(kit, 'run'))
        r = run('server-user', 'fix', extra={'CHAOS_REPO': kit})
        check(r.returncode != 0 and ('contain each other' in r.stderr or 'no-unit-template' in r.stderr), 'fix: the checkout inside the kit folders is refused: ' + r.stderr)
        untouched('overlap')
        r = run('server-user', 'fix', extra={'STUB_VERIFY_RC': '1'})
        check(r.returncode != 0 and 'unit-verify-failed' in r.stderr and 'Unknown key name' in r.stderr, 'fix: systemd-analyze verify failure stops it: ' + r.stderr)
        untouched('verify')
        r = run('server-user', 'fix', extra={'STUB_DBDOWN': '1'})
        check(r.returncode != 0 and 'database-down' in r.stderr, 'fix: a database that does not answer stops it: ' + r.stderr)
        check('chown ' not in calls() and unit_text() == old_body, 'fix: database down: no chown, unit untouched')
        # a repo unit installed while the settings say kit would stop the server
        with open(os.path.join(repo, 'server', 'deploy', 'chaos-server.service')) as f:
            repo_body = f.read()
        with open(ufile, 'w') as f:
            f.write(repo_body)
        reset_calls()
        r = run('server-user', 'fix')
        check(r.returncode != 0 and 'layout-mismatch' in r.stderr and unit_text() == repo_body and 'useradd' not in calls(),
              'fix: the layout of the installed unit must match the settings: ' + r.stderr)
        install_old()
        r = run('server-user', 'fix', extra={'CHAOS_SERVER_USER': 'root'})
        check(r.returncode != 0 and 'bad CHAOS_SERVER_USER' in r.stderr, 'the target user is never root')
        r = run('server-user', 'fix', extra={'CHAOS_SYSTEMD_DIR': os.path.join(tmp, 'no-such')})
        check(r.returncode != 0 and 'unit-file-not-found' in r.stderr, 'fix: no unit file, no change')

        # a drop-in that keeps User=root: the new unit is not applied, the old one is put back
        reset_calls()
        r = run('server-user', 'fix', extra={'STUB_NORELOAD': '1'})
        check(r.returncode != 0 and 'unit-user-not-applied' in r.stderr and unit_text() == old_body, 'fix: User= not applied: the old unit is back: ' + r.stderr + unit_text()[:200])
        check(calls().count('daemon-reload') == 2, 'fix: reloaded after the install and after the way back')
        for f in os.listdir(state):
            if f.startswith('chaos-server.service.before-'):
                os.unlink(os.path.join(state, f))
        os.unlink(os.path.join(stub, 'have_user'))

        # the engine runs as root (a process called tfs)
        tfs = os.path.join(tmp, 'tfs')
        fake_tfs(tfs)
        proc = subprocess.Popen([tfs, '-c', 'sleep 600; :'])
        try:
            with open(os.path.join(kit, 'run', 'server.pid'), 'w') as f:
                f.write('%d\n' % proc.pid)
            r = run('server-user')
            st = kv(r)
            check(st.get('login_keys') == '3', 'status: the login keys named in chaos.env: %r' % st)
            check(st.get('engine_pid') == str(proc.pid) and st.get('engine_user') == 'root' and st.get('runs_as_root') == 'yes'
                  and st.get('restart_needed') == 'yes', 'status: the live engine process runs as root: ' + r.stdout)
            check(kv(run('status')).get('engine_user') == 'root', 'status: engine_user line')

            # the fix
            reset_calls()
            r = run('server-user', 'fix')
            c = calls()
            check(r.returncode == 0 and 'RESULT ok: prepared' in r.stdout, 'fix: ok: ' + r.stdout + r.stderr)
            check('systemd-analyze verify' in c and c.index('systemd-analyze verify') < c.index('useradd'), 'fix: the unit is verified before anything changes')
            check('useradd --system --user-group --home-dir /var/lib/chaos --no-create-home --shell /usr/sbin/nologin chaostest' in c,
                  'fix: the system user is created without a login: ' + c)
            for d in ('server', 'database', 'run', 'logs', 'crashes'):
                check('chown -R -h chaostest:chaostest -- %s' % os.path.join(kit, d) in c, 'fix: chown of %s' % d)
            check('chown -h chaostest -- %s' % os.path.join(kit, 'chaos.env') in c, 'fix: chaos.env owned by the service user')
            for k in ('rsa/login-1.pem', 'etc/login-2.pem', 'server/key.pem', 'rsa'):
                check('chown -h chaostest:chaostest -- %s\n' % os.path.join(kit, k) in c, 'fix: the login key %s owned by the service user: %s' % (k, c))
            check('chown -h chaostest:chaostest -- %s\n' % os.path.join(kit, 'etc') not in c and 'other.txt' not in c,
                  'fix: a folder with other files in it is not given away')
            check('login keys owned by chaostest' in r.stdout, 'fix: says which keys: ' + r.stdout)
            check(repo not in ''.join(l for l in c.splitlines() if l.startswith('chown')) and 'chown -R -h chaostest:chaostest -- %s\n' % kit not in c,
                  'fix: never the checkout or the whole kit folder')
            check(('runuser -u' in c or os.stat(os.path.join(kit, 'database')).st_uid == 0) and "CREATE USER IF NOT EXISTS 'chaostest'@'localhost' IDENTIFIED VIA unix_socket" in c
                  and "GRANT ALL PRIVILEGES ON *.* TO 'chaostest'@'localhost'" in c, "fix: the kit's database gets the socket admin: " + c)
            new_body = unit_text()
            check('User=chaostest' in new_body and 'Group=chaostest' in new_body and 'User=root' not in new_body
                  and 'ExecStart=%s/start-server.sh' % kit in new_body and '/opt/chaos-trial' not in new_body,
                  'fix: the kit unit with the user and the kit folder: ' + new_body[-900:])
            baks = [f for f in os.listdir(state) if f.startswith('chaos-server.service.before-')]
            check(len(baks) == 1 and open(os.path.join(state, baks[0])).read() == old_body, 'fix: the old unit is kept: %r' % baks)
            check('systemctl daemon-reload' in c, 'fix: daemon-reload')
            check('restart: needed' in r.stdout and 'restart 300' in r.stdout and 'systemctl restart' not in c and 'systemctl stop' not in c,
                  'fix: without --restart the server is not restarted: ' + r.stdout)
            check(os.stat(state).st_mode & 0o777 == 0o700, 'fix: the state folder is private')

            # again: idempotent (the database admin is there now, the unit already has the user)
            reset_calls()
            r = run('server-user', 'fix', extra={'STUB_DBADMIN': '1'})
            c = calls()
            check(r.returncode == 0 and 'left as it is' in r.stdout and 'useradd' not in c and 'CREATE USER' not in c
                  and 'daemon-reload' not in c and unit_text() == new_body, 'fix twice: no new user, no new unit: ' + r.stdout + c)
            check(len([f for f in os.listdir(state) if f.startswith('chaos-server.service.before-')]) == 1, 'fix twice: no second backup')
            check(os.path.exists(os.path.join(stub, 'have_user')), 'fix twice: the user stays')
            st = kv(run('server-user', extra={'STUB_DBADMIN': '1'}))
            check(st.get('unit_user') == 'chaostest' and st.get('unit_current') == 'yes' and st.get('user_exists') == 'yes'
                  and st.get('db_admin') == 'yes' and st.get('unit_backup') == 'yes' and st.get('restart_needed') == 'yes'
                  and st.get('runs_as_root') == 'yes', 'status after: unit ready, engine still root until the restart: %r' % st)

            # update-apply tells that the unit still runs as root; not when it does not
            install_old()
            r = run('update-apply')
            check(r.returncode == 0 and 'warning' in r.stderr and 'server-user fix' in r.stderr, 'update-apply: warns when the unit runs as root: ' + r.stderr)
            with open(os.path.join(stub, 'unit_user'), 'w') as f:
                f.write('chaostest\n')
            r = run('update-apply')
            check(r.returncode == 0 and 'warning' not in r.stderr, 'update-apply: silent when the unit has a user: ' + r.stderr)

            # rollback (no restart)
            reset_calls()
            with open(ufile, 'w') as f:
                f.write(new_body)
            r = run('server-user', 'rollback')
            check(r.returncode == 0 and unit_text() == old_body and 'daemon-reload' in calls() and 'systemctl restart' not in calls(),
                  'rollback: the old unit is back, no restart: ' + r.stdout + r.stderr)

            # the restart part: success when the engine comes back as the service user
            with open(ufile, 'w') as f:
                f.write(new_body)
            with open(os.path.join(stub, 'unit_user'), 'w') as f:
                f.write('chaostest\n')
            with open(os.path.join(state, 'pending-backup'), 'w') as f:
                f.write(os.path.join(state, baks[0]) + '\n')
            reset_calls()
            r = run('server-user-impl', '30', extra={'STUB_PROC_USER': 'chaostest'})
            c = calls()
            check(r.returncode == 0 and 'RESULT ok' in r.stdout, 'impl: ok: ' + r.stdout + r.stderr)
            check(c.index('systemctl stop chaos-server') < c.index('chown -R -h chaostest:chaostest') < c.index('systemctl start chaos-server'),
                  'impl: stop, chown again, start: ' + c)
            check('The server restarts in 30 seconds' in open(os.path.join(kit, 'server', 'remote.cmd')).read(), 'impl: players are warned')
            check(unit_text() == new_body, 'impl: the new unit stays')
            # failure: the engine comes back as root: the old unit is put back and started
            reset_calls()
            r = run('server-user-impl', '30', extra={'STUB_PROC_USER': 'root'})
            c = calls()
            check(r.returncode == 1 and 'RESULT rolled-back' in r.stdout and unit_text() == old_body, 'impl: wrong user: rolled back: ' + r.stdout + r.stderr)
            check(c.rindex('daemon-reload') < c.rindex('systemctl restart chaos-server'), 'impl: reload, then start the old unit')
            # chown failure after the stop
            with open(ufile, 'w') as f:
                f.write(new_body)
            reset_calls()
            r = run('server-user-impl', '30', extra={'STUB_PROC_USER': 'chaostest', 'STUB_CHOWN_FAIL': '1'})
            check(r.returncode == 1 and 'RESULT rolled-back: chown failed' in r.stdout and unit_text() == old_body
                  and 'systemctl start chaos-server' in calls(), 'impl: chown failure: old unit back and started: ' + r.stdout)
            check(run('server-user-impl', '5').returncode != 0 and run('server-user-impl').returncode != 0, 'impl: the delay is checked')

            # fix --restart: detached, the log gets the result
            install_old()
            reset_calls()
            with open(os.path.join(stub, 'have_user'), 'w'):
                pass
            r = run('server-user', 'fix', '--restart', '60', extra={'STUB_PROC_USER': 'root', 'STUB_PROC_AFTER': 'chaostest', 'STUB_DBADMIN': '1'})
            check(r.returncode == 0 and 'restart: in 60 seconds' in r.stdout, 'fix --restart: scheduled: ' + r.stdout + r.stderr)
            for _ in range(100):
                if os.path.exists(sulog) and 'RESULT' in open(sulog).read():
                    break
                time.sleep(0.1)
            check(os.path.exists(sulog) and 'RESULT ok' in open(sulog).read(), 'fix --restart: the detached restart finished ok: ' + (open(sulog).read() if os.path.exists(sulog) else 'no log'))
            r = run('server-user', 'log', '5')
            check(r.returncode == 0 and 'RESULT ok' in r.stdout, 'server-user log: ' + r.stdout)
        finally:
            proc.kill()
            proc.wait()

        # the repo layout (/opt/chaos): only the server folder, no database step, the repo unit
        rserver = os.path.join(tmp, 'rserver')
        os.makedirs(rserver)
        renv = dict(env, CHAOS_SERVER_DIR=rserver, CHAOS_ROOT='/opt/chaos', CHAOS_PID_FILE=os.path.join(tmp, 'none.pid'),
                    CHAOS_ENV=os.path.join(tmp, 'none.env'))
        renv.pop('CHAOS_KIT_DIR')
        with open(ufile, 'w') as f:
            f.write(repo_body.replace('User=chaos', 'User=root'))
        with open(os.path.join(stub, 'unit_user'), 'w') as f:
            f.write('root\n')
        reset_calls()
        r = run('server-user', 'fix', e=renv)
        c = calls()
        check(r.returncode == 0 and 'User=chaostest' in unit_text() and 'ExecStart=/opt/chaos/server/tfs' in unit_text(), 'repo layout: the repo unit: ' + r.stdout + r.stderr)
        check('chown -R -h chaostest:chaostest -- %s' % rserver in c and c.count('chown ') == 1 and 'dbclient' not in c and 'runuser' not in c,
              'repo layout: only the server folder, no database step: ' + c)
        check(kv(run('server-user', e=renv)).get('layout') == 'repo', 'repo layout: status')
        r = run('server-user', 'fix', e=dict(renv, CHAOS_ROOT='/srv/other'))
        check(r.returncode != 0 and 'layout-unsupported' in r.stderr, 'repo layout: another root folder is refused: ' + r.stderr)



TZ_TIMEDATECTL = '''#!/usr/bin/env bash
echo "timedatectl $*" >> "$STUB/calls"
case "$*" in
  "show -p Timezone --value") cat "$STUB/tz" 2>/dev/null ;;
  "set-timezone "*) printf '%s\\n' "$2" > "$STUB/tz" ;;
  status) echo "                Time zone: $(cat "$STUB/tz" 2>/dev/null) (XXX, +0000)" ;;
esac
'''


def test_timezone():
    """chaos-ctl.sh timezone [set] (O439): the decision of server/tools/chaos_timezone.py with a fake timedatectl; TZ is
    the process zone the offset comes from (BRT3 = UTC-3, UTC0 = UTC); nothing here touches the real zone."""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        os.makedirs(stub)
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'chaos_timezone.py'), os.path.join(repo, 'server', 'tools'))
        for name, body in (('systemctl', SYSTEMCTL), ('timedatectl', TZ_TIMEDATECTL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        env_file = os.path.join(tmp, 'chaos.env')
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\n')
        none = os.path.join(tmp, 'none')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=env_file, CHAOS_REPO=repo,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_TZ_ETC_TIMEZONE=none, CHAOS_TZ_LOCALTIME=none, TZ='UTC0')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_TIMEZONE'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def setzone(name):
            with open(os.path.join(stub, 'tz'), 'w') as f:
                f.write(name + '\n')

        def kv(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)

        # a machine left in UTC: WRONG, exit 1, the zone, the offset, the expected zone and the fix
        setzone('Etc/UTC')
        r = run('timezone')
        d = kv(r)
        check(r.returncode == 1 and d.get('result') == 'WRONG', 'timezone: UTC is WRONG with exit 1: ' + r.stdout + r.stderr)
        check(d.get('zone') == 'Etc/UTC' and d.get('utc_offset') == '+00:00' and d.get('expected_zone') == 'America/Sao_Paulo'
              and d.get('expected_offset') == '-03:00', 'timezone: zone, offset and expected zone: ' + r.stdout)
        check(re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d', d.get('local_time', '')) is not None,
              'timezone: the local time: ' + r.stdout)
        check('chaos-ctl.sh timezone set' in d.get('detail', '') and 'restart' in d.get('detail', ''),
              'timezone: the detail names the fix')
        check('set-timezone' not in calls(), 'timezone: reading never sets anything')
        # the right zone and offset
        setzone('America/Sao_Paulo')
        r = run('timezone', extra={'TZ': 'BRT3'})
        d = kv(r)
        check(r.returncode == 0 and d.get('result') == 'OK' and d.get('utc_offset') == '-03:00'
              and d.get('zone') == 'America/Sao_Paulo', 'timezone: Sao Paulo is OK: ' + r.stdout + r.stderr)
        # a stale name with the wrong offset, and the right offset under another name: both WRONG
        check(run('timezone', extra={'TZ': 'UTC0'}).returncode == 1, 'timezone: the right name with the wrong offset is WRONG')
        setzone('Etc/UTC')
        check(run('timezone', extra={'TZ': 'BRT3'}).returncode == 1, 'timezone: the right offset under the wrong name is WRONG')
        # /etc/timezone and the /etc/localtime link are read too
        with open(os.path.join(tmp, 'etc-timezone'), 'w') as f:
            f.write('America/Sao_Paulo\n')
        setzone('')
        r = run('timezone', extra={'TZ': 'BRT3', 'CHAOS_TZ_ETC_TIMEZONE': os.path.join(tmp, 'etc-timezone')})
        check(r.returncode == 0 and kv(r).get('zone') == 'America/Sao_Paulo', 'timezone: /etc/timezone is read: ' + r.stdout)
        link = os.path.join(tmp, 'localtime')
        os.symlink('../usr/share/zoneinfo/America/Sao_Paulo', link)
        r = run('timezone', extra={'TZ': 'BRT3', 'CHAOS_TZ_LOCALTIME': link})
        check(r.returncode == 0 and kv(r).get('zone') == 'America/Sao_Paulo',
              'timezone: the /etc/localtime link is read: ' + r.stdout)

        # set: timedatectl set-timezone, the result, the restart note, never a restart
        open(os.path.join(stub, 'calls'), 'w').close()
        setzone('Etc/UTC')
        r = run('timezone', 'set', extra={'TZ': 'BRT3'})
        d = kv(r)
        check(r.returncode == 0 and 'timedatectl set-timezone America/Sao_Paulo' in calls(),
              'timezone set: sets the expected zone: ' + r.stdout + r.stderr + calls())
        check(d.get('timezone_set') == 'America/Sao_Paulo' and d.get('result') == 'OK' and d.get('zone') == 'America/Sao_Paulo',
              'timezone set: prints the result: ' + r.stdout)
        check(d.get('restart_needed') == 'yes' and 'restart' in d.get('note', '') and 'Painel > Servidor' in d.get('note', '')
              and 'Nothing was restarted' in d.get('note', ''), 'timezone set: says the game server must be restarted: ' + r.stdout)
        check('restart' not in calls().replace('set-timezone', '') and 'kill' not in calls(),
              'timezone set: never restarts by itself: ' + calls())
        # still wrong after the set (here: the process zone is UTC): exit 1, but the set was done and the note is there
        setzone('Etc/UTC')
        r = run('timezone', 'set', extra={'TZ': 'UTC0'})
        check(r.returncode == 1 and kv(r).get('result') == 'WRONG' and kv(r).get('restart_needed') == 'yes',
              'timezone set: exit 1 when the zone is still wrong: ' + r.stdout)
        # CHAOS_TIMEZONE of the env file is the expected zone
        with open(env_file, 'a') as f:
            f.write('CHAOS_TIMEZONE=Europe/Lisbon\n')
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('timezone', 'set', extra={'TZ': 'UTC0'})
        check('timedatectl set-timezone Europe/Lisbon' in calls() and kv(r).get('expected_zone') == 'Europe/Lisbon',
              'timezone set: CHAOS_TIMEZONE of the env file: ' + r.stdout + calls())
        with open(env_file, 'w') as f:
            f.write('CHAOS_DB_USER=chaos\nCHAOS_TIMEZONE="a b;id"\n')
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('timezone', 'set', extra={'TZ': 'UTC0'})
        check('timedatectl set-timezone America/Sao_Paulo' in calls(),
              'timezone set: a bad CHAOS_TIMEZONE is ignored: ' + calls())
        # refusals set nothing
        open(os.path.join(stub, 'calls'), 'w').close()
        for bad in (('timezone', 'bogus'), ('timezone', 'set', 'x'), ('timezone', 'status'), ('timezone', '$(id)')):
            check(run(*bad).returncode != 0, 'timezone refuses %r' % (bad,))
        check('set-timezone' not in calls(), 'timezone: a refused call sets nothing')
        os.unlink(os.path.join(repo, 'server', 'tools', 'chaos_timezone.py'))
        r = run('timezone')
        check(r.returncode != 0 and 'chaos_timezone.py' in r.stderr, 'timezone: a missing tool is named: ' + r.stderr)
        h = run('help').stdout
        check('timezone set' in h and 'launch-check' in h, 'help lists timezone and launch-check')


LAUNCH_MYSQL = '''#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$STUB/calls"
[ -z "${STUB_DB_FAIL:-}" ] || { echo "ERROR 2002 (HY000): Can't connect to local MySQL server" >&2; exit 1; }
case "$*" in
  *chaos_beta_testers*)
    [ -z "${STUB_NO_BETA_TABLE:-}" ] || { echo "ERROR 1146 (42S02): Table 'chaos.chaos_beta_testers' doesn't exist" >&2; exit 1; }
    echo "${STUB_BETA_TESTERS:-0}" ;;
  *chaos_shop_coins*) echo "${STUB_COINS:-0}" ;;
  *players_online*) echo "${STUB_ONLINE:-0}" ;;
  *"FROM accounts"*) echo "${STUB_ACCOUNTS:-0}" ;;
  *"FROM players"*) echo "${STUB_PLAYERS:-0}" ;;
esac
'''
LAUNCH_GIT = '''#!/usr/bin/env bash
echo "git $*" >> "$STUB/calls"
shift 4
case "$1 $2" in
  "rev-parse --short") echo abc1234 ;;
  "symbolic-ref --short") echo main ;;
  "status --porcelain") [ -z "${STUB_GIT_DIRTY:-}" ] || echo " M x.lua" ;;
  "rev-parse HEAD") echo abc1234deadbeef ;;
  "describe --tags") echo winpkg-50 ;;
esac
'''


def test_launch_check():
    """chaos-ctl.sh launch-check [--json] [--max-players N] [--launch ...] (O440): the wiring of launch_check.py with a stub
    mysql and git; the decisions are launch_check_test.py's. Made-up values only."""
    repo_root = os.path.dirname(os.path.dirname(HERE))
    fake_key = '00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff'
    fake_salt = 'feedfacecafebeef' * 4   # CHAOS_MC_SALT (/ipallow), made up
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        cfg = os.path.join(server, 'data', 'scripts', 'chaos')
        bdir = os.path.join(tmp, 'backups')
        for d in (stub, os.path.join(repo, 'server', 'tools'), os.path.join(repo, 'server', 'deploy'), cfg,
                  os.path.join(server, 'data', 'patchnotes'), os.path.join(bdir, 'db')):
            os.makedirs(d)
        shutil.copy(os.path.join(repo_root, 'server', 'tools', 'chaos_timezone.py'), os.path.join(repo, 'server', 'tools'))
        shutil.copy(os.path.join(HERE, 'launch_check.py'), os.path.join(repo, 'server', 'deploy'))
        for name, body in (('systemctl', SYSTEMCTL), ('mysql', LAUNCH_MYSQL), ('git', LAUNCH_GIT),
                           ('timedatectl', TZ_TIMEDATECTL)):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        with open(os.path.join(stub, 'tz'), 'w') as f:
            f.write('America/Sao_Paulo\n')

        def put(path, text):
            with open(path, 'w') as f:
                f.write(text)
        put(os.path.join(cfg, 'beta_config.lua'), 'return {enabled = false}\n')
        put(os.path.join(cfg, 'beta_mode_config.lua'), 'return {enabled = false}\n')
        put(os.path.join(cfg, 'pvp_optin_config.lua'), 'return {enabled = true}\n')
        # the configs read the one launch value (O463); an example launch, the owner's date is never pinned here
        put(os.path.join(cfg, 'launch_config.lua'), 'return {\n\tlaunch = "2031-03-14 18:00"\n}\n')
        lc = 'dofile("data/scripts/chaos/launch_core.lua")'
        put(os.path.join(cfg, 'season_config.lua'),
            'return {seasons = {{id = 1, start = %s.ymd(0), finish = %s.ymd(91), lengthDays = 91, hour = 18}}}\n' % (lc, lc))
        put(os.path.join(cfg, 'battleground_config.lua'), 'return {season = {weeks = 8, epoch = %s.parts(0)}}\n' % lc)
        put(os.path.join(cfg, 'founder_config.lua'), 'local START = %s.stamp(0)\nlocal END = %s.stamp(28)\n' % (lc, lc))
        put(os.path.join(cfg, 'creator_codes_config.lua'),
            'return {launchBonusStart = %s.stamp(0), launchBonusDays = 30}\n' % lc)
        put(os.path.join(server, 'config.lua'),
            'worldType = "pvp"\nprotectionLevel = 50\nmaxPlayers = 400\nchaosWideSpellIds = true\nclientGuardMode = "enforce"\nclientGuardKey = os.getenv("CHAOS_CLIENT_KEY") or ""\n'
            'clientGuardAllowDevKey = false\n')
        for n in ('2031-03-14.md', '2031-03-14.pt-br.md'):
            put(os.path.join(server, 'data', 'patchnotes', n), 'x\n')
        # a clean house item store check of this server (O953: launch_check.py check house_store)
        put(os.path.join(server, 'data', 'chaos_house_store_check.json'),
            '{"time": %d, "rows": 3, "orphans": 0, "orphanItems": 0}\n' % int(time.time()))
        dump = os.path.join(bdir, 'db', 'chaos-db-x-1.sql.gz')
        put(dump, '')
        env_file = os.path.join(tmp, 'chaos.env')
        good_env = 'CHAOS_DB_USER=chaos\nCHAOS_DB_PASS=secret\nCHAOS_BACKUP_DIR=%s\nCHAOS_CLIENT_KEY=%s\nCHAOS_MC_SALT=%s\n' % (
            bdir, fake_key, fake_salt)
        # an off-site copy that was sent (B13: launch_check.py check offsite); the target is made up
        target = 'CHAOS_BACKUP_REMOTE=b2:made-up-bucket\n'
        good_env += target
        offsite = os.path.join(bdir, '.offsite_last')
        offsite_sent = '%s+00:00\nencryption=age remote=b2:made-up-bucket rsync=\nchaos-db-x-1.sql.gz\n' % time.strftime(
            '%Y-%m-%dT%H:%M:%S', time.gmtime())
        put(offsite, offsite_sent)
        put(env_file, good_env)
        penv = os.path.join(tmp, 'payments.env')
        put(penv, 'CHAOS_PAY_PIX_PROVIDER=mercadopago\nCHAOS_PAY_PAYPAL_PROVIDER=off\nCHAOS_MP_ACCESS_TOKEN=APP_USR-1234567890\n')
        none = os.path.join(tmp, 'none')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_ENV=env_file, CHAOS_REPO=repo, CHAOS_MYSQL='mysql', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_PAY_ENV=penv,
                   CHAOS_BETA_CRON=os.path.join(tmp, 'chaos-beta-coins'), CHAOS_TZ_ETC_TIMEZONE=none,
                   CHAOS_TZ_LOCALTIME=none, TZ='BRT3')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR',
                  'CHAOS_TIMEZONE', 'STUB_DB_FAIL', 'STUB_NO_BETA_TABLE', 'STUB_GIT_DIRTY'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=120)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def st(r):
            out = {}
            for line in r.stdout.splitlines()[:-1]:
                p = line.split()
                if len(p) >= 2:
                    out[p[1]] = p[0]
            return out

        def snapshot():
            snap = {}
            for base in (server, bdir, repo):
                for root, _d, files in os.walk(base):
                    for f in files:
                        p = os.path.join(root, f)
                        s = os.stat(p)
                        snap[p] = (s.st_size, s.st_mtime_ns)
            for p in (env_file, penv):
                s = os.stat(p)
                snap[p] = (s.st_size, s.st_mtime_ns)
            return snap

        before = snapshot()
        r = run('launch-check', '--max-players', '400')
        s = st(r)
        check(r.returncode == 0 and len(s) == 22 and set(s.values()) == {'OK'},
              'launch-check: a good installation, 22 OK, exit 0: ' + r.stdout + r.stderr)
        check(r.stdout.splitlines()[-1] == 'launch check: 0 FAIL, 0 WARN, 22 OK', 'launch-check: the summary line: ' + r.stdout)
        check(snapshot() == before, 'launch-check changes nothing on disk')
        c = calls()
        check('SELECT COUNT(*) FROM players' in c and 'FROM chaos_shop_coins WHERE coins > 0' in c
              and 'FROM chaos_beta_testers' in c and 'FROM players_online' in c and 'FROM accounts' in c,
              'launch-check: the five count queries: ' + c)
        check('UPDATE' not in c and 'DELETE' not in c and 'INSERT' not in c,
              'launch-check: only SELECT counts reach the database')
        check(fake_key not in r.stdout + r.stderr + c and 'secret' not in c and 'APP_USR-1234567890' not in r.stdout + r.stderr,
              'launch-check: no client key, database password or token anywhere')
        r = run('launch-check')
        check(r.returncode == 0 and st(r).get('max_players') == 'WARN' and 'owner decision: 300 or 400' in r.stdout,
              'launch-check: maxPlayers is a WARN without the flag, exit 0: ' + r.stdout)
        r = run('launch-check', '--max-players', '300')
        check(r.returncode == 1 and st(r).get('max_players') == 'FAIL', 'launch-check --max-players 300 against 400: FAIL')
        r = run('launch-check', '--json', '--max-players', '400')
        try:
            d = json.loads(r.stdout)
        except ValueError:
            d = {}
            check(False, 'launch-check --json: valid JSON: ' + r.stdout)
        check(r.returncode == 0 and r.stdout.count('\n') == 1 and d.get('ok') is True and d.get('okCount') == 22
              and d.get('fail') == 0 and d.get('launch') == '2031-03-14 18:00', 'launch-check --json: one line: ' + r.stdout)
        r = run('launch-check', '--max-players', '400', '--launch', '2031-04-04 18:00')
        s = st(r)
        check(r.returncode == 1 and s.get('launch_date') == 'FAIL' and s.get('dates_season') == 'FAIL'
              and s.get('dates_founder') == 'FAIL' and s.get('patch_notes') == 'WARN',
              'launch-check --launch moves the expected date: ' + r.stdout)
        # the launch is open (O463): one WARN says so, exit 0, the rest still runs
        put(os.path.join(cfg, 'launch_config.lua'), 'return {\n\tlaunch = "open"\n}\n')
        r = run('launch-check', '--max-players', '400')
        s = st(r)
        check(r.returncode == 0 and len(s) == 22 and s.get('launch_date') == 'WARN' and 'no launch date is set' in r.stdout
              and [k for k, v in s.items() if v == 'WARN'] == ['launch_date']
              and r.stdout.splitlines()[-1] == 'launch check: 0 FAIL, 1 WARN, 21 OK',
              'launch-check: open, one WARN that says no launch date is set, exit 0: ' + r.stdout)
        r = run('launch-check', '--json', '--max-players', '400')
        try:
            d = json.loads(r.stdout)
        except ValueError:
            d = {}
        check(d.get('launch') is None and d.get('launchOpen') is True and d.get('ok') is True and d.get('warn') == 1,
              'launch-check --json: open has launch null: ' + r.stdout)
        put(os.path.join(cfg, 'launch_config.lua'), 'return {\n\tlaunch = "2031-03-14 18:00"\n}\n')

        # one thing wrong at a time
        put(os.path.join(cfg, 'pvp_optin_config.lua'), 'return {enabled = false}\n')
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('world_pvp') == 'FAIL' and 'open to everyone' in r.stdout,
              'launch-check: worldType pvp with the PvP opt-in off is open PvP: FAIL, exit 1: ' + r.stdout)
        put(os.path.join(cfg, 'pvp_optin_config.lua'), 'return {enabled = true}\n')
        put(os.path.join(cfg, 'beta_config.lua'), 'return {enabled = true}\n')
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('beta_config') == 'FAIL', 'launch-check: beta_config true: FAIL, exit 1')
        r = run('launch-check', '--beta', '--max-players', '400')
        check(r.returncode == 0 and st(r).get('beta_config') == 'OK', 'launch-check --beta allows starter coins')
        put(os.path.join(tmp, 'chaos-beta-coins'), '* * * * * root true\n')
        r = run('launch-check', '--beta', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('beta_cron') == 'FAIL' and st(r).get('beta_config') == 'OK',
              'launch-check --beta: the beta coins cron: FAIL, exit 1: ' + r.stdout)
        os.unlink(os.path.join(tmp, 'chaos-beta-coins'))
        put(os.path.join(cfg, 'beta_config.lua'), 'return {enabled = false}\n')
        put(os.path.join(tmp, 'chaos-beta-coins'), '* * * * * root true\n')
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('beta_cron') == 'FAIL', 'launch-check: the beta coins cron: FAIL')
        os.unlink(os.path.join(tmp, 'chaos-beta-coins'))
        put(penv, 'CHAOS_PAY_PIX_PROVIDER=mock\n')
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('payments') == 'FAIL', 'launch-check: a mock provider: FAIL: ' + r.stdout)
        put(penv, 'CHAOS_PAY_PIX_PROVIDER=off\n')
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 0 and st(r).get('payments') == 'WARN', 'launch-check: no live provider: WARN, exit 0')
        os.unlink(penv)
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 0 and st(r).get('payments') == 'WARN', 'launch-check: no payments env: WARN (providers off)')
        put(penv, 'CHAOS_PAY_PIX_PROVIDER=mercadopago\nCHAOS_MP_ACCESS_TOKEN=APP_USR-1234567890\n')
        put(env_file, good_env.replace('CHAOS_MC_SALT=%s\n' % fake_salt, ''))
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('mc_salt') == 'FAIL' and 'no CHAOS_MC_SALT' in r.stdout,
              'launch-check: the VPS env without the /ipallow salt: FAIL, exit 1: ' + r.stdout)
        put(env_file, good_env)
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 0 and st(r).get('mc_salt') == 'OK' and fake_salt not in r.stdout + r.stderr,
              'launch-check: the salt set: OK, its value never printed')
        r = run('launch-check', '--max-players', '400', extra={'STUB_PLAYERS': '12', 'STUB_COINS': '3', 'STUB_ACCOUNTS': '9'})
        check(r.returncode == 0 and st(r).get('database') == 'WARN' and 'players 12' in r.stdout
              and 'accounts with coins 3' in r.stdout, 'launch-check: players before the wipe: WARN, counts only: ' + r.stdout)
        r = run('launch-check', '--max-players', '400', extra={'STUB_NO_BETA_TABLE': '1'})
        check(r.returncode == 1 and st(r).get('database') == 'FAIL' and 'beta_testers (no-table)' in r.stdout,
              'launch-check: a missing table fails only that count: ' + r.stdout)
        r = run('launch-check', '--max-players', '400', extra={'STUB_DB_FAIL': '1'})
        check(r.returncode == 1 and st(r).get('database') == 'FAIL' and 'players (database)' in r.stdout and len(st(r)) == 22,
              'launch-check: the database down: FAIL, no crash, every other check ran: ' + r.stdout)
        r = run('launch-check', '--max-players', '400', extra={'STUB_GIT_DIRTY': '1'})
        check(r.returncode == 0 and st(r).get('checkout') == 'WARN' and 'dirty' in r.stdout,
              'launch-check: a dirty checkout: WARN')
        r = run('launch-check', '--max-players', '400', extra={'TZ': 'UTC0'})
        check(r.returncode == 1 and st(r).get('timezone') == 'FAIL' and 'chaos-ctl.sh timezone set' in r.stdout,
              'launch-check: the timezone check is the Part A one: ' + r.stdout)
        os.unlink(dump)
        r = run('launch-check', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('backup') == 'FAIL', 'launch-check: no backup: FAIL')
        put(dump, '')
        # B13: no off-site target, then a target with nothing sent, then a send; --beta excuses none of it
        put(env_file, good_env.replace(target, ''))
        r = run('launch-check', '--beta', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('offsite') == 'FAIL' and 'no off-site copy' in r.stdout,
              'launch-check --beta: no off-site target: FAIL, exit 1: ' + r.stdout)
        put(env_file, good_env)
        os.unlink(offsite)
        r = run('launch-check', '--beta', '--max-players', '400')
        check(r.returncode == 1 and st(r).get('offsite') == 'FAIL' and 'no copy was ever sent' in r.stdout,
              'launch-check --beta: a target and nothing sent: FAIL, exit 1: ' + r.stdout)
        put(offsite, offsite_sent)
        r = run('launch-check', '--beta', '--max-players', '400')
        check(r.returncode == 0 and st(r).get('offsite') == 'OK' and 'made-up-bucket' not in r.stdout,
              'launch-check --beta: a send done: OK, exit 0, the target not printed: ' + r.stdout)

        # refusals: nothing reaches the shell or the SQL as text
        n = len(calls())
        for bad in (('launch-check', 'x'), ('launch-check', '--json;id'), ('launch-check', '--max-players', 'x'),
                    ('launch-check', '--max-players', '0'), ('launch-check', '--max-players', '1234567'),
                    ('launch-check', '--max-players'), ('launch-check', '--launch', 'soon'),
                    ('launch-check', '--launch', '2026-11-20'), ('launch-check', '--launch', '2026-11-20 15:00; id'),
                    ('launch-check', '$(id)'), ('launch-check', "' OR 1=1 --")):
            check(run(*bad).returncode != 0, 'launch-check refuses %r' % (bad,))
        check(len(calls()) == n, 'launch-check: a refused call never reaches the database')
        os.unlink(os.path.join(repo, 'server', 'deploy', 'launch_check.py'))
        r = run('launch-check')
        check(r.returncode != 0 and 'launch_check.py' in r.stderr, 'launch-check: a missing tool is named: ' + r.stderr)


HOUSE_FIXER = r"""#!/usr/bin/env python3
# stub of server/tools/fix_houses.py: records its arguments and whether the server was stopped, prints like the real one
import os
import sys
stub = os.environ['STUB']
calls = os.path.join(stub, 'calls')
with open(calls, 'a') as f:
    f.write('fix_houses ' + ' '.join(sys.argv[1:]) + '\n')
mode = os.environ.get('STUB_HF', 'plan')
if mode == 'refuse':
    print('refused: map write guard: a far tile changed')
    sys.exit(1)
if mode == 'nothing':
    print('0 tile(s) to rewrite; 0 finding(s) for a human; 0 known and left')
    print('house fixer: nothing to fix')
    sys.exit(0)
print('PZ_ADD               2 tile(s) in 1 house(s)')
print('PVP_CLEAR            3 tile(s) in 2 house(s)')
print('5 tile(s) to rewrite; 1 finding(s) for a human; 1 known and left')
print('HUMAN NO_DOOR house=7: no door')
if '--write' in sys.argv:
    world = os.path.join(sys.argv[1], 'data', 'world')
    m = os.path.join(world, os.environ.get('STUB_MAP', 'chaos.otbm'))
    with open(m + '.tmp', 'wb') as f:
        f.write(b'OTBM-fixed')
    os.replace(m + '.tmp', m)
    print('house fixer: 5 tile(s) rewritten in ' + m)
else:
    print('house fixer: dry run, nothing written (--write applies the plan)')
"""


def test_house_fix():
    """chaos-ctl.sh house-fix [--write] (O758): the house fixer of O742 as a button, with a stub fix_houses.py and systemctl.
    The dry run: no stop, no write. --write: stop, a dated copy of the map, the fixer, start again (also after a refusal);
    the refusals and a missing tool or map."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        world = os.path.join(server, 'data', 'world')
        tools = os.path.join(repo, 'server', 'tools')
        for d in (stub, tools, world):
            os.makedirs(d)
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL.replace('exit 0\n', '[ -n "${STUB_STARTFAIL:-}" ] && [ "$1" = start ] && exit 1\nexit 0\n'))
        os.chmod(p, 0o755)
        tool = os.path.join(tools, 'fix_houses.py')
        with open(tool, 'w') as f:
            f.write(HOUSE_FIXER)
        with open(os.path.join(server, 'config.lua'), 'w') as f:
            f.write('serverName = "x"\nmapName = "chaos"\n')
        mp = os.path.join(world, 'chaos.otbm')
        with open(mp, 'wb') as f:
            f.write(b'OTBM-original')
        with open(os.path.join(world, 'other.otbm'), 'wb') as f:
            f.write(b'OTBM-other')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_REPO=repo,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_HF', 'STUB_NOUNIT', 'STUB_STARTFAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        def backups():
            return sorted(n for n in os.listdir(world) if '.house-fix-' in n)

        # the dry run: the plan, nothing stopped or written
        r = run('house-fix')
        k = kv(r)
        check(r.returncode == 0 and k.get('house_fix') == 'dry-run' and k.get('map') == mp
              and '5 tile(s) to rewrite' in r.stdout and 'dry run, nothing written' in r.stdout,
              'house-fix: the dry run prints the plan: ' + r.stdout + r.stderr)
        c = calls()
        check('fix_houses %s --dry-run' % server in c and 'stop' not in c and 'start' not in c,
              'house-fix: the dry run runs the fixer with --dry-run and never stops the server: ' + c)
        check(open(mp, 'rb').read() == b'OTBM-original' and backups() == [], 'house-fix: the dry run writes nothing')
        reset()
        r = run('house-fix', extra={'STUB_HF': 'nothing'})
        check(r.returncode == 0 and kv(r).get('house_fix') == 'nothing', 'house-fix: nothing to fix: ' + r.stdout)
        r = run('house-fix', extra={'STUB_HF': 'refuse'})
        check(r.returncode == 1 and kv(r).get('house_fix') == 'refused' and 'refused:' in r.stdout,
              'house-fix: a refusal of the fixer in the dry run, exit 1: ' + r.stdout)
        reset()

        # --write: stop, a dated copy, the fixer, start
        r = run('house-fix', '--write')
        k = kv(r)
        c = calls()
        lines = c.splitlines()
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        fix = next((i for i, x in enumerate(lines) if x.startswith('fix_houses')), -1)
        start = next((i for i, x in enumerate(lines) if x.startswith('systemctl start')), -1)
        check(r.returncode == 0 and k.get('house_fix') == 'written' and k.get('server') == 'started'
              and '5 tile(s) rewritten' in r.stdout, 'house-fix --write: written, the server started: ' + r.stdout + r.stderr)
        check(0 <= stop < fix < start and 'fix_houses %s --write' % server in c and 'systemctl stop chaos-server' in c,
              'house-fix --write: stop, the fixer with --write, then start: ' + c)
        b = backups()
        check(len(b) == 1 and b[0].startswith('chaos.otbm.house-fix-') and k.get('backup') == os.path.join(world, b[0])
              and open(os.path.join(world, b[0]), 'rb').read() == b'OTBM-original',
              'house-fix --write: a dated copy of the map before the fix: %r %r' % (b, k))
        check(open(mp, 'rb').read() == b'OTBM-fixed' and open(os.path.join(world, 'other.otbm'), 'rb').read() == b'OTBM-other',
              'house-fix --write: the world map of config.lua is fixed, another map is not')
        for n in b:
            os.unlink(os.path.join(world, n))
        reset()

        # a refusal of the fixer: the map unchanged, the server started again, exit 1
        r = run('house-fix', '--write', extra={'STUB_HF': 'refuse'})
        k = kv(r)
        check(r.returncode == 1 and k.get('house_fix') == 'refused' and k.get('server') == 'started'
              and 'systemctl start' in calls() and open(mp, 'rb').read() == b'OTBM-fixed',
              'house-fix --write: a refusal starts the server again, exit 1: ' + r.stdout)
        for n in backups():
            os.unlink(os.path.join(world, n))
        reset()
        r = run('house-fix', '--write', extra={'STUB_STARTFAIL': '1'})
        check(r.returncode == 1 and kv(r).get('server') == 'start-failed', 'house-fix --write: a failed start is exit 1: ' + r.stdout)
        for n in backups():
            os.unlink(os.path.join(world, n))
        reset()
        r = run('house-fix', '--write', extra={'STUB_NOUNIT': '1'})
        check(r.returncode == 5 and 'fix_houses' not in calls() and backups() == [],
              'house-fix --write: no unit, nothing run: ' + r.stderr)
        reset()

        # refusals: bad arguments, no tool, no map
        for bad in (('house-fix', 'x'), ('house-fix', '--write', '--yes'), ('house-fix', '--dry-run'), ('house-fix', '$(id)')):
            check(run(*bad).returncode != 0, 'house-fix refuses %r' % (bad,))
        check(calls() == '', 'house-fix: a refused call runs nothing')
        os.unlink(os.path.join(world, 'other.otbm'))
        with open(os.path.join(server, 'config.lua'), 'w') as f:
            f.write('mapName = "missing"\n')
        r = run('house-fix')
        check(r.returncode == 0 and kv(r).get('map') == mp, 'house-fix: no map of that name: the one .otbm of the folder: ' + r.stdout)
        with open(os.path.join(world, 'other.otbm'), 'wb') as f:
            f.write(b'x')
        reset()
        r = run('house-fix')
        check(r.returncode != 0 and 'no world map' in r.stderr and calls() == '', 'house-fix: two maps and no mapName: refused')
        os.unlink(tool)
        r = run('house-fix')
        check(r.returncode != 0 and 'fix_houses.py' in r.stderr, 'house-fix: a missing tool is named: ' + r.stderr)


REALM_FRONTIER = r"""#!/usr/bin/env python3
# stub of server/tools/install_realm_frontier.py: records its arguments, prints like the real one
import os
import sys
stub = os.environ['STUB']
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write('realm_frontier ' + ' '.join(sys.argv[1:]) + '\n')
mode = os.environ.get('STUB_RF', 'swap')
if mode == 'pair':
    print('realmfrontier: skipped, the recorded client pair is 97, needs 98')
    sys.exit(0)
print('realmfrontier: the Realm War is on, client pair 98')
if mode == 'refuse':
    print('refused: map write guard: a far tile changed')
    sys.exit(1)
if mode == 'nothing':
    print('broken_bridge: done sky (owner sky)')
    print('sundered_heart: done hell (owner neutral)')
    sys.exit(0)
print('broken_bridge: swap hell (owner hell, 120 tile(s) to write)')
print('ashen_stair: done sky (owner sky)')
print('sundered_heart: swap sky (owner sky, 300 tile(s) to write)')
if '--write' in sys.argv:
    m = os.path.join(sys.argv[1], 'world', 'chaos.otbm')
    with open(m + '.tmp', 'wb') as f:
        f.write(b'OTBM-swapped')
    os.replace(m + '.tmp', m)
    print('map: 0 tile(s) added, 420 replaced')
else:
    print('map: would add 0 tile(s), replace 420 (dry run: --write writes)')
"""


HOUSE_STORE = r"""#!/usr/bin/env python3
# stub of server/tools/house_store_check.py: records its arguments, prints like the real one
import os
import sys
stub = os.environ['STUB']
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write('house_store_check ' + ' '.join(sys.argv[1:]) + '\n')
mode = os.environ.get('STUB_HS', 'orphans')
if mode == 'refuse':
    print('house_store=refused')
    print('reason=database error: no route')
    sys.exit(3)
if mode == 'clean':
    print('house_store=clean\nrows=7\norphans=0\norphan_items=0\nowners=0')
    sys.exit(0)
state = 'rescued' if '--write' in sys.argv else ('rescue-plan' if '--rescue' in sys.argv else 'orphans')
print('house_store=%s\nrows=10\norphans=2\norphan_items=4\nowners=1' % state)
print('ORPHAN TILE_GONE house=1 "A" owner=Kael(10) tile=150,150,7 items=3 (top=1): no tile at the position.')
if '--rescue' in sys.argv:
    print('rescue_rows=1\nrescue_items=3')
sys.exit(1)
"""


INSTALL_WORLD = r"""#!/usr/bin/env python3
# stub of server/tools/install_world.py: records its arguments, writes like the real one (as root in the run)
import os
import sys
stub = os.environ['STUB']
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write('install_world ' + ' '.join(sys.argv[1:]) + '\n')
server = sys.argv[1]
mode = os.environ.get('STUB_IW', 'ok')
if '--status' in sys.argv:
    print('world=%s map=%s' % (os.environ.get('STUB_IW_WORLD', ''), 'forgotten'))
    sys.exit(0)
if mode == 'refuse':
    print('REFUSED map tile audit: UNKNOWN_ID 1 tile(s)')
    sys.exit(1)
dry = '--dry-run' in sys.argv
if '--revert' in sys.argv:
    print('%s config.lua mapName "w1" -> "forgotten"' % ('would set' if dry else 'set'))
    print('dry run: nothing written' if dry else 'backup=x')
    sys.exit(0)
if mode == 'same':
    print('world w1 is installed already: nothing to do')
    sys.exit(0)
print('%s data/world/w1.otbm' % ('would write' if dry else 'write'))
if dry:
    print('dry run: nothing written')
else:
    with open(os.path.join(server, 'config.lua'), 'w') as f:
        f.write('mapName = "w1"\n')
    print('world w1 installed (map w1, 4 file(s) written); restart the server')
"""

WORLD_SCRIPTS = r"""#!/usr/bin/env python3
# stub of server/tools/patch_world_base_scripts.py and patch_base_spawns.py: records its arguments (STUB_WS=fail: exit 1)
import os
import sys
stub = os.environ['STUB']
name = os.path.basename(sys.argv[0])[:-3]
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write(name + ' ' + ' '.join(sys.argv[1:]) + '\n')
if os.environ.get('STUB_WS') == 'fail' and name == 'patch_world_base_scripts':
    print('globalevents.xml: not found')
    sys.exit(1)
print('%s: %s (%s)' % (name, ' '.join(sys.argv[1:]), 'would change' if '--dry-run' in sys.argv else 'written'))
"""


def test_house_store_check():
    """chaos-ctl.sh house-store-check [--rescue [--write]] (O953): the house item store check with a stub tool and
    systemctl. The report and the plan never stop the server; --rescue --write stops it, runs the tool and starts it again
    when it ran; a refusal is exit 1, orphans are not; bad arguments run nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        tools = os.path.join(repo, 'server', 'tools')
        for d in (stub, tools, server):
            os.makedirs(d)
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL.replace('exit 0\n', '[ -n "${STUB_STARTFAIL:-}" ] && [ "$1" = start ] && exit 1\nexit 0\n').replace('  is-active*)', '  is-active*) [ -n "${STUB_STOPPED:-}" ] && { echo "${STUB_STATE:-inactive}"; exit 3; }\n   '))
        os.chmod(p, 0o755)
        with open(os.path.join(tools, 'house_store_check.py'), 'w') as f:
            f.write(HOUSE_STORE)
        envfile = os.path.join(tmp, 'chaos.env')
        with open(envfile, 'w') as f:
            f.write('CHAOS_DB_NAME=chaos\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=envfile, CHAOS_REPO=repo,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_HS', 'STUB_NOUNIT', 'STUB_STARTFAIL',
                  'STUB_STOPPED'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        r = run('house-store-check')
        k = kv(r)
        c = calls()
        check(r.returncode == 0 and k.get('house_store') == 'orphans' and k.get('orphans') == '2' and 'ORPHAN TILE_GONE' in r.stdout,
              'house-store-check: the report, orphans are exit 0: ' + r.stdout + r.stderr)
        check('house_store_check %s --env-file %s\n' % (server, envfile) in c and 'systemctl stop' not in c
              and 'systemctl start' not in c, 'house-store-check: the tool on the server folder and the env file, the server '
              'untouched: ' + c)
        reset()
        r = run('house-store-check', '--rescue')
        c = calls()
        check(r.returncode == 0 and kv(r).get('house_store') == 'rescue-plan' and kv(r).get('rescue_rows') == '1'
              and '--rescue' in c and '--write' not in c and 'systemctl stop' not in c,
              'house-store-check --rescue: the plan, nothing stopped: ' + r.stdout + c)
        reset()
        r = run('house-store-check', extra={'STUB_HS': 'clean'})
        check(r.returncode == 0 and kv(r).get('house_store') == 'clean', 'house-store-check: clean: ' + r.stdout)
        r = run('house-store-check', extra={'STUB_HS': 'refuse'})
        check(r.returncode == 1 and kv(r).get('house_store') == 'refused', 'house-store-check: a refusal is exit 1: ' + r.stdout)
        reset()

        # --rescue --write: stop, the tool, start
        r = run('house-store-check', '--rescue', '--write')
        k = kv(r)
        lines = calls().splitlines()
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        tool = next((i for i, x in enumerate(lines) if x.startswith('house_store_check')), -1)
        start = next((i for i, x in enumerate(lines) if x.startswith('systemctl start')), -1)
        check(r.returncode == 0 and k.get('house_store') == 'rescued' and k.get('server') == 'started',
              'house-store-check --rescue --write: rescued, the server started: ' + r.stdout + r.stderr)
        check(0 <= stop < tool < start and '--rescue --write' in lines[tool],
              'house-store-check --rescue --write: stop, the tool with --rescue --write, then start: %r' % lines)
        reset()
        r = run('house-store-check', '--rescue', '--write', extra={'STUB_STOPPED': '1'})
        c = calls()
        check(r.returncode == 0 and kv(r).get('server') == 'left-stopped' and 'systemctl stop' not in c
              and 'systemctl start' not in c, 'house-store-check --rescue --write: a stopped server stays stopped: ' + r.stdout + c)
        reset()
        # somebody pressed Stop a moment ago: the engine still saves the players, the tool waits for its end
        r = run('house-store-check', '--rescue', '--write', extra={'STUB_STOPPED': '1', 'STUB_STATE': 'deactivating'})
        lines = calls().splitlines()
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        tool = next((i for i, x in enumerate(lines) if x.startswith('house_store_check')), -1)
        check(r.returncode == 0 and kv(r).get('server') == 'left-stopped' and 0 <= stop < tool and 'systemctl start' not in calls(),
              'house-store-check --rescue --write: a server that is stopping is waited for, then left stopped: %r %s' % (lines, r.stdout))
        reset()
        r = run('house-store-check', '--rescue', '--write', extra={'STUB_STARTFAIL': '1'})
        check(r.returncode == 1 and kv(r).get('server') == 'start-failed', 'house-store-check: a failed start is exit 1: ' + r.stdout)
        reset()
        r = run('house-store-check', '--rescue', '--write', extra={'STUB_NOUNIT': '1'})
        check(r.returncode == 5 and 'house_store_check' not in calls(), 'house-store-check --rescue --write: no unit, nothing run')
        reset()

        for bad in (('house-store-check', 'x'), ('house-store-check', '--write'), ('house-store-check', '--rescue', '--yes'),
                    ('house-store-check', '$(id)')):
            check(run(*bad).returncode != 0, 'house-store-check refuses %r' % (bad,))
        check(calls() == '', 'house-store-check: a refused call runs nothing')


LAUNCH_WIPE = r"""#!/usr/bin/env python3
# stub of server/deploy/launch_wipe.py: records its arguments
import os
import sys
with open(os.path.join(os.environ['STUB'], 'calls'), 'a') as f:
    f.write('launch_wipe ' + ' '.join(sys.argv[1:]) + '\n')
if os.environ.get('STUB_LW') == 'refuse':
    print('refused: the game server is running', file=sys.stderr)
    sys.exit(1)
print('wiped 216 tables' if '--execute' in sys.argv else 'dry run: 216 tables would be wiped')
"""
BACKUP_SH = r"""#!/usr/bin/env bash
echo "backup.sh $*" >> "$STUB/calls"
[ -n "${STUB_NOBACKUP:-}" ] && exit 1
mkdir -p "$CHAOS_BACKUP_DIR/db"
echo dump > "$CHAOS_BACKUP_DIR/db/chaos-db-chaos-20261217-120000.sql.gz"
"""


def test_launch_wipe():
    """chaos-ctl.sh launch-wipe [--write]: the dry run touches nothing; --write takes a backup, stops the server, runs the
    wipe with that dump and starts the server again when it ran; a refusal is exit 1; bad arguments run nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        bdir = os.path.join(tmp, 'backups')
        for d in (stub, os.path.join(repo, 'server', 'deploy'), os.path.join(repo, 'server', 'tools'), server):
            os.makedirs(d)
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL.replace('exit 0\n', '[ -n "${STUB_STARTFAIL:-}" ] && [ "$1" = start ] && exit 1\nexit 0\n').replace('  is-active*)', '  is-active*) [ -n "${STUB_STOPPED:-}" ] && { echo inactive; exit 3; }\n   '))
        os.chmod(p, 0o755)
        with open(os.path.join(repo, 'server', 'deploy', 'launch_wipe.py'), 'w') as f:
            f.write(LAUNCH_WIPE)
        b = os.path.join(repo, 'server', 'tools', 'backup.sh')
        with open(b, 'w') as f:
            f.write(BACKUP_SH)
        os.chmod(b, 0o755)
        envfile = os.path.join(tmp, 'chaos.env')
        with open(envfile, 'w') as f:
            f.write('CHAOS_DB_NAME=chaos\nCHAOS_BACKUP_DIR=%s\n' % bdir)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=envfile, CHAOS_REPO=repo, CHAOS_BACKUP_DIR=bdir,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_LW', 'STUB_NOUNIT', 'STUB_STARTFAIL',
                  'STUB_STOPPED', 'STUB_NOBACKUP'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)
            shutil.rmtree(bdir, ignore_errors=True)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        r = run('launch-wipe')
        c = calls()
        check(r.returncode == 0 and kv(r).get('launch_wipe') == 'dry-run' and 'would be wiped' in r.stdout
              and '--execute' not in c and 'systemctl stop' not in c and 'backup.sh' not in c,
              'launch-wipe: the dry run touches nothing: ' + r.stdout + r.stderr + c)
        reset()
        r = run('launch-wipe', '--write')
        k = kv(r)
        lines = calls().splitlines()
        bk = next((i for i, x in enumerate(lines) if x.startswith('backup.sh')), -1)
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        tool = next((i for i, x in enumerate(lines) if x.startswith('launch_wipe') and '--execute' in x), -1)
        start = next((i for i, x in enumerate(lines) if x.startswith('systemctl start')), -1)
        check(r.returncode == 0 and k.get('launch_wipe') == 'done' and k.get('server') == 'started'
              and k.get('backup', '').endswith('chaos-db-chaos-20261217-120000.sql.gz'),
              'launch-wipe --write: done, backup named, server started: ' + r.stdout + r.stderr)
        check(0 <= bk < stop < tool < start and '--confirm WIPE chaos --backup ' in lines[tool],
              'launch-wipe --write: backup, stop, wipe with the dump, start: %r' % lines)
        reset()
        r = run('launch-wipe', '--write', extra={'STUB_STOPPED': '1'})
        c = calls()
        check(r.returncode == 0 and kv(r).get('server') == 'left-stopped' and 'systemctl start' not in c,
              'launch-wipe --write: a stopped server stays stopped: ' + r.stdout + c)
        reset()
        r = run('launch-wipe', '--write', extra={'STUB_LW': 'refuse'})
        check(r.returncode == 1 and kv(r).get('launch_wipe') == 'failed' and kv(r).get('server') == 'started',
              'launch-wipe --write: a refusal is exit 1, the server comes back: ' + r.stdout)
        reset()
        r = run('launch-wipe', '--write', extra={'STUB_NOBACKUP': '1'})
        c = calls()
        check(r.returncode != 0 and 'systemctl stop' not in c and '--execute' not in c,
              'launch-wipe --write: no backup, nothing changed: ' + r.stdout + r.stderr + c)
        reset()
        for bad in (('launch-wipe', 'x'), ('launch-wipe', '--yes'), ('launch-wipe', '$(id)')):
            check(run(*bad).returncode != 0, 'launch-wipe refuses %r' % (bad,))
        check(calls() == '', 'launch-wipe: a refused call runs nothing')
        # audit regression checks: ENVFILE CHAOS_BACKUP_DIR fallback, kit_db_start/stop, mariadb/bin PATH, LC_ALL=C sort
        ctl_src = open(os.path.join(HERE, 'chaos-ctl.sh'), encoding='utf-8').read()
        check('kit_db_start()' in ctl_src and 'kit_db_stop()' in ctl_src, 'chaos-ctl defines kit_db_start/kit_db_stop')
        check('if kit_db_start; then' in ctl_src and 'kit_db_stop' in ctl_src, 'launch-wipe wraps execute in kit_db_start/stop')
        check('[ -d "$ROOT/mariadb/bin" ] && PATH="$PATH:$ROOT/mariadb/bin"' in ctl_src, 'house-store-check adds mariadb/bin to PATH')
        check('LC_ALL=C sort -u' in ctl_src, 'gm-logs uses LC_ALL=C sort -u for deterministic locale sorting')


WORLD_CURL = r"""#!/usr/bin/env python3
import os, re, shutil, sys
stub = os.environ['STUB']
args = sys.argv[1:]
cfg = sys.stdin.read() if '-K' in args else ''
open(os.path.join(stub, 'calls'), 'a').write('curl ' + ' '.join(args) + '\\n')
out = args[args.index('-o') + 1] if '-o' in args else None
url = re.search(r'url = "([^"]+)"', cfg).group(1)
if '/releases/tags/world-camp' in url:
    open(out, 'w').write('{"tag_name": "world-camp", "assets": [{"id": 77, "name": "camp.tar.gz"}]}')
    sys.stdout.write('200'); sys.exit(0)
if '/releases/tags/' in url:
    open(out, 'w').write('{}'); sys.stdout.write('404'); sys.exit(0)
if url.endswith('/releases/assets/77'):
    sys.stdout.write('302 https://objects.example.org/signed/77?sig=S'); sys.exit(0)
if url.startswith('https://objects.example.org/signed/77'):
    shutil.copy(os.path.join(stub, 'asset.tar.gz'), out); sys.exit(0)
sys.exit(22)
"""


def test_world_fetch():
    """chaos-ctl.sh world-fetch NAME (owner 2026-12-17): the release asset NAME.tar.gz of world-NAME, through chaos_github.sh,
    unpacked into the worlds dir; a path out of the folder, a link or no manifest refused; a folder there replaced only once
    the new one unpacked; a missing release refused with its reason; bad names run nothing."""
    import hashlib
    import io
    import tarfile
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        worlds = os.path.join(tmp, 'worlds')
        os.makedirs(stub)
        p = os.path.join(stub, 'curl')
        with open(p, 'w') as f:
            f.write(WORLD_CURL)
        os.chmod(p, 0o755)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_REPO=os.path.join(tmp, 'repo'),
                   CHAOS_WORLDS_DIR=worlds, CHAOS_RELEASE_REPO='o/r', CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_GITHUB_TOKEN_FILE=os.path.join(tmp, 'github.token'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)

        def tar(files, link=False):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode='w:gz') as t:
                for name, data in files.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    t.addfile(info, io.BytesIO(data))
                if link:
                    info = tarfile.TarInfo('evil')
                    info.type = tarfile.SYMTYPE
                    info.linkname = '/etc/passwd'
                    t.addfile(info)
            with open(os.path.join(stub, 'asset.tar.gz'), 'wb') as f:
                f.write(buf.getvalue())

        def run(*args):
            return subprocess.run(['bash', SCRIPT] + list(args), env=env, capture_output=True, text=True, timeout=60)

        def kv(out):
            return dict(line.split('=', 1) for line in out.splitlines() if '=' in line)

        tar({'camp.json': b'{}', 'camp.otbm': b'OTBM', 'npc/a.xml': b'<npc/>'})
        tar1_sha = hashlib.sha256(open(os.path.join(stub, 'asset.tar.gz'), 'rb').read()).hexdigest()
        r = run('world-fetch', 'camp')
        d = kv(r.stdout)
        check(r.returncode == 0 and d.get('world_fetch') == 'fetched' and d.get('files') == '3',
              'world-fetch: fetched: ' + r.stdout + r.stderr)
        check(d.get('commit') == 'unknown', 'world-fetch: commit unknown on archive without RELEASE_INFO.txt: ' + r.stdout)
        check(d.get('otbm_sha256') == hashlib.sha256(b'OTBM').hexdigest(),
              'world-fetch: otbm_sha256 mismatch: ' + r.stdout)
        check(d.get('tar_sha256') == tar1_sha, 'world-fetch: tar_sha256 mismatch: ' + r.stdout)
        check(open(os.path.join(worlds, 'camp', 'npc', 'a.xml')).read() == '<npc/>', 'world-fetch: files in place')
        check('sig=S' not in r.stdout + r.stderr, 'world-fetch: the signed address is never printed')
        check(not [n for n in os.listdir(worlds) if n.startswith('.fetch')], 'world-fetch: no temp folder left')
        # a second fetch replaces the folder and reports commit + hashes from RELEASE_INFO.txt / OTBM (O1292)
        commit2 = '4aad6c89deadbeef0123456789abcdef01234567'
        tar({'camp.json': b'{"v": 2}', 'camp.otbm': b'OTBM2',
             'RELEASE_INFO.txt': ('world=camp\ncommit=%s\n' % commit2).encode('utf-8')})
        tar2_sha = hashlib.sha256(open(os.path.join(stub, 'asset.tar.gz'), 'rb').read()).hexdigest()
        r = run('world-fetch', 'camp')
        d = kv(r.stdout)
        check(r.returncode == 0 and not os.path.exists(os.path.join(worlds, 'camp', 'npc')) and
              open(os.path.join(worlds, 'camp', 'camp.otbm')).read() == 'OTBM2', 'world-fetch: a new fetch replaces the folder')
        check(d.get('commit') == commit2, 'world-fetch: commit from RELEASE_INFO.txt: ' + r.stdout)
        check(d.get('otbm_sha256') == hashlib.sha256(b'OTBM2').hexdigest(),
              'world-fetch: otbm_sha256 on second fetch: ' + r.stdout)
        check(d.get('tar_sha256') == tar2_sha, 'world-fetch: tar_sha256 on second fetch: ' + r.stdout)
        # refusals keep the folder there
        for files, link, why in (({'../x.json': b'{}'}, False, 'not a plain file'), ({'camp.json': b'{}'}, True, 'not a plain file'),
                                 ({'camp.otbm': b'OTBM'}, False, 'no world manifest')):
            tar(files, link)
            r = run('world-fetch', 'camp')
            d = kv(r.stdout)
            check(r.returncode == 1 and d.get('world_fetch') == 'refused' and why in d.get('why', ''),
                  'world-fetch: refused (%s): %s' % (why, r.stdout + r.stderr))
            check(open(os.path.join(worlds, 'camp', 'camp.otbm')).read() == 'OTBM2', 'world-fetch: a refusal keeps the folder')
        check(not os.path.exists(os.path.join(tmp, 'x.json')), 'world-fetch: nothing written out of the folder')
        r = run('world-fetch', 'other')
        d = kv(r.stdout)
        check(r.returncode == 1 and d.get('world_fetch') == 'refused' and d.get('why'), 'world-fetch: no release: ' + r.stdout)
        for bad in (('world-fetch',), ('world-fetch', '../x'), ('world-fetch', 'a', 'b'), ('world-fetch', '$(id)')):
            r = run(*bad)
            check(r.returncode != 0 and 'world_fetch=fetched' not in r.stdout, 'world-fetch: refused %s' % (bad,))

def test_world():
    """chaos-ctl.sh world-status / world-install NAME [--write] / world-revert [--write] (O963): a generated world through
    a stub install_world.py and systemctl. The dry runs never stop the server; world-install --write stops it and leaves
    it stopped (a refusal starts it again); world-revert --write starts it again when it ran; a NAME is a folder of the
    worlds dir or an absolute path; bad arguments run nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        worlds = os.path.join(tmp, 'worlds')
        tools = os.path.join(repo, 'server', 'tools')
        for d in (stub, tools, os.path.join(server, 'data', 'world'), os.path.join(worlds, 'w1'),
                  os.path.join(worlds, 'empty')):
            os.makedirs(d)
        with open(os.path.join(worlds, 'w1', 'w1.json'), 'w') as f:
            f.write('{}')
        with open(os.path.join(server, 'config.lua'), 'w') as f:
            f.write('mapName = "forgotten"\n')
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL.replace('exit 0\n', '[ -n "${STUB_STARTFAIL:-}" ] && [ "$1" = start ] && exit 1\nexit 0\n').replace('  is-active*)', '  is-active*) [ -n "${STUB_STOPPED:-}" ] && { echo inactive; exit 3; }\n   '))
        os.chmod(p, 0o755)
        with open(os.path.join(tools, 'install_world.py'), 'w') as f:
            f.write(INSTALL_WORLD)
        for n in ('patch_world_base_scripts.py', 'patch_base_spawns.py'):
            with open(os.path.join(tools, n), 'w') as f:
                f.write(WORLD_SCRIPTS)
        data = os.path.join(server, 'data')
        gev_off = 'patch_world_base_scripts %s --off' % data
        reg = 'patch_base_spawns %s --config %s --registry-only' % (data, os.path.join(server, 'config.lua'))
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_REPO=repo, CHAOS_WORLDS_DIR=worlds,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_IW', 'STUB_IW_WORLD', 'STUB_NOUNIT',
                  'STUB_STARTFAIL', 'STUB_STOPPED', 'STUB_WS'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def at(lines, prefix):
            return next((i for i, x in enumerate(lines) if x.startswith(prefix)), -1)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line)

        # O1059: patch_world_base_scripts.py also writes data/raids/raids.xml: its owner is put back with the other folders
        with open(SCRIPT) as f:
            wblock = f.read().split('world-status|world-install|world-revert)', 1)[1].split('\n    ;;\n', 1)[0]
        check(re.search(r'find "\$SERVER/data/world"[^\n]*"\$SERVER/data/globalevents" "\$SERVER/data/raids"', wblock),
              'world-install: the chown after the tools covers data/raids')

        # status: the tool's world / map and the folders of the worlds dir that hold a manifest
        r = run('world-status', extra={'STUB_IW_WORLD': 'w1'})
        k = kv(r)
        check(r.returncode == 0 and k.get('world') == 'w1' and k.get('map') == 'forgotten' and k.get('worlds_dir') == worlds
              and 'available=w1' in r.stdout and 'available=empty' not in r.stdout,
              'world-status: world, map, the worlds dir and its worlds: ' + r.stdout + r.stderr)
        check('install_world %s --status\n' % server in calls() and 'systemctl' not in calls(),
              'world-status: read only: ' + calls())
        reset()

        # the dry run by name and by absolute path
        r = run('world-install', 'w1')
        c = calls()
        check(r.returncode == 0 and kv(r).get('world_install') == 'dry-run' and kv(r).get('world') == 'w1'
              and 'would write data/world/w1.otbm' in r.stdout,
              'world-install: the dry run: ' + r.stdout + r.stderr)
        check('install_world %s --world %s --dry-run\n' % (server, os.path.join(worlds, 'w1')) in c and 'systemctl' not in c,
              'world-install: the tool on the worlds dir folder with --dry-run, the server untouched: ' + c)
        # O988: the base global events that name base map positions would go off too (dry runs of both tools)
        check(kv(r).get('world_scripts') == 'dry-run' and gev_off + ' --dry-run\n' in c and reg + ' --dry-run\n' in c,
              'world-install: the dry run of the worldscripts step: ' + r.stdout + c)
        reset()
        r = run('world-install', os.path.join(worlds, 'w1'))
        check(r.returncode == 0 and kv(r).get('world_install') == 'dry-run', 'world-install: an absolute path: ' + r.stdout)
        r = run('world-install', 'w1', extra={'STUB_IW': 'same'})
        check(r.returncode == 0 and kv(r).get('world_install') == 'nothing' and kv(r).get('world_scripts') == 'dry-run',
              'world-install: nothing to do, the events still checked: ' + r.stdout)
        reset()
        r = run('world-install', 'w1', extra={'STUB_IW': 'refuse'})
        check(r.returncode == 1 and kv(r).get('world_install') == 'refused' and 'REFUSED' in r.stdout
              and 'world_scripts' not in kv(r) and 'patch_' not in calls(),
              'world-install: a refusal is exit 1, the events untouched: ' + r.stdout + calls())
        reset()
        r = run('world-install', 'w1', extra={'STUB_WS': 'fail'})
        check(r.returncode == 1 and kv(r).get('world_scripts') == 'failed' and 'patch_base_spawns' not in calls(),
              'world-install: a failed dry run of the events is exit 1: ' + r.stdout + calls())
        reset()

        # --write: stop, the tool, the server left stopped
        r = run('world-install', 'w1', '--write')
        lines = calls().splitlines()
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        tool = next((i for i, x in enumerate(lines) if x.startswith('install_world')), -1)
        check(r.returncode == 0 and kv(r).get('world_install') == 'installed' and kv(r).get('server') == 'stopped'
              and 0 <= stop < tool and '--dry-run' not in lines[tool]
              and not any(x.startswith('systemctl start') for x in lines),
              'world-install --write: stopped, installed, left stopped: %r %s' % (lines, r.stdout + r.stderr))
        check(open(os.path.join(server, 'config.lua')).read() == 'mapName = "w1"\n', 'world-install --write: config.lua')
        # O988: after the map, the base global events go off and monsters.xml loses its dead lines, the server still stopped
        check(kv(r).get('world_scripts') == 'off' and tool < lines.index(gev_off) < lines.index(reg),
              'world-install --write: the worldscripts step after the tool: %r %s' % (lines, r.stdout))
        reset()
        r = run('world-install', 'w1', '--write', extra={'STUB_IW': 'same'})
        check(r.returncode == 0 and kv(r).get('world_install') == 'nothing' and kv(r).get('world_scripts') == 'off'
              and gev_off + '\n' in calls(), 'world-install --write: a world installed already gets its events off: '
              + r.stdout + calls())
        reset()
        r = run('world-install', 'w1', '--write', extra={'STUB_WS': 'fail'})
        c = calls()
        check(r.returncode == 1 and kv(r).get('world_install') == 'installed' and kv(r).get('world_scripts') == 'failed'
              and kv(r).get('server') == 'stopped' and 'patch_base_spawns' not in c and 'systemctl start' not in c,
              'world-install --write: a failed events step is exit 1, the server left stopped: ' + r.stdout + c)
        reset()
        r = run('world-install', 'w1', '--write', extra={'STUB_IW': 'refuse'})
        c = calls()
        check(r.returncode == 1 and kv(r).get('world_install') == 'refused' and kv(r).get('server') == 'started'
              and 'systemctl start' in c and 'patch_' not in c,
              'world-install --write: a refusal starts the server again, the events untouched: ' + r.stdout + c)
        reset()
        r = run('world-install', 'w1', '--write', extra={'STUB_STOPPED': '1'})
        c = calls()
        check(r.returncode == 0 and kv(r).get('server') == 'left-stopped' and 'systemctl stop' not in c,
              'world-install --write: a stopped server is not stopped again: ' + r.stdout + c)
        reset()
        r = run('world-install', 'w1', '--write', extra={'STUB_NOUNIT': '1'})
        check(r.returncode == 5 and 'install_world' not in calls(), 'world-install --write: no unit, nothing run')
        reset()

        # revert
        r = run('world-revert')
        c = calls()
        check(r.returncode == 0 and kv(r).get('world_revert') == 'dry-run' and '--revert --dry-run' in c
              and 'systemctl' not in c, 'world-revert: the dry run: ' + r.stdout + c)
        check(kv(r).get('world_scripts') == 'dry-run' and 'patch_world_base_scripts %s --on --dry-run\n' % data in c
              and 'patch_base_spawns' not in c, 'world-revert: the dry run of the events back on: ' + r.stdout + c)
        reset()
        r = run('world-revert', '--write')
        lines = calls().splitlines()
        stop = at(lines, 'systemctl stop')
        tool = at(lines, 'install_world')
        gev = at(lines, 'patch_world_base_scripts %s --on' % data)
        start = at(lines, 'systemctl start')
        check(r.returncode == 0 and kv(r).get('world_revert') == 'reverted' and kv(r).get('server') == 'started'
              and 0 <= stop < tool < start, 'world-revert --write: stop, revert, start: %r %s' % (lines, r.stdout))
        # O988: install_world.py --revert leaves globalevents.xml alone: the base events come back before the start
        check(kv(r).get('world_scripts') == 'on' and tool < gev < start and '--dry-run' not in lines[gev]
              and not any(x.startswith('patch_base_spawns') for x in lines),
              'world-revert --write: the base events back on: %r %s' % (lines, r.stdout))
        reset()
        r = run('world-revert', '--write', extra={'STUB_STARTFAIL': '1'})
        check(r.returncode == 1 and kv(r).get('server') == 'start-failed', 'world-revert: a failed start is exit 1: ' + r.stdout)
        reset()

        for bad in (('world-install',), ('world-install', '--write'), ('world-install', 'nope'),
                    ('world-install', '../w1'), ('world-install', '/tmp/../etc'), ('world-install', '$(id)'),
                    ('world-install', 'w1', 'w2'), ('world-install', 'w1', '--yes'), ('world-revert', 'w1'),
                    ('world-revert', '--yes'), ('world-status', 'x')):
            check(run(*bad).returncode != 0, 'world commands refuse %r' % (bad,))
        check(calls() == '', 'world commands: a refused call runs nothing: ' + calls())


def test_realmwar_swap():
    """chaos-ctl.sh realmwar-swap [--write] (O864): the weekly Frontier swap, with a stub install_realm_frontier.py and
    systemctl. Off unless the installed realmwar_config.lua says enabled = true; the dry run never stops the server;
    --write stops it only when a zone has to change, keeps a dated copy and starts it again (also after a refusal)."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        world = os.path.join(server, 'data', 'world')
        chaos = os.path.join(server, 'data', 'scripts', 'chaos')
        tools = os.path.join(repo, 'server', 'tools')
        for d in (stub, tools, world, chaos):
            os.makedirs(d)
        p = os.path.join(stub, 'systemctl')
        with open(p, 'w') as f:
            f.write(SYSTEMCTL.replace('exit 0\n', '[ -n "${STUB_STARTFAIL:-}" ] && [ "$1" = start ] && exit 1\nexit 0\n'))
        os.chmod(p, 0o755)
        tool = os.path.join(tools, 'install_realm_frontier.py')
        with open(tool, 'w') as f:
            f.write(REALM_FRONTIER)
        with open(os.path.join(server, 'config.lua'), 'w') as f:
            f.write('mapName = "chaos"\n')
        cfg = os.path.join(chaos, 'realmwar_config.lua')
        mp = os.path.join(world, 'chaos.otbm')
        with open(mp, 'wb') as f:
            f.write(b'OTBM-original')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_REPO=repo,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_RF', 'STUB_NOUNIT', 'STUB_STARTFAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        def backups():
            return sorted(n for n in os.listdir(world) if '.realmwar-swap-' in n)

        def clean():
            for n in backups():
                os.unlink(os.path.join(world, n))
            reset()

        # off: no config file, then enabled = false; nothing runs
        for text in (None, 'local C = {\n  enabled = false, -- OWNER\n}\n'):
            if text is not None:
                with open(cfg, 'w') as f:
                    f.write(text)
            r = run('realmwar-swap', '--write')
            check(r.returncode == 1 and kv(r).get('realmwar_swap') == 'off' and 'Realm War is off' in r.stderr
                  and calls() == '', 'realmwar-swap: off refuses and runs nothing: ' + r.stdout + r.stderr)
        with open(cfg, 'w') as f:
            f.write('local C = {\n  enabled = true,\n}\n')

        # the dry run: the zones to swap, nothing stopped or written
        r = run('realmwar-swap')
        k = kv(r)
        c = calls()
        check(r.returncode == 0 and k.get('realmwar_swap') == 'dry-run' and k.get('zones') == '2' and k.get('map') == mp
              and 'broken_bridge: swap hell' in r.stdout, 'realmwar-swap: the dry run: ' + r.stdout + r.stderr)
        check('realm_frontier %s --swap\n' % os.path.join(server, 'data') in c and 'stop' not in c and 'start' not in c
              and open(mp, 'rb').read() == b'OTBM-original' and backups() == [],
              'realmwar-swap: the dry run passes --swap only and never stops the server: ' + c)
        reset()
        r = run('realmwar-swap', '--write', extra={'STUB_RF': 'nothing'})
        check(r.returncode == 0 and kv(r).get('realmwar_swap') == 'nothing' and kv(r).get('zones') == '0'
              and 'systemctl' not in calls() and backups() == [],
              'realmwar-swap --write: nothing to swap keeps the server running: ' + r.stdout + calls())
        reset()
        r = run('realmwar-swap', '--write', extra={'STUB_RF': 'pair'})
        check(r.returncode == 0 and kv(r).get('realmwar_swap') == 'skipped' and 'systemctl' not in calls(),
              'realmwar-swap: the pair gate of the tool is a skip: ' + r.stdout)
        reset()
        r = run('realmwar-swap', extra={'STUB_RF': 'refuse'})
        check(r.returncode == 1 and kv(r).get('realmwar_swap') == 'refused' and 'refused:' in r.stdout,
              'realmwar-swap: a refusal in the dry run, exit 1: ' + r.stdout)
        reset()

        # --write: the dry run, stop, a dated copy, the tool with --swap --write, start
        r = run('realmwar-swap', '--write')
        k = kv(r)
        lines = calls().splitlines()
        stop = next((i for i, x in enumerate(lines) if x.startswith('systemctl stop')), -1)
        tw = next((i for i, x in enumerate(lines) if x.startswith('realm_frontier') and '--write' in x), -1)
        start = next((i for i, x in enumerate(lines) if x.startswith('systemctl start')), -1)
        check(r.returncode == 0 and k.get('realmwar_swap') == 'written' and k.get('server') == 'started'
              and k.get('zones') == '2' and 'map: 0 tile(s) added, 420 replaced' in r.stdout,
              'realmwar-swap --write: written, the server started: ' + r.stdout + r.stderr)
        check(lines and lines[0].startswith('realm_frontier') and '--write' not in lines[0] and 0 < stop < tw < start
              and lines[tw].endswith('--swap --write'), 'realmwar-swap --write: dry run, stop, write, start: %r' % lines)
        b = backups()
        check(len(b) == 1 and k.get('backup') == os.path.join(world, b[0])
              and open(os.path.join(world, b[0]), 'rb').read() == b'OTBM-original' and open(mp, 'rb').read() == b'OTBM-swapped',
              'realmwar-swap --write: a dated copy of the map before the swap: %r %r' % (b, k))
        clean()

        # failures of the write: refusal starts the server again; a failed start is exit 1; no unit runs nothing
        with open(mp, 'wb') as f:
            f.write(b'OTBM-original')
        with open(tool, 'w') as f:
            f.write(REALM_FRONTIER.replace("mode = os.environ.get('STUB_RF', 'swap')",
                                           "mode = 'refuse' if '--write' in sys.argv else 'swap'"))
        r = run('realmwar-swap', '--write')
        k = kv(r)
        check(r.returncode == 1 and k.get('realmwar_swap') == 'refused' and k.get('server') == 'started'
              and open(mp, 'rb').read() == b'OTBM-original', 'realmwar-swap --write: a refusal starts the server again: ' + r.stdout)
        clean()
        with open(tool, 'w') as f:
            f.write(REALM_FRONTIER)
        r = run('realmwar-swap', '--write', extra={'STUB_STARTFAIL': '1'})
        check(r.returncode == 1 and kv(r).get('server') == 'start-failed', 'realmwar-swap --write: a failed start is exit 1: ' + r.stdout)
        clean()
        r = run('realmwar-swap', '--write', extra={'STUB_NOUNIT': '1'})
        check(r.returncode == 5 and '--write' not in calls() and backups() == [],
              'realmwar-swap --write: no unit, nothing written: ' + r.stderr)
        reset()

        # refusals: bad arguments, no tool
        for bad in (('realmwar-swap', 'x'), ('realmwar-swap', '--write', '--yes'), ('realmwar-swap', '$(id)')):
            check(run(*bad).returncode != 0, 'realmwar-swap refuses %r' % (bad,))
        check(calls() == '', 'realmwar-swap: a refused call runs nothing')
        os.unlink(tool)
        r = run('realmwar-swap')
        check(r.returncode != 0 and 'install_realm_frontier.py' in r.stderr, 'realmwar-swap: a missing tool is named: ' + r.stderr)


SPAWN_GEN = r"""#!/usr/bin/env python3
# stub of server/tools/gen_bounty_pool.py / gen_bestiary_spawns.py / gen_poi.py: records its arguments, writes like the real one
import os
import sys
stub = os.environ['STUB']
name = os.path.basename(sys.argv[0])
with open(os.path.join(stub, 'calls'), 'a') as f:
    f.write(name + ' ' + ' '.join(sys.argv[1:]) + '\n')
if os.environ.get('STUB_SD_FAIL') == name:
    print(name + ': mapName not found, pass --spawn')
    sys.exit(1)
if name == 'gen_poi.py':
    chaos = os.path.join(sys.argv[1], 'data', 'scripts', 'chaos')
    pool = open(os.path.join(chaos, 'bounty_pool.lua')).read()
    with open(os.path.join(sys.argv[1], 'data', 'chaos_poi.lua'), 'w') as f:
        f.write('return {marks = "' + pool.strip() + '"}\n')
    print('chaos_poi.lua: 12 marks')
    sys.exit(0)
key = 'STUB_POOL' if name == 'gen_bounty_pool.py' else 'STUB_BEST'
with open(sys.argv[2], 'w') as f:
    f.write(os.environ.get(key, 'new ' + name) + '\n')
print(sys.argv[2] + ': written')
"""


def test_auto_update():
    """auto-update (O767): on / off / time, the prep (builds once a day, only for changed inputs, CI green), the save run
    (nothing new, red CI, the kit update at the save, the previous release when today's build is not done, the rollback,
    the client pair only from the published client, --reinstall for a raised pair, the APK of the live build)"""
    import getpass
    repo_root = os.path.dirname(os.path.dirname(HERE))
    token = 'github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRsTuVwXyZ0123456789aBcDeFgHiJkLmNoPqRsTuVwXyZ01234'
    # curl: a fake api.github.com (the CI runs, the releases, the windows package runs and dispatches, the other two
    # dispatches)
    curl = '''#!/usr/bin/env python3
import json, os, re, sys
stub = os.environ['STUB']
args = sys.argv[1:]
cfg = sys.stdin.read() if '-K' in args else ''
out = args[args.index('-o') + 1] if '-o' in args else None
data = args[args.index('-d') + 1] if '-d' in args else None
url = re.search(r'url = "([^"]+)"', cfg).group(1)
open(os.path.join(stub, 'calls'), 'a').write('curl ' + url + '\\n')
def read(name, default=''):
    p = os.path.join(stub, name)
    return open(p).read() if os.path.exists(p) else default
def answer(code, body=''):
    if out:
        open(out, 'w').write(body)
    sys.stdout.write(str(code))
    sys.exit(0)
m = re.search(r'/actions/workflows/([a-z-]+\\.yml)/dispatches$', url)
if m and data is not None:
    open(os.path.join(stub, 'dispatch.json'), 'a').write(json.dumps({'wf': m.group(1), 'body': json.loads(data)}) + '\\n')
    if m.group(1) == 'windows-package.yml':
        runs = json.loads(read('runs.json', '{"workflow_runs": []}'))['workflow_runs']
        n = max([r['id'] for r in runs] + [100]) + 1
        runs.append({'id': n, 'run_number': n, 'status': 'queued', 'conclusion': None, 'created_at': '2026-11-25T03:00:00Z',
                     'updated_at': '2026-11-25T03:00:00Z', 'head_sha': 'a1b2c3d', 'html_url': 'https://github.com/o/r/actions/runs/%d' % n})
        open(os.path.join(stub, 'runs.json'), 'w').write(json.dumps({'workflow_runs': runs}))
    answer(204)
if '/actions/workflows/ci.yml/runs?' in url:
    answer(200, read('ci.json', '{"workflow_runs": []}'))
if '/actions/workflows/windows-package.yml/runs?' in url:
    answer(200, read('runs.json', '{"workflow_runs": []}'))
if '/actions/workflows/admin-app.yml/runs?' in url:
    if os.path.exists(os.path.join(stub, 'admin_runs.code')):
        code = read('admin_runs.code').strip()
        if code == '000':
            sys.exit(28)
        answer(int(code), '{}')
    if os.path.exists(os.path.join(stub, 'admin_runs.json')):
        answer(200, read('admin_runs.json', '{"workflow_runs": []}'))
if re.search(r'/actions/runs/\\d+/jobs', url):
    answer(200, '{"jobs": []}')
if '/releases?' in url:
    answer(200, read('releases.json', '[]'))
answer(404)
'''
    systemctl = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
args=()
for a in "$@"; do case "$a" in --quiet|--value|--now) ;; *) args+=("$a") ;; esac; done
set -- "${args[@]}"
case "$1" in
  is-active) if [ -e "$STUB/active" ]; then echo active; else echo inactive; exit 3; fi ;;
  is-enabled) if [ -e "$STUB/enabled" ]; then echo enabled; else echo disabled; exit 1; fi ;;
  enable) touch "$STUB/enabled" ;;
  disable) rm -f "$STUB/enabled" ;;
  start) touch "$STUB/active" ;;
  show) case "$*" in *NextElapse*) echo "Wed 2026-11-26 05:15:00 -03" ;; *LoadState*) echo loaded ;; *) echo "" ;; esac ;;
esac
exit 0
'''
    # the kit update: check prints $STUB/kitcheck; apply records its arguments, plays the published client update and
    # ends with $STUB/kitresult (ok, warn, rolled-back, failed)
    kitupd = '''#!/usr/bin/env bash
echo "kit $* SAVE_WAIT=${CHAOS_SAVE_WAIT:-}" >> "$STUB/calls"
case "$1" in
  check) cat "$STUB/kitcheck"; exit 0 ;;
  apply)
    res=$(cat "$STUB/kitresult" 2>/dev/null || echo ok)
    st="$CHAOS_KIT_STATE/state"
    mkdir -p "$CHAOS_KIT_STATE"
    grep -v -E '^(status|result)=' "$st" > "$st.2" 2>/dev/null || true
    printf 'status=%s\\nresult=the result %s\\n' "$res" "$res" >> "$st.2"
    mv "$st.2" "$st"
    [ -f "$STUB/publish.json" ] && cp "$STUB/publish.json" "$CHAOS_SITE_DIR/updates/live/manifest.json"
    [ -e "$STUB/down-after" ] && rm -f "$STUB/active"
    case $res in ok) exit 0 ;; warn) exit 3 ;; rolled-back) exit 2 ;; *) exit 1 ;; esac ;;
esac
'''
    publish = '#!/usr/bin/env bash\necho "publish $*" >> "$STUB/calls"\n'
    git_env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.org', GIT_COMMITTER_NAME='t',
                   GIT_COMMITTER_EMAIL='t@example.org', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
    pair_src = open(os.path.join(repo_root, 'server', 'tools', 'client_pair.py'), encoding='utf-8').read()

    def git(cwd, *a):
        r = subprocess.run(['git', '-C', cwd] + list(a), env=git_env, capture_output=True, text=True)
        assert r.returncode == 0, (a, r.stderr)
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        os.makedirs(stub)
        for name, body in (('curl', curl), ('systemctl', systemctl)):
            with open(os.path.join(stub, name), 'w') as f:
                f.write(body)
            os.chmod(os.path.join(stub, name), 0o755)
        origin = os.path.join(tmp, 'origin.git')
        work = os.path.join(tmp, 'work')
        repo = os.path.join(tmp, 'repo')
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', origin], env=git_env, check=True)
        subprocess.run(['git', 'init', '-q', '-b', 'main', work], env=git_env, check=True)
        git(work, 'remote', 'add', 'origin', origin)

        def commit(files, msg, pair=None):
            for path, text in files.items():
                p = os.path.join(work, path)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'w') as f:
                    f.write(text)
            if pair is not None:
                p = os.path.join(work, 'server', 'tools', 'client_pair.py')
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'w') as f:
                    f.write(re.sub(r'(?m)^PAIR_ASSETS = \d+', 'PAIR_ASSETS = %d' % pair, pair_src))
            git(work, 'add', '-A')
            git(work, 'commit', '-q', '-m', msg)
            git(work, 'push', '-q', 'origin', 'main')
            return git(work, 'rev-parse', 'HEAD')

        base = commit({'client/base-patches/0001-a.patch': 'a\n', 'server/src-patches/0001-a.patch': 'a\n',
                       'client/android/build.gradle': 'a\n', 'android/app.txt': 'a\n', 'server/data/x.lua': 'a\n'},
                      'one', pair=80)
        subprocess.run(['git', 'clone', '-q', origin, repo], env=git_env, check=True)
        deploy = os.path.join(repo, 'server', 'deploy')
        os.makedirs(deploy)
        for n in ('chaos-autoupdate.service', 'chaos-autoupdate.timer', 'chaos-autoupdate-prep.service',
                  'chaos-autoupdate-prep.timer'):
            shutil.copy(os.path.join(HERE, n), deploy)
        for n, body in (('chaos_kit_update.sh', kitupd), ('publish_client_update.sh', publish)):
            with open(os.path.join(deploy, n), 'w') as f:
                f.write(body)
            os.chmod(os.path.join(deploy, n), 0o755)
        kit = os.path.join(tmp, 'kit')
        server = os.path.join(kit, 'server')
        os.makedirs(os.path.join(kit, 'run'))
        os.makedirs(os.path.join(server, 'data', 'globalevents'))
        cfg = os.path.join(server, 'config.lua')
        with open(cfg, 'w') as f:
            f.write('ip = "play.example.org"\nclientGuardBuilds = "30"\nchaosClientPair = 80\n')
        with open(os.path.join(kit, 'start-server.sh'), 'w') as f:
            f.write('#!/bin/sh\n')
        os.chmod(os.path.join(kit, 'start-server.sh'), 0o755)
        kstate = os.path.join(tmp, 'kit-state')
        os.makedirs(kstate)
        with open(os.path.join(kstate, 'state'), 'w') as f:
            f.write('installed_release=130\ndeployed_commit=%s\n' % base)
        site = os.path.join(tmp, 'site')
        os.makedirs(os.path.join(site, 'updates', 'live'))
        siteenv = os.path.join(tmp, 'site.env')
        with open(siteenv, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.example.org/\n')
        sysd = os.path.join(tmp, 'systemd')
        os.makedirs(sysd)
        botdata = os.path.join(tmp, 'bot')
        os.makedirs(botdata)
        tfile = os.path.join(tmp, 'github.token')
        with open(tfile, 'w') as f:
            f.write(token + '\n')
        os.chmod(tfile, 0o600)
        austate = os.path.join(tmp, 'au')
        open(os.path.join(stub, 'active'), 'w').close()

        def manifest(version, min_package, apk=0, path=None):
            payload = {'version': version, 'min_package': min_package}
            if apk:
                payload['android_apk'] = {'version_code': apk}
            with open(path or os.path.join(site, 'updates', 'live', 'manifest.json'), 'w') as f:
                json.dump({'payload': json.dumps(payload)}, f)

        def put(name, text):
            with open(os.path.join(stub, name), 'w') as f:
                f.write(text)

        def drop(*names):
            for n in names:
                if os.path.exists(os.path.join(stub, n)):
                    os.remove(os.path.join(stub, n))

        def releases(*rows):
            data = []
            for kind, n, sha in rows:
                tag, asset = {'winpkg': ('winpkg-%d', 'CindersOfChaos-Server-Linux.tar.gz'),
                              'half': ('winpkg-%d', 'CindersOfChaos-Server-Linux.tar.gz'),  # a run that still builds (O1168)
                              'android': ('android-%d', 'CindersOfChaos-Android.apk'),
                              'admin': ('adminapp-%d', 'CindersAdmin.apk')}[kind]
                data.append({'tag_name': tag % n, 'draft': False, 'target_commitish': sha,
                             'assets': [{'name': asset}] + [{'name': 'CindersOfChaos-Client-' + c} for c in ('Windows.zip', 'Linux.tar.gz') if kind == 'winpkg']})
            put('releases.json', json.dumps(data))

        def ci(state):
            runs = [] if state is None else [{'id': 5, 'event': 'push', 'status': 'completed' if state != 'pending' else 'in_progress',
                                              'conclusion': state if state != 'pending' else None}]
            put('ci.json', json.dumps({'workflow_runs': runs}))

        def kitcheck(**kv):
            d = {'update_available': 'no', 'needs_client': 'no', 'needs_downloads': 'no', 'installed_release': '130',
                 'latest_release': '130'}
            d.update(kv)
            put('kitcheck', ''.join('%s=%s\n' % x for x in d.items()))

        def dispatches():
            p = os.path.join(stub, 'dispatch.json')
            return [json.loads(x) for x in open(p).read().splitlines()] if os.path.exists(p) else []

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        def reset():
            drop('calls')

        def dms():
            box = os.path.join(botdata, 'outbox')
            return sorted(os.listdir(box)) if os.path.isdir(box) else []

        def state(**kv):
            p = os.path.join(austate, 'state')
            lines = [l for l in open(p).read().splitlines() if l.split('=', 1)[0] not in kv] if os.path.exists(p) else []
            lines += ['%s=%s' % x for x in kv.items()]
            with open(p, 'w') as f:
                f.write('\n'.join(lines) + '\n')

        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_KIT_DIR=kit, CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(kit, 'chaos.env'),
                   CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_KIT_STATE=kstate,
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_SITE_DIR=site, CHAOS_SITE_ENV=siteenv, CHAOS_GITHUB_TOKEN_FILE=tfile, CHAOS_EB_WAIT='0',
                   CHAOS_SYSTEMD_DIR=sysd, CHAOS_AUTOUPDATE_STATE=austate, CHAOS_BOT_DATA=botdata,
                   CHAOS_BOT_USER=getpass.getuser(), CHAOS_UPDATE_LOG=os.path.join(tmp, 'update.log'),
                   CHAOS_PUBLISH_LOG=os.path.join(tmp, 'publish.log'), CHAOS_RELEASE_REPO='o/r',
                   GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR', 'CHAOS_UPDATE_BRANCH',
                  'CHAOS_ENGINE_TOKEN_FILE'):
            env.pop(k, None)

        def run(*args, extra=None):
            e = dict(env, **extra) if extra else env
            return subprocess.run(['bash', SCRIPT, 'auto-update'] + list(args), env=e, capture_output=True, text=True,
                                  timeout=120)

        def kv(r):
            d = {}
            for line in r.stdout.splitlines():
                if '=' in line:
                    k, v = line.split('=', 1)
                    d.setdefault(k, v)
            return d

        def st():
            return kv(run('status'))

        # ---- status, time, on, off
        s = st()
        check(s.get('installed') == 'no' and s.get('enabled') == 'no' and s.get('save_time') == '06:00'
              and s.get('prep_at') == '03:00' and s.get('save_run_at') == '05:15' and s.get('game_save_time') == 'unknown',
              'auto-update status: off, default 06:00: %s' % s)
        with open(os.path.join(server, 'data', 'globalevents', 'globalevents.xml'), 'w') as f:
            f.write('<globalevents>\n\t<!-- <globalevent name="x" time="01:00:00" script="serversave.lua" /> -->\n'
                    '\t<globalevent name="Server Save" time="08:00:00" script="serversave.lua" />\n</globalevents>\n')
        s = st()
        check(s.get('save_time') == '08:00' and s.get('save_time_source') == 'game' and s.get('prep_at') == '05:00'
              and s.get('save_run_at') == '07:15', 'auto-update status: the game save time 08:00: %s' % s)
        for bad in ('25:00', '8:00', '08:00;id', ''):
            check(run('time', bad).returncode != 0, 'auto-update time refuses %r' % bad)
        r = run('time', '01:30')
        s = st()
        check(r.returncode == 0 and 'note:' in r.stdout and s.get('save_time') == '01:30' and s.get('save_time_source') == 'set'
              and s.get('prep_at') == '22:30' and s.get('save_run_at') == '00:45', 'auto-update time 01:30, over midnight: %s' % s)
        check(run('time', 'game').returncode == 0 and st().get('save_time') == '08:00', 'auto-update time game')
        r = run('on')
        timer = open(os.path.join(sysd, 'chaos-autoupdate.timer')).read() if os.path.exists(os.path.join(sysd, 'chaos-autoupdate.timer')) else ''
        ptimer = open(os.path.join(sysd, 'chaos-autoupdate-prep.timer')).read() if os.path.exists(os.path.join(sysd, 'chaos-autoupdate-prep.timer')) else ''
        svc = open(os.path.join(sysd, 'chaos-autoupdate.service')).read() if os.path.exists(os.path.join(sysd, 'chaos-autoupdate.service')) else ''
        check(r.returncode == 0 and 'OnCalendar=*-*-* 07:15:00' in timer and 'OnCalendar=*-*-* 05:00:00' in ptimer
              and repo + '/server/deploy/chaos-ctl.sh auto-update run-save --foreground' in svc,
              'auto-update on: units with the times and the real path: ' + r.stdout + r.stderr)
        check('enable --now chaos-autoupdate-prep.timer chaos-autoupdate.timer' in calls() and st().get('enabled') == 'yes',
              'auto-update on: both timers enabled')
        run('time', '09:00')
        check('OnCalendar=*-*-* 08:15:00' in open(os.path.join(sysd, 'chaos-autoupdate.timer')).read(),
              'auto-update time rewrites an installed timer')
        run('time', 'game')
        r = run('off')
        check(r.returncode == 0 and 'disable --now chaos-autoupdate-prep.timer chaos-autoupdate.timer' in calls()
              and st().get('enabled') == 'no', 'auto-update off')
        for bad in (('bogus',), ('on', 'x'), ('run-save', '--yes'), ('run-prep', 'x'), ('log', 'x')):
            check(run(*bad).returncode != 0, 'auto-update refuses %r' % (bad,))
        reset()

        # ---- prep
        manifest(130, 30)
        releases(('winpkg', 130, base), ('android', 30, base), ('admin', 50, base))
        ci('pending')
        r = run('run-prep', '--foreground')
        check(r.returncode == 0 and not dispatches() and st().get('prep_result') == 'skipped'
              and 'ci-pending' in st().get('prep_text', ''), 'prep: CI pending, nothing started: ' + r.stdout + r.stderr)
        ci('failure')
        r = run('run-prep', '--foreground')
        check(not dispatches() and 'ci-failure' in st().get('prep_text', '') and len(dms()) == 1, 'prep: CI red, nothing started, a DM')
        ci('success')
        r = run('run-prep', '--foreground')
        s = st()
        check(r.returncode == 0 and not dispatches() and s.get('prep_result') == 'nothing', 'prep: nothing changed: %s' % s)
        # a server patch: the Windows package with the same client number; android and admin app stay
        head = commit({'server/src-patches/0002-b.patch': 'b\n'}, 'engine patch')
        # a run of this very commit that failed after the Linux server is no release (O1168): the build is started again
        releases(('half', 131, head), ('winpkg', 130, base), ('android', 30, base), ('admin', 50, base))
        r = run('run-prep', '--foreground')
        d = dispatches()
        s = st()
        check(r.returncode == 0 and len(d) == 1 and d[0]['wf'] == 'windows-package.yml'
              and d[0]['body']['inputs']['client_build'] == '30', 'prep: engine patch, one Windows build, client 30: %s %s' % (d, s))
        check(s.get('prep_result') == 'dispatched' and s.get('prep_engine', '').startswith('dispatched')
              and s.get('prep_android') == 'current' and s.get('prep_admin') == 'current', 'prep: status lines: %s' % s)
        r = run('run-prep', '--foreground')
        check(len(dispatches()) == 1 and 'already dispatched today' in st().get('prep_text', ''), 'prep: at most once a day')
        # the next day, the build still running: nothing new is started
        state(prep_day='2000-01-01')
        commit({'android/app2.txt': 'b\n'}, 'admin app')
        r = run('run-prep', '--foreground')
        d = dispatches()
        check(len(d) == 2 and d[1]['wf'] == 'admin-app.yml' and d[1]['body'] == {'ref': 'main'}
              and 'running' in st().get('prep_engine', ''), 'prep: a running Windows build is left alone, the admin app goes: %s' % d)
        # the build done: the client program changed: a new client number for the Windows build and the APK
        put('runs.json', json.dumps({'workflow_runs': [{'id': 300, 'run_number': 131, 'status': 'completed', 'conclusion': 'success',
                                                        'created_at': '2026-11-25T03:00:00Z', 'updated_at': '2026-11-25T04:00:00Z',
                                                        'head_sha': 'a1b2c3d', 'html_url': 'https://github.com/o/r/actions/runs/300'}]}))
        releases(('winpkg', 131, head), ('android', 30, base), ('admin', 51, git(work, 'rev-parse', 'HEAD')))
        state(prep_day='2000-01-01')
        commit({'client/base-patches/0002-b.patch': 'b\n'}, 'client patch')
        r = run('run-prep', '--foreground')
        d = dispatches()[2:]
        check(len(d) == 2 and d[0]['wf'] == 'windows-package.yml' and d[0]['body']['inputs']['client_build'] == '31'
              and d[1]['wf'] == 'android-client.yml'
              and d[1]['body']['inputs'] == {'client_build': '31', 'publish_release': 'true', 'server_host': 'play.example.org',
                                             'site_url': 'https://www.example.org'},
              'prep: client changed: Windows build and APK with client 31: %s %s' % (d, r.stdout + r.stderr))
        check('31' in open(cfg).read().split('clientGuardBuilds')[1].splitlines()[0], 'prep: build 31 joins clientGuardBuilds')
        check(st().get('prep_android') == 'dispatched android-31', 'prep: android status line: %s' % st())
        # no public address: the APK is not started
        with open(os.path.join(stub, 'runs.json')) as f:
            runs = json.load(f)
        for x in runs['workflow_runs']:
            x['status'], x['conclusion'] = 'completed', 'success'
        put('runs.json', json.dumps(runs))
        manifest(131, 31)
        releases(('winpkg', 132, git(work, 'rev-parse', 'HEAD')), ('android', 31, base), ('admin', 51, git(work, 'rev-parse', 'HEAD')))
        state(prep_day='2000-01-01')
        with open(cfg, 'w') as f:
            f.write('ip = "127.0.0.1"\nclientGuardBuilds = "30, 31"\nchaosClientPair = 80\n')
        commit({'client/android/build.gradle': 'b\n'}, 'apk change')
        n = len(dispatches())
        r = run('run-prep', '--foreground')
        d = dispatches()[n:]
        check([x['wf'] for x in d] == ['windows-package.yml'] and 'no public ip' in st().get('prep_android', ''),
              'prep: no public address: no APK build: %s %s' % (d, st()))

        # ---- save
        reset()
        drop('dispatch.json')
        with open(cfg, 'w') as f:
            f.write('ip = "play.example.org"\nclientGuardBuilds = "30, 31"\nchaosClientPair = 80\n')
        head = git(work, 'rev-parse', 'HEAD')
        manifest(132, 31, apk=31)
        releases(('winpkg', 132, head), ('android', 31, base))
        kitcheck()
        r = run('run-save', '--foreground')
        s = st()
        check(r.returncode == 0 and s.get('save_result') == 'nothing' and 'kit apply' not in calls(),
              'save: nothing new, nothing runs: %s %s' % (s, r.stderr))
        n = len(dms())
        kitcheck(update_available='yes')
        ci('failure')
        r = run('run-save', '--foreground')
        check(st().get('save_result') == 'skipped' and 'ci-failure' in st().get('save_text', '') and 'kit apply' not in calls()
              and len(dms()) == n + 1, 'save: red CI: skipped, nothing installed, a DM: %s' % st())
        ci('success')
        # applied at the save; the published client is release 133 of pair 82: the pair follows it
        pair_head = commit({'server/data/y.lua': 'y\n'}, 'pair 82', pair=82)
        releases(('winpkg', 133, pair_head), ('winpkg', 132, head), ('android', 31, base))
        manifest(133, 31, apk=31, path=os.path.join(stub, 'publish.json'))
        state(prep_day=time.strftime('%Y-%m-%d'), prep_engine='dispatched run 302')
        put('runs.json', json.dumps({'workflow_runs': [{'id': 302, 'run_number': 134, 'status': 'in_progress', 'conclusion': None,
                                                        'created_at': '2026-11-25T03:00:00Z', 'updated_at': '2026-11-25T03:30:00Z',
                                                        'head_sha': 'a1b2c3d', 'html_url': 'https://github.com/o/r/actions/runs/302'}]}))
        kitcheck(update_available='yes', latest_release='133')
        reset()
        r = run('run-save', '--foreground')
        s = st()
        kitline = [l for l in calls().splitlines() if l.startswith('kit apply')]
        check(r.returncode == 0 and len(kitline) == 1 and '--at-save' in kitline[0] and '--reinstall' not in kitline[0]
              and s.get('save_result') == 'ok', 'save: the kit update at the save: %s %s' % (kitline, s))
        wait = int(kitline[0].split('SAVE_WAIT=')[1]) if kitline else 0
        check(1800 < wait <= 86400 + 1800, 'save: the wait reaches past the next save: %d' % wait)
        check('going on with winpkg-133' in s.get('save_text', ''), 'save: today\'s build not done: the previous release: %s' % s)
        check('chaosClientPair = 82' in open(cfg).read() and '80 -> 82' in s.get('applied_pair', ''),
              'save: the pair of the published client: %s' % s)
        check(s.get('applied_client') == '133' and s.get('applied_release') == 'winpkg-130', 'save: applied lines: %s' % s)
        # the next save: the raised pair installs (--reinstall); the newest release's higher pair is not the published one
        pair_new = commit({'server/data/z.lua': 'z\n'}, 'pair 90', pair=90)
        releases(('winpkg', 134, pair_new), ('winpkg', 133, pair_head), ('android', 31, base))
        drop('publish.json')
        kitcheck()
        reset()
        r = run('run-save', '--foreground')
        kitline = [l for l in calls().splitlines() if l.startswith('kit apply')]
        check(len(kitline) == 1 and '--reinstall' in kitline[0], 'save: a raised pair: --reinstall: %s' % kitline)
        check('chaosClientPair = 82' in open(cfg).read(), 'save: never a pair the published client does not carry')
        reset()
        r = run('run-save', '--foreground')
        check(st().get('save_result') == 'nothing', 'save: the pair installed: nothing new after')
        # an APK of the live build: published after the update
        releases(('winpkg', 134, pair_new), ('winpkg', 133, pair_head), ('android', 32, base), ('android', 31, base))
        manifest(133, 32, apk=31)
        reset()
        r = run('run-save', '--foreground', '--now')
        kitline = [l for l in calls().splitlines() if l.startswith('kit apply')]
        check(len(kitline) == 1 and '--at-save' not in kitline[0], 'save --now: no wait for the save: %s' % kitline)
        check('publish --apk android-32' in calls() and st().get('applied_apk') == '31', 'save: publish-apk of the live build: ' + calls())
        # a failed update: rolled back, the unit started when it is down, a DM
        n = len(dms())
        kitcheck(update_available='yes')
        put('kitresult', 'rolled-back')
        open(os.path.join(stub, 'down-after'), 'w').close()
        open(os.path.join(kit, 'run', 'stop'), 'w').close()
        reset()
        r = run('run-save', '--foreground')
        s = st()
        check(r.returncode == 1 and s.get('save_result') == 'rolled-back' and len(dms()) == n + 1,
              'save: rolled back: status and a DM: %s' % s)
        check('systemctl start' in calls() and not os.path.exists(os.path.join(kit, 'run', 'stop')),
              'save: the unit started again, no stop request left: ' + calls())
        drop('kitresult', 'down-after')
        # the same code and release were rolled back: not installed again by itself, said in the status and a DM; a new
        # head (the kit update's check says so) is
        n = len(dms())
        reset()
        kitcheck(update_available='yes', needs_client='yes', rejected='yes')
        r = run('run-save', '--foreground')
        s = st()
        check(r.returncode == 0 and 'kit apply' not in calls() and s.get('save_result') == 'skipped'
              and 'rolled back' in s.get('save_text', '') and len(dms()) == n + 1,
              'save: a rolled back version is not installed again: %s' % s)
        kitcheck(update_available='yes', rejected='no')
        r = run('run-save', '--foreground')
        check('kit apply' in calls() and st().get('save_result') == 'ok', 'save: a new head is installed: %s' % st())

        # ---- O1320: daily Discord alerts AFTER au_save (active Windows & Admin app workflows; Android paused)
        today_str = time.strftime('%Y-%m-%d')
        alert_day_file = os.path.join(austate, 'prep-alert.day')
        releases(('winpkg', 134, pair_new), ('winpkg', 133, pair_head), ('admin', 50, base))
        state(prep_day=today_str, prep_dispatch_at='2026-11-25T02:55:00Z', prep_commit='a1b2c3d',
              prep_engine='current', prep_android='dispatched android-62', prep_admin='dispatched')
        if os.path.exists(alert_day_file):
            os.unlink(alert_day_file)
        put('admin_runs.json', json.dumps({'workflow_runs': [
            {'id': 901, 'status': 'completed', 'conclusion': 'failure',
             'head_sha': 'a1b2c3d000000000000000000000000000000000',
             'created_at': '2026-11-25T03:00:00Z',
             'html_url': 'https://github.com/o/r/actions/runs/901'}
        ]}))
        # 1) QA probe: Discord outbox unavailable -> apply STILL succeeds, 0 alert DMs, day NOT marked
        bad_botdata = os.path.join(tmp, 'no-botdata')
        kitcheck(update_available='yes', rejected='no')
        reset()
        r = run('run-save', '--foreground', extra={'CHAOS_BOT_DATA': bad_botdata})
        check(r.returncode == 0 and 'kit apply' in calls() and st().get('save_result') == 'ok',
              'O1320: unavailable outbox must not block server update: ' + r.stdout + r.stderr)
        check(not os.path.exists(alert_day_file),
              'O1320: unavailable outbox must NOT mark prep-alert.day so a retry can deliver')

        # 2) Outbox available: first Admin app failure sends DM with run URL + last good build and marks day
        before_dms = set(dms())
        reset()
        r = run('run-save', '--foreground')
        new_dms = [open(os.path.join(botdata, 'outbox', x)).read() for x in dms() if x not in before_dms]
        alert_dms = [m for m in new_dms if 'Alerta de preparo' in m]
        check(r.returncode == 0 and 'kit apply' in calls() and st().get('save_result') == 'ok',
              'O1320: prep failure must NOT block server update: ' + r.stdout + r.stderr)
        check(len(alert_dms) == 1 and 'https://github.com/o/r/actions/runs/901' in alert_dms[0]
              and 'adminapp-50' in alert_dms[0] and 'App admin falhou' in alert_dms[0]
              and 'Android' not in alert_dms[0],
              'O1320: first Admin app failure sends DM with run URL and last good build (no Android): %r' % alert_dms)
        check(os.path.exists(alert_day_file) and open(alert_day_file).read().strip() == today_str,
              'O1320: prep-alert.day marked only after DM queued')

        # 3) QA probe: NEW run ID failing on the SAME day still sends NO second DM (max 1/day)
        put('admin_runs.json', json.dumps({'workflow_runs': [
            {'id': 909, 'status': 'completed', 'conclusion': 'failure',
             'head_sha': 'a1b2c3d000000000000000000000000000000000',
             'created_at': '2026-11-25T03:10:00Z',
             'html_url': 'https://github.com/o/r/actions/runs/909'}
        ]}))
        before_dms = set(dms())
        kitcheck()
        reset()
        r = run('run-save', '--foreground')
        new_dms = [open(os.path.join(botdata, 'outbox', x)).read() for x in dms() if x not in before_dms]
        check(r.returncode == 0 and not any('Alerta de preparo' in m for m in new_dms),
              'O1320: new run ID on same day must not repeat DM: %r' % new_dms)

        # 4) Next day with failure: sends one daily reminder DM
        with open(alert_day_file, 'w') as f:
            f.write('2020-01-01\n')
        before_dms = set(dms())
        reset()
        r = run('run-save', '--foreground')
        new_dms = [open(os.path.join(botdata, 'outbox', x)).read() for x in dms() if x not in before_dms]
        alert_dms = [m for m in new_dms if 'Alerta de preparo' in m]
        check(len(alert_dms) == 1 and 'https://github.com/o/r/actions/runs/909' in alert_dms[0],
              'O1320: next day sends one daily reminder DM: %r' % alert_dms)

        # 5) Missing Admin app + failed Windows combined in ONE DM; invalid URL sanitized
        os.unlink(alert_day_file)
        state(prep_engine='dispatched run 902', prep_admin='dispatched')
        put('admin_runs.json', json.dumps({'workflow_runs': []}))
        put('runs.json', json.dumps({'workflow_runs': [
            {'id': 902, 'run_number': 135, 'status': 'completed', 'conclusion': 'failure',
             'created_at': '2026-11-25T03:00:00Z', 'updated_at': '2026-11-25T03:20:00Z',
             'head_sha': 'a1b2c3d000000000000000000000000000000000',
             'html_url': 'https://github.com/o/r/actions/runs/902'}
        ]}))
        before_dms = set(dms())
        reset()
        r = run('run-save', '--foreground')
        new_dms = [open(os.path.join(botdata, 'outbox', x)).read() for x in dms() if x not in before_dms]
        alert_dms = [m for m in new_dms if 'Alerta de preparo' in m]
        check(len(alert_dms) == 1 and 'App admin nem começou' in alert_dms[0] and 'adminapp-50' in alert_dms[0]
              and 'Pacote Windows/Linux falhou' in alert_dms[0]
              and 'https://github.com/o/r/actions/runs/902' in alert_dms[0] and 'winpkg-134' in alert_dms[0],
              'O1320: missing Admin app and failed Windows combined in one DM: %r' % alert_dms)

        # 6) Recovery clears prep-alert.day
        put('admin_runs.json', json.dumps({'workflow_runs': [
            {'id': 903, 'status': 'completed', 'conclusion': 'success',
             'head_sha': 'a1b2c3d000000000000000000000000000000000',
             'created_at': '2026-11-25T03:05:00Z',
             'html_url': 'https://github.com/o/r/actions/runs/903'}
        ]}))
        put('runs.json', json.dumps({'workflow_runs': [
            {'id': 904, 'run_number': 136, 'status': 'completed', 'conclusion': 'success',
             'created_at': '2026-11-25T03:05:00Z', 'updated_at': '2026-11-25T03:25:00Z',
             'head_sha': 'a1b2c3d000000000000000000000000000000000',
             'html_url': 'https://github.com/o/r/actions/runs/904'}
        ]}))
        with open(alert_day_file, 'w') as f:
            f.write('2020-01-01\n')
        reset()
        r = run('run-save', '--foreground')
        check(not os.path.exists(alert_day_file), 'O1320: successful runs clear prep-alert.day')

        # 7) GitHub API HTTP 500 and HTTP 000 (timeout/network failure) on prep check: no false alert, server update proceeds
        for err_code in ('500', '000'):
            put('admin_runs.code', err_code)
            state(prep_engine='current', prep_admin='dispatched')
            kitcheck(update_available='yes', rejected='no')
            before_dms = set(dms())
            reset()
            r = run('run-save', '--foreground')
            new_dms = [open(os.path.join(botdata, 'outbox', x)).read() for x in dms() if x not in before_dms]
            check(r.returncode == 0 and 'kit apply' in calls() and st().get('save_result') == 'ok',
                  'O1320: GitHub HTTP %s must not block server update: %s %s' % (err_code, r.stdout, r.stderr))
            check(not any('Alerta de preparo' in m for m in new_dms),
                  'O1320: GitHub HTTP %s must not send false prep alert: %r' % (err_code, new_dms))
        drop('admin_runs.code', 'admin_runs.json')

        # the history, a run in the background, no token anywhere
        r = run('log', '200')
        check('save: done (ok)' in r.stdout and 'prep: engine' in r.stdout, 'auto-update log: ' + r.stdout[-300:])
        r = run('run-prep')
        check(r.returncode == 0 and 'started' in r.stdout, 'run-prep starts in the background')
        time.sleep(1)
        everything = run('log', '500').stdout + json.dumps(st()) + ''.join(open(os.path.join(botdata, 'outbox', x)).read() for x in dms())
        check(token not in everything and token not in calls(), 'auto-update: the token never shows')


def test_spawn_data():
    """chaos-ctl.sh spawn-data [--write] (O765): the bounty pool, the bestiary spawns and the map markers of the loaded map as a
    button, with stub generators. The dry run writes nothing; --write replaces the changed copies (old one kept, mode kept),
    runs gen_poi.py after both, restart_needed; a failed generator writes nothing; refusals."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        chaos = os.path.join(server, 'data', 'scripts', 'chaos')
        rchaos = os.path.join(repo, 'server', 'data', 'scripts', 'chaos')
        tools = os.path.join(repo, 'server', 'tools')
        for d in (stub, tools, chaos, rchaos):
            os.makedirs(d)
        for n in ('gen_bounty_pool.py', 'gen_bestiary_spawns.py', 'gen_poi.py'):
            with open(os.path.join(tools, n), 'w') as f:
                f.write(SPAWN_GEN)
        pool = os.path.join(chaos, 'bounty_pool.lua')
        best = os.path.join(chaos, 'bestiary_spawns.lua')
        poi = os.path.join(server, 'data', 'chaos_poi.lua')
        for p, t in ((pool, 'old pool\n'), (best, 'same best\n'), (os.path.join(rchaos, 'bounty_pool.lua'), 'old pool\n'),
                     (os.path.join(rchaos, 'bestiary_spawns.lua'), 'same best\n'), (poi, 'return {marks = "old pool"}\n')):
            with open(p, 'w') as f:
                f.write(t)
        os.chmod(pool, 0o640)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_REPO=repo,
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(tmp, 'no.log'), STUB_POOL='new pool', STUB_BEST='same best')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'STUB_SD_FAIL'):
            env.pop(k, None)

        def run(*args, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), capture_output=True,
                                  text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def reset():
            c = os.path.join(stub, 'calls')
            if os.path.exists(c):
                os.unlink(c)

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        def read(p):
            return open(p).read()

        # the dry run: both made into a temp folder from SERVER/data, compared, nothing written, no gen_poi
        r = run('spawn-data')
        k = kv(r)
        check(r.returncode == 0 and k.get('spawn_data') == 'dry-run' and k.get('bounty_pool') == 'changed'
              and k.get('bestiary_spawns') == 'same' and k.get('bounty_pool_repo_copy') == 'differs'
              and k.get('bestiary_spawns_repo_copy') == 'same' and k.get('bounty_pool_lines') == '1',
              'spawn-data: the dry run compares: ' + r.stdout + r.stderr)
        c = calls()
        check('gen_bounty_pool.py %s/data ' % server in c and 'gen_bestiary_spawns.py %s/data ' % server in c
              and 'gen_poi.py' not in c and chaos not in c,
              'spawn-data: the dry run reads SERVER/data, writes into a temp folder, never runs gen_poi: ' + c)
        check(read(pool) == 'old pool\n' and read(poi) == 'return {marks = "old pool"}\n'
              and not os.path.exists(pool + '.before-spawn-data'), 'spawn-data: the dry run writes nothing')
        reset()
        r = run('spawn-data', extra={'STUB_POOL': 'old pool'})
        check(r.returncode == 0 and kv(r).get('spawn_data') == 'nothing', 'spawn-data: nothing changed: ' + r.stdout)
        reset()

        # --write: the changed file replaced (old one kept, mode kept), the same one untouched, gen_poi after both
        mtime = os.stat(best).st_mtime_ns
        r = run('spawn-data', '--write')
        k = kv(r)
        check(r.returncode == 0 and k.get('spawn_data') == 'written' and k.get('restart_needed') == 'yes'
              and k.get('poi') == 'changed', 'spawn-data --write: written: ' + r.stdout + r.stderr)
        check(read(pool) == 'new pool\n' and read(pool + '.before-spawn-data') == 'old pool\n'
              and (os.stat(pool).st_mode & 0o777) == 0o640, 'spawn-data --write: the pool replaced, the old one kept, mode kept')
        check(os.stat(best).st_mtime_ns == mtime and not os.path.exists(best + '.before-spawn-data'),
              'spawn-data --write: an unchanged file is not touched')
        check(read(poi) == 'return {marks = "new pool"}\n', 'spawn-data --write: gen_poi.py reads the new pool')
        lines = calls().splitlines()
        check(len(lines) == 3 and lines[2] == 'gen_poi.py ' + server, 'spawn-data --write: gen_poi.py SERVER last: %r' % lines)
        reset()
        r = run('spawn-data', '--write')
        k = kv(r)
        check(r.returncode == 0 and k.get('spawn_data') == 'nothing' and k.get('restart_needed') == 'no' and k.get('poi') == 'same',
              'spawn-data --write: a second run changes nothing: ' + r.stdout)
        reset()

        # a failed generator: nothing written, exit 1
        r = run('spawn-data', '--write', extra={'STUB_POOL': 'newer pool', 'STUB_SD_FAIL': 'gen_bestiary_spawns.py'})
        check(r.returncode == 1 and kv(r).get('spawn_data') == 'failed' and read(pool) == 'new pool\n'
              and 'gen_poi.py' not in calls(), 'spawn-data --write: a failed generator writes nothing: ' + r.stdout)
        reset()
        r = run('spawn-data', '--write', extra={'STUB_POOL': 'newer pool', 'STUB_SD_FAIL': 'gen_poi.py'})
        check(r.returncode == 1 and kv(r).get('poi') == 'failed', 'spawn-data --write: a failed gen_poi is exit 1: ' + r.stdout)
        reset()

        # refusals: bad arguments, a missing tool
        for bad in (('spawn-data', 'x'), ('spawn-data', '--write', '--yes'), ('spawn-data', '$(id)')):
            check(run(*bad).returncode != 0, 'spawn-data refuses %r' % (bad,))
        check(calls() == '', 'spawn-data: a refused call runs nothing')
        os.unlink(os.path.join(tools, 'gen_poi.py'))
        r = run('spawn-data')
        check(r.returncode != 0 and 'gen_poi.py' in r.stderr and calls() == '', 'spawn-data: a missing tool is named: ' + r.stderr)


CF_SYSTEMCTL = '''#!/usr/bin/env bash
echo "systemctl $*" >> "$STUB/calls"
case "$*" in
  is-active*) if [ -n "${STUB_DOWN:-}" ]; then echo inactive; exit 3; fi; echo active ;;
  show*LoadState*) echo loaded ;;
esac
exit 0
'''
CF_CURL = '''#!/usr/bin/env bash
echo "curl $*" >> "$STUB/calls"
case "$*" in
  *healthz*) echo "ok open=0 relays=3 relayed_bytes=120 refused=1" ;;
  *https://*/login*)
    case "${STUB_EDGE:-ok}" in
      ok) printf 'HTTP/2 426\\r\\nx-chaos-bridge: wsbridge\\r\\ncontent-length: 0\\r\\n\\r\\n' ;;
      404) printf 'HTTP/2 404\\r\\n\\r\\n' ;;
      *) exit 6 ;;
    esac ;;
  *) exit 22 ;;
esac
'''
CF_FW = '''#!/usr/bin/env bash
echo "firewall $*" >> "$STUB/calls"
printf 'set gateways {\\n\\t\\t# none: the game through the Cloudflare tunnel over loopback (O826)\\n}\\n' > "$CHAOS_NFT_FILE"
'''


def test_cf_tunnel():
    """chaos-ctl.sh wsbridge / cf-tunnel-setup / cf-tunnel-status / cf-tunnel-firewall (O826): the bridge built when missing,
    its unit installed, 127.0.0.2 added to proxyProtocolTrusted (the gateways kept, a backup, once), the health check; the
    tunnel token only on stdin, one line, an eyJ... shape, mode 600, never in any output or on a command line, an empty
    line keeps the saved one; the hostname checked; the status lines and the edge check through the bridge's 426; the
    firewall only when there is none (setup_backend_firewall.sh none, SSH open, the web ports), never twice."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        repo = os.path.join(tmp, 'repo')
        server = os.path.join(tmp, 'server')
        root = os.path.join(tmp, 'root')
        sysd = os.path.join(tmp, 'sysd')
        deploy = os.path.join(repo, 'server', 'deploy')
        wbdir = os.path.join(repo, 'server', 'services', 'wsbridge-rs')
        for d in (stub, server, root, os.path.join(deploy, 'firewall'), wbdir):
            os.makedirs(d)
        for name, body in (('systemctl', CF_SYSTEMCTL), ('curl', CF_CURL), ('apt-get', RECORD),
                           ('cloudflared', '#!/bin/sh\necho "cloudflared version 2025.1.0 (built x)"\n'),
                           ('sshd', '#!/bin/sh\nprintf "port 2222\\npermitrootlogin no\\n"\n')):
            p = os.path.join(stub, name)
            with open(p, 'w') as f:
                f.write(body)
            os.chmod(p, 0o755)
        for unit in ('chaos-wsbridge.service', 'chaos-cloudflared.service'):
            shutil.copy(os.path.join(HERE, unit), os.path.join(deploy, unit))
        fw = os.path.join(deploy, 'firewall', 'setup_backend_firewall.sh')
        with open(fw, 'w') as f:
            f.write(CF_FW)
        with open(os.path.join(wbdir, 'build.sh'), 'w') as f:
            f.write('#!/bin/sh\necho "build $1" >> "$STUB/calls"\n[ ! -f "$0.fail" ] || exit 3\n'
                    'mkdir -p "$(dirname "$1")"\necho bin > "$1"; chmod 755 "$1"\n')
        cfg = os.path.join(server, 'config.lua')
        with open(cfg, 'w') as f:
            f.write('ip = "203.0.113.5"\nproxyProtocolTrusted = "203.0.113.10" -- the gateways\nproxyProtocolRequired = false\n')
        cfenv = os.path.join(tmp, 'etc', 'cloudflared.env')
        nft = os.path.join(tmp, 'chaos-backend.nft')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=server, CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_REPO=repo, CHAOS_ROOT=root,
                   CHAOS_SYSTEMD_DIR=sysd, CHAOS_CF_ENV=cfenv, CHAOS_CF_STATE=os.path.join(tmp, 'cfstate'),
                   CHAOS_NFT_FILE=nft, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_WB_SETTLE='0', CHAOS_CF_SETTLE='0')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_KIT_DIR', 'STUB_DOWN', 'STUB_EDGE', 'CHAOS_CF_WEB_PORTS'):
            env.pop(k, None)
        token = 'eyJhIjoiMTIzNDU2Nzg5MCIsInQiOiJhYmNkZWYiLCJzIjoiWlhoaGJYQnNaUT09In0' + 'A' * 40

        def run(*args, stdin=None, extra=None):
            return subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                                  capture_output=True, text=True, timeout=60)

        def calls():
            c = os.path.join(stub, 'calls')
            return open(c).read() if os.path.exists(c) else ''

        def kv(r):
            return dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line and ' ' not in line.split('=', 1)[0])

        # the bridge: missing at first; start builds it, installs the unit, trusts 127.0.0.2, checks the health
        k = kv(run('wsbridge'))
        check(k.get('binary') == 'missing' and k.get('proxy_trusted') == 'no', 'wsbridge status at first: %r' % k)
        r = run('wsbridge', 'start')
        k = kv(r)
        check(r.returncode == 0 and k.get('wsbridge') == 'active' and k.get('health', '').startswith('ok open='),
              'wsbridge start: ' + r.stdout + r.stderr)
        check('build %s/bin/wsbridge-rs' % root in calls(), 'wsbridge start: builds the missing binary')
        check(open(os.path.join(sysd, 'chaos-wsbridge.service')).read() == open(os.path.join(HERE, 'chaos-wsbridge.service')).read(),
              'wsbridge start: the unit installed')
        check('systemctl daemon-reload' in calls() and 'systemctl restart chaos-wsbridge' in calls(), 'wsbridge start: reload, restart')
        text = open(cfg).read()
        check('proxyProtocolTrusted = "203.0.113.10,127.0.0.2" -- the gateways\n' in text,
              'wsbridge start: 127.0.0.2 added, gateway kept: ' + text)
        check(os.path.exists(cfg + '.before-wsbridge') and 'proxy_trusted=added' in r.stdout, 'wsbridge start: backup, note')
        r = run('wsbridge', 'start')
        check(r.returncode == 0 and open(cfg).read() == text and 'proxy_trusted=yes' in r.stdout, 'wsbridge start again: config once')
        check(calls().count('build ') == 1, 'wsbridge start again: no second build')
        k = kv(run('wsbridge', 'status'))
        check(k.get('binary') == 'present' and k.get('proxy_trusted') == 'yes' and k.get('wsbridge') == 'active',
              'wsbridge status: %r' % k)
        r = run('wsbridge', 'build')
        check(r.returncode == 0 and calls().count('build ') == 2 and 'wsbridge=restarted' in r.stdout,
              'wsbridge build: rebuilds, restarts')
        open(os.path.join(wbdir, 'build.sh.fail'), 'w').close()
        check(run('wsbridge', 'build').returncode != 0, 'wsbridge build: a failed build is an error')
        os.unlink(os.path.join(wbdir, 'build.sh.fail'))
        r = run('wsbridge', 'stop')
        check(r.returncode == 0 and 'systemctl disable --now chaos-wsbridge' in calls(), 'wsbridge stop')
        # a config without the line gets one
        with open(cfg, 'w') as f:
            f.write('ip = "203.0.113.5"')
        check(run('wsbridge', 'start').returncode == 0 and open(cfg).read().endswith('\nproxyProtocolTrusted = "127.0.0.2"\n'),
              'wsbridge start: a config without proxyProtocolTrusted gets the line')
        r = run('wsbridge', 'start', extra={'STUB_DOWN': '1'})
        check(r.returncode != 0 and 'did not stay up' in r.stderr, 'wsbridge start: a unit that stops is an error')
        for bad in (('wsbridge', 'go'), ('wsbridge', 'start', 'x')):
            check(run(*bad).returncode != 0, 'wsbridge refuses %r' % (bad,))

        # cf-tunnel-setup: refusals write nothing
        os.unlink(os.path.join(stub, 'calls'))
        for args, stdin, why in ((('cf-tunnel-setup',), token + '\n', 'no host'),
                                 (('cf-tunnel-setup', 'play'), token + '\n', 'a single label'),
                                 (('cf-tunnel-setup', 'play.example.org;id'), token + '\n', 'shell characters'),
                                 (('cf-tunnel-setup', 'play.example.org', 'x'), token + '\n', 'two arguments'),
                                 (('cf-tunnel-setup', 'play.example.org'), 'not-a-token\n', 'not a token'),
                                 (('cf-tunnel-setup', 'play.example.org'), token + '\n' + token + '\n', 'two lines'),
                                 (('cf-tunnel-setup', 'play.example.org'), '\n', 'empty with nothing saved')):
            r = run(*args, stdin=stdin)
            check(r.returncode != 0 and not os.path.exists(cfenv), 'cf-tunnel-setup refuses %s: %s' % (why, r.stderr))
            check(token not in r.stdout + r.stderr, 'cf-tunnel-setup: the token is never printed (%s)' % why)
        check('systemctl' not in calls(), 'cf-tunnel-setup: a refusal starts nothing')
        # the setup
        r = run('cf-tunnel-setup', 'Play.Example.org', stdin=token + '\n')
        k = kv(r)
        check(r.returncode == 0 and k.get('token') == 'saved' and k.get('cf_tunnel') == 'active'
              and k.get('host') == 'play.example.org', 'cf-tunnel-setup: ' + r.stdout + r.stderr)
        check(open(cfenv).read().endswith('TUNNEL_TOKEN=%s\n' % token) and stat.S_IMODE(os.stat(cfenv).st_mode) == 0o600,
              'cf-tunnel-setup: the token file, mode 600')
        check(token not in r.stdout + r.stderr + calls(), 'cf-tunnel-setup: the token in no output and on no command line')
        check(os.path.exists(os.path.join(sysd, 'chaos-cloudflared.service')) and 'systemctl restart chaos-cloudflared' in calls()
              and 'systemctl restart chaos-wsbridge' in calls(), 'cf-tunnel-setup: both units installed and started')
        check('apt-get' not in calls(), 'cf-tunnel-setup: cloudflared present, nothing installed')
        r = run('cf-tunnel-setup', 'play.example.org', stdin='\n')
        check(r.returncode == 0 and kv(r).get('token') == 'kept' and token in open(cfenv).read(),
              'cf-tunnel-setup: an empty line keeps the token')
        r = run('cf-tunnel-setup', 'play.example.org', stdin=token + '\n', extra={'STUB_DOWN': '1'})
        check(r.returncode != 0, 'cf-tunnel-setup: a tunnel that does not stay up is an error')

        # status: no token in it; the edge through the bridge
        r = run('cf-tunnel-status')
        k = kv(r)
        check(r.returncode == 0 and k.get('cloudflared', '').startswith('cloudflared version') and k.get('token') == 'saved'
              and k.get('host') == 'play.example.org' and k.get('edge') == 'ok' and k.get('firewall') == 'open'
              and k.get('proxy_trusted') == 'yes', 'cf-tunnel-status: %r' % k)
        check(token not in r.stdout + r.stderr, 'cf-tunnel-status: no token')
        check('https://play.example.org/login' in calls(), 'cf-tunnel-status: asks the hostname')
        check(kv(run('cf-tunnel-status', extra={'STUB_EDGE': '404'})).get('edge', '').startswith('HTTP 404'),
              'cf-tunnel-status: not the bridge')
        check(kv(run('cf-tunnel-status', extra={'STUB_EDGE': 'down'})).get('edge', '').startswith('no answer'),
              'cf-tunnel-status: no answer')
        check(run('cf-tunnel-status', 'x').returncode != 0, 'cf-tunnel-status takes no arguments')

        # the firewall: only when there is none, with SSH open (its port from sshd) and the web ports
        check(kv(run('cf-tunnel-firewall')).get('firewall') == 'open', 'cf-tunnel-firewall status: open')
        r = run('cf-tunnel-firewall', 'on')
        check(r.returncode == 0 and kv(r).get('firewall') == 'tunnel-only', 'cf-tunnel-firewall on: ' + r.stdout + r.stderr)
        check('firewall none --admin-ips any --ssh-port 2222 --web-ports 80,443 --services any --force' in calls(),
              'cf-tunnel-firewall on: the firewall script with none: ' + calls())
        n = calls().count('firewall none')
        r = run('cf-tunnel-firewall', 'on')
        check(r.returncode == 0 and calls().count('firewall none') == n and 'nothing changed' in r.stdout,
              'cf-tunnel-firewall on: once')
        with open(nft, 'w') as f:
            f.write('set gateways {\n\t\telements = { 203.0.113.10 }\n}\n')
        r = run('cf-tunnel-firewall', 'on')
        check(r.returncode == 0 and 'firewall=gateways' in r.stdout and calls().count('firewall none') == n,
              'cf-tunnel-firewall on: the gateways firewall is kept')
        for bad in (('cf-tunnel-firewall', 'off'), ('cf-tunnel-firewall', 'on', 'x')):
            check(run(*bad).returncode != 0, 'cf-tunnel-firewall refuses %r' % (bad,))

        # O1304: prebuilt Rust binaries from winpkg-* (SHA-256 verified), cf-tunnel-setup preflight, and honest error
        import hashlib
        pb_dir = os.path.join(tmp, 'prebuilt')
        os.makedirs(pb_dir)
        wb_payload = b'#!/bin/sh\necho prebuilt-wsbridge\n'
        cs_payload = b'#!/bin/sh\necho prebuilt-clientservices\n'
        wb_sha = hashlib.sha256(wb_payload).hexdigest()
        cs_sha = hashlib.sha256(cs_payload).hexdigest()
        with open(os.path.join(pb_dir, 'wsbridge-rs-linux-x86_64'), 'wb') as f:
            f.write(wb_payload)
        with open(os.path.join(pb_dir, 'wsbridge-rs-linux-x86_64.sha256'), 'w') as f:
            f.write('%s  wsbridge-rs-linux-x86_64\n' % wb_sha)
        with open(os.path.join(pb_dir, 'clientservices-rs-linux-x86_64'), 'wb') as f:
            f.write(cs_payload)
        with open(os.path.join(pb_dir, 'clientservices-rs-linux-x86_64.sha256'), 'w') as f:
            f.write('%s  clientservices-rs-linux-x86_64\n' % cs_sha)

        # 1) cf-tunnel-setup preflight refuses BEFORE installing cloudflared or writing token when neither prebuilt nor cargo exists
        root2 = os.path.join(tmp, 'root2')
        cfenv2 = os.path.join(tmp, 'etc2', 'cloudflared.env')
        cfstate2 = os.path.join(tmp, 'cfstate2')
        os.makedirs(root2)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('cf-tunnel-setup', 'play.example.org', stdin=token + '\n',
                extra={'CHAOS_ROOT': root2, 'CHAOS_CF_ENV': cfenv2, 'CHAOS_CF_STATE': cfstate2,
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo'),
                       'CHAOS_GITHUB_TOKEN_FILE': os.path.join(tmp, 'no.token')})
        check(r.returncode != 0 and 'wsbridge-rs unavailable' in r.stderr and 'nothing changed' in r.stderr,
              'cf-tunnel-setup preflight must refuse before touching VPS: ' + r.stdout + r.stderr)
        check(not os.path.exists(cfenv2) and not os.path.exists(cfstate2),
              'cf-tunnel-setup preflight refusal must not save token or hostname')
        check('apt-get' not in calls(), 'cf-tunnel-setup preflight refusal must not run apt-get')

        # 2) cf-tunnel-setup with cargo present but build.sh failing AFTER token saved must NOT say "nothing changed"
        fake_cargo = os.path.join(stub, 'fake-cargo')
        with open(fake_cargo, 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')
        os.chmod(fake_cargo, 0o755)
        open(os.path.join(wbdir, 'build.sh.fail'), 'w').close()
        r = run('cf-tunnel-setup', 'play.example.org', stdin=token + '\n',
                extra={'CHAOS_ROOT': root2, 'CHAOS_CF_ENV': cfenv2, 'CHAOS_CF_STATE': cfstate2,
                       'CHAOS_CARGO_BIN': fake_cargo,
                       'CHAOS_GITHUB_TOKEN_FILE': os.path.join(tmp, 'no.token')})
        os.unlink(os.path.join(wbdir, 'build.sh.fail'))
        check(r.returncode != 0 and 'nothing changed' not in r.stderr and 'already applied:' in r.stderr,
              'cf-tunnel-setup partial failure must not claim nothing changed: ' + r.stderr)
        check(os.path.exists(cfenv2), 'token was saved before wb_start failed')

        # 3) wsbridge start uses prebuilt binary (SHA-256 verified) without calling build.sh or needing cargo
        root3 = os.path.join(tmp, 'root3')
        os.makedirs(root3)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('wsbridge', 'start',
                extra={'CHAOS_ROOT': root3, 'CHAOS_PREBUILT_DIR': pb_dir,
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        k = kv(r)
        check(r.returncode == 0 and k.get('binary_source') == 'prebuilt' and k.get('prebuilt_sha256') == wb_sha
              and k.get('wsbridge') == 'active', 'wsbridge start prebuilt: ' + r.stdout + r.stderr)
        check('build ' not in calls(), 'wsbridge start prebuilt must not invoke cargo build.sh')
        check(open(os.path.join(root3, 'bin', 'wsbridge-rs'), 'rb').read() == wb_payload,
              'wsbridge start prebuilt binary content mismatch')

        # 4) wsbridge start refuses a corrupted prebuilt SHA-256 (never falls back silently)
        bad_pb = os.path.join(tmp, 'prebuilt_bad')
        os.makedirs(bad_pb)
        with open(os.path.join(bad_pb, 'wsbridge-rs-linux-x86_64'), 'wb') as f:
            f.write(wb_payload)
        with open(os.path.join(bad_pb, 'wsbridge-rs-linux-x86_64.sha256'), 'w') as f:
            f.write('0' * 64 + '  wsbridge-rs-linux-x86_64\n')
        root4 = os.path.join(tmp, 'root4')
        os.makedirs(root4)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('wsbridge', 'start', extra={'CHAOS_ROOT': root4, 'CHAOS_PREBUILT_DIR': bad_pb})
        check(r.returncode != 0 and 'sha256-mismatch' in r.stderr,
              'wsbridge start must refuse bad sha256: ' + r.stdout + r.stderr)
        check(not os.path.exists(os.path.join(root4, 'bin', 'wsbridge-rs')) and 'build ' not in calls(),
              'wsbridge start bad sha256 must not install binary or fall back to build.sh')

        # 5) clientservices-impl rust also uses prebuilt binary (SHA-256 verified) without calling build.sh
        csdir = os.path.join(repo, 'server', 'services', 'clientservices-rs')
        os.makedirs(csdir, exist_ok=True)
        with open(os.path.join(csdir, 'build.sh'), 'w') as f:
            f.write('#!/bin/sh\necho "cs-build $1" >> "$STUB/calls"\nexit 3\n')
        root5 = os.path.join(tmp, 'root5')
        sysd5 = os.path.join(tmp, 'sysd5')
        os.makedirs(root5)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('clientservices-impl', 'rust',
                extra={'CHAOS_ROOT': root5, 'CHAOS_SYSTEMD_DIR': sysd5, 'CHAOS_CS_SETTLE': '0',
                       'CHAOS_PREBUILT_DIR': pb_dir})
        k = kv(r)
        check(r.returncode == 0 and k.get('binary_source') == 'prebuilt' and k.get('prebuilt_sha256') == cs_sha
              and k.get('clientservices_impl') == 'rust', 'clientservices-impl rust prebuilt: ' + r.stdout + r.stderr)
        check('cs-build ' not in calls(), 'clientservices-impl rust prebuilt must not invoke build.sh')
        check(open(os.path.join(root5, 'bin', 'clientservices-rs'), 'rb').read() == cs_payload,
              'clientservices-impl rust prebuilt binary content mismatch')

        # O1305: updating already-installed binaries on a VPS without cargo, matching installed_release,
        # and keeping the existing binary working on download/checksum failure
        # 6) wb_ensure_bin upgrades an already-installed wsbridge-rs when a new winpkg arrives (no cargo)
        wb_payload_v2 = b'#!/bin/sh\necho prebuilt-wsbridge-v2\n'
        wb_sha_v2 = hashlib.sha256(wb_payload_v2).hexdigest()
        pb_dir_v2 = os.path.join(tmp, 'prebuilt_v2')
        os.makedirs(pb_dir_v2)
        with open(os.path.join(pb_dir_v2, 'wsbridge-rs-linux-x86_64'), 'wb') as f:
            f.write(wb_payload_v2)
        with open(os.path.join(pb_dir_v2, 'wsbridge-rs-linux-x86_64.sha256'), 'w') as f:
            f.write('%s  wsbridge-rs-linux-x86_64\n' % wb_sha_v2)
        cs_payload_v2 = b'#!/bin/sh\necho prebuilt-clientservices-v2\n'
        cs_sha_v2 = hashlib.sha256(cs_payload_v2).hexdigest()
        with open(os.path.join(pb_dir_v2, 'clientservices-rs-linux-x86_64'), 'wb') as f:
            f.write(cs_payload_v2)
        with open(os.path.join(pb_dir_v2, 'clientservices-rs-linux-x86_64.sha256'), 'w') as f:
            f.write('%s  clientservices-rs-linux-x86_64\n' % cs_sha_v2)

        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('wsbridge', 'start',
                extra={'CHAOS_ROOT': root3, 'CHAOS_PREBUILT_DIR': pb_dir_v2,
                       'CHAOS_INSTALLED_RELEASE': 'winpkg-186',
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        k = kv(r)
        check(r.returncode == 0 and k.get('prebuilt_release') == 'winpkg-186' and k.get('prebuilt_sha256') == wb_sha_v2,
              'wsbridge start upgrades existing binary: ' + r.stdout + r.stderr)
        check(open(os.path.join(root3, 'bin', 'wsbridge-rs'), 'rb').read() == wb_payload_v2,
              'wsbridge start upgraded binary content mismatch')
        check('build ' not in calls(), 'wsbridge start upgrade must not call cargo build.sh')

        # 7) download/checksum failure while upgrading an existing binary keeps the working binary intact
        r = run('wsbridge', 'start',
                extra={'CHAOS_ROOT': root3, 'CHAOS_PREBUILT_DIR': bad_pb,
                       'CHAOS_INSTALLED_RELEASE': 'winpkg-187',
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        check(r.returncode == 0 and kv(r).get('wsbridge') == 'active' and 'keeping existing' in r.stderr,
              'wsbridge start bad upgrade must keep existing binary working: ' + r.stdout + r.stderr)
        check(open(os.path.join(root3, 'bin', 'wsbridge-rs'), 'rb').read() == wb_payload_v2,
              'existing working wsbridge binary must stay untouched on failed upgrade')

        # 8) wsbridge rebuild and clientservices-impl rebuild both use prebuilt without cargo
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('wsbridge', 'rebuild',
                extra={'CHAOS_ROOT': root3, 'CHAOS_PREBUILT_DIR': pb_dir,
                       'CHAOS_INSTALLED_RELEASE': 'winpkg-185',
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        check(r.returncode == 0 and kv(r).get('prebuilt_release') == 'winpkg-185'
              and open(os.path.join(root3, 'bin', 'wsbridge-rs'), 'rb').read() == wb_payload,
              'wsbridge rebuild prebuilt: ' + r.stdout + r.stderr)
        check('build ' not in calls(), 'wsbridge rebuild prebuilt must not call build.sh')

        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('clientservices-impl', 'rebuild',
                extra={'CHAOS_ROOT': root5, 'CHAOS_SYSTEMD_DIR': sysd5, 'CHAOS_CS_SETTLE': '0',
                       'CHAOS_PREBUILT_DIR': pb_dir_v2, 'CHAOS_INSTALLED_RELEASE': 'winpkg-186'})
        check(r.returncode == 0 and kv(r).get('prebuilt_release') == 'winpkg-186'
              and open(os.path.join(root5, 'bin', 'clientservices-rs'), 'rb').read() == cs_payload_v2,
              'clientservices-impl rebuild prebuilt: ' + r.stdout + r.stderr)
        check('cs-build ' not in calls(), 'clientservices-impl rebuild prebuilt must not call build.sh')

        # 9) installed_release in CHAOS_KIT_STATE/state in the REAL bare-number format written by chaos_kit_update.sh
        #    ("installed_release=186", which failed on dd28a400 by falling through to winpkg-187):
        #    must select winpkg-186, NOT newer winpkg-187, and write normalized "release=winpkg-186" in .prebuilt
        gh_stub = os.path.join(tmp, 'gh_stub')
        os.makedirs(gh_stub)
        kit_state = os.path.join(tmp, 'kit_state')
        os.makedirs(kit_state)
        with open(os.path.join(kit_state, 'state'), 'w') as f:
            f.write('installed_release=186\n')
        rel186_bin = b'#!/bin/sh\necho from-winpkg-186\n'
        rel186_sha = hashlib.sha256(rel186_bin).hexdigest()
        rel187_bin = b'#!/bin/sh\necho from-winpkg-187\n'
        rel187_sha = hashlib.sha256(rel187_bin).hexdigest()
        with open(os.path.join(gh_stub, '186.bin'), 'wb') as f:
            f.write(rel186_bin)
        with open(os.path.join(gh_stub, '186.sha'), 'w') as f:
            f.write('%s  wsbridge-rs-linux-x86_64\n' % rel186_sha)
        with open(os.path.join(gh_stub, '187.bin'), 'wb') as f:
            f.write(rel187_bin)
        with open(os.path.join(gh_stub, '187.sha'), 'w') as f:
            f.write('%s  wsbridge-rs-linux-x86_64\n' % rel187_sha)
        gh_curl = os.path.join(gh_stub, 'curl')
        with open(gh_curl, 'w') as f:
            f.write(r'''#!/usr/bin/env python3
import os, re, shutil, sys
args = sys.argv[1:]
if any('healthz' in a for a in args):
    print('ok open=0 relays=0 relayed_bytes=0 refused=0')
    sys.exit(0)
cfg = sys.stdin.read() if '-K' in args else ''
out = args[args.index('-o') + 1] if '-o' in args else None
m = re.search(r'url = "([^"]+)"', cfg)
url = m.group(1) if m else ''
gh_stub = os.environ['GH_STUB']
open(os.path.join(gh_stub, 'curl.log'), 'a').write(url + '\n')
if url.endswith('/releases/tags/winpkg-186'):
    open(out, 'w').write('{"tag_name":"winpkg-186","assets":[{"name":"wsbridge-rs-linux-x86_64","id":1861},{"name":"wsbridge-rs-linux-x86_64.sha256","id":1862}]}')
    sys.stdout.write('200'); sys.exit(0)
if '/releases?' in url:
    open(out, 'w').write('[{"tag_name":"winpkg-187","assets":[{"name":"wsbridge-rs-linux-x86_64","id":1871},{"name":"wsbridge-rs-linux-x86_64.sha256","id":1872}]},{"tag_name":"winpkg-186","assets":[{"name":"wsbridge-rs-linux-x86_64","id":1861},{"name":"wsbridge-rs-linux-x86_64.sha256","id":1862}]}]')
    sys.stdout.write('200'); sys.exit(0)
for aid, fname in (('1861', '186.bin'), ('1862', '186.sha'), ('1871', '187.bin'), ('1872', '187.sha')):
    if url.endswith('/releases/assets/' + aid):
        sys.stdout.write('302 https://dl.example/' + fname); sys.exit(0)
    if url == 'https://dl.example/' + fname:
        shutil.copy(os.path.join(gh_stub, fname), out); sys.exit(0)
sys.exit(22)
''')
        os.chmod(gh_curl, 0o755)
        root6 = os.path.join(tmp, 'root6')
        os.makedirs(root6)
        r = run('wsbridge', 'start',
                extra={'PATH': gh_stub + ':' + env['PATH'], 'GH_STUB': gh_stub,
                       'CHAOS_ROOT': root6, 'CHAOS_KIT_STATE': kit_state,
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        k = kv(r)
        clog = open(os.path.join(gh_stub, 'curl.log')).read() if os.path.exists(os.path.join(gh_stub, 'curl.log')) else '<no curl.log>'
        check(r.returncode == 0 and k.get('prebuilt_release') == 'winpkg-186' and k.get('prebuilt_sha256') == rel186_sha,
              'bare installed_release=186 must pick winpkg-186 over newer winpkg-187: ' + r.stdout + r.stderr + ' | curl.log: ' + clog)
        check(open(os.path.join(root6, 'bin', 'wsbridge-rs'), 'rb').read() == rel186_bin,
              'installed_release=186 binary must be from winpkg-186')
        check('release=winpkg-186\n' in open(os.path.join(root6, 'bin', 'wsbridge-rs.prebuilt')).read(),
              '.prebuilt must store normalized winpkg-186 tag')

        # 9b) prefixed format installed_release=winpkg-186 also works and normalizes cleanly
        with open(os.path.join(kit_state, 'state'), 'w') as f:
            f.write('installed_release=winpkg-186\n')
        root6b = os.path.join(tmp, 'root6b')
        os.makedirs(root6b)
        r = run('wsbridge', 'start',
                extra={'PATH': gh_stub + ':' + env['PATH'], 'GH_STUB': gh_stub,
                       'CHAOS_ROOT': root6b, 'CHAOS_KIT_STATE': kit_state,
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        check(r.returncode == 0 and kv(r).get('prebuilt_release') == 'winpkg-186',
              'prefixed installed_release=winpkg-186 must also work: ' + r.stdout + r.stderr)

        # 9c) unknown installed_release format must warn and keep existing binary, NOT silently pull winpkg-187
        with open(os.path.join(kit_state, 'state'), 'w') as f:
            f.write('installed_release=custom-weird\n')
        r = run('wsbridge', 'start',
                extra={'PATH': gh_stub + ':' + env['PATH'], 'GH_STUB': gh_stub,
                       'CHAOS_ROOT': root6, 'CHAOS_KIT_STATE': kit_state,
                       'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        check(r.returncode == 0 and 'unknown format' in r.stderr and 'keeping existing' in r.stderr,
              'unknown installed_release format must warn and keep existing binary: ' + r.stdout + r.stderr)
        check(open(os.path.join(root6, 'bin', 'wsbridge-rs'), 'rb').read() == rel186_bin,
              'unknown installed_release format must not replace existing binary with winpkg-187')

        # 10) chaos_update.sh updates clientservices-rs AFTER status=deployed (with incoming release);
        #     chaos_kit_update.sh syncs in-use Rust services on apply and rollback without failing updates
        cu_txt = open(os.path.join(HERE, 'chaos_update.sh'), encoding='utf-8').read()
        check('clientservices-impl rebuild' in cu_txt and 'the previous binary keeps running' in cu_txt,
              'chaos_update.sh must use prebuilt-first clientservices-impl rebuild and keep old binary on failure')
        check(cu_txt.index('status=deployed') < cu_txt.index('clientservices-impl rebuild'),
              'chaos_update.sh must update clientservices-rs AFTER the new version is installed (status=deployed)')
        ku_txt = open(os.path.join(HERE, 'chaos_kit_update.sh'), encoding='utf-8').read()
        check('sync_rust_services "$LATEST"' in ku_txt and 'sync_rust_services "$was"' in ku_txt,
              'chaos_kit_update.sh must sync in-use Rust services on apply and rollback')

        # 11) Linux kit layout (CHAOS_KIT_DIR / CHAOS_ROOT outside /opt/chaos): effective ExecStart of
        #     chaos-wsbridge.service must point to $KIT/bin/wsbridge-rs (via drop-in), bin dir must be 0755,
        #     and chaos-cloudflared.service effective EnvironmentFile must match CHAOS_CF_ENV.
        #     (Fails before O1305 drop-in fix because chaos-wsbridge.service hardcodes /opt/chaos/bin/wsbridge-rs.)
        def effective_unit_val(unit_dir, unit_name, key):
            vals = []
            paths = [os.path.join(unit_dir, unit_name + '.service')]
            ddir = os.path.join(unit_dir, unit_name + '.service.d')
            if os.path.isdir(ddir):
                for fn in sorted(os.listdir(ddir)):
                    if fn.endswith('.conf'):
                        paths.append(os.path.join(ddir, fn))
            for p in paths:
                if not os.path.isfile(p):
                    continue
                for line in open(p, encoding='utf-8'):
                    s = line.strip()
                    if s.startswith(key + '='):
                        v = s.split('=', 1)[1].strip()
                        if not v:
                            vals = []
                        else:
                            vals.append(v)
            return vals[-1] if vals else ''

        kit_root = os.path.join(tmp, 'opt-chaos-trial')
        kit_srv = os.path.join(kit_root, 'server')
        kit_sysd = os.path.join(tmp, 'kit-sysd')
        kit_cfenv = os.path.join(tmp, 'kit-etc', 'cloudflared.env')
        kit_cfstate = os.path.join(tmp, 'kit-cfstate')
        os.makedirs(kit_srv)
        with open(os.path.join(kit_srv, 'config.lua'), 'w') as f:
            f.write('ip = "203.0.113.5"\n')
        r = run('cf-tunnel-setup', 'play.example.org', stdin=token + '\n',
                extra={'CHAOS_KIT_DIR': kit_root, 'CHAOS_ROOT': kit_root, 'CHAOS_SERVER_DIR': kit_srv,
                       'CHAOS_SYSTEMD_DIR': kit_sysd, 'CHAOS_CF_ENV': kit_cfenv, 'CHAOS_CF_STATE': kit_cfstate,
                       'CHAOS_PREBUILT_DIR': pb_dir, 'CHAOS_CARGO_BIN': os.path.join(tmp, 'no-cargo')})
        check(r.returncode == 0 and kv(r).get('cf_tunnel') == 'active',
              'kit-layout cf-tunnel-setup failed: ' + r.stdout + r.stderr)
        expected_bin = os.path.join(kit_root, 'bin', 'wsbridge-rs')
        eff_exec = effective_unit_val(kit_sysd, 'chaos-wsbridge', 'ExecStart')
        check(eff_exec.split()[0] == expected_bin,
              'kit-layout chaos-wsbridge effective ExecStart mismatch: got %r, expected %r' % (eff_exec, expected_bin))
        check(os.path.isfile(expected_bin) and os.access(expected_bin, os.X_OK),
              'kit-layout wsbridge binary missing or not executable: ' + expected_bin)
        check((stat.S_IMODE(os.stat(os.path.dirname(expected_bin)).st_mode) & 0o755) == 0o755,
              'kit-layout bin dir must be traversable (0755) for User=chaos')
        eff_env = effective_unit_val(kit_sysd, 'chaos-cloudflared', 'EnvironmentFile')
        check(eff_env == kit_cfenv,
              'kit-layout chaos-cloudflared effective EnvironmentFile mismatch: got %r, expected %r' % (eff_env, kit_cfenv))


def test_site_cloudflare():
    """chaos-ctl.sh site-cloudflare (O1137): harden_vps.sh --site-cloudflare and nothing else of it, the status lines, the
    proxy seen by Cloudflare's own header, a web server that is not Apache refused, a failure told as one."""
    with tempfile.TemporaryDirectory() as tmp:
        stub, repo, ap = (os.path.join(tmp, x) for x in ('stub', 'repo', 'apache2'))
        for d in (stub, os.path.join(repo, 'tools', 'linux'), os.path.join(ap, 'conf-enabled')):
            os.makedirs(d)
        with open(os.path.join(stub, 'curl'), 'w') as f:
            f.write('#!/bin/sh\necho "curl $*" >> "$STUB/calls"\n[ "$EDGE" = down ] && exit 7\n'
                    'printf "HTTP/2 200\\r\\nserver: x\\r\\n"\n[ "$EDGE" = cf ] && printf "CF-RAY: 8a-GRU\\r\\n"\nexit 0\n')
        os.chmod(os.path.join(stub, 'curl'), 0o755)
        with open(os.path.join(repo, 'tools', 'linux', 'harden_vps.sh'), 'w') as f:
            f.write('echo "harden $*" >> "$STUB/calls"\n[ -z "$HARDEN_FAIL" ] || { echo "no ranges" >&2; exit 1; }\n'
                    'c="$CHAOS_APACHE_DIR/conf-enabled/chaos-cloudflare.conf"\n'
                    'if [ "$2" = on ]; then printf "RemoteIPHeader CF-Connecting-IP\\nRemoteIPTrustedProxy 192.0.2.0/24\\n'
                    'RemoteIPTrustedProxy 2001:db8::/32\\n" > "$c"; else rm -f "$c"; fi\n')
        senv = os.path.join(tmp, 'site.env')
        with open(senv, 'w') as f:
            f.write('CHAOS_SITE_URL=https://www.example.org            # the address\nCHAOS_SMTP_PASSWORD=never-printed\n')
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_REPO=repo,
                   CHAOS_SERVER_DIR=tmp, CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_SITE_ENV=senv, CHAOS_APACHE_DIR=ap,
                   CHAOS_NGINX_DIR=os.path.join(tmp, 'nginx'), CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'))
        for k in ('SUDO_USER', 'EDGE', 'HARDEN_FAIL'):
            env.pop(k, None)

        def run(*args, **extra):
            r = subprocess.run(['bash', SCRIPT, 'site-cloudflare'] + list(args), env=dict(env, **extra), capture_output=True,
                               text=True, timeout=60)
            check('never-printed' not in r.stdout + r.stderr, 'site-cloudflare: no secret of site.env in the output')
            return r, dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line)

        def hardens():
            c = os.path.join(stub, 'calls')
            return [x.strip() for x in open(c) if x.startswith('harden')] if os.path.exists(c) else []

        r, k = run()
        check(r.returncode == 0 and k == {'web': 'apache', 'setting': 'off', 'host': 'www.example.org', 'proxied': 'no'},
              'site-cloudflare status: %r %s' % (k, r.stderr))
        check(not hardens(), 'site-cloudflare status changes nothing')
        r, k = run('on', EDGE='cf')
        check(r.returncode == 0 and k.get('setting') == 'on' and k.get('ranges') == '2' and k.get('proxied') == 'yes',
              'site-cloudflare on: %r %s' % (k, r.stderr))
        check(hardens() == ['harden --site-cloudflare on'], 'site-cloudflare on: only that step: %r' % hardens())
        check(run('status', EDGE='down')[1].get('proxied') == 'no answer', 'site-cloudflare status: a site that does not answer')
        r, k = run('off', HARDEN_FAIL='1')
        check(r.returncode != 0 and 'setting' not in k, 'site-cloudflare: a failure is an error')
        r, k = run('off')
        check(r.returncode == 0 and k.get('setting') == 'off', 'site-cloudflare off: %r' % k)
        for bad in (('go',), ('on', 'x')):
            check(run(*bad)[0].returncode != 0, 'site-cloudflare refuses %r' % (bad,))
        n = len(hardens())
        os.rename(ap, os.path.join(tmp, 'nginx'))
        r, k = run('on')
        check(r.returncode != 0 and 'nginx' in r.stderr and len(hardens()) == n, 'site-cloudflare on nginx is refused: ' + r.stderr)
        check(run()[1].get('web') == 'nginx', 'site-cloudflare status names nginx')


def test_r2():
    """chaos-ctl.sh r2-set / r2-status / r2-push / r2-off (O1138): the door to r2_downloads.py: the key only on stdin, the
    download folder and the settings file handed over, no push beside an update; what it does: r2_downloads_test.py."""
    with tempfile.TemporaryDirectory() as tmp:
        repo, dl, kst = (os.path.join(tmp, x) for x in ('repo', 'dl', 'kst'))
        for d in (os.path.join(repo, 'server', 'deploy'), dl, kst):
            os.makedirs(d)
        with open(os.path.join(repo, 'server', 'deploy', 'r2_downloads.py'), 'w') as f:
            f.write('import sys\nprint("args=" + " ".join(sys.argv[1:]))\nprint("stdin=%d" % len(sys.stdin.read()))\n'
                    'sys.exit(1 if "bad" in sys.argv else 0)\n')
        env = dict(os.environ, CHAOS_CTL_NO_SUDO='1', CHAOS_REPO=repo, CHAOS_SERVER_DIR=tmp, CHAOS_DL_DIR=dl, CHAOS_KIT_STATE=kst,
                   CHAOS_ENV=os.path.join(tmp, 'none.env'), CHAOS_R2_ENV=os.path.join(tmp, 'r2.env'),
                   CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_SITE_DIR=os.path.join(tmp, 'www'), CHAOS_SITE_ENV=os.path.join(tmp, 'site.env'))
        env.pop('SUDO_USER', None)
        env.pop('CHAOS_UPDATE_URL', None)
        run = lambda *a, stdin='': subprocess.run(['bash', SCRIPT] + list(a), env=env, input=stdin, capture_output=True, text=True, timeout=60)
        base = 'args=--env %s/r2.env --dl %s --live %s/www/updates/live ' % (tmp, dl, tmp)
        r = run('r2-set', 'acc', 'bucket', 'dl.example.org', stdin='key secret\n')
        check(r.returncode == 0 and base + 'set -- acc bucket dl.example.org\nstdin=11\n' == r.stdout, 'r2-set: ' + r.stdout + r.stderr)
        check(run('r2-set', 'acc', 'bucket', 'bad').returncode != 0, 'r2-set: a failure is an error')
        for sub in ('status', 'push', 'off'):
            r = run('r2-' + sub)
            check(r.returncode == 0 and r.stdout.startswith(base + sub + '\n'), 'r2-%s: %s' % (sub, r.stdout + r.stderr))
            check(run('r2-' + sub, 'x').returncode != 0, 'r2-%s takes no arguments' % sub)
        check(run('r2-set', 'acc').returncode != 0, 'r2-set wants three words')
        import fcntl
        with open(os.path.join(kst, '.lock'), 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            r = run('r2-push')
            check(r.returncode != 0 and 'update-running' in r.stderr and run('r2-status').returncode == 0, 'r2-push waits for no update: ' + r.stderr)
        # the client update (O1139): the site's own address, and never beside a publish
        check(run('r2-game-push').returncode != 0, 'r2-game-push without a site')
        os.makedirs(os.path.join(tmp, 'www', 'updates'))
        with open(os.path.join(tmp, 'site.env'), 'w') as f:
            f.write('CHAOS_SITE_URL="https://www.example.org/"\n')
        r = run('r2-game-push')
        check(r.returncode == 0 and r.stdout.startswith(base + '--url https://www.example.org/updates/live/manifest.json game-push\n'),
              'r2-game-push: ' + r.stdout + r.stderr)
        r = run('r2-game-off')
        check(r.returncode == 0 and r.stdout.startswith(base + 'game-off\n'), 'r2-game-off: ' + r.stdout + r.stderr)
        with open(os.path.join(tmp, 'www', 'updates', '.publish.lock'), 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            r = run('r2-game-push')
            check(r.returncode != 0 and 'publish-running' in r.stderr, 'r2-game-push beside a publish: ' + r.stderr)


def test_oauth():
    """oauth-status | oauth-set | oauth-test (login with Google or Discord, O903)"""
    gid = '123456789012-abcdefghijklmnop.apps.googleusercontent.com'
    gsec = 'GOCSPX-abcdefghijklmnopqrstuv'
    did = '112233445566778899'
    dsec = 'abcdefghijklmnopqrstuvwxyz012345'
    secrets = (gsec, dsec)
    curl = """#!/usr/bin/env bash
echo "curl $*" >> "$STUB/calls"
in=""
case " $* " in *" -K - "*) in=$(cat) ;; esac
printf '%s\\n--\\n' "$in" >> "$STUB/curl.stdin"
out=""
args="$*"
while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done
case "$in" in
  *googleapis*) [ -n "$out" ] && printf '{"error":"%s"}' "${STUB_G:-invalid_grant}" > "$out"; printf 400 ;;
  *discord.com*) [ -n "$out" ] && printf '{"error":"%s"}' "${STUB_D:-invalid_grant}" > "$out"; printf 400 ;;
  *) case "$args" in *a=providers*) printf '%s' "$STUB_SITE" ;; esac ;;
esac
"""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        site = os.path.join(tmp, 'site')
        os.makedirs(stub)
        os.makedirs(os.path.join(site, 'plugins', 'chaos'))
        p = os.path.join(stub, 'curl')
        with open(p, 'w') as f:
            f.write(curl)
        os.chmod(p, 0o755)
        site_env = os.path.join(tmp, 'site.env')
        with open(site_env, 'w') as f:
            f.write('CHAOS_SITE_URL=https://example.org/\n')
        oenv = os.path.join(tmp, 'etc', 'oauth.env')
        user = subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip()
        group = subprocess.run(['id', '-gn'], capture_output=True, text=True).stdout.strip()
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1',
                   CHAOS_SERVER_DIR=os.path.join(tmp, 'server'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'),
                   CHAOS_REPO=os.path.join(tmp, 'repo'), CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'),
                   CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'), CHAOS_LOG=os.path.join(tmp, 'no.log'),
                   CHAOS_OAUTH_ENV=oenv, CHAOS_OAUTH_USER=user, CHAOS_OAUTH_GROUP=group,
                   CHAOS_SITE_ENV=site_env, CHAOS_SITE_DIR=site,
                   STUB_SITE='{"ok":true,"providers":[{"key":"google","name":"Google"},{"key":"discord","name":"Discord"}]}')
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR', 'CHAOS_DB_SOCKET', 'CHAOS_BACKUP_DIR'):
            env.pop(k, None)
        seen = []

        def run(*args, stdin=None, extra=None):
            r = subprocess.run(['bash', SCRIPT] + list(args), env=dict(env, **(extra or {})), input=stdin,
                               capture_output=True, text=True)
            seen.append(r.stdout + r.stderr)
            return r

        def kv(out):
            return dict(l.split('=', 1) for l in out.splitlines() if '=' in l)

        def text():
            return open(oenv).read()

        # nothing saved yet
        r = run('oauth-status')
        k = kv(r.stdout)
        check(r.returncode == 0 and k.get('google') == 'off' and k.get('discord') == 'off' and k.get('env_file') == 'missing',
              'oauth-status empty: ' + r.stdout + r.stderr)
        check(k.get('redirect_uri') == 'https://example.org/chaos_oauth.php' and k.get('google_origin') == 'https://example.org',
              'oauth-status: the one redirect URI from the site settings: ' + r.stdout)
        check(k.get('site_installed') == 'no', 'oauth-status: the site files are not there')
        r = run('oauth-test')
        check(r.returncode != 0, 'oauth-test without a settings file fails')

        # refusals: nothing is written
        for prov, bad in (('google', 'evil.example.com ' + gsec), ('google', gid + ' short'), ('google', gid),
                          ('discord', '12345 ' + dsec), ('discord', did + ' bad$(id)secretxxxxxxxxxxxxxx'),
                          ('discord', did + ' ' + dsec + ' extra'), ('google', gid + '\n' + gsec + '\nCHAOS_X=1'),
                          ('site', 'http://example.org'), ('site', 'https://example.org/?a=1')):
            r = run('oauth-set', prov, stdin=bad + '\n')
            check(r.returncode != 0, 'oauth-set refuses %s %r' % (prov, bad))
            check(not os.path.exists(oenv), 'oauth-set: a refused value writes nothing: %r' % bad)
            check(gsec not in r.stdout + r.stderr and dsec not in r.stdout + r.stderr, 'oauth-set: no secret echoed')
        for bad in ('facebook', 'x;id', ''):
            check(run('oauth-set', bad, stdin=gid + ' ' + gsec + '\n').returncode != 0, 'oauth-set refuses the provider %r' % bad)
        check(run('oauth-set', 'google', gid).returncode != 0 and not os.path.exists(oenv), 'oauth-set: a value on the command line is no input')

        # saves: one line, then two lines
        r = run('oauth-set', 'google', stdin=gid + ' ' + gsec + '\n')
        check(r.returncode == 0 and 'google saved' in r.stdout and 'created' in r.stdout, 'oauth-set google: ' + r.stdout + r.stderr)
        check(stat.S_IMODE(os.stat(oenv).st_mode) == 0o640, 'oauth.env is mode 640: %o' % os.stat(oenv).st_mode)
        check('CHAOS_OAUTH_GOOGLE_CLIENT_ID=' + gid + '\n' in text() and 'CHAOS_OAUTH_GOOGLE_CLIENT_SECRET=' + gsec + '\n' in text(),
              'oauth-set google: both lines written')
        r = run('oauth-set', 'discord', stdin=did + '\n' + dsec + '\n')
        check(r.returncode == 0 and 'discord saved' in r.stdout, 'oauth-set discord on two lines: ' + r.stdout + r.stderr)
        r = run('oauth-set', 'google', stdin=gid + ' ' + gsec + '\n')
        check(text().count('CHAOS_OAUTH_GOOGLE_CLIENT_ID=') == 1, 'oauth-set again replaces the line in place')
        r = run('oauth-set', 'site', stdin='https://www.example.org/\n')
        check(r.returncode == 0 and 'CHAOS_OAUTH_SITE_URL=https://www.example.org\n' in text(), 'oauth-set site: ' + r.stdout + r.stderr)

        open(os.path.join(site, 'chaos_oauth.php'), 'w').close()
        open(os.path.join(site, 'plugins', 'chaos', 'oauth_lib.php'), 'w').close()
        r = run('oauth-status')
        k = kv(r.stdout)
        check(k.get('google') == 'on' and k.get('discord') == 'on' and k.get('set_google_secret') == 'yes'
              and k.get('set_discord_id') == 'yes', 'oauth-status after the saves: ' + r.stdout)
        check(k.get('redirect_uri') == 'https://www.example.org/chaos_oauth.php', 'oauth-status: the saved site address wins')
        check(k.get('env_file') == '640 %s:%s' % (user, group) and k.get('env_ok') == 'yes', 'oauth-status: env file')
        check(k.get('site_installed') == 'yes', 'oauth-status: the site files are there')

        # test: invalid_grant = ok; the secret only on curl's stdin
        r = run('oauth-test')
        k = kv(r.stdout)
        check(r.returncode == 0 and k.get('google', '').endswith(' ok (the id and the secret are known)')
              and k.get('discord', '').startswith('400 ok') and k.get('site') == 'ok providers=google,discord',
              'oauth-test ok: ' + r.stdout + r.stderr)
        calls = open(os.path.join(stub, 'calls')).read()
        cin = open(os.path.join(stub, 'curl.stdin')).read()
        check(not any(s in calls for s in secrets) and gid not in calls, 'oauth-test: no key on a command line')
        check('client_secret=' + gsec in cin and 'client_secret=' + dsec in cin
              and 'redirect_uri=https://www.example.org/chaos_oauth.php' in cin, 'oauth-test: the keys went to curl on stdin')
        r = run('oauth-test', extra={'STUB_D': 'invalid_client'})
        check(r.returncode != 0 and 'discord=400 fail invalid_client' in r.stdout, 'oauth-test: a wrong secret fails: ' + r.stdout)
        r = run('oauth-test', extra={'STUB_SITE': '{"ok":true,"providers":[{"key":"google"}]}'})
        check(r.returncode != 0 and 'site=fail providers=google' in r.stdout, 'oauth-test: the site must list every provider with keys')

        # an empty line empties a provider
        r = run('oauth-set', 'discord', stdin='\n')
        check(r.returncode == 0 and 'discord emptied' in r.stdout and 'CHAOS_OAUTH_DISCORD_CLIENT_ID=\n' in text(),
              'oauth-set discord empty: ' + r.stdout + r.stderr)
        check(kv(run('oauth-status').stdout).get('discord') == 'off', 'an emptied provider is off')
        for out in seen:
            check(not any(s in out for s in secrets), 'no secret in any output')


def test_failsafe():
    """chaos-ctl.sh failsafe-status / failsafe-set / failsafe-install (O830): the status lines of chaos_failsafe.py with
    the paths of the settings, set writes one line (refusals write nothing), install copies the watchdog unit and timer and
    the database drop-in only when they differ, reloads systemd only then, enables the timer, and restarts nothing"""
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, 'stub')
        server = os.path.join(tmp, 'server')
        repo = os.path.join(tmp, 'repo')
        sysd = os.path.join(tmp, 'systemd')
        os.makedirs(stub)
        os.makedirs(os.path.join(server, 'data'))
        os.makedirs(os.path.join(repo, 'server', 'tools'))
        os.makedirs(os.path.join(repo, 'server', 'deploy'))
        os.makedirs(sysd)
        for n in ('chaos_failsafe.py', 'chaos_health.py', 'chaos_timezone.py', 'chaos_watchdog.py'):
            shutil.copy(os.path.join(HERE, '..', 'tools', n), os.path.join(repo, 'server', 'tools', n))
        for n in ('chaos-watchdog.service', 'chaos-watchdog.timer', 'chaos-db-failsafe.conf'):
            shutil.copy(os.path.join(HERE, n), os.path.join(repo, 'server', 'deploy', n))
        with open(os.path.join(stub, 'systemctl'), 'w') as f:
            f.write(SYSTEMCTL)
        os.chmod(os.path.join(stub, 'systemctl'), 0o755)
        logs = os.path.join(tmp, 'logs')
        os.makedirs(os.path.join(logs, 'crashes'))
        for i in range(3):
            stamp = time.strftime('crash-%Y%m%d-%H%M%S.log', time.localtime(time.time() - 60 * i))
            open(os.path.join(logs, 'crashes', stamp), 'w').close()
        conf = os.path.join(tmp, 'etc', 'failsafe.conf')
        deploy = os.path.join(tmp, 'deploy-state')
        with open(deploy, 'w') as f:
            f.write('previous=abc\nstatus=deployed\ntime=%s\n'
                    % time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time() - 600)))
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'], STUB=stub, CHAOS_CTL_NO_SUDO='1', CHAOS_SERVER_DIR=server,
                   CHAOS_REPO=repo, CHAOS_CTL_CONF=os.path.join(tmp, 'none.conf'), CHAOS_PID_FILE=os.path.join(tmp, 'no.pid'),
                   CHAOS_LOG=os.path.join(logs, 'server.log'), CHAOS_ENV=os.path.join(tmp, 'chaos.env'), CHAOS_SYSTEMD_DIR=sysd,
                   CHAOS_FAILSAFE_CONF=conf, CHAOS_WATCHDOG_STATE=os.path.join(tmp, 'watchdog.json'),
                   CHAOS_DEPLOY_STATE=deploy, CHAOS_BACKUP_DIR=os.path.join(tmp, 'backups'))
        for k in ('SUDO_USER', 'CHAOS_UNIT', 'CHAOS_ROOT', 'CHAOS_KIT_DIR'):
            env.pop(k, None)
        with open(os.path.join(tmp, 'watchdog.json'), 'w') as f:
            json.dump({'misses': 0, 'held_for_db': True, 'last_run': '2026-12-01 12:00:00',
                       'actions': [['2026-12-01 11:59:00', 'chaos-wsbridge estava failed: reiniciado']]}, f)

        def run(*args):
            return subprocess.run(['bash', SCRIPT] + list(args), env=env, capture_output=True, text=True, timeout=60)

        def kv(r):
            return dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)

        def calls():
            p = os.path.join(stub, 'calls')
            return open(p).read() if os.path.exists(p) else ''

        r = run('failsafe-status')
        k = kv(r)
        check(r.returncode == 0 and k.get('autoRollback') == 'on' and k.get('db') == 'on' and k.get('crashes_window') == '3'
              and k.get('update_recent') == 'yes' and k.get('held_for_db') == 'yes' and k.get('actions') == '1'
              and 'chaos-wsbridge' in k.get('action_1', '') and k.get('last_run') == '2026-12-01 12:00:00',
              'failsafe-status: the lines: %r %s' % (k, r.stderr))
        check(run('failsafe-status', 'x').returncode != 0, 'failsafe-status takes no arguments')
        r = run('failsafe-set', 'autoRollback', 'off')
        check(r.returncode == 0 and 'autoRollback=off' in open(conf).read(), 'failsafe-set autoRollback off: ' + r.stdout + r.stderr)
        check(kv(run('failsafe-status')).get('autoRollback') == 'off', 'failsafe-status reads the setting back')
        before = open(conf).read()
        for bad in (('autoRollback', 'yes'), ('autoRollback',), ('rm', 'on'), ('autoRollback', 'on;id'),
                    ('crashLoopCount', '1'), ('autoRollback', 'on', 'x'), ('$(id)', 'on')):
            check(run('failsafe-set', *bad).returncode != 0, 'failsafe-set refuses %r' % (bad,))
        check(open(conf).read() == before, 'a refused failsafe-set writes nothing')
        check('restart' not in calls() and ' stop' not in calls(), 'status and set restart nothing')
        # install: twice; the second changes nothing
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('failsafe-install')
        k = kv(r)
        check(r.returncode == 0 and k.get('changed') == 'yes' and k.get('database_units') == 'mariadb mysql',
              'failsafe-install: %r %s' % (k, r.stderr))
        for rel in ('chaos-watchdog.service', 'chaos-watchdog.timer', 'mariadb.service.d/chaos-failsafe.conf',
                    'mysql.service.d/chaos-failsafe.conf'):
            p = os.path.join(sysd, rel)
            check(os.path.isfile(p) and stat.S_IMODE(os.stat(p).st_mode) == 0o644, 'failsafe-install wrote ' + rel)
        check(open(os.path.join(sysd, 'mariadb.service.d', 'chaos-failsafe.conf')).read()
              == open(os.path.join(HERE, 'chaos-db-failsafe.conf')).read(), 'the drop-in is the repository file')
        c = calls()
        check('systemctl daemon-reload' in c and 'systemctl enable --now chaos-watchdog.timer' in c, 'reload and timer: ' + c)
        check(not re.search(r'systemctl (restart|stop|start) ', c), 'failsafe-install restarts nothing: ' + c)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('failsafe-install')
        check(r.returncode == 0 and kv(r).get('changed') == 'no' and 'installed=' not in r.stdout
              and 'daemon-reload' not in calls() and 'enable --now chaos-watchdog.timer' in calls(),
              'failsafe-install again: nothing copied, no reload, the timer still enabled: ' + r.stdout)
        check(run('failsafe-install', 'x').returncode != 0, 'failsafe-install takes no arguments')
        check(not os.path.exists(os.path.join(sysd, 'chaos-watchdog.service.d')) and 'kit_paths' not in run('failsafe-status').stdout,
              'without a kit there is no drop-in for the watchdog')
        # the Linux kit: the watchdog gets the kit's folders, its env file and the state of chaos_kit_update.sh
        kit = os.path.join(tmp, 'kit')
        os.makedirs(os.path.join(kit, 'server', 'data'))
        os.makedirs(os.path.join(kit, 'crashes'))
        with open(os.path.join(kit, 'crashes', 'crashes.log'), 'w') as f:
            for i in range(4):
                f.write(time.strftime('%Y-%m-%d %H:%M:%S exit code 139\n', time.localtime(time.time() - 60 * i)))
        kstate = os.path.join(tmp, 'kit-state')
        os.makedirs(kstate)
        with open(os.path.join(kstate, 'state'), 'w') as f:
            f.write('status=ok\nprev_commit=abc\ninstalled_at=%s\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
        for k in ('CHAOS_SERVER_DIR', 'CHAOS_ENV', 'CHAOS_LOG', 'CHAOS_DEPLOY_STATE'):
            env.pop(k)
        env.update(CHAOS_KIT_DIR=kit, CHAOS_KIT_STATE=kstate)
        k = kv(run('failsafe-status'))
        check(k.get('kit') == kit and k.get('crashes_window') == '4' and k.get('update_recent') == 'yes' and k.get('kit_paths') == 'missing',
              'failsafe-status on the kit: %r' % k)
        open(os.path.join(stub, 'calls'), 'w').close()
        r = run('failsafe-install')
        drop = os.path.join(sysd, 'chaos-watchdog.service.d', 'chaos-kit.conf')
        text = open(drop).read() if os.path.exists(drop) else ''
        check(r.returncode == 0 and kv(r).get('changed') == 'yes' and 'daemon-reload' in calls()
              and 'EnvironmentFile=-%s/chaos.env\n' % kit in text and '\nExecStart=\nExecStart=/usr/bin/python3 -I ' in text,
              'failsafe-install on the kit writes the drop-in: ' + text + r.stderr)
        args = text.split('\nExecStart=/usr/bin/python3 -I ')[-1].splitlines()[0].split()
        opt = dict(zip(args[1::2], args[2::2]))
        check(args[0] == repo + '/server/tools/chaos_watchdog.py' and '--kit' not in opt and opt.get('--server') == kit + '/server'
              and '\nEnvironment=CHAOS_FAILSAFE_KIT=%s CHAOS_FAILSAFE_UPDATE_STATE=%s/state\n' % (kit, kstate) in text and opt.get('--repo') == repo and opt.get('--unit') == 'chaos-server',
              'the drop-in has the kit\'s paths: %r' % args)
        r2 = subprocess.run([sys.executable, '-I'] + args + ['--dry-run', '--state', os.path.join(tmp, 'w.json'), '--log', os.path.join(tmp, 'wl', 'crashes', 'w.log'),
                                                             '--conf', conf], env=env, capture_output=True, text=True, timeout=60)
        check(r2.returncode == 0 and os.path.isdir(os.path.join(tmp, 'wl', 'crashes')) and 'usage:' not in r2.stdout and 'failed' not in r2.stdout, 'the watchdog takes that line: ' + r2.stdout + r2.stderr)
        r = run('failsafe-install')
        check(r.returncode == 0 and kv(r).get('changed') == 'no' and kv(run('failsafe-status')).get('kit_paths') == 'installed',
              'failsafe-install on the kit again: nothing changed: ' + r.stdout)
        hold = os.path.join(os.path.dirname(env['CHAOS_WATCHDOG_STATE']), 'failsafe.hold') if env.get('CHAOS_WATCHDOG_STATE') else ''
        r = run('stop')
        check(bool(hold) and os.path.exists(hold), 'a stop holds the failsafe: %r %s%s' % (hold, r.stdout, r.stderr))
        # the kit gone from the settings: the drop-in goes too
        del env['CHAOS_KIT_DIR']
        env.update(CHAOS_SERVER_DIR=server)
        r = run('failsafe-install')
        check(r.returncode == 0 and kv(r).get('changed') == 'yes' and not os.path.exists(drop), 'no kit any more: the drop-in is removed')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
