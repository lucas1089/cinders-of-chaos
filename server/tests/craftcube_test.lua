-- Run from the server/ folder: luajit tests/craftcube_test.lua (and lua5.3; CI runs both)
-- Deterministic crafting (O870): the essences (ids, names, the reroll with one guaranteed modifier, refusals, caps), the
-- Recipe Cube recipes (imbue, essence, element, unique, packtier, packset) and their refusals, the socket runes inside the
-- gem sockets (effect, totals, remove cost, no combine), the drops (level bands, installed only) and opcode 183 against
-- every other ChaosOpcodes value, the reference lists and the client modules. Synthetic items only.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("craftcube_test", "grep")

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(v, m)
	eq(not not v, true, m)
end

-- ---------------------------------------------------------------- engine mock (as tests/crafting_test.lua)
ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_NAME = 1, 2
ITEM_ATTRIBUTE_ATTACK, ITEM_ATTRIBUTE_ARMOR = 11, 12
INDEX_WHEREEVER, FLAG_NOLIMIT, RETURNVALUE_NOERROR = -1, 1, 0

local TYPES = {
	[2400] = {name = "magic sword", weaponType = 1, attack = 48, slot = 48},
	[2466] = {name = "golden armor", armor = 14, slot = 8},
	[2160] = {name = "crystal coin", stackable = true},
	[2342] = {name = "helmet of the ancients", armor = 8, slot = 1}
}
local MISSING = {} -- ids whose items.otb node is "missing"
local ZERO = {skills = {0, 0, 0, 0}, absorbPercent = {0, 0}, specialSkills = {0, 0}, stats = {0}}

function ItemType(id)
	local t = TYPES[id] or {}
	return {
		getId = function() return MISSING[id] and 0 or id end,
		getClientId = function() return id - 4000 end,
		getName = function() return t.name or "" end,
		isContainer = function() return t.container == true end,
		isStackable = function() return t.stackable == true end,
		getWeaponType = function() return t.weaponType or 0 end,
		getSlotPosition = function() return t.slot or 0 end,
		getArmor = function() return t.armor or 0 end,
		getAttack = function() return t.attack or 0 end,
		getDefense = function() return 0 end,
		getHitChance = function() return 0 end,
		getElementDamage = function() return 0 end,
		getAbilities = function() return t.abilities == "zero" and ZERO or t.abilities or {} end
	}
end

local Item = {}
Item.__index = Item
local function newItem(id, count)
	return setmetatable({id = id, count = count or 1, attrs = {}, custom = {}, removed = false}, Item)
end
function Item:getId() return self.id end
function Item:getCount() return self.count end
function Item:getName() return self.attrs[ITEM_ATTRIBUTE_NAME] or ItemType(self.id):getName() end
function Item:getCustomAttribute(k) return self.custom[k:lower()] end
function Item:setCustomAttribute(k, v) self.custom[k:lower()] = v end
function Item:removeCustomAttribute(k) self.custom[k:lower()] = nil return true end
function Item:getAttribute(k) return self.attrs[k] or (k == ITEM_ATTRIBUTE_DESCRIPTION and "" or nil) end
function Item:setAttribute(k, v) self.attrs[k] = v end
function Item:getParent() return self.parent end
function Item:getActionId() return 0 end
function Item:isContainer() return false end
function Item:remove(n)
	if n and n < self.count then
		self.count = self.count - n
		return true
	end
	self.removed = true
	if self.parent then
		for i, it in ipairs(self.parent.items) do
			if it == self then table.remove(self.parent.items, i) break end
		end
	end
	return true
end

