-- new_spells_config.lua: the foundation numbers of the new spells of every class (O982, docs/NOVAS_MAGIAS.md, lot 0).
-- 9 new spells a class: 5 attacks (A1-A5), an aura, a buff, a debuff and a heal. A starting class has its 9; an advanced class keeps
-- the 9 of its starting class and has 9 of its own. This file only reserves: the spell id blocks, the slot order inside a block, the
-- cooldown rungs, the levels, the effect and missile blocks of the art, the condition sub ids, the storage block and the caps. The
-- spells themselves come with the line lots (1-7): each lot writes `new_spells_<line>_config.lua` (data/scripts/chaos/), which this
-- file loads when it is there (C.load), and its rows into spells_chaos.xml between the line's markers.
--
-- Read by: data/spells/chaos/_attackkit.lua (the spec of a new spell by key), data/scripts/chaos/new_spells_effects.lua (auras and
-- debuffs), data/lib/chaos_buffs.lua (buff bar rows), data/lib/chaos_new_spell_fx.lua (the art door), tests/new_spells_test.lua,
-- and by Python through server/tools/new_spells.py (check_attack_counts.py, rotation_sim.py --ladder, patch_spell_cap_test.py,
-- register_spells.py, client/tools/sprites/gen_new_spell_fx.py). Keep the one-line form of every `classes` and `lines` row: the
-- Python reader takes them line by line.
-- Plain Lua 5.1 / LuaJIT / 5.3, no engine call.

ChaosNewSpells = ChaosNewSpells or {}
local C = ChaosNewSpells

C.FIRST_ID = 256
C.LAST_ID = 444
C.PER_CLASS = 9

-- the order of the 9 ids of a class block
C.SLOTS = {"A1", "A2", "A3", "A4", "A5", "aura", "buff", "debuff", "heal"}

-- the attacks' fixed cooldown rungs (ms): the new spells are not ranked by rotation_sim.py --ladder; the old ones keep their rungs.
-- A5 (the phased ultimate) is out of the rotation of 5 and out of the ladder, like the line quests' ultimates.
C.RUNGS = {A1 = 4000, A2 = 8000, A3 = 10000, A4 = 12000, A5 = 45000}
C.GROUP_COOLDOWN = 2000

-- the level of each slot: a starting class / an advanced class
C.LEVELS = {
	start = {A1 = 12, A2 = 35, A3 = 75, A4 = 150, A5 = 450, aura = 90, buff = 45, debuff = 60, heal = 20},
	advanced = {A1 = 110, A2 = 170, A3 = 260, A4 = 380, A5 = 700, aura = 130, buff = 220, debuff = 320, heal = 150},
}

-- the 21 classes: the first id of the class's 9, its line, start or advanced, its vocation id
C.classes = {
	["Warrior"] = {first = 256, line = "Warrior", tier = "start", voc = 4},
	["Juggernaut"] = {first = 265, line = "Warrior", tier = "advanced", voc = 8},
	["Berserker"] = {first = 274, line = "Warrior", tier = "advanced", voc = 14},
	["Ranger"] = {first = 283, line = "Ranger", tier = "start", voc = 3},
	["Deadeye"] = {first = 292, line = "Ranger", tier = "advanced", voc = 7},
	["Beastmaster"] = {first = 301, line = "Ranger", tier = "advanced", voc = 15},
	["Mystic"] = {first = 310, line = "Mystic", tier = "start", voc = 1},
	["Elementalist"] = {first = 319, line = "Mystic", tier = "advanced", voc = 5},
	["Illusionist"] = {first = 328, line = "Mystic", tier = "advanced", voc = 10},
	["Thief"] = {first = 337, line = "Thief", tier = "start", voc = 11},
	["Ninja"] = {first = 346, line = "Thief", tier = "advanced", voc = 12},
	["Samurai"] = {first = 355, line = "Thief", tier = "advanced", voc = 13},
	["Necromancer"] = {first = 364, line = "Necromancer", tier = "start", voc = 20},
	["Lich"] = {first = 373, line = "Necromancer", tier = "advanced", voc = 21},
	["Bone Lord"] = {first = 382, line = "Necromancer", tier = "advanced", voc = 22},
	["Monk"] = {first = 391, line = "Monk", tier = "start", voc = 17},
	["Shadowfist"] = {first = 400, line = "Monk", tier = "advanced", voc = 18},
	["Iron Sage"] = {first = 409, line = "Monk", tier = "advanced", voc = 19},
	["Templar"] = {first = 418, line = "Templar", tier = "start", voc = 23},
	["Inquisitor"] = {first = 427, line = "Templar", tier = "advanced", voc = 24},
	["Sentinel"] = {first = 436, line = "Templar", tier = "advanced", voc = 25},
}

