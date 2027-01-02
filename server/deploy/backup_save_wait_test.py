#!/usr/bin/env python3
"""Test of the save wait of server/tools/backup.sh (--save-pid with --save-log): the wait ends when the engine prints
"> Saved in steps:" after the signal (not after the fixed --save-wait), a line from before the signal does not count,
without the line the wait is the whole --save-wait, and without --save-log it is the fixed wait as before.

usage: python3 -I server/deploy/backup_save_wait_test.py"""
import gzip
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKUP = os.path.join(os.path.dirname(HERE), 'tools', 'backup.sh')
FAILS = []


def check(cond, what, out=''):
    if not cond:
        FAILS.append(what)
        print('FAIL: ' + what)
        if out:
            print(out[-1500:])


# a stand-in engine: on SIGUSR1 it prints the save line after DELAY seconds (DELAY < 0: never)
ENGINE = r'''#!/usr/bin/env bash
log=$1; delay=$2
trap 'if [ "$delay" != never ]; then ( sleep "$delay"; echo "> Saved in steps: 3 players (0 logged out before, 0 failed)" >> "$log" ) & fi' USR1
echo ready > "$log.ready"
while :; do sleep 0.1; done
'''
DUMP = '#!/usr/bin/env bash\necho "-- Dump completed on now"\n'


def run(tmp, delay, wait, with_log=True, stale_line=False):
    log = os.path.join(tmp, 'server.log')
    open(log, 'w').write('> Saved in steps: 1 players (an old save)\n' if stale_line else 'booted\n')
    for f in (log + '.ready',):
        if os.path.exists(f):
            os.remove(f)
    eng_path = os.path.join(tmp, 'engine.sh')
    eng = subprocess.Popen(['bash', eng_path, log, delay], start_new_session=True)
    try:
        for _ in range(100):
            if os.path.exists(log + '.ready'):
                break
            time.sleep(0.05)
        env = dict(os.environ, PATH=os.path.join(tmp, 'bin') + os.pathsep + os.environ['PATH'], CHAOS_DB_NAME='chaos',
                   CHAOS_BACKUP_DIR=os.path.join(tmp, 'bk'))
        cmd = ['bash', BACKUP, '--save-pid', str(eng.pid), '--save-wait', str(wait), '--no-data']
        if with_log:
            cmd += ['--save-log', log]
        t0 = time.time()
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        return r.returncode, time.time() - t0, r.stdout + r.stderr
    finally:
        eng.send_signal(signal.SIGTERM)
        eng.wait()


