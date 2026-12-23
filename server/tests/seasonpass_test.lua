-- Run from the server/ folder: luajit tests/seasonpass_test.lua (and lua5.3; CI runs both)
-- Pure logic of the season pass (seasonpass_core.lua) with the real seasonpass_config.lua: the shipped config (reward
-- kinds, no power items, 50 tiers, cosmetics claimed nowhere else), the tier curve and tier skips, the experience
-- units and the daily caps, the challenge rotation, claims (tier, premium, double claims, the season's end), pack
-- prices and upgrades, pack grants, the account's cosmetics, the store category and the season Town Portal styles.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

dofile("data/scripts/chaos/seasonpass_core.lua")
local P = ChaosSeasonPassCore
local cfg = dofile("data/scripts/chaos/seasonpass_config.lua")
local seasonCfg = dofile("data/scripts/chaos/season_config.lua")

-- O368: the window's level gate
do
	local function eq0(a, b, m) if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end end
	eq0(cfg.minLevel, 10, "the Season Pass opens at level 10")
	local open, need = P.levelGate(cfg.minLevel - 1, cfg)
	eq0(open, false, "closed below the level"); eq0(need, 10, "the level it names")
	eq0((P.levelGate(cfg.minLevel, cfg)), true, "open at the level")
	local fh = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local src = fh:read("*a")
	fh:close()
	eq0(src:find("P.levelGate(player:getLevel(), cfg)", 1, true) ~= nil, true, "the engine checks the gate")
end

local function eq(a, b, m)
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local function t(y, mo, d, hh, mi)
	return ChaosTimezone.time({year = y, month = mo, day = d, hour = hh or 0, min = mi or 0, sec = 0})
end

-- ---------------------------------------------------------------- shipped config
local problems = P.validate(cfg)
for _, p in ipairs(problems) do
	print("problem: " .. p)
end
eq(#problems, 0, "shipped config validates")
eq(cfg.maxTier, 50, "50 tiers")
for id in pairs(cfg.passes) do
	local found = false
	for _, s in ipairs(seasonCfg.seasons) do
		found = found or s.id == id
	end
	eq(found, true, "pass " .. id .. " belongs to a season of season_config.lua")
end
local pass = cfg.passes[1]
eq(#pass.tiers, 50, "season 1 has 50 tiers")
-- premium is cosmetics and convenience: coins back, never power; the whole price back by play (owner 2026-12-08)
local coinsBack = 0
for tier, row in ipairs(pass.tiers) do
	for track = 1, 2 do
		local r = row[track]
		eq(r.kind ~= "tierskips" and r.kind ~= "premium", true, "no pack-only reward on the track, tier " .. tier)
		if r.kind == "coins" then
			coinsBack = coinsBack + r.amount
		end
		if r.kind == "item" then
			eq(cfg.allowedItems[r.id], true, "only gold and potions, tier " .. tier)
		end
	end
end
eq(coinsBack, 600, "600 Chaos Coins back on the premium track")
eq(coinsBack, pass.premium.price, "the premium track gives back its price (owner 2026-12-08)")
eq(P.trackCoins(pass), coinsBack, "P.trackCoins counts the same")
-- the paid track: cosmetics and coins only (owner rule: never gold, potions, experience or gear power)
for tier, row in ipairs(pass.tiers) do
	eq(P.PREMIUM_KINDS[row[2].kind], true, "premium tier " .. tier .. " is a cosmetic or coins, not " .. tostring(row[2].kind))
end
do -- the validator refuses gold and a potion on the premium track (they stay fine on the free track)
	for _, bad in ipairs({{kind = "item", id = 2152, count = 20}, {kind = "item", id = 7590, count = 25}}) do
		local copy = {}
		for k, v in pairs(cfg) do
			copy[k] = v
		end
		local tiers = {}
		for i, row in ipairs(pass.tiers) do
			tiers[i] = row
		end
		tiers[3] = {pass.tiers[3][1], bad}
		copy.passes = {[1] = {name = pass.name, premium = pass.premium, packs = pass.packs, tiers = tiers}}
		eq(#P.validate(copy) > 0, true, "premium item " .. bad.id .. " refused")
		tiers[3] = {bad, pass.tiers[3][2]}
		eq(#P.validate(copy), 0, "free item " .. bad.id .. " allowed")
	end
end
-- the season's own shaders and frame are on the premium track and in the cosmetics list
local seen = {}
for _, row in ipairs(pass.tiers) do
	seen[row[2].kind] = (seen[row[2].kind] or 0) + 1
end
eq(seen.shader, 2, "two outfit shaders on the premium track")
eq(seen.frame, 1, "one name plate frame on the premium track")
eq(seen.title >= 8, true, "titles on the premium track")
-- back-loaded: the last tier holds about a third, the first half of the track less than a fifth
eq(pass.tiers[50][2].kind, "coins", "tier 50 premium is the big coin row")
eq(pass.tiers[50][2].amount >= 150 and pass.tiers[50][2].amount <= 250, true, "about 200 at tier 50")
eq(pass.tiers[49][2].kind, "mount", "the Magma Skull mount moved to tier 49")
do
	local firstHalf, prev = 0, 0
	for t = 1, 25 do
		local r = pass.tiers[t][2]
		firstHalf = firstHalf + (r.kind == "coins" and r.amount or 0)
	end
	eq(firstHalf * 5 < coinsBack, true, "the first half of the track gives under a fifth (" .. firstHalf .. ")")
	for t = 1, 50 do
		local r = pass.tiers[t][2]
		if r.kind == "coins" then
			eq(r.amount >= prev, true, "coin rows never shrink along the track, tier " .. t)
			prev = r.amount
		end
	end
end
eq(cfg.coinWeekCap, 150, "at most 150 coins of the pass a week")
eq(pass.premium.description:find("600 coins back over the season (up to 150 a week)", 1, true) ~= nil, true,
	"the premium description names the 600 back and the weekly cap")
-- the validator refuses power: an orb, an experience potion, a stamina item, an unknown kind
for _, bad in ipairs({
	{kind = "item", id = 29856, count = 1}, -- Orb of Upheaval
	{kind = "item", id = 28095, count = 1}, -- Double Experience Potion
	{kind = "item", id = 27990, count = 1}, -- Stamina Extension
	{kind = "xpboost", hours = 1},
	{kind = "tierskips", count = 5} -- on the track (packs only)
}) do
	local copy = {}
	for k, v in pairs(cfg) do
		copy[k] = v
	end
	local tiers = {}
	for i, row in ipairs(pass.tiers) do
		tiers[i] = row
	end
	tiers[7] = {bad, pass.tiers[7][2]}
	copy.passes = {[1] = {name = pass.name, premium = pass.premium, packs = pass.packs, tiers = tiers}}
	eq(#P.validate(copy) > 0, true, "refused: " .. tostring(bad.kind) .. " " .. tostring(bad.id))
end
-- packs: three, prices up, the two higher with the premium pass, coins and tier skips only in the top one
eq(#pass.packs, 3, "three packs")
eq(P.packIncludesPremium(pass.packs[1]), false, "Ember has no pass")
eq(P.packIncludesPremium(pass.packs[2]), true, "Blaze has the pass")
eq(P.hasPremium(pass, false, 3), true, "Inferno holds the pass (it holds Blaze)")
eq(P.packPrice(pass, 3, 1, 600), 1400, "Ember + pass -> Inferno: both count")
for _, pk in ipairs(pass.packs) do
	for _, r in ipairs(pk.rewards) do
		if r.kind == "coins" or r.kind == "tierskips" then
			eq(pk.id, 3, "coins and tier skips only in the top pack")
		end
	end
end

-- ---------------------------------------------------------------- cosmetics claimed nowhere else
local function addLooks(set, t2, seen)
	if type(t2) ~= "table" or seen[t2] then
		return
	end
	seen[t2] = true
	for k, v in pairs(t2) do
		if (k == "male" or k == "female" or k == "looktype" or k == "lookfemale") and type(v) == "number" then
			set.looks[v] = true
		end
		addLooks(set, v, seen)
	end
end
-- achievements and the season track: never the same outfit or mount
local others = {looks = {}, mounts = {}}
local achievements = dofile("data/scripts/chaos/achievements_data.lua")
addLooks(others, achievements, {})
addLooks(others, seasonCfg.track, {})
for _, a in ipairs(achievements.list or {}) do
	if type(a.reward) == "table" and type(a.reward.mount) == "table" then
		others.mounts[a.reward.mount.id] = true
	end
end
for _, m in ipairs(seasonCfg.track) do
	if m.reward.kind == "mount" then
		others.mounts[m.reward.id] = true
	end
end
local ok, classLooks = pcall(dofile, "data/scripts/chaos/class_looks_core.lua")
if ok and type(ChaosClassLooks) == "table" then
	addLooks(others, ChaosClassLooks.looks, {})
	addLooks(others, ChaosClassLooks.retired or {}, {})
end
local mine = {looks = {}, mounts = {}, portals = {}, titles = {}}
for _, c in ipairs(cfg.cosmetics) do
	local r = c.reward
	if r.kind == "outfit" then
		eq(others.looks[r.male] or others.looks[r.female], nil, "outfit " .. r.name .. " is given elsewhere")
		mine.looks[r.male], mine.looks[r.female] = r.name, r.name
	elseif r.kind == "mount" then
		eq(others.mounts[r.id], nil, "mount " .. r.name .. " is given elsewhere")
		mine.mounts[r.id] = r.name
	elseif r.kind == "portal" then
		mine.portals[r.key] = r.name
	elseif r.kind == "title" then
		mine.titles[r.title] = true
	end
end
-- the store: the season pass category is in shop_config.lua (the hunk), and the store sells none of the season looks.
-- The store's own exclusion list is the store's: a look it still sells is printed as a warning for its owner.
local shop = dofile("data/scripts/chaos/shop_config.lua")
local category
for _, cat in ipairs(shop.categories) do
	if cat.name == "Season Pass" then
		category = cat
	end
	for _, o in ipairs(cat.offers or {}) do
		if (o.kind == "outfit" or o.kind == "addons") and (mine.looks[o.looktype] or mine.looks[o.lookfemale or -1]) then
			print("WARNING: the store sells season pass outfit " .. tostring(mine.looks[o.looktype] or mine.looks[o.lookfemale]) ..
				" (" .. tostring(o.key or o.looktype) .. "): the store's exclusions should read seasonpass_config.lua cosmetics")
		elseif o.kind == "mount" and mine.mounts[o.id] then
			print("WARNING: the store sells season pass mount " .. mine.mounts[o.id] .. " (mount " .. o.id .. ")")
		end
	end
end
eq(category ~= nil, true, "shop_config.lua has the Season Pass category")
eq(#category.offers, 4, "premium pass and three packs in the store")
local unlocks = {}
for _, o in ipairs(category.offers) do
	eq(o.kind, "unlock", "store offers are unlocks")
	eq(o.noSale, true, "no sale on season pass offers")
	unlocks[o.unlock] = o.cost
end
eq(unlocks[pass.premium.unlock], pass.premium.price, "store price of the premium pass")
for _, pk in ipairs(pass.packs) do
	eq(unlocks[pk.unlock], pk.price, "store price of " .. pk.name)
end
-- Town Portal: every season style is a season pass reward and the other way round; none is sold
dofile("data/scripts/chaos/townportal_core.lua")
local tp = dofile("data/scripts/chaos/townportal_config.lua")
local seasonStyles = 0
for _, s in ipairs(tp.styles) do
	if s.route == "season" then
		seasonStyles = seasonStyles + 1
		eq(mine.portals[s.key] ~= nil, true, "season style " .. s.key .. " is a season pass reward")
		eq(unlocks["portal_" .. s.key], nil, "season style not sold")
	end
end
for key in pairs(mine.portals) do
	local s = ChaosTownPortalCore.styleByKey(tp, key)
	eq(s and s.route, "season", "season pass portal " .. key .. " is a season style")
end
eq(seasonStyles, 2, "two season styles")

-- ---------------------------------------------------------------- tiers
eq(P.tierCost(cfg, 1), 1000, "tier 1 cost")
eq(P.tierCost(cfg, 50), 2225, "tier 50 cost")
eq(P.xpForTier(cfg, 0), 0, "tier 0")
eq(P.xpForTier(cfg, 2), 2025, "tier 2 total")
eq(P.maxXp({tierXp = {base = 1000, step = 25}, maxTier = 50}), 80625, "all 50 tiers")
local tier, into, need = P.tierOf(cfg, 0)
eq(tier, 0, "no xp")
eq(need, 1000, "first tier needs 1000")
tier, into, need = P.tierOf(cfg, 1999)
eq(tier, 1, "1999 xp: tier 1")
eq(into, 999, "999 into tier 2")
eq(need, 1025, "tier 2 costs 1025")
eq((P.tierOf(cfg, 2025)), 2, "exactly tier 2")
tier, into, need = P.tierOf(cfg, 10 ^ 9)
eq(tier, 50, "capped at 50")
eq(need, 0, "nothing more at the top")
eq(P.skip(cfg, 500, 1), 1500, "one skip keeps the progress inside the tier")
eq(P.skip(cfg, 2525, 1), 2525 + 1050, "from tier 2: the cost of tier 3")
eq((P.tierOf(cfg, P.skip(cfg, 500, 10))), 10, "ten skips: ten tiers")
eq(P.skip(cfg, P.maxXp(cfg) - 10, 10), P.maxXp(cfg), "skips stop at the top")

-- ---------------------------------------------------------------- experience and caps
eq(P.expForLevel(1), 0, "level 1")
eq(P.expForLevel(2), 100, "level 2")
eq(P.expForLevel(8), 4200, "level 8")
local span = P.expForLevel(101) - P.expForLevel(100)
eq(math.floor(P.expUnits(span / 10, 10, 100) + 0.5), 100, "a whole level at stage 10: 100 units")
eq(P.expUnits(100, 0, 100), 0, "stage 0")
eq(P.expUnits(-5, 1, 100), 0, "negative experience")
-- stage-only: the same monster gives the same units whatever bonus the character has (bonuses are not passed in)
eq(P.expUnits(1000, 13, 800), P.expUnits(1000, 13, 800), "deterministic")
local g = P.sourceGain(cfg, "exp", 50, 0)
eq(g, 50, "50 units -> 50 pass xp")
eq((P.sourceGain(cfg, "exp", 50, 280)), 20, "exp capped at 300 a day")
eq((P.sourceGain(cfg, "exp", 50, 300)), 0, "exp cap reached")
eq((P.sourceGain(cfg, "rift", 10, 0)), 120, "rift tier 10: 40 + 8 x 10")
eq((P.sourceGain(cfg, "bounty", nil, 590)), 10, "bounty cap")
eq((P.sourceGain(cfg, "boss", nil, 0)), 150, "boss")
eq((P.sourceGain(cfg, "nothing", nil, 0)), 0, "unknown source")
-- the daily caps bank over cfg.bankDays days (a rolling window): newest day first
eq(cfg.bankDays, 3, "three days bank")
eq(P.sourceRoom(cfg, "exp", {0, 0, 0}, 3), 900, "two days missed: three days of cap today")
eq(P.sourceRoom(cfg, "exp", {0, 300, 300}, 3), 300, "a daily player keeps one day of cap")
eq(P.sourceRoom(cfg, "exp", {0, 0, 300}, 3), 600, "one day missed")
eq(P.sourceRoom(cfg, "exp", {900, 0, 0}, 3), 0, "the bank spent today")
eq(P.sourceRoom(cfg, "exp", {0, 900, 0}, 3), 0, "spent yesterday: nothing more until the window moves on")
eq(P.sourceRoom(cfg, "exp", {0, 0, 0}, 1), 300, "the season's first day banks nothing before it")
eq(P.sourceRoom(cfg, "exp", 280), 20, "a plain number is today's use, as before")
eq((P.sourceGain(cfg, "rift", 10, {0, 1200, 0}, 3)), 120, "rift with a banked day")
eq((P.sourceGain(cfg, "bounty", nil, {1790, 0, 0}, 3)), 10, "bounty at the banked cap")
-- every source the engine file sends is configured
for _, s in ipairs({"exp", "boss", "bounty", "rift", "goblin", "invasion", "ember"}) do
	eq(cfg.sources[s] ~= nil, true, "source " .. s)
end
-- O871 phase 2: the Ember Cache inside the pass (embercache.lua): the Spark and the three milestones give pass XP
do
	local ec = dofile("data/scripts/chaos/embercache_config.lua")
	local em = cfg.sources.ember
	eq(#em.tiers, #ec.tiers, "one pass XP row per Ember Cache milestone")
	eq(P.emberXp(cfg, "spark"), 60, "the Spark: 60 pass XP")
	eq(P.emberXp(cfg, "tier", 1), 200, "milestone 1: 200")
	eq(P.emberXp(cfg, "tier", 3), 400, "milestone 3: 400")
	eq(P.emberXp(cfg, "tier", 4), 0, "no fourth milestone")
	eq(P.emberXp(cfg, "nothing"), 0, "an unknown kind: none")
	eq(P.emberXp({sources = {}}, "spark"), 0, "no ember source: none")
	local week = 7 * em.spark + em.tiers[1] + em.tiers[2] + em.tiers[3]
	eq(week, 1320, "a week of one character: 1320 pass XP")
	eq(week <= 1.2 * cfg.challenges.weeklyXp, true, "about one weekly challenge more, not a new pass")
	eq((P.sourceGain(cfg, "ember", 400, 0)), 400, "a milestone's XP under the cap")
	eq((P.sourceGain(cfg, "ember", 400, 500)), em.dailyCap - 500, "held by the account's daily cap")
	eq((P.sourceGain(cfg, "ember", 400, {500, 0, 0}, 3)), 400, "the banked days take a day of three milestones")
	eq((P.sourceGain(cfg, "ember", -5, 0)), 0, "never below 0")
	eq(P.statsOf("ember", 60).kill, nil, "Ember XP counts for no challenge")
	local fh = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local src = fh:read("*a")
	fh:close()
	eq(src:find('SP.progress(player, "ember", P.emberXp(cfg, kind, i))', 1, true) ~= nil, true, "SP.ember goes through the source and its cap")
	eq(src:find('"invasion", "ember"}', 1, true) ~= nil, true, "the window lists the ember source")
	local efh = io.open("data/scripts/chaos/embercache.lua", "r")
	local esrc = efh:read("*a")
	efh:close()
	eq(esrc:find("ChaosSeasonPass.ember, player, kind, i", 1, true) ~= nil, true, "the Ember Cache gives its events to the pass")
end

-- ---------------------------------------------------------------- O871 phase 4: the season track inside the free pass
do
	local fh = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local src = fh:read("*a")
	fh:close()
	eq(src:find("pcall(SN.milestonesOf, player)", 1, true) ~= nil, true, "the pass state asks the season for its milestones")
	eq(src:find("data.milestones = ok and ms or nil", 1, true) ~= nil, true, "a failing season leaves the pass state whole")
	local sfh = io.open("data/scripts/chaos/season.lua", "r")
	local ssrc = sfh:read("*a")
	sfh:close()
	eq(ssrc:find("function S.milestonesOf(player)", 1, true) ~= nil, true, "season.lua gives the milestones")
	eq(ssrc:find("S.trackView(trackOf(season), stats, reachedMap(account, season.id), hasGlobal)", 1, true) ~= nil, true,
		"the milestones are the window's track rows")
	dofile("data/scripts/chaos/season_core.lua")
	local SC = ChaosSeason
	local scfg = dofile("data/scripts/chaos/season_config.lua")
	local rows = SC.trackView(scfg.track, {level = 150}, {level100 = {by = "A", at = 1}}, function() return true end)
	eq(#rows, #scfg.track, "every milestone of the track is a row")
	eq(rows[1].unlocked, true, "a reached milestone is unlocked")
	eq(rows[2].progress, 150, "progress of the next one")
	eq(type(rows[2].reward), "string", "the reward is a text for the pass cell")
end

-- ---------------------------------------------------------------- periods
eq(P.dayKey(t(2026, 11, 4, 15)), 20261104, "day key")
eq(P.weekKey(t(2026, 11, 4, 15)), 20261102, "Wednesday -> Monday")
eq(P.weekKey(t(2026, 11, 2, 0, 1)), 20261102, "Monday itself")
eq(P.weekKey(t(2026, 11, 8, 23, 59)), 20261102, "Sunday belongs to the week before")
eq(P.weekKey(t(2027, 1, 1, 10)), 20261228, "across the new year")
eq(P.nextDay(t(2026, 11, 4, 15)), t(2026, 11, 5), "next midnight")
eq(P.nextWeek(t(2026, 11, 4, 15)), t(2026, 11, 9), "next Monday")
eq(P.nextWeek(t(2026, 11, 9, 0, 0)), t(2026, 11, 16), "on a Monday: the one after")

-- ---------------------------------------------------------------- challenges
local d1 = P.challenges(cfg, 1, "daily", 20261104)
eq(#d1, 3, "three dailies")
-- pinned: LuaJIT (the server) and Lua 5.3 must pick the same challenges
-- (a pool of its own: the shipped one changes with the season, in the config or in the Forge)
local pinned = {}
for slot, list in ipairs({{"d_kill300", "d_kill500", "d_exp30"}, {"d_bounty2", "d_rift1", "d_bounty3"}, {"d_goblin1", "d_invasion1", "d_rift2"}}) do
	pinned[slot] = {}
	for i, key in ipairs(list) do pinned[slot][i] = {key = key, stat = "kill", target = 1, text = key} end
end
local p1 = P.challenges({challenges = {daily = pinned, weekly = pinned, dailyXp = 1, weeklyXp = 1}}, 1, "daily", 20261104)
eq(p1[1].key .. " " .. p1[2].key .. " " .. p1[3].key, "d_exp30 d_bounty3 d_rift2", "pinned pick of 2026-11-04")
eq(#P.challenges(cfg, 1, "weekly", 20261102), 3, "three weeklies")
local d1b = P.challenges(cfg, 1, "daily", 20261104)
for i = 1, 3 do
	eq(d1[i].key, d1b[i].key, "same day, same challenges")
end
local differs = false
for day = 20261105, 20261120 do
	local d = P.challenges(cfg, 1, "daily", day)
	for i = 1, 3 do
		differs = differs or d[i].key ~= d1[i].key
	end
end
eq(differs, true, "the dailies rotate")
local keys = {}
for _, kind in ipairs({"daily", "weekly", "realmwar"}) do
	for _, slot in ipairs(cfg.challenges[kind]) do
		for _, c in ipairs(slot) do
			eq(keys[c.key], nil, "challenge key unique " .. c.key)
			keys[c.key] = true
			eq(#("done:" .. c.key) <= 40, true, "period key fits the column")
		end
	end
end
eq(P.statsOf("rift", 9).rift8, 1, "tier 9 rift counts for rift8")
eq(P.statsOf("rift", 7).rift8, nil, "tier 7 does not")
eq(P.statsOf("kill").kill, 1, "a kill")

-- ---------------------------------------------------------------- the Realm War set (O864)
do
	local kinds = P.challengeKinds(cfg, false)
	eq(#kinds, 2, "war off: daily and weekly only")
	kinds = P.challengeKinds(cfg, true)
	eq(kinds[3], "realmwar", "war on: the Realm War set counts")
	eq(#P.challengeKinds({challenges = {daily = {}, weekly = {}}}, true), 2, "no set in the config: nothing added")
	eq(P.challengeXp(cfg, "daily"), cfg.challenges.dailyXp, "daily XP")
	eq(P.challengeXp(cfg, "weekly"), cfg.challenges.weeklyXp, "weekly XP")
	eq(P.challengeXp(cfg, "realmwar"), cfg.challenges.realmwarXp, "Realm War XP")
	eq(cfg.challenges.realmwarXp < cfg.challenges.weeklyXp, true, "a war challenge pays under a weekly one")
	local w = P.challenges(cfg, 1, "realmwar", 20261102)
	eq(#w, #cfg.challenges.realmwar, "one war challenge a slot")
	eq(P.challenges(cfg, 1, "realmwar", 20261102)[2].key, w[2].key, "the same for every account")
	local stats = {rw_points = true, rw_contract = true, rw_field = true, rw_boss = true}
	for _, slot in ipairs(cfg.challenges.realmwar) do
		for _, c in ipairs(slot) do
			eq(stats[c.stat], true, c.key .. ": a stat realmwar.lua sends")
			eq(c.text:sub(1, 11), "Realm War: ", c.key .. ": the text names the war")
		end
	end
	-- the weekly limits of the war (realmwar_config.lua) leave every target in reach
	local rw = dofile("data/scripts/chaos/realmwar_config.lua")
	for _, slot in ipairs(cfg.challenges.realmwar) do
		for _, c in ipairs(slot) do
			if c.stat == "rw_points" then eq(c.target <= rw.weekCap, true, c.key .. ": under the week cap") end
			if c.stat == "rw_contract" then eq(c.target <= rw.contracts.perWeek, true, c.key .. ": contracts a week") end
			if c.stat == "rw_field" then eq(c.target <= rw.fieldWinsPerWeek, true, c.key .. ": Field wins a week") end
		end
	end
	eq(P.statsOf("rw_points", 340).rw_points, 340, "war points pass through")
	eq(cfg.sources.rw_points, nil, "war points give no source pass XP, only the challenges")
	-- the validator holds the keys over every kind
	local copy = {}
	for k, v in pairs(cfg) do copy[k] = v end
	copy.challenges = {dailyXp = 1, weeklyXp = 1, realmwarXp = 1, daily = {}, weekly = {{{key = "x1", stat = "kill", target = 1, text = "a"}}},
		realmwar = {{{key = "x1", stat = "rw_field", target = 1, text = "b"}}}}
	local found = false
	for _, pr in ipairs(P.validate(copy)) do found = found or pr:find("used twice", 1, true) ~= nil end
	eq(found, true, "a war key that a weekly one holds is refused")
	copy.challenges.realmwar[1][1].key = "x2"
	copy.challenges.realmwarXp = nil
	found = false
	for _, pr in ipairs(P.validate(copy)) do found = found or pr:find("realmwarXp", 1, true) ~= nil end
	eq(found, true, "the war set needs its pass XP")
	-- the engine: the set counts and shows only while the war is on
	local fh = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local src = fh:read("*a")
	fh:close()
	eq(src:find("ipairs(P.challengeKinds(cfg, SP.warOn()))", 1, true) ~= nil, true, "progress counts the war set only when on")
	eq(src:find("if SP.warOn() and cfg.challenges.realmwar then", 1, true) ~= nil, true, "the state shows it only when on")
	eq(src:find("ChaosRealmWar.on() == true", 1, true) ~= nil, true, "SP.warOn asks the war")
	local rsrc = io.open("data/scripts/chaos/realmwar.lua", "r")
	local rtext = rsrc:read("*a")
	rsrc:close()
	for _, st in ipairs({"rw_points", "rw_contract", "rw_field", "rw_boss"}) do
		eq(rtext:find('passProgress(' , 1, true) ~= nil and rtext:find('"' .. st .. '"', 1, true) ~= nil, true, "realmwar.lua sends " .. st)
	end
end

-- ---------------------------------------------------------------- claims
local function view(tier2, premium, claimed, open)
	return {tier = tier2, premium = premium, claimed = claimed or {[0] = {}, [1] = {}}, open = open ~= false}
end
local r, why = P.claimCheck(pass, view(5, false), 3, P.FREE)
eq(r ~= nil, true, "free tier 3 at tier 5")
r, why = P.claimCheck(pass, view(5, false), 6, P.FREE)
eq(r, nil, "tier 6 not reached")
eq(why, "Reach tier 6 first.", "reason")
r, why = P.claimCheck(pass, view(5, false), 3, P.PREMIUM)
eq(why, "This reward is on the premium track.", "premium needed")
eq(P.claimCheck(pass, view(5, true), 3, P.PREMIUM) ~= nil, true, "premium claim")
r, why = P.claimCheck(pass, view(5, true, {[0] = {[3] = true}, [1] = {}}), 3, P.FREE)
eq(why, "Already claimed.", "no double claim")
r, why = P.claimCheck(pass, view(5, true, nil, false), 3, P.FREE)
eq(r, nil, "closed after the grace")
eq(P.claimCheck(pass, view(5, true), 0, P.FREE), nil, "tier 0")
eq(P.claimCheck(pass, view(5, true), 51, P.FREE), nil, "tier 51")
eq(P.claimCheck(pass, view(5, true), 1, 2), nil, "unknown track")
eq(#P.claimable(pass, view(5, false)), 5, "five free")
eq(#P.claimable(pass, view(5, true)), 10, "five free and five premium")
-- a late buyer: tier 12 reached with the free rewards claimed, then the premium track bought -> all 12 premium at once
do
	local free = {}
	for i = 1, 12 do
		free[i] = true
	end
	eq(#P.premiumBacklog(pass, view(12, false, {[0] = free, [1] = {}})), 0, "no premium, no backlog")
	local back = P.premiumBacklog(pass, view(12, true, {[0] = free, [1] = {[3] = true}}))
	eq(#back, 11, "eleven premium rewards waiting (tier 3 claimed)")
	eq(back[1].tier, 1, "from tier 1")
	eq(back[#back].tier, 12, "to the tier reached")
	for _, c in ipairs(back) do
		eq(c.track, P.PREMIUM, "backlog is premium only")
	end
	eq(#P.premiumBacklog(pass, view(12, true, {[0] = free, [1] = {}}, false)), 0, "closed pass: nothing")
end
eq(#P.claimable(pass, view(5, true, {[0] = {[1] = true, [2] = true}, [1] = {[1] = true}})), 7, "minus the claimed")
eq(P.claimedString({[1] = true, [3] = true}, 4), "1010", "claimed string")

-- ---------------------------------------------------------------- packs
eq(P.packPrice(pass, 1, 0, 0), 500, "Ember fresh")
eq(P.packPrice(pass, 3, 0, 0), 2500, "Inferno fresh")
eq(P.packPrice(pass, 3, 1, 0), 2000, "Ember -> Inferno pays the difference")
eq(P.packPrice(pass, 3, 2, 0), 1000, "Blaze -> Inferno")
eq(P.packPrice(pass, 2, 0, 600), 900, "pass bought alone counts for Blaze")
eq(P.packPrice(pass, 2, 1, 600), 400, "Ember + pass -> Blaze")
eq(P.packPrice(pass, 3, 2, 600), 1000, "the pass counts once (Blaze already holds it)")
eq(P.packPrice(pass, 1, 0, 600), 500, "the pass does not count for Ember (no pass in it)")
local price, reason = P.packPrice(pass, 1, 1, 0)
eq(price, nil, "owned")
eq(reason ~= nil, true, "owned reason")
eq((P.packPrice(pass, 1, 3, 0)), nil, "a lower pack than the one owned")
eq((P.packPrice(pass, 9, 0, 0)), nil, "unknown pack")
eq(P.hasPremium(pass, false, 1), false, "Ember: no premium")
eq(P.hasPremium(pass, false, 2), true, "Blaze: premium")
eq(P.hasPremium(pass, true, 0), true, "bought premium")
eq(P.ownedPack({1, 3}), 3, "highest pack of the rows")
eq(P.ownedPack({}), 0, "no pack")
local grants = P.packGrants(pass, 1, 3)
local coins, skips = 0, 0
for _, x in ipairs(grants) do
	coins = coins + (x.kind == "coins" and x.amount or 0)
	skips = skips + (x.kind == "tierskips" and x.count or 0)
end
eq(coins, 0, "Inferno has no coins of its own (owner 2026-12-08: its premium track gives 600 back)")
eq(skips, 10, "its tier skips")
eq(pass.packs[3].description:find("coins", 1, true), nil, "the Inferno text names no coins")
eq(#P.packGrants(pass, 3, 3), 0, "nothing when nothing new")
eq(#P.packGrants(pass, 0, 2), 0, "Ember and Blaze have no one-time grants")

-- ---------------------------------------------------------------- coins back of the premium track (owner 2026-12-08)
do
	local cap = cfg.coinWeekCap
	local function claimsTo(tier)
		local set = {}
		for t = 1, tier do
			set[t] = true
		end
		return {[0] = {}, [1] = set}
	end
	eq(P.earnedCoins(pass, claimsTo(0)), 0, "nothing claimed, nothing earned")
	eq(P.earnedCoins(pass, claimsTo(50)), 600, "the whole track: 600")
	eq(P.earnedCoins(pass, claimsTo(17)), 65, "tiers 2-17: 5 each")
	eq(P.earnedCoins(pass, {[0] = claimsTo(50)[1], [1] = {}}), 0, "the free track's claims are no coins")
	-- under the cap: all now
	local pay, wait = P.coinPayout(cfg, 65, 0, 0, true)
	eq(pay, 65, "under the cap: paid at once"); eq(wait, 0, "nothing waits")
	-- the cap binds: the rest waits, nothing lost
	pay, wait = P.coinPayout(cfg, 600, 0, 0, true)
	eq(pay, cap, "the cap binds"); eq(wait, 600 - cap, "the rest waits")
	pay, wait = P.coinPayout(cfg, 600, 150, 150, true)
	eq(pay, 0, "the week is full"); eq(wait, 450, "450 still wait")
	pay, wait = P.coinPayout(cfg, 300, 100, 100, true)
	eq(pay, 50, "the week's room only"); eq(wait, 150, "carried to next week")
	-- a week reset: the week's count starts at 0 again (a new week period), the season count stays
	pay, wait = P.coinPayout(cfg, 300, 150, 0, true)
	eq(pay, 150, "a new week pays the cap"); eq(wait, 0, "and empties the wait")
	-- after the season (the claim grace) the cap lifts
	pay, wait = P.coinPayout(cfg, 600, 300, 150, false)
	eq(pay, 300, "the grace pays everything reached"); eq(wait, 0, "nothing waits in the grace")
	pay, wait = P.coinPayout(cfg, 100, 300, 0, true)
	eq(pay, 0, "never below what was paid"); eq(wait, 0, "never negative")
	pay, wait = P.coinPayout({}, 600, 0, 0, true)
	eq(pay, 600, "no cap configured: all at once")
	-- a player who reaches tier 50 in week 1 and claims everything: the 600 are all paid by week 4
	local paid, weeks = 0, 0
	for week = 1, 13 do
		local p1 = P.coinPayout(cfg, 600, paid, 0, true)
		paid = paid + p1
		if p1 > 0 then
			weeks = week
		end
	end
	eq(paid, 600, "tier 50 in week 1: all 600 paid"); eq(weeks, 4, "by week 4 (600 / 150)")
	-- tier 50 reached and claimed in the season's last week (13): 150 then, the rest in the claim grace at once
	paid = 0
	for _, t in ipairs({0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 50}) do
		paid = paid + P.coinPayout(cfg, P.earnedCoins(pass, claimsTo(t)), paid, 0, true)
	end
	eq(paid < 600, true, "a late climber still has coins waiting at the season's end (" .. paid .. ")")
	paid = paid + P.coinPayout(cfg, 600, paid, 0, false)
	eq(paid, 600, "the claim grace pays the rest: nothing is lost")
	eq(cfg.claimGraceDays >= 1, true, "a claim grace exists for that")
	-- claimAll respects the cap: claiming tiers 1-50 in one go pays the cap once and says what waits
	local earned = P.earnedCoins(pass, claimsTo(50))
	local runPay, runWait = P.coinPayout(cfg, earned, 0, 0, true)
	eq(runPay, 150, "claim all of week 1 pays 150"); eq(runWait, 450, "and 450 wait")
	-- the window line
	local st = P.coinStatus(cfg, pass, 600, 150, 150, true)
	eq(st.back, 150, "status: back"); eq(st.total, 600, "status: total"); eq(st.week, 150, "status: this week")
	eq(st.cap, 150, "status: cap"); eq(st.waiting, 450, "status: waiting")
	eq(P.coinStatus(cfg, pass, 600, 600, 0, false).cap, nil, "no cap shown after the season")
	-- Inferno: the coins come from the track it holds, 600, not from the pack
	eq(P.hasPremium(pass, false, 3), true, "Inferno holds the track")
	local packCoins = 0
	for _, r in ipairs(pass.packs[3].rewards) do
		packCoins = packCoins + (r.kind == "coins" and r.amount or 0)
	end
	eq(packCoins, 0, "Inferno pack coins: 0")
	-- the validator holds the cap
	local copy = {}
	for k, v in pairs(cfg) do
		copy[k] = v
	end
	copy.coinWeekCap = 0
	eq(table.concat(P.validate(copy), " | "):find("coinWeekCap", 1, true) ~= nil, true, "a cap of 0 is refused")
	-- the engine pays through the weekly cap only: no direct addCoins of a track reward
	local f = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local src = f:read("*a")
	f:close()
	eq(src:find("-- paid by SP.payCoins once the claim row stands", 1, true) ~= nil, true, "a coin reward is paid past the cap only")
	eq(select(2, src:gsub("ChaosShop%.addCoins%(", "")), 2, "two coin doors: SP.payCoins and the pack grants")
	eq(src:find("P.coinPayout(cfg, earned, paid, paidWeek, capped)", 1, true) ~= nil, true, "the engine asks P.coinPayout")
	eq(src:find('ChaosShop.addCoins(acc.id, pay, "pass")', 1, true) ~= nil, true,
		"the track coins go to the pass bucket: never cut at a season end (owner 2026-12-08)")
	eq(src:find('status ~= "grace"', 1, true) ~= nil, true, "the cap lifts in the claim grace")
end

-- ---------------------------------------------------------------- cosmetics of an account
local function count(list, kind)
	local n = 0
	for _, x in ipairs(list) do
		n = n + (x.kind == kind and 1 or 0)
	end
	return n
end
local ents = P.entitlements(pass, {[0] = {[15] = true}, [1] = {[15] = true, [25] = true, [49] = true, [50] = true}}, 0)
eq(count(ents, "title"), 1, "free 15 title")
eq(count(ents, "outfit"), 1, "premium 15 outfit")
eq(count(ents, "portal"), 1, "premium 25 portal")
eq(count(ents, "mount"), 1, "premium 49 mount")
local ents3 = P.entitlements(pass, {[0] = {}, [1] = {}}, 3)
eq(count(ents3, "outfit"), 3, "Inferno: the outfits of the three packs")
eq(count(ents3, "mount"), 3, "Inferno: three mounts")
eq(count(ents3, "coins"), 0, "coins are not cosmetics")
eq(#P.entitlements(pass, {[0] = {[2] = true}, [1] = {}}, 0), 0, "a potion is no cosmetic")

-- the season transmog set (transmog_config.lua source "season"): every pack owner owns it (Ember holds it)
eq(count(P.entitlements(pass, {[0] = {}, [1] = {}}, 1), "transmog"), 1, "Ember: the Arboreal transmog set")
eq(count(P.entitlements(pass, {[0] = {}, [1] = {}}, 3), "transmog"), 1, "Inferno holds it too")
eq(count(P.entitlements(pass, {[0] = {}, [1] = {}}, 0), "transmog"), 0, "no pack, no set")
local tm = dofile("data/scripts/chaos/transmog_config.lua")
local seasonSets = {}
for _, s in ipairs(tm.sets) do
	if s.source == "season" then
		seasonSets[s.key] = true
	end
end
for _, c in ipairs(cfg.cosmetics) do
	if c.reward.kind == "transmog" then
		eq(seasonSets[c.reward.key], true, "season pass transmog " .. c.reward.key .. " is a season set")
		seasonSets[c.reward.key] = nil
	end
end
eq(next(seasonSets), nil, "every season transmog set has a season pass source")
do
	local f = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local text = f:read("*a")
	f:close()
	eq(text:find("function SP.ownsTransmog(player, key)", 1, true) ~= nil, true, "transmog.lua's season hook exists")
	-- coins can leave the balance from the website meanwhile: the spend must read ROW_COUNT, not trust db.query
	local spend = text:match("local function spendCoins%(account, amount%)(.-)\nend\n")
	eq((spend and spend:find("Shop.spend(account, amount)", 1, true) and spend:find("ROW_COUNT()", 1, true)) and true or false, true,
		"spendCoins counts only an UPDATE that changed the row")
end

-- O871: the free track's cosmetics. Every free reward of kind "cosmetic" names a cosmetic of source "season" of its season and tier,
-- and every such cosmetic is on the free track at that tier (and nowhere else in the pass); the free track holds 4+ cosmetics
do
	local cos = dofile("data/scripts/chaos/cosmetics_config.lua")
	local byKey = {}
	for _, c in ipairs(cos.cosmetics) do
		byKey[c.key] = c
	end
	local freeCosmetics, linked = 0, {}
	for seasonId, ps in pairs(cfg.passes) do
		for t, row in ipairs(ps.tiers) do
			if P.COSMETIC[row[1].kind] then
				freeCosmetics = freeCosmetics + 1
			end
			for track = 1, 2 do
				local r = row[track]
				if r.kind == "cosmetic" then
					local c = byKey[r.key]
					eq(c ~= nil, true, "pass cosmetic " .. tostring(r.key) .. " is in cosmetics_config.lua")
					eq(track, 1, "pass cosmetic " .. tostring(r.key) .. " is on the free track")
					eq(c and c.source, "season", r.key .. " has source season")
					eq(c and c.season, seasonId, r.key .. " names its season")
					eq(c and c.tier, t, r.key .. " names its tier")
					eq(c and c.price, nil, r.key .. " is never sold")
					linked[r.key] = true
				end
			end
		end
	end
	for _, c in ipairs(cos.cosmetics) do
		if c.source == "season" then
			eq(linked[c.key], true, "season cosmetic " .. c.key .. " is given by the pass")
		end
	end
	eq(freeCosmetics >= 6, true, "the free track holds the 2 old titles and the 4 cosmetics of O871 (" .. freeCosmetics .. ")")
	-- the reward kind is delivered: seasonpass.lua grants it through ChaosCosmetics.grant
	local f = io.open("data/scripts/chaos/seasonpass.lua", "r")
	local text = f:read("*a")
	f:close()
	eq(text:find('ChaosCosmetics.grant, acc.id, r.key, "season"', 1, true) ~= nil, true, "a cosmetic reward is granted")
	eq(#P.validate(cfg), 0, "the config validates with the cosmetic kind")
	local broken = {passes = {[1] = {tiers = {}, premium = {price = 1}, packs = {}}}, maxTier = 1, allowedItems = {}, cosmetics = {}}
	broken.passes[1].tiers[1] = {{kind = "cosmetic", key = "loot_ashtrail"}, {kind = "coins", amount = 1}}
	eq(table.concat(P.validate(broken), " | "):find("not in the cosmetics list", 1, true) ~= nil, true,
		"an unlisted cosmetic reward is refused")
	broken.passes[1].tiers[1][1] = {kind = "cosmetic"}
	eq(table.concat(P.validate(broken), " | "):find("cosmetic key", 1, true) ~= nil, true, "a cosmetic reward needs its key")
end

print(string.format("seasonpass_test: OK (%d tiers, %d packs, %d cosmetics, %d XP to the top)", #pass.tiers, #pass.packs,
	#cfg.cosmetics, P.maxXp(cfg)))
