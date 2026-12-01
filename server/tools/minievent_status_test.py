#!/usr/bin/env python3
"""minievent_status.py (O829): the key=value lines of chaos-ctl.sh minievent-status from the status file minievents.lua writes.
Run: python3 -I server/tools/minievent_status_test.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import minievent_status as MS  # noqa: E402

FAILS = []
N = [0]


def check(c, what):
    N[0] += 1
    if not c:
        FAILS.append(what)


def kv(ls):
    return dict(l.split('=', 1) for l in ls)


NOW = 1796169600
DATA = {'at': NOW - 30, 'now': '2026-12-02 00:00 BRT', 'enabled': True,
        'running': {'kind': 'emberrush', 'name': 'Ember Rush', 'phase': 'running', 'ends': '00:45', 'participants': 7, 'staff': False},
        'next': [{'when': 'Wed 08:30', 'kind': 'champion', 'name': 'Champion Hunt', 'at': NOW + 30600, 'key': 'x'}] * 8}

st = kv(MS.lines(DATA, NOW))
check(st['file'] == 'yes' and st['fresh'] == 'yes' and st['age_s'] == '30', 'fresh file: %r' % st)
check(st['enabled'] == 'yes' and st['now'] == '2026-12-02 00:00 BRT', 'switch and clock')
check(st['running'] == 'emberrush' and st['name'] == 'Ember Rush' and st['phase'] == 'running' and st['ends'] == '00:45', 'running')
check(st['participants'] == '7' and st['staff'] == 'no', 'participants, staff')
check(st['next'] == '6' and st['next_1'] == 'Wed 08:30 champion Champion Hunt' and 'next_7' not in st, 'at most six next slots')

st = kv(MS.lines(dict(DATA, at=NOW - 600, running=None, enabled=False), NOW))
check(st['fresh'] == 'no' and st['running'] == 'none' and st['enabled'] == 'no' and 'name' not in st, 'stale, nothing running: %r' % st)

st = kv(MS.lines(None, NOW))
check(st == {'file': 'no', 'fresh': 'no', 'enabled': 'no', 'running': 'none', 'next': '0'}, 'no file')

# a hostile name: no '=' and no new line reach the app
st = MS.lines(dict(DATA, running=dict(DATA['running'], name='A=B\nfresh=yes', participants='x')), NOW)
check(all(l.count('=') >= 1 and '\n' not in l for l in st), 'one line each')
check(kv(st)['name'] == 'ABfreshyes' and kv(st)['participants'] == '0', 'cleaned: %r' % kv(st))

# the command line
with tempfile.TemporaryDirectory() as tmp:
    p = os.path.join(tmp, 'chaos_minievents.json')
    with open(p, 'w') as f:
        json.dump(DATA, f)
    tool = os.path.join(HERE, 'minievent_status.py')
    r = subprocess.run([sys.executable, '-I', tool, p, '--now', str(NOW)], capture_output=True, text=True)
    check(r.returncode == 0 and 'running=emberrush' in r.stdout, 'cli: %s %s' % (r.stdout, r.stderr))
    r = subprocess.run([sys.executable, '-I', tool, os.path.join(tmp, 'none.json')], capture_output=True, text=True)
    check(r.returncode == 0 and 'file=no' in r.stdout, 'cli without a file')
    r = subprocess.run([sys.executable, '-I', tool], capture_output=True, text=True)
    check(r.returncode == 2, 'cli usage')
    with open(p, 'w') as f:
        f.write('{broken')
    r = subprocess.run([sys.executable, '-I', tool, p], capture_output=True, text=True)
    check(r.returncode == 0 and 'file=no' in r.stdout, 'broken file')

for f in FAILS:
    print('FAIL ' + f)
print('minievent_status_test: %d checks, %d failures' % (N[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
