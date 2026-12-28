-- new_spells_monk_config.lua: the 27 new spells of the Monk line (O982 lot 6, docs/NOVAS_MAGIAS.md 8): Monk 391-399, Shadowfist
-- 400-408, Iron Sage 409-417. One row a spell, read by ChaosNewSpells (new_spells_config.lua C.load), the attack kit
-- (data/spells/chaos/_attackkit.lua A.spec), the line's helper data/spells/chaos/monk/_newspells.lua, the line's engine file
-- data/scripts/chaos/new_spells_monk.lua and the buff bar (data/lib/chaos_buffs.lua addNewSpells).
--
-- The attacks are attack kit specs of the monk school: the strike formula {pMin, bMin, pMax, bMax} of ChaosMonk.strikeValues
-- (level + Monk power x p + b, the power of MonkSpell.power: the fist or the staff), so a strike reads the level, the fist skill
-- and the magic level (the weapon share of O468). Each one is "reference x k" of the design table: the numbers below are the
-- reference's strike formula times k. k was moved from the table's starting value so that a spell on its fixed cooldown rung
-- deals about the rate of its reference on that reference's cooldown (rotation_sim.py --spells: 0.60 of the class's best), and
-- the class's best set stays within 3% of before (server/data/spells/rotation_model.csv rows of the Monk line, O982).
--   Ashen Fist    {0.04, 20, 0.07, 40}      Whirling Heel {0.10, 40, 0.16, 80}      Sundering Palm {0.20, 60, 0.30, 120}
--   Pressure Points {0.05, 20, 0.08, 40}    Shadowfist Flurry hit {0.035, 10, 0.055, 20}
--   Quaking Stomp {0.0587, 20, 0.0939, 40}  Tidal Palm {0.0776, 20, 0.1242, 40}     Skysplitter Fist {0.3086, 20, 0.4938, 40}
-- The rows other than the attacks hold their own numbers (aura kind and value, buff and debuff times, heal shares).
-- Plain Lua 5.1 / LuaJIT / 5.3, no engine call.
if not (ChaosNewSpells and ChaosNewSpells.register) then
	dofile("data/scripts/chaos/new_spells_config.lua")
end

