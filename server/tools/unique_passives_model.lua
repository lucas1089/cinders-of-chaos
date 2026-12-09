-- Expected power gain of the unique item passives (O278; server/README.md "Unique passives").
-- usage (from server/): luajit tools/unique_passives_model.lua [--check] [--list]
--   no flag   the table: per class line and level band the average gain of one passive and of the best five together
--   --list    every passive with its gain on each line it works for
--   --check   fails when a passive is weaker than model.minGain or stronger than model.maxGain on a line it works for,
--             or the best five of a line in a band are outside bestFiveMin..bestFiveMax (limits: unique_passives_config.lua)
-- The gain is damage dealt x survivability (1 = no change) in a typical hunt. The assumptions below are the model's, not
-- measurements: every one is a number to change when a measurement says otherwise.
dofile("data/scripts/chaos/unique_passives_config.lua")
dofile("data/scripts/chaos/unique_passives_text.lua")
dofile("data/scripts/chaos/unique_passives_core.lua")
local C, CFG = ChaosUniquePassivesCore, ChaosUniquePassivesConfig

local A = {
	killsPerSec = 0.4, hitsPerSec = 1.2, critChance = 0.2, nearbyMonsters = 3, healShare = 0.25,
	hurtPerSec = 0.6, -- hard hits taken per second
	lowLifeTime = 0.12, highLifeTime = 0.45, fullManaTime = 0.45, emptyManaTime = 0.15,
	hitAbove90 = 0.35, hitBelow25 = 0.15, hitBelow30 = 0.2,
	chain = 8, -- hits in a row on one target
	spreadKills = 0.4, spreadTargets = 2.2, dotTickShare = 0.04, -- a tick of yours: 4% of a monster
	dotShare = 0.12, spikeShare = 0.12, healWeight = 8,
	-- O873 item 5: the share of the damage of an element build (Forms SHIFT to it, element cards, its own spells) that is of its
	-- element: the attune uniques are worn by a build that commits to the element
	attuneShare = 0.65,
	-- the share of a class line's damage by origin
	origin = {
		warrior = {melee = 0.85, ranged = 0, spell = 0.15}, ranger = {melee = 0, ranged = 0.9, spell = 0.1},
		mystic = {melee = 0, ranged = 0, spell = 1}, thief = {melee = 0.6, ranged = 0.3, spell = 0.1},
		monk = {melee = 0.7, ranged = 0, spell = 0.3}, necromancer = {melee = 0, ranged = 0, spell = 1},
		templar = {melee = 0.5, ranged = 0, spell = 0.5},
	},
	physical = {warrior = 0.9, ranger = 0.9, mystic = 0.1, thief = 0.9, monk = 0.9, necromancer = 0.1, templar = 0.6},
	stat = function(stat, level)
		return ({maxMana = level * 8, maxHealth = level * 15, magicLevel = level * 0.5, speed = 220 + level * 2,
			shield = level * 0.5, level = level})[stat] or 0
	end,
}

-- O875: the assumptions of the rule families (story_items_core.lua), model numbers like the ones above
local R = {
	healPerSec = 1.5, -- health healed on you a second in a fight, per level (maximum health about 15 x level)
	onFrost = 0.3, -- the share of the monsters near you that stand on your frost
	slowWorth = 0.6, -- what a slow of 100% on every monster is worth in survival
	minionDeaths = 0.05, minionHealth = 6, -- minion deaths a second, a minion's maximum health per level
	leech = 0.02, manaWorth = 12, -- the share of the damage a typical caster leeches, what the mana is worth as damage
	overkill = 0.10, -- the share of your damage that is overkill on dying monsters
	monsterHealth = 10, -- a hunt monster's maximum health per level (4 x level damage a second, 0.4 kills a second)
	deathWorth = 0.25, -- a death avoided once a minute, in survival
	overhealPerSec = 0.05, -- healing beyond full a second, as a share of the maximum health
	delayWorth = 0.35, -- a hit taken over time instead of at once: the healing catches up
	partyLoad = 0.25, -- the party damage that reaches you, as a share of your own
	fireShare = {warrior = 0.1, ranger = 0.4, mystic = 0.5, thief = 0.1, monk = 0.1, necromancer = 0.2, templar = 0.4},
}

