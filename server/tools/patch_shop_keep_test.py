#!/usr/bin/env python3
"""Test of patch_shop_keep.py and data/lib/chaos_shop_keep.lua (O1328) on the base NPC library's lines: the patched sales run in Lua on a
mock player with worn items, bags in bags and stacks. One item, a stack, a mixed sale, all kinds at once (one message), worn items, a
bag with a rare item inside, a bag sold with its content, a removal the engine refuses (each copy in turn), locked items, old rarity ids, the sale by chat, a script with its own window (chaos_shop_trade.lua), the
receipt of every sale (sold, kept, paid; gold, a coin item, a coin storage, the Loot Buyer's own rules, an error in the shop); gold paid = plain copies sold x price;
a kept item is the same item in the same place; both languages; no library; with patch_npc_gold.py before it; idempotent, a marked file that was edited, CRLF, --dry-run.
Run: python3 -I server/tools/patch_shop_keep_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_shop_keep.py')
sys.path.insert(0, HERE)
import patch_shop_keep as P  # noqa: E402

NPC = """-- Including the Advanced NPC System
function doPlayerTakeItem(cid, itemid, count)
	return Player(cid):removeItem(itemid, count)
end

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
		local player = Player(cid)
		return true
	end
	function ShopModule:callbackOnSell(cid, itemid, subType, amount, ignoreEquipped, _)
		local shopItem = {sell = 10}
		local player = Player(cid)
		local parseInfo = {count = amount, cost = amount * shopItem.sell}

		if not isItemFluidContainer(itemid) then
			subType = -1
		end

		if player:removeItem(itemid, amount, subType, ignoreEquipped) then
			SAID = parseInfo.count .. " for " .. parseInfo.cost
			player:addMoney(amount * shopItem.sell)
			self.npcHandler.talkStart[cid] = os.time()
			return true
		else
			SAID = "you need more"
			self.npcHandler.talkStart[cid] = os.time()
			return false
		end
	end

	function ShopModule.onConfirm(cid, message, keywords, parameters, node)
		local module = parameters.module
		shop_npcuid[cid] = 0

		local parentParameters = node:getParent():getParameters()
		local player = Player(cid)
		local parseInfo = {count = shop_amount[cid], cost = shop_cost[cid] * shop_amount[cid]}

		if shop_eventtype[cid] == SHOPMODULE_SELL_ITEM then
			local ret = doPlayerSellItem(cid, shop_itemid[cid], shop_amount[cid], shop_cost[cid] * shop_amount[cid])
			SAID = ret == true and parseInfo.count .. " for " .. parseInfo.cost or "you have none"
		elseif shop_eventtype[cid] == SHOPMODULE_BUY_ITEM then
			SAID = "bought " .. shop_amount[cid]
		end

		module.npcHandler:resetNpc(cid)
		return true
	end
