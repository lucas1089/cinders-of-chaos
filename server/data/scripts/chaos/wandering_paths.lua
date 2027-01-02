-- Sendas Errantes / Wandering Paths (O964): the engine side. The Pathwarden ("Guia das Sendas") rolls a path: a random
-- endgame hunt of the character's level band with 1-3 modifiers; gold options before entering; the path lasts
-- `minutes` (Waning cuts it) or until the member leaves the hunt (a Town Portal) or dies. Pure logic in
-- wandering_paths_core.lua, numbers in wandering_paths_config.lua, the window in client game_wanderingpaths;
-- server/README.md "Sendas Errantes (O964)".
--   offer     storages (seed, level, options, rerolls, the offer's end): a relog rebuilds the same offer (P.build)
--   enter     the leader (or a character alone) pays nothing more; party members within joinRange join; all go to the
--             hunt's arrival tile
--   monsters  a monster near a member in the hunt's area is the path's (health, speed, elites); its hits on members and
--             members' hits on it go through rift_core.lua R.monsterHit / R.monsterTaken; its death may call more
--             (Swarm, Teeming, Warbands, Single Brood, Veilbreach), burn (Cinderfall), bring the boons (goblin, coffer)
--   rewards   loot_config.lua rateMult (quantity), loot.lua rarity find, the experience callback
--   players   Withering / Parched, Blighted Mending, ground and storm hazards, Frayed Wards (player_defence.lua capDelta)
-- Protocol (opcode ChaosOpcodes.wanderingPaths, JSON {action, data}):
--   client -> server: offer, buy {k}, enter, leave, hud
--   server -> client: open (the NPC), offer (P.offerPayload), hud (P.hudPayload), end {why}, error {msg},
--                     warn {s, msg} (O978: seconds left outside the hunt's area, P.leaveWarning; {} clears it)
-- Assumed engine API (TFS 1.4.2): CreatureEvent healthchange / manachange / death / login / logout / extendedopcode,
-- GlobalEvent think / startup, EventCallback onGainExperience, Game.getSpectators, Game.createMonster, Party.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
ChaosWanderingPathsConfig = dofile("data/scripts/chaos/wandering_paths_config.lua")
dofile("data/scripts/chaos/wandering_paths_core.lua")
local P = ChaosWanderingPathsCore
local R = ChaosRiftCore

ChaosWanderingPaths = ChaosWanderingPaths or {}
local X = ChaosWanderingPaths
X.sessions = X.sessions or {} -- id -> session
X.memberOf = X.memberOf or {} -- player id -> session id
X.mon = X.mon or {} -- monster id -> {sid, hp, speed, extra}
X.nextId = X.nextId or 0

local function cfg()
	return ChaosWanderingPathsConfig
end
local OPCODE = cfg().opcode
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local S = cfg().storage

local function now()
	return os.time()
end

local function rand(a, b)
	if a == nil then
		return math.random()
	end
	return math.random(a, b)
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, Chaos.placeNames(player, data or {}, {h = true}))
end

local function msg(player, text, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, text, ...))
end

local function fail(player, text, ...)
	send(player, "error", {msg = Chaos.t(player, text, ...)})
end

local function getS(player, key)
	return math.max(0, tonumber(player:getStorageValue(S[key])) or 0)
end

local function setS(player, key, v)
	player:setStorageValue(S[key], v)
end

-- ------------------------------------------------------------------ hunts and the NPC spot
local function readJson(path)
	local f = io.open(path, "rb")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	local ok, t = pcall(json.decode, text)
	return ok and type(t) == "table" and t or nil
end

-- the campaign of an installed generated world (install_world.py marker, then the manifest or <id>-campaign.json)
local function campaign()
	if X.campaignRead then
		return X.campaignData
	end
	X.campaignRead = true
	local marker = readJson("data/world/chaos_world.json")
	local id = marker and (marker.world or marker.id)
	if type(id) == "string" and id:match("^[%w_%-]+$") then
		local man = readJson("data/world/" .. id .. ".json")
		X.campaignData = man and type(man.campaign) == "table" and man.campaign
			or readJson("data/world/" .. id .. "-campaign.json")
	end
	return X.campaignData
end

-- the map's spawn file (cfg spawnFile, else data/world/<mapName>-spawn.xml)
local function spawnFile()
	if cfg().spawnFile then
		return cfg().spawnFile
	end
	local ok, map = pcall(function() return configManager.getString(configKeys.MAP_NAME) end)
	return "data/world/" .. ((ok and type(map) == "string" and map ~= "" and map) or "map") .. "-spawn.xml"
end

local function knownMonster(name)
	if not MonsterType then
		return true
	end
	local ok, mt = pcall(MonsterType, name)
	return ok and mt ~= nil
end

