-- Main quest balance (O551; computed, not measured): the gold of the steps against the gold an ideal hunter earns, the pace of the
-- kill and drop steps against the minutes they pay for, the items, the boss reward against the Cruel Trial.
--     cd server && luajit tools/mainquest_model.lua [--check|--table]      (also lua5.3)
-- Inputs: mainquest_config.lua (steps, minutes, items, drop numbers), embercache_config.lua income (one source of the gold per hour),
-- progression_model.lua (minutes per level, level 8 to 500 and, for Chapter 8 "Beyond the Oath" (O750), 501 to 2000: the hunting an
-- ideal player does), trials_config.lua (the Cruel Trial's
-- first clear: 4,000 x level x tier gold, README "Vocation Trials"), store_balance_config.lua (no coin item).
-- Limits are in mainquest_config.lua (`reward.maxShareOfHunting`) and below.
ChaosProgressionLib = true
local PM = dofile("tools/progression_model.lua")
ChaosProgressionLib = nil
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/mainquest_core.lua")
local K = ChaosMainQuestCore
local cfg = K.cfg()
local income = dofile(cfg.reward.incomeFrom).income

local env = PM.load({})
local LATE_TO = 2000 -- Chapter 8 (O750) is held on its own: its gold against the ideal hunt from 501 to here
local curve = PM.curve(env, LATE_TO)

local LIMITS = {
	paceMin = 0.5, paceMax = 2.2, -- the minutes a kill / drop step takes at killsPerMinute, over the minutes it pays for
	-- O553: a kill counts for every party member around the killer, each member rolling the drop for itself. The chance per kill is
	-- the solo chance, so a party's only gain is the kills per minute: at most partySize times a solo hunter's (the worst case, every
	-- member kills what a solo hunter would). A step then still takes at least partyMin of the minutes it pays for.
	partySize = 5, partyMin = 0.1,
	itemMax = 4, -- orbs in one step
	allowed = {[29856] = true, [29851] = true, [29857] = true, [24692] = true, [32256] = true}, -- Upheaval, Awakening, Fate, Sockets, Whetstone
	bossAtMostCruelFirstClear = 4000 * 500 * 2
}

