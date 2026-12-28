-- new_spells_warrior_config.lua: the 27 new spells of the Warrior line (O982 lot 1, docs/NOVAS_MAGIAS.md 8): Warrior 256-264,
-- Juggernaut 265-273, Berserker 274-282. Loaded by new_spells_config.lua (ChaosNewSpells.load). One row a spell, opened on one line as
-- `["key"] = {id = N,` (server/tools/new_spells.py reads it so).
--
-- An attack is an attack kit spec (attack_kit_core.lua: the hit is (l + P x pMin + ML x mMin + bMin .. l + P x pMax + ML x mMax + bMax)
-- x scale, l = level / 5, P = skill x attack, ML = magic level; the melee school adds the magic level share of a weapon spell) with the
-- shape of spell_shapes_core.lua or of the kit. Each starts from a spell of the line (`ref`, its k in `scale`), as section 8 names it;
-- server/data/spells/rotation_model.csv holds the same numbers. The cast: data/spells/chaos/<class>/<script>.lua, the line's helpers
-- data/spells/chaos/warrior/_warrior_line.lua (pull, push, stun, the bonus hooks), the engine side of the buffs
-- data/scripts/chaos/new_spells_warrior.lua.
-- An aura: kind, value, radius (class_auras_core.lua), durationMs. A debuff: axis, value, radius, durationMs. A buff: durationMs and
-- what it gives. A heal: the share of the maximum health plus level / 5 and the magic level (heal* fields, read by the script).
-- The art: nsfx (the hit), nsshot (the missile) of client pair 121 (client/tools/sprites/new_spell_fx/warrior.py); fx / vfx / shot
-- are the effects below that pair.
-- Plain Lua 5.1 / LuaJIT / 5.3.

if not (ChaosNewSpells and ChaosNewSpells.register) then
	dofile("data/scripts/chaos/new_spells_config.lua")
end

local WL = {"Warrior", "Juggernaut", "Berserker"}

