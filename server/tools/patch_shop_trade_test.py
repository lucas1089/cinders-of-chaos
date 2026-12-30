#!/usr/bin/env python3
"""Test of patch_shop_trade.py and data/lib/chaos_shop_trade.lua (O1329): base-like NPC scripts (gold, a coin item, a coin storage, a
window without functions) are patched and traded with in Lua on a mock player. After every trade the books are compared: what the
player gave against what it got. A trade that cannot be done in full changes nothing. Also: the rule for new NPC scripts (--check fails
on a window with functions of its own; the scripts of this repository have none), CRLF, idempotent, --dry-run, the step.
Run: python3 -I server/tools/patch_shop_trade_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_shop_trade.py')
sys.path.insert(0, HERE)
import patch_shop_trade as P  # noqa: E402

COIN = """local shop = {
	{id=7, buy=50, sell=25, name='wand'}, {id=8, buy=3, sell=1, name='shard'}, {id=9, buy=4, sell=0, name='token'}, {id=10, sell=5, name='relic'}
}
local function onBuy(cid, item, subType, amount) OLD = true end
local function onSell(cid, item, subType, amount) OLD = true end
function talk(cid)
	local player = Player(cid)
	local chaosCurrency = {code = "X", %s}
	ChaosNpcCurrency.announce(player, chaosCurrency)
	openShopWindow(cid, shop, ChaosNpcCurrency.wrap(onBuy, chaosCurrency), ChaosNpcCurrency.wrap(onSell, chaosCurrency))
end
"""
GOLD = """local function getTable(player)
	return {[0] = {id=11, buy=20, name='map'}, {id=7, buy=500, sell=100, name='wand'}, {id=8, buy=10, name='shard'}, {id=8, sell=2, name='shard'},
		{id=12, buy=30, subType=3, name='vial'}, {id=13, buy=60, name='ring'}, {id=14, buy=-1, sell=-1, name='odd'}}
end
function talk(cid)
	local player = Player(cid)
	local function onBuy(cid, item, subType, amount, ignoreCap, inBackpacks) OLD = true end
	local function onSell(cid, item, subType, amount, ignoreEquipped) OLD = true end
	openShopWindow(cid, getTable(player), onBuy, onSell)
end
"""
DEAD = """function talk(cid)
	local tradeItems = {}
	openShopWindow(cid, tradeItems, onBuy, onSell)
