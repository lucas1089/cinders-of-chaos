-- new_spells_templar_config.lua: the new spells of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8): Templar 418-426,
-- Inquisitor 427-435, Sentinel 436-444. Loaded by new_spells_config.lua (ChaosNewSpells.load); one row a spell, opened on one line
-- as `["key"] = {id = N,` (server/tools/new_spells.py reads that line). An attack row is an attack kit spec (attack_kit_core.lua:
-- pMin.. bMax, scale, school, power, ctype, range, fx, vfx, shot) plus its shape (spell_shapes_core.lua or a kit shape) and the
-- line's extras that data/spells/chaos/templar/_newspells.lua deals after the hit:
--   selfHeal  the caster heals this share of the hit's mean (Gleaming Strike)
--   burn      {ticks, tickMs, share}: a fire burn on the target after the hit, each tick share x the hit's mean (Censer Flare)
--   execute   {hp, mult}: a target under hp percent health takes mult x the hit (Last Rite)
--   stun      ms: the target stands still (ChaosClassAuras.control: no player, a boss is slowed) (Aegis Slam)
--   taunt     true: a monster hit turns on the caster (Bastion Ring)
--   push      tiles: the target is pushed away from the caster (Guardian's Lance)
--   repulse   ms: a delayed blast strikes again this long after the first (Sanctuary Quake)
--   wall      tiles: a phased ultimate drawn as a wall of that width in front of the caster (Wall of Dawn)
-- The Templar school's numbers (TemplarSpell.values: the level scale of the line) for every attack; a holy one is dealt by
-- TemplarSpell.holyStrike (Judgement sees it), the two fire ones (ctype fire: Censer Flare, Inquest Fire) as fire by _newspells.lua
-- with the same class event. Mana: k x the reference's mana, an A5 3 x.
-- Auras, buffs and debuffs: the timer of sub id ChaosNewSpells.subOf(id); the auras' kinds merge with the Templar's aura by the rule
-- of class_auras_core.lua (inside a kind the strongest counts). The buff effects and the Kindled Faith aura are read by
-- templar_combat.lua (ChaosTemplarNew in templar_aura_core.lua). `pt` is the pt-BR name, `awake` the design's signature.
-- Plain Lua 5.1 / LuaJIT / 5.3.

ChaosNewSpells.register{
	-- ------------------------------------------------------------------------------------------------ Templar 418-426
	["gleamingstrike"] = {id = 418, slot = "A1", cooldown = 4000, name = "Gleaming Strike", pt = "Golpe Reluzente",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.10, pMax = 0.16, mMin = 1.0, mMax = 1.5, bMin = 30, bMax = 60,
		scale = 0.56, shape = "single", range = 3, selfHeal = 0.10, fx = "holy_smite", nsfx = "nsf_templar_gleam",
		awake = "ECHO+MARK"},
	["censerflare"] = {id = 419, slot = "A2", cooldown = 8000, name = "Censer Flare", pt = "Chama do Incensário",
		school = "templar", power = "melee", ctype = "fire", pMin = 0.1246, pMax = 0.1994, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 0.85, shape = "around", radius = 1, burn = {ticks = 3, tickMs = 1000, share = 0.05}, fx = "fire_ring",
		nsfx = "nsf_templar_censer", awake = "RINGS"},
	["hallowedspear"] = {id = 420, slot = "A3", cooldown = 10000, name = "Hallowed Spear", pt = "Lança Consagrada",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1739, pMax = 0.2782, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 0.99, shape = "line", range = 4, length = 4, fx = "holy_smite", shot = "holy_spear",
		nsfx = "nsf_templar_spear_trail", nsshot = "nsf_templar_spear", awake = "LINE+MARK"},
	["dawnseal"] = {id = 421, slot = "A4", cooldown = 12000, name = "Dawn Seal", pt = "Selo da Aurora",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.025, pMax = 0.04, mMin = 0.4, mMax = 0.6, bMin = 10, bMax = 20,
		scale = 5.5, shape = "delayed", range = 4, radius = 2, delayMs = 1000, warnFx = "holy_spiral", fx = "holy_smite",
		nswarn = "nsf_templar_seal_warn", nsfx = "nsf_templar_seal_blast", awake = "RINGS+MARK"},
	["emberdawnjudgment"] = {id = 422, slot = "A5", cooldown = 45000, name = "Ember Dawn Judgment", pt = "Juízo da Aurora de Brasa",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.3565, pMax = 0.5704, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "phased", range = 4, phases = {{atMs = 0, ring = 0, mult = 1.3}, {atMs = 700, radius = 3, mult = 1.0}},
		fx = "holy_smite", vfx = "dome_blast_holy", nsfx = "nsf_templar_dawn_pillar", awake = "RINGS+CDCUT"},
	["kindledfaith"] = {id = 423, slot = "aura", cooldown = 60000, name = "Aura of Kindled Faith", pt = "Aura da Fé Acesa",
		kind = "elemental", element = "holy", value = 0.03, radius = 4, durationMs = 60000, manaShare = 0.005, manaMs = 2000,
		nsfx = "nsf_templar_kindled_ring", buffDesc = "Holy damage +3% and 0.5% mana every 2 s to the party within 4 sqm."},
	["oathofthepyre"] = {id = 424, slot = "buff", cooldown = 45000, name = "Oath of the Pyre", pt = "Juramento da Pira",
		value = 0.25, durationMs = 15000, nsfx = "nsf_templar_pyre_oath",
		buffDesc = "The holy strike of every weapon hit deals 25% more."},
	["brandofpenance"] = {id = 425, slot = "debuff", cooldown = 20000, name = "Brand of Penance", pt = "Marca da Penitência",
		axis = "damageDealt", value = 0.12, radius = 2, durationMs = 8000, nsfx = "nsf_templar_penance_brand"},
	["prayerofdawn"] = {id = 426, slot = "heal", cooldown = 12000, name = "Prayer of Dawn", pt = "Prece da Aurora",
		radius = 3, healPct = 0.06, healLevel = 0.2, healMl = 3, nsfx = "nsf_templar_dawn_prayer", awake = "PULSE+SHIELD"},

	-- --------------------------------------------------------------------------------------------- Inquisitor 427-435
	["purgingbrand"] = {id = 427, slot = "A1", cooldown = 4000, name = "Purging Brand", pt = "Marca Purificadora",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.10, pMax = 0.16, mMin = 1.0, mMax = 1.5, bMin = 30, bMax = 60,
		scale = 0.1518, shape = "dot", range = 3, ticks = 5, tickMs = 400, fx = "holy_smite", hitFx = "CONST_ME_HOLYDAMAGE",
		nsfx = "nsf_templar_purge_brand", awake = "ECHO+MARK"},
	["wheelofjudgement"] = {id = 428, slot = "A2", cooldown = 8000, name = "Wheel of Judgement", pt = "Roda do Julgamento",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1345, pMax = 0.2152, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "line", range = 5, length = 5, fx = "holy_smite", shot = "holy_spear",
		nsfx = "nsf_templar_wheel_spark", nsshot = "nsf_templar_wheel", awake = "LINE+MARK"},
	["pillarsofwrath"] = {id = 429, slot = "A3", cooldown = 10000, name = "Pillars of Wrath", pt = "Pilares da Ira",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1591, pMax = 0.2546, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "cross", range = 4, arm = 2, diagonal = false, fx = "holy_smite", nsfx = "nsf_templar_wrath_pillar",
		awake = "RINGS+MARK"},
	["inquestfire"] = {id = 430, slot = "A4", cooldown = 12000, name = "Inquest Fire", pt = "Fogo da Inquisição",
		school = "templar", power = "melee", ctype = "fire", pMin = 0.2154, pMax = 0.3446, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "wave", range = 3, depth = 3, halfWidth = 2, fx = "fire_ring", nsfx = "nsf_templar_inquest_flame",
		awake = "LINE+SHIELD"},
	["lastrite"] = {id = 431, slot = "A5", cooldown = 45000, name = "Last Rite", pt = "Último Rito",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.3565, pMax = 0.5704, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 0.62, shape = "phased", range = 4, phases = {{atMs = 0, radius = 1, mult = 0.8}, {atMs = 700, radius = 3, mult = 0.7},
			{atMs = 1400, radius = 4, mult = 0.7}}, execute = {hp = 25, mult = 1.5}, fx = "holy_smite", vfx = "dome_blast_holy",
		nsfx = "nsf_templar_last_rite", awake = "RINGS+CDCUT"},
	["auraoffervor"] = {id = 432, slot = "aura", cooldown = 60000, name = "Aura of Fervor", pt = "Aura do Fervor",
		kind = "damageDealt", value = 0.03, radius = 4, durationMs = 60000, nsfx = "nsf_templar_fervor_ring",
		buffDesc = "Damage dealt +3% to the party within 4 sqm."},
	["righteousfury"] = {id = 433, slot = "buff", cooldown = 45000, name = "Righteous Fury", pt = "Fúria Justa",
		value = 0.10, durationMs = 12000, nsfx = "nsf_templar_fury_eyes",
		buffDesc = "Holy spell damage +10%."},
	["hereticsdoubt"] = {id = 434, slot = "debuff", cooldown = 20000, name = "Heretic's Doubt", pt = "Dúvida do Herege",
		axis = "damageDealt", value = 0.10, radius = 3, durationMs = 8000, slow = 0.15, nsfx = "nsf_templar_doubt_chains"},
	["purifyinglight"] = {id = 435, slot = "heal", cooldown = 15000, name = "Purifying Light", pt = "Luz Purificadora",
		radius = 3, healPct = 0.08, healLevel = 0.1, healMl = 2, cleanse = true, nsfx = "nsf_templar_purify_light",
		awake = "REFLECT+SHIELD"},

	-- ----------------------------------------------------------------------------------------------- Sentinel 436-444
	["aegisslam"] = {id = 436, slot = "A1", cooldown = 4000, name = "Aegis Slam", pt = "Golpe da Égide",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1443, pMax = 0.2309, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 0.6, shape = "single", range = 1, melee = true, stun = 500, fx = "holy_smite", nsfx = "nsf_templar_aegis_slam",
		awake = "ECHO+MARK"},
	["bastionring"] = {id = 437, slot = "A2", cooldown = 8000, name = "Bastion Ring", pt = "Anel do Bastião",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.10, pMax = 0.16, mMin = 1.0, mMax = 1.5, bMin = 30, bMax = 60,
		scale = 0.56, shape = "around", radius = 2, taunt = true, fx = "holy_smite", nsfx = "nsf_templar_bastion_ring",
		awake = "RINGS"},
	["guardianslance"] = {id = 438, slot = "A3", cooldown = 10000, name = "Guardian's Lance", pt = "Lança do Guardião",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1641, pMax = 0.2626, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "line", range = 3, length = 3, push = 1, fx = "holy_smite", shot = "holy_spear",
		nsfx = "nsf_templar_guardian_lance", awake = "LINE+MARK"},
	["sanctuaryquake"] = {id = 439, slot = "A4", cooldown = 12000, name = "Sanctuary Quake", pt = "Tremor do Santuário",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.1641, pMax = 0.2626, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 0.5, shape = "delayed", at = "self", radius = 3, delayMs = 800, repulse = 800, warnFx = "holy_spiral",
		fx = "holy_smite", nswarn = "nsf_templar_quake_warn", nsfx = "nsf_templar_quake_crack", awake = "RINGS+MARK"},
	["wallofdawn"] = {id = 440, slot = "A5", cooldown = 45000, name = "Wall of Dawn", pt = "Muralha da Aurora",
		school = "templar", power = "melee", ctype = "holy", pMin = 0.3565, pMax = 0.5704, mMin = 0.5, mMax = 0.8, bMin = 20, bMax = 40,
		scale = 1, shape = "phased", at = "self", wall = 7, phases = {{atMs = 0, ring = 0, mult = 0.67}, {atMs = 700, ring = 0, mult = 0.67},
			{atMs = 1400, ring = 0, mult = 0.66}}, fx = "holy_smite", vfx = "dome_blast_holy", nsfx = "nsf_templar_dawn_wall",
		awake = "RINGS+CDCUT"},
	["auraoftheunbroken"] = {id = 441, slot = "aura", cooldown = 60000, name = "Aura of the Unbroken", pt = "Aura dos Inquebrantáveis",
		kind = "damageTaken", value = 0.05, radius = 4, durationMs = 60000, nsfx = "nsf_templar_unbroken_ring",
		buffDesc = "Damage taken -5% for the party within 4 sqm (the strongest aura of its kind counts)."},
	["sentinelsoath"] = {id = 442, slot = "buff", cooldown = 45000, name = "Sentinel's Oath", pt = "Juramento da Sentinela",
		value = 0.15, durationMs = 12000, nsfx = "nsf_templar_oath_spikes",
		buffDesc = "15% of the melee damage taken is struck back as holy damage."},
	["judgmentchains"] = {id = 443, slot = "debuff", cooldown = 20000, name = "Judgment Chains", pt = "Correntes do Juízo",
		axis = "damageDealt", value = 0.10, radius = 2, durationMs = 8000, rootMs = 1500, nsfx = "nsf_templar_judgment_chains"},
	["guardiansembrace"] = {id = 444, slot = "heal", cooldown = 15000, name = "Guardian's Embrace", pt = "Abraço do Guardião",
		range = 5, healPct = 0.22, healLevel = 0.2, healMl = 4, nsfx = "nsf_templar_embrace_wings", awake = "PULSE+SHIELD"},
}