-- O971: the hunts of the places file and the campaign, kept only when the spawn file puts minSpawns monsters of a loaded
-- monster type in their area (P.spawnCounts); read once, at startup or at the first offer. X.huntReport: the console lines
function X.hunts()
	if not X.huntList then
		local ok, places = pcall(dofile, "data/lib/chaos_hunt_places.lua")
		local all = P.hunts(cfg(), ok and type(places) == "table" and places or nil, campaign())
		local file = spawnFile()
		local f = io.open(file, "rb")
		local counts
		if f then
			local text = f:read("*a")
			f:close()
			counts = P.spawnCounts(cfg(), all, text, knownMonster)
		end
		local kept, dropped = P.withSpawns(cfg(), all, counts)
		X.huntList, X.huntDropped = kept, dropped
		local lines = {}
		if not counts then
			lines[1] = string.format("[Chaos wanderingpaths] no spawn file %s: no hunt is verified, the Pathwarden offers none", file)
		else
			lines[1] = string.format("[Chaos wanderingpaths] %d of %d hunts hold monsters of the spawn file (at least %d in the area)",
				#kept, #all, cfg().minSpawns or 1)
			for _, d in ipairs(dropped) do
				lines[#lines + 1] = string.format("[Chaos wanderingpaths] left out: %s (level %d, %d spawn monster(s) in its area)",
					d.hunt.name, d.hunt.level, d.count)
			end
		end
		X.huntReport = lines
	end
	return X.huntList
end

-- the Pathwarden: the campaign's spot (npcs kind campaignKind) when a world is installed, else near hubAnchor
local function placeNpc()
	local n = cfg().npc
	local camp = campaign()
	for _, e in ipairs(camp and type(camp.npcs) == "table" and camp.npcs or {}) do
		local at = P.toPos(e.at)
		if e.kind == n.campaignKind and at and ChaosNpcPlace and ChaosNpcPlace.create then
			local okc, npc = pcall(ChaosNpcPlace.create, n.name, Position(at.x, at.y, at.z))
			if okc and npc then
				return npc
			end
		end
	end
	if ChaosNpcPlace and ChaosNpcPlace.place then
		local a = n.hubAnchor
		local okp, npc = pcall(ChaosNpcPlace.place, n.name, Position(a.x, a.y, a.z), {},
			{radius = n.radius, minFromTemple = 0, spacing = 1, minOpen = 2})
		return okp and npc or nil
	end
	return nil
end

local function nearNpc(player)
	local n = cfg().npc
	local pos = player:getPosition()
	local r = n.talkRange or 4
	local okS, specs = pcall(Game.getSpectators, pos, false, false, r, r, r, r)
	for _, c in ipairs(okS and specs or {}) do
		if c:isNpc() and c:getName() == n.name then
			return true
		end
	end
	return false
end

-- ------------------------------------------------------------------ the offer
local function sessionOf(player)
	local sid = X.memberOf[player:getId()]
	return sid and X.sessions[sid] or nil, sid
end

local function partyOf(player)
	local party = player:getParty()
	if not party then
		return nil, true
	end
	return party, party:getLeader() and party:getLeader():getId() == player:getId()
end

-- Campaign access is per character, including party members. Keep the shared hunt list intact.
local function accessible(player, hunt)
	return not (ChaosCampaign and ChaosCampaign.sealedAt and ChaosCampaign.sealedAt(player, hunt.at))
end

-- Keep the seed while the offer window holds.
function X.offer(player)
	local level = player:getLevel()
	local t = now()
	if getS(player, "offerUntil") < t or getS(player, "seed") <= 0 or getS(player, "entered") == 1 then
		setS(player, "seed", math.random(1, 2000000000))
		setS(player, "level", level)
		setS(player, "bits", 0)
		setS(player, "rerolls", 0)
		setS(player, "entered", 0)
		setS(player, "offerUntil", t + cfg().offerMinutes * 60)
	end
	local open = {}
	for _, hunt in ipairs(X.hunts()) do
		if accessible(player, hunt) then
			open[#open + 1] = hunt
		end
	end
	return P.build(cfg(), open, getS(player, "level"), getS(player, "seed"), getS(player, "bits"),
		getS(player, "rerolls"))
end

local function joinList(player, hunt)
	local party = player:getParty()
	local list = {}
	if not party then
		return list
	end
	for _, m in ipairs(party:getMembers() or {}) do
		if m:getId() ~= player:getId() and accessible(m, hunt) then
			list[#list + 1] = {id = m:getId(), pos = m:getPosition(), level = m:getLevel(),
				busy = X.memberOf[m:getId()] ~= nil}
		end
	end
	return list
end

local function gold(player)
	return ChaosPay and ChaosPay.total and ChaosPay.total(player) or player:getMoney()
end

local function sendOffer(player)
	local path = X.offer(player)
	if not path.hunt then
		return fail(player, "No hunt of your level is open to the paths yet.")
	end
	local joiners = P.joiners(cfg(), player:getPosition(), joinList(player, path.hunt))
	send(player, "offer", P.offerPayload(cfg(), HUNT, path, gold(player), #joiners + 1))
end

-- may this character use the guide now? (nil: yes, else the text)
local function refuse(player)
	if cfg().enabled == false then
		return "The paths are closed for now."
	end
	if player:getLevel() < cfg().minLevel then
		return "Only a hunter of level %d or more may walk the paths."
	end
	if sessionOf(player) then
		return "You are already walking a path."
	end
	if not nearNpc(player) then
		return "Speak to the Pathwarden first."
	end
	local _, leader = partyOf(player)
	if not leader then
		return "Only the party leader may choose the path."
	end
	return nil
end

function X.requestOffer(player)
	local s = sessionOf(player)
	if s then
		return send(player, "hud", P.hudPayload(cfg(), s, now()))
	end
	local why = refuse(player)
	if why then
		return fail(player, why, cfg().minLevel)
	end
	sendOffer(player)
end

function X.buy(player, key)
	local why = refuse(player)
	if why then
		return fail(player, why, cfg().minLevel)
	end
	if not cfg().options[key] then
		return
	end
	local path = X.offer(player)
	if not path.hunt then
		return fail(player, "No hunt of your level is open to the paths yet.")
	end
	local ok, reason = P.canBuy(cfg(), path, key)
	if not ok then
		return fail(player, reason == "max" and "No more of that for this path." or "That is already part of the path.")
	end
	local price = P.price(cfg(), HUNT, key, path.level, path.rerolls)
	if not Chaos.pay(player, price, true, cfg().sink) then
		return fail(player, "You need %s gold.", tostring(price))
	end
	if key == "reroll" then
		setS(player, "rerolls", getS(player, "rerolls") + 1)
	else
		setS(player, "bits", getS(player, "bits") + cfg().options[key].bit)
	end
	sendOffer(player)
end

-- ------------------------------------------------------------------ monsters
local function liveSession(sid)
	local s = sid and X.sessions[sid]
	return s and not s.over and s or nil
end

local function tagMonster(s, monster)
	local id = monster:getId()
	if X.mon[id] then
		return
	end
	local fx = s.fx
	local tier = ChaosTierOf and ChaosTierOf(monster) or "normal"
	if tier == "normal" and (fx.elite or 1) > 1 and ChaosApplyTier then
		local c = P.eliteChance(cfg(), fx.elite)
		if c > 0 and math.random(10000) <= c * 100 then
			tier = math.random(100) <= (cfg().elites.rareShare or 30) and "rare" or "magic"
			pcall(ChaosApplyTier, monster, tier)
		end
	end
	local hp = fx.health * ((tier ~= "normal" and tier ~= "boss") and (fx.boss or 1) or 1)
	local st = {sid = s.id, hp = 1, speed = 0, elite = tier ~= "normal"}
	if hp ~= 1 then
		local maxH = monster:getMaxHealth()
		local newMax = math.max(1, math.floor(maxH * hp + 0.5))
		local cur = monster:getHealth()
		monster:setMaxHealth(newMax)
		monster:setHealth(math.max(1, math.floor(cur * newMax / maxH + 0.5)))
		st.hp = hp
	end
	if (fx.speed or 0) ~= 0 then
		monster:changeSpeed(fx.speed)
		st.speed = fx.speed
	end
	if not s.strongest or monster:getMaxHealth() > s.strongest.health then
		s.strongest = {name = monster:getName(), health = monster:getMaxHealth()}
	end
	pcall(function()
		monster:registerEvent("ChaosWanderingPathsHealth")
		monster:registerEvent("ChaosWanderingPathsDeath")
	end)
	X.mon[id] = st
end

-- the path's monsters go back to their own health and speed when it ends
local function untag(sid)
	for id, st in pairs(X.mon) do
		if st.sid == sid then
			local m = Monster(id)
			if m then
				if st.hp ~= 1 then
					local maxH = m:getMaxHealth()
					local newMax = math.max(1, math.floor(maxH / st.hp + 0.5))
					m:setMaxHealth(newMax)
					m:setHealth(math.max(1, math.min(newMax, math.floor(m:getHealth() * newMax / maxH + 0.5))))
				end
				if st.speed ~= 0 then
					m:changeSpeed(-st.speed)
				end
			end
			X.mon[id] = nil
		end
	end
end

local typesCache
local function hitTypes()
	if not typesCache then
		typesCache = {physical = COMBAT_PHYSICALDAMAGE, none = COMBAT_NONE,
			brand = {fire = COMBAT_FIREDAMAGE, ice = COMBAT_ICEDAMAGE, energy = COMBAT_ENERGYDAMAGE}}
	end
	return typesCache
end

local function combatOf(element)
	return ({fire = COMBAT_FIREDAMAGE, ice = COMBAT_ICEDAMAGE, energy = COMBAT_ENERGYDAMAGE, earth = COMBAT_EARTHDAMAGE,
		death = COMBAT_DEATHDAMAGE})[element] or COMBAT_PHYSICALDAMAGE
end

local function effectOf(element)
	return ({fire = CONST_ME_FIREAREA, ice = CONST_ME_ICEAREA, energy = CONST_ME_ENERGYAREA,
		death = CONST_ME_MORTAREA})[element] or CONST_ME_POFF
end

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local m = creature:getMaster()
	return m and m:isPlayer() and m or nil
end

local reflecting = false
-- a path monster takes damage from a member: Warding, Ironhide, Sapping Hex, Reflection, Spiteglass
function X.monsterTaken(creature, attacker, pd, pt, sd, st)
	local tag = X.mon[creature:getId()]
	local s = tag and liveSession(tag.sid)
	local p = playerOf(attacker)
	if not s or not p or pt == COMBAT_HEALING or X.memberOf[p:getId()] ~= s.id then
		return pd, pt, sd, st
	end
	local fx = s.fx
	local elemental
	pd, sd, elemental = R.monsterTaken(fx, {primary = pd, ptype = pt, secondary = sd, stype = st, fromPlayer = true},
		hitTypes())
	if not reflecting then
		local health = creature:getHealth()
		local landed = math.min(math.abs(pd) + math.abs(sd), health)
		local amount = math.floor(landed * (fx.reflect or 0) + math.min(elemental, health) * (fx.spite or 0))
		if amount > 0 then
			reflecting = true
			doTargetCombatHealth(creature:getId(), p, (fx.spite or 0) > 0 and COMBAT_ENERGYDAMAGE or COMBAT_PHYSICALDAMAGE,
				-amount, -amount, CONST_ME_NONE)
			reflecting = false
		end
	end
	return pd, pt, sd, st
end

if not ChaosManaShield or not ChaosManaShield.note then
	dofile("data/scripts/chaos/manashield_core.lua")
end

-- a member takes damage from a path monster: Brutality, Dread (elites), Keen Fangs, brands, hexes, Festering Wounds.
-- viaMana: the onManaChange event, which gets the whole of a hit a mana shield takes and notes it (manashield_core.lua),
-- so the health event leaves the rest of the same hit as it is (one scaling, one roll of each chance)
function X.playerHit(creature, attacker, pd, pt, sd, st, viaMana)
	if reflecting or not attacker or pt == COMBAT_HEALING then
		return pd, pt, sd, st
	end
	local s = sessionOf(creature)
	local tag = X.mon[attacker:getId()]
	if not s or not tag or tag.sid ~= s.id or (not viaMana and ChaosManaShield.scaled(creature, attacker, "paths")) then
		return pd, pt, sd, st
	end
	local info
	pd, pt, sd, st, info = R.monsterHit(cfg(), s.fx, {primary = pd, ptype = pt, secondary = sd, stype = st,
		boss = tag.elite and true or false, scripted = true}, hitTypes(), rand)
	if viaMana then
		ChaosManaShield.note(creature, attacker, "paths", pd, pt, sd, st)
	end
	if info.crit then
		creature:getPosition():sendMagicEffect(CONST_ME_DRAWBLOOD or CONST_ME_HITAREA)
	end
	if info.fester and CONDITION_POISON and Condition then
		local f = cfg().festering
		local c = Condition(CONDITION_POISON)
		c:setParameter(CONDITION_PARAM_DELAYED, true)
		c:addDamage(f.rounds, f.intervalMs, -math.max(1, math.floor(info.fester / f.rounds)))
		creature:addCondition(c)
	end
	return pd, pt, sd, st
end

-- the path's hit cap (wandering_paths_config.lua hitCap): a source of ChaosHitCap, whose events (rift.lua RF.capLast, the last
-- health and mana events of a player) cut one hit of a path's monster (or of its summon) on a member of that path
function X.capShare(attacker, victim)
	if not next(X.sessions) or not attacker or not victim or not victim.isPlayer or not victim:isPlayer() then
		return nil
	end
	local judge = attacker
	local master = attacker.getMaster and attacker:getMaster()
	if master then
		if master.isPlayer and master:isPlayer() then
			return nil
		end
		judge = master
	end
	return P.capShare(cfg(), X.mon[judge:getId()], X.memberOf[victim:getId()])
end
if not ChaosHitCap then
	dofile("data/scripts/chaos/hitcap_core.lua")
end
ChaosHitCap.setSource("paths", function(attacker, victim) return X.capShare(attacker, victim) end)

local function freeSpot(pos, spread)
	if ChaosSpawnTile and ChaosSpawnTile.find then
		local ok, spot = pcall(ChaosSpawnTile.find, pos, {radius = spread, minRadius = 1, reachFrom = pos,
			maxPath = spread * 2 + 4, box = spread + 2})
		if ok and spot then
			return Position(spot.x, spot.y, spot.z)
		end
		return nil
	end
	return Position(pos.x, pos.y, pos.z)
end

-- more monsters of a kind next to pos, the path's own (tier: "magic" / "rare" or nil)
local function spawnMore(s, name, pos, count, tier, delay)
	local e = cfg().extras
	if count <= 0 or s.extrasAlive >= (e.maxAlive or 30) then
		return
	end
	addEvent(function(p, sid, n, many, t)
		local live = liveSession(sid)
		if not live then
			return
		end
		for _ = 1, many do
			if live.extrasAlive >= (e.maxAlive or 30) then
				return
			end
			local spot = freeSpot(Position(p.x, p.y, p.z), e.spread or 2)
			local m = spot and Game.createMonster(n, spot, false, false)
			if m then
				if t and ChaosApplyTier then
					pcall(ChaosApplyTier, m, t)
				end
				-- O1134: the hunt's pace (health, experience, loot), as its own monsters have it. The pace layer leaves a
				-- monster made by a script alone, so a called one paid its whole stock loot, about 30 kills of the hunt.
				if ChaosPace and ChaosPace.apply then
					pcall(ChaosPace.apply, m, true)
				end
				tagMonster(live, m)
				X.mon[m:getId()].extra = true
				live.extrasAlive = live.extrasAlive + 1
			end
		end
	end, delay or e.delayMs or 600, {x = pos.x, y = pos.y, z = pos.z}, s.id, name, count, tier)
end

local function cinder(s, pos, maxHealth)
	local dmg = R.cinderDamage(cfg(), maxHealth, s.fx.cinder, s.path.tier)
	if dmg <= 0 then
		return
	end
	local c = cfg().cinder
	pos:sendMagicEffect(CONST_ME_HITBYFIRE)
	addEvent(function(p, amount)
		local at = Position(p.x, p.y, p.z)
		at:sendMagicEffect(CONST_ME_FIREAREA)
		for _, pl in ipairs(Game.getSpectators(at, false, true, c.radius, c.radius, c.radius, c.radius)) do
			if X.memberOf[pl:getId()] then
				doTargetCombatHealth(0, pl, COMBAT_FIREDAMAGE, -amount, -amount, CONST_ME_FIREAREA)
			end
		end
	end, c.delayMs, {x = pos.x, y = pos.y, z = pos.z}, dmg)
end

local function coinsInto(container, amount)
	for _, c in ipairs({{ITEM_CRYSTAL_COIN or 2160, 10000}, {ITEM_PLATINUM_COIN or 2152, 100}, {ITEM_GOLD_COIN or 2148, 1}}) do
		local n = math.floor(amount / c[2])
		amount = amount - n * c[2]
		while n > 0 do
			local stack = math.min(100, n)
			container:addItem(c[1], stack)
			n = n - stack
		end
	end
end

local function coffer(s, pos)
	local cc = cfg().coffer
	local id = cc.itemId
	if not ItemType(id) or ItemType(id):getId() == 0 then
		id = cc.fallbackId
	end
	local spot = freeSpot(pos, 2) or pos
	local item = Game.createItem(id, 1, spot)
	if item and item:isContainer() then
		coinsInto(item, P.cofferGold(cfg(), HUNT, s.path.level))
	end
	spot:sendMagicEffect(CONST_ME_TELEPORT or CONST_ME_POFF)
	if s.strongest then
		spawnMore(s, s.strongest.name, spot, cc.guards or 3, "magic", 300)
	end
	X.eachMember(s, function(p)
		msg(p, "A guarded coffer rises from the path.")
	end)
end

function X.onDeath(creature)
	local id = creature:getId()
	local tag = X.mon[id]
	X.mon[id] = nil
	if not tag then
		return
	end
	local s = liveSession(tag.sid)
	if not s then
		return
	end
	if tag.extra then
		s.extrasAlive = math.max(0, s.extrasAlive - 1)
	end
	s.kills = s.kills + 1
	local pos = creature:getPosition()
	local name = creature:getName()
	if (s.fx.cinder or 0) > 0 then
		cinder(s, pos, creature:getMaxHealth())
	end
	if not tag.extra then
		local n, rare = P.extras(cfg(), s.fx, rand)
		local kind = s.fx.brood and s.strongest and s.strongest.name or name
		spawnMore(s, kind, pos, n, rare and "rare" or nil)
		if (s.fx.breach or 0) > 0 and math.random(100) <= s.fx.breach then
			pos:sendMagicEffect(CONST_ME_PURPLEENERGY or CONST_ME_TELEPORT)
			spawnMore(s, name, pos, cfg().breach.count or 2, nil, cfg().breach.delayMs)
		end
	end
	if s.gildedAt and s.kills >= s.gildedAt then
		s.gildedAt = nil
		if ChaosTreasureGoblin and ChaosTreasureGoblin.spawn then
			local spot = freeSpot(pos, 3) or pos
			pcall(ChaosTreasureGoblin.spawn, spot)
		end
	end
	if s.cofferAt and s.kills >= s.cofferAt then
		s.cofferAt = nil
		pcall(coffer, s, pos)
	end
end

-- ------------------------------------------------------------------ sessions
function X.eachMember(s, fn)
	for id in pairs(s.members) do
		local p = Player(id)
		if p then
			fn(p)
		end
	end
end

-- Withering / Parched Veins: the regeneration condition swapped for one without health (or mana) gain
local function wither(player, entry, fx)
	local cond = player:getCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
	if not cond then
		entry.withered = false
		return
	end
	if entry.withered then
		return
	end
	local ticks = cond:getTicks()
	player:removeCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
	local voc = player:getVocation()
	local c = Condition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
	c:setTicks(ticks)
	c:setParameter(CONDITION_PARAM_HEALTHGAIN, fx.noRegen and 0 or voc:getHealthGainAmount())
	c:setParameter(CONDITION_PARAM_HEALTHTICKS, fx.noRegen and 60000 or voc:getHealthGainTicks() * 1000)
	c:setParameter(CONDITION_PARAM_MANAGAIN, fx.noMana and 0 or voc:getManaGainAmount())
	c:setParameter(CONDITION_PARAM_MANATICKS, fx.noMana and 60000 or voc:getManaGainTicks() * 1000)
	player:addCondition(c)
	entry.withered = true
end

local function unwither(player, entry)
	if not entry or not entry.withered then
		return
	end
	entry.withered = false
	local cond = player:getCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
	if cond then
		local seconds = math.floor(cond:getTicks() / 1000)
		player:removeCondition(CONDITION_REGENERATION, CONDITIONID_DEFAULT)
		if seconds > 0 then
			player:feed(seconds)
		end
	end
end

-- a member leaves the path (why: "left", "death", "logout", "time", "empty")
local function dropMember(s, player, why, entry)
	local id = player:getId()
	unwither(player, entry or s.members[id])
	P.removeMember(s, id)
	X.memberOf[id] = nil
	setS(player, "active", 0)
	if why ~= "logout" then
		send(player, "end", {why = why})
		if why == "left" then
			msg(player, "You left the path. Its modifiers fade.")
		elseif why == "death" then
			msg(player, "The path ends with your fall.")
		end
	end
end

local function finish(s, why)
	s.over = true
	for id in pairs(s.members) do
		local p = Player(id)
		if p then
			dropMember(s, p, why)
			if why == "time" then
				msg(p, "The path closes. Well walked.")
			end
		else
			X.memberOf[id] = nil
		end
	end
	untag(s.id)
	X.sessions[s.id] = nil
end

function X.enter(player)
	local why = refuse(player)
	if why then
		return fail(player, why, cfg().minLevel)
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return fail(player, cargo)
	end
	local path = X.offer(player)
	local hunt = path.hunt
	if not hunt then
		return fail(player, "No hunt of your level is open to the paths yet.")
	end
	local ids = P.joiners(cfg(), player:getPosition(), joinList(player, path.hunt))
	X.nextId = X.nextId + 1
	local t = now()
	local s = P.newSession(cfg(), path, player:getId(), ids, t)
	s.id = X.nextId
	s.hazards = {}
	s.gildedAt = P.boonAt(cfg(), "gilded", s.fx.gilded, rand)
	s.cofferAt = P.boonAt(cfg(), "coffer", s.fx.coffer, rand)
	X.sessions[s.id] = s
	setS(player, "entered", 1)
	local to = Position(hunt.at.x, hunt.at.y, hunt.at.z)
	X.eachMember(s, function(p)
		X.memberOf[p:getId()] = s.id
		setS(p, "active", s.endsAt)
		setS(p, "walked", getS(p, "walked") + 1)
		p:teleportTo(to)
		local C = rawget(_G, "ChaosCampaign")
		if C and C.arrived then
			pcall(C.arrived, p) -- O1134: the zone's own copy change would take the member out of the path's area
		end
		if ChaosRift and ChaosRift.capLast then
			pcall(ChaosRift.capLast, p) -- the cap events last, as the rift does when a character enters it
		end
		send(p, "hud", P.hudPayload(cfg(), s, t))
		msg(p, "The path opens: %s for %d minutes.", hunt.name, math.floor((s.endsAt - t) / 60 + 0.5))
	end)
	to:sendMagicEffect(CONST_ME_TELEPORT or CONST_ME_POFF)
end

function X.leave(player)
	local s = sessionOf(player)
	if s then
		dropMember(s, player, "left")
		if P.memberCount(s) == 0 then
			finish(s, "empty")
		end
	end
end

local function percentHit(p, share, element)
	local base = Chaos.percentBase and Chaos.percentBase(p) or p:getMaxHealth()
	local amount = R.percentHit(base, share)
	doTargetCombatHealth(0, p, combatOf(element), -amount, -amount, effectOf(element))
end

local function groundTick(s, players, t)
	local gc = cfg().ground
	local g = s.fx.ground
	if t >= (s.groundAt or 0) then
		s.groundAt = t + gc.every
		for _, p in ipairs(players) do
			for _, h in ipairs(R.plus(R.nearTile(p:getPosition(), gc.near, rand))) do
				local tile = Tile(Position(h.x, h.y, h.z))
				if tile and tile:getGround() and not tile:hasFlag(TILESTATE_PROTECTIONZONE or 0) then
					s.hazards[h.x .. "," .. h.y .. "," .. h.z] = {x = h.x, y = h.y, z = h.z, untilAt = t + gc.lastSeconds}
				end
			end
		end
	end
	local eff = effectOf(g.element)
	for k, h in pairs(s.hazards) do
		if h.untilAt <= t then
			s.hazards[k] = nil
		else
			Position(h.x, h.y, h.z):sendMagicEffect(eff)
		end
	end
	for _, p in ipairs(players) do
		local at = p:getPosition()
		if s.hazards[at.x .. "," .. at.y .. "," .. at.z] then
			percentHit(p, g.percent / 100, g.element)
			if g.kind == "rimefloor" and CONDITION_PARALYZE then
				local c = Condition(CONDITION_PARALYZE)
				c:setParameter(CONDITION_PARAM_TICKS, gc.slowMs)
				c:setFormula(-gc.slowPercent / 100, 0, -gc.slowPercent / 100, 0)
				p:addCondition(c)
			end
		end
	end
end

local function stormTick(s, players, t)
	local v = cfg().veilstorm
	if t < (s.stormAt or 0) then
		return
	end
	s.stormAt = t + v.every
	for _, p in ipairs(players) do
		local at = R.nearTile(p:getPosition(), v.near, rand)
		for dx = -v.radius, v.radius do
			for dy = -v.radius, v.radius do
				Position(at.x + dx, at.y + dy, at.z):sendMagicEffect(CONST_ME_PURPLEENERGY or CONST_ME_POFF)
			end
		end
		addEvent(function(p0, sid)
			local live = liveSession(sid)
			if not live then
				return
			end
			local c = Position(p0.x, p0.y, p0.z)
			c:sendMagicEffect(CONST_ME_ENERGYAREA)
			for _, pl in ipairs(Game.getSpectators(c, false, true, v.radius, v.radius, v.radius, v.radius)) do
				if X.memberOf[pl:getId()] == sid then
					percentHit(pl, live.fx.storm, "energy")
				end
			end
		end, v.warnMs, {x = at.x, y = at.y, z = at.z}, s.id)
	end
end

-- O978: the leave warning, at most one a second and only when the seconds left change; "warn" {} clears it (the
-- client also hides it on "end")
local function leaveWarn(player, entry, t)
	local left = P.leaveWarning(cfg(), entry and entry.out, t)
	if not left or not entry or entry.warned == left then
		return
	end
	entry.warned = left
	send(player, "warn", {s = left, msg = Chaos.t(player, "You are leaving the path: %d s to return", left)})
end

-- the path's monsters: every monster near a member inside the area
local function tagAround(s, player)
	local okS, specs = pcall(Game.getSpectators, player:getPosition(), false, false, 8, 8, 6, 6)
	for _, c in ipairs(okS and specs or {}) do
		if c:isMonster() and not X.mon[c:getId()] and not c:getMaster() and P.inArea(s.area, c:getPosition()) then
			tagMonster(s, c)
		end
	end
end

function X.tick()
	local t = now()
	for sid, s in pairs(X.sessions) do
		local ok, err = pcall(function()
			local players = {}
			for id in pairs(s.members) do
				local p = Player(id)
				if not p then
					P.removeMember(s, id)
					X.memberOf[id] = nil
				else
					local entry = s.members[id]
					local inside = P.inArea(s.area, p:getPosition())
					local state = P.memberTick(cfg(), s, id, inside, t)
					if state == "left" then
						dropMember(s, p, "left", entry)
					elseif state == "out" then
						leaveWarn(p, entry, t)
					elseif state == "ok" then
						if entry.warned then
							entry.warned = nil
							send(p, "warn", {})
						end
						players[#players + 1] = p
						if s.fx.noRegen or s.fx.noMana then
							wither(p, entry, s.fx)
						end
						tagAround(s, p)
					end
				end
			end
			local why = P.ended(s, t)
			if why then
				return finish(s, why)
			end
			if #players > 0 then
				if s.fx.ground then
					pcall(groundTick, s, players, t)
				end
				if (s.fx.storm or 0) > 0 then
					pcall(stormTick, s, players, t)
				end
			end
			if t - (s.hudAt or 0) >= 5 then
				s.hudAt = t
				local data = P.hudPayload(cfg(), s, t)
				X.eachMember(s, function(p)
					send(p, "hud", data)
				end)
			end
		end)
		if not ok then
			print("[Chaos wanderingpaths] tick " .. tostring(sid) .. ": " .. tostring(err))
		end
	end
end

-- ------------------------------------------------------------------ rewards and hooks
-- the session a kill pays into: the monster is the path's, the corpse owner (or the killer) a member of it
local function sessionOfMonster(monster)
	local tag = monster and X.mon[monster:getId()]
	return tag and liveSession(tag.sid) or nil
end

-- loot_config.lua rateMult: the path's quantity bonus (Echoing Spoils inside, capped)
function X.lootMult(ctx)
	local player = ctx and ctx.player
	if not player or not next(X.sessions) then
		return 1
	end
	local s = sessionOf(player)
	if not s then
		return 1
	end
	local pos = ctx.monster and ctx.monster.getPosition and ctx.monster:getPosition() or player:getPosition()
	if not P.inArea(s.area, pos) then
		return 1
	end
	return 1 + (s.bonus.quantity or 0) / 100
end

-- loot.lua: the path's rarity find (percent) for a monster that died in the hunt while its owner walks a path
function X.rarityFind(monster, owner)
	if not next(X.sessions) then
		return 0
	end
	local s = owner and owner.getId and sessionOf(owner) or sessionOfMonster(monster)
	if not s then
		return 0
	end
	local ok, pos = pcall(function() return monster:getPosition() end)
	if ok and pos and not P.inArea(s.area, pos) then
		return 0
	end
	return s.bonus.rarity or 0
end

-- experience x this for a member's kill in the hunt
function X.expMult(player, source)
	if not next(X.sessions) or not source or not source:isMonster() then
		return 1
	end
	local s = sessionOf(player)
	if not s or not P.inArea(s.area, player:getPosition()) then
		return 1
	end
	return 1 + (s.bonus.experience or 0) / 100
end

-- Blighted Mending: a heal of a member in the hunt
function X.healMult(player)
	local s = sessionOf(player)
	return s and s.fx.healMult or 1
end

-- Frayed Wards: points off the member's maximum resistances (player_defence.lua hooks.capDelta)
function X.capDelta(player)
	local s = player and sessionOf(player)
	return s and -(s.fx.maxResistLower or 0) or 0
end

local function hookDefence()
	local PD = ChaosPlayerDefence
	if not (PD and PD.hooks) or PD.hooks._wanderingPaths then
		return
	end
	local old = PD.hooks.capDelta
	PD.hooks.capDelta = function(player)
		local base = old and tonumber(old(player)) or 0
		return base + X.capDelta(player)
	end
	PD.hooks._wanderingPaths = true
end

-- ------------------------------------------------------------------ events
if CreatureEvent then
	local mh = CreatureEvent("ChaosWanderingPathsHealth")
	function mh.onHealthChange(creature, attacker, pd, pt, sd, st, origin)
		return X.monsterTaken(creature, attacker, pd, pt, sd, st)
	end
	mh:type("healthchange")
	mh:register()

	local md = CreatureEvent("ChaosWanderingPathsDeath")
	function md.onDeath(creature)
		pcall(X.onDeath, creature)
		return true
	end
	md:type("death")
	md:register()

	local ph = CreatureEvent("ChaosWanderingPathsPlayerHit")
	function ph.onHealthChange(creature, attacker, pd, pt, sd, st, origin)
		if not next(X.sessions) then
			return pd, pt, sd, st
		end
		if pt == COMBAT_HEALING then
			local mult = X.healMult(creature)
			if mult < 1 then
				pd = math.floor(pd * mult)
			end
			return pd, pt, sd, st
		end
		return X.playerHit(creature, attacker, pd, pt, sd, st)
	end
	ph:type("healthchange")
	ph:register()

	local pm = CreatureEvent("ChaosWanderingPathsPlayerMana")
	function pm.onManaChange(creature, attacker, pd, pt, sd, st, origin)
		if not next(X.sessions) then
			return pd, pt, sd, st
		end
		return X.playerHit(creature, attacker, pd, pt, sd, st, true)
	end
	pm:type("manachange")
	pm:register()

	local pd = CreatureEvent("ChaosWanderingPathsPlayerDeath")
	function pd.onDeath(player)
		local s = sessionOf(player)
		if s then
			dropMember(s, player, "death")
			if P.memberCount(s) == 0 then
				finish(s, "empty")
			end
		end
		return true
	end
	pd:type("death")
	pd:register()

	local logout = CreatureEvent("ChaosWanderingPathsLogout")
	function logout.onLogout(player)
		local s = sessionOf(player)
		if s then
			dropMember(s, player, "logout")
			if P.memberCount(s) == 0 then
				finish(s, "empty")
			end
		end
		return true
	end
	logout:type("logout")
	logout:register()

	local ext = CreatureEvent("ChaosWanderingPathsExtended")
	function ext.onExtendedOpcode(player, opcode, buffer)
		if opcode ~= OPCODE then
			return
		end
		local m = Chaos.decode(buffer)
		if not m then
			return
		end
		local d = type(m.data) == "table" and m.data or {}
		if m.action == "offer" then
			X.requestOffer(player)
		elseif m.action == "buy" and type(d.k) == "string" then
			X.buy(player, d.k)
		elseif m.action == "enter" then
			X.enter(player)
		elseif m.action == "leave" then
			X.leave(player)
		elseif m.action == "hud" then
			local s = sessionOf(player)
			send(player, s and "hud" or "end", s and P.hudPayload(cfg(), s, now()) or {why = "none"})
		end
	end
	ext:type("extendedopcode")
	ext:register()

	local login = CreatureEvent("ChaosWanderingPathsLogin")
	function login.onLogin(player)
		player:registerEvent("ChaosWanderingPathsExtended")
		player:registerEvent("ChaosWanderingPathsPlayerHit")
		player:registerEvent("ChaosWanderingPathsPlayerMana")
		player:registerEvent("ChaosWanderingPathsPlayerDeath")
		player:registerEvent("ChaosWanderingPathsLogout")
		-- a path does not outlive a logout or a restart
		if getS(player, "active") > 0 and not sessionOf(player) then
			setS(player, "active", 0)
		end
		return true
	end
	login:type("login")
	login:register()
end

if EventCallback then
	local xp = EventCallback
	xp.onGainExperience = function(self, source, exp, rawExp)
		local mult = X.expMult(self, source)
		if mult ~= 1 then
			return math.floor(exp * mult)
		end
		return exp
	end
	xp:register(6)
end

if GlobalEvent then
	local think = GlobalEvent("ChaosWanderingPathsThink")
	function think.onThink(interval)
		if next(X.sessions) then
			X.tick()
		end
		return true
	end
	think:interval(cfg().tickMs or 1000)
	think:register()

	local start = GlobalEvent("ChaosWanderingPathsStartup")
	function start.onStartup()
		hookDefence()
		if cfg().enabled ~= false then
			local ok, npc = pcall(placeNpc)
			if not ok or not npc then
				print("[Chaos wanderingpaths] the Pathwarden found no spot: " .. tostring(npc))
			end
			-- O971: the hunts verified against the spawn file at startup, the ones left out named
			local okH, err = pcall(X.hunts)
			for _, line in ipairs(okH and X.huntReport or {"[Chaos wanderingpaths] hunt check failed: " .. tostring(err)}) do
				print(line)
			end
		end
		return true
	end
	start:type("startup")
	start:register()
end
