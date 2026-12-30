-- A common NPC shop never takes an item of rarity Magic or above nor a unique (O1328; server/README.md "Common shops keep rare
-- items (O1328)"). The stock sale takes copies by item id, whichever comes first in the bags, and pays the plain price for all.
-- tools/patch_shop_keep.py puts these calls into the shops that pay gold: the trade window, the sale by chat, the base scripts
-- with a window of their own. The Loot Buyer, salvage, the market and the Auto Seller do not come through here.
--   ChaosShopKeep.part(player, id, amount[, subType[, ignoreEquipped]])
--       how many of `amount` this shop may take: the plain copies when some of them must stay, else `amount` untouched (the shop then
--       says itself what is missing). What stays is told to the player. 0: nothing to sell, no payment
--   ChaosShopKeep.take(player, id, amount[, subType[, ignoreEquipped]])
--       takes them, never a kept copy, with the one removal of all shops (ChaosShopTrade.find and .take): every answer of the engine
--       is read. True when all `amount` are gone, else false and the player holds what it held
--   ChaosShopKeep.kept(n)
--       a shop with rules of its own (the Loot Buyer) says how many copies of the running sale stayed
-- It also wraps openShopWindow: every sale of every shop is answered to the client by a receipt (README, "What the client hears").
-- The kept item is never moved or changed. Locked items (chaos_locked) are left out of both, as the engine does; a container with a
-- kept item inside stays too. Lua 5.1 / LuaJIT and 5.3. Tests: tools/patch_shop_keep_test.py.
if not ChaosRarity then
	dofile("data/lib/chaos_rarity.lua")
end
if not ChaosShopTrade then
	dofile("data/lib/chaos_shop_trade.lua")
end

ChaosShopKeep = ChaosShopKeep or {}
local K = ChaosShopKeep

K.FROM = 3 -- the place of Magic in the order of ChaosRarity
K.WAIT = 700 -- ms without another sale before the player is told: "Sell all" is one packet per kind of item, and gets one message
K.OPCODE = 113 -- ChaosOpcodes.npcCurrency, the opcode of the client's trade window
K.sale = nil -- the sale of a trade window that runs now: {kept = n, paid = n}; paid: the gold ChaosNpcGold.sold was told
K.told = K.told or {} -- [creature id] = {rarity = n, unique = n, seq = n}

local function custom(item, key)
	local ok, v = pcall(function() return item:getCustomAttribute(key) end)
	return ok and v or nil
end

local function locked(item)
	local v = custom(item, "chaos_locked")
	return v ~= nil and v ~= false and v ~= "" and (tonumber(v) or 1) ~= 0
end

-- "unique", "rarity" or nil for the item alone
function K.why(item)
	if custom(item, "chaos_unique") ~= nil then
		return "unique"
	end
	return ChaosRarity.rank(custom(item, "rarity")) >= K.FROM and "rarity" or nil
end

local function inside(container, fn)
	for i = 0, container:getSize() - 1 do
		local item = container:getItem(i)
		if item then
			fn(item)
			if item:isContainer() then
				inside(item, fn)
			end
		end
	end
end

-- the copies a removal by id would look at (worn ones too unless ignoreEquipped, then every bag): the units of the plain ones, kept = {rarity = n, unique = n}
function K.look(player, id, subType, ignoreEquipped)
	local units, kept = 0, {rarity = 0, unique = 0}
	local fluid, stacks = ItemType(id):isFluidContainer(), ItemType(id):isStackable()
	local function see(item)
		if item:getId() ~= id or (fluid and (subType or -1) ~= -1 and item:getSubType() ~= subType) then
			return
		end
		local stays, r, u = locked(item), 0, 0
		local function count(it)
			local why = K.why(it)
			r, u = r + (why == "rarity" and 1 or 0), u + (why == "unique" and 1 or 0)
		end
		count(item)
		if item:isContainer() then
			inside(item, function(it)
				stays = stays or locked(it)
				count(it)
			end)
		end
		if stays then
			return
		elseif r + u > 0 then
			kept.rarity, kept.unique = kept.rarity + r, kept.unique + u
			return
		end
		units = units + (stacks and item:getCount() or 1)
	end
	for slot = 1, 10 do
		local item = player:getSlotItem(slot)
		if item then
			if not ignoreEquipped and item:getId() == id then
				see(item)
			elseif item:isContainer() then
				inside(item, see)
			end
		end
	end
	return units, kept
end

function K.text(player, rarity, unique)
	if not (ChaosI18n and ChaosI18n.npcText) then
		pcall(dofile, "data/scripts/chaos/i18n_core.lua")
	end
	local function t(key, n)
		if ChaosI18n and ChaosI18n.npcText then
			return ChaosI18n.npcText(player, key, n)
		end
		return key:format(n)
	end
	local parts = {}
	if rarity > 0 then
		parts[#parts + 1] = t(rarity == 1 and "Kept %d item with a rarity: the Loot Buyer pays more for it."
			or "Kept %d items with a rarity: the Loot Buyer pays more for them.", rarity)
	end
	if unique > 0 then
		parts[#parts + 1] = t(unique == 1 and "Kept %d unique item: salvage it or sell it on the market."
			or "Kept %d unique items: salvage them or sell them on the market.", unique)
	end
	return table.concat(parts, " ")
end

local function tell(cid, seq)
	local row = K.told[cid]
	if not row or row.seq ~= seq then
		return -- another sale came after: its own event tells it all
	end
	K.told[cid] = nil
	local player = Player(cid)
	if player then
		player:sendTextMessage(MESSAGE_INFO_DESCR, K.text(player, row.rarity, row.unique))
	end
end

local function note(player, rarity, unique)
	local cid = player:getId()
	local row = K.told[cid]
	if not row then
		if rarity + unique == 0 then
			return
		end
		row = {rarity = 0, unique = 0, seq = 0}
		K.told[cid] = row
	end
	row.rarity, row.unique, row.seq = row.rarity + rarity, row.unique + unique, row.seq + 1
	addEvent(tell, K.WAIT, cid, row.seq)
end

function K.kept(n)
	if K.sale then
		K.sale.kept = K.sale.kept + n
	end
end

function K.part(player, id, amount, subType, ignoreEquipped)
	local units, kept = K.look(player, id, subType, ignoreEquipped)
	local stay = kept.rarity + kept.unique
	if stay == 0 or units >= amount then
		note(player, 0, 0)
		return amount
	end
	-- no more is told than was asked to be sold; uniques first
	local unique = math.min(kept.unique, amount - units)
	local rarity = math.min(kept.rarity, amount - units - unique)
	note(player, rarity, unique)
	K.kept(rarity + unique)
	return units
end

function K.take(player, id, amount, subType, ignoreEquipped)
	if amount < 1 then
		return false
	end
	local rows = ChaosShopTrade.find(player, id, amount, subType or -1, ignoreEquipped or false, K.why)
	return rows and ChaosShopTrade.take(player, rows) and true or false
end

-- ---------------------------------------------------------------- the receipt of a sale
local function send(player, text)
	pcall(function() player:sendExtendedOpcode(K.OPCODE, text) end)
end

-- the money of the shop: gold, or the currency ChaosShopTrade.open names while it opens the window
local function balance(player, spec)
	return spec and ChaosShopTrade.balance(player, spec) or player:getTotalMoney()
end

-- openShopWindow with a receipt after every sale; `real` is the engine's
function K.window(real)
	return function(cid, list, onBuy, onSell)
		local player = Player(cid)
		if not (player and onSell) then
			return real(cid, list, onBuy, onSell)
		end
		local spec = ChaosShopTrade and ChaosShopTrade.opening
		send(player, '{"action":"saleSupport","data":{"version":1}}')
		return real(cid, list, onBuy, function(who, id, subType, amount, ...)
			local seller = Player(who)
			if not seller then
				return onSell(who, id, subType, amount, ...)
			end
			local kind = ItemType(id)
			local sub = kind:isFluidContainer() and subType or -1
			local had, money = seller:getItemCount(id, sub), balance(seller, spec)
			local sale = {kept = 0, paid = 0}
			K.sale = sale
			local ok, res = pcall(onSell, who, id, subType, amount, ...)
			K.sale = nil
			-- gold that found no room lies on the floor and is in no balance: what the shop told the telemetry comes first
			local paid = sale.paid > 0 and sale.paid or math.max(0, balance(seller, spec) - money)
			-- no more than was asked: a bag that is sold may hold others of its kind, which go with it unpaid
			local sold = math.min(amount, math.max(0, had - seller:getItemCount(id, sub)))
			if not res and paid == 0 then
				sold = 0 -- refused or undone, wherever the item went back to
			end
			send(seller, string.format('{"action":"saleResult","data":{"item":%d,"requested":%d,"sold":%d,"kept":%d,"paid":%d}}', kind:getClientId(),
				amount, sold, math.min(sale.kept, amount - sold), paid)) -- never more than was asked
			if not ok then
				error(res, 0)
			end
			return res
		end)
	end
end

if openShopWindow and not K.wrapped then
	K.wrapped = true
	openShopWindow = K.window(openShopWindow)
end

return K
