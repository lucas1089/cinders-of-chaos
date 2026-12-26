-- Recipe Cube (O870, deterministic crafting): the engine side of craftcube_core.lua; client game_craftcube, extended
-- opcode ChaosOpcodes.craftCube (183). Numbers: data/lib/chaos_craftlayer_config.lua; server/README.md "Deterministic
-- crafting (O870)". The essences drop through loot.lua step 3d (ChaosCraftCube.lootDrop), the socket runes are gems of
-- data/lib/chaos_gems.lua (gems.lua sockets them).
--
-- Protocol, JSON {action, data}:
--   client -> server  open {}                                   the window opened: info + state
--                     preview {slots = [{path, id}], recipe, element}   what the slots would make (no change)
--                     combine {slots = [{path, id}], recipe, element}   do it
--   server -> client  info {recipes, tiers, families, runes, runeCost, minLevel}   numbers and keys (craftcube_core.lua K.info)
--                     state {items = [{path, id, cid, name, count, rarity, kind, essence, pack, locked}], capped}
--                     preview {ok, recipe, gold, why, text}
--                     result {ok, text}
-- Server checks: the level gate, one craft per cooldownMs, every slot found by path + id in the player's own backpack tree
-- (never equipped, never the ground), no slot twice, the recipe's own rules (craftcube_core.lua), the gold (bank first)
-- checked before and paid after the change. Every craft is a row of chaos_crafting_log (orb = "Recipe Cube").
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
if not ChaosCraftCube or not ChaosCraftCube.match then
	dofile("data/scripts/chaos/craftcube_core.lua")
end

local K = ChaosCraftCube
local C = ChaosCrafting
local cfg = K.config
local OPCODE = ChaosOpcodes.craftCube or 183
local MAX_DEPTH = 4
local STATE_LIMIT = 7600
local lastCraft = {} -- player id -> ms of the last combine

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data)
end

local function tr(player, text, ...)
	return Chaos.t(player, text, ...)
end

local function reasonText(player, why)
	return tr(player, K.reasons[why] or tostring(why or ""))
end

-- ---------------------------------------------------------------- backpack paths (as crafting.lua)
local function backpackOf(player)
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		return bp
	end
	return nil
end

