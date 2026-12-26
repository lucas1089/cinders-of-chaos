-- Chaos crafting: the whole modifier roll of an item (ChaosCrafting.forge) and the currency orbs that change it.
-- Used by data/scripts/chaos/crafting.lua (crafting bench window, !craft, use-with on the orbs), by the loot layer
-- (loot.lua: every gear drop with a rarity) and by every script that hands out gear with a rarity (ChaosCrafting
-- .createItem); tested by server/tests/crafting_test.lua against a mocked item. Lua 5.1 / LuaJIT compatible.
--
-- How an item carries a rarity and its modifiers:
--   custom attribute "rarity"            1 Common, 2 Uncommon, 3 Magic, 4 Rare, 5 Legendary, 10 Divine (an old item may carry
--                                        6..9 or 11..15 too: data/lib/chaos_rarity.lua maps them; Unique is no value, the
--                                        item carries "chaos_unique")
--   custom attribute "chaos_ilvl"        the item level (1..150, from the drop's source: chaos_item_mods.lua
--                                        M.sourceLevel), mirrored into "combatPowerLevel" (the client and the engine
--                                        show that one); an item from before item levels has only "combatPowerLevel"
--   attack/defense/armor/hit chance      raised once by a small bonus of the rarity and the item level
--   one custom attribute per modifier    the engine's types: rarity_<x>Absorb (percent), rarity_<skill>Skill,
--                                        rarity_maglevelSkill, rarity_criticalHitChance and rarity_criticalHitAmount
--                                        (two modifiers since O461, each alone; the old pair of one chance and one
--                                        amount survives for leech on items not upgraded yet), rarity_element<x>
--                                        (weapons only, % extra damage); and the Chaos types "chaos_mod_<key>"
--   "ct_<attribute key>" per modifier    its tier, T1 (lowest) .. T8 (chaos_item_mods.lua); missing on old items: the
--                                        tier then follows from the value
--   the description attribute           "Item Level: 57. Prefixes: Sword +2 (T3); Critical Chance +1%, Critical Hit
--                                        +2% (T2). Suffixes: Fire +3% (T4)" - the look text shows this text
-- The engine's own roll (src/item.cpp Item::applyRarityEffects, Monster::dropLoot) is not used for new items any more:
-- C.forge rolls every modifier here, tiers by the item level, how many by the rarity, prefixes and suffixes apart.
-- customs/rarity/base_rarity.lua reads the engine types' attributes when the item is equipped (conditions for skills,
-- critical and leech; storages for absorbs and element damage), so the attribute keys stay the engine's.
-- Custom attribute keys are case-insensitive.
--
-- A "modifier" here is one line of the description: one absorb, one skill, one leech/critical pair, one element or
-- one Chaos modifier. Uniques (custom attribute "chaos_unique", data/lib/chaos_unique_items.lua) are never touched.
-- Item names: C.rewriteDescription also names the item after its best prefix and suffix (C.affixName, C.applyName; the
-- words are ChaosItemMods.config.names), "Vicious Longsword of Haste"; the mark chaos_aname = 1 says the name is ours.
--
-- Rift Keys (rift.lua: item 10155 with action id 47401, custom attributes "rift_tier" and "rift_mods") are craftable
-- too, the map way: the orbs change the key's modifiers inside the rift's own pool and ranges (rift_core.lua), see
-- C.keyCheck / C.keyApply below.
--
-- New orbs: C.addOrb{key, id, name, text, keyText, check = fn(item, opts) -> ok, reason, apply = fn(item, opts) -> ok,
-- result, preview = fn(item) -> text, pick = fn(item) -> {attribute keys the orb may be aimed at}}. The building blocks:
-- C.readMods, C.candidates, C.rollAffix, C.removeMod, C.forge, C.rerollValues, C.rerollTiers, C.recreate,
-- C.rewriteDescription, C.qualityOf / C.addQuality (item quality), C.setBound (bound modifiers), C.ruin (ruined items).
-- The orbs of orbs v2 (Tempering, Binding, Excision, Reforging, Ruin, the Whetstone) are in data/lib/chaos_orbs.lua.

ChaosCrafting = ChaosCrafting or {}
local C = ChaosCrafting
if not ChaosRarity then
	dofile("data/lib/chaos_rarity.lua")
end
if not ChaosItemMods then
	dofile("data/lib/chaos_item_mods.lua")
end
local M = ChaosItemMods
if not ChaosJewelry then
	-- rings and necklaces as gear: the consumables that never are (server/README.md "Rings and necklaces as gear")
	ChaosJewelry = dofile("data/lib/chaos_jewelry.lua")
end
if not ChaosGems then
	dofile("data/lib/chaos_gems.lua") -- sockets and gems (server/README.md "Gems and sockets")
end
local G = ChaosGems
if not ChaosIdentify then
	dofile("data/lib/chaos_identify.lua") -- Legendary and better drops come unidentified (O1176)
end
local I = ChaosIdentify

