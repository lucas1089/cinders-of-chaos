-- spell_factor_config.lua: the class factor on spell damage (owner 2026-10-20, after the cooldown ladder: "apply your
-- retune proposals"; server/data/spells/README.md "Class spell factor"). Pure data. Rules: spell_factor_core.lua (tested
-- by server/tests/spell_factor_test.lua); applied in passivetree_effects.lua (the ChaosPassiveDealt event) to the damage a
-- player deals with origin ORIGIN_SPELL; server/tools/rotation_sim.py reads this table too, so its numbers match.
--
-- The cooldown ladder (2026-10-20) cut the long cooldowns of the big area spells; the classes built on them gained most
-- (rotation_sim.py: the Templar line +41 to +76% at levels 300-1000, the Elementalist, Illusionist and Necromancer line
-- +21 to +59%, the Shadowfist +44% at 1000) and the Beastmaster lost 22% at 300. One factor per class keeps the ladder's
-- order (it ranks a class's spells by damage per cast). A class not listed keeps 1.
--
-- Retuned 2026-10-23 with the attack kit (every class has 10 attack spells: server/data/spells/README.md "Attack spell
-- parity"). The 37 new spells move every class's cooldown ladder (a class with more spells has more rungs, so its old
-- spells wait longer), and the kit adds damage of its own. The factors below put the best-set score of each class back
-- to its value before the kit at levels 300, 600 and 1000 (within 4% except where the README table says otherwise). The
-- Warrior, Juggernaut, Berserker, Iron Sage and Beastmaster came out within 3% of 1 on the first pass (O136 gave them a curve).
-- The Thief line was left out then: its blade and shuriken strikes are weapon hits, which the event never touches. C2
-- (2026-10-24) lists it: ChaosSpell.weaponStrike (spells/chaos/_common.lua) multiplies a spell's strike by the same curve
-- (ChaosSpellFactor.forVocation) before it is dealt; auto attacks (ORIGIN_MELEE / ORIGIN_RANGED outside a spell) stay unscaled.

-- Shorter cooldowns for the strongest spells (O176, 2026-10-24; owner: "lower the cooldown of the strongest spells, to
-- raise the DPS of every class"; server/data/spells/README.md "Shorter cooldowns for the strongest spells (O176)"). The
-- ladder is now 2, 4, 6, 7 ... 13 s. Every curve below was refit with server/tools/rotation_sim.py: new factor = old factor
-- x the median gain of all classes / the class's own raw gain, at each knot (3% tolerance). Result: every class gains the
-- same, about +1% at level 100 and about +19% from level 300. The Mystic (level 1) and the Elementalist (level 5) got
-- curve knots, and the end values (byVocation, level 1000) follow.

-- Retuned again in O254 (the seven weak supports became attack spells: server/data/spells/README.md "Support to attack
-- (O254)"). Every class has 11 attack spells now and a new high-level spell moved the best sets (Ranger +13%, Iron Sage
-- +22%, Monk +5%, Lich +19% at 5 targets, ...). Each knot from level 150 up whose best-set score (1 target + 0.25 x pack,
-- rotation_sim.py) moved by more than 2% against the commit before was multiplied by before / after, twice, until none
-- was left out of the 2%. Knots below 150 are untouched (no converted spell is below level 190).

-- Level curve (O136, 2026-10-23; owner: "balanceie o jogo ..."; server/data/spells/README.md "Combat pass (O136)"). One factor
-- per class could not hold the levels 30-200 and 300-1000 together: the parity pass left dips of -16 to -43% at levels 30-100
-- (Necromancer, Bone Lord, Monk, Beastmaster, Templar, Inquisitor, Sentinel) and spikes of +27 to +42% at 200 (Illusionist,
-- Ranger, Deadeye). `byLevel[voc]` is a list of {level, factor} points: the factor is flat below the first point, linear
-- between points and the last point's value above it (spell_factor_core.lua F.forVocation). The points are fitted with
-- server/tools/rotation_sim.py to put each class's best-set score back to its value before the attack kit (commit 5cd77f1f)
-- at the point's level. `byVocation` holds the factor above the last point (level 1000 and up) and is the whole factor of a
-- class without a curve; tests/spell_factor_test.lua checks that the two agree.

ChaosSpellFactorConfig = {
	-- server vocation id -> factor on the damage of the class's spells at the end of its curve (docs/CLASSES.md vocation ids)
	byVocation = {
		[1] = 0.99,   -- Mystic
		[3] = 0.692,   -- Ranger
		[4] = 0.99,   -- Warrior
		[5] = 0.665,   -- Elementalist
		[7] = 0.642,   -- Deadeye
		[8] = 1.05,   -- Juggernaut
		[10] = 0.734,   -- Illusionist
		[11] = 0.762,   -- Thief (C2, 2026-10-24: weapon strikes too, ChaosSpell.weaponStrike)
		[12] = 0.841,   -- Ninja (O982: the end of its refitted curve)
		[13] = 0.83,    -- Samurai (O982: the end of its refitted curve)
		[14] = 0.99,   -- Berserker
		[15] = 1.079,   -- Beastmaster
		[17] = 0.786,   -- Monk
		[18] = 0.781,   -- Shadowfist
		[19] = 0.896,   -- Iron Sage
		[20] = 0.67,   -- Necromancer
		[21] = 0.76,   -- Lich
		[22] = 0.656,   -- Bone Lord
		[23] = 0.589,   -- Templar
		[24] = 0.732,   -- Inquisitor
		[25] = 0.598,   -- Sentinel
	},
	-- server vocation id -> {level, factor} points (see above)
	byLevel = {
		[1] = {{15, 1}, {30, 1}, {40, 1}, {60, 1.02}, {70, 1.02}, {80, 1.007}, {90, 1.011}, {100, 0.968}, {120, 0.99}, {140, 0.979}, {150, 1.015}, {180, 0.983}, {200, 1.012}, {230, 0.982}, {260, 1}, {290, 1.019}, {300, 1.038}, {450, 1.023}, {600, 0.951}, {1000, 0.99}},  -- Mystic
		[3] = {{15, 1}, {30, 1}, {40, 1}, {60, 0.99}, {70, 0.99}, {80, 0.99}, {90, 1}, {100, 1}, {120, 0.97}, {150, 0.91}, {160, 0.485}, {180, 0.443}, {200, 0.44}, {215, 0.444}, {230, 0.413}, {260, 0.416}, {300, 0.735}, {450, 0.736}, {600, 0.724}, {1000, 0.692}},  -- Ranger
		[4] = {{15, 0.944}, {30, 0.971}, {40, 0.971}, {60, 0.991}, {70, 1.039}, {80, 1.043}, {85, 1.045}, {90, 1.082}, {100, 1.055}, {120, 1.08}, {150, 0.973}, {180, 0.973}, {200, 0.991}, {215, 1.009}, {230, 0.925}, {260, 0.968}, {290, 1.053}, {300, 1.01}, {450, 0.97}, {600, 0.98}, {1000, 0.99}},  -- Warrior
		[5] = {{15, 0.7}, {30, 0.633}, {40, 0.705}, {60, 0.67}, {70, 0.669}, {80, 0.669}, {90, 0.678}, {100, 0.659}, {120, 0.65}, {140, 0.634}, {150, 0.603}, {180, 0.591}, {200, 0.506}, {215, 0.515}, {230, 0.57}, {260, 0.571}, {290, 0.564}, {300, 0.57}, {400, 0.601}, {450, 0.613}, {600, 0.622}, {1000, 0.665}},  -- Elementalist
		[7] = {{15, 1}, {30, 1}, {40, 1}, {60, 0.99}, {70, 0.99}, {80, 0.99}, {90, 1}, {100, 1}, {120, 0.972}, {150, 0.916}, {160, 0.469}, {180, 0.43}, {200, 0.411}, {215, 0.429}, {230, 0.411}, {260, 0.417}, {270, 0.43}, {280, 0.563}, {300, 0.628}, {450, 0.69}, {600, 0.689}, {1000, 0.642}},  -- Deadeye
		[8] = {{15, 0.944}, {30, 0.971}, {40, 0.971}, {60, 0.991}, {70, 1.039}, {80, 1.043}, {85, 1.045}, {90, 1.082}, {100, 1.055}, {120, 1.08}, {150, 0.973}, {180, 0.981}, {200, 0.998}, {215, 1.026}, {230, 0.895}, {260, 0.926}, {290, 1.012}, {300, 0.99}, {450, 0.97}, {600, 1.06}, {1000, 1.05}},  -- Juggernaut
		[10] = {{15, 0.7}, {30, 0.7}, {40, 0.7}, {60, 0.72}, {70, 0.72}, {80, 0.72}, {90, 0.73}, {100, 0.71}, {105, 0.71}, {110, 0.65}, {120, 0.65}, {150, 0.6}, {180, 0.534}, {200, 0.534}, {215, 0.526}, {230, 0.556}, {245, 0.625}, {260, 0.625}, {280, 0.64}, {300, 0.71}, {450, 0.72}, {600, 0.749}, {1000, 0.734}},  -- Illusionist
		[11] = {{15, 0.884}, {30, 0.917}, {40, 0.864}, {60, 0.876}, {70, 0.874}, {80, 0.843}, {90, 0.85}, {100, 0.74}, {120, 0.76}, {150, 0.722}, {180, 0.713}, {200, 0.72}, {230, 0.757}, {260, 0.765}, {300, 0.796}, {450, 0.77}, {600, 0.762}, {1000, 0.762}},  -- Thief
		[12] = {{15, 0.884}, {30, 0.917}, {40, 0.837}, {60, 0.848}, {70, 0.846}, {80, 0.835}, {90, 0.849}, {100, 0.759}, {120, 0.766}, {150, 0.573}, {180, 0.618}, {200, 0.609}, {215, 0.689}, {230, 0.674}, {260, 0.631}, {270, 0.66}, {300, 0.661}, {350, 0.662}, {360, 0.864}, {450, 0.852}, {600, 0.871}, {1000, 0.841}},  -- Ninja
		[13] = {{15, 0.884}, {30, 0.917}, {40, 0.864}, {60, 0.876}, {70, 0.874}, {80, 0.862}, {90, 0.877}, {100, 0.729}, {120, 0.779}, {150, 0.819}, {180, 0.846}, {190, 0.895}, {200, 0.808}, {230, 0.8}, {260, 0.73}, {300, 0.77}, {450, 0.87}, {600, 0.88}, {1000, 0.83}},  -- Samurai
		[14] = {{15, 0.944}, {30, 0.971}, {40, 0.971}, {60, 0.991}, {70, 1.039}, {80, 1.043}, {85, 1.045}, {90, 1.082}, {100, 1.105}, {120, 1.119}, {150, 1.002}, {180, 1.01}, {190, 0.941}, {200, 0.94}, {215, 0.979}, {230, 0.958}, {245, 1.006}, {260, 0.955}, {300, 1.09}, {360, 1.01}, {380, 1.002}, {450, 1.008}, {600, 1.013}, {1000, 0.99}},  -- Berserker
		[15] = {{15, 1.25}, {30, 1.25}, {40, 1.25}, {60, 1.28}, {70, 1.28}, {80, 1.28}, {90, 1.3}, {100, 1.27}, {120, 1.3}, {150, 1.078}, {160, 0.905}, {180, 0.822}, {200, 0.84}, {215, 0.849}, {230, 0.8}, {260, 0.81}, {300, 0.85}, {380, 0.91}, {400, 1}, {450, 1.05}, {600, 1.05}, {1000, 1.079}},  -- Beastmaster
		[17] = {{15, 1}, {25, 1.05}, {30, 1}, {40, 1}, {60, 0.979}, {70, 0.918}, {80, 0.918}, {90, 0.88}, {100, 0.854}, {120, 0.839}, {150, 0.857}, {180, 0.874}, {200, 0.764}, {215, 0.8}, {230, 0.781}, {260, 0.768}, {300, 0.794}, {450, 0.8}, {600, 0.803}, {1000, 0.786}},  -- Monk
		[18] = {{15, 0.7}, {25, 0.73}, {30, 0.7}, {40, 0.7}, {60, 0.675}, {70, 0.636}, {80, 0.636}, {90, 0.645}, {100, 0.689}, {120, 0.676}, {140, 0.676}, {150, 0.649}, {180, 0.659}, {200, 0.61}, {230, 0.62}, {260, 0.62}, {300, 0.65}, {450, 0.78}, {600, 0.778}, {1000, 0.781}},  -- Shadowfist
		[19] = {{15, 1}, {25, 1.05}, {30, 1}, {40, 1}, {60, 0.979}, {70, 0.918}, {80, 0.918}, {90, 0.88}, {100, 0.854}, {120, 0.874}, {150, 0.954}, {180, 0.961}, {200, 0.835}, {215, 0.871}, {230, 0.853}, {260, 0.87}, {300, 0.916}, {450, 0.913}, {600, 0.931}, {1000, 0.896}},  -- Iron Sage
		-- Necromancer line (O982): Grave Hand (12) and Bone Chain (35) join the early set, so the points up to 90 come down (were
		-- 1 / 0.899 / 0.78 / 0.771 / 0.733 / 0.695 from 40: x0.72 at 40 / 60, then back to x1 at 100;
		-- minion_model.py level 50 held in 0.70-1.15 of the median class)
		[20] = {{15, 0.8}, {30, 0.8}, {40, 0.72}, {60, 0.647}, {70, 0.616}, {80, 0.663}, {85, 0.656}, {90, 0.646}, {100, 0.678}, {105, 0.65}, {110, 0.623}, {120, 0.573}, {130, 0.582}, {140, 0.629}, {150, 0.628}, {180, 0.536}, {200, 0.544}, {230, 0.465}, {260, 0.483}, {300, 0.51}, {450, 0.56}, {600, 0.6}, {1000, 0.67}},  -- Necromancer
		[21] = {{15, 0.7}, {30, 0.7}, {40, 1.01}, {60, 1.03}, {70, 0.838}, {80, 0.828}, {90, 0.637}, {100, 0.729}, {105, 0.708}, {110, 0.645}, {120, 0.605}, {130, 0.648}, {140, 0.628}, {150, 0.638}, {180, 0.583}, {200, 0.592}, {215, 0.627}, {230, 0.609}, {260, 0.627}, {300, 0.682}, {450, 0.736}, {600, 0.783}, {1000, 0.76}},  -- Lich
		[22] = {{15, 0.7}, {30, 0.7}, {40, 0.88}, {60, 0.9}, {70, 0.7}, {80, 0.7}, {85, 0.62}, {90, 0.49}, {100, 0.48}, {120, 0.359}, {150, 0.58}, {160, 0.59}, {170, 0.527}, {180, 0.537}, {200, 0.546}, {215, 0.564}, {230, 0.524}, {245, 0.503}, {260, 0.535}, {300, 0.51}, {380, 0.54}, {400, 0.56}, {450, 0.57}, {600, 0.6}, {1000, 0.656}},  -- Bone Lord
		[23] = {{15, 0.532}, {30, 0.533}, {39, 0.862}, {40, 0.773}, {45, 0.765}, {50, 0.747}, {55, 0.738}, {59, 0.774}, {60, 0.667}, {70, 0.658}, {80, 0.615}, {90, 0.625}, {100, 0.554}, {120, 0.541}, {150, 0.552}, {180, 0.529}, {200, 0.513}, {215, 0.541}, {230, 0.517}, {260, 0.508}, {300, 0.528}, {450, 0.544}, {600, 0.559}, {1000, 0.589}},  -- Templar
		[24] = {{15, 0.7}, {30, 0.7}, {39, 1.13}, {40, 1.02}, {60, 1.04}, {70, 1.04}, {80, 0.88}, {90, 0.739}, {100, 0.649}, {120, 0.755}, {150, 0.774}, {180, 0.707}, {190, 0.677}, {200, 0.67}, {215, 0.7}, {230, 0.68}, {260, 0.681}, {300, 0.71}, {450, 0.723}, {600, 0.731}, {1000, 0.732}},  -- Inquisitor
		[25] = {{15, 0.6}, {30, 0.6}, {39, 0.97}, {40, 0.87}, {60, 0.89}, {70, 0.89}, {80, 0.76}, {90, 0.76}, {100, 0.59}, {120, 0.545}, {130, 0.565}, {140, 0.536}, {150, 0.61}, {180, 0.559}, {200, 0.569}, {230, 0.499}, {260, 0.531}, {300, 0.551}, {360, 0.56}, {380, 0.56}, {450, 0.57}, {600, 0.589}, {1000, 0.598}},  -- Sentinel
	},
	-- O1198 (owner 2026-12-27, a player on Discord: the rotation breaks): every attack cooldown is an even number of seconds, so it ends with the
	-- 2 s attack group cooldown: 7 -> 8, 9 -> 10, 11 -> 12, 13 -> 14 s. The spell deals x new / old, so its damage a second stays, for the
	-- same mana. Spell id -> factor, for every class. server/data/spells/README.md "Even cooldowns (O1198)"
	cooldown = {
		[9] = 1.091, -- Rift Cleaver: 11 -> 12 s
		[13] = 1.111, -- Tempest Fan: 9 -> 10 s
		[24] = 1.091, -- Phantom Needles: 11 -> 12 s
		[29] = 1.077, -- Bastion Cry: 13 -> 14 s
		[35] = 1.143, -- Pack Howl: 7 -> 8 s
		[37] = 1.077, -- Headsman's Hurl: 13 -> 14 s
		[43] = 1.077, -- Dreamrot: 13 -> 14 s
		[45] = 1.143, -- Gutting Slash: 7 -> 8 s
		[58] = 1.111, -- Anvil Fall: 9 -> 10 s
		[62] = 1.111, -- Crescent Cut: 9 -> 10 s
		[64] = 1.091, -- Sundering Palm: 11 -> 12 s
		[65] = 1.111, -- Whirling Heel: 9 -> 10 s
		[68] = 1.143, -- Pressure Points: 7 -> 8 s
		[69] = 1.077, -- Shadowfist Flurry: 13 -> 14 s
		[73] = 1.111, -- Blade Flurry: 9 -> 10 s
		[80] = 1.077, -- Last Breath: 13 -> 14 s
		[84] = 1.143, -- Quaking Stomp: 7 -> 8 s
		[89] = 1.111, -- Tidal Palm: 9 -> 10 s
		[90] = 1.077, -- Skysplitter Fist: 13 -> 14 s
		[105] = 1.111, -- Butcher's Gyre: 9 -> 10 s
		[106] = 1.143, -- Marrow Bolt: 7 -> 8 s
		[118] = 1.111, -- Soulrend Beam: 9 -> 10 s
		[119] = 1.077, -- Crypt Collapse: 13 -> 14 s
		[120] = 1.091, -- Ossuary Surge: 11 -> 12 s
		[121] = 1.143, -- Hallowed Cut: 7 -> 8 s
		[124] = 1.143, -- Sanctum Burst: 7 -> 8 s
		[128] = 1.111, -- Bell of Reckoning: 9 -> 10 s
		[129] = 1.091, -- Lance of Vigil: 11 -> 12 s
		[131] = 1.077, -- Sanctum Verdict: 13 -> 14 s
		[134] = 1.091, -- Gale Volley: 11 -> 12 s
		[138] = 1.077, -- Heretic's Brand: 13 -> 14 s
		[142] = 1.077, -- Keepfall: 13 -> 14 s
		[144] = 1.077, -- Twin Verdict: 13 -> 14 s
		[146] = 1.077, -- Glacial Doom: 13 -> 14 s
		[149] = 1.077, -- Moonshard Rain: 13 -> 14 s
		[152] = 1.077, -- Prismatic Rupture: 13 -> 14 s
		[155] = 1.077, -- Eclipse Edge: 13 -> 14 s
		[158] = 1.077, -- Soulflay Wave: 13 -> 14 s
		[164] = 1.077, -- Shuriken Tempest: 13 -> 14 s
		[172] = 1.077, -- Thousand-Echo Palm: 13 -> 14 s
		[177] = 1.077, -- Pyre of Absolution: 13 -> 14 s
		[182] = 1.143, -- Withering Curse: 7 -> 8 s
		[183] = 1.091, -- Soul Rot: 11 -> 12 s
		[193] = 1.077, -- Splinter Volley: 13 -> 14 s
		[201] = 1.143, -- Witchfire Bolt: 7 -> 8 s
		[202] = 1.143, -- Forked Storm: 7 -> 8 s
		[206] = 1.077, -- Doomtide: 13 -> 14 s
		[213] = 1.143, -- Primordial Squall: 7 -> 8 s
		[216] = 1.111, -- Blessed Earth: 9 -> 10 s
		[219] = 1.077, -- Hail of Dawn: 13 -> 14 s
		[221] = 1.143, -- Earthbreaker: 7 -> 8 s
		[224] = 1.143, -- Vaulting Cleave: 7 -> 8 s
		[228] = 1.111, -- Shattered Psyche: 9 -> 10 s
		[231] = 1.077, -- Tear in the Weave: 13 -> 14 s
		[240] = 1.077, -- Shadow Step: 13 -> 14 s
		[242] = 1.143, -- Shuriken Barrage: 7 -> 8 s
		[244] = 1.077, -- Iaijutsu: 13 -> 14 s
		[250] = 1.077, -- Crusader's Sweep: 13 -> 14 s
		[257] = 1.143, -- Shieldwall Charge: 7 -> 8 s
		[258] = 1.111, -- Siege Ram: 9 -> 10 s
		[259] = 1.091, -- Warbrand Cleave: 11 -> 12 s
		[266] = 1.143, -- Rampart Shove: 7 -> 8 s
		[267] = 1.111, -- Quake Stride: 9 -> 10 s
		[268] = 1.091, -- Colossus Rebound: 11 -> 12 s
		[275] = 1.143, -- Blood Arc: 7 -> 8 s
		[276] = 1.111, -- Ravager Leap: 9 -> 10 s
		[277] = 1.091, -- Red Maelstrom: 11 -> 12 s
		[284] = 1.143, -- Dawn Ricochet: 7 -> 8 s
		[285] = 1.111, -- Sunflare Trap: 9 -> 10 s
		[286] = 1.091, -- Lance of Morning: 11 -> 12 s
		[293] = 1.143, -- Mark Detonation: 7 -> 8 s
		[294] = 1.111, -- Heartseeker: 9 -> 10 s
		[295] = 1.091, -- Crossfire: 11 -> 12 s
		[302] = 1.143, -- Thorned Net: 7 -> 8 s
		[303] = 1.111, -- Alpha's Call: 9 -> 10 s
		[304] = 1.091, -- Hawk Dive: 11 -> 12 s
		[311] = 1.143, -- Frost Lattice: 7 -> 8 s
		[312] = 1.111, -- Static Orb: 9 -> 10 s
		[313] = 1.091, -- Weave Rupture: 11 -> 12 s
		[320] = 1.143, -- Hailstorm Spiral: 7 -> 8 s
		[321] = 1.111, -- Thunder Cage: 9 -> 10 s
		[322] = 1.091, -- Elemental Convergence: 11 -> 12 s
		[329] = 1.143, -- Phantasm Swirl: 7 -> 8 s
		[330] = 1.111, -- False Floor: 9 -> 10 s
		[331] = 1.091, -- Kaleidoscope Ray: 11 -> 12 s
		[338] = 1.143, -- Backstab Rush: 7 -> 8 s
		[339] = 1.111, -- Caltrop Scatter: 9 -> 10 s
		[340] = 1.091, -- Shadow Cut Cross: 11 -> 12 s
		[347] = 1.143, -- Shadow Clone Strike: 7 -> 8 s
		[348] = 1.111, -- Smoke Serpent: 9 -> 10 s
		[349] = 1.091, -- Moonless Drop: 11 -> 12 s
		[356] = 1.143, -- Crescent Moon Wave: 7 -> 8 s
		[357] = 1.111, -- Wind Path Blade: 9 -> 10 s
		[358] = 1.091, -- Falling Petal Counter: 11 -> 12 s
		[365] = 1.143, -- Bone Chain: 7 -> 8 s
		[366] = 1.111, -- Plague Pit: 9 -> 10 s
		[367] = 1.091, -- Soul Lance: 11 -> 12 s
		[374] = 1.143, -- Soul Tether: 7 -> 8 s
		[375] = 1.111, -- Withering Field: 9 -> 10 s
		[376] = 1.091, -- Phylactery Burst: 11 -> 12 s
		[383] = 1.143, -- Ossuary Wall: 7 -> 8 s
		[384] = 1.111, -- Marrow Quake: 9 -> 10 s
		[385] = 1.091, -- Legion March: 11 -> 12 s
		[392] = 1.143, -- Rising Dragon Kick: 7 -> 8 s
		[393] = 1.111, -- Mist Ring: 9 -> 10 s
		[394] = 1.091, -- Seven Point Strike: 11 -> 12 s
		[401] = 1.143, -- Vanishing Kick: 7 -> 8 s
		[402] = 1.111, -- Dark Meridian: 9 -> 10 s
		[403] = 1.091, -- Eclipse Fists: 11 -> 12 s
		[410] = 1.143, -- Chi Wave: 7 -> 8 s
		[411] = 1.111, -- Mountain Stomp: 9 -> 10 s
		[412] = 1.091, -- Five Element Chain: 11 -> 12 s
		[419] = 1.143, -- Censer Flare: 7 -> 8 s
		[420] = 1.111, -- Hallowed Spear: 9 -> 10 s
		[421] = 1.091, -- Dawn Seal: 11 -> 12 s
		[428] = 1.143, -- Wheel of Judgement: 7 -> 8 s
		[429] = 1.111, -- Pillars of Wrath: 9 -> 10 s
		[430] = 1.091, -- Inquest Fire: 11 -> 12 s
		[437] = 1.143, -- Bastion Ring: 7 -> 8 s
		[438] = 1.111, -- Guardian's Lance: 9 -> 10 s
		[439] = 1.091, -- Sanctuary Quake: 11 -> 12 s
	},
	-- O1198: cooldowns that end together let a class cast its strong spells more often (or less), so the best set of a class was up to 24% stronger
	-- or weaker than before. Vocation id -> {level, factor} points on every spell of the class (rotation_sim.py: the score of the best set, 1
	-- target + 0.25 x 5 targets, before / after; a level where the class had fallen before is smoothed by its neighbours). class_dps_model.py does
	-- not read it: with it the class stands where it stood.
	cooldownClass = {
		[1] = {{8, 1.000}, {15, 1.000}, {20, 0.952}, {25, 1.000}, {30, 1.000}, {35, 0.927}, {50, 0.926}, {60, 0.953}, {70, 0.971}, {80, 0.953}, {120, 0.950}, {400, 0.959}, {1000, 0.953}}, -- Mystic
		[3] = {{8, 1.000}, {15, 1.000}, {20, 0.933}, {30, 0.935}, {35, 0.914}, {50, 0.914}, {60, 0.926}, {90, 0.920}, {100, 0.907}, {120, 0.918}, {150, 0.922}, {170, 0.959}, {200, 0.965}, {250, 0.959}, {800, 0.957}, {900, 0.949}, {1000, 0.949}}, -- Ranger
		[4] = {{8, 1.000}, {15, 1.000}, {20, 0.937}, {30, 0.937}, {35, 0.920}, {60, 0.920}, {70, 0.933}, {80, 0.923}, {120, 0.922}, {170, 0.946}, {250, 0.943}, {300, 0.949}, {350, 0.932}, {1000, 0.961}}, -- Warrior
		[5] = {{8, 1.000}, {15, 1.000}, {20, 0.957}, {30, 0.955}, {35, 0.928}, {50, 0.900}, {70, 0.900}, {80, 0.886}, {100, 0.886}, {120, 0.895}, {150, 0.956}, {170, 0.947}, {200, 0.951}, {250, 0.976}, {300, 0.958}, {350, 0.916}, {400, 0.914}, {500, 0.953}, {1000, 0.959}}, -- Elementalist
		[7] = {{8, 1.000}, {15, 1.000}, {20, 0.935}, {30, 0.936}, {35, 0.920}, {90, 0.918}, {100, 0.905}, {120, 0.943}, {150, 0.931}, {170, 0.938}, {200, 0.964}, {250, 0.959}, {300, 0.943}, {350, 0.865}, {400, 1.017}, {500, 0.946}, {600, 1.016}, {1000, 1.015}}, -- Deadeye
		[8] = {{8, 1.000}, {15, 1.000}, {20, 0.937}, {30, 0.937}, {35, 0.920}, {60, 0.920}, {70, 0.933}, {80, 0.923}, {120, 0.922}, {170, 0.946}, {250, 0.951}, {300, 0.924}, {1000, 0.923}}, -- Juggernaut
		[10] = {{8, 1.000}, {30, 1.000}, {35, 0.950}, {50, 0.949}, {60, 0.972}, {70, 0.970}, {80, 0.952}, {100, 0.949}, {120, 0.928}, {150, 0.940}, {170, 0.879}, {200, 0.881}, {250, 0.918}, {1000, 0.919}}, -- Illusionist
		[11] = {{8, 1.000}, {15, 1.000}, {20, 0.973}, {30, 0.973}, {35, 0.950}, {70, 0.949}, {80, 0.934}, {120, 0.928}, {170, 0.976}, {200, 0.962}, {250, 1.021}, {350, 1.021}, {400, 0.954}, {500, 0.964}, {1000, 0.964}}, -- Thief
		[12] = {{8, 1.000}, {15, 1.000}, {20, 0.971}, {30, 0.971}, {35, 0.944}, {70, 0.943}, {80, 0.925}, {90, 0.924}, {100, 0.903}, {120, 0.888}, {150, 0.981}, {200, 1.032}, {250, 0.943}, {300, 0.962}, {350, 0.962}, {400, 0.951}, {800, 0.951}, {900, 0.932}, {1000, 0.932}}, -- Ninja
		[13] = {{8, 1.000}, {15, 1.000}, {20, 0.971}, {30, 0.971}, {35, 0.946}, {70, 0.945}, {80, 0.926}, {90, 0.926}, {100, 0.904}, {120, 0.917}, {150, 0.951}, {170, 0.880}, {200, 0.763}, {250, 0.909}, {1000, 0.911}}, -- Samurai
		[14] = {{8, 1.000}, {15, 1.000}, {20, 0.937}, {30, 0.937}, {35, 0.920}, {60, 0.920}, {70, 0.933}, {80, 0.923}, {120, 0.922}, {150, 0.937}, {170, 0.926}, {350, 0.932}, {400, 0.943}, {1000, 0.943}}, -- Berserker
		[15] = {{8, 1.000}, {15, 1.000}, {20, 0.935}, {30, 0.936}, {35, 0.920}, {90, 0.918}, {100, 0.905}, {120, 0.905}, {150, 0.919}, {250, 0.912}, {400, 0.910}, {500, 0.890}, {1000, 0.887}}, -- Beastmaster
		[17] = {{8, 1.000}, {15, 0.965}, {20, 0.976}, {30, 0.976}, {35, 0.954}, {40, 0.954}, {50, 0.941}, {70, 0.941}, {90, 0.924}, {100, 0.924}, {120, 0.941}, {700, 0.949}, {800, 0.966}, {900, 0.965}, {1000, 0.941}}, -- Monk
		[18] = {{8, 1.000}, {15, 0.965}, {20, 0.976}, {30, 0.976}, {35, 0.954}, {40, 0.954}, {50, 0.941}, {70, 0.941}, {80, 0.929}, {200, 0.931}, {250, 0.938}, {350, 0.936}, {400, 0.954}, {900, 0.954}, {1000, 0.988}}, -- Shadowfist
		[19] = {{8, 1.000}, {15, 0.965}, {20, 0.976}, {30, 0.976}, {35, 0.954}, {40, 0.954}, {50, 0.941}, {70, 0.941}, {90, 0.924}, {150, 0.924}, {170, 0.904}, {200, 0.891}, {1000, 0.896}}, -- Iron Sage
		[20] = {{8, 1.000}, {30, 1.000}, {35, 0.939}, {40, 0.910}, {50, 0.926}, {70, 0.931}, {80, 0.917}, {120, 0.931}, {150, 0.967}, {250, 0.962}, {300, 0.949}, {600, 0.947}, {800, 0.949}, {1000, 0.941}}, -- Necromancer
		[21] = {{8, 1.000}, {30, 1.000}, {35, 0.939}, {40, 0.903}, {60, 0.903}, {70, 0.890}, {80, 0.891}, {100, 0.910}, {120, 0.939}, {150, 0.951}, {170, 0.911}, {350, 0.912}, {400, 0.922}, {600, 0.919}, {700, 0.899}, {900, 0.898}, {1000, 0.886}}, -- Lich
		[22] = {{8, 1.000}, {30, 1.000}, {35, 0.939}, {40, 0.910}, {60, 0.909}, {70, 0.893}, {80, 0.894}, {90, 0.905}, {100, 0.905}, {120, 0.931}, {150, 0.940}, {200, 0.937}, {250, 0.943}, {600, 0.937}, {1000, 0.940}}, -- Bone Lord
		[23] = {{8, 1.000}, {30, 1.000}, {35, 0.962}, {50, 0.960}, {70, 0.967}, {80, 0.949}, {100, 0.952}, {120, 0.972}, {170, 0.965}, {200, 0.873}, {250, 0.961}, {1000, 0.962}}, -- Templar
		[24] = {{8, 1.000}, {30, 1.000}, {35, 0.960}, {70, 0.957}, {80, 0.928}, {90, 0.934}, {120, 0.974}, {150, 0.953}, {200, 0.959}, {300, 0.956}, {350, 0.971}, {400, 0.955}, {1000, 0.953}}, -- Inquisitor
		[25] = {{8, 1.000}, {30, 1.000}, {35, 0.958}, {70, 0.955}, {80, 0.928}, {90, 0.928}, {120, 0.951}, {150, 0.964}, {170, 0.947}, {1000, 0.949}}, -- Sentinel
	},
	-- O873 (owner 2026-12-05: "Quero que a nossa tenha muitas builds, uma diversidade legal"): the spell factor. Spell id ->
	-- {[vocation id] = factor or {level, factor} points}: the spell of that vocation deals x this on top of the class factor
	-- (spell_factor_core.lua F.spellFor; the hit event reads the spell of the cast context, a weapon strike in ChaosSpell.weaponStrike).
	-- Fitted with server/tools/rotation_sim.py --spells: each attack spell that dealt under 0.6 of its class's best spell (damage per
	-- second on its own cooldown, on 1 or on 5 targets) at level 100, 500 or 1000 is lifted to 0.63 of it there; the class curve
	-- byLevel above was then refit at every knot so the class's best-set score is what it was (no class gains or loses damage: the
	-- strong spells pay for the lift). Spells tagged utility in server/data/spells/spell_viability.csv are left as they are.
	bySpell = {
		[13] = {[5] = {{100, 1.16}, {500, 2.39}, {1000, 2.35}}},  -- Tempest Fan
		[19] = {[3] = {{500, 3.45}, {1000, 4.39}}, [7] = {{500, 3.45}, {1000, 4.39}}},  -- Sunspear
		[22] = {[3] = {{500, 1.19}, {1000, 1.48}}},  -- Arrowstorm
		[23] = {[15] = {{500, 1.60}, {1000, 1.60}}},  -- Packhunter's Dart
		[24] = {[10] = {{500, 1.00}, {1000, 1.02}}},  -- Phantom Needles
		[38] = {[10] = {{500, 1.04}, {1000, 1.12}}},  -- Mirror Shards
		[42] = {[20] = {{100, 1.73}, {500, 1.94}, {1000, 1.96}}},  -- Grave Nova
		[45] = {[11] = {{100, 2.34}, {500, 2.37}, {1000, 2.40}}, [12] = {{100, 1.56}, {500, 1.92}, {1000, 1.95}}, [13] = {{100, 2.24}, {170, 2.24}, {200, 3.10}, {230, 3.16}, {260, 3.60}, {300, 3.30}, {380, 2.50}, {500, 2.67}, {1000, 2.71}}},  -- Gutting Slash
		[53] = {[10] = {{100, 1.00}, {500, 1.00}, {1000, 1.09}}},  -- Bewitching Hex
		[56] = {[12] = {{500, 1.24}, {1000, 1.26}}, [13] = {{160, 1.00}, {170, 1.20}, {380, 1.20}, {500, 1.00}}},  -- Razor Rain
		[57] = {[11] = {{150, 2.15}, {200, 2.15}, {230, 2.75}, {400, 2.75}, {500, 2.15}, {1000, 1.90}}, [12] = {{500, 2.62}, {1000, 2.31}}},  -- Venom Spiral
		[62] = {[11] = {{500, 1.04}, {1000, 1.05}}, [13] = {{500, 1.12}, {1000, 1.14}}},  -- Crescent Cut
		[64] = {[17] = {{100, 1.00}, {500, 1.00}, {1000, 1.01}}, [18] = {{100, 1.00}, {500, 1.00}, {1000, 1.01}}, [19] = {{100, 1.00}, {500, 1.00}, {1000, 1.01}}},  -- Sundering Palm
		[65] = {[17] = {{100, 1.29}, {500, 1.38}, {1000, 1.46}}, [18] = {{100, 1.29}, {500, 1.38}, {1000, 1.46}}, [19] = {{100, 1.29}, {500, 1.38}, {1000, 1.46}}},  -- Whirling Heel
		[67] = {[17] = {{500, 1.00}, {1000, 1.05}}, [18] = {{500, 1.00}, {1000, 1.05}}, [19] = {{500, 1.00}, {1000, 1.05}}},  -- Mistborne Strike
		[71] = {[19] = {{500, 1.64}, {1000, 1.73}}},  -- Iron Palm
		[73] = {[12] = {{100, 1.00}, {500, 1.07}, {1000, 1.07}}},  -- Blade Flurry
		[80] = {[11] = {{500, 1.80}, {1000, 1.89}}, [13] = {{500, 2.03}, {1000, 2.14}}},  -- Last Breath
		[82] = {[17] = {{100, 1.58}, {500, 1.60}, {1000, 1.62}}, [18] = {{100, 1.58}, {500, 1.60}, {1000, 1.62}}, [19] = {{100, 1.58}, {500, 1.60}, {1000, 1.62}}},  -- Hollow Knuckle
		[84] = {[17] = {{100, 1.69}, {500, 1.73}, {1000, 1.76}}, [19] = {{100, 1.69}, {500, 1.73}, {1000, 1.76}}},  -- Quaking Stomp
		[87] = {[17] = {{500, 1.06}, {1000, 1.12}}, [18] = {{500, 1.06}, {1000, 1.12}}},  -- Chi Lance
		[88] = {[17] = {{500, 1.67}, {1000, 1.72}}, [19] = {{500, 1.67}, {1000, 1.72}}},  -- Cleaving Heel
		[89] = {[17] = {{500, 1.77}, {1000, 1.83}}, [19] = {{500, 1.77}, {1000, 1.83}}},  -- Tidal Palm
		[105] = {[4] = {{100, 1.11}, {500, 1.26}, {1000, 1.37}}, [8] = {{100, 1.11}, {500, 1.26}, {1000, 1.37}}, [14] = {{100, 1.11}, {500, 1.26}, {1000, 1.37}}},  -- Butcher's Gyre
		[106] = {[20] = {{100, 1.00}, {500, 1.10}, {1000, 1.21}}, [21] = {{100, 1.09}, {500, 1.61}, {1000, 2.17}}, [22] = {{100, 1.00}, {500, 1.10}, {1000, 1.21}}},  -- Marrow Bolt
		[107] = {[20] = {{100, 1.00}, {500, 1.19}, {1000, 1.31}}, [21] = {{100, 1.00}, {500, 1.14}, {1000, 1.14}}, [22] = {{100, 1.00}, {500, 1.19}, {1000, 1.31}}},  -- Wraithwind
		[111] = {[3] = {{100, 1.00}, {500, 4.77}, {1000, 5.36}}, [7] = {{100, 1.00}, {500, 4.77}, {1000, 5.36}}},  -- Phantom Javelin
		[112] = {[22] = {{240, 1.00}, {250, 1.35}, {800, 1.35}, {1000, 1.10}}},  -- Gravewail
		[113] = {[21] = {{500, 1.00}, {1000, 1.15}}},  -- Blightbrand
		[118] = {[20] = {{500, 1.00}, {1000, 1.02}}, [21] = {{500, 1.31}, {1000, 1.32}}, [22] = {{500, 1.00}, {1000, 1.02}}},  -- Soulrend Beam
		[121] = {[24] = {{100, 1.00}, {500, 1.21}, {1000, 1.22}}},  -- Hallowed Cut
		[124] = {[3] = {{100, 1.00}, {500, 1.15}, {1000, 1.41}}, [7] = {{100, 1.00}, {500, 1.15}, {1000, 1.41}}},  -- Sanctum Burst
		[126] = {[23] = 1.13, [24] = {{500, 1.10}, {1000, 1.21}}},  -- Penitent Lash
		[128] = {[23] = {{500, 1.12}, {1000, 1.13}}, [25] = {{500, 1.01}, {1000, 1.02}}},  -- Bell of Reckoning
		[129] = {[23] = {{500, 1.12}, {1000, 1.13}}, [24] = {{500, 1.38}, {1000, 1.39}}},  -- Lance of Vigil
		[134] = {[3] = {{500, 1.75}, {1000, 2.23}}, [7] = {{500, 1.75}, {1000, 2.23}}},  -- Gale Volley
		[136] = {[11] = {{100, 1.17}, {500, 1.23}, {1000, 1.21}}},  -- Fan of Knives
		[138] = {[24] = {{100, 1.20}, {500, 1.51}, {1000, 1.54}}},  -- Heretic's Brand
		[140] = {[25] = {{500, 1.06}, {1000, 1.07}}},  -- Bulwark Slam
		[141] = {[25] = {{500, 1.06}, {1000, 1.07}}},  -- Rampart Quake
		[144] = {[7] = {{500, 1.11}, {1000, 1.32}}},  -- Twin Verdict
		[163] = {[5] = {{100, 1.00}, {500, 1.65}, {1000, 1.56}}},  -- Pyre Torrent
		[181] = {[21] = {{100, 1.00}, {500, 1.25}, {1000, 1.50}}},  -- Bone Spear
		[184] = {[21] = {{500, 1.41}, {1000, 1.68}}},  -- Life Siphon
		[190] = {[23] = {{100, 1.23}, {500, 1.08}, {1000, 1.00}}},  -- Consecration
		[200] = {[5] = {{100, 1.00}, {500, 1.43}, {1000, 1.35}}},  -- Rime Bloom
		[201] = {[1] = {{100, 2.14}, {500, 1.05}, {1000, 1.11}}, [5] = {{100, 1.40}, {500, 2.38}, {1000, 2.27}}},  -- Witchfire Bolt
		[202] = {[5] = {{100, 1.08}, {500, 2.20}, {1000, 2.11}}},  -- Forked Storm
		[203] = {[5] = {{500, 1.40}, {1000, 1.35}}},  -- Crimson Covenant
		[204] = {[5] = {{500, 1.08}, {1000, 1.12}}},  -- Falling Pyre
		[207] = {[1] = {{100, 1.00}, {500, 1.03}, {1000, 1.00}}},  -- Blightswarm
		[210] = {[1] = {{100, 1.11}, {500, 1.16}, {1000, 1.00}}},  -- Briar Prison
		[214] = {[3] = {{100, 1.00}, {500, 4.91}, {1000, 6.02}}, [7] = {{100, 1.00}, {500, 4.91}, {1000, 6.02}}},  -- Dawnpiercer
		[215] = {[3] = {{100, 1.00}, {500, 3.27}, {1000, 4.01}}},  -- Skewering Line
		[218] = {[7] = {{500, 2.65}, {1000, 3.16}}},  -- Final Verdict
		[220] = {[4] = {{100, 1.10}, {500, 1.00}, {1000, 1.00}}, [8] = {{100, 1.10}, {500, 1.00}, {1000, 1.00}}, [14] = {{100, 1.10}, {500, 1.00}, {1000, 1.00}}},  -- Reaping Gyre
		[224] = {[4] = {{500, 1.14}, {1000, 1.23}}},  -- Vaulting Cleave
		[241] = {[12] = {{500, 1.90}, {1000, 1.98}}, [13] = {{500, 1.04}, {1000, 1.08}}},  -- Smoke Bomb
		[242] = {[12] = 1.35},  -- Shuriken Barrage
		[244] = {[13] = {{500, 1.86}, {1000, 1.97}}},  -- Iaijutsu
		[250] = {[23] = {{500, 1.19}, {1000, 1.21}}, [24] = {{500, 1.16}, {1000, 1.30}}, [25] = {{500, 1.19}, {1000, 1.21}}},  -- Crusader's Sweep
		-- Mystic line (O982): the new attacks of the Mystic, Elementalist and Illusionist lifted to 0.72 of the class's best
		-- (damage per second on 1 or 5 targets, rotation_sim.py --spells), each on its own vocation; none above 1
		[311] = {[1] = {{100, 1.80}, {500, 1.76}, {1000, 1.84}}, [5] = {{100, 1.47}, {500, 2.85}, {1000, 2.69}}, [10] = {{100, 1.80}, {500, 2.24}, {1000, 2.22}}},  -- Frost Lattice
		[312] = {[1] = {{100, 1.62}, {500, 1.69}, {1000, 1.84}}, [5] = {{100, 1.33}, {500, 2.73}, {1000, 2.70}}, [10] = {{100, 1.62}, {500, 2.14}, {1000, 2.22}}},  -- Static Orb
		[313] = {[5] = {{500, 1.51}, {1000, 1.55}}, [10] = {{500, 1.00}, {1000, 1.02}}},  -- Weave Rupture
		[319] = {[5] = {{500, 1.87}, {1000, 1.77}}},  -- Magma Spout
		[320] = {[5] = {{500, 2.59}, {1000, 2.45}}},  -- Hailstorm Spiral
		[321] = {[5] = {{500, 3.22}, {1000, 3.09}}},  -- Thunder Cage
		[322] = {[5] = {{500, 3.33}, {1000, 3.28}}},  -- Elemental Convergence
		[330] = {[10] = {{500, 1.07}, {1000, 1.11}}},  -- False Floor
		[331] = {[10] = {{500, 1.09}, {1000, 1.16}}},  -- Kaleidoscope Ray
		-- Thief line (O982): the new spells of the Thief, Ninja and Samurai blocks lifted to 0.63 of the class's best (rotation_sim.py --spells)
		[337] = {[11] = {{100, 1.26}, {500, 1.26}, {1000, 1.26}}, [12] = {{100, 1.05}, {500, 1.28}, {1000, 1.28}}, [13] = {{100, 1.05}, {500, 1.18}, {1000, 1.18}}},  -- Venom Dart
		[338] = {[11] = {{100, 1.30}, {500, 1.38}, {1000, 1.38}}, [12] = {{100, 1.00}, {500, 1.80}, {1000, 1.83}}, [13] = {{160, 1.30}, {170, 1.60}, {500, 2.00}, {1000, 2.05}}},  -- Backstab Rush
		[339] = {[12] = {{100, 1.00}, {500, 1.93}, {1000, 1.96}}, [13] = {{100, 1.00}, {500, 1.06}, {1000, 1.07}}},  -- Caltrop Scatter
		[340] = {[11] = {{500, 1.35}, {1000, 1.33}}, [12] = {{500, 2.65}, {1000, 2.65}}, [13] = {{500, 1.45}, {1000, 1.45}}},  -- Shadow Cut Cross
		[346] = {[12] = {{500, 1.28}, {1000, 1.28}}},  -- Kunai Fan
		[347] = {[12] = {{500, 1.87}, {1000, 1.92}}},  -- Shadow Clone Strike
		[348] = {[12] = {{500, 3.40}, {1000, 3.49}}},  -- Smoke Serpent
		[349] = {[12] = {{500, 1.33}, {1000, 1.33}}},  -- Moonless Drop
		[355] = {[13] = {{500, 1.14}, {1000, 1.21}}},  -- Rising Draw
		[356] = {[13] = {{160, 1.00}, {170, 1.30}, {1000, 1.30}}},  -- Crescent Moon Wave
		[357] = {[13] = {{500, 1.67}, {1000, 1.71}}},  -- Wind Path Blade
		-- Templar line (O982)
		[384] = {[22] = {{270, 1.25}, {800, 1.25}, {1000, 1.05}}},  -- Marrow Quake
		[419] = {[23] = 1.06, [24] = {{500, 1.00}, {1000, 1.32}}, [25] = 1.06},  -- Censer Flare
		[420] = {[24] = {{500, 1.24}, {1000, 1.27}}},  -- Hallowed Spear
		[421] = {[23] = {{500, 1.09}, {1000, 1.00}}},  -- Dawn Seal
		[427] = {[24] = 1.16},  -- Purging Brand
		[428] = {[24] = 1.22},  -- Wheel of Judgement
		[438] = {[25] = 1.07},  -- Guardian's Lance
		[439] = {[25] = 1.18},  -- Sanctuary Quake
		-- Ranger line (O982): the new spells at their reference's place among the class's anchors (rotation_sim.py --spells);
		-- the Ranger's four reach the Deadeye too; Crossfire held to Hail of Dawn on five targets, Wolf Lunge and Thorned Net under Sunspear on one
		-- (Thorned Net 0.60 and Hawk Dive 0.78 at 500: near the viability floor, so the Beastmaster's earth set stays within card_set_model.py)
		[283] = {[3] = {{100, 1.18}, {500, 3.80}, {1000, 4.30}}, [7] = {{100, 0.40}, {500, 3.80}, {1000, 4.30}}, [15] = {{100, 0.40}, {500, 1.00}}},  -- Split Arrow
		[284] = {[3] = {{100, 0.83}, {500, 2.60}, {1000, 3.10}}, [7] = {{100, 0.40}, {500, 2.60}, {1000, 3.10}}, [15] = {{100, 0.40}, {500, 1.00}}},  -- Dawn Ricochet
		[285] = {[3] = {{100, 0.79}, {500, 1.50}, {1000, 1.86}}, [7] = {{100, 0.40}, {500, 1.50}, {1000, 1.86}}, [15] = {{100, 0.40}, {500, 1.00}}},  -- Sunflare Trap
		[286] = {[3] = {{100, 1.00}, {500, 2.00}, {1000, 2.60}}, [7] = {{100, 1.00}, {500, 2.00}, {1000, 2.60}}},  -- Lance of Morning
		[292] = {[7] = {{500, 1.70}, {1000, 2.10}}},  -- Bolt Through
		[293] = {[7] = {{500, 2.00}, {1000, 2.30}}},  -- Mark Detonation
		[294] = {[7] = {{500, 1.90}, {1000, 2.25}}},  -- Heartseeker
		[295] = {[7] = {{500, 0.41}, {1000, 0.495}}},  -- Crossfire
		[301] = {[15] = {{500, 0.60}, {1000, 0.55}}},  -- Wolf Lunge
		[302] = {[15] = {{500, 0.60}, {1000, 0.60}}},  -- Thorned Net
		[303] = {[15] = {{500, 1.00}, {1000, 0.90}}},  -- Alpha's Call
		[304] = {[15] = {{500, 0.78}, {1000, 0.80}}},  -- Hawk Dive
	},
	-- O430 (2026-11-06, owner: "balance the classes that are far from the median DPS"): the extra target factor. A spell
	-- cast that hits several targets deals its hit on the first target as the factor above says and its hits on every other
	-- target of the same cast x this factor (spell_factor_core.lua F.extraFor / F.additionalTarget; the event is
	-- passivetree_effects.lua). {level, factor} points like byLevel: 1 below the first point (level 60), linear between points,
	-- the last value above level 1000; a class not listed keeps 1. The measured DPS of 2026-11-06 (server/data/spells/README.md
	-- "Class DPS balance (O430)") showed classes whose single target and pack numbers could not both be brought to the median
	-- with one factor: a class that is far ahead on one target but not on a pack (Deadeye, Ranger, Thief, Ninja) gets a factor
	-- above 1, a class built on area spells that is far ahead on a pack but behind on one target (Mystic, Elementalist,
	-- Beastmaster, Templar, Sentinel) one below 1. Fitted with server/tools/class_dps_model.py (model, not measured).
	-- O475 (2026-11-10, the final re-fit of the balance round): the weapon growth of O472 lifts a class by its own factor (the Ranger line
	-- 1.2 and the Mystic line 1.6 at level 1000 against 1.5 for the median class, class_dps_model.py --steps), which put three
	-- 5 target numbers outside the band: Ranger at 1000 (-30%) and Deadeye at 1000 (-38%) below it, Mystic at 500 (+33%) above it.
	-- The smallest change on this lever, each to about 20% of the median: Ranger 1000 1.6 -> 2.0, Deadeye 1000 2.5 -> 4.3,
	-- Mystic 500 0.5 -> 0.42. One target numbers and every other row are untouched.
	-- O1171 (2026-12-26): the other monsters of an area spell carry the player's bonuses now (area_hooks.lua). Measured, eight classes
	-- gain on five targets (data/spells/area_hooks_measured.csv); most of them were the lowest on a pack and come to the median. Four end
	-- too high at level 1000 and give the excess back here: Berserker, Samurai, Iron Sage and Lich. The aimed target is untouched.
	extra = {
		[1] = {{60, 1}, {100, 0.75}, {500, 0.42}, {1000, 0.7}},  -- Mystic
		[3] = {{60, 1}, {100, 1.7}, {500, 1}, {1000, 2.0}},  -- Ranger
		[5] = {{60, 1}, {100, 1}, {500, 0.55}, {1000, 0.75}},  -- Elementalist
		[7] = {{60, 1}, {100, 1.6}, {500, 1.5}, {1000, 4.3}},  -- Deadeye
		[11] = {{60, 1}, {100, 1}, {500, 1}, {1000, 1.3}},  -- Thief
		[12] = {{60, 1}, {100, 1.25}, {500, 1.25}, {1000, 1.1}},  -- Ninja
		[13] = {{60, 1}, {100, 1}, {500, 1}, {1000, 0.88}},  -- Samurai
		[14] = {{60, 1}, {100, 1}, {500, 1}, {1000, 0.72}},  -- Berserker
		[15] = {{60, 1}, {100, 1}, {500, 0.85}, {1000, 0.55}},  -- Beastmaster
		[18] = {{60, 1}, {100, 1}, {500, 1.15}, {1000, 1}},  -- Shadowfist
		[19] = {{60, 1}, {100, 1}, {500, 1}, {1000, 0.88}},  -- Iron Sage
		[20] = {{60, 1}, {100, 1}, {500, 1.15}, {1000, 1}},  -- Necromancer
		[21] = {{60, 1}, {100, 1}, {500, 1}, {1000, 0.72}},  -- Lich
		[23] = {{60, 1}, {100, 1}, {500, 0.8}, {1000, 1}},  -- Templar
		[25] = {{60, 1}, {100, 1}, {500, 0.75}, {1000, 1}},  -- Sentinel
	},
	-- O764 (owner 2026-11-25: "O dano das magias de mago ta muito baixo no inicio. Talvez fosse legal aumentar um pouco o dano base
	-- das magias e diminuir um pouco o scaling de magic level"; "Fazer como pedi"): the caster early gain. A spell hit of a listed
	-- vocation (the Mystic and Necromancer lines) is multiplied by
	--   1 + gain(level) x clamp((refML(level) + k) / (magic level + k), tilt[1], tilt[2])
	-- gain: {level, share} rows, flat below the first row, straight in the logarithm of the level between rows, 0 above the last.
	-- refML: the typical caster magic level of the level (server/tools/rotation_sim.py ANCHORS 'ml_caster', held equal by
	-- tests/caster_early_test.lua). At the typical magic level a hit gains exactly `gain`; the gain is a share of the TYPICAL hit
	-- that does not grow with the player's own magic level (k about the base / magic level ratio of a caster formula), so it is a
	-- higher flat base and the magic level weighs less: a caster below the typical magic level gains more, one above it less, never
	-- outside the tilt. The tilt bounds keep a hit growing with the magic level (O468 rule; the test checks every formula shape).
	-- Same scope as the class factor above (F.factor): ORIGIN_SPELL damage, not healing, not a proc, not a minion. Heals unchanged.
	-- +25% up to level 50, +7% at 100 (the cap: class_dps_model.py keeps every class inside +-25% of the median at 100 that way, the
	-- Mystic's 5 targets at +24%; +12.5% at 100 put it at +30%), 0 at 200. Nothing changes from level 200 up.
	-- server/README.md "Caster early damage (O764)".
	early = {
		vocations = {1, 5, 10, 20, 21, 22},
		gain = {{50, 0.25}, {100, 0.07}, {200, 0}},
		refML = {{1, 0}, {100, 60}, {300, 100}, {600, 120}, {1000, 140}},
		k = 20,
		tilt = {0.75, 1.25},
	},
}

return ChaosSpellFactorConfig
