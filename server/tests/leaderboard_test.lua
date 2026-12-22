-- Run from the server/ folder: luajit tests/leaderboard_test.lua (and lua5.3; CI runs both)
-- Pure logic of the leaderboards (leaderboard_core.lua): the week key and reset time, record add/max, ranking and
-- ties, the titles and rewards of a weekly reset, the look text and the class grouping. Uses the real
-- leaderboard_config.lua.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

dofile("data/scripts/chaos/leaderboard_core.lua")
local LB = ChaosLeaderboard
local cfg = dofile("data/scripts/chaos/leaderboard_config.lua")
local H = cfg.resetHour

local function eq(a, b, m)
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

do
	local race = dofile("data/scripts/chaos/ssf_race_config.lua")
	for _, on in ipairs({true, false, true}) do
		local visible = LB.visibleBoards(cfg.boards, {enabled = on, board = race.board})
		local i = 0
		for _, b in ipairs(cfg.boards) do
			if on or b.key ~= race.board then
				i = i + 1
				eq(visible[i], b, "other boards and order unchanged")
			end
		end
		eq(#visible, #cfg.boards - (on and 0 or 1), "only the race follows its switch")
	end
end

local function t(y, mo, d, hh, mi)
	return ChaosTimezone.time({year = y, month = mo, day = d, hour = hh, min = mi or 0, sec = 0})
end

-- ---------------------------------------------------------------- week key (2026-10-05 is a Monday)
eq(H, 6, "the reset hour is the bounty board's roll hour")
eq(LB.week(t(2026, 10, 8, 12), H), 20261005, "Thursday -> Monday")
eq(LB.week(t(2026, 10, 5, 6, 0), H), 20261005, "Monday 06:00 starts the week")
eq(LB.week(t(2026, 10, 5, 5, 59), H), 20260928, "Monday 05:59 is still last week")
eq(LB.week(t(2026, 10, 12, 5, 59), H), 20261005, "next Monday 05:59: still this week")
eq(LB.week(t(2026, 10, 12, 6, 0), H), 20261012, "next Monday 06:00: new week")
eq(LB.week(t(2027, 1, 2, 12), H), 20261228, "over the year end")
eq(LB.week(t(2026, 10, 8, 12), H), ChaosBounty.week(t(2026, 10, 8, 12), {rollHour = 6}), "same rule as the bounty chest")
eq(LB.weekStart(20261005, H), t(2026, 10, 5, 6), "week start")
eq(LB.nextReset(t(2026, 10, 8, 12), H), t(2026, 10, 12, 6), "next reset")
eq(LB.nextReset(t(2026, 10, 5, 5, 0), H), t(2026, 10, 5, 6), "next reset an hour away")
eq(LB.nextReset(t(2026, 12, 30, 12), H), t(2027, 1, 4, 6), "next reset over the year end")
eq(LB.prevWeek(20261005, H), 20260928, "previous week")
eq(LB.prevWeek(20260105, H), 20251229, "previous week over the year end")
eq(LB.resetDue(nil, 20261005), true, "first run")
eq(LB.resetDue(20260928, 20261005), true, "new week")
eq(LB.resetDue(20261005, 20261005), false, "already done")
eq(LB.resetDue(20261012, 20261005), false, "clock went back: no reset")

-- ---------------------------------------------------------------- record add / max
local e = LB.merge(nil, 1000, "add", 100)
eq(e.value, 1000, "add new")
eq(e.count, 1, "count new")
eq(e.at, 100, "at new")
local changed
e, changed = LB.merge(e, 500, "add", 200)
eq(e.value, 1500, "add sums")
eq(e.count, 2, "add counts")
eq(e.at, 200, "add moves at")
eq(changed, true, "changed")
e, changed = LB.merge(e, 0, "add", 300)
eq(e.value, 1500, "add 0")
eq(e.count, 3, "add 0 still counts")
eq(e.at, 200, "add 0 keeps at")
eq(changed, false, "unchanged")

local m = LB.merge(nil, 5, "max", 100)
eq(m.value, 5, "max new")
m = LB.merge(m, 3, "max", 200)
eq(m.value, 5, "max keeps the best")
eq(m.at, 100, "max keeps at when not improved")
eq(m.count, 2, "max counts runs")
m = LB.merge(m, 9, "max", 300)
eq(m.value, 9, "max improves")
eq(m.at, 300, "max moves at when improved")
eq(LB.merge(nil, 7.9, "max", 1).value, 7, "integers")

-- ---------------------------------------------------------------- ranking and ties
local scores = {
	[10] = {value = 500, at = 50, name = "Ana", group = 1},
	[11] = {value = 900, at = 90, name = "Bo", group = 1},
	[12] = {value = 500, at = 40, name = "Cy", group = 1}, -- same value as Ana, reached it first
	[13] = {value = 500, at = 40, name = "Di", group = 1}, -- same value and time as Cy: higher guid
	[14] = {value = 0, at = 10, name = "Ed", group = 1}, -- no score: not listed
	[15] = {value = 9999, at = 1, name = "GM", group = 4} -- staff: not listed
}
local ranked = LB.rank(scores, cfg.staffGroup)
eq(#ranked, 4, "listed")
eq(ranked[1].name, "Bo", "1st")
eq(ranked[2].name, "Cy", "tie: reached first")
eq(ranked[3].name, "Di", "tie: lower guid")
eq(ranked[4].name, "Ana", "tie: reached last")
for i, r in ipairs(ranked) do
	eq(r.rank, i, "distinct ranks")
end
eq(LB.find(ranked, 10).rank, 4, "own rank")
eq(LB.find(ranked, 14), nil, "own rank without score")
eq(#LB.rank(scores, nil), 5, "no staff filter")

-- ---------------------------------------------------------------- titles at the reset
local rankedBoards = {
	worldboss = ranked,
	bounty = LB.rank({[20] = {value = 3, at = 5, name = "Hunter", group = 1}}, cfg.staffGroup),
	rift = {}
}
local awards = LB.awards(cfg.boards, rankedBoards, cfg)
eq(#awards, 4, "3 world boss + 1 bounty + 0 rift")
eq(awards[1].board, "worldboss", "board order")
eq(awards[1].name, "Bo", "world boss 1st")
eq(awards[1].title, "Bossbane", "world boss title")
eq(awards[1].rankName, "1st", "rank name")
eq(awards[3].name, "Di", "world boss 3rd")
eq(awards[4].board, "bounty", "bounty")
eq(awards[4].title, "Warden of the Hunt", "bounty title")
eq(awards[4].rank, 1, "bounty 1st")
eq(awards[1].items[1].id, cfg.rewards[1][1].id, "1st reward")
eq(awards[1].items[1].count, cfg.rewards[1][1].count, "1st reward count")
eq(awards[3].items[1].count, cfg.rewards[3][1].count, "3rd reward count")
awards[1].items[1].count = 0
eq(cfg.rewards[1][1].count > 0, true, "awards copy the reward items")
for _, a in ipairs(awards) do
	eq(a.name ~= "Ana", true, "4th gets nothing")
end
eq(#LB.awards(cfg.boards, {}, cfg), 0, "empty week: no titles")

local map = LB.titleMap(awards)
eq(#map[11], 1, "title map")
map[11][#map[11] + 1] = {title = "Riftwalker", rankName = "2nd"}
eq(LB.lookText(map[11], "She"), "She holds the titles Bossbane (1st), Riftwalker (2nd).", "look text, two titles")
eq(LB.lookText(map[20], "He"), "He holds the title Warden of the Hunt (1st).", "look text")
eq(LB.lookText(nil, "He"), nil, "no title")
local text = LB.broadcastText(cfg.boards, awards)
assert(text:find("Bossbane: Bo, Cy, Di", 1, true), text)
assert(text:find("Warden of the Hunt: Hunter", 1, true), text)
assert(not text:find("Riftwalker", 1, true), "no rift winners")

-- ---------------------------------------------------------------- class ladder groups
local baseOf = {[1] = 1, [5] = 1, [10] = 1, [4] = 4, [8] = 4, [14] = 4, [11] = 11, [12] = 11, [13] = 11}
local demotions = {[20] = 11, [21] = 20} -- vocations the mapping does not know: grouped by their demotion chain
local function demotion(id)
	return demotions[id]
end
eq(LB.groupOf(14, baseOf, demotion), 4, "mapped")
eq(LB.groupOf(21, baseOf, demotion), 11, "demotion chain into a mapped base")
eq(LB.groupOf(30, baseOf, demotion), 30, "unknown: its own group")
eq(LB.groupOf(8, nil, function(id) return id == 8 and 4 or 0 end), 4, "no mapping: demotion only")
local groups = LB.groups({13, 1, 4, 8, 5, 10, 11, 12, 14, 30}, baseOf, demotion)
eq(#groups, 4, "groups")
eq(groups[1].base, 1, "group order")
eq(table.concat(groups[1].ids, ","), "1,5,10", "group ids")
eq(table.concat(groups[3].ids, ","), "11,12,13", "thief line")
eq(groups[4].base, 30, "unmapped vocation")
-- V41: one tab per class, the base class first in its line
local tabs = LB.classTabs({15, 7, 3, 13, 1, 4, 8, 5, 10, 11, 12, 14}, {[1] = 1, [5] = 1, [10] = 1, [3] = 3, [7] = 3,
	[15] = 3, [4] = 4, [8] = 4, [14] = 4, [11] = 11, [12] = 11, [13] = 11}, nil)
eq(#tabs, 12, "a tab per class")
local order = {}
for i, t in ipairs(tabs) do
	order[i] = t.class
	eq(#t.ids, 1, "one vocation per tab " .. i)
	eq(t.ids[1], t.class, "the tab's own vocation " .. i)
end
eq(table.concat(order, ","), "1,5,10,3,7,15,4,8,14,11,12,13", "lines in base order, the base first")
eq(tabs[6].class, 15, "the Beastmaster has its own tab")
eq(tabs[6].base, 3, "in the Ranger line")
eq(tabs[4].class, 3, "the Ranger tab holds the Ranger")
eq(table.concat(tabs[4].ids, ","), "3", "and nobody else")

-- "min" boards (the Cinderheart's fastest kills, uber.lua): the lowest value wins and ranks first
local f = LB.merge(nil, 300, "min", 10)
eq(f.value, 300, "min: first time")
f = LB.merge(f, 420, "min", 20)
eq(f.value, 300, "min: a slower kill keeps the best")
eq(f.count, 2, "min: both kills counted")
local _, ch = LB.merge(f, 250, "min", 30)
eq(f.value, 250, "min: a faster kill")
eq(ch, true, "min: changed")
eq(LB.merge(nil, 0, "min", 1).value, 0, "min: 0 is no time")
local fast = LB.rank({[1] = {value = 400, at = 1, group = 1, voc = 4}, [2] = {value = 250, at = 2, group = 1, voc = 8},
	[3] = {value = 250, at = 1, group = 1, voc = 4}, [4] = {value = 0, at = 1, group = 1}}, cfg.staffGroup, true)
eq(#fast, 3, "min: no time, no row")
eq(fast[1].guid, 3, "min: fastest first, the earlier on a tie")
eq(fast[2].guid, 2, "min: second")
eq(fast[3].guid, 1, "min: slowest last")
local knights = LB.filterClass(fast, {4, 8})
eq(#knights, 3, "class filter: both vocations")
local only4 = LB.filterClass(fast, {4})
eq(#only4, 2, "class filter")
eq(only4[1].guid, 3, "class filter keeps the order")
eq(only4[2].rank, 2, "class filter ranks again")
for _, b in ipairs(cfg.boards) do
	if b.mode == "min" then
		eq(b.format, "time", "a min board shows times: " .. b.key)
	end
end

-- ---------------------------------------------------------------- the grouped class dropdown (owner 2026-12-08)
eq(LB.lineKey(3), "L3", "line key")
local k, v = LB.groupKey(4)
eq(k, "class", "a number is a class") eq(v, 4, "its id")
k, v = LB.groupKey("12")
eq(k, "class", "its text too") eq(v, 12, "the id of the text")
k, v = LB.groupKey("L3")
eq(k, "line", "L<base> is a line") eq(v, 3, "the line's base")
eq(LB.groupKey("all"), "all", "every class")
eq(LB.groupKey("Lx"), nil, "no line")
eq(LB.groupKey(1.5), nil, "no fraction")
eq(LB.groupKey(0 / 0), nil, "no NaN")
eq(LB.groupKey(-2), nil, "no negative id")
eq(LB.groupKey({}), nil, "no table")
eq(LB.groupKey(string.rep("1", 40)), nil, "no long text")
-- the class tabs of three lines: a base class first, then its ascended classes
local ctabs = {{key = 1, base = 1, ids = {1}, name = "Warrior"}, {key = 5, base = 1, ids = {5}, name = "Juggernaut"},
	{key = 9, base = 1, ids = {9}, name = "Berserker"}, {key = 2, base = 2, ids = {2}, name = "Ranger"},
	{key = 6, base = 2, ids = {6}, name = "Deadeye"}, {key = 3, base = 3, ids = {3}, name = "Mystic"}}
eq(LB.resolveGroup(ctabs, 5).name, "Juggernaut", "a class tab as it is")
eq(LB.resolveGroup(ctabs, "5").key, 5, "a class key as text")
local line = LB.resolveGroup(ctabs, "L1")
eq(line.key, "L1", "line key") eq(line.name, "Warrior", "named after the base class") eq(line.line, true, "a line")
eq(table.concat(line.ids, ","), "1,5,9", "the base class and its ascended classes")
eq(table.concat(LB.resolveGroup(ctabs, "L2").ids, ","), "2,6", "the second line")
eq(table.concat(LB.resolveGroup(ctabs, "all").ids, ","), "1,2,3,5,6,9", "every class")
eq(LB.resolveGroup(ctabs, "L7"), nil, "no such line")
eq(LB.resolveGroup(ctabs, 40), nil, "no such class")
eq(LB.resolveGroup(nil, "L1"), nil, "no groups")
-- ladder.tabs "line": a group per line (key = base, no base field) is its own line
local ltabs = {{key = 1, ids = {1, 5, 9}, name = "Warrior"}, {key = 2, ids = {2, 6}, name = "Ranger"}}
eq(table.concat(LB.resolveGroup(ltabs, "L1").ids, ","), "1,5,9", "a line of the line tabs")
eq(LB.groupHas(line, 9), true, "the line holds an ascended class")
eq(LB.groupHas(line, 2), false, "not another line's class")
eq(LB.groupHas(nil, 2), false, "no group")
-- a board filtered to a whole line ranks again
local lineRanked = LB.filterClass(LB.rank({[1] = {value = 9, at = 1, voc = 5}, [2] = {value = 8, at = 1, voc = 2},
	[3] = {value = 7, at = 1, voc = 9}}, cfg.staffGroup), line.ids)
eq(#lineRanked, 2, "the line's rows") eq(lineRanked[2].guid, 3, "the Berserker second") eq(lineRanked[2].rank, 2, "ranked again")

-- ---------------------------------------------------------------- pages and search
local list = {}
for i = 1, 45 do
	list[i] = {rank = i, name = "Hero" .. i}
end
local pg, at, pages = LB.page(list, 1, 20)
eq(#pg, 20, "a full page") eq(at, 1, "page 1") eq(pages, 3, "45 rows are 3 pages")
pg, at = LB.page(list, 3, 20)
eq(#pg, 5, "the last page") eq(pg[1].rank, 41, "starts at 41") eq(at, 3, "page 3")
pg, at = LB.page(list, 9, 20)
eq(at, 3, "past the end: the last page")
pg, at = LB.page(list, "x", 20)
eq(at, 1, "no number: page 1")
pg, at, pages = LB.page({}, 2, 20)
eq(#pg, 0, "no rows") eq(at, 1, "page 1 of nothing") eq(pages, 1, "one empty page")
eq(LB.pageCount(40, 20), 2, "40 rows: 2 pages") eq(LB.pageCount(0, 20), 1, "no rows: 1 page")
eq(LB.clampPage(0 / 0, 4), 1, "NaN page") eq(LB.clampPage(2.7, 4), 2, "a whole page")
eq(LB.pageOf(21, 20), 2, "rank 21 is on page 2") eq(LB.pageOf(20, 20), 1, "rank 20 on page 1")
eq(LB.findName(list, "  HERO12 ").rank, 12, "a name in any case, trimmed")
eq(LB.findName(list, "hero4").rank, 4, "the exact name before a longer one")
eq(LB.findName(list, "hero").rank, 1, "else the first that starts with it")
eq(LB.findName(list, "nobody"), nil, "not on the board")
eq(LB.findName(list, "   "), nil, "an empty search")
eq(LB.findName(list, 5), nil, "no text")
eq(LB.searchName(string.rep("a", 50)), string.rep("a", 30), "at most a name's length")

print("leaderboard_test: OK")
