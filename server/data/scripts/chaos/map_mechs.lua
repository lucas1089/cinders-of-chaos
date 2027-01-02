-- Mechanisms of the maps sent from the Forge (O1147): levers and the walls they open, chests, locked doors, hidden passages, traps and
-- ambushes. Rules: map_mechs_core.lua; numbers and texts: map_mechs_config.lua; the data: data/lib/chaos_map_mechs.lua, which
-- tools/install_world.py writes with the world. server/README.md "Mechanisms of a sent map (O1147)". No opcode, no table.
--
-- Inert unless the data file exists and names the map of config.lua mapName.
--   startup   the things of the data get the action id `use`, the grounds of traps and ambushes the action id `step`
--   use       lever: its walls open when all their levers are down (in order where the map says so) and close `secs` later; whoever stands there
--             is moved aside. chest: gold to the bank, items to the backpack or the inbox, once a character. door: the character goes
--             through alone, the door stays shut; the way out is free. passage: to its other end
--   step in   trap: a share of the health, never the last of it. ambush: its monsters, again only when they are gone and `secs` passed
-- Assumed engine API (TFS 1.4): Tile (getGround, getItems, getItemById, getCreatures, queryAdd), Item (setActionId, transform, remove),
-- Game.createItem / createMonster, Action aid, MoveEvent stepin by aid, GlobalEvent startup, addEvent, configManager.
-- Lua 5.1 / LuaJIT and Lua 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/map_mechs_core.lua")

local K = ChaosMapMechsCore
local cfg = dofile("data/scripts/chaos/map_mechs_config.lua")
local M = cfg.messages

ChaosMapMechs = ChaosMapMechs or {}
local X = ChaosMapMechs
X.config = cfg
-- filled at startup; a script reload keeps them (a wall that is open closes on its own timer)
X.state = X.state or {} -- wall -> {down, open}
X.traps = X.traps or {} -- "n:guid" -> ready at
X.calls = X.calls or {} -- ambush -> ready at
X.alive = X.alive or {} -- ambush -> {creature id ...}

local function log(text)
	print("[Chaos map mechanisms] " .. text)
end

local function P(t)
	return Position(t[1], t[2], t[3])
end

local function say(player, ok, text, ...)
	player:sendTextMessage(ok and MESSAGE_EVENT_ADVANCE or MESSAGE_STATUS_SMALL, Chaos.t(player, text, ...))
	return true
end

local function mapName()
	local ok, name = pcall(function() return configManager.getString(configKeys.MAP_NAME) end)
	return ok and name or nil
end

local function itemName(id)
	local ok, name = pcall(function() return ItemType(id):getName() end)
	return ok and name ~= "" and name or ("item " .. id)
end

-- ---------------------------------------------------------------- startup
function X.load()
	local ok, data = pcall(dofile, "data/lib/chaos_map_mechs.lua")
	X.idx = cfg.enabled and ok and K.index(data, mapName()) or nil
	return X.idx
end

function X.setup()
	if not X.idx then
		return 0
	end
	local set = 0
	for key, m in pairs(X.idx.use) do
		local tile = Tile(P(m.at))
		local thing = tile and tile:getItemById(m.id)
		if thing then
			thing:setActionId(cfg.aid.use)
			set = set + 1
		else
			log("nothing to use at " .. key)
		end
	end
	for key, m in pairs(X.idx.step) do
		local x, y, z = key:match("^(%d+),(%d+),(%d+)$")
		local tile = Tile(Position(tonumber(x), tonumber(y), tonumber(z)))
		local ground = tile and tile:getGround()
		if ground then
			ground:setActionId(cfg.aid.step)
			set = set + 1
		else
			log("no ground at " .. key .. " (" .. m.k .. ")")
		end
	end
	return set
end

-- ---------------------------------------------------------------- walls and levers
local function flip(m, down)
	local tile = Tile(P(m.at))
	local item = tile and tile:getItemById(down and cfg.lever.left or cfg.lever.right)
	if item then
		item:transform(down and cfg.lever.right or cfg.lever.left)
		item:setActionId(cfg.aid.use)
	end
end

