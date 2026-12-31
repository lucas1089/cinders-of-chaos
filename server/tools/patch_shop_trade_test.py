#!/usr/bin/env python3
"""Test of patch_shop_trade.py and data/lib/chaos_shop_trade.lua (O1329).

The trades: base-like NPC scripts, one of each style (gold, gnome, town, azure, silver, sweets), are patched and traded with in Lua on a
mock of the engine: bags with a size, stacks that merge (a part that finds no room is lost with "no error", as in the engine), weight,
worn items, the floor, a player over the limit of weight. After every trade the books are compared: items, money, floor. Every trade is also run again and again with one
step of the engine refused, or a stack taken in part only: all of it is done or nothing changed. The words are those of the base scripts.
The tool: a clean server in the order of install_all.STEPS, an installed one, a second pass, one script that differs (nothing is
written), --check, --dry-run, CRLF, file modes. Run: python3 -I server/tools/patch_shop_trade_test.py"""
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
import install_all  # noqa: E402
import patch_shop_trade as P  # noqa: E402

LIST = """{
	{id=7, buy=50, sell=25, name='wand'}, {id=8, buy=3, sell=2, name='shard'}, {id=9, buy=4, sell=0, name='token'}, {id=10, sell=5, name='relic'},
	{id=12, buy=30, subType=3, name='vial'}, {id=13, buy=60, name='ring'}, {id=14, buy=-1, sell=-1, name='odd'}, {id=15, buy=9, name='gem'},
	{id=15, sell=4, name='gem again'}
}"""
# the base scripts as they come: the words the tool reads the style from, the stock currency lines, the stock window
CURRENCY = """	player:sendExtendedOpcode(ServerOpcodes.currencyType, "X")
	local coinAmount = player:%s or 0
	player:sendExtendedOpcode(ServerOpcodes.coinAmount, tostring(coinAmount))
"""


def script(buy, sell, currency='', items='shop'):
    return ('local npcHandler = {say = function(_, text, cid) SAID = text end}\nlocal shop = %s\nlocal function getTable(player) return shop end\n' % LIST +
            buy + sell + 'function talk(cid)\n\tlocal player = Player(cid)\n' + (CURRENCY % currency if currency else '') +
            '\topenShopWindow(cid, %s, onBuy, onSell)\nend\n' % items)


def old(name, line):
    return 'local function %s(cid, item, subType, amount)\n\tOLD = true\n\tlocal totalCost, itemsTable, items, player = 0, {}, {}\n\tif cid == 0 then\n\t\t%s\n\tend\nend\n' % (name, line)


