-- new_spells_thief_config.lua: the new spells of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): Thief 337-345, Ninja 346-354,
-- Samurai 355-363. One row a spell (the attack kit's fields, attack_kit_core.lua, plus the shape fields of spell_shapes_core.lua);
-- loaded by new_spells_config.lua C.load. Keep the opening `["key"] = {id = N,` of every row on one line: server/tools/new_spells.py
-- reads it.
--
-- The hit of an attack is (level / 5 + P x pMin + ML x mMin + bMin .. the same with Max) x scale, P = the power term (blade: the
-- better blade skill x attack; shuriken: the better of sword and distance x the shuriken attack); the weapon share of
-- spell_scaling_config.lua comes in through the school (blade and shuriken: ChaosSpell.weaponStrike; spell: AttackKit.weaponShare),
-- so every spell reads the level, the magic level and the weapon skill (O468). Each attack starts from a spell of the class
-- (docs/NOVAS_MAGIAS.md 8, "reference x k") at the cooldown of its slot; the A5 is the ultimate (45 s, 3 x the mana).
--
-- Fields of this line beyond the kit's: poison = the share of the hit dealt again as poison over poisonTicks (Venom Dart, Smoke
-- Serpent); slow = {value, ms} put on what the cast hits first (Caltrop Scatter); stun = ms of the lift (Rising Draw, a boss: a
-- slow); hits / hitMs / crit = the strikes of Hundred Shadows; counter = the Samurai's guard (Falling Petal Counter); behind = the
-- tiles of Final Bow's cut past the target. Aura / buff / debuff / heal rows: class_auras_core.lua X.validate and the scripts.
-- Plain Lua 5.1 / LuaJIT / 5.3.

