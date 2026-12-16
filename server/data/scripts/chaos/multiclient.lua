-- multiclient.lua: up to Chaos.multiClient.maxPerIp characters per IP (2), and the multi-client blocks.
-- Helpers and settings: Chaos.multiClient / Chaos.mcSiblings / Chaos.isMultiClient in chaos_constants.lua.
--   * login refused when the IP already has maxPerIp characters online, or when one of them is inside a dungeon
--     run or the Infinity Tower (dungeons.lua / infinitytower_run.lua refuse multi-clienting characters too)
--   * a multi-clienting character cannot attack players (melee, distance, runes, spells; the Chaos spells that
--     deal damage from their script check the same in ChaosSpell.canAttack)
-- The base server's own anti-mc login script (4 per IP) can stay; the lower limit wins.
-- Game.setStorageValue(Chaos.multiClient.offStorage, 1) switches the blocks off (not the login limit).
-- /ipallow (staff): a shared connection (a family, a flat, carrier NAT) may have allowMaxPerIp characters online, none
-- of them a multi-client, until the allowance ends; they still cannot attack one another (Chaos.mcAttackRefusal).
-- Kept in chaos_ip_allow (sql/chaos_ip_allow.sql) under a salted SHA-1 of the IP, never the IP; the salt is the
-- environment's CHAOS_MC_SALT (/etc/chaos/chaos.env), never the database. Staff name an online character, never an
-- address. The console never prints an address: one line per masked IP and reason a minute (Chaos.mcReport).
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/multiclient_core.lua")
local K = ChaosMultiClientCore
local mc = Chaos.multiClient
local TABLE = "chaos_ip_allow"
local LINE_SECS = 60
local SALT_MIN = 32

-- ---------------------------------------------------------------- the salt (environment only) and the keys
local function randomSalt()
	local f = io and io.open and io.open("/dev/urandom", "rb")
	local raw = f and f:read(32)
	if f then f:close() end
	if raw and #raw == 32 then
		return (raw:gsub(".", function(c) return string.format("%02x", c:byte()) end))
	end
	return K.sha1(table.concat({tostring(os.time()), tostring(os.clock()), tostring(math.random()), tostring({})}, "|"))
end

if not Chaos.mcSalt then
	local env = os.getenv and os.getenv("CHAOS_MC_SALT") or ""
	if #env >= SALT_MIN then
		Chaos.mcSalt, Chaos.mcSaltDurable = env, true
	else
		Chaos.mcSalt, Chaos.mcSaltDurable = randomSalt(), false
		print(string.format("[ChaosMC] CHAOS_MC_SALT is %s (/etc/chaos/chaos.env, %d characters or more): a random salt " ..
			"for this run, so /ipallow allowances end at the next restart", env == "" and "not set" or "too short", SALT_MIN))
	end
end

-- ip -> key, in this process only, while a character of the connection is online: the last logout drops it, a refused
-- login that leaves nobody of it online too, and a sweep every minute any address the engine's logout did not report
local keys, keyCount = {}, 0
function Chaos.mcIpKey(ip)
	local key = keys[ip]
	if key == nil then
		if keyCount >= 4096 then
			keys, keyCount = {}, 0
		end
		key = K.ipKey(ip, Chaos.mcSalt) or false
		keys[ip], keyCount = key, keyCount + 1
	end
	return key or nil
end

function Chaos.mcForgetIp(ip)
	if keys[ip] ~= nil then
		keys[ip], keyCount = nil, keyCount - 1
	end
end

-- true while the address is in the cache (tests/multiclient_test.lua)
function Chaos.mcIpCached(ip)
	return keys[ip] ~= nil
end

-- forgets the addresses with nobody online
local function sweepKeys()
	local live = {}
	for _, p in ipairs(Game.getPlayers()) do
		live[p:getIp()] = true
	end
	for ip in pairs(keys) do
		if not live[ip] then
			Chaos.mcForgetIp(ip)
		end
	end
end

local function forgetIfAlone(player)
	local ip = player:getIp()
	for _, other in ipairs(Game.getPlayers()) do
		if other ~= player and other:getIp() == ip then
			return
		end
	end
	Chaos.mcForgetIp(ip)
