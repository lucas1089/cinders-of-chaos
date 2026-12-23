#!/usr/bin/env python3
"""Test of the dry run of tools/install_all.py: every step writes for real, on a throwaway copy of the server with its map, so a step
reads what the one before it wrote and the dry run ends as the real run does. The real folder and the database stay as they were.
Before, a step only reported, or read the untouched server: the dry run of an installed server stopped at monsterdonorlooks (O1055),
and the dry run of a clean one at apexhunts and world (B6), while the real run passed.

Stand-in tools take the places of three steps, so no base server is needed.

Run: python3 -I server/tools/install_all_lookchain_test.py (standard library only)."""
import contextlib
import inspect
import io
import os
import re
import shutil
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_all as I  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL: ' + what)


# the stand-in tools: BASE puts the committed look back on every monster file, DONOR moves the committed look on and stops on a look
# it does not know (as install_monster_donor_looks.py: "has look 3744, the map knows 2687 and 3408")
BASE = '''import os, re, sys
data = sys.argv[1]; dry = '--dry-run' in sys.argv
COMMITTED = {'banshee': 2687, 'infernal_phantom': 3359}
for name, look in COMMITTED.items():
    p = os.path.join(data, 'monster', name + '.xml')
    t = open(p).read()
    new = re.sub(r'type="\\d+"', 'type="%d"' % look, t)
    if new != t:
        print(('would update ' if dry else 'updated ') + name)
        if not dry:
            open(p, 'w').write(new)
'''
DONOR = '''import os, re, sys
data = sys.argv[1]; dry = '--dry-run' in sys.argv
MAP = {'banshee': (2687, 3408), 'infernal_phantom': (3359, 3418)}
bad = 0
for name, (old, new) in MAP.items():
    p = os.path.join(data, 'monster', name + '.xml')
    t = open(p).read()
    have = int(re.search(r'type="(\\d+)"', t).group(1))
    if have == old:
        if not dry:
            open(p, 'w').write(t.replace('type="%d"' % old, 'type="%d"' % new))
    elif have != new:
        print('ERROR %s has look %d, the map knows %d and %d' % (name, have, old, new)); bad += 1
sys.exit(1 if bad else 0)
'''

# a map step: needs the look the donor step wrote and the map, and writes both the map and its spawn file
MAPSTEP = '''import os, sys
data = sys.argv[1]
if 'type="3408"' not in open(os.path.join(data, 'monster', 'banshee.xml')).read():
    print('ERROR the donor step has not run'); sys.exit(1)
for name, text in (('w.otbm', 'new map'), ('w-spawn.xml', 'new spawns')):
    p = os.path.join(data, 'world', name)
    if open(p).read() != text:
        open(p, 'w').write(text)
'''