ChaosNewSpells.register{
	-- ------------------------------------------------------------------------------------------------------ Warrior 256-264
	["chain_haul"] = {id = 256, slot = "A1", cooldown = 4000, name = "Chain Haul", namePt = "Arrasto de Corrente",
		words = "kah thral brak", level = 12, mana = 10, vocations = WL, school = "melee", power = "melee", ctype = "physical",
		ref = "Bonebreaker", pMin = 0.02, pMax = 0.04, mMin = 0, mMax = 0, bMin = 4, bMax = 9, scale = 1, shape = "single", range = 3,
		pull = 2, fx = "blood_slash", vfx = "claw_rake", nsfx = "nsf_warrior_ironspark", nsshot = "nsf_warrior_chain"},
	["shieldwall_charge"] = {id = 257, slot = "A2", cooldown = 8000, name = "Shieldwall Charge", namePt = "Investida de Muralha",
		words = "ash ghar brak", level = 35, mana = 20, vocations = WL, school = "melee", power = "melee", ctype = "physical",
		ref = "Reaping Gyre", pMin = 0.030, pMax = 0.057, mMin = 0, mMax = 0, bMin = 12, bMax = 21, scale = 1, shape = "dash",
		length = 3, leap = false, width = 0, fx = "ground_slam", nsfx = "nsf_warrior_dust"},
	["siege_ram"] = {id = 258, slot = "A3", cooldown = 10000, name = "Siege Ram", namePt = "Aríete de Cerco",
		words = "drai krak ul", level = 75, mana = 30, vocations = WL, school = "melee", power = "melee", ctype = "physical",
		ref = "Earthbreaker", pMin = 0.05, pMax = 0.10, mMin = 0, mMax = 0, bMin = 16, bMax = 32, scale = 1.45, shape = "wave", range = 3,
		depth = 3, halfWidth = 1, push = 1, fx = "ground_slam", vfx = "earth_spikes", nsfx = "nsf_warrior_stonechip"},
	["warbrand_cleave"] = {id = 259, slot = "A4", cooldown = 12000, name = "Warbrand Cleave", namePt = "Talho Marcado",
		words = "kah hrun xir", level = 150, mana = 24, vocations = WL, school = "melee", power = "melee", ctype = "physical",
		ref = "Butcher's Gyre", pMin = 0.06, pMax = 0.11, mMin = 0, mMax = 0, bMin = 13, bMax = 27, scale = 1.425, shape = "cross",
		arm = 2, diagonal = true, range = 3, bleed = {ticks = 3, tickMs = 1000, share = 0.05}, fx = "blood_slash",
		vfx = "heavy_cleave", nsfx = "nsf_warrior_brand"},
	["fall_of_the_iron_keep"] = {id = 260, slot = "A5", cooldown = 45000, name = "Fall of the Iron Keep",
		namePt = "Queda da Fortaleza de Ferro", words = "drai zar tyr krak", level = 450, mana = 285, vocations = WL, school = "melee",
		power = "melee", ctype = "physical", ref = "Colossus Fall", pMin = 0.052, pMax = 0.093, mMin = 0, mMax = 0, bMin = 20,
		bMax = 40, scale = 5 / 3, shape = "phased", at = "self",
		phases = {{atMs = 0, radius = 1}, {atMs = 500, radius = 2}, {atMs = 1000, radius = 3}},
		fx = "ground_slam", vfx = "earth_spikes", nsfx = "nsf_warrior_rubble"},
	["banner_of_the_iron_band"] = {id = 261, slot = "aura", cooldown = 60000, name = "Banner of the Iron Band",
		namePt = "Estandarte do Bando de Ferro", words = "vyr kin vant brak", level = 90, mana = 120, vocations = WL,
		kind = "damageTaken", value = 0.03, radius = 4, durationMs = 60000, nsfx = "nsf_warrior_banner",
		buffDesc = "You and your party near you take 3% less damage."},
	["forge_rhythm"] = {id = 262, slot = "buff", cooldown = 45000, name = "Forge Rhythm", namePt = "Ritmo da Forja",
		words = "vyr brak ira", level = 45, mana = 60, vocations = WL, durationMs = 15000, stackPct = 0.01, maxStacks = 10,
		nsfx = "nsf_warrior_forge", buffDesc = "Each weapon hit adds 1% damage, up to 10 stacks."},
	["sunder_cry"] = {id = 263, slot = "debuff", cooldown = 20000, name = "Sunder Cry", namePt = "Brado Rachador",
		words = "vok frak rhov", level = 60, mana = 70, vocations = WL, axis = "armour", value = 0.20, radius = 3,
		durationMs = 8000, nsfx = "nsf_warrior_sunder"},
	["field_dressing"] = {id = 264, slot = "heal", cooldown = 12000, name = "Field Dressing", namePt = "Curativo de Campo",
		words = "saen brak ael", level = 20, mana = 30, vocations = WL, healShare = 0.06, healMl = 2, regenShare = 0.01,
		regenTicks = 6, regenMs = 1000, nsfx = "nsf_warrior_dressing"},

	-- --------------------------------------------------------------------------------------------------- Juggernaut 265-273
	["anvil_toss"] = {id = 265, slot = "A1", cooldown = 4000, name = "Anvil Toss", namePt = "Arremesso de Bigorna",
		words = "kah rek tyr", level = 110, mana = 15, vocations = {"Juggernaut"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Headsman's Hurl", pMin = 0.17, pMax = 0.20, mMin = 0, mMax = 0, bMin = 17, bMax = 40,
		scale = 0.3226, shape = "single", range = 3, stunMs = 500, fx = "ground_slam", vfx = "blunt_smash",
		nsfx = "nsf_warrior_anvilring", nsshot = "nsf_warrior_anvil"},
	["rampart_shove"] = {id = 266, slot = "A2", cooldown = 8000, name = "Rampart Shove", namePt = "Empurrão de Baluarte",
		words = "drai ghar ul", level = 170, mana = 15, vocations = {"Juggernaut"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Scything Arc", pMin = 0.04, pMax = 0.08, mMin = 0, mMax = 0, bMin = 11, bMax = 21, scale = 1.4,
		shape = "wave", range = 2, depth = 2, halfWidth = 1, push = 1, taunt = true, fx = "shockwave", vfx = "heavy_cleave",
		nsfx = "nsf_warrior_wall"},
	["quake_stride"] = {id = 267, slot = "A3", cooldown = 10000, name = "Quake Stride", namePt = "Passo Sísmico",
		words = "drai grund ash", level = 260, mana = 33, vocations = {"Juggernaut"}, school = "melee", power = "melee",
		ctype = "earth", ref = "Earthbreaker", pMin = 0.05, pMax = 0.10, mMin = 0, mMax = 0, bMin = 16, bMax = 32, scale = 0.4766,
		shape = "zone", at = "self", radius = 1, pulses = 3, pulseMs = 1000, fx = "poison_burst", nsfx = "nsf_warrior_quake"},
	["colossus_rebound"] = {id = 268, slot = "A4", cooldown = 12000, name = "Colossus Rebound", namePt = "Ricochete do Colosso",
		words = "kah zarn ghar", level = 380, mana = 99, vocations = {"Juggernaut"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Anvil Fall", pMin = 0.085, pMax = 0.15, mMin = 0, mMax = 0, bMin = 40, bMax = 80, scale = 1.26,
		shape = "chain", range = 4, jumps = 3, jumpRadius = 3, falloff = 0.85, shot = "razor_disc", fx = "crit_burst",
		nsfx = "nsf_warrior_glint", nsshot = "nsf_warrior_shield"},
	["unbreakable_siege"] = {id = 269, slot = "A5", cooldown = 45000, name = "Unbreakable Siege", namePt = "Cerco Inquebrável",
		words = "drai zar ghar tyr", level = 700, mana = 285, vocations = {"Juggernaut"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Colossus Fall", pMin = 0.052, pMax = 0.093, mMin = 0, mMax = 0, bMin = 20, bMax = 40,
		scale = 5 / 3, shape = "phased", at = "self",
		phases = {{atMs = 0, radius = 3}, {atMs = 700, radius = 2}, {atMs = 1400, radius = 1}},
		absorbBonus = 0.40, absorbWindowS = 10, absorbFull = 0.5, fx = "shockwave", vfx = "earth_spikes",
		nsfx = "nsf_warrior_lightwall"},
	["aura_of_the_wall"] = {id = 270, slot = "aura", cooldown = 60000, name = "Aura of the Wall", namePt = "Aura da Muralha",
		words = "tor kin mur", level = 130, mana = 150, vocations = {"Juggernaut"}, kind = "damageTaken", value = 0.06, radius = 4,
		durationMs = 60000, nsfx = "nsf_warrior_bulwark", buffDesc = "You and your party near you take 6% less damage."},
	["anvilheart"] = {id = 271, slot = "buff", cooldown = 40000, name = "Anvilheart", namePt = "Coração de Bigorna",
		words = "tor gal tyr", level = 220, mana = 140, vocations = {"Juggernaut"}, durationMs = 12000, shieldPercent = 125,
		nsfx = "nsf_warrior_steel", buffDesc = "Your shielding is 25% higher and nothing pushes you."},
	["challenging_roar"] = {id = 272, slot = "debuff", cooldown = 20000, name = "Challenging Roar", namePt = "Rugido Desafiador",
		words = "vok vas khar", level = 320, mana = 140, vocations = {"Juggernaut"}, axis = "damageDealt", value = 0.10, radius = 3,
		durationMs = 6000, taunt = true, nsfx = "nsf_warrior_roar"},
	["steel_recovery"] = {id = 273, slot = "heal", cooldown = 15000, name = "Steel Recovery", namePt = "Recuperação de Aço",
		words = "saen tor brak", level = 150, mana = 90, vocations = {"Juggernaut"}, healShare = 0.08, healMl = 2,
		perAdjacent = 0.02, maxAdjacent = 5, nsfx = "nsf_warrior_plates"},

	-- ---------------------------------------------------------------------------------------------------- Berserker 274-282
	["frenzied_whirl"] = {id = 274, slot = "A1", cooldown = 4000, name = "Frenzied Whirl", namePt = "Giro Frenético",
		words = "kah khar spir", level = 110, mana = 20, vocations = {"Berserker"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Reaping Gyre", pMin = 0.010, pMax = 0.019, mMin = 0, mMax = 0, bMin = 4, bMax = 7, scale = 0.825,
		shape = "phased", at = "self", phases = {{atMs = 0, radius = 1}, {atMs = 400, radius = 1}}, fx = "blood_slash",
		vfx = "whirlwind", nsfx = "nsf_warrior_whirl"},
	["blood_arc"] = {id = 275, slot = "A2", cooldown = 8000, name = "Blood Arc", namePt = "Arco de Sangue",
		words = "drai sang ul", level = 170, mana = 16, vocations = {"Berserker"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Scything Arc", pMin = 0.04, pMax = 0.08, mMin = 0, mMax = 0, bMin = 11, bMax = 21, scale = 1.26,
		shape = "wave", range = 3, depth = 3, halfWidth = 1, lowLifeBonus = 0.30, fx = "blood_slash", vfx = "heavy_cleave",
		hitFx = "CONST_ME_DRAWBLOOD", nsfx = "nsf_warrior_bloodarc"},
	["ravager_leap"] = {id = 276, slot = "A3", cooldown = 10000, name = "Ravager Leap", namePt = "Salto Devastador",
		words = "ash skai hrun", level = 260, mana = 95, vocations = {"Berserker"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Rampage Leap", pMin = 0.095, pMax = 0.165, mMin = 0, mMax = 0, bMin = 40, bMax = 80, scale = 0.8,
		shape = "dash", length = 4, leap = true, width = 0, landRadius = 2, fx = "ground_slam", vfx = "earth_spikes",
		nsfx = "nsf_warrior_crater"},
	["red_maelstrom"] = {id = 277, slot = "A4", cooldown = 12000, name = "Red Maelstrom", namePt = "Redemoinho Rubro",
		words = "drai cruor spir", level = 380, mana = 25, vocations = {"Berserker"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Butcher's Gyre", pMin = 0.06, pMax = 0.11, mMin = 0, mMax = 0, bMin = 13, bMax = 27,
		scale = 0.2063, shape = "zone", at = "self", radius = 1, pulses = 8, pulseMs = 500, follow = true, fx = "blood_slash",
		vfx = "whirlwind", hitFx = "CONST_ME_DRAWBLOOD", nsfx = "nsf_warrior_maelstrom"},
	["last_rampage"] = {id = 278, slot = "A5", cooldown = 45000, name = "Last Rampage", namePt = "Última Fúria",
		words = "kah zar khar ira", level = 700, mana = 285, vocations = {"Berserker"}, school = "melee", power = "melee",
		ctype = "physical", ref = "Colossus Fall", pMin = 0.052, pMax = 0.093, mMin = 0, mMax = 0, bMin = 20, bMax = 40,
		scale = 0.96, shape = "phased", at = "self",
		phases = {{atMs = 0, radius = 1}, {atMs = 500, radius = 1}, {atMs = 1000, radius = 2}, {atMs = 1500, radius = 2},
			{atMs = 2000, radius = 3}},
		fx = "blood_slash", vfx = "heavy_cleave", hitFx = "CONST_ME_DRAWBLOOD", nsfx = "nsf_warrior_rampage"},
	["war_drums"] = {id = 279, slot = "aura", cooldown = 60000, name = "War Drums", namePt = "Tambores de Guerra",
		words = "vyr kin khar", level = 130, mana = 150, vocations = {"Berserker"}, kind = "damageDealt", value = 0.03, radius = 4,
		durationMs = 60000, nsfx = "nsf_warrior_drums", buffDesc = "You and your party near you deal 3% more damage."},
	["blood_oath"] = {id = 280, slot = "buff", cooldown = 45000, name = "Blood Oath", namePt = "Juramento de Sangue",
		words = "vyr cruor sang", level = 220, mana = 140, vocations = {"Berserker"}, durationMs = 15000, lifeCost = 0.10,
		damageBonus = 0.12, nsfx = "nsf_warrior_oath", buffDesc = "You paid 10% of your health: your damage is 12% higher."},
	["terrifying_howl"] = {id = 281, slot = "debuff", cooldown = 20000, name = "Terrifying Howl", namePt = "Uivo Aterrador",
		words = "vok skre vas", level = 320, mana = 140, vocations = {"Berserker"}, axis = "damageDealt", value = 0.08, radius = 3,
		durationMs = 6000, slow = 0.30, nsfx = "nsf_warrior_howl"},
	["bloodfeast"] = {id = 282, slot = "heal", cooldown = 15000, name = "Bloodfeast", namePt = "Banquete de Sangue",
		words = "saen sang cruor", level = 150, mana = 90, vocations = {"Berserker"}, healShare = 0.04, healMl = 2,
		leechShare = 0.03, leechMs = 4000, nsfx = "nsf_warrior_feast",
		buffDesc = "Your hits heal you for 3% of the damage they deal."},
}
