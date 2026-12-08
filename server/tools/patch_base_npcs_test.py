#!/usr/bin/env python3
"""Tests of tools/patch_base_npcs.py step 5 (an NPC script name in another letter case than its file) and step 6
(talkState compared with a number before the player has one)."""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_base_npcs as P  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL: ' + what)


XML = '<?xml version="1.0"?>\n<npc name="Addoner" script="addoner.lua" walkinterval="2000">\n</npc>\n'
new, old = P.fix_script_case(XML, {'Addoner.lua', 'other.lua'})
check(old == 'addoner.lua' and 'script="Addoner.lua"' in new and new.replace('Addoner.lua', 'addoner.lua', 1) == XML,
      'the real file name: %s' % new)
check(P.fix_script_case(new, {'Addoner.lua'}) == (new, None), 'a name that matches is left alone')
check(P.fix_script_case(XML, {'x.lua'}) == (XML, None), 'no file of that name: left alone (the engine reports it)')
check(P.fix_script_case(XML, {'Addoner.lua', 'ADDONER.lua'}) == (XML, None), 'two candidates: left alone')
check(P.fix_script_case('<npc name="A">\n</npc>\n', {'a.lua'})[1] is None, 'no script attribute')

root = tempfile.mkdtemp(prefix='npcs_test_')
try:
    os.makedirs(os.path.join(root, 'scripts'))
    open(os.path.join(root, 'scripts', 'Addoner.lua'), 'w').write('-- x\n')
    open(os.path.join(root, 'Addoner.xml'), 'w').write(XML)
    P.patch_script_case(root, dry=True)
    check(open(os.path.join(root, 'Addoner.xml')).read() == XML, 'dry run writes nothing')
    P.patch_script_case(root, dry=False)
    once = open(os.path.join(root, 'Addoner.xml')).read()
    check('script="Addoner.lua"' in once, 'written')
    P.patch_script_case(root, dry=False)
    check(open(os.path.join(root, 'Addoner.xml')).read() == once, 'a second run changes nothing')
finally:
    shutil.rmtree(root, ignore_errors=True)

# ---------------------------------------------------------------- step 6
QUENTIN = '    if msgcontains(msg, "yes") and talkState[talkUser] > 90 and talkState[talkUser] < 96 then\n'
new, n = P.fix_talkstate(QUENTIN)
check(n == 2 and new == ('    if msgcontains(msg, "yes") and (talkState[talkUser] or 0) > 90 '
                         'and (talkState[talkUser] or 0) < 96 then\n'), 'the Quentin line: %r' % new)
check(P.fix_talkstate(new) == (new, 0), 'a second run changes nothing')
EST1 = '        if (talkState[talkUser] > 133030 and talkState[talkUser] < 133237) then\n'
new, n = P.fix_talkstate(EST1)
check(n == 2 and new == ('        if ((talkState[talkUser] or 0) > 133030 and (talkState[talkUser] or 0) < 133237) then\n'),
      'the first estherya line: %r' % new)
EST2 = '            if talkState[talkUser] > 0 then\n'
check(P.fix_talkstate(EST2) == ('            if (talkState[talkUser] or 0) > 0 then\n', 1), 'the second estherya line')
check(P.fix_talkstate('if 5 <= talkState[cid] then')[0] == 'if 5 <= (talkState[cid] or 0) then', 'a right operand')
check(P.fix_talkstate('if talkState[cid]>=2 then')[0] == 'if (talkState[cid] or 0)>=2 then', 'no space, >=')
for same in ('if talkState[talkUser] == 1 then', 'if talkState[talkUser] ~= 2 then', 'talkState[talkUser] = 3',
             'if 1 == talkState[talkUser] then', 'if self.talkState[x] > 1 then', 'if x < talkState[a][b] then'):
    check(P.fix_talkstate(same) == (same, 0), 'left alone: ' + same)

LUA = ('local talkState, talkUser = {}, 7\n'
       'local function msgcontains(m, w) return m == w end\n'
       'local msg, said = "yes", "no"\n'
       + QUENTIN.strip() + '\n said = "deal"\n end\n'
       + EST2.strip() + '\n said = "x"\n end\n'
       'talkState[talkUser] = 93\n'
       + QUENTIN.strip() + '\n said = "deal"\n end\n'
       'print(said)\n')
for lua in ('lua5.3', 'luajit'):
    if shutil.which(lua):
        r = subprocess.run([lua, '-e', P.fix_talkstate(LUA)[0]], capture_output=True, text=True)
        check(r.returncode == 0 and r.stdout.strip() == 'deal', '%s runs the patched lines: %r %r' % (lua, r.stdout, r.stderr))
        r = subprocess.run([lua, '-e', LUA], capture_output=True, text=True)
        check(r.returncode != 0 and 'compare' in r.stderr, '%s: the stock lines fail as on the server' % lua)

root = tempfile.mkdtemp(prefix='npcs_test6_')
try:
    os.makedirs(os.path.join(root, 'scripts'))
    path = os.path.join(root, 'scripts', 'Quentin.lua')
    with open(path, 'w', newline='') as f:
        f.write('-- x\r\n' + QUENTIN.replace('\n', '\r\n'))
    before = open(path, newline='').read()
    P.patch_talkstate(root, dry=True)
    check(open(path, newline='').read() == before, 'step 6 dry run writes nothing')
    P.patch_talkstate(root, dry=False)
    once = open(path, newline='').read()
    check('(talkState[talkUser] or 0) > 90' in once and once.count('\r\n') == 2, 'step 6 written, CRLF kept')
    P.patch_talkstate(root, dry=False)
    check(open(path, newline='').read() == once, 'step 6: a second run changes nothing')
finally:
    shutil.rmtree(root, ignore_errors=True)

print('patch_base_npcs_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
