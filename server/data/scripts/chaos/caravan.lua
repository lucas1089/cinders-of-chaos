-- Caravans (O1353), the game side: who carries walks slower, is watched, meets an ambush now and then. The cargo itself, the talk and
-- the pay: data/lib/chaos_caravan.lua (the Material Broker runs it in the NPC state; the storages are all the two share).
-- Rules: caravan_core.lua; numbers: caravan_config.lua; server/README.md "Caravans (O1353)".
--
--   watch    every watchMs, for each carrier: a step no walk makes, or an instance entered, sends the cargo back (the net under
--            Chaos.cargoBlock, the check every door of ours asks first); the base game's boats and teleports end here too
--   login    the place and the time are held against the last look; death loses the cargo
-- Giving up: {drop} at a caravan, or the same fast way asked for twice (ChaosCaravan.block). Players type no commands.
-- Assumed engine API (TFS 1.4): Game.getPlayers, Game.createMonster, Tile, GlobalEvent onThink, CreatureEvent login / logout /
-- death, Creature:changeSpeed / getBaseSpeed. Lua 5.1 / LuaJIT and 5.3.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/caravan_core.lua")
dofile("data/lib/chaos_caravan.lua")

local K = ChaosCaravanCore
local X = ChaosCaravan
local cfg = X.config
local M = cfg.messages
X.startedAt = X.startedAt or os.time() -- the time the server was down is no absence
X.slow = X.slow or {} -- creature id -> speed taken
X.next = X.next or {} -- creature id -> time of the next ambush

local function say(player, key, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, M[key], ...))
end

local function setSlow(player, want)
	local id = player:getId()
	local had = X.slow[id] or 0
	if want ~= had then
		player:changeSpeed(had - want)
		X.slow[id] = want > 0 and want or nil
	end
end

local function stop(player, key)
	X.finish(player)
	setSlow(player, 0)
	X.next[player:getId()] = nil
	if key then
		say(player, key)
	end
end

-- the gold and the reputation of a delivery, which the NPC state could not report
local function settle(player)
	local gold, rep = X.get(player, "gold"), X.get(player, "rep")
	if gold > 0 then
		X.put(player, "gold", 0)
		if ChaosTelemetry and ChaosTelemetry.economy then
			pcall(ChaosTelemetry.economy, player, "faucet", "caravan", gold)
		end
	end
	if rep > 0 then
		X.put(player, "rep", 0)
		if ChaosFactions and ChaosFactions.gain then
			pcall(ChaosFactions.gain, player, cfg.rep.faction, rep * cfg.rep.amount, "caravan")
		end
	end
end

-- ------------------------------------------------------------------ the ambush
local function free(pos, from)
	local tile = Tile(pos)
	if not tile or not tile:getGround() or tile:getHouse() or tile:getTopCreature() then
		return false
	end
	for _, flag in ipairs({TILESTATE_PROTECTIONZONE, TILESTATE_BLOCKSOLID, TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT}) do
		if tile:hasFlag(flag) then
			return false
		end
	end
	return pos:isSightClear(from)
end

local function pool()
	X.hunt = X.hunt or dofile("data/scripts/chaos/bounty_pool.lua").hunt
	return X.hunt
end

