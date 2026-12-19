-- Deterministic crafting (O870): the essences and the Recipe Cube, pure logic on top of data/lib/chaos_crafting.lua.
-- The engine side is craftcube.lua (extended opcode ChaosOpcodes.craftCube, the window game_craftcube); the socket runes are
-- gems of data/lib/chaos_gems.lua. Numbers: data/lib/chaos_craftlayer_config.lua. server/README.md "Deterministic crafting
-- (O870)". Tested by server/tests/craftcube_test.lua against a mocked item (luajit and lua5.3). Lua 5.1 / LuaJIT and 5.3.
--
--   K.essenceOf(id)                 {family, familyIndex, tier, def} of an essence server id, or nil
--   K.essenceCheck(item, essId)     true, plan | false, reason: what an imbue would do (the family's modifier, its tier)
--   K.describe(item, opts)          the facts of one cube input (opts.locked = fn(item) -> bool, opts.count)
--   K.match(inputs, choice)         true, plan | false, reason: the recipe the inputs fit (choice.recipe, choice.element)
--   K.apply(plan, items)            true, result | false, reason: the change on the items (the target item changed or remade
--                                   in place; result.give = {{id, count, level}} to hand out, result.consume = {{i, n}})
--   K.rollDrop(tier, level, scale)  the essence and rune drops of one kill (server ids, installed ones only); K.lootDrop
--   K.info()                        the numbers the window shows (recipes, essences, runes): numbers and keys only

ChaosCraftCube = ChaosCraftCube or {}
local K = ChaosCraftCube

if not ChaosCrafting then
	dofile("data/lib/chaos_crafting.lua")
end
local C = ChaosCrafting
local M = ChaosItemMods
local G = ChaosGems
K.config = dofile("data/lib/chaos_craftlayer_config.lua")
local cfg = K.config
local E = cfg.essences

K.TIERS = #E.tiers
K.FAMILIES = #E.families
K.familyByKey = {}
for i, f in ipairs(E.families) do
	f.index = i
	K.familyByKey[f.key] = f
end
K.recipeByKey = {}
for _, r in ipairs(cfg.recipes) do
	K.recipeByKey[r.key] = r
end

-- random source of the pack recipes (the modifier rolls use ChaosCrafting.random); tests replace it
K.random = function(a, b)
	return math.random(a, b)
end

-- ---------------------------------------------------------------------------------------------------------------
-- essences
-- ---------------------------------------------------------------------------------------------------------------
function K.essenceId(familyIndex, tier)
	return cfg.firstEssence + (familyIndex - 1) * K.TIERS + (tier - 1)
end
K.lastEssence = K.essenceId(K.FAMILIES, K.TIERS)

function K.essenceOf(id)
	id = tonumber(id)
	if not id or id < cfg.firstEssence or id > K.lastEssence or id ~= math.floor(id) then
		return nil
	end
	local n = id - cfg.firstEssence
	local fi, tier = math.floor(n / K.TIERS) + 1, n % K.TIERS + 1
	return {family = E.families[fi], familyIndex = fi, tier = tier, def = E.tiers[tier]}
end

function K.isEssence(id)
	return K.essenceOf(id) ~= nil
end

-- "Lucid Essence of Flame"
function K.essenceName(id)
	local e = K.essenceOf(id)
	if not e then
		return "unknown essence"
	end
	return string.format("%s Essence of %s", e.def.name, e.family.name)
end

-- the item type of an item (nil without the engine's ItemType)
local function typeOf(item)
	if type(ItemType) ~= "function" or not item then
		return nil
	end
	local ok, it = pcall(ItemType, item:getId())
	return ok and it or nil
end

-- the affix row of a family for this item: the first of its `mods` the item's kind may roll (and its own gates allow)
function K.familyAffix(family, item)
	local kind = M.kindOf(item)
	if not kind then
		return nil
	end
	local it = typeOf(item)
	for _, key in ipairs(family.mods) do
		local a = C.affixOf(M.attr(key))
		if a and M.allowed(a, kind, it) then
			return a
		end
	end
	return nil
end

K.reasons = {
	notGear = "This item cannot carry modifiers.",
	unique = "Unique items cannot be changed by essences.",
	stack = "Put a single item in the cube.",
	ruined = "This item is ruined: nothing can change it any more.",
	corrupted = "This item is corrupted: nothing can change it any more.",
	hasBound = "Bound modifiers stop this: use an Orb of Erasure first.",
	higherRarity = "This item has a higher rarity than the essence gives.",
	noFamilyMod = "This essence has no modifier for this kind of item.",
	notEssence = "That is not an essence.",
	noRecipe = "These items fit no recipe.",
	unknownRecipe = "Unknown recipe.",
	needThree = "This recipe needs three items.",
	topTier = "The best essences do not combine.",
	needRare = "This recipe takes three Rare items of one kind.",
	sameKind = "The three items must be of the same kind.",
	chooseElement = "Choose an element first.",
	sameUnique = "This recipe takes three copies of the same unique.",
	uniqueSockets = "This unique has its sockets already.",
	pairOff = "Pack items are not in the game yet.",
	samePack = "This recipe takes three pack items of one kind and one loot tier.",
	topPack = "Boss pieces do not combine further.",
	noTarget = "There is no piece of the next tier for these items.",
	sameSet = "This recipe takes three pieces of one pack set.",
	locked = "A locked item cannot go into the cube.",
	gems = "Take the gems and runes out of the items the cube uses up first.",
	excluded = "This item cannot be changed."
}

-- the checks every changed item passes (the orbs' common ones)
local function changeable(item)
	if not item or not C.isGear(item) then
		return false, "notGear"
	end
	if C.config.excludedItems[item:getId()] then
		return false, "excluded"
	end
	if C.isUnique(item) then
		return false, "unique"
	end
	if C.hasFixedValues and C.hasFixedValues(item) then
		return false, "fixed"
	end
	local okCount, count = pcall(function() return item:getCount() end)
	if okCount and tonumber(count) and count > 1 then
		return false, "stack"
	end
	if M.isRuined(item) then
		return false, "ruined"
	end
	if M.isCorrupted(item) then
		return false, "corrupted"
	end
	if C.bindCount(C.readMods(item)) > 0 then
		return false, "hasBound"
	end
	return true
end

-- the reroll of an item into `rarity` with one modifier of `family` at `modTier` (capped by the item level).
-- Returns true, plan {affix, tier, rarity, level} or false, reason.
local function rerollPlan(item, family, modTier, rarity, level)
	local ok, why = changeable(item)
	if not ok then
		return false, why
	end
	if ChaosRarity.rank(C.rarityOf(item)) > ChaosRarity.rank(rarity) then
		return false, "higherRarity"
	end
	local affix = K.familyAffix(family, item)
	if not affix then
		return false, "noFamilyMod"
	end
	level = level or C.orbLevel(item)
	local tier = math.min(modTier, M.maxTierFor(level))
	tier = math.max(tier, affix.minTier or 1)
	return true, {affix = affix, tier = tier, rarity = rarity, level = level, family = family}
end

function K.essenceCheck(item, essId)
	local e = K.essenceOf(essId)
	if not e then
		return false, "notEssence"
	end
	return rerollPlan(item, e.family, e.def.modTier, e.def.rarity)
end

-- remake the item as a fresh copy (sockets, gems, quality, lock and veil survive: ChaosCrafting.recreate), then the
-- forge of ChaosCrafting.forge with the family's modifier written first. Returns the new item, the guaranteed modifier.
function K.reroll(item, plan)
	local newItem, err = C.recreate(item, 0, plan.level)
	if not newItem then
		return nil, err
	end
	local rarity = plan.rarity
	newItem:setCustomAttribute("rarity", rarity)
	newItem:setCustomAttribute(M.ILVL, plan.level)
	newItem:setCustomAttribute("combatPowerLevel", plan.level)
	C.applyBaseBonus(newItem, rarity, plan.level)
	local m = C.writeAffix(newItem, plan.affix, plan.tier)
	C.rollAffixes(newItem, rarity, plan.level, M.modCount(rarity) - 1, C.random)
	C.rewriteDescription(newItem)
	return newItem, m
end

-- ---------------------------------------------------------------------------------------------------------------
-- pack items (client pair 100, data/lib/chaos_item_packs.lua)
-- ---------------------------------------------------------------------------------------------------------------
local function packs()
	if ChaosItemPacks == nil then
		local ok, m = pcall(dofile, "data/lib/chaos_item_packs.lua")
		ChaosItemPacks = ok and type(m) == "table" and m or false
	end
	return ChaosItemPacks or nil
end
K.packs = packs

K.NEXT_TIER = {hunt = "chest", chest = "boss"}
local NOT_GEAR = {container = true, tool = true, light = true}

local function setOf(id)
	local r = K.recipeByKey.packset
	for _, s in ipairs(r and r.sets or {}) do
		for _, sid in ipairs(s.ids) do
			if sid == id then
				return s
			end
		end
	end
	return nil
end
K.setOf = setOf

-- the pack pieces a packtier result may be: kind, the next tier, level at most levelMult x the highest input
function K.packTargets(kind, tier, maxLevel)
	local P = packs()
	local nextTier = K.NEXT_TIER[tier]
	if not P or not nextTier then
		return {}
	end
	local cap = maxLevel * (K.recipeByKey.packtier.levelMult or 1)
	local out = {}
	for _, p in ipairs(P.tier(nextTier)) do
		if p.kind == kind and p.level <= cap then
			out[#out + 1] = p
		end
	end
	return out
end

-- ---------------------------------------------------------------------------------------------------------------
-- inputs and recipes
-- ---------------------------------------------------------------------------------------------------------------
-- the facts of an input item the recipes read
function K.describe(item, opts)
	local id = item:getId()
	local okCount, count = pcall(function() return item:getCount() end)
	local d = {id = id, count = okCount and tonumber(count) or 1, essence = K.essenceOf(id)}
	d.gear = C.isGear(item)
	if d.gear then
		d.kind = M.kindOf(item)
		d.unique = C.isUnique(item)
		d.rarity = C.rarityOf(item)
		d.rank = ChaosRarity.rank(d.rarity)
		d.level = C.orbLevel(item)
		d.gems = G.read(item).filled
	end
	local P = packs()
	d.pack = P and P.piece(id) or nil
	d.set = setOf(id)
	d.locked = opts and opts.locked and opts.locked(item) or false
	return d
end

local function goldOf(r, key)
	if type(r.gold) == "table" then
		return r.gold[key] or 0
	end
	return r.gold or 0
end

-- every input the recipe uses up must be free of gems and locks
local function consumable(inputs, from)
	for i = from or 1, #inputs do
		if inputs[i].locked then
			return false, "locked"
		end
		if (inputs[i].gems or 0) > 0 then
			return false, "gems"
		end
	end
	return true
end

local matchers = {}

-- 1 gear + 1 essence, in either order
function matchers.imbue(inputs, items)
	if #inputs ~= 2 then
		return false, "noRecipe"
	end
	local gi, ei = 1, 2
	if inputs[1].essence then
		gi, ei = 2, 1
	end
	if not inputs[ei].essence then
		return false, "notEssence"
	end
	if inputs[gi].essence or not inputs[gi].gear then
		return false, "notGear"
	end
	if inputs[gi].locked or inputs[ei].locked then
		return false, "locked"
	end
	local ok, plan = K.essenceCheck(items[gi], inputs[ei].id)
	if not ok then
		return false, plan
	end
	plan.recipe, plan.target = "imbue", gi
	plan.consume = {{i = ei, n = 1}}
	plan.gold = inputs[ei].essence.def.gold or 0
	plan.essence = inputs[ei].id
	return true, plan
end

-- three essences of one id (stacks count by their size)
function matchers.essence(inputs)
	local id = inputs[1] and inputs[1].id
	local e = K.essenceOf(id)
	if not e then
		return false, "notEssence"
	end
	local total = 0
	for _, d in ipairs(inputs) do
		if d.id ~= id then
			return false, "notEssence"
		end
		if d.locked then
			return false, "locked"
		end
		total = total + d.count
	end
	if total < 3 then
		return false, "needThree"
	end
	if e.tier >= K.TIERS then
		return false, "topTier"
	end
	local consume, left = {}, 3
	for i, d in ipairs(inputs) do
		local n = math.min(left, d.count)
		if n > 0 then
			consume[#consume + 1] = {i = i, n = n}
			left = left - n
		end
	end
	return true, {recipe = "essence", consume = consume, gold = goldOf(K.recipeByKey.essence),
		give = {{id = K.essenceId(e.familyIndex, e.tier + 1), count = 1}}}
end

local function threeGear(inputs)
	if #inputs ~= 3 then
		return false, "needThree"
	end
	for _, d in ipairs(inputs) do
		if not d.gear or d.count > 1 then
			return false, "notGear"
		end
	end
	return true
end

-- three Rare items of one kind + an element: the first becomes a Rare with the element's modifier
function matchers.element(inputs, items, choice)
	local ok, why = threeGear(inputs)
	if not ok then
		return false, why
	end
	local r = K.recipeByKey.element
	for _, d in ipairs(inputs) do
		if d.unique or d.rank ~= 4 then
			return false, "needRare"
		end
		if d.kind ~= inputs[1].kind then
			return false, "sameKind"
		end
	end
	local element = choice and choice.element
	local okElement = false
	for _, k in ipairs(r.elements) do
		okElement = okElement or k == element
	end
	if not okElement then
		return false, "chooseElement"
	end
	local okC, whyC = consumable(inputs, 2)
	if not okC then
		return false, whyC
	end
	if inputs[1].locked then
		return false, "locked"
	end
	local level = math.min(inputs[1].level, inputs[2].level, inputs[3].level)
	local okP, plan = rerollPlan(items[1], K.familyByKey[element], r.modTier, 4, level)
	if not okP then
		return false, plan
	end
	plan.recipe, plan.target, plan.gold = "element", 1, goldOf(r)
	plan.consume = {{i = 2, n = 1}, {i = 3, n = 1}}
	return true, plan
end

-- three copies of one unique: the first one with more sockets
function matchers.unique(inputs, items)
	local ok, why = threeGear(inputs)
	if not ok then
		return false, why
	end
	local r = K.recipeByKey.unique
	for _, d in ipairs(inputs) do
		if not d.unique or d.id ~= inputs[1].id then
			return false, "sameUnique"
		end
	end
	if G.count(items[1]) >= r.sockets then
		return false, "uniqueSockets"
	end
	local okC, whyC = consumable(inputs, 2)
	if not okC then
		return false, whyC
	end
	if inputs[1].locked then
		return false, "locked"
	end
	return true, {recipe = "unique", target = 1, gold = goldOf(r), sockets = r.sockets,
		consume = {{i = 2, n = 1}, {i = 3, n = 1}}}
end

local function packGate()
	local P = packs()
	return P and P.pairAllows(P.PAIR)
end

-- three pack items of one gear kind and loot tier: one of the next tier
function matchers.packtier(inputs)
	if #inputs ~= 3 then
		return false, "needThree"
	end
	if not packGate() then
		return false, "pairOff"
	end
	local first = inputs[1].pack
	if not first or NOT_GEAR[first.kind] then
		return false, "samePack"
	end
	local maxLevel, minLevel = 0, math.huge
	for _, d in ipairs(inputs) do
		local p = d.pack
		if not p or p.kind ~= first.kind or p.tier ~= first.tier or d.count > 1 or d.unique then
			return false, "samePack"
		end
		maxLevel = math.max(maxLevel, p.level)
		minLevel = math.min(minLevel, d.level or 1)
	end
	if not K.NEXT_TIER[first.tier] then
		return false, "topPack"
	end
	local targets = K.packTargets(first.kind, first.tier, maxLevel)
	if #targets == 0 then
		return false, "noTarget"
	end
	local okC, whyC = consumable(inputs, 1)
	if not okC then
		return false, whyC
	end
	return true, {recipe = "packtier", gold = goldOf(K.recipeByKey.packtier, K.NEXT_TIER[first.tier]), targets = targets,
		level = minLevel, consume = {{i = 1, n = 1}, {i = 2, n = 1}, {i = 3, n = 1}}}
end

-- three pieces of one pack set: a piece of the set none of them is
function matchers.packset(inputs)
	if #inputs ~= 3 then
		return false, "needThree"
	end
	if not packGate() then
		return false, "pairOff"
	end
	local set = inputs[1].set
	if not set then
		return false, "sameSet"
	end
	local have, minLevel = {}, math.huge
	for _, d in ipairs(inputs) do
		if d.set ~= set or d.count > 1 or d.unique then
			return false, "sameSet"
		end
		have[d.id] = true
		minLevel = math.min(minLevel, d.level or 1)
	end
	local targets = {}
	for _, id in ipairs(set.ids) do
		if not have[id] then
			targets[#targets + 1] = id
		end
	end
	local okC, whyC = consumable(inputs, 1)
	if not okC then
		return false, whyC
	end
	return true, {recipe = "packset", gold = goldOf(K.recipeByKey.packset), setIds = targets, set = set.key,
		level = minLevel, consume = {{i = 1, n = 1}, {i = 2, n = 1}, {i = 3, n = 1}}}
end

-- the recipe the inputs fit. items[i] is the engine item of inputs[i] (the recipes that read modifiers need it).
-- choice.recipe names one recipe (the window's pick); without it the first that fits, in the config's order.
function K.match(inputs, items, choice)
	inputs, items = inputs or {}, items or {}
	if #inputs == 0 then
		return false, "noRecipe"
	end
	local want = choice and choice.recipe
	if want and want ~= "" then
		local fn = matchers[want]
		if not fn then
			return false, "unknownRecipe"
		end
		return fn(inputs, items, choice)
	end
	local firstWhy
	for _, r in ipairs(cfg.recipes) do
		local ok, plan = matchers[r.key](inputs, items, choice)
		if ok then
			return true, plan
		end
		firstWhy = firstWhy or plan
	end
	return false, "noRecipe"
end

-- ---------------------------------------------------------------- modifier lines in the player's language
-- One modifier line as a translation key and its arguments: the key is the line's English pattern (its label written
-- in), so Chaos.t(player, key, ...) finds the pt-BR line by an exact key; string.format(key, ...) is C.modText(m) to the
-- letter (craftcube_test.lua holds it for every affix). i18n_test.lua holds a pt-BR entry for the key of every affix of
-- ChaosCrafting.affixes(), so every line an essence or a recipe can roll is in pt-BR.
local function lit(s)
	return (tostring(s or ""):gsub("%%", "%%%%"))
end

function K.modLine(m)
	local v = math.floor(tonumber(m.value) or 0)
	if m.group == "absorb" or m.group == "single" then
		return lit(m.label) .. " +%d%%", {v}
	elseif m.group == "skill" then
		return lit(m.label) .. " +%d", {v}
	elseif m.group == "special" then
		return lit(m.label) .. " +%d%%, " .. lit(m.label2) .. " +%d%%", {v, math.floor(tonumber(m.value2 or m.value) or 0)}
	elseif m.group == "chaos" then
		local def = M.byKey[m.chaosKey]
		if not def then
			return lit(m.chaosKey), {}
		elseif def.text then
			return def.text, {v}
		elseif def.fmt == "permille" then
			return lit(def.label) .. " +%.1f%%", {v / 10}
		elseif def.fmt == "flat" then
			return lit(def.label) .. " +%d", {v}
		elseif def.fmt == "less" then
			return lit(def.label) .. " -%d%%", {v}
		end
		return lit(def.label) .. " +%d%%", {v}
	end
	return lit(m.label) .. " +%d%% dmg", {v}
end

-- the keys of every modifier line a rerolled item can carry (every affix of ChaosCrafting.affixes()) and of the parts
-- around them
K.TEXT_KEYS = {"%s is now %s with %s: %s.", "%s (T%d)", "%s (T%d, bound)", "Corrupted implicit:", "Prefixes:",
	"Suffixes:", "Magic", "Rare"}

function K.modLineKeys()
	local keys, seen = {}, {}
	for _, a in ipairs(C.affixes()) do
		local key = K.modLine({group = a.group, label = a.label, label2 = a.label2, chaosKey = a.chaosKey, value = 1})
		if not seen[key] then
			seen[key] = true
			keys[#keys + 1] = key
		end
	end
	return keys
end

-- the line of one modifier with its tier: C.modTierText(m) through t
local function tierLine(m, t)
	local key, args = K.modLine(m)
	local line = t(key, (table.unpack or unpack)(args))
	return t(m.bound and "%s (T%d, bound)" or "%s (T%d)", line, m.tier or 1)
end

-- C.modsText(mods) through t
function K.modsLines(mods, t)
	local pre, suf, imp = {}, {}, {}
	for _, m in ipairs(mods or {}) do
		local list = m.side == "prefix" and pre or (m.side == "implicit" and imp or suf)
		list[#list + 1] = tierLine(m, t)
	end
	local parts = {}
	-- the headings are the item description's keys (no % conversion: a "Prefixes: %s" key would become a template of
	-- ChaosI18n.translate and catch the whole item description before its own pieces)
	if #imp > 0 then
		parts[#parts + 1] = t("Corrupted implicit:") .. " " .. table.concat(imp, "; ")
	end
	if #pre > 0 then
		parts[#parts + 1] = t("Prefixes:") .. " " .. table.concat(pre, "; ")
	end
	if #suf > 0 then
		parts[#parts + 1] = t("Suffixes:") .. " " .. table.concat(suf, "; ")
	end
	return table.concat(parts, ". ")
end

-- the result line of an imbue or an element recipe (result.parts of K.apply) through t(key, ...) -> text: Chaos.t of the
-- player in craftcube.lua, string.format for the English result.text
function K.resultText(p, t)
	return t("%s is now %s with %s: %s.", p.name, t(C.rarityName(p.rarity)), tierLine(p.mod, t), K.modsLines(p.mods, t))
end

-- carry out a plan on the items (the caller has checked the gold and removes plan.consume, gives result.give).
-- Returns true, {item = the target now (or nil), give = {{id, count, level}}, text = English, mod = the guaranteed one}.
function K.apply(plan, items)
	if plan.recipe == "imbue" or plan.recipe == "element" then
		local old = items[plan.target]
		local name = C.itemName(old)
		local newItem, m = K.reroll(old, plan)
		if not newItem then
			return false, m
		end
		local mods = C.readMods(newItem)
		return true, {item = newItem, mod = m, give = {},
			text = string.format("%s is now %s with %s: %s.", name, C.rarityName(plan.rarity), C.modTierText(m),
				C.modsText(mods)),
			parts = {name = name, rarity = plan.rarity, mod = m, mods = mods}}
	elseif plan.recipe == "unique" then
		local item = items[plan.target]
		if ChaosMakeUnique then
			ChaosMakeUnique(item) -- the fixed numbers again from today's spec
		end
		G.setCount(item, plan.sockets)
		G.writeDescription(item)
		return true, {item = item, give = {},
			text = string.format("%s now has %d sockets.", C.itemName(item), plan.sockets)}
	elseif plan.recipe == "essence" then
		local g = plan.give[1]
		return true, {give = {{id = g.id, count = 1}}, text = string.format("Three essences became a %s.", K.essenceName(g.id))}
	elseif plan.recipe == "packtier" then
		local p = plan.targets[K.random(1, #plan.targets)]
		return true, {give = {{id = p.id, count = 1, level = plan.level}}, text = string.format("The cube made %s.", p.name)}
	elseif plan.recipe == "packset" then
		local id = plan.setIds[K.random(1, #plan.setIds)]
		local P = packs()
		local p = P and P.piece(id)
		return true, {give = {{id = id, count = 1, level = plan.level}},
			text = string.format("The cube made %s.", p and p.name or "a set piece")}
	end
	return false, "unknownRecipe"
end

-- ---------------------------------------------------------------------------------------------------------------
-- loot rows and the window's numbers
-- ---------------------------------------------------------------------------------------------------------------
-- is the item installed on this server (its items.otb node from install_craftlayer.py)? Cached per id; true without the
-- engine's ItemType (tools). A missing node never drops and the cube refuses it.
K.installedCache = {}
function K.installed(id)
	local hit = K.installedCache[id]
	if hit ~= nil then
		return hit
	end
	local ok = true
	if type(ItemType) == "function" then
		local okT, it = pcall(ItemType, id)
		ok = okT and it ~= nil and it:getId() ~= 0
	end
	K.installedCache[id] = ok
	return ok
end

-- the essence tier of a monster level (nil below the first band)
function K.tierForLevel(level)
	level = tonumber(level) or 0
	for t, def in ipairs(E.tiers) do
		if level >= def.minLevel and level <= def.maxLevel then
			return t
		end
	end
	return nil
end

-- the drops of one kill, like the gems' (data/lib/chaos_gems.lua rollDrop): chance by monster tier (per 10000) x scale
-- (the loot layer's rate x item find x pack factor), an essence of a random family at the level's tier, a random rune
-- from cfg.runes.minLevel. Returns a list of server ids, only installed ones.
function K.rollDrop(tier, level, scale, rand)
	rand = rand or K.random
	scale = tonumber(scale) or 1
	local out = {}
	local t = K.tierForLevel(level)
	local chance = (E.drop[tier] or 0) * scale
	if t and chance > 0 and rand(1, 1000000) <= chance * 100 then
		local id = K.essenceId(rand(1, K.FAMILIES), t)
		if K.installed(id) then
			out[#out + 1] = id
		end
	end
	local R = cfg.runes
	chance = (R.drop[tier] or 0) * scale
	if (tonumber(level) or 0) >= R.minLevel and chance > 0 and rand(1, 1000000) <= chance * 100 then
		local id = cfg.firstRune + rand(1, #R.list) - 1
		if K.installed(id) then
			out[#out + 1] = id
		end
	end
	return out
end

-- the name of any id of this layer (an essence or a socket rune)
function K.itemName(id)
	if K.isEssence(id) then
		return K.essenceName(id)
	end
	local r = cfg.runes.list[(tonumber(id) or 0) - cfg.firstRune + 1]
	return r and r.name or "item"
end

-- loot.lua step 3d: the drops into the corpse; returns the names for the loot line
function K.lootDrop(corpse, tier, level, scale, rand)
	local names = {}
	for _, id in ipairs(K.rollDrop(tier, level, scale, rand)) do
		if corpse:addItem(id, 1) then
			names[#names + 1] = K.itemName(id)
		end
	end
	return names
end

function K.info()
	local recipes = {}
	for _, r in ipairs(cfg.recipes) do
		recipes[#recipes + 1] = {key = r.key, slots = r.slots, gold = r.gold, elements = r.elements, sockets = r.sockets}
	end
	local tiers = {}
	for i, t in ipairs(E.tiers) do
		tiers[i] = {name = t.name, rarity = t.rarity, tier = t.modTier, gold = t.gold, lo = t.minLevel, hi = t.maxLevel}
	end
	local fams = {}
	for i, f in ipairs(E.families) do
		fams[i] = {key = f.key, name = f.name}
	end
	local runes = {}
	for i, r in ipairs(cfg.runes.list) do
		runes[i] = {id = cfg.firstRune + i - 1, name = r.name, effect = r.effect, value = r.value}
	end
	return {recipes = recipes, tiers = tiers, families = fams, runes = runes, runeCost = cfg.runes.removeCost,
		minLevel = cfg.minLevel}
end

return K