-- the item's own critical chance (percent) from its spec: a crit rule item brings crit chance of its own
for i, n in ipairs({"ATTACK", "DEFENSE", "EXTRADEFENSE", "ARMOR", "HITCHANCE", "SHOOTRANGE"}) do
	_G["ITEM_ATTRIBUTE_" .. n] = i
end
dofile("data/lib/chaos_unique_specs.lua")
local function ownCrit(id)
	local sp = ChaosUniqueSpecs[id]
	return sp and sp.custom and sp.custom.rarity_criticalHitChance or 0
end

local function clamp(x, lo, hi)
	return math.max(lo, math.min(hi, x))
end

-- O473 (2026-11-10): the "more damage" part of a passive of the families lowlife, overflow, opener, focus, statscale, crowd, stacks and
-- mark is raw percent of the one additive damage pool: each passive at most EACH, all together at most POOLCAP
-- (damage_pool_config.lua sources.uniques). gain() returns the multiplicative part d (the prices, critrule, convert), the survival
-- part s and the expected raw percent of the pool part (as a fraction); one passive alone is d x (1 + pool) x s.
local POOL = dofile("data/scripts/chaos/damage_pool_config.lua").sources.uniques
local EACH, POOLCAP = POOL.each, POOL.cap
local function pb(x)
	return math.min(x, EACH)
end

