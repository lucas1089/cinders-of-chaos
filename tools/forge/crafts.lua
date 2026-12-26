-- Cinders Forge, crafting and collections (O1159): what a thing asks of a player, by the server's own configs and rules. Run from a server/
-- folder: crafts.lua FOLDER_OF_THIS_FILE OVERLAY LEVEL (OVERLAY: a folder whose data/... files are read first, or "-"). Prints one JSON:
-- {level, kills, gold, mix, rows = {{sys, key, name, tries?, kills?, boss?, gold?, hours, note = {...}?}, ...}, off = {sys = true}}.
-- Per hour: the kills and the gold of common hunting at LEVEL (gold_faucets_balance_config.lua, hunt_gold_config.lua). No item find, no event.
local J = dofile(arg[1] .. "/jsonout.lua")
local over, LEVEL = arg[2], tonumber(arg[3])
local plain = dofile
function dofile(p)
	if over ~= "-" then
		local f = io.open(over .. "/" .. p, "rb")
		if f then
			f:close()
			return plain(over .. "/" .. p)
		end
	end
	return plain(p)
end
if arg[4] then -- derive P RAMP SHIFT: the guarantee of a chance, by the server's rule
	dofile("data/scripts/chaos/chase_pity_core.lua")
	print(ChaosChasePityCore.deriveN(tonumber(arg[4]), tonumber(arg[5]), tonumber(arg[6])))
	return
end
local TIERS = {"normal", "magic", "rare", "legendary"}
local C, L = "data/scripts/chaos/", "data/lib/"
local function lin(points, x)
	local last = points[1]
	for _, p in ipairs(points) do
		if x <= p[1] then
			if p[1] == last[1] then return p[2] end
			return last[2] + (p[2] - last[2]) * (x - last[1]) / (p[1] - last[1])
		end
		last = p
	end
	return last[2]