root = tempfile.mkdtemp(prefix='install_lookchain_test_')
try:
    tools = os.path.join(root, 'tools')
    os.makedirs(tools)
    open(os.path.join(tools, 'base.py'), 'w').write(BASE)
    open(os.path.join(tools, 'donor.py'), 'w').write(DONOR)
    open(os.path.join(tools, 'mapstep.py'), 'w').write(MAPSTEP)
    fake = {'patch_map_fixes.py': os.path.join(tools, 'mapstep.py'),
            'patch_base_looks.py': os.path.join(tools, 'base.py'), 'install_monster_donor_looks.py': os.path.join(tools, 'donor.py')}
    real_tool = I.tool
    I.tool = lambda name: fake.get(name, real_tool(name))

    # an installed server: the later pairs' looks are on the files (Banshee 3744 of pair 86, Infernal Phantom 3588 of pair 81)
    server = os.path.join(root, 'server')
    os.makedirs(os.path.join(server, 'data', 'monster'))
    open(os.path.join(server, 'config.lua'), 'w').write('mapName = "w"\nchaosClientPair = 121\n')
    for name, look in (('banshee', 3744), ('infernal_phantom', 3588)):
        open(os.path.join(server, 'data', 'monster', name + '.xml'), 'w').write('<monster><look type="%d"/></monster>\n' % look)

    os.makedirs(os.path.join(server, 'data', 'world'))
    open(os.path.join(server, 'data', 'world', 'w.otbm'), 'w').write('old map')
    open(os.path.join(server, 'data', 'world', 'w-spawn.xml'), 'w').write('old spawns')

    def files():
        out = {}
        for dp, _dn, fs in os.walk(server):
            for n in fs:
                p = os.path.join(dp, n)
                out[os.path.relpath(p, server).replace(os.sep, '/')] = open(p).read()
        return out

    def run(*args):
        """(exit code, output)"""
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            rc = I.main([server] + list(args))
        return rc, text.getvalue()

    def summary(text):
        return int(re.search(r'^Summary: (\d+) file', text, re.M).group(1))

    # the sql step: a client that must not run in a dry run
    I.sql_files = lambda ctx: [os.path.join(root, 'chaos.sql')]
    only = ['--only', 'baselooks,monsterdonorlooks,mapfixes']
    before = files()
    rc, text = run('--dry-run', '--only', 'baselooks,monsterdonorlooks,mapfixes,sql', '--mysql', os.path.join(root, 'no-such-client'))
    check(rc == 0, 'the dry run passes, each step on what the one before it wrote: %s' % text)
    check('(dry run) would run against' in text, 'the SQL is only listed: %s' % text)
    check(files() == before, 'the dry run leaves the real folder as it was')
    planned = summary(text)
    rc, text = run('--no-sql', *only)
    check(rc == 0, 'the real run passes: %s' % text)
    after = files()
    check('type="3408"' in after['data/monster/banshee.xml'] and 'type="3418"' in after['data/monster/infernal_phantom.xml'],
          'the real run moves both: %s' % after)
    check(after['data/world/w.otbm'] == 'new map', 'the real run writes the map')
    check(summary(text) == planned > 0, 'the dry run counted what the real run changed: %d, %d' % (planned, summary(text)))
    # a second run: baselooks puts the committed looks back and the donor step moves them on again, so nothing changed
    for args in (('--dry-run',), ()):
        rc, text = run('--no-sql', *args, *only)
        check(rc == 0 and files() == after, 'a second run %s passes and changes nothing' % (args or 'for real',))
        check(summary(text) == 0 and '2 file(s) rewritten by one step and put back by a later one' in text, 'its summary says 0: %s' % text)

    # the restore marker: a dry run restores the map on its copy only
    mp = os.path.join(server, 'data', 'world', 'w.otbm')
    open(mp + '.bak', 'w').write('base map')
    open(mp + I.RESTORE_SUFFIX, 'w').close()
    before = files()
    rc, text = run('--dry-run', '--no-sql', *only)
    check(rc == 0 and 'restored from w.otbm.bak' in text and files() == before, 'the marker: restored on the copy only: %s' % text)
    I.tool = real_tool
finally:
    shutil.rmtree(root, ignore_errors=True)

# a symbolic link in the server folder is copied as what it names: a write on the copy never lands in the real file. Skipped where the
# system lets no link be made
root = tempfile.mkdtemp(prefix='install_lookchain_link_')
try:
    outside = os.path.join(root, 'elsewhere', 'monster')
    os.makedirs(outside)
    open(os.path.join(outside, 'banshee.xml'), 'w').write('real')
    server = os.path.join(root, 'server')
    os.makedirs(os.path.join(server, 'data', 'scripts'))
    open(os.path.join(server, 'config.lua'), 'w').write('mapName = "w"\n')
    try:
        os.symlink(outside, os.path.join(server, 'data', 'monster'), target_is_directory=True)
        os.symlink(os.path.join(outside, 'banshee.xml'), os.path.join(server, 'data', 'scripts', 'one.lua'))
        os.symlink(os.path.join(root, 'gone'), os.path.join(server, 'data', 'scripts', 'dangling.lua'))
        linked = True
    except (OSError, NotImplementedError, AttributeError):
        linked = False
        testskip.skip('symlinks', 'the copy of linked files')
    if linked:
        copy = I.make_dry_copy(server, os.path.join(root, 'tmp'))
        for rel in ('monster/banshee.xml', 'scripts/one.lua'):
            p = os.path.join(copy, 'data', *rel.split('/'))
            check(open(p).read() == 'real', 'the copy holds the linked file: ' + rel)
            open(p, 'w').write('changed on the copy')
        check(open(os.path.join(outside, 'banshee.xml')).read() == 'real', 'the real file behind the link stays')
finally:
    shutil.rmtree(root, ignore_errors=True)

# no step may only report again: the next one would read files of before it
for n in I.STEPS:
    src = inspect.getsource(getattr(I, 'step_' + n))
    check("ctx['dry']" not in src and "ctx.get('dry" not in src and "'--dry-run'" not in src, 'step %s has a dry form of its own' % n)

if failed:
    sys.exit(1)
print('install_all_lookchain_test: ok')
