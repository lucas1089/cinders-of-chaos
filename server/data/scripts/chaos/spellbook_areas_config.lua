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
	-- Monk line (O982, new_spells_monk_config.lua: the new shapes the Spellbook draws as the nearest of the four)
	["Rising Dragon Kick"] = {shape = "line", length = 2},    -- the target and the one behind it
	["Mist Ring"] = {shape = "around", radius = 3},           -- rings 1 to 3 round you
	["Ascending Ash Lotus"] = {shape = "around", radius = 3}, -- three pulses within 3 sqm of you
	["Vanishing Kick"] = {shape = "line", length = 3},        -- the leap and the line behind the target
	["Dark Meridian"] = {shape = "circle", radius = 1},       -- the burst on the mark and next to it
	["Eclipse Fists"] = {shape = "wave", depth = 2, halfWidth = 1}, -- the cone of 2 in front of you
	["Void Palm"] = {shape = "circle", radius = 1},           -- the implosion on the target and next to it
	["Chi Wave"] = {shape = "wave", depth = 3, halfWidth = 1}, -- the 3 x 3 tiles in front of you
	["Mountain Stomp"] = {shape = "around", radius = 2},      -- everything within 2 sqm of you
	["Five Element Chain"] = {shape = "circle", radius = 3},  -- links within 3 sqm of the last one hit
	["Gate of the Iron Heaven"] = {shape = "around", radius = 3}, -- three pulses within 3 sqm of you
	-- Mystic line (O982): shapes of new_spells_mystic_config.lua as the Spellbook draws them
	["Ember Darts"] = {shape = "circle", radius = 3},         -- the target, then 2 jumps within 3 sqm
	["Frost Lattice"] = {shape = "circle", radius = 2},       -- a cross of arm 2 on the target
	["Static Orb"] = {shape = "wave", depth = 5, halfWidth = 1}, -- 5 tiles toward the target, 3 wide
	["Weave Rupture"] = {shape = "circle", radius = 2},       -- the blast of radius 2 on the target's tile
	["Four Winds of the Weave"] = {shape = "around", radius = 4}, -- four waves round you, arm 4
	["Magma Spout"] = {shape = "circle", radius = 1},         -- the 3 x 3 round the target, 3 pulses
	["Hailstorm Spiral"] = {shape = "circle", radius = 3},    -- a spiral of hail out to radius 3
	["Thunder Cage"] = {shape = "circle", radius = 2},        -- the cage of radius 2, 3 pulses
	["Elemental Convergence"] = {shape = "circle", radius = 2}, -- the burst of radius 2 on the target
	["Cataclysm Rain"] = {shape = "circle", radius = 4},      -- meteors on the disc of radius 4
	["Phantasm Swirl"] = {shape = "around", radius = 2},      -- every enemy within 2 sqm of you
	["False Floor"] = {shape = "circle", radius = 1},         -- the 3 x 3 under the target, 3 pulses
	["Kaleidoscope Ray"] = {shape = "line", length = 6},      -- a ray of 6 tiles that bends to the target
	["Hall of Endless Reflections"] = {shape = "circle", radius = 2}, -- six images round the target, radius 1 each
	-- Necromancer line (O982): the new spells of new_spells_necromancer_config.lua that hit more than their target
	["Bone Chain"] = {shape = "circle", radius = 3},          -- jumps to 2 more within 3 sqm of the last one hit
	["Plague Pit"] = {shape = "circle", radius = 1},          -- the 3x3 pit on the target, 4 pulses
	["Soul Lance"] = {shape = "line", length = 6},            -- 6 tiles in front of you
	["Requiem of the Hollow"] = {shape = "around", radius = 4}, -- every enemy within 4 sqm of you, 3 phases
	["Soul Tether"] = {shape = "circle", radius = 3},         -- the target and 2 more within 3 sqm
	["Withering Field"] = {shape = "circle", radius = 1},     -- the 3x3 field on the target, 4 pulses
	["Phylactery Burst"] = {shape = "circle", radius = 2},    -- the burst within 2 sqm of the target after 1.5 s
	["Eternal Winter of the Grave"] = {shape = "around", radius = 4}, -- every enemy within 4 sqm of you, 6 pulses
	["Ossuary Wall"] = {shape = "line", length = 5},          -- 5 tiles in front of you
	["Marrow Quake"] = {shape = "around", radius = 2},        -- every enemy within 2 sqm of the golem, or of you without one
	["Legion March"] = {shape = "line", length = 6},          -- 6 tiles in front of you
	["Throne of Bones"] = {shape = "around", radius = 3},     -- every enemy within 3 sqm of you, 3 ruptures
	-- Thief line (O982): the new spells of the Thief, Ninja and Samurai (new_spells_thief_config.lua)
	["Backstab Rush"] = {shape = "line", length = 3},           -- a cut of 3 sqm to the target, every monster on the way; the caster stays
	["Caltrop Scatter"] = {shape = "circle", radius = 1},       -- the 3 x 3 zone on the target, 5 pulses
	["Shadow Cut Cross"] = {shape = "around", radius = 2},      -- a cross of arm 2 round you
	["Thousand Cuts"] = {shape = "circle", radius = 4},         -- jumps between up to 6 monsters within 4 sqm
	["Kunai Fan"] = {shape = "wave", depth = 3, halfWidth = 1}, -- the 3 x 3 tiles in front of you
	["Smoke Serpent"] = {shape = "line", length = 5},           -- a zigzag of 5 tiles towards the target
	["Moonless Drop"] = {shape = "circle", radius = 1},         -- the fall within 1 sqm of the target
	["Crescent Moon Wave"] = {shape = "wave", depth = 2, halfWidth = 1}, -- the 3 x 2 tiles in front of you
	["Wind Path Blade"] = {shape = "line", length = 4},         -- dashes 4 sqm, every monster on the way
	["Falling Petal Counter"] = {shape = "around", radius = 1}, -- every monster next to you, once or twice
	["Final Bow"] = {shape = "line", length = 4},               -- the target and a line of 3 behind it
	-- Templar line (O982): the new spells' area and element (ctype: client/tools/gen_spell_data.py reads it)
	["Gleaming Strike"] = {shape = "single", ctype = "holy"},          -- one target
	["Censer Flare"] = {shape = "around", radius = 1, ctype = "fire"}, -- every enemy next to you
	["Hallowed Spear"] = {shape = "line", length = 4, ctype = "holy"}, -- 4 tiles toward the target
	["Dawn Seal"] = {shape = "circle", radius = 2, ctype = "holy"},    -- the seal of radius 2 under the target, 1 s later
	["Ember Dawn Judgment"] = {shape = "circle", radius = 3, ctype = "holy"}, -- the column on the target, then radius 3
	["Purging Brand"] = {shape = "single", ctype = "holy"},            -- one target, 5 ticks
	["Wheel of Judgement"] = {shape = "line", length = 5, ctype = "holy"}, -- 5 tiles toward the target
	["Pillars of Wrath"] = {shape = "circle", radius = 2, ctype = "holy"}, -- a cross of arm 2 round the target
	["Inquest Fire"] = {shape = "wave", depth = 3, halfWidth = 2, ctype = "fire"}, -- the cone 3 deep, 5 wide in front of you
	["Last Rite"] = {shape = "circle", radius = 4, ctype = "holy"},    -- three rings round the target, up to radius 4
	["Aegis Slam"] = {shape = "single", ctype = "holy"},               -- the enemy next to you
	["Bastion Ring"] = {shape = "around", radius = 2, ctype = "holy"}, -- every enemy within 2 sqm of you
	["Guardian's Lance"] = {shape = "line", length = 3, ctype = "holy"}, -- 3 tiles toward the target
	["Sanctuary Quake"] = {shape = "around", radius = 3, ctype = "holy"}, -- every enemy within 3 sqm of you, twice
	["Wall of Dawn"] = {shape = "wave", depth = 1, halfWidth = 3, ctype = "holy"}, -- the wall of 7 tiles in front of you
	-- Warrior line (O982): the new shape spells of new_spells_warrior_config.lua
	["Shieldwall Charge"] = {shape = "line", length = 3},     -- the 3 tiles you charge through
	["Siege Ram"] = {shape = "wave", depth = 3, halfWidth = 1}, -- the 3 x 3 tiles in front of you
	["Warbrand Cleave"] = {shape = "circle", radius = 2},     -- a cross of arm 2 and its diagonals round the target
	["Fall of the Iron Keep"] = {shape = "around", radius = 3}, -- three rings round you, out to 3 sqm
	["Rampart Shove"] = {shape = "wave", depth = 2, halfWidth = 1}, -- the 3 x 2 tiles in front of you
	["Quake Stride"] = {shape = "around", radius = 1},        -- the 3x3 round you, three pulses
	["Colossus Rebound"] = {shape = "circle", radius = 3},    -- jumps within 3 sqm of the last one hit
	["Unbreakable Siege"] = {shape = "around", radius = 3},   -- rings closing in from 3 sqm round you
	["Frenzied Whirl"] = {shape = "around", radius = 1},      -- the 3x3 round you, twice
	["Blood Arc"] = {shape = "wave", depth = 3, halfWidth = 1}, -- the 3 x 3 tiles in front of you
	["Ravager Leap"] = {shape = "circle", radius = 2},        -- every monster within 2 sqm of where you land
	["Red Maelstrom"] = {shape = "around", radius = 1},       -- the 3x3 round you as you move
	["Last Rampage"] = {shape = "around", radius = 3},        -- rings round you, out to 3 sqm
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
