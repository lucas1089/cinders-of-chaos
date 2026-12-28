-- new_spells_mystic_config.lua: the new spells of the Mystic line (O982 lot 3, docs/NOVAS_MAGIAS.md 8): Mystic 310-318, Elementalist
-- 319-327, Illusionist 328-336, in the slot order A1 A2 A3 A4 A5 aura buff debuff heal. Loaded by new_spells_config.lua (C.load).
-- Every row starts `["key"] = {id = N,` on one line (server/tools/new_spells.py reads them).
--
-- An attack is an attack kit spec of the magic school (it reads the level and the magic level, x the caster's weapon growth):
-- (level / 5 + magic level x mMin + bMin) x scale .. the max terms. Each is born of a reference spell of the line x k (the
-- reference's mMin .. bMax, its scale x k; a zone, a spiral and a meteor rain spread k over the hits one target takes):
--   310 Ember Darts     Kindling Spark x 1.00        319 Magma Spout     Pyre Torrent x 1.00 (3 pulses)   328 Mirror Needle   Phantom Needles x 1.00
--   311 Frost Lattice   Rime Bloom x 1.00            320 Hailstorm Spiral Rime Bloom x 1.10              329 Phantasm Swirl  Nightburst x 1.00
--   312 Static Orb      Arcane Ripple x 1.00         321 Thunder Cage    Forked Storm x 1.00 (3 pulses)   330 False Floor     Tear in the Weave x 0.80 (3 pulses)
--   313 Weave Rupture   Falling Pyre x 0.90          322 Elemental Conv. Tempest Fan x 1.00               331 Kaleidoscope Ray Mirror Shards x 1.00
--   314 Four Winds      Falling Pyre x 2.40 (4 waves) 323 Cataclysm Rain Glacial Doom x 2.00 (meteors)    332 Hall of Reflections Tear in the Weave x 2.20 (6 images)
-- The cast: data/spells/chaos/mystic/, elementalist/, illusionist/ (the kit's cast, or _mysticline.lua for the spells the kit has no
-- shape for: the element of the last spell, four elements in turn, a spiral, meteors). The effects of the auras, the buffs, the debuffs
-- and the cocoon: data/scripts/chaos/new_spells_mystic.lua. The art: client/tools/sprites/new_spell_fx/mystic.py (nsfx, nsshot,
-- nswarn); below client pair 121 the spell draws its fx / shot / warnFx.

if not (ChaosNewSpells and ChaosNewSpells.register) then
	dofile('data/scripts/chaos/new_spells_config.lua')
end

local ROWS = {
	-- -------------------------------------------------------------------------------------------- Mystic (310-318)
	["ember_darts"] = {id = 310, slot = "A1", cooldown = 4000, name = "Ember Darts", ctype = "fire", mMin = 0.2, mMax = 0.3,
		bMin = 7.5, bMax = 17, scale = 1, shape = "chain", jumps = 2, jumpRadius = 3, falloff = 0.75, range = 5,
		shot = "fire_bolt", fx = "fireball_hit", nsshot = "nsf_mystic_ember_dart", nsfx = "nsf_mystic_ember_hit"},
	["frost_lattice"] = {id = 311, slot = "A2", cooldown = 8000, name = "Frost Lattice", ctype = "ice", mMin = 2.5, mMax = 4.15,
		bMin = 23, bMax = 40, scale = 1.2, shape = "cross", arm = 2, diagonal = false, range = 5, shot = "ice_shard",
		fx = "ice_crystal", nsfx = "nsf_mystic_frost_lattice"},
	["static_orb"] = {id = 312, slot = "A3", cooldown = 10000, name = "Static Orb", ctype = "energy", mMin = 4, mMax = 7.6,
		bMin = 75, bMax = 48, scale = 1, shape = "wave", depth = 5, halfWidth = 1, range = 5, shot = "lightning_orb",
		fx = "lightning_hit", nsshot = "nsf_mystic_static_orb", nsfx = "nsf_mystic_static_arc"},
	-- the element of the caster's last Mystic line attack (fire, ice or energy; fire when none): _mysticline.lua ML.rupture
	["weave_rupture"] = {id = 313, slot = "A4", cooldown = 12000, name = "Weave Rupture", ctype = "fire", mMin = 6.6, mMax = 10.8,
		bMin = 145, bMax = 265, scale = 1.404, shape = "delayed", radius = 2, delayMs = 1200, range = 6, fx = "fire_nova",
		warnFx = "pyre_rune", nsfx = "nsf_mystic_blast_fire", nswarn = "nsf_mystic_rune_fire",
		elements = {fire = {fx = "fire_nova", warnFx = "pyre_rune", nsfx = "nsf_mystic_blast_fire", nswarn = "nsf_mystic_rune_fire"},
			ice = {fx = "frost_burst", warnFx = "frost_ripple", nsfx = "nsf_mystic_blast_ice", nswarn = "nsf_mystic_rune_ice"},
			energy = {fx = "lightning_hit", warnFx = "lf_bolt_a", nsfx = "nsf_mystic_blast_energy", nswarn = "nsf_mystic_rune_energy"}}},
	-- four waves round the caster (a plus of arm 4, three tiles wide), fire, ice, energy, earth one after another; each x 0.60 of
	-- Falling Pyre: a monster in the way takes the four, Falling Pyre x 2.40
	["four_winds"] = {id = 314, slot = "A5", cooldown = 45000, name = "Four Winds of the Weave", ctype = "energy", mMin = 6.6,
		mMax = 10.8, bMin = 145, bMax = 265, scale = 1.56, shape = "phased", at = "self", arm = 4,
		phases = {{atMs = 0, radius = 4, mult = 0.6}, {atMs = 500, radius = 4, mult = 0.6}, {atMs = 1000, radius = 4, mult = 0.6},
			{atMs = 1500, radius = 4, mult = 0.6}},
		waves = {{ctype = "fire", fx = "fire_nova", nsfx = "nsf_mystic_wind_fire"}, {ctype = "ice", fx = "frost_burst", nsfx = "nsf_mystic_wind_ice"},
			{ctype = "energy", fx = "lightning_hit", nsfx = "nsf_mystic_wind_energy"}, {ctype = "earth", fx = "poison_burst", nsfx = "nsf_mystic_wind_earth"}}},
	["arcane_resonance"] = {id = 315, slot = "aura", name = "Arcane Resonance", kind = "mana", value = 0.005, radius = 4,
		durationMs = 60000, everyMs = 2000, nsfx = "nsf_mystic_resonance",
		buffDesc = "Arcane Resonance: party members within 4 sqm regain 0.5% of their maximum mana every 2 seconds."},
	["arcane_surge"] = {id = 316, slot = "buff", name = "Arcane Surge", manaCut = 0.20, damage = 0.05, durationMs = 12000,
		nsfx = "nsf_mystic_surge", buffDesc = "Arcane Surge: your spells cost 20% less mana and deal 5% more damage."},
	["elemental_unravel"] = {id = 317, slot = "debuff", name = "Elemental Unravel", axis = "resistance", value = 8, radius = 2,
		durationMs = 8000, icon = "curse", nsfx = "nsf_mystic_unravel", fx = "CONST_ME_MAGIC_BLUE"},
	["weave_mend"] = {id = 318, slot = "heal", name = "Weave Mend", level = 0.2, mlMin = 1.2, mlMax = 1.8, baseMin = 10, baseMax = 20,
		mana = 0.03, nsfx = "nsf_mystic_mend"},

	-- -------------------------------------------------------------------------------------- Elementalist (319-327)
	-- a zone of radius 1 at the target, 3 pulses a second apart: each Pyre Torrent / 3
	["magma_spout"] = {id = 319, slot = "A1", cooldown = 4000, name = "Magma Spout", ctype = "fire", mMin = 2.8, mMax = 4.4,
		bMin = 16, bMax = 28, scale = 0.3334, shape = "zone", radius = 1, pulses = 3, pulseMs = 1000, range = 5, shot = "fire_bolt",
		fx = "fire_nova", nsfx = "nsf_mystic_magma"},
	-- a spiral of hail out to radius 3 in a second: every tile of the disc once, inside out (_mysticline.lua ML.spiral), Rime Bloom x 1.10
	["hailstorm_spiral"] = {id = 320, slot = "A2", cooldown = 8000, name = "Hailstorm Spiral", ctype = "ice", mMin = 2.5,
		mMax = 4.15, bMin = 23, bMax = 40, scale = 1.32, shape = "rain", radius = 3, drops = 10, dropMs = 100, range = 5,
		shot = "ice_shard", fx = "ice_crystal", nsfx = "nsf_mystic_hail"},
	["thunder_cage"] = {id = 321, slot = "A3", cooldown = 10000, name = "Thunder Cage", ctype = "energy", mMin = 2.85, mMax = 4.85,
		bMin = 28, bMax = 55, scale = 0.4, shape = "zone", radius = 2, pulses = 3, pulseMs = 1000, range = 5, shot = "lightning_orb",
		fx = "lightning_hit", nsfx = "nsf_mystic_cage_bolt"},
	-- three bolts (fire, ice, energy) meet on the target: one fire burst of radius 2
	["elemental_convergence"] = {id = 322, slot = "A4", cooldown = 12000, name = "Elemental Convergence", ctype = "fire",
		mMin = 4.5, mMax = 7.6, bMin = 20, bMax = 48, scale = 1, shape = "circle", radius = 2, range = 6, shot = "fire_bolt",
		fx = "fire_nova", nsshot = "nsf_mystic_conv_fire", nsfx = "nsf_mystic_convergence",
		bolts = {{shot = "ice_shard", nsshot = "nsf_mystic_conv_ice"}, {shot = "lightning_orb", nsshot = "nsf_mystic_conv_energy"}}},
	-- 10 meteors in 3 s on the disc of radius 4 round the target, the first on the target; each warned 600 ms before, a blast of
	-- radius 1 x 0.5 of Glacial Doom x 2.00 (a monster that stands still takes about two)
	["cataclysm_rain"] = {id = 323, slot = "A5", cooldown = 45000, name = "Cataclysm Rain", ctype = "fire", mMin = 3.5,
		mMax = 6.5, bMin = 80, bMax = 160, scale = 5.7, shape = "rain", radius = 4, drops = 10, dropMs = 266, range = 6,
		blast = 1, warnMs = 600, shot = "fireball", fx = "fire_nova", warnFx = "pyre_rune", nsshot = "nsf_mystic_meteor_shot",
		nsfx = "nsf_mystic_meteor", nswarn = "nsf_mystic_meteor_warn"},
	["elemental_attunement"] = {id = 324, slot = "aura", name = "Elemental Attunement", kind = "elemental", value = 0.03, radius = 4,
		durationMs = 60000, elements = {"fire", "ice", "energy", "earth"}, nsfx = "nsf_mystic_attunement",
		buffDesc = "Elemental Attunement: party members within 4 sqm deal 3% more fire, ice, energy and earth damage."},
	["overflow"] = {id = 325, slot = "buff", name = "Overflow", beyondFirst = 0.12, durationMs = 10000, nsfx = "nsf_mystic_overflow",
		buffDesc = "Overflow: your spells deal 12% more damage to every target after the first they hit."},
	["brittle_frost"] = {id = 326, slot = "debuff", name = "Brittle Frost", axis = "slow", value = 0.40, radius = 2,
		durationMs = 6000, icon = "slow", nsfx = "nsf_mystic_brittle", fx = "ice_crystal"},
	-- a heal over 4 s (4 ticks) and a shield that takes 5% of the maximum health for 6 s
	["cinder_cocoon"] = {id = 327, slot = "heal", name = "Cinder Cocoon", level = 0.1, mlMin = 0.6, mlMax = 0.9, baseMin = 6,
		baseMax = 12, ticks = 4, tickMs = 1000, shield = 0.05, shieldMs = 6000, nsfx = "nsf_mystic_cocoon"},

	-- --------------------------------------------------------------------------------------- Illusionist (328-336)
	-- a copy of the needle repeats 50% of it on the monster nearest the target (within 3 sqm)
	["mirror_needle"] = {id = 328, slot = "A1", cooldown = 4000, name = "Mirror Needle", ctype = "energy", mMin = 12.508,
		mMax = 20.013, bMin = 20, bMax = 40, scale = 0.44, shape = "single", range = 5, copy = 0.5, copyRange = 3, shot = "arcane_orb",
		fx = "lightning_hit", nsshot = "nsf_mystic_glass_needle", nsfx = "nsf_mystic_needle_hit"},
	["phantasm_swirl"] = {id = 329, slot = "A2", cooldown = 8000, name = "Phantasm Swirl", ctype = "energy", mMin = 5.2,
		mMax = 10.4, bMin = 130, bMax = 235, scale = 1.19, shape = "around", radius = 2, fx = "lightning_hit",
		nsfx = "nsf_mystic_swirl"},
	-- a 3 x 3 floor for 3 s: 3 pulses of Tear in the Weave x 0.80 / 3; a monster on it at the cast is slowed 30% for 3 s
	["false_floor"] = {id = 330, slot = "A3", cooldown = 10000, name = "False Floor", ctype = "death", mMin = 3.35, mMax = 6.0,
		bMin = 72, bMax = 132, scale = 0.7467, shape = "zone", radius = 1, pulses = 3, pulseMs = 1000, range = 5, slow = 0.30,
		slowMs = 3000, fx = "shadow_eruption", nsfx = "nsf_mystic_false_floor"},
	["kaleidoscope_ray"] = {id = 331, slot = "A4", cooldown = 12000, name = "Kaleidoscope Ray", ctype = "energy",
		mMin = 12.508, mMax = 20.013, bMin = 20, bMax = 40, scale = 1, shape = "bend", length = 6, range = 6, fx = "lightning_hit",
		nsfx = "nsf_mystic_kaleido"},
	-- six images round the target strike radius 1 one after another: each Tear in the Weave x 2.20 / 6
	["hall_of_reflections"] = {id = 332, slot = "A5", cooldown = 45000, name = "Hall of Endless Reflections", ctype = "energy",
		mMin = 3.35, mMax = 6.0, bMin = 72, bMax = 132, scale = 2.8, shape = "phased", range = 6,
		phases = {{atMs = 0, radius = 1, mult = 0.3667}, {atMs = 300, radius = 1, mult = 0.3667}, {atMs = 600, radius = 1, mult = 0.3667},
			{atMs = 900, radius = 1, mult = 0.3667}, {atMs = 1200, radius = 1, mult = 0.3667}, {atMs = 1500, radius = 1, mult = 0.3667}},
		fx = "lightning_hit", nsfx = "nsf_mystic_reflection"},
	["lucid_haven"] = {id = 333, slot = "aura", name = "Lucid Haven", kind = "healingTaken", value = 0.06, radius = 4,
		durationMs = 60000, nsfx = "nsf_mystic_haven",
		buffDesc = "Lucid Haven: party members within 4 sqm receive 6% more healing."},
	["muses_grace"] = {id = 334, slot = "buff", name = "Muse's Grace", damage = 0.04, radius = 4, durationMs = 12000,
		nsfx = "nsf_mystic_muse",
		buffDesc = "Muse's Grace: you deal 4% more damage (Inspiring Illusion's bonus is the larger: the two do not add up)."},
	["mind_fog"] = {id = 335, slot = "debuff", name = "Mind Fog", axis = "damageDealt", value = 0.12, radius = 2, durationMs = 6000,
		confuseMs = 2000, icon = "confuse", nsfx = "nsf_mystic_fog", fx = "shadow_eruption"},
	-- the 3 most hurt of the caster and the party members within 6 sqm; Weaver's Grace on the others (healing_rules.lua)
	["prismatic_renewal"] = {id = 336, slot = "heal", name = "Prismatic Renewal", range = 6, targets = 3, level = 0.3, mlMin = 8,
		mlMax = 12, baseMin = 30, baseMax = 60, nsfx = "nsf_mystic_prism_heal"},
}

-- every attack is of the magic school: the power term is the magic level (no weapon skill), as the line's own spells
for _, row in pairs(ROWS) do
	if row.slot:sub(1, 1) == "A" then
		row.school, row.power, row.pMin, row.pMax = "magic", "magic", 0, 0
	end
end
ChaosNewSpells.register(ROWS)