end
dofile(C .. "chaos_constants.lua")
local layer, gems, loot = dofile(L .. "chaos_craftlayer_config.lua"), dofile(L .. "chaos_gems_config.lua"), dofile(C .. "loot_config.lua")
local kph = lin(dofile(C .. "gold_faucets_balance_config.lua").huntKills, LEVEL)
local gph = lin(dofile(C .. "hunt_gold_config.lua").hunting, LEVEL)
local rows, off = {}, {}
local function row(sys, key, name, t)
	t.sys, t.key, t.name = sys, key, name
	t.hours = t.hours or ((t.kills or 0) / kph + (t.gold or 0) / gph)
	rows[#rows + 1] = t
	return t
end

-- the kinds of monsters among the kills of a hunt: the spawn roll, and the ambush copies that die too (monster_tiers.lua cfg)
local f = assert(io.open(C .. "monster_tiers.lua", "rb"))
local text = f:read("*a")
f:close()
local function numbers(name)
	local out = {}
	for k, v in assert(text:match("\n%s*" .. name .. " = (%b{})"), name):gmatch("(%w+) = (%d+)") do out[k] = tonumber(v) end
	return out
end
local spawn, ambush, copy = numbers("spawnChance"), numbers("ambush"), numbers("ambushTier")
local mix = {magic = spawn.magic / 10000, rare = spawn.rare / 10000, legendary = spawn.legendary / 10000}
mix.normal = 1 - mix.magic - mix.rare - mix.legendary
local extra, weights = 0, copy.magic + copy.rare + copy.legendary
for _, tier in ipairs(TIERS) do extra = extra + mix[tier] * (ambush[tier] or 0) / 10000 end
for _, tier in ipairs(TIERS) do mix[tier] = (mix[tier] + extra * (copy[tier] or 0) / weights) / (1 + extra) end
local function perKill(chance)
	local sum = 0
	for _, tier in ipairs(TIERS) do sum = sum + mix[tier] * math.min(10000, chance[tier] or 0) / 10000 end
	return sum
end
local function drop(sys, key, name, chance, each, more)
	local p = perKill(chance) * (each or 1)
	local t = more or {}
	t.kills = p > 0 and 1 / p or nil
	if p <= 0 then t.hours = -1 end
	if chance.boss and chance.boss > 0 then t.boss = 1 / (math.min(10000, chance.boss) / 10000 * (each or 1)) end
	return row(sys, key, name, t)
end

for _, e in ipairs(loot.currency.entries) do
	drop("orbs", "orb" .. e.id, e.name, e.chance, 1, {gate = LEVEL < loot.currency.minMonsterLevel and loot.currency.minMonsterLevel or nil})
end

-- gems: three make one of the next quality; a chosen kind is one of seven
local band = gems.drop.levelWeights[#gems.drop.levelWeights][2]
for _, r in ipairs(gems.drop.levelWeights) do
	if LEVEL <= r[1] then band = r[2] break end
end
local total, chipped = 0, 0
for i, w in ipairs(band) do total = total + w end
for _, tier in ipairs(TIERS) do
	local share, up = mix[tier]
	up = (gems.drop.tierUp[tier] or 0) / 100
	for i, w in ipairs(band) do
		local worth = 3 ^ (i - 1)
		if i < #band then worth = worth * (1 + 2 * up) end
		chipped = chipped + share * math.min(10000, gems.drop.chance[tier] or 0) / 10000 * w / total * worth
	end
end
for i, name in ipairs(gems.tiers) do
	local need = 3 ^ (i - 1)
	row("gems", "gem" .. i, name, {kills = need * #gems.types / chipped, tries = need, gold = 0, out = gems.removeCost[i]})
end

for i, t in ipairs(layer.essences.tiers) do
	local gate = LEVEL < t.minLevel and t.minLevel or LEVEL > t.maxLevel and -t.maxLevel or nil
	drop("essences", "essence" .. i, t.name, layer.essences.drop, 1 / #layer.essences.families, {gold = t.gold, gate = gate})
end
for _, r in ipairs(layer.runes.list) do
	drop("runes", r.key, r.name, layer.runes.drop, 1 / #layer.runes.list, {gate = LEVEL < layer.runes.minLevel and layer.runes.minLevel or nil, out = layer.runes.removeCost})
end
for _, r in ipairs(layer.recipes) do
	if type(r.gold) == "table" then
		for _, part in ipairs(J.sorted(r.gold)) do row("cube", r.key .. "_" .. part, r.key, {gold = r.gold[part], tries = r.slots}) end
	elseif r.key ~= "imbue" then -- its price is the essence's
		row("cube", r.key, r.key, {gold = r.gold or 0, tries = r.slots})
	end
end

dofile(C .. "chase_pity_core.lua")
local PK, pity = ChaosChasePityCore, dofile(C .. "chase_pity_config.lua")
local forge = dofile(C .. "rarityforge_config.lua")
off.rarityforge = not forge.enabled or nil
local sum, anyEssence = 0, perKill(layer.essences.drop)
local RARITY = {"Common", "Uncommon", "Magic", "Rare", "Legendary", "Divine"}
for i, s in ipairs(forge.steps) do
	local tries = 1
	if i == #forge.steps then
		local src = PK.source(pity, forge.divine.pity)
		tries = PK.meanEvents(forge.divine.chance, src.n, src.ramp or pity.ramp or 0.25)
	end
	local gold = s.gold * (1 + 100 / forge.ilvlDiv) * tries
	local r = row("rarityforge", "step" .. i, RARITY[i] .. " > " .. RARITY[i + 1], {gold = gold, tries = tries, kills = s.count * tries / anyEssence, essence = layer.essences.tiers[s.tier].name, count = s.count})
	sum = sum + r.hours
	r.sum = sum
end

local tro = dofile(C .. "trophies_config.lua")
off.trophies = not tro.enabled or nil
local spent = 0
for g, name in ipairs(tro.grades) do
	local bronze = tro.fuse.copies ^ (g - 1)
	if g > 1 then spent = spent * tro.fuse.copies + tro.fuse.gold[g - 1] end
	local kills = tro.drop.first and 1 + (bronze - 1) / tro.drop.chance or bronze / tro.drop.chance
	row("trophies", "grade" .. g, name, {tries = bronze, boss = kills, gold = spent})
end

local jew = dofile(C .. "tree_jewels_config.lua")
off.jewels = not jew.enabled or nil
for g, grade in ipairs(jew.grades) do
	local nextGrade = jew.grades[g + 1]
	local gate = LEVEL < grade.minLevel and grade.minLevel or nextGrade and LEVEL >= nextGrade.minLevel and -(nextGrade.minLevel - 1) or nil
	drop("jewels", "any" .. g, grade.name, jew.drop.chance, 1, {gate = gate})
	drop("jewels", "one" .. g, grade.name .. " *", jew.drop.chance, 1 / #jew.kinds, {gate = gate})
end

local alb = dofile(C .. "soulalbum_config.lua")
off.album = not alb.enabled or nil
local bcfg = dofile(C .. "bestiary_config.lua")
dofile(C .. "soulalbum_core.lua")
dofile(C .. "bestiary_core.lua")
for _, d in ipairs(bcfg.difficulties) do
	local th = ChaosBestiaryCore.thresholds(d, 20, bcfg, 1)
	local kps = ChaosSoulAlbumCore.killsPerSoul(alb, {th = th})
	row("album", d.key, d.key, {kills = kps, tries = alb.page.slots, sum = kps * alb.page.slots / kph, dust = alb.dust.soulPrice[d.key]})
end
local cards, deck = {}, dofile(C .. "cards_config.lua")
for id, c in pairs(deck.cards) do cards[#cards + 1] = {id = id, tier = c.tier, kind = c.kind, spell = c.spell, element = c.element, secs = c.secs, pct = c.pct} end
table.sort(cards, function(a, b) return a.id < b.id end)
print(J.json({cards = cards, level = LEVEL, kills = kph, gold = gph, mix = J.map(mix), rows = rows, off = J.map(off)}))
