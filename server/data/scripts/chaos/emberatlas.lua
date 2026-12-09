-- Ember Atlas (O871 phase 3, docs/ENDGAME_ATLAS.md section 2): engine glue. Rules: emberatlas_core.lua; numbers and the
-- tree: emberatlas_config.lua; client: game_emberatlas (extended opcode ChaosOpcodes.emberAtlas = 184).
-- server/README.md "Ember Atlas (O871 phase 3)".
--
-- Ships OFF (emberatlas_config.lua enabled = false): nothing is sent, the opcode answers nothing, no table is made.
-- When on, a character above minLevel gets a `hello` at login (the client then adds the Adventure > Ember Atlas card).
-- The points are read, never written: the Rift and Waystone regions from the two old atlases (ChaosAtlas.get,
-- ChaosWaystoneAtlas.get), the Descent, Tower and Pocket regions from chaos_descent_players, chaos_tower_players and
-- chaos_pocketboss. Only the allocation is ours: one row per character in chaos_ember_atlas (sql/chaos_ember_atlas.sql;
-- made here when missing).
--
-- ChaosEmberAtlas.effects(player, region) gives the region's capped modifiers and keystone (emberatlas_core.lua
-- E.effects). While on, every region's run reads it through one guarded call and the two old trees stop applying:
-- the rift (atlas.lua R.hooks.atlasMods -> X.riftMods), the waystones (waystone_atlas.lua WA.beginRun -> X.waystoneMods),
-- the Descent, the Tower and the pockets (X.levers in descent.lua, infinitytower_run.lua, pocketboss.lua). Pinnacle
-- fragments come only from the deep sites of a junction's two regions (pinnacle.lua PN.grantClear -> X.pinnacleRoll;
-- X.deepClear for the Descent, the Tower and the world pockets), whole Omen keys replace Omen fragments (rift.lua).
-- Off, X.on() is false and every call site keeps today's path.
--
-- Protocol (JSON {action, data}):
--   client -> server  open {tree} | alloc {id} | refund {id, pay = gold|orb} | reset {pay = gold|orb}
--   server -> client  hello {} | tree {...} (chunked, once per login) | state {...}
-- Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/emberatlas_core.lua")
ChaosEmberAtlasConfig = ChaosEmberAtlasConfig or dofile("data/scripts/chaos/emberatlas_config.lua")

ChaosEmberAtlas = ChaosEmberAtlas or {}
local X = ChaosEmberAtlas
local E = ChaosEmberAtlasCore
local cfg = ChaosEmberAtlasConfig
X.config = cfg
local OPCODE = ChaosOpcodes and ChaosOpcodes.emberAtlas or cfg.opcode
local TABLE = (Chaos.tables and Chaos.tables.emberAtlas) or cfg.table
local ST = (Chaos.storage and Chaos.storage.emberAtlas) or cfg.storage

X.state = X.state or {} -- guid -> {alloc = {[id] = true}, freeUsed, first}
X.treeSent = X.treeSent or {} -- player id -> true once the tree went out this login

local function log(text)
	print("[Chaos ember atlas] " .. text)
end

-- ======================================================================== database
local tableReady = false
local function ensureTable()
	if not tableReady then
		tableReady = db.query("CREATE TABLE IF NOT EXISTS `" .. TABLE .. "` (`player_id` int(11) NOT NULL, " ..
			"`nodes` varchar(2048) NOT NULL DEFAULT '', `updated` int(10) unsigned NOT NULL DEFAULT 0, " ..
			"PRIMARY KEY (`player_id`), CONSTRAINT `chaos_ember_atlas_player_fk` FOREIGN KEY (`player_id`) REFERENCES " ..
			"`players` (`id`) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8") and true
	end
	return tableReady
end

local function loadAlloc(guid)
	ensureTable()
	local alloc = {}
	local rid = db.storeQuery("SELECT `nodes` FROM `" .. TABLE .. "` WHERE `player_id` = " .. guid)
	if rid then
		alloc = E.decodeSet(result.getString(rid, "nodes"), true)
		result.free(rid)
	end
	return alloc
