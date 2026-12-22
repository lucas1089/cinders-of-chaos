-- Leaderboards (client game_leaderboard, extended opcode ChaosOpcodes.leaderboard)
--
-- Weekly boards (Chaos.leaderboardConfig.boards): World Boss (damage dealt to world bosses, kills participated; fed by
-- worldboss.lua), Bounty Hunter (contracts completed; bounty.lua) and Rifts (highest tier; the rift scripts call
-- ChaosLeaderboard.record). They reset on Monday at resetHour (the bounty board's week rule). At the reset the top 3 of
-- every weekly board get the board's title for the week that starts (look text, the board) and orbs in the inbox
-- (players offline at the reset get them at their next login), and the winners are broadcast.
-- All-time Class Ladder: highest level per class, read from the players table (cached cacheSeconds), one tab per class
-- (ladder.tabs "class", V41; "line" groups a base class with its ascensions through Chaos.classes.baseOf, else the
-- vocation's demotion chain); class names come from Vocation(id):getName().
--
-- Public API (any script):
--   ChaosLeaderboard.record(board, who, value, mode)
--       board  "worldboss" | "bounty" | "rift" (a key of Chaos.leaderboardConfig.boards)
--       who    a Player, a player guid, or {guid = n, name = s}
--       value  integer >= 0; mode "add" (sum, the default of worldboss/bounty) or "max" (best, the default of rift);
--              nil = the board's mode. Every call also counts one (kill / contract / run) in the board's count column.
--       -> the player's entry {value, count, at} of this week, or nil (unknown board / player)
--   ChaosLeaderboard.recordShares(shares)   world boss shares (worldboss.lua computeShares) -> record("worldboss", ...)
--   ChaosLeaderboard.titlesOf(guid)         titles the player holds this week: {{title, rank, rankName, board}}
--   ChaosLeaderboard.onReset(fn)            fn(prevWeek, ranked, awards) after each weekly reset (ranked: board ->
--                                           the ended week's ranked list, entries with voc)
-- State: chaos_leaderboard (scores per board, week, player), chaos_leaderboard_titles (the top 3 of each ended week,
-- with the reward state), server_config chaos_leaderboard_reset (the last processed week). The current week's scores
-- are kept in memory (loaded at startup and at the week change) and written through to the DB.
--
-- Protocol (JSON {action, data}):
--   client -> server  open {board?} | get {board, group?, page?, find?}
--                     group: a class key, "L<base>" (a whole class line) or "all" (LB.groupKey; the grouped class
--                     dropdown of the window, owner 2026-12-08); page: 1.. (cfg.rows a page); find: a character name,
--                     answered with the page it is on
--   server -> client  meta {open, boards = [{key, name, weekly, value, count, title, info, byClass, format,
--                            classAwards, noReward}], groups = [{key, name, base}]}   byClass: class tabs (LB.hasClassTabs,
--                            O409); base: the class line's base class (the dropdown's tree)
--                     board {key, group, week, resetIn, rows = [{rank, name, value, count, level, vocation, title, guild}],
--                            own = {rank, value, count} | nil, champions = [{rank, rankName, name, value, title}],
--                            championGroup (classAwards: the class whose podium champions is), total, page, pages,
--                            podium = the first 3 rows of the board (any page), found = the name searched | nil,
--                            notFound = the name searched when it is not on the board}
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/leaderboard_core.lua")

Chaos.leaderboardConfig = dofile("data/scripts/chaos/leaderboard_config.lua")
local cfg = Chaos.leaderboardConfig
local LB = ChaosLeaderboard
local OPCODE = ChaosOpcodes.leaderboard or 229
local T_SCORES, T_TITLES = cfg.tables.scores, cfg.tables.titles

LB.offset = LB.offset or 0 -- seconds added to os.time() (staff test helper: /leaderboard shift <days>)
LB.current = LB.current or nil -- {week, scores = {[board] = {[guid] = entry}}}
LB.ranked = {} -- board -> ranked list (cleared when the board changes)
LB.held = LB.held or {week = 0, awards = {}, byGuid = {}} -- titles held this week (awarded for the previous week)
LB.ladder = {} -- base id -> {at, rows}

-- A pending title can predate a switch change. Keep its original payment rule
-- separate from the boards players may browse or score on this week.
local rewardBoardByKey = {}
for _, b in ipairs(cfg.boards) do
	rewardBoardByKey[b.key] = b
end

-- Load independently of revscript order. Metadata, seasonal views and weekly awards
-- all use this list. A stale saved selection opens the default board instead.
local race = dofile("data/scripts/chaos/ssf_race_config.lua")
cfg.boards = LB.visibleBoards(cfg.boards, race)
local boardByKey = {}
for _, b in ipairs(cfg.boards) do
	boardByKey[b.key] = b
end

function LB.boardEnabled(key)
	return key == cfg.ladder.key or boardByKey[key] ~= nil
end

function LB.now()
	return os.time() + LB.offset
end

local function weekNow()
	return LB.week(LB.now(), cfg.resetHour)
end

local function log(text)
	print("[Chaos leaderboard] " .. text)
end

-- ---------------------------------------------------------------- persistence
local function loadScores(week)
	local scores = {}
	for _, b in ipairs(cfg.boards) do
		scores[b.key] = {}
	end
	local rows = Chaos.select(string.format("SELECT s.`board`, s.`player_id`, s.`value`, s.`count`, s.`updated_at`, " ..
		"p.`name`, p.`group_id`, p.`vocation` FROM `%s` s JOIN `players` p ON p.`id` = s.`player_id` WHERE s.`week` = %d",
		T_SCORES, week), {{"board", "s"}, {"player_id", "n"}, {"value", "n"}, {"count", "n"}, {"updated_at", "n"},
		{"name", "s"}, {"group_id", "n"}, {"vocation", "n"}})
	for _, r in ipairs(rows) do
		if scores[r.board] then
			scores[r.board][r.player_id] = {value = r.value, count = r.count, at = r.updated_at, name = r.name,
				group = r.group_id, voc = r.vocation}
		end
	end
	return scores
end

local function ensureWeek()
	local week = weekNow()
	if not LB.current or LB.current.week ~= week then
		LB.current = {week = week, scores = loadScores(week)}
		LB.ranked = {}
	elseif race.enabled and not LB.current.scores[race.board] then
		-- A same-week reload can restore the race after a cold start with it off.
		-- Recover its persisted maximum without replacing other boards' pending writes.
		LB.current.scores[race.board] = loadScores(week)[race.board]
	end
	return LB.current
end

local function getConfig(key)
	local id = db.storeQuery("SELECT `value` FROM `server_config` WHERE `config` = " .. db.escapeString(key))
	if not id then
		return nil
	end
	local v = result.getString(id, "value")
	result.free(id)
	return tonumber(v)
end

local function setConfig(key, value)
	db.query(string.format("INSERT INTO `server_config` (`config`, `value`) VALUES (%s, %s) ON DUPLICATE KEY UPDATE " ..
		"`value` = VALUES(`value`)", db.escapeString(key), db.escapeString(tostring(value))))
end

local function loadHeld(week)
	local rows = Chaos.select(string.format("SELECT t.`board`, t.`rank`, t.`player_id`, t.`value`, t.`title`, p.`name` " ..
		"FROM `%s` t JOIN `players` p ON p.`id` = t.`player_id` WHERE t.`week` = %d ORDER BY t.`board`, t.`rank`",
		T_TITLES, week), {{"board", "s"}, {"rank", "n"}, {"player_id", "n"}, {"value", "n"}, {"title", "s"}, {"name", "s"}})
	local awards = {}
	for _, r in ipairs(rows) do
		if boardByKey[r.board] then
			awards[#awards + 1] = {board = r.board, rank = r.rank, rankName = cfg.rankNames[r.rank] or ("#" .. r.rank),
				guid = r.player_id, name = r.name, value = r.value, title = r.title}
		end
	end
	LB.held = {week = week, awards = awards, byGuid = LB.titleMap(awards)}
end

-- who -> guid, name, group, vocation (or nil); the vocation feeds the class tabs (O409)
local function identify(who)
	if type(who) == "userdata" then
		return who:getGuid(), who:getName(), who:getGroup():getId(), who:getVocation():getId()
	end
	local guid, name
	if type(who) == "table" then
		guid, name = tonumber(who.guid), who.name
	else
		guid = tonumber(who)
	end
	if not guid then
		return nil
	end
	local online = name and Player(name)
	if online and online:getGuid() == guid then
		return guid, online:getName(), online:getGroup():getId(), online:getVocation():getId()
	end
	local id = db.storeQuery("SELECT `name`, `group_id`, `vocation` FROM `players` WHERE `id` = " .. guid)
	if not id then
		return nil
	end
	name = result.getString(id, "name")
	local group = result.getNumber(id, "group_id")
	local voc = result.getNumber(id, "vocation")
	result.free(id)
	return guid, name, group, voc
end

-- ---------------------------------------------------------------- public API
function LB.record(board, who, value, mode)
	local b = boardByKey[board]
	if not b then
		LB.warned = LB.warned or {}
		if not LB.warned[tostring(board)] then
			LB.warned[tostring(board)] = true
			log("record: unknown board " .. tostring(board) .. " (add it to leaderboard_config.lua boards); calls ignored")
		end
		return nil
	end
	value = tonumber(value)
	if not value or value < 0 or value ~= value then
		return nil
	end
	local cur = ensureWeek()
	local guid, name, group, voc = identify(who)
	if not guid or (Chaos.isTesterGuid and Chaos.isTesterGuid(guid)) then
		return nil -- tester bots never rank (testers.lua)
	end
	local now = LB.now()
	local e = LB.merge(cur.scores[board][guid], value, mode or b.mode, now)
	e.name, e.group = name, group
	if voc and voc > 0 then
		e.voc = voc -- the class tabs (LB.hasClassTabs)
	end
	cur.scores[board][guid] = e
	LB.ranked[board] = nil
	db.asyncQuery(string.format("INSERT INTO `%s` (`board`, `week`, `player_id`, `value`, `count`, `updated_at`) " ..
		"VALUES (%s, %d, %d, %d, %d, %d) ON DUPLICATE KEY UPDATE `value` = VALUES(`value`), `count` = VALUES(`count`), " ..
		"`updated_at` = VALUES(`updated_at`)", T_SCORES, db.escapeString(board), cur.week, guid, e.value, e.count, e.at))
	return e
end

function LB.recordShares(shares)
	for _, s in ipairs(shares or {}) do
		LB.record("worldboss", {guid = s.guid, name = s.name}, math.floor(s.damage or 0), "add")
	end
end

LB.resetHooks = LB.resetHooks or {}
-- one hook per name (a /reload replaces it instead of adding a second one)
function LB.onReset(fn, name)
	name = name or tostring(fn)
	LB.resetHookNames = LB.resetHookNames or {}
	local at = LB.resetHookNames[name]
	if at then
		LB.resetHooks[at] = fn
	else
		LB.resetHooks[#LB.resetHooks + 1] = fn
		LB.resetHookNames[name] = #LB.resetHooks
	end
end

function LB.titlesOf(guid)
	return LB.held.byGuid[guid]
end

function LB.rankedBoard(board)
	if not boardByKey[board] then return {} end
	local cur = ensureWeek()
	if not LB.ranked[board] then
		LB.ranked[board] = LB.rank(cur.scores[board] or {}, cfg.staffGroup, (boardByKey[board] or {}).mode == "min")
		-- accounts held off the boards pending an anti-bot review (antibot.lua; off unless log.holdLeaderboards)
		if ChaosAntibot and ChaosAntibot.filterRanked then
			LB.ranked[board] = ChaosAntibot.filterRanked(LB.ranked[board])
		end
	end
	return LB.ranked[board]
end

-- ---------------------------------------------------------------- rewards
local function inboxGive(player, id, count)
	local inbox = player:getInbox()
	local rest = count
	while inbox and rest > 0 do
		local n = math.min(rest, 100)
		inbox:addItem(id, n, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		rest = rest - n
	end
	return inbox ~= nil
end

local function itemName(id)
	local it = ItemType(id)
	return it and it:getName() or tostring(id)
end

-- deliver every unrewarded title reward of this player (any week)
function LB.deliverPending(player)
	local guid = player:getGuid()
	local rows = Chaos.select(string.format("SELECT `week`, `board`, `rank`, `title` FROM `%s` WHERE `player_id` = %d " ..
		"AND `rewarded` = 0", T_TITLES, guid), {{"week", "n"}, {"board", "s"}, {"rank", "n"}, {"title", "s"}})
	for _, r in ipairs(rows) do
		db.query(string.format("UPDATE `%s` SET `rewarded` = 1 WHERE `week` = %d AND `board` = %s AND `rank` = %d",
			T_TITLES, r.week, db.escapeString(r.board), r.rank))
		local parts = {}
		local b = rewardBoardByKey[r.board]
		for _, it in ipairs(not (b and b.noReward) and cfg.rewards[r.rank] or {}) do -- noReward: the title only
			if inboxGive(player, it.id, it.count) then
				parts[#parts + 1] = it.count .. "x " .. itemName(it.id)
			end
		end
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"Leaderboard: %s place on the %s board last week. You hold the title %s this week.%s",
			cfg.rankNames[r.rank] or ("#" .. r.rank), b and b.name or r.board, r.title,
			#parts > 0 and Chaos.t(player, " Reward in your inbox: %s.", table.concat(parts, ", ")) or ""))
		player:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW)
	end
end

-- ---------------------------------------------------------------- weekly reset
function LB.checkReset(force)
	local cur = weekNow()
	local last = getConfig(cfg.resetConfigKey)
	if not force and not LB.resetDue(last, cur) then
		return false
	end
	local prev = LB.prevWeek(cur, cfg.resetHour)
	local scores = loadScores(prev)
	local ranked = {}
	for _, b in ipairs(cfg.boards) do
		ranked[b.key] = LB.rank(scores[b.key], cfg.staffGroup, b.mode == "min")
		if ChaosAntibot and ChaosAntibot.filterRanked then -- no titles or orbs while held for an anti-bot review
			ranked[b.key] = ChaosAntibot.filterRanked(ranked[b.key])
		end
	end
	local awards = LB.awards(cfg.boards, ranked, cfg)
	for _, a in ipairs(awards) do
		db.query(string.format("INSERT IGNORE INTO `%s` (`week`, `board`, `rank`, `player_id`, `value`, `title`, " ..
			"`rewarded`, `awarded_at`) VALUES (%d, %s, %d, %d, %d, %s, 0, %d)", T_TITLES, prev, db.escapeString(a.board),
			a.rank, a.guid, a.value, db.escapeString(a.title), os.time()))
	end
	setConfig(cfg.resetConfigKey, cur)
	local oldest = LB.week(LB.weekStart(cur, cfg.resetHour) - cfg.keepWeeks * 7 * 86400, cfg.resetHour)
	db.asyncQuery(string.format("DELETE FROM `%s` WHERE `week` < %d", T_SCORES, oldest))
	loadHeld(prev)
	ensureWeek()
	if #awards > 0 then
		local text = Chaos.broadcast(MESSAGE_EVENT_ADVANCE, function(lang) return LB.broadcastText(cfg.boards, awards, lang) end)
		if ChaosNotify and ChaosNotify.gmBroadcast then
			ChaosNotify.gmBroadcast(nil, text)
		end
		log(text)
	end
	-- other systems that close their week with the boards (weekly_challenge.lua: class rewards and the Discord post);
	-- ranked holds the week that ended, its entries with voc (players.vocation)
	for _, fn in ipairs(LB.resetHooks or {}) do
		local ok, err = pcall(fn, prev, ranked, awards)
		if not ok then
			log("reset hook: " .. tostring(err))
		end
	end
	log(string.format("weekly reset: week %d scored (%d titles), new week %d", prev, #awards, cur))
	for _, p in ipairs(Game.getPlayers()) do
		LB.deliverPending(p)
	end
	return true, prev, awards
end

-- ---------------------------------------------------------------- class ladder
local function vocationName(id)
	local v = Vocation(id)
	return v and v:getName() or ("Vocation " .. id)
end

-- the class tabs: one per class by default (ladder.tabs, V41); LB.lineGroups() keeps one per base class and its ascended
-- classes for what is kept by line (trending builds: the passive tree is the line's)
local function buildGroups(perClass)
	-- the ids of data/XML/vocations.xml (Vocation(id) of a missing id prints an engine warning), else a scan
	local ids, seen = {}, {}
	local f = io.open(cfg.ladder.vocationsFile, "r")
	if f then
		local text = f:read("*a")
		f:close()
		for tag in text:gmatch("<vocation%s[^>]*>") do
			local id = tonumber(tag:match('%sid%s*=%s*"(%d+)"'))
			if id and id > 0 and not seen[id] and Vocation(id) then
				seen[id] = true
				ids[#ids + 1] = id
			end
		end
	end
	if #ids == 0 then
		for id = 1, cfg.ladder.maxVocationId do
			local v = Vocation(id)
			if v and v:getId() == id then
				ids[#ids + 1] = id
			end
		end
	end
	local baseOf = cfg.ladder.baseOf or (Chaos.classes and Chaos.classes.baseOf)
	local demotion = function(id)
		local v = Vocation(id)
		local d = v and v.getDemotion and v:getDemotion()
		return d and d:getId() or nil
	end
	local groups = perClass and LB.classTabs(ids, baseOf, demotion) or LB.groups(ids, baseOf, demotion)
	for _, g in ipairs(groups) do
		local key = perClass and g.class or g.base
		g.name = vocationName(key)
		g.key = key
	end
	return groups
end

-- ladder.tabs "class": a tab per class (the key is the vocation id); "line": a tab per base class and its ascensions
function LB.classGroups()
	if not LB.groupsCache then
		LB.groupsCache = buildGroups(cfg.ladder.tabs ~= "line")
	end
	return LB.groupsCache
end

-- one group per class line (a base class and its two ascended classes, key = the base's vocation id). What the class
-- rewards pay by (O778, the owner's "Paga por linha"): the weekly class podium (weekly_class.lua), the Weekly Challenge
-- (weekly_challenge.lua) and the Greater Rift season brackets (greater_ladder.lua) pay one top 3 per line, as before
-- V41 / O771; the 21 class tabs stay a view. Trending builds keep their snapshot by line too (build_trends.lua).
function LB.lineGroups()
	if not LB.lineGroupsCache then
		LB.lineGroupsCache = buildGroups(false)
	end
	return LB.lineGroupsCache
end

-- a class tab, a whole line ("L<base>") or every class ("all"): LB.resolveGroup on the class tabs
local function groupByKey(key)
	return LB.resolveGroup(LB.classGroups(), key)
end
LB.groupByKey = groupByKey

-- the guild of each guid of `guids` (one query): {[guid] = guild name}
local function guildNames(guids)
	local ids = {}
	for _, g in ipairs(guids) do
		if tonumber(g) then
			ids[#ids + 1] = string.format("%d", g)
		end
	end
	local out = {}
	if #ids == 0 then
		return out
	end
	for _, r in ipairs(Chaos.select(string.format("SELECT m.`player_id`, g.`name` FROM `guild_membership` m JOIN `guilds` g " ..
		"ON g.`id` = m.`guild_id` WHERE m.`player_id` IN (%s)", table.concat(ids, ",")), {{"player_id", "n"}, {"name", "s"}})) do
		out[r.player_id] = r.name
	end
	return out
end
LB.guildNames = guildNames

-- rows (each with .guid) get .guild; the guid is left out of what is sent
local function addGuilds(...)
	local lists = {...}
	local guids = {}
	for _, rows in ipairs(lists) do
		for _, r in ipairs(rows) do
			guids[#guids + 1] = r.guid
		end
	end
	local names = guildNames(guids)
	for _, rows in ipairs(lists) do
		for _, r in ipairs(rows) do
			r.guild = names[r.guid]
			r.guid = nil
		end
	end
end

local function groupOfPlayer(player)
	local id = player:getVocation():getId()
	for _, g in ipairs(LB.classGroups()) do
		for _, v in ipairs(g.ids) do
			if v == id then
				return g
			end
		end
	end
	return LB.classGroups()[1]
end

local function ladderWhere(g)
	return string.format("`vocation` IN (%s) AND `group_id` < %d AND `deletion` = 0", table.concat(g.ids, ","),
		cfg.staffGroup) .. (ChaosAntibot and ChaosAntibot.heldClause and ChaosAntibot.heldClause("") or "")
end

-- the characters of class group g on the ladder: how many (cached), and the rows of a page (cached per page)
local function ladderTotal(g)
	local ck = tostring(g.key) .. ":n"
	local c = LB.ladder[ck]
	if c and os.time() - c.at < cfg.ladder.cacheSeconds then
		return c.n
	end
	local r = Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM `players` WHERE %s", ladderWhere(g)), {{"n", "n"}})[1]
	local n = r and r.n or 0
	LB.ladder[ck] = {at = os.time(), n = n}
	return n
end

local function ladderRows(g, page)
	page = math.max(1, math.floor(tonumber(page) or 1))
	local ck = tostring(g.key) .. ":" .. page
	local c = LB.ladder[ck]
	if c and os.time() - c.at < cfg.ladder.cacheSeconds then
		return c.rows
	end
	local rows = Chaos.select(string.format("SELECT `id`, `name`, `level`, `vocation`, `experience` FROM `players` " ..
		"WHERE %s ORDER BY `experience` DESC, `id` ASC LIMIT %d OFFSET %d", ladderWhere(g), cfg.rows, (page - 1) * cfg.rows),
		{{"id", "n"}, {"name", "s"}, {"level", "n"}, {"vocation", "n"}, {"experience", "n"}})
	for i, r in ipairs(rows) do
		r.rank = (page - 1) * cfg.rows + i
	end
	LB.ladder[ck] = {at = os.time(), rows = rows}
	return rows
end

-- the ladder rank of a character of group g (experience exp, guid): 1 + the characters ahead
local function ladderRankOf(g, guid, exp)
	local id = db.storeQuery(string.format("SELECT COUNT(*) AS `n` FROM `players` WHERE %s AND `id` <> %d AND " ..
		"(`experience` > %d OR (`experience` = %d AND `id` < %d))", ladderWhere(g), guid, exp, exp, guid))
	local ahead = 0
	if id then
		ahead = result.getNumber(id, "n")
		result.free(id)
	end
	return ahead + 1
end

-- a character of group g by name (exact, else the best one whose name starts with it): {id, name, experience} or nil
local function ladderFind(g, name)
	name = LB.searchName(name)
	name = name and name:gsub("[%%_\\]", "") or ""
	if name == "" then
		return nil
	end
	local cols = {{"id", "n"}, {"name", "s"}, {"experience", "n"}}
	local r = Chaos.select(string.format("SELECT `id`, `name`, `experience` FROM `players` WHERE %s AND `name` = %s LIMIT 1",
		ladderWhere(g), db.escapeString(name)), cols)[1]
	return r or Chaos.select(string.format("SELECT `id`, `name`, `experience` FROM `players` WHERE %s AND `name` LIKE %s " ..
		"ORDER BY `experience` DESC, `id` ASC LIMIT 1", ladderWhere(g), db.escapeString(name .. "%")), cols)[1]
end

-- the title shown next to a name: the one of this board if held, else the first; "+n" when more are held
local function firstTitle(guid, board)
	local t = LB.held.byGuid[guid]
	if not t or #t == 0 then
		return nil
	end
	local pick = t[1]
	for _, x in ipairs(t) do
		if x.board == board then
			pick = x
		end
	end
	return #t > 1 and string.format("%s +%d", pick.title, #t - 1) or pick.title
end

local function ladderRow(r)
	return {guid = r.id, rank = r.rank, name = r.name, value = r.level, level = r.level,
		vocation = vocationName(r.vocation), title = firstTitle(r.id),
		fallen = ChaosSeason and ChaosSeason.fallenMark and ChaosSeason.fallenMark(r.id) or nil} -- season_modes.lua
end

-- the class ladder of group g (a class, a line or every class), page `page`; find: a name, the page it is on
local function ladderBoard(player, g, page, find)
	local total = ladderTotal(g)
	local pages = LB.pageCount(total, cfg.rows)
	local found, notFound
	if find then
		local f = ladderFind(g, find)
		if f then
			local rank = ladderRankOf(g, f.id, f.experience)
			page, found = LB.pageOf(rank, cfg.rows), f.name
			pages = math.max(pages, page)
		else
			notFound = find
		end
	end
	page = LB.clampPage(page, pages)
	local rows, podium = {}, {}
	for _, r in ipairs(ladderRows(g, page)) do
		rows[#rows + 1] = ladderRow(r)
	end
	for i, r in ipairs(ladderRows(g, 1)) do
		if i <= 3 then
			podium[#podium + 1] = ladderRow(r)
		end
	end
	addGuilds(rows, podium)
	local own
	if LB.groupHas(g, player:getVocation():getId()) and player:getGroup():getId() < cfg.staffGroup then
		own = {rank = ladderRankOf(g, player:getGuid(), player:getExperience()), value = player:getLevel()}
	end
	return {key = cfg.ladder.key, group = g.key, rows = rows, own = own, total = total, page = page, pages = pages,
		podium = podium, found = found, notFound = notFound}
end

-- ---------------------------------------------------------------- protocol
local function sendMeta(player, open)
	local boards = {}
	for _, b in ipairs(cfg.boards) do
		-- byClass: the client draws class tabs for it (every board with LB.hasClassTabs, O409)
		boards[#boards + 1] = {key = b.key, name = b.name, weekly = true, value = b.value, count = b.count,
			title = not b.classAwards and b.title or nil, info = b.info, byClass = LB.hasClassTabs(cfg, b) or nil,
			format = b.format, classAwards = b.classAwards or nil, noReward = b.noReward or nil}
	end
	boards[#boards + 1] = {key = cfg.ladder.key, name = cfg.ladder.name, weekly = false, value = "Level",
		info = "Highest level per class, all time."}
	local groups = {}
	for _, g in ipairs(LB.classGroups()) do
		groups[#groups + 1] = {key = g.key, name = g.name, base = g.base} -- base: the dropdown's tree (owner 2026-12-08)
	end
	Chaos.send(player, OPCODE, "meta", {open = open and true or false, boards = boards, groups = groups,
		ownGroup = (groupOfPlayer(player) or {}).key,
		season = ChaosSeason and ChaosSeason.leaderboardMeta and ChaosSeason.leaderboardMeta(player) or nil}) -- season.lua
end

function LB.sendBoard(player, key, groupKey, season, mode, page, find)
	if not LB.boardEnabled(key) then
		return
	end
	-- the "Season" view (season.lua): only the running season's characters (mode: a tab of season_modes.lua)
	if season and ChaosSeason and ChaosSeason.sendBoard and ChaosSeason.sendBoard(player, key, groupKey, mode) then
		return
	end
	local now = LB.now()
	local data
	if key == cfg.ladder.key then
		local g = groupByKey(groupKey) or groupOfPlayer(player)
		if not g then
			return
		end
		data = ladderBoard(player, g, page, LB.searchName(find))
	else
		local b = boardByKey[key] or cfg.boards[1]
		local ranked = LB.rankedBoard(b.key)
		-- a board with class tabs (LB.hasClassTabs): the class, the line or "all" asked for; none or "all" = every class
		local g = LB.hasClassTabs(cfg, b) and groupKey and groupByKey(groupKey)
		if g and g.all then
			g = nil
		end
		if g then
			ranked = LB.filterClass(ranked, g.ids)
		end
		local found, notFound
		local searched = LB.searchName(find)
		if searched then
			local f = LB.findName(ranked, searched)
			if f then
				page, found = LB.pageOf(f.rank, cfg.rows), f.name
			else
				notFound = searched
			end
		end
		local pageRows, pages
		pageRows, page, pages = LB.page(ranked, page, cfg.rows)
		local function row(e)
			return {guid = e.guid, rank = e.rank, name = e.name, value = e.value, count = e.count,
				title = firstTitle(e.guid, b.key), vocation = e.voc and e.voc > 0 and vocationName(e.voc) or nil}
		end
		local rows, podium = {}, {}
		for _, e in ipairs(pageRows) do
			rows[#rows + 1] = row(e)
		end
		for i = 1, math.min(3, #ranked) do
			podium[#podium + 1] = row(ranked[i])
		end
		addGuilds(rows, podium)
		local mine = LB.find(ranked, player:getGuid())
		local champions, championGroup = {}, nil
		if b.classAwards then
			-- ranked per class (weekly_class.lua, O409): last week's podium of the line of the class tab shown (the own
			-- class's line on "All classes")
			-- the podium is paid per class line (O778): a class tab shows the podium of its line (cg.base, the line's key)
			local cg = g or groupOfPlayer(player)
			championGroup = LB.lineKeyOf(cg)
			if championGroup and ChaosWeeklyClass and ChaosWeeklyClass.champions then
				local okC, list = pcall(ChaosWeeklyClass.champions, championGroup)
				champions = okC and list or {}
			end
		else
			for _, a in ipairs(LB.held.awards) do
				if a.board == b.key then
					champions[#champions + 1] = {rank = a.rank, rankName = a.rankName, name = a.name, value = a.value,
						title = a.title}
				end
			end
		end
		data = {key = b.key, group = g and g.key or nil, rows = rows, total = #ranked, champions = champions,
			championGroup = championGroup, own = mine and {rank = mine.rank, value = mine.value, count = mine.count} or nil,
			page = page, pages = pages, podium = podium, found = found, notFound = notFound}
	end
	data.week = LB.current and LB.current.week or weekNow()
	data.resetIn = math.max(0, LB.nextReset(now, cfg.resetHour) - now)
	if ChaosDisplayScale and ChaosDisplayScale.apply then -- the viewer's display scale: the damage / healing boards
		data = ChaosDisplayScale.apply("leaderboard", player, data)
	end
	Chaos.send(player, OPCODE, "board", data)
end

-- ---------------------------------------------------------------- look text
local look = EventCallback
look.onLook = function(self, thing, position, distance, description)
	if thing and thing:isPlayer() then
		local titles = LB.held.byGuid[thing:getGuid()]
		if titles then
			local pronoun = thing:getId() == self:getId() and "You" or (thing:getSex() == PLAYERSEX_FEMALE and "She" or "He")
			local line = LB.lookText(titles, pronoun)
			if pronoun == "You" then
				line = line:gsub("^You holds", "You hold")
			end
			description = (description or "") .. "\n" .. line
		end
	end
	return description
end
-- after the base server's default_onLook (index 0), which builds the "You see ..." text and ignores what came before
look:register(100)

-- ---------------------------------------------------------------- events
local think = GlobalEvent("ChaosLeaderboardReset")
function think.onThink(interval)
	ensureWeek()
	LB.checkReset()
	return true
end
think:interval(cfg.checkSeconds * 1000)
think:register()

-- load the week, run a due reset, else load the titles held this week
function LB.refresh()
	ensureWeek()
	local done = LB.checkReset()
	if not done then
		loadHeld(LB.prevWeek(weekNow(), cfg.resetHour))
	end
	return done
end

local startup = GlobalEvent("ChaosLeaderboardStartup")
function startup.onStartup()
	LB.refresh()
	log(string.format("week %d, %d title(s) held", LB.current.week, #LB.held.awards))
	return true
end
startup:register()

local login = CreatureEvent("ChaosLeaderboardLogin")
function login.onLogin(player)
	player:registerEvent("ChaosLeaderboardExtended")
	addEvent(function(cid)
		local p = Player(cid)
		if p then
			LB.deliverPending(p)
		end
	end, 2500, player:getId())
	return true
end
login:type("login")
login:register()

local ext = CreatureEvent("ChaosLeaderboardExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	local key = type(data.board) == "string" and data.board or nil
	-- board answers read the database (the class ladder counts the players ahead); ratelimit.lua
	if msg.action == "get" and ChaosRateLimit and not ChaosRateLimit.allow(player, "leaderboard.get", 150) then
		return
	end
	-- a group key: a class (number), "L<base>" or "all" (LB.groupKey); anything else is no group
	local group = LB.groupKey(data.group) and data.group or nil
	if msg.action == "open" then
		sendMeta(player, true)
		LB.sendBoard(player, LB.boardEnabled(key) and key or cfg.boards[1].key)
	elseif msg.action == "get" then
		LB.sendBoard(player, key or cfg.boards[1].key, group, data.season == true,
			type(data.mode) == "string" and data.mode:sub(1, 12) or nil, Chaos.toInt(data.page, 1, 100000),
			type(data.find) == "string" and data.find or nil)
	end
end
ext:type("extendedopcode")
ext:register()

-- !leaderboard opens the window. Staff (/leaderboard): reset (process the weekly reset now, even if done),
-- shift <days> (move the leaderboard clock, for tests; 0 = real time), status.
local function onCommand(player, words, param)
	param = (param or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if words == "/leaderboard" and player:getGroup():getAccess() and param ~= "" then
		local cmd, arg = param:match("^(%S+)%s*(.*)$")
		if cmd == "reset" then
			local done, prev, awards = LB.checkReset(true)
			player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Leaderboard reset: week %s scored, %d title(s).",
				tostring(prev), awards and #awards or 0))
		elseif cmd == "shift" then
			LB.offset = math.floor((tonumber(arg) or 0) * 86400)
			local done = LB.refresh()
			player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Leaderboard clock shifted %s day(s): week %d%s.",
				arg, LB.current.week, done and ", weekly reset processed" or ""))
		else
			player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("Leaderboard: week %d, next reset in %d s, %d title(s) " ..
				"held (week %d), clock offset %d s.", ensureWeek().week, LB.nextReset(LB.now(), cfg.resetHour) - LB.now(),
				#LB.held.awards, LB.held.week, LB.offset))
		end
		return false
	end
	sendMeta(player, true)
	LB.sendBoard(player, cfg.boards[1].key)
	return false
end

-- staff only (players open the window from the menu)
local talk = TalkAction("/leaderboard")
function talk.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return false -- players open it from the menu
	end
	-- the test clock: every shift past a week end awards that week's titles and orbs again: an administrator only, logged
	local cmd = tostring(param or ""):lower():match("^%s*(%S*)")
	local value = cmd == "shift"
	if not Chaos.staffCommand(player, words, param, value) then
		return false
	end
	return onCommand(player, words, param)
end
talk:separator(" ")
talk:register()