local function itemAt(player, path)
	if type(path) ~= "string" or #path == 0 or #path > 32 or (("." .. path):gsub("%.%d+", "")) ~= "" then -- a Lua pattern cannot repeat a group
		return nil
	end
	local c = backpackOf(player)
	local item, parts = nil, {}
	for index in path:gmatch("%d+") do
		if not c then
			return nil
		end
		local n = tonumber(index)
		item = c:getItem(n)
		if not item then
			return nil
		end
		parts[#parts + 1] = tostring(n)
		c = item:isContainer() and item or nil
	end
	return item, table.concat(parts, ".")
end

local function walk(player, fn)
	local count = 0
	local function visit(container, prefix, depth)
		for i = 0, container:getSize() - 1 do
			local item = container:getItem(i)
			if item then
				count = count + 1
				if count > 2000 then
					return true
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

local function clientIdOf(id)
	local ok, cid = pcall(function() return ItemType(id):getClientId() end)
	return ok and cid or id
end

local function isLocked(item)
	return ChaosSalvage and ChaosSalvage.isLocked and ChaosSalvage.isLocked(item) or false
end

-- an item the cube can take: gear, an essence or a pack item (pair 100)
local function listable(item)
	local id = item:getId()
	if K.isEssence(id) then
		return true
	end
	if item:isContainer() then
		return false
	end
	if C.isGear(item) then
		return true
	end
	local P = K.packs()
	return P and P.piece(id) ~= nil or false
end

-- ---------------------------------------------------------------- state
local function sendState(player)
	local items, capped = {}, false
	walk(player, function(item, path)
		if listable(item) then
			if #items >= cfg.maxListed then
				capped = true
				return true
			end
			local id = item:getId()
			local d = K.describe(item, {locked = isLocked})
			items[#items + 1] = {path = path, id = id, cid = clientIdOf(id), name = K.isEssence(id) and K.essenceName(id) or C.itemName(item),
				count = d.count, rarity = d.rarity, kind = d.kind, unique = d.unique or nil, essence = d.essence and 1 or nil,
				pack = d.pack and d.pack.tier or nil, set = d.set and d.set.key or nil, locked = d.locked or nil}
		end
	end)
	local data = {items = items, capped = capped}
	while #items > 0 and #json.encode(data) > STATE_LIMIT do
		items[#items] = nil
		data.capped = true
	end
	send(player, "state", data)
end

-- the slots of a request: {inputs, items} or nil, reason
local function slotsOf(player, data)
	local slots = type(data.slots) == "table" and data.slots or {}
	if #slots < 1 or #slots > 3 then
		return nil, "noRecipe"
	end
	local inputs, items, seen, seenItems = {}, {}, {}, {}
	for i = 1, #slots do
		local s = type(slots[i]) == "table" and slots[i] or {}
		local path = tostring(s.path or "")
		local item, canon = itemAt(player, path)
		if not item or not canon or seen[canon] or seenItems[item] or item:getId() ~= tonumber(s.id) then
			return nil, "noRecipe"
		end
		seen[canon] = true
		seenItems[item] = true
		items[i] = item
		inputs[i] = K.describe(item, {locked = isLocked})
	end
	return inputs, items
end

local function choiceOf(data)
	return {recipe = type(data.recipe) == "string" and data.recipe:sub(1, 16) or nil,
		element = type(data.element) == "string" and data.element:sub(1, 16) or nil}
end

local function preview(player, data)
	local inputs, items = slotsOf(player, data)
	if not inputs then
		send(player, "preview", {ok = false, why = items, text = reasonText(player, items)})
		return
	end
	local ok, plan = K.match(inputs, items, choiceOf(data))
	if not ok then
		send(player, "preview", {ok = false, why = plan, text = reasonText(player, plan)})
		return
	end
	send(player, "preview", {ok = true, recipe = plan.recipe, gold = plan.gold or 0})
end

-- a made item into the backpack (the inbox when it is full), with its item level
local function give(player, g)
	for _ = 1, g.count or 1 do
		local item = Game.createItem(g.id, 1)
		if item then
			if g.level then
				item:setCustomAttribute(ChaosItemMods.ILVL, math.floor(g.level))
			end
			local ret = player:addItemEx(item, false)
			if ret ~= (RETURNVALUE_NOERROR or 0) then
				local okI, inbox = pcall(function() return player:getInbox() end)
				if not (okI and inbox and inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT or 1) == (RETURNVALUE_NOERROR or 0)) then
					item:remove()
				end
			end
		end
	end
end

local function combine(player, data)
	local pid = player:getId()
	local now = nowMs()
	if lastCraft[pid] and now - lastCraft[pid] < cfg.cooldownMs then
		return
	end
	lastCraft[pid] = now
	local inputs, items = slotsOf(player, data)
	if not inputs then
		send(player, "result", {ok = false, text = reasonText(player, items)})
		return
	end
	local ok, plan = K.match(inputs, items, choiceOf(data))
	if not ok then
		send(player, "result", {ok = false, text = reasonText(player, plan)})
		return
	end
	local gold = plan.gold or 0
	if gold > 0 and not Chaos.canPay(player, gold) then
		send(player, "result", {ok = false, text = tr(player, "The cube asks %d gold for this recipe.", gold)})
		return
	end
	local name = C.itemName(items[plan.target or 1])
	local okA, res = K.apply(plan, items)
	if not okA then
		send(player, "result", {ok = false, text = reasonText(player, res)})
		return
	end
	for _, c in ipairs(plan.consume or {}) do
		local item = items[c.i]
		if item and item ~= res.item then
			item:remove(c.n)
		end
	end
	for _, g in ipairs(res.give or {}) do
		give(player, g)
	end
	if gold > 0 then
		Chaos.pay(player, gold, true, "craftcube")
	end
	if ChaosCraftingLog then
		pcall(ChaosCraftingLog, player, "Recipe Cube", name, res.text)
	end
	-- an imbue or element result: each modifier line by its own key (K.modLine), so the lines are pt-BR too
	local text
	if res.parts then
		text = K.resultText(res.parts, function(key, ...) return tr(player, key, ...) end)
	else
		text = Chaos.tx and Chaos.tx(player, res.text) or res.text
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, text)
	send(player, "result", {ok = true, recipe = plan.recipe, text = text})
	sendState(player)
end

-- ---------------------------------------------------------------- events
local ext = CreatureEvent("ChaosCraftCubeExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or type(msg.action) ~= "string" then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if player:getLevel() < cfg.minLevel then
		if msg.action == "open" then
			player:sendTextMessage(MESSAGE_INFO_DESCR, tr(player, "The Recipe Cube opens at level %d.", cfg.minLevel))
		end
		return
	end
	if msg.action ~= "combine" and ChaosRateLimit and ChaosRateLimit.allow and not ChaosRateLimit.allow(player, "craftcube", 150) then
		return
	end
	if msg.action == "open" then
		send(player, "info", K.info())
		sendState(player)
	elseif msg.action == "preview" then
		preview(player, data)
	elseif msg.action == "combine" then
		combine(player, data)
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosCraftCubeLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCraftCubeExtended")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosCraftCubeLogout")
function logout.onLogout(player)
	lastCraft[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()
