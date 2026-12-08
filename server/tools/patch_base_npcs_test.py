#!/usr/bin/env python3
"""Tests of tools/patch_base_npcs.py step 5 (an NPC script name in another letter case than its file) and step 6
(talkState compared with a number before the player has one) and step 7 (Player methods no library defines)."""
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

# ---------------------------------------------------------------- step 7
NPC_LUA = 'function msgcontains(message, keyword)\n\treturn true\nend\n'
new, status = P.patch_npc_methods(NPC_LUA)
check(status == 'patched' and new.startswith(NPC_LUA) and P.METHODS_MARK in new, 'step 7 appends the block')
check(P.patch_npc_methods(new) == (new, 'already'), 'step 7: a second run changes nothing')
check(P.patch_npc_methods('-- other\n')[1].startswith('unexpected'), 'step 7: an unknown npc.lua is left alone')
check(P.patch_npc_methods(NPC_LUA.rstrip('\n'))[0].count('\nend\n\n' + P.METHODS_MARK) == 1, 'step 7: no final newline')

MOCK = ('Player = {}\nPlayer.__index = Player\n'
        'function Player.getItemCount(self, id) return self.items[id] or 0 end\n'
        'function Player.getStorageValue(self, key) return self.storage[key] or -1 end\n'
        'Storage = {WhatAFoolishQuest = {Questline = 3900, CookieDelivery = {A = 3925, B = 3926, C = 3927}}}\n')
RUN = ('local p = setmetatable({items = {}, storage = {}}, Player)\n'
       'local out = {tostring(p:hasRookgaardShield()), p:getCookiesDelivered()}\n'
       'p.items[2530] = 1\np.storage[3925], p.storage[3927], p.storage[3900] = 1, 1, 1\n'
       'out[#out + 1] = tostring(p:hasRookgaardShield())\nout[#out + 1] = p:getCookiesDelivered()\n'
       'Storage = nil\nout[#out + 1] = p:getCookiesDelivered()\n'
       'print(table.concat(out, " "))\n')
KEEP = 'function Player.hasRookgaardShield(self) return "own" end\n'
for lua in ('lua5.3', 'luajit'):
    if shutil.which(lua):
        r = subprocess.run([lua, '-e', MOCK + new + RUN], capture_output=True, text=True)
        check(r.returncode == 0 and r.stdout.strip() == 'false 0 true 2 0', '%s runs the step 7 methods: %r %r'
              % (lua, r.stdout, r.stderr))
        r = subprocess.run([lua, '-e', MOCK + NPC_LUA + RUN], capture_output=True, text=True)
        check(r.returncode != 0 and 'hasRookgaardShield' in r.stderr, '%s: the stock lib fails as on the server' % lua)
        r = subprocess.run([lua, '-e', MOCK + KEEP + new + 'print(Player.hasRookgaardShield({}))'],
                           capture_output=True, text=True)
        check(r.returncode == 0 and r.stdout.strip() == 'own', '%s: a method defined elsewhere is kept' % lua)

# ---------------------------------------------------------------- step 8: marriage (O935)
# a synthetic script made of the lines the step looks for (no other base text)
LYNDA = '-- x\n' + '\n'.join(old.rstrip('\n') for old, _ in P.LYNDA_EDITS) + '\n-- y\n'
new, status = P.patch_lynda(LYNDA)
check(status == 'patched' and P.LYNDA_MARK in new, 'step 8 patches the priest script')
check("msg = msg .. '" not in new, 'step 8: the reply no longer repeats the player\'s words')
check('ChaosMarriage.refusal(player, candidate)' in new and 'ChaosMarriage.payDivorce(player)' in new
      and 'ChaosMarriage.divorceFeeNote(player)' in new, 'step 8: the refusal and the fee hooks')
check(P.patch_lynda(new) == (new, 'already'), 'step 8 is idempotent')
broken = LYNDA.replace("msg = msg .. ' So this", "msg = msg .. 'So this")
check(P.patch_lynda(broken)[1].startswith('unexpected') and P.patch_lynda(broken)[0] == broken,
      'step 8: a script that differs is left alone')
check(P.patch_lynda(LYNDA.replace('\n', '\r\n'))[1] == 'patched', 'step 8: CRLF')
new, status = P.patch_npc_marriage(NPC_LUA)
check(status == 'patched' and new.endswith(P.MARRIAGE_LOAD + '\n'), 'step 8 loads chaos_marriage.lua from npc.lua')
check(P.patch_npc_marriage(new) == (new, 'already'), 'step 8 npc.lua is idempotent')
for lua in ('lua5.3', 'luajit'):
    if shutil.which(lua):
        # the inserted refusal lines parse inside a function (the whole script is base text, never in the repo)
        r = subprocess.run([lua, '-e', 'local s = [==[' + P.LYNDA_EDITS[3][1] + ']==] assert(load("local player, cid, message, keywordHandler, npcHandler; local function f()\\n" .. s .. "\\nend"))'],
                           capture_output=True, text=True)
        check(r.returncode == 0, '%s parses the refusal insertion: %r' % (lua, r.stderr))

print('patch_base_npcs_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