-- (dealt multiplier, survive multiplier) of one passive for a class line at a level
local function gain(e, line, level)
	local o = A.origin[line]
	local crit = A.critChance + ownCrit(e.id) / 100
	local f = e.family
	local d, s, pool = 1, 1, 0
	if f == "attune" then
		local q = A.attuneShare
		d = 1 - (1 - q) * e.other / 100
		pool = q * pb(e.bonus) / 100
	elseif f == "convert" then
		local pf = A.physical[line]
		d = 1 + pf * e.share / 100 * e.bonus / 100 - (1 - pf) * e.other / 100 * 0.5
	elseif f == "lowlife" then
		d = 1 - A.highLifeTime * e.malus / 100
		pool = A.lowLifeTime * pb(e.bonus) / 100
	elseif f == "overflow" then
		d = 1 - A.emptyManaTime * e.malus / 100
		pool = A.fullManaTime * pb(e.bonus) / 100
	elseif f == "opener" then
		local up = e.side == "above" and A.hitAbove90 or 0.3
		local down = e.side == "above" and A.hitBelow25 or 0.35
		d = 1 - down * e.malus / 100
		pool = up * pb(e.bonus) / 100
	elseif f == "focus" then
		local sum, psum = 0, 0
		for i = 1, A.chain do
			if i == 1 then
				sum = sum + (1 - e.first / 100)
			else
				sum = sum + 1
				psum = psum + pb(math.min(e.max, i - 1) * e.perStack) / 100
			end
		end
		d = sum / A.chain
		pool = psum / A.chain
	elseif f == "statscale" then
		local share = e.origin == "any" and 1 or (o[e.origin] or 0)
		local pct = math.min(e.cap, math.floor(math.max(0, A.stat(e.stat, level) - e.from) / e.per) * e.bonusPer)
		pool = share * pb(pct) / 100
	elseif f == "critrule" then
		d = 1 + crit * e.crit / 100 - (1 - crit) * e.plain / 100
		s = 1 + A.hitsPerSec * crit * (e.heal / 100) * 0.3 * A.healWeight / 10
	elseif f == "crowd" then
		if e.mode == "pack" then
			d = 1 - 0.2 * e.alone / 100
			pool = 0.8 * pb(math.min(e.max, A.nearbyMonsters) * e.per) / 100
		else
			d = 1 - 0.35 * e.malus / 100
			pool = 0.25 * pb(e.bonus) / 100
		end
	elseif f == "extra" then
		local share = e.origin == "any" and 1 or (o[e.origin] or 0)
		local frac = math.min(1, 1000 / e.icdMs)
		d = 1 + share * frac * e.pct / 100 * math.min(e.targets, 1.3) * 0.7 - e.costPct * frac * 0.003
	elseif f == "ward" then
		s = 1 + 2 * math.min(e.cap / 100, e.onHit / 100 * 0.6 + e.onKill / 100 * A.killsPerSec * 3)
		s = s * (1 - e.healLess / 100 * A.healShare)
		s = s * (1 + e.reflect / 100 * 0.02)
	elseif f == "spread" then
		d = 1 + A.spreadKills * math.min(e.targets, A.spreadTargets) * A.dotTickShare * e.share / 100 * e.ticks
		d = d * (1 - e.dealtLess / 100 * 0.8)
	elseif f == "stacks" then
		local rate = e.trigger == "kill" and A.killsPerSec or A.hitsPerSec * crit
		local avg = math.min(e.max, e.windowMs / 1000 * rate)
		pool = pb(avg * e.perStack) / 100
		s = 1 / (1 + avg * e.takenPerStack / 100)
	elseif f == "feast" then
		local perSec = math.min(e.capPerSec, A.killsPerSec * e.onKill)
		s = (e.res == "health" and 1 + perSec / 100 * A.healWeight or 1 + perSec / 100 * 2) * (1 - e.healLess / 100 * A.healShare)
	elseif f == "hitcap" then
		s = (1 + math.max(0, 50 - e.cap) / 100 * 0.45) * (1 - e.healLess / 100 * A.healShare)
	elseif f == "immunity" then
		s = 1 + A.dotShare - e.more / 100 * A.dotShare * 1.3
	elseif f == "riposte" then
		local perSec = math.min(1000 / e.icdMs, A.hurtPerSec)
		local dmg = math.min(e.pct / 100 * 0.9 * level, e.capBase + e.capPerLevel * level)
		d = 1 + perSec * dmg * 1.3 / (level * 4)
	elseif f == "panic" then
		s = 1 + (e.reduce / 100) * (e.ms / e.icdMs) * 6 - (e.ms / e.icdMs) * 1.5 * A.healShare
	elseif f == "manashield" then
		s = 1 + e.share / 100 * 0.8
		d = 1 - e.dealtLess / 100 * 0.8
	elseif f == "mend" then
		local perSec = e.heal / (e.tickMs / 1000)
		s = (1 + math.min(CFG.mendMaxPct, perSec) / 100 * A.healWeight * 1.4) * (1 - e.healLess / 100 * A.healShare)
	elseif f == "mark" then
		local frac = math.min(1, e.max / 2.5)
		d = 1 - (1 - frac) * e.unmarked / 100
		pool = frac * pb(e.bonus) / 100
	elseif f == "nova" then
		local rate = e.on == "kill" and A.killsPerSec or (e.on == "crit" and A.hitsPerSec * crit or A.hurtPerSec)
		local ev = math.min(1000 / e.icdMs, rate)
		local dmg = e.base + e.perLevel * level
		d = 1 + ev * dmg * math.min(e.targets, A.nearbyMonsters) / (level * 4) - e.selfCost * ev * 0.003
	elseif f == "minionPact" then
		d = 0.55 * (1 + e.hit / 100) + 0.45 * (1 - e.own / 100)
		s = 1 + 0.55 * e.health / 100 * 0.3
	-- O875 "Items with story": the rule families (assumptions in R below; story_items_core.lua holds the rules)
	elseif f == "healburn" then
		local rate = math.min(1, 1000 / e.icdMs)
		local dmg = math.min(R.healPerSec * level / rate * e.share / 100, e.capBase + e.capPerLevel * level)
		d = 1 + rate * dmg * math.min(e.targets, A.nearbyMonsters) / (level * 4)
		s = 1 - (e.healLess or 0) / 100 * A.healShare
	elseif f == "frosttrail" then
		d = 1 + A.nearbyMonsters * R.onFrost * (e.base + e.perLevel * level) * (1000 / e.tickMs) / (level * 4)
		s = 1 + e.slow / 100 * R.slowWorth * R.onFrost * 2
	elseif f == "minionburst" then
		local rate = math.min(R.minionDeaths, 1000 / e.icdMs)
		local dmg = math.min(e.pct / 100 * R.minionHealth * level, e.capBase + e.capPerLevel * level)
		d = 1 + rate * dmg * math.min(e.targets, A.nearbyMonsters) / (level * 4)
	elseif f == "leechswap" then
		d = 1 + R.leech * e.ratio / 100 * R.manaWorth
		s = 1 - R.leech * A.healWeight * 0.5
	elseif f == "overkill" then
		local cap = (e.capBase + e.capPerLevel * level) / (level * 4)
		d = 1 + math.min(R.overkill * e.share / 100, cap * A.killsPerSec)
	elseif f == "echo" then
		local share = e.origin == "any" and 1 or (o[e.origin] or 0)
		d = 1 + share * e.pct / 100 / e.every
	elseif f == "corpseblast" then
		local rate = math.min(A.killsPerSec, 1000 / e.icdMs)
		local dmg = math.min(e.pct / 100 * R.monsterHealth * level, e.capBase + e.capPerLevel * level)
		d = 1 + rate * dmg * math.min(e.targets, A.nearbyMonsters) / (level * 4)
	elseif f == "deathward" then
		s = 1 + R.deathWorth * 60000 / e.icdMs
	elseif f == "overheal" then
		s = 1 + math.min(e.cap / 100, R.overhealPerSec * e.share / 100 * 3) * 2 * 0.5
	elseif f == "delay" then
		s = 1 + e.share / 100 * R.delayWorth
	elseif f == "sharepain" then
		s = 1 / (1 - e.selfLess / 100) * (1 - e.share / 100 * R.partyLoad)
	elseif f == "chillfire" then
		s = 1 + e.slow / 100 * R.slowWorth * R.fireShare[line]
		d = 1 + e.slow / 100 * 0.1 * R.fireShare[line]
	end
	if e.takenMore then
		s = s / (1 + e.takenMore / 100)
	end
	return d, s, pool
