-- Ember Atlas (O871 phase 3): the pure part (no engine calls), shared by emberatlas.lua and tests/emberatlas_test.lua.
--   sites      the points of the five regions: Rift and Waystone from their old atlases' grids (passed in), Descent,
--              Tower and Pockets from the records those systems keep (best depth, best floor, pocket kills)
--   tree       the graph rules of the Rift Atlas (atlas_core.lua: index, connected, canAllocate, canRefund, sanitize,
--              spent) on this config; a junction is a node kind of its own, the keystone limit spans the whole tree
--   effects    the summed node effects of an allocation in ONE region (the centre counts everywhere, a branch only in
--              its region, a junction in its two), capped per stat, with that region's keystone on top
--   text       node lines, totals by region, the payloads of the client window (game_emberatlas), in English or pt-BR
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosAtlasCore and ChaosAtlasCore.sanitize) then
	dofile("data/scripts/chaos/atlas_core.lua")
end

ChaosEmberAtlasCore = ChaosEmberAtlasCore or {}
local E = ChaosEmberAtlasCore
local A = ChaosAtlasCore

local floor = math.floor

-- the generic tree rules, on this config
E.index = A.index
E.node = A.node
E.cost = A.cost
E.encodeSet = A.encodeSet
E.decodeSet = A.decodeSet
E.count = A.count
E.spent = A.spent
E.connected = A.connected
E.canAllocate = A.canAllocate
E.canRefund = A.canRefund
E.refundPrice = A.refundPrice
E.layoutProblems = A.layoutProblems
E.num = A.num

-- "pt-BR" (or anything starting with pt) -> 2, else 1: the column of a {English, pt-BR} pair
local function col(lang)
	return (type(lang) == "string" and lang:lower():sub(1, 2) == "pt") and 2 or 1
end
E.col = col

function E.region(cfg, key)
	for i, r in ipairs(cfg.regions) do
		if r.key == key then
			return r, i
		end
	end
	return nil
end

function E.regionName(cfg, key, lang)
	local r = E.region(cfg, key)
	if not r then
		return tostring(key)
	end
	return col(lang) == 2 and r.pt or r.name
end

function E.nodeName(node, lang)
	return (col(lang) == 2 and node.pt) or node.name
end