-- the 7 lines: the lot, the key of its file names (new_spells_<key>_config.lua, new_spell_fx/<key>.py), the effect block and the
-- missile block of the art (pair C.PAIR), the SHIFT element of its Forms and the awakened epithet (docs/NOVAS_MAGIAS.md 7)
C.lines = {
	["Warrior"] = {lot = 1, key = "warrior", fx = {9309, 9372}, missiles = {364, 371}, shift = "fire"},
	["Ranger"] = {lot = 2, key = "ranger", fx = {9373, 9436}, missiles = {372, 379}, shift = "energy"},
	["Mystic"] = {lot = 3, key = "mystic", fx = {9437, 9500}, missiles = {380, 387}, shift = "ice"},
	["Thief"] = {lot = 4, key = "thief", fx = {9501, 9564}, missiles = {388, 395}, shift = "death"},
	["Necromancer"] = {lot = 5, key = "necromancer", fx = {9565, 9628}, missiles = {396, 403}, shift = "ice"},
	["Monk"] = {lot = 6, key = "monk", fx = {9629, 9692}, missiles = {404, 411}, shift = "fire"},
	["Templar"] = {lot = 7, key = "templar", fx = {9693, 9756}, missiles = {412, 419}, shift = "fire"},
}
C.LINE_ORDER = {"Warrior", "Ranger", "Mystic", "Thief", "Necromancer", "Monk", "Templar"}

-- the art: the new pair (server/tools/client_pair.py PAIR_NEW_SPELLS); the pair before it ends at these counts
C.PAIR = 121
C.FX_BEFORE = 9308
C.MISSILES_BEFORE = 363

-- condition sub ids: SUB_BASE + spell id (a buff timer on the caster, a debuff timer on a monster, an aura timer on the caster).
-- 9820256 - 9820444; no other sub id of the game is this high (tests/new_spells_test.lua scans the scripts)
C.SUB_BASE = 9820000

-- player storage 7103400 - 7103409 (server/README.md "Storage keys"): +0 the aura spell id the player holds (0 none), +1 the end of
-- that aura (os.time), +2 the stacks of a stacking buff (Forge Rhythm and the like), +3..9 free
C.STORAGE = {base = 7103400, auraSpell = 7103400, auraUntil = 7103401, stacks = 7103402}

-- the one debuff cap (docs/NOVAS_MAGIAS.md 5): every new debuff on a monster together. Old debuffs (Withering Curse, Judgement,
-- Pressure Points) act on damage taken: another axis, so nothing stacks with them.
C.DEBUFF_CAP = {damageDealt = 0.25, resistance = 15, armour = 0.40, hitChance = 0.30, slow = 0.60}
-- auras and debuffs between players count half (pvp.forms); root and stun hold no player and no boss (a boss is slowed instead)
C.PVP_SHARE = 0.5
C.BOSS_ROOT_SLOW = 0.30

-- the aura kinds: inside a kind the strongest aura counts in a party, never the sum (class_auras_core.lua)
C.AURA_KINDS = {"damageTaken", "damageDealt", "elemental", "regen", "crit", "dodge", "speed", "healingTaken", "mana"}

