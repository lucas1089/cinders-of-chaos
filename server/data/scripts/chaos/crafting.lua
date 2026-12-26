-- The use-with action of the crafting orbs and the crafting bench (client game_crafting, extended opcode
-- ChaosOpcodes.crafting). The orb rules live in data/lib/chaos_crafting.lua (ChaosCrafting); see server/README.md
-- "Crafting". Every orb is used directly on an item ("Use with", then click the item); the bench is optional (it shows
-- an item's modifiers and what each orb would do). Both paths run the same craft() below. Rift Keys are craftable too.
--
-- Orbs and the bench work on items inside the backpack only (never equipped ones, never the ground). An item is addressed by
-- its path from the backpack ("3" = slot 3 of the backpack, "3.0" = slot 0 of the bag in slot 3) plus its id and the
-- signature of its modifiers, so an orb is never applied to an item that moved or changed after the player picked it.
-- Every check is done here: the player owns the orb, the item is in the backpack, the orb fits the item, no uniques.
--
-- Protocol (JSON {action, data}):
--   client -> server  open | select {path, id} | select {pos = {x, y, z}, clientId} (dragged from a container) |
--                     apply {orb, path, id, sig, mod} (mod = the attribute key of the modifier the orb is aimed at: Binding,
--                     Excision, Reforging; none = a random one) | gem {op = "remove"|"shatter", socket, path, id, sig} | clear
--   server -> client  info {orbs = [{key, id, clientId, name, text, keyText}], reasons = {code -> text}}   sent when the bench
--                            opens (an extended opcode message above 8192 bytes is dropped by the engine, so what never
--                            changes is sent once), followed by gemguide (ChaosGems.guide(): the gem table of the Guide
--                            window)
--                     state {open, counts = {orb key -> how many the player has}, item = {path, clientId,
--                            name, kind ("riftkey" for a key), rarity, rarityName, level, mods = [{group, key, text, tier, side,
--                            lo, hi, bound, power, implicit}], maxMods, quality, qualityCap, ruined, corrupted, binds = {n, max}, pick = {orb key
--                            -> [modifier keys it may be aimed at]}, rewards (keys), unique, orbs = {key -> ""|reason code},
--                            preview = {key -> text},
--                            sockets = {count, max, list = [{index, id, clientId, name, text, color, cost}]}, sig} | nil,
--                            items = [{path, id, clientId, name, rarity, rarityName, unique, key}],
--                            history = [{time, orb, item, text}]}
--                     result {ok, orb, text}
--   salvage | lock | salvageScope | salvageBatch | combine are handed to salvage.lua (the bench's Salvage mode)
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosCrafting then
	dofile("data/lib/chaos_crafting.lua")
end

local C = ChaosCrafting
local cfg = C.config
local OPCODE = ChaosOpcodes.crafting or 232
local MAX_LIST = 64 -- items listed from the backpack
local MAX_DEPTH = 4 -- bags inside bags
local lastAction = {} -- player id -> time in ms of the last apply (anti spam)
local MIN_INTERVAL = 250 -- ms between two orbs

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end
local selected = {} -- player id -> {path, id}
local forgeClients = {} -- player id -> true: the client of the forge window (open {forge = 1}) wants the additive fields

-- ---------------------------------------------------------------- backpack paths
local function backpackOf(player)
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		return bp
	end
	return nil
end

local function itemAt(player, path)
	if type(path) ~= "string" or #path > 32 or not path:match("^%d+[%.%d]*$") then
		return nil
	end
	local c = backpackOf(player)
	local item
	for index in path:gmatch("%d+") do
		if not c then
			return nil
		end
		item = c:getItem(tonumber(index))
		if not item then
			return nil
		end
		c = item:isContainer() and item or nil
	end
	return item
end

-- walk the backpack: fn(item, path) for every item, depth first
local function walk(player, fn)
	local count = 0
	local function visit(container, prefix, depth)
		for i = 0, container:getSize() - 1 do
			local item = container:getItem(i)
			if item then
				count = count + 1
				if count > 2000 then
					return
				end
				local path = prefix == "" and tostring(i) or (prefix .. "." .. i)
				if fn(item, path) then
					return true
				end
				if item:isContainer() and depth < MAX_DEPTH and visit(item, path, depth + 1) then
					return true
				end
			end
		end
	end
	local bp = backpackOf(player)
	if bp then
		visit(bp, "", 1)
	end
end

local function pathOf(player, target)
	local found
	walk(player, function(item, path)
		if item == target then
			found = path
			return true
		end
	end)
	return found
end

local function clientIdOf(id)
	local ok, cid = pcall(function() return ItemType(id):getClientId() end)
	return ok and cid or id
end

-- ---------------------------------------------------------------- history (table chaos_crafting_log)
-- at most `max` characters (the state message must stay small): a longer text is cut at a word and ends with "..."
local function shortText(text, max)
	text = tostring(text or "")
	if #text <= max then
		return text
	end
	local cut = text:sub(1, max - 3)
	local word = cut:match("^(.*%S)%s") -- up to the last whole word
	return ((word or cut):gsub("[%s,;:%.%(]+$", "")) .. "..."
end

local function history(player)
	local rows = Chaos.select(string.format(
		"SELECT `created_at`, `orb`, `item`, `result` FROM `%s` WHERE `player_id` = %d ORDER BY `id` DESC LIMIT %d",
		cfg.historyTable, player:getGuid(), cfg.historySize),
		{{"created_at", "n"}, {"orb", "s"}, {"item", "s"}, {"result", "s"}})
	-- the rows are stored in English; they are told in the player's language here, so old rows read the same way
	local t
	if Chaos.t and Chaos.lang and Chaos.lang(player) ~= "en" then
		t = function(key, ...) return Chaos.t(player, key, ...) end
	end
	local out = {}
	for _, r in ipairs(rows) do
		local orb, text = r.orb, r.result
		if t then
			if ChaosSalvageCore and ChaosSalvageCore.historyRow then
				orb, text = ChaosSalvageCore.historyRow(orb, text, t, function(kind)
					if ChaosRarity and ChaosRarity.name then
						for id = 1, 15 do
							if ChaosRarity.name(id) == kind then
								return ChaosRarity.namePt(id) or kind
							end
						end
					end
					return kind
				end)
			end
			if text == r.result and orb ~= "Lock" then
				text = Chaos.tx(player, text)
			end
		end
		out[#out + 1] = {time = r.created_at, orb = orb, item = r.item, text = shortText(text, 110)}
	end
	return out
end

local function logCraft(player, orb, itemName, text)
	db.query(string.format("INSERT INTO `%s` (`player_id`, `created_at`, `orb`, `item`, `result`) VALUES (%d, %d, %s, %s, %s)",
		cfg.historyTable, player:getGuid(), os.time(), db.escapeString(orb.name), db.escapeString(itemName:sub(1, 80)),
		db.escapeString(text:sub(1, 255))))
end

-- other crafting actions (gems.lua: socketing, combining, taking gems out) write the same log
function ChaosCraftingLog(player, what, itemName, text)
	logCraft(player, {name = what}, itemName or "", text or "")
end

-- ---------------------------------------------------------------- state
-- An extended opcode message above 8192 bytes is dropped by the engine (NetworkMessage::addString), so the bench sends what
-- never changes once ("info": the orbs with their texts, the reason texts) when it opens, and every state carries only
-- counts, reason codes and the item. sendState also trims the lists until the JSON fits (STATE_LIMIT).
local STATE_LIMIT = 7600
-- what the player carries of an orb: the engine count plus the Orbs Pouch that lies in the purse (pouches.lua, O719)
local function carried(player, id)
	local PO = ChaosPouches
	if PO and PO.countOrbs then
		local ok, n = pcall(PO.countOrbs, player, id)
		if ok and tonumber(n) then
			return n
		end
	end
	return player:getItemCount(id)
end
local function spendCarried(player, id, n)
	local PO = ChaosPouches
	if PO and PO.removeOrbs then
		return PO.removeOrbs(player, id, n)
	end
	return player:removeItem(id, n)
end

-- how many of an orb the stash holds for the bench (0 when the stash cannot be used here: stash.lua S.plainCount)
local function stashCount(player, orb)
	local S = ChaosStash
	if not (S and S.plainCount and S.spend) then
		return 0
	end
	local ok, n = pcall(S.plainCount, player, orb.id)
	return ok and tonumber(n) or 0
end

-- orb key -> what the player can spend (backpack plus stash: the counts an old client reads), and the two parts. One
-- stash query for all the orbs (stash.lua S.plainCounts), none when the stash cannot be used.
local function orbCounts(player)
	local out, bag, stash = {}, {}, {}
	local S = ChaosStash
	local ids = {}
	for _, orb in ipairs(cfg.orbs) do
		ids[#ids + 1] = orb.id
	end
	local held = {}
	if S and S.plainCounts and S.spend then
		local ok, res = pcall(S.plainCounts, player, ids)
		held = ok and type(res) == "table" and res or {}
	end
	for _, orb in ipairs(cfg.orbs) do
		bag[orb.key] = carried(player, orb.id)
		stash[orb.key] = tonumber(held[orb.id]) or 0
		out[orb.key] = bag[orb.key] + stash[orb.key]
	end
	return out, bag, stash
end

local function sendInfo(player)
	local orbs = {}
	for _, orb in ipairs(cfg.orbs) do
		orbs[#orbs + 1] = {key = orb.key, id = orb.id, clientId = clientIdOf(orb.id), name = orb.name, text = orb.text,
			keyText = orb.keyText, wsText = orb.wsText}
	end
	-- the reason texts in the player's language: the windows show them as they come, never a code
	local reasons = {}
	for code, text in pairs(C.reasons) do
		reasons[code] = Chaos.tx(player, text)
	end
	Chaos.send(player, OPCODE, "info", {orbs = orbs, reasons = reasons})
	if forgeClients[player:getId()] then
		-- the forge window (O481): what each orb is aimed at and how safe it is, in a message of its own (an old client
		-- never gets it; the info above is near the message limit)
		local forge = {}
		for _, orb in ipairs(cfg.orbs) do
			forge[orb.key] = {kind = orb.kind or "whole", safety = orb.safety or "random"}
		end
		Chaos.send(player, OPCODE, "forgeinfo", {orbs = forge})
	end
	if ChaosGems and ChaosGems.guide then
		Chaos.send(player, OPCODE, "gemguide", ChaosGems.guide()) -- the gem table of the bench's Guide window
	end
end

-- gear, Rift Keys and waystones
local function craftable(item)
	return C.isGear(item) or C.isRiftKey(item) or C.isWaystone(item)
end

local function itemList(player)
	local out = {}
	walk(player, function(item, path)
		if #out < MAX_LIST and not item:isContainer() and C.isWaystone(item) then
			local view = C.describeWaystone(item)
			out[#out + 1] = {path = path, id = item:getId(), clientId = clientIdOf(item:getId()), name = view.name,
				rarity = 0, rarityName = view.rarityName, key = true}
		elseif #out < MAX_LIST and not item:isContainer() and C.isRiftKey(item) then
			local view = C.describeKey(item)
			out[#out + 1] = {path = path, id = item:getId(), clientId = clientIdOf(item:getId()), name = view.name,
				rarity = 0, rarityName = "Rift Key", key = true}
		elseif #out < MAX_LIST and not item:isContainer() and C.isGear(item) then
			out[#out + 1] = {path = path, id = item:getId(), clientId = clientIdOf(item:getId()), name = C.itemName(item),
				rarity = C.rarityOf(item), rarityName = C.rarityOf(item) > 0 and C.rarityName(C.rarityOf(item)) or nil,
				unique = C.isUnique(item) or nil}
		end
	end)
	return out
end

local function sendState(player, open)
	local pid = player:getId()
	if open then
		sendInfo(player)
	end
	local counts, bag, stash = orbCounts(player)
	local data = {open = open and true or false, counts = counts, items = itemList(player),
		history = history(player)}
	local forge = forgeClients[pid]
	if forge then
		data.bag, data.stash = bag, stash -- counts = bag + stash; the forge window shows the two parts
	end
	local sel = selected[pid]
	if sel then
		local item = itemAt(player, sel.path)
		if item and item:getId() == sel.id and craftable(item) then
			local view = C.describe(item, {codes = true})
			view.path = sel.path
			view.clientId = clientIdOf(item:getId())
			if forge and view.kind ~= "riftkey" then
				view.free = C.freeSlots(item) -- from the item mods rules
				-- the value of each modifier (the window's roll bar: where it sits between lo and hi); the bench state
				-- carried lo and hi only
				local values = {}
				for _, m in ipairs(C.readMods(item)) do
					values[m.key] = m.value
				end
				for _, m in ipairs(view.mods or {}) do
					m.v = values[m.key]
				end
				if ChaosVeiled and ChaosVeiled.stateOf then
					local okV, st = pcall(ChaosVeiled.stateOf, item)
					view.veil = okV and (st == 1 or st == 2) and st or nil -- 1 veiled, 2 revealed
				end
			end
			data.item = view
		else
			selected[pid] = nil
		end
	end
	if ChaosSalvage and ChaosSalvage.benchState then
		ChaosSalvage.benchState(player, data) -- salvage.lua: shards, recipes, lock marks, the "salvage all" preview
	end
	-- keep the message under the engine's string limit: history first, then the end of the item list
	while #json.encode({action = "state", data = data}) > STATE_LIMIT do
		if #data.history > 0 then
			data.history = {}
		elseif #data.items > 8 then
			table.remove(data.items)
		elseif data.bag then
			data.bag, data.stash = nil, nil -- the forge window falls back to counts
		else
			break
		end
	end
	Chaos.send(player, OPCODE, "state", data)
end

local function sendResult(player, ok, orbKey, text, from)
	-- the refusals and results of the bench, the gems and salvage are English texts of cores: translated here
	-- from (additive): "bag" or "stash", where the orb of this craft came from
	Chaos.send(player, OPCODE, "result", {ok = ok, orb = orbKey, text = Chaos.tx(player, text), from = from})
end

-- ---------------------------------------------------------------- shared apply (bench and use-with)
-- true when the item sits in the player's backpack (or a bag inside it), not equipped and not on the ground
local function inBackpack(player, item)
	local bp = backpackOf(player)
	if not bp or item == bp then
		return false
	end
	local p, depth = item:getParent(), 0
	while p and depth <= MAX_DEPTH + 1 do
		if not (p.isItem and p:isItem()) then
			return false
		end
		if p == bp then
			return true
		end
		p, depth = p:getParent(), depth + 1
	end
	return false
end

-- apply orbKey to item for player; orbItem = the used orb (use-with) or nil (bench: take one from the player).
-- returns ok, text, newItem
local function craft(player, orbKey, item, orbItem, opts)
	local orb = C.orbByKey[orbKey]
	if not orb then
		return false, C.reasons.unknownOrb
	end
	if not inBackpack(player, item) then
		return false, "Put the item in your backpack first (equipped items cannot be crafted)."
	end
	-- the orb: the one used (use-with), else one of the backpack, else one of the stash (O481; the backpack first)
	local fromStash = false
	if not orbItem and carried(player, orb.id) < 1 then
		if stashCount(player, orb) < 1 then
			return false, string.format("You have no %s.", orb.name)
		end
		fromStash = true
	end
	-- an orb with a choice window (the Orb of Unveiling, veiled.lua): the window opens, the choice comes back as opts.choice
	if orb.dialog and not (opts and opts.choice) then
		local okD, why = C.check(orbKey, item, opts)
		if not okD then
			return false, C.reasons[why] or why
		end
		return orb.dialog(player, item)
	end
	local name = C.itemName(item)
	local res
	if fromStash then
		-- one atomic step with the item change (stash_core.lua K.spend): the orb leaves the stash only when the change
		-- worked, and the saved serial says after a crash which side is true
		local okS, why, detail = ChaosStash.spend(player, orb.id, 1, function()
			local okA, r = C.apply(orbKey, item, opts)
			if not okA then
				return false, r
			end
			res = r
			-- community goal (community.lua): an orb used feeds the goal, and the week's Forgefire may keep it
			local kept = ChaosCommunity and ChaosCommunity.onOrbUsed and ChaosCommunity.onOrbUsed(player, orbKey) or false
			return true, nil, kept
		end)
		if not okS then
			if why == "change" then
				return false, detail
			elseif why == "gone" then
				return false, string.format("You have no %s.", orb.name)
			end
			return false, "The stash is busy. Try again in a moment."
		end
	else
		local ok, r = C.apply(orbKey, item, opts)
		if not ok then
			return false, r
		end
		res = r
		-- community goal (community.lua): an orb used feeds the goal, and the week's Forgefire may keep it
		local kept = ChaosCommunity and ChaosCommunity.onOrbUsed and ChaosCommunity.onOrbUsed(player, orbKey) or false
		if not kept then
			if orbItem then
				orbItem:remove(1)
			else
				spendCarried(player, orb.id, 1)
			end
		end
	end
	logCraft(player, orb, name, res.text)
	local pos = player:getPosition()
	local red = orbKey == "annulment" or orbKey == "scouring" or orbKey == "excision" or res.outcome == "ruin"
		or res.outcome == "decay"
	if res.corrupted and not red then
		-- a Void Orb: the dark corruption cloud (the downside stays red)
		pos:sendMagicEffect(CONST_ME_MORTAREA or CONST_ME_MAGIC_RED)
	else
		-- O606: the craft's own effect in place of the stock puff; an orb that only removes keeps its red puff
		local key = (res.outcome == "ruin" or res.outcome == "decay") and "craft_fail"
			or (not red and (res.outcome == "improve" and "masterwork" or "craft_success")) or nil
		if not (key and ChaosGapFx and ChaosGapFx.at(pos, key)) then
			pos:sendMagicEffect(red and CONST_ME_MAGIC_RED or CONST_ME_MAGIC_GREEN)
		end
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "%s: %s", orb.name, res.text))
	return true, res.text, res.item, fromStash and "stash" or "bag"
end

-- ---------------------------------------------------------------- bench actions
local function selectItem(player, data)
	local pid = player:getId()
	local id = Chaos.toInt(data.id, 1, 65535)
	local item, path
	if type(data.path) == "string" then
		path = data.path
		item = itemAt(player, path)
	elseif type(data.pos) == "table" then
		-- dragged from an open container: x = 0xFFFF, y = 0x40 | container id, z = slot
		local x, y, z = Chaos.toInt(data.pos.x), Chaos.toInt(data.pos.y), Chaos.toInt(data.pos.z)
		if x == 65535 and y and z and y >= 64 then
			local container = player:getContainerById(y - 64)
			item = container and container:getItem(z)
			path = item and pathOf(player, item)
			-- the client knows client ids only
			local cid = Chaos.toInt(data.clientId, 1, 65535)
			if item and cid and clientIdOf(item:getId()) ~= cid then
				item = nil
			end
			id = nil
		elseif x == 65535 and y and y < 64 then
			sendResult(player, false, nil, "Take the item off first: the bench works on items in your backpack.")
			return
		end
	end
	if not item or not path or (id and item:getId() ~= id) then
		sendResult(player, false, nil, "Put an item from your backpack on the bench.")
		return
	end
	if not craftable(item) then
		sendResult(player, false, nil, C.reasons.notGear)
		return
	end
	selected[pid] = {path = path, id = item:getId()}
	sendState(player, false)
end

-- take a gem out of the item on the bench ("remove": it comes back for gold, "shatter": it is destroyed)
local function gemAction(player, data)
	local pid = player:getId()
	local now = nowMs()
	if lastAction[pid] and now - lastAction[pid] < MIN_INTERVAL then
		-- too soon: the client disabled the button, give it back; a flood of these must not read the history from
		-- the database every time (ratelimit.lua)
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "crafting.state", 150) then
			sendState(player, false)
		end
		return
	end
	lastAction[pid] = now
	local item = itemAt(player, data.path)
	local id = Chaos.toInt(data.id, 1, 65535)
	if not item or item:getId() ~= id or (data.sig and C.signature(item) ~= data.sig) then
		selected[pid] = nil
		sendResult(player, false, "gem", "The item moved or changed. Put it on the bench again.")
		sendState(player, false)
		return
	end
	if not ChaosGems or not ChaosGems.unsocket then
		return
	end
	local ok, text = ChaosGems.unsocket(player, item, Chaos.toInt(data.socket, 1, 3), data.op == "remove")
	sendResult(player, ok, "gem", text)
	sendState(player, false)
end

local function apply(player, data)
	local pid = player:getId()
	local now = nowMs()
	if lastAction[pid] and now - lastAction[pid] < MIN_INTERVAL then
		-- the client disabled the button; give it back (at most every 150 ms: the answer reads the database)
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "crafting.state", 150) then
			sendState(player, false)
		end
		return
	end
	lastAction[pid] = now
	local orbKey = type(data.orb) == "string" and data.orb:sub(1, 64) or "" -- echoed in the answer
	local item = itemAt(player, data.path)
	local id = Chaos.toInt(data.id, 1, 65535)
	if not item or item:getId() ~= id or (data.sig and C.signature(item) ~= data.sig) then
		selected[pid] = nil
		sendResult(player, false, orbKey, "The item moved or changed. Put it on the bench again.")
		sendState(player, false)
		return
	end
	local opts
	if type(data.mod) == "string" and #data.mod <= 64 and data.mod:match("^[%w_%.]+$") then
		opts = {mod = data.mod}
	end
	local ok, text, newItem, from = craft(player, orbKey, item, nil, opts)
	if ok and newItem then
		local path = pathOf(player, newItem)
		selected[pid] = path and {path = path, id = newItem:getId()} or nil
	end
	sendResult(player, ok, orbKey, text, from)
	sendState(player, false)
end

-- the forge window asks what one action would do (explain {orb, path, id, sig, mod}); the answer carries the item's
-- signature, and the window sends "apply" only for an action this answered (the server checks the signature again)
local function explain(player, data)
	local orbKey = type(data.orb) == "string" and data.orb:sub(1, 64) or ""
	local modKey = type(data.mod) == "string" and #data.mod <= 64 and data.mod:match("^[%w_%.]+$") and data.mod or nil
	local item = itemAt(player, data.path)
	local id = Chaos.toInt(data.id, 1, 65535)
	if not item or item:getId() ~= id or (data.sig and C.signature(item) ~= data.sig) then
		selected[player:getId()] = nil
		sendResult(player, false, orbKey, "The item moved or changed. Put it on the bench again.")
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "crafting.state", 150) then
			sendState(player, false) -- the state reads the history from the database
		end
		return
	end
	local e = C.explain(orbKey, item, modKey)
	local reason = e.reason
	local orb = C.orbByKey[orbKey]
	local bag = orb and carried(player, orb.id) or 0
	local stash = orb and stashCount(player, orb) or 0
	Chaos.send(player, OPCODE, "explain", {orb = orbKey, mod = modKey, sig = C.signature(item), ok = e.ok, kind = e.kind,
		tag = e.tag, reason = reason, reasonText = reason and Chaos.tx(player, C.reasons[reason] or reason) or nil,
		text = e.text and Chaos.tx(player, e.text) or nil, lead = e.lead, warn = e.warn, change = e.change,
		cost = orb and {orb = orbKey, n = 1, bag = bag, stash = stash, from = bag > 0 and "bag" or (stash > 0 and "stash" or nil)} or nil})
