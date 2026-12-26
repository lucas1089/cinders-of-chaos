#!/usr/bin/env python3
"""Tests of tools/patch_base_npcs.py step 5 (an NPC script name in another letter case than its file), step 6
(talkState compared with a number before the player has one), step 7 (Player methods no library defines), step 8
(marriage) and steps 9-14 (Cael, Hjaern, message classes, Eruaran's texts and addons, Black Bert)."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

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
    if testskip.which(lua):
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
    if testskip.which(lua):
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
WORDS = [old.rstrip('\n') for old, _ in P.LYNDA_EDITS]
LYNDA = ('-- x\n' + '\n'.join(WORDS[:4]) + '\n' + P.LYNDA_DIALOG_START + '\nlocal function removeEngage()\nend\nend\n'
         'local function confirmDivorce()\nlocal function divorce()\n' + '\n'.join(WORDS[4:]) + '\nend\nend\n'
         + P.LYNDA_DIALOG_END + ', x)\n' + ''.join(old for old, _ in P.LYNDA_NODES) + '-- y\n')
new, status = P.patch_lynda(LYNDA)
check(status == 'patched' and P.LYNDA_MARK in new, 'step 8 patches the priest script')
check("msg = msg .. '" not in new, 'step 8: the reply no longer repeats the player\'s words')
check('ChaosMarriage.refusal(player, candidate)' in new and 'ChaosMarriage.payDivorce(player)' in new
      and 'ChaosMarriage.divorceFeeNote(player)' in new, 'step 8: the refusal and the fee hooks')
check(P.patch_lynda(new) == (new, 'already'), 'step 8 is idempotent')
# O1168: a server that has the words and the fee of before gets the new remove and divorce dialog
words, status = P.patch_lynda_words(LYNDA)
check(status == 'patched' and P.LYNDA_DIALOG_MARK not in words, 'step 8: the script of an earlier install')
check(P.patch_lynda(words) == (new, 'patched'), 'step 8: an earlier install ends at the same script')
odd = words.replace(P.LYNDA_NODES[0][0], '')
check(P.patch_lynda(odd)[1].startswith('unexpected') and P.patch_lynda(odd)[0] == odd, 'step 8: another dialog is left alone')
# the dialog itself, on a small keyword tree: one answer gives and takes once
DIALOG = '''
PROPOSED_STATUS, MARRIED_STATUS, ITEM_WEDDING_RING = 1, 3, 2121
local status, spouse, items, gold, said = {[7] = 1, [8] = 3, [9] = 3}, {[7] = 9, [8] = 9, [9] = 8}, {}, 30000, {}
function getPlayerMarriageStatus(g) return status[g] end
function getPlayerSpouse(g) return spouse[g] end
function setPlayerMarriageStatus(g, v) status[g] = v end
function setPlayerSpouse(g, v) spouse[g] = v end
function getPlayerNameById(g) return 'P' .. tostring(g) end
function doPlayerAddItem(_, id, n) items[id] = (items[id] or 0) + n end
function Player(cid) return {getGuid = function() return cid end} end
ChaosMarriage = {divorceFeeNote = function() return '' end, divorceFeeMissing = function() return 'fee' end,
    payDivorce = function() if gold < 10000 then return false end gold = gold - 10000 return true end}
StdModule = {say = function() return true end}
local npcHandler = {isFocused = function() return true end, say = function(_, t) said[#said + 1] = t end}
local at, root = nil, {children = {}}
local function add(node, words, fn) local c = {word = words[1], fn = fn, children = {}, parent = node} table.insert(node.children, c)
    function c:addChildKeyword(w, f) return add(self, w, f) end return c end
local keywordHandler = {addKeyword = function(_, w, f) return add(root, w, f) end}
function keywordHandler:moveUp(cid, steps) assert(type(steps) == 'number') for _ = 1, steps do at = at.parent or root end end
at = root
local function hear(cid, text)
    for _, node in ipairs({at, root}) do
        for _, c in ipairs(node.children) do
            if c.word == text then at = c if c.fn(cid, text, {}, {}, c) then return end end
        end
    end
end
%s
%s
hear(7, 'remove') for _ = 1, 5 do hear(7, 'yes') end
assert(items[2121] == 1 and items[10503] == 1 and status[7] == 0, 'one ring and one box for one proposal')
at = root hear(7, 'remove') hear(7, 'yes')
assert(items[2121] == 1, 'nothing without a proposal')
hear(8, 'divorce') hear(8, 'no') at = root hear(8, 'divorce') hear(8, 'divorce') hear(8, 'yes') hear(8, 'yes')
assert(gold == 20000 and status[8] == 0 and status[9] == 0, 'the fee once, both free: ' .. gold)
print('ok')
''' % (P.LYNDA_DIALOG, ''.join(n for _, n in P.LYNDA_NODES))
for lua in ('lua5.3', 'luajit'):
    if testskip.which(lua):
        r = subprocess.run([lua, '-e', DIALOG], capture_output=True, text=True)
        check(r.returncode == 0 and r.stdout.strip() == 'ok', '%s: the priest answers once: %r %r' % (lua, r.stdout, r.stderr))
broken = LYNDA.replace("msg = msg .. ' So this", "msg = msg .. 'So this")
check(P.patch_lynda(broken)[1].startswith('unexpected') and P.patch_lynda(broken)[0] == broken,
      'step 8: a script that differs is left alone')
check(P.patch_lynda(LYNDA.replace('\n', '\r\n'))[1] == 'patched', 'step 8: CRLF')
new, status = P.patch_npc_marriage(NPC_LUA)
check(status == 'patched' and new.endswith(P.MARRIAGE_LOAD + '\n'), 'step 8 loads chaos_marriage.lua from npc.lua')
check(P.patch_npc_marriage(new) == (new, 'already'), 'step 8 npc.lua is idempotent')
for lua in ('lua5.3', 'luajit'):
    if testskip.which(lua):
        # the inserted refusal lines parse inside a function (the whole script is base text, never in the repo)
        r = subprocess.run([lua, '-e', 'local s = [==[' + P.LYNDA_EDITS[3][1] + ']==] assert(load("local player, cid, message, keywordHandler, npcHandler; local function f()\\n" .. s .. "\\nend"))'],
                           capture_output=True, text=True)
        check(r.returncode == 0, '%s parses the refusal insertion: %r' % (lua, r.stderr))

# ---------------------------------------------------------------- steps 9-12: single scripts (synthetic, no base text)
def lua_ok(code, expect):
    for lua in ('lua5.3', 'luajit'):
        if testskip.which(lua):
            r = subprocess.run([lua, '-e', code], capture_output=True, text=True)
            check(r.returncode == 0 and r.stdout.strip() == expect, '%s: %r %r' % (lua, r.stdout, r.stderr))


# step 9: Cael
CAEL = ('local function getTable(player)\n'
        '\tlocal itemsList = {\n'
        '\t\t' + P.CAEL_PRICES[0][0] + ',\n'
        '\t\t' + P.CAEL_PRICES[1][0] + '\n'
        '\t}\n'
        '\treturn itemsList\n'
        'end\n\n'
        + P.CAEL_CALLBACK +
        '\tlocal items = setNewTradeTable(getTable(nil))\n'
        '\treturn items[3952].buyPrice .. " " .. items[3953].buyPrice .. " " .. items[3952].realName\n'
        'end\n')
for eol in ('\n', '\r\n'):
    src = CAEL.replace('\n', eol)
    new, status = P.patch_cael(src)
    check(status == 'patched' and P.CAEL_MARK in new and 'buy=5000' in new and 'buy=1,000' not in new,
          'step 9 patches Cael (%r): %s' % (eol, status))
    check(new.count('\r\n') == new.count('\n') if eol == '\r\n' else '\r' not in new, 'step 9 keeps the line ends')
    check(P.patch_cael(new) == (new, 'already'), 'step 9 is idempotent (%r)' % eol)
new = P.patch_cael(CAEL)[0]
lua_ok(new + 'print(creatureSayCallback(1, 1, "trade"))', '5000 1000 Didgeridoo')
for lua in ('lua5.3', 'luajit'):
    if testskip.which(lua):
        r = subprocess.run([lua, '-e', CAEL + 'print(creatureSayCallback(1, 1, "trade"))'],
                           capture_output=True, text=True)
        check(r.returncode != 0 and 'setNewTradeTable' in r.stderr, '%s: the stock Cael fails as on the server' % lua)
own = CAEL.replace(P.CAEL_CALLBACK, 'local function setNewTradeTable(t) return t end\n' + P.CAEL_CALLBACK)
check(P.patch_cael(own) == (own, P.patch_cael(own)[1]) and P.patch_cael(own)[1].startswith('unexpected'),
      'step 9: a script that defines setNewTradeTable is left alone')
odd = CAEL.replace('buy=1,000', 'buy=900')
check(P.patch_cael(odd)[1].startswith('unexpected') and P.patch_cael(odd)[0] == odd, 'step 9: a changed shop row')

# step 10: Hjaern
HJ = ('local player = nil\nif x then\n\t' + P.HJAERN_OLD + '\n\t\tsay()\n\tend\nend\n')
new, status = P.patch_hjaern(HJ)
check(status == 'patched' and P.HJAERN_NEW in new and 'layer:' not in new.replace('player:', ''), 'step 10 patches')
check(P.patch_hjaern(new) == (new, 'already'), 'step 10 is idempotent')
new, status = P.patch_hjaern(HJ.replace('\n', '\r\n'))
check(status == 'patched' and new.count('\r\n') == HJ.count('\n'), 'step 10: CRLF')
check(P.patch_hjaern('-- other\n')[1].startswith('unexpected'), 'step 10: another script is left alone')
lua_ok('local removed = 0\nlocal player = {removeItem = function(self, id, n) removed = n return true end}\n'
       'local x = true\nlocal function say() end\n' + P.patch_hjaern(HJ)[0].replace('local player = nil\n', '')
       + 'print(removed)', '5')

# step 11: message classes
MSG = ('\treturn player:sendTextMessage(MESSAGE_FAILURE, "cap")\n'
       '\treturn player:sendTextMessage(MESSAGE_TRADE,\n'
       '\tlocal keep = MESSAGE_TRADE_X, Chaos.MESSAGE_TRADE\n')
new, n = P.fix_message_classes(MSG)
check(n == 2 and 'sendTextMessage(MESSAGE_STATUS_SMALL, "cap")' in new and 'sendTextMessage(MESSAGE_INFO_DESCR,' in new
      and 'MESSAGE_TRADE_X, Chaos.MESSAGE_TRADE' in new, 'step 11 replaces the two names: %r' % new)
check(P.fix_message_classes(new) == (new, 0), 'step 11 is idempotent')
own = 'MESSAGE_TRADE = MESSAGE_INFO_DESCR\n' + MSG
check(P.fix_message_classes(own) == (own, 0), 'step 11: a script that defines the name is left alone')
check(P.fix_message_classes('if MESSAGE_TRADE == nil then end\n')[1] == 1, 'step 11: == is no definition')
root = tempfile.mkdtemp(prefix='npcs_test11_')
try:
    os.makedirs(os.path.join(root, 'scripts'))
    path = os.path.join(root, 'scripts', 'shop.lua')
    with open(path, 'w', newline='') as f:
        f.write(MSG.replace('\n', '\r\n'))
    P.patch_message_classes(root, dry=True)
    check(open(path, newline='').read() == MSG.replace('\n', '\r\n'), 'step 11 dry run writes nothing')
    P.patch_message_classes(root, dry=False)
    once = open(path, newline='').read()
    check('MESSAGE_STATUS_SMALL' in once and once.count('\r\n') == 3, 'step 11 written, CRLF kept')
    P.patch_message_classes(root, dry=False)
    check(open(path, newline='').read() == once, 'step 11: a second run changes nothing')
finally:
    shutil.rmtree(root, ignore_errors=True)

# step 12: Eruaran
ER = ('local npcHandler = {}\n\ndream     = 23042\n\nlocal said = {}\n'
      'local function selfSay(t) said[#said + 1] = tostring(t) end\n'
      'function dreamFirst()\n\tselfSay(newaddon, 1)\n\tselfSay(noitems, 1)\n\tselfSay(already, 1)\nend\n')
for eol in ('\n', '\r\n'):
    src = ER.replace('\n', eol)
    new, status = P.patch_eruaran(src)
    check(status == 'patched' and P.ERUARAN_MARK in new, 'step 12 patches Eruaran (%r)' % eol)
    check(('\r' not in new) if eol == '\n' else new.count('\r\n') == new.count('\n'), 'step 12 keeps the line ends')
    check(P.patch_eruaran(new) == (new, 'already'), 'step 12 is idempotent (%r)' % eol)
lua_ok(P.patch_eruaran(ER)[0] + '_G.newaddon = nil\ndreamFirst()\nprint(table.concat(said, "|"))',
       "Here you are, enjoy your brand new addon!|You do not have all the required items.|"
       "It seems you already have this addon, don't you try to mock me son!")
lua_ok(ER + 'dreamFirst()\nprint(table.concat(said, "|"))', 'nil|nil|nil')
check(P.patch_eruaran(ER.replace('23042', '23043'))[1].startswith('unexpected'), 'step 12: no anchor line')
own = "newaddon = 'x'\n" + ER
check(P.patch_eruaran(own) == (own, P.patch_eruaran(own)[1]) and P.patch_eruaran(own)[1].startswith('unexpected'),
      'step 12: a script with its own texts is left alone')

# step 13: Eruaran's addons uncrossed (synthetic: only the lines the step looks for)
def dream_fn(name, item, n):
    return ('function %s(cid, message, keywords, parameters, node)\n'
            '    if getPlayerItemCount(cid,%s) >= 1 then \n'
            '    if PlayerRemoveItem(cid,%s,1) then \n'
            '        PlayerAddOutfit(cid, 577, %d)\n'
            '    end end\nend\n' % (name, item, item, n))


DREAM = ('local npcHandler = {}\n'
         + dream_fn('dreamFirst', P.DREAM_MASK, 1) + dream_fn('dreamSecond', P.DREAM_CLAW, 2)
         + 'local function greetCallback(cid)\nend\n'
         + '\t' + P.DREAM_KEYWORDS[0][0] + " Do you have them with you?'}) \n"
         + "    node1:addChildKeyword({'yes'}, dreamFirst, {}) \n"
         + '\t' + P.DREAM_KEYWORDS[1][0] + " Do you have them with you?'}) \n"
         + "    node2:addChildKeyword({'yes'}, dreamSecond, {}) \n")
for eol in ('\n', '\r\n'):
    src = DREAM.replace('\n', eol)
    new, status = P.patch_eruaran_addons(src)
    check(status == 'patched' and P.DREAM_MARK in new, 'step 13 patches Eruaran (%r): %s' % (eol, status))
    check(('\r' not in new) if eol == '\n' else new.count('\r\n') == new.count('\n'), 'step 13 keeps the line ends')
    check(P.patch_eruaran_addons(new) == (new, 'already'), 'step 13 is idempotent (%r)' % eol)
new = P.patch_eruaran_addons(DREAM)[0]
first = new[new.find('function dreamFirst'):new.find('function dreamSecond')]
second = new[new.find('function dreamSecond'):new.find('local function greetCallback')]
check('(cid,22609)' in first and '(cid,22609,1)' in first and '22610' not in first,
      'step 13: dreamFirst takes the claw')
check('(cid,22610)' in second and '(cid,22610,1)' in second and '22609' not in second,
      'step 13: dreamSecond takes the mask')
check("node1 = keywordHandler:addKeyword({'dream warden claw'}" in new
      and "node2 = keywordHandler:addKeyword({'dream warden mask'}" in new, 'step 13: claw opens node1, mask node2')
check(new.find(P.DREAM_MARK) < new.find('node1 = ') and new.count(P.DREAM_MARK) == 1, 'step 13: marker before node1')
odd = DREAM.replace('(cid,%s,1)' % P.DREAM_CLAW, '(cid,22611,1)')
check(P.patch_eruaran_addons(odd) == (odd, P.patch_eruaran_addons(odd)[1])
      and P.patch_eruaran_addons(odd)[1].startswith('unexpected'), 'step 13: a changed function is left alone')
odd = DREAM.replace("'dream warden mask'", "'dream mask'")
check(P.patch_eruaran_addons(odd)[1].startswith('unexpected') and P.patch_eruaran_addons(odd)[0] == odd,
      'step 13: a changed keyword is left alone')
lua_ok('local took = {}\nfunction getPlayerItemCount(cid, id) return 1 end\n'
       'function PlayerRemoveItem(cid, id, n) took[#took + 1] = id return true end\n'
       'function PlayerAddOutfit() end\nStdModule = {}\nkeywordHandler = {addKeyword = function() return '
       '{addChildKeyword = function() end} end}\n' + new
       + 'dreamFirst(1)\ndreamSecond(1)\nprint(table.concat(took, " "))',
       '22609 22610')

# step 14: Black Bert
BERT = ('local function setNewTradeTable(table)\n\tlocal items, item = {}\n'
        '\tfor i = 1, #table do\n\t\titem = table[i]\n'
        '\t\titems[item.id] = {itemId = item.id, ' + P.BERT_TABLE + ', subType = 0, realName = item.name}\n'
        '\tend\n\treturn items\nend\n'
        'local items = setNewTradeTable({{id = 7, buy = 600, name = "x"}})\n'
        'local item, money = 7, 1000\n'
        'if items[item].buybuy <= money then money = money - items[item].buybuy end\n'
        'local sold = items[item].sellbuy and items[item].sellbuy * 2 or 0\n'
        'print(money, sold)\n')
for eol in ('\n', '\r\n'):
    src = BERT.replace('\n', eol)
    new, status = P.patch_black_bert(src)
    check(status == 'patched' and 'buybuy' not in new and 'sellbuy' not in new
          and new.count('.buyPrice') == 2 and new.count('.sellPrice') == 2, 'step 14 patches (%r)' % eol)
    check(new.count('\r\n') == src.count('\r\n'), 'step 14 keeps the line ends')
    check(P.patch_black_bert(new) == (new, 'already'), 'step 14 is idempotent (%r)' % eol)
lua_ok(P.patch_black_bert(BERT)[0], '400\t0')
for lua in ('lua5.3', 'luajit'):
    if testskip.which(lua):
        r = subprocess.run([lua, '-e', BERT], capture_output=True, text=True)
        check(r.returncode != 0 and 'compare' in r.stderr, '%s: the stock Black Bert fails as on the server' % lua)
check(P.patch_black_bert('-- other\n')[1].startswith('unexpected'), 'step 14: another script is left alone')
odd = BERT.replace(P.BERT_TABLE, 'price = item.buy')
check(P.patch_black_bert(odd) == (odd, P.patch_black_bert(odd)[1])
      and P.patch_black_bert(odd)[1].startswith('unexpected'), 'step 14: a table without buyPrice is left alone')

# apply_script: a missing or different script is a WARNING, not a failure
root = tempfile.mkdtemp(prefix='npcs_test12_')
try:
    check(P.apply_script(os.path.join(root, 'Cael.lua'), P.patch_cael, False) == 'missing', 'apply_script: missing')
    path = os.path.join(root, 'Hjaern.lua')
    open(path, 'w').write('-- other\n')
    check(P.apply_script(path, P.patch_hjaern, False).startswith('unexpected')
          and open(path).read() == '-- other\n', 'apply_script: a different script is left alone')
    open(path, 'w').write(HJ)
    check(P.apply_script(path, P.patch_hjaern, True) == 'patched' and open(path).read() == HJ, 'apply_script: dry run')
    check(P.apply_script(path, P.patch_hjaern, False) == 'patched' and P.HJAERN_NEW in open(path).read(),
          'apply_script: written')
finally:
    shutil.rmtree(root, ignore_errors=True)

print('patch_base_npcs_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
