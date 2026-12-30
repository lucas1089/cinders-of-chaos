-- Balance telemetry for staff (roadmap: balance telemetry; website page.php?plugin=chaos&p=telemetry, group 5+).
-- Hourly aggregates in the chaos_telemetry_* tables (server/sql/chaos_telemetry.sql); numbers in telemetry_config.lua;
-- pure logic in telemetry_core.lua (tests/telemetry_test.lua). Overview: server/README.md "Balance telemetry".
--
-- Sources (existing data first; no content script was edited):
--   hunting     every cfg.sampleSeconds the hunt tracker's session counters of each online character (ChaosHunt
--               .sessions: experience, loot value, supplies value, kills, session clock), as deltas since the last
--               sample -> exp/h, gold/h (loot minus supplies), kills per level band and class
--   online      the same sample: characters online per level band and class, and in total
--   bosses      the runs the competitive records accept (ChaosRecords.submit wrapped: world boss, Ascended and
--               Cinderheart, guild boss, Omen guardians: time and party size), and the map bosses of the boss spawns
--               tracker (ChaosBossSpawns.onDeath wrapped: party = players in the damage map, time since the first hit
--               by a player, read by a healthchange event this file puts on tracked bosses at spawn)
--   deaths      a death event registered at login: level band, area (instance, hunting place, nearest town), killer
--               (monster type; "a player" for PvP: no names)
--   spell casts ChaosSpellEvents "cast" (the same engine event the combat log reads): casts per class and spell
--   hunts       (O397) the same sample: a character with hunting time or kills in it counts in its hunt (instance
--               label, else the nearest hunt marker of data/chaos_poi.lua in poiRange): characters, seconds, kills
--   classes     (O398) deaths per level band and class (the death event), damage dealt to monsters per level band and
--               class (combatlog.lua CL.dealtHook: every hit the combat log attributes to a character or its summon)
--   places      (O1149, the heat map of the Forge) deaths and hunting seconds per square of cfg.placeCell tiles, outside
--               the instances; one row per square and day
--   gold        (O1313) gold paid for items per source, supplies used and hunting seconds per goldBands and class; one row
--               a day (the gold alert of tools/game_health.py)
--   fights      (O1149) monsters with the boss flag: appeared, killed, characters they killed; one row per boss and day
--   economy     faucets: loot value (hunt tracker), Loot Bag sales (ChaosAutoSell.sellBag wrapped), the corpse Auto
--               Seller (needs the one-line hook ChaosTelemetry.economy in autosell.lua, server/README.md), what the NPC
--               shops paid (O1312, source npc: data/lib/chaos_npc_gold.lua, the Material Broker calls economy itself); sinks:
--               supplies used (runes, potions, ammunition at the NPC price: the hunt tracker), respec and skill
--               resets (ChaosRespec.pay wrapped). Store coins per category come from chaos_shop_purchases directly
--               (the website reads it; not copied).
-- Privacy: per-character numbers (the last hunt counters, the guid sets that count distinct characters per bucket) live
-- in memory only and are dropped when the hour is written; no row holds a character id, a name or an account.
-- Staff characters (group >= cfg.staffGroup) are left out. Retention: hourly rows for cfg.hourlyDays, then one daily row
-- per day, kept cfg.dailyDays.
--   /telemetry          (gods) the hour in memory: buckets, samples; /telemetry flush writes it now
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/telemetry_config.lua")
dofile("data/scripts/chaos/telemetry_core.lua")
dofile("data/scripts/chaos/wrapchain_core.lua")
dofile("data/lib/chaos_npc_gold.lua")

local cfg = ChaosTelemetryConfig
local K = ChaosTelemetryCore
local T_ = cfg.tables