-- a free tile beside a wall that closes, for whoever stands in it
local function asideOf(creature, taken)
	local pos = creature:getPosition()
	for _, d in ipairs(K.ring(3)) do
		local to = Position(pos.x + d[1], pos.y + d[2], pos.z)
		local tile = not taken[K.key(to)] and Tile(to)
		if tile and tile:getGround() and tile:queryAdd(creature) == RETURNVALUE_NOERROR then
			return to
		end
	end
	return nil
end

function X.close(wall)
	local taken = {}
	for _, t in ipairs(wall.tiles) do
		taken[K.key(t)] = true
	end
	for _, t in ipairs(wall.tiles) do
		local tile = Tile(P(t))
		for _, c in ipairs(tile and tile:getCreatures() or {}) do
			local to = asideOf(c, taken)
			if not to then -- nowhere to go: the wall waits
				addEvent(X.close, 5000, wall)
				return false
			end
			c:teleportTo(to, true)
		end
	end
	for _, t in ipairs(wall.tiles) do
		local tile = Tile(P(t))
		if tile and not tile:getItemById(t[4]) then
			Game.createItem(t[4], 1, P(t))
		end
	end
	X.state[wall] = nil
	for _, lever in ipairs(wall.pulled or {}) do
		flip(lever, false)
	end
	wall.pulled = nil
	return true
end

function X.open(wall)
	for _, t in ipairs(wall.tiles) do
		local tile = Tile(P(t))
		local item = tile and tile:getItemById(t[4])
		if item then
			item:remove()
			P(t):sendMagicEffect(cfg.effects.open)
		end
	end
	addEvent(X.close, wall.secs * 1000, wall)
end

local use = {} -- kind -> what using the thing does

