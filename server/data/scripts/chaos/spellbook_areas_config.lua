-- spellbook_areas_config.lua: the area the Spellbook shows for the Chaos attack spells that hit more than their target
-- but whose script has no createCombatArea (a scripted pack hit: enemiesAround, a jump chain, a trap burst). Without a
-- row here the window said "Single target" and drew one tile (owner report 2026-10-24, Shuriken Tempest).
--
-- One row per spell name: shape circle (round, centred on the target), around (round, centred on you), wave (rows in
-- front of you, `depth` deep, up to `halfWidth` tiles each side) or line (`length` tiles in front of you); radius for
-- the round shapes. The attack kit's spells (attack_kit_config.lua) are not listed: the Spellbook reads their shape,
-- radius, length, depth and halfWidth from there. The radius is the one the spell script's description states;
-- tests/spellbook_areas_test.lua checks that every Chaos attack spell the rotation model counts as a pack hit has an area.
ChaosSpellbookAreas = {
	["Forked Storm"] = {shape = "circle", radius = 3},        -- jumps to up to 3 more monsters within 3 sqm
	["Blade Flurry"] = {shape = "around", radius = 1},        -- every monster in the 3x3 around you
	["Fan of Knives"] = {shape = "around", radius = 4},       -- the target and the nearest 5 within 4 sqm of you
	["Shuriken Barrage"] = {shape = "circle", radius = 3},    -- the target and 4 more within 3 sqm of it
	["Shuriken Tempest"] = {shape = "circle", radius = 4},    -- the target and 8 more within 4 sqm of it
	["Iaido Sweep"] = {shape = "wave", depth = 2, halfWidth = 1}, -- the 3 x 2 tiles in front of you
	["Grave Nova"] = {shape = "around", radius = 3},          -- every enemy within 3 sqm of you
	["Bone Shrapnel"] = {shape = "circle", radius = 1},       -- the target and every monster next to it
	["Corpse Explosion"] = {shape = "circle", radius = 3},    -- corpses within 3 sqm of the target burst
	["Bone Offering"] = {shape = "circle", radius = 2},       -- every enemy within 2 sqm of the skeleton
	["Palm Shockwave"] = {shape = "circle", radius = 2},      -- every monster within 2 sqm of the target
	["Shadow Ricochet"] = {shape = "circle", radius = 3},     -- jumps within 3 sqm of the last one hit
	["Iron Chain"] = {shape = "circle", radius = 2},          -- links within 2 sqm of the last one hit
	["Sanctified Ground"] = {shape = "around", radius = 2},   -- everything within 2 sqm of you
	["Shield Wave"] = {shape = "wave", depth = 3, halfWidth = 1}, -- the 3 x 3 tiles in front of you
	["Snare Trap"] = {shape = "circle", radius = 2},          -- the burst within 2 sqm of the trap
	["Seeker Mine"] = {shape = "circle", radius = 2},         -- the burst within 2 sqm of the mine
	["Pack Howl"] = {shape = "circle", radius = 2},           -- every monster within 2 sqm of the target (O332, Chaos.classes.companion.spells.howl)
	["Rending Pounce"] = {shape = "circle", radius = 1},      -- every monster within 1 sqm of the target (O332, spells.pounce)
	-- Ranger line (O982): the new spells of new_spells_ranger_config.lua that hit more than their target
	["Split Arrow"] = {shape = "circle", radius = 2},         -- two splinters fly on behind the target
	["Dawn Ricochet"] = {shape = "circle", radius = 3},       -- jumps to 2 more within 3 sqm of the last one hit
	["Sunflare Trap"] = {shape = "circle", radius = 2},       -- the burst within 2 sqm of the trap
	["Lance of Morning"] = {shape = "line", length = 7},      -- 7 tiles in front of you
	["Dawnfall Barrage"] = {shape = "circle", radius = 3},    -- 12 arrows fall within 3 sqm of the target
	["Bolt Through"] = {shape = "line", length = 4},          -- 4 tiles in front of you
	["Crossfire"] = {shape = "circle", radius = 1},           -- a cross of arm 1 on the target
	["Execution Bolt"] = {shape = "circle", radius = 1},      -- the target, then the ring round it
	["Wolf Lunge"] = {shape = "circle", radius = 1},          -- every monster within 1 sqm of the target
	["Thorned Net"] = {shape = "circle", radius = 1},         -- the 3x3 net on the target, 4 pulses
	["Alpha's Call"] = {shape = "wave", depth = 3, halfWidth = 1}, -- a 3 x 3 cone ahead of each wolf
	["Hawk Dive"] = {shape = "circle", radius = 3},           -- jumps to 3 more within 3 sqm of the last one hit
	["Wild Hunt"] = {shape = "line", length = 8}              -- six spirit wolves run 8 tiles in front of you
}