end

local function mask(ip)
	return K.maskIp(ip, Chaos.mcSalt, Chaos.mcIpKey(ip))
end

-- every character from the IP, blocks or not (the login limit always applies)
local function sameIp(player)
	local list = {}
	local ip = player:getIp()
	if ip == 0 or player:getGroup():getId() >= Chaos.multiClient.exemptGroup then
		return list
	end
	for _, other in ipairs(Game.getPlayers()) do
		if other ~= player and other:getIp() == ip then
			list[#list + 1] = other
		end
	end
	return list
end

-- ---------------------------------------------------------------- console lines
-- `event` is login_refused, refused or multi_client; `reason` the block (limit, instance, dungeon, tower, rift, pvp, login).
-- At most one line per IP and reason a minute; the next one says how many were dropped.
local lines, lastPrune = {}, 0

local function report(player, reason, event, online)
	local now, ip = os.time(), player:getIp()
	if now - lastPrune >= LINE_SECS then
		lastPrune = now
		K.prune(lines, now, LINE_SECS)
	end
	local pass, dropped = K.throttle(lines, (Chaos.mcIpKey(ip) or "none") .. "|" .. reason, now, LINE_SECS)
	if not pass then
		return false
	end
	print(string.format("[ChaosMC] %s reason=%s ip=%s account=%d online=%d allowed=%d dropped=%d", event or "refused", reason,
		mask(ip), player:getAccountId(), online or (#sameIp(player) + 1), Chaos.mcAllowedUntil(ip) > 0 and 1 or 0, dropped))
	return true
end
Chaos.mcReport = report

-- a group entering one instance (dungeons.lua startRun, infinitytower_run.lua, rift.lua enter) with 3 or more
-- characters of one allowed IP: a line for the staff, no block (a family may play together)
function Chaos.mcGroupNote(players, where)
	local byKey = {}
	for _, p in ipairs(players or {}) do
		local ip = p.getIp and p:getIp() or 0
		if ip ~= 0 and Chaos.mcAllowedUntil(ip) > 0 then
			local key = Chaos.mcIpKey(ip)
			local g = byKey[key] or {ip = ip, n = 0}
			g.n = g.n + 1
			byKey[key] = g
		end
	end
	for key, g in pairs(byKey) do
		if g.n >= 3 then
			local pass, dropped = K.throttle(lines, key .. "|group|" .. tostring(where), os.time(), LINE_SECS)
			if pass then
				print(string.format("[ChaosMC] allowed_group ip=%s count=%d where=%s dropped=%d", mask(g.ip), g.n, tostring(where),
					dropped))
			end
		end
	end
end

-- ---------------------------------------------------------------- allowances (chaos_ip_allow)
local function loadAllowances()
	local now = os.time()
	db.query("DELETE FROM `" .. TABLE .. "` WHERE `until_time` <= " .. now)
	local list = {}
	for _, r in ipairs(Chaos.select("SELECT `ip_hash`, `until_time`, `by_name`, `reason` FROM `" .. TABLE .. "`",
			{{"ip_hash", "s"}, {"until_time", "n"}, {"by_name", "s"}, {"reason", "s"}})) do
		list[r.ip_hash] = {untilTime = r.until_time, by = r.by_name, reason = r.reason}
	end
	Chaos.ipAllow = list
end

-- an allowance past its end goes from the table when it is next seen (a login of its IP, the list), not only at startup
local function expire(key, now)
	local a = key and Chaos.ipAllow[key]
	if a and a.untilTime <= now then
		db.query("DELETE FROM `" .. TABLE .. "` WHERE `ip_hash` = " .. db.escapeString(key) .. " AND `until_time` <= " .. now)
		Chaos.ipAllow[key] = nil
	end
end

-- the online characters of the connection carry the allowance end for the spells' Lua state
local function markOnline(key, untilTime)
	for _, p in ipairs(Game.getPlayers()) do
		if Chaos.mcIpKey(p:getIp()) == key then
			p:setStorageValue(mc.allowStorage, untilTime)
		end
	end
end

local function onlineOf(key)
	local n = 0
	for _, p in ipairs(Game.getPlayers()) do
		if Chaos.mcIpKey(p:getIp()) == key then
			n = n + 1
		end
	end
	return n
end

-- ip: the address behind a named character (for the console mask), nil when the staff gave a #id
local function grant(key, ip, hours, by, reason)
	local untilTime = os.time() + hours * 3600
	local ok = db.query(string.format("INSERT INTO `%s` (`ip_hash`, `until_time`, `by_name`, `reason`, `created`) VALUES (%s, %d, %s, %s, %d) " ..
		"ON DUPLICATE KEY UPDATE `until_time` = VALUES(`until_time`), `by_name` = VALUES(`by_name`), `reason` = VALUES(`reason`), " ..
		"`created` = VALUES(`created`)", TABLE, db.escapeString(key), untilTime, db.escapeString(by), db.escapeString(reason), os.time()))
	if not ok then
		return nil
	end
	Chaos.ipAllow[key] = {untilTime = untilTime, by = by, reason = reason}
	markOnline(key, untilTime)
	print(string.format("[ChaosMC] ip_allow ip=%s hours=%d by=%s", ip and mask(ip) or ("#" .. K.keyId(key)), hours, by))
	return untilTime
end

local function revoke(key, by)
	if not db.query(string.format("DELETE FROM `%s` WHERE `ip_hash` = %s", TABLE, db.escapeString(key))) then
		return nil
	end
	local had = Chaos.ipAllow[key] ~= nil
	Chaos.ipAllow[key] = nil
	markOnline(key, 0)
	print(string.format("[ChaosMC] ip_revoke ip=#%s by=%s", K.keyId(key), by))
	return had
end

local function insideInstance(player)
	return (ChaosDungeonIsInside and ChaosDungeonIsInside(player))
		or (ChaosTowerRun and ChaosTowerRun.isInside and ChaosTowerRun.isInside(player))
		or (ChaosRift and ChaosRift.isInside and ChaosRift.isInside(player))
end

local login = CreatureEvent("ChaosMultiClientLogin")
function login.onLogin(player)
	local online = #sameIp(player)
	local ip = player:getIp()
	if ip ~= 0 then
		expire(Chaos.mcIpKey(ip), os.time())
	end
	local untilTime = Chaos.mcAllowedUntil(ip)
	local limit = K.loginLimit(untilTime, os.time(), mc)
	if online + 1 > limit then
		report(player, "limit", "login_refused", online)
		player:popupFYI(Chaos.t(player, "Only %d characters from the same connection can be online at once.", limit))
		forgetIfAlone(player)
		return false
	end
	player:setStorageValue(mc.allowStorage, untilTime)
	local siblings = Chaos.mcSiblings(player) -- empty while the blocks are switched off or the IP is allowed
	for _, other in ipairs(siblings) do
		if insideInstance(other) then
			report(player, "instance", "login_refused", online)
			player:popupFYI(Chaos.t(player, "%s (same connection) is in a dungeon or the Infinity Tower. Log in again when they are out.", other:getName()))
			forgetIfAlone(player)
			return false
		end
	end
	if #siblings > 0 then
		report(player, "login", "multi_client", #siblings + 1)
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player,
			"Another character from your connection is online: dungeons, the Infinity Tower and PvP are blocked for both (max %d characters).",
			Chaos.multiClient.maxPerIp))
	end
	return true
end
login:register()

-- the last character of a connection out: its address leaves the key cache
local logout = CreatureEvent("ChaosMultiClientLogout")
function logout.onLogout(player)
	forgetIfAlone(player)
	return true
end
logout:register()

local sweep = GlobalEvent("ChaosMultiClientSweep")
function sweep.onThink()
	sweepKeys()
	return true
end
sweep:interval(60000)
sweep:register()

local startup = GlobalEvent("ChaosMultiClientStartup")
function startup.onStartup()
	db.query("CREATE TABLE IF NOT EXISTS `" .. TABLE .. "` (`ip_hash` char(40) NOT NULL, `until_time` int unsigned NOT NULL, " ..
		"`by_name` varchar(32) NOT NULL DEFAULT '', `reason` varchar(128) NOT NULL DEFAULT '', `created` int unsigned NOT NULL, " ..
		"PRIMARY KEY (`ip_hash`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4")
	loadAllowances()
	return true
end
startup:register()

-- ---------------------------------------------------------------- /ipallow
local USAGE = "/ipallow <online character>, <hours 1-" .. mc.allowMaxHours .. ">, <reason> | /ipallow list | " ..
	"/ipallow revoke <online character or #id from the list>"

-- the key behind an online character (and its IP, for the console mask), or behind the #id of a running allowance; the
-- address itself never comes in or goes out
local function resolve(who)
	local id = who:match("^#(%x%x%x%x%x%x)$")
	if id then
		local found
		for key in pairs(Chaos.ipAllow) do
			if K.keyId(key) == id:lower() then
				if found then
					return nil, nil, "ambiguous"
				end
				found = key
			end
		end
		return found, nil
	end
	local target = Player(who)
	local ip = target and target:getIp() or 0
	if ip == 0 then
		return nil
	end
	return Chaos.mcIpKey(ip), ip
end

local talk = TalkAction("/ipallow")
function talk.onSay(player, words, param)
	-- the audit line keeps the words, never an address a staff member typed by mistake
	local allowed, staff = Chaos.staffCommand(player, words, (tostring(param or ""):gsub("%d+%.%d+%.%d+%.%d+", "<address>")), false)
	if not allowed or player:getGroup():getId() < mc.exemptGroup then
		return not staff
	end
	local say = function(text) player:sendTextMessage(MESSAGE_INFO_DESCR, text) end
	local args, why = K.parse(param, mc)
	if not args then
		say(why == "hours" and ("Hours must be a whole number from 1 to " .. mc.allowMaxHours .. ".")
			or why == "reason" and "Give a reason: the next staff member reads it in the list." or USAGE)
		return false
	end
	if args.cmd == "list" then
		local now, n = os.time(), 0
		for key, a in pairs(Chaos.ipAllow) do
			if a.untilTime > now then
				n = n + 1
				say(string.format("#%s: %d online, %.1f h left, by %s (%s)", K.keyId(key), onlineOf(key), (a.untilTime - now) / 3600,
					a.by, a.reason))
			else
				expire(key, now)
			end
		end
		if n == 0 then say("No connection is allowed.") end
		return false
	end
	local key, ip, err = resolve(args.who)
	if not key then
		say(err == "ambiguous" and ("Two allowances share " .. args.who .. ": name an online character instead.")
			or ("Not an online character or an #id from /ipallow list: " .. args.who))
		return false
	end
	local id = "#" .. K.keyId(key)
	if args.cmd == "revoke" then
		local had = revoke(key, player:getName())
		if had == nil then
			say("The database refused the change. Nothing was revoked.")
		else
			say(had and (id .. " is back to " .. mc.maxPerIp .. " characters.") or (id .. " had no allowance."))
		end
		return false
	end
	local untilTime = grant(key, ip, args.hours, player:getName(), args.reason)
	if not untilTime then
		say("The database refused the change. Nothing was allowed.")
		return false
	end
	say(string.format("%s, the connection of %s, may have %d characters online for %d h (until %s).%s", id, args.who,
		mc.allowMaxPerIp, args.hours, Chaos.date("%Y-%m-%d %H:%M", untilTime),
		Chaos.mcSaltDurable and "" or " CHAOS_MC_SALT is not set: it ends at the next restart."))
	return false
end
talk:separator(" ")
talk:register()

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

local lastNotice = {} -- player id -> os.time() of the last explanation (area spells check every tile)

local pvp = EventCallback
pvp.onTargetCombat = function(creature, target)
	local attacker = playerOf(creature)
	local refusal = attacker and target and target:isPlayer() and target ~= attacker and Chaos.mcAttackRefusal(attacker, target)
	if refusal then
		local id = attacker:getId()
		if (lastNotice[id] or 0) + 2 <= os.time() then
			lastNotice[id] = os.time()
			report(attacker, "pvp")
			attacker:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(attacker, refusal))
		end
		return RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER
	end
	return RETURNVALUE_NOERROR
end
pvp:register()
