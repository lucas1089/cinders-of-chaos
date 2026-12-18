-- Server save countdown with walk lock (O889, client game_savewatch; server/README.md "Server save countdown (O889)").
-- The base server warns of its daily save with a broadcast every minute ("Server is saving game in 5 minute(s). Please
-- logout."). This file listens to those broadcasts (Game.broadcastMessage is wrapped once; the text goes out as before)
-- and tells every client how many seconds are left (opcode 175): the client shows a toast, a timer, and in the last
-- seconds an overlay. lockSeconds before the save every online character stands still (changeSpeed by minus its speed,
-- given back by the same amount when no shutdown came). The stop file (stop_request.lua: the packages' stop scripts and
-- chaos-ctl.sh, the automatic update of O767 at the save) calls ChaosServerSave.announce with its grace time.
-- Assumed engine API (TFS 1.4): Game.broadcastMessage, Game.getPlayers, addEvent / stopEvent, Creature:getSpeed,
-- Creature:changeSpeed, CreatureEvent login / logout.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/server_save_core.lua")

ChaosServerSave = ChaosServerSave or {}
local X = ChaosServerSave
local K = ChaosServerSaveCore
X.config = dofile("data/scripts/chaos/server_save_config.lua")
local cfg = X.config
local OPCODE = ChaosOpcodes.serverSave or cfg.opcode
X.locked = X.locked or {} -- player id -> the speed delta applied
X.events = X.events or {}

for _, p in ipairs(K.validate(cfg)) do
	print("[server_save] " .. p)
end

local function now()
	return os.time()
end

local function players()
	return Game.getPlayers and Game.getPlayers() or {}
end

local function cancel()
	for k, id in pairs(X.events) do
		if stopEvent then
			pcall(stopEvent, id)
		end
		X.events[k] = nil
	end
end

-- no attack while held (pacified: the engine refuses melee, distance hits, aggressive spells and runes), so nobody deals
-- free damage while immune. It lasts at most to the release time (K.pacifyMs) and is taken off at the release, the
-- logout and a login outside the lock: it never outlives the lock.
local pacify = Condition and CONDITION_PACIFIED and Condition(CONDITION_PACIFIED, CONDITIONID_DEFAULT) or nil
if pacify then
	pacify:setParameter(CONDITION_PARAM_SUBID, K.PACIFY_SUBID)
end

local function unpacify(player)
	if CONDITION_PACIFIED and player.removeCondition then
		player:removeCondition(CONDITION_PACIFIED, CONDITIONID_DEFAULT, K.PACIFY_SUBID, true)
	end
end
X.unpacify = unpacify

local function lockPlayer(player)
	local id = player:getId()
	if X.locked[id] then
		return
	end
	local delta = K.lockDelta(player:getSpeed())
	if delta ~= 0 then
		player:changeSpeed(delta)
	end
	X.locked[id] = delta
	local ms = K.pacifyMs(X.cd, now())
	if pacify and ms > 0 then
		pacify:setTicks(ms)
		player:addCondition(pacify)
	end
	-- the shield last in the character's event list, so a damage event that runs after it cannot add to the zeroed hit;
	-- also on a character online since before a script reload
	for _, name in ipairs({"ChaosServerSaveShield", "ChaosServerSaveShieldMana"}) do
		if player.unregisterEvent then
			player:unregisterEvent(name)
		end
		player:registerEvent(name)
	end
end

local function unlockPlayer(player)
	local id = player:getId()
	local delta = X.locked[id]
	unpacify(player)
	if delta == nil then
		return
	end
	X.locked[id] = nil
	if delta ~= 0 then
		player:changeSpeed(-delta)
	end
end

function X.lock()
	if not X.cd then
		return 0
	end
	local left = math.max(0, X.cd.saveAt - now())
	local n = 0
	for _, p in ipairs(players()) do
		lockPlayer(p)
		Chaos.send(p, OPCODE, "locked", {s = left})
		n = n + 1
	end
	return n
end

function X.release()
	X.cd = nil
	cancel()
	for _, p in ipairs(players()) do
		unlockPlayer(p)
		Chaos.send(p, OPCODE, "clear", {})
	end
	X.locked = {}
end

-- a countdown of `seconds` from now (kind "save" or "stop"): every client is told, the lock and the release are timed
function X.announce(seconds, kind)
	if not cfg.enabled then
		return nil
	end
	local t = now()
	X.cd = K.countdown(cfg, t, seconds, kind)
	cancel()
	local msg = K.message(cfg, X.cd, t)
	for _, p in ipairs(players()) do
		Chaos.send(p, OPCODE, "save", msg)
	end
	if addEvent then
		local lockIn = math.max(0, X.cd.lockAt - t)
		X.events.lock = addEvent(function()
			X.events.lock = nil
			pcall(X.lock)
		end, lockIn * 1000)
		X.events.release = addEvent(function()
			X.events.release = nil
			pcall(X.release)
		end, math.max(1, X.cd.releaseAt - t) * 1000)
	end
	return X.cd
end

-- whether the daily save closes the server (config.lua serverSaveShutdown / serverSaveClose); nil when unknown
local function saveCloses()
	if not (configManager and configManager.getBoolean and configKeys) then
		return nil
	end
	local ok, closes = pcall(function()
		return configManager.getBoolean(configKeys.SERVER_SAVE_SHUTDOWN) or configManager.getBoolean(configKeys.SERVER_SAVE_CLOSE)
	end)
	if not ok then
		return nil
	end
	return closes and true or false
end

-- the broadcast hook: the text goes out first, then a save warning starts or moves the countdown. A save that keeps
-- the server open (the hourly autosave, a daily save without shutdown) is no countdown: nobody is held.
function X.onBroadcast(text)
	local m = K.minutesOf(cfg, text)
	if m and K.keepsPlaying(cfg, text, saveCloses()) then
		return nil
	end
	if m then
		X.announce(m * 60, "save")
	end
	return m
end

if Game and Game.broadcastMessage and not X.wrapped then
	X.wrapped = true
	local raw = Game.broadcastMessage
	X.rawBroadcast = raw
	Game.broadcastMessage = function(text, ...)
		local res = raw(text, ...)
		local ok, err = pcall(X.onBroadcast, text)
		if not ok then
			print("[server_save] " .. tostring(err))
		end
		return res
	end
end

-- no damage while the lock holds the character (K.immune: its lock entry and the lock phase, both read at the hit)
function X.isImmune(creature)
	if not creature or not creature.getId then
		return false
	end
	return K.immune(X.locked[creature:getId()], X.cd, now())
end

-- a hit from a held character or from its summon: no damage either (the pacify stops its own attacks; this covers
-- what is already on its way, a summon, a hit the engine lets through)
function X.attackerImmune(attacker)
	if not attacker then
		return false
	end
	if X.isImmune(attacker) then
		return true
	end
	local master = attacker.getMaster and attacker:getMaster() or nil
	return master ~= nil and X.isImmune(master)
end

local healing = COMBAT_HEALING
local function shieldHit(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local immune = X.isImmune(creature) or X.attackerImmune(attacker)
	return K.shield(immune, primaryDamage, primaryType, secondaryDamage, secondaryType, healing)
end

local shield = CreatureEvent("ChaosServerSaveShield")
shield.onHealthChange = shieldHit
shield:type("healthchange")
shield:register()

local shieldMana = CreatureEvent("ChaosServerSaveShieldMana")
shieldMana.onManaChange = shieldHit
shieldMana:type("manachange")
shieldMana:register()

local login = CreatureEvent("ChaosServerSaveLogin")
function login.onLogin(player)
	player:registerEvent("ChaosServerSaveLogout")
	player:registerEvent("ChaosServerSaveShield")
	player:registerEvent("ChaosServerSaveShieldMana")
	local t = now()
	local msg = K.message(cfg, X.cd, t)
	if msg then
		Chaos.send(player, OPCODE, "save", msg)
		if K.phase(X.cd, t) == "lock" then
			lockPlayer(player)
			Chaos.send(player, OPCODE, "locked", {s = msg["in"]})
		end
	end
	-- a pacify left from a lock this character logged out of (the condition is saved with it) goes outside a lock
	if K.phase(X.cd, t) ~= "lock" then
		unpacify(player)
	end
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosServerSaveLogout")
function logout.onLogout(player)
	-- the speed change is not saved with the character: forgetting it is enough; the pacify is saved, so it goes
	X.locked[player:getId()] = nil
	unpacify(player)
	return true
end
logout:type("logout")
logout:register()