end

-- the bench's Salvage mode (salvage.lua) works on the same backpack paths, selection and answers
ChaosCraftingBench = {itemAt = itemAt, walk = walk, pathOf = pathOf, inBackpack = inBackpack, backpackOf = backpackOf,
	sendState = sendState, sendResult = sendResult, craft = craft,
	-- what the bench can spend of an orb: the bags, the pouch in the purse and the stash
	spendable = function(player, orb) return carried(player, orb.id) + stashCount(player, orb) end,
	select = function(player, sel) selected[player:getId()] = sel end}

-- the level gate (C.config.minLevel); the tutorial's orb station (newplayer_tutorial.lua, a level 1 character) is let through
local function gateOpen(player)
	local ok, need = C.levelGate(player:getLevel())
	if not ok and ChaosNewPlayer and ChaosNewPlayer.onTutorial and ChaosNewPlayer.onTutorial(player) then
		ok = true
	end
	return ok, need
end

-- ---------------------------------------------------------------- events
local ext = CreatureEvent("ChaosCraftingExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	-- below the gate nothing of the bench or Salvage answers (a window the player opens says why; the rest is silent)
	local levelOk, need = gateOpen(player)
	if not levelOk then
		if msg.action == "open" and (not ChaosRateLimit or ChaosRateLimit.allow(player, "crafting.gate", 1000)) then
			player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Crafting opens at level %d.", need))
		end
		return
	end
	-- every answer walks the backpack and reads the history from the database; "apply" has its own MIN_INTERVAL
	if ChaosSalvage and ChaosSalvage.actions and ChaosSalvage.actions[msg.action] then
		ChaosSalvage.onAction(player, msg.action, data) -- salvage.lua, with its own rate limits
		return
	end
	if msg.action ~= "apply" and msg.action ~= "gem" and msg.action ~= "explain" and ChaosRateLimit and not ChaosRateLimit.allow(player, "crafting.state", 150) then
		return
	end
	if msg.action == "open" then
		forgeClients[player:getId()] = data.forge and true or nil
		sendState(player, true)
	elseif msg.action == "explain" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "crafting.explain", 100) then
			explain(player, data)
		end
	elseif msg.action == "select" then
		selectItem(player, data)
	elseif msg.action == "apply" then
		apply(player, data)
	elseif msg.action == "gem" then
		gemAction(player, data)
	elseif msg.action == "clear" then
		selected[player:getId()] = nil
		sendState(player, false)
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosCraftingLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCraftingExtended")
	player:registerEvent("ChaosCraftingLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosCraftingLogout")
