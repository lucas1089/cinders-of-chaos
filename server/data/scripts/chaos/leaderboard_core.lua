-- Leaderboards: pure logic (no engine calls), shared by leaderboard.lua and server/tests/leaderboard_test.lua.
--   ChaosLeaderboard.week(t, hour)          week key (YYYYMMDD of the Monday) of unix time t; the week starts Monday `hour`
--                                           (the bounty board's rule: ChaosBounty.week)
--   ChaosLeaderboard.weekStart(week, hour)  unix time the week starts; nextReset(t, hour); prevWeek(week, hour)
--   ChaosLeaderboard.merge(e, value, mode, now)   apply one record ("add" or "max") to a score entry
--   ChaosLeaderboard.rank(scores, staffGroup)     sorted list with ranks (value desc, then who got there first, then guid)
--   ChaosLeaderboard.awards(boards, ranked, cfg)  the titles and rewards of a weekly reset (classAwards boards: none)
--   ChaosLeaderboard.hasClassTabs(cfg, board)      class tabs on a weekly board (O409)
--   ChaosLeaderboard.groupOf(vocId, baseOf, demotion)   base class of a vocation (class ladder)
--   ChaosLeaderboard.classTabs(vocIds, baseOf, demotion) one tab per class (V41); lineKeyOf(g) its class line (O778)
--   ChaosLeaderboard.groupKey(key) / resolveGroup(groups, key)   a class, a whole line ("L<base>") or every class ("all"),
--                                           the grouped class dropdown of the window (owner 2026-12-08)
--   ChaosLeaderboard.page(list, page, per) / findName(list, name)  the pages of a board and the search by name
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

if not ChaosBounty or not ChaosBounty.week then
	dofile("data/scripts/chaos/bounty_core.lua")
end

ChaosLeaderboard = ChaosLeaderboard or {}
local LB = ChaosLeaderboard

-- The race is independent of the seasonal Self-Found mode. Leave the source list intact.
function LB.visibleBoards(boards, race)
	local out = {}
	for _, b in ipairs(boards) do
		if b.key ~= race.board or race.enabled == true then
			out[#out + 1] = b
		end
	end
	return out
end

-- ---------------------------------------------------------------- weeks
function LB.week(t, hour)
	return ChaosBounty.week(t, {rollHour = hour})
end

function LB.weekStart(week, hour)
	local y, m, d = math.floor(week / 10000), math.floor(week / 100) % 100, week % 100
	return ChaosTimezone.time({year = y, month = m, day = d, hour = hour, min = 0, sec = 0})
end

function LB.nextReset(t, hour)
	local w = LB.week(t, hour)
	local y, m, d = math.floor(w / 10000), math.floor(w / 100) % 100, w % 100
	return ChaosTimezone.time({year = y, month = m, day = d + 7, hour = hour, min = 0, sec = 0})
end

function LB.prevWeek(week, hour)
	return LB.week(LB.weekStart(week, hour) - 3600, hour)
end

-- ---------------------------------------------------------------- records
-- e = {value, count, at} or nil. Returns the entry (new or updated) and whether the value changed.
-- add: value grows by `value`; max: value becomes the best of both. `at` is when the value last changed, so on a tie
-- the player who reached it first ranks higher. count = how many records (kills, contracts, runs) this week.
function LB.merge(e, value, mode, now)
	value = math.floor(tonumber(value) or 0)
	e = e or {value = 0, count = 0, at = now}
	e.count = (e.count or 0) + 1
	local before = e.value or 0
	if mode == "min" then -- lower is better (a fastest kill in seconds); 0 = no value yet
		if value > 0 and (before <= 0 or value < before) then
			e.value = value
		end
	elseif mode == "max" then
		if value > before then
			e.value = value
		end
	else
		if value > 0 then
			e.value = before + value
		end
	end
	local changed = e.value ~= before
	if changed then
		e.at = now
	end
	return e, changed
end

-- ---------------------------------------------------------------- ranking
local function before(a, b)
	if a.value ~= b.value then
		return a.value > b.value
	end
	if (a.at or 0) ~= (b.at or 0) then
		return (a.at or 0) < (b.at or 0)
	end
	return a.guid < b.guid
end
LB.before = before

-- scores = {[guid] = {value, count, at, name, group, ...}} -> array of entries (value > 0, below staffGroup), each
-- with .guid and .rank 1..n. Equal values: the earlier `at` wins, then the lower guid (ranks are never shared).
-- ascending = true: the lowest value first (boards of mode "min", fastest times)
function LB.rank(scores, staffGroup, ascending)
	local list = {}
	for guid, e in pairs(scores) do
		if (e.value or 0) > 0 and (not staffGroup or (e.group or 1) < staffGroup) then
			e.guid = guid
			list[#list + 1] = e
		end
	end
	table.sort(list, ascending and function(a, b)
		if a.value ~= b.value then
			return a.value < b.value
		end
		return before(a, b)
	end or before)
	for i, e in ipairs(list) do
		e.rank = i
	end
	return list
end

-- the entries of a ranked list whose vocation is one of `ids` (a class tab), ranked again 1..n
function LB.filterClass(ranked, ids)
	local set, out = {}, {}
	for _, id in ipairs(ids or {}) do
		set[id] = true
	end
	for _, e in ipairs(ranked) do
		if set[e.voc or -1] then
			out[#out + 1] = {guid = e.guid, name = e.name, value = e.value, count = e.count, at = e.at, voc = e.voc,
				rank = #out + 1}
		end
	end
	return out
end

-- whether a weekly board has class tabs (O409): a byClass board, or any board while cfg.classTabs is on and the board
-- has no noClassTabs
function LB.hasClassTabs(cfg, b)
	if not b then
		return false
	end
	return b.byClass == true or (cfg and cfg.classTabs == true and not b.noClassTabs) or false
end

-- rank of guid in a ranked list, or nil
function LB.find(ranked, guid)
	for _, e in ipairs(ranked) do
		if e.guid == guid then
			return e
		end
	end
	return nil
end

-- ---------------------------------------------------------------- weekly reset
-- boards = cfg.boards; ranked = {[boardKey] = ranked list of the week that ended}
-- -> list of {board, boardName, title, rank, rankName, guid, name, value, items}, board order then rank
function LB.awards(boards, ranked, cfg)
	local out = {}
	for _, b in ipairs(boards) do
		-- classAwards (O409, weekly_class.lua): ranked per class at the reset, no overall title or orbs
		local list = not b.classAwards and ranked[b.key] or {}
		for i = 1, math.min(cfg.top or 3, #list) do
			local e = list[i]
			local items = {}
			for _, it in ipairs(not b.noReward and (cfg.rewards or {})[i] or {}) do -- noReward: the title only
				items[#items + 1] = {id = it.id, count = it.count}
			end
			out[#out + 1] = {board = b.key, boardName = b.name, title = b.title, rank = i,
				rankName = (cfg.rankNames or {})[i] or ("#" .. i), guid = e.guid, name = e.name, value = e.value,
				items = items}
		end
	end
	return out
end

-- whether a reset is due: the week now is later than the last processed one (never when the clock went back)
function LB.resetDue(lastDone, current)
	return lastDone == nil or current > lastDone
end

-- titles held by one player: awards (of one week) -> {[guid] = {"Bossbane (1st)", ...}}
function LB.titleMap(awards)
	local map = {}
	for _, a in ipairs(awards) do
		map[a.guid] = map[a.guid] or {}
		local list = map[a.guid]
		list[#list + 1] = {title = a.title, rank = a.rank, rankName = a.rankName, board = a.board}
	end
	return map
end

-- look text line for a player's titles, or nil
function LB.lookText(titles, pronoun)
	if not titles or #titles == 0 then
		return nil
	end
	local parts = {}
	for _, t in ipairs(titles) do
		parts[#parts + 1] = string.format("%s (%s)", t.title, t.rankName)
	end
	return string.format("%s holds the title%s %s.", pronoun or "He", #parts > 1 and "s" or "", table.concat(parts, ", "))
end

-- broadcast text of a reset
-- in `lang` (server/README.md "Server texts in pt-BR (Chaos.t)"); English without ChaosI18n
function LB.broadcastText(boards, awards, lang)
	local function T(key, ...)
		if ChaosI18n then
			return ChaosI18n.text(lang, key, ...)
		end
		return select("#", ...) > 0 and string.format(key, ...) or key
	end
	local parts = {}
	for _, b in ipairs(boards) do
		local names = {}
		for _, a in ipairs(awards) do
			if a.board == b.key then
				names[#names + 1] = a.name
			end
		end
		if #names > 0 then
			parts[#parts + 1] = string.format("%s: %s", b.title, table.concat(names, ", "))
		end
	end
	if #parts == 0 then
		return T("A new leaderboard week begins! Nobody placed on last week's boards.")
	end
	return T("A new leaderboard week begins! Last week's champions - %s.", table.concat(parts, "; "))
end

-- ---------------------------------------------------------------- class ladder
-- base class of a vocation: baseOf[id] if listed, else follow demotion(id) (returns an id or nil/0) down to the base.
function LB.groupOf(vocId, baseOf, demotion)
	if baseOf and baseOf[vocId] then
		return baseOf[vocId]
	end
	local id, guard = vocId, 0
	while demotion and guard < 10 do
		local d = demotion(id)
		if not d or d == 0 or d == id then
			break
		end
		id = d
		guard = guard + 1
	end
	if baseOf and baseOf[id] then
		return baseOf[id]
	end
	return id
end

-- vocation ids (that exist) -> ordered groups {{base = id, ids = {...}}} (bases in id order)
function LB.groups(vocIds, baseOf, demotion)
	local byBase, order = {}, {}
	table.sort(vocIds)
	for _, id in ipairs(vocIds) do
		local base = LB.groupOf(id, baseOf, demotion)
		if not byBase[base] then
			byBase[base] = {base = base, ids = {}}
			order[#order + 1] = base
		end
		table.insert(byBase[base].ids, id)
	end
	table.sort(order)
	local out = {}
	for _, base in ipairs(order) do
		out[#out + 1] = byBase[base]
	end
	return out
end

-- one tab per class (V41, seen in a client: the Beastmaster rows were in the Ranger tab of the weekly class board):
-- vocation ids -> ordered groups {{base = line base, class = id, ids = {id}}}, the lines in base id order, inside a line
-- the base class first, then its ascended classes in id order
function LB.classTabs(vocIds, baseOf, demotion)
	local out = {}
	for _, g in ipairs(LB.groups(vocIds, baseOf, demotion)) do
		local ids = {}
		for _, id in ipairs(g.ids) do
			ids[#ids + 1] = id
		end
		table.sort(ids, function(a, b)
			if (a == g.base) ~= (b == g.base) then
				return a == g.base
			end
			return a < b
		end)
		for _, id in ipairs(ids) do
			out[#out + 1] = {base = g.base, class = id, ids = {id}}
		end
	end
	return out
end

-- the class line key of a class group (O778: the class rewards pay per line): a class tab of LB.classTabs carries its
-- line in base, a line group of LB.groups is its own line (base); a group with neither keeps its key; nil -> nil
function LB.lineKeyOf(g)
	if type(g) ~= "table" then
		return nil
	end
	return g.base or g.key
end

-- ---------------------------------------------------------------- the class dropdown (owner 2026-12-08)
-- The window's class dropdown is a tree: "All", each base class as a header (its whole line: the base class and its
-- ascended classes) and under it its ascended classes. A group key of a request is one of:
--   a class key (the vocation id, a tab of LB.classTabs), a number or its text
--   "L<base>"   a whole class line (the base class's vocation id)
--   "all"       every class
-- LB.groupKey(key) -> "class", id | "line", base | "all" | nil (anything else)
function LB.lineKey(base)
	return "L" .. tostring(math.floor(tonumber(base) or 0))
end

function LB.groupKey(key)
	if type(key) == "number" then
		if key == key and key >= 1 and key <= 100000 and key == math.floor(key) then
			return "class", key
		end
		return nil
	end
	if type(key) ~= "string" or #key > 12 then
		return nil
	end
	if key == "all" then
		return "all"
	end
	local base = key:match("^L(%d+)$")
	if base then
		base = tonumber(base)
		if base >= 1 and base <= 100000 then
			return "line", base
		end
		return nil
	end
	local id = key:match("^(%d+)$")
	if id then
		return LB.groupKey(tonumber(id))
	end
	return nil
end

-- groups: the class tabs ({key, name, base, ids}); a group without base is a line of its own (ladder.tabs "line").
-- -> the group the key names: a class tab as it is, a line {key = "L<base>", base, name = the base class's name,
-- ids = every id of the line's tabs, line = true}, every class {key = "all", ids = all, all = true}; nil when the key
-- names nothing of groups
function LB.resolveGroup(groups, key)
	local kind, id = LB.groupKey(key)
	if not kind or type(groups) ~= "table" then
		return nil
	end
	if kind == "class" then
		for _, g in ipairs(groups) do
			if g.key == id then
				return g
			end
		end
		return nil
	end
	local ids, name, seen = {}, nil, {}
	for _, g in ipairs(groups) do
		local base = g.base or g.key
		if kind == "all" or base == id then
			if g.key == base and not name then
				name = g.name
			end
			for _, v in ipairs(g.ids or {}) do
				if not seen[v] then
					seen[v] = true
					ids[#ids + 1] = v
				end
			end
		end
	end
	if #ids == 0 then
		return nil
	end
	table.sort(ids)
	if kind == "all" then
		return {key = "all", ids = ids, all = true}
	end
	return {key = LB.lineKey(id), base = id, name = name, ids = ids, line = true}
end

-- whether a group (LB.resolveGroup) holds vocation id voc
function LB.groupHas(g, voc)
	for _, v in ipairs(type(g) == "table" and g.ids or {}) do
		if v == voc then
			return true
		end
	end
	return false
end

-- ---------------------------------------------------------------- pages and search (owner 2026-12-08)
-- the number of pages of `total` rows, `per` a page (at least 1)
function LB.pageCount(total, per)
	per = math.max(1, math.floor(tonumber(per) or 1))
	return math.max(1, math.ceil((tonumber(total) or 0) / per))
end

-- the page asked for, inside 1..pages (anything else: 1)
function LB.clampPage(page, pages)
	page = tonumber(page)
	if not page or page ~= page then
		return 1
	end
	return math.max(1, math.min(math.max(1, pages or 1), math.floor(page)))
end

-- list: a ranked list -> the entries of page `page` (`per` a page), the page shown and the page count
function LB.page(list, page, per)
	per = math.max(1, math.floor(tonumber(per) or 1))
	local pages = LB.pageCount(#list, per)
	page = LB.clampPage(page, pages)
	local out = {}
	for i = (page - 1) * per + 1, math.min(#list, page * per) do
		out[#out + 1] = list[i]
	end
	return out, page, pages
end

-- the search text of a name: trimmed, lower case, at most 30 characters (a character name); nil when empty or no text
function LB.searchName(name)
	if type(name) ~= "string" then
		return nil
	end
	name = name:sub(1, 30):gsub("^%s+", ""):gsub("%s+$", ""):lower()
	if name == "" then
		return nil
	end
	return name
end

-- the entry of a ranked list whose name is `name` (any case; LB.searchName), else the first whose name starts with it,
-- else nil
function LB.findName(list, name)
	name = LB.searchName(name)
	if not name then
		return nil
	end
	local prefix
	for _, e in ipairs(list) do
		local n = type(e.name) == "string" and e.name:lower() or ""
		if n == name then
			return e
		end
		if not prefix and n:sub(1, #name) == name then
			prefix = e
		end
	end
	return prefix
end

-- the page of rank `rank` (`per` a page)
function LB.pageOf(rank, per)
	per = math.max(1, math.floor(tonumber(per) or 1))
	return math.max(1, math.ceil((tonumber(rank) or 1) / per))
end