ChaosTelemetry = ChaosTelemetry or {}
local T = ChaosTelemetry
T.acc = T.acc or K.newAcc(K.hourOf(os.time()))
T.acc.place, T.acc.fight, T.acc.gold = T.acc.place or {}, T.acc.fight or {}, T.acc.gold or {} -- a /reload over an older hour
T.last = T.last or {} -- guid -> the hunt counters of the last sample (memory only)
T.firstHit = T.firstHit or {} -- boss creature id -> os.time of the first hit by a player
T.castTick = T.castTick or 0

local function log(text)
	print("[Chaos telemetry] " .. tostring(text))
end

local function esc(s)
	return db.escapeString(tostring(s))
end

local function counted(player)
	if not player then
		return false
	end
	-- tester bots are left out like staff (live test 2026-11-03: 16 bots made the game health panel's online,
	-- deaths and hunts and the balance report's classes; server/README.md "Tester bots": never counted)
	if Chaos.isTester and Chaos.isTester(player) then
		return false
	end
	local ok, gid = pcall(function() return player:getGroup():getId() end)
	return ok and (gid or 0) < (cfg.staffGroup or 4)
end

local function bandOf(player)
	return K.bandOf(player:getLevel(), cfg.bands) or "?"
end

local function vocOf(player)
	local ok, id = pcall(function() return player:getVocation():getId() end)
	return ok and id or 0
end

-- the player of a creature: itself, or the master of a summon
local function playerOf(c)
	if not c then
		return nil
	end
	if c:isPlayer() then
		return c
	end
	local m = c:getMaster()
	if m and m:isPlayer() then
		return m
	end
	return nil
end

-- ---------------------------------------------------------------- tables, server_config
local function ensureTables()
	for _, sql in ipairs(K.schemaSql(T_)) do
		db.query(sql)
	end
end

local function getConfig(key)
	local id = db.storeQuery("SELECT `value` FROM `server_config` WHERE `config` = " .. esc(key))
	if not id then
		return nil
	end
	local v = result.getString(id, "value")
	result.free(id)
	return tonumber(v)
end

local function configSql(key, value)
	return string.format("INSERT INTO `server_config` (`config`, `value`) VALUES (%s, %s) ON DUPLICATE KEY UPDATE " ..
		"`value` = VALUES(`value`)", esc(key), esc(tostring(value)))
end

local function setConfig(key, value)
	db.query(configSql(key, value))
end

-- ---------------------------------------------------------------- NPC sales (O1312)
-- what the NPC shops paid this character since the last time, into the hour in memory; staff and tester bots: dropped
function T.npcTake(player)
	local ok, sold = pcall(ChaosNpcGold.take, player)
	if not ok then
		return log("npc sales: " .. tostring(sold))
	end
	if sold and counted(player) then
		for _, s in ipairs(sold) do
			K.addEconomy(T.acc, "faucet", "npc", K.bandOf(s.level, cfg.bands) or "?", s.gold)
			K.addGold(T.acc, s.band, vocOf(player), "npc", s.gold)
		end
	end
end

-- at the start, nobody online yet: the sales a crash left in the saved characters. Those up to the last written hour are in
-- it already (T.flush takes from everybody online first), so none counts twice
function T.npcLeft()
	local ok, err = pcall(function()
		local real = string.format("`p`.`group_id` < %d", cfg.staffGroup or 4)
		if Chaos.notTesterSql then
			real = real .. " AND " .. Chaos.notTesterSql("`p`")
		end
		for _, sql in ipairs(K.npcLeftSql(T_, ChaosNpcGold, cfg.bands, getConfig(cfg.npcKey) or 0, real, esc)) do
			if db.query(sql) == false then
				error("refused by the database")
			end
		end
	end)
	if not ok then
		db.query("ROLLBACK")
		log("npc sales left: " .. tostring(err))
	end
end

-- ---------------------------------------------------------------- the hour
function T.flush(sync)
	for _, player in ipairs(Game.getPlayers()) do
		T.npcTake(player)
	end
	local acc = T.acc
	local n = 0
	for _, sql in ipairs(K.flushSql(acc, T_, esc)) do
		if sync then
			db.query(sql)
		else
			db.asyncQuery(sql)
		end
		n = n + 1
	end
	(sync and db.query or db.asyncQuery)(configSql(cfg.npcKey, os.time())) -- after its rows: the NPC sales up to now are written
	T.acc = K.newAcc(K.hourOf(os.time()))
	return n
end

-- once a day (also over restarts): hourly rows older than hourlyDays become daily rows, old daily rows go
function T.rollup(now, force)
	local today = K.dayOf(now or os.time())
	if not force and (getConfig(cfg.rollupKey) or 0) >= today then
		return false
	end
	local ok, err = pcall(function()
		for _, sql in ipairs(K.rollupSql(T_, today - cfg.hourlyDays * 86400, today - cfg.dailyDays * 86400)) do
			db.query(sql)
		end
	end)
	if not ok then
		db.query("ROLLBACK")
		log("rollup failed: " .. tostring(err))
		return false
	end
	setConfig(cfg.rollupKey, today)
	return true
end

-- a new hour: the last one is written (asynchronously), a new day rolls the old rows up
function T.rotate(now)
	now = now or os.time()
	local hour = K.hourOf(now)
	if hour == T.acc.hour then
		return false
	end
	local newDay = K.dayOf(hour) ~= K.dayOf(T.acc.hour)
	T.flush(false)
	if newDay then
		T.rollup(now)
	end
	return true
end

function T.economy(player, flow, source, gold)
	if cfg.enabled == false or not counted(player) then
		return false
	end
	T.rotate()
	if flow == "faucet" then
		K.addGold(T.acc, K.bandOf(player:getLevel(), cfg.goldBands), vocOf(player), source, gold) -- O1313
	end
	return K.addEconomy(T.acc, flow, source, bandOf(player), gold)
end

-- ---------------------------------------------------------------- sample: online and hunting
function T.sample(now)
	now = now or os.time()
	T.rotate(now)
	local H = ChaosHunt
	local online, seen = {}, {}
	for _, player in ipairs(Game.getPlayers()) do
		T.npcTake(player)
		if counted(player) then
			local guid, band, voc = player:getGuid(), bandOf(player), vocOf(player)
			seen[guid] = true
			online[#online + 1] = {band = band, voc = voc}
			local s = H and H.sessions and H.sessions[guid]
			if s then
				local cur = {exp = s.exp, loot = s.lootValue, sup = s.supplyValue, kills = s.killCount,
					elapsed = H.elapsed and H.elapsed(s, now) or 0}
				local d = K.huntDelta(T.last[guid], cur, cfg.sampleSeconds)
				T.last[guid] = cur
				K.addHunt(T.acc, band, voc, guid, d)
				if d.secs > 0 or d.kills > 0 then
					local pos = player:getPosition()
					local label
					if Chaos.instanceAt then
						local _, l = Chaos.instanceAt(pos)
						label = l
					end
					K.addArea(T.acc, T.huntAt({x = pos.x, y = pos.y, z = pos.z}, label), band, guid, d)
					if not label then
						K.addPlace(T.acc, pos, cfg.placeCell, 0, d.secs)
					end
				end
				K.addEconomy(T.acc, "faucet", "loot", band, d.loot)
				K.addEconomy(T.acc, "sink", "supplies", band, d.sup)
				local fine = K.bandOf(player:getLevel(), cfg.goldBands) -- O1313
				K.addGold(T.acc, fine, voc, "supplies", d.sup)
				K.addGold(T.acc, fine, voc, "secs", d.secs)
			end
		end
	end
	for guid in pairs(T.last) do
		if not seen[guid] then
			T.last[guid] = nil -- logged out: the next login starts from a fresh base
		end
	end
	K.addOnline(T.acc, online)
	return #online
end

-- ---------------------------------------------------------------- hooks (wrapped public functions)
-- tbl[name] runs as before; after(results, ...) runs behind it, guarded; once per flag (wrapchain_core.lua)
function T.wrap(tbl, name, flag, after)
	return ChaosWrapChain.wrap(tbl, name, flag, function(res, ...)
		if cfg.enabled ~= false then
			after(res, ...)
		end
	end, log)
end

-- the display name of a records board variant ("wb_time" + "ashmaw" -> the boss's name)
local function variantName(board, key)
	local R = ChaosRecords
	local b = R and R.byKey and R.byKey[board]
	for _, v in ipairs(b and b.variants or {}) do
		if v.key == key then
			return v.name or key
		end
	end
	return key
end

-- records.lua R.submit(run) -> true, slot when the run counted
local function onRecordRun(res, run)
	if not res[1] or type(run) ~= "table" then
		return
	end
	local prefix = cfg.recordBosses[run.board]
	if not prefix then
		return
	end
	local members = run.members or {}
	local name = prefix
	if run.variant then
		name = prefix .. ": " .. tostring(variantName(run.board, run.variant))
	end
	T.rotate()
	K.addBoss(T.acc, K.clip(name, 64), K.partyOf(math.max(tonumber(run.size) or 0, #members), cfg.maxParty), run.value)
end

-- bossspawns.lua S.onDeath(creature, killer, mostDamageKiller): a tracked map boss died
local function onMapBoss(res, creature)
	if not creature then
		return
	end
	local cid = creature:getId()
	local first = T.firstHit[cid]
	T.firstHit[cid] = nil
	local pos = creature:getPosition()
	if Chaos.instanceAt and Chaos.instanceAt(pos) then
		return -- instance bosses (world boss arena, raids, Ascended) come from the records
	end
	local players = {}
	for id in pairs(creature:getDamageMap() or {}) do
		local p = playerOf(Creature(id))
		if p then
			players[p:getId()] = true
		end
	end
	local n = K.count(players)
	if n == 0 then
		return
	end
	T.rotate()
	K.addBoss(T.acc, K.clip(Chaos.monsterTypeName(creature) or creature:getName(), 64), K.partyOf(n, cfg.maxParty),
		first and (os.time() - first) or nil)
end

local function onRespecPay(res, player, cost)
	if res[1] and (tonumber(cost) or 0) > 0 then
		T.economy(player, "sink", "respec", cost)
	end
end

local function onSellBag(res, player)
	local plan = res[1]
	if type(plan) == "table" and (tonumber(plan.gold) or 0) > 0 then
		T.economy(player, "faucet", "lootbag", plan.gold)
	end
end

function T.installHooks()
	T.wrap(ChaosRecords, "submit", "telemetryWrapped", onRecordRun)
	T.wrap(ChaosBossSpawns, "onDeath", "telemetryWrapped", onMapBoss)
	T.wrap(ChaosRespec, "pay", "telemetryWrapped", onRespecPay)
	T.wrap(ChaosAutoSell, "sellBag", "telemetryWrapped", onSellBag)
	if ChaosSpellEvents and ChaosSpellEvents.set then
		ChaosSpellEvents.set("cast", "telemetry", function(player, name)
			T.onCast(player, name)
		end)
	end
	if ChaosCombatLog and cfg.damage ~= false then
		ChaosCombatLog.dealtHook = T.onDamage
	end
end

-- O398: a hit the combat log gave to a character (its own or its summon's) on a monster
function T.onDamage(owner, amount)
	if cfg.enabled == false or cfg.damage == false or not counted(owner) then
		return
	end
	T.rotate()
	K.addDamage(T.acc, bandOf(owner), vocOf(owner), amount)
end

function T.onCast(player, name)
	if cfg.enabled == false or not counted(player) or type(name) ~= "string" or name == "" then
		return
	end
	T.castTick = T.castTick + 1
	if T.castTick % math.max(1, cfg.castSampleEvery or 1) ~= 0 then
		return
	end
	T.rotate()
	K.addCast(T.acc, vocOf(player), K.clip(name, 64), player:getGuid())
end

-- ---------------------------------------------------------------- deaths
-- the marks of the running map (data/lib/chaos_place.lua: a generated world's own, else data/chaos_poi.lua), read once
if not (ChaosPlace and ChaosPlace.marks) then
	dofile("data/lib/chaos_place.lua")
end
function T.marks()
	if T.poiMarks == nil then
		T.poiMarks = ChaosPlace.marks() or false
	end
	return T.poiMarks or {}
end

-- the campaign zone a position lies in, under the name of its mark (tools/world_places.py poi), or nil. A zone is far
-- wider than poiRange round its start (O1168)
function T.zoneName(pos)
	local C, CK = ChaosCampaign, ChaosCampaignCore
	if not (C and C.idx and CK and CK.zoneAt) then
		return nil
	end
	local ok, z = pcall(CK.zoneAt, C.idx, pos)
	if not (ok and z and z.name) then
		return nil
	end
	local lv = z.level
	return K.clip(z.name .. (lv and lv[2] and lv[2] > 0 and string.format(" (%d-%d)", lv[1], lv[2]) or ""), 64)
end

-- the hunt of a position: the instance's label, the campaign zone, the nearest hunting mark; nil in a town or on the road
function T.huntAt(pos, label)
	if label and label ~= "" then
		return K.huntAreaOf(pos, label, nil, cfg)
	end
	return T.zoneName(pos) or K.huntAreaOf(pos, nil, T.marks(), cfg)
end

function T.onDeath(player, killer, mostDamageKiller)
	if cfg.enabled == false or not counted(player) then
		return
	end
	local pos = player:getPosition()
	local label
	if Chaos.instanceAt then
		local _, l = Chaos.instanceAt(pos)
		label = l
	end
	local at = {x = pos.x, y = pos.y, z = pos.z}
	local area = not label and T.zoneName(at) or K.areaOf(at, label, T.marks(), cfg)
	local k = killer or mostDamageKiller
	local info, boss
	if k then
		if playerOf(k) then
			info = {player = true}
		else
			info = {monster = Chaos.monsterTypeName(k)}
			boss = T.isBoss(k) and info.monster
		end
	end
	T.rotate()
	K.addDeath(T.acc, bandOf(player), area, K.killerOf(info))
	K.addClassDeath(T.acc, bandOf(player), vocOf(player))
	if not label then
		K.addPlace(T.acc, pos, cfg.placeCell, 1, 0)
	end
	if boss then
		K.addFight(T.acc, K.clip(boss, 64), "fallen")
	end
end

local death = CreatureEvent("ChaosTelemetryDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	local ok, err = pcall(T.onDeath, creature, killer, mostDamageKiller)
	if not ok then
		log("death: " .. tostring(err))
	end
	return true
end
death:register()

-- O1149: a monster file with the boss flag
function T.isBoss(creature)
	local ok, b = pcall(function() return creature:isMonster() and creature:getType():isBoss() end)
	return ok and b and true or false
end

function T.fight(creature, what)
	T.rotate()
	return K.addFight(T.acc, K.clip(Chaos.monsterTypeName(creature) or creature:getName(), 64), what)
end

-- did a character that counts (no staff, no tester bot) hurt it? A summon's hits are its master's
function T.realFighter(creature)
	for cid in pairs(creature.getDamageMap and creature:getDamageMap() or {}) do
		local c = Creature(cid)
		local p = c and playerOf(c)
		if p and counted(p) then
			return true
		end
	end
	return false
end

local bossFall = CreatureEvent("ChaosTelemetryBossFall")
function bossFall.onDeath(creature)
	local ok, err = pcall(function()
		if T.realFighter(creature) then
			T.fight(creature, "kills")
		end
	end)
	if not ok then
		log("boss death: " .. tostring(err))
	end
	return true
end
bossFall:type("death")
bossFall:register()

-- the first hit of a player on a tracked map boss (the kill time)
local bossHit = CreatureEvent("ChaosTelemetryBossHit")
function bossHit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	-- the engine hands every handler after the first one a negative hit: any non-zero damage counts
	if attacker and not T.firstHit[creature:getId()] and primaryType ~= COMBAT_HEALING
			and ((primaryDamage or 0) ~= 0 or (secondaryDamage or 0) ~= 0) and playerOf(attacker) then
		T.firstHit[creature:getId()] = os.time()
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
bossHit:type("healthchange")
bossHit:register()

local spawn = EventCallback
spawn.onSpawn = function(self, position, startup, artificial)
	if cfg.enabled == false or self:getMaster() then
		return true
	end
	local S = ChaosBossSpawns
	local ok, idx = pcall(function() return S and S.ensure and S.ensure() end)
	local typeName = Chaos.monsterTypeName(self)
	if ok and idx and idx.byType and typeName and idx.byType[typeName:lower()] then
		self:registerEvent("ChaosTelemetryBossHit")
	end
	-- the reduced copy of a boss for the tester bots (testers_boss.lua) is no fight of the players (O1168)
	if T.isBoss(self) and not (ChaosTestersBoss and ChaosTestersBoss.creating) then
		self:registerEvent("ChaosTelemetryBossFall")
		local okF, err = pcall(T.fight, self, "seen")
		if not okF then
			log("boss spawn: " .. tostring(err))
		end
	end
	return true
end
spawn:register()

local login = CreatureEvent("ChaosTelemetryLogin")
function login.onLogin(player)
	player:registerEvent("ChaosTelemetryDeath")
	return true
end
login:type("login")
login:register()

-- O1312: the NPC sales since the last sample, before the character is saved
local logout = CreatureEvent("ChaosTelemetryLogout")
function logout.onLogout(player)
	if cfg.enabled ~= false then
		T.rotate()
		T.npcTake(player)
	end
	return true
end
logout:type("logout")
logout:register()

-- ---------------------------------------------------------------- clock
local think = GlobalEvent("ChaosTelemetrySample")
function think.onThink(interval)
	if cfg.enabled == false then
		return true
	end
	T.installHooks() -- again after a /reload of a wrapped script
	local ok, err = pcall(T.sample)
	if not ok then
		log("sample: " .. tostring(err))
	end
	-- boss first hits of creatures that are gone (left, despawned)
	for cid in pairs(T.firstHit) do
		if not Creature(cid) then
			T.firstHit[cid] = nil
		end
	end
	return true
end
think:interval(cfg.sampleSeconds * 1000)
think:register()

local startup = GlobalEvent("ChaosTelemetryStartup")
function startup.onStartup()
	if cfg.enabled == false then
		return true
	end
	ensureTables()
	T.installHooks()
	T.acc = K.newAcc(K.hourOf(os.time()))
	T.npcLeft()
	T.rollup(os.time())
	return true
end
startup:register()

local shutdown = GlobalEvent("ChaosTelemetryShutdown")
function shutdown.onShutdown()
	if cfg.enabled ~= false then
		pcall(T.flush, true) -- the hour so far, before the database goes
	end
	return true
end
shutdown:register()

local talk = TalkAction("/telemetry")
function talk.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return true
	end
	if Chaos.staffCommand and not Chaos.staffCommand(player, words, param, false) then
		return false
	end
	local acc = T.acc
	if tostring(param or ""):lower():match("flush") then
		local n = T.flush(false)
		player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("Telemetry: %d statement(s) written.", n))
		return false
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("Telemetry hour %s UTC: %d samples, buckets hunt %d, " ..
		"boss %d, deaths %d, casts %d, economy %d, hunts %d, classes %d; %d characters with a hunt base.",
		os.date("!%Y-%m-%d %H:00", acc.hour), acc.onlineSamples, K.count(acc.hunt), K.count(acc.boss), K.count(acc.deaths),
		K.count(acc.casts), K.count(acc.economy), K.count(acc.area), K.count(acc.class), K.count(T.last)))
	return false
end
talk:separator(" ")
talk:register()

pcall(T.installHooks)