BASE = {
    'gold': script(old('onBuy', "player:sendTextMessage(1, 'You do not have enough money.')"), old('onSell', "player:sendTextMessage(1, 'You sold '..amount..'x '..'')"), items='getTable(player)'),
    'gnome': script(old('onBuy', "player:sendTextMessage(1, string.format('Bought %dx %s for %d gold.', 1, '', 1))"), '', items='getTable()'),
    'town': script(old('onBuy', 'player:sendTextMessage(1, "You don\'t have enough frosthold coins.") player:sendTextMessage(1, "Bought "..amount.."x for "..totalCost.." frosthold coins.")'),
                   old('onSell', ''), 'getStorageValue(48078)'),
    'azure': script(old('onBuy', 'player:sendTextMessage(1, "You don\'t have enough Azure Coins.")'), old('onSell', ''), 'getItemCount(50)'),
    'silver': script(old('onBuy', 'player:sendTextMessage(1, "You don\'t have enough Silver Tokens.")'), old('onSell', 'return true'), 'getItemCount(50)'),
    'sweets': script(old('onBuy', 'local itemTypeID = 28697'), old('onSell', 'return true'), 'getItemCount(50)'),
}
DEAD = 'function talk(cid)\n\tlocal tradeItems = {}\n\topenShopWindow(cid, tradeItems, onBuy, onSell)\nend\n'
OTHERS = {'dead': DEAD, 'talk': "-- openShopWindow(cid, list, onBuy, onSell) is the engine's\nlocal function onSell() end\n"}
NEW_NPC = 'local function onSell(cid, item, subType, amount) Player(cid):addMoney(5) end\nopenShopWindow(cid, {}, nil, onSell)\n'
INLINE = 'openShopWindow(cid, {}, function() end, nil)\n'
RUN = r"""
MESSAGE_INFO_DESCR, MESSAGE_STATUS_SMALL = 22, 21
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE, RETURNVALUE_NOTENOUGHCAPACITY, RETURNVALUE_NOTENOUGHROOM = 0, 1, 2, 3
local NAMES = {[50] = "Azure Coin"}
INDEX_WHEREEVER, FLAG_NOLIMIT, CONST_SLOT_BACKPACK, ITEM_GOLD_COIN, ITEM_PLATINUM_COIN, ITEM_CRYSTAL_COIN = -1, 1, 3, 101, 102, 103
ITEM_AMBER_COIN = 104
local WORTH = {[101] = 1, [102] = 100, [103] = 10000, [104] = 1000000}
local COINS = false -- true: the purse holds coins that are items
local STACK, FLUID, CHARGES, WEIGHT, SIZE = {[8] = true, [9] = true, [50] = true, [101] = true, [102] = true, [103] = true, [104] = true}, {[12] = true}, {[13] = 5}, {[50] = 1}, {[1988] = 20}
local bad, n = {}, 0
local function is(got, want, what)
	n = n + 1
	if got ~= want then bad[#bad + 1] = what .. ": " .. tostring(got) .. " instead of " .. tostring(want) end
end
function ItemType(id)
	return {isStackable = function() return STACK[id] or false end, isFluidContainer = function() return FLUID[id] or false end,
		getCharges = function() return CHARGES[id] or 0 end, getWeight = function(_, k) return (WEIGHT[id] or 100) * (k or 1) end,
		getCapacity = function() return SIZE[id] or 0 end, getName = function() return NAMES[id] or "Thing " .. id end, getPluralName = function() return (NAMES[id] or "Thing " .. id) .. "s" end}
end

-- ---------------------------------------------------------------- the engine: one asked step may fail (FAULT-th, MODE)
local FAULT, STEP, MODE = 0, 0, "refuse"
local function ok(partly)
	STEP = STEP + 1
	if STEP ~= FAULT and not (type(MODE) == "number" and FAULT > 0 and STEP == FAULT + MODE) then return true end
	return false, partly and MODE == "part"
end
local pack, floor, worn, cap, gold, bank, store, texts, made, inbox
local load_
local TICKING = 0 -- clones made with time left: the engine lets them run out, held or not
local function weightOf(it) local w = (WEIGHT[it.id] or 100) * it.count for _, x in ipairs(it.items or {}) do w = w + weightOf(x) end return w end
local function thing(id, count, attr, sub)
	local it = {id = id, count = count or 1, attr = attr or {}, sub = sub, items = SIZE[id] and {} or nil}
	function it:getId() return self.id end
	function it:weigh() return weightOf(self) end
	function it:getCount() return self.count end
	function it:getSubType() return self.sub or self.count end
	function it:getAttribute(k) return self.attr[k] or 0 end
	function it:setAttribute(k, v) self.attr[k] = v return true end
	function it:removeAttribute(k) self.attr[k] = nil return true end
	function it:getCustomAttribute(k) return self.attr[k] end
	function it:isContainer() return self.items ~= nil end
	function it:getSize() return #self.items end
	function it:getItem(i) return self.items[i + 1] end
	function it:getParent() return self.parent end
	function it:clone() if not ok() then return nil end local c = thing(self.id, self.count, nil, self.sub) for k, v in pairs(self.attr) do c.attr[k] = v end if c.attr.duration then TICKING = TICKING + 1 end return c end
	function it:transform(id, k) if not ok() then return false end is(self.parent ~= nil, true, "a held item is changed") self.count = k return true end
	function it:getCapacity() return SIZE[self.id] end
	function it:addItemEx(x, index, flags) -- Container::queryAdd: the flag lifts the size and the weight of who carries it
		assert(not x.parent, "Item already has a parent")
		if not ok() then return RETURNVALUE_NOTPOSSIBLE end
		if flags ~= FLAG_NOLIMIT then
			if #self.items >= SIZE[self.id] then return RETURNVALUE_NOTENOUGHROOM end
			local top = self while top.parent do top = top.parent end
			if top == worn and load_() + x:weigh() > cap then return RETURNVALUE_NOTENOUGHCAPACITY end
		end
		if WORTH[x.id] and not COINS then gold = gold + WORTH[x.id] * x.count return 0 end -- the purse of this test is a number
		self.items[#self.items + 1] = x x.parent = self return 0 end
	function it:remove(k)
		if not ok() or not self.parent then return false end
		k = k or self.count assert(k >= 1 and k <= self.count) self.count = self.count - k
		if self.count == 0 then for i, x in pairs(self.parent.items) do if x == self then
			if self.parent == worn then worn.items[i] = nil else table.remove(self.parent.items, i) end break
		end end self.parent = nil end
		return true
	end
	return it
end
Game = {createItem = function(id, sub) if not ok() then return nil end local it = thing(id, STACK[id] and sub or 1, nil, (FLUID[id] or CHARGES[id]) and sub or nil) made[#made + 1] = it return it end}
local function walk(c, fn) for _, x in ipairs(c.items) do fn(x) if x.items then walk(x, fn) end end end
local function all(fn) for s = 1, 10 do local x = worn.items[s] if x then fn(x) if x.items then walk(x, fn) end end end end
local function count(id) local k = 0 all(function(x) if x.id == id then k = k + x.count end end) return k end
function load_() local w = 0 for s = 1, 10 do if worn.items[s] then w = w + weightOf(worn.items[s]) end end return w end
local function into(c, x) x.parent = c c.items[#c.items + 1] = x return x end
local function free() if #pack.items < SIZE[1988] then return pack end local bag walk(pack, function(x) if x.items and not bag and #x.items < SIZE[x.id] then bag = x end end) return bag end
-- Game::internalAddItem to a player
local function add(it, limit)
	if load_() + weightOf(it) > cap then return RETURNVALUE_NOTENOUGHCAPACITY end
	local take, left, merged = limit or it.count, it.count, false
	if STACK[it.id] then
		walk(pack, function(x) if x.id == it.id and not next(x.attr) and x.count < 100 and take > 0 then local k = math.min(100 - x.count, take) x.count, take, left, merged = x.count + k, take - k, left - k, true end end)
		if left == 0 then return 0 end
		if merged or limit then -- the rest is another item; no room for it: lost, and still "no error"
			local home = free() if home and take > 0 then into(home, thing(it.id, take)) merged = true end
			return merged and 0 or RETURNVALUE_NOTENOUGHROOM
		end
	end
	local home = free() if not home then return RETURNVALUE_NOTENOUGHROOM end
	into(home, it) return 0
end
local function purse() local k = 0 if COINS then for id, worth in pairs(WORTH) do k = k + count(id) * worth end end return k end
local tile, DROP = 0, 0 -- gold on the floor; how much of a change or of a payment finds no room
local function drop(k) k = math.min(DROP, k) gold, tile = gold - k, tile + k end
local p = {getId = function() return 5 end, getName = function() return "x" end, getMoney = function() return gold + purse() end, getBankBalance = function() return bank end,
	setBankBalance = function(_, k) if not ok() then return nil end bank = k return true end, getTotalMoney = function() return gold + purse() + bank end,
	addMoney = function(_, k) if not ok() then return nil end gold = gold + k drop(k) return true end,
	removeTotalMoney = function(_, k)
		if not ok() or k > gold + purse() + bank then return false end
		local held = purse()
		if held > 0 then -- the engine's own way with coins that are items: here only when the bank pays a part, so all of them go
			assert(k > held, "the coins of the purse pay one by one") for id in pairs(WORTH) do all(function(x) if x.id == id then x.gone = true end end) end
			for i = #pack.items, 1, -1 do if pack.items[i].gone then table.remove(pack.items, i) end end bank = bank - (k - held) return true
		end
		local g = math.min(gold, k) gold, bank = gold - g, bank - (k - g) if g > 0 then drop(gold) end return true
	end,
	getItemCount = function(_, id) return count(id) end,
	getInbox = function() return {addItemEx = function(_, it, _, flags) if flags ~= FLAG_NOLIMIT or not ok() then return 1 end inbox[#inbox + 1] = it return 0 end} end,
	addItemEx = function(_, it, drop, slot)
		assert(not it.parent, "Item already has a parent")
		local fine, part = ok(STACK[it.id])
		if not fine and not part then return RETURNVALUE_NOTPOSSIBLE end
		if slot then if load_() + weightOf(it) > cap then return RETURNVALUE_NOTENOUGHCAPACITY end if worn.items[slot] then return RETURNVALUE_NOTENOUGHROOM end worn.items[slot] = it it.parent = worn return 0 end
		local ret = add(it, part and it.count > 1 and math.floor(it.count / 2) or nil)
		if ret ~= 0 and drop then into(floor, it) return 0 end
		return ret
	end,
	getStorageValue = function(_, k) return store[k] or -1 end, setStorageValue = function(_, k, v) if not ok() then return false end store[k] = v return true end,
	getFreeCapacity = function() return cap - load_() end, getSlotItem = function(_, s) return worn.items[s] end,
	sendTextMessage = function(_, kind, text) texts[#texts + 1] = kind .. " " .. text return true end, sendCancelMessage = function(_, value) texts[#texts + 1] = "cancel " .. value end}
function Player(x) return (x == 5 or x == p) and p or nil end
local window, told, TELEMETRY, REPUTATION, WANT_DONE
function openShopWindow(...) assert(select("#", ...) == 4, "four arguments") local _, list, buy, sell = ... window = {list = list, buy = buy, sell = sell} return true end
ChaosNpcCurrency = {announce = function(_, spec, again) if again then told = told + 1 end SPEC = spec end}
ChaosNpcGold = {sold = function(_, k) TELEMETRY = TELEMETRY + k return true end}
function sendReputationToPlayer() REPUTATION = REPUTATION + 1 end
local realPrint, LOG = print, {}
function print(text) if text:find("[Error - shop trade]", 1, true) then LOG[#LOG + 1] = text else realPrint(text) end end

-- ---------------------------------------------------------------- the stage
local STYLE
local function money(k) if STYLE == "gold" or STYLE == "gnome" then if k then gold = k end return gold + bank elseif STYLE == "town" then if k then store[48078] = k end return math.max(0, store[48078] or 0) end
	if k then while k > 0 do into(pack, thing(50, math.min(100, k))) k = k - 100 end end return count(50) end
-- items = {[id] = units}, or a list of things
local function new(items, k, opt)
	opt = opt or {}
	worn, floor, texts, LOG, SAID, OLD, made, inbox = {items = {}}, {items = {}}, {}, {}, nil, nil, {}, {}
	pack = thing(1988) pack.parent = worn worn.items[3] = pack
	cap, gold, bank, tile, store, told, TELEMETRY, REPUTATION = 1e9, 0, opt.bank or 0, 0, {}, 0, 0, 0
	for id, k in pairs(items) do if type(k) == "table" then into(pack, k) else while k > 0 do local c = STACK[id] and math.min(100, k) or 1 into(pack, thing(id, c)) k = k - c end end end
	if k then money(k) end
	for _ = 1, opt.fill and 20 - #pack.items - opt.fill or 0 do into(pack, thing(70)) end -- opt.fill: free places
	if opt.cap then cap = load_() + opt.cap end
end
local function over(k) cap = load_() - (k or 1) end -- a player over the limit
local function buy(id, k, ignoreCap, bags, sub) return window.buy(p, id, sub or 0, k, ignoreCap or false, bags or false) end
local function sell(id, k, ignoreEquipped, sub) return window.sell(p, id, sub or 0, k, ignoreEquipped ~= false, false) end
local function onFloor(id) local k = 0 walk(floor, function(x) if x.id == id then k = k + x.count end end) return k end
local function books() local t = {} all(function(x) t[#t + 1] = x.id .. "x" .. x.count .. ":" .. tostring(x.attr.rarity) .. ":" .. tostring(x.attr.duration) .. ":" .. tostring(x.attr.name) .. ":" .. tostring(x.attr.aid) end)
	table.sort(t) for i = 1, #floor.items do t[#t + 1] = "floor " .. floor.items[i].id .. "x" .. floor.items[i].count end for _, x in ipairs(inbox) do t[#t + 1] = "inbox " .. x.id end return table.concat(t, " ") .. " | " .. gold .. " " .. bank .. " " .. math.max(0, store[48078] or 0) end
local function refused(what, trade, words) local was = books() is(trade(), false, what .. ": refused") is(books(), was, what .. ": the books") is(texts[1], words, what .. ": the words") is(#LOG, 0, what .. ": no error") end
local function done(what, trade, id, k, m, words) is(trade(), true, what .. ": done") is(count(id), k, what .. ": items") is(money(), m, what .. ": money") is(texts[#texts], words, what .. ": the words") is(#floor.items, 0, what .. ": floor") is(#LOG, 0, what .. ": log") end
local function full() return {rarity = 5, duration = 90, name = "x", aid = 77, decaystate = 1} end
-- the trade again and again, each time with the next step refused, or a stack taken in part
local function faults(what, fresh, trade)
	for _, mode in ipairs({"refuse", "part"}) do
		MODE, FAULT = mode, 0 fresh() local before = books() STEP = 0 is(trade(), true, what .. ": without a fault") local after, runs = books(), STEP
		is(before ~= after, true, what .. ": a trade")
		for k = 1, runs do
			fresh() FAULT, STEP = k, 0 local gone = trade() FAULT = 0
			local name = what .. ", " .. mode .. " " .. k .. " of " .. runs
			is(books(), gone and after or before, name) if mode == "refuse" then is(gone, false, name .. ": the answer") end is(#LOG, 0, name .. ": undone in full")
		end
	end
	MODE = "refuse"
end
-- all a player owns, on the floor too: money, coins, and the goods at the price of the trade
local function fortune(id, price)
	local function has(what) local k = count(what) + onFloor(what) for _, x in ipairs(inbox) do if x.id == what then k = k + x.count end end return k end
	return gold + bank + tile + math.max(0, store[48078] or 0) + has(50) + has(id) * price
end
-- One refusal: what a player owns is the same, always, and the log is silent or tells of the inbox. Two refusals (the trade itself finds no
-- room and one step fails as well, or two steps fail): a list of its own, counted, with the size of the difference; one without
-- a word in the log is a failure
local DOUBLE = {["no room, one step"] = {}, ["two steps"] = {}}
local function judge(got, was, k, name, noRoom)
	local kind = type(MODE) == "number" and "two steps" or noRoom and "no room, one step"
	if k == 0 or not kind then is(got, was, name .. ": the whole") is(#LOG == 0 or #inbox > 0, true, name .. ": log " .. tostring(LOG[1])) return end
	local row = DOUBLE[kind] row[#row + 1] = got - was
	is(got == was or #LOG > 0, true, name .. ": " .. kind .. ", " .. (got - was) .. " gold and no word in the log")
end
local function doubles()
	for _, kind in ipairs({"no room, one step", "two steps"}) do
		local more, less, top, low = 0, 0, 0, 0
		for _, d in ipairs(DOUBLE[kind]) do if d > 0 then more = more + 1 elseif d < 0 then less = less + 1 end top, low = math.max(top, d), math.min(low, d) end
		realPrint(string.format("two refusals (%s): %d cases, %d above (at most %d), %d below (at most %d), each in the log", kind, #DOUBLE[kind], more, top, less, -low))
	end
end
-- the trade with every step refused in turn, and with every size of a change that finds no room: nothing is made and nothing is lost
local function whole(what, fresh, trade, id, price)
	for _, size in ipairs({0, 1, 30, 1e9}) do
		for _, mode in ipairs({"refuse", "part", 1, 2, 3, 4, 5, 6, 7, 8}) do
			local k, runs, noRoom = 0, 0, nil
			while k <= runs do
				MODE, FAULT, DROP = mode, 0, size fresh() local was, had = fortune(id, price), count(id) + onFloor(id)
				FAULT, STEP = k, 0 local gone = trade() FAULT, DROP = 0, 0
				if k == 0 then runs, noRoom = STEP, not gone end
				local name = string.format("%s, change %d, %s %d of %d", what, size, mode, k, runs)
				judge(fortune(id, price), was, k, name, noRoom)
				if not gone and #LOG == 0 then is(count(id) + onFloor(id), had, name .. ": the goods") end
				if k == 0 then is(gone, WANT_DONE, name .. ": the answer") end
				k = k + 1
			end
		end
	end
	MODE = "refuse"
end
local ODD = {0, -1, -5, 0.5, 1.5, 101, 1e9, 0 / 0, 1 / 0, "x", nil}

for _, style in ipairs({"gold", "gnome", "town", "azure", "silver", "sweets"}) do
	STYLE = style
	dofile(DATA .. "/npc/scripts/" .. style .. ".lua") window = nil new({}) talk(5) is(type(window), "table", style .. ": the window opens")
	local W = ({
		gold = {b = "22 You bought %dx %s for %d gold coins.", s = "22 You sold %dx %s for %d gold coins.", poor = "21 You do not have enough money.", cap = "21 You don't have enough cap."},
		gnome = {b = "22 Bought %dx %s for %d gold.", poor = "21 You do not have enough money."},
		town = {b = "22 Bought %dx %s for %d frosthold coins.", s = "22 Sold %dx %s for %d frosthold coins.", poor = "22 You don't have enough frosthold coins.", cap = "22 You don't have enough capacity."},
		azure = {b = "22 Bought %dx %s for %d azure coins.", s = "22 Sell %dx %s for %d Azure Coins.", poor = "22 You don't have enough Azure Coins.", cap = "22 You don't have enough cap.", one = "22 Bought 1x wand for 50 azure coin."},
		silver = {b = "22 Bought %dx %s for %d azure coins.", poor = "22 You don't have enough Silver Tokens.", cap = "22 You don't have enough cap.", one = "22 Bought 1x wand for 50 azure coin."},
		sweets = {b = "22 Bought %dx %s for %d azure coins.", poor = "22 You don't have enough azure coins.", cap = "22 You don't have enough capacity."}})[style]
	local item = style == "azure" or style == "silver" or style == "sweets"
	is(window.sell ~= nil, W.s ~= nil, style .. ": buys items, or not, as before")

	if W.s then
		new({[7] = 3}, 10) done(style .. " sale", function() return sell(7, 2) end, 7, 1, 60, W.s:format(2, "wand", 50))
		refused(style .. " sale 2", function() texts = {} return sell(7, 2) end)
		new({}, 10) refused(style .. " sale 3", function() return sell(7, 1) end)
		new({[70] = 5}, 10) refused(style .. " sale 4", function() return sell(70, 1) end)
		new({[9] = 5, [14] = 1}, 10) refused(style .. " sale 5", function() return sell(9, 1) end) refused(style .. " sale 5b", function() return sell(14, 1) end)
		for i = 1, 11 do new({[8] = 200}, 10) refused(style .. " sale 6." .. i, function() return sell(8, ODD[i]) end) end
		new({[15] = 1}, 10) done(style .. ": the last row of an item listed twice", function() return sell(15, 1) end, 15, 0, 14, W.s:format(1, "gem again", 4))
		faults(style .. " sale 7", function() new({[7] = 10, [50] = item and 30 or nil}, nil) if not item then money(30) end end, function() return sell(7, 10) end)
		faults(style .. " sale 8", function() new({[8] = 250}, 10) end, function() return sell(8, 70) end)
		faults(style .. " sale 9", function() new({[8] = 250}, 10) end, function() return sell(8, 100) end)
		faults(style .. " sale 10", function() new({thing(7, 1, {rarity = 5}), thing(7, 1, {duration = 90})}, 10) worn.items[6] = thing(7, 1, {rarity = 4}) worn.items[6].parent = worn end,
			function() return sell(7, 2) end)
		faults(style .. " sale 11", function() new({thing(7, 1, full()), thing(7, 1, full())}, 10) worn.items[6] = thing(7, 1, full()) worn.items[6].parent = worn end,
			function() return sell(7, style == "azure" and 2 or 3, false) end) -- azure takes no worn one
		-- over the limit of weight, the bags full: what an undone sale gives back stays in the bags, and nothing lies on the floor
		if not item then
			faults(style .. " sale 12", function() new({thing(7, 1, full()), thing(7, 1, full()), thing(8, 100, full())}, 10, {fill = 0}) worn.items[6] = thing(7, 1, full()) worn.items[6].parent = worn over(500) end,
				function() return sell(7, 3, false) end)
			faults(style .. " sale 13", function() new({[8] = 250}, 10, {fill = 0}) over() end, function() return sell(8, 100) end)
		else
			new({thing(7, 1, full()), thing(7, 1, full())}, 10, {fill = 0}) over(500) worn.items[6] = thing(7, 1, full()) worn.items[6].parent = worn refused(style .. ": coins too heavy", function() return sell(7, 2) end, "cancel 3")
		end
		-- worn items: each shop as before
		local function dress() new({}, 10) worn.items[6] = thing(7) worn.items[6].parent = worn end
		dress() is(sell(7, 1, true), style == "town", style .. ": a worn one, 'ignore equipped' on") dress() is(sell(7, 1, false), style ~= "azure", style .. ": a worn one, off")
		-- a locked one is never sold, nor a bag that holds one
		local lock, open = thing(7, 1, {chaos_locked = 1}), thing(7) new({lock, open}, 10) is(sell(7, 1), true, style .. ": the open one") is(lock.parent == pack and not open.parent, true, style .. ": not the locked one")
		refused(style .. ": only a locked one", function() texts = {} return sell(7, 1) end)
	end

	new({}, 150) done(style .. " purchase", function() return buy(7, 2) end, 7, 2, 50, W.b:format(2, "wand", 100)) is(told > 0, style ~= "gold" and style ~= "gnome", style .. ": the balance is sent again")
	if W.one then new({}, 50) done(style .. ": one coin word", function() return buy(7, 1) end, 7, 1, 0, W.one) end
	new({}, 50) refused(style .. " purchase 2", function() return buy(7, 100) end, W.poor) texts = {} refused(style .. " purchase 3", function() return buy(7, 100, true, true) end, W.poor)
	new({}, 0) refused(style .. " purchase 4", function() return buy(7, 1) end, W.poor)
	new({}, 1000) refused(style .. " purchase 5", function() return buy(70, 1) end) refused(style .. " purchase 5b", function() return buy(10, 1) end) refused(style .. " purchase 5c", function() return buy(14, 1) end)
	refused(style .. " purchase 5d", function() return buy(15, 1) end)
	for i = 1, 11 do refused(style .. " purchase 6." .. i, function() return buy(8, ODD[i]) end) end
	-- the shop's fluid and full charges, not the client's number
	new({}, 1000) is(buy(12, 1, false, false, 99), true, style .. ": a vial") is(made[1].sub, 3, style .. ": its fluid") is(buy(13, 1, false, false, 99), true, style .. ": a ring") is(made[#made].sub, 5, style .. ": full")

	-- weight
	if W.cap then new({}, 1000, {cap = 250}) refused(style .. ": too heavy", function() return buy(7, 3) end, W.cap) end
	-- room: none, for a part, and beside a stack that has some
	local none = style ~= "gnome" and "cancel 3" or nil
	new({}, 1000, {fill = 0})
	refused(style .. ": no room", function() return buy(7, 1) end, none) is(SAID, style == "gnome" and "First make sure you have enough space in your inventory." or nil, style .. ": the NPC's words")
	new({}, 1000, {fill = 1}) refused(style .. ": room for a part", function() return buy(7, 3) end, none)
	new({[8] = 30}, 1000, {fill = 0}) done(style .. ": beside a stack", function() return buy(8, 70) end, 8, 100, 790, W.b:format(70, "shard", 210))
	new({[8] = 80}, 1000, {fill = 0}) refused(style .. ": more than the stack takes", function() return buy(8, 30) end, none)
	if item then new({}, 50, {fill = 0}) done(style .. ": the price makes the room", function() return buy(7, 1) end, 7, 1, 0, W.one or W.b:format(1, "wand", 50)) end
	-- "ignore capacity" on: on the floor where the shop did so, never lost
	for _, lack in ipairs({{fill = 0}, {fill = 2}, {cap = 250}}) do
		new({}, 1000, lack) local was = books() local bought = buy(7, 3, true)
		if ({town = 1, azure = 1, silver = 1, sweets = 1})[style] then is(bought, true, style .. ": floor") is(count(7) + onFloor(7), 3, style .. ": all three") is(money(), 850, style .. ": paid") else is(bought, false, style .. ": no floor") is(books(), was, style .. ": nothing") end
		new({[8] = 60}, 1000, lack) was = books() bought = buy(8, 90, true)
		if ({town = 1, azure = 1, silver = 1, sweets = 1})[style] then is(count(8) + onFloor(8), 150, style .. ": a stack in two") is(money(), 730, style .. ": paid") elseif not bought then is(books(), was, style .. ": nothing") end
	end
	for _, lack in ipairs({{}, {fill = 0}}) do -- over the limit, "ignore capacity" on: a purchase that is refused gives the whole price back
		if not ({town = 1, azure = 1, silver = 1, sweets = 1})[style] then
			new({}, 23456, lack) over(9999) refused(style .. ": over the limit", function() return buy(7, 3, true) end, none)
			new({}, 60, {fill = lack.fill, bank = 900}) over(9999) refused(style .. ": over the limit, purse and bank", function() return buy(7, 3, true) end, none)
		end
	end
	-- "in backpacks": where the shop knew it
	new({}, item and 200 or 2000, {fill = 2}) if style == "gold" then
		done("two bags", function() return buy(7, 25, false, true) end, 7, 25, 750, W.b:format(25, "wand", 1250)) is(#pack.items, 20, "two bags: two places")
		new({}, 2000, {fill = 1}) refused("one bag of two", function() return buy(7, 25, false, true) end, "21 You don't have enough container.")
		faults("bags", function() new({[7] = 1}, 1250) end, function() return buy(7, 25, false, true) end)
	else is(buy(7, 2, false, true), true, style .. ": loose") is(count(1988), 1, style .. ": no bag") end
	faults(style .. " purchase 8", function() new({[7] = 1, [8] = 30}, 200) end, function() return buy(7, 3) end)
	faults(style .. " purchase 9", function() new({[8] = 60}, 1000) end, function() return buy(8, 90) end)
	faults(style .. " purchase 10", function() new({thing(8, 40, {rarity = 3}), thing(8, 30)}, 1000) end, function() return buy(8, 100) end)
	if item then faults(style .. " purchase 11", function() new({thing(50, 100, full()), thing(50, 60, full())}) end, function() return buy(7, 3) end) end
	-- the whole: money, floor and goods, whatever fails
	WANT_DONE = true
	whole(style .. " whole 1", function() new({[7] = 1}, 1000) end, function() return buy(7, 3) end, 7, 50)
	whole(style .. " whole 2", function() new({[8] = 60}, 1000) end, function() return buy(8, 90) end, 8, 3)
	whole(style .. " whole 3", function() new({}, 300, {bank = 500}) end, function() return buy(7, (style == "gold" or style == "gnome") and 10 or 6) end, 7, 50)
	if style == "gold" then whole("whole 4", function() new({}, 2000, {bank = 70}) end, function() return buy(7, 25, false, true) end, 7, 50) end
	if W.s then
		whole(style .. " whole 5", function() new({[7] = 3, [8] = 40}, 10) end, function() return sell(7, 2) end, 7, 25)
		whole(style .. " whole 6", function() new({[8] = 250}, 10) end, function() return sell(8, 70) end, 8, 2)
	end
	for _, lack in ipairs({{fill = 0}, {fill = 0, bank = 30}, {cap = 10}}) do
		WANT_DONE = false
		whole(style .. " whole 7", function() new({}, 1000, lack) end, function() return buy(7, 3) end, 7, 50)
		WANT_DONE = ({town = 1, azure = 1, silver = 1, sweets = 1})[style] ~= nil
		whole(style .. " whole 8", function() new({}, 1000, lack) end, function() return buy(7, 3, true) end, 7, 50)
	end
	is(OLD, nil, style .. ": the old functions are not used")
end

is(TICKING, 0, "no clone is left running out")
local function use(style) STYLE = style dofile(DATA .. "/npc/scripts/" .. style .. ".lua") new({}) talk(5) end
-- the coins of a sale need room; the items sold make some, and what cannot be paid returns to its place
use("azure") new({[8] = 100}, nil, {fill = 0}) refused("two stacks of coins, one place", function() return sell(8, 100) end, "cancel 3")
new({thing(8, 100, full())}, nil, {fill = 0}) refused("the same, with all it carries", function() return sell(8, 100) end, "cancel 3")
new({[8] = 100}, nil, {fill = 0}) refused("the rest of the stack stays in its place", function() return sell(8, 50) end, "cancel 3")
new({[7] = 2}, nil, {fill = 0}) done("the sold items make room", function() return sell(7, 2) end, 7, 0, 50, "22 Sell 2x wand for 50 Azure Coins.")
faults("coins in three stacks", function() new({[7] = 10, [50] = 60}, nil, {fill = 0}) end, function() return sell(7, 10) end)
new({[7] = 3}, nil, {cap = 0}) is(sell(7, 2, false), false, "no capacity, 'ignore equipped' off: refused as before") is(texts[1], "21 You don't have enough cap.", "with its words")
new({}, 40) into(pack, thing(50, 30, {rarity = 3})) refused("coins short", function() return buy(7, 2) end, "22 You don't have enough Azure Coins.")
use("town") new({[7] = 1}, 1999999990) refused("the top of a storage", function() return sell(7, 1) end, "cancel 1")
new({[7] = 1}) is(sell(7, 1), true, "a storage never set") is(store[48078], 25, "from nothing") is(REPUTATION, 1, "the reputation window")
use("gold") new({[7] = 2, [8] = 50}, 0) sell(7, 2) sell(8, 50) sell(7, 1) is(TELEMETRY, 150, "the telemetry hears the gold paid") is(gold, 150, "and no more")
faults("purse and bank", function() new({}, 30, {bank = 900}) end, function() return buy(7, 2) end)
-- where an item goes that its player cannot carry: its place, its bag, a worn bag, the inbox; never the floor
local function back(prepare, take) new({}, 0) prepare() local undo = ChaosShopTrade.take(p, ChaosShopTrade.find(p, 7, 1, -1, false)) is(type(undo), "function", "taken") take() undo() is(#floor.items, 0, "given back: not on the floor") end
local inner back(function() inner = into(pack, thing(1988)) into(inner, thing(7, 1, full())) over(50) end, function() end) is(#inner.items, 1, "to the bag it came from") is(#LOG, 0, "and no word")
back(function() inner = into(pack, thing(1988)) into(inner, thing(7)) end, function() for _ = 1, 20 do into(inner, thing(70)) end end) is(#inner.items .. " " .. count(7), "20 1", "that is full now: the backpack")
back(function() for _ = 1, 19 do into(pack, thing(70)) end into(pack, thing(7)) over(50) end, function() into(pack, thing(70)) end) is(#pack.items, 21, "every bag full: one place more, all the same")
back(function() worn.items[6] = thing(7, 1, full()) worn.items[6].parent = worn end, function() end) is(worn.items[6] and worn.items[6].id, 7, "a worn one: worn again")
back(function() worn.items[6] = thing(7, 1, full()) worn.items[6].parent = worn over(50) end, function() cap = 0 end) is(worn.items[6], nil, "a worn one over the limit: the engine keeps the hand empty") is(pack.items[1].id, 7, "it is in the backpack")
back(function() for _ = 1, 20 do into(pack, thing(70)) end worn.items[10] = thing(1988) worn.items[10].parent = worn worn.items[6] = thing(7) worn.items[6].parent = worn end, function() cap = 0 end) is(#worn.items[10].items, 1, "a full backpack: the other bag, that has a place")
back(function() worn.items[6] = thing(7) worn.items[6].parent = worn end, function() cap, worn.items[3] = 0, nil end) is(#inbox, 1, "no bag at all: the inbox") is(#LOG, 1, "the server log says it")
-- an undoing that fails too is written down
new({}, 1000) local add0, bank0, put0 = p.addItemEx, p.setBankBalance, ChaosShopTrade.put p.addItemEx = function() return 1 end p.setBankBalance = function() return nil end ChaosShopTrade.put = function() return false end
local money0 = p.addMoney p.addMoney = function() return nil end new({}, 1000) is(buy(7, 1), false, "nothing works") is(#LOG, 1, "the server log says it") p.addMoney, ChaosShopTrade.put = money0, put0
new({}, 1000) p.setBankBalance = bank0 ChaosShopTrade.put = function() return false end is(buy(7, 1), false, "the coins find no place") is(gold .. " " .. bank, "950 50", "the rest goes to the bank") is(#LOG, 0, "in full") p.addItemEx, ChaosShopTrade.put = add0, put0
-- a purse of coins that are items: the change is in the bags at the end, never on the floor, and an undone purchase gives back the same coins
use("gold") COINS = true
local function owned(price, id) local k = gold + bank + tile + purse() for c, worth in pairs(WORTH) do k = k + onFloor(c) * worth for _, x in ipairs(inbox) do if x.id == c then k = k + x.count * worth end end end return k + (count(id) + onFloor(id)) * price end
local bought, undone = 0, 0
for p1, coins in ipairs({{[103] = 10}, {[103] = 1}, {[101] = 60, [102] = 90, [103] = 10}, {[101] = 130, [102] = 2}, {[101] = 7, bank = 5000}, {[104] = 1}}) do
	for p2, lack in ipairs({{}, {fill = 0}, {fill = 1}, {cap = 10}, {cap = -500}}) do
		for p3, want in ipairs({{7, 1, 50}, {7, 3, 50}, {8, 90, 3}, {7, 19, 50}, {7, 3, 50, true}}) do
			for _, mode in ipairs({"refuse", "part", 1, 2, 3, 4, 5, 6, 7, 8}) do
				local k, runs, noRoom = 0, 0, nil
				while k <= runs do
					local held = {} for c, u in pairs(coins) do if c ~= "bank" then held[c] = u end end
					MODE, FAULT = mode, 0 new(held, nil, {fill = lack.fill, cap = lack.cap, bank = coins.bank})
					local was, before, had = owned(want[3], want[1]), books(), count(want[1])
					FAULT, STEP = k, 0 local gone = buy(want[1], want[2], want[4]) FAULT = 0 if k == 0 then runs, noRoom = STEP, not gone end
					local name = string.format("coins %d %d %d, %s %d of %d", p1, p2, p3, mode, k, runs)
					judge(owned(want[3], want[1]), was, k, name, noRoom)
					is(#floor.items, 0, name .. ": floor") is(k > 0 or #LOG == 0, true, name .. ": log")
					if gone then bought = bought + 1 else undone = undone + 1 if #LOG == 0 and not coins.bank and k == 0 then is(books(), before, name .. ": the same coins") end end
					k = k + 1
				end
			end
		end
	end
end
MODE = "refuse" is(bought > 50 and undone > 50, true, "both ends were seen: " .. bought .. " and " .. undone)
for _, row in ipairs({{{[101] = 60, [102] = 90, [103] = 10}, "10 90 10"}, {{[103] = 10}, "50 99 9"}, {{[101] = 7, [102] = 3}, "57 2 0"}}) do
	new(row[1]) is(buy(7, 1), true, "the small coins pay first") is(count(101) .. " " .. count(102) .. " " .. count(103), row[2], "no more is changed than needed")
end
COINS = false new({})
is(pcall(window.sell, nil, 7, 0, 1), true, "the player is gone: no error")
window = nil is(ChaosShopTrade.open(5, {}, nil, "none"), false, "no such style: closed") is(ChaosShopTrade.open(5, {}, {code = "X"}, "town"), false, "no currency: closed") is(window, nil, "no window")
dofile(DATA .. "/npc/scripts/dead.lua") talk(5) is(type(window), "table", "a script without functions is left alone")
doubles() realPrint(#bad == 0 and "ok " .. n or #bad .. " of " .. n .. " checks differ\n" .. table.concat(bad, "\n"))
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
    for name, text in dict(BASE, **dict(OTHERS, **more)).items():
        with open(os.path.join(folder, name + '.lua'), 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace('\n', '\r\n') if crlf else text)
    return data


def read_all(data):
    folder = os.path.join(data, 'npc', 'scripts')
    out = {}
    for n in os.listdir(folder):
        with open(os.path.join(folder, n), encoding='utf-8', newline='') as f:
            out[n[:-4]] = f.read()
    return out


def tool(*args, name=TOOL):
    r = subprocess.run([sys.executable, '-I', name] + list(args), capture_output=True, text=True, encoding='utf-8')
    return r.returncode, r.stdout + r.stderr


def play(lua, data):
    with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False, encoding='utf-8', newline='') as f:
        f.write('DATA = [[%s]]\n' % data.replace(os.sep, '/') + RUN)
    try:
        r = subprocess.run([lua, f.name], capture_output=True, text=True, encoding='utf-8', cwd=os.path.join(HERE, '..'))
    finally:
        os.unlink(f.name)
    return (r.stdout + r.stderr).strip()


CURRENCY_TOOL = os.path.join(HERE, 'patch_npc_currency.py')
# the order of a real install: the steps that touch these scripts, as install_all.STEPS has them
STEPS = install_all.STEPS
order = [s for s in STEPS if s in ('npccurrency', 'shoptrade')]
check(order == ['npccurrency', 'shoptrade'] and all(STEPS.index(x) < STEPS.index('shoptrade') for x in ('npcgold', 'npcbuy', 'npcnames', 'worldtexts')) and
      STEPS.count('shoptrade') == 1 and hasattr(install_all, 'step_shoptrade'), 'the install step: after every step that writes to these scripts: %s' % order)
WANT = {'gold': 'getTable(player), nil, "gold")', 'gnome': 'getTable(), nil, "gnome", npcHandler)', 'town': 'shop, chaosCurrency, "town")',
        'azure': 'shop, chaosCurrency, "azure")', 'silver': 'shop, chaosCurrency, "silver")', 'sweets': 'shop, chaosCurrency, "sweets")'}

# a clean server
data = tree()
before = read_all(data)
code, out = tool(data)
check(code == 1 and out.count('patch_npc_currency.py first') == 4 and read_all(data) == before, 'before npccurrency: refused, nothing written: ' + out)
for step in order:
    code, out = tool(data, name={'npccurrency': CURRENCY_TOOL, 'shoptrade': TOOL}[step])
    check(code == 0, 'clean server, %s: %s' % (step, out))
check('6 script(s) changed, 0 already' in out, 'six scripts changed: ' + out)
after = read_all(data)
for name, end in WANT.items():
    check(after[name].count('ChaosShopTrade.open(cid, ' + end) == 1 and 'openShopWindow' not in after[name], '%s: its window' % name)
check(after['dead'] == DEAD and after['talk'] == OTHERS['talk'], 'the others are left alone')
luas = [x for x in ('luajit', 'lua5.3') if testskip.which(x)]
for lua in luas:
    got = play(lua, data)
    check(any(x.startswith('ok ') for x in got.splitlines()), '%s: %s' % (lua, got[:4000]))
    print(lua, got[:400])
for step in order:   # the second pass
    code, out = tool(data, name={'npccurrency': CURRENCY_TOOL, 'shoptrade': TOOL}[step])
    check(code == 0 and read_all(data) == after, 'second pass, %s: nothing changes: %s' % (step, out))
check(tool(data, '--check')[0] == 0, '--check is quiet then')
shutil.rmtree(data)

# an installed server (npccurrency ran in an earlier update), --check and --dry-run write nothing, one script that differs stops all
data = tree()
tool(data, name=CURRENCY_TOOL)
before = read_all(data)
code, out = tool(data, '--check')
check(code == 1 and all(n + '.lua' in out for n in WANT) and 'dead.lua' not in out and 'talk.lua' not in out and read_all(data) == before, '--check names the scripts with functions of their own: ' + out)
code, out = tool(data, '--dry-run')
check(code == 0 and '6 script(s) changed' in out and read_all(data) == before, '--dry-run writes nothing: ' + out)
town = os.path.join(data, 'npc', 'scripts', 'town.lua')
for a, b, why in (('wrap(onBuy, chaosCurrency)', 'wrap( onBuy, chaosCurrency)', 'the window differs'), ("don't have enough frosthold", 'have too few frosthold', 'the words differ')):
    with open(town, 'w', encoding='utf-8', newline='') as f:
        f.write(before['town'].replace(a, b))
    odd = read_all(data)
    code, out = tool(data)
    check(odd != before and code == 1 and 'town.lua' in out and 'gold.lua' not in out and read_all(data) == odd, '%s: named, nothing written: %s' % (why, out))
with open(town, 'w', encoding='utf-8', newline='') as f:
    f.write(before['town'])
if os.name == 'posix':
    os.chmod(town, 0o640)
check(tool(data)[0] == 0 and read_all(data) == after, 'an installed server ends like a clean one')
check(os.name != 'posix' or os.stat(town).st_mode & 0o777 == 0o640, 'the file mode stays')
shutil.rmtree(data)

data = tree(crlf=True)
check(tool(data, name=CURRENCY_TOOL)[0] == 0 and tool(data)[0] == 0 and all('\n' not in t.replace('\r\n', '') for t in read_all(data).values()), 'CRLF kept')
shutil.rmtree(data)
for name, text in (('newnpc', NEW_NPC), ('inline', INLINE)):
    data = tree(**{name: text})
    tool(data, name=CURRENCY_TOOL)
    before = read_all(data)
    code, out = tool(data)
    check(code == 1 and name + '.lua' in out and 'gold.lua' not in out and read_all(data) == before, 'a new NPC with trade functions of its own fails the step, nothing written: ' + out)
    shutil.rmtree(data)
code, out = tool(os.path.join(HERE, '..', 'data'), '--check')
check(code == 0, 'the NPC scripts of this repository: ' + out)
check(tool()[0] == 1 and tool(tempfile.gettempdir())[0] == 1, 'bad args')
print('patch_shop_trade_test: %d failure(s)%s' % (len(failures), '' if luas else ' (no Lua: the trades did not run)'))
sys.exit(1 if failures else 0)
