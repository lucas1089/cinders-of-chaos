#!/usr/bin/env python3
"""Test of patch_base_npc_buy.py (O1267) on the base npchandler.lua lines, run in Lua on a mock clock before and after the patch: two
purchases 350 ms apart (the second refused with a word, nothing charged) and 900 ms apart (both delivered), a burst, two characters,
a clock set back, sales; the marker, idempotent, CRLF, a file without the block left alone, --dry-run, bad args, the install step.
Run: python3 -I server/tools/patch_base_npc_buy_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_base_npc_buy.py')
sys.path.insert(0, HERE)
import patch_base_npc_buy as P  # noqa: E402

# the base lines (data/npc/lib/npcsystem/npchandler.lua), cut to the purchase and the sale
STOCK = '''if NpcHandler == nil then
	local storage, duration = 1.4, 0.8
	NpcHandler = {}

	-- Handles onBuy events. If you wish to handle this yourself, use the CALLBACK_ONBUY callback.
	function NpcHandler:onBuy(creature, itemid, subType, amount, ignoreCap, inBackpacks)
		local cid = creature:getId()
		if (os.time() - getPlayerStorageValue(cid, storage)) >= duration then
			PlayerSetStorageValue(cid, storage, os.time()) -- DELAY PRA COMPRAR 
			local callback = self:getCallback(CALLBACK_ONBUY)
			if callback == nil or callback(cid, itemid, subType, amount, ignoreCap, inBackpacks) then
				if self:processModuleCallback(CALLBACK_ONBUY, cid, itemid, subType, amount, ignoreCap, inBackpacks) then
					--
				end
			end
		else
			return false
		end
	end

	-- Handles onSell events. If you wish to handle this yourself, use the CALLBACK_ONSELL callback.
	function NpcHandler:onSell(creature, itemid, subType, amount, ignoreCap, inBackpacks)
		local cid = creature:getId()
		local callback = self:getCallback(CALLBACK_ONSELL)
		if callback == nil or callback(cid, itemid, subType, amount, ignoreCap, inBackpacks) then
			if self:processModuleCallback(CALLBACK_ONSELL, cid, itemid, subType, amount, ignoreCap, inBackpacks) then
				--
			end
		end
	end
end
'''

# each case: a fresh server, purchases (b) and sales (s) of a character at a time in ms; prints "items gold words"
RUN = r'''
local clock, stores, bag, gold, said = 0, {}, 0, 0, {}
os.time = function() return math.floor(clock / 1000) end
if arg[2] ~= "old engine" then os.mtime = function() return clock end end
function getPlayerStorageValue(cid, k) return stores[cid] or -1 end
function PlayerSetStorageValue(cid, k, v) stores[cid] = v end
function selfSay(text, cid) said[#said + 1] = text end
if arg[2] == "i18n" then ChaosI18n = {npcText = function(cid, text) return "PT " .. text end} end
CALLBACK_ONBUY, CALLBACK_ONSELL = 1, 2
local function run(acts)
	NpcHandler, stores, bag, gold, said = nil, {}, 0, 1000, {}
	dofile(arg[1])
	function NpcHandler:getCallback() end
	function NpcHandler:processModuleCallback(what, cid, id, sub, amount)
		local way = what == CALLBACK_ONBUY and 1 or -1
		bag, gold = bag + way * amount, gold - way * amount * 50
		return true
	end
	for _, a in ipairs(acts) do
		clock = 1700000000000 + a[2]
		local who = {getId = function() return a[3] or 7 end}
		NpcHandler[a[1] == "b" and "onBuy" or "onSell"](NpcHandler, who, 7620, 0, 1, false, false)
	end
	io.write(bag, " ", gold, " ", #said, "; ")
	return said[1]
end
local word = run({{"b", 100}, {"b", 450}}) -- 350 ms
run({{"b", 100}, {"b", 1000}}) -- 900 ms, over the turn of a second
run({{"b", 50}, {"b", 950}}) -- 900 ms inside one second
run({{"b", 900}, {"b", 1250}}) -- 350 ms over the turn of a second
run({{"b", 0}, {"b", 800}}) -- the wait exactly
local burst = {}
for i = 0, 99 do burst[#burst + 1] = {"b", i * 10} end -- 100 requests in a second
run(burst)
run({{"b", 0}, {"b", 100, 8}}) -- two characters
run({{"b", 9000}, {"b", 100}}) -- a clock set back
run({{"s", 0}, {"s", 100}, {"b", 150}, {"s", 200}}) -- sales have no wait, and none for a purchase after them
print(word or "")
'''
#        350 ms    900 ms    in one s  over turn  800 ms    burst      two       back      sales
FIXED = '1 950 1; 2 900 0; 2 900 0; 1 950 1; 2 900 0; 2 900 4; 2 900 0; 2 900 0; -2 1100 0; '
OLD = '1 950 0; 2 900 0; 1 950 0; 2 900 0; 1 950 0; 1 950 0; 2 900 0; 1 950 0; -2 1100 0; '

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)
    return cond


def lua_run(text, lua, mode=''):
    d = tempfile.mkdtemp()
    try:
        f, r = os.path.join(d, 'npchandler.lua'), os.path.join(d, 'run.lua')
        with open(f, 'w', newline='') as h:
            h.write(text)
        with open(r, 'w') as h:
            h.write(RUN)
        p = subprocess.run([lua, r, f, mode], capture_output=True, text=True, timeout=30)
        return p.stdout.rstrip('\n') if p.returncode == 0 else 'ERR ' + p.stderr.strip()[:200]
    finally:
        shutil.rmtree(d)


def main():
    new, status = P.patch(STOCK)
    check(status == 'patched' and P.MARKER in new, 'patched: %s' % status)
    check(new[new.index('	-- Handles onSell'):] == STOCK[STOCK.index('	-- Handles onSell'):], 'the sale is untouched')
    check('storage' not in new[:new.index('	-- Handles onSell')].lower(), 'no storage is read or written')
    again, st2 = P.patch(new)
    check(st2 == 'already' and again == new, 'idempotent')
    crlf, st3 = P.patch(STOCK.replace('\n', '\r\n'))
    check(st3 == 'patched' and crlf == new.replace('\n', '\r\n'), 'CRLF kept')
    for what, text in (('no block', 'NpcHandler = {}\n'), ('another gate', STOCK.replace('>= duration', '> duration')),
                       ('no refusal', STOCK.replace('\t\telse\n\t\t\treturn false\n', ''))):
        check(P.patch(text) == (text, 'nothing'), what + ': left alone')

    ran = 0
    for lua in ('luajit', 'lua5.3'):
        if not testskip.which(lua):
            continue
        ran += 1
        for text, mode, want in ((STOCK, '', OLD), (new, '', FIXED + P.WORDS), (crlf, 'i18n', FIXED + 'PT ' + P.WORDS)):
            got = lua_run(text, lua, mode)
            check(got == want, '%s %s:\n  %s\n  %s' % (lua, mode or ('stock' if text == STOCK else 'patched'), got, want))
        got = lua_run(new, lua, 'old engine')
        check(got.startswith('1 950 1; 2 900 0; '), '%s without os.mtime: %s' % (lua, got))
    check(ran > 0, 'luajit or lua5.3 found')

    d = tempfile.mkdtemp()
    try:
        path = os.path.join(d, *P.FILE)
        os.makedirs(os.path.dirname(path))
        with open(path, 'w', newline='') as f:
            f.write(STOCK)

        def tool(*args):
            return subprocess.run([sys.executable, '-I', TOOL, *args], capture_output=True, text=True)

        def held():
            with open(path, newline='') as f:
                return f.read()
        out = tool(d, '--dry-run')
        check(out.returncode == 0 and 'dry run' in out.stdout and held() == STOCK, 'a dry run writes nothing')
        out = tool(d)
        check(out.returncode == 0 and held() == new, 'written')
        check('already' in tool(d).stdout and held() == new, 'second run: already')
        check(tool().returncode == 1, 'bad args')
        check(tool(os.path.join(d, 'none')).returncode == 1, 'no npchandler.lua')
    finally:
        shutil.rmtree(d)

    with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
        inst = f.read()
    check("tool('patch_base_npc_buy.py')" in inst and "'npcbuy'" in inst, 'install_all.py step npcbuy')
    with open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'i18n_strings.lua'), encoding='utf-8') as f:
        check('["%s"]' % P.WORDS in f.read(), 'the words have their Portuguese line')

    if fails:
        print('patch_base_npc_buy_test: %d FAILED' % fails)
        return 1
    print('patch_base_npc_buy_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