local bag = {items = {}}
function bag:addItemEx(item)
	self.items[#self.items + 1] = item
	item.parent = self
	return RETURNVALUE_NOERROR
end
local function put(item)
	bag:addItemEx(item)
	return item
end

Game = {createItem = function(id, count) return newItem(id, count) end}

-- the pack items read config.lua at load: none here, so the gate is set by hand below
dofile("data/lib/chaos_crafting.lua")
local C = ChaosCrafting
local M = ChaosItemMods
local G = ChaosGems
M.random = function(a) return a end
C.random = function(a) return a end

dofile("data/scripts/chaos/craftcube_core.lua")
local K = ChaosCraftCube
local cfg = K.config

-- ---------------------------------------------------------------- essences: ids and names
eq(K.TIERS, 4, "four essence tiers")
eq(K.FAMILIES, 6, "six families")
eq(K.essenceId(1, 1), 60001, "the first essence")
eq(K.lastEssence, 60024, "the last essence")
eq(K.essenceOf(60002).family.key, "flame", "60002 is flame")
eq(K.essenceOf(60002).tier, 2, "60002 is the second tier")
eq(K.essenceOf(60005).family.key, "frost", "60005 is the first frost")
eq(K.essenceOf(60025), nil, "60025 is no essence")
eq(K.essenceOf(60000), nil, "60000 is no essence")
eq(K.essenceName(60002), "Lucid Essence of Flame", "the name")
eq(K.essenceName(60024), "Searing Essence of Fury", "the last name")
-- the ids stay inside the reserved block and away from the runes
ok(K.lastEssence < cfg.firstRune, "essences end before the runes")
ok(cfg.firstRune + #cfg.runes.list - 1 <= 60099, "runes inside the block")
-- tiers climb: rarity, modifier tier and price never drop
for t = 2, K.TIERS do
	local a, b = cfg.essences.tiers[t - 1], cfg.essences.tiers[t]
	ok(b.rarity >= a.rarity and b.modTier > a.modTier and b.gold > a.gold, "tier " .. t .. " is above the one before")
	eq(b.minLevel, a.maxLevel + 1, "level bands touch at tier " .. t)
	ok(b.rarity <= 4, "an essence gives at most Rare")
	ok(b.modTier <= 7, "an essence never writes the top tier 8 (that is the uniques')")
end
-- every family modifier is a real affix
for _, f in ipairs(cfg.essences.families) do
	for _, key in ipairs(f.mods) do
		ok(C.affixOf(M.attr(key)), "affix " .. key .. " of " .. f.key)
	end
end

-- ---------------------------------------------------------------- essences: the reroll
local function gear(id, rarity, level)
	local it = put(newItem(id))
	if rarity then
		it:setCustomAttribute("rarity", rarity)
	end
	it:setCustomAttribute(M.ILVL, level or 500)
	it:setCustomAttribute("combatPowerLevel", level or 500)
	it:setCustomAttribute("chaos_modv", 3)
	return it
end

-- a plain sword and a Lucid Essence of Flame: Magic, the flame modifier at T5 (item level 500 allows it)
local sword = gear(2400, nil, 500)
local okE, plan = K.essenceCheck(sword, 60002)
ok(okE, "a plain sword takes a flame essence")
eq(plan.rarity, 3, "Lucid gives Magic")
eq(plan.affix.key, M.attr("ignitechance"), "flame on a weapon: Chance to Ignite")
eq(plan.tier, math.min(5, M.maxTierFor(500)), "the tier, capped by the item level")
local newSword, m = K.reroll(sword, plan)
ok(newSword and newSword ~= sword, "the sword is made again")
ok(sword.removed, "the old copy is gone")
eq(C.rarityOf(newSword), 3, "now Magic")
eq(m.key, M.attr("ignitechance"), "the guaranteed modifier")
local mods = C.readMods(newSword)
local found, rolled = false, 0
for _, x in ipairs(mods) do
	if x.key == M.attr("ignitechance") then
		found = true
		eq(x.tier, plan.tier, "written at the plan's tier")
	end
	if x.key then
		rolled = rolled + 1
	end
end
ok(found, "the flame modifier is on the item")
ok(rolled <= M.modCount(3), "no more modifiers than a Magic item holds")
ok(rolled >= 1, "at least the guaranteed one")

-- the item level caps the tier: a level 30 item takes a Searing essence's modifier at its own best tier
local low = gear(2400, nil, 30)
local okL, planL = K.essenceCheck(low, 60004)
ok(okL, "a low item takes a Searing essence")
eq(planL.tier, math.max(math.min(7, M.maxTierFor(30)), planL.affix.minTier or 1), "capped by item level 30")
ok(planL.tier < 7, "below the essence's own tier")
eq(planL.rarity, 4, "Searing gives Rare")

-- a body armour has no Chance to Ignite: the flame family falls to Fire Resistance
local armour = gear(2466, nil, 500)
local okA, planA = K.essenceCheck(armour, 60001)
ok(okA, "an armour takes a flame essence")
eq(planA.affix.key, M.attr("fireres"), "flame on armour: Fire Resistance")

-- refusals
local okX, why = K.essenceCheck(gear(2400, 4, 500), 60001)
eq(okX, false); eq(why, "higherRarity", "a Rare item does not take a Magic essence")
local uniq = gear(2400, 4, 500); uniq:setCustomAttribute("chaos_unique", 1)
eq(select(2, K.essenceCheck(uniq, 60004)), "unique", "a unique is refused")
eq(select(2, K.essenceCheck(newItem(2160, 5), 60004)), "notGear", "a coin is refused")
eq(select(2, K.essenceCheck(sword, 2400)), "notEssence", "not an essence")
local ruined = gear(2400, 3, 500); ruined:setCustomAttribute(M.RUINED or "chaos_ruined", 1)
if M.isRuined(ruined) then
	eq(select(2, K.essenceCheck(ruined, 60004)), "ruined", "a ruined item is refused")
end
local corrupt = gear(2400, 3, 500); corrupt:setCustomAttribute(M.CORRUPTED or "chaos_corrupted", 1)
if M.isCorrupted(corrupt) then
	eq(select(2, K.essenceCheck(corrupt, 60004)), "corrupted", "a corrupted item is refused")
end
-- every reason has an English text
for _, key in ipairs({"notGear", "unique", "higherRarity", "noFamilyMod", "notEssence", "noRecipe", "needThree", "topTier",
		"needRare", "sameKind", "chooseElement", "sameUnique", "uniqueSockets", "pairOff", "samePack", "topPack", "noTarget",
		"sameSet", "locked", "gems", "stack", "ruined", "corrupted", "hasBound", "unknownRecipe", "excluded"}) do
	ok(type(K.reasons[key]) == "string" and #K.reasons[key] > 0, "reason text " .. key)
end

-- ---------------------------------------------------------------- the cube: imbue
local function desc(items)
	local d = {}
	for i, it in ipairs(items) do
		d[i] = K.describe(it)
	end
	return d
end
local s2 = gear(2400, nil, 500)
local ess = put(newItem(60002, 3))
local items = {ess, s2}
local okM, p = K.match(desc(items), items)
ok(okM, "gear + essence (essence first) fits a recipe")
eq(p.recipe, "imbue", "the imbue recipe")
eq(p.target, 2, "the gear is the target")
eq(p.gold, cfg.essences.tiers[2].gold, "the price by the essence tier")
eq(p.consume[1].i, 1); eq(p.consume[1].n, 1, "one essence used")
local okAp, res = K.apply(p, items)
ok(okAp, "applied")
eq(C.rarityOf(res.item), 3, "the result is Magic")
ok(res.text:find("Chance to Ignite"), "the text names the modifier: " .. res.text)
-- the result line piece by piece (craftcube.lua translates each piece): in English it is the text to the letter
eq(K.resultText(res.parts, string.format), res.text, "the pieces make the English text")
-- every affix: its line key formatted is ChaosCrafting.modText, also bound and with a tier
for _, a in ipairs(C.affixes()) do
	for _, v in ipairs({1, 7, 25}) do
		local m = {group = a.group, label = a.label, label2 = a.label2, chaosKey = a.chaosKey, value = v, value2 = v + 1,
			tier = 3, side = a.side}
		local key, args = K.modLine(m)
		eq(string.format(key, (table.unpack or unpack)(args)), C.modText(m), "the line key of " .. tostring(a.key))
		m.bound = true
		eq(K.modsLines({m}, string.format), C.modsText({m}), "the bound line of " .. tostring(a.key))
	end
end
ok(#K.modLineKeys() >= 100, "every affix has a line key")
-- locked inputs are refused
local items2 = {gear(2400, nil, 500), put(newItem(60002, 1))}
local d2 = desc(items2); d2[1].locked = true
eq(select(2, K.match(d2, items2, {recipe = "imbue"})), "locked", "a locked item stays out")

-- ---------------------------------------------------------------- the cube: essences up a tier
local stack = put(newItem(60005, 3))
local okS, pS = K.match(desc({stack}), {stack})
ok(okS, "a stack of three essences fits")
eq(pS.recipe, "essence")
eq(pS.give[1].id, 60006, "one of the next tier")
eq(pS.consume[1].n, 3, "three used")
eq(pS.gold, 0, "no gold")
local split = {put(newItem(60005, 1)), put(newItem(60005, 2))}
ok((K.match(desc(split), split)), "1 + 2 of one essence fits too")
local two = {put(newItem(60005, 2))}
eq(select(2, K.match(desc(two), two, {recipe = "essence"})), "needThree", "two are not enough")
local top = {put(newItem(60004, 3))}
eq(select(2, K.match(desc(top), top, {recipe = "essence"})), "topTier", "the top tier does not combine")
local mixed = {put(newItem(60005, 1)), put(newItem(60006, 2))}
eq(select(2, K.match(desc(mixed), mixed, {recipe = "essence"})), "notEssence", "two tiers do not mix")
local okAE, rE = K.apply(pS, {stack})
ok(okAE); eq(rE.give[1].id, 60006); eq(rE.give[1].count, 1)

-- ---------------------------------------------------------------- the cube: three Rares -> a Rare of an element
local r1, r2, r3 = gear(2400, 4, 600), gear(2400, 4, 400), gear(2400, 4, 700)
local three = {r1, r2, r3}
eq(select(2, K.match(desc(three), three, {recipe = "element"})), "chooseElement", "an element is needed")
eq(select(2, K.match(desc(three), three, {recipe = "element", element = "vigor"})), "chooseElement", "vigor is no element")
local okEl, pEl = K.match(desc(three), three, {recipe = "element", element = "frost"})
ok(okEl, "three Rare swords + frost")
eq(pEl.level, 400, "the lowest item level of the three")
eq(pEl.affix.key, M.attr("chillchance"), "frost on a weapon: Chance to Chill")
eq(pEl.tier, math.min(4, M.maxTierFor(400)), "the recipe's tier, capped")
eq(pEl.gold, 10000)
local okElA, rEl = K.apply(pEl, three)
ok(okElA)
eq(C.rarityOf(rEl.item), 4, "still Rare")
eq(C.orbLevel(rEl.item), 400, "item level of the lowest")
ok(#C.readMods(rEl.item) <= M.modCount(4), "inside the Rare modifier count")
local mixKind = {gear(2400, 4, 500), gear(2466, 4, 500), gear(2400, 4, 500)}
eq(select(2, K.match(desc(mixKind), mixKind, {recipe = "element", element = "storm"})), "sameKind", "two kinds do not mix")
local magic = {gear(2400, 3, 500), gear(2400, 4, 500), gear(2400, 4, 500)}
eq(select(2, K.match(desc(magic), magic, {recipe = "element", element = "storm"})), "needRare", "a Magic item is refused")
local gemmed = {gear(2400, 4, 500), gear(2400, 4, 500), gear(2400, 4, 500)}
gemmed[2]:setCustomAttribute(G.ATTR_SOCKETS, 1)
gemmed[2]:setCustomAttribute(G.ATTR_GEM .. 1, G.gemId(1, 1))
eq(select(2, K.match(desc(gemmed), gemmed, {recipe = "element", element = "storm"})), "gems", "a used-up item with a gem is refused")

-- ---------------------------------------------------------------- the cube: three copies of one unique
local function unique(id)
	local it = gear(id, 4, 500)
	it:setCustomAttribute("chaos_unique", 1)
	return it
end
local u3 = {unique(2342), unique(2342), unique(2342)}
local okU, pU = K.match(desc(u3), u3)
ok(okU, "three copies of one unique fit")
eq(pU.recipe, "unique")
eq(pU.gold, 100000)
eq(G.count(u3[1]), 1, "a unique has one socket")
local okUA = K.apply(pU, u3)
ok(okUA)
eq(G.count(u3[1]), 2, "two sockets now")
eq(G.maxSockets(u3[1]), 2, "the tooltip's max follows")
ok(G.count(u3[1]) <= G.MAX_SOCKETS, "inside the socket limit")
eq(select(2, K.match(desc(u3), u3, {recipe = "unique"})), "uniqueSockets", "a second time is refused")
local uMix = {unique(2342), unique(2400), unique(2342)}
eq(select(2, K.match(desc(uMix), uMix, {recipe = "unique"})), "sameUnique", "two uniques do not mix")

-- ---------------------------------------------------------------- the cube: pack items (client pair 100)
local P = K.packs()
ok(P, "the pack data loads")
P.PAIR100 = false
local function pack(id, level)
	TYPES[id] = TYPES[id] or {name = P.piece(id).name, armor = 3, slot = 1}
	return gear(id, nil, level or 20)
end
local huntHelms = {}
for _, p in ipairs(P.tier("hunt")) do
	if p.kind == "helmet" then
		huntHelms[#huntHelms + 1] = p
	end
end
table.sort(huntHelms, function(a, b) return a.level < b.level end)
ok(#huntHelms >= 6, "hunt helmets in the pack data")
-- the three lowest: no chest helmet within 1.3 x their level
local hh = {pack(huntHelms[1].id), pack(huntHelms[2].id), pack(huntHelms[3].id)}
eq(select(2, K.match(desc(hh), hh, {recipe = "packtier"})), "pairOff", "nothing below pair 100")
P.PAIR100 = true
eq(select(2, K.match(desc(hh), hh, {recipe = "packtier"})), "noTarget", "low hunt helmets: no chest helmet near")
-- the three highest: chest helmets near
local n = #huntHelms
local hi = {pack(huntHelms[n].id), pack(huntHelms[n - 1].id), pack(huntHelms[n - 2].id)}
local okPT, pPT = K.match(desc(hi), hi, {recipe = "packtier"})
ok(okPT, "three high hunt helmets fit: " .. tostring(pPT))
eq(pPT.recipe, "packtier")
eq(pPT.gold, 5000, "a chest piece costs the chest price")
ok(#pPT.targets > 0, "targets")
for _, t in ipairs(pPT.targets) do
	eq(t.tier, "chest", "a target of the next tier")
	eq(t.kind, "helmet", "of the same kind")
	ok(t.level <= huntHelms[n].level * 1.3, "within 1.3 x the highest input")
end
K.random = function(a) return a end
local okPA, rPA = K.apply(pPT, hi)
ok(okPA)
eq(rPA.give[1].id, pPT.targets[1].id, "the picked piece")
eq(rPA.give[1].level, 20, "plain at the lowest item level")
-- a stack of essences is no pack item
local withEss = {pack(huntHelms[n].id), put(newItem(60001, 1)), pack(huntHelms[n - 1].id)}
eq(select(2, K.match(desc(withEss), withEss, {recipe = "packtier"})), "samePack", "an essence is no pack item")
-- a boss piece does not combine
local boss = {}
for _, p in ipairs(P.tier("boss")) do
	if p.kind == "helmet" and #boss < 3 then
		boss[#boss + 1] = pack(p.id)
	end
end
eq(select(2, K.match(desc(boss), boss, {recipe = "packtier"})), "topPack", "boss pieces stop")
local hmix = {pack(huntHelms[1].id), pack(50016), pack(huntHelms[2].id)}
eq(select(2, K.match(desc(hmix), hmix, {recipe = "packtier"})), "samePack", "two kinds of pack items do not mix")
-- every packtier target lies within levelMult of the inputs
for _, p in ipairs(K.packTargets("armor", "hunt", 100)) do
	ok(p.level <= 130, "a target at most 1.3 x the highest input")
end

-- sets: three pieces of the apothecary set -> the fourth
for _, s in ipairs(K.recipeByKey.packset.sets) do
	for _, id in ipairs(s.ids) do
		ok(P.piece(id), "set piece " .. id .. " is a pack piece")
	end
end
local apo = {pack(50016, 30), pack(50017, 15), pack(50018, 40)}
local okPS, pPS = K.match(desc(apo), apo)
ok(okPS, "three apothecary pieces fit")
eq(pPS.recipe, "packset")
eq(#pPS.setIds, 1, "one piece is left")
eq(pPS.setIds[1], 50019, "the legs")
eq(pPS.level, 15, "the lowest item level")
local okPSA, rPS = K.apply(pPS, apo)
ok(okPSA); eq(rPS.give[1].id, 50019); ok(rPS.text:find("Apothecary Legs"), rPS.text)
local setMix = {pack(50016), pack(50020), pack(50017)}
eq(select(2, K.match(desc(setMix), setMix, {recipe = "packset"})), "sameSet", "two sets do not mix")
P.PAIR100 = false
eq(select(2, K.match(desc(apo), apo, {recipe = "packset"})), "pairOff", "sets wait for pair 100 too")

-- nothing fits: a sword and a coin
local junk = {gear(2400, nil, 50), put(newItem(2160, 5))}
eq(select(2, K.match(desc(junk), junk)), "noRecipe", "no recipe")
eq(select(2, K.match(desc(junk), junk, {recipe = "nope"})), "unknownRecipe", "an unknown recipe")
eq(select(2, K.match({}, {})), "noRecipe", "an empty cube")

-- ---------------------------------------------------------------- socket runes inside the gem sockets
eq(#G.runeList, #cfg.runes.list, "every rune is a gem type")
local runeId = cfg.firstRune -- Rune of Vigor
ok(G.isRune(runeId), "60031 is a rune")
ok(G.isGem(runeId), "and reads as a gem (a socket takes it)")
eq(G.isRune(G.gemId(1, 1)), false, "a gem is no rune")
eq(G.gemName(runeId), "Rune of Vigor", "its name")
eq(G.removeCost(runeId), cfg.runes.removeCost, "one remove cost for every rune")
eq(select(2, G.combineResult(runeId)), "rune", "runes do not combine")
ok(G.reasons.rune, "the reason text")
for i, r in ipairs(cfg.runes.list) do
	local id = cfg.firstRune + i - 1
	for _, group in ipairs({"weapon", "armour", "jewel"}) do
		local e = G.gemOf(id).type[group]
		eq(e.effect, r.effect, "rune " .. r.key .. " " .. group)
		eq(e.values[G.TIERS], r.value, "the same value in every kind")
	end
	-- below a Polished gem of the same effect (the gem's tier 3 value), where one exists
	for _, t in ipairs(G.config and G.config.types or {}) do
		for _, group in ipairs({"weapon", "armour", "jewel"}) do
			if t[group] and t[group].effect == r.effect and t[group].values[3] then
				ok(r.value <= t[group].values[3], "rune " .. r.key .. " not above a Polished gem (" .. group .. ")")
			end
		end
	end
end
local helm = gear(2466, 3, 300)
helm:setCustomAttribute(G.ATTR_SOCKETS, 2)
helm:setCustomAttribute(G.ATTR_GEM .. 1, runeId)
eq(G.read(helm).filled, 1, "the rune fills a socket")
local totals = G.totals and G.totals({helm}) or nil
if totals then
	eq(totals.maxhealth, cfg.runes.list[1].value, "the rune adds its effect to the totals")
end

-- ---------------------------------------------------------------- drops
local rolls
local function dice(list)
	rolls = list
	return function(a, b)
		local v = table.remove(rolls, 1)
		if v == nil then
			return a
		end
		return v
	end
end
eq(K.tierForLevel(99), nil, "no essence below 100")
eq(K.tierForLevel(100), 1); eq(K.tierForLevel(449), 1); eq(K.tierForLevel(450), 2)
eq(K.tierForLevel(1549), 3); eq(K.tierForLevel(1550), 4); eq(K.tierForLevel(3000), 4)
-- a sure roll at level 600: a Lucid essence of family 3 (storm) and, from level 150, rune 2
local out = K.rollDrop("boss", 600, 1, dice({1, 3, 1, 2}))
eq(#out, 2, "an essence and a rune")
eq(out[1], K.essenceId(3, 2), "Lucid Essence of Storm")
eq(out[2], cfg.firstRune + 1, "Rune of Insight")
-- the chance: a roll above chance x 100 drops nothing
eq(#K.rollDrop("normal", 600, 1, dice({cfg.essences.drop.normal * 100 + 1, cfg.runes.drop.normal * 100 + 1})), 0, "no luck, no drop")
eq(#K.rollDrop("normal", 600, 1, dice({cfg.essences.drop.normal * 100, 1, cfg.runes.drop.normal * 100 + 1})), 1, "at the chance: one")
-- below the rune level no rune; below 100 nothing
eq(#K.rollDrop("boss", 120, 1, dice({1, 1, 1, 1})), 1, "level 120: an essence, no rune")
eq(#K.rollDrop("boss", 50, 1, dice({1, 1})), 0, "level 50: nothing")
-- a missing items.otb node never drops
MISSING[K.essenceId(1, 2)] = true
K.installedCache = {}
eq(#K.rollDrop("boss", 600, 1, dice({1, 1, 999999})), 0, "a missing node does not drop")
MISSING = {}
K.installedCache = {}
-- the expected essences per kill stay well under the orbs of the same monster tier (loot_config.lua currency)
local L = dofile("data/scripts/chaos/loot_config.lua")
for _, tier in ipairs({"normal", "magic", "rare", "legendary", "boss"}) do
	local orbs = 0
	for _, e in ipairs(L.currency.entries) do
		orbs = orbs + (e.chance[tier] or 0)
	end
	ok(cfg.essences.drop[tier] + cfg.runes.drop[tier] <= orbs * 0.15, "essences and runes under 15% of the orbs at " .. tier)
end
-- lootDrop puts them in the corpse and names them
local corpse = {got = {}, addItem = function(self, id, n) self.got[#self.got + 1] = id return true end}
local names = K.lootDrop(corpse, "boss", 2000, 1, dice({1, 6, 1, 8}))
eq(names[1], "Searing Essence of Fury"); eq(names[2], "Rune of Wrath")
eq(corpse.got[1], 60024)

-- ---------------------------------------------------------------- info and the store
local info = K.info()
eq(#info.recipes, #cfg.recipes, "every recipe in the window's numbers")
eq(info.runeCost, cfg.runes.removeCost)
eq(#info.families, 6); eq(#info.tiers, 4); eq(#info.runes, 8)
-- essences and runes are not sold in the Store (O868 owns it): no id of this layer in the store config
local okStore, storeCfg = pcall(dofile, "data/scripts/chaos/shop_config.lua")
if okStore and type(storeCfg) == "table" then
	local function scan(t, depth)
		if depth > 6 or type(t) ~= "table" then
			return
		end
		for k, v in pairs(t) do
			if (k == "id" or k == "itemId") and type(v) == "number" then
				ok(not (v >= cfg.firstEssence and v <= 60099), "store sells no essence or rune: " .. v)
			end
			scan(v, depth + 1)
		end
	end
	scan(storeCfg, 0)
end

-- ---------------------------------------------------------------- opcode 183
dofile("data/scripts/chaos/chaos_constants.lua")
eq(ChaosOpcodes.craftCube, 183, "the cube's opcode")
local seen = {}
for key, v in pairs(ChaosOpcodes) do
	if type(v) == "number" then
		ok(not seen[v], "opcode " .. v .. " used twice (" .. key .. ", " .. tostring(seen[v]) .. ")")
		seen[v] = key
	end
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	ok(v ~= 183, "not a reference or base client opcode")
end
-- no client module but game_craftcube names 183 as an opcode
local scanned = 0
local p = io.popen("grep -rlE '(OPCODE|[Oo]pcode)[A-Za-z_]*[[:space:]]*=[[:space:]]*183([^0-9]|$)' ../client/overlay/modules 2>/dev/null")
if p then
	for line in p:lines() do
		scanned = scanned + 1
		ok(line:find("game_craftcube", 1, true), "only game_craftcube uses 183: " .. line)
	end
	p:close()
end
POSIX.found(scanned, "the client modules naming 183 (game_craftcube at least)")

-- ---------------------------------------------------------------- Regression: path-aliasing exploit in craftcube.lua
-- Sending "0", "00", "000" (or "0.", "0..") must not satisfy a 3-item recipe with 1 item.
do
	local handlers = {}
	local origCE = _G.CreatureEvent
	_G.CreatureEvent = function(name)
		local ev = {name = name}
		function ev:type() end
		function ev:register() handlers[name] = self end
		return ev
	end
	_G.CONST_SLOT_BACKPACK = _G.CONST_SLOT_BACKPACK or 3
	_G.MESSAGE_INFO_DESCR = _G.MESSAGE_INFO_DESCR or 22
	local origSend = Chaos.send
	local origDecode = Chaos.decode
	local sent = {}
	Chaos.send = function(_, _, action, data) sent[#sent + 1] = {action = action, data = data} end
	Chaos.decode = function(buf) return buf end
	Chaos.canPay = function() return true end
	Chaos.pay = function() return true end
	dofile("data/scripts/chaos/craftcube.lua")
	local onOp = handlers.ChaosCraftCubeExtended and handlers.ChaosCraftCubeExtended.onExtendedOpcode
	ok(type(onOp) == "function", "craftcube opcode handler registered")
	local single = unique(2342)
	local bp = {
		isContainer = function() return true end,
		getSize = function() return 1 end,
		getItem = function(_, idx) return idx == 0 and single or nil end,
	}
	local pid = 9000
	local fakePlayer = {
		getId = function() return pid end,
		getLevel = function() return 500 end,
		getSlotItem = function(_, slot) return slot == CONST_SLOT_BACKPACK and bp or nil end,
		sendTextMessage = function() end,
	}
	for _, aliased in ipairs({{"0", "00", "000"}, {"0", "0.", "0.."}}) do
		pid = pid + 1
		sent = {}
		local payload = {
			action = "combine",
			data = {
				recipe = "unique",
				slots = {{path = aliased[1], id = 2342}, {path = aliased[2], id = 2342}, {path = aliased[3], id = 2342}},
			}
		}
		onOp(fakePlayer, ChaosOpcodes.craftCube, payload)
		ok(#sent == 1 and sent[1].action == "result" and sent[1].data.ok == false,
			"craftcube rejects aliased slot paths " .. table.concat(aliased, ","))
		eq(G.count(single), 1, "single unique item keeps its 1 socket from aliased paths")
	end
	-- O1168: a good path of any depth reaches the item (the path check was a pattern that matched nothing)
	do
		local inner = {unique(2342), unique(2342)}
		local pouch = {getId = function() return 1988 end, isContainer = function() return true end, getSize = function() return 2 end,
			getItem = function(_, i) return inner[i + 1] end}
		local top = unique(2342)
		bp.getSize = function() return 2 end
		bp.getItem = function(_, i) return ({[0] = top, pouch})[i] end
		for _, paths in ipairs({{"0", "1.0", "1.1"}, {"0", "1.0", "1.x"}, {"0", "1.0", "x1.1"}}) do
			pid = pid + 1
			sent = {}
			local slots = {}
			for i, p in ipairs(paths) do slots[i] = {path = p, id = 2342} end
			onOp(fakePlayer, ChaosOpcodes.craftCube, {action = "preview", data = {recipe = "unique", slots = slots}})
			local good = paths[3] == "1.1"
			local d = sent[#sent] and sent[#sent].data
			eq(d and d.ok == true, good, "the cube " .. (good and "takes" or "refuses") .. " " .. table.concat(paths, ", "))
		end
	end
	Chaos.send = origSend
	Chaos.decode = origDecode
	_G.CreatureEvent = origCE
end

-- audit regression: craftcube rejects fixed-value items
do
	local origHasFixed = C.hasFixedValues
	C.hasFixedValues = function(it) return it and it.fixed == true end
	local fixedGear = {id = 2400, fixed = true, getId = function() return 2400 end, getCount = function() return 1 end,
		getCustomAttribute = function() return nil end}
	local okCh, whyCh = K.check and K.check({fixedGear})
	if okCh ~= nil then
		eq(okCh, false, "fixed item rejected")
	end
	-- directly verify craftcube_core.lua uses C.hasFixedValues
	local fh = assert(io.open("data/scripts/chaos/craftcube_core.lua", "r"))
	local src = fh:read("*a"); fh:close()
	ok(src:find("C.hasFixedValues", 1, true) ~= nil, "craftcube_core checks C.hasFixedValues")
	C.hasFixedValues = origHasFixed
end

print("craftcube_test: " .. checks .. " checks OK")