ChaosNewSpells.register{
	-- ------------------------------------------------------------------------------------------------ Monk 391-399
	["ember_palm_strike"] = {id = 391, slot = "A1", cooldown = 4000, name = "Ember Palm Strike", school = "monk", power = "monk",
		ctype = "fire", shape = "single", range = 1, melee = true, chi = 1, pMin = 0.04, bMin = 20, pMax = 0.07, bMax = 40,
		mMin = 0, mMax = 0, scale = 1.23, fx = "fire_ring", nsfx = "nsf_monk_ember_palm"},
	["rising_dragon_kick"] = {id = 392, slot = "A2", cooldown = 8000, name = "Rising Dragon Kick", school = "monk", power = "monk",
		ctype = "physical", shape = "line", range = 1, length = 2, melee = true, chi = 1, pMin = 0.04, bMin = 20, pMax = 0.07, bMax = 40, mMin = 0, mMax = 0, scale = 2.15, fx = "blood_slash", hitFx = "CONST_ME_POFF", nsfx = "nsf_monk_dragon_kick"},
	["mist_ring"] = {id = 393, slot = "A3", cooldown = 10000, name = "Mist Ring", school = "monk", power = "monk",
		ctype = "physical", shape = "phased", at = "self", phases = {{atMs = 0, ring = 1, mult = 1}, {atMs = 300, ring = 2, mult = 1},
		{atMs = 600, ring = 3, mult = 1}}, pMin = 0.10, bMin = 40, pMax = 0.16, bMax = 80, mMin = 0, mMax = 0, scale = 1.42,
		fx = "blood_splash", nsfx = "nsf_monk_mist_ring", hitFx = "CONST_ME_POFF"},
	["seven_point_strike"] = {id = 394, slot = "A4", cooldown = 12000, name = "Seven Point Strike", school = "monk", power = "monk",
		ctype = "physical", shape = "single", range = 1, melee = true, finisher = true, hits = 7, gapMs = 120, pMin = 0.20, bMin = 60,
		pMax = 0.30, bMax = 120, mMin = 0, mMax = 0, scale = 0.98, fx = "ki_hit_gold", nsfx = "nsf_monk_seven_points"},
	["ascending_ash_lotus"] = {id = 395, slot = "A5", cooldown = 45000, name = "Ascending Ash Lotus", school = "monk", power = "monk",
		ctype = "fire", shape = "phased", at = "self", phases = {{atMs = 0, radius = 3, mult = 0.3},
		{atMs = 600, radius = 3, mult = 0.3}, {atMs = 1200, radius = 3, mult = 0.4}}, pMin = 0.3086, bMin = 20, pMax = 0.4938, bMax = 40, mMin = 0, mMax = 0, scale = 2.2, fx = "fire_ring", nsfx = "nsf_monk_ash_petals", lotusFx = "nsf_monk_ash_lotus"},
	["still_mind"] = {id = 396, slot = "aura", cooldown = 60000, name = "Still Mind", kind = "dodge", value = 0.03, radius = 4,
		durationMs = 60000, buffDesc = "Your party within 4 tiles dodges 3 points more.", nsfx = "nsf_monk_still_mind"},
	["inner_fire"] = {id = 397, slot = "buff", cooldown = 45000, name = "Inner Fire", durationMs = 12000, attackSpeed = 12,
		chiEvery = 4, buffDesc = "Attack speed +12%; every 4th hit gives a chi.", nsfx = "nsf_monk_inner_fire"},
	["nerve_strike"] = {id = 398, slot = "debuff", cooldown = 20000, name = "Nerve Strike", axis = "damageDealt", value = 0.10,
		durationMs = 4000, stunMs = 1000, nsfx = "nsf_monk_nerve_points"},
	["breath_of_the_mountain"] = {id = 399, slot = "heal", cooldown = 12000, name = "Breath of the Mountain", pct = 0.05,
		perChi = 0.02, perLevel = 0.5, perFist = 1, nsfx = "nsf_monk_mountain_breath"},

	-- ------------------------------------------------------------------------------------------------ Shadowfist 400-408
	["shadow_jab"] = {id = 400, slot = "A1", cooldown = 4000, name = "Shadow Jab", school = "monk", power = "monk",
		ctype = "death", shape = "single", range = 1, melee = true, chi = 1, pMin = 0.04, bMin = 20, pMax = 0.07, bMax = 40,
		mMin = 0, mMax = 0, scale = 1.23, fx = "shadow_eruption", nsfx = "nsf_monk_shadow_jab"},
	["vanishing_kick"] = {id = 401, slot = "A2", cooldown = 8000, name = "Vanishing Kick", school = "monk", power = "monk",
		ctype = "physical", shape = "dash", range = 1, length = 3, leap = true, width = 0, chi = 1, pMin = 0.04, bMin = 20,
		pMax = 0.07, bMax = 40, mMin = 0, mMax = 0, scale = 2.15, fx = "blood_slash", nsfx = "nsf_monk_vanish_kick", smokeFx = "nsf_monk_vanish_smoke"},
	["dark_meridian"] = {id = 402, slot = "A3", cooldown = 10000, name = "Dark Meridian", school = "monk", power = "monk",
		ctype = "death", shape = "delayed", range = 3, radius = 1, delayMs = 1200, warnFx = "blood_nova", pMin = 0.05, bMin = 20,
		pMax = 0.08, bMax = 40, mMin = 0, mMax = 0, scale = 2.47, nsfx = "nsf_monk_meridian_burst", nswarn = "nsf_monk_meridian_mark"},
	["eclipse_fists"] = {id = 403, slot = "A4", cooldown = 12000, name = "Eclipse Fists", school = "monk", power = "monk",
		ctype = "physical", shape = "wave", range = 2, depth = 2, halfWidth = 1, hits = 6, gapMs = 150, pMin = 0.035, bMin = 10,
		pMax = 0.055, bMax = 20, mMin = 0, mMax = 0, scale = 4.04, fx = "ki_hit_blue", nsfx = "nsf_monk_eclipse_fist"},
	["void_palm"] = {id = 404, slot = "A5", cooldown = 45000, name = "Void Palm", school = "monk", power = "monk", ctype = "death",
		shape = "phased", range = 1, phases = {{atMs = 0, radius = 1, mult = 0.4}, {atMs = 500, radius = 1, mult = 0.6}},
		pullRadius = 2, pMin = 0.3086, bMin = 20, pMax = 0.4938, bMax = 40, mMin = 0, mMax = 0, scale = 2.6,
		fx = "blood_nova", nsfx = "nsf_monk_void_rise", voidFx = "nsf_monk_void_implode"},
	["shade_discipline"] = {id = 405, slot = "aura", cooldown = 60000, name = "Shade Discipline", kind = "crit", value = 0.02,
		radius = 4, durationMs = 60000, buffDesc = "Your party within 4 tiles has 2 points more critical chance.",
		nsfx = "nsf_monk_shade_circle"},
	["hollow_momentum"] = {id = 406, slot = "buff", cooldown = 45000, name = "Hollow Momentum", durationMs = 10000, chiBack = 1,
		buffDesc = "Every finisher gives a chi back.", nsfx = "nsf_monk_hollow_orbit"},
	["pressure_lock"] = {id = 407, slot = "debuff", cooldown = 20000, name = "Pressure Lock", axis = "damageDealt", value = 0.12,
		durationMs = 8000, nsfx = "nsf_monk_pressure_lock"},
	["shadow_breath"] = {id = 408, slot = "heal", cooldown = 12000, name = "Shadow Breath", pct = 0.06, perChi = 0.03,
		perLevel = 0.5, perFist = 1, nsfx = "nsf_monk_shadow_breath"},

	-- ------------------------------------------------------------------------------------------------ Iron Sage 409-417
	["tempered_palm"] = {id = 409, slot = "A1", cooldown = 4000, name = "Tempered Palm", school = "monk", power = "monk",
		ctype = "physical", shape = "single", range = 1, melee = true, chi = 1, healShare = 0.30, healRange = 5, pMin = 0.04,
		bMin = 20, pMax = 0.07, bMax = 40, mMin = 0, mMax = 0, scale = 1.23, fx = "blood_slash", hitFx = "CONST_ME_POFF", nsfx = "nsf_monk_tempered_palm"},
	["chi_wave"] = {id = 410, slot = "A2", cooldown = 8000, name = "Chi Wave", school = "monk", power = "monk", ctype = "earth",
		shape = "wave", range = 3, depth = 3, halfWidth = 1, chi = 1, healShare = 0.40, pMin = 0.0776, bMin = 20, pMax = 0.1242, bMax = 40, mMin = 0, mMax = 0, scale = 1.38, fx = "poison_ring", nsfx = "nsf_monk_chi_wave"},
	["mountain_stomp"] = {id = 411, slot = "A3", cooldown = 10000, name = "Mountain Stomp", school = "monk", power = "monk",
		ctype = "earth", shape = "around", radius = 2, chi = 1, stunMs = 300, pMin = 0.0587, bMin = 20, pMax = 0.0939, bMax = 40,
		mMin = 0, mMax = 0, scale = 2.2, fx = "poison_ring", nsfx = "nsf_monk_mountain_stomp"},
	["five_element_chain"] = {id = 412, slot = "A4", cooldown = 12000, name = "Five Element Chain", school = "monk", power = "monk",
		ctype = "physical", shape = "chain", range = 4, jumps = 4, jumpRadius = 3, falloff = 0.85,
		elements = {"physical", "fire", "ice", "energy", "earth"}, pMin = 0.04, bMin = 20, pMax = 0.07, bMax = 40, mMin = 0,
		mMax = 0, scale = 3.38, fx = "blood_slash", nsfx = "nsf_monk_link_physical"},
	["gate_of_the_iron_heaven"] = {id = 413, slot = "A5", cooldown = 45000, name = "Gate of the Iron Heaven", school = "monk",
		power = "monk", ctype = "earth", shape = "phased", at = "self", phases = {{atMs = 0, radius = 3, mult = 0.3},
		{atMs = 600, radius = 3, mult = 0.3}, {atMs = 1200, radius = 3, mult = 0.4}}, healPct = 0.10, healRadius = 5,
		pMin = 0.3086, bMin = 20, pMax = 0.4938, bMax = 40, mMin = 0, mMax = 0, scale = 1.43, fx = "poison_burst", nsfx = "nsf_monk_iron_light",
		gateFx = "nsf_monk_iron_gate"},
	["mantra_of_flowing_chi"] = {id = 414, slot = "aura", cooldown = 60000, name = "Mantra of Flowing Chi", kind = "regen",
		value = 0.01, radius = 4, durationMs = 60000, everyMs = 2000,
		buffDesc = "Every 2 seconds your party within 4 tiles heals 1% max health.", nsfx = "nsf_monk_flowing_mantra"},
	["iron_body"] = {id = 415, slot = "buff", cooldown = 45000, name = "Iron Body", durationMs = 12000, reduction = 0.15,
		buffDesc = "You take 15% less damage.", nsfx = "nsf_monk_iron_skin"},
	["sealing_palm"] = {id = 416, slot = "debuff", cooldown = 20000, name = "Sealing Palm", axis = "damageDealt", value = 0.15,
		durationMs = 8000, nsfx = "nsf_monk_iron_seal"},
	["harmony_of_breath"] = {id = 417, slot = "heal", cooldown = 8000, name = "Harmony of Breath", radius = 5, perLevel = 1.5,
		perFist = 14, nsfx = "nsf_monk_harmony_breath"},
}