-- ---------------------------------------------------------------------------------------------------------------
-- configuration
-- ---------------------------------------------------------------------------------------------------------------
C.config = {
	-- orbs in the order the bench shows them. id = server item id. The three new ids (24688, 24691, 24697) are unused
	-- stackable rune stones without an items.xml entry; server/tools/install_crafting.py gives them their names.
	orbs = {
		{key = "transmutation", kind = "whole", safety = "random", id = 29851, name = "Orb of Awakening",
			text = "Turns a normal item into a Common or Uncommon one with random modifiers (tiers by its item level).",
			keyText = "Gives a Rift Key without modifiers one modifier.",
			wsText = "Turns a Normal waystone into a Magic one with one modifier."},
		{key = "alchemy", kind = "whole", safety = "random", id = 24691, name = "Orb of Gilding",
			text = "Turns a normal item into a Magic, Rare or Legendary one with random modifiers (tiers by its item level).",
			keyText = "Gives a Rift Key without modifiers two or three modifiers.",
			wsText = "Turns a Normal waystone into a Rare one with four to six modifiers."},
		{key = "exalted", kind = "add", safety = "random", id = 29855, name = "Orb of Grafting",
			text = "Adds one random modifier on an open prefix or suffix of an item with a rarity.",
			keyText = "Adds one modifier to a Rift Key (three at most).",
			wsText = "Adds one modifier to a waystone (Magic: one prefix and one suffix; Rare: three of each)."},
		{key = "annulment", kind = "whole", safety = "risky", id = 24697, name = "Orb of Unmaking",
			text = "Removes one random modifier that is not bound.",
			keyText = "Removes one random modifier of a Rift Key.",
			wsText = "Removes one random modifier of a waystone."},
		{key = "scouring", kind = "whole", safety = "risky", id = 24688, name = "Orb of Erasure",
			text = "Removes the rarity, every modifier and every bind: a normal item again (item level and quality stay).",
			keyText = "Removes every modifier of a Rift Key.",
			wsText = "Turns a waystone back into a Normal one."},
		{key = "chaos", kind = "whole", safety = "risky", id = 29856, name = "Orb of Upheaval",
			text = "Rerolls every modifier that is not bound (rarity, item level and quality stay).",
			keyText = "Rerolls the modifiers of a Rift Key (one to three new ones).",
			wsText = "Rerolls the modifiers of a waystone, keeping it Magic or Rare."},
		{key = "divine", kind = "whole", safety = "risky", id = 29857, name = "Orb of Fate",
			text = "Raises the rarity one step with new modifiers (Legendary: a small chance of Divine); item level and quality stay. Not on an item with a bound modifier.",
			keyText = "Rerolls the values of a Rift Key's modifiers inside their ranges.",
			wsText = "Turns a Magic waystone into a Rare one with one more modifier; on a Rare one rerolls the values."},
		-- gems and sockets (chaos_gems_config.lua socketOrb; install_gems.py names the rune stone)
		{key = "sockets", kind = "sockets", safety = "random", id = ChaosGems.config.socketOrb.id, name = ChaosGems.config.socketOrb.name,
			text = ChaosGems.config.socketOrb.text,
			keyText = "Rift Keys have no sockets.",
			wsText = "Waystones have no sockets."}
	},

	-- the rarities a craft can give, in order (ChaosRarity: Common, Uncommon, Magic, Rare, Legendary, Divine; Unique is
	-- never rolled). The index is the rank, not the stored id: C.rarityName(id) names an id.
	rarityNames = ChaosRarity.storedNames(),
	rarityIds = ChaosRarity.storedIds(),

	-- the attack / defense / armor / hit chance bonus of a rarity (index = rank): {min, max}; the bonus is
	-- min + floor(item level x (max - min + 1) / 100). Before the seven rarities: 15 rows from {1, 1} to {9, 15}
	baseBonus = {{1, 1}, {1, 2}, {1, 3}, {2, 4}, {3, 7}, {6, 12}},

	maxElements = 1, -- element modifiers per weapon (the stock roll never gives more than one)

	-- Orbs of Awakening and Gilding: {rarity id, weight}. Awakening: Common or Uncommon; Gilding: Magic, Rare or Legendary
	transmutation = {{1, 65}, {2, 35}},
	alchemy = {{3, 60}, {4, 30}, {5, 10}},

	-- the Orb of Fate (owner 2026-10-22: it must raise the rarity, the old stock roll made most items normal): one rank
	-- up (Normal -> Common .. Rare -> Legendary) with a new set of modifiers; on a Legendary item fateDivineChance % to
	-- become Divine, else nothing changes (the orb is spent); a Divine item refuses it
	fateDivineChance = 5,

	-- items no orb may touch (boats, same list as customs/rarity/reroll_rarity_stats.lua)
	excludedItems = {[27797] = true, [27798] = true, [27799] = true, [27800] = true, [27801] = true, [27802] = true},

	-- the level the crafting system opens at (the bench, Salvage and the orbs' use-with): below it every entry point says so.
	-- The top menu (unlocks_config.lua "crafting") shows the entry at this level; tests/unlocks_test.lua reads this field
	minLevel = 20,

	historySize = 8, -- crafts shown on the bench
	historyTable = "chaos_crafting_log", -- server/sql/chaos.sql
	historyKeepDays = 60
}

-- ---------------------------------------------------------------------------------------------------------------
-- modifier catalogue (keys and labels exactly as item.cpp writes them)
-- ---------------------------------------------------------------------------------------------------------------
-- O464: only the physical absorb still rolls (armour and shields, its own ladder `physabsorb`: it adds to the armour share
-- as the physical reduction). The nine per-type rows (noRoll) are read on the items that carry one: the player defence layer
-- counts each as a source of the resistance of its group, and an item that is upgraded gets the resistance modifier of its
-- group instead (ChaosCrafting.upgradeItem, M.absorbToResist).
C.absorbs = {
	{key = "rarity_physicalAbsorb", label = "Physical", engine = "physabsorb", kinds = {armor = true, shield = true}},
	{key = "rarity_energyAbsorb", label = "Energy", noRoll = true},
	{key = "rarity_earthAbsorb", label = "Earth", noRoll = true},
	{key = "rarity_fireAbsorb", label = "Fire", noRoll = true},
	{key = "rarity_drownAbsorb", label = "Drown", noRoll = true},
	{key = "rarity_iceAbsorb", label = "Ice", noRoll = true},
	{key = "rarity_holyAbsorb", label = "Holy", noRoll = true},
	{key = "rarity_deathAbsorb", label = "Death", noRoll = true},
	{key = "rarity_waterAbsorb", label = "Water", noRoll = true},
	{key = "rarity_arcaneAbsorb", label = "Arcane", noRoll = true}
}
-- one melee skill (server/README.md "One melee skill"; beta report 2026-10-22): sword, axe and club modifiers are one
-- "Melee" modifier, distance is "Ranged". The base rarity script gives a melee modifier to all three engine skills
-- (tools/patch_melee_skill.py), so it raises the best of them, the player's Melee. New rolls use the sword key only
-- (noRoll: club and axe, kept to read older items); an item gets one melee modifier at most (C.candidates).
C.MELEE_KEYS = {rarity_swordskill = true, rarity_axeskill = true, rarity_clubskill = true}
C.skills = {
	{key = "rarity_fistSkill", label = "Fist", kind = "combat"},
	{key = "rarity_clubSkill", label = "Melee", kind = "combat", noRoll = true},
	{key = "rarity_swordSkill", label = "Melee", kind = "combat"},
	{key = "rarity_axeSkill", label = "Melee", kind = "combat", noRoll = true},
	{key = "rarity_distanceSkill", label = "Ranged", kind = "combat"},
	{key = "rarity_shieldSkill", label = "Shielding", kind = "combat"},
	{key = "rarity_fishingSkill", label = "Fishing", kind = "profession"},
	{key = "rarity_craftingSkill", label = "Crafting", kind = "profession"},
	-- the six crafting professions left the roll pool in O461 (only the crafting bench read them; fishing and crafting stay);
	-- the rows stay to read the items that carry one
	{key = "rarity_woodcuttingSkill", label = "Woodcutting", kind = "profession", noRoll = true},
	{key = "rarity_miningSkill", label = "Mining", kind = "profession", noRoll = true},
	{key = "rarity_herbalistSkill", label = "Herbalism", kind = "profession", noRoll = true},
	{key = "rarity_armorsmithSkill", label = "Armorsmithing", kind = "profession", noRoll = true},
	{key = "rarity_weaponsmithSkill", label = "Weaponsmithing", kind = "profession", noRoll = true},
	{key = "rarity_jewelsmithSkill", label = "Jewelsmithing", kind = "profession", noRoll = true},
	{key = "rarity_maglevelSkill", label = "Magic", kind = "combat"}
}
-- the pairs of one engine chance and one engine amount that are ONE modifier: only the life and mana leech pairs of items
-- from before O461 (noRoll: the Lua modifiers lifeleech ... replaced them); ChaosCrafting.upgradeItem turns a pair into one
-- of those. The critical pair is two modifiers since O461 (C.singles).
C.specials = {
	{key = "rarity_manaLeechChance", key2 = "rarity_manaLeechAmount", label = "Mana Chance", label2 = "Mana Amount",
		kind = "leech", noRoll = true},
	{key = "rarity_lifeLeechChance", key2 = "rarity_lifeLeechAmount", label = "Life Chance", label2 = "Life Amount",
		kind = "leech", noRoll = true}
}
-- one engine attribute each, rolled alone (O461): Critical Strike Chance (points) and Critical Strike Damage (percent). The base
-- script (customs/rarity/base_rarity.lua) turns each attribute into its own condition when the item is worn, so neither needs
-- the other. `engine` = the group of ChaosItemMods.config.engine that holds the tiers.
-- O471 (2026-11-10): both roll on the weapon, the necklace and the ring only (before: also the badge and the quiver). Items
-- that already carry one keep it: readMods reads every attribute an item has, whatever its kind allows. The character caps
-- are in ChaosItemMods.config.crit.
C.singles = {
	{key = "rarity_criticalHitChance", label = "Critical Strike Chance", engine = "critchance",
		kinds = {weapon = true, jewel = true}},
	{key = "rarity_criticalHitAmount", label = "Critical Strike Damage", engine = "critdamage",
		kinds = {weapon = true, jewel = true}}
}
C.elements = {
	{key = "rarity_elementfire", label = "Fire"},
	{key = "rarity_elementice", label = "Ice"},
	{key = "rarity_elementenergy", label = "Energy"},
	{key = "rarity_elementdeath", label = "Death"},
	{key = "rarity_elementearth", label = "Earth"},
	{key = "rarity_elementwater", label = "Water"},
	{key = "rarity_elementarcane", label = "Arcane"},
	{key = "rarity_elementholy", label = "Holy"}
}

C.orbByKey, C.orbById = {}, {}
-- the level gate: true when a character of `level` may craft; else false and the level that opens it
function C.levelGate(level)
	local need = C.config.minLevel
	if (tonumber(level) or 0) >= need then
		return true, need
	end
	return false, need
end

local function indexOrb(orb)
	C.orbByKey[orb.key] = orb
	C.orbById[orb.id] = orb
end
for _, orb in ipairs(C.config.orbs) do
	indexOrb(orb)
end

-- add an orb (orbs v2): {key, id, name, text, keyText, check, apply, preview}. On gear the orb's own check / apply /
-- preview run instead of the built-in rules (the common ones - gear, unique, stack - are checked first); Rift Keys
-- refuse it unless it has keyCheck / keyApply. crafting.lua registers a use-with action for every orb in
-- C.config.orbs when it loads, so add orbs before it (a data/lib file).
function C.addOrb(orb)
	assert(type(orb) == "table" and orb.key and orb.id and orb.name, "orb needs key, id and name")
	if C.orbByKey[orb.key] then
		return C.orbByKey[orb.key]
	end
	table.insert(C.config.orbs, orb)
	indexOrb(orb)
	return orb
end

-- random source; tests replace it
C.random = function(a, b)
	return math.random(a, b)
end

-- ---------------------------------------------------------------------------------------------------------------
-- the affix list: every modifier type an item may roll, the engine's and the Chaos ones, with side, weight, tiers
-- {key (attribute), key2, group, label, label2, side, weight, tiers, kinds (nil = any gear), chaosKey, def}
-- ---------------------------------------------------------------------------------------------------------------
local affixCache
function C.affixes()
	if affixCache then
		return affixCache
	end
	local E, list = M.config.engine, {}
	-- name = the engine group whose ranges before 2026-10-18 (M.legacyEngine) read the tier of an old item
	local function add(row, e, name)
		row.side, row.weight, row.tiers, row.legacy = e.side, e.weight, e.tiers, M.legacyEngine[name]
		list[#list + 1] = row
	end
	for _, a in ipairs(C.absorbs) do
		add({key = a.key, group = "absorb", label = a.label, kinds = a.kinds, noRoll = a.noRoll}, E[a.engine or "absorb"], "absorb")
	end
	for _, s in ipairs(C.skills) do
		local name = s.kind == "profession" and "profession" or "skill"
		add({key = s.key, group = "skill", label = s.label, noRoll = s.noRoll}, E[name], name)
	end
	for _, s in ipairs(C.specials) do
		add({key = s.key, key2 = s.key2, group = "special", label = s.label, label2 = s.label2, noRoll = s.noRoll}, E[s.kind],
			s.kind)
	end
	for _, s in ipairs(C.singles) do
		local row = {key = s.key, group = "single", label = s.label, kinds = s.kinds}
		add(row, E[s.engine], s.engine)
		row.legacy = nil -- the old ranges belong to the pair: a lone value reads from today's tiers until it is upgraded
	end
	for _, def in ipairs(M.config.mods) do
		list[#list + 1] = {key = M.attr(def.key), chaosKey = def.key, group = "chaos", label = def.label, side = def.side,
			weight = def.weight, tiers = def.tiers, legacy = M.legacy[def.key], kinds = def.kinds, def = def,
			noRoll = def.noRoll, needs = def.needs, minTier = def.minTier}
	end
	for _, e in ipairs(C.elements) do
		add({key = e.key, group = "element", label = e.label}, E.element, "element")
	end
	affixCache = list
	C.affixByKey = {}
	for _, a in ipairs(list) do
		C.affixByKey[a.key:lower()] = a
	end
	return list
end

-- every custom attribute key a rolled item may carry (rarity, item level, each modifier and its tier mark): what a
-- script that copies an item by hand (the Guild Stash) must copy
function C.attributeKeys()
	local out = {"rarity", M.ILVL, "combatPowerLevel", M.QUALITY, M.RUINED, M.EXTRA, M.CORRUPTED, M.IMPLICIT, M.NAME_MARK,
		M.VERSION, M.WEAPON_BASE, C.GROWN or "chaos_wgrow", I.ATTR}
	for _, a in ipairs(C.affixes()) do
		out[#out + 1] = a.key
		if a.key2 then
			out[#out + 1] = a.key2
		end
		out[#out + 1] = M.tierAttr(a.key)
		out[#out + 1] = M.rawAttr(a.key)
		out[#out + 1] = M.bindAttr(a.key)
	end
	for _, k in ipairs(ChaosVeiled and ChaosVeiled.ATTRS or {}) do
		out[#out + 1] = k -- the veiled slot (chaos_veiled.lua)
	end
	return out
end

function C.affixOf(key)
	C.affixes()
	return C.affixByKey[tostring(key):lower()]
end

-- ---------------------------------------------------------------------------------------------------------------
-- reading an item
-- ---------------------------------------------------------------------------------------------------------------
local function num(v)
	if type(v) == "number" then
		return v
	end
	if type(v) == "userdata" or type(v) == "table" then
		local ok, n = pcall(function() return tonumber(v.value) end)
		return ok and n or nil
	end
	return tonumber(v)
end

local function custom(item, key)
	local ok, v = pcall(function() return item:getCustomAttribute(key) end)
	if not ok then
		return nil
	end
	return v
end

function C.customNumber(item, key)
	return num(custom(item, key)) or 0
end

-- the rarity as a stored id (1, 2, 3, 4, 5 or 10; 0 = none): an old item with another id reads as the rarity it became,
-- ChaosRarity.canon (a drop's rarity is a text while the engine's own roll passes the corpse: C.shield)
function C.rarityOf(item)
	return ChaosRarity.canon(C.customNumber(item, "rarity")) % ChaosRarity.UNIQUE -- 0 .. 10 (a stored id, 16 never)
end

function C.rarityName(r)
	return ChaosRarity.name(r) or ("Rarity " .. tostring(r))
end

function C.levelOf(item)
	return M.itemLevelOf(item)
end

function C.isUnique(item)
	if custom(item, "chaos_unique") ~= nil then
		return true
	end
	-- a unique made before the marker existed: its base id has a spec and it carries the spec's name
	local spec = ChaosUniqueSpecs and ChaosUniqueSpecs[item:getId()]
	if spec and ITEM_ATTRIBUTE_NAME then
		local ok, name = pcall(function() return item:getAttribute(ITEM_ATTRIBUTE_NAME) end)
		if ok and name == spec.name then
			return true
		end
	end
	return false
end

-- the tier of a modifier: stored, else from its value (a critical / leech pair: from its amount)
local function tierOf(item, affix, value)
	local t = M.storedTier(item, affix.key)
	if t then
		return t
	end
	return M.tierOfValue(affix.legacy or affix.tiers, value) -- no stored tier: an item rolled before the ranges were raised
end

-- list of modifiers in description order:
-- {group, key, key2, label, label2, value, value2, tier, side, lo, hi, chaosKey, affix, implicit}. The corrupted implicit
-- of a Void Orb (chaos_orbs.lua) has side "implicit" and implicit = true: it takes no prefix or suffix slot.
function C.readMods(item)
	C.upgradeItem(item) -- an item of an older version gets today's numbers before anything reads them (see below)
	local mods = {}
	local implicitKey = M.implicitKey(item)
	local function push(m, affix, tierValue)
		m.affix = affix
		m.side = affix and affix.side or "suffix"
		if implicitKey and m.key:lower() == implicitKey then
			m.side, m.implicit = "implicit", true
		end
		m.tier = affix and tierOf(item, affix, tierValue) or 1
		m.bound = M.isBound(item, m.key)
		m.power = affix and affix.def and M.isPower(affix.def) or false
		if affix then
			-- an item without a stored tier was rolled before the ranges were raised (2026-10-18): its range is the old one
			local ranges = (affix.legacy and not M.storedTier(item, affix.key)) and affix.legacy or affix.tiers
			local r = M.tierRange(ranges, m.tier)
			m.lo, m.hi = r[1], r[2]
			if m.group == "special" then
				m.lo, m.hi = C.specialChance(r[1]), C.specialChance(r[2]) -- the chance part (value); value2 = amount
				m.lo2, m.hi2 = r[1], r[2]
			end
		end
		mods[#mods + 1] = m
	end
	C.affixes()
	for _, a in ipairs(C.absorbs) do
		local v = C.customNumber(item, a.key)
		if v ~= 0 then
			push({group = "absorb", key = a.key, label = a.label, value = v}, C.affixOf(a.key), v)
		end
	end
	for _, s in ipairs(C.skills) do
		local v = C.customNumber(item, s.key)
		if v ~= 0 then
			push({group = "skill", key = s.key, label = s.label, value = v}, C.affixOf(s.key), v)
		end
	end
	for _, s in ipairs(C.specials) do
		local v, v2 = C.customNumber(item, s.key), C.customNumber(item, s.key2)
		if v ~= 0 or v2 ~= 0 then
			push({group = "special", key = s.key, key2 = s.key2, label = s.label, label2 = s.label2, value = v, value2 = v2},
				C.affixOf(s.key), v2 ~= 0 and v2 or v)
		end
	end
	for _, s in ipairs(C.singles) do
		local v = C.customNumber(item, s.key)
		if v ~= 0 then
			push({group = "single", key = s.key, label = s.label, value = v}, C.affixOf(s.key), v)
		end
	end
	for _, m in ipairs(M.read(item)) do
		push({group = "chaos", key = M.attr(m.key), chaosKey = m.key, label = m.label, value = m.value},
			C.affixOf(M.attr(m.key)), m.value)
	end
	for _, e in ipairs(C.elements) do
		local v = C.customNumber(item, e.key)
		if v ~= 0 then
			push({group = "element", key = e.key, label = e.label, value = v}, C.affixOf(e.key), v)
		end
	end
	return mods
end

-- prefixes and suffixes on the item: p, s (a corrupted implicit is neither)
function C.sideCounts(mods)
	local p, s = 0, 0
	for _, m in ipairs(mods) do
		if m.side == "prefix" then
			p = p + 1
		elseif m.side ~= "implicit" then
			s = s + 1
		end
	end
	return p, s
end

-- text of one modifier, as item.cpp writes it into the description
function C.modText(m)
	if m.group == "absorb" or m.group == "single" then
		return string.format("%s +%d%%", m.label, m.value)
	elseif m.group == "skill" then
		return string.format("%s +%d", m.label, m.value)
	elseif m.group == "special" then
		return string.format("%s +%d%%, %s +%d%%", m.label, m.value, m.label2, m.value2 or m.value)
	elseif m.group == "chaos" then
		return M.text(m.chaosKey, m.value)
	end
	return string.format("%s +%d%% dmg", m.label, m.value)
end

-- with the tier: "Sword +2 (T3)"
function C.modTierText(m)
	return string.format("%s (T%d%s)", C.modText(m), m.tier or 1, m.bound and ", bound" or "")
end

-- the modifier part of the description: "Prefixes: Sword +2 (T3); Fire +5% dmg (T2). Suffixes: Earth +2% (T4)"
-- (a corrupted implicit first: "Corrupted implicit: Block Chance +12% (T8)")
function C.modsText(mods)
	local pre, suf, imp = {}, {}, {}
	for _, m in ipairs(mods) do
		local list = m.side == "prefix" and pre or (m.side == "implicit" and imp or suf)
		list[#list + 1] = C.modTierText(m)
	end
	local parts = {}
	if #imp > 0 then
		parts[#parts + 1] = "Corrupted implicit: " .. table.concat(imp, "; ")
	end
	if #pre > 0 then
		parts[#parts + 1] = "Prefixes: " .. table.concat(pre, "; ")
	end
	if #suf > 0 then
		parts[#parts + 1] = "Suffixes: " .. table.concat(suf, "; ")
	end
	return table.concat(parts, ". ")
end

-- ---------------------------------------------------------------------------------------------------------------
-- eligibility
-- ---------------------------------------------------------------------------------------------------------------
local function itemType(item)
	local ok, it = pcall(function() return ItemType(item:getId()) end)
	return ok and it or nil
end

local function typeNumber(it, method)
	local ok, v = pcall(function() return it[method](it) end)
	return ok and tonumber(v) or 0
end

-- gear that can carry a rarity: same test as the stock reroll script (isRerollable) plus an equipment slot
-- true when a slot position names a retired slot (deck 4096, ship 16384, belt 32768; the badge bit 8192 next to the
-- deck bit is the base's "deckbadge" of the decks) and nothing but the hands besides
function C.retiredOnly(slot)
	slot = tonumber(slot) or 0
	local function bit(b)
		return math.floor(slot / b) % 2 == 1
	end
	local retired = 0
	for _, b in ipairs({4096, 16384, 32768}) do
		if bit(b) then
			retired = retired + b
		end
	end
	if retired == 0 then
		return false
	end
	if bit(4096) and bit(8192) then
		retired = retired + 8192
	end
	local rest = slot - retired
	return rest % 16 == 0 and rest < 64
end

function C.isGear(item)
	local it = itemType(item)
	if not it then
		return false
	end
	if C.config.excludedItems[item:getId()] then
		return false
	end
	-- a consumable ring or amulet (stealth ring, stone skin amulet ...) keeps its charges or duration: no modifiers
	if ChaosJewelry and ChaosJewelry.isConsumable(item:getId()) then
		return false
	end
	local ok, flag = pcall(function() return it:isContainer() or it:isStackable() end)
	if not ok or flag then
		return false
	end
	if typeNumber(it, "getSlotPosition") == 0 and typeNumber(it, "getWeaponType") == 0 then
		return false
	end
	-- the retired slots (engine patch 0058: deck, ship, belt, gloves; server/README.md "Badge slot"): an item worn
	-- nowhere else is no gear (no item level, rarity or orbs). A badge (slotType "badge": the badge bit without the
	-- deck bit) is gear.
	if C.retiredOnly(typeNumber(it, "getSlotPosition")) then
		return false
	end
	-- a quiver has no stats of its type: its implicit modifiers live in chaos_archery_config.lua
	if M.kindOfType(it) == "quiver" then
		return true
	end
	if typeNumber(it, "getWeaponType") ~= 0 then
		return true
	end
	for _, m in ipairs({"getArmor", "getAttack", "getDefense", "getHitChance"}) do
		if typeNumber(it, m) > 0 then
			return true
		end
	end
	-- a slot other than the hands (head .. ring, ammo, the base's extra slots): equipment, as before
	local slot = typeNumber(it, "getSlotPosition")
	if slot % 16 ~= 0 or slot >= 64 then
		return true
	end
	-- the hands only: every item type's default slot (SLOTP_HAND = 48). The engine's getAbilities() always has the
	-- tables below, zeros included, so only a value above 0 counts. Before 2026-10-22 the tables alone did: every
	-- non-stackable item (a catalyst, a quest item, a trophy) was gear, and a drop of one got an item level.
	local okAb, ab = pcall(function() return it:getAbilities() end)
	if okAb and type(ab) == "table" then
		for _, key in ipairs({"skills", "absorbPercent", "specialSkills"}) do
			if type(ab[key]) == "table" then
				for _, v in pairs(ab[key]) do
					if (tonumber(v) or 0) > 0 then
						return true
					end
				end
			end
		end
	end
	return false
end

-- weapons with an attack and no element of their own may carry an element modifier (as item.cpp)
function C.canHaveElement(item)
	local it = itemType(item)
	if not it then
		return false
	end
	return typeNumber(it, "getWeaponType") ~= 0 and typeNumber(it, "getAttack") > 0
		and typeNumber(it, "getElementDamage") <= 0
end

-- true when the item has no rarity, no modifiers and no rolled level (the +N upgrade scripts write one too; the item
-- level of a plain drop, "chaos_ilvl", does not count)
function C.isNormal(item)
	return C.rarityOf(item) == 0 and #C.readMods(item) == 0 and C.customNumber(item, "combatPowerLevel") == 0
end

function C.maxMods(rarity)
	return M.maxMods(rarity)
end

-- every modifier this item may carry: its rarity's, plus the one extra slot an Orb of Ruin gave
function C.maxModsOf(item, rarity)
	return M.maxMods(rarity or C.rarityOf(item)) + (M.extraSide(item) and 1 or 0)
end

-- how many modifiers are bound / how many may be
function C.bindCount(mods)
	local n = 0
	for _, m in ipairs(mods) do
		if m.bound then
			n = n + 1
		end
	end
	return n
end

-- the modifiers that could still be added: list of {entry = affix, weight}. Not on the item yet, allowed on its kind,
-- an open side (rarity's prefix / suffix limit, plus the extra slot; rarity = the item's unless given), one element at
-- most on a weapon that may have one, a legendary power only from Legendary on and only one per item. opts.extra = true:
-- one more than the limit on each side (the Orb of Ruin's extra slot).
function C.candidates(item, rarity, mods, opts)
	mods = mods or C.readMods(item)
	rarity = rarity or C.rarityOf(item)
	local have, elements, powers, melee = {}, 0, 0, false
	for _, m in ipairs(mods) do
		have[m.key:lower()] = true
		melee = melee or C.MELEE_KEYS[m.key:lower()] == true
		if m.group == "element" then
			elements = elements + 1
		end
		if m.power then
			powers = powers + 1
		end
	end
	local p, s = C.sideCounts(mods)
	local extra = opts and opts.extra and 1 or 0
	local open = {prefix = p < M.sideLimitOf(item, "prefix", rarity) + extra,
		suffix = s < M.sideLimitOf(item, "suffix", rarity) + extra}
	local kind = M.kindOf(item)
	local it = itemType(item)
	local elementOk = elements < C.config.maxElements and C.canHaveElement(item)
	local powerOk = rarity >= M.config.powers.minRarity and powers < M.config.powers.maxPerItem
	-- the best tier the item level allows (opts.level, else the item's own): a modifier with a gate above it (minTier) cannot roll
	local top = M.maxTierFor(opts and opts.level or C.orbLevel(item))
	local out = {}
	for _, a in ipairs(C.affixes()) do
		local isPower = a.def and M.isPower(a.def)
		if not have[a.key:lower()] and open[a.side] and M.allowed(a, kind, it) and (a.group ~= "element" or elementOk)
				and (not isPower or powerOk) and not a.noRoll and not (melee and C.MELEE_KEYS[a.key:lower()])
				and (a.minTier or 1) <= top then
			out[#out + 1] = {entry = a, weight = a.weight}
		end
	end
	return out
end

C.reasons = {
	notGear = "This item cannot carry modifiers.",
	unique = "Unique items cannot be changed by orbs.",
	fixed = "Items with fixed values cannot be changed by orbs.",
	stack = "Orbs work on a single item.",
	needNormal = "This orb works only on a normal item (no rarity, no modifiers).",
	needRarity = "This orb works only on an item with a rarity.",
	full = "This item has no free modifier slot.",
	sidesFull = "Every open prefix and suffix of this item is taken.",
	noMods = "This item has no modifier to remove.",
	nothingToAdd = "There is no modifier left that this item could get.",
	unknownOrb = "Unknown orb.",
	ruined = "This item is ruined: no orb can change it any more.",
	corrupted = "This item is corrupted: no orb can change it any more.",
	unidentified = "This item is unidentified. Use a Scroll of Identify on it first.",
	locked = "The item is locked. Unlock it first.",
	storeItem = "Store items cannot be corrupted.",
	voidRarity = "A Void Orb works only on Rare or better gear.",
	allBound = "Every modifier of this item is bound.",
	noneBound = "This item has no bound modifier.",
	tooManyBinds = "This item has all the bound modifiers its rarity allows.",
	needMod = "Choose a modifier of the item first.",
	badMod = "That modifier cannot be chosen for this orb.",
	hasBound = "Bound modifiers stop this orb: use an Orb of Erasure first.",
	maxRarity = "This item has the highest rarity already.",
	qualityFull = "This item has all the quality it can get.",
	needMods = "This item has no attack, defence or armour for the quality to act on.", -- O461: quality acts on the base bonus
	ruinNothing = "Nothing left to risk: the item has no modifier an Orb of Ruin could improve.",
	keyNeedNone = "This orb works only on a Rift Key without modifiers.",
	keyNoMods = "This Rift Key has no modifiers.",
	keyFull = "This Rift Key has the most modifiers a key can have.",
	keyNothing = "There is no modifier left that this Rift Key could get.",
	keySockets = "Rift Keys have no sockets.",
	keyOrb = "This orb does not work on Rift Keys.",
	wsNeedNormal = "This orb works only on a Normal waystone (no modifiers).",
	wsNoMods = "This waystone has no modifiers.",
	wsFull = "This waystone has every modifier a Rare waystone can carry.",
	wsMagicFull = "A Magic waystone carries one prefix and one suffix: an Orb of Fate makes it Rare.",
	wsSockets = "Waystones have no sockets.",
	wsOrb = "This orb does not work on waystones.",
	nothingToRaise = "No modifier of this item can rise: bound ones stay and the top tier is the limit.",
	crownTop = "This item is at the highest rarity a Crown Orb can lift it to."
}

-- the modifiers an orb may be aimed at (attribute keys), for the orbs that take one (orb.pick); empty = none
function C.pickList(orbKey, item)
	local orb = C.orbByKey[orbKey]
	if not orb or not item then
		return {}
	end
	if C.isRiftKey(item) then
		return orb.keyPick and orb.keyPick(item) or {}
	end
	if C.isWaystone(item) then
		return {}
	end
	return orb.pick and orb.pick(item) or {}
end

-- can this orb be used on this item? returns true or false, reasonCode. opts.mod = the attribute key of the modifier it is
-- aimed at (orbs with `pick`; none = the orb chooses at random where it may)
function C.check(orbKey, item, opts)
	local orb = C.orbByKey[orbKey]
	if not orb then
		return false, "unknownOrb"
	end
	if item and C.isWaystone(item) then
		local WM = ChaosWaystoneMods
		return ChaosWaystoneModsCore.orbCheck(WM.config, orbKey, WM.read(item))
	end
	if item and C.isRiftKey(item) then
		if orb.check and not orb.keyCheck then
			return false, "keyOrb"
		end
		if orb.keyCheck then
			return orb.keyCheck(item)
		end
		return C.keyCheck(orbKey, item)
	end
	if not item or not C.isGear(item) then
		return false, "notGear"
	end
	if I.is(item) then
		return false, "unidentified"
	end
	if M.isRuined(item) then
		return false, "ruined"
	end
	if M.isCorrupted(item) then
		return false, "corrupted"
	end
	if orbKey == "sockets" then
		local okS, why = G.orbCheck(item)
		if not okS then
			return false, C.reasons[why] and why or (G.reasons[why] or why) -- unique, notGear, stack: the orbs' own codes
		end
		return true
	end
	if C.isUnique(item) then
		return false, "unique"
	end
	if C.hasFixedValues(item) then
		if orb.check then
			local okOrb, whyOrb = orb.check(item, opts)
			if not okOrb then
				return false, whyOrb
			end
		end
		return false, "fixed"
	end
	local okCount, count = pcall(function() return item:getCount() end)
	if okCount and tonumber(count) and count > 1 then
		return false, "stack"
	end
	if orb.check then
		return orb.check(item, opts)
	end
	local rarity = C.rarityOf(item)
	if orbKey == "transmutation" or orbKey == "alchemy" then
		if not C.isNormal(item) then
			return false, "needNormal"
		end
	elseif orbKey == "divine" then
		if C.bindCount(C.readMods(item)) > 0 then
			return false, "hasBound"
		end
		if ChaosRarity.rank(rarity) >= 6 then
			return false, "maxRarity"
		end
		return true
	else
		if rarity == 0 then
			return false, "needRarity"
		end
		local mods = C.readMods(item)
		if orbKey == "exalted" then
			if #mods >= C.maxModsOf(item, rarity) then
				return false, "full"
			end
			if #C.candidates(item, rarity, mods) == 0 then
				local p, s = C.sideCounts(mods)
				return false, (p >= M.sideLimitOf(item, "prefix", rarity) or s >= M.sideLimitOf(item, "suffix", rarity))
					and "sidesFull" or "nothingToAdd"
			end
		elseif orbKey == "annulment" then
			if #mods == 0 then
				return false, "noMods"
			end
			if #mods == C.bindCount(mods) then
				return false, "allBound"
			end
		elseif orbKey == "chaos" then
			if #mods > 0 and #mods == C.bindCount(mods) then
				return false, "allBound"
			end
		end
	end
	return true
end

-- ---------------------------------------------------------------------------------------------------------------
-- rolls
-- ---------------------------------------------------------------------------------------------------------------
function C.weighted(rows) -- rows = {{value, weight}, ...}; a weight may be a half (the Chaos Resistance modifier: 1.5)
	local total = 0
	for _, r in ipairs(rows) do
		total = total + r[2]
	end
	if total <= 0 then
		return nil
	end
	-- whole points: the random source takes whole numbers (Lua 5.3 refuses a fraction); halves are counted in half points
	local unit = total == math.floor(total) and 1 or 2
	local roll, acc = C.random(1, math.floor(total * unit + 0.5)) / unit, 0
	for _, r in ipairs(rows) do
		acc = acc + r[2]
		if roll <= acc then
			return r[1]
		end
	end
	return rows[#rows][1]
end

-- the chance of a critical / leech pair rolled as `v` (the amount keeps v): about two thirds, as engine patch 0004
-- does since the chance rolls are uniform (1..6 -> 1, 1, 2, 3, 3, 4)
function C.specialChance(v)
	return math.max(1, math.floor((2 * v + 1) / 3))
end

-- the Orb of Fate: the stored id one rank above the item's rarity (Divine is 10); from Legendary only at
-- fateDivineChance %, else the item's own rarity (no change)
function C.rollDivineRarity(item)
	local current = item and C.rarityOf(item) or 0
	local rank = ChaosRarity.rank(current)
	if rank >= 6 then
		return current
	end
	if rank == 5 and C.random(1, 100) > C.config.fateDivineChance then
		return current
	end
	return ChaosRarity.idOfRank(rank + 1)
end

-- item quality in percent (0 when none)
function C.qualityOf(item)
	return M.qualityOf(item)
end

local function removeCustom(item, key)
	pcall(function() item:removeCustomAttribute(key) end)
end

-- write one modifier of `affix` at `tier` (the value rolled inside the tier unless given). Since O461 the value is stored as
-- rolled: item quality no longer multiplies it (it acts on the base bonus, C.applyBaseBonus), and the version mark says the
-- item follows today's numbers. A raw "cv_" value of an older item goes. Returns the modifier.
function C.writeAffix(item, affix, tier, value, rand)
	rand = rand or C.random
	local r = M.tierRange(affix.tiers, tier)
	value = value or rand(r[1], r[2])
	local m = {group = affix.group, key = affix.key, key2 = affix.key2, label = affix.label, label2 = affix.label2,
		chaosKey = affix.chaosKey, side = affix.side, tier = tier, lo = r[1], hi = r[2], affix = affix,
		bound = M.isBound(item, affix.key), power = affix.def and M.isPower(affix.def) or false}
	if affix.group == "chaos" then
		M.set(item, affix.chaosKey, value, tier)
		m.value = value
	elseif affix.group == "special" then
		m.value, m.value2 = C.specialChance(value), value
		item:setCustomAttribute(affix.key, m.value)
		item:setCustomAttribute(affix.key2, m.value2)
		M.setTier(item, affix.key, tier)
		m.lo, m.hi, m.lo2, m.hi2 = C.specialChance(r[1]), C.specialChance(r[2]), r[1], r[2]
	else
		item:setCustomAttribute(affix.key, value)
		M.setTier(item, affix.key, tier)
		m.value = value
	end
	removeCustom(item, M.rawAttr(affix.key))
	item:setCustomAttribute(M.VERSION, M.config.modVersion)
	return m
end

-- roll one modifier of `affix` on an item of item level `level`: the tier among those the level allows (and its own gate
-- allows), the value inside the tier
function C.rollAffix(item, affix, level, rand)
	rand = rand or C.random
	return C.writeAffix(item, affix, M.rollTier(level, rand, affix.minTier), nil, rand)
end

-- add `n` random modifiers (the rarity's side limits, the item's kind). Returns the added ones.
function C.rollAffixes(item, rarity, level, n, rand)
	rand = rand or C.random
	local added = {}
	for _ = 1, n or 0 do
		local affix = M.pick(C.candidates(item, rarity, nil, {level = level}), rand)
		if not affix then
			break
		end
		added[#added + 1] = C.rollAffix(item, affix, level, rand)
	end
	return added
end

-- the value a modifier was rolled at, before the item's quality
function C.rawValue(item, m)
	local v = custom(item, M.rawAttr(m.key))
	v = num(v)
	if v and v > 0 then
		return math.floor(v)
	end
	return m.group == "special" and m.value2 or m.value
end

-- remove one modifier (as C.readMods returns it); its tier, bind and rolled value go too. A bound modifier stays unless
-- force is set (the plain copies of the orbs). Returns true when it went.
function C.removeMod(item, m, force)
	if m.bound and not force then
		return false
	end
	if m.group == "chaos" then
		M.remove(item, m.chaosKey)
	else
		item:removeCustomAttribute(m.key)
		if m.key2 then
			item:removeCustomAttribute(m.key2)
		end
		M.removeTier(item, m.key)
	end
	removeCustom(item, M.rawAttr(m.key))
	removeCustom(item, M.bindAttr(m.key))
	return true
end

-- every modifier, tier mark, bind and the extra slot go (rarity, level and quality stay)
function C.clearMods(item)
	for _, m in ipairs(C.readMods(item)) do
		C.removeMod(item, m, true)
	end
	for _, a in ipairs(C.affixes()) do
		M.removeTier(item, a.key)
		removeCustom(item, M.rawAttr(a.key))
		removeCustom(item, M.bindAttr(a.key))
	end
	removeCustom(item, M.EXTRA)
	removeCustom(item, M.IMPLICIT)
	-- nothing old is left: whatever is written next follows today's numbers, and no read may upgrade the item in between
	-- (a forge sets the rarity and the base bonus before its first modifier)
	item:setCustomAttribute(M.VERSION, M.config.modVersion)
end

-- the modifier of an item under this attribute key (as C.readMods returns it) or nil
function C.modByKey(item, key, mods)
	key = tostring(key or ""):lower()
	for _, m in ipairs(mods or C.readMods(item)) do
		if m.key:lower() == key then
			return m
		end
	end
	return nil
end

-- bind (or free) one modifier. Returns true when it changed.
function C.setBound(item, m, on)
	if (m.bound and true or false) == (on and true or false) then
		return false
	end
	M.setBound(item, m.key, on)
	m.bound = on and true or false
	return true
end

-- new values inside the current tiers of every modifier that is not bound (the Orb of Tempering)
function C.rerollValues(item, rand)
	for _, m in ipairs(C.readMods(item)) do
		if m.affix and not m.bound then
			C.writeAffix(item, m.affix, m.tier, nil, rand)
		end
	end
	C.rewriteDescription(item)
end

-- new tiers (by the item level) and values for the same modifiers that are not bound (orbs v2); `only` = one modifier
function C.rerollTiers(item, rand, only)
	local level = C.orbLevel(item)
	for _, m in ipairs(C.readMods(item)) do
		if m.affix and not m.bound and (not only or m.key:lower() == tostring(only):lower()) then
			C.rollAffix(item, m.affix, level, rand)
		end
	end
	C.rewriteDescription(item)
end

-- the Orb of Whetstone: `stones` x the configured percent more quality, up to the cap of the item's rarity. Quality acts on the
-- base bonus (attack, defence, armour) since O461, not on the modifiers. Returns the new quality, the old one.
function C.addQuality(item, stones)
	local old = M.qualityOf(item)
	local rarity = C.rarityOf(item)
	local q = math.min(M.qualityCap(rarity), old + (tonumber(stones) or 1) * M.config.quality.perStone)
	return C.setQuality(item, q)
end

-- the base bonus of a rarity at an item level (item.cpp's formula)
function C.baseBonusOf(rarity, level)
	local b = ChaosRarity.at(C.config.baseBonus, rarity)
	if not b then
		return 0
	end
	return b[1] + math.floor((tonumber(level) or 0) * (b[2] - b[1] + 1) / 100)
end

-- the base bonus with the item's quality q percent: rounded to the nearest whole number, never below the bonus itself (O461:
-- quality multiplies the base bonus by (100 + q) / 100; it used to multiply every modifier value)
function C.qualityBonus(bonus, q)
	bonus, q = math.floor(tonumber(bonus) or 0), tonumber(q) or 0
	if bonus <= 0 or q <= 0 then
		return bonus
	end
	return math.max(bonus, math.floor(bonus * (100 + q) / 100 + 0.5))
end

-- the stats the base bonus raises and the quality acts on: the item type's method and the attribute, attack, defence, armour
-- (the hit chance takes the plain bonus; quality does not touch it)
local function baseStats()
	return {{ITEM_ATTRIBUTE_ATTACK, "getAttack"}, {ITEM_ATTRIBUTE_DEFENSE, "getDefense"}, {ITEM_ATTRIBUTE_ARMOR, "getArmor"}}
end

-- true when the item has an attack, defence or armour of its type for the quality to act on
function C.hasBaseStat(item)
	local it = itemType(item)
	if not it then
		return false
	end
	for _, row in ipairs(baseStats()) do
		if row[1] and typeNumber(it, row[2]) > 0 then
			return true
		end
	end
	return false
end

-- set the item quality to q (0 .. the highest cap; the caller checks the cap of the rarity: a Void Orb goes past it). The attack,
-- defence and armour move by the change of the quality share of the base bonus (what is on the item stays, so a +N upgrade or
-- another script's change is kept). Returns the new quality, the old one.
function C.setQuality(item, q)
	local old = M.qualityOf(item)
	q = math.max(0, math.min(M.config.quality.capHigh, math.floor(tonumber(q) or 0)))
	if q == old then
		return q, old
	end
	local bonus = C.baseBonusOf(C.rarityOf(item), C.levelOf(item))
	local delta = C.qualityBonus(bonus, q) - C.qualityBonus(bonus, old)
	M.unscaleWeapon(item) -- the weapon's own attack first: Weapon Damage is worked out again from it below
	if delta ~= 0 then
		for _, row in ipairs(baseStats()) do
			if row[1] then
				local ok, cur = pcall(function() return item:getAttribute(row[1]) end)
				cur = ok and tonumber(cur) or 0
				if cur > 0 then
					item:setAttribute(row[1], math.max(1, cur + delta))
				end
			end
		end
	end
	item:setCustomAttribute(M.QUALITY, q)
	M.syncWeaponDamage(item)
	C.rewriteDescription(item)
	return q, old
end

-- attack / defense / armor / hit chance = the item type's + the bonus (only on a fresh item: the forge of a drop or
-- of an orb's new copy). The attack, defence and armour carry the item's quality (C.qualityBonus).
function C.applyBaseBonus(item, rarity, level)
	local it = itemType(item)
	local bonus = C.baseBonusOf(rarity, level)
	if not it or bonus <= 0 then
		return
	end
	local withQuality = C.qualityBonus(bonus, M.qualityOf(item))
	local function raise(attr, method, add)
		local base = typeNumber(it, method)
		if attr and base > 0 then
			item:setAttribute(attr, base + add)
		end
	end
	raise(ITEM_ATTRIBUTE_ATTACK, "getAttack", withQuality)
	raise(ITEM_ATTRIBUTE_DEFENSE, "getDefense", withQuality)
	raise(ITEM_ATTRIBUTE_ARMOR, "getArmor", withQuality)
	-- the attack now holds the type's base: a type that already carries its grown base must not grow again at the first touch
	C.markGrownIfCurrent(item)
	-- the attack was written over: a Weapon Damage modifier on the item takes the new attack as its base
	M.syncWeaponDamage(item, true)
	-- a bow or crossbow fires with its type's own hit chance (the engine reads no item attribute for it any more:
	-- chaos_archery_core.lua), so a raised value would only show a number it does not use
	if not (ChaosArchery and ChaosArchery.isLauncherType(it)) then
		raise(ITEM_ATTRIBUTE_HITCHANCE, "getHitChance", bonus)
	end
end

-- the whole roll of an item with a rarity: rarity, item level, base bonus (opts.base ~= false), as many modifiers as
-- the rarity gets (M.modCount), each tier by the item level, prefixes and suffixes apart; the description. Every
-- earlier modifier goes. Returns the added modifiers.
function C.forge(item, rarity, level, rand, opts)
	rand = rand or C.random
	level = math.max(1, math.min(M.config.itemLevel.max, math.floor(tonumber(level) or 1)))
	rarity = ChaosRarity.canon(rarity) -- an old id (a config, a saved offer) becomes the stored id of the rarity it maps to
	if rarity == ChaosRarity.UNIQUE then
		rarity = 0
	end
	C.clearMods(item)
	item:setCustomAttribute("rarity", rarity)
	item:setCustomAttribute(M.ILVL, level)
	item:setCustomAttribute("combatPowerLevel", level)
	if not opts or opts.base ~= false then
		C.applyBaseBonus(item, rarity, level)
	end
	local added = C.rollAffixes(item, rarity, level, M.modCount(rarity), rand)
	C.rewriteDescription(item)
	return added
end

-- the item level an orb uses: the item's own, else one from the item type's required level (old plain items)
function C.orbLevel(item)
	local level = C.levelOf(item)
	if level > 0 then
		return level
	end
	local it = itemType(item)
	return M.sourceLevel({monsterLevel = math.max(1, it and typeNumber(it, "getMinReqLevel") or 1)})
end

-- ---------------------------------------------------------------------------------------------------------------
-- upgrade of an item of an older version (O461, 2026-11-10)
-- ---------------------------------------------------------------------------------------------------------------
-- The ranges, the quality rule and the critical and leech modifiers changed while the beta server was live and is not wiped.
-- An item that carries modifiers and no version mark (M.VERSION = "chaos_modv") is upgraded the first time something reads it
-- (C.readMods, M.read: totals, tooltips, orbs, the market; and when it is moved, item_mods.lua), once, in place:
--   * every modifier keeps its tier and its place inside the tier's range: a value 40% of the way from the low to the high end of
--     the old range is 40% of the way inside the new range (rounded; the same range keeps the value);
--   * the quality share goes: the value is the one rolled before the quality (the "cv_" value, else the quality taken off again)
--     and the quality moves to the base bonus instead (attack, defence, armour);
--   * a critical pair (chance and amount) becomes the two modifiers Critical Strike Chance and Critical Strike Damage at the
--     pair's tier; a life or mana leech pair becomes the Lua modifier of the item's kind (the weapon's own on a weapon) at the
--     same tier, and the engine attributes of the pair are removed. The item may end with one modifier more than its rarity
--     allows;
--   * modifiers that left the roll pool (gold find, item find, mana cost, six professions) stay as they are;
--   * the description is written again; the legacy tables still read the tier of an item without a tier mark.
-- Items whose numbers are fixed by design are never touched (C.hasFixedValues): uniques and set pieces (chaos_unique, chaos_set),
-- the vendor gear of the raid (chaos_raid) and the factions (chaos_faction), store items and store-bound items.
local FIXED_MARKS = {"chaos_unique", "chaos_set", "chaos_raid", "chaos_faction", "chaos_storebound",
	"chaos_unid"} -- an unidentified item (O1176): it has no modifiers to change yet

function C.hasFixedValues(item)
	if C.isUnique(item) then
		return true
	end
	for _, k in ipairs(FIXED_MARKS) do
		if custom(item, k) ~= nil then
			return true
		end
	end
	local ok, store = pcall(function() return item:isStoreItem() end)
	return ok and store == true
end

-- true when this item still has to be upgraded (cheap: the version mark first)
function C.needsUpgrade(item)
	if not item or M.versionOf(item) >= M.config.modVersion then
		return false
	end
	if C.rarityOf(item) == 0 then
		return false -- no rarity, no rolled modifiers
	end
	return not C.hasFixedValues(item)
end

-- a value at the same place of another range: `value` in {lo, hi} -> the same share of {nlo, nhi}, whole numbers
function C.remapValue(value, old, new)
	if old[1] == new[1] and old[2] == new[2] then
		return math.max(new[1], math.min(new[2], value))
	end
	local share
	if old[2] <= old[1] then
		share = 0.5
	else
		share = math.max(0, math.min(1, (value - old[1]) / (old[2] - old[1])))
	end
	return math.floor(new[1] + share * (new[2] - new[1]) + 0.5 + 1e-9)
end

-- the value a modifier had before the item's quality (version 1 multiplied every modifier by it): the stored raw value, else
-- the quality taken off again inside the old range
local function undoQuality(item, attrKey, value, q, old)
	if q <= 0 then
		return value
	end
	local cv = C.customNumber(item, M.rawAttr(attrKey))
	if cv > 0 then
		return math.floor(cv)
	end
	local inv = math.floor(value * 100 / (100 + q) + 0.5)
	return math.max(old[1], math.min(old[2], inv))
end

local upgrading = false

-- the range a modifier had before this upgrade, by the version the item carries (from): `stored` = it has a tier mark
local function rangesBefore(m, a, stored, from)
	if not stored then
		-- an item from before 2026-10-18: the legacy ranges (its number stays, its tier is read from them)
		return m.group == "chaos" and (M.legacy[m.chaosKey] or a.tiers) or (a.legacy or a.tiers)
	end
	if m.group == "chaos" then
		if from < 2 then
			return M.v1.mods[m.chaosKey] or M.v2.mods[m.chaosKey] or a.tiers
		end
		return M.v2.mods[m.chaosKey] or a.tiers
	end
	if m.key:lower() == "rarity_physicalabsorb" then
		return M.v2.engine.absorb -- the physical row has its own ladder since O464
	end
	return a.tiers
end

local RESIST_ORDER = {"fireres", "coldres", "lightningres", "chaosres"}

local function upgradeNow(item)
	local from = M.versionOf(item)
	-- the quality of an item below version 2 sits in every value (O461): taken off and moved to the base bonus
	local q = from < M.config.qualityFrom and M.qualityOf(item) or 0
	local kind = M.kindOf(item)
	local later = {} -- what to write once the old attributes are gone: {attr or chaos, value, tier, bound}
	local function dropKey(attrKey)
		removeCustom(item, attrKey)
		removeCustom(item, M.tierAttr(attrKey))
		removeCustom(item, M.rawAttr(attrKey))
		removeCustom(item, M.bindAttr(attrKey))
	end
	local function tierOfPair(chanceKey, amountValue, legacyRanges)
		local t = M.storedTier(item, chanceKey)
		local stored = t ~= nil
		if not t then
			local old = M.config.oldTiers
			t = M.tierOfValue(legacyRanges, amountValue, old[1], old[#old])
		end
		return t, stored
	end

	-- the critical pair: chance and amount of the engine, one modifier before, two now
	local cc, ca = C.customNumber(item, "rarity_criticalHitChance"), C.customNumber(item, "rarity_criticalHitAmount")
	if from < 2 and (cc ~= 0 or ca ~= 0) then
		local t, stored = tierOfPair("rarity_criticalHitChance", ca ~= 0 and ca or cc, M.legacyEngine.critical)
		local oldR = M.tierRange(stored and M.v1.engine.critical or M.legacyEngine.critical, t)
		local raw = undoQuality(item, "rarity_criticalHitChance", ca ~= 0 and ca or cc, q, oldR)
		local bound = M.isBound(item, "rarity_criticalHitChance")
		local E = M.config.engine
		later[#later + 1] = {attr = "rarity_criticalHitChance", tier = t, bound = bound,
			value = C.remapValue(raw, oldR, M.tierRange(E.critchance.tiers, t))}
		later[#later + 1] = {attr = "rarity_criticalHitAmount", tier = t, bound = bound,
			value = C.remapValue(raw, oldR, M.tierRange(E.critdamage.tiers, t))}
		dropKey("rarity_criticalHitChance")
		dropKey("rarity_criticalHitAmount")
	end

	-- the leech pairs: one Lua modifier each now
	for _, s in ipairs(C.specials) do
		local lc, la = C.customNumber(item, s.key), C.customNumber(item, s.key2)
		if from < 2 and (lc ~= 0 or la ~= 0) then
			local t, stored = tierOfPair(s.key, la ~= 0 and la or lc, M.legacyEngine.leech)
			local oldR = M.tierRange(stored and M.v1.engine.leech or M.legacyEngine.leech, t)
			local raw = undoQuality(item, s.key, la ~= 0 and la or lc, q, oldR)
			local life = s.key:lower():find("life", 1, true) ~= nil
			local key = (life and "lifeleech" or "manaleech") .. (kind == "weapon" and "w" or "")
			local def = M.byKey[key]
			later[#later + 1] = {chaos = key, tier = t, bound = M.isBound(item, s.key),
				value = C.remapValue(raw, oldR, M.tierRange(def.tiers, t))}
			dropKey(s.key)
			dropKey(s.key2)
		end
	end

	-- every other modifier: same tier, same place in the new range, without the quality share
	for _, m in ipairs(C.readMods(item)) do
		local a = m.affix
		if a and m.group ~= "single" and m.group ~= "special" and not a.noRoll then
			local stored = M.storedTier(item, m.key) ~= nil
			-- a modifier with a stored tier was rolled in the ranges of version 1; one without (an item from before 2026-10-18)
			-- keeps its number and its tier from the legacy tables, as it did when the ranges were raised then
			local oldR = M.tierRange(rangesBefore(m, a, stored, from), m.tier)
			local newR = M.tierRange(a.tiers, m.tier)
			local raw = undoQuality(item, m.key, m.value, q, oldR)
			local v = stored and C.remapValue(raw, oldR, newR) or raw
			-- a row whose range did not change and no quality to take off: nothing to write (a value above its range, cut when
			-- read, stays as it is stored)
			local untouched = stored and q <= 0 and oldR[1] == newR[1] and oldR[2] == newR[2]
			if not untouched and (v ~= m.value or stored) then
				if m.group == "chaos" then
					M.set(item, m.chaosKey, v, stored and m.tier or nil)
				else
					item:setCustomAttribute(m.key, v)
					if stored then
						M.setTier(item, m.key, m.tier)
					end
				end
			end
			removeCustom(item, M.rawAttr(m.key))
		end
	end
	-- O464: the nine per-type absorb rows became the resistance of their group, at the same tier and the same place in its
	-- range; two of one group on an item become one (the higher tier, then the higher value); a bound row binds the new one
	if from < 3 then
		local best = {}
		local old = M.config.oldTiers
		for _, a in ipairs(C.absorbs) do
			local target = M.absorbToResist[a.key:lower()]
			local v = target and C.customNumber(item, a.key) or 0
			if v ~= 0 then
				local stored = M.storedTier(item, a.key)
				local t = stored or M.tierOfValue(M.legacyEngine.absorb, v, old[1], old[#old])
				local oldR = M.tierRange(stored and M.v2.engine.absorb or M.legacyEngine.absorb, t)
				local raw = undoQuality(item, a.key, v, q, oldR)
				local nv = C.remapValue(raw, oldR, M.tierRange(M.byKey[target].tiers, t))
				local bound = M.isBound(item, a.key)
				local cur = best[target]
				if not cur then
					best[target] = {tier = t, value = nv, bound = bound}
				else
					cur.bound = cur.bound or bound
					if t > cur.tier or (t == cur.tier and nv > cur.value) then
						cur.tier, cur.value = t, nv
					end
				end
				dropKey(a.key)
			end
		end
		for _, target in ipairs(RESIST_ORDER) do
			local w = best[target]
			if w then
				later[#later + 1] = {chaos = target, tier = w.tier, value = w.value, bound = w.bound}
			end
		end
	end
	for _, w in ipairs(later) do
		if w.chaos then
			M.set(item, w.chaos, w.value, w.tier)
			if w.bound then
				M.setBound(item, M.attr(w.chaos), true)
			end
		else
			item:setCustomAttribute(w.attr, w.value)
			M.setTier(item, w.attr, w.tier)
			if w.bound then
				M.setBound(item, w.attr, true)
			end
		end
	end

	-- the quality share moves to the base bonus: attack, defence and armour of the item
	if q > 0 then
		local bonus = C.baseBonusOf(C.rarityOf(item), C.levelOf(item))
		local delta = C.qualityBonus(bonus, q) - bonus
		if delta > 0 then
			for _, row in ipairs(baseStats()) do
				if row[1] then
					local ok, cur = pcall(function() return item:getAttribute(row[1]) end)
					cur = ok and tonumber(cur) or 0
					if cur > 0 then
						item:setAttribute(row[1], cur + delta)
					end
				end
			end
		end
	end
	item:setCustomAttribute(M.VERSION, M.config.modVersion)
	M.syncWeaponDamage(item)
	C.rewriteDescription(item)
	return true
end

-- ---------------------------------------------------------------------------------------------------------------
-- the weapon growth (O472, 2026-11-10)
-- ---------------------------------------------------------------------------------------------------------------
-- The attack of a weapon of ours grew with the level (tools/weapon_growth.py; data/lib/chaos_weapon_growth.lua says by how much for each
-- item type and each unique). The item TYPE follows at the next install and restart, but an item that carries its attack itself does
-- not: a rolled weapon holds ITEM_ATTRIBUTE_ATTACK = the type's attack + the base bonus (with its quality share and a +N upgrade), a
-- weapon with the Weapon Damage modifier holds the attack before the modifier in "chaos_wdbase", a unique holds its spec's attack.
-- The touch (C.upgradeItem: whenever the item is read or moved) moves such an item by the change of its base, once: the new attack is
-- the stored one plus (new base - old base), so the roll, the quality, the tier and the value of the modifier all stay. The mark is its
-- own, "chaos_wgrow" = the table's version, not the modifier version above (a mark that would send every item through the
-- modifier upgrade again); chain it into the version steps when that is wanted. Not undone, never rerolls, never deletes.
C.GROWN = "chaos_wgrow"
local growth

local function growthTable()
	if growth == nil then
		local ok, t = pcall(dofile, "data/lib/chaos_weapon_growth.lua")
		growth = ok and type(t) == "table" and t or false
	end
	return growth or nil
end

-- the table can be handed in by a test
function C.setGrowthTable(t)
	growth = t or nil
end

-- the old and new base attack of this item and whether it is a unique (nil: the item has no growth to follow)
local function growthRow(item, T)
	local id = item:getId()
	if C.isUnique(item) then
		local u = T.uniques and T.uniques[id]
		if u then
			return u[1], u[2], true
		end
	end
	local t = T.types and T.types[id]
	if t then
		return t[1], t[2], false
	end
	return nil
end

-- move one weapon by the growth of its base. Returns true when its attack changed.
function C.growWeapon(item)
	if not item or not ITEM_ATTRIBUTE_ATTACK or I.is(item) then
		return false
	end
	local T = growthTable()
	if not T then
		return false
	end
	local id = item:getId()
	if not ((T.types and T.types[id]) or (T.uniques and T.uniques[id])) then
		return false -- not an item the growth changed (the common case: cheap)
	end
	if custom(item, C.GROWN) ~= nil then
		return false
	end
	local old, new, unique = growthRow(item, T)
	if not old or old == new then
		return false
	end
	if not unique then
		-- the item type must carry the new base already (the install and restart are done): else the next touch does it
		local it = itemType(item)
		if not it or typeNumber(it, "getAttack") ~= new then
			return false
		end
	end
	local delta = new - old
	local changed = false
	local base = custom(item, M.WEAPON_BASE)
	if base then
		-- a weapon with Weapon Damage: its base moves, the modifier's percent stays, the attack is worked out again
		base = math.floor(tonumber(base) or 0)
		if not unique or base == old then
			item:setCustomAttribute(M.WEAPON_BASE, math.max(1, base + delta))
			M.syncWeaponDamage(item)
			changed = true
		end
	else
		local ok, cur = pcall(function() return item:getAttribute(ITEM_ATTRIBUTE_ATTACK) end)
		cur = ok and tonumber(cur) or 0
		if cur > 0 and (not unique or cur == old) then
			item:setAttribute(ITEM_ATTRIBUTE_ATTACK, math.max(1, cur + delta))
			changed = true
		end
	end
	item:setCustomAttribute(C.GROWN, T.version or 1)
	return changed
end

-- mark a fresh weapon as grown when its attack was just written from a type that carries the new base already (C.applyBaseBonus):
-- without the mark the first touch would add the growth a second time. A type still on its old base (the install not done) is not
-- marked, so the touch after the install moves it as usual.
function C.markGrownIfCurrent(item)
	if not item or not ITEM_ATTRIBUTE_ATTACK then
		return false
	end
	local T = growthTable()
	local t = T and T.types and T.types[item:getId()]
	if not t or C.isUnique(item) or custom(item, C.GROWN) ~= nil then
		return false
	end
	local it = itemType(item)
	if not it or typeNumber(it, "getAttack") ~= t[2] then
		return false
	end
	item:setCustomAttribute(C.GROWN, T.version or 1)
	return true
end

-- upgrade the item if it needs it. Returns true when something changed. Never raises: an item that fails stays as it was.
function C.upgradeItem(item)
	-- O472: the weapon growth first (its own mark; also for a unique or a set piece, which the modifier upgrade never touches)
	local okGrow, grown = pcall(C.growWeapon, item)
	grown = okGrow and grown or false
	if upgrading or not C.needsUpgrade(item) then
		return grown
	end
	upgrading = true
	local ok, changed = pcall(upgradeNow, item)
	upgrading = false
	return (ok and changed or false) or grown
end
M.upgradeFn = function(item)
	return C.upgradeItem(item)
end

-- a new item of id with this rarity (0 = plain, keeps only the level) and item level, rolled by C.forge. For every
-- script that hands out gear (rift chests, world boss, treasure goblin, store, tutorial): use it instead of
-- Game.createItemWithRarity, whose engine roll ignores item levels and tiers.
function C.createItem(id, rarity, level, rand)
	local item = Game.createItem(id, 1)
	if not item then
		return nil
	end
	rarity = tonumber(rarity) or 0
	if C.isGear(item) and not C.isUnique(item) then
		if rarity > 0 then
			C.forge(item, rarity, level, rand)
		elseif level then
			item:setCustomAttribute(M.ILVL, math.max(1, math.floor(level)))
		end
	end
	return item
end

-- the same for a drop or a chest: a Legendary or better piece comes unidentified (O1176)
function C.dropItem(id, rarity, level, rand)
	local r = tonumber(rarity) or 0
	if not I.wants(r) then
		return C.createItem(id, rarity, level, rand)
	end
	local item = C.createItem(id, 0, level, rand)
	if item and C.isGear(item) and not C.isUnique(item) then
		I.hide(item, r, math.max(1, math.floor(tonumber(level) or C.orbLevel(item))))
	end
	return item
end

-- While the engine's rarity pass (Monster::dropLoot, after every onDropLoot callback) runs over a corpse, a forged drop
-- keeps its rarity as text: the pass rolls only items whose "rarity" is a number, so it leaves ours alone. Every
-- reader goes through tonumber; C.unshield (item_mods.lua, a tick later, and on the way out of a corpse) makes it a
-- number again.
function C.shield(item)
	local r = C.rarityOf(item)
	if r > 0 then
		item:setCustomAttribute("rarity", tostring(r))
	end
end

function C.unshield(item)
	local raw = custom(item, "rarity")
	if type(raw) == "string" then
		local r = C.rarityOf(item)
		if r > 0 then
			item:setCustomAttribute("rarity", r)
		else
			item:removeCustomAttribute("rarity")
		end
		return true
	end
	return false
end

-- ---------------------------------------------------------------------------------------------------------------
-- description
-- ---------------------------------------------------------------------------------------------------------------
local function descriptionOf(item)
	local ok, d = pcall(function() return item:getAttribute(ITEM_ATTRIBUTE_DESCRIPTION) end)
	if ok and type(d) == "string" then
		return d
	end
	return ""
end

-- ---------------------------------------------------------------------------------------------------------------
-- item names: "Vicious Longsword of Haste" (owner 2026-10-28; words: ChaosItemMods.config.names)
-- ---------------------------------------------------------------------------------------------------------------
local SMALL_WORDS = {of = true, the = true, ["and"] = true}

-- "plate armor" -> "Plate Armor", "ring of healing" -> "Ring of Healing"
function C.titleCase(text)
	local n = 0
	return (tostring(text):gsub("%a[%w']*", function(w)
		n = n + 1
		if n > 1 and SMALL_WORDS[w] then
			return w
		end
		return w:sub(1, 1):upper() .. w:sub(2)
	end))
end

-- "an" before a vowel sound, else "a" (the article attribute of the name)
function C.articleOf(name)
	local w = tostring(name):lower():match("^%s*(%a+)") or ""
	if w:find("^hour") or w:find("^honest") or w:find("^honor") or w:find("^heir") then
		return "an"
	end
	if w:find("^uni") or w:find("^use") or w:find("^usu") or w:find("^uti") or w:find("^ur") or w:find("^one")
		or w:find("^eu") then
		return "a"
	end
	return w:find("^[aeiou]") and "an" or "a"
end

-- the best modifier of a side that has a name word: the highest tier, then the larger value, then the earlier one in
-- the list (the affix order of C.readMods); returns the word
local function bestWord(mods, side)
	local best, word
	for _, m in ipairs(mods) do
		local w = m.side == side and M.nameWord(m.chaosKey or m.key, m.tier)
		if w then
			local tier, value = tonumber(m.tier) or 0, tonumber(m.value) or 0
			if not best or tier > best.tier or (tier == best.tier and value > best.value) then
				best, word = {tier = tier, value = value}, w
			end
		end
	end
	return word
end

-- the name of an item from its stock name and its modifiers (C.readMods): [best prefix] Base [best suffix]; nil when
-- neither side has a word (a normal item keeps its stock name). Pure.
function C.affixName(baseName, mods)
	local prefix, suffix = bestWord(mods or {}, "prefix"), bestWord(mods or {}, "suffix")
	if not (prefix or suffix) or tostring(baseName or "") == "" then
		return nil
	end
	return (prefix and (prefix .. " ") or "") .. C.titleCase(baseName) .. (suffix and (" " .. suffix) or "")
end

-- name the item after its modifiers, or give it back the stock name when it has none left. Uniques, waystones, rift keys
-- and an item another script named (no chaos_aname mark) are left alone. Returns the name set, else nil.
function C.applyName(item)
	if not (ITEM_ATTRIBUTE_NAME and item) or C.isUnique(item) or C.isWaystone(item) or C.isRiftKey(item) then
		return nil
	end
	local marked = C.customNumber(item, M.NAME_MARK) ~= 0
	local okC, current = pcall(function() return item:getAttribute(ITEM_ATTRIBUTE_NAME) end)
	current = (okC and type(current) == "string") and current or ""
	if current ~= "" and not marked then
		return nil
	end
	local it = itemType(item)
	local okB, base = pcall(function() return it:getName() end) -- the stock name, never the current one: idempotent
	local name = okB and C.affixName(base, C.readMods(item)) or nil
	if not name then
		if marked then
			pcall(function() item:removeAttribute(ITEM_ATTRIBUTE_NAME) end)
			if ITEM_ATTRIBUTE_ARTICLE then
				pcall(function() item:removeAttribute(ITEM_ATTRIBUTE_ARTICLE) end)
			end
			removeCustom(item, M.NAME_MARK)
		end
		return nil
	end
	if current ~= name then
		item:setAttribute(ITEM_ATTRIBUTE_NAME, name)
	end
	if ITEM_ATTRIBUTE_ARTICLE then
		item:setAttribute(ITEM_ATTRIBUTE_ARTICLE, C.articleOf(name))
	end
	if not marked then
		item:setCustomAttribute(M.NAME_MARK, 1)
	end
	return name
end

-- rewrite the rarity part of the description from the item's attributes. Text in front of "Item Level: N" (or an
-- old item's "Level: N") and bracketed upgrade slots behind it ("[Attack+2]", customs/upgrade) are kept.
function C.rewriteDescription(item)
	local old = G.strip(descriptionOf(item)) -- the sockets section is written again at the end
	local prefix, rest = old, ""
	local s = old:find("Item Level:%s*%-?%d+") or old:find("Level:%s*%-?%d+")
	if s then
		prefix, rest = old:sub(1, s - 1), old:sub(s)
	end
	local slots = {}
	for b in rest:gmatch("%[[^%]]*%]") do
		slots[#slots + 1] = b
	end
	prefix = prefix:gsub("[,%.%s]+$", "")
	local body = "Item Level: " .. C.levelOf(item)
	local quality = M.qualityOf(item)
	if quality > 0 then
		body = body .. string.format(". Quality: +%d%%", quality)
	end
	if I.is(item) then
		body = body .. ". " .. I.HINT:gsub("%.$", "")
	end
	if M.isRuined(item) then
		body = body .. ". Ruined"
	end
	if M.isCorrupted(item) then
		body = body .. ". Corrupted"
	end
	local modsText = C.modsText(C.readMods(item))
	if modsText ~= "" then
		body = body .. ". " .. modsText
	end
	local veilText = ChaosVeiled and ChaosVeiled.descText(item)
	if veilText then
		body = body .. ". " .. veilText -- the veiled slot (chaos_veiled.lua)
	end
	local text = prefix ~= "" and (prefix .. ". " .. body) or body
	if #slots > 0 then
		text = text .. " " .. table.concat(slots, ", ")
	end
	text = G.append(text, item)
	item:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, text)
	pcall(C.applyName, item) -- the name follows the modifiers
	M.sendUpdate(item) -- every change of the modifiers ends here: the client gets the new attributes
	return text
end

-- ---------------------------------------------------------------------------------------------------------------
-- the orbs that change an item in place
-- ---------------------------------------------------------------------------------------------------------------
-- Orb of Grafting: one new modifier on an open side, its tier by the item level. Returns the added modifier.
function C.exalt(item)
	local rarity = C.rarityOf(item)
	local affix = M.pick(C.candidates(item, rarity), C.random)
	if not affix then
		return nil
	end
	local m = C.rollAffix(item, affix, C.orbLevel(item), C.random)
	C.rewriteDescription(item)
	return m
end

-- Orb of Unmaking: one random modifier goes. Returns the removed modifier.
function C.annul(item)
	local free = {}
	for _, m in ipairs(C.readMods(item)) do
		if not m.bound then
			free[#free + 1] = m
		end
	end
	if #free == 0 then
		return nil
	end
	local m = free[C.random(1, #free)]
	C.removeMod(item, m)
	C.rewriteDescription(item)
	return m
end

-- Orb of Upheaval on an item with bound modifiers: they stay, every other modifier is rolled again in place (the rarity's
-- count minus the bound ones; an extra slot stays). Returns the new modifiers.
function C.upheave(item, rand)
	rand = rand or C.random
	local rarity, level = C.rarityOf(item), C.orbLevel(item)
	local kept = 0
	-- the count the item has, never less than the rarity's own: a grafted extra modifier is rolled again, not lost
	-- (owner decision 2026-11-19, O672)
	local mods = C.readMods(item)
	local count = math.max(M.modCount(rarity), #mods)
	for _, m in ipairs(mods) do
		if m.bound then
			kept = kept + 1
		else
			C.removeMod(item, m)
		end
	end
	local added = C.rollAffixes(item, rarity, level, math.max(0, count - kept), rand)
	C.rewriteDescription(item)
	return added
end

-- ---------------------------------------------------------------------------------------------------------------
-- the orbs that make a new copy of the base item
-- ---------------------------------------------------------------------------------------------------------------
-- rarity the new copy gets for this orb (0 = a normal copy)
function C.targetRarity(orbKey, item)
	if orbKey == "transmutation" then
		return C.weighted(C.config.transmutation)
	elseif orbKey == "alchemy" then
		return C.weighted(C.config.alchemy)
	elseif orbKey == "scouring" then
		return 0
	elseif orbKey == "chaos" then
		return C.rarityOf(item)
	elseif orbKey == "divine" then
		return C.rollDivineRarity(item)
	end
	return nil
end

-- make the new copy (rarity and level rolled by C.forge; level = the old item's, which every orb keeps) and put it
-- where the old one was (same container). Returns the new item or nil, reason.
function C.recreate(item, rarity, level)
	local id = item:getId()
	level = level or C.orbLevel(item)
	local newItem = Game.createItem(id, 1)
	if not newItem then
		return nil, "The orb fizzles: the new item could not be made."
	end
	G.copy(item, newItem) -- sockets and gems survive every orb (chaos_gems.lua)
	local quality = M.qualityOf(item)
	if quality > 0 then
		newItem:setCustomAttribute(M.QUALITY, quality) -- item quality survives every orb; forge rolls with it
	end
	if ChaosSalvage and ChaosSalvage.copyLock then
		ChaosSalvage.copyLock(item, newItem) -- the item lock too (salvage.lua)
	end
	if ChaosVeiled then
		ChaosVeiled.copy(item, newItem) -- and the veiled slot (chaos_veiled.lua)
	end
	local tmog = item:getCustomAttribute("chaos_tmog")
	if tmog ~= nil then
		newItem:setCustomAttribute("chaos_tmog", tmog)
	end
	if rarity > 0 then
		C.forge(newItem, rarity, level, C.random)
	else
		newItem:setCustomAttribute(M.ILVL, level)
		if quality > 0 then
			C.rewriteDescription(newItem) -- "Quality: +N%"
		elseif G.count(newItem) > 0 then
			G.writeDescription(newItem)
		end
	end
	M.syncAttackSpeed(newItem) -- Topaz gems came with G.copy: their speed is an item attribute (O1168)
	local parent = item:getParent()
	if not parent or not parent.addItemEx then
		newItem:remove()
		return nil, "Put the item in your backpack first."
	end
	-- FLAG_NOLIMIT: the old copy still takes its slot and weight until it is removed below
	local ret = parent:addItemEx(newItem, INDEX_WHEREEVER or -1, FLAG_NOLIMIT or 1)
	if ret ~= (RETURNVALUE_NOERROR or 0) then
		newItem:remove()
		return nil, "There is no room for the item."
	end
	item:remove()
	return newItem
end

-- ---------------------------------------------------------------------------------------------------------------
-- apply an orb (the caller has checked ownership and position, and removes the orb on success)
-- returns ok, result where result = {item = <the item now>, text = <what happened>, mods = {...}} or a message
-- ---------------------------------------------------------------------------------------------------------------
function C.apply(orbKey, item, opts)
	local ok, reason = C.check(orbKey, item, opts)
	if not ok then
		return false, C.reasons[reason] or reason
	end
	local orb = C.orbByKey[orbKey]
	if C.isWaystone(item) then
		return C.waystoneApply(orbKey, item)
	end
	if C.isRiftKey(item) then
		if orb.keyApply then
			return orb.keyApply(item, opts)
		end
		return C.keyApply(orbKey, item)
	end
	if orb.apply then
		return orb.apply(item, opts)
	end
	local name = C.itemName(item)
	if orbKey == "sockets" then
		local n, old = G.orbApply(item, C.random)
		G.writeDescription(item)
		return true, {item = item, text = string.format("%s now has %d socket%s (had %d).", name, n, n == 1 and "" or "s",
			old), sockets = n}
	end
	if orbKey == "exalted" then
		local m = C.exalt(item)
		if not m then
			return false, C.reasons.nothingToAdd
		end
		return true, {item = item, text = string.format("%s gained %s (%s).", name, C.modTierText(m), m.side), added = m}
	elseif orbKey == "annulment" then
		local m = C.annul(item)
		if not m then
			return false, C.reasons.noMods
		end
		return true, {item = item, text = string.format("%s lost %s.", name, C.modTierText(m)), removed = m}
	end
	if orbKey == "chaos" and C.bindCount(C.readMods(item)) > 0 then
		local added = C.upheave(item, C.random)
		return true, {item = item, text = string.format("%s: %d new modifier%s, the bound ones stayed (%s).", name, #added,
			#added == 1 and "" or "s", C.modsText(C.readMods(item))), added = added}
	end
	local rarity = C.targetRarity(orbKey, item)
	if not rarity then
		return false, C.reasons.unknownOrb
	end
	if orbKey == "divine" and rarity == C.rarityOf(item) then
		return true, {item = item, text = string.format("%s stays %s: fate did not favour it this time.", name,
			C.rarityName(rarity)), rarity = rarity}
	end
	local level = C.orbLevel(item)
	local oldCount = #C.readMods(item)
	local graft = item:getCustomAttribute(M.EXTRA) -- the grafted side's extra slot (read before the old copy is gone)
	local newItem, err = C.recreate(item, rarity, level)
	if not newItem then
		return false, err
	end
	-- the Orb of Upheaval keeps the count of a grafted item: its extra modifier is rolled again, not lost (owner decision
	-- 2026-11-19, O672)
	if orbKey == "chaos" and rarity > 0 then
		if graft ~= nil then
			newItem:setCustomAttribute(M.EXTRA, graft) -- else a full item has no free place for the extra modifier (O1168)
		end
		local extra = oldCount - #C.readMods(newItem)
		if extra > 0 then
			C.rollAffixes(newItem, rarity, level, extra, C.random)
			C.rewriteDescription(newItem)
		end
	end
	local text
	if rarity > 0 then
		local mods = C.readMods(newItem)
		text = string.format("%s is now %s (item level %d): %s.", name, C.rarityName(rarity), C.levelOf(newItem),
			#mods > 0 and C.modsText(mods) or "no modifiers")
	else
		text = string.format("%s is now a normal item (item level %d).", name, level)
	end
	return true, {item = newItem, text = text, rarity = rarity}
end

-- ---------------------------------------------------------------------------------------------------------------
-- drops: the loot layer (loot.lua) forges every gear item with a rarity in the corpse at the source's item level and
-- shields it from the engine's own pass (C.shield); a plain gear drop gets the item level only.
-- ---------------------------------------------------------------------------------------------------------------
function C.forgeDrop(item, level, rand)
	if not item or not C.isGear(item) or C.isUnique(item) then
		return {}
	end
	local rarity = C.rarityOf(item)
	if rarity < 1 then
		if level and C.levelOf(item) == 0 then
			item:setCustomAttribute(M.ILVL, math.max(1, math.floor(level)))
		end
		return {}
	end
	level = level or C.orbLevel(item)
	if I.wants(rarity) then
		I.hide(item, rarity, math.max(1, math.floor(level)))
		C.shield(item)
		return {}
	end
	local added = C.forge(item, rarity, level, rand or M.random)
	C.shield(item)
	return added
end

-- ---------------------------------------------------------------------------------------------------------------
-- Rift Keys (rift.lua / rift_core.lua / rift_config.lua). The orbs work on the key's modifiers the map way, inside the
-- rift's own modifier pool and value ranges; the tier never changes. The reward bonuses follow from the modifiers
-- (rift_core.lua R.bonuses), so the rewritten description shows the new ones.
-- ---------------------------------------------------------------------------------------------------------------
local function rift()
	if not ChaosRiftCore then
		pcall(dofile, "data/scripts/chaos/rift_core.lua")
	end
	if not ChaosRiftConfig then
		local ok, cfg = pcall(dofile, "data/scripts/chaos/rift_config.lua")
		if ok then
			ChaosRiftConfig = cfg
		end
	end
	return ChaosRiftCore, ChaosRiftConfig
end
C.rift = rift

function C.keyMaxMods()
	local _, cfg = rift()
	return cfg and cfg.key and cfg.key.maxMods or 3
end

function C.isRiftKey(item)
	local _, cfg = rift()
	if not cfg or not item then
		return false
	end
	local ok, res = pcall(function()
		return item:getId() == cfg.key.itemId and item:getActionId() == cfg.key.actionId
			and item:getCustomAttribute("rift_tier") ~= nil
	end)
	return ok and res or false
end

-- {tier, mods = {{key, value}, ...}}
function C.readKey(item)
	local R, cfg = rift()
	local g = num(custom(item, "rift_greater")) or 0 -- Greater Rift Key (O668): the tier is maxTier, g the climb above it
	return {tier = R.clampTier(cfg, num(custom(item, "rift_tier")) or 1), mods = R.decodeMods(cfg, custom(item, "rift_mods") or ""),
		greater = g > 0 and g or nil}
end

function C.writeKey(item, key)
	local R, cfg = rift()
	if ChaosRift and ChaosRift.applyKey then
		return ChaosRift.applyKey(item, key)
	end
	item:setCustomAttribute("rift_tier", key.tier)
	item:setCustomAttribute("rift_mods", R.encodeMods(key.mods))
	item:setAttribute(ITEM_ATTRIBUTE_NAME, R.keyName(cfg, key.tier))
	if ITEM_ATTRIBUTE_ARTICLE then
		item:setAttribute(ITEM_ATTRIBUTE_ARTICLE, "a")
	end
	item:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, R.describe(cfg, key))
	return item
end

function C.keyCheck(orbKey, item)
	if orbKey == "sockets" then
		return false, "keySockets"
	end
	local _, cfg = rift()
	local key = C.readKey(item)
	local n = #key.mods
	if orbKey == "transmutation" or orbKey == "alchemy" then
		if n > 0 then
			return false, "keyNeedNone"
		end
	elseif orbKey == "exalted" then
		if n >= C.keyMaxMods() then
			return false, "keyFull"
		end
		if n >= #cfg.mods then
			return false, "keyNothing"
		end
	elseif n == 0 then -- annulment, scouring, chaos, divine
		return false, "keyNoMods"
	end
	return true
end

-- `count` new modifiers the key does not have yet: weighted and gated by the key's tier, as on drops (rift_core.lua)
local function addKeyMods(key, count)
	local R, cfg = rift()
	return R.addMods(cfg, key, count, C.random)
end

local function keyModsText(key)
	local R, cfg = rift()
	local parts = {}
	for _, m in ipairs(key.mods) do
		parts[#parts + 1] = R.modText(cfg, m)
	end
	return #parts > 0 and table.concat(parts, "; ") or "no modifiers"
end

function C.keyApply(orbKey, item)
	local R, cfg = rift()
	local key = C.readKey(item)
	local name = R.keyName(cfg, key.tier)
	local text
	if orbKey == "transmutation" then
		addKeyMods(key, 1)
	elseif orbKey == "alchemy" then
		addKeyMods(key, C.weighted(cfg.key.alchemyCount or {{2, 60}, {3, 40}}))
	elseif orbKey == "exalted" then
		addKeyMods(key, 1)
	elseif orbKey == "annulment" then
		local m = table.remove(key.mods, C.random(1, #key.mods))
		text = string.format("%s lost \"%s\".", name, R.modText(cfg, m))
	elseif orbKey == "scouring" then
		key.mods = {}
		text = string.format("%s has no modifiers now.", name)
	elseif orbKey == "chaos" then
		key.mods = {}
		addKeyMods(key, math.min(C.keyMaxMods(), R.rollModCount(cfg, C.random)))
	elseif orbKey == "divine" then
		for _, m in ipairs(key.mods) do
			m.value = R.rollValue(R.modDef(cfg, m.key), C.random, key.tier, cfg) -- inside the tier window of the key
		end
	else
		return false, C.reasons.unknownOrb
	end
	C.writeKey(item, key)
	local b = R.bonuses(cfg, key.mods, key.tier)
	text = text or string.format("%s: %s.", name, keyModsText(key))
	text = string.format("%s Rewards: +%d%% quantity, +%d%% rarity, +%d%% experience.", text, b.quantity, b.rarity,
		b.experience)
	return true, {item = item, text = text, key = key}
end

-- ---------------------------------------------------------------------------------------------------------------
-- preview: what an orb would do to this item (the bench shows it next to the orb)
-- ---------------------------------------------------------------------------------------------------------------
local function chances(rows)
	local total = 0
	for _, r in ipairs(rows) do
		total = total + r[2]
	end
	local parts = {}
	for _, r in ipairs(rows) do
		parts[#parts + 1] = string.format("%s %d%%", C.rarityName(r[1]), math.floor(r[2] * 100 / total + 0.5))
	end
	return table.concat(parts, ", ")
end

-- "T1-T3" for an item level
local function tierSpan(level)
	local rows = M.tierRows(level)
	local hi, lo = rows[1][1], rows[#rows][1]
	return lo == hi and string.format("T%d", hi) or string.format("T%d-T%d", lo, hi)
end
C.tierSpan = tierSpan

-- "1 new modifier" / "4 new modifiers": the count with the word in the singular for one (O770)
local function modCountWords(n, word)
	word = word and (word .. " ") or ""
	return string.format("%d %s%s", n, word, n == 1 and "modifier" or "modifiers")
end
C.modCountWords = modCountWords

-- "one of 3 modifiers goes" / "the one modifier goes"
local function oneGoes(n)
	return n == 1 and "the one modifier goes" or string.format("one of %d modifiers goes", n)
end

function C.preview(orbKey, item)
	if C.isWaystone(item) then
		local WM = ChaosWaystoneMods
		return ChaosWaystoneModsCore.orbPreview(WM.config, orbKey, WM.read(item))
	end
	if C.isRiftKey(item) then
		local key = C.readKey(item)
		local n, max = #key.mods, C.keyMaxMods()
		if orbKey == "transmutation" then
			return "0 -> 1 modifier"
		elseif orbKey == "alchemy" then
			return "0 -> 2 or 3 modifiers"
		elseif orbKey == "exalted" then
			return string.format("%d -> %d of %d modifiers", n, n + 1, max)
		elseif orbKey == "annulment" then
			return oneGoes(n)
		elseif orbKey == "scouring" then
			return n == 1 and "the one modifier goes" or string.format("all %d modifiers go", n)
		elseif orbKey == "chaos" then
			return "new modifiers (1 to 3)"
		elseif orbKey == "divine" then
			return "same modifiers, new values"
		end
		return ""
	end
	local orb = C.orbByKey[orbKey]
	if orb and orb.preview then
		return orb.preview(item)
	end
	if orbKey == "sockets" then
		return G.orbPreview(item)
	end
	local rarity = C.rarityOf(item)
	local mods = C.readMods(item)
	local n = #mods
	local level = C.orbLevel(item)
	if orbKey == "transmutation" then
		return string.format("%s; item level %d: %s", chances(C.config.transmutation), level, tierSpan(level))
	elseif orbKey == "alchemy" then
		return string.format("%s; item level %d: %s", chances(C.config.alchemy), level, tierSpan(level))
	elseif orbKey == "exalted" then
		local p, s = C.sideCounts(mods)
		return string.format("%d -> %d of %d (prefixes %d/%d, suffixes %d/%d), %s", n, n + 1, C.maxModsOf(item, rarity), p,
			M.sideLimitOf(item, "prefix", rarity), s, M.sideLimitOf(item, "suffix", rarity), tierSpan(level))
	elseif orbKey == "annulment" then
		return oneGoes(n - C.bindCount(mods))
	elseif orbKey == "scouring" then
		return string.format("%s with %s -> normal, item level %d", rarity > 0 and C.rarityName(rarity) or "Normal",
			modCountWords(n), level)
	elseif orbKey == "chaos" then
		local bound = C.bindCount(mods)
		if bound > 0 then
			return string.format("%d bound %s, %s, %s", bound, bound == 1 and "stays" or "stay",
				modCountWords(math.max(0, M.modCount(rarity) - bound), "new"), tierSpan(level))
		end
		return string.format("stays %s, item level %d: %s, %s", rarity > 0 and C.rarityName(rarity) or "Normal",
			level, modCountWords(M.modCount(rarity), "new"), tierSpan(level))
	elseif orbKey == "divine" then
		local rank = ChaosRarity.rank(rarity)
		if rank == 5 then
			return string.format("%d%% chance of Divine (new modifiers), else no change", C.config.fateDivineChance)
		end
		return string.format("becomes %s: %s, item level %d stays",
			C.rarityName(ChaosRarity.idOfRank(rank + 1)), modCountWords(M.modCount(ChaosRarity.idOfRank(rank + 1)), "new"), level)
	end
	return ""
end

-- ---------------------------------------------------------------------------------------------------------------
-- the forge window (O481, client game_crafting): what ONE action would do, in words, from the server's own data
-- ---------------------------------------------------------------------------------------------------------------
C.KINDS = {mod = true, add = true, whole = true, sockets = true} -- what an orb is aimed at (orb.kind)
C.SAFETY = {safe = true, random = true, risky = true} -- how safe it is (orb.safety): fixed and lossless / a roll / can lose

-- "Guaranteed: ..." for a fixed outcome, "Random: ..." else; the first letter of the preview in capitals
local function sentence(text)
	text = tostring(text or "")
	return (text:gsub("^%l", string.upper))
end

-- the modifier of an item by attribute key (gear, Rift Key and waystone lists alike: only gear has tiers)
local function modWords(orbKey, item, modKey)
	local m = C.modByKey(item, modKey)
	if not m then
		return nil
	end
	local top = M.config.maxTier
	if orbKey == "ember" and m.affix then
		local to = math.min(top, m.tier + 1)
		local r = M.tierRange(m.affix.tiers, to)
		-- `change`: the same numbers as the sentence, for the window's before -> after row (never parsed from the text)
		return string.format("Guaranteed: tier %d to tier %d. The value rolls %d to %d.", m.tier, to, r[1], r[2]),
			{kind = "tier", text = C.modText(m), from = {tier = m.tier, lo = m.lo, hi = m.hi}, to = {tier = to, lo = r[1], hi = r[2]}}
	elseif orbKey == "binding" then
		return "Guaranteed: this modifier is bound. The orbs that change modifiers leave it alone.",
			{kind = "bind", text = C.modText(m), tier = m.tier}
	elseif orbKey == "excision" then
		return "Guaranteed: this modifier is removed. The others stay.", {kind = "remove", text = C.modText(m), tier = m.tier}
	elseif orbKey == "reforging" then
		local rows = M.tierRows(C.orbLevel(item))
		return string.format("One of %d tiers (%s). The tier and the value roll again.", #rows, C.tierSpan(C.orbLevel(item)))
	end
	return nil
end

-- C.explain(orbKey, item, modKey): {orb, kind, tag, ok, reason (a code of C.reasons or a text), text (what happens), mod,
-- change (only for an outcome that is sure: {kind = tier | bind | remove | quality, ...}, the numbers of the text)}
-- The forge window shows `text` and `tag` for the chosen action and sends no craft for an action this has not answered.
function C.explain(orbKey, item, modKey)
	local orb = C.orbByKey[orbKey]
	if not orb then
		return {orb = orbKey, ok = false, reason = "unknownOrb"}
	end
	local out = {orb = orbKey, kind = orb.kind or "whole", tag = orb.safety or "random", mod = modKey}
	if orb.kind == "mod" and (not modKey or modKey == "") then
		out.ok, out.reason = false, "needMod"
		return out
	end
	local ok, reason = C.check(orbKey, item, orb.kind == "mod" and {mod = modKey} or nil)
	if not ok then
		out.ok, out.reason = false, reason
		return out
	end
	out.ok = true
	local words
	if orb.kind == "mod" and item and C.isGear(item) then
		words, out.change = modWords(orbKey, item, modKey)
	elseif orb.kind == "mod" and orbKey == "excision" then
		words = "Guaranteed: this modifier is removed. The others stay."
	end
	if not words then
		-- the orb's own preview (English, numbers in it): the window writes the lead ("Guaranteed:" / "Random:") and the
		-- warning in the player's language itself, from `lead` and `warn`
		words = sentence(C.preview(orbKey, item)) .. "."
		out.lead = out.tag == "safe" and "fixed" or "random"
		out.warn = out.tag == "risky" or nil
	end
	if orbKey == "whetstone" and item and C.isGear(item) then
		local q = M.qualityOf(item)
		out.change = {kind = "quality", from = q, to = math.min(q + M.config.quality.perStone, M.qualityCap(C.rarityOf(item)))}
	end
	out.text = words
	return out
end

-- free prefix and suffix slots from the item mods rules (gear only): {prefix, suffix}
function C.freeSlots(item)
	local rarity = C.rarityOf(item)
	if rarity <= 0 then
		return {prefix = 0, suffix = 0}
	end
	local p, s = C.sideCounts(C.readMods(item))
	return {prefix = math.max(0, M.sideLimitOf(item, "prefix", rarity) - p),
		suffix = math.max(0, M.sideLimitOf(item, "suffix", rarity) - s)}
end

-- ---------------------------------------------------------------------------------------------------------------
-- display helpers
-- ---------------------------------------------------------------------------------------------------------------
function C.itemName(item)
	local ok, name = pcall(function() return item:getName() end)
	if ok and type(name) == "string" and name ~= "" then
		return name
	end
	local it = itemType(item)
	local okT, tname = pcall(function() return it:getName() end)
	return (okT and tname and tname ~= "") and tname or ("item " .. tostring(item:getId()))
end

-- a short signature of the item's rarity state (the bench refuses an orb when the item changed in between)
function C.signature(item)
	if C.isWaystone(item) then
		local ok, mods = pcall(function() return item:getCustomAttribute(ChaosWaystoneMods.config.attribute) end)
		return string.format("%d;ws;%s", item:getId(), tostring(ok and mods or ""))
	end
	if C.isRiftKey(item) then
		return string.format("%d;key;%s;%s%s", item:getId(), tostring(custom(item, "rift_tier")), tostring(custom(item, "rift_mods")),
			custom(item, "rift_greater") and (";g" .. tostring(custom(item, "rift_greater"))) or "")
	end
	local parts = {tostring(item:getId()), tostring(C.rarityOf(item)), tostring(C.levelOf(item)),
		"q" .. M.qualityOf(item) .. (M.isRuined(item) and "r" or "") .. (M.isCorrupted(item) and "c" or "")
			.. tostring(M.extraSide(item) or "")}
	for _, m in ipairs(C.readMods(item)) do
		parts[#parts + 1] = m.key .. "=" .. tostring(m.value) .. "t" .. tostring(m.tier) .. (m.bound and "b" or "")
	end
	local s = G.read(item)
	parts[#parts + 1] = "s" .. s.count
	for i = 1, s.count do
		parts[#parts + 1] = tostring(s.gems[i])
	end
	return table.concat(parts, ";")
end

-- everything the bench shows about an item. mods = [{group, text, tier, side, lo, hi}] (prefixes first),
-- prefixes / suffixes = {n, max}
function C.describe(item, opts)
	if C.isWaystone(item) then
		return C.describeWaystone(item, opts)
	end
	if C.isRiftKey(item) then
		return C.describeKey(item, opts)
	end
	local rarity = C.rarityOf(item)
	local mods = C.readMods(item)
	local list = {}
	for _, side in ipairs({"implicit", "prefix", "suffix"}) do
		for _, m in ipairs(mods) do
			if m.side == side then
				list[#list + 1] = {group = m.group, key = m.key, text = C.modText(m), tier = m.tier, side = m.side, lo = m.lo,
					hi = m.hi, bound = m.bound or nil, power = m.power or nil, implicit = m.implicit or nil,
					short = m.power and string.format("%s %d%s", m.label, m.value, (m.affix and m.affix.def and m.affix.def.fmt == "flat") and "/s" or "%") or nil}
			end
		end
	end
	local orbs, preview = {}, {}
	for _, orb in ipairs(C.config.orbs) do
		local ok, reason = C.check(orb.key, item)
		orbs[orb.key] = ok and "" or ((opts and opts.codes and C.reasons[reason]) and reason or (C.reasons[reason] or reason))
		preview[orb.key] = ok and C.preview(orb.key, item) or ""
	end
	local p, s = C.sideCounts(mods)
	local limit = M.sideLimit(rarity)
	local level = C.levelOf(item)
	local picks = {}
	for _, orb in ipairs(C.config.orbs) do
		if orb.pick and orbs[orb.key] == "" then
			picks[orb.key] = C.pickList(orb.key, item)
		end
	end
	return {
		id = item:getId(),
		name = C.itemName(item),
		rarity = rarity,
		rarityName = rarity > 0 and C.rarityName(rarity) or "Normal",
		level = level,
		maxTier = level > 0 and M.maxTierFor(level) or nil,
		mods = list,
		maxMods = rarity > 0 and C.maxModsOf(item, rarity) or 0,
		prefixes = rarity > 0 and {p, M.sideLimitOf(item, "prefix", rarity)} or nil,
		suffixes = rarity > 0 and {s, M.sideLimitOf(item, "suffix", rarity)} or nil,
		quality = M.qualityOf(item),
		qualityCap = rarity > 0 and M.qualityCap(rarity) or 0,
		ruined = M.isRuined(item) or nil,
		corrupted = M.isCorrupted(item) or nil,
		binds = rarity > 0 and {C.bindCount(mods), M.maxBinds(rarity)} or nil,
		pick = picks, -- orb key -> the attribute keys of the modifiers it may be aimed at (the bench's picker)
		unique = C.isUnique(item),
		orbs = orbs, -- orb key -> "" when usable, else why not
		preview = preview, -- orb key -> what it would do ("" when not usable)
		sockets = C.describeSockets(item),
		sig = C.signature(item)
	}
end

-- the sockets of an item for the bench: {count, max, list = {{index, id, clientId, name, text, color, cost}}}
-- (id 0 = empty socket; cost = gold to take the gem out unharmed)
function C.describeSockets(item)
	local s = G.read(item)
	local group = G.groupOf(item)
	local list = {}
	for i = 1, s.count do
		local id = s.gems[i]
		local row = {index = i, id = id}
		if id > 0 then
			local g = G.gemOf(id)
			row.clientId = G.clientIdOf(g.type.index, g.tier)
			row.name = G.gemName(id)
			local e = G.effectOf(id, group)
			row.text = e and G.effectText(e.key, e.value, e.value2) or ""
			row.color = g.type.color
			row.cost = G.removeCost(id)
		end
		list[i] = row
	end
	return {count = s.count, max = G.maxSockets(item), list = list}
end

-- the bench view of a Rift Key (kind = "riftkey"; mods in the rift group, the reward bonuses as one line)
function C.describeKey(item, opts)
	local R, cfg = rift()
	local key = C.readKey(item)
	local list = {}
	for _, m in ipairs(key.mods) do
		list[#list + 1] = {group = "rift", key = tostring(m.key), text = R.modText(cfg, m)}
	end
	local b = R.bonuses(cfg, key.mods, key.tier)
	local orbs, preview, picks = {}, {}, {}
	for _, orb in ipairs(C.config.orbs) do
		local ok, reason = C.check(orb.key, item)
		orbs[orb.key] = ok and "" or ((opts and opts.codes and C.reasons[reason]) and reason or (C.reasons[reason] or reason))
		preview[orb.key] = ok and C.preview(orb.key, item) or ""
		if ok and orb.keyPick then
			picks[orb.key] = orb.keyPick(item)
		end
	end
	return {
		id = item:getId(),
		kind = "riftkey",
		pick = picks,
		name = R.keyName(cfg, key.tier),
		tier = key.tier,
		rarity = 0,
		rarityName = "Rift Key",
		level = R.tierInfo(cfg, key.tier).minLevel,
		mods = list,
		maxMods = C.keyMaxMods(),
		rewards = string.format("+%d%% quantity, +%d%% rarity, +%d%% experience", b.quantity, b.rarity, b.experience),
		unique = false,
		orbs = orbs,
		preview = preview,
		sig = C.signature(item)
	}
end

-- ---------------------------------------------------------------------------------------------------------------
-- waystones (data/scripts/chaos/waystone_mods.lua): the maps of an ARPG. The base orbs change a waystone's
-- modifiers by waystone_mods_core.lua W.orbApply (Awakening Normal -> Magic, Gilding Normal -> Rare, Grafting one more,
-- Fate Magic -> Rare or new values, Upheaval new ones, Unmaking one off, Erasure Normal); the other orbs refuse.
-- A waystone of a stack comes off it first (ChaosWaystoneMods.single). Needs waystone_mods.lua loaded.
-- ---------------------------------------------------------------------------------------------------------------
function C.isWaystone(item)
	local WM = ChaosWaystoneMods
	if not WM or not WM.isWaystone or not ChaosWaystoneModsCore or not item then
		return false
	end
	local ok, res = pcall(WM.isWaystone, item)
	return ok and res or false
end

function C.waystoneApply(orbKey, item)
	local WM, W = ChaosWaystoneMods, ChaosWaystoneModsCore
	local cfg = WM.config
	local ws = WM.read(item)
	local ok, res = W.orbApply(cfg, orbKey, ws, C.random)
	if not ok then
		return false, C.reasons[res] or res
	end
	local okT, top = pcall(function() return item:getTopParent() end)
	local player = okT and top and top.isPlayer and top:isPlayer() and top or nil
	item = WM.single(item, player)
	if res.broken then -- O666: a Void Orb that breaks the waystone
		local name = W.itemName(cfg, res)
		item:remove()
		return true, {item = nil, text = name .. " shatters: the corruption broke it.", corrupted = true, broken = true}
	end
	WM.write(item, res)
	local b = W.bonuses(cfg, res.mods, res.tier)
	local parts = {}
	for _, m in ipairs(res.mods) do
		parts[#parts + 1] = W.modText(cfg, m)
	end
	local text = string.format("%s: %s. Rewards: %s.", W.itemName(cfg, res),
		#parts > 0 and table.concat(parts, "; ") or "no modifiers", W.rewardText(b))
	return true, {item = item, text = text, waystone = res, corrupted = (res.corrupt and #res.corrupt > 0) or nil}
end

function C.describeWaystone(item, opts)
	local WM, W = ChaosWaystoneMods, ChaosWaystoneModsCore
	local cfg = WM.config
	local ws = WM.read(item)
	local R = ChaosRiftCore
	local list = {}
	for _, m in ipairs(ws.mods) do
		local def = R.modDef(cfg, m.key)
		list[#list + 1] = {group = "waystone", key = tostring(m.key), text = W.modText(cfg, m), side = def and def.side}
	end
	for _, m in ipairs(ws.corrupt or {}) do -- O666: the corrupted modifiers
		local def = R.modDef(cfg, m.key)
		list[#list + 1] = {group = "waystone", key = tostring(m.key), text = W.modText(cfg, m) .. " (corrupted)", side = def and def.side}
	end
	local orbs, preview = {}, {}
	for _, orb in ipairs(C.config.orbs) do
		local ok, reason = C.check(orb.key, item)
		orbs[orb.key] = ok and "" or ((opts and opts.codes and C.reasons[reason]) and reason or (C.reasons[reason] or reason))
		preview[orb.key] = ok and C.preview(orb.key, item) or ""
	end
	local r = W.rarityOf(cfg, ws.mods)
	local level = ChaosWaystoneTiersCore.tierLevel(ChaosWaystoneTiers and ChaosWaystoneTiers.config or {}, ws.tier)
	return {
		id = item:getId(),
		kind = "riftkey", -- the bench shows it as a key: a list of modifiers and the rewards
		waystone = true,
		pick = {},
		name = W.itemName(cfg, ws),
		tier = ws.tier,
		rarity = 0,
		rarityName = W.rarityName(cfg, r) .. " Waystone",
		level = level or 0,
		mods = list,
		maxMods = cfg.key.maxMods,
		rewards = W.rewardText(W.bonuses(cfg, ws.mods, ws.tier)),
		unique = false,
		orbs = orbs,
		preview = preview,
		sig = C.signature(item)
	}
end

-- the orbs of orbs v2 (Tempering, Binding, Excision, Reforging, Ruin, the Whetstone): chaos_orbs.lua adds them
if not ChaosOrbs then
	dofile("data/lib/chaos_orbs.lua")
end
-- the veiled modifiers and the Orb of Unveiling (chaos_veiled.lua)
if not ChaosVeiled then
	dofile("data/lib/chaos_veiled.lua")
end

return C
