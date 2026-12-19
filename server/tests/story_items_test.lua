-- Run from the server/ folder: luajit tests/story_items_test.lua (and lua5.3; CI runs both)
-- O875 "Items with story" (server/README.md "Items with story (O875)"): the rules of the twelve rule uniques
-- (story_items_core.lua with the families of unique_passives_config.lua), the rare names and the market median of the
-- tooltip, then the engine file story_items.lua on a mocked engine (leech swap, tooltip decoration, one statsMany call).

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(v, m)
	checks = checks + 1
	if not v then
		error(m or "assertion failed", 2)
	end
end

dofile("data/scripts/chaos/unique_passives_config.lua")
dofile("data/scripts/chaos/unique_passives_text.lua")
dofile("data/scripts/chaos/unique_passives_core.lua")
dofile("data/scripts/chaos/story_items_config.lua")
dofile("data/scripts/chaos/story_items_core.lua")
local S, CFG = ChaosStoryItemsCore, ChaosStoryItemsConfig
local UC, UF = ChaosUniquePassivesCore, ChaosUniquePassivesConfig

local IDS = {23535, 26132, 26184, 13877, 23537, 9933, 23554, 24261, 11329, 9928, 27286, 10309}
local FAMILIES = {"healburn", "frosttrail", "minionburst", "leechswap", "overkill", "echo", "corpseblast", "deathward",
	"overheal", "delay", "sharepain", "chillfire"}

local function entry(id)
	local e = UC.entry(UF, id)
	ok(e, "no passive for " .. id)
	return e
end
local byFamily = {}
for _, id in ipairs(IDS) do
	local e = entry(id)
	byFamily[e.family] = e
end

