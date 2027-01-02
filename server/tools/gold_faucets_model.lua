-- The gold faucets against the one gold curve (O754; server/README.md "Gold faucets against the curve (O754)").
-- Every content that pays gold of its own (a chest, the bank, bonus coins) at the levels it is played: its gold an hour,
-- the corpse gold of its kills (a share of a hunt's), and the sum against hunt_gold_config.lua `hunting` at that level.
--
--     cd server && luajit tools/gold_faucets_model.lua            the table (also lua5.3)
--     cd server && luajit tools/gold_faucets_model.lua --check    exit 1 when a faucet pays more than `limit` x the curve
--
-- Inputs and limits: data/scripts/chaos/gold_faucets_balance_config.lua (the reason of every number). The gold comes from
-- the content's own configs and pure cores (rift_core R.reward / R.omenReward / R.greater*, uber_core U.reward, descent_core
-- D.reward, trials_core M.clearOutcome, bounty_core B.reward, dungeons_difficulty D.chest), so a resized faucet moves here.
-- Expected values, no random numbers. Computed, not measured in game.
-- A test can load it as a library: ChaosGoldFaucetsLib = true; local M = dofile("tools/gold_faucets_model.lua").

local floor, max, min = math.floor, math.max, math.min

local BC = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

dofile("data/scripts/chaos/chaos_constants.lua")
local riftCfg = dofile("data/scripts/chaos/rift_config.lua")
dofile("data/scripts/chaos/rift_core.lua")
local R = ChaosRiftCore
local uberCfg = dofile("data/scripts/chaos/uber_config.lua")
dofile("data/scripts/chaos/uber_core.lua")
local U = ChaosUberCore
local raidCfg = dofile("data/scripts/chaos/raid_config.lua")
local invCfg = dofile("data/scripts/chaos/invasion_config.lua")
local bountyCfg = dofile("data/scripts/chaos/bounty_config.lua")
local B = dofile("data/scripts/chaos/bounty_core.lua")
local bestCfg = dofile("data/scripts/chaos/bestiary_config.lua")
local descCfg = dofile("data/scripts/chaos/descent_config.lua")
dofile("data/scripts/chaos/descent_core.lua")
local DC = ChaosDescentCore
Chaos.trials = Chaos.trials or dofile("data/scripts/chaos/trials_config.lua")
dofile("data/scripts/chaos/trials_core.lua")
local T = ChaosTrialsCore
local DD = dofile("data/scripts/chaos/dungeons_difficulty.lua")
local areaCfg = dofile("data/scripts/chaos/areagen_config.lua")
local siegeCfg = dofile("data/scripts/chaos/siege_config.lua")
local gobCfg = dofile("data/scripts/chaos/treasure_goblin_config.lua")
local towerCfg = dofile("data/scripts/chaos/infinitytower_balance_config.lua")
local miniCfg = dofile("data/scripts/chaos/minievents_config.lua")
local MC = dofile("data/scripts/chaos/minievents_core.lua")
local AR = dofile("data/scripts/chaos/miniarena_core.lua")
local bargainCfg = dofile("data/scripts/chaos/bargain_config.lua")
dofile("data/scripts/chaos/bargain_core.lua")
local BG = ChaosBargainCore
local altarCfg = dofile("data/scripts/chaos/altar_config.lua")
dofile("data/scripts/chaos/altar_core.lua")
local AK = ChaosAltarCore
local riteCfg = dofile("data/scripts/chaos/ashrite_config.lua")
dofile("data/scripts/chaos/ashrite_core.lua")
local slCfg = dofile("data/scripts/chaos/slaughter_config.lua")
local SK = dofile("data/scripts/chaos/slaughter_core.lua")
local RK = ChaosAshRiteCore

local caravanCfg = dofile("data/scripts/chaos/caravan_config.lua")
local CVK = dofile("data/scripts/chaos/caravan_core.lua")
local wpCfg = dofile("data/scripts/chaos/wandering_paths_config.lua")
dofile("data/scripts/chaos/wandering_paths_core.lua")
local WP = ChaosWanderingPathsCore

local M = {}

-- linear between the points, flat beyond
local function lerp(points, x)
	if x <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if x <= b[1] then
			return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end
M.lerp = lerp

function M.hunt(level)
	return lerp(HUNT, level)
end