function use.lever(player, m)
	local said
	for _, wall in ipairs(m.walls or {}) do
		local state = X.state[wall] or {}
		X.state[wall] = state
		local got = K.pull(state, wall, m.n)
		if got == "wrong" then
			for _, lever in ipairs(wall.pulled or {}) do
				flip(lever, false)
			end
			wall.pulled = nil
		elseif got ~= "already" then
			wall.pulled = wall.pulled or {}
			wall.pulled[#wall.pulled + 1] = m
			flip(m, true)
			if got == "open" then
				X.open(wall)
			end
		end
		said = (got == "open" or not said) and got or said
	end
	return say(player, said == "open", M[said == "open" and "moved" or said or "wait"])
end

-- ---------------------------------------------------------------- chests
function use.chest(player, m)
	local key = K.storage(cfg, m)
	if not key then
		return true
	end
	if player:getLevel() < m.level then
		return say(player, false, M.chestLevel, m.level)
	end
	if K.taken(m, player:getStorageValue(key)) then
		return say(player, false, M.empty)
	end
	player:setStorageValue(key, m.u) -- first the mark, then the prize: a fault gives nothing twice
	local got, inbox = {}, 0
	if (m.gold or 0) > 0 then
		player:setBankBalance(player:getBankBalance() + m.gold)
		got[1] = Chaos.t(player, M.gold, m.gold)
	end
	for _, it in ipairs(m.items or {}) do
		local _, rest = Chaos.giveOrInbox(player, it[1], it[2])
		inbox = inbox + rest
		got[#got + 1] = it[2] .. "x " .. itemName(it[1])
	end
	P(m.at):sendMagicEffect(cfg.effects.chest)
	say(player, true, M.chest, table.concat(got, ", "))
	if inbox > 0 then
		say(player, true, M.inbox)
	end
	return true
end

-- ---------------------------------------------------------------- doors and passages
local function walkTo(player, t)
	local to = P(t)
	local tile = Tile(to)
	if not tile or tile:queryAdd(player) ~= RETURNVALUE_NOERROR then
		say(player, false, M.blocked)
		return false
	end
	player:teleportTo(to, true)
	return true
end

function use.door(player, m)
	local side = K.side(m, player:getPosition())
	if not side then
		return true
	end
	if side == "inside" then
		walkTo(player, m.outside)
		return true
	end
	local may, why, a, item = K.mayEnter(cfg, m, {
		level = player:getLevel(),
		count = function(id) return player:getItemCount(id) end,
		value = function(key) return player:getStorageValue(key) end
	})
	if not may then
		if item then
			return say(player, false, M[why], a, itemName(item))
		elseif a then
			return say(player, false, M[why], a)
		end
		return say(player, false, M[why])
	end
	if walkTo(player, m.inside) and m.need.item and m.need.take and player:removeItem(m.need.item[1], m.need.item[2]) then
		say(player, true, M.usedItem, m.need.item[2], itemName(m.need.item[1]))
	end
	return true
end

function use.passage(player, m)
	if Chaos.inCombat(player) then
		return say(player, false, M.fight)
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return say(player, false, cargo)
	end
	if walkTo(player, m.to) then
		P(m.to):sendMagicEffect(cfg.effects.go)
	end
	return true
end

-- ---------------------------------------------------------------- traps and ambushes
local step = {}

function step.trap(player, m)
	if not K.ready(X.traps, m.map.slot .. ":" .. m.n .. ":" .. player:getGuid(), os.time(), m.secs) then
		return
	end
	local kind = cfg.trap.elements[m.element]
	local n = K.trapDamage(m, player:getHealth(), player:getMaxHealth(), cfg.trap.most)
	if kind and n > 0 then
		player:getPosition():sendMagicEffect(kind[2])
		player:addHealth(kind[1], -n)
		say(player, false, M.trap)
	end
end

function step.ambush(player, m, pos)
	for _, id in ipairs(X.alive[m] or {}) do
		if Creature(id) then
			return
		end
	end
	if not K.ready(X.calls, m, os.time(), m.secs) then
		return
	end
	local ring, at, ids = K.ring(m.r), 1, {}
	for _, who in ipairs(m.m) do
		for _ = 1, who[2] do
			local mon
			while not mon and at <= #ring do
				local to = Position(pos.x + ring[at][1], pos.y + ring[at][2], pos.z)
				local tile = Tile(to)
				at = at + 1
				if tile and tile:getGround() and not tile:hasFlag(TILESTATE_PROTECTIONZONE) then
					mon = Game.createMonster(who[1], to, false, false)
					if mon then
						-- a script's monster gets the hunt's pace here (health, experience, loot; pace.lua), as in
						-- wandering_paths.lua (O1168)
						if ChaosPace and ChaosPace.apply then
							pcall(ChaosPace.apply, mon, true)
						end
						to:sendMagicEffect(cfg.effects.ambush)
						ids[#ids + 1] = mon:getId()
					end
				end
			end
		end
	end
	X.alive[m] = ids
	if #ids > 0 then
		say(player, false, M.ambush)
		addEvent(function(list)
			for _, id in ipairs(list) do
				local mon = Creature(id)
				if mon then
					mon:remove()
				end
			end
		end, cfg.ambush.life * 1000, ids)
	end
end

-- ---------------------------------------------------------------- events
local startup = GlobalEvent("ChaosMapMechsStartup")
function startup.onStartup()
	if X.load() then
		addEvent(function()
			log(X.setup() .. " tile(s) set, " .. X.idx.count .. " mechanism(s)")
		end, cfg.startDelayMs)
	end
	return true
end
startup:register()

local action = Action()
-- X.onUse: also the door of the Forge's test robots (tools/forge/playtest/forge_bots.lua)
function X.onUse(player, _, fromPosition)
	local m = X.idx and X.idx.use[K.key(fromPosition)]
	if not m then
		return false
	end
	if Chaos.limited(player, "mapmech", 400) then
		return true
	end
	return use[m.k](player, m)
end
action.onUse = X.onUse
action:aid(cfg.aid.use)
action:register()

local stepIn = MoveEvent()
stepIn:type("stepin")
function stepIn.onStepIn(creature, item, position)
	local player = creature:getPlayer()
	local m = player and X.idx and X.idx.step[K.key(position)]
	if m then
		step[m.k](player, m, position)
	end
	return true
end
stepIn:aid(cfg.aid.step)
stepIn:register()

-- nobody carries a lever or a chest away: most of them are things a player can push. The hook every move asks (tools/patch_base_depot.py),
-- wrapped as mail_save.lua and testers.lua wrap it
if ChaosDepot and ChaosDepot.onMoveItem and ChaosDepot.onMoveItem ~= X.depotMove then
	local raw = ChaosDepot.onMoveItem
	X.depotMove = function(player, item, ...)
		if item:getActionId() == cfg.aid.use then
			return RETURNVALUE_NOTPOSSIBLE
		end
		return raw(player, item, ...)
	end
	ChaosDepot.onMoveItem = X.depotMove
end

return X