function logout.onLogout(player)
	selected[player:getId()] = nil
	lastAction[player:getId()] = nil
	forgeClients[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()


-- ---------------------------------------------------------------- use-with on every orb
-- Every orb (the seven crafting orbs, the Orb of Sockets and the orbs v2 of data/lib/chaos_orbs.lua) is a "use with"
-- item: "Use with" on the orb, then click the item (or the Rift Key) in the backpack. An orb that is aimed at one
-- modifier (Binding, Excision, Reforging) takes a random one that way; the bench lets you choose.
-- The Orb of Awakening and the Orb of Grafting are made use-with by server/tools/install_crafting.py (items.otb flag
-- "useable") and client/tools/sprites/set_multiuse.py (the client dat's multi-use flag). The Orbs of Upheaval and Fate are
-- registered here too, so they follow the same rules and logging (crafting.lua loads before the base server's
-- customs/rarity/reroll_rarity_stats.lua; install_crafting.py makes that script skip its own registration).
-- Using an orb without a target (a plain "use", e.g. from a hotkey) only explains how to use it.
local function useHint(player, orb, prefix)
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player,
		"%sUse the %s on an item: choose \"Use with\" on the orb, then click an item or a Rift Key in your backpack. The crafting bench (Trade > Crafting Bench) shows a preview first.", prefix and Chaos.t(player, prefix) or "", orb.name))