ChaosNewSpells.register{
	-- ------------------------------------------------------------------------------------------------------ Thief 337-345
	-- O1123 (a player's suggestion of 2026-12-23, the owner: "Faça ambas por favor"): the poison of Venom Dart 0.2 -> 0.6 of the hit (a
	-- tick of 5% of the hit is 15% now), and Backstab Rush no longer moves the caster (it was a leap of 3 over the target, which threw
	-- the Thief round a boss): the cut runs to the target and turns with it, the Thief stays.
	["venomdart"] = {id = 337, slot = "A1", name = "Venom Dart", cooldown = 4000, school = "spell", power = "shuriken", ctype = "earth",
		pMin = 0.05, pMax = 0.08, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1.11, shape = "single", range = 4,
		poison = 0.6, poisonTicks = 4, poisonMs = 1000, shot = "venom_glob", nsshot = "nsf_thief_dart", fx = "poison_ring", nsfx = "nsf_thief_drip",
		hitFx = "CONST_ME_POISONAREA"},
	["backstabrush"] = {id = 338, slot = "A2", name = "Backstab Rush", cooldown = 8000, school = "blade", power = "blade",
		ctype = "physical", pMin = 0.0655, pMax = 0.1048, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1, shape = "bend",
		length = 3, range = 3, fx = "blood_slash", nsfx = "nsf_thief_smoke", hitFx = "CONST_ME_DRAWBLOOD"},
	["caltropscatter"] = {id = 339, slot = "A3", name = "Caltrop Scatter", cooldown = 10000, school = "shuriken", power = "shuriken",
		ctype = "physical", pMin = 0.0655, pMax = 0.1048, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 0.18, shape = "zone",
		radius = 1, pulses = 5, pulseMs = 1000, at = "target", range = 5, slow = {value = 0.3, ms = 4000},
		fx = "crit_burst", nsfx = "nsf_thief_caltrops", hitFx = "CONST_ME_HITAREA"},
	["shadowcutcross"] = {id = 340, slot = "A4", name = "Shadow Cut Cross", cooldown = 12000, school = "spell", power = "blade",
		ctype = "death", pMin = 0.05, pMax = 0.08, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1.33, shape = "cross", arm = 2,
		diagonal = false, at = "self", fx = "shadow_smoke", nsfx = "nsf_thief_shadowcut", hitFx = "CONST_ME_MORTAREA"},
	["thousandcuts"] = {id = 341, slot = "A5", name = "Thousand Cuts", cooldown = 45000, school = "blade", power = "blade",
		ctype = "physical", pMin = 0.1808, pMax = 0.2893, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 2.2, shape = "chain",
		jumps = 5, jumpRadius = 4, falloff = 1, range = 4, fx = "blood_slash", nsfx = "nsf_thief_thousand", hitFx = "CONST_ME_DRAWBLOOD"},
	["cloakoftheguild"] = {id = 342, slot = "aura", name = "Cloak of the Guild", kind = "dodge", value = 0.03, radius = 4,
		durationMs = 60000, nsfx = "nsf_thief_cloak", buffDesc = "Party within 4 tiles: dodge +3 points."},
	["quickhand"] = {id = 343, slot = "buff", name = "Quickhand", durationMs = 12000, attackSpeed = 0.15, nsfx = "nsf_thief_quickhand",
		buffDesc = "Attack speed +15%: your weapon hits deal 15% more."},
	["blindingpowder"] = {id = 344, slot = "debuff", name = "Blinding Powder", axis = "damageDealt", value = 0.12, durationMs = 6000,
		depth = 3, halfWidth = 1, nsfx = "nsf_thief_powder"},
	["banditstonic"] = {id = 345, slot = "heal", name = "Bandit's Tonic", perLevel = 1.0, perMagicLevel = 30, maxHealthShare = 0.08,
		spread = 0.1, cure = true, nsfx = "nsf_thief_tonic"},

	-- ------------------------------------------------------------------------------------------------------ Ninja 346-354
	["kunaifan"] = {id = 346, slot = "A1", name = "Kunai Fan", cooldown = 4000, school = "shuriken", power = "shuriken",
		ctype = "physical", pMin = 0.05, pMax = 0.08, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1, shape = "wave", depth = 3,
		halfWidth = 1, range = 3, shot = "razor_disc", nsshot = "nsf_thief_kunai", fx = "crit_burst", nsfx = "nsf_thief_steel", hitFx = "CONST_ME_DRAWBLOOD"},
	["shadowclonestrike"] = {id = 347, slot = "A2", name = "Shadow Clone Strike", cooldown = 8000, school = "spell", power = "blade",
		ctype = "death", pMin = 0.075, pMax = 0.12, mMin = 0, mMax = 0, bMin = 30, bMax = 60, scale = 1.35, shape = "phased",
		phases = {{atMs = 0, ring = 0, mult = 0.5}, {atMs = 300, ring = 0, mult = 0.5}}, range = 4, fx = "shadow_smoke", nsfx = "nsf_thief_clone",
		hitFx = "CONST_ME_MORTAREA"},
	["smokeserpent"] = {id = 348, slot = "A3", name = "Smoke Serpent", cooldown = 10000, school = "spell", power = "blade",
		ctype = "earth", pMin = 0.064, pMax = 0.1025, mMin = 0, mMax = 0, bMin = 40, bMax = 80, scale = 0.8, shape = "bend", length = 5,
		range = 5, poison = 0.25, poisonTicks = 4, poisonMs = 1000, fx = "poison_ring", nsfx = "nsf_thief_serpent", hitFx = "CONST_ME_POISONAREA"},
	["moonlessdrop"] = {id = 349, slot = "A4", name = "Moonless Drop", cooldown = 12000, school = "spell", power = "shuriken",
		ctype = "death", pMin = 0.05, pMax = 0.08, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1.98, shape = "delayed",
		radius = 1, delayMs = 600, at = "target", range = 5, warnFx = "CONST_ME_SMALLCLOUDS", nswarn = "nsf_thief_moonshadow",
		fx = "shadow_smoke", nsfx = "nsf_thief_moondrop", hitFx = "CONST_ME_MORTAREA"},
	["hundredshadows"] = {id = 350, slot = "A5", name = "Hundred Shadows", cooldown = 45000, school = "spell", power = "blade",
		ctype = "death", pMin = 0.1808, pMax = 0.2893, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 2.364, shape = "single",
		range = 5, hits = 10, hitMs = 200, crit = {chance = 0.2, mult = 1.5}, fx = "shadow_smoke", nsfx = "nsf_thief_hundred", hitFx = "CONST_ME_MORTAREA"},
	["silentstep"] = {id = 351, slot = "aura", name = "Silent Step", kind = "speed", value = 0.05, dodge = 0.02, radius = 4,
		durationMs = 60000, nsfx = "nsf_thief_footsteps", buffDesc = "Party within 4 tiles: speed +5% and dodge +2 points."},
	["killingintent"] = {id = 352, slot = "buff", name = "Killing Intent", durationMs = 10000, critDamage = 0.25,
		nsfx = "nsf_thief_intent", buffDesc = "Critical hits deal 25% more."},
	["shadowbind"] = {id = 353, slot = "debuff", name = "Shadow Bind", axis = "slow", value = 0.3, durationMs = 1500, control = "root",
		range = 5, nsfx = "nsf_thief_bind"},
	["shadowrecovery"] = {id = 354, slot = "heal", name = "Shadow Recovery", perLevel = 0.5, perMagicLevel = 15, maxHealthShare = 0.06,
		tickShare = 0.02, ticks = 3, tickMs = 1000, hiddenMult = 2, spread = 0.1, nsfx = "nsf_thief_recovery"},

	-- ------------------------------------------------------------------------------------------------------ Samurai 355-363
	["risingdraw"] = {id = 355, slot = "A1", name = "Rising Draw", cooldown = 4000, school = "blade", power = "blade", ctype = "physical",
		pMin = 0.2, pMax = 0.3, mMin = 0, mMax = 0, bMin = 60, bMax = 120, scale = 0.5, shape = "single", range = 2, stun = 300,
		fx = "blood_slash", nsfx = "nsf_thief_rise", hitFx = "CONST_ME_DRAWBLOOD"},
	["crescentmoonwave"] = {id = 356, slot = "A2", name = "Crescent Moon Wave", cooldown = 8000, school = "blade", power = "blade",
		ctype = "physical", pMin = 0.1, pMax = 0.16, mMin = 0, mMax = 0, bMin = 30, bMax = 60, scale = 0.8, shape = "wave", depth = 2,
		halfWidth = 1, range = 2, fx = "blood_slash", nsfx = "nsf_thief_moonarc", hitFx = "CONST_ME_DRAWBLOOD"},
	["windpathblade"] = {id = 357, slot = "A3", name = "Wind Path Blade", cooldown = 10000, school = "spell", power = "blade",
		ctype = "energy", pMin = 0.0765, pMax = 0.1224, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 1, shape = "dash", length = 4,
		leap = true, width = 0, range = 4, fx = "lightning_hit", nsfx = "nsf_thief_windpath", hitFx = "CONST_ME_ENERGYHIT"},
	["fallingpetalcounter"] = {id = 358, slot = "A4", name = "Falling Petal Counter", cooldown = 12000, school = "blade",
		power = "blade", ctype = "physical", pMin = 0.2, pMax = 0.3, mMin = 0, mMax = 0, bMin = 60, bMax = 120, scale = 0.9,
		shape = "delayed", radius = 1, delayMs = 1500, at = "self", counter = {cuts = 2, checkMs = 250},
		warnFx = "CONST_ME_GROUNDSHAKER", nswarn = "nsf_thief_guard", fx = "blood_slash", nsfx = "nsf_thief_petals", hitFx = "CONST_ME_DRAWBLOOD"},
	["finalbow"] = {id = 359, slot = "A5", name = "Final Bow", cooldown = 45000, school = "blade", power = "blade", ctype = "physical",
		pMin = 0.2, pMax = 0.3, mMin = 0, mMax = 0, bMin = 60, bMax = 120, scale = 2.2, shape = "single", range = 2, sheatheMs = 1000,
		behind = 3, nswarn = "nsf_thief_sheathe", fx = "crit_burst", nsfx = "nsf_thief_bow", hitFx = "CONST_ME_DRAWBLOOD"},
	["codeoftheblade"] = {id = 360, slot = "aura", name = "Code of the Blade", kind = "damageTaken", value = 0.04, radius = 4,
		durationMs = 60000, nsfx = "nsf_thief_brushcircle", buffDesc = "Party within 4 tiles: damage taken -4%."},
	["unwaveringfocus"] = {id = 361, slot = "buff", name = "Unwavering Focus", durationMs = 12000, parry = 0.15,
		nsfx = "nsf_thief_focus", buffDesc = "Parry chance +15%: a parried hit deals nothing."},
	["challengeofhonor"] = {id = 362, slot = "debuff", name = "Challenge of Honor", axis = "damageDealt", value = 0.1, durationMs = 8000,
		taunt = true, range = 5, nsfx = "nsf_thief_seal"},
	["breathofsteel"] = {id = 363, slot = "heal", name = "Breath of Steel", perLevel = 0.5, perMagicLevel = 15, maxHealthShare = 0.10,
		tickShare = 0.01, ticks = 5, tickMs = 1000, spread = 0.1, nsfx = "nsf_thief_breath"},
}