end

local function totalGain(e, line, level)
	local d, s, pool = gain(e, line, level)
	return d * (1 + pool) * s
end

local mode = arg and arg[1]

local ids = {}
for id in pairs(CFG.passives) do
	if id < 900000 then
		ids[#ids + 1] = id
	end
end
table.sort(ids, function(a, b)
	local x, y = CFG.passives[a], CFG.passives[b]
	if x.lv ~= y.lv then
		return x.lv < y.lv
	end
	return a < b
end)

-- --tune: the knobs that bring a passive into the target range; prints "id key value" lines (a maintenance aid: the
-- numbers go into the entry of unique_passives_config.lua by hand or with the script that applies them)
local KNOB = {
	convert = {"bonus", 1, 80}, critrule = {"crit", 1, 100}, crowd = {"per", 1, 12}, extra = {"pct", 1, 90},
	feast = {"onKill", 1, 8}, focus = {"perStack", 1, 12}, hitcap = {"cap", -1, 15}, immunity = {"more", -1, 0},
	lowlife = {"bonus", 1, 100}, manashield = {"share", 1, 50}, mark = {"bonus", 1, 60}, mend = {"heal", 1, 3},
	minionPact = {"hit", 1, 70}, nova = {"base", 1, 500}, opener = {"bonus", 1, 120}, overflow = {"bonus", 1, 80},
	panic = {"reduce", 1, 60}, riposte = {"pct", 1, 130}, spread = {"share", 1, 100}, stacks = {"perStack", 1, 12},
	statscale = {"bonusPer", 1, 3}, ward = {"onHit", 1, 15},
}
local function range(e)
	local lo, hi = 9, 0
	for _, line in ipairs(CFG.lineOrder) do
		if C.worksFor(CFG, e, line) then
			local g = totalGain(e, line, math.max(e.lv, 20))
			lo, hi = math.min(lo, g), math.max(hi, g)
		end
	end
	return lo, hi
end
-- --reprice (O473): for every passive under model.minGain on a line it works for, the largest whole-percent price (the "less" part) that
-- brings it to minGain on every such line, tried field by field (the family's own price, then dealtLess, healLess, takenMore, then
-- the other prices). A price that reaches 0 and still falls short goes on to the next field. Prints
-- "id name family field old new gainBefore gainAfter" lines (worst line); a bonus is never raised.
local PRICE_FIELDS = {
	lowlife = {"malus"}, overflow = {"malus"}, opener = {"malus"}, focus = {"first"}, mark = {"unmarked"}, stacks = {"takenPerStack"},
	crowd = {"alone", "malus"}, convert = {"other"}, critrule = {"plain"}, minionPact = {"own"},
}
local COMMON_PRICES = {"dealtLess", "healLess", "takenMore"}
local function worst(e)
	local w, wl = 99, nil
	for _, line in ipairs(CFG.lineOrder) do
		if C.worksFor(CFG, e, line) then
			local g = totalGain(e, line, math.max(e.lv, 20))
			if g < w then w, wl = g, line end
		end
	end
	return w, wl
end
if mode == "--reprice" then
	for _, id in ipairs(ids) do
		local e = C.entry(CFG, id)
		local before = worst(e)
		if before < CFG.model.minGain then
			local fields = {}
			for _, f in ipairs(PRICE_FIELDS[e.family] or {}) do
				if not (e.family == "crowd" and ((e.mode == "pack") ~= (f == "alone"))) then fields[#fields + 1] = f end
			end
			for _, f in ipairs(COMMON_PRICES) do fields[#fields + 1] = f end
			for _, f in ipairs(fields) do
				local old = e[f]
				if old and old > 0 and worst(e) < CFG.model.minGain then
					local v = math.floor(old)
					if v == old then v = v - 1 end
					while v > 0 do
						e[f] = v
						if worst(e) >= CFG.model.minGain then break end
						v = v - 1
					end
					if v <= 0 then e[f] = 0 end
					print(string.format("%d\t%s\t%s\t%s\t%s\t%s\t%.3f\t%.3f", id, e.name, e.family, f, tostring(old), tostring(e[f]), before, (worst(e))))
				end
			end
		end
	end
	os.exit(0)
end
if mode == "--tune" then
	local LOW, HIGH = 1.08, 1.45
	for _, id in ipairs(ids) do
		local raw = CFG.passives[id]
		local e = C.entry(CFG, id)
		local k = KNOB[e.family]
		if e.family == "crowd" and e.mode == "duel" then
			k = {"bonus", 1, 70}
		end
		local lo, hi = range(e)
		if k and (lo < LOW or hi > HIGH) then
			local key, dir, limit = k[1], k[2], k[3]
			local steps = 0
			local up = lo < LOW and hi <= HIGH
			while steps < 60 do
				local v = e[key]
				local nv
				if (up and dir > 0) or (not up and dir < 0) then
					nv = v * 1.1 + (v < 10 and 0.1 or 0)
				else
					nv = v / 1.1 - (v < 10 and 0.1 or 0)
				end
				nv = nv >= 10 and math.floor(nv + 0.5) or math.floor(nv * 10 + 0.5) / 10
				if nv == v or (dir > 0 and up and nv > limit) or (dir > 0 and not up and nv < 1) or (dir < 0 and up and nv < limit) then
					break
				end
				e[key] = nv
				lo, hi = range(e)
				steps = steps + 1
				if up and lo >= LOW or (not up and hi <= HIGH) then
					break
				end
				if up and hi > HIGH then
					break
				end
			end
			local relief
			while up and lo < LOW and (e.healLess or 0) > 10 do
				e.healLess = e.healLess - 5
				relief = e.healLess
				lo, hi = range(e)
			end
			if raw[key] ~= e[key] then
				print(id, key, e[key], string.format("%.2f-%.2f", lo, hi))
			end
			if relief then
				print(id, "healLess", relief, string.format("%.2f-%.2f", lo, hi))
			end
		end
	end
	os.exit(0)
end
local errors = {}
local function problem(m)
	errors[#errors + 1] = m
end

if mode == "--list" then
	for _, id in ipairs(ids) do
		local e = C.entry(CFG, id)
		local row = {}
		for _, line in ipairs(CFG.lineOrder) do
			if C.worksFor(CFG, e, line) then
				row[#row + 1] = string.format("%s %.2f", line:sub(1, 3), totalGain(e, line, e.lv))
			end
		end
		print(string.format("%-6d lv%-5d %-9s %-26s %s", id, e.lv, e.family, e.name, table.concat(row, "  ")))
	end
end

-- per passive, on the lines it works for (judged at the level it can be worn at)
for _, id in ipairs(ids) do
	local e = C.entry(CFG, id)
	for _, line in ipairs(CFG.lineOrder) do
		if C.worksFor(CFG, e, line) then
			local g = totalGain(e, line, math.max(e.lv, 20))
			local floor = CFG.model.minGain
			for _, bid in ipairs(CFG.model.bonusBound or {}) do
				if bid == id then
					floor = CFG.model.bonusBoundMin
				end
			end
			if g < floor or g > CFG.model.maxGain then
				problem(string.format("%d %s (%s, %s): gain %.3f outside %.2f-%.2f", id, e.name, e.family, line, g,
					floor, CFG.model.maxGain))
			end
		end
	end
end

-- per line and band: the average passive and the best five (one per family) together
print(string.format("%-12s %-12s %5s %9s %9s", "class line", "level band", "n", "average", "best five"))
for _, line in ipairs(CFG.lineOrder) do
	for _, band in ipairs(CFG.model.bands) do
		local list = {}
		for _, id in ipairs(ids) do
			local e = C.entry(CFG, id)
			if e.lv >= band[1] and e.lv <= band[2] and C.worksFor(CFG, e, line) then
				local d, sv, pool = gain(e, line, math.max(e.lv, 20))
				list[#list + 1] = {e = e, g = d * (1 + pool) * sv, d = d, s = sv, pool = pool}
			end
		end
		table.sort(list, function(a, b) return a.g > b.g end)
		local sum, bestD, bestS, fam, used, bestPool = 0, 1, 1, {}, 0, 0
		for _, r in ipairs(list) do
			sum = sum + r.g
			if used < CFG.maxActive and not fam[r.e.family] then
				fam[r.e.family] = true
				used = used + 1
				bestD, bestS, bestPool = bestD * r.d, bestS * r.s, bestPool + r.pool
			end
		end
		-- the engine's clamps: the multiplicative part in [dealtFloor, dealtCap], the pool part at most POOLCAP raw (O473), damage taken
		-- in [takenFloor, takenCeil]
		local best = clamp(bestD, CFG.dealtFloor, CFG.dealtCap) * (1 + math.min(bestPool, POOLCAP / 100))
			* clamp(bestS, 1 / CFG.takenCeil, 1 / CFG.takenFloor)
		local avg = #list > 0 and sum / #list or 1
		print(string.format("%-12s %-12s %5d %9.3f %9.3f", line, band[1] .. "-" .. band[2], #list, avg, best))
		if #list < 3 then
			problem(line .. " " .. band[1] .. "-" .. band[2] .. ": only " .. #list .. " passives")
		elseif best < CFG.model.bestFiveMin or best > CFG.model.bestFiveMax then
			problem(string.format("%s %d-%d: best five %.3f outside %.2f-%.2f", line, band[1], band[2], best,
				CFG.model.bestFiveMin, CFG.model.bestFiveMax))
		end
	end
end

if mode == "--check" then
	if #errors > 0 then
		for _, m in ipairs(errors) do
			print("FAIL " .. m)
		end
		os.exit(1)
	end
	print("unique passives model: ok")
end