def check_safety(tmp):
    """O1335 safety tests (every case fails before O1335):
    1) Process without SIGUSR1 handler (SigCgt bit 0): backup skips signal, process stays alive, dump succeeds.
    2) Wrong --save-exe, too-young --save-min-uptime, or missing 'Server Online': skips signal, dumps safely.
    3) Free-space reserve = max(5 GiB, 10% volume, 3x newest intact copy): blocks preflight and mid-stream without
       leaving .partial or touching existing backups.
    4) Retention: newer corrupt DB dump or data archive warns and never deletes the last older intact copy."""
    base_env = dict(os.environ, PATH=os.path.join(tmp, 'bin') + os.pathsep + os.environ['PATH'],
                    CHAOS_DB_NAME='chaos')

    # 1) Process WITHOUT SIGUSR1 handler (sleep ignores nothing -> SIGUSR1 would kill it if sent!)
    bk1 = Path(tmp) / 'sigcgt'
    sleeper = subprocess.Popen(['sleep', '60'], start_new_session=True)
    try:
        r = subprocess.run(['bash', BACKUP, '--dir', str(bk1), '--save-pid', str(sleeper.pid),
                            '--save-wait', '2', '--no-data'],
                           env=base_env, capture_output=True, text=True, timeout=30)
        alive = sleeper.poll() is None
        check(r.returncode == 0 and alive and 'does not catch SIGUSR1' in (r.stdout + r.stderr),
              'process without SIGUSR1 handler stays alive and dump proceeds without signal',
              r.stdout + r.stderr)
    finally:
        if sleeper.poll() is None:
            sleeper.terminate()
            sleeper.wait()

    # 2) Process WITH SIGUSR1 handler but wrong --save-exe / uptime < min / missing Server Online -> skips signal
    eng_path = os.path.join(tmp, 'engine.sh')
    log2 = os.path.join(tmp, 'srv2.log')
    open(log2, 'w').write('starting up...\n')
    eng = subprocess.Popen(['bash', eng_path, log2, '0'], start_new_session=True)
    try:
        for _ in range(100):
            if os.path.exists(log2 + '.ready'):
                break
            time.sleep(0.05)
        # Wrong exe
        r = subprocess.run(['bash', BACKUP, '--dir', str(Path(tmp) / 'exe_mismatch'),
                            '--save-pid', str(eng.pid), '--save-exe', '/nonexistent/tfs',
                            '--save-min-uptime', '0', '--save-log', log2, '--save-wait', '2', '--no-data'],
                           env=base_env, capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and 'exe' in (r.stdout + r.stderr) and 'dumping without save' in (r.stdout + r.stderr),
              'mismatched --save-exe skips SIGUSR1 and dumps safely', r.stdout + r.stderr)
        # Min uptime too high
        r = subprocess.run(['bash', BACKUP, '--dir', str(Path(tmp) / 'young_proc'),
                            '--save-pid', str(eng.pid), '--save-min-uptime', '999999',
                            '--save-log', log2, '--save-wait', '2', '--no-data'],
                           env=base_env, capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and 'uptime' in (r.stdout + r.stderr) and 'dumping without save' in (r.stdout + r.stderr),
              'process younger than --save-min-uptime skips SIGUSR1 and dumps safely', r.stdout + r.stderr)
        # Matching exe (real bash), 0 min uptime, but no "Server Online" in log
        real_bash = os.path.realpath(f'/proc/{eng.pid}/exe')
        r = subprocess.run(['bash', BACKUP, '--dir', str(Path(tmp) / 'not_online'),
                            '--save-pid', str(eng.pid), '--save-exe', real_bash,
                            '--save-min-uptime', '0', '--save-log', log2, '--save-wait', '2', '--no-data'],
                           env=base_env, capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and 'Server Online' in (r.stdout + r.stderr) and 'dumping without save' in (r.stdout + r.stderr),
              'missing Server Online in log skips SIGUSR1 and dumps safely', r.stdout + r.stderr)
    finally:
        eng.send_signal(signal.SIGTERM)
        eng.wait()

    # 3) Disk reserve: max(5 GiB, 10% volume, 3x newest intact copy)
    gib = 1024 * 1024 * 1024
    bk_disk = Path(tmp) / 'disk_guard'
    # 3a) 4 GiB free on 20 GiB volume (< 5 GiB floor) -> blocked
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_disk), '--no-data'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{20 * gib}:{4 * gib}'),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and 'insufficient free space' in r.stderr and not list((bk_disk / 'db').glob('*')),
          'disk reserve blocks when free < 5 GiB', r.stderr)
    # 3b) 8 GiB free on 100 GiB volume (< 10% = 10 GiB) -> blocked
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_disk), '--no-data'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{8 * gib}'),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and 'insufficient free space' in r.stderr and not list((bk_disk / 'db').glob('*')),
          'disk reserve blocks when free < 10% of volume', r.stderr)
    # 3c) 25 GiB free on 100 GiB volume (> 5 GiB and > 10%), but 3x last copy = 30 GiB -> blocked!
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_disk), '--no-data'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{25 * gib}',
                                CHAOS_BACKUP_SIM_LAST_BYTES=str(10 * gib)),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and 'insufficient free space' in r.stderr and not list((bk_disk / 'db').glob('*')),
          'disk reserve blocks when free < 3x newest intact copy', r.stderr)
    # 3d) Mid-stream exhaustion: free == 5 GiB + 5 B -> aborts mid-write and removes .partial
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_disk), '--no-data'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{20 * gib}:{5 * gib + 5}'),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and 'insufficient free space' in r.stderr and not list((bk_disk / 'db').glob('*.partial')),
          'mid-stream disk exhaustion aborts and removes .partial file', r.stderr)

    # 4) Retention: newer corrupt DB dump and newer corrupt data archive must NEVER delete older intact copies
    bk_ret = Path(tmp) / 'retention'
    (bk_ret / 'db').mkdir(parents=True, exist_ok=True)
    (bk_ret / 'data').mkdir(parents=True, exist_ok=True)
    good_db = bk_ret / 'db' / 'chaos-db-chaos-20000101-000000.sql.gz'
    bad_db = bk_ret / 'db' / 'chaos-db-chaos-20000102-000000.sql.gz'
    with gzip.open(good_db, 'wb') as gz:
        gz.write(b'-- header\nSELECT 1;\n-- Dump completed on 2000-01-01\n')
    bad_db.write_bytes(b'corrupt db dump')
    good_data = bk_ret / 'data' / 'chaos-data-20000101-000000.tar.gz'
    bad_data = bk_ret / 'data' / 'chaos-data-20000102-000000.tar.gz'
    with tarfile.open(good_data, 'w:gz') as archive:
        archive.add(Path(tmp) / 'engine.sh', arcname='config.lua')
        data_entry = tarfile.TarInfo('data')
        data_entry.type = tarfile.DIRTYPE
        archive.addfile(data_entry)
    bad_data.write_bytes(b'corrupt data archive')
    for path, age in ((good_db, 40), (bad_db, 39), (good_data, 40), (bad_data, 39)):
        mt = time.time() - age * 86400
        os.utime(path, (mt, mt))
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_ret), '--no-data', '--keep-days', '14'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{50 * gib}'),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode == 0 and good_data.is_file() and 'corrupt' in (r.stdout + r.stderr).lower(),
          'retention keeps last intact data archive when newer archive is corrupt and warns',
          r.stdout + r.stderr)
    # Also test: with --no-data and NO new data archive written, good_data stays even though it is 40 days old!
    check(good_data.is_file(), 'older intact data archive is never pruned without a newer intact copy')

    # 5) Without pidfd API, backup.sh must NEVER fall back to numeric os.kill(pid, SIGUSR1)
    nopidfd_bin = Path(tmp) / 'bin_nopidfd'
    nopidfd_bin.mkdir(parents=True, exist_ok=True)
    for name in ('mysqldump', 'mariadb-dump'):
        shutil.copy2(Path(tmp) / 'bin' / name, nopidfd_bin / name)
    py_wrapper = nopidfd_bin / 'python3'
    py_wrapper.write_text(
        f'#!{sys.executable}\n'
        'import os, signal, sys\n'
        'args = sys.argv[1:]\n'
        'if args and args[0] == "-I":\n'
        '    args = args[1:]\n'
        'if hasattr(os, "pidfd_open"):\n'
        '    delattr(os, "pidfd_open")\n'
        'if hasattr(signal, "pidfd_send_signal"):\n'
        '    delattr(signal, "pidfd_send_signal")\n'
        'if args and args[0] == "-c":\n'
        '    code = args[1]\n'
        '    sys.argv = ["-c"] + args[2:]\n'
        'elif args and args[0] == "-":\n'
        '    code = sys.stdin.read()\n'
        '    sys.argv = ["-"] + args[1:]\n'
        'else:\n'
        '    os.execv(sys.executable, [sys.executable] + sys.argv[1:])\n'
        'exec(compile(code, "<wrapped>", "exec"), {"__name__": "__main__"})\n',
        encoding='utf-8',
    )
    os.chmod(py_wrapper, 0o755)
    log5 = Path(tmp) / 'srv5.log'
    log5.write_text('Server Online\n', encoding='utf-8')
    eng5 = subprocess.Popen(['bash', eng_path, str(log5), '0'], start_new_session=True)
    try:
        for _ in range(100):
            if os.path.exists(str(log5) + '.ready'):
                break
            time.sleep(0.05)
        env_nopidfd = dict(os.environ, PATH=str(nopidfd_bin) + os.pathsep + os.environ['PATH'],
                           CHAOS_DB_NAME='chaos')
        r = subprocess.run(['bash', BACKUP, '--dir', str(Path(tmp) / 'nopidfd_bk'),
                            '--save-pid', str(eng5.pid), '--save-log', str(log5),
                            '--save-wait', '2', '--no-data'],
                           env=env_nopidfd, capture_output=True, text=True, timeout=30)
        time.sleep(0.3)
        out5 = r.stdout + r.stderr
        saved_in_log = '> Saved in steps:' in log5.read_text(encoding='utf-8')
        check(r.returncode == 0 and 'pidfd unavailable' in out5 and 'dumping without save' in out5 and not saved_in_log,
              'without pidfd, backup skips SIGUSR1 (never falls back to numeric kill) and dumps safely', out5)
    finally:
        eng5.send_signal(signal.SIGTERM)
        eng5.wait()

    # 6) Backup directory with spaces: newest_intact_size reads the real size (3x reserve) and retention prunes old copies
    bk_space = Path(tmp) / 'dir with spaces' / 'bk'
    (bk_space / 'db').mkdir(parents=True, exist_ok=True)
    spaced_old1 = bk_space / 'db' / 'chaos-db-chaos-20000101-000000.sql.gz'
    spaced_old2 = bk_space / 'db' / 'chaos-db-chaos-20000102-000000.sql.gz'
    with gzip.open(spaced_old1, 'wb') as gz:
        gz.write(b'-- header\nSELECT 1;\n-- Dump completed on 2000-01-01\n')
    with gzip.open(spaced_old2, 'wb') as gz:
        gz.write(b'-- header\nSELECT 2;\n' + b'x' * 500 + b'\n-- Dump completed on 2000-01-02\n')
    sz_newest = spaced_old2.stat().st_size
    for p, age in ((spaced_old1, 40), (spaced_old2, 35)):
        mt = time.time() - age * 86400
        os.utime(p, (mt, mt))
    # 6a) Preflight disk check sees 3x_last = 3 * sz_newest (not 0!) when CHAOS_BACKUP_DIR has spaces
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_space), '--no-data'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{20 * gib}:{4 * gib}'),
                       capture_output=True, text=True, timeout=30)
    check(r.returncode != 0 and f'3x_last={3 * sz_newest} B' in r.stderr,
          'newest_intact_size reports real size (3x reserve) when backup dir contains spaces', r.stderr)
    # 6b) Retention prunes expired copies in a dir with spaces while keeping the new intact dump
    r = subprocess.run(['bash', BACKUP, '--dir', str(bk_space), '--no-data', '--keep-days', '14'],
                       env=dict(base_env, CHAOS_BACKUP_SIM_DISK=f'{100 * gib}:{50 * gib}'),
                       capture_output=True, text=True, timeout=30)
    remaining = sorted(p.name for p in (bk_space / 'db').glob('chaos-db-chaos-*.sql.gz'))
    check(r.returncode == 0 and not spaced_old1.exists() and not spaced_old2.exists() and len(remaining) == 1,
          'retention prunes expired copies when backup dir contains spaces', r.stdout + r.stderr + f' remaining={remaining}')


