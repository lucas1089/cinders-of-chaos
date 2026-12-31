-- One purchase and one sale for every NPC script with a trade window of its own (O1329; server/README.md "NPC scripts with their own
-- trade window (O1329)"). The stock window (npc/lib/npcsystem/modules.lua) has its own. tools/patch_shop_trade.py makes the base
-- scripts open their window here; a new NPC does the same:
--   ChaosShopTrade.open(cid, list, currency, style[, npcHandler])
--       list      {{id =, buy =, sell =, name =[, subType =]}, ...}; a price that is no whole number above 0 is "not traded this way"
--       currency  nil: gold, carried and in the bank; else a spec of chaos_npc_currency.lua: {item = id} or {storage = key, name = "..."}
--       style     a name of T.STYLES: the words of the shop and the rules in which the base scripts differ
-- What always holds: the item is on the list with a price, the amount is a whole number from 1 to 100. A purchase takes the price and
-- then delivers; a sale takes the items and then pays. Every answer of the engine is read, and what arrived is counted: the engine
-- says "no error" when only a part of a stack found room. A step that fails undoes the ones before it, so a trade is done in full or
-- not at all. What an undone trade gives back stays with the player whatever they weigh, never on the floor (T.put). Only if the undoing fails too the server log says what is missing ([Error - shop trade]). Gold is handed out by the
-- engine (player:addMoney), as in the base scripts and the stock window: coins that find no room lie on the floor, and that counts as paid.
-- The change of a purchase in gold is given after the goods and goes to the bags, whatever it weighs.
-- The number a client sends beside the item is used for nothing but the kind of a fluid. Lua 5.1 / LuaJIT and 5.3.
-- Tests: tools/patch_shop_trade_test.py.
ChaosShopTrade = ChaosShopTrade or {}
local T = ChaosShopTrade

T.MOST = 100 -- the engine's own limit of a trade packet
T.TOP = 2000000000 -- a storage is a signed 32-bit number
T.BAG = 1988 -- "buy in backpacks" of the base scripts: brown backpacks, free as before

local SMALL, INFO = MESSAGE_STATUS_SMALL, MESSAGE_INFO_DESCR

-- the coins of an item currency: "coin" for one (many = false), else "coins"
local function coin(spec, many, lower)
	local kind = ItemType(spec.item)
	local name = many and kind:getPluralName() or kind:getName()
	return lower and name:lower() or name
end

-- the base scripts' own words and rules, one entry a family of scripts:
--   bought, sold (spec, n, name, total)   the message after a trade; without `sold` the shop's sale does nothing, as before
--   poor (spec), cap                      {message type, text}: not enough money, not enough capacity
--   capFirst   the capacity is looked at before the money
--   bags       knows "buy in backpacks" (the others deliver loose); noBag: the words when the bag finds no room
--   floor      with "ignore capacity" on, what finds no room lies on the floor
--   worn       what a sale takes: "ask" follows the window's "ignore equipped", true: worn items too, false: never a worn one
--   sellCap    a sale looks at the capacity too, unless "ignore equipped" is on
--   room       the NPC says this when there is no room
T.STYLES = {
	gold = {capFirst = true, bags = true, worn = "ask", cap = {SMALL, "You don't have enough cap."}, noBag = {SMALL, "You don't have enough container."},
		poor = function() return {SMALL, "You do not have enough money."} end,
		bought = function(_, n, name, total) return string.format("You bought %dx %s for %d gold coins.", n, name, total) end,
		sold = function(_, n, name, total) return string.format("You sold %dx %s for %d gold coins.", n, name, total) end},
	gnome = {worn = "ask", room = "First make sure you have enough space in your inventory.",
		poor = function() return {SMALL, "You do not have enough money."} end,
		bought = function(_, n, name, total) return string.format("Bought %dx %s for %d gold.", n, name, total) end},
	town = {floor = true, worn = true, cap = {INFO, "You don't have enough capacity."},
		poor = function(spec) return {INFO, "You don't have enough " .. spec.name .. "."} end,
		bought = function(spec, n, name, total) return string.format("Bought %dx %s for %d %s.", n, name, total, spec.name) end,
		sold = function(spec, n, name, total) return string.format("Sold %dx %s for %d %s.", n, name, total, spec.name) end},
	azure = {floor = true, capFirst = true, worn = false, sellCap = true, cap = {INFO, "You don't have enough cap."},
		poor = function() return {INFO, "You don't have enough Azure Coins."} end,
		bought = function(spec, n, name, total) return string.format("Bought %dx %s for %d %s.", n, name, total, coin(spec, n > 1, true)) end,
		sold = function(spec, n, name, total) return string.format("Sell %dx %s for %d %s.", n, name, total, coin(spec, true)) end},
	silver = {floor = true, capFirst = true, cap = {INFO, "You don't have enough cap."},
		poor = function() return {INFO, "You don't have enough Silver Tokens."} end,
		bought = function(spec, n, name, total) return string.format("Bought %dx %s for %d %s.", n, name, total, coin(spec, n > 1, true)) end},
	sweets = {floor = true, capFirst = true, cap = {INFO, "You don't have enough capacity."},
		poor = function(spec) return {INFO, "You don't have enough " .. coin(spec, true, true) .. "."} end,
		bought = function(spec, n, name, total) return string.format("Bought %dx %s for %d %s.", n, name, total, coin(spec, true, true)) end},
}

local function whole(n)
	n = tonumber(n)
	return n and n > 0 and n == math.floor(n) and n < T.TOP and n or nil
end

-- {[id] = {id, buy, sell, name, subType}}: of an item listed twice the last row counts, as in the base scripts
function T.goods(list)
	local out = {}
	for i = 0, #list do
		local row = list[i]
		local id = row and whole(row.id)
		if id then
			out[id] = {id = id, buy = whole(row.buy), sell = whole(row.sell), name = row.name or ItemType(id):getName(), subType = whole(row.subType or row.subtype)}
		end
	end
	return out
end

local function say(player, words)
	player:sendTextMessage(words[1], words[2])
end

local function noRoom(player)
	player:sendCancelMessage(RETURNVALUE_NOTENOUGHROOM) -- the engine's own words
end

local function failed(player, what)
	print(string.format("[Error - shop trade] %s: %s", player:getName(), what))
end

-- ---------------------------------------------------------------- what the player carries
local function units(item)
	return ItemType(item:getId()):isStackable() and item:getCount() or 1
end

-- fn(item) for everything in a container, level by level, as the engine walks a bag; true when fn stopped the walk
local function each(container, fn)
	local queue, at = {container}, 1
	while queue[at] do
		for i = 0, queue[at]:getSize() - 1 do
			local item = queue[at]:getItem(i)
			if item then
				if fn(item) then
					return true
				end
				if item:isContainer() then
					queue[#queue + 1] = item
				end
			end
		end
		at = at + 1
	end
	return false
end

-- every carried copy of an item, worn or in a bag: {{item, units}, ...}, and how many units
local function copies(player, id)
	local rows, n = {}, 0
	local function see(item)
		if item:getId() == id then
			rows[#rows + 1] = {item, units(item)}
			n = n + units(item)
		end
	end
	for slot = 1, 10 do
		local item = player:getSlotItem(slot)
		if item then
			see(item)
			if item:isContainer() then
				each(item, see)
			end
		end
	end
	return rows, n
end

local function locked(item) -- the engine's Item::isChaosLocked
	local ok, v = pcall(function() return item:getCustomAttribute("chaos_locked") end)
	return ok and v ~= nil and v ~= false and v ~= "" and (tonumber(v) or 1) ~= 0
end

-- ---------------------------------------------------------------- to the player
-- n units of an item as new items that nobody holds yet, {{item, units}, ...}; nil when the engine makes none
local function make(id, n, subType)
	local kind, out = ItemType(id), {}
	while n > 0 do
		local count = kind:isStackable() and math.min(100, n) or 1
		-- a stack: its size; a fluid: the shop's; charges: a full item
		local item = Game.createItem(id, kind:isStackable() and count or subType or math.max(1, kind:getCharges()))
		if not item then
			return nil
		end
		out[#out + 1] = {item, count}
		n = n - count
	end
	return out
end

-- the made items packed into backpacks; nil when it did not work
local function pack(rows, id)
	local size, out = ItemType(T.BAG):getCapacity(), {}
	for i, row in ipairs(rows) do
		if (i - 1) % size == 0 then
			local bag = Game.createItem(T.BAG, 1)
			if not bag then
				return nil
			end
			out[#out + 1] = {bag, id == T.BAG and 1 or 0, bag = true}
		end
		local last = out[#out]
		if last[1]:addItemEx(row[1]) ~= RETURNVALUE_NOERROR then
			return nil
		end
		last[2] = last[2] + row[2]
	end
	return out
end

-- hands made items of one kind over: true, or false when the player holds what it held before. `floor`: what finds no room may lie there
local function deliver(player, id, rows, floor)
	local held, before = copies(player, id)
	local want, onFloor, ok = 0, {}, true
	for _, row in ipairs(rows) do
		if player:addItemEx(row[1], false) == RETURNVALUE_NOERROR then
			want, row.given = want + row[2], true
		elseif floor and player:addItemEx(row[1], true) == RETURNVALUE_NOERROR then
			onFloor[#onFloor + 1] = row
		else
			ok = false
			break
		end
	end
	local now, after = copies(player, id)
	local short = before + want - after
	if ok and short > 0 then -- a part of a stack found no room
		local rest = floor and make(id, short)
		ok = rest and true or false
		for _, row in ipairs(rest or {}) do
			ok = ok and player:addItemEx(row[1], true) == RETURNVALUE_NOERROR
			if ok then
				onFloor[#onFloor + 1] = row
			end
		end
	end
	if ok then
		return true
	end
	-- taken back: whole bags, then the copies that are new and what the old stacks grew by
	local function gone(done, n)
		if done ~= true then
			failed(player, string.format("%dx item %d could not be taken back", n, id))
		end
	end
	for _, row in ipairs(rows) do
		if row.bag and row.given then
			gone(row[1]:remove(), row[2])
		end
	end
	for _, row in ipairs(onFloor) do
		gone(row[1]:remove(), row[2])
	end
	now = copies(player, id)
	for _, row in ipairs(now) do
		local had = 0
		for _, old in ipairs(held) do
			if old[1] == row[1] then
				had = old[2]
				break
			end
		end
		if row[2] > had then
			gone(row[1]:remove(row[2] - had), row[2] - had)
		end
	end
	return false
end

-- ---------------------------------------------------------------- from the player
-- the copies player:removeItem would take, in its order: {{item, units}, ...}, or nil when there are too few. `why(item)`: true for one
-- that must stay with the player, as a bag that holds one
function T.find(player, id, amount, subType, ignoreEquipped, why)
	local rows, left = {}, amount
	local function stays(item)
		return locked(item) or (why and why(item)) and true or false
	end
	local function held(item)
		return stays(item) or (item:isContainer() and each(item, stays))
	end
	local function see(item)
		if item:getId() ~= id or (subType ~= -1 and item:getSubType() ~= subType) or held(item) then
			return false
		end
		local n = math.min(left, units(item))
		rows[#rows + 1], left = {item, n}, left - n
		return left < 1
	end
	for slot = 1, 10 do
		local item = player:getSlotItem(slot)
		if item then
			local done
			if not ignoreEquipped and item:getId() == id and not held(item) then
				done = see(item)
			else
				done = item:isContainer() and each(item, see)
			end
			if done then
				return rows
			end
		end
	end
	return nil
end

-- the full clone of an item (rarity, name, action id, every attribute of ours) and its time left in ms (0: it has none). The clone
-- of an item with time left would run out in the engine on its own, so it is made without, and gets the time when it is given back
local function still(item)
	local time = tonumber(item:getAttribute("duration")) or 0
	if time <= 0 then
		return item:clone(), 0
	end
	item:removeAttribute("duration")
	local copy = item:clone()
	if item:setAttribute("duration", time) ~= true then
		return nil, 0
	end
	if copy then
		copy:removeAttribute("decaystate") -- "is running out", of the original
	end
	return copy, time
end

-- an item of an undone trade back to its player: to its place, to the bag it came from, else to a worn bag (the backpack first). It was
-- theirs before, so neither the weight nor a full bag may refuse it: the engine lets a bag take it with FLAG_NOLIMIT, a worn slot never
-- (a player over the limit finds the worn item in the backpack). Without any bag that takes it: the inbox of the depot, and the log says so
function T.put(player, item, slot, parent)
	if slot and player:addItemEx(item, false, slot) == RETURNVALUE_NOERROR then
		return true
	end
	local bags = {}
	if not slot and parent and parent.addItemEx then
		if parent:addItemEx(item) == RETURNVALUE_NOERROR then
			return true
		end
		bags[1] = parent
	end
	for i = 0, 10 do
		local worn = player:getSlotItem(i == 0 and CONST_SLOT_BACKPACK or i)
		if worn and worn:isContainer() then
			bags[#bags + 1] = worn
		end
	end
	for _, full in ipairs({false, true}) do -- a bag with a free place first
		for _, bag in ipairs(bags) do
			if (bag:getSize() >= bag:getCapacity()) == full and bag:addItemEx(item, INDEX_WHEREEVER, FLAG_NOLIMIT) == RETURNVALUE_NOERROR then
				return true
			end
		end
	end
	local inbox = player:getInbox()
	if inbox and inbox:addItemEx(item, INDEX_WHEREEVER, FLAG_NOLIMIT) == RETURNVALUE_NOERROR then
		failed(player, string.format("%dx item %d of an undone trade went to the inbox", units(item), item:getId()))
		return true
	end
	return false
end

-- takes those copies: a function that puts them back where they were with all they carried, or nil when nothing was taken
function T.take(player, rows)
	local undo = {}
	for i, row in ipairs(rows) do
		local item, n = row[1], row[2]
		local id, had = item:getId(), units(item)
		if n < had then -- a part of a stack: the stack grows again
			undo[i] = function() return item:transform(id, had) and units(item) == had end
		else
			local copy, time = still(item)
			if not copy then
				return nil
			end
			local parent, slot = item:getParent(), nil
			for s = 1, 10 do
				slot = slot or (player:getSlotItem(s) == item and s or nil)
			end
			undo[i] = function()
				if time > 0 and copy:setAttribute("duration", time) ~= true then
					return false
				end
				return T.put(player, copy, slot, parent)
			end
		end
	end
	local function back(upTo)
		for i = upTo, 1, -1 do
			if not undo[i]() then
				failed(player, string.format("%dx sold item could not be given back", rows[i][2]))
			end
		end
	end
	for i, row in ipairs(rows) do
		if row[1]:remove(row[2]) ~= true then
			back(i - 1)
			return nil
		end
	end
	return function() back(#rows) end
end

-- ---------------------------------------------------------------- the money
function T.balance(player, spec)
	if not spec then
		return player:getTotalMoney()
	elseif spec.item then
		return player:getItemCount(spec.item)
	end
	return math.max(0, tonumber(player:getStorageValue(spec.storage)) or 0)
end

local function store(player, key, value)
	return player:setStorageValue(key, value) == true and tonumber(player:getStorageValue(key)) == value
end

-- the gold coins, the biggest first: {{id, worth}, ...}
local function kinds()
	local out = {}
	for _, row in ipairs({{"ITEM_DEMONIAC_COIN", 100000000}, {"ITEM_AMBER_COIN", 1000000}, {"ITEM_CRYSTAL_COIN", 10000}, {"ITEM_PLATINUM_COIN", 100}, {"ITEM_GOLD_COIN", 1}}) do
		local id = rawget(_G, row[1])
		if id then
			out[#out + 1] = {id, row[2]}
		end
	end
	return out
end

-- the coins of a price of n and the change that is due: {{item, units}, ...}, change. The smallest stacks first, as the engine pays; nil
-- when the coins found here are too few
local function coinsFor(player, n)
	local all, rows = {}, {}
	for _, kind in ipairs(kinds()) do
		for _, row in ipairs((copies(player, kind[1]))) do
			all[#all + 1] = {row[1], row[2], kind[2], #all}
		end
	end
	table.sort(all, function(a, b)
		local x, y = a[2] * a[3], b[2] * b[3]
		if x ~= y then
			return x < y
		end
		return a[4] < b[4]
	end)
	for _, row in ipairs(all) do
		local k = math.min(row[2], math.ceil(n / row[3]))
		rows[#rows + 1], n = {row[1], k}, n - k * row[3]
		if n <= 0 then
			return rows, -n
		end
	end
	return nil
end

-- gold that is the player's own: coins in the bags (T.put), what finds no place there in the bank. The engine's addMoney may use the floor
local function give(player, n)
	for _, kind in ipairs(kinds()) do
		for _, row in ipairs(make(kind[1], math.floor(n / kind[2])) or {}) do
			if not T.put(player, row[1]) then
				break
			end
			n = n - row[2] * kind[2]
		end
	end
	if n > 0 and player:setBankBalance(player:getBankBalance() + n) ~= true then
		failed(player, n .. " gold could not be given back")
	end
end

-- takes the price: a function that gives it back as it was, or nil when nothing was taken; and one that gives the change, if any is due
local function charge(player, spec, n)
	if not spec then
		local before, bank = player:getTotalMoney(), player:getBankBalance()
		if n <= before - bank then -- all from the purse: the coins leave one by one, and the change waits for the end of the trade
			local rows, change = coinsFor(player, n)
			if rows then
				local back = T.take(player, rows)
				return back, back and function() return give(player, change) end
			end
		end
		local function back(owed) -- the bank gets what it paid, the player the rest in coins
			local fromBank = math.min(owed, bank - player:getBankBalance())
			if fromBank > 0 and player:setBankBalance(player:getBankBalance() + fromBank) == true then
				owed = owed - fromBank
			end
			give(player, owed)
		end
		-- the change of a big coin that finds no room lies on the floor, as in the base scripts: it is the player's, so the price is paid when
		-- the purse and the bank lost at least that much, and an undone purchase gives back the price, not all they lost
		local done = player:removeTotalMoney(n)
		local lost = before - player:getTotalMoney()
		if done == true and lost >= n then
			return function() back(n) end
		end
		if lost > 0 then
			back(math.min(lost, n))
		end
		return nil
	elseif spec.item then
		local rows = T.find(player, spec.item, n, -1, false)
		return rows and T.take(player, rows)
	end
	local had = T.balance(player, spec)
	local function back()
		if not store(player, spec.storage, had) then
			failed(player, string.format("storage %d could not be set back to %d", spec.storage, had))
		end
	end
	if store(player, spec.storage, had - n) then
		return back
	elseif T.balance(player, spec) ~= had then
		back()
	end
	return nil
end

-- `coins`: the made coins of an item currency. true, or false when nothing was paid
local function pay(player, spec, n, coins)
	if not spec then
		if player:addMoney(n) ~= true then
			return false
		end
		if ChaosNpcGold then
			ChaosNpcGold.sold(player, n) -- the balance telemetry (O1312)
		end
		return true
	elseif spec.item then
		return deliver(player, spec.item, coins, false)
	end
	local had = T.balance(player, spec)
	if store(player, spec.storage, had + n) then
		return true
	elseif T.balance(player, spec) ~= had and not store(player, spec.storage, had) then
		failed(player, string.format("storage %d could not be set back to %d", spec.storage, had))
	end
	return false
end

local function changed(player, spec)
	if spec and spec.storage and sendReputationToPlayer then
		sendReputationToPlayer(player) -- the town coins of the reputation window
	end
end

-- ---------------------------------------------------------------- the two trades
-- true when it was done; else nothing changed
function T.buy(player, goods, spec, style, id, amount, ignoreCap, inBackpacks, npcHandler)
	local g = goods[id]
	amount = whole(amount)
	if not (g and g.buy and amount and amount <= T.MOST) then
		return false
	end
	local cost, kind = g.buy * amount, ItemType(id)
	local bagged = inBackpacks and style.bags
	local function money()
		if T.balance(player, spec) >= cost then
			return true
		end
		say(player, style.poor(spec))
	end
	local function capacity()
		local bags = bagged and math.ceil((kind:isStackable() and math.ceil(amount / 100) or amount) / ItemType(T.BAG):getCapacity()) or 0
		if ignoreCap or not style.cap or player:getFreeCapacity() >= kind:getWeight(amount) + bags * ItemType(T.BAG):getWeight(1) then
			return true
		end
		say(player, style.cap)
	end
	local first, second = money, capacity
	if style.capFirst then
		first, second = capacity, money
	end
	if not (first() and second()) then
		return false
	end
	-- everything is made, and packed, before the price is taken
	local rows = make(id, amount, g.subType)
	rows = rows and (bagged and pack(rows, id) or not bagged and rows)
	if not rows then
		player:sendCancelMessage(RETURNVALUE_NOTPOSSIBLE)
		return false
	end
	local refund, change = charge(player, spec, cost)
	if not refund then
		say(player, style.poor(spec))
		return false
	end
	if not deliver(player, id, rows, ignoreCap and style.floor) then
		refund()
		if style.room and npcHandler then
			npcHandler:say(style.room, player:getId())
		elseif bagged then
			say(player, style.noBag)
		else
			noRoom(player)
		end
		return false
	end
	if change then
		change()
	end
	say(player, {INFO, style.bought(spec, amount, g.name, cost)})
	changed(player, spec)
	return true
end

function T.sell(player, goods, spec, style, id, amount, subType, ignoreEquipped)
	local g = goods[id]
	amount = whole(amount)
	if not (style.sold and g and g.sell and amount and amount <= T.MOST) then
		return false
	end
	local kind = ItemType(id)
	local sub, bags = kind:isFluidContainer() and subType or -1, style.worn == "ask" and (ignoreEquipped and true or false) or style.worn == false
	local keep = not spec and ChaosShopKeep -- a shop that pays gold keeps rare items (O1328)
	if keep then
		amount = keep.part(player, id, amount, sub, bags)
		if amount < 1 then
			return false -- the player is told what stays
		end
	end
	local value = g.sell * amount
	if style.sellCap and not ignoreEquipped and player:getFreeCapacity() < kind:getWeight(amount) then
		say(player, {SMALL, style.cap[2]})
		return false
	elseif spec and spec.storage and T.balance(player, spec) + value > T.TOP then
		player:sendCancelMessage(RETURNVALUE_NOTPOSSIBLE)
		return false
	end
	local coins = spec and spec.item and make(spec.item, value)
	if spec and spec.item and not coins then
		player:sendCancelMessage(RETURNVALUE_NOTPOSSIBLE)
		return false
	end
	local rows = T.find(player, id, amount, sub, bags, keep and keep.why)
	local back = rows and T.take(player, rows)
	if not back then
		return false -- too few of them: the shop's list is sent again by the engine
	end
	if not pay(player, spec, value, coins) then
		back()
		noRoom(player)
		return false
	end
	say(player, {INFO, style.sold(spec, amount, g.name, value)})
	changed(player, spec)
	return true
end

-- O1339: the state of an opening ends with it, whatever came of it: `before` is back, an error goes on as it was, every answer is handed on
local function opened(before, ok, ...)
	T.opening = before
	if not ok then
		error((...), 0)
	end
	return ...
end

function T.open(cid, list, spec, style, npcHandler)
	style = T.STYLES[style]
	if not style or (spec and not (spec.item or (spec.storage and spec.name))) then
		print("[Error - shop trade] a window without a known style or currency stays closed")
		return false
	end
	local goods, buys, sells = T.goods(list), false, false
	for _, g in pairs(goods) do
		buys, sells = buys or g.buy ~= nil, sells or (style.sold and g.sell) ~= nil
	end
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
	local before = T.opening
	T.opening = spec -- the receipts of the window name what was paid in this currency (chaos_shop_keep.lua)
	return opened(before, pcall(openShopWindow, cid, list,
		buys and trade(function(player, id, _, amount, ignoreCap, inBackpacks) return T.buy(player, goods, spec, style, id, amount, ignoreCap, inBackpacks, npcHandler) end) or nil,
		sells and trade(function(player, id, subType, amount, ignoreEquipped) return T.sell(player, goods, spec, style, id, amount, subType, ignoreEquipped) end) or nil))
end

return T
