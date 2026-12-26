-- Realm War (O864, docs/GUERRA_DOS_REINOS.md; client game_realmwar, extended opcode ChaosOpcodes.realmWar = 158).
-- Every week Heaven and Hell fight over the 9 zones of the Frontier. A player of level 1500+ picks a side (account-wide,
-- a season character its own); what they already do at the end game scores for it. Pure logic: realmwar_core.lua (tests:
-- server/tests/realmwar_test.lua, this file on a mocked engine: server/tests/realmwar_engine_test.lua); numbers:
-- realmwar_config.lua; model: server/tools/realm_war_model.py; overview: server/README.md "Realm War (O864)".
-- Tables: chaos_realmwar_side / _points / _zones / _weeks (server/sql/chaos_realmwar.sql; also created at startup).
--
-- OFF until the owner switches it on (realmwar_config.lua enabled = false): then no table is touched, no NPC placed,
-- no boss spawned, the opcode answers nothing and every hook below returns at once.
--
-- Public hooks (the sources call them with one guarded line; each is a no-op while the war is off):
--   ChaosRealmWar.onSource(player, kind, level)   kind: "rift" (tier), "greater" (Greater tier above 15), "descent"
--                                                 (depth), "waystone" (tier, counted from XVI), "pinnacle", "invasion"
--                                                 (level = the player's share 0..1)
--   ChaosRealmWar.onFieldMatch(teams, winner)     battleground.lua finish: teams = {{player...}, {player...}}, winner 1 / 2
--   ChaosRealmWar.fieldSide(player)               battleground.lua: the side of a Frontier Field queue join (nil, why)
--   ChaosRealmWar.titlesOf(player)                ChaosTitles source "realmwar": the season titles with their plate frames
-- Season pass (seasonpass.lua O818): the "Realm War" weekly challenges count ChaosSeasonPass.progress(player, "rw_points" |
-- "rw_contract" | "rw_field" | "rw_boss", n) sent from here; seasonpass.lua shows that set only while the war is on.
-- Own events: death of a monster spawned in a Frontier zone box (kills), the realm bosses (spawn, hold, death), the
-- week turn (score, chests, bars, owners, queued side changes), the XP and loot buff of last week's winners.
--
-- Protocol (JSON {action, data}; server -> client with Chaos.send, Chaos.sendChunked over 8192 bytes; exact fields:
-- server/README.md "Realm War (O864)" and the client's game_realmwar):
--   client -> server  open | close | chooseSide {side, confirm} | cancelChange | support {zone} | contracts | claim |
--                     board {zone}
--   server -> client  state {...} (K.payload) | board {zone, rows} | msg {text, ok} | toast {kind, zone, side, text} |
--                     bars {zones = [{id, bar}], here} | npc {} (the Herald NPC)
-- Lua 5.1 / LuaJIT.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/realmwar_core.lua")
if not ChaosNpcPlace then
	pcall(dofile, "data/scripts/chaos/npc_place.lua")
end

Chaos.realmWarConfig = dofile("data/scripts/chaos/realmwar_config.lua")
local cfg = Chaos.realmWarConfig
local K = ChaosRealmWarCore
local OPCODE = ChaosOpcodes.realmWar or cfg.opcode
local T = cfg.tables

-- the pt-BR texts of the config, under the ones i18n_strings.lua already has
if ChaosI18n and ChaosI18n.strings then
	local pt = ChaosI18n.strings["pt-BR"]
	if pt then
		for en, tr in pairs(cfg.ptBR or {}) do
			if pt[en] == nil then
				pt[en] = tr
			end
		end
		if ChaosI18n.resetMatchers then
			ChaosI18n.resetMatchers()
		end
	end
end

ChaosRealmWar = ChaosRealmWar or {}
local W = ChaosRealmWar
W.cfg = cfg
W.players = W.players or {} -- guid -> {e, row, rec, support, open, contracts, buffUntil, mc}
W.sides = W.sides or {} -- "owner:realm" -> side record
W.zones = W.zones or {} -- zone id -> {week, barStart, bar, owner, zp = {sky, hell}, add = {sky, hell}, boss, hold}
W.bossIds = W.bossIds or {} -- creature id -> zone id
W.totals = W.totals or {sky = {points = 0, active = 0}, hell = {points = 0, active = 0}}
W.lastLoser = W.lastLoser or ""
W.last = W.last or {week = 0, winner = ""}

local function log(text)
	print("[Chaos realmwar] " .. text)
end

local function try(name, fn, ...)
	local ok, res = pcall(fn, ...)
	if not ok then
		log(name .. ": " .. tostring(res))
		return nil
	end
	return res
end

local function on()
	return cfg.enabled == true
end
W.on = on

local function now()
	return os.time() + (W.offset or 0)
end

local function week()
	return K.week(now(), cfg)
end

local function lang(player)
	return Chaos.lang and Chaos.lang(player) or "en"
end

local function isPlayer(c)
	local ok, v = pcall(function() return c and c:isPlayer() end)
	return ok and v
end

local function q(sql)
	return db.query(sql)
end

-- the season pass's Realm War challenges (seasonpass_config.lua challenges.realmwar; a no-op without the pass)
local function passProgress(player, stat, n)
	local SP = ChaosSeasonPass
	if SP and SP.progress and n and n > 0 then
		local ok, err = pcall(SP.progress, player, stat, n)
		if not ok then
			log("season pass: " .. tostring(err))
		end
	end
end
W.passProgress = passProgress

-- ---------------------------------------------------------------- tables
local tablesReady = false
function W.ensureTables()
	if tablesReady then
		return true
	end
	local ok = q("CREATE TABLE IF NOT EXISTS `" .. T.side .. "` (`owner_id` int(11) NOT NULL, `realm` int(11) NOT NULL DEFAULT 0, " ..
		"`side` varchar(4) NOT NULL DEFAULT '', `season` int(11) NOT NULL DEFAULT 0, `used` int(11) NOT NULL DEFAULT 0, " ..
		"`pending` varchar(4) NOT NULL DEFAULT '', `chosen_at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`owner_id`, `realm`)) ENGINE=InnoDB DEFAULT CHARSET=utf8")
	ok = q("CREATE TABLE IF NOT EXISTS `" .. T.points .. "` (`player_id` int(11) NOT NULL, `week` int(10) unsigned NOT NULL, " ..
		"`side` varchar(4) NOT NULL DEFAULT '', `points` int(11) NOT NULL DEFAULT 0, `cap_pts` int(11) NOT NULL DEFAULT 0, " ..
		"`day` int(10) unsigned NOT NULL DEFAULT 0, `day_act` int(11) NOT NULL DEFAULT 0, `carry` int(11) NOT NULL DEFAULT 0, " ..
		"`field_wins` int(11) NOT NULL DEFAULT 0, `zones` varchar(128) NOT NULL DEFAULT '', `prog` varchar(32) NOT NULL DEFAULT '', " ..
		"`done` tinyint(3) unsigned NOT NULL DEFAULT 0, `support` tinyint(3) unsigned NOT NULL DEFAULT 0, " ..
		"`reward` varchar(12) NOT NULL DEFAULT '', `claimed` tinyint(1) NOT NULL DEFAULT 0, `tester` tinyint(1) NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`player_id`, `week`), KEY `week_side` (`week`, `side`), FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) " ..
		"ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8") and ok
	ok = q("CREATE TABLE IF NOT EXISTS `" .. T.zones .. "` (`zone` tinyint(3) unsigned NOT NULL, `week` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"`bar_start` int(11) NOT NULL DEFAULT 0, `bar` int(11) NOT NULL DEFAULT 0, `owner` varchar(4) NOT NULL DEFAULT '', " ..
		"`sky_points` int(11) NOT NULL DEFAULT 0, `hell_points` int(11) NOT NULL DEFAULT 0, `boss_side` varchar(8) NOT NULL DEFAULT '', " ..
		"`boss_alive` tinyint(1) NOT NULL DEFAULT 0, `boss_next` int(10) unsigned NOT NULL DEFAULT 0, `hold_sky` int(11) NOT NULL DEFAULT 0, " ..
		"`hold_hell` int(11) NOT NULL DEFAULT 0, PRIMARY KEY (`zone`)) ENGINE=InnoDB DEFAULT CHARSET=utf8") and ok
	-- boss_side holds "chaos" (the Chaos Angel): a table made before it had varchar(4)
	ok = q("ALTER TABLE `" .. T.zones .. "` MODIFY `boss_side` varchar(8) NOT NULL DEFAULT ''") and ok
	ok = q("CREATE TABLE IF NOT EXISTS `" .. T.weeks .. "` (`week` int(10) unsigned NOT NULL, `season` int(11) NOT NULL DEFAULT 1, " ..
		"`sky_points` int(11) NOT NULL DEFAULT 0, `hell_points` int(11) NOT NULL DEFAULT 0, `sky_active` int(11) NOT NULL DEFAULT 0, " ..
		"`hell_active` int(11) NOT NULL DEFAULT 0, `sky_avg` int(11) NOT NULL DEFAULT 0, `hell_avg` int(11) NOT NULL DEFAULT 0, " ..
		"`winner` varchar(4) NOT NULL DEFAULT '', `bonus` varchar(4) NOT NULL DEFAULT '', `settled_at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`week`)) ENGINE=InnoDB DEFAULT CHARSET=utf8") and ok
	tablesReady = ok and true or false
	return tablesReady
end

-- ---------------------------------------------------------------- sides
local function realmOf(player)
	local S = ChaosSeason
	if not (S and S.realmOf) then
		return 0
	end
	local ok, r = pcall(S.realmOf, player)
	return ok and tonumber(r) or 0
end

local function sideKey(row)
	return row.owner .. ":" .. row.realm
end

local function rowOf(player)
	return K.sideRow(cfg, player:getAccountId(), realmOf(player), player:getGuid())
end

function W.sideRec(row)
	local key = sideKey(row)
	local rec = W.sides[key]
	if rec then
		return rec
	end
	rec = K.newSide()
	local r = Chaos.select(string.format("SELECT `side`, `season`, `used`, `pending` FROM `%s` WHERE `owner_id` = %d AND `realm` = %d",
		T.side, row.owner, row.realm), {{"side", "s"}, {"season", "n"}, {"used", "n"}, {"pending", "s"}})[1]
	if r then
		rec.side, rec.season, rec.used, rec.pending = r.side or "", r.season or 0, r.used or 0, r.pending or ""
	end
	W.sides[key] = rec
	return rec
end

local function saveSide(row, rec)
	q(string.format("INSERT INTO `%s` (`owner_id`, `realm`, `side`, `season`, `used`, `pending`, `chosen_at`) VALUES " ..
		"(%d, %d, %s, %d, %d, %s, %d) ON DUPLICATE KEY UPDATE `side` = VALUES(`side`), `season` = VALUES(`season`), " ..
		"`used` = VALUES(`used`), `pending` = VALUES(`pending`), `chosen_at` = VALUES(`chosen_at`)", T.side, row.owner, row.realm,
		db.escapeString(rec.side or ""), rec.season or 0, rec.used or 0, db.escapeString(rec.pending or ""), now()))
end

-- ---------------------------------------------------------------- a character's week
local function encodeZones(z)
	local parts = {}
	for id = 1, #cfg.zones do
		if (z[id] or 0) > 0 then
			parts[#parts + 1] = id .. ":" .. z[id]
		end
	end
	return table.concat(parts, ",")
end

local function decodeZones(s)
	local z = {}
	for id, v in tostring(s or ""):gmatch("(%d+):(%d+)") do
		z[tonumber(id)] = tonumber(v)
	end
	return z
end

function W.stateOf(player)
	local guid = player:getGuid()
	local P = W.players[guid]
	local wk = week()
	if P and P.e.week == wk then
		return P
	end
	if P then
		W.flush(guid, P) -- last week's points, before their entry is replaced (O1168)
	end
	P = P or {}
	P.weekSide = nil -- the side of the new week: its own row's, else the character's side at the first gain
	P.row = rowOf(player)
	P.rec = W.sideRec(P.row)
	P.tester = Chaos.isTester and Chaos.isTester(player) or false
	local e = K.newEntry()
	e.week = wk
	local r = Chaos.select(string.format("SELECT `points`, `cap_pts`, `day`, `day_act`, `carry`, `field_wins`, `zones`, `prog`, " ..
		"`done`, `support`, `side` FROM `%s` WHERE `player_id` = %d AND `week` = %d", T.points, guid, wk),
		{{"points", "n"}, {"cap_pts", "n"}, {"day", "n"}, {"day_act", "n"}, {"carry", "n"}, {"field_wins", "n"}, {"zones", "s"},
		{"prog", "s"}, {"done", "n"}, {"support", "n"}, {"side", "s"}})[1]
	local support = 0
	if r then
		e.points, e.capPts, e.day, e.dayAct = r.points or 0, r.cap_pts or 0, r.day or 0, r.day_act or 0
		e.carry, e.fieldWins, e.zones = (r.carry or 0) / 1000, r.field_wins or 0, decodeZones(r.zones)
		local i = 0
		for v in tostring(r.prog or ""):gmatch("(%d+)") do
			i = i + 1
			e.prog[i] = tonumber(v)
		end
		for b = 1, 3 do
			e.done[b] = math.floor((r.done or 0) / 2 ^ (b - 1)) % 2 == 1
		end
		support = r.support or 0
		P.weekSide = r.side
	end
	if support == 0 then
		local v = player:getStorageValue(cfg.storage + 1)
		support = (v and v >= 1 and v <= #cfg.zones) and v or cfg.defaultSupport
	end
	P.e, P.support = e, support
	P.contracts = K.contracts(cfg, guid, wk)
	P.weekSide = P.weekSide ~= "" and P.weekSide or nil
	W.players[guid] = P
	return P
end

function W.flush(guid, P)
	if not P or not P.dirty then
		return
	end
	local e = P.e
	local done = 0
	for b = 1, 3 do
		if e.done[b] then
			done = done + 2 ^ (b - 1)
		end
	end
	q(string.format("INSERT INTO `%s` (`player_id`, `week`, `side`, `points`, `cap_pts`, `day`, `day_act`, `carry`, `field_wins`, " ..
		"`zones`, `prog`, `done`, `support`, `tester`) VALUES (%d, %d, %s, %d, %d, %d, %d, %d, %d, %s, %s, %d, %d, %d) " ..
		"ON DUPLICATE KEY UPDATE `side` = VALUES(`side`), `points` = VALUES(`points`), `cap_pts` = VALUES(`cap_pts`), " ..
		"`day` = VALUES(`day`), `day_act` = VALUES(`day_act`), `carry` = VALUES(`carry`), `field_wins` = VALUES(`field_wins`), " ..
		"`zones` = VALUES(`zones`), `prog` = VALUES(`prog`), `done` = VALUES(`done`), `support` = VALUES(`support`), " ..
		"`tester` = VALUES(`tester`)", T.points, guid, e.week, db.escapeString(P.weekSide or P.rec.side or ""), e.points, e.capPts,
		e.day, e.dayAct, math.floor((e.carry or 0) * 1000 + 0.5), e.fieldWins or 0, db.escapeString(encodeZones(e.zones)),
		db.escapeString(table.concat({e.prog[1] or 0, e.prog[2] or 0, e.prog[3] or 0}, ",")), done, P.support or 0,
		P.tester and 1 or 0))
	P.dirty = false
end

-- ---------------------------------------------------------------- zones
local function zoneState(id)
	local z = W.zones[id]
	if not z then
		z = {week = week(), barStart = 0, bar = 0, owner = "", zp = {sky = 0, hell = 0}, add = {sky = 0, hell = 0},
			hold = {sky = 0, hell = 0}, boss = {side = nil, alive = false, respawnAt = 0}}
		W.zones[id] = z
	end
	return z
end

function W.loadZones()
	local rows = Chaos.select("SELECT `zone`, `week`, `bar_start`, `bar`, `owner`, `sky_points`, `hell_points`, `boss_side`, " ..
		"`boss_alive`, `boss_next`, `hold_sky`, `hold_hell` FROM `" .. T.zones .. "`", {{"zone", "n"}, {"week", "n"}, {"bar_start", "n"},
		{"bar", "n"}, {"owner", "s"}, {"sky_points", "n"}, {"hell_points", "n"}, {"boss_side", "s"}, {"boss_alive", "n"},
		{"boss_next", "n"}, {"hold_sky", "n"}, {"hold_hell", "n"}})
	for _, r in ipairs(rows) do
		if cfg.zones[r.zone] then
			local z = zoneState(r.zone)
			z.week, z.barStart, z.bar, z.owner = r.week, r.bar_start or 0, r.bar or 0, r.owner or ""
			z.zp = {sky = r.sky_points or 0, hell = r.hell_points or 0}
			z.hold = {sky = r.hold_sky or 0, hell = r.hold_hell or 0}
			z.boss = {side = (r.boss_side ~= "" and r.boss_side) or nil, alive = false, respawnAt = r.boss_next or 0}
		end
	end
	local last = Chaos.select("SELECT `week`, `winner` FROM `" .. T.weeks .. "` ORDER BY `week` DESC LIMIT 1",
		{{"week", "n"}, {"winner", "s"}})[1]
	if last then
		W.last = {week = last.week, winner = last.winner or ""}
		W.lastLoser = (last.winner ~= "" and last.week == K.prevWeek(week())) and K.other(last.winner) or ""
	end
end

function W.saveZones()
	for id = 1, #cfg.zones do
		local z = zoneState(id)
		local addS, addH = z.add.sky, z.add.hell
		z.add = {sky = 0, hell = 0}
		q(string.format("INSERT INTO `%s` (`zone`, `week`, `bar_start`, `bar`, `owner`, `sky_points`, `hell_points`, `boss_side`, " ..
			"`boss_alive`, `boss_next`, `hold_sky`, `hold_hell`) VALUES (%d, %d, %d, %d, %s, %d, %d, %s, %d, %d, %d, %d) " ..
			"ON DUPLICATE KEY UPDATE `week` = VALUES(`week`), `bar_start` = VALUES(`bar_start`), `bar` = VALUES(`bar`), " ..
			"`owner` = VALUES(`owner`), `sky_points` = `sky_points` + %d, `hell_points` = `hell_points` + %d, " ..
			"`boss_side` = VALUES(`boss_side`), `boss_alive` = VALUES(`boss_alive`), `boss_next` = VALUES(`boss_next`), " ..
			"`hold_sky` = VALUES(`hold_sky`), `hold_hell` = VALUES(`hold_hell`)", T.zones, id, z.week, z.barStart, z.bar,
			db.escapeString(z.owner or ""), z.zp.sky, z.zp.hell, db.escapeString(z.boss.side or ""), z.boss.alive and 1 or 0,
			z.boss.respawnAt or 0, math.floor(z.hold.sky), math.floor(z.hold.hell), addS, addH))
	end
end

-- the score totals of the running week (testers left out)
function W.readTotals()
	local rows = Chaos.select(string.format("SELECT `side`, SUM(`points`) AS `p`, COUNT(*) AS `n` FROM `%s` WHERE `week` = %d " ..
		"AND `points` > 0 AND `tester` = 0 GROUP BY `side`", T.points, week()), {{"side", "s"}, {"p", "n"}, {"n", "n"}})
	local t = {sky = {points = 0, active = 0}, hell = {points = 0, active = 0}}
	for _, r in ipairs(rows) do
		if t[r.side] then
			t[r.side] = {points = r.p or 0, active = r.n or 0}
		end
	end
	W.totals = t
	return t
end

function W.score()
	return K.score(cfg, W.totals, W.lastLoser)
end

-- every zone's live bar, owner and the toasts of a change
function W.updateBars(quiet)
	local active = {sky = W.totals.sky.active, hell = W.totals.hell.active}
	for _, zc in ipairs(cfg.zones) do
		local z = zoneState(zc.id)
		local bar = K.barNow(cfg, z.barStart, z.zp, active, W.lastLoser, z.hold)
		local near = K.nearFlip(cfg, z.owner, bar)
		if not quiet and near and z.near ~= near then
			W.toast("nearFlip", zc.id, near, "%s is one step from %s.", zc.name, cfg.sides[near].name)
		end
		z.near = near
		z.bar = bar
	end
end

-- ---------------------------------------------------------------- sending
function W.send(player, action, data)
	return Chaos.send(player, OPCODE, action, data)
end

local function msg(player, text, ok)
	W.send(player, "msg", {text = text, ok = ok and true or false})
end

local function tokensOf(player)
	return ChaosConquest and ChaosConquest.balance and (tonumber(ChaosConquest.balance(player)) or 0) or 0
end

function W.pendingChests(guid)
	local rows = Chaos.select(string.format("SELECT `week`, `reward` FROM `%s` WHERE `player_id` = %d AND `reward` <> '' AND " ..
		"`claimed` = 0 ORDER BY `week` LIMIT 8", T.points, guid), {{"week", "n"}, {"reward", "s"}})
	return rows
end

local function goldPerHour(level)
	local okH, hg = pcall(dofile, "data/scripts/chaos/hunt_gold_config.lua")
	local curve = okH and type(hg) == "table" and hg.hunting or {{1, 0}}
	return K.huntGold(curve, level)
end

function W.seasonRec(player, P)
	local season = K.season(cfg, week())
	local rows = Chaos.select(string.format("SELECT `week`, `winner` FROM `%s` WHERE `season` = %d", T.weeks, season),
		{{"week", "n"}, {"winner", "s"}})
	local rec = {won = {sky = 0, hell = 0}, joined = 0, weeks = #rows, side = P.rec.side}
	local list = {}
	for _, r in ipairs(rows) do
		if rec.won[r.winner] then
			rec.won[r.winner] = rec.won[r.winner] + 1
		end
		list[#list + 1] = tostring(math.floor(r.week))
	end
	if #list > 0 then
		local j = Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM `%s` WHERE `player_id` = %d AND `reward` <> '' AND `week` IN (%s)",
			T.points, player:getGuid(), table.concat(list, ",")), {{"n", "n"}})[1]
		rec.joined = j and j.n or 0
	end
	return rec
end

function W.sendState(player)
	local P = W.stateOf(player)
	local level = player:getLevel()
	local zones = {}
	for id = 1, #cfg.zones do
		zones[id] = zoneState(id)
	end
	local pending = {}
	for _, r in ipairs(W.pendingChests(player:getGuid())) do
		local c = K.chest(cfg, r.reward, goldPerHour(level))
		if c then
			c.week = r.week
			pending[#pending + 1] = c
		end
	end
	local data = K.payload(cfg, {lang = lang(player), now = now(), level = level, season = realmOf(player) > 0, rec = P.rec,
		e = P.e, tokens = tokensOf(player), warSeason = K.season(cfg, week()), score = W.score(), last = W.last, zones = zones,
		support = P.support, multiClient = P.mc, contracts = P.contracts, buff = {["until"] = W.buffUntil(player)},
		pending = pending, seasonRec = W.seasonRec(player, P)})
	return W.send(player, "state", data)
end

function W.toast(kind, zone, side, key, ...)
	local args = {...}
	for _, p in ipairs(Game.getPlayers()) do
		if p:getLevel() >= cfg.minLevel then
			local targs = {}
			for i, a in ipairs(args) do
				targs[i] = type(a) == "string" and Chaos.t(p, a) or a
			end
			local text = Chaos.t(p, key, (table.unpack or unpack)(targs))
			W.send(p, "toast", {kind = kind, zone = zone or 0, side = side or "", text = text})
		end
	end
end

-- ---------------------------------------------------------------- gains
local function multiClient(player)
	return Chaos.isMultiClient and Chaos.isMultiClient(player) or false
end

-- a point gain of `amount` for the character's side; kind = "activity" | "contract" | "field" | "boss"
function W.gain(player, amount, kind, zone)
	if not on() then
		return 0
	end
	local P = W.stateOf(player)
	local side = P.rec.side
	if not K.SIDES[side or ""] or player:getLevel() < cfg.minLevel then
		return 0
	end
	P.mc = multiClient(player)
	local t = now()
	local res = K.gain(cfg, P.e, amount, {week = K.week(t, cfg), day = K.day(t, cfg), kind = kind, zone = zone,
		multiClient = P.mc, frozen = K.frozen(t, cfg)})
	if res.gained > 0 then
		P.weekSide = P.weekSide or side
		P.dirty = true
		passProgress(player, "rw_points", res.gained)
		local z = zone and zoneState(zone)
		if z and not P.tester then
			local s = P.weekSide
			z.zp[s] = (z.zp[s] or 0) + res.gained
			z.add[s] = (z.add[s] or 0) + res.gained
		end
	end
	return res.gained
end

local function contractEvent(player, ev, n)
	local P = W.stateOf(player)
	if not K.SIDES[P.rec.side or ""] then
		return
	end
	for _, c in ipairs(P.contracts) do
		if K.matchContract(c, ev) and K.advance(P.e, c.slot, c, n or 1) then
			P.dirty = true
			local got = W.gain(player, c.points, "contract", c.zone)
			if got > 0 then
				passProgress(player, "rw_contract", 1)
				player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Realm War contract done: +%d points for %s.", got,
					Chaos.t(player, cfg.zones[c.zone].name)))
			end
		elseif K.matchContract(c, ev) then
			P.dirty = true
		end
	end
end

-- a finished content outside the Frontier: the supported zone gets it
function W.onSource(player, kind, level)
	if not on() or not isPlayer(player) then
		return 0
	end
	local pts
	if kind == "invasion" then
		local share = math.max(0, math.min(1, tonumber(level) or 0))
		pts = math.floor(cfg.points.invasion * share + 0.5)
	elseif kind == "waystone" then
		if (tonumber(level) or 0) < cfg.points.waystone.from then
			return 0
		end
		pts = K.contentPoints(cfg, kind, level)
	else
		pts = K.contentPoints(cfg, kind, level)
	end
	if player:getLevel() < cfg.minContentLevel or pts <= 0 then
		return 0
	end
	local P = W.stateOf(player)
	local got = W.gain(player, pts, "activity", P.support)
	contractEvent(player, {kind = "source", src = kind})
	return got
end

-- ---------------------------------------------------------------- Frontier kills
local function playerOf(c)
	if not c then
		return nil
	end
	if isPlayer(c) then
		return c
	end
	local okM, master = pcall(function() return c:getMaster() end)
	if okM and master and isPlayer(master) then
		return master
	end
	return nil
end

local function tierOf(creature)
	local dead = ChaosTierDead and ChaosTierDead[creature:getId()]
	local tier = dead and dead.tier or (ChaosTierOf and ChaosTierOf(creature)) or "normal"
	return tier
end

function W.onKill(creature, killer, mostDamage)
	if not on() then
		return
	end
	local zone = K.zoneAt(cfg, creature:getPosition())
	if not zone then
		return
	end
	local pts = K.killPoints(cfg, tierOf(creature))
	local seen = {}
	for _, p in ipairs({playerOf(killer), playerOf(mostDamage)}) do
		if p and not seen[p:getId()] then
			seen[p:getId()] = true
			W.gain(p, pts, "activity", zone.id)
			contractEvent(p, {kind = "kill", zone = zone.id})
		end
	end
end

local death = CreatureEvent("ChaosRealmWarDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	if on() then
		local zid = W.bossIds[creature:getId()]
		if zid then
			try("boss death", W.onBossDeath, creature, zid)
		else
			try("kill", W.onKill, creature, killer, mostDamageKiller)
		end
	end
	return true
end
death:register()

local spawn = EventCallback
spawn.onSpawn = function(self, position)
	if on() and not self:getMaster() and K.zoneAt(cfg, position) then
		self:registerEvent("ChaosRealmWarDeath")
	end
	return true
end
spawn:register()

-- ---------------------------------------------------------------- realm bosses
local function bossPos(zc)
	if zc.bossAt then
		return Position(zc.bossAt[1], zc.bossAt[2], zc.bossAt[3])
	end
	local b = zc.box
	if not b then
		return nil
	end
	return Position(math.floor((b[1] + b[3]) / 2), math.floor((b[2] + b[4]) / 2), b[5])
end

local function removeBoss(zid)
	for cid, z in pairs(W.bossIds) do
		if z == zid then
			W.bossIds[cid] = nil
			local c = Creature(cid)
			if c then
				c:remove()
			end
		end
	end
end

function W.bosses(interval)
	local t = now()
	for _, zc in ipairs(cfg.zones) do
		if zc.boss then
			local z = zoneState(zc.id)
			local side = K.bossSide(z.bar, cfg)
			if z.boss.alive and z.boss.side ~= side then
				removeBoss(zc.id) -- the bar turned: the other side's boss comes now
				z.boss.alive = false
				z.boss.respawnAt = 0
			end
			if z.boss.alive and side and side ~= "chaos" then -- the Chaos Angel holds the zone for no one
				z.hold[side] = (z.hold[side] or 0) + cfg.boss.holdPerHour * (interval or 60) / 3600
			end
			z.boss.side = side
			local pos = bossPos(zc)
			if side and pos and not z.boss.alive and t >= (z.boss.respawnAt or 0) then
				local m = Game.createMonster(cfg.boss.monsters[side], pos, false, true)
				if m then
					W.bossIds[m:getId()] = zc.id
					m:registerEvent("ChaosRealmWarDeath")
					z.boss.alive = true
					W.toast("boss", zc.id, side, "%s rose in %s.", K.bossName(cfg, side), zc.name)
				end
			end
		end
	end
end

function W.onBossDeath(creature, zid)
	W.bossIds[creature:getId()] = nil
	local z = zoneState(zid)
	local zc = cfg.zones[zid]
	z.boss.alive = false
	z.boss.respawnAt = now() + cfg.boss.respawnHours * 3600
	local list = {}
	local okD, map = pcall(function() return creature:getDamageMap() end)
	for cid in pairs(okD and map or {}) do
		local p = playerOf(Creature(cid))
		if p then
			list[#list + 1] = p
		end
	end
	local share = K.bossShare(cfg, #list)
	local bySide = {}
	for _, p in ipairs(list) do
		local got = W.gain(p, share, "boss", zid)
		contractEvent(p, {kind = "boss", zone = zid})
		local s = W.stateOf(p).rec.side
		if got > 0 then
			bySide[s] = true
			passProgress(p, "rw_boss", 1)
		end
	end
	for s in pairs(bySide) do
		W.toast("boss", zid, s, "%s fell in %s: +%d points for %s.", K.bossName(cfg, z.boss.side or K.other(s)), zc.name, share,
			cfg.sides[s].name)
	end
end

-- ---------------------------------------------------------------- the Frontier Field (battleground)
-- teams = {{player, ...}, {player, ...}} (the online players who stayed), winner = 1 | 2 (0 a draw). Counts only when
-- each team has at least field.minSize players, all of one war side, and the two sides differ
function W.onFieldMatch(teams, winner)
	if not on() or type(teams) ~= "table" or (winner ~= 1 and winner ~= 2) then
		return 0
	end
	local sideOf = {}
	for t = 1, 2 do
		local list = teams[t] or {}
		if #list < cfg.field.minSize then
			return 0
		end
		for _, p in ipairs(list) do
			if not isPlayer(p) then
				return 0
			end
			local s = W.stateOf(p).rec.side
			if not K.SIDES[s or ""] or (sideOf[t] and sideOf[t] ~= s) then
				return 0
			end
			sideOf[t] = s
		end
	end
	if sideOf[1] == sideOf[2] then
		return 0
	end
	local n = 0
	for _, p in ipairs(teams[winner]) do
		local P = W.stateOf(p)
		if K.fieldOk(cfg, P.e) and W.gain(p, cfg.points.field, "field", P.support) > 0 then
			P.e.fieldWins = (P.e.fieldWins or 0) + 1
			n = n + 1
			passProgress(p, "rw_field", 1)
		end
	end
	return n
end

-- the side a Frontier Field queue join fights for: side, or nil and why ("off", "level", "side"; K.fieldEntry)
function W.fieldSide(player)
	if not on() or not isPlayer(player) then
		return nil, "off"
	end
	local P = W.stateOf(player)
	-- a tester bot queues only in the closed test mode (the minievents rule); it never counts in the score anyway
	local closed = ChaosTesters and ChaosTesters.closed and ChaosTesters.closed() or false
	return K.fieldEntry(cfg, {on = true, level = player:getLevel(), side = P.rec.side,
		tester = Chaos.isTester and Chaos.isTester(player) or false, closed = closed})
end

-- ---------------------------------------------------------------- season rewards (O864 phase 5)
-- The awards of the finished war seasons, read from the settled weeks and the character's own weeks (no table of its
-- own): the season title or the frame's title with its name plate frame (ChaosTitles source "realmwar") and the side's
-- wings (exclusives_config.lua source "realmwar", unlocked for the account). Cached per character and week.
W.seasonCache = W.seasonCache or {}
function W.seasonResultsOf(player)
	if not on() then
		return {}
	end
	local guid, wk = player:getGuid(), week()
	local c = W.seasonCache[guid]
	if c and c.week == wk then
		return c.list
	end
	local current = K.season(cfg, wk)
	local weeks = Chaos.select(string.format("SELECT `week`, `season`, `winner` FROM `%s` WHERE `season` < %d", T.weeks, current),
		{{"week", "n"}, {"season", "n"}, {"winner", "s"}})
	local mine = {}
	if #weeks > 0 then
		mine = Chaos.select(string.format("SELECT `week`, `side`, `reward` FROM `%s` WHERE `player_id` = %d AND `week` < %d",
			T.points, guid, wk), {{"week", "n"}, {"side", "s"}, {"reward", "s"}})
	end
	local list = K.seasonResults(cfg, weeks, mine, current)
	W.seasonCache[guid] = {week = wk, list = list}
	return list
end

function W.titlesOf(player)
	if not on() then
		return nil
	end
	return K.seasonTitles(cfg, W.seasonResultsOf(player))
end

-- the season wings the character earned, unlocked for its account (once; ChaosExclusives.grant skips an owned one)
function W.syncSeason(player)
	if not on() or not ChaosExclusives or not ChaosExclusives.grant then
		return 0
	end
	local n = 0
	for _, key in ipairs(K.seasonExclusives(cfg, W.seasonResultsOf(player))) do
		if not (ChaosExclusives.owns and ChaosExclusives.owns(player:getAccountId(), key)) then
			local ok, got = pcall(ChaosExclusives.grant, player:getAccountId(), key, "realmwar", player)
			if ok and got then
				n = n + 1
				local e = ChaosExclusivesCore and ChaosExclusivesCore.byKey and ChaosExclusives.config and
					ChaosExclusivesCore.byKey(ChaosExclusives.config, key)
				player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Realm War season: %s unlocked for your account.",
					e and e.name or key))
			end
		end
	end
	return n
end

function W.registerTitles()
	if not on() or not ChaosTitles or not ChaosTitles.register then
		return false
	end
	ChaosTitles.register("realmwar", function(player)
		return W.titlesOf(player)
	end)
	return true
end

-- ---------------------------------------------------------------- the week turn
function W.buffUntil(player)
	local P = W.players[player:getGuid()]
	if P and P.buffWeek == week() then
		return P.buffUntil or 0
	end
	local r = Chaos.select(string.format("SELECT `reward` FROM `%s` WHERE `player_id` = %d AND `week` = %d", T.points,
		player:getGuid(), K.prevWeek(week())), {{"reward", "s"}})[1]
	local untilAt = (r and r.reward == "victory") and K.nextWeek(now(), cfg) or 0
	if P then
		P.buffWeek, P.buffUntil = week(), untilAt
	end
	return untilAt
end

local function buffOn(player)
	return on() and player and W.buffUntil(player) > now()
end

-- settle the week `wk` (the week turn): score, chests, bars, owners, the queued side changes
function W.settle(wk)
	for guid, P in pairs(W.players) do
		W.flush(guid, P)
	end
	W.saveZones()
	local rows = Chaos.select(string.format("SELECT `side`, SUM(`points`) AS `p`, COUNT(*) AS `n` FROM `%s` WHERE `week` = %d " ..
		"AND `points` > 0 AND `tester` = 0 GROUP BY `side`", T.points, wk), {{"side", "s"}, {"p", "n"}, {"n", "n"}})
	local totals = {sky = {points = 0, active = 0}, hell = {points = 0, active = 0}}
	for _, r in ipairs(rows) do
		if totals[r.side] then
			totals[r.side] = {points = r.p or 0, active = r.n or 0}
		end
	end
	local sc = K.score(cfg, totals, W.lastLoser)
	local winner = K.result(sc)
	q(string.format("INSERT IGNORE INTO `%s` (`week`, `season`, `sky_points`, `hell_points`, `sky_active`, `hell_active`, " ..
		"`sky_avg`, `hell_avg`, `winner`, `bonus`, `settled_at`) VALUES (%d, %d, %d, %d, %d, %d, %d, %d, %s, %s, %d)", T.weeks, wk,
		K.season(cfg, wk), totals.sky.points, totals.hell.points, totals.sky.active, totals.hell.active,
		math.floor(sc.sky.raw * 10 + 0.5), math.floor(sc.hell.raw * 10 + 0.5), db.escapeString(winner),
		db.escapeString(W.lastLoser), now()))
	-- chests: qualified characters with a side (testers too: they test the chest, but never count in the score)
	q(string.format("UPDATE `%s` SET `reward` = IF(`side` = %s, 'victory', 'consolation') WHERE `week` = %d AND `points` >= %d " ..
		"AND `side` IN ('sky', 'hell') AND `reward` = ''", T.points, db.escapeString(winner ~= "" and winner or "none"), wk,
		cfg.rewards.qualify))
	-- the bars of the week end become the start of the next; the owners flip with hysteresis
	local active = {sky = totals.sky.active, hell = totals.hell.active}
	for _, zc in ipairs(cfg.zones) do
		local z = zoneState(zc.id)
		local bar = K.barNow(cfg, z.barStart, z.zp, active, W.lastLoser, z.hold)
		local owner = K.owner(cfg, z.owner, bar)
		if owner ~= z.owner and owner ~= "" then
			W.toast("flip", zc.id, owner, "%s now belongs to %s.", zc.name, cfg.sides[owner].name)
		end
		z.barStart, z.bar, z.owner = bar, bar, owner
		z.zp, z.add, z.hold = {sky = 0, hell = 0}, {sky = 0, hell = 0}, {sky = 0, hell = 0}
		z.week = week()
	end
	W.writeFrontier()
	-- zone points are a running sum: the new week starts at 0
	q(string.format("UPDATE `%s` SET `sky_points` = 0, `hell_points` = 0", T.zones))
	W.saveZones()
	W.last = {week = wk, winner = winner}
	W.lastLoser = winner ~= "" and K.other(winner) or ""
	W.applyChanges()
	for _, P in pairs(W.players) do -- a gain between the turn and this settle keeps its side; nobody else does (O1168)
		if P.e and P.e.week ~= wk and (P.e.points or 0) == 0 then
			P.weekSide = nil
		end
	end
	-- the last week of a war season: the season's titles and wings for the characters online now (the rest at login)
	if K.seasonWeek(cfg, wk) == cfg.seasonWeeks then
		W.seasonCache = {}
		for _, p in ipairs(Game.getPlayers()) do
			try("season", W.syncSeason, p)
		end
	end
	W.totals = {sky = {points = 0, active = 0}, hell = {points = 0, active = 0}}
	if W.announced ~= wk then
		W.announce(winner)
	end
	W.announced = wk
	log(string.format("week %d settled: winner '%s' (%.1f / %.1f)", wk, winner, sc.sky.raw, sc.hell.raw))
	return winner
end

-- the zone owners for the Frontier swap of the weekly restart (install_realm_frontier.py --swap reads it; chaos-ctl.sh
-- realmwar-swap): {"zones": {"<frontier zone id>": "sky" | "hell" | "neutral"}}
W.frontierPath = W.frontierPath or ("data/" .. tostring(cfg.frontierStateFile or "chaos_realmwar_frontier.json"))
function W.writeFrontier()
	if not on() then
		return false
	end
	local out = {}
	for _, zc in ipairs(cfg.zones) do
		local o = zoneState(zc.id).owner
		out[zc.key] = K.SIDES[o or ""] and o or "neutral"
	end
	local text = json.encode({zones = out})
	local tmp = W.frontierPath .. ".tmp"
	local f = io.open(tmp, "w")
	if not f then
		log("cannot write " .. tmp)
		return false
	end
	f:write(text)
	f:close()
	return os.rename(tmp, W.frontierPath) and true or false
end

function W.announce(winner)
	if winner ~= "" then
		W.toast("result", 0, winner, "%s wins the week of the Realm War.", cfg.sides[winner].name)
	else
		W.toast("result", 0, "", "The week of the Realm War ends in a draw.")
	end
end

-- queued side changes: the tokens go with one conditional UPDATE of the account's character that asked (the first
-- character of the account with enough tokens), then the side changes
function W.applyChanges()
	local season = K.season(cfg, week())
	local rows = Chaos.select(string.format("SELECT `owner_id`, `realm`, `pending` FROM `%s` WHERE `pending` <> ''", T.side),
		{{"owner_id", "n"}, {"realm", "n"}, {"pending", "s"}})
	local bal = ChaosConquestConfig and ChaosConquestConfig.tables and ChaosConquestConfig.tables.balance or "chaos_conquest"
	for _, r in ipairs(rows) do
		local row = {owner = r.owner_id, realm = r.realm}
		local rec = W.sideRec(row)
		rec.pending = r.pending
		local who = cfg.accountWide and string.format("`player_id` IN (SELECT `id` FROM `players` WHERE `account_id` = %d)", r.owner_id)
			or string.format("`player_id` = %d", r.owner_id)
		local cost = cfg.change.tokens
		q(string.format("UPDATE `%s` SET `balance` = `balance` - %d, `spent` = `spent` + %d WHERE %s AND `balance` >= %d " ..
			"ORDER BY `balance` DESC LIMIT 1", bal, cost, cost, who, cost))
		local n = Chaos.select("SELECT ROW_COUNT() AS `n`", {{"n", "n"}})[1]
		local paid = n ~= nil and n.n == 1
		if paid and ChaosConquest then
			ChaosConquest.bal = {} -- the balance cache reads again
		end
		local res = K.applyPending(cfg, rec, season, paid)
		saveSide(row, rec)
		log(string.format("side change of %d:%d -> %s", r.owner_id, r.realm, tostring(res)))
	end
end

-- ---------------------------------------------------------------- claim
function W.claim(player)
	local guid = player:getGuid()
	local list = W.pendingChests(guid)
	if #list == 0 then
		return msg(player, Chaos.t(player, "Nothing to claim."), false)
	end
	local gph = goldPerHour(player:getLevel())
	for _, r in ipairs(list) do
		-- one conditional UPDATE first: a second claim of the same chest finds nothing
		q(string.format("UPDATE `%s` SET `claimed` = 1 WHERE `player_id` = %d AND `week` = %d AND `claimed` = 0", T.points, guid, r.week))
		local n = Chaos.select("SELECT ROW_COUNT() AS `n`", {{"n", "n"}})[1]
		local c = K.chest(cfg, r.reward, gph)
		if n and n.n == 1 and c then
			local parts = {}
			if c.tokens > 0 and ChaosConquest and ChaosConquest.grantGuid then
				ChaosConquest.grantGuid(guid, c.tokens, "realmwar", "Realm War")
				parts[#parts + 1] = Chaos.t(player, "%d Conquest Tokens", c.tokens)
			end
			if c.gold > 0 then
				player:setBankBalance(player:getBankBalance() + c.gold)
				parts[#parts + 1] = Chaos.t(player, "%s gold", tostring(c.gold))
			end
			for _, o in ipairs(c.orbs) do
				local added = Chaos.giveItem and Chaos.giveItem(player, o.id, o.n) or 0
				if added < o.n then
					local inbox = player:getInbox()
					if inbox then
						inbox:addItem(o.id, o.n - added, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
					end
				end
				local it = ItemType(o.id)
				parts[#parts + 1] = o.n .. "x " .. (it and it:getName() or tostring(o.id))
			end
			msg(player, Chaos.t(player, "Realm War chest: %s.", table.concat(parts, ", ")), true)
		end
	end
end

-- ---------------------------------------------------------------- the buff (XP and loot of last week's winners)
local xpCb = EventCallback
xpCb.onGainExperience = function(self, source, exp, rawExp)
	if on() and source and source.isMonster and source:isMonster() and buffOn(self) then
		return math.floor(exp * (1 + cfg.rewards.buff.xp))
	end
	return exp
end
xpCb:register(6)

if not (ChaosWrapChain and ChaosWrapChain.wrap) then
	dofile("data/scripts/chaos/wrapchain_core.lua")
end
function W.wrapLoot() -- one hook for good, also next to guild.lua's loot perk (O1168)
	ChaosWrapChain.wrap(ChaosLootConfig, "rateMult", "realmwar", function(res, ctx)
		if on() and ctx and ctx.player and buffOn(ctx.player) then
			res[1] = (tonumber(res[1]) or 1) * (1 + cfg.rewards.buff.loot)
		end
	end, log)
end

-- ---------------------------------------------------------------- board
function W.board(player, zone)
	zone = Chaos.toInt(zone, 0, #cfg.zones) or 0
	local rows = Chaos.select(string.format("SELECT `p`.`name` AS `name`, `r`.`points` AS `points`, `r`.`zones` AS `zones`, " ..
		"`r`.`side` AS `side` FROM `%s` `r` JOIN `players` `p` ON `p`.`id` = `r`.`player_id` WHERE `r`.`week` = %d AND " ..
		"`r`.`tester` = 0 AND `r`.`points` > 0 AND %s ORDER BY `r`.`points` DESC LIMIT 200", T.points, week(),
		Chaos.notTesterSql("`p`")), {{"name", "s"}, {"points", "n"}, {"zones", "s"}, {"side", "s"}})
	local list = {}
	for _, r in ipairs(rows) do
		local pts = zone == 0 and r.points or (decodeZones(r.zones)[zone] or 0)
		list[#list + 1] = {name = r.name, points = pts, side = r.side}
	end
	W.send(player, "board", {zone = zone, rows = K.top(list, cfg.rewards.topSize)})
end

-- ---------------------------------------------------------------- the opcode
function W.handle(player, m)
	local d = type(m.data) == "table" and m.data or {}
	local P = W.stateOf(player)
	local a = m.action
	if a == "open" or a == "contracts" then
		P.open = true
	elseif a == "close" then
		P.open = false
		return
	elseif a == "chooseSide" then
		local res = K.chooseSide(cfg, P.rec, tostring(d.side), {level = player:getLevel(), season = K.season(cfg, week()),
			confirm = d.confirm == true, tokens = tokensOf(player)})
		if res.ok then
			saveSide(P.row, P.rec)
			if res.action == "set" then
				msg(player, Chaos.t(player, "You fight for %s.", Chaos.t(player, cfg.sides[P.rec.side].name)), true)
			elseif res.action == "queued" then
				msg(player, Chaos.t(player, "You join %s at the next week turn (Monday 06:00) for %d Conquest Tokens.",
					Chaos.t(player, cfg.sides[P.rec.pending].name), res.cost), true)
			else
				msg(player, Chaos.t(player, "The side change was cancelled."), true)
			end
		else
			local why = {level = Chaos.t(player, "The Realm War opens at level %d.", cfg.minLevel),
				same = Chaos.t(player, "Your account already fights for %s.", Chaos.t(player, (cfg.sides[P.rec.side] or {}).name or "")),
				season = Chaos.t(player, "You change sides once a season."),
				tokens = Chaos.t(player, "A side change costs %d Conquest Tokens.", cfg.change.tokens),
				confirm = Chaos.t(player, "Confirm the change of side.")}
			msg(player, why[res.why] or "?", false)
		end
	elseif a == "cancelChange" then
		if P.rec.pending ~= "" then
			P.rec.pending = ""
			saveSide(P.row, P.rec)
			msg(player, Chaos.t(player, "The side change was cancelled."), true)
		end
	elseif a == "support" then
		local z = Chaos.toInt(d.zone, 1, #cfg.zones)
		if not K.SIDES[P.rec.side or ""] then
			msg(player, Chaos.t(player, "Choose a side first."), false)
		elseif z then
			P.support = z
			P.dirty = true
			player:setStorageValue(cfg.storage + 1, z)
			msg(player, Chaos.t(player, "Your points from outside the Frontier go to %s.", Chaos.t(player, cfg.zones[z].name)), true)
		end
	elseif a == "claim" then
		try("claim", W.claim, player)
	elseif a == "field" then
		-- the Frontier Field queue from the war window (the battleground's own window has the same mode)
		if ChaosBattleground and ChaosBattleground.join then
			try("field", ChaosBattleground.join, player, nil, "field")
		end
	elseif a == "board" then
		return try("board", W.board, player, d.zone)
	else
		return
	end
	W.sendState(player)
end

local ext = CreatureEvent("ChaosRealmWarExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	-- decoded before the switch (the opcode fuzz test sees the handler read its opcode); off answers nothing
	local m = Chaos.decode(buffer)
	if not on() or not m or type(m.action) ~= "string" then
		return
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "realmwar", cfg.requestMs or 400) then
		return
	end
	try("opcode", W.handle, player, m)
end
ext:type("extendedopcode")
ext:register()

-- ---------------------------------------------------------------- NPC
function W.placeNpcs()
	local n = cfg.npc
	local placed = 0
	for _, tid in ipairs(n.towns or {}) do
		local town = Town(tid)
		local temple = town and town:getTemplePosition()
		if temple and ChaosNpcPlace and try("place", ChaosNpcPlace.place, n.name, temple, n.offsets or {{6, -2}, {-6, 2}}, n.place) then
			placed = placed + 1
		end
	end
	return placed
end

-- ---------------------------------------------------------------- events
function W.barsList()
	local list = {}
	for id = 1, #cfg.zones do
		list[#list + 1] = {id = id, bar = zoneState(id).bar}
	end
	return list
end

-- the Frontier zone id the player stands in, 0 for none
function W.hereOf(player)
	local z = K.zoneAt(cfg, player:getPosition())
	return z and z.id or 0
end

W.here = W.here or {} -- guid -> the zone id of the last zone watch (0 outside)

function W.pushBars()
	local list = W.barsList()
	for _, p in ipairs(Game.getPlayers()) do
		local P = W.players[p:getGuid()]
		local here = W.hereOf(p)
		if (P and P.open) or here ~= 0 then
			W.send(p, "bars", {zones = list, here = here})
		end
	end
end

-- every few seconds: a player who entered or left a Frontier zone gets `bars` at once (the particle layer)
function W.zoneWatch()
	if not on() then
		return
	end
	local list
	local seen = {}
	for _, p in ipairs(Game.getPlayers()) do
		local guid = p:getGuid()
		local here = W.hereOf(p)
		local before = W.here[guid] or 0
		seen[guid] = true
		if here ~= before then
			W.here[guid] = here
			list = list or W.barsList()
			W.send(p, "bars", {zones = list, here = here})
		end
	end
	for guid in pairs(W.here) do
		if not seen[guid] then
			W.here[guid] = nil
		end
	end
end

function W.tick(interval)
	if not on() then
		return
	end
	local wk = week()
	local z1 = zoneState(1)
	if z1.week ~= wk and z1.week and z1.week > 0 then
		W.settle(z1.week)
	elseif z1.week ~= wk then
		for id = 1, #cfg.zones do
			zoneState(id).week = wk
		end
	end
	for guid, P in pairs(W.players) do
		W.flush(guid, P)
	end
	W.readTotals()
	W.updateBars()
	W.bosses(interval)
	W.saveZones()
	-- Sunday 22:00: the score freezes and the result is out at once (the chests and the map come at the week turn)
	if K.frozen(now(), cfg) and W.announced ~= wk then
		W.announced = wk
		W.announce(K.result(W.score()))
	end
end

local startup = GlobalEvent("ChaosRealmWarStartup")
function startup.onStartup()
	if not on() then
		return true
	end
	for _, p in ipairs(K.validate(cfg)) do
		log("config: " .. p)
	end
	W.ensureTables()
	W.loadZones()
	W.readTotals()
	W.updateBars(true)
	W.wrapLoot()
	W.registerTitles()
	addEvent(function()
		log(W.placeNpcs() .. " Herald NPC(s) placed")
	end, 1500)
	return true
end
startup:register()

local login = CreatureEvent("ChaosRealmWarLogin")
function login.onLogin(player)
	if not on() then
		return true
	end
	player:registerEvent("ChaosRealmWarExtended")
	player:registerEvent("ChaosRealmWarLogout")
	W.wrapLoot()
	try("load", W.stateOf, player)
	local guid = player:getGuid()
	addEvent(function()
		local p = Player(guid)
		if p and on() then
			try("login state", W.sendState, p)
			try("season", W.syncSeason, p)
			local here = W.hereOf(p)
			W.here[guid] = here
			W.send(p, "bars", {zones = W.barsList(), here = here})
		end
	end, 1000)
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosRealmWarLogout")
function logout.onLogout(player)
	local guid = player:getGuid()
	local P = W.players[guid]
	if P then
		try("flush", W.flush, guid, P)
		W.players[guid] = nil
	end
	W.here[guid] = nil
	W.seasonCache[guid] = nil
	return true
end
logout:type("logout")
logout:register()

local zoneEv = GlobalEvent("ChaosRealmWarZones")
function zoneEv.onThink(interval)
	try("zones", W.zoneWatch)
	return true
end
zoneEv:interval(2000)
zoneEv:register()

local think = GlobalEvent("ChaosRealmWarThink")
function think.onThink(interval)
	try("tick", W.tick, (cfg.flushSeconds or 60))
	if on() then
		W.barsAt = (W.barsAt or 0) + (cfg.flushSeconds or 60)
		if W.barsAt >= (cfg.barsSeconds or 300) then
			W.barsAt = 0
			try("bars", W.pushBars)
		end
		for _, p in ipairs(Game.getPlayers()) do
			local P = W.players[p:getGuid()]
			if P and P.open then
				try("state", W.sendState, p)
			end
		end
	end
	return true
end
think:interval((cfg.flushSeconds or 60) * 1000)
think:register()

-- staff: /realmwar (show), /realmwar settle (settle the running week now), /realmwar Name, sky|hell (set a side)
local talk = TalkAction("/realmwar")
function talk.onSay(player, words, param)
	if player:getGroup():getId() < (cfg.staffGroup or 4) then
		return false
	end
	if not on() then
		player:sendTextMessage(MESSAGE_INFO_DESCR, "Realm War is off (realmwar_config.lua enabled = false).")
		return false
	end
	param = tostring(param or "")
	if param:match("^%s*settle%s*$") then
		W.settle(week())
	else
		local name, side = param:match("^%s*([^,]+),%s*(%a+)%s*$")
		local target = name and Player(name)
		if target and K.SIDES[side] then
			local P = W.stateOf(target)
			P.rec.side, P.rec.pending = side, ""
			saveSide(P.row, P.rec)
		end
	end
	local sc = W.score()
	player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("Realm War week %d: Heaven %.1f (%d), Hell %.1f (%d)", week(),
		sc.sky.raw, sc.sky.active, sc.hell.raw, sc.hell.active))
	return false
end
talk:separator(" ")
talk:register()
