-- Freestep (O1004, owner 2026-12-13): outside PvP a player walks through other players and the summons of its party.
-- The engine holds the rule (src-patch 0101, src/chaosfreestep.h): Player::canWalkthrough for the step and the
-- creature packets' unpassable byte, so the client predicts the step through. This file tells the engine, per player,
-- where PvP applies: flag 1 (solid) in a PvP place of freestep_config.lua (battleground, arena, siege, a PvP-zone tile and
-- the Scorched Marches with its duels, the Realm War Frontier while the war is on), flag 2 while the PvP switch is on
-- (O986: two such players stay solid toward each other), and the guilds a war of ours opposes. The engine itself also
-- keeps PvP-zone tiles, a skull fight between the two, the engine's guild war, depot tiles, house doors and grounds
-- without walk stack solid. Settings: freestep_config.lua; pure logic: freestep_core.lua; tests: tests/freestep_test.lua;
-- overview: server/README.md "Freestep (O1004)".
--   tick    a GlobalEvent every cfg.tickMs looks at every online player; player:setFreestep is called only on a change
--   login   the state is set at once; logout drops the cache
--   other systems may call ChaosFreestep.refresh(player) right after they move a player into or out of a PvP place
-- Walk rules (O1005): the engine's playerDiagonalSameStep (a player's diagonal step costs a straight one, src-patch 0101)
-- goes to the client on extended opcode 112 (ChaosOpcodes.walkRules, client game_walkrules, client base patch 0251), so
-- the client waits the same step time: state {d = 1 | 0} at login, on the client's hello, and to every online player when
-- the tick sees the key change (a config reload). Sent with or without Player.setFreestep: d = 0 on an engine without 0101.
-- Without the engine patch (no Player.setFreestep) the file does nothing. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
ChaosFreestepConfig = dofile("data/scripts/chaos/freestep_config.lua")
dofile("data/scripts/chaos/freestep_core.lua")

ChaosFreestep = ChaosFreestep or {}
local X = ChaosFreestep
local K = ChaosFreestepCore
local OPCODE = ChaosOpcodes.walkRules -- 112 (O1005): the walk rules for the client; the dispatch files the handler under it
X.cache = X.cache or {} -- player id -> {flags, rivals} last sent

local function cfg()
	return ChaosFreestepConfig
end

function X.available()
	return Player ~= nil and Player.setFreestep ~= nil
end

local function call(fn, ...)
	local ok, v = pcall(fn, ...)
	return ok and v or nil
end

local function place(player)
	local B = rawget(_G, "ChaosBlessings")
	if B and B.pvpPlace then
		local p = call(B.pvpPlace, player)
		if p then
			return p
		end
	end
	return call(function()
		local tile = Tile(player:getPosition())
		return TILESTATE_PVPZONE and tile and tile:hasFlag(TILESTATE_PVPZONE) and "pvp zone" or nil
	end)
end

local function frontier(player)
	local rc = Chaos.realmWarConfig
	if not (rc and rc.enabled and type(rc.zones) == "table") then
		return false
	end
	local pos = player:getPosition()
	for _, z in ipairs(rc.zones) do
		if K.inBox(z.box, pos) then
			return true
		end
	end
	return false
end

local function pvpOn(player)
	local O = rawget(_G, "ChaosPvpOptIn")
	if not (O and O.enabled and O.isOn) then
		return false
	end
	return call(function()
		return O.enabled() and O.isOn(player)
	end) and true or false
end

local function rivals(player)
	local W = rawget(_G, "ChaosGuildWar")
	local g = call(function() return player:getGuild() end)
	if not (W and type(W.wars) == "table" and g) then
		return {}
	end
	return K.rivals(cfg(), W.wars, call(function() return g:getId() end))
end

-- the state this player should have now
function X.compute(player)
	return {flags = K.flags(cfg(), {place = place(player), frontier = frontier(player), pvpOn = pvpOn(player)}),
		rivals = rivals(player)}
end

function X.refresh(player)
	if not X.available() or not player then
		return nil
	end
	local id = call(function() return player:getId() end)
	if not id then
		return nil
	end
	local st = X.compute(player)
	if not K.same(X.cache[id], st) then
		if pcall(function() player:setFreestep(st.flags, st.rivals) end) then
			X.cache[id] = st
		end
	end
	return st
end

-- the walk rules (O1005): what the engine does now, and the message to one player
function X.sameStep()
	return K.sameStepOf(rawget(_G, "configKeys"), rawget(_G, "configManager"))
end

function X.sendWalkRules(player, sameStep)
	if not player then
		return false
	end
	if sameStep == nil then
		sameStep = X.sameStep()
	end
	return pcall(Chaos.send, player, OPCODE, "state", K.walkRules(sameStep)) and true or false
end

-- the tick: the key changed since the last look (a config reload), so every online player hears it
function X.checkWalkRules()
	local same = X.sameStep()
	if X.lastSameStep == nil then
		X.lastSameStep = same
		return false
	end
	if same == X.lastSameStep then
		return false
	end
	X.lastSameStep = same
	for _, player in ipairs(Game.getPlayers()) do
		X.sendWalkRules(player, same)
	end
	return true
end

function X.refreshAll()
	for _, player in ipairs(Game.getPlayers()) do
		X.refresh(player)
	end
end

if CreatureEvent then
	local login = CreatureEvent("ChaosFreestepLogin")
	function login.onLogin(player)
		player:registerEvent("ChaosFreestepLogout")
		player:registerEvent("ChaosWalkRulesExtended")
		X.cache[player:getId()] = nil
		X.refresh(player)
		X.sendWalkRules(player)
		return true
	end
	login:register()

	-- the client asks again (a module reload): hello -> state
	local ext = CreatureEvent("ChaosWalkRulesExtended")
	function ext.onExtendedOpcode(player, opcode, buffer)
		if opcode ~= OPCODE then
			return
		end
		local m = Chaos.decode(buffer)
		if not m or m.action ~= "hello" then
			return
		end
		if Chaos.limited and Chaos.limited(player, "walkrules.hello", 1000) then
			return
		end
		X.sendWalkRules(player)
	end
	ext:type("extendedopcode")
	ext:register()

	local logout = CreatureEvent("ChaosFreestepLogout")
	function logout.onLogout(player)
		X.cache[player:getId()] = nil
		return true
	end
	logout:register()
end

if GlobalEvent then
	local think = GlobalEvent("ChaosFreestepThink")
	function think.onThink(interval)
		if X.available() then
			X.refreshAll()
		end
		X.checkWalkRules()
		return true
	end
	think:interval(cfg().tickMs or 1000)
	think:register()
end