"""
OTHER = "player:removeItem(2160, 5) -- a quest\n"
RUN = r"""
MESSAGE_INFO_DESCR = 22
SHOPMODULE_SELL_ITEM, SHOPMODULE_BUY_ITEM = 1, 2
shop_npcuid, shop_eventtype, shop_itemid, shop_amount, shop_cost = {}, {}, {}, {}, {}
local BLADE, BAG, PELT, VIAL = 7, 8, 9, 10
local bad, n = {}, 0
local function is(got, want, what)
	n = n + 1
	if got ~= want then bad[#bad + 1] = what .. ": " .. tostring(got) .. " instead of " .. tostring(want) end
end
local COIN = 50
function ItemType(id)
	return {isFluidContainer = function() return id == VIAL end, getClientId = function() return id + 1000 end, isStackable = function() return id == PELT or id == COIN end,
		getWeight = function() return 1 end, getCharges = function() return 0 end, getName = function() return "Thing" end, getPluralName = function() return "Things" end}
end
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE, RETURNVALUE_NOTENOUGHROOM, MESSAGE_STATUS_SMALL = 0, 1, 3, 21
INDEX_WHEREEVER, FLAG_NOLIMIT, CONST_SLOT_BACKPACK = -1, 1, 3
local DROPPED -- gold on the floor
local OVER, FLOOR, INBOX -- OVER: the player carries more than the limit, the engine takes nothing without the flag
local shop -- the window that is open: {buy, sell}
function openShopWindow(_, _, buy, sell) shop = {buy = buy, sell = sell} return "opened" end
function isItemFluidContainer(id) return id == VIAL end

local item
function item(id, opt)
	opt = opt or {}
	local it = {id = id, count = opt.count or 1, sub = opt.sub or 0, attr = opt.attr or {}, items = opt.items}
	for _, child in ipairs(it.items or {}) do child.parent = it end
	function it:getId() return self.id end
	function it:getCount() return self.count end
	function it:getSubType() return self.sub end
	function it:getCustomAttribute(key) return self.attr[key] end
	function it:setCustomAttribute() error("a sale changed an item") end
	function it:isContainer() return self.items ~= nil end
	function it:getSize() return #self.items end
	function it:getItem(i) return self.items[i + 1] end
	function it:getAttribute() return 0 end
	function it:getParent() return self.parent end
	function it:clone()
		local inner
		if self.items then inner = {} for i, x in ipairs(self.items) do inner[i] = x:clone() end end
		return item(self.id, {count = self.count, sub = self.sub, attr = self.attr, items = inner})
	end
	function it:getCapacity() return 20 end
	if it.items then function it:addItemEx(x, _, flags) if flags ~= FLAG_NOLIMIT and (OVER or #self.items >= 20) then return 2 end self.items[#self.items + 1] = x x.parent = self return 0 end end
	function it:transform(_, k) self.count = k return true end
	function it:remove(k)
		k = k or self.count
		assert(k >= 1 and k <= self.count)
		self.count = self.count - k
		if self.count == 0 then
			local list = self.parent.items or self.parent
			for i, x in pairs(list) do if x == self then
				if self.parent.items then table.remove(list, i) else list[i] = nil end
				break
			end end
		end
		return true
	end
	return it
end

local p, gold, texts, ops, events
local function new(worn, bag)
	gold, texts, ops, events, SAID, ChaosShopKeep.told = 0, {}, {}, {}, nil, {}
	local slots = {}
	for s, it in pairs(worn) do slots[s] = it; it.parent = slots end
	local pack = item(99, {items = bag})
	function pack:getEmptySlots() return 20 end
	slots[3] = pack; pack.parent = slots
	p = {id = 500, pack = pack, lang = p and p.lang or LANG.en}
	function p:getId() return self.id end
	function p:getName() return "x" end
	function p:getLevel() return 40 end
	function p:getSlotItem(s) return slots[s] end
	function p:addMoney(k) if FULL then DROPPED = DROPPED + k else gold = gold + k end return true end -- FULL: the gold lies on the floor
	function p:getTotalMoney() return gold end
	function p:getFreeCapacity() return 1000 end
	OVER, FLOOR, INBOX, DROPPED = false, 0, 0, 0
	function p:addItemEx(x, drop, slot)
		if OVER or slot and slots[slot] then if drop then FLOOR = FLOOR + 1 return 0 end return 2 end
		if slot then slots[slot] = x x.parent = slots else pack.items[#pack.items + 1] = x x.parent = pack end
		return 0
	end
	function p:getInbox() return {addItemEx = function(_, _, _, flags) if flags ~= FLAG_NOLIMIT then return 1 end INBOX = INBOX + 1 return 0 end} end
	function p:addItem(id, k) pack.items[#pack.items + 1] = item(id, {count = k}) pack.items[#pack.items].parent = pack end
	function p:getItemCount(id, subType)
		local n = 0
		local function see(it) if it.id == id and ((subType or -1) == -1 or it.sub == subType) then n = n + it.count end for _, x in ipairs(it.items or {}) do see(x) end end
		for s = 1, 10 do if slots[s] then see(slots[s]) end end
		return n
	end
	function p:sendTextMessage(_, text) texts[#texts + 1] = text return true end
	function p:sendExtendedOpcode(op, text) ops[#ops + 1] = op .. " " .. text end
	function p:getStorageValue(k) return k == ChaosI18n.STORAGE and self.lang or k == 48078 and self.town or -1 end
	function p:setStorageValue(k, v) if k == 48078 then self.town = v end return true end
	function p:sendCancelMessage(v) texts[#texts + 1] = "cancel " .. v end
	-- the engine's walk (src-patch 0009): worn, then the bags; the first copies of the id, whatever they are, without the locked ones
	function p:removeItem(id, amount, subType, ignoreEquipped)
		local list, units = {}, 0
		local function see(it)
			if it.id == id and units < amount and ((subType or -1) == -1 or it.sub == subType) and (it.attr.chaos_locked or 0) == 0 then list[#list + 1] = it units = units + it.count end
		end
		local function walk(c) for _, it in ipairs(c.items) do see(it) if it.items then walk(it) end end end
		for s = 1, 10 do local it = slots[s] if it then
			if not ignoreEquipped and it.id == id then see(it) elseif it.items then walk(it) end
		end end
		if units < amount then return false end
		for _, it in ipairs(list) do local k = math.min(it.count, amount) it:remove(k) amount = amount - k if amount == 0 then break end end
		return true
	end
	return p
end
Game = {createItem = function(id, k) return item(id, {count = k}) end}
function Player(cid) return p and cid == p.id and p or nil end
function addEvent(fn, ms, ...) events[#events + 1] = {fn, ...} is(ms, ChaosShopKeep.WAIT, "the wait") return #events end
local function later() local now = events events = {} for _, e in ipairs(now) do e[1](e[2], e[3]) end end
local function has(it) local c = it.parent for _, x in pairs(c.items or c) do if x == it then return true end end return false end

if LIB then dofile("data/scripts/chaos/i18n_core.lua") else ChaosI18n = {STORAGE = 1} end
LANG = {} -- the stored numbers of the two languages
for value = 0, 9 do LANG[LIB and ChaosI18n.fromStorage(value) or "en"] = value end
if GOLD then dofile("data/lib/chaos_npc_gold.lua") end
dofile(DATA .. "/npc/lib/npc.lua")
dofile(DATA .. "/npc/lib/npcsystem/modules.lua")
ShopModule.npcHandler = {talkStart = {}, resetNpc = function() RESET = true end}
local function open(sell) is(openShopWindow(500, {}, nil, sell), "opened", "the engine's answer comes back") end
local function stock() open(function(cid, id, sub, amount, ignore) return ShopModule:callbackOnSell(cid, id, sub, amount, ignore) end) end
-- a sale of the stock window, with what a client gets: the announcement before, one receipt after, whose numbers are the truth
local function window(id, amount, ignore, sub)
	stock()
	if not LIB then return shop.sell(500, id, sub or 0, amount, ignore ~= false) end
	is(ops[#ops], '113 {"action":"saleSupport","data":{"version":1}}', "announced before the window") ops = {}
	local had, money = p:getItemCount(id), gold
	local done = shop.sell(500, id, sub or 0, amount, ignore ~= false)
	is(#ops, 1, "one receipt a sale")
	local i, req, sold, kept, paid = ops[1]:match('^113 {"action":"saleResult","data":{"item":(%d+),"requested":(%d+),"sold":(%d+),"kept":(%d+),"paid":(%d+)}}$')
	is(tonumber(i), id + 1000, "receipt: the item") is(tonumber(req), amount, "receipt: asked") is(tonumber(sold), had - p:getItemCount(id), "receipt: sold")
	is(tonumber(paid), gold - money, "receipt: paid") is(tonumber(sold) + tonumber(kept) <= amount, true, "receipt: no more than asked") is(ChaosShopKeep.sale, nil, "receipt: closed")
	KEPT = tonumber(kept)
	return done
end
local function receipt(id, req, sold, kept, paid, what)
	is(ops[#ops], ('113 {"action":"saleResult","data":{"item":%d,"requested":%d,"sold":%d,"kept":%d,"paid":%d}}'):format(id + 1000, req, sold, kept, paid), what)
end
local function chat(id, amount, kind)
	shop_eventtype[500], shop_itemid[500], shop_amount[500], shop_cost[500], RESET = kind or 1, id, amount, 10, false
	return ShopModule.onConfirm(500, "yes", nil, {module = ShopModule}, {getParent = function() return {getParameters = function() return {} end} end})
end
local function rare(r) return item(BLADE, {attr = {rarity = r or 4}}) end
local function unique() return item(BLADE, {attr = {chaos_unique = 12}}) end

if not LIB then -- the shops of a server without the library sell as before
	new({}, {item(BLADE), item(BLADE)})
	is(window(BLADE, 2), true, "no library: sold") is(gold, 20, "no library: paid")
	chat(BLADE, 1) is(SAID, "you have none", "no library: the chat")
	print(#bad == 0 and "ok " .. n or table.concat(bad, "\n"))
	return
end

local EN1, PT1 = "Kept 1 item with a rarity: the Loot Buyer pays more for it.", "Guardei 1 item com raridade: o Loot Buyer paga mais por ele."
local ENU, PTU = "Kept 1 unique item: salvage it or sell it on the market.", "Guardei 1 item único: faça salvage ou venda no market."

-- plain copies: as ever
new({}, {item(BLADE), item(BLADE), item(BLADE)})
is(window(BLADE, 2), true, "plain: sold") is(gold, 20, "plain: paid") is(#p.pack.items, 1, "plain: left") is(#events + KEPT, 0, "plain: nothing told")
is(window(BLADE, 2), false, "plain: too few") is(SAID, "you need more", "plain: the stock answer") is(gold, 20, "plain: nothing paid")

-- one rare item alone, and every rarity
local r = rare() new({}, {r})
is(window(BLADE, 1), false, "rare: refused") is(gold, 0, "rare: no gold") is(has(r), true, "rare: stays") is(r.attr.rarity, 4, "rare: unchanged")
is(#texts, 0, "rare: told after the sale") later() is(texts[1], EN1, "rare: English") is(#texts, 1, "rare: once")
receipt(BLADE, 1, 0, 1, 0, "rare: the receipt")
for id, stays in pairs({[1] = false, [2] = false, [3] = true, [4] = true, [5] = true, [7] = true, [10] = true, [15] = true}) do
	new({}, {rare(id)}) window(BLADE, 1) is(#p.pack.items, stays and 1 or 0, "rarity " .. id) is(gold, stays and 0 or 10, "rarity " .. id .. ": gold")
end

-- pt-BR and plurals
p.lang = LANG["pt-BR"]
new({}, {rare()}) window(BLADE, 1) later() is(texts[1], PT1, "rare: pt-BR")
new({}, {rare(), rare(3)}) window(BLADE, 2) later() is(texts[1], "Guardei 2 itens com raridade: o Loot Buyer paga mais por eles.", "two rare: pt-BR")
new({}, {unique()}) window(BLADE, 1) later() is(texts[1], PTU, "unique: pt-BR")
new({}, {unique(), unique()}) window(BLADE, 2) later() is(texts[1], "Guardei 2 itens únicos: faça salvage ou venda no market.", "two uniques: pt-BR")
p.lang = LANG.en

-- mixed: the rare one comes first in the bag and stays, the plain ones go
local a, b, c, u = rare(), item(BLADE), item(BLADE), unique()
new({}, {a, u, item(BAG, {items = {b}}), c})
is(window(BLADE, 4), true, "mixed: sold") is(gold, 20, "mixed: two paid") is(SAID, "2 for 20", "mixed: the shop says what it took")
is(has(a) and has(u), true, "mixed: rare and unique stay") is(has(b) or has(c), false, "mixed: the plain ones are gone")
later() is(texts[1], EN1 .. " " .. ENU, "mixed: one message for both") is(#texts, 1, "mixed: one message")
receipt(BLADE, 4, 2, 2, 20, "mixed: the receipt")
-- fewer asked than plain copies: no word, and never the rare one
a = rare() new({}, {a, item(BLADE), item(BLADE)})
is(window(BLADE, 1), true, "one of three: sold") is(has(a), true, "one of three: not the rare one") is(#events + KEPT, 0, "one of three: nothing told")
is(window(BLADE, 1), true, "the second plain one") is(window(BLADE, 1), false, "then only the rare one is left") is(gold, 20, "two paid")
-- one asked, five rare: one is told
new({}, {rare(), rare(), rare(), rare(), rare()}) window(BLADE, 1) later() is(texts[1], EN1, "one asked: one told")

-- stacks: a stack with a rarity stays whole, a plain one is taken in part
a, b = item(PELT, {count = 60, attr = {rarity = 5}}), item(PELT, {count = 80})
new({}, {a, b}) is(window(PELT, 50), true, "stack: sold") is(gold, 500, "stack: paid") is(a.count .. "/" .. b.count, "60/30", "stack: from the plain one")
is(window(PELT, 100), true, "stack: the rest") is(gold, 800, "stack: 30 more paid") is(a.count, 60, "stack: the other is whole")

-- Sell all: one packet per kind, one message
a, b = rare(), item(PELT, {attr = {rarity = 3}}) new({}, {a, b, item(PELT, {count = 5}), item(BAG)})
window(BLADE, 1) window(PELT, 6) window(BAG, 1) is(#events, 3, "sell all: each sale puts the message off") later()
is(#texts, 1, "sell all: one message") is(texts[1], "Kept 2 items with a rarity: the Loot Buyer pays more for them.", "sell all: the sum") is(gold, 60, "sell all: paid")
window(BLADE, 1) later() is(#texts, 2, "the next sale has its own")
new({}, {rare()}) window(BLADE, 1) p.id = 501 later() is(#texts, 0, "gone before the message: no error") p.id = 500

-- worn items: only when the player sells those too, and a rare one never
a, b = rare(), item(BLADE) new({[6] = a, [5] = b}, {})
is(window(BLADE, 1, true), false, "worn: not asked for") is(#events, 0, "worn and not for sale: nothing told")
is(window(BLADE, 2, false), true, "worn: the plain one goes") is(has(a) and not has(b), true, "worn: the rare one stays") is(gold, 10, "worn: one paid")

-- a bag with a rare item inside is no plain bag; an empty one is
a = item(BAG, {items = {item(PELT), item(BAG, {items = {rare()}})}}) new({}, {a, item(BAG)})
is(window(BAG, 2), true, "bags: the empty one goes") is(has(a), true, "bags: the full one stays") is(gold, 10, "bags: one paid")
later() is(texts[1], EN1, "bags: the item inside is told")

-- a sold bag goes with its content, as in the stock shop, and is one sold unit although a bag of its kind was inside
a = item(BAG, {items = {item(BAG, {items = {item(PELT, {count = 7})}}), item(BLADE)}}) new({}, {a})
stock() is(shop.sell(500, BAG, 0, 1, true), true, "bag in a bag: sold") receipt(BAG, 1, 1, 0, 10, "bag in a bag: one") is(gold, 10, "bag in a bag: one paid") is(#p.pack.items, 0, "bag in a bag: the content went with it")
a = item(BAG, {items = {item(BAG, {items = {}})}}) new({}, {rare(), a}) stock() shop.sell(500, BAG, 0, 2, true) receipt(BAG, 2, 2, 0, 20, "bag in a bag: both asked, both paid") is(#p.pack.items, 1, "bag in a bag: both gone")
a = item(BAG, {items = {rare()}}) new({}, {item(BAG, {items = {item(BAG, {items = {}})}}), a}) stock() shop.sell(500, BAG, 0, 3, true) receipt(BAG, 3, 2, 1, 20, "bags: one of three stays") is(has(a), true, "bags: that one")

-- the engine refuses to remove a copy, each in turn: no gold, all there, a receipt of nothing. With a kept copy beside them and without; the
-- window, the chat, a window of its own
for _, beside in ipairs({true, false}) do
	for each = 1, 3 do
		for _, way in ipairs({"window", "chat", "own"}) do
			local what = way .. (beside and ", a rare one beside, " or ", ") .. "copy " .. each .. " refused: "
			local inner, last = item(BLADE, {attr = {name = "in a bag"}}), item(BLADE, {attr = {name = "loose"}})
			local first = item(BLADE, {attr = {name = "first"}})
			a = rare() new({}, {beside and a or item(PELT), first, item(BAG, {items = {inner}}), last})
			;({first, last, inner})[each].remove = function() return false end -- the order of the engine: the open bag before the one inside
			local done
			if way == "chat" then chat(BLADE, 3) done = SAID ~= "you have none"
			else
				if way == "own" then ChaosShopTrade.open(500, {{id = BLADE, sell = 25, name = "blade"}}, nil, "gold") else stock() end
				done = shop.sell(500, BLADE, 0, 3, true) receipt(BLADE, 3, 0, 0, 0, what .. "the receipt")
			end
			is(done, false, what .. "no sale") is(gold, 0, what .. "no gold") is(p:getItemCount(BLADE), beside and 4 or 3, what .. "all there")
			local names = {}
			local function see(c) for _, x in ipairs(c.items) do if x.attr.name then names[#names + 1] = x.attr.name end if x.items then see(x) end end end
			see(p.pack) table.sort(names) is(table.concat(names, ","), "first,in a bag,loose", what .. "the same ones")
			is(beside and not has(a), false, what .. "the rare one untouched")
		end
	end
end
-- the same over the limit of weight, bags full: the pieces stay with the player, none on the floor, a receipt of nothing
for _, way in ipairs({"window", "chat", "own"}) do
	for each = 2, 3 do
		local list = {rare(), item(BLADE), item(BLADE), item(BLADE)} for _ = 1, 16 do list[#list + 1] = item(PELT, {count = 100}) end
		local wrist = item(BLADE) new({[6] = wrist}, list) OVER = true
		list[each == 2 and 3 or 4].remove = function() return false end
		local what, done = way .. ", over the limit, copy " .. each .. " refused: ", nil
		if way == "chat" then chat(BLADE, 4) done = SAID ~= "you have none" else
			if way == "own" then ChaosShopTrade.open(500, {{id = BLADE, sell = 25, name = "blade"}}, nil, "gold") else stock() end
			done = shop.sell(500, BLADE, 0, 4, false) receipt(BLADE, 4, 0, 0, 0, what .. "the receipt")
		end
		is(done, false, what .. "no sale") is(gold, 0, what .. "no gold") is(p:getItemCount(BLADE), 5, what .. "all with the player") is(FLOOR + INBOX, 0, what .. "in the bags")
	end
end
new({[6] = item(BLADE), [5] = item(BLADE)}, {}) p.pack.parent[3] = nil OVER = true p:getSlotItem(6).remove = function() return false end -- no bag at all
local out, LOG = print, nil print = function(text) LOG = text end stock() is(shop.sell(500, BLADE, 0, 2, false), false, "no bag: no sale") print = out is(LOG, "[Error - shop trade] x: 1x item 7 of an undone trade went to the inbox", "no bag: the server log") is(FLOOR .. " " .. INBOX, "0 1", "no bag: the inbox") receipt(BLADE, 2, 0, 0, 0, "no bag: the receipt says nothing was sold")
a, b = item(PELT, {count = 30}), item(PELT, {count = 80}) new({}, {rare(), item(PELT, {count = 5, attr = {rarity = 4}}), a, b}) b.remove = function() return false end
stock() is(shop.sell(500, PELT, 0, 60, true), false, "stacks: the second refused") is(p:getItemCount(PELT), 115, "stacks: all there") is(gold, 0, "stacks: no gold") receipt(PELT, 60, 0, 0, 0, "stacks: the receipt")

-- what the player owns, gold and goods, in the purse, in the bags and on the floor, is the same after every sale: each way, each copy
-- refused in turn or none, bags with room or full and over the limit, the gold in the purse or on the floor
for _, way in ipairs({"window", "chat", "own"}) do
	for _, amount in ipairs({1, 3, 5}) do
		for each = 0, 4 do
			for mode = 0, 3 do
				local copies = {item(BLADE), item(BLADE), item(BLADE), item(BLADE)}
				local list = {rare(), copies[1], item(BAG, {items = {copies[2]}}), copies[3]}
				if mode > 1 then for _ = 1, 16 do list[#list + 1] = item(PELT, {count = 100}) end end
				new({[6] = copies[4]}, list) OVER, FULL = mode > 1, mode % 2 == 1
				if each > 0 then copies[each].remove = function() return false end end
				local price = way == "own" and 25 or 10
				if way == "chat" then chat(BLADE, amount) else
					if way == "own" then ChaosShopTrade.open(500, {{id = BLADE, sell = 25, name = "blade"}}, nil, "gold") else stock() end
					shop.sell(500, BLADE, 0, amount, false)
				end
				is(gold + DROPPED + (p:getItemCount(BLADE) + FLOOR + INBOX) * price, 5 * price, ("whole: %s, %d asked, copy %d refused, %d"):format(way, amount, each, mode))
				is(FLOOR + INBOX, 0, "whole: the goods in the bags") FULL = false
			end
		end
	end
end

-- locked copies: neither sold nor counted
a, b = item(BLADE, {attr = {chaos_locked = 1}}), item(BLADE, {attr = {chaos_locked = 1, rarity = 4}})
new({}, {a, b, item(BLADE), rare()}) is(window(BLADE, 2), true, "locked: the plain one") later()
is(has(a) and has(b), true, "locked: both stay") is(gold, 10, "locked: one paid") is(texts[1], EN1, "locked: only the open rare one is told")

-- a fluid of one kind
new({}, {item(VIAL, {sub = 1}), item(VIAL, {sub = 2, attr = {rarity = 4}}), item(VIAL, {sub = 1})})
is(window(VIAL, 2, true, 1), true, "fluid: sold") is(gold, 20, "fluid: paid") is(#events, 0, "fluid: the other kind is not part of it")

-- the sale by chat
a = rare() new({}, {a, item(BLADE), item(BLADE)})
is(chat(BLADE, 3), true, "chat: done") is(gold, 20, "chat: two paid") is(SAID, "2 for 20", "chat: the NPC says two") is(has(a), true, "chat: the rare one stays")
SAID = nil is(chat(BLADE, 1), true, "chat: only the rare one") is(gold, 20, "chat: nothing paid") is(SAID, nil, "chat: no lie") is(RESET, true, "chat: the talk ends")
later() is(#texts, 1, "chat: told") new({}, {}) chat(BLADE, 1) is(SAID, "you have none", "chat: nothing carried")
new({}, {rare()}) chat(BLADE, 3, 2) is(SAID, "bought 3", "chat: a purchase is left alone")

-- a script with its own window sells through chaos_shop_trade.lua
dofile("data/lib/chaos_shop_trade.lua")
local LIST = {{id = BLADE, sell = 25, name = "blade"}}
a = rare() new({}, {a, item(BLADE)}) ChaosShopTrade.open(500, LIST, nil, "gold")
is(shop.sell(500, BLADE, 0, 2, true), true, "own window: sold") is(gold, 25, "own window: one paid") is(has(a), true, "own window: the rare one stays") receipt(BLADE, 2, 1, 1, 25, "own window: the receipt")
is(shop.sell(500, BLADE, 0, 1, true), false, "own window: only the rare one") is(gold, 25, "own window: nothing paid") receipt(BLADE, 1, 0, 1, 0, "own window: a receipt of nothing")
later() is(texts[#texts], "Kept 2 items with a rarity: the Loot Buyer pays more for them.", "own window: told")
new({}, {}) shop.sell(500, BLADE, 0, 3, true) receipt(BLADE, 3, 0, 0, 0, "not carried") shop.sell(500, PELT, 0, 3, true) receipt(PELT, 3, 0, 0, 0, "not on the list")
-- a payment that fails: all stays, and the receipt says nothing was sold
a = rare() new({}, {a, item(BLADE), item(BLADE)}) ChaosShopTrade.open(500, LIST, nil, "gold") p.addMoney = function() return nil end
is(shop.sell(500, BLADE, 0, 3, true), false, "own window: refused") is(p:getItemCount(BLADE), 3, "own window: all there") is(has(a), true, "own window: the rare one too") is(gold, 0, "own window: no gold") receipt(BLADE, 3, 0, 1, 0, "own window: refused")
-- a worn rare one, and one inside a bag that is sold
a = rare() new({[6] = a}, {item(BLADE)}) ChaosShopTrade.open(500, LIST, nil, "gold") shop.sell(500, BLADE, 0, 2, false) is(has(a), true, "own window: a worn rare one") is(gold, 25, "own window: the plain one") receipt(BLADE, 2, 1, 1, 25, "own window: worn")
a = rare() new({}, {item(BAG, {items = {a}}), item(BAG, {items = {}})}) ChaosShopTrade.open(500, {{id = BAG, sell = 4, name = "bag"}}, nil, "gold") shop.sell(500, BAG, 0, 2, true) is(has(a), true, "own window: a bag with a rare one") is(gold, 4, "own window: the empty bag")
-- the shops of another currency keep nothing back, and the receipt counts their coins
a = rare() new({}, {a, item(BLADE)}) ChaosShopTrade.open(500, LIST, {item = COIN}, "azure")
shop.sell(500, BLADE, 0, 2, true) is(p:getItemCount(COIN), 50, "coin item: paid") is(gold, 0, "coin item: no gold") receipt(BLADE, 2, 2, 0, 50, "coin item: the receipt")
new({}, {item(BLADE), item(BLADE)}) ChaosShopTrade.open(500, LIST, {storage = 48078, name = "town coins"}, "town")
shop.sell(500, BLADE, 0, 2, true) is(p.town, 50, "town coins: paid") receipt(BLADE, 2, 2, 0, 50, "town coins: the receipt")
is(ChaosShopTrade.opening, nil, "the currency is not left for the next shop") new({}, {item(BLADE)}) stock() shop.sell(500, BLADE, 0, 1, true) receipt(BLADE, 1, 1, 0, 10, "gold again")
-- the state of a window ends with its opening (O1339)
local TOWN, engine, seen = {storage = 48078, name = "town coins"}, openShopWindow, nil
local function town() return ChaosShopTrade.open(500, LIST, TOWN, "town") end
local function next_shop(what)
	is(ChaosShopTrade.opening, nil, what .. ": no state left") new({}, {item(BLADE), item(BLADE)})
	open(function(_, id, _, amount) for _ = 1, amount do p.pack.items[1]:remove() end p:addMoney(10 * amount) return true end)
	is(shop.sell(500, BLADE, 0, 2, true), true, what .. ": sold") is(gold, 20, what .. ": paid") receipt(BLADE, 2, 2, 0, 20, what .. ": the next shop")
end
local broken = {"no window"}
for _, e in ipairs({"no window", broken}) do
	openShopWindow = function() seen = ChaosShopTrade.opening error(e, 0) end
	local done, why = pcall(town) openShopWindow = engine
	is(done, false, "opening error: raised") is(why, e, "opening error: as it was") is(seen, TOWN, "opening error: the currency was set") next_shop("opening error")
end
openShopWindow = function() return false, nil, "why", nil end
local function all(...) return select("#", ...), ... end
local count, one, two, three = all(town()) openShopWindow = engine
is(count, 4, "refused: every answer") is(one, false, "refused: the first") is(two, nil, "refused: the second") is(three, "why", "refused: the third") next_shop("refused")
is(town(), "opened", "opened: the answer") next_shop("opened")
for _, breaks in ipairs({false, true}) do -- a window opened while another one opens
	local AZURE = {item = COIN}
	openShopWindow = function()
		if ChaosShopTrade.opening == AZURE then if breaks then error("inner", 0) end return "inner" end
		is(pcall(ChaosShopTrade.open, 500, LIST, AZURE, "azure"), not breaks, "inside: the inner window") seen = ChaosShopTrade.opening return "outer"
	end
	is(town(), "outer", "inside: the outer answer") openShopWindow = engine
	is(seen, TOWN, "inside: the outer currency is back") next_shop("inside")
end
-- a shop with rules of its own (the Loot Buyer), an error in a shop, a player who left, a window that only sells
new({}, {rare(), unique()}) open(function() p.pack.items[1]:remove() p:addMoney(60) ChaosShopKeep.kept(5) return false end) -- 5: more than was asked
is(shop.sell(500, BLADE, 0, 2, true), false, "its own rules: the shop's answer") receipt(BLADE, 2, 1, 1, 60, "its own rules: the receipt") ChaosShopKeep.kept(1)
open(function() error("a broken shop", 0) end) local ok, err = pcall(shop.sell, 500, BLADE, 0, 1, true)
is(ok, false, "an error stays an error") is(err, "a broken shop", "and says the same") receipt(BLADE, 1, 0, 0, 0, "with a receipt") is(ChaosShopKeep.sale, nil, "and is over")
ops = {} is(pcall(shop.sell, 999, BLADE, 0, 1, true), false, "gone: the shop alone") is(#ops, 0, "gone: no receipt")
openShopWindow(500, {}, function() end, nil) is(#ops, 0, "a window that only sells is not announced") is(shop.sell, nil, "and has no sale")
if GOLD then -- the gold that found no room lies on the floor: it was paid
	FULL = true new({}, {item(BLADE)}) stock() shop.sell(500, BLADE, 0, 1, true) FULL = false receipt(BLADE, 1, 1, 0, 10, "gold on the floor")
end
new({}, {item(BLADE)}) is(doPlayerTakeItem(500, BLADE, 1), true, "a quest that takes items by id is not a sale")

print(#bad == 0 and "ok " .. n or table.concat(bad, "\n"))
"""
failures = []


def check(ok, what):
    if not ok:
        failures.append(what)
        print('FAIL ' + what)


def tree(crlf=False, npc=NPC, modules=MODULES):
    data = tempfile.mkdtemp()
    os.makedirs(os.path.join(data, 'npc', 'lib', 'npcsystem'))
    os.makedirs(os.path.join(data, 'npc', 'scripts'))
    for rel, text in (('lib/npc.lua', npc), ('lib/npcsystem/modules.lua', modules), ('scripts/quest.lua', OTHER)):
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


def tool(*args, name=TOOL):
    r = subprocess.run([sys.executable, '-I', name] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


def play(lua, data, lib=True, gold=False):
    head = '' if lib else 'local real = dofile; dofile = function(p) if p:find("chaos_shop_keep", 1, true) then error("none") end return real(p) end\n'
    with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False, encoding='utf-8', newline='') as f:
        f.write('DATA, LIB, GOLD = [[%s]], %s, %s\n' % (data.replace(os.sep, '/'), str(lib).lower(), str(gold).lower()) + head + RUN)
    try:
        r = subprocess.run([lua, f.name], capture_output=True, text=True, encoding='utf-8', cwd=os.path.join(HERE, '..'))
    finally:
        os.unlink(f.name)
    return (r.stdout + r.stderr).strip()


luas = [x for x in ('luajit', 'lua5.3') if testskip.which(x)]
data = tree()
if luas:
    check(not play(luas[0], data).startswith('ok'), 'the stock shops sell the rare item: the test sees it')
code, out = tool(data, '--dry-run')
check(code == 0 and '2 file(s) patched' in out and P.MARK not in read_all(data)['npc.lua'], '--dry-run writes nothing')
code, out = tool(data)
after = read_all(data)
check(code == 0 and '2 file(s) patched, 0 already' in out, 'two files patched: ' + out)
check(after['quest.lua'] == OTHER, 'an item taken for a quest is left alone')
for lua in luas:
    got = play(lua, data)
    check(got.startswith('ok'), '%s: %s' % (lua, got))
    print(lua, got)
    got = play(lua, data, lib=False)
    check(got.startswith('ok'), '%s, no library: %s' % (lua, got))
code, out = tool(data)
check(code == 0 and '0 file(s) patched, 2 already' in out and read_all(data) == after, 'a second run changes nothing')
shutil.rmtree(data)

data = tree()   # the order of install_all.py: the telemetry's lines first
check(tool(data, name=os.path.join(HERE, 'patch_npc_gold.py'))[0] == 0 and tool(data)[0] == 0, 'after patch_npc_gold.py')
check('ChaosNpcGold.sold(player, amount * shopItem.sell)' in read_all(data)['modules.lua'], 'the telemetry is told the gold of the smaller sale')
for lua in luas:
    got = play(lua, data, gold=True)
    check(got.startswith('ok'), '%s, with the telemetry: %s' % (lua, got))
shutil.rmtree(data)

data = tree(crlf=True)
check(tool(data)[0] == 0, 'CRLF patched')
check(all('\n' not in t.replace('\r\n', '') for t in read_all(data).values()), 'CRLF kept')
shutil.rmtree(data)
for broken in ({'npc': '-- nothing here\n'}, {'modules': MODULES.replace('onConfirm', 'onOther')}):
    data = tree(**broken)
    before = read_all(data)
    code, out = tool(data)
    check(code == 1 and 'WARNING' in out and read_all(data) == before, 'an unknown library: said, nothing half done')
    shutil.rmtree(data)
for name, old, new in (('modules.lua', 'function ShopModule.onConfirm(', 'function ShopModule.onAltered('), ('modules.lua', 'if amount < 1 then', 'if amount < 0 then'),
                       ('modules.lua', 'if ChaosShopKeep.take(player, itemid, amount, subType, ignoreEquipped) then', 'if player:removeItem(itemid, amount) then'),
                       ('npc.lua', 'if ChaosShopKeep.take(player, itemid, count) then', 'if player:removeItem(itemid, count) then'),
                       ('npc.lua', 'take = function(p, ...) return p:removeItem(...) end', 'take = function() return true end')):
    for crlf in (False, True):   # a file that carries the marker and is not what the tool writes
        data = tree(crlf=crlf)
        tool(data)
        path = os.path.join(data, 'npc', 'lib', *(['npcsystem', name] if name == 'modules.lua' else [name]))
        with open(path, encoding='utf-8', newline='') as f:
            text = f.read()
        check(text.count(old) == 1, 'the edit finds its line: ' + old)
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace(old, new))
        before = read_all(data)
        code, out = tool(data)
        check(code == 1 and name + ': marked as patched' in out and read_all(data) == before, 'an edited file is told, not taken as installed: ' + new)
        shutil.rmtree(data)
data = tree()
tool(data)
path = os.path.join(data, 'npc', 'lib', 'npc.lua')
with open(path, encoding='utf-8', newline='') as f:
    text = f.read()
with open(path, 'w', encoding='utf-8', newline='') as f:
    f.write('-- the line of another step\n' + text)
check(tool(data)[0] == 0, 'a line of another step above ours is fine')
shutil.rmtree(data)
check(tool()[0] == 1, 'bad args')
with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
    text = f.read()
check("STEPS.insert(STEPS.index('npcgold') + 1, 'shopkeep')" in text and 'def step_shopkeep(' in text, 'the install step')
print('patch_shop_keep_test: %d failure(s)%s' % (len(failures), '' if luas else ' (no Lua: the sales did not run)'))
sys.exit(1 if failures else 0)
