#!/usr/bin/env python3
"""Tests for host_trial.py: /proc/stat steal parsing, cpuinfo, fio and ping output, the single-core maths, the RAM
budget, the verdicts per item and overall (KEEP, BORDERLINE, UPGRADE, REFUND), the load test report parsing and the
sampler summary, on synthetic inputs. Also bash -n of host_trial.sh and host_trial_load.sh.
Run: python3 -I server/tools/host_trial_test.py"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import host_trial as H  # noqa: E402

checks = 0


def ok(cond, what):
    global checks
    checks += 1
    if not cond:
        print('FAIL: ' + what)
        sys.exit(1)


def near(a, b, eps=1e-6):
    return a is not None and abs(a - b) <= eps


def stat(rows):
    """a /proc/stat text: rows = {name: (user, system, idle, steal)}"""
    lines = []
    for name, (u, s, i, st) in rows.items():
        lines.append('%s %d 0 %d %d 0 0 0 %d 7 0' % (name, u, s, i, st))
    lines.append('intr 12345 0 0')
    lines.append('ctxt 999')
    return '\n'.join(lines) + '\n'


# --- percentile and /proc/stat
ok(near(H.percentile([1, 2, 3, 4, 5], 50), 3) and near(H.percentile([1, 2, 3, 4, 5], 95), 4.8), 'percentile')
ok(H.percentile([], 95) == 0 and H.percentile([7], 95) == 7, 'percentile edges')
a = H.parse_proc_stat(stat({'cpu': (100, 50, 800, 50), 'cpu0': (50, 25, 400, 25), 'cpu1': (50, 25, 400, 25)}))
ok(a['cpu'] == [100, 0, 50, 800, 0, 0, 0, 50] and 'intr' not in a, 'parse /proc/stat, guest columns dropped')
b = H.parse_proc_stat(stat({'cpu': (200, 100, 1600, 100), 'cpu0': (100, 50, 800, 50), 'cpu1': (50, 25, 990, 25)}))
st = H.steal_pct(a, b)
ok(near(st['cpu0'], 5.0) and near(st['cpu1'], 0), 'steal per vCPU')
ok(near(st['cpu'], 5.0), 'steal of the whole machine')
ok(near(H.busy_pct(a, b), 20.0), 'busy: everything but idle and iowait (steal counts as busy)')

# a 3-sample series: 1% then 10% steal on cpu1
s0 = H.parse_proc_stat(stat({'cpu': (0, 0, 0, 0), 'cpu0': (0, 0, 0, 0), 'cpu1': (0, 0, 0, 0)}))
s1 = H.parse_proc_stat(stat({'cpu': (100, 0, 99, 1), 'cpu0': (50, 0, 50, 0), 'cpu1': (50, 0, 49, 1)}))
s2 = H.parse_proc_stat(stat({'cpu': (200, 0, 189, 11), 'cpu0': (100, 0, 100, 0), 'cpu1': (100, 0, 89, 11)}))
summ = H.summarize_steal([s0, s1, s2])
ok(near(summ['cpu1']['mean'], 5.5) and near(summ['cpu1']['max'], 10.0), 'steal summary per vCPU')
ok(near(summ['cpu']['mean'], 2.75) and summ['cpu']['n'] == 2, 'steal summary overall')
ok(H.verdict_steal(summ) == H.BORDERLINE, 'a stolen vCPU (mean 5.5%) makes it BORDERLINE')
quiet = H.summarize_steal([s0, H.parse_proc_stat(stat({'cpu': (100, 0, 99, 1), 'cpu0': (50, 0, 50, 0),
                                                       'cpu1': (50, 0, 49, 1)}))])
ok(H.verdict_steal(quiet) == H.KEEP, 'low steal is KEEP')
bad = {'cpu': H.summarize([12.0, 14.0]), 'cpu0': H.summarize([12.0, 14.0])}
ok(H.verdict_steal(bad) == H.REFUND, 'heavy steal is REFUND')

# --- cpuinfo
CPUINFO = '''processor\t: 0
vendor_id\t: AuthenticAMD
cpu family\t: 25
model\t\t: 97
model name\t: AMD Ryzen 9 7950X 16-Core Processor
cpu MHz\t\t: 4491.540
flags\t\t: fpu sse2 avx2 avx512f aes hypervisor

processor\t: 1
vendor_id\t: AuthenticAMD
cpu family\t: 25
model\t\t: 97
model name\t: AMD Ryzen 9 7950X 16-Core Processor
cpu MHz\t\t: 4491.000
flags\t\t: fpu sse2 avx2 avx512f aes hypervisor
'''
c = H.parse_cpuinfo(CPUINFO)
ok(c['count'] == 2 and c['family'] == 25 and c['model_id'] == 97 and len(c['mhz']) == 2, 'parse cpuinfo')
ok(H.passthrough(c) and H.amd_generation(c) == 'Zen 4', 'passed through, Zen 4')
ok(H.expected_ratio(c['model']) == ('7950X', 1.00), 'known 7950X')
ok(H.expected_ratio('AMD Ryzen 9 5900X 12-Core Processor')[0] == '5900X', '5900X, not 5900XT')
ok(H.expected_ratio('AMD Ryzen 9 5900XT 16-Core Processor')[0] == '5900XT', '5900XT')
ok(H.expected_ratio('AMD Ryzen 9 9950X 16-Core Processor') == ('9950X', 1.10), '9950X')
ok(H.expected_ratio('QEMU Virtual CPU version 2.5+') == (None, None), 'generic model unknown')
hidden = H.parse_cpuinfo(CPUINFO.replace('AMD Ryzen 9 7950X 16-Core Processor', 'QEMU Virtual CPU version 2.5+')
                         .replace('cpu family\t: 25', 'cpu family\t: 26').replace('model\t\t: 97', 'model\t\t: 68'))
ok(not H.passthrough(hidden) and H.amd_generation(hidden) == 'Zen 5', 'hidden model, Zen 5 from the family')
zen3 = H.parse_cpuinfo(CPUINFO.replace(' avx512f', '').replace('model\t\t: 97', 'model\t\t: 33'))
ok(H.amd_generation(zen3) == 'Zen 3', 'Zen 3: family 25 without AVX-512')

# --- single core
b = H.bench_stats([1.0, 1.1, 1.0, 1.3, 1.0], 1.8)
ok(near(b['median_s'], 1.0) and near(b['worst_s'], 1.3) and near(b['noise_pct'], 30.0), 'bench median, worst, noise')
ok(near(b['ratio'], 1.8 / H.CAL_TO_7950X / 1.0), 'bench ratio to a 7950X')
ok(H.bench_stats([], 1.0) is None, 'no runs')
ok(H.verdict_single(0.95, 5) == H.KEEP, '7950X class, steady: KEEP')
ok(H.verdict_single(0.81, 5) == H.BORDERLINE, '5900X class: BORDERLINE')
ok(H.verdict_single(0.55, 5) == H.REFUND, 'old Xeon class: REFUND')
ok(H.verdict_single(1.05, 25) == H.BORDERLINE, 'fast but noisy neighbours: BORDERLINE')
ok(H.verdict_single(1.05, 40) == H.REFUND, 'very noisy: REFUND')
ok(H.bench_py(1000) == H.bench_py(1000), 'deterministic workload')

# --- fio
FIO = {'fio version': 'fio-3.36', 'jobs': [{'jobname': 'fsync',
       'write': {'iops': 812.5, 'bw': 3250, 'clat_ns': {'mean': 20000.0, 'percentile': {'50.000000': 18000,
                                                                                        '99.000000': 40000}}},
       'sync': {'total_ios': 16384, 'lat_ns': {'mean': 1150000.0, 'percentile': {
           '1.000000': 700000, '50.000000': 1012000, '99.000000': 3489000, '99.900000': 9000000}}}}]}
f = H.parse_fio_fsync('note: both iodepth >= 1 and synchronous I/O engine are selected\n' + json.dumps(FIO))
ok(near(f['p50_ms'], 1.012) and near(f['p99_ms'], 3.489) and near(f['mean_ms'], 1.15), 'fio fsync percentiles')
ok(H.verdict_fsync(f['p99_ms']) == H.KEEP, 'fsync p99 3.5 ms: KEEP')
ok(H.verdict_fsync(7.0) == H.BORDERLINE and H.verdict_fsync(25.0) == H.REFUND, 'fsync limits')
nosync = json.loads(json.dumps(FIO))
del nosync['jobs'][0]['sync']
f2 = H.parse_fio_fsync(json.dumps(nosync))
ok(near(f2['p99_ms'], 0.04), 'no sync block: the write latency')
old = {'jobs': [{'write': {'iops': 1, 'bw': 1, 'lat': {'mean': 2500.0, 'percentile': {'50.000000': 2000,
                                                                                      '99.000000': 12000}}}}]}
ok(near(H.parse_fio_fsync(json.dumps(old))['p99_ms'], 12.0), 'old fio: usec')
SEQ = {'jobs': [{'write': {'bw': 1953125, 'iops': 1907}}]}
ok(near(H.parse_fio_seq(json.dumps(SEQ)), 2000.0), 'sequential MB/s from KiB/s')

# --- ping
PING = '''PING registro.br (200.160.2.3) 56(84) bytes of data.
64 bytes from 200.160.2.3: icmp_seq=1 ttl=58 time=2.31 ms

--- registro.br ping statistics ---
20 packets transmitted, 20 received, 0% packet loss, time 9512ms
rtt min/avg/max/mdev = 2.101/2.400/3.020/0.210 ms
'''
p = H.parse_ping(PING)
ok(p['loss_pct'] == 0 and near(p['avg'], 2.4) and near(p['max'], 3.02), 'ping summary')
lost = H.parse_ping('5 packets transmitted, 0 received, 100% packet loss, time 4093ms\n')
ok(lost['avg'] is None and lost['loss_pct'] == 100, 'no replies')
ok(H.verdict_ping({'a': p, 'b': lost}) == H.KEEP, 'best anchor counts')
ok(H.verdict_ping({'a': lost}) == H.BORDERLINE, 'no anchor answers: BORDERLINE, never REFUND')
far = dict(p, avg=40.0)
ok(H.verdict_ping({'a': far}) == H.BORDERLINE, 'far anchor')

# --- RAM budget and capacity verdicts
ok(H.buffer_pool_gb(16) == 4.0, '16 GB: 4 GB buffer pool')
ok(H.buffer_pool_gb(15.6) == 3.5, '15.6 GB usable: 3.5 GB')
ok(H.buffer_pool_gb(32) == 8.0, '32 GB: capped at 8 GB')
ok(H.buffer_pool_gb(9) == 0, '9 GB: nothing fits')
ok(H.verdict_ram(15.6, 16) == H.KEEP, '16 GB plan: KEEP')
ok(H.verdict_ram(12, 16) == H.BORDERLINE, 'less RAM than promised: BORDERLINE')
ok(H.verdict_ram(8, 8) == H.UPGRADE, 'too little for game + DB: UPGRADE')
ok(H.verdict_vcpu(6, 6) == H.KEEP and H.verdict_vcpu(5, 6) == H.BORDERLINE and H.verdict_vcpu(2, 2) == H.UPGRADE,
   'vCPU count')
ok(H.PLANS['magic-sword']['vcpu'] == 6 and H.PLANS['golden-boots']['vcpu'] == 10, 'plans')


# --- overall
def it(kind, v):
    return H.item('x', kind, v, '')


ok(H.overall([it('cpu', H.KEEP), it('disk', H.KEEP), it('other', H.KEEP)]) == H.KEEP, 'all good: KEEP')
ok(H.overall([it('cpu', H.KEEP), it('capacity', H.UPGRADE), it('disk', H.KEEP)]) == H.UPGRADE,
   'good CPU, RAM short: UPGRADE')
ok(H.overall([it('cpu', H.BORDERLINE), it('capacity', H.UPGRADE)]) == H.BORDERLINE,
   'upgrade does not fix a borderline core')
ok(H.overall([it('cpu', H.REFUND), it('capacity', H.UPGRADE)]) == H.REFUND, 'bad CPU: REFUND')
ok(H.overall([it('cpu', H.KEEP), it('disk', H.REFUND)]) == H.REFUND, 'bad disk: REFUND')
ok(H.overall([it('cpu', H.KEEP), it('other', H.REFUND)]) == H.BORDERLINE, 'only CPU or disk can refund')
ok(H.overall([it('cpu', H.INFO), it('cpu', H.KEEP), it('other', H.BORDERLINE)]) == H.BORDERLINE, 'INFO ignored')

# --- load test report
LT = '''Load test: 300 bots, 600s at full load, walk every 1.0s, say every 20.0s
  entered the game 298 / 300; failed 2; kicked within 10 s of entering 0
  login time p50 310 ms, p90 600 ms, p95 700 ms, max 900 ms (connect to in game)
  server idle (before)  CPU avg   3.0%  p95   4.0%  max   6.0% of one core; RSS avg 4650 MB, max 4651 MB
    busiest threads: tfs/100 avg 2.0% p95 3.0%
  server full load      CPU avg  80.5%  p95  95.0%  max 120.0% of one core; RSS avg 4820 MB, max 4870 MB
    busiest threads: tfs/100 avg 55.5% p95 70.1%, tfs/101 avg 9.0% p95 12.0%
  game loop lag before the run (probe, 12 reports): avg 50.2 ms, max 61 ms (the engine timer floor)
  game loop lag at 270+ players (probe, 110 reports): avg 58.9 ms, worst 5 s avg 75.0 ms, max 506 ms
'''
lt = H.parse_loadtest(LT)
ok(lt['entered'] == 298 and lt['count'] == 300 and lt['failed'] == 2, 'loadtest logins')
ok(near(lt['lag_avg'], 58.9) and lt['lag_max'] == 506, 'loadtest lag')
ok(lt['rss_max_mb'] == 4870 and near(lt['cpu_avg'], 80.5), 'loadtest full load CPU and RSS, not the idle line')
ok(lt['thread'] == 'tfs/100' and near(lt['thread_avg'], 55.5) and near(lt['thread_p95'], 70.1), 'busiest thread')
LOG = ('[host-trial-mark 1000] load test\n'
       '[loadtest-probe] t=1001 players=290 lag_avg_ms=55.0 lag_max_ms=120 samples=90\n'
       '[loadtest-probe] t=1006 players=295 lag_avg_ms=70.0 lag_max_ms=640 samples=80\n'
       '[loadtest-probe] t=1011 players=5 lag_avg_ms=50.0 lag_max_ms=900 samples=99\n'
       '[loadtest-probe] t=2000 players=295 lag_avg_ms=70.0 lag_max_ms=640 samples=80\n')
ok(H.probe_stalls(LOG, 1000, 1500, 270) == (2, 1), 'probe reports and stalls at full load, in the window')
import re  # noqa: E402
commit = re.compile(r'\[slow task\] \d+ ms\b.*\| db \d+ ms in .*, longest (\d+) ms: COMMIT\b')
slow = ['[slow task] 120 ms creature.lua:22', '[slow task] 60 ms x.lua:1',
        '[slow task] 310 ms Game::saveIncrementalStep | db 300 ms in 1 queries, longest 300 ms: COMMIT', 'other']
ok(H.slow_tasks(slow, commit) == (3, 2, 1), 'slow task lines, 100 ms+, COMMITs')


def row(t, user, idle, steal, excl, avail_gb, swap_mb):
    return {'t': t, 'cpu': [user, 0, 0, idle, 0, 0, 0, steal], 'excl': excl, 'avail_kb': int(avail_gb * 1048576),
            'swap_used_kb': int(swap_mb * 1024)}


rows = [row(0, 0, 0, 0, 0, 9.0, 0), row(5, 400, 600, 0, 100, 7.0, 0), row(10, 800, 1190, 10, 200, 6.5, 10)]
smp = H.summarize_samples(rows)
ok(near(smp['busy']['mean'], 30.5) and near(smp['busy']['max'], 31.0) and near(smp['avail_min_gb'], 6.5) and near(smp['swap_growth_mb'], 10.0),
   'machine busy without the bots, MemAvailable, swap growth')
ok(near(smp['steal']['max'], 1.0), 'steal under load')
items = H.load_items(lt, smp, 1, (3, 2, 1), 4.0)
v = {i['name']: i['verdict'] for i in items}
ok(v['logins'] == H.KEEP and v['game loop lag'] == H.BORDERLINE and v['RAM under load'] == H.KEEP,
   'load items: one stall makes the lag BORDERLINE; 6.5 GB free holds a 4 GB pool')
ok(v['vCPU headroom'] == H.KEEP and v['steal under load'] == H.KEEP, 'load items: CPU headroom, steal')
ok(H.overall(items) == H.BORDERLINE, 'load overall')
tight = dict(smp, avail_min_gb=3.0)
v2 = {i['name']: i['verdict'] for i in H.load_items(lt, tight, 0, (0, 0, 0), 4.0)}
ok(v2['RAM under load'] == H.UPGRADE and v2['game loop lag'] == H.KEEP, 'little free RAM under load: UPGRADE')
ok(H.overall(H.load_items(lt, tight, 0, (0, 0, 0), 4.0)) == H.UPGRADE, 'load overall UPGRADE')
busy = dict(smp, busy=H.summarize([90.0, 95.0]))
v3 = {i['name']: i['verdict'] for i in H.load_items(lt, busy, 0, (0, 0, 0), 4.0)}
ok(v3['vCPU headroom'] == H.UPGRADE, 'all vCPUs busy without the bots: UPGRADE')

# --- PROXY v2 header
hdr = H.proxy_header('203.0.113.7', '10.0.0.2', 40000, 7172)
ok(hdr[:12] == b'\r\n\r\n\x00\r\nQUIT\n' and hdr[12] == 0x21 and hdr[13] == 0x11 and len(hdr) == 28,
   'PROXY v2 header: signature, PROXY command, TCP4, 12 address bytes')

# --- the shell scripts parse
for sh in ('host_trial.sh', 'host_trial_load.sh'):
    r = subprocess.run(['bash', '-n', os.path.join(HERE, sh)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ok(r.returncode == 0, 'bash -n %s: %s' % (sh, r.stdout.decode(errors='replace')))


# --- host_trial_load.sh: DB isolation, --skip-ssl shim, missing chaos_poi.lua, trap & cleanup (O1338)
import tempfile  # noqa: E402


def make_fake_pkg(root, db_host='127.0.0.1', with_pkg_mariadb=True, pkg_supports_skip_ssl=True,
                  datadir_override=None, fail_sql=False, fail_restart=False, with_poi=False):
    srv = os.path.join(root, 'server')
    os.makedirs(os.path.join(srv, 'data', 'scripts'), exist_ok=True)
    os.makedirs(os.path.join(root, 'database'), exist_ok=True)
    os.makedirs(os.path.join(root, 'logs'), exist_ok=True)
    os.makedirs(os.path.join(root, 'run'), exist_ok=True)
    if with_poi:
        with open(os.path.join(srv, 'data', 'chaos_poi.lua'), 'w') as f:
            f.write('{k = "temple", x = 100, y = 100, z = 7, n = "Town"},\n')
    start_body = (
        '#!/usr/bin/env bash\nexit 1\n' if fail_restart else
        '#!/usr/bin/env bash\nmkdir -p logs run\necho $$ > run/start.pid\necho $$ > run/server.pid\necho "Server Online" >> logs/server.log\n'
    )
    for rel, body in (
        ('server/tfs', '#!/usr/bin/env bash\nexit 0\n'),
        ('start-server.sh', start_body),
        ('stop-server.sh', '#!/usr/bin/env bash\nrm -f run/start.pid run/server.pid\n'),
    ):
        p = os.path.join(root, rel)
        with open(p, 'w') as f:
            f.write(body)
        os.chmod(p, 0o755)
    with open(os.path.join(srv, 'config.lua'), 'w') as f:
        f.write('maxPlayers = 100\n')
    with open(os.path.join(root, 'chaos.env'), 'w') as f:
        f.write('CHAOS_DB_HOST=%s\nCHAOS_DB_PORT=3307\nCHAOS_DB_USER=chaos\nCHAOS_DB_PASS=pw\nCHAOS_DB_NAME=chaos\n' % db_host)
    datadir = os.path.join(root, 'database') if datadir_override is None else datadir_override
    # Fake DB client answers SELECT @@datadir with `datadir`, and DELETE/SELECT COUNT with `0` (or fails when fail_sql=True)
    sql_handler = (
        'sql=$(cat)\n'
        'echo "%s $*" >> "$CALL_LOG"\n'
        'echo "SQL:$sql" >> "$CALL_LOG"\n'
        'if printf "%%s" "$sql" | grep -q "@@datadir"; then\n'
        '  if [ "${FAIL_DATADIR:-0}" = "1" ]; then echo "ERROR 2002" >&2; exit 1; fi\n'
        '  printf "%%s\\n" %r\n'
        '  exit 0\n'
        'fi\n'
        'if [ "%d" = "1" ]; then echo "ERROR 1045 simulated SQL fail" >&2; exit 1; fi\n'
        'printf "0\\n"\n'
    )
    if with_pkg_mariadb:
        os.makedirs(os.path.join(root, 'mariadb', 'bin'), exist_ok=True)
        mp = os.path.join(root, 'mariadb', 'bin', 'mariadb')
        # Emit >256 KB after --skip-ssl so a grep -q | pipefail bug would reliably hit SIGPIPE
        if pkg_supports_skip_ssl:
            help_cmd = 'printf "  --skip-ssl  Disable SSL\\n"; python3 -c "print((\'  --opt padding line for sigpipe test\\n\') * 8000)"'
        else:
            help_cmd = 'printf "  --host=name\\n"'
        with open(mp, 'w') as f:
            f.write('#!/usr/bin/env bash\n'
                    'if [ "${1:-}" = "--help" ]; then %s; exit 0; fi\n' % help_cmd
                    + (sql_handler % ('pkg_mariadb', datadir, 1 if fail_sql else 0)))
        os.chmod(mp, 0o755)
    # mark already running so --cleanup-only does not restart before verifying DB
    with open(os.path.join(root, 'run', 'start.pid'), 'w') as f:
        f.write(str(os.getpid()) + '\n')
    return sql_handler % ('sys_mysql', datadir, 1 if fail_sql else 0)


with tempfile.TemporaryDirectory() as tmp:
    # 1) Missing chaos_poi.lua without --classes fails fast with clear message, before touching config.lua
    pkg1 = os.path.join(tmp, 'pkg1')
    make_fake_pkg(pkg1)
    r = subprocess.run(['bash', os.path.join(HERE, 'host_trial_load.sh'), '--pkg', pkg1, '--counts', '5'],
                       capture_output=True, text=True, timeout=30)
    ok(r.returncode == 2 and 'chaos_poi.lua' in r.stderr and '--classes' in r.stderr,
       'missing chaos_poi.lua without --classes must fail clearly: rc=%d err=%r' % (r.returncode, r.stderr))
    ok(not os.path.exists(os.path.join(pkg1, 'server', 'config.lua.host-trial.bak')),
       'missing chaos_poi.lua must fail before modifying config.lua')

    def run_case(name, extra_args, db_host='127.0.0.1', with_pkg_mariadb=True, pkg_supports_skip_ssl=True,
                 datadir_override=None, fail_sql=False, fail_restart=False, with_poi=False, extra_env=None,
                 sysbin_wrappers=None):
        case_dir = os.path.join(tmp, name)
        pkg = os.path.join(case_dir, 'pkg')
        sysbin = os.path.join(case_dir, 'sysbin')
        tdir = os.path.join(case_dir, 'tmpdir')
        os.makedirs(sysbin, exist_ok=True)
        os.makedirs(tdir, exist_ok=True)
        call_log = os.path.join(case_dir, 'calls.log')
        sys_sql_body = make_fake_pkg(pkg, db_host=db_host, with_pkg_mariadb=with_pkg_mariadb,
                                     pkg_supports_skip_ssl=pkg_supports_skip_ssl,
                                     datadir_override=datadir_override, fail_sql=fail_sql,
                                     fail_restart=fail_restart, with_poi=with_poi)
        sys_mysql = os.path.join(sysbin, 'mysql')
        with open(sys_mysql, 'w') as f:
            f.write('#!/usr/bin/env bash\n' + sys_sql_body)
        os.chmod(sys_mysql, 0o755)
        for wname, wbody in (sysbin_wrappers or {}).items():
            wp = os.path.join(sysbin, wname)
            with open(wp, 'w') as f:
                f.write(wbody)
            os.chmod(wp, 0o755)
        env = dict(os.environ, PATH=sysbin + ':' + os.environ['PATH'], CALL_LOG=call_log, TMPDIR=tdir)
        if extra_env:
            env.update(extra_env)
        r = subprocess.run(['bash', os.path.join(HERE, 'host_trial_load.sh'), '--pkg', pkg] + extra_args,
                           env=env, capture_output=True, text=True, timeout=30)
        calls = open(call_log).read() if os.path.exists(call_log) else ''
        leftover_shims = [x for x in os.listdir(tdir) if os.path.isdir(os.path.join(tdir, x))]
        return r, calls, pkg, leftover_shims

    # 2a) Modern package mariadb + 127.0.0.1: keeps --defaults-extra-file first, passes --skip-ssl, removes shim
    r, c, _, shims = run_case('pkg_modern_local', ['--cleanup-only'], '127.0.0.1', True, True)
    ok(r.returncode == 0 and 'pkg_mariadb --defaults-extra-file=' in c and ' --skip-ssl --batch ' in c
       and 'sys_mysql' not in c and not shims,
       'modern package mariadb on 127.0.0.1: rc=%d calls=%r shims=%r' % (r.returncode, c, shims))

    # 2b) Older package mariadb (no --skip-ssl in --help) + 127.0.0.1: omits --skip-ssl
    r, c, _, shims = run_case('pkg_old_local', ['--cleanup-only'], '127.0.0.1', True, False)
    ok(r.returncode == 0 and 'pkg_mariadb ' in c and '--skip-ssl' not in c and 'sys_mysql' not in c and not shims,
       'older package mariadb without --skip-ssl: rc=%d calls=%r' % (r.returncode, c))

    # 2c) No bundled package mariadb: uses system mysql unchanged (no --skip-ssl)
    r, c, _, shims = run_case('sys_mysql_only', ['--cleanup-only'], '127.0.0.1', False, False)
    ok(r.returncode == 0 and 'sys_mysql ' in c and '--skip-ssl' not in c and 'pkg_mariadb' not in c and not shims,
       'system mysql without bundled mariadb: rc=%d calls=%r' % (r.returncode, c))

    # 3a) Remote CHAOS_DB_HOST is refused before any SQL or file change
    r, c, pkg, shims = run_case('remote_host', ['--cleanup-only'], '10.0.0.5', True, True)
    ok(r.returncode != 0 and '127.0.0.1' in r.stderr and 'DELETE' not in c and 'pkg_mariadb' not in c and not shims,
       'remote CHAOS_DB_HOST must be refused without SQL: rc=%d err=%r calls=%r' % (r.returncode, r.stderr, c))

    # 3b) Local 127.0.0.1 but @@datadir belongs to another package: refused without DELETE or file edits
    other_db = os.path.join(tmp, 'other_pkg', 'database')
    os.makedirs(other_db, exist_ok=True)
    r, c, pkg, shims = run_case('wrong_datadir', ['--cleanup-only'], '127.0.0.1', True, True, datadir_override=other_db)
    ok(r.returncode != 0 and '@@datadir' in r.stderr and 'DELETE' not in c and not shims,
       'mismatched @@datadir must refuse without DELETE: rc=%d err=%r calls=%r' % (r.returncode, r.stderr, c))

    # 3c) Empty / failing @@datadir query: refused without DELETE
    r, c, pkg, shims = run_case('fail_datadir', ['--cleanup-only'], '127.0.0.1', True, True,
                                extra_env={'FAIL_DATADIR': '1'})
    ok(r.returncode != 0 and '@@datadir' in r.stderr and 'DELETE' not in c and not shims,
       'failing @@datadir query must refuse without DELETE: rc=%d err=%r calls=%r' % (r.returncode, r.stderr, c))

    # 4) Failure on 2nd Lua copy (loadtest_hunt.lua, exit 42): trap cleans up zz_loadtest_probe.lua and shim, preserves rc=42
    real_cp = '/bin/cp' if os.path.exists('/bin/cp') else '/usr/bin/cp'
    cp_wrapper = ('#!/usr/bin/env bash\n'
                  'case "$*" in *loadtest_hunt.lua*) echo "simulated cp fail" >&2; exit 42 ;; esac\n'
                  'exec %s "$@"\n' % real_cp)
    r, c, pkg, shims = run_case('fail_second_cp', ['--counts', '5'], with_poi=True,
                                sysbin_wrappers={'cp': cp_wrapper})
    ok(r.returncode == 42
       and not os.path.exists(os.path.join(pkg, 'server', 'data', 'scripts', 'zz_loadtest_probe.lua'))
       and not os.path.exists(os.path.join(pkg, 'server', 'data', 'scripts', 'zz_loadtest_hunt.lua'))
       and not os.path.exists(os.path.join(pkg, 'server', 'config.lua.host-trial.bak'))
       and not shims,
       '2nd cp failure must remove probe and shim and preserve rc=42: rc=%d shims=%r' % (r.returncode, shims))

    # 5) Failure removing zz_loadtest_probe.lua during cleanup: still removes hunt, restores config.lua, does NOT restart server, removes shim, exits != 0
    real_rm = '/bin/rm' if os.path.exists('/bin/rm') else '/usr/bin/rm'
    rm_wrapper = ('#!/usr/bin/env bash\n'
                  'case "$*" in *zz_loadtest_probe.lua*) echo "simulated rm probe fail" >&2; exit 1 ;; esac\n'
                  'exec %s "$@"\n' % real_rm)
    pkg5 = os.path.join(tmp, 'fail_rm_probe2', 'pkg')
    sysbin5 = os.path.join(tmp, 'fail_rm_probe2', 'sysbin')
    tdir5 = os.path.join(tmp, 'fail_rm_probe2', 'tmpdir')
    os.makedirs(sysbin5, exist_ok=True)
    os.makedirs(tdir5, exist_ok=True)
    make_fake_pkg(pkg5, with_pkg_mariadb=True, pkg_supports_skip_ssl=True)
    start_marker5 = os.path.join(tmp, 'fail_rm_probe2', 'restarted')
    with open(os.path.join(pkg5, 'start-server.sh'), 'w') as f:
        f.write('#!/usr/bin/env bash\necho started >> %r\nmkdir -p logs run\necho $$ > run/start.pid\necho "Server Online" >> logs/server.log\n' % start_marker5)
    os.chmod(os.path.join(pkg5, 'start-server.sh'), 0o755)
    open(os.path.join(pkg5, 'server', 'data', 'scripts', 'zz_loadtest_probe.lua'), 'w').write('-- probe\n')
    open(os.path.join(pkg5, 'server', 'data', 'scripts', 'zz_loadtest_hunt.lua'), 'w').write('-- hunt\n')
    open(os.path.join(pkg5, 'server', 'config.lua.host-trial.bak'), 'w').write('maxPlayers = 100\n')
    open(os.path.join(pkg5, 'server', 'config.lua'), 'w').write('maxPlayers = 15\n')
    with open(os.path.join(sysbin5, 'rm'), 'w') as f:
        f.write(rm_wrapper)
    os.chmod(os.path.join(sysbin5, 'rm'), 0o755)
    env5 = dict(os.environ, PATH=sysbin5 + ':' + os.environ['PATH'], CALL_LOG=os.path.join(tmp, 'fail_rm_probe2', 'calls.log'), TMPDIR=tdir5)
    r5 = subprocess.run(['bash', os.path.join(HERE, 'host_trial_load.sh'), '--pkg', pkg5, '--cleanup-only'],
                        env=env5, capture_output=True, text=True, timeout=30)
    shims5 = [x for x in os.listdir(tdir5) if os.path.isdir(os.path.join(tdir5, x))]
    ok(r5.returncode != 0
       and not os.path.exists(os.path.join(pkg5, 'server', 'data', 'scripts', 'zz_loadtest_hunt.lua'))
       and open(os.path.join(pkg5, 'server', 'config.lua')).read().strip() == 'maxPlayers = 100'
       and not os.path.exists(os.path.join(pkg5, 'server', 'config.lua.host-trial.bak'))
       and not os.path.exists(start_marker5)
       and not os.path.exists(os.path.join(pkg5, 'run', 'start.pid'))
       and not shims5,
       'rm probe failure must leave server stopped, remove hunt, restore config.lua, remove shim and exit != 0: rc=%d restarted=%s cfg=%r shims=%r'
       % (r5.returncode, os.path.exists(start_marker5), open(os.path.join(pkg5, 'server', 'config.lua')).read(), shims5))

    # 6) --cleanup-only with SQL failure: exits != 0 and removes shim
    r, c, pkg, shims = run_case('cleanup_sql_fail', ['--cleanup-only'], fail_sql=True)
    ok(r.returncode != 0 and not shims,
       '--cleanup-only with SQL failure must exit != 0 and remove shim: rc=%d shims=%r' % (r.returncode, shims))

    # 7) --cleanup-only with restart failure: exits != 0 and removes shim
    r, c, pkg, shims = run_case('cleanup_restart_fail', ['--cleanup-only'], fail_restart=True)
    ok(r.returncode != 0 and not shims,
       '--cleanup-only with restart failure must exit != 0 and remove shim: rc=%d shims=%r' % (r.returncode, shims))

    # 8) $PKG/database symlink pointing outside $PKG: refused BEFORE starting any service or running SQL
    outside_db = os.path.join(tmp, 'outside_db')
    os.makedirs(outside_db, exist_ok=True)
    pkg8 = os.path.join(tmp, 'symlink_db', 'pkg')
    os.makedirs(pkg8, exist_ok=True)
    make_fake_pkg(pkg8, with_pkg_mariadb=True, pkg_supports_skip_ssl=True)
    os.rmdir(os.path.join(pkg8, 'database'))
    os.symlink(outside_db, os.path.join(pkg8, 'database'))
    os.unlink(os.path.join(pkg8, 'run', 'start.pid'))
    start_marker8 = os.path.join(tmp, 'symlink_db', 'started')
    with open(os.path.join(pkg8, 'start-server.sh'), 'w') as f:
        f.write('#!/usr/bin/env bash\ntouch %r\nexit 0\n' % start_marker8)
    os.chmod(os.path.join(pkg8, 'start-server.sh'), 0o755)
    call_log8 = os.path.join(tmp, 'symlink_db', 'calls.log')
    r8 = subprocess.run(['bash', os.path.join(HERE, 'host_trial_load.sh'), '--pkg', pkg8, '--cleanup-only'],
                        env=dict(os.environ, CALL_LOG=call_log8), capture_output=True, text=True, timeout=30)
    ok(r8.returncode == 2 and not os.path.exists(start_marker8) and not os.path.exists(call_log8),
       'symlink $PKG/database must be refused before starting service or running SQL: rc=%d err=%r' % (r8.returncode, r8.stderr))

    # 9) DB target changes during restart_server: revalidation blocks DELETE in both setup/cleanup AND trap cleanup(), restores files
    pkg9 = os.path.join(tmp, 'db_switch_on_restart', 'pkg')
    tdir9 = os.path.join(tmp, 'db_switch_on_restart', 'tmpdir')
    os.makedirs(tdir9, exist_ok=True)
    make_fake_pkg(pkg9, with_pkg_mariadb=True, pkg_supports_skip_ssl=True, with_poi=True)
    switch_flag = os.path.join(tmp, 'db_switch_on_restart', 'switched')
    # start-server.sh flips the fake DB to report outside_db after restart_server runs
    with open(os.path.join(pkg9, 'start-server.sh'), 'w') as f:
        f.write('#!/usr/bin/env bash\ntouch %r\nmkdir -p logs run\necho $$ > run/start.pid\necho "Server Online" >> logs/server.log\n' % switch_flag)
    os.chmod(os.path.join(pkg9, 'start-server.sh'), 0o755)
    mp9 = os.path.join(pkg9, 'mariadb', 'bin', 'mariadb')
    with open(mp9, 'w') as f:
        f.write('#!/usr/bin/env bash\n'
                'if [ "${1:-}" = "--help" ]; then printf "  --skip-ssl\\n"; exit 0; fi\n'
                'sql=$(cat)\n'
                'echo "SQL:$sql" >> "$CALL_LOG"\n'
                'if printf "%%s" "$sql" | grep -q "@@datadir"; then\n'
                '  if [ -f %r ]; then printf "%%s\\n" %r; else printf "%%s\\n" %r; fi\n'
                '  exit 0\n'
                'fi\n'
                'printf "0\\n"\n' % (switch_flag, outside_db, os.path.join(pkg9, 'database')))
    os.chmod(mp9, 0o755)
    call_log9 = os.path.join(tmp, 'db_switch_on_restart', 'calls.log')
    r9 = subprocess.run(['bash', os.path.join(HERE, 'host_trial_load.sh'), '--pkg', pkg9, '--counts', '5'],
                        env=dict(os.environ, CALL_LOG=call_log9, TMPDIR=tdir9), capture_output=True, text=True, timeout=30)
    calls9 = open(call_log9).read() if os.path.exists(call_log9) else ''
    shims9 = [x for x in os.listdir(tdir9) if os.path.isdir(os.path.join(tdir9, x))]
    ok(r9.returncode != 0 and 'DELETE' not in calls9
       and not os.path.exists(os.path.join(pkg9, 'server', 'data', 'scripts', 'zz_loadtest_probe.lua'))
       and not os.path.exists(os.path.join(pkg9, 'server', 'data', 'scripts', 'zz_loadtest_hunt.lua'))
       and open(os.path.join(pkg9, 'server', 'config.lua')).read().strip() == 'maxPlayers = 100'
       and not shims9,
       'DB switch after restart must block DELETE in setup AND trap cleanup while restoring files: rc=%d calls=%r' % (r9.returncode, calls9))

    # 10) cleanup_shim rm failure: warns on stderr and exits != 0
    shim_rm_wrapper = ('#!/usr/bin/env bash\n'
                       'case "$*" in *%s*) echo "simulated shim rm fail" >&2; exit 1 ;; esac\n'
                       'exec %s "$@"\n' % (os.path.join(tmp, 'shim_rm_fail', 'tmpdir'), real_rm))
    r10, _, _, _ = run_case('shim_rm_fail', ['--cleanup-only'], sysbin_wrappers={'rm': shim_rm_wrapper})
    ok(r10.returncode != 0 and 'shim' in r10.stderr.lower(),
       'cleanup_shim failure must warn and exit != 0: rc=%d err=%r' % (r10.returncode, r10.stderr))

    # 11) --keep on failed preparation: preserves rc=42 and warns about partial files
    r11, _, pkg11, shims11 = run_case('keep_on_fail', ['--counts', '5', '--keep'], with_poi=True,
                                      sysbin_wrappers={'cp': cp_wrapper})
    ok(r11.returncode == 42 and '--keep' in r11.stderr and not shims11,
       '--keep on failed prep must preserve rc=42, warn on stderr and remove shim: rc=%d err=%r' % (r11.returncode, r11.stderr))

print('host_trial: %d checks passed' % checks)
