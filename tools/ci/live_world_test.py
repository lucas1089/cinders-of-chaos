#!/usr/bin/env python3
"""Tests of tools/ci/live_world.py (O985): the facts of an installed world, refusals. Run: python3 -I tools/ci/live_world_test.py"""
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_world as LW  # noqa: E402

FAILS, CHECKS = [], [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def call(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = LW.main(argv)
    return rc, out.getvalue(), err.getvalue()


tmp = tempfile.mkdtemp(prefix='live_world_test_')
try:
    wdir = os.path.join(tmp, 'data', 'world')
    os.makedirs(wdir)
    eq(call(['facts', tmp])[0], 1, 'no world installed: exit 1')
    with open(os.path.join(tmp, 'config.lua'), 'w') as f:
        f.write('mapName = "cw"\n')
    with open(os.path.join(wdir, 'chaos_world.json'), 'w') as f:
        json.dump({'schema': 'chaos-world-install/1', 'world': 'cw'}, f)
    with open(os.path.join(wdir, 'cw.json'), 'w') as f:
        json.dump({'mode': 'campaign', 'towns': []}, f)
    eq(call(['facts', tmp])[0], 1, 'a world with no temple: exit 1')
    with open(os.path.join(wdir, 'cw-campaign.json'), 'w') as f:
        json.dump({'cities': [{'id': 'a', 'temple': [40084, 40315, 7]}], 'acts': [{'id': 'p'}], 'zones': [], 'gates': []}, f)
    rc, out, _ = call(['facts', tmp])
    eq(rc, 0, 'an installed world: exit 0')
    eq(out.splitlines()[:3], ['world=cw', 'map=cw', 'temple=40084,40315,7'], 'the world, the map and the first temple')
    eq('acts=1' in out and 'cities=1' in out, True, 'the counts')
    with open(os.path.join(tmp, 'config.lua'), 'w') as f:
        f.write('mapName = "realmap"\n')
    eq(call(['facts', tmp])[0], 1, 'config.lua runs another map: the world did not take')
    eq(call(['facts'])[0], 2, 'a wrong call: exit 2')
finally:
    shutil.rmtree(tmp)
if FAILS:
    print('\n'.join(FAILS))
    sys.exit(1)
print('live_world_test: %d checks, 0 failures' % CHECKS[0])