end

local function saveAlloc(guid, alloc)
	ensureTable()
	return db.query(string.format("INSERT INTO `%s` (`player_id`, `nodes`, `updated`) VALUES (%d, %s, %d) " ..
		"ON DUPLICATE KEY UPDATE `nodes` = VALUES(`nodes`), `updated` = VALUES(`updated`)",
		TABLE, guid, db.escapeString(E.encodeSet(alloc)), os.time()))
end

-- ======================================================================== the sites (read only)
local function one(query, columns)
	local ok, rows = pcall(Chaos.select, query, columns)
	return ok and rows and rows[1] or nil
end

-- the facts E.points takes, for one character
function X.facts(player)
	local guid = player:getGuid()
	local f = {descent = {}, tower = {}, pocket = {}}
	local A = ChaosAtlasCore
	if ChaosAtlas and ChaosAtlas.get and ChaosAtlasConfig and A then
		local ok = pcall(function()
			ChaosRiftConfig = ChaosRiftConfig or dofile("data/scripts/chaos/rift_config.lua")
			f.rift = A.earned(ChaosAtlasConfig, ChaosRiftConfig, ChaosAtlas.get(guid).done)
			f.riftMax = A.maxPoints(ChaosAtlasConfig, ChaosRiftConfig)
		end)
		if not ok then
			f.rift, f.riftMax = 0, 0
		end
	end
	local WC = ChaosWaystoneAtlasCore
	if ChaosWaystoneAtlas and ChaosWaystoneAtlas.get and WC then
		local ok = pcall(function()
			local wcfg, tcfg = ChaosWaystoneAtlas.config, ChaosWaystoneAtlas.tiersConfig()
			f.waystone = WC.earned(wcfg, tcfg, ChaosWaystoneAtlas.get(guid).done)
			f.waystoneMax = WC.maxPoints(wcfg, tcfg)
		end)
		if not ok then
			f.waystone, f.waystoneMax = 0, 0
		end
	end
	local T = Chaos.tables or {}
	local d = one(string.format("SELECT `best_depth`, `best_clear` FROM `%s` WHERE `player_id` = %d",
		T.descentPlayers or "chaos_descent_players", guid), {{"best_depth", "n"}, {"best_clear", "n"}})
	if d then
		f.descent = {best = d.best_depth, clear = d.best_clear}
	end
	local t = one(string.format("SELECT COALESCE(MAX(`best_floor`), 0) AS `b` FROM `%s` WHERE `player_id` = %d",
		T.towerPlayers or "chaos_tower_players", guid), {{"b", "n"}})
	if t then
		f.tower = {best = t.b}
	end
	local p = one(string.format("SELECT COUNT(*) AS `n`, COALESCE(SUM(`kills`), 0) AS `k` FROM `%s` WHERE `player_id` = %d " ..
		"AND `kills` > 0", T.pocketBoss or "chaos_pocketboss", guid), {{"n", "n"}, {"k", "n"}})
	if p then
		f.pocket = {bosses = p.n, kills = p.k}
	end
	return f
end

function X.points(player)
	return E.points(cfg, X.facts(player))
end

-- the state of a character (loaded once per login, made valid against the current config and points)
function X.get(player)
	local guid = player:getGuid()
	local st = X.state[guid]
	if not st then
		local alloc = loadAlloc(guid)
		local clean, changed = E.sanitize(cfg, alloc, X.points(player).earned)
		st = {alloc = clean, freeUsed = math.max(0, player:getStorageValue(ST + 1)),
			first = player:getStorageValue(ST) ~= 1}
		if changed then
			saveAlloc(guid, clean)
			log(string.format("player %d: allocation adjusted to the current atlas", guid))
		end
		X.state[guid] = st
	end
	return st
end

-- the modifiers of one region for a character (emberatlas_core.lua E.effects); empty while the atlas is off
function X.effects(player, region)
	if not cfg.enabled or not player then
		return {}
	end
	local ok, fx = pcall(function()
		return E.effects(cfg, X.get(player).alloc, region)
	end)
	return ok and fx or {}
