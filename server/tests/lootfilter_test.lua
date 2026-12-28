-- Run from the server/ folder: luajit tests/lootfilter_test.lua (and lua5.3; CI runs both)
-- Pure logic of the loot filter (lootfilter_core.lua): settings packing and sanitizing, presets, the highlight / dim
-- rules, the routes of the lean loot chain and the filter code (O869), the ray choice with the real lootfilter_config.lua, the corpse reconcile used
-- to grey the loot channel, the reach rule and the labels.
dofile("data/scripts/chaos/lootfilter_core.lua")
local F = ChaosLootFilter
local cfg = dofile("data/scripts/chaos/lootfilter_config.lua")

local function eq(a, b, m)
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local function sameSettings(a, b, m)
	for _, k in ipairs({"highlight", "dim", "lootMin", "lootFrom", "icons", "notify", "tier"}) do
		eq(a[k], b[k], m .. " " .. k)
	end
	for _, c in ipairs(F.CATEGORIES) do
		eq(a.show[c], b.show[c], m .. " show." .. c)
	end
end

-- ---------------------------------------------------------------- rarity table
eq(F.MAX_RARITY, 10, "the highest stored id: Divine")
eq(#F.RARITY, 6, "six rarities an item can carry (Unique is the unique flag)")
eq(F.RARITY[1].name, "Common", "place 1 = Common")
eq(F.RARITY[3].name, "Magic", "place 3 = Magic")
eq(F.RARITY[5].name, "Legendary", "place 5 = Legendary")
eq(F.RARITY[6].name, "Divine", "place 6 = Divine") eq(F.RARITY[6].id, 10, "its stored id is 10")
eq(F.row(7).name, "Legendary", "an old Mythic is Legendary") eq(F.row(15).name, "Divine", "an old Transcendent is Divine")
eq(F.row(0), nil, "none") eq(F.id(9), 5) eq(F.id(12), 10) eq(F.id(0), 0)
eq(F.color({rarity = 8}), "#ffd040", "an old Chaos glows Legendary gold")

-- ---------------------------------------------------------------- packing
local d = F.defaults()
sameSettings(F.unpack(-1), d, "unset storage = defaults")
sameSettings(F.unpack(nil), d, "nil = defaults")
sameSettings(F.unpack(F.pack(d)), d, "defaults round trip")
local s = {highlight = 15, dim = 7, lootMin = 4, lootFrom = 12, show = {equipment = false, currency = true, supplies = false,
	other = true}, icons = false, notify = true, tier = 8}
sameSettings(F.unpack(F.pack(s)), F.sanitize(s), "full round trip")
assert(F.pack(s) < 2 ^ 31, "fits an int32 storage")
eq(F.unpack(F.pack(s)).tier, 8, "the tier rule round trip")
eq(F.unpack(2097152 + 1048576 + 3).tier, 0, "settings saved before the tier rule: off")
eq(F.sanitize({tier = 12}).tier, 8, "clamped")
-- the tier rule: gear with a modifier of that tier or better glows
local tierS = F.sanitize({highlight = 9, tier = 6})
eq(F.classify({rarity = 2, bestTier = 6, category = "equipment"}, tierS), "highlight", "T6 on Uncommon gear glows")
eq(F.classify({rarity = 2, bestTier = 5, category = "equipment"}, tierS), "normal", "T5 does not")
eq(F.classify({rarity = 2, category = "equipment"}, F.sanitize({highlight = 9})), "normal", "rule off")
eq(F.classify({rarity = 5, power = true, category = "equipment"}, F.sanitize({highlight = 9})), "highlight", "a legendary power always glows")
for _, p in ipairs(F.PRESETS) do
	local ps = F.applyPreset(p.key)
	assert(ps, "preset " .. p.key)
	sameSettings(F.unpack(F.pack(ps)), ps, "preset round trip " .. p.key)
end
eq(F.applyPreset("nope"), nil, "unknown preset")

-- ---------------------------------------------------------------- sanitize
local z = F.sanitize({highlight = 99, dim = -3, lootMin = "4", lootFrom = 2.7, show = {supplies = false, bogus = true}, icons = 0})
eq(z.highlight, 10, "clamped high (the highest stored id, Divine)")
eq(z.dim, 0, "clamped low")
eq(z.lootMin, 4, "string number")
eq(z.lootFrom, 2, "floored")
eq(z.show.supplies, false, "category off")
eq(z.show.equipment, true, "missing category = shown")
eq(z.show.bogus, nil, "unknown category dropped")
eq(z.icons, false, "0 = false")
eq(z.notify, true, "missing = default")
sameSettings(F.sanitize("garbage"), d, "non-table = defaults")

-- ---------------------------------------------------------------- classify
local function gear(r) return {id = 2400, rarity = r, category = "equipment", name = "Sword"} end
local hunter = F.applyPreset("hunter") -- highlight 4, dim 2
eq(F.classify(gear(4), hunter), "highlight", "Rare glows under hunter")
eq(F.classify(gear(9), hunter), "highlight", "higher glows")
eq(F.classify(gear(3), hunter), "normal", "Rare is plain")
eq(F.classify(gear(2), hunter), "normal", "Uncommon at the dim line is plain")
eq(F.classify(gear(1), hunter), "dim", "Common dimmed")
eq(F.classify(gear(0), hunter), "dim", "no rarity dimmed")
eq(F.classify({id = 1, unique = true, category = "equipment"}, F.applyPreset("strict")), "highlight", "uniques always glow")
eq(F.classify({id = 29856, orb = true, category = "currency"}, {highlight = 0, dim = 15, show = {currency = false}}),
	"highlight", "orbs always glow, even with currency off")
local strict = F.applyPreset("strict")
eq(F.classify({id = 7618, category = "supplies"}, strict), "dim", "strict dims supplies")
eq(F.classify({id = 2148, category = "currency"}, strict), "normal", "coins shown under strict")
eq(F.classify({id = 1, category = "other"}, strict), "dim", "strict dims other")
local off = F.defaults(); off.show.equipment = false; off.highlight = 5
eq(F.classify(gear(6), off), "highlight", "equipment hidden but Legendary+ still glows")
eq(F.classify(gear(4), off), "dim", "equipment hidden dims the rest")
local noGlow = F.defaults(); noGlow.highlight = 0
eq(F.classify(gear(15), noGlow), "normal", "highlight 0 = no rarity glow")
eq(F.color(gear(5)), "#ffd040", "Legendary colour")
eq(F.color({unique = true, rarity = 5}), F.UNIQUE_COLOR, "unique colour wins")
eq(F.color({orb = true}), F.ORB_COLOR, "orb colour")
eq(F.color(gear(0)), nil, "no colour without rarity")

-- ---------------------------------------------------------------- O869: routes, the one decision of the lean loot chain
-- (the Rarity Autoloot of before is gone: the whole rule set is free, the filter decides per item)
eq(F.autoloot, nil, "the old Rarity Autoloot decision is gone")
local R = F.routeDefaults()
eq(R.supplies .. R.materials .. R.orbs, "showlootloot", "O1195: materials and orbs go to the backpack by default, potions stay")
eq(R.common .. R.uncommon .. R.magic, "showshowshow", "gear below Rare stays in the bag by default")
eq(R.rare, "show", "Rare stays in the bag by default")
eq(R.other, "show", "other loot stays in the bag by default (the fallback)")
eq(#F.ROUTE_ROWS, 8, "eight rows")
local function info(t) t.id = t.id or 1 return t end
-- the rows
eq(F.routeRow(info({gold = true, category = "currency"})), "gold", "a coin")
eq(F.routeRow(info({orb = true, category = "currency"})), "orbs", "an orb")
eq(F.routeRow(info({material = true, category = "other"})), "materials", "a material")
eq(F.routeRow(info({category = "supplies"})), "supplies", "a potion")
eq(F.routeRow(info({category = "other"})), "other", "junk")
eq(F.routeRow(gear(0)), "common", "gear without a rarity is with Common")
eq(F.routeRow(gear(1)), "common") eq(F.routeRow(gear(2)), "uncommon") eq(F.routeRow(gear(3)), "magic") eq(F.routeRow(gear(4)), "rare")
eq(F.routeRow(gear(5)), "fixed", "Legendary always explodes") eq(F.routeRow(gear(10)), "fixed", "Divine always explodes")
eq(F.routeRow(gear(8)), "fixed", "an old Chaos id is Legendary")
eq(F.routeRow(info({unique = true, rarity = 2, category = "equipment"})), "fixed", "a unique")
eq(F.routeRow(info({set = true, rarity = 1, category = "equipment"})), "fixed", "a set piece")
eq(F.routeRow(info({card = true, category = "other"})), "fixed", "a card")
eq(F.routeRow(nil), "other", "no info")
-- the decision
local here = {explodes = true}
eq(F.decide(gear(1), R, here), "show", "Common: show by default")
eq(F.decide(gear(4), R, here), "show", "Rare: show by default")
eq(F.decide(gear(5), R, here), "explode", "Legendary: explode")
eq(F.decide(gear(4), R, {explodes = false}), "show", "Rare in an instance under defaults stays in bag")
eq(F.decide(gear(4), F.sanitizeRoutes({rare = "explode"}), {explodes = false}), "loot", "Rare set to explode in an instance (nothing flies): looted")
eq(F.decide(gear(10), R, {explodes = false}), "loot", "Divine in an instance: looted (O756)")
eq(F.decide(info({gold = true, category = "currency"}), F.sanitizeRoutes({}), here), "loot", "gold is always taken")
eq(F.decide(info({category = "other"}), R, here), "show", "junk stays in the bag")
local sellAll = F.sanitizeRoutes({other = "sell", common = "sell", orbs = "sell", rare = "sell"})
eq(sellAll.orbs, "loot", "an orb row cannot sell: its default")
eq(F.decide(info({category = "other"}), sellAll, here), "sell", "junk sold")
eq(F.decide(info({category = "other"}), sellAll, {explodes = true, sellable = false}), "loot", "no NPC buys it: looted")
eq(F.decide(gear(4), sellAll, here), "sell", "a Rare sold when the player says so")
eq(F.decide(gear(5), sellAll, here), "explode", "a Legendary is never sold")
eq(F.decide(gear(1), sellAll, {explodes = true, onLootList = true}), "loot", "the autoloot list wins over sell")
eq(F.decide(gear(1), R, {explodes = true, onSellList = true}), "sell", "the Auto Seller list sells")
eq(F.decide(gear(1), R, {explodes = true, onLootList = true, onSellList = true}), "loot", "both lists: never destroy a listed item")
eq(F.decide(gear(5), R, {explodes = true, onLootList = true}), "explode", "the list cannot pull a Legendary off the ground")
eq(F.decide(info({orb = true, category = "currency"}), R, {explodes = true, onSellList = true}), "loot", "an orb is never sold")
local hideAll = F.sanitizeRoutes({common = "hide", magic = "explode", supplies = "show", rare = "loot", bogus = "sell"})
eq(F.decide(gear(1), hideAll, here), "hide") eq(F.decide(gear(3), hideAll, here), "explode") eq(F.decide(gear(4), hideAll, here), "loot")
eq(F.decide(info({category = "supplies"}), hideAll, here), "show")
eq(hideAll.bogus, nil, "unknown rows dropped")
eq(F.sanitizeRoutes({common = "burn"}).common, "show", "unknown action: the default")
eq(F.sanitizeRoutes({common = 5}).common, "sell", "a number is the action's place")
eq(F.sanitizeRoutes({common = 0/0}).common, "show", "NaN: the default")
-- the display: a hidden row is dimmed
local hs = F.defaults(); hs.routes = hideAll
eq(F.classify(gear(1), hs), "dim", "a hidden row is dimmed")
eq(F.classify(gear(5), hs), "highlight", "Legendary still glows")
-- packing of the routes
eq(F.unpackRoutes(-1).rare, "show", "unset storage = defaults")
local rt = F.unpackRoutes(F.packRoutes(hideAll))
for _, r in ipairs(F.ROUTE_ROWS) do
	eq(rt[r.key], hideAll[r.key], "routes round trip " .. r.key)
end
assert(F.packRoutes(sellAll) < 2 ^ 25, "24 bits and the mark")
-- O1195: "show" on every row saved before is nobody's choice (a save of the display settings wrote it); saved now, it is one
local allShow = {}
for _, r in ipairs(F.ROUTE_ROWS) do allShow[r.key] = "show" end
eq(F.unpackRoutes(F.packRoutes(allShow) - 2 ^ 24).orbs, "loot", "the old saved default follows the new default")
eq(F.unpackRoutes(F.packRoutes(allShow)).orbs, "show", "show on every row, chosen now, stays")
eq(F.unpackRoutes(F.packRoutes(hideAll) - 2 ^ 24).common, "hide", "an old choice stays")
eq(F.unpackRoutes(7).supplies, "show", "a code 7 (no action) is the default")
-- the presets set the routes
eq(F.applyPreset("leveling").routes.common, "sell", "leveling sells Common gear")
eq(F.applyPreset("leveling").routes.magic, "loot", "leveling loots Magic")
eq(F.applyPreset("endgame").routes.magic, "sell", "endgame sells Magic")
eq(F.applyPreset("hunter").routes.magic, "sell", "the old key hunter is endgame")
eq(F.applyPreset("strict").routes.uncommon, "hide", "strict hides Uncommon")
eq(F.applyPreset("all").routes.supplies, "show", "show all takes only gold")
for _, p in ipairs(F.PRESETS) do
	eq(F.applyPreset(p.key).routes.rare, "explode", "every preset lets Rare fly: " .. p.key)
end
eq(#F.PRESETS, 4, "four presets: leveling, endgame, strict, show all")
-- the filter code
local code = F.encodeCode(F.applyPreset("strict"))
eq(code:sub(1, 4), "LF1-", "the prefix")
eq(#code, 19, "4 + 15 characters")
local back = assert(F.decodeCode("my filter: " .. code .. " enjoy"))
sameSettings(back, F.applyPreset("strict"), "code round trip")
for _, r in ipairs(F.ROUTE_ROWS) do
	eq(back.routes[r.key], F.applyPreset("strict").routes[r.key], "code routes " .. r.key)
end
eq(F.extractCode("nothing here"), nil, "no code in the text")
local bad, why = F.decodeCode(code:sub(1, 18) .. (code:sub(19) == "A" and "B" or "A"))
eq(bad, nil, "a changed character fails the checksum") eq(why, "That loot filter code is damaged.")
eq(select(2, F.decodeCode("LF1-AAA")), "That loot filter code is damaged.", "too short")
eq(select(2, F.decodeCode(42)), "That is not a loot filter code.", "not a string")
for _, p in ipairs(F.PRESETS) do
	local c2 = F.encodeCode(F.applyPreset(p.key))
	eq(F.encodeCode(assert(F.decodeCode(c2))), c2, "stable code " .. p.key)
end
eq(F.encodeCode(F.defaults()) ~= F.encodeCode(F.applyPreset("endgame")), true, "different filters, different codes")
-- the retired fields still sanitize as before (a value saved then reads back), but nothing reads them
eq(F.LOOT_FROM_MAX, 4, "the old floor cap")
eq(F.sanitize({lootFrom = 10}).lootFrom, 4, "a Divine floor saved before reads as Rare")

-- ---------------------------------------------------------------- rays (real config)
eq(cfg.rayMinRarity, 5, "rays from Legendary")
eq(F.rayEffect(gear(4), cfg), nil, "Rare: no ray")
eq(F.rayEffect(gear(0), cfg), nil, "no rarity: no ray")
eq(F.rayEffect(gear(5), cfg), "loot_ray_legendary", "Legendary ray")
eq(F.rayEffect(gear(6), cfg), "loot_ray_legendary", "Exotic shares the band")
eq(F.rayEffect(gear(7), cfg), "loot_ray_legendary", "an old Mythic is Legendary: the same band")
eq(F.rayEffect(gear(12), cfg), "loot_ray_divine", "an old Celestial is Divine")
eq(F.rayEffect(gear(10), cfg), "loot_ray_divine", "Divine band")
eq(F.rayEffect(gear(15), cfg), "loot_ray_divine", "an old Transcendent is Divine: no violet band any more")
eq(F.rayEffect({unique = true, rarity = 0}, cfg), "loot_ray_unique", "unique ray")
eq(F.rayEffect({unique = true}, {rayUniques = false, rayMinRarity = 5, rayBands = cfg.rayBands}), nil, "uniques switched off")
eq(F.rayEffect(gear(5), {rayMinRarity = 8, rayBands = cfg.rayBands}), nil, "threshold is one value")
eq(F.rayEffect({id = 29856, orb = true, rarity = 0}, cfg), nil, "orbs: no ray")
eq(F.rayEffect({set = true, rarity = 4}, cfg), "loot_ray_unique", "a set piece of Rare rays as a unique (O677)")
eq(F.rayEffect(gear(5), {rayMinRarity = 1, rayBands = {{from = 1, effect = "x"}}}), "x", "a Legendary may ray under any threshold")
eq(F.rayEffect(gear(3), {rayMinRarity = 1, rayBands = {{from = 1, effect = "x"}}}), nil, "Magic never rays, whatever the config (O677 floor)")

-- ---------------------------------------------------------------- loot beams (real config)
eq(cfg.beams, true, "the client draws loot beams")
eq(cfg.rayEffects, false, "the old ray map effects are off")
eq(cfg.beamMinRarity, 5, "beams from Legendary (O677)")
eq(F.beamCandidate(gear(1), cfg), false, "Common gear never beams (O677)")
eq(F.beamCandidate(gear(2), cfg), false, "Uncommon never beams")
eq(F.beamCandidate(gear(3), cfg), false, "Magic never beams")
eq(F.beamCandidate(gear(4), cfg), false, "Rare never beams")
eq(F.beamCandidate(gear(5), cfg), true, "Legendary beams")
eq(F.beamCandidate(gear(3), {beamMinRarity = 1}), false, "Magic never beams, whatever the config says (floor 5)")
eq(F.beamCandidate({set = true, rarity = 4}, cfg), true, "a set piece of Rare beams")
eq(F.beamCandidate({set = true, rarity = 0}, cfg), true, "a set piece with no rarity beams")
eq(F.beamCandidate({set = true, unique = true}, {beamUniques = false}), true, "a set piece beams even with beamUniques off")
eq(F.beamCandidate(gear(10), cfg), true, "Divine may beam")
eq(F.beamCandidate(gear(0), cfg), false, "no rarity: no beam")
eq(F.beamCandidate({unique = true, rarity = 0}, cfg), true, "uniques beam")
eq(F.beamCandidate({power = true, rarity = 0}, cfg), true, "a legendary power beams")
eq(F.beamCandidate({orb = true, rarity = 0}, cfg), false, "orbs never beam (O677)")
eq(F.beamCandidate({orb = true}, {beamOrbs = true}), false, "orbs never beam, an old config key changes nothing")
eq(F.beamCandidate({unique = true}, {beamUniques = false}), false, "uniques off")
eq(F.beamCandidate(gear(4), {beamMinRarity = 5}), false, "below the minimum")
eq(F.beamCandidate(nil, cfg), false, "no info")
do
	local entries = {{info = {category = "currency", id = 2148}, count = 50}, {info = gear(5), count = 1},
		{info = {unique = true}, count = 1}, {info = gear(2), count = 1}}
	local list = F.beamItems(entries, {50, 1, 1, 1}, cfg)
	eq(table.concat(list, ","), "2,3", "coins never beam; Uncommon gear neither; the rest in entry order")
	eq(table.concat(F.beamItems(entries, {50, 0, 1, 0}, cfg), ","), "3", "looted entries drop out")
	eq(#F.beamItems(entries, {50, 0, 0, 0}, cfg), 0, "nothing left: the beam ends")
	eq(#F.beamItems(nil, nil, cfg), 0, "no entries")
end

-- ---------------------------------------------------------------- reconcile (greying the loot channel)
local a = {sig = "2148:0:", count = 50}
local b = {sig = "2400:3:", count = 1}
local c = {sig = "2400:3:", count = 1}
local u = {sig = F.signature({id = 2400, rarity = 0, unique = true, name = "Soulreaper"}), count = 1}
local left = F.reconcile({a, b, c, u}, {["2148:0:"] = 50, ["2400:3:"] = 2, [u.sig] = 1})
eq(table.concat(left, ","), "50,1,1,1", "all there")
left = F.reconcile({a, b, c, u}, {["2148:0:"] = 20, ["2400:3:"] = 1})
eq(table.concat(left, ","), "20,1,0,0", "partial stack, one of two identical swords, unique gone")
left = F.reconcile({a, b}, {})
eq(table.concat(left, ","), "0,0", "corpse empty")
left = F.reconcile({a}, {["2148:0:"] = 80})
eq(left[1], 50, "never more than dropped")
assert(F.signature({id = 2400, rarity = 3}) ~= F.signature({id = 2400, rarity = 4}), "rarity is part of the key")
assert(F.signature({id = 2400, unique = true, name = "A"}) ~= F.signature({id = 2400}), "unique differs from plain")

-- ---------------------------------------------------------------- reach, labels, drop lines
local r = cfg.reach
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 107, y = 95, z = 7}, r), true, "edge of the screen")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 108, y = 100, z = 7}, r), false, "too far east")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 100, y = 106, z = 7}, r), false, "too far south")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 100, y = 100, z = 6}, r), false, "other floor")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 103, y = 100, z = 7}, r, false), false, "no loot through a wall")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 103, y = 100, z = 7}, r, true), true, "in clear sight")
eq(F.inReach({x = 100, y = 100, z = 7}, {x = 101, y = 101, z = 7}, r, false), true, "next to the player: always")
eq(F.label({name = "Dawnforged Helmet", rarity = 5}), "[Legendary] Dawnforged Helmet", "label")
eq(F.label({name = "Soulreaper", rarity = 5, unique = true}), "[Unique] Soulreaper", "unique label")
eq(F.label({name = "gold coin"}), "gold coin", "plain label")
eq(F.dropLine({name = "Dawnforged Helmet", rarity = 5, category = "equipment"}, hunter), "Rare drop: [Legendary] Dawnforged Helmet",
	"rare drop line")
