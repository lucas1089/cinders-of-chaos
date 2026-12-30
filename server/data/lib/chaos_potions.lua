-- Everfull potions: engine helpers with no event registration, so Veyra's NPC state (the {upgrade} and {lost} talk) can
-- load them too, as well as data/scripts/chaos/potions.lua.
-- Rules: data/scripts/chaos/potions_core.lua; numbers: potions_config.lua; README "Potions".
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosPotionsCore then
	dofile("data/scripts/chaos/potions_core.lua")
end
if not ChaosPotionsConfig then
	dofile("data/scripts/chaos/potions_config.lua")
end

ChaosPotions = ChaosPotions or {}
local PT = ChaosPotions
local K = ChaosPotionsCore
local NOERR = RETURNVALUE_NOERROR or 0

function PT.cfg()
	return ChaosPotionsConfig
end

-- the drink effect (potions_config.lua drinkFx, O1034): its id when the client pair recorded in config.lua draws it,
-- else nil. `text` is a config.lua text (tests); without it the file is read once.
function PT.parsePair(text)
	if type(text) ~= "string" then
		return nil
	end
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)")
	return v and tonumber(v) or nil
end

function PT.drinkEffect(text)
	local fx = PT.cfg().drinkFx
	if not fx then
		return nil
	end
	local pair
	if text ~= nil then
		pair = PT.parsePair(text)
	else
		if PT._pair == nil then
			local f = io.open("config.lua", "r")
			PT._pair = f and PT.parsePair(f:read("*a")) or false
			if f then
				f:close()
			end
		end
		pair = PT._pair or nil
	end
	if pair and pair >= fx.pair then
		return fx.effect
	end
	return nil
end

function PT.everfull(id)
	return K.everfull(PT.cfg(), id)
end

-- the Everfull item is in items.otb (install_potions.py ran)
function PT.installed(id)
	local ok, it = pcall(ItemType, id)
	return ok and it ~= nil and it:getId() ~= 0
end

local function itemId(item)
	local ok, id = pcall(function() return item:getId() end)
	return ok and id or nil
end