end

-- ======================================================================== the regions' runs
-- Every region reads the atlas through one guarded call: `EA and EA.on() and EA.<fn>(...)`. While the atlas is off X.on()
-- is false and nothing below runs, so each run is exactly as before; while it is on, the Rift and Waystone runs take these
-- in place of their old atlases (one source of bonuses, not both).
function X.on()
	return cfg.enabled == true
end

-- the levers of the Descent, the Tower or the pockets for one character (emberatlas_core.lua E.descentLevers ...); nil off
function X.levers(player, region)
	local f = E.LEVERS[region]
	if not X.on() or not player or not f then
		return nil
	end
	return f(X.effects(player, region))
end

-- rift_core.lua R.hooks.atlasMods while the atlas is on (atlas.lua): the Ember Atlas's rift modifiers
function X.riftMods(player, ctx)
	if not X.on() or not player then
		return nil
	end
	return E.riftMods(X.effects(player, "rift"), ctx)
end

-- an online character by guid (the waystone opener)
local function playerOfGuid(guid)
	guid = tonumber(guid)
	if not guid or not Game or not Game.getPlayers then
		return nil
	end
	for _, p in ipairs(Game.getPlayers() or {}) do
		if p:getGuid() == guid then
			return p
		end
	end
	return nil
end
X.playerOfGuid = playerOfGuid

-- waystone_atlas.lua WA.beginRun while the atlas is on: the opener's waystone effects (nil: the opener is not online)
function X.waystoneMods(guid)
	local p = X.on() and playerOfGuid(guid)
	if not p then
		return nil
	end
	return E.waystoneMods(X.effects(p, "waystone"))
end

-- pinnacle.lua PN.grantClear while the atlas is on: the fragments of one deep-site clear (emberatlas_core.lua E.pinnacleRoll)
function X.pinnacleRoll(pcfg, source, info, open, focus, rand, extra)
	return E.pinnacleRoll(cfg, pcfg, source, info, open, focus, rand, extra)
end

-- a deep-site clear of the Descent, the Tower or a pocket (descent.lua, infinitytower_run.lua, pocketboss.lua): Pinnacle
-- fragments for the character (pinnacle.lua PN.grantClear). Only while the atlas is on; returns the fragments given.
function X.deepClear(player, source, info)
	if not X.on() or not player or not (ChaosPinnacle and ChaosPinnacle.grantClear) then
		return 0
	end
	local ok, n = pcall(ChaosPinnacle.grantClear, player, source, info)
	return ok and tonumber(n) or 0
end

local function pinnacleNames(lang)
	local names = {}
	local ok, pc = pcall(function()
		return ChaosPinnacleConfig or dofile("data/scripts/chaos/pinnacle_config.lua")
	end)
	if ok and type(pc) == "table" then
		for _, b in ipairs(pc.bosses or {}) do
			names[b.key] = b.name
		end
	end
	return names
end

local function sendState(player, msg)
	local st = X.get(player)
	local lang = Chaos.lang and Chaos.lang(player) or "en"
	Chaos.send(player, OPCODE, "state", E.statePayload(cfg, st, X.points(player), lang,
		msg and Chaos.tx(player, msg) or msg))
end

-- ======================================================================== actions
local function charge(player, price, pay)
	if price.free then
		return true
	end
	if pay == "orb" then
		local r = cfg.respec
		if player:getItemCount(r.orbItem) < price.orbs then
			return false, Chaos.t(player, "You need %d %s.", price.orbs, r.orbName)
		end
		if not player:removeItem(r.orbItem, price.orbs) then
			return false, Chaos.t(player, "The orbs could not be taken.")
		end
		return true
	end
	if price.gold <= 0 then
		return true
	end
	if not Chaos.pay(player, price.gold) then
		return false, Chaos.t(player, "You need %d gold (carried or in the bank).", price.gold)
	end
	return true
end

