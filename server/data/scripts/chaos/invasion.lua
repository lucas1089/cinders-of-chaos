-- Invasions: a themed horde attacks a town or a hunting ground in waves; everybody can defend it.
-- Settings: invasion_config.lua (Chaos.invasionConfig). Pure logic: invasion_core.lua (tests/invasion_test.lua).
-- Client: game_invasion (HUD over the map, upcoming events window; extended opcode ChaosOpcodes.invasion = 251),
-- toasts through game_chaosnotify (action "invasion" on opcode 79). Overview: server/README.md "Invasions and world
-- events". The small world events (Chaos Storm, Wandering Merchant, Golden Hour) are worldevents.lua.
--
-- Flow
--   schedule (fixed times + a random one on some days) -> warnings 30 / 10 / 1 minutes before (broadcast + toast)
--   -> start: the HUD appears for everybody online, the first wave arrives after firstWaveSeconds
--   -> waves of packs spawn at the area border (walkable tiles only: never a protection zone, house, depot,
--      teleport or floor change) and walk to the target point (path search, else greedy steps; Creature:move with a
--      tile and flags 0, so the engine's own rules keep monsters out of protection zones and houses). An invader
--      with a player target fights instead (the engine's AI). Invaders at the target raise the breach meter.
--   -> the last wave brings the boss -> all waves and the boss slain in time: victory (rewards by contribution, the
--      Defender board, the Victory buff); the breach meter full or the time up: the area is occupied (occupation)
--   Damage dealt to invaders, kills, healing done to other players inside the area and (O393) the time present while
--   acting count as contribution. O393 also adds the start gate (players online, cooldown), the level pulled towards
--   the players online and the Discord rows (kind city_invasion, discord.lua).
--
-- Engine API used (all in this engine's luascript.cpp): Game.createMonster (onSpawn runs before the placement,
-- which is where an invader is renamed), Monster:rename, Creature:getPathTo / move(tile, flags) / getTarget /
-- setMaxHealth / changeSpeed, Tile:hasFlag / hasProperty / getHouse / getItemByType / getCreatureCount,
-- CreatureEvent healthchange / death / login / extendedopcode, EventCallback onSpawn / onGainExperience,
-- GlobalEvent onThink / onStartup, TalkAction. Lua 5.1 / LuaJIT compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosInvasionCore or not ChaosInvasionCore.hud then
	dofile("data/scripts/chaos/invasion_core.lua")
end
Chaos.invasionConfig = Chaos.invasionConfig or dofile("data/scripts/chaos/invasion_config.lua")

ChaosInvasion = ChaosInvasion or {}
local V = ChaosInvasion
local I = ChaosInvasionCore
local function C()
	return Chaos.invasionConfig
end
local OPCODE = ChaosOpcodes.invasion or 251
local NOTIFY = ChaosOpcodes.notifications or 79

V.state = V.state or {phase = "idle", token = 0}
V.invaders = V.invaders or {} -- creature id -> {scale, boss, occupier, wave, path, nextStep, stuck}
V.recent = V.recent or {} -- creature id -> scale, kept a few seconds after a death (experience runs before the death event)
V.recentShare = V.recentShare or {} -- creature id -> the experience share a clash left (O410), as V.recent
V.pending = V.pending or {} -- guid -> list of rewards for players offline at the end
V.warned = V.warned or {}
V.buff = V.buff or nil -- Victory buff {endsAt, xp, scope, areaKey, name}
V.extraAreas = V.extraAreas or {} -- areas added at runtime (V.addArea, test servers)
local state = V.state

local function log(text)
	print("[Chaos invasion] " .. text)
end

local function now()
	return os.time()
end

local function P(t)
	return Position(t.x, t.y, t.z or 7)
end

-- ======================================================================== messages
-- text: a string or a deferred text (ChaosI18n.msg), written in each player's language
local function toast(player, text)
	local function payload(p)
		return json.encode({action = "invasion", message = Chaos.t(p, text)})
	end
	if player then
		player:sendExtendedOpcode(NOTIFY, payload(player))
		return
	end
	for _, p in ipairs(Game.getPlayers()) do
		p:sendExtendedOpcode(NOTIFY, payload(p))
	end
end
V.toast = toast

-- text: a string or a deferred text (ChaosI18n.msg): each player reads it in their language, the log is English
local function announce(text, withToast)
	local english = Chaos.broadcast(MESSAGE_EVENT_ADVANCE, text)
	if withToast ~= false then
		toast(nil, text)
	end
	log(english)
end
V.announce = announce

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local master = creature:getMaster()
	return master and master:isPlayer() and master or nil
end

-- ======================================================================== areas and tiles
-- an area of the config is on the running map: on the campaign world only the ones the world names (world_places.py:
-- the town areas of its cities); the rest are base map places ("the Thornmere wilds", run 50917783128)
function V.onMap(a)
	if not (Chaos.campaignActive and Chaos.campaignActive()) then
		return true
	end
	return ChaosPlace ~= nil and ChaosPlace.has ~= nil and ChaosPlace.has("invasion." .. tostring(a.key)) == true
end

function V.areas()
	local list = {}
	for _, a in ipairs(C().areas or {}) do
		if V.onMap(a) then
			list[#list + 1] = a
		end
	end
	for _, a in ipairs(V.extraAreas) do
		list[#list + 1] = a
	end
	return list
end

-- the config with the runtime areas (test servers add theirs with V.addArea)
function V.cfg()
	local c = C()
	if #V.extraAreas == 0 and not (Chaos.campaignActive and Chaos.campaignActive()) then
		return c
	end
	local copy = {}
	for k, v in pairs(c) do
		copy[k] = v
	end
	copy.areas = V.areas()
	return copy
end

function V.addArea(area)
	for i, a in ipairs(V.extraAreas) do
		if a.key == area.key then
			V.extraAreas[i] = area
			return
		end
	end
	V.extraAreas[#V.extraAreas + 1] = area
end

function V.area(key)
	return (I.areaByKey(V.cfg(), key))
end

local templeCache
local function temples()
	if templeCache then
		return templeCache
	end
	templeCache = {}
	for _, town in ipairs(Game.getTowns and Game.getTowns() or {}) do
		local ok, pos = pcall(function() return town:getTemplePosition() end)
		if ok and pos then
			templeCache[#templeCache + 1] = pos
		end
	end
	return templeCache
end

-- a tile an invader may be created on or walk to: ground, walkable, no protection zone, house, depot, teleport or
-- floor change, not in the area's exclude rectangles, not within templeRadius of a temple
function V.tileOk(pos, area, allowCreature)
	local tile = Tile(pos)
	if not tile or not tile:getGround() then
		return false, "no tile"
	end
	if tile:hasFlag(TILESTATE_PROTECTIONZONE) then
		return false, "protection zone"
	end
	if tile:getHouse() then
		return false, "house"
	end
	if tile:hasFlag(TILESTATE_FLOORCHANGE) or tile:hasFlag(TILESTATE_TELEPORT) then
		return false, "floor change / teleport"
	end
	if tile:hasProperty(CONST_PROP_BLOCKSOLID) or tile:hasProperty(CONST_PROP_IMMOVABLEBLOCKSOLID) then
		return false, "blocked"
	end
	if ChaosSpawnTile.isWater(tile) then
		return false, "water" -- swimmable water has no blocking flag: a land invader would stand in the sea
	end
	if ITEM_TYPE_DEPOT and tile:getItemByType(ITEM_TYPE_DEPOT) then
		return false, "depot"
	end
	if not allowCreature and tile:getCreatureCount() > 0 then
		return false, "occupied"
	end
	if area and I.excluded(pos, area) then
		return false, "excluded"
	end
	local radius = C().templeRadius or 6
	for _, t in ipairs(temples()) do
		if t.z == pos.z and math.max(math.abs(t.x - pos.x), math.abs(t.y - pos.y)) <= radius then
			return false, "temple"
		end
	end
	return true
end

-- valid spawn points of an area (shuffled), at most `want`; edges (optional): only these borders (a clash, O410)
local function spawnPoints(area, want, rng, edges)
	local out = {}
	for _, p in ipairs(I.edgePoints(area, rng, (C().waves or {}).edgeDepth or 3, edges)) do
		if V.tileOk(p, area) then
			out[#out + 1] = p
			if #out >= want then
				break
			end
		end
	end
	return out
end

-- the target point, moved to the nearest valid tile when it is not one (a protection zone, a wall)
local function resolveTarget(area)
	local t = area.target
	local z = t.z or area.z or 7
	if V.tileOk(Position(t.x, t.y, z), nil, true) then
		return {x = t.x, y = t.y, z = z}, true
	end
	for r = 1, 8 do
		for dx = -r, r do
			for dy = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					local p = Position(t.x + dx, t.y + dy, z)
					if V.tileOk(p, nil, true) then
						return {x = p.x, y = p.y, z = z}, false
					end
				end
			end
		end
	end
	return nil, false
end

-- /invasion check: is the area usable on this map?
function V.check(area)
	local lines = {}
	local target, exact = resolveTarget(area)
	if not target then
		lines[#lines + 1] = "target: no walkable tile outside a protection zone within 8 tiles of " ..
			area.target.x .. "," .. area.target.y .. " - fix the target"
	elseif not exact then
		lines[#lines + 1] = string.format("target %d,%d is not walkable or in a protection zone: %d,%d is used",
			area.target.x, area.target.y, target.x, target.y)
	else
		lines[#lines + 1] = "target ok"
	end
	local reasons, count = {}, 0
	for _, p in ipairs(I.edgePoints(area, I.lcg(1), (C().waves or {}).edgeDepth or 3)) do
		local ok, why = V.tileOk(p, area)
		if ok then
			count = count + 1
		else
			reasons[why] = (reasons[why] or 0) + 1
		end
	end
	local parts = {}
	for why, n in pairs(reasons) do
		parts[#parts + 1] = why .. " " .. n
	end
	table.sort(parts)
	lines[#lines + 1] = string.format("%d valid spawn tiles on the border (refused: %s)", count, #parts > 0 and table.concat(parts, ", ") or "none")
	if count < 10 then
		lines[#lines + 1] = "too few spawn tiles: widen the rectangle or change `edges`"
	end
	return table.concat(lines, "\n"), count >= 10 and target ~= nil
end

-- ======================================================================== client
local function hudList()
	local c = C()
	local cw = c.contribution or {}
	return I.shares(state.contrib or {}, cw, state.unit or 0, 0)
end

local function sendHud(player, list, index)
	local mine = index and index[player:getGuid()]
	Chaos.send(player, OPCODE, "hud", Chaos.placeNames(player, I.hud(state, now(), list, mine, C()), {area = true}))
end

function V.broadcastHud()
	if state.phase == "idle" then
		return
	end
	local list = hudList()
	local index = {}
	for _, e in ipairs(list) do
		index[e.guid] = e
	end
	local minLevel = C().minLevel or 0
	for _, p in ipairs(Game.getPlayers()) do
		if p:getLevel() >= minLevel then
			sendHud(p, list, index)
		end
	end
end

local function sendAll(action, data)
	for _, p in ipairs(Game.getPlayers()) do
		local own = data
		if data.text ~= nil then -- the text is a deferred text (ChaosI18n.msg) or an English string: each player reads their language
			own = {}
			for k, v in pairs(data) do
				own[k] = v
			end
			own.text = ChaosI18n.isMsg(data.text) and ChaosI18n.resolve(data.text, Chaos.lang(p)) or Chaos.tx(p, data.text)
		end
		Chaos.send(p, OPCODE, action, own)
	end
end

-- upcoming events for the client window / !invasion: invasions (not the secret random ones before their first
-- warning), the world event and the Victory buff
function V.calendar()
	local c = V.cfg()
	local t = now()
	local list = {}
	local warnFirst = ((c.warnMinutes or {})[1] or 30) * 60
	for _, s in ipairs(I.upcoming(c, t, 7 * 86400)) do
		if not s.secret or s.at - t <= warnFirst then
			local area = s.areaKey and I.areaByKey(c, s.areaKey)
			local faction = s.factionKey and c.factions[s.factionKey]
			local rival = s.rivalKey and c.factions[s.rivalKey]
			list[#list + 1] = {kind = "invasion", at = s.at, inSeconds = s.at - t, when = ChaosTimezone.date("%a %H:%M", s.at),
				name = rival and ((faction and faction.name or "A horde") .. " and " .. rival.name .. " clash at "
					.. (area and area.name or "?"))
					or ((faction and faction.name or "A horde") .. " invades " .. (area and area.name or "?"))}
		end
		if #list >= 6 then
			break
		end
	end
	if state.phase ~= "idle" then
		table.insert(list, 1, {kind = "invasion", at = state.startedAt, inSeconds = 0, when = "now",
			name = (state.phase == "occupied" and "Occupied: " or "Invasion: ") .. tostring(state.areaName)})
	end
	if ChaosWorldEvents and ChaosWorldEvents.calendar then
		for _, e in ipairs(ChaosWorldEvents.calendar(t)) do
			list[#list + 1] = e
		end
	end
	-- the scheduled mini-events (O829, minievents.lua)
	if ChaosMiniEvents and ChaosMiniEvents.calendar then
		local ok, rows = pcall(ChaosMiniEvents.calendar, t)
		for _, e in ipairs(ok and rows or {}) do
			list[#list + 1] = e
		end
	end
	if V.buff and I.buffActive(V.buff, t) then
		list[#list + 1] = {kind = "buff", at = V.buff.endsAt, inSeconds = 0, when = "until " .. ChaosTimezone.date("%H:%M", V.buff.endsAt),
			name = string.format("Victory: +%d%% experience%s", math.floor((V.buff.xp - 1) * 100 + 0.5),
				V.buff.scope == "area" and (" in " .. V.buff.name) or "")}
	end
	return list
end

-- ======================================================================== spawning
local pendingRename -- set around Game.createMonster; the onSpawn callback below renames before the placement

-- ranked: the monster is new (the invasion's spawn), so it takes H of the spell ranks at the area level (O686 phase 3, 1 while off);
-- a later scaling of a living invader (the occupation's hpMult) does not take it twice
local function scaleMonster(monster, scale, ranked)
	local mult = (scale and scale.hp or 1) * (ranked and Chaos.healthFactor(state.area and state.area.level) or 1)
	if mult ~= 1 then
		local hp = math.max(1, math.floor(monster:getMaxHealth() * mult))
		monster:setMaxHealth(hp)
		monster:setHealth(hp)
	end
end

local function registerInvader(monster, info)
	V.invaders[monster:getId()] = info
	-- O650: an invader is the players' (a tester's hit on it is cancelled: no kill, no damage, so no share of the reward); the guard is first
	if ChaosTesters and ChaosTesters.markWorld then
		pcall(ChaosTesters.markWorld, monster, "players")
	end
	monster:registerEvent("ChaosInvasionHealth")
	monster:registerEvent("ChaosInvasionDeath")
	state.alive = (state.alive or 0) + 1
	if info.wave then
		state.waveAlive = (state.waveAlive or 0) + 1
	end
	state.unitSum = (state.unitSum or 0) + monster:getMaxHealth()
	state.unitCount = (state.unitCount or 0) + 1
	state.unit = state.unitSum / state.unitCount
end

local function spawnOne(name, pos, tier, scale, info, rename)
	pendingRename = rename
	-- every invader is scaled to the area level (I.scale, I.planBoss): monster_levels.lua shows it after the name, in
	-- onSpawn before the placement
	Chaos.spawnLevel = I.displayLevel(state.area and state.area.level)
	local ok, monster = pcall(Game.createMonster, name, P(pos), true, false)
	pendingRename = nil
	Chaos.spawnLevel = nil
	if not ok then
		log("could not create " .. tostring(name) .. ": " .. tostring(monster))
		return nil
	end
	if not monster then
		return nil
	end
	if tier and tier ~= "normal" and ChaosApplyTier then
		ChaosApplyTier(monster, tier)
	end
	scaleMonster(monster, scale, true)
	info.scale = scale
	info.typeName = name -- its attack list for the clash (O410)
	info.side = info.side or state.factionKey
	info.areaLevel = state.area and state.area.level -- monster_damage.lua: an invader counts at least at this level
	registerInvader(monster, info)
	return monster
end

-- O817: the players near the area (minLevel and up) who make the waves and the boss bigger; a tester bot is not one (its hits
-- on an invader are cancelled, O650: counted, it would only make the fight harder for the players)
local function playersNear(area)
	local radius = (C().players or {}).radius or 30
	local minLevel = C().minLevel or 0
	local n = 0
	for _, p in ipairs(Game.getPlayers()) do
		if p:getLevel() >= minLevel and not (Chaos.isTester and Chaos.isTester(p)) and I.inArea(p:getPosition(), area, radius) then
			n = n + 1
		end
	end
	return n
end
V.playersNear = playersNear

local function countPlayers(area)
	return math.max(1, playersNear(area))
end

-- O393: the players online who count for the gate and the level (minLevel and up, no tester bots)
local function onlineLevels()
	local minLevel = C().minLevel or 0
	local out = {}
	for _, p in ipairs(Game.getPlayers()) do
		local lv = p:getLevel()
		local tester = Chaos.isTester and Chaos.isTester(p)
		if lv >= minLevel and not tester then
			out[#out + 1] = lv
		end
	end
	return out
end
V.onlineLevels = onlineLevels

-- O393: a Discord row (discord.lua, kind city_invasion), when that module is loaded; phase start | win | lost
local function discord(phase, extra)
	if ChaosDiscord and ChaosDiscord.queue and ChaosDiscordCore and ChaosDiscordCore.cityInvasion and ChaosDiscordConfig then
		pcall(function()
			ChaosDiscord.queue(ChaosDiscordCore.cityInvasion(ChaosDiscordConfig, phase, {area = state.areaName,
				faction = state.sides and (state.sides[1].name .. " and " .. state.sides[2].name) or state.factionName, level = state.area and state.area.level, waves = state.waves,
				minutes = C().timeLimitMinutes or 20, occupation = (C().occupation or {}).minutes or 30,
				secs = state.startedAt and (now() - state.startedAt), names = extra and extra.names,
				defenders = extra and extra.defenders}))
		end)
	end
end

-- the hordes of this invasion: {{key, name, color, edges}}; one horde, or two in a clash (O410)
local function hordes()
	local c = C()
	if state.sides and #state.sides > 1 then
		return state.sides
	end
	local f = c.factions[state.factionKey]
	return {{key = state.factionKey, name = f and f.name, color = f and f.color}}
end

-- a warlord fell or left: its side has none any more; bossAlive while any warlord stands
local function bossFell(id)
	local side = state.bossIds and state.bossIds[id]
	if not side then
		if id ~= nil and id == state.bossId and state.bossAlive then
			state.bossAlive, state.bossHp = false, 0
			return true
		end
		return false
	end
	state.bossIds[id] = nil
	local sb = state.sideBoss and state.sideBoss[side]
	if sb then
		sb.alive, sb.hp = false, 0
	end
	state.bossAlive = next(state.bossIds) ~= nil
	if not state.bossAlive then
		state.bossHp = 0
	end
	return true
end

local function spawnWave(i)
	local c = C()
	local area = state.area
	local players = countPlayers(area)
	local list = hordes()
	local clash = #list > 1
	local share = clash and ((c.clash or {}).sideShare or 0.6) or nil
	state.wave = i
	state.waveAt = now()
	state.waveAlive = 0
	local spawned = 0
	local bosses = {}
	for h, side in ipairs(list) do
		local faction = c.factions[side.key]
		local plan = I.planWave(c, area, faction, i, players, math.random, share)
		local points = spawnPoints(area, #plan.packs * 3 + 6, I.lcg(state.startedAt + i * 31 + (h - 1) * 7919), side.edges)
		if #points == 0 then
			log("wave " .. i .. ": no valid spawn tile on the border of " .. area.key .. " for " .. tostring(side.key))
		else
			for k, pack in ipairs(plan.packs) do
				local p = points[(k - 1) % #points + 1]
				for _, m in ipairs(pack.monsters) do
					if spawnOne(m.name, p, m.tier, m.scale, {wave = i, side = side.key}) then
						spawned = spawned + 1
					end
				end
				P(p):sendMagicEffect(CONST_ME_TELEPORT)
			end
		end
		if i == state.waves then
			bosses[#bosses + 1] = {side = side, plan = I.planBoss(c, area, faction, players), at = points[1]}
		end
	end
	state.waveSize = math.max(1, spawned)
	state.planned = (state.planned or 0) + spawned
	if i == state.waves then
		state.bossIds = state.bossIds or {}
		state.sideBoss = state.sideBoss or {}
		local names = {}
		for _, b in ipairs(bosses) do
			local boss = b.plan
			if boss then
				local bp = b.at or state.target
				local monster = spawnOne(boss.name, bp, boss.tier, {hp = 1, dmg = boss.dmg, xp = boss.xp},
					{wave = i, boss = true, side = b.side.key}, boss.rename)
				if monster then
					local bossHealth = Chaos.scaleHealth(boss.health, state.area and state.area.level) -- O686 phase 3: x H at the area level
					monster:setMaxHealth(bossHealth)
					monster:setHealth(bossHealth)
					local id = monster:getId()
					state.bossIds[id] = b.side.key
					state.sideBoss[b.side.key] = {name = monster:getName(), hp = 100, alive = true, id = id}
					if not state.bossId then -- the first horde's warlord names the rewards (unique drop lists name types)
						state.bossId = id
						state.bossName = monster:getName()
						-- its type ("Orc Warlord" behind "Warchief Grashnak")
						state.bossType = Chaos.monsterTypeName and Chaos.monsterTypeName(monster) or boss.name
					end
					state.bossAlive = true
					state.bossHp = 100
					state.planned = state.planned + 1
					names[#names + 1] = monster:getName()
				else
					log("boss " .. boss.name .. " could not be created")
				end
			end
		end
		if #names == 1 then
			announce(ChaosI18n.msg("Wave %d of %d: %s leads the last assault on %s!", i, state.waves, names[1],
				state.areaName))
		elseif #names > 1 then
			announce(ChaosI18n.msg("Wave %d of %d: %s and %s lead the last assault on %s!", i, state.waves, names[1],
				names[2], state.areaName))
		end
		state.bossSpawned = true
	end
	if i < state.waves or not state.bossAlive then
		announce(ChaosI18n.msg("Wave %d of %d: %d %s reach %s!", i, state.waves, spawned,
			spawned == 1 and "invader" or "invaders", state.areaName))
	end
end

-- ======================================================================== movement
local DIRS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {-1, 1}, {1, 1}, {-1, -1}, {1, -1}} -- engine Direction order

local function stepTo(monster, pos)
	local tile = Tile(pos)
	if not tile then
		return false
	end
	if tile:hasFlag(TILESTATE_PROTECTIONZONE) or tile:getHouse() then
		return false
	end
	local ok, ret = pcall(function() return monster:move(tile, 0) end)
	return ok and (ret == 0 or ret == RETURNVALUE_NOERROR)
end

local function greedyStep(monster, from, target)
	local best = {}
	for _, d in ipairs(DIRS) do
		local p = {x = from.x + d[1], y = from.y + d[2], z = from.z}
		local dist = math.max(math.abs(p.x - target.x), math.abs(p.y - target.y)) + (math.abs(p.x - target.x) + math.abs(p.y - target.y)) * 0.01
		best[#best + 1] = {p = p, d = dist}
	end
	table.sort(best, function(a, b) return a.d < b.d end)
	local here = math.max(math.abs(from.x - target.x), math.abs(from.y - target.y))
	for i = 1, 3 do
		if best[i].d < here + 0.5 and stepTo(monster, Position(best[i].p.x, best[i].p.y, best[i].p.z)) then
			return true
		end
	end
	return false
end

local function moveInvader(id, info, t, target, radius)
	local monster = Monster(id)
	if not monster then
		return
	end
	if info.occupier then
		return
	end
	if monster:getTarget() then
		info.path, info.stuckSince = nil, nil
		return
	end
	if t < (info.nextStep or 0) then
		return
	end
	local pos = monster:getPosition()
	if pos.z ~= target.z then
		return
	end
	-- O410: an invader paired with one of the other horde walks to it (the clash loop hits once it is in reach)
	local foe = info.foe and V.invaders[info.foe] and Monster(info.foe)
	if foe then
		local fp = foe:getPosition()
		if fp.z == pos.z and math.max(math.abs(fp.x - pos.x), math.abs(fp.y - pos.y)) > (info.foeReach or 1) then
			info.nextStep = t + math.max(C().moveMs or 400, math.floor(150000 / math.max(50, monster:getSpeed())))
			info.path = nil
			if greedyStep(monster, pos, fp) then
				info.stuckSince = nil
			end
		end
		return
	end
	info.foe = nil
	if math.max(math.abs(pos.x - target.x), math.abs(pos.y - target.y)) <= radius then
		return
	end
	local speed = math.max(50, monster:getSpeed())
	info.nextStep = t + math.max(C().moveMs or 400, math.floor(150000 / speed))
	if not info.path or #info.path == 0 or (info.steps or 0) >= 12 then
		local ok, path = pcall(function() return monster:getPathTo(P(target), 0, radius, true, false, 0) end)
		info.path = ok and type(path) == "table" and path or nil
		info.steps = 0
	end
	local moved = false
	if info.path and #info.path > 0 then
		local d = DIRS[table.remove(info.path, 1) + 1]
		if d then
			moved = stepTo(monster, Position(pos.x + d[1], pos.y + d[2], pos.z))
		end
		info.steps = (info.steps or 0) + 1
		if not moved then
			info.path = nil
		end
	end
	if not moved then
		moved = greedyStep(monster, pos, target)
	end
	info.stuck = moved and 0 or (info.stuck or 0) + 1
	-- since when it has not moved (I.sweep calls a long-stuck invader back)
	if moved then
		info.stuckSince = nil
	elseif not info.stuckSince then
		info.stuckSince = now()
	end
end

local function moveLoop(token)
	if state.token ~= token or state.phase ~= "running" then
		return
	end
	local t = os.mtime and os.mtime() or now() * 1000
	local target = state.target
	local radius = (C().breach or {}).radius or 2
	for id, info in pairs(V.invaders) do
		moveInvader(id, info, t, target, radius)
	end
	addEvent(moveLoop, C().moveMs or 400, token)
end

-- ======================================================================== the clash (O410)
-- Two hordes fight each other. The engine's monsters never target monsters, so this loop pairs them
-- (I.clashPairs), turns each to its foe, shows the faction's hit (and missile when ranged) and takes the health with
-- Creature:addHealth (no attacker: no player gains experience or loot from it, the damage maps stay the players').
V.attackCache = V.attackCache or {} -- monster type name -> {{melee, min, max, range}}

local function attacksOf(name)
	local cached = V.attackCache[name]
	if cached then
		return cached
	end
	local list = {}
	local ok, mt = pcall(MonsterType, name)
	if ok and mt and mt.getAttackList then
		local okA, attacks = pcall(function() return mt:getAttackList() end)
		for _, a in ipairs(okA and attacks or {}) do
			list[#list + 1] = {melee = a.isMelee == 1 or a.isMelee == true, min = a.minCombatValue, max = a.maxCombatValue,
				range = a.range}
		end
	end
	V.attackCache[name] = list
	return list
end

local function constant(name, fallback)
	local v = type(name) == "string" and rawget(_G, name)
	return type(v) == "number" and v or fallback
end

local function clashHit(id, info, foeId, dist, cl)
	local m, foe, foeInfo = Monster(id), Monster(foeId), V.invaders[foeId]
	if not m or not foe or not foeInfo then
		return
	end
	local attack = I.clashAttack(attacksOf(info.typeName or m:getName()), dist)
	info.foeReach = 1
	if not attack and dist > 1 then
		return -- nothing reaches: walk closer (moveInvader)
	end
	if attack and not attack.melee then
		info.foeReach = math.max(1, math.min(tonumber(attack.range) or 1, cl.radius or 6))
	end
	local health = foe:getHealth()
	local dmg = I.clashDamage({attack = attack, dist = dist, dmg = info.scale and info.scale.dmg or 1, hp = m:getMaxHealth(),
		foeHealth = health, foeMax = foe:getMaxHealth(), foeBoss = foeInfo.boss}, cl, math.random)
	local from, to = m:getPosition(), foe:getPosition()
	pcall(function() m:setDirection(I.facing(from, to)) end)
	local f = C().factions[info.side] or {}
	if dist > 1 then
		from:sendDistanceEffect(to, constant(f.clashShot, CONST_ANI_SMALLSTONE))
	end
	to:sendMagicEffect(constant(f.clashHit, CONST_ME_DRAWBLOOD))
	if dmg <= 0 then
		return
	end
	if dmg >= health and not foeInfo.lastHitAt and foe.setDropLoot then
		pcall(function() foe:setDropLoot(false) end) -- no player touched it: no loot pile for nobody
	end
	foeInfo.clashDamage = (foeInfo.clashDamage or 0) + math.min(dmg, health)
	pcall(function() foe:addHealth("physical", -dmg) end) -- O682: (damage type, amount); the one-argument call did nothing
end

local function clashLoop(token)
	if state.token ~= token or state.phase ~= "running" or not state.sides then
		return
	end
	local cl = C().clash or {}
	local units = {}
	for id, info in pairs(V.invaders) do
		local m = not info.occupier and Monster(id)
		if m then
			local p = m:getPosition()
			local okT, target = pcall(function() return m:getTarget() end)
			units[#units + 1] = {id = id, side = info.side, x = p.x, y = p.y, z = p.z, busy = okT and target ~= nil}
		end
	end
	local paired = I.clashPairs(units, cl)
	for id, info in pairs(V.invaders) do
		local pr = paired[id]
		info.foe = pr and pr.foe or nil
		if pr then
			info.stuckSince = nil
			pcall(clashHit, id, info, pr.foe, pr.dist, cl)
		end
	end
	addEvent(clashLoop, cl.thinkMs or 1000, token)
end

-- ======================================================================== the fight
local function invadersAtTarget()
	local radius = (C().breach or {}).radius or 2
	local n, boss = 0, false
	for id, info in pairs(V.invaders) do
		local m = Monster(id)
		if m then
			local p = m:getPosition()
			if p.z == state.target.z and math.max(math.abs(p.x - state.target.x), math.abs(p.y - state.target.y)) <= radius then
				if info.boss then
					boss = true
				else
					n = n + 1
				end
			end
		end
	end
	return n, boss
end

local function cleanupInvaders()
	for id in pairs(V.invaders) do
		local m = Monster(id)
		if m then
			m:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
			m:remove()
		end
	end
	V.invaders = {}
end

local giveRewards, occupy, finish, clashSettle

-- the breach meter over the target point for the players near it (tilebars.lua, client game_tileoverlays)
local function breachBar(on)
	if not (ChaosTileBars and ChaosTileBars.set) then
		return
	end
	if not on then
		ChaosTileBars.remove("inv:breach")
	elseif Chaos.tileBarsConfig and Chaos.tileBarsConfig.invasion and state.target then
		ChaosTileBars.set("inv:breach", {pos = {x = state.target.x, y = state.target.y, z = state.target.z},
			label = "Breach", progress = state.breach / 100, color = "#d0453a"})
	end
end

-- a free tile near the target for an invader called back (stragglers.recallRadius rings)
local function recallSpot()
	local r = (C().stragglers or {}).recallRadius or {2, 6}
	local t = state.target
	for ring = r[1], r[2] do
		local start = math.random(0, 8 * ring - 1)
		local ringTiles = {}
		for dx = -ring, ring do
			for dy = -ring, ring do
				if math.max(math.abs(dx), math.abs(dy)) == ring then
					ringTiles[#ringTiles + 1] = {x = t.x + dx, y = t.y + dy, z = t.z}
				end
			end
		end
		for k = 0, #ringTiles - 1 do
			local p = ringTiles[(start + k) % #ringTiles + 1]
			if V.tileOk(P(p), state.area) then
				return P(p)
			end
		end
	end
	return nil
end

-- the counters follow the invaders that can still be fought (I.sweep): one that left the world without dying (removed
-- by another script, a despawn) or became a summon leaves the count; one on another floor, far outside the area or
-- stuck out of reach is called back near the target. Beta 2026-10-20: "10 left" with none in sight, no victory.
local function reconcileInvaders()
	local res = I.sweep(V.invaders, function(id)
		local m = Monster(id)
		if not m then
			return nil
		end
		local okM, master = pcall(function() return m:getMaster() end)
		local okT, target = pcall(function() return m:getTarget() end)
		local pos = m:getPosition()
		return {pos = {x = pos.x, y = pos.y, z = pos.z}, master = okM and master ~= nil or false,
			target = okT and target ~= nil or false}
	end, {now = now(), wave = state.wave, target = state.target, area = state.area}, C().stragglers)
	for _, id in ipairs(res.gone) do
		local info = V.invaders[id]
		V.invaders[id] = nil
		state.gone = (state.gone or 0) + 1
		if info and info.boss then
			bossFell(id)
		end
	end
	for _, id in ipairs(res.strays) do
		local m, info = Monster(id), V.invaders[id]
		local spot = m and recallSpot()
		if spot and pcall(function() m:teleportTo(spot, false) end) then
			spot:sendMagicEffect(CONST_ME_TELEPORT)
			info.stuckSince, info.path = nil, nil
		elseif m then
			-- nowhere to put it: out of the count rather than holding the event open
			V.invaders[id] = nil
			state.gone = (state.gone or 0) + 1
			res.alive = res.alive - 1
			if info.wave and info.wave == state.wave then
				res.waveAlive = res.waveAlive - 1
			end
			if info.boss then
				bossFell(id)
			end
			m:remove()
		end
	end
	state.alive, state.waveAlive = math.max(0, res.alive), math.max(0, res.waveAlive)
end

local function tick(token)
	if state.token ~= token then
		return
	end
	local t = now()
	if state.phase == "running" then
		reconcileInvaders()
		local n, boss = invadersAtTarget()
		local before = state.breach
		state.breach = I.breachStep(state.breach, n, boss, 1, C().breach)
		if before < 50 and state.breach >= 50 then
			announce(ChaosI18n.msg("The defences of %s are crumbling: the breach is at 50%%!", state.areaName))
		elseif before < 80 and state.breach >= 80 then
			announce(ChaosI18n.msg("%s is about to fall: the breach is at 80%%!", state.areaName))
		end
		breachBar(true)
		-- the warlords' health; the HUD's main line shows the first one still standing (O410: one per horde)
		local shown = false
		for _, side in ipairs(hordes()) do
			local sb = (state.sideBoss or {})[side.key]
			local b = sb and sb.alive and Monster(sb.id)
			if b then
				sb.hp = math.floor(b:getHealth() * 100 / math.max(1, b:getMaxHealth()))
				if not shown then
					shown = true
					state.bossHp, state.bossHudName = sb.hp, sb.name
				end
			end
		end
		state.sideAlive = I.sideCounts(V.invaders)
		if I.nextWaveDue(state, t, C().waves) then
			spawnWave(state.wave + 1)
		end
		if state.bossSpawned and not state.bossAlive and not state.bossDownAt then
			state.bossDownAt = t
			if (state.alive or 0) > 0 then
				announce(ChaosI18n.msg("The horde of %s breaks: the last %d invaders flee in %d seconds.", state.areaName,
					state.alive, (C().rout or {}).seconds or 90))
			end
		end
		local result = I.outcome(state, t, C().rout)
		if result then
			finish(result)
			return
		end
	elseif state.phase == "occupied" then
		local occ = state.occupation
		local alive = 0
		for id in pairs(V.invaders) do
			local m = Monster(id)
			local okM, master = pcall(function() return m and m:getMaster() end)
			if m and not (okM and master) then
				alive = alive + 1
			else
				V.invaders[id] = nil -- gone, or a summon now: not an occupier any more
			end
		end
		occ.alive = alive
		local over = I.occupationOver(occ, t, alive)
		if over then
			V.endOccupation(over)
			return
		end
	else
		return
	end
	-- O393: time present while acting (I.presenceTick counts a defender only when they acted lately: anti-AFK)
	local contrib = state.phase == "running" and state.contrib or state.libContrib
	if contrib then
		local w = C().contribution or {}
		for guid, e in pairs(contrib) do
			local p = Player(e.name)
			if p and p:getGuid() == guid then
				I.presenceTick(contrib, guid, t, I.inArea(p:getPosition(), state.area, w.presenceMargin or 10), w, 1)
			end
		end
	end
	if t >= (state.nextHud or 0) then
		state.nextHud = t + (C().hudSeconds or 2)
		V.broadcastHud()
	end
	addEvent(tick, 1000, token)
end

-- rivalKey (O410): a faction key for a second horde, "clash" for any (I.pickRival), "none" for none; nil rolls
-- clash.chance by the start time (I.rival)
function V.start(areaKey, factionKey, rivalKey)
	if state.phase ~= "idle" then
		return false, "an invasion is running (" .. tostring(state.areaName) .. ", " .. state.phase .. ")"
	end
	local c = V.cfg()
	local area = areaKey and areaKey ~= "random" and I.areaByKey(c, areaKey)
	if areaKey and areaKey ~= "random" and not area then
		return false, "unknown area " .. tostring(areaKey)
	end
	local ak, fk = I.resolve(c, now(), area and area.key or "random", factionKey)
	if not ak then
		return false, "no area / faction configured"
	end
	area = I.areaByKey(c, ak)
	local faction = c.factions[fk]
	local rk
	if rivalKey == "clash" then
		rk = I.pickRival(c, now(), ak, fk)
	elseif rivalKey and rivalKey ~= "none" then
		if not c.factions[rivalKey] or rivalKey == fk then
			return false, "unknown or same rival faction " .. tostring(rivalKey)
		end
		rk = rivalKey
	elseif rivalKey == nil then
		rk = I.rival(c, now(), ak, fk)
	end
	local rival = rk and c.factions[rk]
	-- O393: fought at the area level pulled towards the players online (a copy: the config keeps its own level)
	do
		local copy = {}
		for k, v in pairs(area) do
			copy[k] = v
		end
		copy.baseLevel = area.level
		copy.level = I.effectiveLevel(area.level, onlineLevels(), (c.scaling or {}).online)
		area = copy
	end
	if ChaosWorldEvents and ChaosWorldEvents.stopIn then
		ChaosWorldEvents.stopIn(area.key) -- no world event where the horde arrives
	end
	local target = resolveTarget(area)
	if not target then
		return false, "the target of " .. area.key .. " has no valid tile (see /invasion check " .. area.key .. ")"
	end
	cleanupInvaders()
	local t = now()
	state.token = state.token + 1
	for k in pairs(state) do
		if k ~= "token" then
			state[k] = nil
		end
	end
	state.phase = "running"
	state.area = area
	state.areaKey = area.key
	state.areaName = area.name
	state.factionKey = fk
	state.factionName = faction.name
	state.factionColor = faction.color
	state.targetName = area.targetName or "the target"
	state.target = target
	state.startedAt = t
	state.firstWaveAt = t + (c.firstWaveSeconds or 30)
	state.endsAt = t + (c.timeLimitMinutes or 20) * 60
	state.wave = 0
	state.waves = math.max(1, (c.waves or {}).count or 5)
	state.alive = 0
	state.slain = 0
	state.planned = 0
	state.breach = 0
	state.contrib = {}
	state.mc = {}
	if rival then
		-- O410: two hordes from opposite edges (I.clashEdges); the first one names the invasion
		local ea, eb = I.clashEdges(area.edges)
		state.rivalKey = rk
		state.sides = {{key = fk, name = faction.name, color = faction.color, edges = ea},
			{key = rk, name = rival.name, color = rival.color, edges = eb}}
		state.sideAlive, state.sideBoss, state.clashKills = {}, {}, 0
		announce(ChaosI18n.msg("CLASH! The %s and the %s both march on %s and fight each other on the way! Defend %s: %d waves in %d minutes, each horde led by its warlord.",
			faction.name, rival.name, area.name, state.targetName, state.waves, c.timeLimitMinutes or 20))
	else
		announce(ChaosI18n.msg("INVASION! The %s attacks %s! Defend %s: %d waves in %d minutes, the last one led by their warlord.",
			faction.name, area.name, state.targetName, state.waves, c.timeLimitMinutes or 20))
	end
	announce(ChaosI18n.msg("Every defender is rewarded by their part: damage, healing, kills and time in the fight. Stand idle and you earn nothing."), false)
	if area.level ~= area.baseLevel then
		log(string.format("%s fought at level %d (area level %d, players online)", area.key, area.level, area.baseLevel))
	end
	discord("start")
	addEvent(tick, 1000, state.token)
	addEvent(moveLoop, c.moveMs or 400, state.token)
	if state.sides then
		addEvent(clashLoop, (c.clash or {}).thinkMs or 1000, state.token)
	end
	V.broadcastHud()
	return true
end

-- victory / defeat
finish = function(result)
	local c = C()
	local token = state.token
	breachBar(false)
	if result == "win" then
		state.phase = "ending"
		local fled = state.alive or 0
		local list = giveRewards(1, state.contrib, false)
		local names = {}
		for i = 1, math.min(3, #list) do
			names[#names + 1] = string.format("%s (%d%%)", list[i].name, math.floor(list[i].share * 100 + 0.5))
		end
		if state.sides then
			announce(ChaosI18n.msg("VICTORY! %s held: the %s and the %s are broken in %s. Top defenders: %s.", state.areaName,
				state.sides[1].name, state.sides[2].name, I.clock(now() - state.startedAt),
				#names > 0 and table.concat(names, ", ") or "nobody"))
			if (state.clashKills or 0) > 0 then
				announce(ChaosI18n.msg("The two hordes slew %d of each other.", state.clashKills), false)
			end
		else
			announce(ChaosI18n.msg("VICTORY! %s held: the %s is broken in %s. Top defenders: %s.", state.areaName,
				state.factionName, I.clock(now() - state.startedAt), #names > 0 and table.concat(names, ", ") or "nobody"))
		end
		V.lastEndAt = now()
		local top = {}
		for i = 1, math.min(5, #list) do
			top[i] = list[i].name
		end
		discord("win", {names = top, defenders = #list})
		if fled > 0 then
			announce(ChaosI18n.msg("The last %d invaders flee from %s.", fled, state.areaName))
		end
		V.startBuff(state.area)
		state.result = "win"
		-- the final numbers first: the HUD refreshes every hudSeconds and the last kills (the warlord's above all) came
		-- after its last refresh, so it ended on the warlord at 100% and shares far from the rewarded ones (V35, seen in
		-- a client 2026-11-27: the HUD said 58% / 42%, the rewards 27% / 73%)
		V.broadcastHud()
		sendAll("end", {result = "win", text = ChaosI18n.msg("%s held!", state.areaName)})
		cleanupInvaders()
		addEvent(function(tk)
			if state.token == tk then
				state.phase = "idle"
				sendAll("hide", {})
			end
		end, 20000, token)
		return
	end
	state.result = result
	V.lastEndAt = now()
	clashSettle()
	discord("lost")
	V.broadcastHud() -- the final numbers before the end line (V35)
	sendAll("end", {result = result, text = result == "breach" and ChaosI18n.msg("%s has fallen!", state.areaName)
		or ChaosI18n.msg("Time is up: %s is overrun!", state.areaName)})
	announce(ChaosI18n.msg("DEFEAT! %s %s. The %s occupies it for %d minutes: slay the occupiers to free it.",
		state.areaName, result == "breach" and "has fallen" or "could not be held in time", state.factionName,
		(c.occupation or {}).minutes or 30))
	occupy()
end

-- the invaders stay: survivors stop pushing and toughen up, a garrison joins them at the target
-- O410: a lost clash: the horde with more invaders left holds the area (ties: the first one), the other one flees
clashSettle = function()
	if not state.sides then
		return
	end
	local counts = I.sideCounts(V.invaders)
	local win = state.sides[1]
	for _, s in ipairs(state.sides) do
		if (counts[s.key] or 0) > (counts[win.key] or 0) then
			win = s
		end
	end
	local lose = state.sides[1] == win and state.sides[2] or state.sides[1]
	for id, info in pairs(V.invaders) do
		if info.side ~= win.key then
			local m = Monster(id)
			if m then
				m:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
				m:remove()
			end
			V.invaders[id] = nil
			if state.bossIds then
				state.bossIds[id] = nil
			end
		end
	end
	state.factionKey, state.factionName, state.factionColor = win.key, win.name, win.color
	state.sides = nil
	announce(ChaosI18n.msg("The %s drives the %s off and holds %s.", win.name, lose.name, state.areaName))
end

occupy = function()
	local c = C()
	local o = c.occupation or {}
	clashSettle()
	state.phase = "occupied"
	state.occupation = {endsAt = now() + (o.minutes or 30) * 60, alive = 0}
	state.libContrib = {}
	for id, info in pairs(V.invaders) do
		local m = Monster(id)
		if m then
			info.occupier = true
			scaleMonster(m, {hp = o.hpMult or 1.5})
		end
	end
	local faction = c.factions[state.factionKey]
	local roster = I.roster(faction, state.area.level, c.scaling)
	local spots = {}
	for r = 1, 4 do
		for dx = -r, r do
			for dy = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					local p = {x = state.target.x + dx, y = state.target.y + dy, z = state.target.z}
					if V.tileOk(P(p), state.area) then
						spots[#spots + 1] = p
					end
				end
			end
		end
	end
	local weights = o.garrisonTiers or {rare = 70, legendary = 30}
	for k = 1, math.min(o.garrison or 6, #spots) do
		local m = roster[math.random(#roster)]
		local tier = math.random(100) <= (weights.legendary or 0) and "legendary" or "rare"
		local sc = I.scale(m.level, state.area.level, c.scaling)
		local mon = spawnOne(m.name, spots[k], tier, sc, {occupier = true})
		if mon then
			scaleMonster(mon, {hp = o.hpMult or 1.5})
		end
	end
	local alive = 0
	for id in pairs(V.invaders) do
		if Monster(id) then
			alive = alive + 1
		end
	end
	state.occupation.alive = alive
	addEvent(tick, 1000, state.token) -- finish() ended the running tick
	if ChaosAchievements then -- guarded: achievements.lua
		for guid, e in pairs(state.contrib or {}) do
			ChaosAchievements.progress({guid = guid, name = e.name}, "invasion_fought", 1)
		end
	end
	V.broadcastHud()
end

function V.endOccupation(how)
	local token = state.token
	if how == "liberated" then
		local list = giveRewards((C().rewards or {}).liberationMult or 0.25, state.libContrib or {}, true)
		announce(ChaosI18n.msg("%s is liberated! The last occupier is slain (%d defender%s rewarded).", state.areaName, #list,
			#list == 1 and "" or "s"))
		sendAll("end", {result = "liberated", text = ChaosI18n.msg("%s is free again!", state.areaName)})
	else
		announce(ChaosI18n.msg("The %s withdraws from %s.", state.factionName, state.areaName))
		sendAll("end", {result = "withdrawn", text = ChaosI18n.msg("The occupiers leave %s.", state.areaName)})
	end
	cleanupInvaders()
	state.phase = "ending"
	addEvent(function(tk)
		if state.token == tk then
			state.phase = "idle"
			sendAll("hide", {})
		end
	end, 15000, token)
end

function V.stop()
	if state.phase == "idle" then
		return false
	end
	state.token = state.token + 1
	cleanupInvaders()
	breachBar(false)
	state.phase = "idle"
	sendAll("hide", {})
	announce(ChaosI18n.msg("The invasion of %s was called off.", tostring(state.areaName)))
	return true
end

function V.isOccupied(areaKey)
	return state.phase == "occupied" and (areaKey == nil or state.areaKey == areaKey)
end

-- the base ShopModule (install step occupiedprices) asks this for the NPC at pos: buy / sell price factor
function V.npcPriceFactor(pos, kind)
	if state.phase ~= "occupied" then
		return 1
	end
	return I.priceFactor(C().occupation, state.area, pos, kind)
end

function V.npcPrice(price, pos, kind)
	return I.scalePrice(price, V.npcPriceFactor(pos, kind))
end

-- ======================================================================== rewards
local function giveStack(player, id, count)
	local added = Chaos.giveItem(player, id, count)
	local rest = count - added
	if rest > 0 then
		local inbox = player:getInbox()
		while inbox and rest > 0 do
			local n = math.min(rest, 100)
			inbox:addItem(id, n, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
			rest = rest - n
		end
		return true
	end
	return false
end

local function giveEx(player, item)
	if ChaosIdentify and ChaosIdentify.given then ChaosIdentify.given(player, item) end -- O1204: the first one is explained
	if player:addItemEx(item, false) ~= RETURNVALUE_NOERROR then
		local inbox = player:getInbox()
		if inbox then
			inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		end
		return true
	end
	return false
end

local function itemName(id)
	local it = ItemType(id)
	return it and it:getName() or tostring(id)
end

-- a unique through the Chaos loot layer: its own roll for the boss first, else any unique (not boss-only, not
-- blocked for the player's season) up to the area level + levelSlack
local function pickUnique(player, r)
	local L = ChaosLoot
	if not L then
		return nil
	end
	local level = r.areaLevel or 1
	local itemFind = L.itemFindMult and L.itemFindMult(player) or 1
	local bossType = r.bossType or r.bossName
	if L.rollUniques and bossType then
		local hits = L.rollUniques("boss", bossType, level, itemFind * 20, nil, player)
		if hits[1] then
			return hits[1]
		end
	end
	local cands = {}
	local slack = (C().rewards or {}).uniqueLevelSlack or 20
	for _, e in ipairs(L.uniqueList and L.uniqueList() or {}) do
		local blocked = e.season and ChaosSeason and ChaosSeason.uniqueBlocked and ChaosSeason.uniqueBlocked(e.season, player)
		if not e.bossOnly and not blocked and (tonumber(e.level) or 0) <= level + slack then
			cands[#cands + 1] = e
		end
	end
	return cands[1] and cands[math.random(#cands)] or nil
end

function V.deliver(player, r)
	local inboxUsed = false
	-- Conquest Tokens (conquest.lua) by the share of the defence
	if ChaosConquest and ChaosConquest.reward then
		pcall(ChaosConquest.reward, player, "invasion", {share = r.share}, tostring(r.areaName or ""))
	end
	if ChaosRealmWar and ChaosRealmWar.onSource then -- O864 Realm War (a no-op while it is off)
		pcall(ChaosRealmWar.onSource, player, "invasion", r.share)
	end
	if r.bank and r.bank > 0 then
		player:setBankBalance(player:getBankBalance() + r.bank)
	end
	local parts = {}
	for _, it in ipairs(r.items) do
		inboxUsed = giveStack(player, it.id, it.count) or inboxUsed
		parts[#parts + 1] = it.count .. "x " .. itemName(it.id)
	end
	if r.unique then
		local e = pickUnique(player, r)
		local item = e and Game.createItem(e.id, 1)
		if item then
			if ChaosMakeUnique then
				local makeUnique = ChaosDropUnique or ChaosMakeUnique -- O1176: a drop comes unidentified
				makeUnique(item)
			end
			inboxUsed = giveEx(player, item) or inboxUsed
			if ChaosUniqueIntro then -- O467
				pcall(ChaosUniqueIntro.found, player)
			end
			parts[#parts + 1] = Chaos.t(player, "the unique %s", tostring(e.name))
			announce(ChaosI18n.msg("%s received the unique %s for defending %s!", player:getName(), tostring(e.name), tostring(r.areaName)), false)
		end
	end
	local text = Chaos.t(player, r.liberation and "Liberation reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s"
		or "Invasion reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s",
		r.rank, math.floor(r.share * 100 + 0.5), r.bank or 0,
		#parts > 0 and ", " or "", table.concat(parts, ", "),
		inboxUsed and Chaos.t(player, " Your backpack was full: the rest is in your inbox.") or "")
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, text)
	toast(player, text)
	player:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW)
end

giveRewards = function(mult, contrib, liberation)
	local c = C()
	local excluded = {}
	if not (c.rewards or {}).mcReward then
		for guid in pairs(state.mc or {}) do
			excluded[guid] = true
		end
	end
	-- players below minLevel get nothing
	local unit = state.unit or 0
	local totalHp = (state.unitSum or 0)
	local minPoints = totalHp * ((c.contribution or {}).minPercent or 0) / 100
	local list = I.shares(contrib, c.contribution, unit, minPoints, excluded)
	local rewards = I.rewards(list, c.rewards or {}, state.area.level, mult, math.random)
	for _, r in ipairs(rewards) do
		r.areaLevel = state.area.level
		r.areaName = state.areaName
		r.bossName = state.bossName
		r.bossType = state.bossType
		r.liberation = liberation
		-- the horde this defender fought most: its foes' faction reputation (factions.lua F.onInvasion; O410)
		r.factionKey = I.mainSide(contrib[r.guid]) or state.factionKey
		local who = {guid = r.guid, name = r.name}
		if not liberation and ChaosLeaderboard and ChaosLeaderboard.record then -- weekly Defender board
			ChaosLeaderboard.record("defender", who, r.points, "add")
		end
		if ChaosAchievements then -- guarded: achievements.lua (another module)
			local e = contrib[r.guid] or {}
			if liberation then
				ChaosAchievements.progress(who, "invasion_liberated", 1)
			else
				ChaosAchievements.progress(who, "invasion_defended", 1)
				if r.rank == 1 then
					ChaosAchievements.progress(who, "invasion_top", 1)
				end
				if (e.boss or 0) > 0 then
					ChaosAchievements.progress(who, "invasion_boss", 1)
				end
			end
			if (e.kills or 0) > 0 then
				ChaosAchievements.progress(who, "invasion_kills", e.kills)
			end
		end
		local player = Player(r.name)
		if player and player:getGuid() == r.guid then
			V.deliver(player, r)
			if ChaosCharms and ChaosCharms.onSource then -- a charm drop (charms.lua)
				pcall(ChaosCharms.onSource, player, "invasion", {level = r.areaLevel, rank = r.rank})
			end
		else
			V.pending[r.guid] = V.pending[r.guid] or {}
			table.insert(V.pending[r.guid], r)
		end
	end
	-- the ones who fought but get nothing are told why
	local got = {}
	for _, s in ipairs(list) do
		got[s.guid] = true
	end
	for guid, e in pairs(contrib) do
		local player = Player(e.name)
		if player and player:getGuid() == guid and not got[guid] then
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, excluded[guid]
				and Chaos.t(player, "No invasion reward: another character from your connection was online during the fight.")
				or Chaos.t(player, "No invasion reward: your part in the defence was too small."))
		end
	end
	return list
end

-- ======================================================================== Victory buff
function V.startBuff(area)
	local v = C().victory or {}
	if (v.minutes or 0) <= 0 or (v.xp or 1) <= 1 then
		return
	end
	local t = now()
	V.buff = {endsAt = t + v.minutes * 60, xp = v.xp, scope = v.scope or "server", areaKey = area.key, name = area.name,
		area = area}
	local pct = math.floor((v.xp - 1) * 100 + 0.5)
	-- server-wide: an entry of the events calendar (events_schedule.lua applies its xp bonus, !events lists it)
	if V.buff.scope == "server" and ChaosEvents and ChaosEvents.dynamic then
		ChaosEvents.dynamic.invasionVictory = {id = "invasionVictory", name = "Victory of " .. area.name,
			description = string.format("+%d%% experience for everyone until %s.", pct, ChaosTimezone.date("%H:%M", V.buff.endsAt)),
			bonus = {xp = v.xp}, untilTime = V.buff.endsAt}
		V.buff.viaEvents = true
	end
	local where = "in " .. area.name
	announce(ChaosI18n.msg("Victory buff: +%d%% experience %s for %d minutes!", pct,
		V.buff.scope == "area" and ChaosI18n.msg(where) or "for everyone", v.minutes))
end

local xpCb = EventCallback
xpCb.onGainExperience = function(self, source, exp, rawExp)
	if not source or not source:isMonster() then
		return exp
	end
	local id = source:getId()
	local info = V.invaders[id]
	local scale = info and info.scale or V.recent[id]
	if scale and scale.xp and scale.xp ~= 1 then
		exp = math.floor(exp * scale.xp)
	end
	-- O410: the other horde wore it down: the players get the share of its health they took (at least minXpShare)
	local share = info and info.clashDamage and I.clashXpShare(info.clashDamage, source:getMaxHealth(), C().clash)
		or V.recentShare[id]
	if share and share < 1 then
		exp = math.floor(exp * share)
	end
	local b = V.buff
	if b and I.buffActive(b, now()) and not b.viaEvents then
		if b.scope ~= "area" or I.inArea(self:getPosition(), b.area) then
			exp = math.floor(exp * b.xp)
		end
	end
	return exp
end
xpCb:register()

-- ======================================================================== engine hooks
-- invaders are renamed before they are placed (the name the clients see first)
local spawnCb = EventCallback
spawnCb.onSpawn = function(self, position, startup, artificial)
	if pendingRename then
		self:rename(pendingRename)
		pendingRename = nil
	end
	return true
end
spawnCb:register()

local function creditPlayer(contrib, player, field, amount)
	if Chaos.isTester and Chaos.isTester(player) then
		return nil -- O650: a tester takes no share of an invasion's reward (the shares divide a pool among the players)
	end
	local guid = player:getGuid()
	local e = I.credit(contrib, guid, player:getName(), field, amount, now())
	if e and not e.mcChecked then
		e.mcChecked = true
		if Chaos.isMultiClient and Chaos.isMultiClient(player) then
			state.mc[guid] = true
		end
	end
	return e
end

V.creditPlayer = creditPlayer -- tests (O650)

local function activeContrib()
	if state.phase == "running" then
		return state.contrib
	elseif state.phase == "occupied" then
		return state.libContrib
	end
	return nil
end

-- What a person sees (the tester bots, `!tester invasion`, O650): the phase, the area and its target point, the invaders near the asker, whether
-- the asker is in the contribution book (false for a tester: creditPlayer), the hits of the bot that were cancelled, and the guide. Reads only.
function V.probe(player)
	local pos = player:getPosition()
	local at = {x = pos.x, y = pos.y, z = pos.z}
	local out = {phase = state.phase, running = state.phase == "running", level = player:getLevel(), pos = at,
		cancelled = ChaosTesters and ChaosTesters.worldCancelled and ChaosTesters.worldCancelled[player:getId()] or 0, credited = false}
	local contrib = activeContrib()
	if contrib and contrib[player:getGuid()] then
		out.credited = true
	end
	if state.phase == "idle" or not state.area then
		out.guide = I.guide({running = false})
		return out
	end
	local a = state.area
	local tgt = state.target
	out.area = {name = a.name, level = a.level, inArea = I.inArea(pos, a, 0)}
	out.players = playersNear(a) -- O817: real players at the event (no tester): the bots step back from a players' fight
	out.target = tgt and {x = tgt.x, y = tgt.y, z = tgt.z} or nil
	out.alive, out.wave, out.waves = state.alive, state.wave, state.waves
	local best, bd
	for id in pairs(V.invaders) do
		local m = Monster(id)
		if m then
			local mp = m:getPosition()
			if mp.z == pos.z then
				local d = math.max(math.abs(mp.x - pos.x), math.abs(mp.y - pos.y))
				if d <= 25 and (not bd or d < bd) then
					best, bd = {x = mp.x, y = mp.y, z = mp.z, name = m:getName(), hp = math.floor(m:getHealth() * 100 / math.max(1, m:getMaxHealth()))}, d
				end
			end
		end
	end
	out.invader = best
	out.guide = I.guide({running = state.phase == "running", pos = at, monster = best, target = out.target, reach = 5})
	return out
end

local health = CreatureEvent("ChaosInvasionHealth")
function health.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local contrib = activeContrib()
	if contrib and primaryType ~= COMBAT_HEALING and V.invaders[creature:getId()] then
		local dmg = math.abs(primaryDamage) + (secondaryType ~= COMBAT_HEALING and math.abs(secondaryDamage) or 0)
		dmg = math.min(dmg, creature:getHealth())
		local player = playerOf(attacker)
		if player and dmg > 0 then
			local info = V.invaders[creature:getId()]
			info.lastHitAt = now()
			local e = creditPlayer(contrib, player, "damage", dmg)
			if e and info.boss then
				e.boss = (e.boss or 0) + dmg
			end
			if e and info.side then -- O410: which horde each defender fought (the faction reputation of a clash)
				e.vs = e.vs or {}
				e.vs[info.side] = (e.vs[info.side] or 0) + dmg
			end
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
health:register()

local death = CreatureEvent("ChaosInvasionDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	local id = creature:getId()
	local info = V.invaders[id]
	if not info then
		return true
	end
	V.invaders[id] = nil
	V.recent[id] = info.scale
	V.recentShare[id] = I.clashXpShare(info.clashDamage, creature:getMaxHealth(), C().clash)
	addEvent(function(cid) V.recent[cid], V.recentShare[cid] = nil, nil end, 5000, id)
	state.alive = math.max(0, (state.alive or 0) - 1)
	if info.wave and info.wave == state.wave then
		state.waveAlive = math.max(0, (state.waveAlive or 0) - 1)
	end
	state.slain = (state.slain or 0) + 1
	local contrib = activeContrib()
	local byPlayer = false
	local credited = {}
	for _, cr in ipairs({killer, mostDamageKiller}) do
		local p = playerOf(cr)
		if p and not credited[p:getGuid()] then
			credited[p:getGuid()] = true
			byPlayer = true
			if contrib then
				creditPlayer(contrib, p, "kills", 1)
			end
		end
	end
	if not byPlayer and info.clashDamage then
		state.clashKills = (state.clashKills or 0) + 1 -- the other horde slew it (O410)
	end
	if info.boss then
		local sb = state.sideBoss and state.sideBoss[info.side]
		local name = sb and sb.name or state.bossName
		bossFell(id)
		local p = playerOf(mostDamageKiller) or playerOf(killer)
		announce(p and ChaosI18n.msg("%s is slain by %s!", tostring(name), p:getName()) or ChaosI18n.msg("%s is slain!", tostring(name)))
	end
	return true
end
death:register()

-- on players: the invaders' damage scaling, and healing done to other players inside the area
-- an invader's damage scale (nil: not an invader, or no scale)
local function invaderHitMult(attacker)
	local info = attacker and attacker:isMonster() and V.invaders[attacker:getId()]
	local m = info and info.scale and info.scale.dmg
	return (m and m ~= 1) and m or nil
end

local playerHit = CreatureEvent("ChaosInvasionPlayer")
function playerHit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if state.phase == "idle" or not attacker then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	if primaryType == COMBAT_HEALING then
		local contrib = activeContrib()
		local healer = playerOf(attacker)
		if contrib and healer and healer ~= creature and creature:isPlayer() and I.inArea(creature:getPosition(), state.area, 10) then
			local amount = math.min(math.abs(primaryDamage), creature:getMaxHealth() - creature:getHealth())
			if amount > 0 then
				creditPlayer(contrib, healer, "healing", amount)
			end
		end
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	-- a hit a mana shield took was scaled by the mana event already (manashield.lua): the rest is left as it is
	local mult = invaderHitMult(attacker)
	if mult and not (ChaosManaShield and ChaosManaShield.scaled(creature, attacker, "invasion")) then
		primaryDamage = math.floor(primaryDamage * mult)
		secondaryDamage = math.floor(secondaryDamage * mult)
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
playerHit:register()

-- the mana shield part of the hit (manashield.lua): the same scale
if not ChaosManaShield or not ChaosManaShield.provide then
	dofile("data/scripts/chaos/manashield_core.lua")
end
ChaosManaShield.provide("invasion", {
	hit = function(player, attacker, amount)
		local mult = state.phase ~= "idle" and invaderHitMult(attacker)
		return mult and math.floor(amount * mult) or nil
	end
})

local login = CreatureEvent("ChaosInvasionLogin")
function login.onLogin(player)
	player:registerEvent("ChaosInvasionPlayer")
	player:registerEvent("ChaosInvasionOpcode")
	local guid = player:getGuid()
	local list = V.pending[guid]
	if list then
		V.pending[guid] = nil
		addEvent(function(name, rewards)
			local p = Player(name)
			if p then
				for _, r in ipairs(rewards) do
					V.deliver(p, r)
				end
			else
				V.pending[guid] = rewards
			end
		end, 2000, player:getName(), list)
	end
	return true
end
login:register()

local opcode = CreatureEvent("ChaosInvasionOpcode")
function opcode.onExtendedOpcode(player, op, buffer)
	if op ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	-- per action (ratelimit.lua): requests that hit the database cannot be flooded
	if Chaos.limited and Chaos.limited(player, "invasion." .. tostring(msg.action), 300) then
		return
	end
	if msg.action == "query" then -- the client (re)loaded: the HUD if an invasion runs
		if state.phase == "running" or state.phase == "occupied" then
			local list = hudList()
			local index = {}
			for _, e in ipairs(list) do
				index[e.guid] = e
			end
			sendHud(player, list, index)
		end
	elseif msg.action == "calendar" then
		local open = type(msg.data) == "table" and msg.data.open and true or false
		Chaos.send(player, OPCODE, "calendar", {list = Chaos.placeNames(player, V.calendar(), {name = true}), open = open})
	end
end
opcode:register()

-- ======================================================================== schedule
local schedule = GlobalEvent("ChaosInvasionSchedule")
function schedule.onThink(interval)
	local c = V.cfg()
	if not c.enabled then
		return true
	end
	local t = now()
	local warn = c.warnMinutes or {30, 10, 1}
	local horizon = (warn[1] or 30) * 60 + 60
	for _, s in ipairs(I.upcoming(c, t - 90, horizon + 90)) do
		local area = s.areaKey and I.areaByKey(c, s.areaKey)
		local faction = s.factionKey and c.factions[s.factionKey]
		local rival = s.rivalKey and c.factions[s.rivalKey] -- O410: a second horde
		-- O393: the cooldown after the last invasion is known in advance: no warnings for a start it will skip.
		-- A staff one-off (/invasion schedule, source "once") ignores the gate.
		local auto = s.source ~= "once"
		local cooled = not auto or I.gate({cooldownMinutes = (c.gate or {}).cooldownMinutes}, math.huge, V.lastEndAt, s.at)
		if area and faction then
			for _, m in ipairs(warn) do
				local key = s.at .. ":" .. m
				if cooled and not V.warned[key] and t >= s.at - m * 60 and t < s.at - m * 60 + 120 and t < s.at then
					V.warned[key] = true
					if rival then
						announce(ChaosI18n.msg("The %s and the %s gather: both will fall on %s in %d minute%s!", faction.name,
							rival.name, area.name, m, m == 1 and "" or "s"))
					else
						announce(ChaosI18n.msg("The %s gathers: %s will be invaded in %d minute%s!", faction.name, area.name, m,
							m == 1 and "" or "s"))
					end
				end
			end
			local key = s.at .. ":start"
			if not V.warned[key] and t >= s.at and t < s.at + 90 then
				V.warned[key] = true
				local open, why = true, nil
				if auto then
					open, why = I.gate(c.gate, #onlineLevels(), V.lastEndAt, s.at)
				end
				if not open then
					log(string.format("%s start at %s skipped: %s", s.source or "?", ChaosTimezone.date("%H:%M", s.at), why))
					if why == "players" then
						announce(ChaosI18n.msg("The %s turns back from %s: too few defenders are awake to make a fight of it.",
							faction.name, area.name))
					end
				else
					local ok, err = V.start(s.areaKey, s.factionKey, s.rivalKey or "none")
					if not ok then
						log("scheduled start failed: " .. tostring(err))
					end
				end
			end
		end
	end
	return true
end
schedule:interval(15000)
schedule:register()

-- the calendar on the login screen and !events: one whole-day entry per scheduled weekday (events_schedule.lua reads
-- Chaos.events.list, as siege.lua does)
local function calendarEntries()
	local c = C()
	if not (Chaos.events and Chaos.events.list) then
		return
	end
	for i = #Chaos.events.list, 1, -1 do
		local id = Chaos.events.list[i].id
		if type(id) == "string" and id:find("^invasion%d") then
			table.remove(Chaos.events.list, i)
		end
	end
	if not c.enabled then
		return
	end
	local colors = c.calendarColors or {"#c8402a", "#6a1a10"}
	for i, e in ipairs(c.schedule or {}) do
		if not e.at then
			local area = e.area and e.area ~= "random" and I.areaByKey(c, e.area)
			table.insert(Chaos.events.list, {id = "invasion" .. i, name = c.calendarName or "Invasion",
				weekdays = e.weekdays or {1, 2, 3, 4, 5, 6, 7}, colorlight = colors[1], colordark = colors[2],
				description = string.format("A horde invades %s at %02d:%02d (server time). Defend it for gold, orbs, a "
					.. "chance at a unique and a 1-hour Victory buff; Adventure > Events shows the next ones.",
					area and area.name or "a town or a hunting ground", e.hour or 20, e.minute or 0)})
		end
	end
end
calendarEntries()

-- ======================================================================== commands
local function statusText()
	local t = now()
	local lines = {}
	if state.phase == "running" and state.sides then
		local counts = I.sideCounts(V.invaders)
		lines[#lines + 1] = string.format("Clash (O410) at %s: %s %d left, %s %d left, %d slain by each other.",
			state.areaName, state.sides[1].name, counts[state.sides[1].key] or 0, state.sides[2].name,
			counts[state.sides[2].key] or 0, state.clashKills or 0)
	end
	if state.phase == "running" then
		lines[#lines + 1] = string.format("Invasion of %s by the %s: wave %d/%d, %d invaders left, breach %d%%, %s left%s.",
			state.areaName, state.factionName, state.wave, state.waves, state.alive or 0, math.floor(state.breach + 0.5),
			I.clock(state.endsAt - t), state.bossAlive and (", boss " .. state.bossName .. " " .. (state.bossHp or 100) .. "%") or "")
	elseif state.phase == "occupied" then
		lines[#lines + 1] = string.format("%s is occupied by the %s: %d occupiers, %s left.", state.areaName,
			state.factionName, state.occupation.alive or 0, I.clock(state.occupation.endsAt - t))
	else
		lines[#lines + 1] = "No invasion is running."
	end
	if state.area and state.area.baseLevel then
		lines[#lines + 1] = string.format("Fought at level %d (area level %d).", state.area.level, state.area.baseLevel)
	end
	local g = C().gate or {}
	lines[#lines + 1] = string.format("Gate (O393): %d of %d players online; cooldown %d min%s.", #onlineLevels(),
		g.minOnline or 0, g.cooldownMinutes or 0, V.lastEndAt and (", last end " .. ChaosTimezone.date("%H:%M", V.lastEndAt)) or "")
	local cal = V.calendar()
	if #cal > 0 then
		lines[#lines + 1] = "Upcoming:"
		for _, e in ipairs(cal) do
			lines[#lines + 1] = "- " .. e.when .. ": " .. e.name
		end
	end
	return table.concat(lines, "\n")
end
V.statusText = statusText

local gm = TalkAction("/invasion")
function gm.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return true
	end
	local args = {}
	for w in param:gmatch("%S+") do
		args[#args + 1] = w
	end
	local cmd = (args[1] or ""):lower()
	local reply
	if cmd == "start" then
		local ok, err = V.start(args[2] or "random", args[3] ~= "random" and args[3] or nil, args[4] or "none")
		reply = ok and ("Invasion started: " .. state.areaName .. ", " .. state.factionName ..
			(state.sides and (" against the " .. state.sides[2].name) or "") .. ".") or ("Not started: " .. tostring(err))
	elseif cmd == "stop" then
		reply = V.stop() and "Invasion stopped." or "No invasion is running."
	elseif cmd == "status" or cmd == "" then
		reply = statusText()
	elseif cmd == "schedule" then
		local minutes = tonumber(args[2])
		if not minutes or minutes < 1 then
			reply = "Usage: /invasion schedule <minutes> [area|random] [faction|random] [clash]"
		else
			local at = now() + math.floor(minutes * 60)
			local clash = args[5] == "clash" or nil
			table.insert(C().schedule, {at = at, area = args[3] or "random", faction = args[4] or "random",
				clash = clash or false})
			local ak, fk = I.resolve(V.cfg(), at, args[3] or "random", args[4])
			local rk = clash and ak and I.pickRival(V.cfg(), at, ak, fk)
			reply = string.format("Invasion scheduled at %s: %s, %s%s.", ChaosTimezone.date("%H:%M:%S", at), tostring(ak), tostring(fk),
				rk and (" against " .. rk) or "")
		end
	elseif cmd == "check" then
		local list = args[2] and {V.area(args[2])} or V.areas()
		local out = {}
		for _, a in ipairs(list) do
			out[#out + 1] = "[" .. a.key .. (a.enabled == false and ", disabled" or "") .. "] " .. (V.check(a))
		end
		reply = #out > 0 and table.concat(out, "\n") or "Unknown area."
	elseif cmd == "breach" then -- test helper: set the breach meter
		if state.phase == "running" then
			state.breach = I.clamp(tonumber(args[2]) or 0, 0, 100)
			reply = "Breach set to " .. state.breach .. "%."
		else
			reply = "No invasion is running."
		end
	elseif cmd == "wave" then -- test helper: the next wave now
		if state.phase == "running" and state.wave < state.waves then
			spawnWave(state.wave + 1)
			reply = "Wave " .. state.wave .. " sent."
		else
			reply = "No further wave."
		end
	elseif cmd == "event" then
		if ChaosWorldEvents then
			local ok, err = ChaosWorldEvents.start(args[2], args[3])
			reply = ok and ("World event started: " .. tostring(err)) or ("Not started: " .. tostring(err))
		else
			reply = "worldevents.lua is not loaded."
		end
	elseif cmd == "areas" then
		local out = {}
		for _, a in ipairs(V.areas()) do
			out[#out + 1] = string.format("%s (%s, level %d%s)", a.key, a.name, a.level, a.enabled == false and ", disabled" or "")
		end
		reply = "Areas: " .. table.concat(out, ", ") .. "\nFactions: " .. table.concat(I.factionKeys(C()), ", ")
	else
		reply = "Usage: /invasion start <area|random> [faction|random] [clash|<rival faction>], stop, status, schedule <minutes> [area] [faction], " ..
			"check [area], areas, event <storm|merchant|golden|stop> [area], wave, breach <n>"
	end
	player:showTextDialog(2175, reply)
	player:sendTextMessage(MESSAGE_INFO_DESCR, reply)
	return false
end
gm:separator(" ")
gm:register()