-- ------------------------------------------------------------------------------------------------ the twelve uniques
do
	for _, f in ipairs(FAMILIES) do
		ok(byFamily[f], "no rule unique of family " .. f)
	end
	local seen = {}
	for _, id in ipairs(IDS) do
		local e = entry(id)
		ok(not seen[e.family], "two rule uniques of one family: " .. e.family)
		seen[e.family] = true
		local pt = S.namePt(id, CFG)
		ok(type(pt) == "string" and #pt > 3, "pt-BR name of " .. id)
		local en, ptLine = UC.text(UF, e, "en"), UC.text(UF, e, "pt-BR")
		ok(#en > 40 and #ptLine > 40 and en ~= ptLine, "text of " .. id)
	end
	-- the item file names each with its level and a lore line (chaos_items.xml), the drop list has them boss only
	local f = assert(io.open("data/items/chaos_items.xml", "r"))
	local xml = f:read("*a")
	f:close()
	local lib = assert(io.open("data/lib/chaos_unique_items.lua", "r")):read("*a")
	local tsv = assert(io.open("data/items/unique_flavor_pt.tsv", "r")):read("*a")
	for _, id in ipairs(IDS) do
		local block = xml:match('<item id="' .. id .. '".-</item>')
		ok(block, "chaos_items.xml has " .. id)
		local lv = tonumber(block:match("%(Requires level (%d+)%.%)"))
		eq(lv, UF.passives[id].lv, "level of " .. id)
		ok(tsv:find("\n" .. id .. "\t", 1, true), "pt-BR lore line of " .. id)
		local drop = lib:match("id = " .. id .. ", minTier = \"boss\"[^\n]*\n[^\n]*")
		ok(drop and drop:find("bossOnly = true", 1, true), "boss-only drop of " .. id)
	end
end

local function fresh()
	return S.newState()
end

-- ------------------------------------------------------------------------------------------------ the strike bucket
do
	local R = fresh()
	for _ = 1, CFG.rules.procPerSec do
		ok(S.allowProc(R, 1000, CFG), "bucket allows")
	end
	ok(not S.allowProc(R, 1500, CFG), "bucket full within the second")
	ok(S.allowProc(R, 2000, CFG), "bucket refills")
end

-- ------------------------------------------------------------------------------------------------ Mercy Burns
do
	local e, R = byFamily.healburn, fresh()
	eq(S.healBurn(e, R, 0, 300, 0), nil, "no heal, no burn")
	local plan = S.healBurn(e, R, 1000, 300, 0)
	eq(plan.damage, math.floor(math.min(1000 * e.share / 100, e.capBase + e.capPerLevel * 300)), "share capped")
	eq(plan.targets, e.targets, "targets")
	eq(S.healBurn(e, R, 1000, 300, e.icdMs - 1), nil, "cooldown")
	ok(S.healBurn(e, R, 1000, 300, e.icdMs), "after the cooldown")
	local small = S.healBurn(e, fresh(), 50, 1000, 0)
	eq(small.damage, math.floor(50 * e.share / 100), "under the cap: the share")
end

-- ------------------------------------------------------------------------------------------------ Rime Wake
do
	local e, R = byFamily.frosttrail, fresh()
	ok(not S.frostStep(e, R, {x = 1, y = 1, z = 7}, 0, true), "first position remembered only")
	ok(not S.frostStep(e, R, {x = 2, y = 1, z = 7}, 100, false), "out of a fight: no frost")
	ok(S.frostStep(e, R, {x = 3, y = 1, z = 7}, 200, true), "a step while fighting")
	eq(#R.trail, 1, "one tile")
	eq(R.trail[1].x, 2, "the tile left")
	for i = 4, 20 do
		S.frostStep(e, R, {x = i, y = 1, z = 7}, 200 + i, true)
	end
	eq(#R.trail, e.maxTiles, "the last maxTiles only")
	local plan = S.frostPulse(e, R, 1000, 400, CFG)
	ok(plan, "a pulse")
	eq(plan.damage, math.floor(e.base + e.perLevel * 400), "damage by level")
	eq(plan.targets, CFG.rules.frostTargets, "target cap")
	eq(S.frostPulse(e, R, 1000 + e.tickMs - 1, 400, CFG), nil, "one pulse a tick")
	eq(S.frostPulse(e, R, 200 + e.ms + 100, 400, CFG), nil, "the frost melts")
	eq(#R.trail, 0, "trail empty")
end

-- ------------------------------------------------------------------------------------------------ Graveborn Fuse
do
	local e, R = byFamily.minionburst, fresh()
	local plan = S.minionBurst(e, R, 2000, 300, 0, CFG)
	eq(plan.damage, math.floor(math.min(2000 * e.pct / 100, e.capBase + e.capPerLevel * 300)), "burst")
	eq(S.minionBurst(e, R, 2000, 300, e.icdMs - 1, CFG), nil, "cooldown")
	local R2, n = fresh(), 0
	for k = 0, 20 do
		if S.minionBurst(e, R2, 2000, 300, k * e.icdMs / 100 + k * e.icdMs, CFG) then
			n = n + 1
		end
	end
	ok(n > 0, "bursts happen")
	local R3, m = fresh(), 0
	local fast = {} -- a cooldown of 0 still holds minionBurstMax a second
	for k, v in pairs(e) do
		fast[k] = v
	end
	fast.icdMs = 0
	for k = 1, 10 do
		if S.minionBurst(fast, R3, 2000, 300, 5000 + k, CFG) then
			m = m + 1
		end
	end
	eq(m, CFG.rules.minionBurstMax, "bursts a second capped")
	eq(S.minionBurst(e, fresh(), 0, 300, 0, CFG), nil, "no health, no burst")
end

-- ------------------------------------------------------------------------------------------------ Inverted Thirst
do
	local e = byFamily.leechswap
	local l, m = S.leechSwap(e, 30, 10)
	eq(l, 0, "life leech gone")
	eq(m, 10 + 30 * e.ratio / 100, "mana gained")
	l, m = S.leechSwap(nil, 30, 10)
	eq(l, 30, "no unique: unchanged life")
	eq(m, 10, "no unique: unchanged mana")
	l, m = S.leechSwap(e, 0, 7)
	eq(l, 0, "nothing to swap")
	eq(m, 7, "mana kept")
end

-- ------------------------------------------------------------------------------------------------ Carrion Echo
do
	local e = byFamily.overkill
	eq(S.overkill(e, 100, 100, 300), nil, "exact kill: nothing left over")
	eq(S.overkill(e, 100, 150, 300), nil, "no kill")
	eq(S.overkill(e, 300, 100, 300), math.floor(math.min(200 * e.share / 100, e.capBase + e.capPerLevel * 300)), "the rest jumps")
	eq(S.overkill(e, 1e9, 1, 300), math.floor(e.capBase + e.capPerLevel * 300), "capped")
end

-- ------------------------------------------------------------------------------------------------ Twice-Told
do
	local e, R = byFamily.echo, fresh()
	local hits = 0
	for k = 1, e.every * 3 do
		local plan = S.echo(e, R, e.origin, 1000, CFG)
		if plan then
			hits = hits + 1
			eq(plan.damage, math.floor(1000 * e.pct / 100), "echo damage")
			eq(plan.delayMs, e.delayMs, "delay")
			eq(k % e.every, 0, "every Nth")
		end
	end
	eq(hits, 3, "three echoes")
	local R2 = fresh()
	for _ = 1, e.every * 2 do
		eq(S.echo(e, R2, "melee", 1000, CFG), nil, "other origin")
	end
	local R3 = fresh()
	R3.echoWait = CFG.rules.echoKeep
	for _ = 1, e.every do
		eq(S.echo(e, R3, e.origin, 1000, CFG), nil, "too many waiting")
	end
end

-- ------------------------------------------------------------------------------------------------ Pyre of the Fallen
do
	local e, R = byFamily.corpseblast, fresh()
	local plan = S.corpseBlast(e, R, 5000, 500, 0)
	eq(plan.damage, math.floor(math.min(5000 * e.pct / 100, e.capBase + e.capPerLevel * 500)), "blast")
	eq(plan.elem, e.elem, "element")
	eq(S.corpseBlast(e, R, 5000, 500, 10), nil, "cooldown")
	ok(S.corpseBlast(e, R, 5000, 500, e.icdMs), "after cooldown")
end

-- ------------------------------------------------------------------------------------------------ Second Grave
do
	local e, R = byFamily.deathward, fresh()
	local d, drained = S.deathWard(e, R, 50, 100, true, 0)
	eq(d, 50, "not lethal")
	ok(not drained, "no drain")
	d, drained = S.deathWard(e, R, 500, 100, false, 0)
	eq(d, 500, "a player hit is not warded")
	d, drained = S.deathWard(e, R, 500, 100, true, 0)
	eq(d, 99, "left at 1 health")
	ok(drained, "mana drained")
	d, drained = S.deathWard(e, R, 500, 100, true, e.icdMs - 1)
	eq(d, 500, "once per cooldown")
	d = S.deathWard(e, R, 500, 100, true, e.icdMs)
	eq(d, 99, "again after the cooldown")
	d = S.deathWard(e, fresh(), 500, 1, true, 0)
	eq(d, 500, "at 1 health it cannot hold")
end

-- ------------------------------------------------------------------------------------------------ Brimming Cup
do
	local e, R = byFamily.overheal, fresh()
	eq(S.overhealGain(e, R, 100, 500, 1000, 0, CFG), 0, "no overheal below the maximum")
	local g = S.overhealGain(e, R, 300, 900, 1000, 0, CFG)
	eq(g, 200 * e.share / 100, "share of the part beyond")
	S.overhealGain(e, R, 1e6, 1000, 1000, 10, CFG)
	local cap = 1000 * math.min(e.cap, CFG.rules.barrierHardCap) / 100
	eq(R.barrier, cap, "capped")
	local left, a = S.overhealAbsorb(e, R, 50)
	eq(left, 0, "absorbed whole")
	eq(a, 50, "absorbed part")
	left, a = S.overhealAbsorb(e, R, 1000)
	eq(left, 1000 - (cap - 50), "the rest goes through")
	eq(R.barrier, 0, "barrier spent")
	S.overhealGain(e, R, 1e6, 1000, 1000, 0, CFG)
	S.overhealFade(e, R, 1000, e.decayAfterMs - 1, 1000, CFG)
	eq(R.barrier, cap, "no fade before decayAfterMs")
	S.overhealFade(e, R, 1000, e.decayAfterMs, 1000, CFG)
	eq(R.barrier, cap - cap * e.decayPct / 100, "fades decayPct a second")
	S.overhealFade(nil, R, 1000, 0, 1000, CFG)
	eq(R.barrier, 0, "taken off: gone")
end

-- ------------------------------------------------------------------------------------------------ Patient Wound
do
	local e, R = byFamily.delay, fresh()
	local now, per, ticks, gap = S.delaySplit(e, R, 1000, 10000, CFG)
	eq(per * ticks + now, 1000, "nothing lost")
	eq(ticks, e.ticks, "ticks")
	eq(gap, e.tickMs, "spacing")
	ok(now < 1000, "part delayed")
	eq(R.pending, per * ticks, "pending counted")
	local R2 = fresh()
	R2.pending = 10000 * CFG.rules.delayMaxPct / 100
	local n2 = S.delaySplit(e, R2, 1000, 10000, CFG)
	eq(n2, 1000, "over the cap the hit lands whole")
	eq((S.delaySplit(nil, fresh(), 500, 10000, CFG)), 500, "no unique")
end

-- ------------------------------------------------------------------------------------------------ Bound Pack
do
	local e = byFamily.sharepain
	local keep, part = S.partyShare(e, 1000, 5000, 5000)
	eq(part, math.floor(1000 * e.share / 100), "the guardian's part")
	eq(keep + part, 1000, "nothing lost")
	keep, part = S.partyShare(e, 1000, 5000 * e.minHealth / 100, 5000)
	eq(part, 0, "a guardian at its floor takes nothing")
	eq(keep, 1000, "the member keeps all")
	keep, part = S.partyShare(e, 1000, 5000 * e.minHealth / 100 + 10, 5000)
	eq(part, 10, "only health above the floor")
	eq(S.selfLess(e, 1000), math.floor(1000 * (1 - e.selfLess / 100) + 0.5), "the guardian's own cut")
	eq(S.selfLess(nil, 1000), 1000, "no unique")
end

-- ------------------------------------------------------------------------------------------------ Frostburn
do
	local e, R = byFamily.chillfire, fresh()
	eq(S.chill(e, R, 1, "ice", 0), nil, "fire only")
	local c = S.chill(e, R, 1, "fire", 0)
	eq(c.slow, e.slow, "slow")
	eq(c.ms, e.ms, "duration")
	eq(S.chill(e, R, 1, "fire", e.icdMs - 1), nil, "each monster once per cooldown")
	ok(S.chill(e, R, 2, "fire", 10), "another monster")
	ok(S.chill(e, R, 1, "fire", e.icdMs), "again after the cooldown")
end

-- ------------------------------------------------------------------------------------------------ rare names
do
	local rn = CFG.rareNames
	ok(#rn.prefixes >= 20 and #rn.suffixes >= 20, "enough words")
	for _, p in ipairs(rn.prefixes) do
		ok(p.en and p.m and p.f, "prefix in both languages and genders")
	end
	for _, s in ipairs(rn.suffixes) do
		ok(s.en and s.pt and (s.g == "m" or s.g == "f"), "suffix with gender")
	end
	eq(S.seed("abc"), S.seed("abc"), "seed stable")
	ok(S.seed("abc") ~= S.seed("abd"), "seed differs")
	eq(S.seed("2412:4:120:crit=5"), 328205175, "the same number in every interpreter")
	ok(S.wantsRareName("rare", CFG), "rare items get a name")
	ok(not S.wantsRareName("magic", CFG) and not S.wantsRareName(nil, CFG), "others do not")
	local en = S.rareName(0, "en", CFG)
	eq(en, rn.prefixes[1].en .. " " .. rn.suffixes[1].en, "seed 0")
	local pt = S.rareName(0, "pt-BR", CFG)
	eq(pt, rn.suffixes[1].pt .. " " .. rn.prefixes[1].m, "pt-BR: suffix first, masculine")
	-- a feminine suffix takes the feminine prefix
	local fi
	for i, s in ipairs(rn.suffixes) do
		if s.g == "f" then
			fi = i
			break
		end
	end
	local seed = (fi - 1) * #rn.prefixes + 1
	eq(S.rareName(seed, "pt-BR", CFG), rn.suffixes[fi].pt .. " " .. rn.prefixes[2].f, "pt-BR feminine")
	eq(S.rareName(seed, "en", CFG), rn.prefixes[2].en .. " " .. rn.suffixes[fi].en, "English of the same seed")
	local names = {}
	for k = 1, 200 do
		local n = S.rareName(S.seed("item" .. k), "en", CFG)
		ok(n:match("^%S+ %S+$"), "two words: " .. n)
		names[n] = true
	end
	local distinct = 0
	for _ in pairs(names) do
		distinct = distinct + 1
	end
	ok(distinct > 120, "names spread: " .. distinct)
end

-- ------------------------------------------------------------------------------------------------ market median
do
	eq(S.marketView(nil, CFG, 7), nil, "no stats")
	eq(S.marketView({n7 = 2, median7 = 100}, CFG, 7), nil, "too few sales")
	local v = S.marketView({n7 = 5, median7 = 1234.6}, CFG, 7)
	eq(v.p, 1234, "median")
	eq(v.n, 5, "sales")
	eq(v.d, 7, "days")
	eq(S.marketView({n7 = 5, median7 = CFG.market.maxPrice + 1}, CFG, 7), nil, "a broken row")
	eq(S.marketView({n7 = 5, median7 = 0}, CFG, 7), nil, "zero")
end

-- ------------------------------------------------------------------------------------------------ the engine file
do
	local registered = {}
	local function event(name)
		local o = {name = name}
		function o.register()
			registered[name] = true
		end
		return o
	end
	CreatureEvent, GlobalEvent = event, event
	addEvent = function() end
	Chaos = {lang = function(p)
		return p.lang
	end, marketConfig = {}, marketHistoryConfig = {bandSize = 10, statsDays = 7}}
	ItemType = function()
		return {isPickupable = function() return true end, isMovable = function() return true end}
	end
	local worn = {}
	ChaosUniquePassives = {activeOf = function(p)
		return worn[p.id]
	end, strike = function() end, monstersAround = function() return {} end}
	ChaosRarity = {canon = function(r) return r end, byId = {[4] = {key = "rare"}, [2] = {key = "magic"}}}
	ChaosCrafting = {signature = function(item) return "sig" .. item.id end}
	ChaosMarketCore = {itemRefusal = function(info) return info.id == 999 and "notrade" or nil end}
	dofile("data/scripts/chaos/market_history_core.lua")
	local calls = 0
	ChaosMarketHistory = {realmOf = function() return 0 end, statsMany = function(realm, keys)
		calls = calls + 1
		local out = {}
		for _, k in ipairs(keys) do
			out[ChaosMarketHistoryCore.key(realm, k.cur, k.item, k.rarity, k.band)] = {n7 = 4, median7 = 500 + k.item}
		end
		return out
	end}
	dofile("data/scripts/chaos/story_items.lua")
	local SI = ChaosStoryItems
	ok(registered.ChaosSIMinionDeath and registered.ChaosSIStartup, "events registered")

	-- leech: the swap only for the wearer of Inverted Thirst
	local pl = {id = 7, lang = "en"}
	local l, m = SI.leech(pl, 20, 0)
	eq(l, 20, "no unique: leech unchanged")
	worn[7] = {act = {byFamily.leechswap}, S = {}}
	l, m = SI.leech(pl, 20, 0)
	eq(l, 0, "wearer: no life")
	eq(m, 20 * byFamily.leechswap.ratio / 100, "wearer: mana")

	-- the tooltip: rare name, pt-BR name, market key; then one statsMany for every key
	local function item(id)
		return {id = id, getId = function(self) return self.id end}
	end
	local ptp = {id = 8, lang = "pt-BR"}
	local tip1 = {rarity = 4, level = 123, name = "Iron Ring"}
	local w1 = SI.decorate(ptp, item(2412), tip1)
	eq(tip1.rname, S.rareName(S.seed("sig2412"), "pt-BR", CFG), "rare name in pt-BR")
	ok(w1 and w1.item == 2412 and w1.band == ChaosMarketHistoryCore.band(123, 10) and w1.rarity == 4, "market key")
	local tip2 = {rarity = 2, unique = {}, name = "Rimewake Treads"}
	local w2 = SI.decorate(ptp, item(26132), tip2)
	eq(tip2.name, CFG.names[26132], "pt-BR name of a rule unique")
	eq(tip2.rname, nil, "magic: no rare name")
	local tip3 = {rarity = 4}
	eq(SI.decorate({id = 9, lang = "en"}, item(999), tip3), nil, "untradeable: no market key")
	ok(tip3.rname and not tip3.rname:find("nil"), "English rare name")
	SI.market(ptp, {w1, w2})
	eq(calls, 1, "one statsMany call for the whole answer")
	eq(tip1.mkt.p, 500 + 2412, "median in the tooltip")
	eq(tip1.mkt.n, 4, "sales")
	eq(tip1.mkt.d, 7, "window")
	SI.market(ptp, {})
	-- audit regression: hurt() uses signed addHealth("physical", -n)
	local fh = assert(io.open("data/scripts/chaos/story_items.lua", "r"))
	local src = fh:read("*a"); fh:close()
	ok(src:find('addHealth, player, "physical", -n', 1, true) ~= nil, "story_items hurt uses physical negative addHealth")
	ok(src:find('addHealth, player, "damage"', 1, true) == nil, "story_items hurt does not pass damage element")
end

print("story_items_test: " .. checks .. " checks ok")