-- ===================================================================== sites
-- every site cell of the three new grids: {key, region, points, kind, n} (n: the depth, floor or count)
-- Cell keys: d<depth>, dclear, t<floor>, pb<bosses>, pk<kills>
function E.cells(cfg)
	local out = {}
	local g = cfg.grids
	for d = 1, g.descent.depths do
		out[#out + 1] = {key = "d" .. d, region = "descent", kind = "depth", n = d,
			points = d >= g.descent.deepFrom and g.descent.deep or g.descent.point}
	end
	out[#out + 1] = {key = "dclear", region = "descent", kind = "clear", n = g.descent.depths, points = g.descent.clear}
	for f = g.tower.every, g.tower.top, g.tower.every do
		out[#out + 1] = {key = "t" .. f, region = "tower", kind = "floor", n = f, points = g.tower.point}
	end
	for b = 1, g.pocket.bosses do
		out[#out + 1] = {key = "pb" .. b, region = "pocket", kind = "bosses", n = b, points = g.pocket.point}
	end
	for _, k in ipairs(g.pocket.kills) do
		out[#out + 1] = {key = "pk" .. k, region = "pocket", kind = "kills", n = k, points = g.pocket.point}
	end
	return out
end

-- the cells a set of facts completes. facts = {descent = {best, clear}, tower = {best}, pocket = {bosses, kills}}
function E.doneCells(cfg, facts)
	facts = facts or {}
	local d, t, p = facts.descent or {}, facts.tower or {}, facts.pocket or {}
	local done = {}
	for _, c in ipairs(E.cells(cfg)) do
		local ok
		if c.kind == "depth" then
			ok = (tonumber(d.best) or 0) >= c.n
		elseif c.kind == "clear" then
			ok = (tonumber(d.clear) or 0) > 0
		elseif c.kind == "floor" then
			ok = (tonumber(t.best) or 0) >= c.n
		elseif c.kind == "bosses" then
			ok = (tonumber(p.bosses) or 0) >= c.n
		else
			ok = (tonumber(p.kills) or 0) >= c.n
		end
		if ok then
			done[c.key] = true
		end
	end
	return done
end

-- the points of every region and their total. facts as E.doneCells plus rift = points, waystone = points (the old
-- atlases' earned points, atlas_core.lua A.earned and waystone_atlas_core.lua WC.earned) and riftMax / waystoneMax.
-- Returns {byRegion = {[key] = {earned, max}}, earned, max}
function E.points(cfg, facts)
	facts = facts or {}
	local by = {}
	for _, r in ipairs(cfg.regions) do
		by[r.key] = {earned = 0, max = 0}
	end
	local done = E.doneCells(cfg, facts)
	for _, c in ipairs(E.cells(cfg)) do
		local b = by[c.region]
		b.max = b.max + c.points
		if done[c.key] then
			b.earned = b.earned + c.points
		end
	end
	local function clamp(v, max)
		v = floor(tonumber(v) or 0)
		if v < 0 then
			return 0
		end
		return max and math.min(v, max) or v
	end
	by.rift.max = clamp(facts.riftMax)
	by.rift.earned = clamp(facts.rift, by.rift.max > 0 and by.rift.max or nil)
	by.waystone.max = clamp(facts.waystoneMax)
	by.waystone.earned = clamp(facts.waystone, by.waystone.max > 0 and by.waystone.max or nil)
	local earned, max = 0, 0
	for _, r in ipairs(cfg.regions) do
		earned = earned + by[r.key].earned
		max = max + by[r.key].max
	end
	return {byRegion = by, earned = earned, max = max}
end

-- the cost of every node
function E.treeCost(cfg)
	local n = 0
	for _, node in ipairs(E.index(cfg).list) do
		n = n + E.cost(cfg, node)
	end
	return n
end

-- ===================================================================== tree
-- a loaded allocation made valid against the config and the points earned (atlas_core.lua A.sanitize with a budget)
function E.sanitize(cfg, alloc, earned)
	return A.sanitize(cfg, nil, alloc, nil, earned or 0)
end

-- the keystone held, or nil
function E.keystoneHeld(cfg, alloc)
	for _, n in ipairs(E.index(cfg).list) do
		if alloc and alloc[n.id] and n.kind == "keystone" then
			return n
		end
	end
	return nil
end

-- does a node count in a region
function E.inRegion(node, region)
	for _, r in ipairs(node.regions or {}) do
		if r == region then
			return true
		end
	end
	return false
end

-- the full reset price: free while the character's free resets are not used (cfg.freeReset)
function E.resetPrice(cfg, alloc, freeUsed)
	if (freeUsed or 0) < (cfg.freeReset or 0) then
		return {gold = 0, orbs = 0, free = true}
	end
	local p = A.resetPrice(cfg, alloc)
	p.free = false
	return p
end

-- ===================================================================== effects
-- the flat modifiers of one region: {stat = sum capped, ..., keystone = key or nil, <keystone fields>}.
-- Every stat key of cfg.caps is present (0 when nothing gives it).
function E.effects(cfg, alloc, region)
	local fx = {}
	for k in pairs(cfg.caps) do
		fx[k] = 0
	end
	alloc = alloc or {}
	for _, n in ipairs(E.index(cfg).list) do
		if (alloc[n.id] or n.kind == "start") and E.inRegion(n, region) then
			for _, s in ipairs(n.stats or {}) do
				fx[s.stat] = (fx[s.stat] or 0) + s.value
			end
		end
	end
	for k, cap in pairs(cfg.caps) do
		if fx[k] > cap then
			fx[k] = cap
		end
	end
	local ksNode = E.keystoneHeld(cfg, alloc)
	local ks = ksNode and cfg.keystones[ksNode.keystone]
	if ks and ks.region == region then
		fx.keystone = ksNode.keystone
		fx.keystoneName = ksNode.name
		for k, v in pairs(ks) do
			if k ~= "region" then
				-- a field that is also a stat (Kindled Path's boonChoice) comes on top of the capped sum
				if cfg.caps[k] ~= nil and type(v) == "number" then
					fx[k] = fx[k] + v
				else
					fx[k] = v
				end
			end
		end
	end
	return fx
end

-- ===================================================================== the regions' runs (O871 phase 3 follow-up)
-- What each region's run reads. Every function takes fx = E.effects(...) of one region and gives the numbers that run has a
-- lever for; every stat a region's nodes give now has one (docs/ENDGAME_ATLAS.md 10.2). The engine files call these only
-- while the atlas is on (emberatlas.lua X.on); off, nothing here runs and every run is as before.
local function n0(v)
	return tonumber(v) or 0
end

-- Rifts: the flat modifiers of atlas_core.lua A.resolve (rift_core.lua R.hooks.atlasMods), every key present, so the run
-- reads the Ember Atlas in place of the Rift Atlas. An Omen guardian gets none (as A.resolve). The stats: density, elite,
-- time, keyChance, goldMult; the Rift Atlas's own stats (modReward, keyUpgrade, fragments, orbs, rolls, goblin, coffer,
-- lives, theme weights) are 0. omenKey / omenKeyMult go to the whole Omen keys (E.omenKeyChance). Keystones: Lone Cinder
-- (oneLife, rewardMult), Omen Pull (guardianMult, omenKeyMult).
E.RIFT_KEYS = {"density", "elite", "time", "modReward", "goldMult", "keyChance", "keyUpgrade", "fragments", "chaos", "divine",
	"rolls", "goblin", "coffer", "lives"}
function E.riftMods(fx, ctx)
	if ctx and ctx.omen then
		return nil
	end
	fx = fx or {}
	local am = {themeWeights = {}, betterMods = false, emberAtlas = true}
	for _, k in ipairs(E.RIFT_KEYS) do
		am[k] = 0
	end
	for _, k in ipairs({"density", "elite", "time", "keyChance", "goldMult"}) do
		am[k] = n0(fx[k])
	end
	am.omenKey = n0(fx.omenKey)
	am.omenKeyMult = fx.omenKeyMult or 1
	if fx.keystone then
		am.keystone = fx.keystoneName or fx.keystone
		am.oneLife = fx.oneLife or nil
		am.rewardMult = fx.rewardMult
		am.guardianMult = fx.guardianMult
	end
	return am
end

-- Waystones: the run effects of waystone_atlas_core.lua WC.resolve (waystone_atlas.lua WA.beginRun), every key present.
-- keyChance is the chance of one more waystone (waystone), goldMult the loot quantity, modReward the modifiers' reward
-- bonuses, elite more magic and rare monsters, time a longer map (timeMult x the run's seconds), density the percent chance
-- that a slain map monster brings one more of its kind (waystone_mods.lua WM.onDeath, the Veilbreach spawn: not again
-- from one it brought, under the breach cap of the map; so density percent more monsters). Keystones: Corrupted
-- Ladder (extraMods more modifiers on the opened map, rewardMult on quantity and experience), Steady Climb (timeMult,
-- rewardMult). The Waystone Atlas's own stats (rarity, tierUp, rarer, bossExtra and its keystones) are 0.
function E.waystoneMods(fx)
	fx = fx or {}
	local reward = n0(fx.rewardMult)
	local am = {quantity = n0(fx.goldMult) + reward, rarity = 0, experience = reward, waystone = n0(fx.keyChance),
		modReward = n0(fx.modReward), tierUp = 0, rarer = 0, bossExtra = 0, tierStep = 0, bossExtraFlat = 0, dropLoss = 0,
		elite = n0(fx.elite), density = n0(fx.density), extraMods = math.max(0, floor(n0(fx.extraMods))),
		timeMult = (1 + n0(fx.time) / 100) * (fx.timeMult or 1), emberAtlas = true}
	am.modRewardMult = 1 + am.modReward / 100
	if fx.keystone then
		am.keystone = fx.keystoneName or fx.keystone
	end
	return am
end

-- Ember Descent: per character embersMult (embers stat x Ashen Bargain), cards (one more boon card a point of boonChoice,
-- Kindled Path included), curseAlways (Ashen Bargain: every room choice carries a curse, taken with the pick), goldMult
-- (the run's gold). The run's opener also sets noMerchant (Kindled Path: the merchant room becomes a shrine), timeMult (the
-- run's time), swarm (density: percent more monsters a room, as the Swarm curses) and elite (percent more magic, rare and
-- legendary rolls).
function E.descentLevers(fx)
	fx = fx or {}
	return {embersMult = (1 + n0(fx.embers) / 100) * (fx.embersMult or 1), cards = math.max(0, floor(n0(fx.boonChoice))),
		curseAlways = fx.curseAlways and true or false, noMerchant = fx.noMerchant and true or false,
		timeMult = 1 + n0(fx.time) / 100, goldMult = 1 + n0(fx.goldMult) / 100, swarm = n0(fx.density), elite = n0(fx.elite)}
end

-- Infinity Tower: the run leader's pause (seconds more between floors; Endless Stair: none, Warden's Patience: +15),
-- floorTimeMult (time), density (percent more monsters on a floor, E.towerPlan; a boss floor's helpers too, never a second
-- boss), elite (the floor's magic / rare / legendary chances x (1 + elite / 100), E.towerPlan) and dropMult (keyChance: the
-- tower drops of a kill, orbs and coins of infinitytower_balance_config.lua drops, roll x (1 + keyChance / 100): the tower's
-- keys); per character rewardMult (floorReward x the keystone's floorRewardMult) on the floor gold and the repeatable floor
-- items, goldMult on the floor gold.
function E.towerLevers(fx)
	fx = fx or {}
	return {pause = n0(fx.pause) + n0(fx.pauseAdd), noPause = fx.noPause and true or false, floorTimeMult = 1 + n0(fx.time) / 100,
		rewardMult = (1 + n0(fx.floorReward) / 100) * (fx.floorRewardMult or 1), goldMult = 1 + n0(fx.goldMult) / 100,
		density = n0(fx.density), elite = n0(fx.elite), dropMult = 1 + n0(fx.keyChance) / 100}
end

-- the extra monsters `density` percent more of `count` gives: the whole part, and the rest as a chance of one more.
-- rand(a, b) -> integer
function E.extraCount(count, density, rand)
	local want = math.max(0, n0(count)) * math.max(0, n0(density)) / 100
	local whole = floor(want)
	local frac = want - whole
	if frac > 0 and rand(1, 10000) <= floor(frac * 10000 + 0.5) then
		whole = whole + 1
	end
	return whole
end

-- a Tower floor's plan (infinitytower_balance_core.lua B.plan) with the leader's levers: density percent more of its plain
-- spawns (copies of random ones), and every plain spawn without a tier a second roll at the floor's chances x elite / 100
-- (chances = {magic, rare, legendary} in percent, B.tierChances), so the elite share grows by about elite percent. A copy;
-- the plan itself is untouched. Bosses are never copied or re-rolled.
function E.towerPlan(plan, lv, chances, rand)
	local out = {}
	for k, v in pairs(plan or {}) do
		out[k] = v
	end
	out.spawns = {}
	local plain = {}
	for i, sp in ipairs((plan or {}).spawns or {}) do
		local c = {}
		for k, v in pairs(sp) do
			c[k] = v
		end
		out.spawns[i] = c
		if not c.boss then
			plain[#plain + 1] = c
		end
	end
	if not lv or #plain == 0 then
		return out
	end
	for _ = 1, E.extraCount(#plain, lv.density, rand) do
		local src = plain[rand(1, #plain)]
		local c = {}
		for k, v in pairs(src) do
			c[k] = v
		end
		out.spawns[#out.spawns + 1] = c
	end
	local e = math.max(0, n0(lv.elite)) / 100
	if e > 0 and chances then
		local leg, rare, magic = n0(chances.legendary) * e, n0(chances.rare) * e, n0(chances.magic) * e
		for _, c in ipairs(out.spawns) do
			if not c.boss and not c.tier then
				local roll = rand(1, 10000) / 100
				if roll <= leg then
					c.tier = "legendary"
				elseif roll <= leg + rare then
					c.tier = "rare"
				elseif roll <= leg + rare + magic then
					c.tier = "magic"
				end
			end
		end
	end
	return out
end

-- Pocket bosses: per character charges (more daily charges of every boss) and keepCharge (keyChance: the percent chance a
-- killed pocket boss gives the charge the character spent back, E.keepCharge; the pocket's key is its charge); the opener's
-- lootMult (pocketLoot + goldMult x Lone Hunt / Pack Hunt) on the pocket's loot, timeMult (time) on its clock, soloOnly (Lone
-- Hunt: the party stays behind) and partyOneCharge (Pack Hunt: only the opener spends a charge).
function E.pocketLevers(fx)
	fx = fx or {}
	return {charges = math.max(0, floor(n0(fx.charges))), lootMult = (1 + (n0(fx.pocketLoot) + n0(fx.goldMult)) / 100) * (fx.lootMult or 1),
		timeMult = 1 + n0(fx.time) / 100, soloOnly = fx.soloOnly and true or false, partyOneCharge = fx.partyOneCharge and true or false,
		keepCharge = math.max(0, math.min(100, n0(fx.keyChance)))}
end

-- true when a killed pocket boss gives one character's spent charge back: lv = the character's pocket levers (nil: never),
-- kind = the charge spent ("daily" | "bonus"; a free Pack Hunt seat or none: never)
function E.keepCharge(lv, kind, rand)
	local c = lv and n0(lv.keepCharge) or 0
	if c <= 0 or (kind ~= "daily" and kind ~= "bonus") then
		return false
	end
	return rand(1, 10000) <= floor(c * 100 + 0.5)
end

E.LEVERS = {descent = E.descentLevers, tower = E.towerLevers, pocket = E.pocketLevers}

-- a run's plan of rooms without the merchant (Kindled Path): every merchant room becomes a shrine (a copy; plan kept)
function E.noMerchant(plan)
	local out = {}
	for k, v in pairs(plan or {}) do
		out[k] = v
	end
	out.rooms = {}
	for i, r in ipairs((plan or {}).rooms or {}) do
		local room = {}
		for k, v in pairs(r) do
			room[k] = v
		end
		if room.type == "merchant" then
			room.type = "shrine"
		end
		out.rooms[i] = room
	end
	return out
end

-- ===================================================================== whole Omen keys (2.4)
-- the chance (0..1) of a whole Omen Key in place of `frags` expected Omen Fragments: frags / keyCost x (1 + omenKey / 100)
-- x omenKeyMult. own = the finisher's rift mods (E.riftMods), run = the key user's (the keystone's omenKeyMult).
function E.omenKeyChance(frags, keyCost, own, run)
	frags, keyCost = n0(frags), n0(keyCost)
	if frags <= 0 or keyCost <= 0 then
		return 0
	end
	local c = frags / keyCost * (1 + n0(own and own.omenKey) / 100) * ((run and run.omenKeyMult) or 1)
	return math.max(0, math.min(1, c))
end

-- the Greater Rift Key (rift.lua RF.buyGreaterKey) while whole Omen keys replace the fragments: `cost` Omen Fragments, the
-- fragments held first, then whole Omen Keys at keyCost fragments each; what a last key gives over the cost comes back as
-- fragments. Returns {frags = fragments taken, keys = keys taken, back = fragments given back} or nil (not enough of both).
function E.greaterPay(cost, frags, keys, keyCost)
	cost, frags, keys, keyCost = floor(n0(cost)), math.max(0, floor(n0(frags))), math.max(0, floor(n0(keys))), floor(n0(keyCost))
	if cost <= 0 then
		return {frags = 0, keys = 0, back = 0}
	end
	local useFrags = math.min(frags, cost)
	local rest = cost - useFrags
	if rest <= 0 then
		return {frags = useFrags, keys = 0, back = 0}
	end
	if keyCost <= 0 then
		return nil
	end
	local useKeys = math.floor((rest + keyCost - 1) / keyCost)
	if useKeys > keys then
		return nil
	end
	return {frags = useFrags, keys = useKeys, back = useKeys * keyCost - rest}
end

-- ===================================================================== Pinnacle fragments at the junctions (2.4)
-- the region and whether a clear is a deep site. source: "rift" | "omen" | "waystone" | "descent" | "tower" | "pocket";
-- info: {tier} (rift, waystone), {depth} (descent), {floor} (tower), {category} (pocket)
local SOURCE_REGION = {rift = "rift", omen = "rift", waystone = "waystone", descent = "descent", tower = "tower", pocket = "pocket"}
function E.pinnacleSite(cfg, source, info)
	local region = SOURCE_REGION[source]
	local deep = cfg.pinnacle and cfg.pinnacle.deep and cfg.pinnacle.deep[source]
	if not region or not deep then
		return nil
	end
	info = info or {}
	local ok = true
	if deep.tier then
		ok = n0(info.tier) >= deep.tier
	elseif deep.depth then
		ok = n0(info.depth) >= deep.depth
	elseif deep.floor then
		ok = n0(info.floor) >= deep.floor
	elseif deep.category then
		ok = info.category == deep.category
	end
	if source == "rift" and info.omen then
		ok = false
	end
	if source == "omen" and info.omen == false then
		ok = false
	end
	return {region = region, deep = ok}
end

-- the Pinnacle bosses whose junction touches a region: {{index (pinnacle_config.lua bosses), kind 1 or 2}}
function E.pinnacleBosses(cfg, pcfg, region)
	local idxOf = {}
	for i, b in ipairs((pcfg or {}).bosses or {}) do
		idxOf[b.key] = i
	end
	local out = {}
	for _, n in ipairs(E.index(cfg).list) do
		if n.kind == "junction" and n.pinnacle and idxOf[n.pinnacle] then
			for side, r in ipairs(n.regions or {}) do
				if r == region then
					out[#out + 1] = {index = idxOf[n.pinnacle], kind = side}
				end
			end
		end
	end
	table.sort(out, function(a, b) return a.index < b.index end)
	return out
end

-- the fragments one character earns from one clear of a source while the atlas is on: {{boss, kind}} (empty when the clear is
-- not a deep site or no boss of the region's junctions is open to the level). open = pinnacle_core.lua K.openBosses(pcfg,
-- level) (a list of boss indexes); rand(a, b) -> integer. extra = percent points on the own kind (the waystone opener's
-- Endgame Atlas rank, as K.rollClear). Returns the list and the row {kind, chance} the chase pity reads (nil: no roll).
function E.pinnacleRoll(cfg, pcfg, source, info, open, focus, rand, extra)
	local site = E.pinnacleSite(cfg, source, info)
	if not site or not site.deep then
		return {}, nil
	end
	local isOpen = {}
	for _, i in ipairs(open or {}) do
		isOpen[i] = true
	end
	local cand = {}
	for _, b in ipairs(E.pinnacleBosses(cfg, pcfg, site.region)) do
		if isOpen[b.index] then
			cand[#cand + 1] = b
		end
	end
	if #cand == 0 then
		return {}, nil
	end
	local pick
	focus = n0(focus)
	for _, b in ipairs(cand) do
		if b.index == focus then
			pick = b
		end
	end
	pick = pick or cand[rand(1, #cand)]
	local P = cfg.pinnacle
	local chance = n0(P.chance) + math.max(0, n0(extra))
	local out = {}
	if chance > 0 and rand(1, 10000) <= floor(chance * 100 + 0.5) then
		out[#out + 1] = {boss = pick.index, kind = pick.kind}
	end
	if n0(P.anyChance) > 0 and rand(1, 10000) <= floor(n0(P.anyChance) * 100 + 0.5) then
		out[#out + 1] = {boss = pick.index, kind = rand(3, 4)}
	end
	return out, {kind = pick.kind, chance = chance, boss = pick.index}
end

-- ===================================================================== text
function E.statLine(cfg, s, lang)
	local pair = cfg.statText[s.stat]
	local fmt = pair and pair[col(lang)] or (s.stat .. " %s")
	return fmt:find("%%s") and string.format(fmt, E.num(s.value)) or fmt
end

-- the tooltip lines of a node: its stats, where it counts, its keystone text, its Pinnacle boss
function E.nodeLines(cfg, node, lang, pinnacleNames)
	local lines = {}
	for _, s in ipairs(node.stats or {}) do
		lines[#lines + 1] = E.statLine(cfg, s, lang)
	end
	if node.text then
		lines[#lines + 1] = node.text[col(lang)] or node.text[1]
	end
	local pt = col(lang) == 2
	if node.kind == "junction" then
		local a, b = node.regions[1], node.regions[2]
		lines[#lines + 1] = string.format(pt and "Vale em %s e em %s." or "Counts in %s and in %s.",
			E.regionName(cfg, a, lang), E.regionName(cfg, b, lang))
		if node.pinnacle then
			lines[#lines + 1] = string.format(pt and "Junção do Pináculo: %s" or "Pinnacle junction: %s",
				(pinnacleNames or {})[node.pinnacle] or node.pinnacle)
		end
	elseif node.kind ~= "start" and #(node.regions or {}) == 1 then
		lines[#lines + 1] = string.format(pt and "Vale em %s." or "Counts in %s.", E.regionName(cfg, node.regions[1], lang))
	elseif node.kind ~= "start" then
		lines[#lines + 1] = pt and "Vale em todas as regiões." or "Counts in every region."
	end
	return lines
end

-- the totals of an allocation, one block a region: {{region, name, lines = {...}}} (empty regions left out)
function E.totals(cfg, alloc, lang)
	local out = {}
	for _, r in ipairs(cfg.regions) do
		local fx = E.effects(cfg, alloc, r.key)
		local lines = {}
		local keys = {}
		for k in pairs(cfg.caps) do
			keys[#keys + 1] = k
		end
		table.sort(keys)
		for _, k in ipairs(keys) do
			if fx[k] and fx[k] > 0 then
				local line = E.statLine(cfg, {stat = k, value = fx[k]}, lang)
				if fx[k] >= cfg.caps[k] then
					line = line .. (col(lang) == 2 and " (teto)" or " (cap)")
				end
				lines[#lines + 1] = line
			end
		end
		if fx.keystone then
			for _, n in ipairs(E.index(cfg).list) do
				if n.keystone == fx.keystone then
					lines[#lines + 1] = E.nodeName(n, lang) .. ": " .. tostring(n.text and (n.text[col(lang)] or n.text[1]) or "")
				end
			end
		end
		if #lines > 0 then
			out[#out + 1] = {region = r.key, name = E.regionName(cfg, r.key, lang), lines = lines}
		end
	end
	return out
end

-- ===================================================================== payloads (game_emberatlas)
-- the tree (sent once per session, chunked): nodes {i, n, k, x, y, c, l, t, r = regions, p = pinnacle, g = glyph}, regions
function E.treePayload(cfg, lang, pinnacleNames)
	local nodes = {}
	for _, n in ipairs(E.index(cfg).list) do
		local links = {}
		for _, l in ipairs(n.links or {}) do
			links[#links + 1] = l
		end
		local regions = {}
		for _, r in ipairs(n.regions or {}) do
			regions[#regions + 1] = r
		end
		nodes[#nodes + 1] = {i = n.id, n = E.nodeName(n, lang), k = n.kind or "small", x = n.x, y = n.y,
			c = E.cost(cfg, n), l = links, t = E.nodeLines(cfg, n, lang, pinnacleNames), r = regions, p = n.pinnacle, g = n.glyph}
	end
	local regions = {}
	for _, r in ipairs(cfg.regions) do
		regions[#regions + 1] = {k = r.key, n = E.regionName(cfg, r.key, lang), c = r.color, a = r.angle}
	end
	return {nodes = nodes, regions = regions, start = cfg.startId, keystoneMax = cfg.keystoneMax, cost = E.treeCost(cfg)}
end

-- the state of one character. st = {alloc, freeUsed, first}; pts = E.points(...)
function E.statePayload(cfg, st, pts, lang, msg)
	local alloc = {}
	for id, v in pairs(st.alloc or {}) do
		if v then
			alloc[#alloc + 1] = id
		end
	end
	table.sort(alloc)
	local spent = E.spent(cfg, st.alloc or {})
	local regions = {}
	for _, r in ipairs(cfg.regions) do
		local b = pts.byRegion[r.key] or {earned = 0, max = 0}
		regions[#regions + 1] = {k = r.key, e = b.earned, m = b.max}
	end
	local refund = E.refundPrice(cfg, 1)
	local reset = E.resetPrice(cfg, st.alloc or {}, st.freeUsed)
	return {earned = pts.earned, max = pts.max, spent = spent, points = pts.earned - spent, alloc = alloc,
		regions = regions, refund = refund, reset = reset,
		orb = col(lang) == 2 and (cfg.respec.orbNamePt or cfg.respec.orbName) or cfg.respec.orbName,
		totals = E.totals(cfg, st.alloc or {}, lang), first = st.first and true or false, msg = msg}
end

return E
