#!/usr/bin/env python3
"""Test of the dry run of tools/install_all.py over the monster look steps (O1055): on an installed server the dry run stopped at
monsterdonorlooks (Banshee on 3744, Infernal Phantom on 3588) while the real run passed, since every look step got --dry-run and a
later step met the look an earlier one only reported (baselooks puts the committed look back). The look steps (LOOK_STEPS) now
write on the throwaway copy of a dry run, and the real folder stays as it was.

Two stand-in tools take the places of patch_base_looks.py and install_monster_donor_looks.py (their order and their rule: the
second one knows only the look the first one writes), so no base server is needed.

Run: python3 -I server/tools/install_all_lookchain_test.py (standard library only)."""
import inspect
import os
import shutil
import sys
import tempfile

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

root = tempfile.mkdtemp(prefix='install_lookchain_test_')
try:
    tools = os.path.join(root, 'tools')
    os.makedirs(tools)
    open(os.path.join(tools, 'base.py'), 'w').write(BASE)
    open(os.path.join(tools, 'donor.py'), 'w').write(DONOR)
    fake = {'patch_base_looks.py': os.path.join(tools, 'base.py'), 'install_monster_donor_looks.py': os.path.join(tools, 'donor.py')}
    real_tool = I.tool
    I.tool = lambda name: fake.get(name, real_tool(name))

    # an installed server: the later pairs' looks are on the files (Banshee 3744 of pair 86, Infernal Phantom 3588 of pair 81)
    server = os.path.join(root, 'server')
    os.makedirs(os.path.join(server, 'data', 'monster'))
    open(os.path.join(server, 'config.lua'), 'w').write('chaosClientPair = 121\n')
    for name, look in (('banshee', 3744), ('infernal_phantom', 3588)):
        open(os.path.join(server, 'data', 'monster', name + '.xml'), 'w').write('<monster><look type="%d"/></monster>\n' % look)

    def files():
        mon = os.path.join(server, 'data', 'monster')
        return {n: open(os.path.join(mon, n)).read() for n in sorted(os.listdir(mon))}

    only = ['--only', 'baselooks,monsterdonorlooks', '--no-sql', '--quiet']
    before = files()
    check(I.main([server, '--dry-run'] + only) == 0, 'the dry run of an installed server passes the donor step')
    check(files() == before, 'the dry run leaves the real folder as it was')
    check(I.main([server] + only) == 0, 'the real run passes')
    after = files()
    check('type="3408"' in after['banshee.xml'] and 'type="3418"' in after['infernal_phantom.xml'], 'the real run moves both: %s' % after)
    check(I.main([server, '--dry-run'] + only) == 0 and files() == after, 'a second dry run passes and writes nothing')
    I.tool = real_tool
finally:
    shutil.rmtree(root, ignore_errors=True)

# the flag: none on the dry copy, kept on the real folder and in a real run
srv = os.path.join(os.sep, 'srv', 'chaos')
check(I.look_dry_flag(os.path.join(os.sep, 'tmp', 'copy', 'data'), {'dry': True, 'server': srv}) == [], 'no --dry-run on the copy')
check(I.look_dry_flag(os.path.join(srv, 'data'), {'dry': True, 'server': srv}) == ['--dry-run'], '--dry-run on the real folder')
check(I.look_dry_flag(os.path.join(srv, 'data'), {'dry': False, 'server': srv}) == [], 'no flag in a real run')

# a copy whose look folder is a symbolic link out of it keeps --dry-run (make_dry_copy copies links as links): its writes would land
# in the real server's files. Skipped where the system lets no link be made
root = tempfile.mkdtemp(prefix='install_lookchain_link_')
try:
    outside = os.path.join(root, 'elsewhere', 'monster')
    os.makedirs(outside)
    open(os.path.join(outside, 'banshee.xml'), 'w').write('<monster><look type="3744"/></monster>\n')
    copy = os.path.join(root, 'copy', 'data')
    os.makedirs(os.path.join(copy, 'scripts', 'chaos'))
    try:
        os.symlink(outside, os.path.join(copy, 'monster'), target_is_directory=True)
        os.symlink(os.path.join(outside, 'banshee.xml'), os.path.join(copy, 'scripts', 'chaos', 'bounty_pool.lua'))
        linked = True
    except (OSError, NotImplementedError, AttributeError):
        linked = False
        print('SKIP: no symbolic link on this system')
    if linked:
        ctx = {'dry': True, 'server': srv}
        check(I.look_links_out(copy) == ['monster', 'scripts/chaos/bounty_pool.lua'], 'both links out are found: %s' % I.look_links_out(copy))
        check(I.look_dry_flag(copy, ctx) == ['--dry-run'] and ctx['look_links_out'], 'a copy that links out keeps --dry-run')
        os.makedirs(os.path.join(root, 'copy2', 'data', 'monster'))
        inside = os.path.join(root, 'copy2', 'data', 'monster', 'real.xml')
        open(inside, 'w').write('x')
        os.symlink(inside, os.path.join(root, 'copy2', 'data', 'monster', 'alias.xml'))
        check(I.look_links_out(os.path.join(root, 'copy2', 'data')) == [], 'a link inside the copy is fine')
        check(I.look_dry_flag(os.path.join(root, 'copy2', 'data'), {'dry': True, 'server': srv}) == [], 'no flag on that copy')
finally:
    shutil.rmtree(root, ignore_errors=True)

# every look step is on the list and asks look_dry_flag, and the list is in install order
uses = {n for n in I.STEPS if 'look_dry_flag' in inspect.getsource(getattr(I, 'step_' + n))}
check(uses == set(I.LOOK_STEPS), 'the steps that ask look_dry_flag are LOOK_STEPS: %s' % sorted(uses ^ set(I.LOOK_STEPS)))
check([s for s in I.STEPS if s in I.LOOK_STEPS] == list(I.LOOK_STEPS), 'LOOK_STEPS is in the order of STEPS')
src = {n: inspect.getsource(getattr(I, 'step_' + n)) for n in I.STEPS}
looky = {n for n, s in src.items() if "['--dry-run'] if ctx['dry']" in s and "real = os.path.join(ctx['server'], 'data')" not in s
         and "tool('install_monster_" in s}
check(not looky, 'no other monster look step on the copy keeps the plain --dry-run: %s' % sorted(looky))

if failed:
    sys.exit(1)
print('install_all_lookchain_test: ok')