eq(F.dropLine({name = "Sword", rarity = 3, category = "equipment"}, hunter), nil, "below the highlight: no line")
eq(F.dropLine({name = "Orb of Upheaval", orb = true, count = 2, category = "currency"}, hunter), nil, "orbs: no line")
eq(F.dropLine({name = "Soulreaper", unique = true, category = "equipment"}, hunter), "Unique drop: [Unique] Soulreaper", "unique line")
local quiet = F.applyPreset("hunter"); quiet.notify = false
eq(F.dropLine({name = "X", rarity = 9, category = "equipment"}, quiet), nil, "notify off")

-- ---------------------------------------------------------------- rule counters and sounds
local rs = F.sanitize({highlight = 5, tier = 6})
local function hitList(info, set)
	return table.concat(F.ruleHits(info, set or rs), ",")
end
eq(hitList({unique = true, rarity = 9, power = true, category = "equipment"}), "unique", "a unique counts once, as unique")
eq(hitList({rarity = 6, power = true, bestTier = 7, category = "equipment"}), "power,rarity,tier", "every rule it matches")
eq(hitList({rarity = 4, bestTier = 5, category = "equipment"}), "", "below both thresholds")
eq(hitList({rarity = 9, category = "equipment"}, F.sanitize({highlight = 0, tier = 0})), "", "rarity and tier rules off")
eq(hitList({orb = true, count = 3, category = "currency"}), "orb", "orb")
eq(hitList({rarity = 9, category = "supplies"}), "", "only gear counts for rarity")
local hits = F.countHits({{orb = true, count = 3, category = "currency"}, {rarity = 5, category = "equipment"},
	{unique = true, category = "equipment"}, {rarity = 1, category = "equipment"}, {orb = true, category = "currency"}}, rs)