end
"""
NEW_NPC = """local function onSell(cid, item, subType, amount) Player(cid):addMoney(5) end
openShopWindow(cid, {}, nil, onSell) -- a new NPC that does not use the library
"""
INLINE = 'openShopWindow(cid, {}, function() end, nil)\n'
TALK = '-- openShopWindow(cid, list, onBuy, onSell) is the engine\'s\nlocal function onSell() end\n'
RUN = r"""
MESSAGE_INFO_DESCR, CONST_SLOT_BACKPACK = 22, 3
local STACK, FLUID, CHARGES, WEIGHT = {[8] = true, [9] = true, [50] = true}, {[12] = true}, {[13] = 5}, {[50] = 1}
local bad, n = {}, 0
local function is(got, want, what)
	n = n + 1
	if got ~= want then bad[#bad + 1] = what .. ": " .. tostring(got) .. " instead of " .. tostring(want) end
end
function ItemType(id)
	return {isStackable = function() return STACK[id] or false end, isFluidContainer = function() return FLUID[id] or false end,
		getCharges = function() return CHARGES[id] or 0 end, getWeight = function(_, k) return (WEIGHT[id] or 100) * (k or 1) end,
		getCapacity = function() return id == 1988 and 20 or 0 end, getName = function() return "Thing " .. id end, getPluralName = function() return "Things " .. id end}
end
Game = {createItem = function(id, sub) return {id = id, sub = sub, count = STACK[id] and sub or 1, addItemEx = function(self, it) self.inside = self.inside or {} self.inside[#self.inside + 1] = it end} end}
local p, told, floor, has, gold, store, room, cap, made, texts, window
local function add(id, k) has[id] = (has[id] or 0) + k end
local function new(items, opt)
	opt = opt or {}
	told, floor, has, gold, store, room, cap, made, texts, OLD = 0, 0, {}, opt.gold or 0, {[48078] = opt.coins}, opt.room or 40, opt.cap or 1e6, {}, {}, nil
	for id, k in pairs(items) do has[id] = k end
	return p
end
p = {getId = function() return 5 end, getTotalMoney = function() return gold end, addMoney = function(_, k) gold = gold + k return true end,
	removeTotalMoney = function(_, k) if REFUSE or k > gold then return false end gold = gold - k return true end,
	getItemCount = function(_, id) return has[id] or 0 end,
	removeItem = function(_, id, k, sub, worn) if REFUSE or k < 1 or (has[id] or 0) < k then return false end has[id] = has[id] - k return true end,
	addItem = function(_, id, k) add(id, k) return true end,
	addItemEx = function(_, it, drop)
		for _, x in ipairs(it.inside or {it}) do add(x.id, x.count) made[#made + 1] = x end
		if it.inside then BAGS = (BAGS or 0) + 1 end
		is(drop, true, "delivered or on the floor, never lost") return 0
	end,
	getStorageValue = function(_, k) return store[k] or -1 end, setStorageValue = function(_, k, v) store[k] = v return true end,
	getFreeCapacity = function() return cap end, getSlotItem = function() return {isContainer = function() return true end, getEmptySlots = function() return room end} end,
	sendTextMessage = function(_, _, text) texts[#texts + 1] = text return true end}
function Player(x) return (x == 5 or x == p) and p or nil end
function openShopWindow(_, list, buy, sell) window = {list = list, buy = buy, sell = sell} return true end
ChaosNpcCurrency = {announce = function(_, _, again) if again then told = told + 1 end end, wrap = function(fn) return fn end}
ChaosNpcGold = {sold = function(_, k) TELEMETRY = (TELEMETRY or 0) + k return true end}
function sendReputationToPlayer() REPUTATION = (REPUTATION or 0) + 1 end
local function buy(id, k, ignoreCap, bags, sub) return window.buy(p, id, sub or 0, k, ignoreCap or false, bags or false) end
local function sell(id, k, worn, sub) return window.sell(p, id, sub or 0, k, worn ~= false, false) end
local function same(what, items, money)
	for id, k in pairs(items) do is(has[id] or 0, k, what .. ": item " .. id) end
	is(MONEY(), money, what .. ": money")
end
local ODD = {0, -1, -5, 0.5, 1.5, 101, 1e9, 0 / 0, 1 / 0, "x", nil}

for _, kind in ipairs({"item", "storage", "gold"}) do
	MONEY = kind == "gold" and function() return gold end or kind == "item" and function() return has[50] or 0 end or function() return math.max(0, store[48078] or 0) end
	local function with(items, money, opt)
		opt = opt or {}
		opt.gold, opt.coins = money, money
		if kind == "item" then items[50] = money end
		new(items, opt)
	end
	local sellPrice, buyPrice = kind == "gold" and 100 or 25, kind == "gold" and 500 or 50
	dofile(DATA .. "/npc/scripts/" .. kind .. ".lua")
	window = nil talk(5) is(type(window), "table", kind .. ": the window opens")

	-- a sale: what the player has, what it has not, more than it has, what the shop does not take
	with({[7] = 3}, 10) is(sell(7, 2), true, kind .. ": sold") same(kind .. " sale", {[7] = 1}, 10 + 2 * sellPrice)
	is(texts[1]:find("Sold 2x wand for " .. 2 * sellPrice, 1, true) ~= nil, true, kind .. ": said: " .. tostring(texts[1]))
	is(sell(7, 2), false, kind .. ": more than carried") same(kind .. " more than carried", {[7] = 1}, 10 + 2 * sellPrice)
	with({}, 10) is(sell(7, 1), false, kind .. ": not carried") same(kind .. " not carried", {[7] = 0}, 10)
	with({[99] = 5}, 10) is(sell(99, 1), false, kind .. ": not on the list") same(kind .. " not on the list", {[99] = 5}, 10)
	local unsold = kind == "gold" and 11 or 9
	with({[unsold] = 5}, 10) is(sell(unsold, 1), false, kind .. ": no price") same(kind .. " no price", {[unsold] = 5}, 10)
	for i = 1, 11 do
		with({[7] = 200}, 1e6) is(sell(7, ODD[i]), false, kind .. ": odd amount " .. tostring(ODD[i])) same(kind .. " odd sale", {[7] = 200}, 1e6)
		with({}, 1e6) is(buy(7, ODD[i]), false, kind .. ": odd purchase " .. tostring(ODD[i])) same(kind .. " odd purchase", {[7] = 0}, 1e6)
	end
	-- the removal says no although the item is there
	with({[7] = 3}, 10) REFUSE = true is(sell(7, 1), false, kind .. ": removal refused") REFUSE = false same(kind .. " removal refused", {[7] = 3}, 10)

	-- a purchase: enough for one is not enough for all
	with({}, 10 * buyPrice) is(buy(7, 10), true, kind .. ": bought") same(kind .. " purchase", {[7] = 10}, 0)
	with({}, buyPrice) is(buy(7, 100), false, kind .. ": money for one") same(kind .. " money for one", {[7] = 0}, buyPrice)
	with({}, buyPrice) is(buy(7, 100, true, true), false, kind .. ": in backpacks") same(kind .. " in backpacks", {[7] = 0}, buyPrice)
	with({}, 0) is(buy(7, 1), false, kind .. ": no money") same(kind .. " no money", {[7] = 0}, 0)
	with({}, 1e6) is(buy(99, 1), false, kind .. ": not sold here") same(kind .. " not sold here", {[99] = 0}, 1e6)
	if kind ~= "gold" then with({}, 1e6) is(buy(10, 1), false, kind .. ": only bought here") same(kind .. " only bought here", {[10] = 0}, 1e6) end
	if kind ~= "storage" then with({}, 1e6) REFUSE = true is(buy(7, 1), false, kind .. ": charge refused") REFUSE = false same(kind .. " charge refused", {[7] = 0}, 1e6) end
	-- room and capacity
	with({}, 1e6, {room = 4}) is(buy(7, 5), false, kind .. ": no room") same(kind .. " no room", {[7] = 0}, 1e6)
	is(buy(7, 4), true, kind .. ": room for four") same(kind .. " room for four", {[7] = 4}, 1e6 - 4 * buyPrice)
	with({}, 1e6, {cap = 250}) is(buy(7, 3), false, kind .. ": too heavy") same(kind .. " too heavy", {[7] = 0}, 1e6)
	is(buy(7, 3, true), true, kind .. ": ignore capacity") same(kind .. " ignore capacity", {[7] = 3}, 1e6 - 3 * buyPrice)
	with({}, 1e6, {room = 2}) BAGS = 0 is(buy(7, 25, false, true), true, kind .. ": two bags") same(kind .. " two bags", {[7] = 25}, 1e6 - 25 * buyPrice) is(BAGS, 2, kind .. ": the bags")
	with({}, 1e6) is(buy(8, 100), true, kind .. ": a stack") is(made[1].count, 100, kind .. ": one stack") is(#made, 1, kind .. ": not a hundred")
	is(OLD, nil, kind .. ": the old functions are not used")
	is(told > 0, kind ~= "gold", kind .. ": the balance is sent again")
end

-- the coins need room of their own
dofile(DATA .. "/npc/scripts/item.lua") talk(5) MONEY = function() return has[50] or 0 end
new({[8] = 100, [50] = 0}, {room = 0}) is(sell(8, 100), false, "coins without room") same("coins without room", {[8] = 100}, 0)
new({[7] = 100, [50] = 0}, {room = 0}) is(sell(7, 100), true, "sold out of a full bag") same("sold out of a full bag", {[7] = 0}, 2500)
new({[7] = 1, [50] = 0}, {room = 0}) is(sell(7, 1, false), false, "maybe a worn one: no room is made") same("a worn one", {[7] = 1}, 0)
-- a storage never wraps
dofile(DATA .. "/npc/scripts/storage.lua") talk(5)
new({[7] = 1}, {coins = 1999999990}) is(sell(7, 1), false, "the top of a storage") is(store[48078], 1999999990, "the storage stays") is(has[7], 1, "and so does the item")
REPUTATION = 0 new({[7] = 1}, {}) sell(7, 1) is(store[48078], 25, "from nothing") is(REPUTATION, 1, "the reputation window")
-- gold: the telemetry, the row at index 0, two rows of one item, a full ring, the shop's own fluid whatever the client says
dofile(DATA .. "/npc/scripts/gold.lua") talk(5)
TELEMETRY = 0 new({[7] = 2, [8] = 50}) sell(7, 2) sell(8, 50) sell(7, 1) is(TELEMETRY, 300, "the telemetry hears the gold paid") is(gold, 300, "and no more")
new({}, {gold = 1000}) is(buy(11, 1), true, "the row at index 0") is(buy(8, 1), true, "one row buys, the other sells")
is(buy(13, 1, false, false, 99), true, "a ring") is(made[#made].sub, 5, "full charges, not the client's number")
is(buy(12, 1, false, false, 99), true, "a vial") is(made[#made].sub, 3, "the shop's fluid")
new({[14] = 1}, {gold = 1000}) is(buy(14, 1), false, "a price of -1: no purchase") is(sell(14, 1), false, "no sale") is(gold, 1000, "nothing paid")
window.sell(nil, 7, 0, 1) -- the player is gone: no error
window = nil dofile(DATA .. "/npc/scripts/dead.lua") talk(5) is(type(window), "table", "a script without functions is left alone")
print(#bad == 0 and "ok " .. n or table.concat(bad, "\n"))
"""
failures = []


def check(ok, what):
    if not ok:
        failures.append(what)
        print('FAIL ' + what)


def tree(crlf=False, **more):
    data = tempfile.mkdtemp()
    folder = os.path.join(data, 'npc', 'scripts')
    os.makedirs(folder)
    files = dict({'item': COIN % 'item = 50', 'storage': COIN % 'storage = 48078, name = "town coins"', 'gold': GOLD, 'dead': DEAD, 'talk': TALK}, **more)
    for name, text in files.items():
        with open(os.path.join(folder, name + '.lua'), 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace('\n', '\r\n') if crlf else text)
    return data


def read_all(data):
    folder = os.path.join(data, 'npc', 'scripts')
    out = {}
    for n in os.listdir(folder):
        with open(os.path.join(folder, n), encoding='utf-8', newline='') as f:
            out[n] = f.read()
    return out


def tool(*args):
    r = subprocess.run([sys.executable, '-I', TOOL] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


def play(lua, data):
    with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False, encoding='utf-8', newline='') as f:
        f.write('DATA = [[%s]]\n' % data.replace(os.sep, '/') + RUN)
    try:
        r = subprocess.run([lua, f.name], capture_output=True, text=True, encoding='utf-8', cwd=os.path.join(HERE, '..'))
    finally:
        os.unlink(f.name)
    return (r.stdout + r.stderr).strip()


data = tree()
before = read_all(data)
code, out = tool(data, '--check')
check(code == 1 and all(n in out for n in ('item.lua', 'storage.lua', 'gold.lua')) and 'dead.lua' not in out and 'talk.lua' not in out and read_all(data) == before,
      '--check names the scripts with functions of their own: ' + out)
code, out = tool(data, '--dry-run')
check(code == 0 and '3 script(s) changed' in out and read_all(data) == before, '--dry-run writes nothing: ' + out)
code, out = tool(data)
after = read_all(data)
check(code == 0 and '3 script(s) changed, 0 already' in out, 'three scripts changed: ' + out)
check(after['dead.lua'] == DEAD and after['talk.lua'] == TALK, 'the others are left alone')
check('ChaosShopTrade.open(cid, shop, chaosCurrency)' in after['item.lua'] and 'ChaosShopTrade.open(cid, getTable(player))' in after['gold.lua'], 'the currency goes along')
luas = [x for x in ('luajit', 'lua5.3') if testskip.which(x)]
for lua in luas:
    got = play(lua, data)
    check(got.startswith('ok'), '%s: %s' % (lua, got))
    print(lua, got[:60])
check(tool(data)[0] == 0 and read_all(data) == after and tool(data, '--check')[0] == 0, 'a second run changes nothing, the check is quiet')
shutil.rmtree(data)

data = tree(crlf=True)
check(tool(data)[0] == 0 and all('\n' not in t.replace('\r\n', '') for t in read_all(data).values()), 'CRLF kept')
shutil.rmtree(data)
for name, text in (('newnpc', NEW_NPC), ('inline', INLINE)):
    data = tree(**{name: text})
    code, out = tool(data)
    check(code == 1 and name + '.lua' in out and 'item.lua' not in out, 'a new NPC with trade functions of its own fails the step: ' + out)
    shutil.rmtree(data)
code, out = tool(os.path.join(HERE, '..', 'data'), '--check')
check(code == 0, 'the NPC scripts of this repository: ' + out)
check(tool()[0] == 1 and tool(tempfile.gettempdir())[0] == 1, 'bad args')
with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
    text = f.read()
check("STEPS.insert(STEPS.index('npcgold') + 1, 'shoptrade')" in text and 'def step_shoptrade(' in text, 'the install step')
print('patch_shop_trade_test: %d failure(s)%s' % (len(failures), '' if luas else ' (no Lua: the trades did not run)'))
sys.exit(1 if failures else 0)