-- Every item of the roots, containers opened (breadth first). The cap only guards against a loop: a depot chest holds
-- thousands of items, and a flask past a lower cap would be missed, which lets the restore and the starter grant give a
-- second flask of the slot (O273 audit: the cap was 2000, the depot's own limit is about as large).
local WALK_LIMIT = 30000

local function walk(roots, fn)
	local queue, i = {}, 1
	for _, r in ipairs(roots) do
		queue[#queue + 1] = r
	end
	while i <= #queue and i < WALK_LIMIT do
		local item = queue[i]
		i = i + 1
		if fn(item) then
			return true
		end
		if item:isContainer() then
			for _, inner in ipairs(item:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	return false
end

local function roots(player)
	local out = {}
	for slot = CONST_SLOT_FIRST or 1, CONST_SLOT_LAST or 10 do
		local item = player:getSlotItem(slot)
		if item then
			out[#out + 1] = item
		end
	end
	-- the purse (store inbox): where the store delivers
	if player.getStoreInbox then
		local okP, purse = pcall(function() return player:getStoreInbox() end)
		if okP and purse then
			out[#out + 1] = purse
		end
	end
	local inbox = player.getInbox and player:getInbox()
	if inbox then
		out[#out + 1] = inbox
	end
	local okT, towns = pcall(Game.getTowns)
	for _, town in ipairs(okT and towns or {}) do
		local ok, chest = pcall(function() return player:getDepotChest(town:getId(), false) end)
		if ok and chest then
			out[#out + 1] = chest
		end
	end
	return out
end

-- the character has this Everfull potion somewhere (inventory, inbox, depots)
function PT.owned(player, id)
	return walk(roots(player), function(item)
		return itemId(item) == id
	end)
end

-- every Everfull item of the character (any tier, inventory, purse, inbox, depots): a list of {item = , id = }
function PT.everfullItems(player)
	local out = {}
	walk(roots(player), function(item)
		local id = itemId(item)
		if id and K.everfull(PT.cfg(), id) then
			out[#out + 1] = {item = item, id = id}
		end
		return false
	end)
	return out
end

-- the character has an Everfull item of this slot ("health" or "mana"), of any tier or line
function PT.ownedSlot(player, slot)
	for _, x in ipairs(PT.everfullItems(player)) do
		if K.everfull(PT.cfg(), x.id).key == slot then
			return true
		end
	end
	return false
end

-- a new Everfull potion, store-bound and locked (not traded, sold, dropped or lost on death). `from`: an old Everfull
-- item whose bound and lock attributes it keeps (a tier swap); the lock never drops below the bind value's rule (any
-- value but 0 locks, the client draws only 1 grey, so 1 becomes the bind value).
function PT.create(id, from)
	local c = PT.cfg()
	local item = Game.createItem(id, 1)
	if not item then
		return nil
	end
	local bound, lock = 1, K.bindLock(c)
	if from then
		local okB, b = pcall(function() return from:getCustomAttribute(c.attr.storebound) end)
		local okL, l = pcall(function() return from:getCustomAttribute(c.attr.lock) end)
		if okB and tonumber(b) and tonumber(b) ~= 0 then
			bound = b
		end
		if okL and tonumber(l) and tonumber(l) ~= 0 and tonumber(l) ~= 1 then
			lock = l
		end
	end
	item:setCustomAttribute(c.attr.storebound, bound)
	item:setCustomAttribute(c.attr.lock, lock) -- bound, but drawn in its colours (potions_config.lua bindLock)
	return item
end

-- every Everfull potion of the character with the old lock value gets cfg.bindLock (sent again to the client, which
-- stops drawing it grey). Returns how many changed.
function PT.rebind(player)
	local c = PT.cfg()
	local n = 0
	walk(roots(player), function(item)
		local id = itemId(item)
		if id and K.everfull(c, id) then
			local ok, v = pcall(function() return item:getCustomAttribute(c.attr.lock) end)
			if ok and K.needsRebind(c, v) then
				item:setCustomAttribute(c.attr.lock, K.bindLock(c))
				if item.sendUpdate then
					pcall(item.sendUpdate, item)
				end
				n = n + 1
			end
		end
		return false
	end)
	return n
end

-- an item into `container` (the kit backpack) or the inventory, else the inbox: "backpack" | "inbox" | nil
function PT.place(player, item, container)
	if container and container.addItemEx and container:addItemEx(item) == NOERR then
		return "backpack"
	end
	if player:addItemEx(item, false) == NOERR then
		return "backpack"
	end
	local inbox = player.getInbox and player:getInbox()
	if inbox and inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT or 1) == NOERR then
		return "inbox"
	end
	return nil
end

function PT.give(player, id, container)
	local item = PT.create(id)
	if not item then
		return nil
	end
	local where = PT.place(player, item, container)
	if not where then
		pcall(function() item:remove() end)
	end
	return where
end

-- every tier 1 Everfull potion the character does not have yet (the starter kit, the login grant); sets the grant flag.
-- Since O273 this and Veyra's {lost} are the only ways to a tier 1 potion: nobody sells it. A slot that holds any tier
-- counts as held (an upgraded character never gets a second flask). Returns the number given and where each went (O1314:
-- {health = "backpack" | "inbox", mana = ...}, only those given now; ChaosPotionsCore.inboxNote).
function PT.giveAll(player, container)
	local c = PT.cfg()
	local n, places = 0, {}
	for _, e in ipairs(c.everfull) do
		if (e.tier or 1) == 1 and not K.isUpgrade(e) and PT.installed(e.id) and not PT.ownedSlot(player, e.key) then
			places[e.key] = PT.give(player, e.id, container)
			n = n + (places[e.key] and 1 or 0)
		end
	end
	player:setStorageValue(c.storage.granted, 1)
	return n, places
end

-- one drink of a health or mana potion (the stock potion script, patched by install_potions.py, and potions.lua):
-- the fixed roll + a percent of the target's maximum (potions_config.lua amount). Health: the tree's Healing applies
-- through the heal event, as for every heal. Mana: the drinker's tree Healing here (a storage, any Lua state).
function PT.amount(player, target, kind, range, level, tier)
	local who = target
	if not (type(who) == "userdata" and who.isPlayer and who:isPlayer()) then
		who = player
	end
	local cfg = PT.cfg()
	if kind == "health" then
		return K.amount(cfg, range, level, who:getMaxHealth(), 0, nil, tier)
	end
	local pct = math.max(0, player:getStorageValue(cfg.storage.healingPct) or 0)
	return K.amount(cfg, range, level, who:getMaxMana(), pct, nil, tier)
end

-- ---------------------------------------------------------------- higher tiers (README "Potions", "Higher tiers", O245)
function PT.stockName(e)
	return (tostring(e.name):gsub("^everfull ", ""))
end

-- what the task takes (potions_core.lua materialOf): the stock potion id, how many, and their plural name
function PT.material(e)
	return K.materialOf(PT.cfg(), e)
end

local function flagOf(player, e)
	return player:getStorageValue(K.upgradeStorage(PT.cfg(), e.id)) == 1
end

-- the character got its tier 1 potions once (the starter kit or the login grant set the flag)
function PT.granted(player)
	return player:getStorageValue(PT.cfg().storage.granted) == 1
end

-- the tiers the character has earned (their storage flag is set): a list of entries
function PT.earned(player)
	local out = {}
	for _, e in ipairs(K.upgradeTargets(PT.cfg())) do
		if flagOf(player, e) then
			out[#out + 1] = e
		end
	end
	return out
end

local function heldIds(items)
	local ids = {}
	for _, x in ipairs(items) do
		ids[#ids + 1] = x.id
	end
	return ids
end

-- the swap check for one tier, nothing changes. mode "quest" counts the stock potions, "store" does not.
function PT.upgradeCheck(player, targetId, mode)
	local c = PT.cfg()
	local e = K.everfull(c, targetId)
	if not e then
		return K.upgradeCheck(c, {id = targetId})
	end
	local items = PT.everfullItems(player)
	return K.upgradeCheck(c, {id = targetId, mode = mode, installed = PT.installed(targetId),
		level = player:getLevel(), done = K.upgradeStorage(c, targetId) ~= nil and flagOf(player, e), held = heldIds(items),
		materials = mode == "quest" and player:getItemCount(K.materialOf(c, e).id) or nil, materialName = K.materialOf(c, e).name}), items
end

-- The swap, for Veyra's task (mode "quest": takes the stock potions of the tier) and for the store (mode "store": the
-- coins are taken by the store only after this returns true, and refunded by it on any other result). Returns true, or
-- false, text, args (English key and format arguments for Chaos.t / ChaosI18n.npcText).
-- Atomic: the new item is placed first (no room: nothing changed); then the materials, the done flag and the old item
-- go; on any failure or error what was done is undone, so a character never holds two tiers of a slot and never pays
-- without the swap.
function PT.upgrade(player, targetId, mode)
	local c = PT.cfg()
	local r, items = PT.upgradeCheck(player, targetId, mode)
	if not r.ok then
		return false, r.text, r.args
	end
	local e = K.everfull(c, targetId)
	local old
	for _, x in ipairs(items) do
		if x.id == r.from then
			old = x.item
		end
	end
	if not old then
		return false, "Carry your Everfull potion in your backpack, your inbox or a depot: the upgrade replaces it."
	end
	local flagKey = K.upgradeStorage(c, targetId)
	local st = {}
	local ok, err = pcall(function()
		local new = PT.create(targetId, old)
		if not new then
			st.fail = "This offer is not available."
			return
		end
		if not PT.place(player, new) then
			pcall(function() new:remove() end)
			st.fail = "You have no room for it."
			return
		end
		st.new = new
		if r.materials > 0 then
			if not player:removeItem(K.materialOf(c, e).id, r.materials) then
				st.fail = "Bring me %d %s and your flask."
				st.args = {r.materials, K.materialOf(c, e).name}
				return
			end
			st.materials = true
		end
		player:setStorageValue(flagKey, 1)
		st.flag = true
		if old:remove() == false then
			st.fail = "Something went wrong. Nothing was taken."
			return
		end
		st.oldGone = true
	end)
	if ok and not st.fail and st.oldGone then
		pcall(PT.sendHeld, player) -- the helper follows the swap at once (a NPC state has no Chaos: the 3 s think does it)
		return true
	end
	-- undo (the old item is still there: it is only gone when oldGone is set)
	if not st.oldGone then
		if st.flag then
			player:setStorageValue(flagKey, 0)
		end
		if st.materials then
			pcall(function() player:addItem(K.materialOf(c, e).id, r.materials) end)
		end
		if st.new then
			pcall(function() st.new:remove() end)
		end
	end
	if not ok then
		print("[potions] upgrade of " .. tostring(player:getName()) .. " to " .. tostring(targetId) .. " failed: " .. tostring(err))
	end
	return false, st.fail or "Something went wrong. Nothing was taken.", st.args
end

-- the tiers Veyra can offer now: the previous tier held, not done, whatever the level or the materials. Entries.
function PT.upgradeOffers(player)
	local out = {}
	for _, e in ipairs(K.upgradeTargets(PT.cfg())) do
		local r = PT.upgradeCheck(player, e.id, "quest")
		if r.ok or r.why == "level" or r.why == "materials" then
			out[#out + 1] = e
		end
	end
	return out
end

-- A lost flask (not carried anywhere, though a tier was earned or the tier 1 potion was given): Veyra gives the highest
-- tier earned for that slot back, else its tier 1 potion, for its price in gold. Returns true, entry, "backpack" | "inbox" or false, text, args.
function PT.restore(cid, slot)
	local player = Player(cid)
	if not player then
		return false, "This offer is not available."
	end
	local c = PT.cfg()
	local items = PT.everfullItems(player)
	local e = K.restoreFor(c, slot, heldIds(items), PT.earned(player), PT.granted(player))
	if not e or not PT.installed(e.id) then
		return false, "I have nothing to give back."
	end
	if (tonumber(player:getLevel()) or 0) < (e.level or 0) then
		return false, "This flask is for level %d and up, and you are not there yet.", {e.level}
	end
	if not ChaosPay then
		dofile("data/lib/chaos_pay.lua")
	end
	if ChaosPay.total(player) < e.price then
		return false, "You do not have enough money."
	end
	if not ChaosPay.pay(player, e.price) then
		return false, "You do not have enough gold (carried and in the bank)."
	end
	local where = PT.give(player, e.id)
	if not where then
		player:setBankBalance(player:getBankBalance() + e.price)
		return false, "You have no room for it."
	end
	return true, e, where
end

-- the slots a character lost a flask in: a list of {slot = , entry = }
function PT.restorable(player)
	local out = {}
	local held, earned = heldIds(PT.everfullItems(player)), PT.earned(player)
	for _, slot in ipairs(PT.cfg().pools) do
		local e = K.restoreFor(PT.cfg(), slot, held, earned, PT.granted(player))
		if e then
			out[#out + 1] = {slot = slot, entry = e}
		end
	end
	return out
end

-- ---------------------------------------------------------------- the helper is told what is carried (README "Potions", O246)
-- The Everfull potions show under the stock potions' looks, so the client's helper cannot tell a great Everfull from a stock
-- Great Health Potion. Per slot the server sends the carried Everfull's look, tier, level, line and `ready` (always true
-- since O273: the flasks never empty) on ChaosOpcodes.everfull; the helper uses it to follow an upgrade (its Health / Mana Potion rows
-- become the carried tier) and Auto setup to pick it. Carried = inventory and backpacks (Player:getItemCount), as the
-- engine's use by look finds it; the inbox, the purse and the depots do not count. Every Everfull flask is locked, and
-- engine patch 0009 leaves a locked item out of getItemCount unless its third argument asks for it: without `true` the
-- count was always 0 and no flask was ever told (seen in a client 2026-11-26, V27).
function PT.heldView(player)
	local c = PT.cfg()
	local counts = {}
	for _, e in ipairs(c.everfull) do
		if PT.installed(e.id) then
			counts[e.id] = player:getItemCount(e.id, -1, true)
		end
	end
	return K.heldView(c, {counts = counts, clientId = function(id)
		local ok, cid = pcall(function() return ItemType(id):getClientId() end)
		return ok and cid or nil
	end})
end

PT.heldSent = PT.heldSent or {} -- player id -> the key of the last message

-- sends the view when it changed (or always with force); true when a message went out
function PT.sendHeld(player, force)
	if not (Chaos and Chaos.send and ChaosOpcodes and ChaosOpcodes.everfull) then
		return false
	end
	local view = PT.heldView(player)
	local key = K.heldKey(view)
	local id = player:getId()
	if not force and PT.heldSent[id] == key then
		return false
	end
	PT.heldSent[id] = key
	return Chaos.send(player, ChaosOpcodes.everfull, "held", K.heldPayload(view)) ~= false
end

function PT.forgetHeld(player)
	PT.heldSent[player:getId()] = nil
end

-- ---------------------------------------------------------------- the upgrade hint (O465, README "Potions", "Upgrade hint")
-- Which tiers the character should hear about now, from its level and its storages: the earned flags of the upgrades
-- and the hint marks (potions_config.lua hint). No message, no change. A list of entries, in config order.
function PT.hintDue(player)
	local c = PT.cfg()
	if not (c.hint and c.hint.enabled) then
		return {}
	end
	local earned, hinted = {}, {}
	for _, e in ipairs(K.upgradeTargets(c)) do
		earned[e.id] = player:getStorageValue(K.upgradeStorage(c, e.id)) == 1
		hinted[e.id] = player:getStorageValue(K.hintStorage(c, e.id)) == 1
	end
	local out = {}
	for _, e in ipairs(K.hintDue(c, {level = player:getLevel(), earned = earned, hinted = hinted})) do
		if PT.installed(e.id) then -- a tier missing from items.otb is not for sale either
			out[#out + 1] = e
		end
	end
	return out
end

-- The hint: ONE toast and chat line for everything due (the mark of each named tier is written first, so a crash never
-- repeats it). The callers are the level-up event and the login event (potions.lua). Returns the entries named.
function PT.hint(player)
	local due = PT.hintDue(player)
	if #due == 0 then
		return due
	end
	local c = PT.cfg()
	for _, e in ipairs(due) do
		player:setStorageValue(K.hintStorage(c, e.id), 1)
	end
	local okA, A = pcall(dofile, "data/scripts/chaos/apothecary_config.lua")
	local npc = okA and type(A) == "table" and A.npc or "Veyra the Apothecary"
	local title, text = K.hintMessage(c, due, npc, function(key, ...)
		return Chaos.t(player, key, ...)
	end)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, title .. ": " .. text)
	if ChaosNotify and ChaosNotify.send then
		ChaosNotify.send(player, title, text, "milestone")
	end
	return due
end
