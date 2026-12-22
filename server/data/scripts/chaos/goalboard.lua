-- Goal Board (O876): the character's next 3-5 concrete goals (client game_goalboard, extended opcode ChaosOpcodes.goalBoard = 128).
-- Rules: goalboard_core.lua (tests/goalboard_test.lua); numbers and texts: goalboard_config.lua. Overview: server/README.md
-- "Goal Board (O876)". This file only gathers the facts, each from its own system through a guarded read (a system that is
-- missing or off gives no row), and sends the view.
--   facts       level; the next entry of the top menu reveal (unlocks_config.lua); the pinnacle fragments and Uber sigils
--               (ChaosPinnacle.have / .uberKeys); the Greater Rift best tier of the season (chaos_greater_rift, the rows
--               greater_ladder.lua writes); the highest waystone tier cleared (ChaosWaystoneAtlas.get(guid).done); the item set
--               pieces worn (ChaosItemSets.stateOf)
-- Protocol (JSON {action, data}):
--   client -> server  open | refresh
--   server -> client  board {title, rows = [{key, kind, title, why, cur, max, where}], none}
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/goalboard_core.lua")
dofile("data/scripts/chaos/unlocks_core.lua")
Chaos.goalBoardConfig = dofile("data/scripts/chaos/goalboard_config.lua")

ChaosGoalBoard = ChaosGoalBoard or {}
local GB = ChaosGoalBoard
local K = ChaosGoalBoardCore

local function C()
	return Chaos.goalBoardConfig
end

local OPCODE = ChaosOpcodes.goalBoard or C().opcode

local function log(text)
	print("[Chaos goal board] " .. text)
end

local function try(name, fn, ...)
	local ok, a, b = pcall(fn, ...)
	if not ok then
		log(name .. ": " .. tostring(a))
		return nil
	end
	return a, b
end

-- ---------------------------------------------------------------- the facts
local function unlockFact(level)
	local ok, cfg = pcall(dofile, "data/scripts/chaos/unlocks_config.lua")
	if not ok or type(cfg) ~= "table" then
		return nil
	end
	local best
	for _, e in ipairs(cfg.entries or cfg.list or {}) do
		if not ChaosUnlocksCore.off(e) and (tonumber(e.level) or 0) > level and (not best or e.level < best.level) then
			best = e
		end
	end
	return best and {level = best.level, title = best.title} or nil
end

local unlockCache = {}
local function unlockOf(level)
	local hit = unlockCache[level]
	if hit == nil then
		hit = unlockFact(level) or false
		unlockCache[level] = hit
	end
	return hit or nil
end

local function pinnacleFact(player)
	local PN = rawget(_G, "ChaosPinnacle")
	if not (PN and PN.bosses and PN.have) then
		return nil
	end
	local cfg = Chaos.pinnacleConfig
	if not cfg or not cfg.enabled then
		return nil
	end
	local out = {bosses = {}}
	for i, b in ipairs(PN.bosses() or {}) do
		out.bosses[#out.bosses + 1] = {key = b.key, name = b.name, minLevel = b.minLevel, have = PN.have(player, i),
			uber = PN.uberKeys and PN.uberKeys(player, i) or 0}
	end
	return out
end

local function greaterFact(player)
	local G = rawget(_G, "ChaosGreater")
	local rc = rawget(_G, "ChaosRiftConfig")
	if not (G and G.currentSeason and rc and rc.greater and Chaos.select) then
		return nil
	end
	local season = G.currentSeason()
	local tbl = Chaos.tables and Chaos.tables.greaterRift or "chaos_greater_rift"
	local rows = Chaos.select(string.format("SELECT MAX(`best_tier`) AS `best` FROM `%s` WHERE `season` = %d AND `player_id` = %d",
		tbl, tonumber(season) or 0, player:getGuid()), {{"best", "n"}})
	local best = rows and rows[1] and tonumber(rows[1].best) or 0
	-- open: a character that ran a Greater Rift, or one of the level the rifts of tier 15 are played at
	local open = best > 0 or player:getLevel() >= ((rc.greater.goalLevel) or 1500)
	return {best = best, firstTier = rc.greater.firstTier or 16, open = open}
end

local function waystoneFact(player)
	local WA = rawget(_G, "ChaosWaystoneAtlas")
	if not (WA and WA.get) then
		return nil
	end
	local st = WA.get(player:getGuid())
	return {atlas = WA.on and WA.on() or false, best = K.waystoneBest(st and st.done), tiers = C().waystone.tiers, fromLevel = C().waystone.fromLevel}
end

local function setsFact(player)
	local S = rawget(_G, "ChaosItemSets")
	if not (S and S.stateOf and S.sets) then
		return nil
	end
	local state = S.stateOf(player)
	local out = {}
	for _, set in ipairs(S.sets) do
		local st = state and state.sets and state.sets[set.key]
		if st and (st.count or 0) > 0 then
			local bonuses = {}
			for _, b in ipairs(set.bonuses or {}) do
				bonuses[#bonuses + 1] = b.n
			end
			out[#out + 1] = {key = set.key, name = set.name, count = st.count, total = st.total or set.total, bonuses = bonuses}
		end
	end
	return out
end

function GB.facts(player)
	local level = player:getLevel()
	return {
		level = level,
		cap = C().levelCap,
		unlock = try("unlock", unlockOf, level),
		pinnacle = try("pinnacle", pinnacleFact, player),
		greater = try("greater", greaterFact, player),
		waystone = try("waystone", waystoneFact, player),
		sets = try("sets", setsFact, player)
	}
end

function GB.view(player)
	local lang = Chaos.lang and Chaos.lang(player) or "en"
	return K.view(C(), GB.facts(player), lang)
end

function GB.send(player)
	local v = GB.view(player)
	Chaos.send(player, OPCODE, "board", v)
	return v
end

function GB.receive(player, msg)
	if type(msg) ~= "table" or not C().enabled then
		return
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "goalboard", C().requestMs or 1500) then
		return
	end
	if msg.action == "open" or msg.action == "refresh" then
		GB.send(player)
	end
end

-- ---------------------------------------------------------------- events
local ext = CreatureEvent("ChaosGoalBoardExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	try("opcode", GB.receive, player, Chaos.decode(buffer))
end
ext:register()

local login = CreatureEvent("ChaosGoalBoardLogin")
function login.onLogin(player)
	player:registerEvent("ChaosGoalBoardExtended")
	return true
end
login:type("login")
login:register()