local function levelsFrom(lo, hi)
	local out = {}
	for _, L in ipairs(BC.levels) do
		if L >= lo and L <= (hi or math.huge) then
			out[#out + 1] = L
		end
	end
	if #out == 0 or out[1] > lo then
		table.insert(out, 1, lo)
	end
	return out
end

local function rand0(a)
	return a -- the low end of every roll (the gold of the cores below is not rolled)
end

-- a row: {group, name, level, own gold an hour, kills (share of a hunt), ratio, note}
local rows = {}
local function add(group, name, level, own, kills, note)
	local h = M.hunt(level)
	rows[#rows + 1] = {group = group, name = name, level = level, own = own, kills = kills, hunt = h,
		ratio = own / h + kills, note = note}
end

-- ------------------------------------------------------------------ rifts
local rc = BC.rift

-- one finisher's chest gold at tier t with the checked key and atlas, n players
local function riftChest(t, n)
	local r = R.reward(riftCfg, t, {quantity = rc.quantity}, rand0)
	R.atlasReward(riftCfg, r, rc.atlas.own, rc.atlas.run, rand0)
	R.partyReward(riftCfg, r, n, rand0)
	return r.gold
end

local function riftRunSeconds(t, n)
	return R.clearSeconds(riftCfg, t, n, n > 1 and rc.partyDps or 1) + rc.around
end

function M.rifts()
	for t = 1, riftCfg.maxTier do
		local L = R.tierInfo(riftCfg, t).minLevel
		for _, n in ipairs({1, BC.party}) do
			local runs = 3600 / riftRunSeconds(t, n)
			add("rift", string.format("Rift tier %d, %s", t, n == 1 and "solo" or "party of " .. n), L,
				riftChest(t, n) * runs, rc.kills, "orbs, keys, uniques, Omen Fragments")
		end
	end
end

-- the Ember Pacts (O921, bargain_config.lua): the richest gold bargain taken and won in every run (B.chestGoldMax: the
-- chest's gold x (1 + pct), before the party bonus like the chest), the rest of the bargains pay no gold. The buffs only
-- slow the run; left out, so the row is the most the bargains can add.
function M.bargains()
	local pct = BG.chestGoldMax(bargainCfg)
	for t = 1, riftCfg.maxTier do
		local L = R.tierInfo(riftCfg, t).minLevel
		for _, n in ipairs({1, BC.party}) do
			local runs = 3600 / riftRunSeconds(t, n)
			add("rift", string.format("Rift tier %d with the richest gold bargain, %s", t, n == 1 and "solo" or "party of " .. n), L,
				riftChest(t, n) * (1 + pct / 100) * runs, rc.kills, "bargain rewards: item rolls, essences, rarity, orbs, experience")
		end
	end
end

-- the tier 15 loop: rift runs, and the Omen keys, Ascended Sigils and Cinderheart Sigils they drop, spent as they come.
-- Per rift run: f fragments (chest.base + perTier x (15 - minTier), x quantity, x party; the elites' fragments left out),
-- f / keyCost Omen kills, shards (the rift's chance and the Omen's), shards / shardCost Ascended kills, a third of those
-- Cinderheart kills (three relics). Kills pay corpse gold only during the rift runs.
function M.loop(L, n)
	local t = riftCfg.maxTier
	local o = riftCfg.omen
	local party = R.party(riftCfg, n).reward
	local q = 1 + rc.quantity / 100
	local frag = (o.chest.base + o.chest.perTier * (t - o.minTier)) * q * party
	local omens = frag / o.keyCost
	local up = U.party(uberCfg, n).reward
	local shards = uberCfg.shardChance.rift[t] / 100 * up + omens * uberCfg.shardChance.omen / 100 * up
	local asc = shards / uberCfg.shardCost
	local cinder = asc / 3
	local runS = riftRunSeconds(t, n)
	local omenGold = R.omenReward(riftCfg, L).gold * party
	local ascGold = U.reward(uberCfg, {final = false}, n, rand0).gold
	local cinderGold = U.reward(uberCfg, {final = true}, n, rand0).gold
	local gold = riftChest(t, n) + omens * omenGold + asc * ascGold + cinder * cinderGold
	local seconds = runS + omens * rc.omenSeconds + asc * rc.ascendedSeconds + cinder * rc.cinderSeconds
	local tierLevel = R.tierInfo(riftCfg, t).minLevel
	-- the kills pay a hunt of the tier's monsters (their level), over the share of the time spent in rift runs
	local kills = rc.kills * runS / seconds * M.hunt(math.min(L, tierLevel)) / M.hunt(L)
	return gold * 3600 / seconds, kills, {omens = omens, asc = asc, cinder = cinder}
end

function M.loops()
	for _, L in ipairs(levelsFrom(R.tierInfo(riftCfg, riftCfg.maxTier).minLevel)) do
		for _, n in ipairs({1, BC.party}) do
			local own, kills, k = M.loop(L, n)
			add("rift", string.format("Tier 15 loop with Omen, Ascended, Cinderheart, %s", n == 1 and "solo" or "party of " .. n),
				L, own, kills, string.format("per run %.2f Omen, %.3f Ascended, %.3f Cinderheart kills", k.omens, k.asc, k.cinder))
		end
	end
end

-- the Greater Rift at the shown tier the median class reaches: the tier 15 chest x the gold factor, and while climbing the
-- personal-best gold (at most maxPerRun tiers a run)
function M.greater()
	local g = riftCfg.greater
	for _, p in ipairs(rc.greaterReach) do
		local L, shown, s = p[1], p[2], p[3]
		local gg = shown - riftCfg.maxTier
		for _, n in ipairs({1, BC.party}) do
			local r = R.reward(riftCfg, riftCfg.maxTier, {quantity = rc.quantity}, rand0)
			R.atlasReward(riftCfg, r, rc.atlas.own, rc.atlas.run, rand0)
			R.greaterReward(riftCfg, r, gg, rand0)
			R.partyReward(riftCfg, r, n, rand0)
			local runs = 3600 / (s + rc.around)
			add("rift", string.format("Greater Rift tier %d, %s", shown, n == 1 and "solo" or "party of " .. n), L,
				r.gold * runs, rc.kills, "orbs, keys, pinnacle fragments")
		end
		local best = 0
		for _, b in ipairs(R.greaterBestRewards(riftCfg, shown - g.rewards.maxPerRun, shown)) do
			best = best + b.gold
		end
		add("rift", string.format("Greater Rift climb (best tiers %d-%d in one run)", shown - g.rewards.maxPerRun + 1, shown),
			L, best * 3600 / (s + rc.around), rc.kills, "once per tier and season; orbs, fragments")
	end
end

-- ------------------------------------------------------------------ waystones
function M.waystones()
	for _, L in ipairs(levelsFrom(BC.waystone.from)) do
		add("map", "Waystone maps", L, 0, BC.waystone.kills, "gear, atlas points; no gold of their own")
	end
end

-- ------------------------------------------------------------------ the Ember Descent
function M.descent()
	local d = BC.descent
	for _, L in ipairs(levelsFrom(d.from)) do
		local r = DC.reward(descCfg, d.depth, true, L, d.cursePercent)
		local t = descCfg.treasure.gold
		local gold = r.gold + t.base + t.perDepth * floor(d.depth / 2) -- one treasure room about half way
		add("run", "Ember Descent, full clear, every curse", L, gold * 60 / d.minutes, d.kills,
			"orbs, embers, Descent uniques")
	end
end

-- ------------------------------------------------------------------ the Infinity Tower
-- One climb from floor 1 to `floor`, the coins valued as infinitytower_run.lua banks them (COIN_VALUE there): the gold of
-- every floor, the Crystal Coins of the milestone floors paid on every climb, and those the monsters of a solo floor drop
-- (the bosses drop none). The first clears of a season are left out: they pay once.
local COIN_VALUE = {[2148] = 1, [2152] = 100, [2160] = 10000}
dofile("data/scripts/chaos/infinitytower_balance_core.lua")
local TB = ChaosTowerBalanceCore

local function towerFloorGold()
	local f = assert(io.open("data/scripts/chaos/infinitytower_run.lua", "r"))
	local n = f:read("*a"):match("\n\tfloorGold = (%d+),")
	f:close()
	return assert(tonumber(n), "infinitytower_run.lua: cfg.floorGold not found")
end

-- the mean gold in coins one kill of a floor drops; the tiers by the same roll of 1..100 the run uses
function M.towerDropGold(f)
	local mult = 0
	for roll = 1, 100 do
		local tier = TB.tierRoll(towerCfg, f, roll)
		mult = mult + (tier and towerCfg.drops.tierMult[tier] or 1) / 100
	end
	local gold = 0
	for _, d in ipairs(towerCfg.drops.items) do
		if COIN_VALUE[d.id] and f >= (d.from or 1) then
			local top = max(d.min, d.max + floor((d.perFloor or 0) * min(f, towerCfg.maxFloor) + 1e-9))
			gold = gold + min(1, d.chance * mult / 10000) * (d.min + top) / 2 * COIN_VALUE[d.id]
		end
	end
	return gold
end

-- the gold of one climb: floors, milestone coins, dropped coins
function M.towerClimb(top)
	local base, floors, milestone, drops = towerFloorGold(), 0, 0, 0
	for f = 1, top do
		floors = floors + base * min(f, towerCfg.maxFloor)
		for _, it in ipairs(TB.rewardItems(towerCfg.rewards.repeatable, f, towerCfg.maxFloor)) do
			milestone = milestone + (COIN_VALUE[it.id] or 0) * it.count
		end
		local n = TB.count(towerCfg, f, 1)
		if f % towerCfg.bossEvery == 0 then
			n = floor(n / towerCfg.bossHelperDivisor)
		end
		drops = drops + n * M.towerDropGold(f)
	end
	return floors, milestone, drops
end

function M.tower()
	local t = BC.tower
	local floors, coins, drops = M.towerClimb(t.floor)
	add("run", string.format("Infinity Tower, floors 1-%d", t.floor), t.level, (floors + coins + drops) / t.floor * t.floorsPerHour,
		t.kills, "orbs on milestone floors")
end

-- ------------------------------------------------------------------ the Slaughtering Grounds (O1177)
-- A run to wave `waves`, stopped with the whole bag. Its monsters are the tower's of the wave's level, so they carry the
-- tower's gold (one hunt of that level at the tower's pace); the curses raise it, the leader always taking the card with
-- the most loot. Mean over the waves of hunt(level of the wave) x goldMult against hunt(level).
function M.slaughterKills(L, waves, seeds)
	local seed = 7
	local function rng(a, b)
		seed = (seed * 16807) % 2147483647
		local lo, hi = b and a or 1, b or a
		return lo + seed % (hi - lo + 1)
	end
	local sum = 0
	for _ = 1, seeds do
		local taken, loot = {}, 0
		for w = 1, waves do
			sum = sum + M.hunt(min(SK.waveLevel(slCfg, L, w), BC.slaughter.topLevel)) / M.hunt(L) * SK.goldMult(slCfg, loot)
			if SK.isRest(slCfg, w) then
				local best
				for _, c in ipairs(SK.offer(slCfg, w / slCfg.restEvery, rng)) do
					best = (not best or c.loot > best.loot) and c or best
				end
				taken[#taken + 1] = best
				loot = SK.mods(slCfg, taken).loot
			end
		end
	end
	return sum / seeds / waves
end

function M.slaughter()
	local sc = BC.slaughter
	for _, L in ipairs(levelsFrom(max(slCfg.minLevel, BC.levels[1]))) do
		add("run", string.format("Slaughtering Grounds, %d waves, the most loot", sc.waves), L, 0,
			sc.pace * M.slaughterKills(L, sc.waves, sc.seeds), "gear and orbs of the waves; half of it after a fall")
	end
end

-- ------------------------------------------------------------------ the generated dungeons
function M.dungeons()
	local dc = BC.dungeons
	for _, a in ipairs(areaCfg.areas or {}) do
		local d = a.dungeon
		if a.kind == "dungeon" and d and d.chest and a.enabled ~= false then
			local L = d.level
			for diff = 1, #dc.minutes do
				local lv = DD.levels[diff]
				local hours = dc.minutes[diff] / 60
				local kills = dc.monsters / hours / lerp(BC.huntKills, L)
				local share = lerp(BC.coinShare, L)
				kills = kills * (1 + share * lv.gold / 100 + dc.itemShare * lv.loot / 100)
				add("run", string.format("%s, difficulty %d", d.title or a.name, diff), L, DD.chest(d.chest, diff).gold / hours,
					kills, "gear pieces of the boss")
			end
		end
	end
end

-- ------------------------------------------------------------------ the weekly raid
function M.raid()
	local loot = raidCfg.loot
	local gold = 0
	for _, b in ipairs(raidCfg.bosses) do
		gold = gold + (b.final and loot.final.gold or loot.boss.gold)
	end
	for _, L in ipairs(levelsFrom(raidCfg.minLevel)) do
		add("event", "The Ashen Sepulchre (weekly raid)", L, gold * 60 / BC.raid.minutes, BC.raid.kills,
			"orbs, raid marks, raid uniques")
	end
end

-- ------------------------------------------------------------------ the world boss
function M.worldboss()
	local w = Chaos.worldBoss
	local r = w.reward
	local n = BC.party
	for _, L in ipairs(levelsFrom(w.minLevel)) do
		add("event", string.format("World boss, %d players, equal shares", n), L,
			(r.bankGold + r.bankGoldPool / n) * 60 / BC.worldboss.minutes, BC.worldboss.kills, "orbs, gear, uniques, titles")
	end
end

-- ------------------------------------------------------------------ the act bosses of the campaign (O966)

-- the mean coin gold of a monster file's loot: chance / 100000 x the mean count (1..countmax, the engine's roll) x the coin's value
function M.fileCoins(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	local gold = 0
	for attrs in text:gmatch("<item%s([^>]-)/>") do
		local id = tonumber(attrs:match('id="(%d+)"'))
		if COIN_VALUE[id] then
			local count = tonumber(attrs:match('countmax="(%d+)"')) or 1
			local chance = tonumber(attrs:match('chance="(%d+)"')) or 100000
			gold = gold + chance / 100000 * (count + 1) / 2 * COIN_VALUE[id]
		end
	end
	return gold
end

function M.campaign()
	local cc = dofile("data/scripts/chaos/campaign_bosses_config.lua")
	for _, b in ipairs(cc.bosses) do
		local gold = M.fileCoins("data/monster/monsters/chaos/campaign_bosses/" .. b.file) or 0
		add("event", string.format("Act boss %s (act %d), back to back", b.name, b.act), b.level, gold * 60 / BC.campaign.minutes,
			BC.campaign.kills, "orbs, gear, a unique chance by level")
	end
end

-- ------------------------------------------------------------------ invasions
function M.invasion()
	local r = invCfg.rewards
	local iv = BC.invasion
	for _, n in ipairs(iv.defenders) do
		for _, L in ipairs(levelsFrom(BC.levels[1])) do
			add("event", string.format("Invasion, %d defender%s", n, n == 1 and "" or "s"), L,
				L * (r.goldBase + r.goldPool / n) * 60 / iv.minutes, iv.kills, "orbs, a unique chance")
		end
	end
end

-- ------------------------------------------------------------------ bounties and bestiary tasks (on top of a hunt)
function M.bounty()
	local b = BC.bounty
	for i, band in ipairs(bountyCfg.bands) do
		for _, L in ipairs(levelsFrom(max(band.min, 40), band.max)) do
			local kph = lerp(BC.huntKills, L)
			local kills = (band.kills[1] + band.kills[2]) / 2
			local hours = kills / (kph * b.targetShare)
			local hunt = B.reward({band = i, type = "hunt"}, bountyCfg, L).gold
			local task = B.bandGold and B.bandGold(bountyCfg, i, L) or band.reward.gold
			task = task * bestCfg.reward.hunt.goldMult
			add("hunt", string.format("Bounty hunt contract and a bestiary task, band %d-%s", band.min,
				band.max >= 999999 and "" or band.max), L, (hunt + task) / hours, 1, "Orbs of Upheaval, experience")
			-- an elite contract: count x eliteSearch kills of the type (the magic row, 70% of them)
			local e = bountyCfg.elite[1]
			local eHours = (e.count[1] + e.count[2]) / 2 * bountyCfg.eliteSearch[e.tier] / (kph * b.targetShare)
			add("hunt", string.format("Bounty elite contract, band %d-%s", band.min, band.max >= 999999 and "" or band.max), L,
				B.reward({band = i, type = "elite"}, bountyCfg, L).gold / eHours, 1, "Orbs of Upheaval, experience")
			add("hunt", string.format("Bounty boss contract, band %d-%s", band.min, band.max >= 999999 and "" or band.max), L,
				B.reward({band = i, type = "boss"}, bountyCfg, L).gold * 60 / b.bossMinutes, 0.5, "Orbs of Upheaval, experience")
		end
	end
end

-- ------------------------------------------------------------------ Vocation Trials (the repeat rewards, 5 a week)
function M.trials()
	for i, tier in ipairs(Chaos.trials.tiers) do
		for _, L in ipairs(levelsFrom(tier.minLevel)) do
			local o = T.clearOutcome(i, L, i, 0, 0, 1)
			add("event", string.format("Vocation Trial %s, a repeat clear", tier.name), L, o.gold * 60 / BC.trials.minutes,
				BC.trials.kills, "Conquest Tokens (the merged Trial Token), orbs")
		end
	end
end

-- ------------------------------------------------------------------ the guild siege (weekly)
function M.siege()
	for _, L in ipairs(levelsFrom(siegeCfg.minLevel)) do
		add("event", "Guild siege, the winners", L, siegeCfg.reward.winner.bankGold * 60 / BC.siege.minutes, BC.siege.kills,
			"orbs, the title and buff")
	end
end

-- ------------------------------------------------------------------ treasure goblins (while hunting)
function M.goblin()
	local g = gobCfg.loot and gobCfg.loot.gold
	if not g then
		return
	end
	local gc = BC.goblin
	for _, L in ipairs(levelsFrom(BC.levels[1])) do
		local perHour = lerp(BC.huntKills, L) / gobCfg.spawn.oneIn
		local gold = (g.base + g.perLevel * L) * gc.variantGold * gc.rollMean
		add("hunt", "Treasure goblins while hunting", L, gold * perHour, 1, "orbs, gems, rune shards, gear")
	end
end

-- ------------------------------------------------------------------ the Altar of Embers (O874, season mechanic)
-- checked as if it were on (altar_config.lua ships enabled = false): a season hunter lights altars at the kills of a hunt
-- (held by the cooldown) and always takes the richest gold deal; the pack's extra health is left out (it only slows the
-- kills), so the row is the most the altar can pay
function M.altar()
	local ac = BC.altar
	for _, L in ipairs(levelsFrom(max(altarCfg.spawn.minLevel, BC.levels[1]))) do
		local perHour = AK.altarsPerHour(altarCfg, lerp(BC.huntKills, L))
		local gold = M.hunt(L) * AK.maxGoldMinutes(altarCfg) / 60
		add("hunt", "Altar of Embers while hunting (season), richest gold deal", L, gold * perHour, ac.kills,
			"a Rare item or an orb roll instead; no chase drop")
	end
end

-- ------------------------------------------------------------------ the Ashen Rite (O922)
-- checked as if it were on (ashrite_config.lua ships enabled = false): a hunter leaves circles at the kills of a hunt
-- (held by the cooldown), stokes every ring, slays the Ashborn and seals: every ring's burst and the seal (the most a rite
-- pays). Its waves are hunt monsters with their own corpse gold, a little denser than the hunt (kills of the input). The
-- season row is a season character whose season names the rite (season.oneIn)
function M.ashrite()
	local rc = BC.ashrite
	for _, L in ipairs(levelsFrom(max(riteCfg.spawn.minLevel, BC.levels[1]))) do
		local gold = M.hunt(L) * RK.maxGoldMinutes(riteCfg) / 60
		local perHour = RK.ritesPerHour(riteCfg, lerp(BC.huntKills, L))
		add("hunt", "Ashen Rite while hunting, every ring sealed", L, gold * perHour, rc.kills,
			"essences, orbs, the Orb of Fate at times; no chase drop")
		local perSeason = RK.ritesPerHour(riteCfg, lerp(BC.huntKills, L), riteCfg.season.oneIn)
		add("hunt", "Ashen Rite while hunting (season of the rite)", L, gold * perSeason, rc.kills,
			"the same, more often")
	end
end

-- ------------------------------------------------------------------ the Wandering Paths (O964)
-- a path of the guide (wandering_paths_core.lua P.goldRow): the plain roll, and every gold option bought by a party of
-- `party` (the leader's price shared: the most gold a character takes from a path)
function M.wanderingPaths()
	local wc = BC.wanderingPaths
	local all = 0
	for _, k in ipairs(WP.OPTIONS) do
		all = all + wpCfg.options[k].bit
	end
	for _, L in ipairs(levelsFrom(max(wpCfg.minLevel, BC.levels[1]))) do
		local base = {level = L, hunt = M.hunt, coin = lerp(BC.coinShare, L), around = wc.around, share = wc.share,
			goblin = (gobCfg.loot.gold.base + gobCfg.loot.gold.perLevel * L) * BC.goblin.variantGold * BC.goblin.rollMean,
			coffer = WP.cofferGold(wpCfg, HUNT, L)}
		base.e = WP.expect(wpCfg, L, 0, wc.seeds)
		local r = WP.goldRow(base)
		add("hunt", "Wandering Path, plain roll", L, r.own, r.kills, "experience, rarity; the goblin's and coffer's loot")
		base.e = WP.expect(wpCfg, L, all, wc.seeds)
		base.price, base.party = 0, BC.party
		for _, k in ipairs(WP.OPTIONS) do
			base.price = base.price + WP.price(wpCfg, HUNT, k, L)
		end
		r = WP.goldRow(base)
		-- the options cost more than the boons give back (a sink): the net own gold is then below zero,
		-- and the row counts it as none (wandering_paths_model.py holds the net)
		add("hunt", "Wandering Path, every gold option (party of 5)", L, max(0, r.own), r.kills,
			"the same, harder; own gold net of the options' price")
	end
end

-- ------------------------------------------------------------------ scheduled mini-events (O829)
-- a solo player at rank 1 with the whole score (and the first champion slain): minievents_core.lua M.gold at the
-- player's level, over the event's minutes
function M.minievents()
	local mc = BC.minievents
	local order = {"emberrush", "champion", "gathering", "ffa", "survival", "safetiles", "firerain"}
	for _, kind in ipairs(order) do
		local k = miniCfg.kinds[kind]
		if k and k.reward ~= false then
			-- an arena game alone (O1349) ends when the player is out: the worst rate is out right at the full gold
			local minutes = k.arena and (miniCfg.openSeconds + AR.secondsTo(k.arena, k.fullRounds)) / 60 or k.minutes
			for _, L in ipairs(levelsFrom(MC.minLevel(miniCfg, kind))) do
				local gold = MC.gold(miniCfg, kind, L, 1, 1, true, HUNT)
				add("event", string.format("Mini-event %s, solo rank 1", k.name), L, gold * 60 / minutes,
					mc.kills[kind] or 0, "orbs by band, season pass XP; 3 a day")
			end
		end
	end
end

-- ------------------------------------------------------------------ the Christmas event (O795, in its window only)
local xmasCfg = dofile("data/scripts/chaos/xmas_event_config.lua")
dofile("data/scripts/chaos/xmas_decor_core.lua")
dofile("data/scripts/chaos/xmas_event_core.lua")
local XE = ChaosXmasEventCore
local XMAS_FILES = {
	["Tinsel Wraith"] = "data/monster/monsters/chaos/xmas/tinsel_wraith.xml",
	["Peppermint Sprite"] = "data/monster/monsters/chaos/xmas/peppermint_sprite.xml",
	["Yuletide Marauder"] = "data/monster/monsters/chaos/xmas/yuletide_marauder.xml"
}
M.XMAS_FILES = XMAS_FILES

-- the expected coin gold of one kill of a monster file: gold coins 1, platinum 100, crystal 10000; a count rolls 1..countmax
function M.coinGold(path)
	local f = assert(io.open(path, "r"))
	local text = f:read("*a")
	f:close()
	local worth = {[2148] = 1, [2152] = 100, [2160] = 10000}
	local sum = 0
	for tag in text:gmatch("<item [^>]*>") do
		local id = tonumber(tag:match('id="(%d+)"'))
		local chance = tonumber(tag:match('chance="(%d+)"')) or 0
		local cmax = tonumber(tag:match('countmax="(%d+)"')) or 1
		if worth[id] then
			sum = sum + worth[id] * (cmax + 1) / 2 * chance / 100000
		end
	end
	return sum
end

function M.xmas()
	local xc = BC.xmas
	for _, L in ipairs(levelsFrom(xmasCfg.gift.minLevel)) do
		add("event", "Christmas gift (daily)", L, XE.giftGold(xmasCfg, L, HUNT) * 60 / xc.claimMinutes, 0,
			"tokens, cheap orbs, now and then a decoration")
	end
	for _, m in ipairs(xmasCfg.monsters) do
		local coins = M.coinGold(XMAS_FILES[m.name])
		for _, L in ipairs(levelsFrom(m.from, m.to)) do
			local kills = lerp(BC.huntKills, L)
			local replaced = lerp(BC.coinShare, L) * M.hunt(L) / kills
			add("hunt", "Christmas monsters while hunting (" .. m.name .. ")", L,
				max(0, coins - replaced) * kills / xmasCfg.spawn.oneIn, 1, "christmas tokens, decorations")
		end
	end
end

-- ------------------------------------------------------------------ the Ember Carnival (O923, in its window only)
-- the parade gift is bank gold, carnaval_core.lua K.giftGold (goldHours x the curve), once a day a character; claimMinutes
-- is the time a parade takes (walk to a temple, the warning, the whole route at the column's pace). The revelers are
-- the hunt's own monsters recoloured, so their corpse gold is the hunt's (kills 1); their confete turns into bank gold
-- at the end of the window (K.expiryGold), the most when none is spent: confete an hour x the rate
local carnCfg = dofile("data/scripts/chaos/carnaval_config.lua")
dofile("data/scripts/chaos/carnaval_core.lua")
local CK = ChaosCarnavalCore

function M.carnaval()
	local cc = BC.carnaval
	for _, L in ipairs(levelsFrom(max(carnCfg.parade.minLevel, BC.levels[1]))) do
		add("event", "Ember Carnival parade gift (daily)", L, CK.giftGold(carnCfg, L, HUNT) * 60 / cc.claimMinutes, 0,
			"confete, an Orb of Awakening")
	end
	local mean = (carnCfg.confete.count[1] + carnCfg.confete.count[2]) / 2
	for _, L in ipairs(levelsFrom(max(carnCfg.spawn.minLevel, BC.levels[1]))) do
		local confete = lerp(BC.huntKills, L) / carnCfg.spawn.oneIn * mean
		add("hunt", "Ember Carnival revelers while hunting (confete to gold at the end)", L,
			CK.expiryGold(carnCfg, confete, L, HUNT), cc.kills, "confete for masks, fireworks and orbs")
	end
end

-- ------------------------------------------------------------------ Ember Easter (O924, in its window only)
local easterCfg = dofile("data/scripts/chaos/easter_event_config.lua")
dofile("data/scripts/chaos/easter_event_core.lua")
local EE = ChaosEasterEventCore
M.EASTER_BOSS = "data/monster/monsters/chaos/easter/ancestral_egg.xml"

function M.easter()
	local ec = BC.easter
	for _, L in ipairs(levelsFrom(easterCfg.hunt.minLevel)) do
		add("event", "Ember Easter hidden egg (first finder)", L, EE.giftGold(easterCfg, L, HUNT) * 60 / ec.findMinutes, 0,
			"ember eggs, now and then an Orb of Awakening; 3 a day")
	end
	local coins = M.coinGold(M.EASTER_BOSS)
	for _, b in ipairs(easterCfg.boss.bands) do
		add("event", "Ember Easter Ancestral Egg", b.level, coins * 60 / ec.bossMinutes, 0,
			"bonus eggs, cheap orbs; once a day")
	end
	for _, L in ipairs(levelsFrom(easterCfg.drop.minLevel)) do
		local eggs = lerp(BC.huntKills, L) * EE.dropChance(easterCfg, L) / 100
		add("hunt", "Ember Easter eggs while hunting, turned into gold after the window", L,
			EE.leftoverGold(easterCfg, eggs, L, HUNT), 1, "or traded at Ovidia for cosmetics and orbs")
	end
end

-- ------------------------------------------------------------------ the Cinders Anniversary (O925, in its week only)
local annivCfg = dofile("data/scripts/chaos/aniversario_config.lua")
dofile("data/scripts/chaos/aniversario_core.lua")
local AV = ChaosAniversarioCore
M.annivCfg = annivCfg

function M.aniversario()
	local ac = BC.aniversario
	local g = annivCfg.gift
	for _, L in ipairs(levelsFrom(g.minLevel)) do
		-- the gift pays candle tokens and orbs; the tokens left when the week shuts are bank gold (tokenGoldMinutes each)
		add("event", "Anniversary gift (daily, tokens as gold)", L,
			AV.tokenGold(annivCfg, g.tokens, L, HUNT) * 60 / ac.claimMinutes, 0, "orbs, the year's candle")
		add("event", "Anniversary day gift (tokens as gold)", L,
			AV.tokenGold(annivCfg, g.big.tokens, L, HUNT) * 60 / ac.claimMinutes, 0, "more orbs")
		add("hunt", "Hunting in the anniversary week (loot x" .. annivCfg.buff.loot .. ")", L, 0, annivCfg.buff.loot,
			"experience x" .. annivCfg.buff.xp)
	end
	local w = Chaos.worldBoss
	local r = w.reward
	local n = BC.party
	local b = annivCfg.boss
	for _, L in ipairs(levelsFrom(w.minLevel)) do
		local bank = (r.bankGold + r.bankGoldPool / n) * (b.goldMult or 1)
		add("event", string.format("Anniversary boss, %d players, equal shares", n), L,
			(bank + AV.tokenGold(annivCfg, b.tokens, L, HUNT)) * 60 / ac.bossMinutes, BC.worldboss.kills,
			"orbs x" .. b.rewardMult .. ", gear, uniques, title")
	end
end

-- ------------------------------------------------------------------ the reward wall (O929, the daily login reward)
local dailyCfg = dofile("data/scripts/chaos/daily_config.lua")
dofile("data/scripts/chaos/daily_core.lua")
local DLY = ChaosDailyCore
function M.daily()
	local dc = BC.daily
	-- the best day of the wall is day 7; every day pays less (tests/daily_test.lua holds the order)
	for _, L in ipairs(levelsFrom(8)) do
		add("event", "Reward wall day 7 (daily)", L, DLY.wallGold(dailyCfg, 7, L, HUNT) * 60 / dc.claimMinutes, 0,
			"orbs, a day 7 bonus orb, 10 earned Chaos Coins; once a day per account")
	end
end

-- ------------------------------------------------------------------ one-off quest gold (O1038)
-- the spell quests pay goldPerLevel x the level once per quest; the level is capped at the top of the quest's band
function M.oneOffs()
	local sq = dofile("data/scripts/chaos/spellquest_config.lua")
	local out = {}
	for n, q in ipairs(sq.quests) do
		local cap = sq.reward.levelCap and sq.reward.levelCap[n] or BC.levels[#BC.levels]
		local gold = cap * sq.reward.goldPerLevel
		out[#out + 1] = {name = string.format("Spell quest %d (once), at its level cap %d", n, cap), level = cap, gold = gold,
			hours = gold / M.hunt(cap)}
	end
	return out
end

-- ------------------------------------------------------------------ the caravans (O1353)
function M.caravan()
	local c = caravanCfg
	local best = c.sizes[1]
	for _, s in ipairs(c.sizes) do
		best = s.share > best.share and s or best
	end
	local a = c.ambush
	local perHour = (a.monsters[1] + a.monsters[2]) / 2 * 3600 / ((a.every[1] + a.every[2]) / 2)
	for _, L in ipairs(BC.levels) do
		add("caravan", "Caravan, the largest cargo at the fastest paid pace", L, CVK.curve(HUNT, L) * best.share / c.minShare,
			perHour / lerp(BC.huntKills, L), "a little reputation")
		rows[#rows].most = BC.caravan.most
	end
end

function M.build()
	rows = {}
	M.rifts()
	M.bargains()
	M.loops()
	M.greater()
	M.waystones()
	M.descent()
	M.tower()
	M.slaughter()
	M.dungeons()
	M.raid()
	M.worldboss()
	M.campaign()
	M.invasion()
	M.bounty()
	M.trials()
	M.siege()
	M.goblin()
	M.altar()
	M.ashrite()
	M.wanderingPaths()
	M.minievents()
	M.xmas()
	M.carnaval()
	M.easter()
	M.aniversario()
	M.daily()
	M.caravan()
	return rows
end

local function fmt(n)
	local s = string.format("%d", floor(n + 0.5))
	local out = s:reverse():gsub("(%d%d%d)", "%1,"):reverse()
	return (out:gsub("^,", ""))
end
M.fmt = fmt

function M.main(args)
	local check = false
	for _, a in ipairs(args) do
		if a == "--check" then
			check = true
		end
	end
	M.build()
	local bad = {}
	if not check then
		print("| Faucet | Level | Own gold / h | Kills (x hunt) | Hunt curve / h | Total / curve | Pays besides |")
		print("|---|---|---|---|---|---|---|")
	end
	for _, r in ipairs(rows) do
		if not check then
			print(string.format("| %s | %d | %s | %.2f | %s | %.2f%s | %s |", r.name, r.level, fmt(r.own), r.kills, fmt(r.hunt),
				r.ratio, r.ratio > BC.limit + 1e-9 and " OVER" or (r.ratio < BC.low and " low" or ""), r.note))
		end
		if r.ratio > (r.most or BC.limit) + 1e-9 then
			bad[#bad + 1] = string.format("%s at level %d: %.2f x the curve (own %s an hour, kills %.2f)", r.name, r.level,
				r.ratio, fmt(r.own), r.kills)
		end
	end
	for _, o in ipairs(M.oneOffs()) do
		local over = o.hours > BC.oneOff.maxHours + 1e-9
		if not check then
			print(string.format("| %s | %d | %s once | - | %s | %.2f h%s | the spell |", o.name, o.level, fmt(o.gold), fmt(M.hunt(o.level)),
				o.hours, over and " OVER" or ""))
		end
		if over then
			bad[#bad + 1] = string.format("%s: %s gold once, %.2f hours of the curve (limit %.1f)", o.name, fmt(o.gold), o.hours,
				BC.oneOff.maxHours)
		end
	end
	if check then
		for _, b in ipairs(bad) do
			print("FAIL " .. b)
		end
		print(string.format("gold faucets: %d rows, %d above %.2f x the curve", #rows, #bad, BC.limit))
		return #bad == 0 and 0 or 1
	end
	return 0
end

if ChaosGoldFaucetsLib then
	return M
end
os.exit(M.main(arg or {}))