local REASONS = {
	unknown = "That node does not exist.", held = "You hold that node already.",
	points = "Not enough atlas points: complete new sites to earn more.",
	keystone = "You can hold only one keystone. Refund the other first.",
	path = "That node is not connected to your atlas.", ["not held"] = "You do not hold that node."
}

local function onAlloc(player, data)
	local st = X.get(player)
	local id = Chaos.toInt(data and data.id, 1, 100000)
	local points = X.points(player).earned - E.spent(cfg, st.alloc)
	local ok, why = E.canAllocate(cfg, st.alloc, id, points)
	if not ok then
		return sendState(player, REASONS[why] or why)
	end
	st.alloc[id] = true
	saveAlloc(player:getGuid(), st.alloc)
	sendState(player)
end

local function onRefund(player, data)
	local st = X.get(player)
	local id = Chaos.toInt(data and data.id, 1, 100000)
	local ok, why = E.canRefund(cfg, st.alloc, id)
	if not ok then
		return sendState(player, why == "path" and "Other nodes depend on that one: refund them first." or (REASONS[why] or why))
	end
	local paid, err = charge(player, E.refundPrice(cfg, 1), data.pay)
	if not paid then
		return sendState(player, err)
	end
	st.alloc[id] = nil
	saveAlloc(player:getGuid(), st.alloc)
	sendState(player, "Node refunded.")
end

local function onReset(player, data)
	local st = X.get(player)
	if E.count(st.alloc) == 0 then
		return sendState(player, "Your atlas is empty.")
	end
	local price = E.resetPrice(cfg, st.alloc, st.freeUsed)
	local paid, err = charge(player, price, data.pay)
	if not paid then
		return sendState(player, err)
	end
	if price.free then
		st.freeUsed = st.freeUsed + 1
		player:setStorageValue(ST + 1, st.freeUsed)
	end
	st.alloc = {}
	saveAlloc(player:getGuid(), st.alloc)
	sendState(player, "Every node refunded.")
end

local ext = CreatureEvent("ChaosEmberAtlasExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	-- off: a message is read and dropped (no answer, no database)
	if not msg or not cfg.enabled then
		return
	end
	if Chaos.limited and Chaos.limited(player, "emberatlas", cfg.requestMs) then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if player:getLevel() < (cfg.minLevel or 1) then
		if msg.action == "open" then
			player:sendTextMessage(MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR,
				Chaos.t(player, "The Ember Atlas opens at level %d.", cfg.minLevel))
		end
		return
	end
	local ok, err = pcall(function()
		if msg.action == "open" then
			if not X.treeSent[player:getId()] or data.tree then -- tree = true: the client has none (a module reload)
				X.treeSent[player:getId()] = true
				local lang = Chaos.lang and Chaos.lang(player) or "en"
				Chaos.sendChunked(player, OPCODE, json.encode({action = "tree",
					data = E.treePayload(cfg, lang, pinnacleNames(lang))}))
			end
			sendState(player)
			local st = X.get(player)
			if st.first then -- the first open: every node is free to place (docs/ENDGAME_ATLAS.md 2.5)
				st.first = false
				player:setStorageValue(ST, 1)
			end
		elseif msg.action == "alloc" then
			onAlloc(player, data)
		elseif msg.action == "refund" then
			onRefund(player, data)
		elseif msg.action == "reset" then
			onReset(player, data)
		end
	end)
	if not ok then
		log("opcode: " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosEmberAtlasLogin")
function login.onLogin(player)
	player:registerEvent("ChaosEmberAtlasExtended")
	player:registerEvent("ChaosEmberAtlasLogout")
	X.treeSent[player:getId()] = nil
	X.state[player:getGuid()] = nil
	if cfg.enabled and player:getLevel() >= (cfg.minLevel or 1) then
		Chaos.send(player, OPCODE, "hello", {})
	end
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosEmberAtlasLogout")
function logout.onLogout(player)
	X.treeSent[player:getId()] = nil
	X.state[player:getGuid()] = nil
	return true
end
logout:type("logout")
logout:register()
