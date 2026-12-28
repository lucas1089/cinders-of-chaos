-- new_spells_ranger_config.lua: the new spells of the Ranger line (O982 lot 2, docs/NOVAS_MAGIAS.md 8): Ranger 283-291, Deadeye
-- 292-300, Beastmaster 301-309. Loaded by new_spells_config.lua (ChaosNewSpells.load); read by the attack kit
-- (data/spells/chaos/_attackkit.lua), the line's casts (data/spells/chaos/_new_spells_ranger.lua), new_spells_effects.lua (auras
-- and debuffs), new_spells_ranger.lua (the parts of the auras and buffs the core does not apply) and chaos_buffs.lua (the bar).
--
-- Attacks: attack kit specs of the distance school (level / 5 + distance skill x attack x pMin + magic level x mMin + bMin, x
-- scale; the magic level share of a weapon spell on top, ChaosSpell.weaponShare). Each one is the reference spell of the design x k
-- on the fixed cooldown rung of its slot. A reference written on the full level (Final Verdict, Twin Verdict, Hail of Dawn,
-- Moonshard Rain: L + ...) is the same sum on level / 5 with every term / 5 and scale x 5. A shape that hits a tile several times
-- (rain, phased, the Wild Hunt's six runs) splits the reference over its hits, so one cast on one target is the design's number.
-- The wolf spells (Wolf Lunge, Alpha's Call) deal the mauls of Chaos.classes.companion.spells (pounce, howl: the references at x 1.00).
-- nsfx / nsshot / nswarn: the pair 121 art (client/tools/sprites/new_spell_fx/ranger.py); fx / shot / warnFx the fallback below it.
-- awaken: the signature of the design (server/tools/gen_awakened.py reads it for these ids).
-- Keep every row's first line `["key"] = {id = N,` (server/tools/new_spells.py reads it).

if not (ChaosNewSpells and ChaosNewSpells.register) then
	dofile("data/scripts/chaos/new_spells_config.lua")
end

local V_LINE = {"Ranger", "Deadeye", "Beastmaster"}

ChaosNewSpells.register{
	-- ----------------------------------------------------------------------------------------------------- Ranger 283-291
	["split_arrow"] = {id = 283, slot = "A1", cooldown = 4000, name = "Split Arrow", words = "kah sag frak", level = 12, mana = 20,
		vocations = V_LINE, school = "distance", power = "distance", ctype = "physical", pMin = 0.0156, pMax = 0.0236, mMin = 0,
		mMax = 0, bMin = 0, bMax = 5, scale = 1, shape = "single", range = 7, split = 0.5, splitLength = 2,
		hitFx = "CONST_ME_HITAREA", shot = "arrow", fx = "crit_burst", nsfx = "nsf_ranger_light_shards",
		nsshot = "nsf_ranger_split_arrow", awaken = "ECHO+MARK"},
	["dawn_ricochet"] = {id = 284, slot = "A2", cooldown = 8000, name = "Dawn Ricochet", words = "kah aurr zarn", level = 35,
		mana = 27, vocations = V_LINE, school = "distance", power = "distance", ctype = "holy", pMin = 0.042, pMax = 0.065,
		mMin = 1.0, mMax = 1.6, bMin = 20, bMax = 40, scale = 0.9, shape = "chain", jumps = 2, jumpRadius = 3, falloff = 0.85,
		range = 7, shot = "holy_spear", fx = "holy_smite", nsfx = "nsf_ranger_dawn_glint", nsshot = "nsf_ranger_sunray",
		awaken = "ECHO+LEECH"},
	["sunflare_trap"] = {id = 285, slot = "A3", cooldown = 10000, name = "Sunflare Trap", words = "rhut sol orr", level = 75,
		mana = 95, vocations = V_LINE, school = "distance", power = "distance", ctype = "holy", pMin = 0.042, pMax = 0.065,
		mMin = 1.0, mMax = 1.6, bMin = 20, bMax = 40, scale = 1, shape = "delayed", radius = 2, delayMs = 3000, triggerMs = 500,
		range = 6, fx = "holy_smite", warnFx = "holy_spiral", nsfx = "nsf_ranger_sunflare",
		nswarn = "nsf_ranger_sun_trap", awaken = "RINGS+MARK"},
	["lance_of_morning"] = {id = 286, slot = "A4", cooldown = 12000, name = "Lance of Morning", words = "kah lyss lanc",
		level = 150, mana = 109, vocations = V_LINE, school = "distance", power = "distance", ctype = "holy", pMin = 0.1235,
		pMax = 0.1976, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 0.95, shape = "line", length = 7, range = 7,
		fx = "holy_smite", nsfx = "nsf_ranger_morning_lance", awaken = "LINE+ECHO"},
	["dawnfall_barrage"] = {id = 287, slot = "A5", cooldown = 45000, name = "Dawnfall Barrage", words = "drai zar aurr volv",
		level = 450, mana = 960, vocations = V_LINE, school = "distance", power = "distance", ctype = "holy", pMin = 0.0042,
		pMax = 0.0068, mMin = 0.1, mMax = 0.16, bMin = 3, bMax = 6, scale = 407, shape = "rain", radius = 3, drops = 12,
		dropMs = 160, range = 7, fx = "holy_smite", nsfx = "nsf_ranger_dawnfall", awaken = "PULSE+MARK"},
	["hunters_vigil"] = {id = 288, slot = "aura", cooldown = 60000, durationMs = 60000, name = "Hunter's Vigil",
		words = "vyr kin sag", level = 90, mana = 200, vocations = V_LINE, kind = "damageDealt", value = 0.001, radius = 4,
		distancePercent = 104, nsfx = "nsf_ranger_light_feathers",
		buffDesc = "Your party within 4 squares has 4% more distance skill."},
	["quiver_of_dawn"] = {id = 289, slot = "buff", cooldown = 45000, durationMs = 15000, name = "Quiver of Dawn",
		words = "vyr aurr sag", level = 45, mana = 40, vocations = V_LINE, spark = 0.12, nsfx = "nsf_ranger_quiver_sparks",
		buffDesc = "Each basic attack adds a holy spark of 12% of its hit."},
	["pinning_shot"] = {id = 290, slot = "debuff", cooldown = 20000, durationMs = 8000, name = "Pinning Shot", words = "shak sag",
		level = 60, mana = 70, vocations = V_LINE, axis = "slow", value = 0.20, radius = 0, root = 2000, range = 7,
		shot = "arrow", nsfx = "nsf_ranger_pin_loop", nsshot = "nsf_ranger_split_arrow"},
	["sunlit_salve"] = {id = 291, slot = "heal", cooldown = 12000, name = "Sunlit Salve", words = "saen lyss kin", level = 20,
		mana = 40, vocations = V_LINE, radius = 1, mlMin = 3, mlMax = 5, bMin = 15, bMax = 30, nsfx = "nsf_ranger_sunbeam",
		awaken = "PULSE+SHIELD"},

	-- ---------------------------------------------------------------------------------------------------- Deadeye 292-300
	["bolt_through"] = {id = 292, slot = "A1", cooldown = 4000, name = "Bolt Through", words = "kah lanc brak", level = 110,
		mana = 30, vocations = {"Deadeye"}, school = "distance", power = "distance", ctype = "physical", pMin = 0.042,
		pMax = 0.065, mMin = 1.0, mMax = 1.6, bMin = 20, bMax = 40, scale = 1, shape = "line", length = 4, range = 7, mark = true,
		shot = "arrow", fx = "crit_burst", nsfx = "nsf_ranger_air_streak", nsshot = "nsf_ranger_heavy_bolt",
		awaken = "LINE+ECHO"},
	["mark_detonation"] = {id = 293, slot = "A2", cooldown = 8000, name = "Mark Detonation", words = "kah judh orr", level = 170,
		mana = 189, vocations = {"Deadeye"}, school = "distance", power = "distance", ctype = "physical", pMin = 0.0286,
		pMax = 0.0468, mMin = 0.6, mMax = 1.0, bMin = 12, bMax = 22, scale = 3.5, shape = "single", range = 7, perMark = 0.15,
		maxMarks = 3, hitFx = "CONST_ME_HITAREA", shot = "arrow", fx = "crit_burst", nsfx = "nsf_ranger_mark_burst",
		nsshot = "nsf_ranger_heavy_bolt", awaken = "ECHO+MARK"},
	["heartseeker"] = {id = 294, slot = "A3", cooldown = 10000, name = "Heartseeker", words = "kah sekh judh", level = 260,
		mana = 297, vocations = {"Deadeye"}, school = "distance", power = "distance", ctype = "physical", pMin = 0.0286,
		pMax = 0.0468, mMin = 0.6, mMax = 1.0, bMin = 12, bMax = 22, scale = 5.5, shape = "delayed", radius = 0, delayMs = 1000,
		range = 7, fullHealth = 0.25, mark = true, shot = "arrow", fx = "crit_burst", warnFx = "blood_splash",
		nsfx = "nsf_ranger_heart_burst", nswarn = "nsf_ranger_red_reticle", nsshot = "nsf_ranger_long_bolt",
		awaken = "RINGS+MARK"},
	["crossfire"] = {id = 295, slot = "A4", cooldown = 12000, name = "Crossfire", words = "drai xir zhul", level = 380,
		mana = 486, vocations = {"Deadeye"}, school = "distance", power = "distance", ctype = "energy", pMin = 0.0286,
		pMax = 0.0468, mMin = 0.6, mMax = 1.0, bMin = 12, bMax = 22, scale = 11.7, shape = "cross", arm = 1, diagonal = false,
		range = 7, mark = true, shot = "energy_bolt", fx = "lightning_hit", nsfx = "nsf_ranger_blue_sparks",
		nsshot = "nsf_ranger_shock_bolt", awaken = "RINGS+ECHO"},
	["execution_bolt"] = {id = 296, slot = "A5", cooldown = 45000, name = "Execution Bolt", words = "kah zar judh brak",
		level = 700, mana = 1620, vocations = {"Deadeye"}, school = "distance", power = "distance", ctype = "physical",
		pMin = 0.0286, pMax = 0.0468, mMin = 0.6, mMax = 1.0, bMin = 12, bMax = 22, scale = 33.8, shape = "phased",
		phases = {{atMs = 0, radius = 0, mult = 0.15}, {atMs = 1000, radius = 0, mult = 0.15}, {atMs = 2000, radius = 1, mult = 0.7}},
		range = 7, lowHealth = 0.30, lowBonus = 1.0, shot = "arrow", fx = "crit_burst", nsfx = "nsf_ranger_execution",
		nsshot = "nsf_ranger_black_bolt", awaken = "CDCUT+RINGS"},
	["sight_of_the_hunt"] = {id = 297, slot = "aura", cooldown = 60000, durationMs = 60000, name = "Sight of the Hunt",
		words = "vyr kin sekh", level = 130, mana = 300, vocations = {"Deadeye"}, kind = "crit", value = 0.02, radius = 4,
		critPoints = 2, nsfx = "nsf_ranger_eye_of_light",
		buffDesc = "Your party within 4 squares has 2 more points of critical hit chance."},
	["dead_calm"] = {id = 298, slot = "buff", cooldown = 45000, durationMs = 10000, name = "Dead Calm", words = "vyr judh senn",
		level = 220, mana = 160, vocations = {"Deadeye"}, critPoints = 10, nsfx = "nsf_ranger_calm_breath",
		buffDesc = "You have 10 more points of critical hit chance."},
	["expose_weakness"] = {id = 299, slot = "debuff", cooldown = 20000, durationMs = 10000, name = "Expose Weakness",
		words = "hesh gro frak", level = 320, mana = 150, vocations = {"Deadeye"}, axis = "resistance", value = 10, radius = 0,
		range = 7, mark = true, nsfx = "nsf_ranger_light_cracks"},
	["field_tourniquet"] = {id = 300, slot = "heal", cooldown = 15000, name = "Field Tourniquet", words = "reth sang",
		level = 150, mana = 120, vocations = {"Deadeye"}, ticks = 3, tickMs = 2000, mlMin = 3, mlMax = 4, bMin = 20, bMax = 35,
		pct = 0.02, nsfx = "nsf_ranger_tourniquet", awaken = "REFLECT+SHIELD"},

	-- ------------------------------------------------------------------------------------------------ Beastmaster 301-309
	["wolf_lunge"] = {id = 301, slot = "A1", cooldown = 4000, name = "Wolf Lunge", words = "kah luth skai", level = 110,
		mana = 200, vocations = {"Beastmaster"}, maul = "pounce", radius = 1, range = 7, fx = "blood_slash", nsfx = "nsf_ranger_claw_marks",
		awaken = "RINGS"},
	["thorned_net"] = {id = 302, slot = "A2", cooldown = 8000, name = "Thorned Net", words = "drai brin thral", level = 170,
		mana = 189, vocations = {"Beastmaster"}, school = "distance", power = "distance", ctype = "earth", pMin = 0.00325,
		pMax = 0.0052, mMin = 0.4, mMax = 0.6, bMin = 8, bMax = 15, scale = 1.35, shape = "zone", radius = 1, pulses = 4,
		pulseMs = 1000, range = 6, slow = 0.20, slowMs = 1500, fx = "poison_burst", nsfx = "nsf_ranger_thorns",
		awaken = "PULSE+SHIELD"},
	["alphas_call"] = {id = 303, slot = "A3", cooldown = 10000, name = "Alpha's Call", words = "drai ferh rhov", level = 260,
		mana = 160, vocations = {"Beastmaster"}, maul = "howl", depth = 3, halfWidth = 1, range = 7, fx = "shockwave",
		nsfx = "nsf_ranger_howl_wave",
		awaken = "LINE+SHIELD"},
	["hawk_dive"] = {id = 304, slot = "A4", cooldown = 12000, name = "Hawk Dive", words = "kah ferh zarn", level = 380,
		mana = 104, vocations = {"Beastmaster"}, school = "distance", power = "distance", ctype = "earth", pMin = 0.1235,
		pMax = 0.1976, mMin = 0, mMax = 0, bMin = 20, bMax = 40, scale = 0.9, shape = "chain", jumps = 3, jumpRadius = 3,
		falloff = 0.85, range = 7, shot = "poison_arrow", fx = "poison_burst", nsfx = "nsf_ranger_green_feathers",
		nsshot = "nsf_ranger_spirit_hawk", awaken = "ECHO+LEECH"},
	["wild_hunt"] = {id = 305, slot = "A5", cooldown = 45000, name = "Wild Hunt", words = "drai zar ferh luth", level = 700,
		mana = 1728, vocations = {"Beastmaster"}, school = "distance", power = "distance", ctype = "physical", pMin = 0.0042,
		pMax = 0.0068, mMin = 0.1, mMax = 0.16, bMin = 3, bMax = 6, scale = 3.447, shape = "line", length = 8, runs = 6,
		runMs = 400, range = 7, fx = "blood_slash", nsfx = "nsf_ranger_spirit_wolves", awaken = "CDCUT+RINGS"},
	["pack_bond"] = {id = 306, slot = "aura", cooldown = 60000, durationMs = 60000, name = "Pack Bond", words = "vyr kin ferh",
		level = 130, mana = 300, vocations = {"Beastmaster"}, kind = "damageDealt", value = 0.02, radius = 4, wolfBonus = 0.06,
		nsfx = "nsf_ranger_paw_prints",
		buffDesc = "Your party within 4 squares deals 2% more damage; your wolves deal 6% more."},
	["feral_fury"] = {id = 307, slot = "buff", cooldown = 45000, durationMs = 12000, name = "Feral Fury", words = "vyr ferh khar",
		level = 220, mana = 160, vocations = {"Beastmaster"}, wolfBonus = 0.20, wolfSpeed = 0.20, nsfx = "nsf_ranger_wolf_eyes",
		buffDesc = "Your wolves deal 20% more damage and run 20% faster."},
	["hunters_scent"] = {id = 308, slot = "debuff", cooldown = 20000, durationMs = 10000, name = "Hunter's Scent",
		words = "hesh sekh ferh", level = 320, mana = 150, vocations = {"Beastmaster"}, axis = "slow", value = 0.15, radius = 0,
		range = 7, nsfx = "nsf_ranger_scent_trail"},
	["den_rest"] = {id = 309, slot = "heal", cooldown = 15000, name = "Den Rest", words = "saen ferh reth", level = 150,
		mana = 120, vocations = {"Beastmaster"}, pct = 0.08, wolfPct = 0.15, perLevel = 0.5, perMl = 6,
		nsfx = "nsf_ranger_spinning_leaves", awaken = "REFLECT+SHIELD"},
}