def main():
    tmp = tempfile.mkdtemp(prefix='backup_save_wait_test_')
    try:
        os.makedirs(os.path.join(tmp, 'bin'))
        for name in ('mysqldump', 'mariadb-dump'):
            p = os.path.join(tmp, 'bin', name)
            open(p, 'w').write(DUMP)
            os.chmod(p, 0o755)
        open(os.path.join(tmp, 'engine.sh'), 'w').write(ENGINE)
        rc, took, out = run(tmp, '1', 20)
        check(rc == 0 and took < 8 and 'finished the save' in out, 'the wait ends with the engine\'s line (%.1f s)' % took, out)
        rc, took, out = run(tmp, '1', 20, stale_line=True)
        check(rc == 0 and took < 8 and 'finished the save' in out, 'an old save line does not end the wait early or late (%.1f s)' % took, out)
        rc, took, out = run(tmp, 'never', 3, stale_line=True)
        check(rc == 0 and 3 <= took < 10 and 'no \'Saved in steps\' line' in out and 'save não confirmado' in out,
              'no line: the whole --save-wait, an old line does not count (%.1f s)' % took, out)
        rc, took, out = run(tmp, '0', 3, with_log=False)
        check(rc == 0 and took >= 3 and 'save não confirmado' in out, 'without --save-log: the fixed wait (%.1f s)' % took, out)
        check_safety(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('backup_save_wait_test: %d failures' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
