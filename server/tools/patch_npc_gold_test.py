#!/usr/bin/env python3
"""Test of patch_npc_gold.py (O1312) on the base NPC library's lines: the patched sale functions run in Lua with the real
data/lib/chaos_npc_gold.lua on a mock player (the trade window, the chat, a shop script of its own; a refused sale adds nothing; an
occupied town's price), a server without the library, idempotent, CRLF, a file without the stock lines, --dry-run, bad args, the step.
Run: python3 -I server/tools/patch_npc_gold_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_npc_gold.py')
sys.path.insert(0, HERE)
import patch_npc_gold as P  # noqa: E402

NPC = """-- Including the Advanced NPC System
function doPlayerSellItem(cid, itemid, count, cost)
	local player = Player(cid)
	if player:removeItem(itemid, count) then
		if not player:addMoney(cost) then
			error('Could not add money to ' .. player:getName() .. '(' .. cost .. 'gp)')
		end
		return true
	end
	return false
end
"""
MODULES = """ShopModule = {}
	function ShopModule:callbackOnBuy(cid)
		return true
	end
	function ShopModule:callbackOnSell(cid, itemid, subType, amount, ignoreEquipped, _)
		local shopItem = {sell = 10}
		local player = Player(cid)
		if player:removeItem(itemid, amount, subType, ignoreEquipped) then
			player:addMoney(%s)
			return true
		end
		return false
	end
"""
STOCK_PRICE = 'amount * shopItem.sell'
TAKEN_PRICE = 'amount * chaosOccupiedPrice(shopItem.sell, "sell")'
SCRIPT = """local items = {[7] = {itemId = 7, sellPrice = 25, realName = 'pelt'}}
function onSell(cid, item, subType, amount, ignoreEquipped)
	local player = Player(cid)
	if items[item].sellPrice then
		return
		player:removeItem(items[item].itemId, amount, -1, ignoreEquipped) and
		player:addMoney(items[item].sellPrice * amount) and

		player:sendTextMessage(1, 'You sold')
	end
	return true
end
"""
OTHER = "player:addMoney(500) -- a quest\n"
RUN = """
%s
local st, gold, has = {}, 0, true
local p = {getLevel = function() return 40 end, removeItem = function() return has end, getName = function() return "x" end,
	addMoney = function(_, n) gold = gold + n; return true end, sendTextMessage = function() return true end,
	getStorageValue = function(_, k) return st[k] or -1 end, setStorageValue = function(_, k, v) st[k] = v end}
Player = function() return p end
function chaosOccupiedPrice(n) return math.floor(n * 0.75) end
dofile(DATA .. "/npc/lib/npc.lua")
dofile(DATA .. "/npc/lib/npcsystem/modules.lua")
dofile(DATA .. "/npc/scripts/shop.lua")
local a = ShopModule:callbackOnSell(1, 7, -1, 3)
local b = doPlayerSellItem(1, 7, 1, 100)
local c = onSell(1, 7, -1, 2)
has = false
local d, e = ShopModule:callbackOnSell(1, 7, -1, 3), doPlayerSellItem(1, 7, 1, 100)
onSell(1, 7, -1, 2)
print(tostring(a), tostring(b), tostring(c), tostring(d), tostring(e), gold, st[7103442] or 0) -- level 40: the second band of goldBands
"""
failures = []


def check(ok, what):
    if not ok:
        failures.append(what)
        print('FAIL ' + what)


def tree(price=STOCK_PRICE, crlf=False, npc=NPC):
    data = tempfile.mkdtemp()
    os.makedirs(os.path.join(data, 'npc', 'lib', 'npcsystem'))
    os.makedirs(os.path.join(data, 'npc', 'scripts'))
    for rel, text in (('lib/npc.lua', npc), ('lib/npcsystem/modules.lua', MODULES % price), ('scripts/shop.lua', SCRIPT), ('scripts/quest.lua', OTHER)):
        with open(os.path.join(data, 'npc', *rel.split('/')), 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace('\n', '\r\n') if crlf else text)
    return data


def read_all(data):
    out = {}
    for base, _, names in os.walk(data):
        for n in names:
            with open(os.path.join(base, n), encoding='utf-8', newline='') as f:
                out[n] = f.read()
    return out


def tool(*args):
    r = subprocess.run([sys.executable, '-I', TOOL] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


def play(lua, data, lib=True):
    """runs the three sales from the server/ folder (the library reads the telemetry's bands there)"""
    head = '' if lib else 'local real = dofile; dofile = function(p) if p:find("chaos_npc_gold", 1, true) then error("none") end return real(p) end'
    code = 'DATA = [[%s]]\n' % data.replace(os.sep, '/') + RUN % head
    r = subprocess.run([lua, '-e', code], capture_output=True, text=True, cwd=os.path.join(HERE, '..'))
    return (r.stdout.split() or [r.stderr])


luas = [x for x in ('luajit', 'lua5.3') if testskip.which(x)]
for price, paid in ((STOCK_PRICE, 30), (TAKEN_PRICE, 21)):
    data = tree(price)
    for lua in luas:
        check(play(lua, data) == ['true', 'true', 'true', 'false', 'false', str(paid + 150), '0'], '%s: before the patch nothing is told' % lua)
    code, out = tool(data, '--dry-run')
    check(code == 0 and '3 file(s) patched' in out and P.MARK not in read_all(data)['npc.lua'], '--dry-run writes nothing')
    code, out = tool(data)
    after = read_all(data)
    check(code == 0 and '3 file(s) patched, 0 already' in out, 'three files patched: ' + out)
    check(after['quest.lua'] == OTHER, 'gold that is no sale is left alone')
    check('player:addMoney(%s)' % price in after['modules.lua'], 'the payment itself is untouched')
    for lua in luas:
        got = play(lua, data)
        check(got == ['true', 'true', 'true', 'false', 'false', str(paid + 150), str(paid + 150)], '%s: the three sales, the gold paid is the gold told: %s' % (lua, got))
        got = play(lua, data, lib=False)
        check(got == ['true', 'true', 'true', 'false', 'false', str(paid + 150), '0'], '%s: without the library the shops still sell: %s' % (lua, got))
    code, out = tool(data)
    check(code == 0 and '0 file(s) patched, 3 already' in out and read_all(data) == after, 'a second run changes nothing')
    shutil.rmtree(data)

data = tree(crlf=True)
check(tool(data)[0] == 0, 'CRLF patched')
check(all('\n' not in t.replace('\r\n', '') for t in read_all(data).values()), 'CRLF kept')
shutil.rmtree(data)
data = tree(npc='-- nothing here\n')
before = read_all(data)
code, out = tool(data)
check(code == 1 and 'WARNING' in out and read_all(data) == before, 'an unknown library: said, nothing half done')
shutil.rmtree(data)
check(tool()[0] == 1, 'bad args')
with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
    text = f.read()
check("STEPS.insert(STEPS.index('occupiedprices') + 1, 'npcgold')" in text and 'def step_npcgold(' in text, 'the install step')
print('patch_npc_gold_test: %d failure(s)%s' % (len(failures), '' if luas else ' (no Lua: the sales did not run)'))
sys.exit(1 if failures else 0)