eq(hits.orb, 4, "orbs counted as items (a stack of 3 and one)")
eq(hits.rarity, 1, "one Legendary")
eq(hits.unique, 1, "one unique")
eq(hits.tier, nil, "no tier hit")
local c = F.addCounts(F.counts(nil), hits)
eq(c.orb .. "/" .. c.rarity .. "/" .. c.power, "4/1/0", "added")
F.addCounts(c, {orb = 2, bogus = 9})
eq(c.orb, 6, "added again")
eq(c.bogus, nil, "unknown rule ignored")
eq(F.addCounts({orb = 1999999999}, {orb = 5}).orb, 2000000000, "capped below the int32 limit")
eq(F.counts({orb = -4, tier = 2.6}).orb .. "/" .. F.counts({tier = 2.6}).tier, "0/2", "counts read clean")

local sd = F.soundDefaults()
local snd = F.unpackSound(F.packSound(sd))
eq(snd.rules.unique .. snd.rules.power .. snd.rules.rarity .. "/" .. snd.vol .. "/" .. tostring(snd.mute) .. tostring(snd.hunt),
	"510/70/falsetrue", "defaults round trip")
eq(F.unpackSound(-1).vol, 70, "unset storage = defaults")
local full = {rules = {unique = 5, power = 4, rarity = 3, tier = 2, orb = 1}, vol = 100, mute = true, hunt = false}
local back = F.unpackSound(F.packSound(full))
eq(back.rules.unique .. back.rules.power .. back.rules.rarity .. back.rules.tier .. back.rules.orb, "54321", "every rule round trip")
eq(back.vol .. tostring(back.mute) .. tostring(back.hunt), "100truefalse", "volume, mute, hunt")
assert(F.packSound(full) < 2 ^ 31, "sound settings fit an int32 storage")
local bad = F.sanitizeSound({rules = {unique = 99, orb = -1, tier = "x", bogus = 3}, vol = 400, mute = "1"})
eq(bad.rules.unique .. bad.rules.orb .. bad.rules.tier .. "/" .. bad.vol .. tostring(bad.mute), "000/100true", "client input clamped")
eq(bad.rules.bogus, nil, "unknown rule dropped")

