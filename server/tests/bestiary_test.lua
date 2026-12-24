-- Run from the server/ folder: luajit tests/bestiary_test.lua (and lua5.3; CI runs both)
-- Pure logic of the bestiary and kill tasks (bestiary_core.lua): difficulty, stages, points, ranks, categories, the
-- catalogue, task windows, the board, kill matching, the accept limits, rewards, the window views and packets.
-- Uses the real bestiary_config.lua, bestiary_spawns.lua and bounty_config.lua.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

dofile("data/scripts/chaos/bestiary_core.lua")
local C = ChaosBestiaryCore
local cfg = dofile("data/scripts/chaos/bestiary_config.lua")
local spawns = dofile("data/scripts/chaos/bestiary_spawns.lua")
local bountyCfg = dofile("data/scripts/chaos/bounty_config.lua")

local function eq(a, b, m)
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

-- ---------------------------------------------------------------- config sanity
local prevMax = 0
for i, d in ipairs(cfg.difficulties) do
	assert(d.maxLevel > prevMax, "difficulty bands go up: " .. d.key)
	prevMax = d.maxLevel
	eq(#d.kills, 4, d.key .. " four stages")
	eq(#d.points, 4, d.key .. " four point steps")
	for s = 2, 4 do
		assert(d.kills[s] > d.kills[s - 1], d.key .. " kills go up")
	end
	assert(d.bonus.damage >= 1 and d.bonus.damage <= 3 and d.bonus.exp >= 1 and d.bonus.exp <= 3, "bonus 1-3%")
	if i > 1 then
		assert(C.stagePoints(d, 4) >= C.stagePoints(cfg.difficulties[i - 1], 4), "harder pays more points")
	end
end
eq(#cfg.stageNames, 4)
for i = 2, #cfg.ranks do
	assert(cfg.ranks[i].points > cfg.ranks[i - 1].points and cfg.ranks[i].exp > cfg.ranks[i - 1].exp, "ranks go up")
end
local catKeys = {}
for _, c in ipairs(cfg.categories) do
	assert(not catKeys[c.key], "category key once: " .. c.key)
	catKeys[c.key] = true
end
assert(catKeys.bosses and catKeys.chaos and catKeys.other, "fixed categories")
for _, v in pairs(cfg.raceFallback) do
	assert(catKeys[v], "race fallback is a category: " .. v)
end

-- ---------------------------------------------------------------- level and difficulty
eq(C.estimateLevel({minLevel = 600, maxLevel = 800}, cfg), 700, "level range: the middle")
eq(C.estimateLevel({exp = 100, health = 0}, cfg), 16, "1.6 x sqrt(100)")
eq(C.estimateLevel({exp = 100, health = 6000}, cfg), 24, "health raises it, at most x1.5")
eq(C.estimateLevel({exp = 0}, cfg), 2, "no experience: 1.6 rounded")
eq(C.estimateLevel({exp = 1e9}, cfg), cfg.maxLevel, "capped")
eq(C.difficultyOf(5, false, cfg).key, "harmless")
eq(C.difficultyOf(14, false, cfg).key, "harmless")
eq(C.difficultyOf(15, false, cfg).key, "easy")
eq(C.difficultyOf(100, false, cfg).key, "medium")
eq(C.difficultyOf(300, false, cfg).key, "hard")
eq(C.difficultyOf(700, false, cfg).key, "challenging")
eq(C.difficultyOf(1500, false, cfg).key, "deadly")
eq(C.difficultyOf(5, true, cfg).key, "boss", "the boss flag wins")
eq(C.difficultyByKey("hard", cfg).name, "Hard")
eq(C.difficultyByKey("boss", cfg), cfg.boss)
eq(C.difficultyByKey("nope", cfg), nil)

-- ---------------------------------------------------------------- stages
local medium = C.difficultyByKey("medium", cfg)
local th = C.thresholds(medium, 200, cfg)
eq(table.concat(th, ","), "1,25,250,1000", "normal thresholds")
local few = C.thresholds(medium, 3, cfg)
eq(table.concat(few, ","), "1,5,50,200", "few spawns: x0.2")
local none = C.thresholds(medium, 0, cfg)
eq(table.concat(none, ","), "1,25,250,1000", "no spawns at all keeps the normal numbers")
local tiny = C.thresholds({kills = {1, 2, 3, 5}, points = {1, 1, 1, 1}}, 1, cfg)
eq(table.concat(tiny, ","), "1,2,3,4", "at least the stage number and strictly increasing")
eq(table.concat(C.thresholds(cfg.boss, 1, cfg), ","), "1,2,3,5", "bosses keep their numbers")
-- pack combat (pace): the kill-goal factor on every stage after the first
eq(table.concat(C.thresholds(medium, 200, cfg, 5), ","), "1,125,1250,5000", "pace x5: Discovered at 1 kill still")
eq(table.concat(C.thresholds(medium, 3, cfg, 5), ","), "1,25,250,1000", "pace x5 and few spawns")
eq(table.concat(C.thresholds(medium, 200, cfg, 1), ","), "1,25,250,1000", "pace x1 unchanged")
eq(table.concat(C.thresholds(cfg.boss, 1, cfg, 5), ","), "1,2,3,5", "pace: bosses keep theirs")
do
	local saved = cfg.goalOf
	cfg.goalOf = function(info, level) return info.name == "Paced" and 2.7 or 1 end
	local e1 = C.buildEntry({name = "Paced", exp = 100, health = 100}, {spawns = 50}, cfg)
	eq(e1.goal, 2.7, "pace: the entry keeps its goal")
	eq(e1.th[4], math.floor(C.difficultyOf(e1.level, false, cfg).kills[4] * 2.7 + 0.5), "pace: the entry's thresholds")
	local e2 = C.buildEntry({name = "Paced", exp = 100, health = 100, boss = true}, {spawns = 50}, cfg)
	eq(e2.goal, 1, "pace: a boss entry has no goal factor")
	cfg.goalOf = saved
end
eq(C.stageOf(0, th), 0)
eq(C.stageOf(1, th), 1)
eq(C.stageOf(24, th), 1)
eq(C.stageOf(25, th), 2)
eq(C.stageOf(999, th), 3)
eq(C.stageOf(5000, th), 4)
eq(C.nextOf(0, th), 1)
eq(C.nextOf(30, th), 250)
eq(C.nextOf(1000, th), nil, "complete: no next")
local k, before, after = C.addKill(24, th)
eq(k, 25); eq(before, 1); eq(after, 2)
k, before, after = C.addKill(3, th)
eq(before, after, "no new stage")
eq(C.stagePoints(medium, 0), 0)
eq(C.stagePoints(medium, 2), 5)
eq(C.stagePoints(medium, 4), 20)
eq(C.stagePoints(medium, 9), 20, "capped at four")

-- ---------------------------------------------------------------- ranks
local r = C.rankOf(0, cfg)
eq(r.name, "Novice"); eq(r.exp, 0); eq(r.next, 100); eq(r.nextName, "Tracker")
r = C.rankOf(299, cfg)
eq(r.name, "Tracker"); eq(r.exp, 0.5)
r = C.rankOf(1000000, cfg)
eq(r.name, "Monster Sage"); eq(r.next, nil)

-- ---------------------------------------------------------------- categories
eq(C.categoryOf("Dragon Lord", "blood", false, false, cfg), "dragons")
eq(C.categoryOf("Demon", "fire", false, false, cfg), "demons")
eq(C.categoryOf("Ghoul", "undead", false, false, cfg), "undead")
eq(C.categoryOf("Orc Berserker", "blood", false, false, cfg), "humanoids")
eq(C.categoryOf("Bandit", "blood", false, false, cfg), "humans")
eq(C.categoryOf("Wolf", "blood", false, false, cfg), "beasts")
eq(C.categoryOf("Giant Spider", "venom", false, false, cfg), "vermin", "the last word first")
eq(C.categoryOf("Frost Dragon", "undead", false, false, cfg), "dragons", "not 'frost' (humanoids)")
eq(C.categoryOf("Demon Skeleton", "undead", false, false, cfg), "undead")
eq(C.categoryOf("Orc Berserker", "blood", false, false, cfg), "humanoids", "an earlier word when the last matches nothing")
eq(C.categoryOf("Tarantula", "venom", false, false, cfg), "vermin")
eq(C.categoryOf("Fire Elemental", "fire", false, false, cfg), "elementals")
eq(C.categoryOf("Vhalkareth", "blood", true, false, cfg), "bosses", "bosses first")
eq(C.categoryOf("Dragon Thing", "blood", false, true, cfg), "chaos", "Chaos monsters next")
eq(C.categoryOf("Xyzzy", "undead", false, false, cfg), "undead", "race fallback")
eq(C.categoryOf("Xyzzy", "venom", false, false, cfg), "vermin")
eq(C.categoryOf("Xyzzy", "blood", false, false, cfg), "other")
eq(C.categoryOf("Xyzzy", nil, false, false, cfg), "other")
eq(C.categoryOf("Dragonling", "blood", false, false, cfg), "dragons", "prefix words")
eq(C.categoryOf("Gutworm", "blood", false, false, cfg), "vermin", "suffix words (*worm)")
eq(C.categoryOf("Lost Soul", "undead", false, false, cfg), "undead", "the head noun before 'lost'")

-- ---------------------------------------------------------------- exclusions
assert(C.excluded("Treasure Chest", 100, cfg), "excluded name")
assert(C.excluded("Training Dummy", 100, cfg), "excluded pattern")
assert(C.excluded("Rat", 0, cfg), "no experience")
assert(not C.excluded("Rat", 5, cfg), "a rat is in")

-- ---------------------------------------------------------------- catalogue
local raw = {
	{name = "Rat", exp = 5, health = 20, race = "blood"},
	{name = "Cave Rat", exp = 10, health = 30, race = "blood"},
	{name = "Dragon", exp = 700, health = 1000, race = "blood"},
	{name = "Dragon Lord", exp = 2100, health = 1900, race = "blood"},
	{name = "Frost Dragon", exp = 2100, health = 1800, race = "undead"},
	{name = "Demon", exp = 6000, health = 8200, race = "fire"},
	{name = "Vhalkareth", exp = 12000, health = 90000, race = "venom", boss = true},
	{name = "Wolf", exp = 18, health = 25, race = "blood"},
	{name = "War Wolf", exp = 55, health = 140, race = "blood"},
	{name = "Winter Wolf", exp = 20, health = 30, race = "blood"},
	{name = "Lonely Ghost", exp = 50, health = 100, race = "undead"}
}
local entries = {}
for _, m in ipairs(raw) do
	entries[#entries + 1] = C.buildEntry(m, spawns[m.name:lower()], cfg)
end
local cat = C.index(entries, cfg)
eq(#cat.list, #raw)
local dragon = cat.byKey["dragon"]
assert(dragon and dragon.cat == "dragons" and dragon.spawns > 0, "dragon spawns on the map")
eq(dragon.level, 42, "1.6 x sqrt(700) rounded")
eq(dragon.diff, "easy")
eq(cat.byId[dragon.id], dragon)
eq(cat.byKey["vhalkareth"].cat, "bosses")
eq(cat.list[1].cat, "bosses", "categories in config order")
for i = 2, #cat.list do
	local a, b = cat.list[i - 1], cat.list[i]
	local idx = C.categoryIndex(cfg)
	assert(idx[a.cat] < idx[b.cat] or (a.cat == b.cat and a.level <= b.level), "sorted by category, then level")
end
local lonely = cat.byKey["lonely ghost"]
eq(lonely.spawns, 0, "a name not on the map")
eq(lonely.areas, nil)

local kills = {rat = 300, dragon = 1, ["dragon lord"] = 30}
local s = C.summary(cat, function(key) return kills[key] end, cfg)
eq(s.total, #raw)
eq(s.known, 3)
eq(s.completed, 1, "300 rats complete the entry (harmless: 250)")
eq(s.cats.dragons.known, 2)
eq(s.cats.dragons.total, 3)
local expect = C.stagePoints(C.difficultyByKey("harmless", cfg), 4) + C.stagePoints(C.difficultyByKey("easy", cfg), 1)
	+ C.stagePoints(C.difficultyByKey(cat.byKey["dragon lord"].diff, cfg), C.stageOf(30, cat.byKey["dragon lord"].th))
eq(s.points, expect, "points from the stages")
eq(C.percent(1, 3), 33.3)
eq(C.percent(0, 0), 0)
eq(C.bonusOf(cat.byKey["rat"], cfg).damage, 1)
eq(C.bonusOf(cat.byKey["vhalkareth"], cfg).exp, 3)

-- ---------------------------------------------------------------- task windows and hunts
local w = C.window(100, cfg.takeWindow)
eq(w.lo, 40); eq(w.hi, 170)
w = C.window(10, cfg.takeWindow)
eq(w.lo, 1, "low characters may hunt anything up to the top")
local ok, task = C.canTakeHunt(dragon, 50, 1, cfg)
assert(ok, tostring(task))
eq(task.key, "h:dragon"); eq(task.kind, "hunt"); eq(task.target, "dragon")
eq(task.required, C.huntCount(dragon, cfg))
assert(task.required >= 10 and task.required % 10 == 0, "rounded kills")
ok, task = C.canTakeHunt(dragon, 50, 0, cfg)
assert(not ok and task:find("discovered"), "must be discovered first")
ok, task = C.canTakeHunt(dragon, 500, 5, cfg)
assert(not ok and task:find("not for your level"), "too low for a level 500")
ok, task = C.canTakeHunt(cat.byKey["vhalkareth"], 1000, 5, cfg)
assert(not ok and task:find("Bosses"), "no boss tasks")
ok, task = C.canTakeHunt(lonely, 30, 5, cfg)
assert(not ok and task:find("does not live"), "must spawn")
ok = C.canTakeHunt(nil, 30, 5, cfg)
assert(not ok)
local fewEntry = {key = "x", diff = "medium", spawns = 3}
eq(C.huntCount(fewEntry, cfg), 75, "few spawns: half, rounded to 5")
eq(C.huntCount({key = "x", diff = "medium", spawns = 300, goal = 2.7}, cfg), 410, "pace: 150 x 2.7 = 405 -> 410")
eq(C.huntCount({key = "x", diff = "medium", spawns = 3, goal = 2.7}, cfg), 205, "pace and few spawns: 202.5 -> 205")

-- ---------------------------------------------------------------- the board (real-size catalogue from the spawn data)
local big = {}
for key, sp in pairs(spawns) do
	-- a fake level from the key (the board only needs levels, categories and spawns)
	local level = 5 + (#key * 37) % 400
	big[#big + 1] = {key = key, name = key, level = level, cat = C.categoryOf(key, nil, false, false, cfg),
		diff = C.difficultyOf(level, false, cfg).key, spawns = sp.spawns, boss = false}
end
local bigCat = C.index(big, cfg)
local offers, win = C.offers(20261008, 42, 120, bigCat, cfg)
local again = C.offers(20261008, 42, 120, bigCat, cfg)
eq(#offers, #again)
for i = 1, #offers do
	eq(offers[i].key, again[i].key, "same day and character: same board")
end
local hunts, fams, keys = 0, 0, {}
for _, o in ipairs(offers) do
	assert(not keys[o.key], "distinct offers")
	keys[o.key] = true
	assert(o.required and o.required > 0, "a kill count")
	if o.kind == "hunt" then
		hunts = hunts + 1
		local e = bigCat.byKey[o.target]
		assert(e.level >= win.lo and e.level <= win.hi, "hunt in the board window")
	else
		fams = fams + 1
		assert(o.target ~= "other", "no 'other' family")
		eq(o.lo, win.lo); eq(o.hi, win.hi)
	end
end
eq(hunts, cfg.boardHunts)
eq(fams, cfg.boardFamilies)
local other = C.offers(20261009, 42, 120, bigCat, cfg)
local same = 0
for i = 1, math.min(#offers, #other) do
	if offers[i].key == other[i].key then
		same = same + 1
	end
end
assert(same < #offers, "another day, another board")
-- a board reroll (Candlemarks): the salt draws another board the same day; salt 0 is the day's board
local salted = C.offers(20261008, 42, 120, bigCat, cfg, 1)
same = 0
for i = 1, math.min(#offers, #salted) do
	if offers[i].key == salted[i].key then
		same = same + 1
	end
end
assert(same < #offers, "a reroll draws another board")
eq(C.offers(20261008, 42, 120, bigCat, cfg, 0)[1].key, offers[1].key, "salt 0: the day's board")
eq(C.offers(20261008, 42, 120, bigCat, cfg, 1)[1].key, salted[1].key, "a salted board is stable")
eq(cfg.rerollStorage, 7102404, "reroll storages")
local empty = C.offers(20261008, 42, 120, C.index({}, cfg), cfg)
eq(#empty, 0, "nothing to offer")

-- ---------------------------------------------------------------- kill matching
local hunt = {key = "h:dragon", kind = "hunt", target = "dragon", status = 0}
assert(C.matches(hunt, dragon))
assert(not C.matches(hunt, cat.byKey["dragon lord"]))
hunt.status = 1
assert(not C.matches(hunt, dragon), "finished tasks do not count")
local fam = {kind = "family", target = "dragons", lo = 30, hi = 200, status = 0}
assert(C.matches(fam, dragon))
local dl = cat.byKey["dragon lord"]
eq(C.matches(fam, dl), dl.level >= 30 and dl.level <= 200, "family: level window")
assert(not C.matches(fam, cat.byKey["wolf"]), "family: category")
assert(not C.matches({kind = "family", target = "bosses", lo = 1, hi = 9999, status = 0}, cat.byKey["vhalkareth"]),
	"bosses never count for a family")

-- progress and milestones (the bounty board's)
local t = {progress = 0, required = 8, status = 0}
local crossedAll = {}
local done
for _ = 1, 8 do
	local crossed
	crossed, done = C.milestones(t, cfg.progressNotices)
	for _, p in ipairs(crossed or {}) do
		crossedAll[#crossedAll + 1] = p
	end
end
assert(done, "done at 8")
eq(table.concat(crossedAll, ","), "25,50,75")
eq(t.status, 1)
local again2 = C.milestones(t, cfg.progressNotices)
eq(again2, nil, "no progress after completion")

-- party credit (the bounty board's)
local function P(id, x, party)
	return {id = id, pos = {x = x, y = 100, z = 7}, party = party}
end
local partyList = {}
local a, b, c2 = P(1, 100, partyList), P(2, 110, partyList), P(3, 200, partyList)
partyList[1], partyList[2], partyList[3] = a, b, c2
local credited = C.credit({a, a}, function(p) return p.party end, function(p) return p.pos end, cfg.partyRange,
	function(p) return p.id end)
eq(#credited, 2, "the killer once and the member in range; the far one gets nothing")

-- ---------------------------------------------------------------- accept limits
local st = {tasks = {}, doneDay = 0, doneWeek = 0, doneKeys = {}}
local function T(key)
	return {key = key, kind = "hunt", target = key, required = 10}
end
ok = C.canAccept(T("h:a"), st, cfg)
assert(ok)
for i = 1, cfg.maxActive do
	st.tasks["h:" .. i] = {status = 0}
end
local msg
ok, msg = C.canAccept(T("h:b"), st, cfg)
assert(not ok and msg:find("at most"), "active cap")
st.tasks = {["h:1"] = {status = 0}}
ok, msg = C.canAccept(T("h:1"), st, cfg)
assert(not ok and msg:find("already hold"), "the same task twice")
st.doneKeys["h:z"] = true
ok, msg = C.canAccept(T("h:z"), st, cfg)
assert(not ok and msg:find("today"), "a task done today")
st.doneDay = cfg.dailyLimit - 1
ok, msg = C.canAccept(T("h:y"), st, cfg)
assert(not ok and msg:find("a day"), "done + active reaches the daily limit")
st.tasks, st.doneDay = {}, cfg.dailyLimit - 1
ok = C.canAccept(T("h:y"), st, cfg)
assert(ok, "one more is fine")
st.doneDay, st.doneWeek = 0, cfg.weeklyLimit
ok, msg = C.canAccept(T("h:y"), st, cfg)
assert(not ok and msg:find("a week"), "weekly limit")
ok, msg = C.canAccept(nil, st, cfg)
assert(not ok and msg:find("not on your board"))
eq(C.activeCount({tasks = {a = {status = 0}, b = {status = 1}}}), 1)

-- ---------------------------------------------------------------- rewards
local low = C.taskReward({kind = "hunt", level = 20}, 20, cfg, bountyCfg)
-- O754: the band's gold is minutes of the one gold curve at the level held inside the band (ChaosBounty.bandGold)
eq(low.gold, math.floor(ChaosBounty.bandGold(bountyCfg, 1, 20) * 0.4), "band 1 hunt: 40% of the band's gold at level 20")
eq(low.chaos, 0)
eq(low.exp, math.floor(C.expForLevel(20) * 1.5 / 100))
eq(low.points, cfg.reward.hunt.points * C.difficultyOf(20, false, cfg).points[1])
local top = C.taskReward({kind = "family", level = 900}, 1000, cfg, bountyCfg)
eq(top.gold, math.floor(ChaosBounty.bandGold(bountyCfg, 6, 1000) * 0.6), "band 6 family: 60% of the band's gold at 1000")
eq(top.chaos, 4)
eq(top.divine, 1)
eq(top.exp, math.floor(C.expForLevel(1000) * 2 / 100))
local capped = C.taskReward({kind = "hunt", level = 20}, 1000, cfg, bountyCfg)
eq(capped.gold, math.floor(ChaosBounty.bandGold(bountyCfg, 1, 49) * 0.4), "a low task pays the low band (at its top) even for a high character")
eq(capped.exp, math.floor(C.expForLevel(49) * 1.5 / 100), "experience capped at the band top")
-- experience (2026-10-22): expShare percent of the task's kills at the character's stage, floor expPercent, cap expCap
local hr = cfg.reward.hunt
local dragonTask = {kind = "hunt", target = "dragon", level = dragon.level, required = 150}
eq(C.taskKillBase(dragonTask, cat), 700, "hunt: the monster's experience without a hook")
eq(C.taskKillBase(dragonTask, cat, function(e) return e.exp / 2 end), 350, "hunt: the hook")
eq(C.taskKillBase({kind = "hunt", target = "nobody"}, cat), 0, "unknown monster")
eq(C.taskKillBase(dragonTask, nil), 0, "no catalogue")
local fam = {kind = "family", target = dragon.cat, lo = 1, hi = 2000, level = 100, required = 200}
local famList = {}
for _, e in ipairs(cat.list) do
	if e.cat == dragon.cat and not e.boss and (e.spawns or 0) > 0 then famList[#famList + 1] = e.exp end
end
table.sort(famList)
eq(C.taskKillBase(fam, cat), famList[math.floor((#famList + 1) / 2)], "family: the median of the window")
eq(C.taskKillBase({kind = "family", target = dragon.cat, lo = 1, hi = 1}, cat), 0, "family: none in the window")
local lvl = 60
local want = math.floor(150 * 700 * 45 * hr.expShare / 100)
want = math.min(want, math.floor(C.expForLevel(lvl) * hr.expCap / 100))
eq(C.taskReward(dragonTask, lvl, cfg, bountyCfg, 45, 700).exp, want, "share of the kills at the stage")
eq(C.taskReward(dragonTask, 20, cfg, bountyCfg, 1, 1).exp, math.floor(C.expForLevel(20) * hr.expPercent / 100), "floor")
eq(C.taskReward(dragonTask, 20, cfg, bountyCfg, 50, 1e6).exp, math.floor(C.expForLevel(20) * hr.expCap / 100), "cap")
local topOf = bountyCfg.bands[ChaosBounty.bandOf(dragon.level, bountyCfg)].max
eq(C.taskReward(dragonTask, 1000, cfg, bountyCfg, 13, 1e9).exp, math.floor(C.expForLevel(topOf) * hr.expCap / 100),
	"cap at the task band's top for a high character")
assert(hr.expShare < bountyCfg.expShare.hunt, "a task pays a smaller share than a bounty hunt")
-- party credit for tasks: only within the member's board window
assert(C.partyCountsTask({level = 20}, 8, cfg), "within the board window of level 8")
assert(not C.partyCountsTask({level = C.window(8, cfg.boardWindow).hi + 1}, 8, cfg), "above it")
assert(C.partyCountsTask({level = 100}, 400, cfg), "a strong member on a weak task")

-- the most a day of tasks pays stays well below a day of bounty contracts at the same band
local dayTasks = cfg.dailyLimit * top.gold
local dayBounty = 12 * ChaosBounty.bandGold(bountyCfg, 6, 1000)
assert(dayTasks < dayBounty / 3, "modest next to the bounty board")

-- ---------------------------------------------------------------- views
local els = C.elements({[8] = 20, [2] = -10, [4] = 0})
eq(#els, 2, "zero is left out")
eq(els[1].name, "energy"); eq(els[1].pct, -10)
eq(els[2].name, "fire"); eq(els[2].pct, 20)
eq(#C.elements(nil), 0)
local imm = C.immunities(4 + 8 + 2048)
eq(table.concat(imm, ","), "earth,fire,death")
eq(#C.immunities(0), 0)
eq(C.depthText(7), "surface")
eq(C.depthText(5), "above ground")
eq(C.depthText(9), "underground, floor -2")
local towns = {{name = "Northport", x = 1000, y = 1000}, {name = "Southmere", x = 1000, y = 2000}}
local town, d = C.nearestTown({x = 1030, y = 1100}, towns)
eq(town.name, "Northport"); eq(d, 100)
local areas = C.areaTexts({{1010, 1010, 7, 30}, {1000, 1900, 9, 10}, {5, 5, 7, 1}, {6, 6, 7, 1}}, towns, 3)
eq(#areas, 3, "at most areasMax")
eq(areas[1].text, "in Northport (surface)")
eq(areas[2].text, "near Southmere (underground, floor -2)")
eq(areas[1].count, 30)
eq(C.areaTexts({{5, 6, 7, 1}}, {}, 3)[1].text, "around 5, 6 (surface)", "no towns")

local loot = {{itemId = 1, chance = 50000, maxCount = 10}, {itemId = 2, chance = 100}, {itemId = 3, chance = 5000},
	{itemId = 4, chance = 1000}, {itemId = 5, chance = 20000}, {itemId = 6, chance = 300}, {itemId = 99, chance = 1}}
local names = {"gold coin", "magic sword", "steel shield", "ring", "meat", "rare gem"}
local function info(id)
	if names[id] then
		return names[id], id + 100
	end
	return nil
end
eq(#C.loot(loot, info, 1, cfg), 0, "stage 1: no loot")
local l2 = C.loot(loot, info, 2, cfg)
eq(#l2, cfg.lootHighlights)
eq(l2[1].name, "magic sword", "stage 2: the rarest first")
eq(l2[1].chance, 0.1)
eq(l2[1].cid, 102)
local l3 = C.loot(loot, info, 3, cfg)
eq(#l3, 6, "stage 3: all known items")
eq(l3[1].name, "gold coin", "most common first")
eq(l3[1].max, 10)

local uniques = {{name = "Wyrmfang", id = 500, monsters = {"Dragon", "Dragon Lord"}},
	{name = "Anything", id = 501, monsters = {}}, {name = "Lordly", id = 502, monsters = {"dragon lord"}, bossOnly = true},
	{name = "Broken", id = 503}}
local u = C.uniquesOf(uniques, "dragon lord")
eq(#u, 2)
eq(u[1].name, "Wyrmfang")
eq(u[2].bossOnly, true)
eq(#C.uniquesOf(uniques, "rat"), 0)

-- ---------------------------------------------------------------- packets
local rows = {}
for i = 1, 500 do
	rows[i] = string.rep("x", 40) .. i
end
local function enc(v)
	return '"' .. v .. '"'
end
local chunks = C.chunk(rows, 1000, enc)
local total = 0
for _, part in ipairs(chunks) do
	local size = 2
	for _, v in ipairs(part) do
		size = size + #enc(v) + 1
	end
	assert(size <= 1000, "under the budget")
	total = total + #part
end
eq(total, 500, "nothing lost")
eq(#C.chunk({}, 1000, enc), 1, "an empty list is one empty packet")
eq(#C.chunk({}, 1000, enc)[1], 0)

-- ---------------------------------------------------------------- days
local function at(y, mo, dd, hh)
	return ChaosTimezone.time({year = y, month = mo, day = dd, hour = hh, min = 0, sec = 0})
end
eq(C.day(at(2026, 10, 8, 5), cfg), 20261007, "before rollHour: the previous task day")
eq(C.week(at(2026, 10, 8, 12), cfg), 20261005)
eq(C.nextRoll(at(2026, 10, 8, 7), cfg), at(2026, 10, 9, 6))

-- ---------------------------------------------------------------- spawn data
local n = 0
for key, e in pairs(spawns) do
	n = n + 1
	eq(key, key:lower(), "keys are lower case")
	assert(e.spawns > 0, "spawn count")
	assert(#e.areas >= 1 and #e.areas <= 3, "1-3 areas")
end
assert(n > 500, "the full map's monsters")

-- ---------------------------------------------------------------- engine file: experience bonus by type name
-- bestiary.lua against a mocked engine: a renamed monster (rift name, Chaos.createMonsterNamed, a level tag) still
-- gets the completed entry's experience bonus, keyed by its type name, not its shown name.
do
	local n = 0
	setmetatable(_G, {__index = function(t, k)
		if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
	end})
	loadstring = loadstring or load
	local function obj()
		return setmetatable({}, {__index = function() return function() return true end end})
	end
	local cbs = {}
	EventCallback = setmetatable({}, {__newindex = function(t, k, v) cbs[k] = v end,
		__index = function(t, k) if k == "register" then return function() end end end})
	CreatureEvent, GlobalEvent, TalkAction = obj, obj, obj
	db = {query = function() return true end, storeQuery = function() return false end,
		escapeString = function(v) return "'" .. v .. "'" end}
	addEvent = function() return 1 end
	Game = {getMonsterTypes = function() return {} end}
	dofile("data/scripts/chaos/bestiary.lua")
	local X = ChaosBestiary
	local onExp = assert(cbs.onGainExperience, "experience callback")
	local function monster(typeName, shown)
		local mt = {name = function() return typeName end}
		return {isMonster = function() return true end, getType = function() return mt end,
			getName = function() return shown or typeName end}
	end
	local player = {getGuid = function() return 77 end, getStorageValue = function() return -1 end}
	X.players[77] = {points = 0, completed = {dragon = {exp = 10, damage = 2}}}
	local base = onExp(player, monster("Rat"), 1000, 1000)
	eq(onExp(player, monster("Dragon"), 1000, 1000), math.floor(base * 1.1 + 1e-9), "plain dragon: +10%")
	eq(onExp(player, monster("Dragon", "Abyssal Wyrm"), 1000, 1000), math.floor(base * 1.1 + 1e-9),
		"renamed dragon: still +10%")
	eq(onExp(player, monster("Dragon", "Dragon [Lv 120]"), 1000, 1000), math.floor(base * 1.1 + 1e-9),
		"level-tagged dragon: still +10%")
	X.players[77] = nil
	-- the Candlemarks API: board reroll charges
	local st = {}
	local buyer = {getStorageValue = function(_, k) return st[k] or -1 end, setStorageValue = function(_, k, v) st[k] = v end,
		sendTextMessage = function() end, getGuid = function() return 78 end}
	eq(X.rerollsOf(buyer), 0, "no reroll yet")
	eq(X.addRerolls(buyer, 2), true, "two rerolls added")
	eq(X.rerollsOf(buyer), 2, "two held")
	eq(X.addRerolls(buyer, 0), false, "zero refused")
	eq(X.addRerolls(buyer, "x"), false, "junk refused")
	eq(st[cfg.rerollStorage], 2, "kept in its storage")
	-- O657: what a person sees (the tester bots' `!tester task`): the tasks held, the monster to hunt, the nearest living one, the hunt mark, the guide
	dofile("data/scripts/chaos/bounty_core.lua")
	X.catalogue = {byKey = {rat = {name = "Rat", key = "rat", cat = "beast", level = 1}},
		list = {{name = "Cave Rat", key = "cave rat", cat = "beast", level = 2, spawns = 9}, {name = "Wolf", key = "wolf", cat = "beast", level = 9, spawns = 99}}}
	ChaosPoi = {all = {{k = "hunt", x = 120, y = 100, z = 7, n = "Hunting: Rat, Sewer Rat (level 1-8)"}, {k = "boss", x = 5, y = 5, z = 7, n = "Hunting: Rat (level 1-8)"}}}
	local near = {}
	local at = {x = 100, y = 100, z = 7}
	local pr = {getGuid = function() return 91 end, getLevel = function() return 5 end, getPosition = function() return at end,
		getStorageValue = function() return -1 end}
	Position = function(x, y, z) return {x = x, y = y, z = z} end
	Game.getSpectators = function() return near end
	Chaos.monsterTypeName = function(c) return c.typeName end
	local today = C.day(os.time(), cfg)
	X.players[91] = {guid = 91, day = today, kills = {rat = 4}, tasks = {
		["h:rat"] = {key = "h:rat", at = 1, kind = "hunt", target = "rat", label = "Rat", progress = 2, required = 10, status = 0},
		["f:beast"] = {key = "f:beast", at = 2, kind = "family", target = "beast", label = "Beasts", lo = 1, hi = 20, progress = 0, required = 30, status = 0},
		["h:done"] = {key = "h:done", at = 3, kind = "hunt", target = "rat", label = "Rat", progress = 10, required = 10, status = 1}}}
	local p = X.probe(pr)
	eq(#p.active, 2, "O657 probe: the two tasks held, not the finished one")
	eq(p.active[1].key, "h:rat", "O657 probe: the oldest first"); eq(p.active[1].progress, 2, "O657 probe: progress")
	eq(p.active[1].monster, "Rat", "O657 probe: a hunt task names its monster"); eq(p.active[1].kills, 4, "O657 probe: the bestiary kills of it")
	eq(p.active[2].monster, "Wolf", "O657 probe: a family task: its most common monster of the window")
	eq(p.target, "h:rat", "O657 probe: the task to hunt")
	eq(p.guide.mode, "walk", "O657 probe: no monster in sight: walk to its hunt"); eq(p.guide.goal.x, 120, "O657 probe: the hunt mark that lists it")
	near[1] = {typeName = "Rat", isMonster = function() return true end, getMaster = function() return nil end, getPosition = function() return {x = 110, y = 100, z = 7} end}
	p = X.probe(pr)
	eq(p.guide.mode, "walk", "O657 probe: a rat in sight: walk to it"); eq(p.guide.goal.x, 110, "O657 probe: the monster, not the mark")
	near[1].getPosition = function() return {x = 102, y = 100, z = 7} end
	eq(X.probe(pr).guide.mode, "fight", "O657 probe: within reach: fight")
	near[1].typeName = "Wolf"
	eq(X.probe(pr).guide.mode, "walk", "O657 probe: another monster is not the task's")
	X.players[91].tasks = {}
	p = X.probe(pr)
	eq(#p.active, 0, "O657 probe: no task held"); eq(p.guide, nil, "O657 probe: no guide without a task")
	X.players[91] = nil
	-- O823: kills are not lost by a relog. The database holds 9 Urzog kills, memory 12 (written every 120 s and at a
	-- logout). A death or a lost connection runs no onLogout; a logout's write is an async query that a quick relog's
	-- read can pass. Either way the login keeps the higher count and writes it again (never lower: GREATEST).
	local dbKills = {urzog = 9}
	local writes = {}
	local oldSelect, oldAsync = Chaos.select, db.asyncQuery
	Chaos.select = function(q)
		local out = {}
		if q:find("`monster`, `kills`", 1, true) then
			for k, v in pairs(dbKills) do out[#out + 1] = {monster = k, kills = v} end
		end
		return out
	end
	db.asyncQuery = function(q) writes[#writes + 1] = q; return true end
	X.catalogue = {byKey = {}, list = {}}
	local urz = {getGuid = function() return 92 end, getStorageValue = function() return -1 end}
	X.players[92] = {guid = 92, kills = {urzog = 12, rat = 1}, dirty = {urzog = true}, tasks = {}}
	X.loadPlayer(urz) -- the relog after a death: the old state is still in memory
	eq(X.players[92].kills.urzog, 12, "O823: a relog after a death keeps the kills of memory")
	eq(X.players[92].kills.rat, 1, "O823: and a monster the database has not seen yet")
	eq(X.players[92].dirty.urzog, true, "O823: memory ahead of the database: written again")
	X.onLogout(urz) -- a plain logout: its write is queued, the state leaves memory
	eq(X.players[92], nil, "O823: logout: the state leaves the players")
	X.loadPlayer(urz) -- the relog reads the database before the queued write landed
	eq(X.players[92].kills.urzog, 12, "O823: a relog right after a logout keeps the kills")
	eq(X.recent[92], nil, "O823: the logout copy is used once")
	dbKills.urzog = 20 -- the database ahead (another write): it wins
	X.players[92] = nil
	X.loadPlayer(urz)
	eq(X.players[92].kills.urzog, 20, "O823: the database ahead wins")
	eq(X.players[92].dirty.urzog, nil, "O823: nothing to write again")
	local found = false
	for _, q in ipairs(writes) do
		if q:find("GREATEST(`kills`, VALUES(`kills`))", 1, true) then found = true end
	end
	eq(found, true, "O823: a kill write never lowers the saved count")
	local m, d = C.mergeKills({a = 3, b = 5}, {a = 4, b = 2}, nil, {c = 1})
	eq(m.a, 4); eq(m.b, 5); eq(m.c, 1); eq(d.a, true); eq(d.b, nil); eq(d.c, true)
	-- the same for the active kill tasks: their progress is written every 10 kills and at the milestones
	local row = {task = "h:rat", accepted_at = 5, kind = "hunt", target = "rat", label = "Rat", lo = 0, hi = 0, level = 1, progress = 10,
		required = 100, status = 0, mc = 0, done_day = 0, done_week = 0}
	local realSelect = Chaos.select
	Chaos.select = function(q)
		if not q:find("`accepted_at`", 1, true) then return realSelect(q) end
		local r = {}
		for k, v in pairs(row) do r[k] = v end
		return {r}
	end
	local oldSend, oldMulti = Chaos.send, Chaos.isMultiClient
	Chaos.send, Chaos.isMultiClient = function() end, function() return false end
	function urz.isPlayer() return true end
	function urz.getId() return 5092 end
	function urz.getParty() return nil end
	function urz.getPosition() return at end
	function urz.getLevel() return 1 end
	function urz.sendTextMessage() end
	X.catalogue = {byKey = {rat = {id = 1, name = "Rat", key = "rat", cat = "beast", level = 1, th = {100, 200, 300, 400}}}, list = {}}
	local rat = {typeName = "Rat", isPlayer = function() return false end, getMaster = function() return nil end}
	local function kills(times)
		for _ = 1, times do X.onKill(rat, urz, urz) end
	end
	local function progressOf() return X.players[92].tasks["h:rat"].progress end
	X.players[92] = nil
	X.loadPlayer(urz)
	eq(progressOf(), 10, "the task as stored")
	kills(7)
	eq(progressOf(), 17, "seven kills more, not written yet")
	X.loadPlayer(urz)
	eq(progressOf(), 17, "a relog after a death keeps the kills of the task")
	kills(1)
	X.onLogout(urz)
	X.loadPlayer(urz) -- the queued write has not landed: the row still says 10
	eq(progressOf(), 18, "and so does a relog right after a logout")
	-- a character that dies and stays away: the flush writes the task too, a restart loses nothing
	writes = {}
	X.flush(X.players[92])
	found = false
	for _, q in ipairs(writes) do
		if q:find("SET `progress` = 18,", 1, true) and q:find("`accepted_at` = 5", 1, true) then found = true end
	end
	eq(found, true, "the flush writes the progress between two tens")
	writes = {}
	X.flush(X.players[92])
	eq(#writes, 0, "once")
	row.accepted_at, row.progress = 9, 0 -- the same board task, accepted again: a new row
	X.loadPlayer(urz)
	eq(progressOf(), 0, "another acceptance never inherits the old kills")
	Chaos.send, Chaos.isMultiClient, Chaos.select = oldSend, oldMulti, realSelect
	X.players[92], X.recent[92] = nil, nil
	Chaos.select, db.asyncQuery = oldSelect, oldAsync
	setmetatable(_G, nil)
end

-- O1044: a renamed monster keeps its kills and its hunt task
do
	local function check(c, m) if not c then error(m, 2) end end
	local q = function(v) return "'" .. tostring(v):gsub("'", "''") .. "'" end
	local cfg0 = dofile("data/scripts/chaos/bestiary_config.lua")
	eq(cfg0.renamed["o carniçal do poço"].key, "the well ghoul", "O1044: the prologue boss renamed")
	local st = C.renameStatements(cfg0, q)
	eq(#st, 3, "O1044: three statements a rename")
	check(st[1]:find("INSERT INTO `chaos_bestiary`", 1, true) and st[1]:find("SELECT `src`.`player_id`, 'the well ghoul', `src`.`kills` FROM `chaos_bestiary` AS `src`", 1, true)
		and st[1]:find("WHERE `src`.`monster` = 'o carniçal do poço' ON DUPLICATE KEY UPDATE " ..
			"`chaos_bestiary`.`kills` = `chaos_bestiary`.`kills` + VALUES(`kills`)", 1, true),
		"O1044: the old kills added to the new key")
	eq(st[2], "DELETE FROM `chaos_bestiary` WHERE `monster` = 'o carniçal do poço'", "O1044: the old rows go")
	check(st[3]:find("UPDATE IGNORE `chaos_bestiary_tasks` SET `target` = 'the well ghoul', `task` = 'h:the well ghoul', " ..
		"`label` = 'The Well Ghoul' WHERE `kind` = 'hunt' AND `target` = 'o carniçal do poço'", 1, true), "O1044: the hunt task follows")
	eq(#C.renameStatements({tableKills = "a", tableTasks = "b"}, q), 0, "O1044: no renames, nothing to run")
	eq(#C.renameStatements({tableKills = "a", tableTasks = "b", renamed = {x = {key = "x"}, y = "z", [""] = {key = "w"}}}, q), 0,
		"O1044: a rename onto itself or a bad row is skipped")
	local two = C.renameStatements({tableKills = "a", tableTasks = "b", renamed = {zz = {key = "n2"}, aa = {key = "n1"}}}, q)
	check(two[1]:find("'aa'", 1, true) and two[4]:find("'zz'", 1, true), "O1044: sorted by the old key")
	-- every new key is a monster of ours
	for old, new in pairs(cfg0.renamed) do
		local found = false
		for _, f in ipairs({"data/monster/monsters/chaos/campaign_bosses/the_well_ghoul.xml"}) do
			local h = io.open(f, "r")
			if h then
				local x = h:read("*a"); h:close()
				local name = x:match('<monster name="([^"]+)"')
				if name and name:lower() == new.key and name == new.name then found = true end
			end
		end
		check(found, "O1044: " .. old .. " -> " .. new.key .. " is a monster file's name")
	end
end

print("bestiary_test: ok")
