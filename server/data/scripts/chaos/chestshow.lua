-- The chest presence (O1032; server/README.md "Chest presence (O1032)"; client game_chestshow): tells each player which quest,
-- event and Cursed chests are in view and whether this character opened them, so the client draws a light over the chests
-- still to open and a burst with a reveal when one opens. Rules: chestshow_core.lua (tests/chestshow_test.lua); numbers:
-- chestshow_config.lua. Messages on the chest aura opcode 118 (ChaosOpcodes.templarAura, game_chestaura hands them on):
-- actions "chests" and "chestopen" (chestshow_core.lua head).
--   static chests  the quest chests of the map, read once per 8 x 8 block of a floor when a player first comes near (the map's
--                  chests never move); a /reload reads them again
--   runtime chests the rift chest and the Sealed Coffer (ChaosRewardSparkle's entries) and the Cursed Chests (ChaosCursedChest.chests)
--   ChaosChestShow.opened(player, pos, kind, items, gold)   a system's chest opened for player: the burst and the reveal, and the
--                  chest counts as opened for that character while it stands (cursedchest.lua and rift.lua call it)
-- Assumed engine API (TFS 1.4): GlobalEvent think, Game.getPlayers, Tile(pos):getItems, Item:getActionId / getUniqueId /
-- getId / getCount, Container:getItems, ItemType(id):getName / getClientId, player:getStorageValue, sendExtendedOpcode.
dofile("data/scripts/chaos/chestshow_core.lua")
ChaosChestShowConfig = dofile("data/scripts/chaos/chestshow_config.lua")

ChaosChestShow = ChaosChestShow or {}
local S = ChaosChestShow
local K = ChaosChestShowCore
S.state = K.newState()
S.chunks = {} -- chunk key -> {{pos, kind, ref, items}}: the static chests (a /reload starts again)

local function cfg()
	return ChaosChestShowConfig
end

local function opcode()
	return (ChaosOpcodes and ChaosOpcodes.templarAura) or 118
end

local function send(player, action, data)
	if Chaos and Chaos.send then
		return Chaos.send(player, opcode(), action, data)
	end
	return player:sendExtendedOpcode(opcode(), json.encode({action = action, data = data}))
end

local function itemRow(item, id, count)
	local it = ItemType(id)
	local value = 0
	if item and ChaosItemPrices and ChaosItemPrices.sellPrice then
		local ok, v = pcall(ChaosItemPrices.sellPrice, item, count)
		value = ok and tonumber(v) or 0
	end
	local rarityId
	if item and ChaosCrafting and ChaosCrafting.rarityOf then
		local ok, r = pcall(ChaosCrafting.rarityOf, item)
		rarityId = ok and r or nil
	end
	local name = it:getName()
	if item and ChaosCrafting and ChaosCrafting.itemName then
		local ok, n = pcall(ChaosCrafting.itemName, item)
		name = ok and n or name
	end
	return {clientId = it:getClientId(), name = name, count = count, value = value, rarityId = rarityId,
		unique = ChaosUniqueSpecs ~= nil and ChaosUniqueSpecs[id] ~= nil}
end

local function contents(item)
	local out = {}
	local ok, list = pcall(function() return item.getItems and item:getItems(false) or nil end)
	if ok and type(list) == "table" then
		for _, it in ipairs(list) do
			out[#out + 1] = itemRow(it, it:getId(), math.max(1, it:getCount()))
		end
	end
	return out
end

local function scanChunk(ch)
	local list = {}
	local size = cfg().chunk
	for y = ch.y0, ch.y0 + size - 1 do
		for x = ch.x0, ch.x0 + size - 1 do
			local tile = Tile(Position(x, y, ch.z))
			local items = tile and tile:getItems() or nil
			for _, item in ipairs(items or {}) do
				local kind, ref = K.classify(cfg(), {id = item:getId(), aid = item:getActionId(), uid = item:getUniqueId()})
				if kind then
					list[#list + 1] = {pos = {x = x, y = y, z = ch.z}, kind = kind, ref = ref, items = contents(item)}
				end
			end
		end
	end
	return list
end

local function questOpened(player, c)
	local storage = c.ref.storage
	if c.ref.how == "area" then
		storage = K.areaStorage(ChaosAreaChests, c.ref.aid, c.pos)
	end
	return storage ~= nil and player:getStorageValue(storage) > 0
end

-- the area chest's own reward (planned areas give it from the script, not from the chest's contents)
local function areaReward(c)
	local a = ChaosAreaChests and ChaosAreaChests[c.ref.aid]
	local row = a and a.chests and a.chests[(c.pos.x - a.origin.x) .. ":" .. (c.pos.y - a.origin.y) .. ":" .. (c.pos.z - a.origin.z)]
	if not row then
		return nil, 0
	end
	local items = {}
	for _, it in ipairs(row.items or {}) do
		items[#items + 1] = itemRow(nil, it.id, it.count or 1)
	end
	return items, row.gold or 0
end

local function runtimeChests()
	local out, alive = {}, {}
	local sp = ChaosRewardSparkle and ChaosRewardSparkle.state and ChaosRewardSparkle.state.entries
	for _, e in pairs(sp or {}) do
		if e.pos then
			out[#out + 1] = {pos = e.pos, kind = "event"}
			alive[K.posKey(e.pos)] = true
		end
	end
	for _, ch in pairs(ChaosCursedChest and ChaosCursedChest.chests or {}) do
		if ch.pos and ch.state ~= "gone" then
			out[#out + 1] = {pos = ch.pos, kind = "cursed"}
			alive[K.posKey(ch.pos)] = true
		end
	end
	return out, alive
end

local function pass()
	local c = cfg()
	local runtime, alive = runtimeChests()
	local online = {}
	for _, player in ipairs(Game.getPlayers()) do
		local pid = player:getId()
		online[pid] = true
		local pos = player:getPosition()
		local all, static = {}, {}
		for _, ch in ipairs(K.chunksInView(pos, c.view, c.chunk)) do
			local list = S.chunks[ch.key]
			if not list then
				list = scanChunk(ch)
				S.chunks[ch.key] = list
			end
			for _, sc in ipairs(list) do
				local key = K.posKey(sc.pos)
				static[key] = sc
				all[#all + 1] = {pos = sc.pos, kind = sc.kind, opened = questOpened(player, sc)}
			end
		end
		for _, rc in ipairs(runtime) do
			all[#all + 1] = {pos = rc.pos, kind = rc.kind, opened = K.isOpened(S.state, pid, rc.pos)}
		end
		local list = K.listFor(pos, all, c.view, c.maxChests)
		S.state.prev[pid] = S.state.prev[pid] or {}
		for _, e in ipairs(K.flips(S.state.prev[pid], list, pos, c.openRadius)) do
			local sc = static[e.p[1] .. ":" .. e.p[2] .. ":" .. e.p[3]]
			if sc then
				local items, gold = sc.items, 0
				if sc.ref.how == "area" then
					items, gold = areaReward(sc)
				end
				local msg = K.openMessage(c, sc.pos, "quest", items, gold)
				if msg then
					send(player, "chestopen", msg)
				end
			end
		end
		local out = K.decide(S.state.sent, pid, list)
		if out then
			send(player, "chests", {c = out})
		end
	end
	K.prune(S.state, online, alive)
end

-- a system's chest opened for `player` (the Cursed Chest's claim, the rift chest's share): the burst and the reveal
function S.opened(player, pos, kind, items, gold)
	if not cfg().enabled or not player or not pos then
		return false
	end
	K.markOpened(S.state, player:getId(), pos)
	local msg = K.openMessage(cfg(), pos, kind, items, gold)
	if not msg then
		return false
	end
	return send(player, "chestopen", msg)
end

-- the rows of an item a system made (the claim of a chest): the same rule as the map chests' contents
function S.row(item, count)
	if not item then
		return nil
	end
	local ok, row = pcall(itemRow, item, item:getId(), count or math.max(1, item:getCount()))
	return ok and row or nil
end

local think = GlobalEvent("ChaosChestShow")
function think.onThink(interval)
	if not cfg().enabled then
		return true
	end
	local ok, err = pcall(pass)
	if not ok then
		print("[ChaosChestShow] " .. tostring(err))
	end
	return true
end
think:interval(ChaosChestShowConfig.thinkMs or 1000)
think:register()
