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
-- Kept in chaos_ip_allow (sql/chaos_ip_allow.sql), so it outlives restarts. Staff name an online character, never an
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

local function mask(ip)
	return K.maskIp(ip, Chaos.mcSalt)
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
	local pass, dropped = K.throttle(lines, ip .. "|" .. reason, now, LINE_SECS)
	if not pass then
		return false
	end
	print(string.format("[ChaosMC] %s reason=%s ip=%s account=%d online=%d allowed=%d dropped=%d", event or "refused", reason,
		mask(ip), player:getAccountId(), online or (#sameIp(player) + 1), Chaos.mcAllowedUntil(ip) > 0 and 1 or 0, dropped))
	return true
end
Chaos.mcReport = report

-- ---------------------------------------------------------------- allowances (chaos_ip_allow)
local function loadSalt()
	local row = Chaos.select("SELECT `value` FROM `server_config` WHERE `config` = 'chaos_mc_salt'", {{"value", "s"}})[1]
	if row and row.value ~= "" then
		Chaos.mcSalt = row.value
		return
	end
	local salt = string.format("%x%x", os.time(), math.random(0, 2147483646))
	if db.query("INSERT IGNORE INTO `server_config` (`config`, `value`) VALUES ('chaos_mc_salt', " .. db.escapeString(salt) .. ")") then
		row = Chaos.select("SELECT `value` FROM `server_config` WHERE `config` = 'chaos_mc_salt'", {{"value", "s"}})[1]
	end
	Chaos.mcSalt = row and row.value or salt
end

local function loadAllowances()
	local now = os.time()
	db.query("DELETE FROM `" .. TABLE .. "` WHERE `until_time` <= " .. now)
	local list = {}
	for _, r in ipairs(Chaos.select("SELECT `ip`, `until_time`, `by_name`, `reason` FROM `" .. TABLE .. "`",
			{{"ip", "n"}, {"until_time", "n"}, {"by_name", "s"}, {"reason", "s"}})) do
		list[r.ip] = {untilTime = r.until_time, by = r.by_name, reason = r.reason}
	end
	Chaos.ipAllow = list
end

-- the online characters of the IP carry the allowance end for the spells' Lua state
local function markOnline(ip, untilTime)
	for _, p in ipairs(Game.getPlayers()) do
		if p:getIp() == ip then
			p:setStorageValue(mc.allowStorage, untilTime)
		end
	end
end

local function grant(ip, hours, by, reason)
	local untilTime = os.time() + hours * 3600
	local ok = db.query(string.format("INSERT INTO `%s` (`ip`, `until_time`, `by_name`, `reason`, `created`) VALUES (%d, %d, %s, %s, %d) " ..
		"ON DUPLICATE KEY UPDATE `until_time` = VALUES(`until_time`), `by_name` = VALUES(`by_name`), `reason` = VALUES(`reason`), " ..
		"`created` = VALUES(`created`)", TABLE, ip, untilTime, db.escapeString(by), db.escapeString(reason), os.time()))
	if not ok then
		return nil
	end
	Chaos.ipAllow[ip] = {untilTime = untilTime, by = by, reason = reason}
	markOnline(ip, untilTime)
	print(string.format("[ChaosMC] ip_allow ip=%s hours=%d by=%s", mask(ip), hours, by))
	return untilTime
end

local function revoke(ip, by)
	if not db.query(string.format("DELETE FROM `%s` WHERE `ip` = %d", TABLE, ip)) then
		return nil
	end
	local had = Chaos.ipAllow[ip] ~= nil
	Chaos.ipAllow[ip] = nil
	markOnline(ip, 0)
	print(string.format("[ChaosMC] ip_revoke ip=%s by=%s", mask(ip), by))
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
	local untilTime = Chaos.mcAllowedUntil(ip)
	local limit = K.loginLimit(untilTime, os.time(), mc)
	if online + 1 > limit then
		report(player, "limit", "login_refused", online)
		player:popupFYI(Chaos.t(player, "Only %d characters from the same connection can be online at once.", limit))
		return false
	end
	player:setStorageValue(mc.allowStorage, untilTime)
	local siblings = Chaos.mcSiblings(player) -- empty while the blocks are switched off or the IP is allowed
	for _, other in ipairs(siblings) do
		if insideInstance(other) then
			report(player, "instance", "login_refused", online)
			player:popupFYI(Chaos.t(player, "%s (same connection) is in a dungeon or the Infinity Tower. Log in again when they are out.", other:getName()))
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

local startup = GlobalEvent("ChaosMultiClientStartup")
function startup.onStartup()
	db.query("CREATE TABLE IF NOT EXISTS `" .. TABLE .. "` (`ip` int unsigned NOT NULL, `until_time` int unsigned NOT NULL, " ..
		"`by_name` varchar(32) NOT NULL DEFAULT '', `reason` varchar(128) NOT NULL DEFAULT '', `created` int unsigned NOT NULL, " ..
		"PRIMARY KEY (`ip`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4")
	loadSalt()
	loadAllowances()
	return true
end
startup:register()

-- ---------------------------------------------------------------- /ipallow
local USAGE = "/ipallow <online character>, <hours 1-" .. mc.allowMaxHours .. ">, <reason> | /ipallow list | " ..
	"/ipallow revoke <online character or #id from the list>"

-- the IP behind an online character, or behind the #id of a running allowance; the IP itself never comes in or goes out
local function resolveIp(who)
	local id = who:match("^#(%x%x%x%x%x%x)$")
	if id then
		for ip in pairs(Chaos.ipAllow) do
			if K.ipId(ip, Chaos.mcSalt) == id:lower() then
				return ip
			end
		end
		return nil
	end
	local target = Player(who)
	return target and target:getIp() ~= 0 and target:getIp() or nil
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
		for ip, a in pairs(Chaos.ipAllow) do
			if a.untilTime > now then
				n = n + 1
				say(string.format("#%s (%s): %.1f h left, by %s (%s)", K.ipId(ip, Chaos.mcSalt), mask(ip), (a.untilTime - now) / 3600,
					a.by, a.reason))
			else
				Chaos.ipAllow[ip] = nil
			end
		end
		if n == 0 then say("No connection is allowed.") end
		return false
	end
	local ip = resolveIp(args.who)
	if not ip then
		say("Not an online character or an #id from /ipallow list: " .. args.who)
		return false
	end
	local id = "#" .. K.ipId(ip, Chaos.mcSalt)
	if args.cmd == "revoke" then
		local had = revoke(ip, player:getName())
		if had == nil then
			say("The database refused the change. Nothing was revoked.")
		else
			say(had and (id .. " is back to " .. mc.maxPerIp .. " characters.") or (id .. " had no allowance."))
		end
		return false
	end
	local untilTime = grant(ip, args.hours, player:getName(), args.reason)
	if not untilTime then
		say("The database refused the change. Nothing was allowed.")
		return false
	end
	say(string.format("%s, the connection of %s, may have %d characters online for %d h (until %s).", id, args.who,
		mc.allowMaxPerIp, args.hours, Chaos.date("%Y-%m-%d %H:%M", untilTime)))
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