-- true when monsters came
function X.ambush(player, idx)
	local a, at = cfg.ambush, player:getPosition()
	local tile = Tile(at)
	if not tile or tile:hasFlag(TILESTATE_PROTECTIONZONE) or tile:getHouse() or K.cityAt(cfg, idx, at) then
		return false
	end
	local spots = {}
	for _, d in ipairs(K.ring(a.ring[1], a.ring[2])) do
		local pos = Position(at.x + d[1], at.y + d[2], at.z)
		if free(pos, at) then
			spots[#spots + 1] = pos
		end
	end
	local names = K.monsters(cfg, pool(), player:getLevel())
	local count = math.random(a.monsters[1], a.monsters[2])
	if #names == 0 or #spots < count * 2 then
		return false -- no room here: later
	end
	local ids, name = {}, names[math.random(#names)]
	for _ = 1, count do
		local pos = table.remove(spots, math.random(#spots))
		local mon = Game.createMonster(name, pos, false, false)
		if mon then
			if ChaosPace and ChaosPace.apply then -- the health, experience and loot of a hunt, as map_mechs.lua
				pcall(ChaosPace.apply, mon, true)
			end
			pos:sendMagicEffect(CONST_ME_POFF)
			ids[#ids + 1] = mon:getId()
		end
	end
	if #ids == 0 then
		return false
	end
	addEvent(function(list)
		for _, id in ipairs(list) do
			local mon = Monster(id)
			if mon then
				mon:remove()
			end
		end
	end, a.life * 1000, ids)
	say(player, "ambush")
	return true
end

local function ambushTick(player, idx, now)
	local id, a = player:getId(), cfg.ambush
	local left = X.get(player, "ambushes")
	if left <= 0 then
		return
	end
	if not X.next[id] then
		X.next[id] = now + math.random(a.every[1], a.every[2])
	elseif now >= X.next[id] then
		if not Chaos.inCombat(player) and X.ambush(player, idx) then
			X.put(player, "ambushes", left - 1)
			X.next[id] = nil
		else
			X.next[id] = now + a.retry
		end
	end
end

-- ------------------------------------------------------------------ the watch
function X.tick(player, now)
	settle(player)
	local cargo = X.cargo(player)
	if not cargo then
		setSlow(player, 0)
		X.next[player:getId()] = nil
		return
	end
	local idx = cfg.enabled and X.index() or nil
	local road = idx and K.road(idx, cargo.from, cargo.dest)
	if not road then
		return stop(player, "back")
	end
	local at = player:getPosition()
	if K.jumped(cfg, cargo.at, at, now - cargo.seen) or Chaos.inAnyInstance(player) then
		return stop(player, "moved")
	end
	X.mark(player, now)
	setSlow(player, math.floor(player:getBaseSpeed() * cargo.size.slow / 100))
	X.put(player, "leg", K.leg(cfg, road, X.get(player, "leg"), at))
	ambushTick(player, idx, now)
end

-- the next place on the road, for the quest guide (questguide.lua)
function X.guideTarget(player)
	local cargo = X.cargo(player)
	local idx = cargo and cfg.enabled and X.index()
	local road = idx and K.road(idx, cargo.from, cargo.dest)
	local stopAt = road and road.stops[math.max(1, math.min(X.get(player, "leg"), #road.stops))]
	return stopAt and {pos = stopAt, n = Chaos.t(player, M.guide, X.cityName(idx, cargo.dest))} or nil
end

function X.login(player, now)
	local cargo = X.cargo(player)
	if not cargo then
		return
	end
	if K.lost(cfg, now, cargo.seen, X.startedAt) then
		return stop(player, "away")
	elseif K.jumped(cfg, cargo.at, player:getPosition(), 1) then
		return stop(player, "moved")
	end
	X.mark(player, now)
	say(player, "status", Chaos.t(player, M[cargo.size.key]), X.cityName(X.index(), cargo.dest))
end

local login = CreatureEvent("ChaosCaravanLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCaravanLogout")
	player:registerEvent("ChaosCaravanDeath")
	local id = player:getId()
	X.slow[id], X.next[id] = nil, nil
	local ok, err = pcall(X.login, player, os.time())
	if not ok then
		print("[ChaosCaravan] " .. tostring(err))
	end
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosCaravanLogout")
function logout.onLogout(player)
	settle(player)
	local id = player:getId()
	if X.cargo(player) then
		X.put(player, "seen", os.time())
	end
	X.slow[id], X.next[id], X.asked[player:getGuid()] = nil, nil, nil
	return true
end
logout:type("logout")
logout:register()

local death = CreatureEvent("ChaosCaravanDeath")
function death.onDeath(player)
	if X.cargo(player) then
		stop(player, "died")
	end
	return true
end
death:type("death")
death:register()

local watch = GlobalEvent("ChaosCaravanWatch")
function watch.onThink()
	local now = os.time()
	for _, player in ipairs(Game.getPlayers()) do
		local ok, err = pcall(X.tick, player, now)
		if not ok then
			print("[ChaosCaravan] " .. tostring(err))
		end
	end
	return true
end
watch:interval(cfg.watchMs)
watch:register()