eq(F.pickSound({orb = 2, unique = 1}, sd), "fanfare", "the first rule in priority order with a sound")
eq(select(2, F.pickSound({orb = 2, unique = 1}, sd)), "unique", "and its rule")
eq(F.pickSound({orb = 2}, sd), nil, "orbs have no sound by default")
eq(F.pickSound({power = 1, rarity = 1}, F.sanitizeSound({rules = {power = 0, rarity = 3}})), "ping", "a rule without sound is skipped")
eq(F.pickSound({unique = 1}, F.sanitizeSound({mute = true})), nil, "mute all")
eq(F.pickSound({unique = 1}, F.sanitizeSound({vol = 0})), nil, "volume 0")
eq(F.pickSound({}, sd), nil, "nothing matched")

local plan = F.resetPlan("session")
eq(#plan.rules .. tostring(plan.session) .. tostring(plan.total), "5truefalse", "reset the session of every rule")
plan = F.resetPlan("all", "orb")
eq(plan.rules[1] .. #plan.rules .. tostring(plan.session) .. tostring(plan.total), "orb1truetrue", "reset one rule")
eq(F.resetPlan("total").total, true, "reset totals")
eq(F.resetPlan("everything"), nil, "unknown scope")
eq(F.resetPlan("all", "bogus"), nil, "unknown rule")
eq(cfg.soundStorage >= 7100500 and cfg.soundStorage <= 7100509 and cfg.totalStorageBase + #F.RULES - 1 <= 7100509, true,
	"storages inside the loot filter's reserved range")
eq(cfg.totalStorageBase > cfg.soundStorage, true, "no overlap")
eq(cfg.routeStorage > cfg.totalStorageBase + #F.RULES - 1 and cfg.routeStorage <= 7100509, true,
	"O869: the routes storage is in the reserved range, after the counters")

-- ---------------------------------------------------------------- the monster icon of a loot row
local shaders = F.parseShaders('<shaders>\n <shader id="1" name="blue_loohs" premium="no" />\n'
	.. '   <shader id="14" name="orange_energizer" premium="no" />\n<shader id="x" name="bad" /><shader id="3" name="" /></shaders>')
eq(shaders[1] .. "/" .. shaders[14], "blue_loohs/orange_energizer", "shader names by id")
eq(shaders[3], nil, "empty name skipped")
eq(next(F.parseShaders(nil)), nil, "no file")
local lk = F.look({lookType = 34, lookHead = 10, lookBody = 20, lookLegs = 30, lookFeet = 40, lookAddons = 3, lookMount = 368})
eq(lk.type .. "," .. lk.head .. "," .. lk.body .. "," .. lk.legs .. "," .. lk.feet .. "," .. lk.addons, "34,10,20,30,40,3",
	"a creature look in the client's outfit names")
eq(lk.mount, nil, "no mount on an item sized icon")
eq(lk.auxType, nil, "no item look")
eq(lk.shader, nil, "no shader")
lk = F.look({lookType = 0, lookTypeEx = 2148}, shaders)
eq(lk.type .. "/" .. lk.auxType, "0/2148", "an item look goes as auxType")
eq(F.look({lookType = 1203, lookShader = 14}, shaders).shader, "orange_energizer", "a tier shader by name")
eq(F.look({lookType = 1203, lookShader = 99}, shaders).shader, nil, "an unknown shader is left out")
eq(F.look({lookType = 0, lookTypeEx = 0}), nil, "no look")
eq(F.look({lookType = 0}, nil, {lookType = 35}).type, 35, "falls back to the monster type's look")
eq(F.look(nil, nil, {lookType = 0}), nil, "no look anywhere")
eq(F.look({lookType = 99999, lookHead = -4}), nil, "out of range")
eq(F.look({lookType = 40, lookHead = 400}).head, 0, "colour out of range")

-- the sweep's decay check in shares and the corpse fingerprint (load test with area classes, server/README.md)
local due = {}
for tick = 0, 4 do
	for id = 1, 20 do
		if F.decayDue(id, tick, 5, false) then
			due[id] = (due[id] or 0) + 1
		end
	end
end
local once = true
for id = 1, 20 do
	once = once and due[id] == 1
end
eq(once, true, "every tracked kill is due exactly once in decayCheckEvery sweeps")
local n = 0
for id = 1, 20 do
	if F.decayDue(id, 7, 5, false) then n = n + 1 end
end
eq(n, 4, "a sweep takes a fifth of them")
eq(F.decayDue(3, 1, 5, true), true, "a kill with a ray is due every sweep")
eq(F.decayDue(3, 1, 0, false), true, "every = 0: every sweep")
eq(F.decayDue(4, 4, 1, nil), true, "every = 1: every sweep")
eq(F.fingerprint({{2148, 30}, {2666, 1}}), "2148:30,2666:1", "fingerprint: ids and counts in order")
eq(F.fingerprint({}), "", "empty corpse")
eq(F.fingerprint(nil), "", "no list")
eq(F.fingerprint({{2148, 30}}) ~= F.fingerprint({{2148, 29}}), true, "a count taken changes it")

print("lootfilter tests OK")
