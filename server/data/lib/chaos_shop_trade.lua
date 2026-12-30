-- One purchase and one sale for every NPC script with a trade window of its own (O1329; server/README.md "NPC scripts with their own
-- trade window (O1329)"). The stock window (npc/lib/npcsystem/modules.lua) has its own. tools/patch_shop_trade.py makes the base
-- scripts open their window here; a new NPC does the same:
--   ChaosShopTrade.open(cid, list[, currency])
--       list      {{id =, buy =, sell =, name =[, subType =]}, ...}; a price that is no whole number above 0 is "not traded this way"
--       currency  nil: gold, carried and in the bank; else a spec of chaos_npc_currency.lua: {item = id} or {storage = key, name = "..."}
-- What always holds: the item is on the list with a price, the amount is a whole number from 1 to 100, and nothing changes hands
-- before all of it is checked. A sale pays only after the items were removed; a purchase delivers only after the price was taken.
-- The number a client sends beside the item is used for nothing but the kind of a fluid. Lua 5.1 / LuaJIT and 5.3.
-- Tests: tools/patch_shop_trade_test.py.
ChaosShopTrade = ChaosShopTrade or {}
local T = ChaosShopTrade

T.MOST = 100 -- the engine's own limit of a trade packet
T.TOP = 2000000000 -- a storage is a signed 32-bit number
T.BAG, T.BAG_PRICE = 1988, 0 -- "buy in backpacks" of the base scripts: brown backpacks, free as before

local function whole(n)
	n = tonumber(n)
	return n and n > 0 and n == math.floor(n) and n < T.TOP and n or nil
end

-- {[id] = {id, buy, sell, name, subType}}: an item listed twice keeps the last price of each side, as the base scripts did
function T.goods(list)
	local out = {}
	for _, row in pairs(list) do
		local id = whole(row.id)
		if id then
			local g = out[id] or {id = id}
			g.buy, g.sell = whole(row.buy) or g.buy, whole(row.sell) or g.sell
			g.name, g.subType = row.name or g.name, whole(row.subType or row.subtype) or g.subType
			out[id] = g
		end
	end
	return out
end

-- ---------------------------------------------------------------- the money
local function coins(spec, n)
	if not spec then
		return n .. (n == 1 and " gold coin" or " gold coins")
	elseif spec.item then
		local kind = ItemType(spec.item)
		return n .. " " .. (n == 1 and kind:getName() or kind:getPluralName()):lower()
	end
	return n .. " " .. (spec.name or "coins")
end

function T.balance(player, spec)
	if not spec then
		return player:getTotalMoney()
	elseif spec.item then
		return player:getItemCount(spec.item)
	end
	return math.max(0, tonumber(player:getStorageValue(spec.storage)) or 0)
end

local function charge(player, spec, n)
	if not spec then
		return player:removeTotalMoney(n) == true
	elseif spec.item then
		return player:removeItem(spec.item, n) == true
	end
	player:setStorageValue(spec.storage, T.balance(player, spec) - n)
	return true
end

local function pay(player, spec, n)
	if not spec then
		player:addMoney(n)
		if ChaosNpcGold then
			ChaosNpcGold.sold(player, n) -- the balance telemetry (O1312)
		end
	elseif spec.item then
		player:addItem(spec.item, n)
	else
		player:setStorageValue(spec.storage, T.balance(player, spec) + n)
	end
end

local function changed(player, spec)
	if spec and spec.storage and sendReputationToPlayer then
		sendReputationToPlayer(player) -- the town coins of the reputation window
	end
end

-- ---------------------------------------------------------------- the room
local function freeSlots(player)
	local bag = player:getSlotItem(CONST_SLOT_BACKPACK or 3)
	return bag and bag:isContainer() and bag:getEmptySlots(true) or 0
end

local function slots(id, n)
	return ItemType(id):isStackable() and math.ceil(n / 100) or n
end

local function say(player, text)
	player:sendTextMessage(MESSAGE_INFO_DESCR, text)
end

-- ---------------------------------------------------------------- the two trades
-- true when it was done; else nothing changed
function T.buy(player, goods, spec, id, amount, ignoreCap, inBackpacks)
	local g = goods[id]
	amount = whole(amount)
	if not (g and g.buy and amount and amount <= T.MOST) then
		return false
	end
	local cost, kind = g.buy * amount, ItemType(id)
	if T.balance(player, spec) < cost then
		say(player, "You do not have enough: this costs " .. coins(spec, cost) .. ".")
		return false
	end
	local units = slots(id, amount)
	local size = ItemType(T.BAG):getCapacity()
	local bags = inBackpacks and size > 0 and math.ceil(units / size) or 0
	if not ignoreCap then -- "ignore capacity": what does not fit is put on the floor, as at every NPC
		if player:getFreeCapacity() < kind:getWeight(amount) + bags * ItemType(T.BAG):getWeight(1) then
			say(player, "You do not have enough capacity.")
			return false
		elseif freeSlots(player) < (bags > 0 and bags or units) then
			say(player, "You do not have enough room in your backpack.")
			return false
		end
	end
	if not charge(player, spec, cost) then
		say(player, "You do not have enough: this costs " .. coins(spec, cost) .. ".")
		return false
	end
	local left, bag, inBag = amount, nil, 0
	for _ = 1, units do
		local n = kind:isStackable() and math.min(100, left) or 1
		-- a stack: its size; a fluid: the shop's; charges: a full item
		local item = Game.createItem(id, kind:isStackable() and n or g.subType or math.max(1, kind:getCharges()))
		left = left - n
		if bags > 0 then
			if not bag then
				bag, inBag = Game.createItem(T.BAG, 1), 0
			end
			bag:addItemEx(item)
			inBag = inBag + 1
			if inBag == size or left < 1 then
				player:addItemEx(bag, true)
				bag = nil
			end
		else
			player:addItemEx(item, true) -- never lost: the room was checked, else the floor
		end
	end
	say(player, string.format("Bought %dx %s for %s.", amount, g.name or kind:getName(), coins(spec, cost)))
	changed(player, spec)
	return true
end

function T.sell(player, goods, spec, id, amount, subType, ignoreEquipped)
	local g = goods[id]
	amount = whole(amount)
	if not (g and g.sell and amount and amount <= T.MOST) then
		return false
	end
	local kind = ItemType(id)
	local sub, keep = kind:isFluidContainer() and subType or -1, not spec and ChaosShopKeep -- a shop that pays gold keeps rare items (O1328)
	if keep then
		amount = keep.part(player, id, amount, sub, ignoreEquipped and true or false)
		if amount < 1 then
			return false -- the player is told what stays
		end
	end
	local value = g.sell * amount
	if spec and spec.item then
		-- the coins need room; what is sold out of the bags makes some
		local gives = not kind:isStackable() and ignoreEquipped and amount or 0
		if player:getFreeCapacity() + kind:getWeight(amount) < ItemType(spec.item):getWeight(value) or freeSlots(player) + gives < slots(spec.item, value) then
			say(player, "You do not have room for " .. coins(spec, value) .. ".")
			return false
		end
	elseif spec and T.balance(player, spec) + value > T.TOP then
		say(player, "You cannot hold more " .. (spec.name or "coins") .. ".")
		return false
	end
	local gone
	if keep then
		gone = keep.take(player, id, amount, sub, ignoreEquipped and true or false)
	else
		gone = player:removeItem(id, amount, sub, ignoreEquipped and true or false)
	end
	if gone ~= true then
		say(player, "You do not have this item.")
		return false
	end
	pay(player, spec, value)
	say(player, string.format("Sold %dx %s for %s.", amount, g.name or kind:getName(), coins(spec, value)))
	changed(player, spec)
	return true
end

function T.open(cid, list, spec)
	local goods = T.goods(list)
	local function trade(fn)
		return function(who, id, subType, amount, a, b)
			local player = Player(who)
			if not player then
				return false
			end
			local done = fn(player, id, subType, amount, a, b)
			if spec and ChaosNpcCurrency then
				ChaosNpcCurrency.announce(player, spec, true) -- the balance in the window
			end
			return done
		end
	end
	T.opening = spec -- the receipts of the window name what was paid in this currency (chaos_shop_keep.lua)
	local opened = openShopWindow(cid, list,
		trade(function(player, id, _, amount, ignoreCap, inBackpacks) return T.buy(player, goods, spec, id, amount, ignoreCap, inBackpacks) end),
		trade(function(player, id, subType, amount, ignoreEquipped) return T.sell(player, goods, spec, id, amount, subType, ignoreEquipped) end))
	T.opening = nil
	return opened
end

return T