local problems = {}
local function bad(text) problems[#problems + 1] = text end

local total, byChapter, late = 0, {}, 0
local oathEnd = K.indexOf(cfg, "boss")
local partyLow = math.huge
for i, s in ipairs(cfg.steps) do
	local g = K.gold(cfg, income, s)
	if i <= oathEnd then
		total = total + g
	else
		late = late + g
		if s.level > LATE_TO then bad("step " .. s.key .. ": above level " .. LATE_TO .. ", the model's end") end
	end
	byChapter[s.ch] = (byChapter[s.ch] or 0) + g
	for _, c in ipairs(s.conds) do
		if c.c == "count" then
			local minutes = c.target / cfg.drop.killsPerMinute
			if c.item then
				minutes = math.max(minutes, 1 / K.dropChance(cfg, s.mins, c.target) * c.target / cfg.drop.killsPerMinute)
			end
			local ratio = minutes / math.max(1, s.mins)
			if ratio < LIMITS.paceMin or ratio > LIMITS.paceMax then
				bad(string.format("step %d %s: %.1f minutes of %s against %d paid (ratio %.2f)", i, s.key, minutes, c.label, s.mins, ratio))
			end
			local partyRatio = ratio / LIMITS.partySize
			if partyRatio < LIMITS.partyMin then
				bad(string.format("step %d %s: a party of %d takes %.2f of the minutes it pays for (limit %.2f)", i, s.key, LIMITS.partySize,
					partyRatio, LIMITS.partyMin))
			end
			partyLow = math.min(partyLow, partyRatio)
		end
	end
	for _, it in ipairs(s.items) do
		if not LIMITS.allowed[it[1]] then bad("step " .. s.key .. ": item " .. it[1] .. " is not a cheap orb") end
		if it[2] > LIMITS.itemMax then bad("step " .. s.key .. ": more than " .. LIMITS.itemMax .. " of an item") end
	end
end

local ideal = 0
for L = 8, 499 do
	ideal = ideal + (curve[L].min / 60) * K.income(income, L)
end
total = total + cfg.boss.reward.gold -- the boss reward counts: the whole quest is held to the share
local share = total / ideal
if share > cfg.reward.maxShareOfHunting then
	bad(string.format("the quest (steps and boss) pays %.1f%% of the ideal hunting gold (limit %.0f%%)", share * 100, cfg.reward.maxShareOfHunting * 100))
end
-- Chapter 8: the same share of the ideal hunt of its own levels (501 to LATE_TO)
local idealLate = 0
for L = 501, LATE_TO - 1 do
	idealLate = idealLate + (curve[L].min / 60) * K.income(income, L)
end
local lateShare = idealLate > 0 and late / idealLate or math.huge
if lateShare > cfg.reward.maxShareOfHunting then
	bad(string.format("Chapter 8 pays %.2f%% of the ideal hunting gold from 501 to %d (limit %.0f%%)", lateShare * 100, LATE_TO,
		cfg.reward.maxShareOfHunting * 100))
end
if cfg.boss.reward.gold > LIMITS.bossAtMostCruelFirstClear then
	bad("the boss pays more than the Cruel Trial's first clear")
end
for _, it in ipairs(cfg.boss.reward.items) do
	if not LIMITS.allowed[it[1]] then bad("the boss reward holds a store or coin item") end
end
-- O1038: the campaign map, where the main quest rests and the acts carry the Oath (campaign_config.lua quests.rewards and
-- final): the same share of the ideal hunt from level 8 to the last act's top, the same cheap items, the act boss as Vael
local camp = dofile("data/scripts/chaos/campaign_config.lua").quests
local campGold, campTop = 0, 8
for a, row in ipairs(camp.rewards or {}) do
	campGold = campGold + math.floor(K.income(income, row.level) * row.mins / 60 / 100 + 0.5) * 100
	campTop = math.max(campTop, row.level)
	if a > 1 and row.level <= camp.rewards[a - 1].level then bad("campaign reward row " .. a .. ": levels must rise") end
	for _, it in ipairs(row.items or {}) do
		if not LIMITS.allowed[it[1]] then bad("campaign act " .. a .. ": item " .. it[1] .. " is not a cheap orb") end
		if it[2] > LIMITS.itemMax then bad("campaign act " .. a .. ": more than " .. LIMITS.itemMax .. " of an item") end
	end
end
local final = camp.final or {gold = 0, items = {}}
campGold = campGold + (final.gold or 0)
if (final.gold or 0) ~= cfg.boss.reward.gold or (final.repGain or 0) ~= (cfg.boss.reward.repGain or 0) then
	bad("the campaign's last act boss does not pay what Vael pays (gold and reputation)")
end
for _, it in ipairs(final.items or {}) do
	if not LIMITS.allowed[it[1]] then bad("the campaign's final reward holds a store or coin item") end
end
local idealCamp = 0
for L = 8, campTop - 1 do
	idealCamp = idealCamp + (curve[L].min / 60) * K.income(income, L)
end
local campShare = idealCamp > 0 and campGold / idealCamp or math.huge
if campShare > cfg.reward.maxShareOfHunting then
	bad(string.format("the campaign acts pay %.2f%% of the ideal hunting gold from 8 to %d (limit %.0f%%)", campShare * 100, campTop,
		cfg.reward.maxShareOfHunting * 100))
end
if campShare < cfg.reward.maxShareOfHunting / 2 then
	bad(string.format("the campaign acts pay %.2f%% of the ideal hunting gold: under half the main quest's share", campShare * 100))
end

-- no coin: nothing in the config names Chaos Coins
local f = assert(io.open("data/scripts/chaos/mainquest_config.lua"))
local src = f:read("*a")
f:close()
if src:lower():find("chaos coin", 1, true) or src:find("coins", 1, true) then bad("the quest config names coins") end

local mode = arg and arg[1]
if mode == "--table" or mode ~= "--check" then
	print("| Chapter | Steps | Gold |")
	print("|---|---:|---:|")
	for _, ch in ipairs(cfg.chapters) do
		local n = 0
		for _, s in ipairs(cfg.steps) do if s.ch == ch.n then n = n + 1 end end
		print(string.format("| %d %s | %d | %s |", ch.n, ch.name.en, n, K.int(byChapter[ch.n] or 0)))
	end
	print(string.format("party note: a kill counts for every party member around the killer and each member rolls its own drop (O553); a party of %d "
		.. "kills %d times as fast at most, so its quickest kill / drop step takes %.0f%% of the minutes it pays for (limit %.0f%%)",
		LIMITS.partySize, LIMITS.partySize, partyLow * 100, LIMITS.partyMin * 100))
	print(string.format("total with the boss reward %s gold = %.1f%% of the %s gold of an ideal hunt from level 8 to 500 (%.1f hours)", K.int(total), share * 100,
		K.int(ideal), PM.hours(curve, 8, 500)))
	print(string.format("campaign map (O1038): the acts pay %s gold with the last act boss = %.2f%% of the %s gold of an ideal hunt from level 8 to %d",
		K.int(campGold), campShare * 100, K.int(idealCamp), campTop))
	print(string.format("Chapter 8 (O750): %s gold = %.2f%% of the %s gold of an ideal hunt from level 501 to %d (%.1f hours)", K.int(late),
		lateShare * 100, K.int(idealLate), LATE_TO, PM.hours(curve, 501, LATE_TO)))
end
if #problems > 0 then
	for _, p in ipairs(problems) do io.stderr:write("mainquest_model: " .. p .. "\n") end
	os.exit(1)
end
if mode == "--check" then print("mainquest_model: ok") end