-- ------------------------------------------------------------------------------------------------ the block of an id
function C.classOf(id)
	id = tonumber(id)
	if not id or id < C.FIRST_ID or id > C.LAST_ID then
		return nil
	end
	for name, c in pairs(C.classes) do
		if id >= c.first and id < c.first + C.PER_CLASS then
			return name, C.SLOTS[id - c.first + 1]
		end
	end
	return nil
end

function C.idOf(className, slot)
	local c = C.classes[className]
	if not c then
		return nil
	end
	for i, s in ipairs(C.SLOTS) do
		if s == slot then
			return c.first + i - 1
		end
	end
	return nil
end

-- the starting class of a class (itself for a starting class)
function C.startOf(className)
	local c = C.classes[className]
	return c and c.line or nil
end

-- the level of a spell id (its slot and its class's tier)
function C.levelOf(id)
	local cls, slot = C.classOf(id)
	if not cls then
		return nil
	end
	return C.LEVELS[C.classes[cls].tier][slot]
end

-- the cooldown rung of an attack id, nil for the other slots
function C.rungOf(id)
	local _, slot = C.classOf(id)
	return slot and C.RUNGS[slot] or nil
end

function C.subOf(id)
	return C.SUB_BASE + id
end

-- ------------------------------------------------------------------------------------------------ the spells of the lots
-- C.spells[key] = the spec of a new spell (the attack kit's fields plus `shape` of spell_shapes_core.lua, `slot`, `id`); C.byId[id]
-- the same spec. A lot's config adds its rows with C.register(rows); an empty registry is the state with no lot merged.
C.spells = C.spells or {}
C.byId = C.byId or {}

function C.register(rows)
	for key, spec in pairs(rows or {}) do
		spec.key = key
		C.spells[key] = spec
		if spec.id then
			C.byId[spec.id] = spec
		end
	end
end

-- load the line configs that exist (pcall: a lot not merged yet is not an error). `dofileFn` for the tests.
function C.load(dofileFn)
	local load = dofileFn or dofile
	local found = {}
	for _, line in ipairs(C.LINE_ORDER) do
		local path = "data/scripts/chaos/new_spells_" .. C.lines[line].key .. "_config.lua"
		local f = io.open(path, "r")
		if f then
			f:close()
			local ok, err = pcall(load, path)
			if ok then
				found[#found + 1] = line
			else
				print("[ChaosNewSpells] " .. path .. ": " .. tostring(err))
			end
		end
	end
	return found
end

-- the rows a line config holds of one kind (aura / buff / debuff / heal / attack), by id
function C.ofKind(kind)
	local out = {}
	for _, spec in pairs(C.spells) do
		local slot = spec.slot or select(2, C.classOf(spec.id))
		local k = (slot == "aura" or slot == "buff" or slot == "debuff" or slot == "heal") and slot or "attack"
		if k == kind then
			out[#out + 1] = spec
		end
	end
	table.sort(out, function(a, b) return (a.id or 0) < (b.id or 0) end)
	return out
end

-- the problems of the registry against the reservation (an empty list when it is sound)
function C.validate()
	local bad = {}
	local seen = {}
	for key, spec in pairs(C.spells) do
		local cls, slot = C.classOf(spec.id)
		if not cls then
			bad[#bad + 1] = key .. ": id " .. tostring(spec.id) .. " is not in a class block (" .. C.FIRST_ID .. "-" .. C.LAST_ID .. ")"
		else
			if spec.slot and spec.slot ~= slot then
				bad[#bad + 1] = key .. ": slot " .. spec.slot .. ", the id's slot is " .. slot
			end
			if C.RUNGS[slot] and spec.cooldown and spec.cooldown ~= C.RUNGS[slot] then
				bad[#bad + 1] = key .. ": cooldown " .. spec.cooldown .. ", the rung of " .. slot .. " is " .. C.RUNGS[slot]
			end
		end
		if seen[spec.id] then
			bad[#bad + 1] = key .. ": id " .. tostring(spec.id) .. " also used by " .. seen[spec.id]
		end
		seen[spec.id or key] = key
	end
	table.sort(bad)
	return bad
end

return C