end

function ChaosCraftingUseOrb(player, orbItem, target, orbKey)
	local orb = C.orbByKey[orbKey]
	if not orb then
		return false
	end
	-- no target, a creature, the floor, or anything else that can never carry modifiers: explain the orb
	if not target or type(target) ~= "userdata" or not target.isItem or not target:isItem() or target == orbItem then
		useHint(player, orb)
		return true
	end
	local levelOk, need = gateOpen(player)
	if not levelOk then
		player:sendCancelMessage(Chaos.t(player, "Crafting opens at level %d.", need))
		return true
	end
	if not craftable(target) then
		useHint(player, orb, "That cannot carry modifiers. ")
		return true
	end
	local ok, text = craft(player, orbKey, target, orbItem)
	if not ok then
		player:sendCancelMessage(Chaos.tx(player, text))
	else
		sendState(player, false) -- an open bench shows the new counts (a closed one stays closed)
	end
	return true
end

for _, orb in ipairs(cfg.orbs) do
	local action = Action()
	local key = orb.key
	function action.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		return ChaosCraftingUseOrb(player, item, target, key)
	end
	action:id(orb.id)
	action:allowFarUse(false)
	action:register()
end
C.ownsStockOrbs = true -- read by the patched reroll_rarity_stats.lua (install_crafting.py)

-- old rows go at startup
local startup = GlobalEvent("ChaosCraftingStartup")
function startup.onStartup()
	db.asyncQuery(string.format("DELETE FROM `%s` WHERE `created_at` < %d", cfg.historyTable,
		os.time() - cfg.historyKeepDays * 86400))
	return true
end
startup:register()
