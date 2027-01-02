-- Boss mechanics (boss_mechanics.lua, boss_mechanics_core.lua): every number. Plain data, no engine calls
-- (tests/boss_mechanics_test.lua and tools/gen_wiki_data.lua read it). Lua 5.1 / LuaJIT and Lua 5.3.
-- Overview and the per-boss table: server/README.md "Boss mechanics".
--
-- A profile (key = the boss's shown name in lower case, or a role key such as "rift_guardian"):
--   label       the short name in the warnings ("%s" of a text)
--   size        the boss's footprint (1, 2 or 4 tiles a side): the shapes grow with it (boss_mechanics_core G.scaleShape)
--   radius      the box arena of an auto-attached boss (default 8): its players, marks and shapes; the campaign act bosses
--               15 (their rooms are up to 30 x 30)
--   difficulty  0..1: the warning time 3.0 s at 0 down to 1.5 s at 1 (0-0.33: the default 2.5-3 s); enraged +0.3
--   fair        refLevel: the walking speed the fairness check assumes (a player of that level, vocation base 220, no
--               haste, normal ground: data/lib/chaos_speed.lua); reactionMs: the time to see a mark and start moving
--   every       ms between two telegraphs (x (1 - 0.25 x difficulty)), never less than the warning + gapMs
--   telegraphs  {key, label, kind (G.SHAPES), sizes, share (of max health, to whoever stands on a marked tile at the
--               hit), hit (effect name), fallback (stock effect), tip (counterplay, for the wiki and the README)}
--               kind shot (O1352, walkshot_core.lua): after the warning `count` shots cross the marked tiles one by one, stepMs
--               a tile: onPlayers of them at a player each (the target first), the others along the eight ways; length in
--               tiles, halfWidth to each side, bounce = how often one turns back off a wall. One share at most per player
--   adds        phases at health fractions: mode immune (no damage while they live) | shield (reduce) | empower (the
--               boss hits perAdd harder per living add) | heal (perAdd of max health per living add every 5 s);
--               type = the monster type spawned (renamed to `name`), count + perPlayer x (players - 1), health
--   timed       channel (a cast of channelMs; a totem appears; kill it to stop the hit), soak (a circle: stand in it to
--               split total share; nobody in it: everyone takes missShare), los (a room-wide blast after hideMs; hide
--               behind a pillar); every = ms between two, below = from this health fraction on
--               a channel's totem: totemHealth x (1 + totemPerExtra x (players - 1)), players counted at most totemMaxPlayers
--               Count up to the event's admission limit, five for open-world solo bosses and the reference
--               group size for dormant bosses. Pocket copies use their own party limit.
--   softEnrage  from `at` seconds on the boss hits +perMin per minute harder, at most maxMult
--   phases      (O966) fight phases at health fractions: {{at, element, text, hit, fallback}, ...}; phase i + 1 from phases[i].at
--               on, its element for the share hits; a telegraph or timed mechanic with phases = {n, ...} runs only in those
--   debuff      stacks on the boss's target with each hit (at most one per everyMs): +perStack damage taken from the
--               boss each, one falls off per decayMs
--   ref         the balance reference (G.balance): health, heal per second, dps, uptime, players, limit (seconds);
--               solo = true: content meant for one player (no mechanic may need two); weakDps: the weakest damage that
--               must keep its old time too (the weakest class at level 1000, 1,950)
--
-- Stock monster types used for the adds and totems (renamed with Chaos.createMonsterNamed): Hex Effigy (immobile,
-- health set here). The effect names are data/lib/chaos_vfx.lua, chaos_pack_fx_ids.lua and chaos_big_fx_ids.lua
-- (pair 24, effects 628-655); a missing one falls back to the stock effect.

local WARD = "Hex Effigy" -- the immobile totem of the raid, reused (its own scripts are the raid's; here it only stands)

local CFG = {
	enabled = true,
	tickMs = 250,
	resetMs = 15000, -- nobody in the arena this long: the fight clock (soft enrage) starts again (G.presence)
	opcodeAction = "mech", -- on ChaosOpcodes.monsterbar (125): the cast bar of game_monsterbar
	warnEffect = "warning_zone", -- the danger pulse
	fillEffect = "warning_fill", -- the last pulse before the hit
	pulseMs = 600, fillMs = 900,
	soakEffect = "holy_seal", losEffect = "big_shock_frost_7", pillarId = 1515, totemEffect = "teleport_in",
	-- the default fairness: a level 300 player, half a second to react
	fair = {refLevel = 300, reactionMs = 500, pulseMs = 600, fillMs = 900},

	profiles = {
		-- ================================================================ world bosses (group, 45 minutes)
		["kaelgor the infernal warlord"] = {
			label = "Kaelgor", size = 2, element = "fire", difficulty = 0.2, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "meteor_rain", label = "Meteor Rain", kind = "puddles", count = 3, perPlayer = 0.4, maxCount = 12,
					onPlayers = 4, radius = 1, share = 0.35, hit = "meteor_strike", fallback = "CONST_ME_FIREAREA",
					tip = "Red circles land under four players and around the arena: step off them."},
				{key = "hellfire_breath", label = "Hellfire Breath", kind = "cone", length = 8, spread = 3, share = 0.5,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA",
					tip = "A cone towards his target: tank to the side, everyone else behind him."}
			},
			adds = {
				{at = 0.55, mode = "immune", type = WARD, name = "Infernal Wardstone", count = 3, health = 400000,
					healthPerExtra = 0.05, text = "%s is shielded by 3 Infernal Wardstones! Break them!",
					doneText = "The wards are broken: %s can be hurt again!",
					tip = "At 55% he takes no damage until the 3 Infernal Wardstones die."}
			},
			softEnrage = {at = 1800, perMin = 0.08, maxMult = 2.0, text = "%s burns hotter with every minute!"},
			ref = {health = 18000000, heal = 1200, dps = 26000, uptime = 1, players = 10, limit = 2700}
		},
		["skaldra the rime queen"] = {
			label = "Skaldra", size = 2, element = "ice", difficulty = 0.2, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "rime_breath", label = "Rime Breath", kind = "line", halfWidth = 1, length = 14, share = 0.5,
					hit = "frost_nova", fallback = "CONST_ME_ICEAREA",
					tip = "A three-wide beam towards her target, wall to wall: step out sideways."},
				{key = "glacial_ring", label = "Glacial Ring", kind = "ring", inner = 3, outer = 8, share = 0.45,
					hit = "ice_shatter", fallback = "CONST_ME_ICEAREA",
					tip = "A ring of ice: hug her (inside 3 sqm) or run far out."}
			},
			timed = {
				{key = "absolute_zero", label = "Absolute Zero", kind = "los", hideMs = 3500, every = 50000, below = 0.8,
					share = 0.7, pillars = {{-4, -4}, {4, -4}, {-4, 4}, {4, 4}}, hit = "big_shock_frost_7",
					fallback = "CONST_ME_ICEAREA", text = "%s draws the cold into her! Hide behind a pillar!",
					tip = "Ice pillars rise round her: break line of sight behind one before the blast."}
			},
			ref = {health = 16000000, heal = 1200, dps = 26000, uptime = 1, players = 10, limit = 2700}
		},
		["the rotmother"] = {
			label = "The Rotmother", size = 2, element = "earth", difficulty = 0.2, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "creeping_bile", label = "Creeping Bile", kind = "follow", radius = 2, followMs = 1500, share = 0.45,
					hit = "toxic_burst", fallback = "CONST_ME_GREEN_RINGS",
					tip = "A circle follows her target, then stops: walk out once it stops moving."},
				{key = "spore_field", label = "Spore Field", kind = "puddles", count = 5, perPlayer = 0.3, maxCount = 12,
					radius = 1, share = 0.3, hit = "venom_splash", fallback = "CONST_ME_GREEN_RINGS",
					tip = "Spore patches all over the arena: find a clear tile."}
			},
			adds = {
				{at = 0.6, mode = "heal", perAdd = 0.004, type = WARD, name = "Plague Heart", count = 3, health = 300000,
					healthPerExtra = 0.05, text = "Plague Hearts pulse: they feed %s while they beat!",
					doneText = "The Plague Hearts are still.",
					tip = "At 60% three Plague Hearts heal her 0.4% each per 5 s: kill them first."}
			},
			debuff = {key = "festering", label = "Festering", perStack = 0.05, max = 8, everyMs = 2000, decayMs = 6000,
				tip = "Her hits stack Festering (+5% damage taken each): swap tanks or step away for a few seconds."},
			ref = {health = 22000000, heal = 2500, dps = 26000, uptime = 1, players = 10, limit = 2700}
		},
		["nyxareth the void archon"] = {
			label = "Nyxareth", size = 2, element = "death", difficulty = 0.25, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "void_cross", label = "Void Cross", kind = "cross", halfWidth = 1, share = 0.5,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA",
					tip = "Two beams through him, wall to wall: stand on a diagonal."}
			},
			timed = {
				{key = "event_horizon", label = "Event Horizon", kind = "soak", radius = 2, total = 1.6, min = 3,
					missShare = 0.6, every = 40000, below = 0.9, hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					groupOnly = true, text = "%s opens an Event Horizon! Stand in the circle together!",
					tip = "A circle opens: at least three players stand in it to split the hit; nobody in it hurts everyone."},
				{key = "oblivion", label = "Oblivion", kind = "channel", channelMs = 9000, every = 55000, below = 0.6,
					totemType = WARD, totemName = "Void Anchor", totemHealth = 120000, totemPerExtra = 0.05, totemMaxPlayers = 40, share = 0.6,
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s channels Oblivion! Destroy the Void Anchor!",
					tip = "A Void Anchor appears while he channels: kill it before the cast bar ends."}
			},
			ref = {health = 15000000, heal = 1200, dps = 26000, uptime = 1, players = 10, limit = 2700}
		},
		["vharok the blood colossus"] = {
			label = "Vharok", size = 2, element = "physical", difficulty = 0.2, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "crimson_cleave", label = "Crimson Cleave", kind = "cone", length = 6, spread = 4, share = 0.5,
					hit = "blunt_smash", fallback = "CONST_ME_DRAWBLOOD",
					tip = "A wide cone in front: only his target and those beside it should be there, and then step aside."},
				{key = "quake", label = "Quake", kind = "circle", radius = 4, share = 0.4, hit = "big_shock_blood_9",
					fallback = "CONST_ME_GROUNDSHAKER", tip = "Everything within 4 sqm of him: back off."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.15, type = WARD, name = "Blood Idol", count = 3, health = 350000,
					healthPerExtra = 0.05, text = "Blood Idols rise: %s grows stronger while they stand!",
					doneText = "The Blood Idols crumble.",
					tip = "At 50% three Blood Idols give him +15% damage each: kill them."}
			},
			debuff = {key = "hemorrhage", label = "Hemorrhage", perStack = 0.04, max = 10, everyMs = 2000, decayMs = 6000,
				tip = "His hits stack Hemorrhage (+4% damage taken each): swap tanks."},
			ref = {health = 24000000, heal = 3200, dps = 26000, uptime = 1, players = 10, limit = 2700}
		},

		-- ================================================================ Omen guardians (solo-able, 12 minutes)
		["sangrith the bloodmoon herald"] = {
			label = "Sangrith", size = 4, element = "physical", difficulty = 0.25, every = 9000,
			fair = {refLevel = 800},
			telegraphs = {
				{key = "red_crescent", label = "Red Crescent", kind = "cone", length = 6, spread = 3, share = 0.4,
					hit = "px197_crimson", fallback = "CONST_ME_DRAWBLOOD",
					tip = "A cone towards you: step around him."},
				{key = "blood_moon", label = "Blood Moon", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "bleeding", fallback = "CONST_ME_DRAWBLOOD",
					tip = "The red moon follows you, then stops: walk out of it."}
			},
			adds = {
				{at = 0.5, mode = "immune", type = WARD, name = "Bloodmoon Wardstone", count = 2, health = 25000,
					healthPerExtra = 1.0, text = "%s hides behind 2 Bloodmoon Wardstones!",
					doneText = "The wardstones crack: %s bleeds again!",
					tip = "At 50% he is immune until his 2 Wardstones die (about 10 s each alone)."}
			},
			ref = {health = 500000, heal = 355, dps = 2600, uptime = 0.75, players = 1, limit = 720, solo = true, weakDps = 1950}
		},
		["morvane the hollow crown"] = {
			label = "Morvane", size = 4, element = "death", difficulty = 0.25, every = 9000,
			fair = {refLevel = 800},
			telegraphs = {
				{key = "crown_cross", label = "Crown's Cross", kind = "cross", halfWidth = 1, share = 0.4,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Beams through him: stand on a diagonal."},
				{key = "hollow_ring", label = "Hollow Ring", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "shadow_hit", fallback = "CONST_ME_MORTAREA", tip = "A ring: hug him or run out past it."}
			},
			timed = {
				{key = "dirge", label = "Dirge of the Empty Throne", kind = "channel", channelMs = 10000, every = 60000,
					below = 0.75, totemType = WARD, totemName = "Hollow Totem", totemHealth = 12000, totemPerExtra = 1.0, totemMaxPlayers = 5,
					share = 0.5, hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s sings the Dirge! Destroy the Hollow Totem!",
					tip = "A Hollow Totem rises while he sings: kill it (about 8 s alone) before the cast ends."}
			},
			-- O710: health 533,800 = 500,000 x 1.0676, and the monster file 1,208,295 = 1,131,786 x 1.0676 (O982 re-fit; 1,198,500 = 1,122,619 x 1.0676 before). The floor of this profile (minHpMult
			-- 0.60, the weakest class's rule) binds, so the factor stays 0.60 and the solo kill was 293.6 s against the 313.5 s of the other Omen
			-- guardians (boss_length_model.py --party). The factor does not depend on the health, so the boss gets the health the plan needs
			ref = {health = 533800, heal = 355, dps = 2600, uptime = 0.75, players = 1, limit = 720, solo = true, weakDps = 1950}
		},
		["thalcyra the stormbound seer"] = {
			label = "Thalcyra", size = 4, element = "energy", difficulty = 0.25, every = 9000,
			fair = {refLevel = 800},
			telegraphs = {
				{key = "storm_marks", label = "Storm Marks", kind = "puddles", count = 3, onPlayers = 5, radius = 1,
					share = 0.35, hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA",
					tip = "Bolts on you and around: step off the marks."},
				{key = "sky_lance", label = "Sky Lance", kind = "line", halfWidth = 0, length = 12, share = 0.45,
					hit = "lightning_hit", fallback = "CONST_ME_ENERGYAREA", tip = "A line towards you: one step sideways."}
			},
			timed = {
				{key = "skyfall", label = "Skyfall", kind = "los", hideMs = 3500, every = 55000, below = 0.7, share = 0.6,
					pillars = {{-4, 0}, {4, 0}, {0, 4}}, hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA",
					text = "%s calls down the sky! Hide behind a pillar!",
					tip = "Stone pillars rise: put one between you and her before the sky falls."}
			},
			ref = {health = 500000, heal = 355, dps = 2600, uptime = 0.75, players = 1, limit = 720, solo = true, weakDps = 1950}
		},

		-- ================================================================ Ascended Omens and the Cinderheart (uber.lua)
		-- Their telegraphs, hazards, adds and Harvest stay uber.lua's (the shapes and pulses now come from the core);
		-- these profiles add the mechanics below. uber.lua's own enrage stays the hard one.
		["ascended sangrith"] = {
			label = "Sangrith", size = 4, element = "physical", difficulty = 0.4, ownTelegraphs = true,
			fair = {refLevel = 900},
			adds = {
				{at = 0.5, mode = "immune", type = WARD, name = "Sanguine Wardstone", count = 2, health = 45000,
					healthPerExtra = 1.0, text = "%s is warded by 2 Sanguine Wardstones!", doneText = "The wards fall!",
					tip = "At 50% he is immune until the 2 Sanguine Wardstones die."}
			},
			debuff = {key = "blood_price", label = "Blood Price", perStack = 0.04, max = 8, everyMs = 2500, decayMs = 6000,
				tip = "Every hit stacks Blood Price (+4% damage taken): step out for a few seconds to let it fall off."},
			ref = {health = 1200000, dps = 3000, uptime = 0.75, players = 1, limit = 840, solo = true, weakDps = 1950}
		},
		["ascended morvane"] = {
			label = "Morvane", size = 4, element = "death", difficulty = 0.4, ownTelegraphs = true,
			fair = {refLevel = 900},
			timed = {
				{key = "dirge", label = "Dirge of the Empty Throne", kind = "channel", channelMs = 9000, every = 60000,
					below = 0.8, totemType = WARD, totemName = "Hollow Totem", totemHealth = 15000, totemPerExtra = 1.0, totemMaxPlayers = 5,
					share = 0.6, hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s sings the Dirge! Destroy the Hollow Totem!", tip = "Kill the Hollow Totem before the cast ends."},
				{key = "crown_of_night", label = "Crown of Night", kind = "los", hideMs = 3500, every = 70000, below = 0.5,
					share = 0.6, pillars = {{-4, 0}, {4, 0}, {0, 5}}, hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s raises the Crown of Night! Hide behind a pillar!", tip = "Hide behind a pillar."}
			},
			ref = {health = 1200000, dps = 3000, uptime = 0.75, players = 1, limit = 840, solo = true, weakDps = 1950}
		},
		["ascended thalcyra"] = {
			label = "Thalcyra", size = 4, element = "energy", difficulty = 0.4, ownTelegraphs = true,
			fair = {refLevel = 900},
			timed = {
				{key = "skyfall", label = "Skyfall", kind = "los", hideMs = 3500, every = 60000, below = 0.8, share = 0.6,
					pillars = {{-4, 0}, {4, 0}, {0, 5}}, hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA",
					text = "%s calls down the sky! Hide behind a pillar!", tip = "Hide behind a pillar."},
				{key = "conduit", label = "Conduit", kind = "soak", radius = 2, total = 0.35, min = 1, missShare = 0.45,
					every = 45000, below = 0.6, hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA",
					text = "%s charges a Conduit! Stand in the circle!",
					tip = "Stand in the circle: alone you take 35% of your health, a party splits it; nobody in it: 45% to all."}
			},
			ref = {health = 1200000, dps = 3000, uptime = 0.75, players = 1, limit = 840, solo = true, weakDps = 1950}
		},
		["ysgrath the cinderheart"] = {
			label = "Ysgrath", size = 4, element = "fire", difficulty = 0.45, ownTelegraphs = true,
			fair = {refLevel = 1000},
			adds = {
				{at = 0.6, mode = "immune", type = WARD, name = "Cinder Wardstone", count = 3, health = 40000,
					healthPerExtra = 1.0, text = "%s draws 3 Cinder Wardstones about it!", doneText = "The Cinder Wardstones shatter!",
					tip = "At 60% it is immune until the 3 Cinder Wardstones die."}
			},
			timed = {
				{key = "last_light", label = "The Last Light", kind = "channel", channelMs = 9000, every = 60000, below = 0.3,
					totemType = WARD, totemName = "Ember Totem", totemHealth = 15000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.7,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s is gathering flame! Destroy the Ember Totem!", tip = "Kill the Ember Totem before the cast ends."}
			},
			debuff = {key = "cinderburn", label = "Cinderburn", perStack = 0.04, max = 8, everyMs = 2500, decayMs = 6000,
				tip = "Its hits stack Cinderburn (+4% damage taken): let it fall off between pulls."},
			ref = {health = 1650000, dps = 3000, uptime = 0.75, players = 1, limit = 1200, solo = true, weakDps = 1950}
		},

		-- ================================================================ rift guardians (light, by tier)
		-- one profile for every rift guardian (rift.lua attaches it with the rift's tier): circles and cones from tier
		-- 1, puddles from tier 8, a shield phase from tier 12. The difficulty is 0.04 x (tier - 1) x 0.5 (3.0 s at tier 1,
		-- 2.6 s at tier 15).
		rift_guardian = {
			label = "The guardian", size = 4, element = "physical", difficulty = 0, tierDifficulty = 0.02, every = 11000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "guardian_slam", label = "Guardian Slam", kind = "circle", radius = 2, share = 0.3,
					hit = "blunt_smash", fallback = "CONST_ME_GROUNDSHAKER", tip = "Back away from the guardian."},
				{key = "guardian_sweep", label = "Guardian Sweep", kind = "cone", length = 5, spread = 2, share = 0.3,
					hit = "blunt_smash", fallback = "CONST_ME_GROUNDSHAKER", tip = "Step to its side."},
				{key = "rift_scatter", label = "Rift Scatter", kind = "puddles", count = 2, onPlayers = 5, radius = 1,
					share = 0.25, minTier = 8, hit = "shadow_hit", fallback = "CONST_ME_MORTAREA",
					tip = "Tier 8+: marks under you: step off."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.6, minTier = 12, type = WARD, name = "Rift Anchor", count = 2,
					health = 30000, healthPerExtra = 1.0, text = "%s anchors itself: kill the 2 Rift Anchors!",
					doneText = "The anchors break!", tip = "Tier 12+: at 50% it takes 60% less damage until 2 Rift Anchors die."}
			},
			ref = {health = 300000, dps = 2180, uptime = 0.8, players = 1, solo = true, tier = 15}
		},

		-- ================================================================ the Hollow Vault (dungeon, solo, 30 minutes)
		["vault keeper ossrim"] = {
			label = "Ossrim", size = 2, element = "physical", difficulty = 0.1, every = 10000,
			fair = {refLevel = 800},
			telegraphs = {
				{key = "vault_slam", label = "Vault Slam", kind = "circle", radius = 3, share = 0.4, hit = "big_shock_blood_9",
					fallback = "CONST_ME_GROUNDSHAKER", tip = "Everything within 3 sqm: back off."},
				{key = "rolling_stones", label = "Rolling Stones", kind = "line", halfWidth = 1, length = 10, share = 0.35,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "A three-wide line towards you: sidestep."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.75, type = WARD, name = "Vault Warden", count = 2, health = 40000,
					healthPerExtra = 0, text = "%s seals the vault: break the 2 Vault Wardens!", doneText = "The seal breaks!",
					tip = "At 50% he takes 75% less damage until the 2 Vault Wardens die."}
			},
			ref = {health = 326500, dps = 2180, uptime = 1, players = 1, limit = 900, solo = true}
		},

		-- ================================================================ the generated dungeons 6-9 (solo, 15 minutes)
		-- ref: the boss's health from areagen_config.lua (difficulty 1) and the band's one-target damage at the dungeon's
		-- level + 25 (server/README.md "Solo kill times": 2,600 at 1000, the same slope above)
		["ossivane the gravecage"] = {
			label = "Ossivane", size = 2, element = "death", difficulty = 0.15, every = 10000,
			fair = {refLevel = 1000},
			telegraphs = {
				{key = "grave_slam", label = "Grave Slam", kind = "circle", radius = 3, share = 0.4, hit = "shadow_eruption",
					fallback = "CONST_ME_MORTAREA", tip = "Everything within 3 sqm: back off."},
				{key = "rib_cage", label = "Rib Cage", kind = "ring", inner = 2, outer = 6, share = 0.35, hit = "shadow_hit",
					fallback = "CONST_ME_MORTAREA", tip = "A ring of ribs: hug him or run out past it."}
			},
			adds = {
				{at = 0.5, mode = "immune", type = WARD, name = "Marrow Reliquary", count = 2, health = 40000,
					healthPerExtra = 0, text = "%s hides in its ribs: break the 2 Marrow Reliquaries!",
					doneText = "The reliquaries crack: %s can be hurt again!",
					tip = "At 50% he takes no damage until the 2 Marrow Reliquaries die (about 15 s each alone)."}
			},
			debuff = {key = "grave_dust", label = "Grave Dust", perStack = 0.03, max = 8, everyMs = 2500, decayMs = 6000,
				tip = "His hits stack Grave Dust (+3% damage taken each): step away now and then."},
			ref = {health = 399000, dps = 2660, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["forgewarden kharzun"] = {
			label = "Kharzun", size = 2, element = "fire", difficulty = 0.2, every = 9500,
			fair = {refLevel = 1300},
			telegraphs = {
				{key = "molten_cleave", label = "Molten Cleave", kind = "cone", length = 6, spread = 3, share = 0.4,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "A cone towards you: step to his side."},
				{key = "slag_rain", label = "Slag Rain", kind = "puddles", count = 4, onPlayers = 4, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Molten slag lands on you and around: step off."}
			},
			timed = {
				{key = "furnace_heart", label = "Furnace Heart", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					-- Keep the dungeon's five-player balance curve (O703), even when the entrance is solo.
					totemType = WARD, totemName = "Bellows Totem", totemHealth = 15000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s stokes the Furnace Heart! Destroy the Bellows Totem!",
					tip = "A Bellows Totem rises while he stokes the furnace: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 507000, dps = 3383, uptime = 1, players = 1, limit = 900, solo = true}
		},
		-- the leveling dungeons (O1174): two or three simple calls each, the numbers of the deep ones in small
		["mogrim the lampeater"] = {
			label = "Mogrim", size = 2, element = "fire", difficulty = 0.15, every = 10000,
			fair = {refLevel = 50},
			telegraphs = {
				{key = "flame_belch", label = "Flame Belch", kind = "cone", length = 5, spread = 2, share = 0.3,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "He belches the fire he ate: step to his side."},
				{key = "lamp_shards", label = "Lamp Shards", kind = "puddles", count = 2, onPlayers = 1, radius = 1, share = 0.25,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Burning lamps fall on you and beside you: step off."}
			},
			ref = {health = 33000, dps = 221, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["abbess moldra the overgrown"] = {
			label = "Moldra", size = 2, element = "earth", difficulty = 0.15, every = 10000,
			fair = {refLevel = 100},
			telegraphs = {
				{key = "spore_ring", label = "Spore Ring", kind = "ring", inner = 2, outer = 5, share = 0.35, hit = "venom_splash",
					fallback = "CONST_ME_GREEN_RINGS", tip = "A ring of spores: stand close to her or far away."},
				{key = "root_line", label = "Creeping Root", kind = "shot", halfWidth = 1, length = 8, stepMs = 250, share = 0.3,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "A root runs towards you, tile by tile: sidestep."}
			},
			debuff = {key = "mould", label = "Mould", perStack = 0.03, max = 5, everyMs = 2500, decayMs = 6000,
				tip = "Her blows stack Mould (+3% damage taken each): step away now and then."},
			ref = {health = 56000, dps = 377, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["prior aldemar the ashless"] = {
			label = "Aldemar", size = 1, element = "death", difficulty = 0.2, every = 9500,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "cold_cross", label = "Cold Cross", kind = "cross", halfWidth = 1, share = 0.35, hit = "shadow_eruption",
					fallback = "CONST_ME_MORTAREA", tip = "Cold runs through him in a cross: stand on a diagonal."},
				{key = "noose", label = "Noose", kind = "follow", radius = 2, followMs = 1500, share = 0.35, hit = "shadow_hit",
					fallback = "CONST_ME_MORTAREA", tip = "It follows you, then stops: walk out."}
			},
			timed = {
				{key = "last_hearth", label = "Last Hearth", kind = "soak", radius = 2, total = 0.3, min = 1, missShare = 0.4,
					every = 45000, below = 0.8, hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA",
					text = "%s puts out the Last Hearth! Stand in the circle!",
					tip = "Stand in the circle: alone you take 30% of your health; nobody in it: 40% to all."}
			},
			ref = {health = 163000, dps = 1100, uptime = 1, players = 1, limit = 900, solo = true}
		},
		-- the dungeons 14-16 (O1203)
		["gaoler karrow the keyless"] = {
			label = "Karrow", size = 2, element = "death", difficulty = 0.2, every = 9500,
			fair = {refLevel = 400},
			telegraphs = {
				{key = "gaol_charge", label = "Gaol Charge", kind = "line", halfWidth = 1, length = 9, share = 0.35, hit = "shadow_eruption",
					fallback = "CONST_ME_MORTAREA", tip = "He lowers his lance along a line: sidestep."},
				{key = "crow_storm", label = "Crow Storm", kind = "circle", radius = 3, share = 0.35, hit = "shadow_hit",
					fallback = "CONST_ME_MORTAREA", tip = "Crows circle him: get 3 tiles away."}
			},
			debuff = {key = "shackles", label = "Shackles", perStack = 0.03, max = 6, everyMs = 2500, decayMs = 6000,
				tip = "His blows stack Shackles (+3% damage taken each): step away now and then."},
			ref = {health = 230000, dps = 1535, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["ysmera the shroudmother"] = {
			label = "Ysmera", size = 2, element = "earth", difficulty = 0.2, every = 9500,
			fair = {refLevel = 700},
			telegraphs = {
				{key = "web_spray", label = "Web Spray", kind = "cone", length = 6, spread = 3, share = 0.35, hit = "venom_splash",
					fallback = "CONST_ME_GREEN_RINGS", tip = "She spits a cone of web: step to her side."},
				{key = "falling_eggs", label = "Falling Eggs", kind = "puddles", count = 3, onPlayers = 1, radius = 1, share = 0.3,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "Eggs fall on you and beside you: step off."}
			},
			adds = {
				{at = 0.5, mode = "immune", type = WARD, name = "Silk Anchor", count = 2, health = 44000,
					healthPerExtra = 0, text = "%s hides in her silk: break the 2 Silk Anchors!",
					doneText = "The anchors snap: %s can be hurt again!",
					tip = "At 50% she takes no damage until the 2 Silk Anchors die (about 15 s each alone)."}
			},
			ref = {health = 445000, dps = 2966, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["cerevane the waxen host"] = {
			label = "Cerevane", size = 2, element = "fire", difficulty = 0.2, every = 9500,
			fair = {refLevel = 1150},
			telegraphs = {
				{key = "candle_cross", label = "Candle Cross", kind = "cross", halfWidth = 1, share = 0.4, hit = "fire_explosion",
					fallback = "CONST_ME_FIREAREA", tip = "Fire runs through him in a cross: stand on a diagonal."},
				{key = "dripping_wax", label = "Dripping Wax", kind = "follow", radius = 2, followMs = 1500, share = 0.35, hit = "meteor_strike",
					fallback = "CONST_ME_FIREAREA", tip = "It follows you, then stops: walk out."}
			},
			timed = {
				{key = "last_toast", label = "Last Toast", kind = "soak", radius = 2, total = 0.3, min = 1, missShare = 0.4,
					every = 45000, below = 0.8, hit = "fire_explosion", fallback = "CONST_ME_FIREAREA",
					text = "%s raises the Last Toast! Stand in the circle!",
					tip = "Stand in the circle: alone you take 30% of your health; nobody in it: 40% to all."}
			},
			ref = {health = 904000, dps = 6024, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["vaelith the fallen seraph"] = {
			label = "Vaelith", size = 2, element = "holy", difficulty = 0.2, every = 9500,
			fair = {refLevel = 1600},
			telegraphs = {
				{key = "fallen_cross", label = "Fallen Cross", kind = "cross", halfWidth = 1, share = 0.4, hit = "holy_hit",
					fallback = "CONST_ME_HOLYAREA", tip = "Beams of light through her: stand on a diagonal."},
				{key = "judgement", label = "Judgement", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "big_lightning_burst_7", fallback = "CONST_ME_HOLYAREA", tip = "It follows you, then stops: walk out."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.7, type = WARD, name = "Gilded Ward", count = 2, health = 60000,
					healthPerExtra = 0, text = "%s raises 2 Gilded Wards!", doneText = "The wards fall!",
					tip = "At 50% she takes 70% less damage until the 2 Gilded Wards die."}
			},
			timed = {
				{key = "last_hymn", label = "Last Hymn", kind = "soak", radius = 2, total = 0.35, min = 1, missShare = 0.45,
					every = 45000, below = 0.8, hit = "holy_hit", fallback = "CONST_ME_HOLYAREA",
					text = "%s sings the Last Hymn! Stand in the circle!",
					tip = "Stand in the circle: alone you take 35% of your health; nobody in it: 45% to all."}
			},
			ref = {health = 615000, dps = 4106, uptime = 1, players = 1, limit = 900, solo = true}
		},
		["azhkarrath the chained wyrm"] = {
			label = "Azhkarrath", size = 4, element = "fire", difficulty = 0.25, every = 9000,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "pyre_breath", label = "Pyre Breath", kind = "line", halfWidth = 1, length = 12, share = 0.45,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "A three-wide beam towards you: sidestep."},
				{key = "chain_lash", label = "Chain Lash", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "big_shock_blood_9", fallback = "CONST_ME_GROUNDSHAKER", tip = "Her chains sweep a ring: hug her or run out."},
				{key = "ashfall", label = "Ashfall", kind = "puddles", count = 4, onPlayers = 4, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Burning ash on you and around: step off."}
			},
			adds = {
				{at = 0.4, mode = "immune", type = WARD, name = "Pyre Chain", count = 3, health = 40000, healthPerExtra = 0,
					text = "%s pulls on her chains: break the 3 Pyre Chains!", doneText = "The chains snap: %s can be hurt again!",
					tip = "At 40% she takes no damage until the 3 Pyre Chains die (about 8 s each alone)."}
			},
			timed = {
				{key = "throne_inferno", label = "Throne Inferno", kind = "los", hideMs = 3500, every = 60000, below = 0.7,
					share = 0.6, pillars = {{-5, 0}, {5, 0}, {0, 6}}, hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s fills the hall with fire! Hide behind a pillar!",
					tip = "Pillars rise round the throne: put one between you and her before the fire."}
			},
			ref = {health = 760000, dps = 5070, uptime = 1, players = 1, limit = 900, solo = true}
		},

		-- ================================================================ the bosses that had only their file's attacks (O1102)
		-- the hunt bosses are short fights: two marks, no totem. ref: the health of the game (the file's x the engine's level factor), the
		-- file's heal, the median class at the level on a boss (tools/boss_length_model.py HUNT_BOSSES holds them, O1146)
		["hollow rider"] = {
			label = "Hollow Rider", size = 2, element = "death", difficulty = 0.15, every = 10000,
			fair = {refLevel = 390},
			telegraphs = {
				{key = "reaping_arc", label = "Reaping Arc", kind = "cone", length = 5, spread = 3, share = 0.35,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "The scythe sweeps towards you: step to its side."},
				{key = "grave_gallop", label = "Grave Gallop", kind = "line", halfWidth = 1, length = 9, share = 0.35,
					hit = "big_shock_blood_9", fallback = "CONST_ME_GROUNDSHAKER", tip = "The horse tramples a straight lane towards you: sidestep."}
			},
			ref = {health = 163212, heal = 43, dps = 1381, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["vharzul the verdant eye"] = {
			label = "Vharzul", size = 2, element = "earth", difficulty = 0.2, every = 10000,
			fair = {refLevel = 700},
			telegraphs = {
				{key = "verdant_gaze", label = "Verdant Gaze", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "big_nova_poison_7", fallback = "CONST_ME_SMALLPLANTS", tip = "The eye follows you, then locks: walk out."},
				{key = "scorched_pools", label = "Scorched Pools", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "The pools of the rift boil over on you and around: step off."}
			},
			ref = {health = 593280, heal = 83, dps = 2780, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		-- the band bosses of the waystone maps (waystone_endgame_config.lua bandBosses; one a band, from tier 5 to 25)
		["gravewatch ulrim"] = {
			label = "Ulrim", size = 2, element = "death", difficulty = 0.25, every = 9500,
			fair = {refLevel = 1500},
			telegraphs = {
				{key = "watchmans_round", label = "Watchman's Round", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "A ring of graves opens round him: hug him or run out past it."},
				{key = "lantern_fall", label = "Lantern Fall", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3,
					hit = "ice_shatter", fallback = "CONST_ME_ICEAREA", tip = "Cold lanterns drop on you and around: step off."}
			},
			timed = {
				{key = "last_watch", label = "Last Watch", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					totemType = WARD, totemName = "Watch Bell", totemHealth = 35000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s rings the Last Watch! Destroy the Watch Bell!",
					tip = "A Watch Bell rises while he rings: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 973000, heal = 0, dps = 7601, uptime = 0.85, players = 1, limit = 600, solo = true}
		},
		["sister morvane of cinders"] = {
			label = "Sister Morvane", size = 2, element = "fire", difficulty = 0.25, every = 9500,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "cinder_procession", label = "Cinder Procession", kind = "shot", count = 5, onPlayers = 1, length = 12, stepMs = 300,
					share = 0.35, hit = "fire_explosion", fallback = "CONST_ME_FIREAREA",
					tip = "Embers march out of her along five lines, one towards you: stand between them."},
				{key = "burning_psalm", label = "Burning Psalm", kind = "cross", halfWidth = 1, share = 0.4,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Fire runs out of her in a cross: stand on a diagonal."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.6, type = WARD, name = "Votive Pyre", count = 2, health = 90000,
					healthPerExtra = 0, text = "%s kneels between 2 Votive Pyres: put them out!", doneText = "The pyres go out!",
					tip = "At 50% she takes 60% less damage until the 2 Votive Pyres die (about 8 s each alone)."}
			},
			ref = {health = 1557000, heal = 0, dps = 10908, uptime = 0.85, players = 1, limit = 600, solo = true}
		},
		["the hollow colossus"] = {
			label = "The Colossus", size = 2, element = "physical", difficulty = 0.3, every = 9500,
			fair = {refLevel = 2500},
			telegraphs = {
				{key = "colossal_step", label = "Colossal Step", kind = "follow", radius = 2, followMs = 1500, share = 0.4,
					hit = "big_shock_blood_9", fallback = "CONST_ME_GROUNDSHAKER", tip = "Its shadow follows you, then the foot falls: walk out."},
				{key = "falling_masonry", label = "Falling Masonry", kind = "puddles", count = 5, onPlayers = 1, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_GROUNDSHAKER", tip = "Stones break off on you and around: step off."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.12, type = WARD, name = "Hollow Keystone", count = 3, health = 60000,
					healthPerExtra = 0, text = "%s draws on 3 Hollow Keystones: break them!", doneText = "The keystones crack!",
					tip = "At 50% it hits 12% harder for each living Hollow Keystone (about 5 s each alone)."}
			},
			ref = {health = 2128000, heal = 0, dps = 13536, uptime = 0.85, players = 1, limit = 600, solo = true}
		},
		["vharkul the embered tyrant"] = {
			label = "Vharkul", size = 2, element = "fire", difficulty = 0.33, every = 9000,
			fair = {refLevel = 2500},
			phases = {
				{at = 0.5, element = "death", hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s burns out: the ember turns to void!"}
			},
			telegraphs = {
				{key = "tyrants_breath", label = "Tyrant's Breath", kind = "cone", length = 6, spread = 3, share = 0.4, phases = {1},
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "Phase 1: a cone of embers towards you: step to his side."},
				{key = "ember_crown", label = "Ember Crown", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA", tip = "A burning crown round him: hug him or run out past it."},
				{key = "ashen_verdict", label = "Ashen Verdict", kind = "lines", count = 3, share = 0.35, phases = {2},
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Phase 2: the void judges along three lines: stand between them."}
			},
			timed = {
				{key = "tyrants_decree", label = "Tyrant's Decree", kind = "channel", channelMs = 9000, every = 60000, below = 0.5,
					totemType = WARD, totemName = "Embered Decree", totemHealth = 65000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.55,
					hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s speaks his Decree! Destroy the Embered Decree!",
					tip = "Below 50% an Embered Decree rises while he speaks: kill it (about 5 s alone) before the cast ends."}
			},
			softEnrage = {at = 300, perMin = 0.1, maxMult = 1.6, text = "%s loses patience: every minute he hits harder!"},
			ref = {health = 2432000, heal = 0, dps = 13536, uptime = 0.85, players = 1, limit = 600, solo = true}
		},
		-- the realm bosses (realmwar_config.lua boss): open ground, many players; the reference is five of level 2000
		["fallen seraph"] = {
			label = "The Seraph", size = 4, radius = 12, element = "holy", difficulty = 0.25, every = 9500,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "broken_halo", label = "Broken Halo", kind = "ring", inner = 3, outer = 8, share = 0.4,
					hit = "holy_hit", fallback = "CONST_ME_HOLYAREA", tip = "The halo falls in a ring: hug the Seraph or run far out."},
				{key = "rotten_feathers", label = "Rotten Feathers", kind = "puddles", count = 5, perPlayer = 0.4, maxCount = 14, onPlayers = 5,
					radius = 1, share = 0.3, hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Rotten feathers land on five players and around: step off."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.6, type = WARD, name = "Halo Fragment", count = 3, health = 200000,
					healthPerExtra = 0.1, text = "%s gathers 3 Halo Fragments: break them!", doneText = "The halo is broken again!",
					tip = "At 50% it takes 60% less damage until the 3 Halo Fragments die."}
			},
			softEnrage = {at = 600, perMin = 0.08, maxMult = 1.6, text = "%s forgets mercy: every minute it hits harder!"},
			ref = {health = 15997000, heal = 250, dps = 54540, uptime = 0.85, players = 5, limit = 1800}
		},
		["lord of the pit"] = {
			label = "The Pit Lord", size = 4, radius = 12, element = "fire", difficulty = 0.25, every = 9500,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "pit_eruption", label = "Pit Eruption", kind = "cross", halfWidth = 1, share = 0.4,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA", tip = "Lava runs out in a cross: stand on a diagonal."},
				{key = "bone_slag", label = "Bone Slag", kind = "puddles", count = 5, perPlayer = 0.4, maxCount = 14, onPlayers = 5,
					radius = 1, share = 0.3, hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Molten bone lands on five players and around: step off."}
			},
			timed = {
				{key = "throne_toll", label = "Throne Toll", kind = "channel", channelMs = 9000, every = 60000, below = 0.8,
					totemType = WARD, totemName = "Toll Skull", totemHealth = 50000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA",
					text = "%s calls the Throne Toll! Destroy the Toll Skull!",
					tip = "A Toll Skull rises while he calls: kill it together before the cast ends."}
			},
			softEnrage = {at = 600, perMin = 0.08, maxMult = 1.6, text = "%s wants his toll: every minute he hits harder!"},
			ref = {health = 15997000, heal = 250, dps = 54540, uptime = 0.85, players = 5, limit = 1800}
		},
		["chaos angel"] = {
			label = "The Angel", size = 4, radius = 12, element = "holy", difficulty = 0.25, every = 9500,
			fair = {refLevel = 2000},
			phases = {
				{at = 0.5, element = "fire", hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s turns its other face: Heaven falls to Hell!"}
			},
			telegraphs = {
				{key = "one_wing", label = "One Wing", kind = "cone", length = 8, spread = 3, share = 0.4,
					hit = "holy_hit", fallback = "CONST_ME_HOLYAREA", tip = "The one wing beats towards you: step to its side."},
				{key = "split_heaven", label = "Split Heaven", kind = "lines", count = 4, share = 0.35, phases = {1},
					hit = "lightning_strike", fallback = "CONST_ME_HOLYAREA", tip = "First half: light falls along four lines: stand between them."},
				{key = "split_hell", label = "Split Hell", kind = "ring", inner = 3, outer = 8, share = 0.4, phases = {2},
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "Second half: a ring of fire: hug the Angel or run far out."}
			},
			softEnrage = {at = 600, perMin = 0.08, maxMult = 1.6, text = "%s drowns in chaos: every minute it hits harder!"},
			ref = {health = 15997000, heal = 250, dps = 54540, uptime = 0.85, players = 5, limit = 1800}
		},

		-- ================================================================ generated areas' bosses (open world)
		["the emberdeep maw"] = {
			label = "The Maw", size = 2, element = "fire", difficulty = 0.15, every = 10000,
			fair = {refLevel = 1000},
			telegraphs = {
				{key = "magma_cone", label = "Magma Spew", kind = "cone", length = 6, spread = 3, share = 0.4,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "Step to its side."},
				{key = "ember_rain", label = "Ember Rain", kind = "puddles", count = 4, onPlayers = 4, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Step off the circles."}
			},
			ref = {health = 1640000, dps = 2600, uptime = 1, players = 1, solo = true}
		},
		["the ossuary warden"] = {
			label = "The Warden", size = 2, element = "death", difficulty = 0.15, every = 10000,
			fair = {refLevel = 1100},
			telegraphs = {
				{key = "bone_ring", label = "Bone Ring", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Hug it or run out past the ring."}
			},
			timed = {
				{key = "bone_requiem", label = "Bone Requiem", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					totemType = WARD, totemName = "Bone Totem", totemHealth = 12000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s chants the Bone Requiem! Destroy the Bone Totem!", tip = "Kill the Bone Totem in time."}
			},
			ref = {health = 1730000, dps = 2600, uptime = 1, players = 1, solo = true}
		},
		["cinderwing"] = {
			label = "Cinderwing", size = 2, element = "fire", difficulty = 0.15, every = 10000,
			fair = {refLevel = 1200},
			telegraphs = {
				{key = "cinder_breath", label = "Cinder Breath", kind = "line", halfWidth = 1, length = 12, share = 0.45,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "A beam towards you: sidestep."},
				{key = "falling_ash", label = "Falling Ash", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "big_meteor_fire_7", fallback = "CONST_ME_FIREAREA", tip = "It follows you, then stops: walk out."}
			},
			ref = {health = 1700000, dps = 2600, uptime = 1, players = 1, solo = true}
		},

		-- ================================================================ the act bosses of the campaign (open world, solo; O966)
		-- one player at the top of the zone's band (the file's <level min max>), 150 s for the median class at 85% uptime: ref
		-- health = the file health x the engine's level factor (1 + 0.0074 x level), dps = tools/boss_length_model.py one_target(level)
		-- of today, held by its CAMPAIGN_BOSSES check (server/README.md "Act bosses of the campaign (O966)")
		["the well ghoul"] = {
			label = "O Carniçal", size = 1, radius = 15, element = "death", difficulty = 0.1, every = 11000,
			fair = {refLevel = 15},
			telegraphs = {
				{key = "bile_spew", label = "Bile Spew", kind = "line", halfWidth = 0, length = 6, share = 0.3,
					hit = "venom_splash", fallback = "CONST_ME_GREEN_RINGS", tip = "A jet of bile towards you: step to its side."},
				{key = "well_stones", label = "Well Stones", kind = "puddles", count = 2, onPlayers = 1, radius = 1, share = 0.3,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "It shakes the well: stones fall on you and beside you, step off."}
			},
			debuff = {key = "grave_rot", label = "Grave Rot", perStack = 0.03, max = 5, everyMs = 2500, decayMs = 6000,
				tip = "Its bites stack Grave Rot (+3% damage taken each): step away now and then."},
			ref = {health = 5401, heal = 0, dps = 42, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["grael"] = {
			label = "Grael", size = 1, radius = 15, element = "physical", difficulty = 0.15, every = 10000,
			fair = {refLevel = 80},
			telegraphs = {
				{key = "tithe_cleave", label = "Tithe Cleave", kind = "cone", length = 5, spread = 2, share = 0.35,
					hit = "blunt_smash", fallback = "CONST_ME_GROUNDSHAKER", tip = "A cleave towards you: step to his side."},
				{key = "coin_rain", label = "Coin Rain", kind = "puddles", count = 3, onPlayers = 1, radius = 1, share = 0.3,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "Weighed coins fall on you and around: step off."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.6, type = WARD, name = "Tithe Coffer", count = 2, health = 2400,
					healthPerExtra = 0, text = "%s guards the tithe: break the 2 Tithe Coffers!", doneText = "The coffers burst!",
					tip = "At 50% he takes 60% less damage until the 2 Tithe Coffers die (about 10 s each alone)."}
			},
			ref = {health = 30659, heal = 0, dps = 240, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["velkara"] = {
			label = "Velkara", size = 1, radius = 15, element = "death", difficulty = 0.15, every = 10000,
			fair = {refLevel = 180},
			telegraphs = {
				{key = "profane_cross", label = "Profane Cross", kind = "cross", halfWidth = 1, share = 0.35, hit = "shadow_eruption",
					fallback = "CONST_ME_MORTAREA", tip = "Beams of death through her: stand on a diagonal."},
				{key = "censer_ring", label = "Censer Ring", kind = "ring", inner = 2, outer = 5, share = 0.35, hit = "shadow_hit",
					fallback = "CONST_ME_MORTAREA", tip = "Her censer swings a ring: hug her or run out past it."}
			},
			timed = {
				{key = "last_rites", label = "Last Rites", kind = "soak", radius = 2, total = 0.3, min = 1, missShare = 0.4,
					every = 45000, below = 0.8, hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA",
					text = "%s reads the Last Rites! Stand in the circle!",
					tip = "Stand in the circle: alone you take 30% of your health; nobody in it: 40%."}
			},
			ref = {health = 74153, heal = 0, dps = 583, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["ithrael"] = {
			label = "Ithrael", size = 2, radius = 15, element = "holy", difficulty = 0.2, every = 10000,
			fair = {refLevel = 240},
			telegraphs = {
				{key = "falling_feathers", label = "Falling Feathers", kind = "puddles", count = 4, onPlayers = 1, radius = 1,
					share = 0.3, hit = "holy_hit", fallback = "CONST_ME_HOLYAREA", tip = "Burning feathers land on you and around: step off."},
				{key = "fallen_judgement", label = "Fallen Judgement", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "big_meteor_fire_7", fallback = "CONST_ME_FIREAREA", tip = "It follows you, then stops: walk out."}
			},
			timed = {
				{key = "seraph_pyre", label = "Seraph's Pyre", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					totemType = WARD, totemName = "Pyre Censer", totemHealth = 3500, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s lights the Seraph's Pyre! Destroy the Pyre Censer!",
					tip = "A Pyre Censer rises while he burns: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 99914, heal = 0, dps = 784, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["malchior"] = {
			label = "Malchior", size = 2, radius = 15, element = "physical", difficulty = 0.2, every = 10000,
			fair = {refLevel = 300},
			telegraphs = {
				{key = "legion_charge", label = "Legion Charge", kind = "line", halfWidth = 1, length = 10, share = 0.4,
					hit = "big_shock_blood_9", fallback = "CONST_ME_GROUNDSHAKER", tip = "He charges a three-wide line towards you: sidestep."},
				{key = "spear_volley", label = "Spear Volley", kind = "shot", count = 3, onPlayers = 3, length = 14, stepMs = 150,
					share = 0.35, hit = "earth_spikes", fallback = "CONST_ME_STONES",
					tip = "He throws three spears, the first at you: leave their lines before they come."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.12, type = WARD, name = "War Banner", count = 3, health = 5000,
					healthPerExtra = 0, text = "%s plants 3 War Banners: tear them down!", doneText = "The banners fall!",
					tip = "At 50% he hits 12% harder for each living War Banner (about 5 s each alone)."}
			},
			softEnrage = {at = 240, perMin = 0.08, maxMult = 1.5, text = "%s calls the Legion: every minute he hits harder!"},
			ref = {health = 126776, heal = 0, dps = 994, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["thraxas"] = {
			label = "Thraxas", size = 2, radius = 15, element = "fire", difficulty = 0.2, every = 9500,
			fair = {refLevel = 365},
			telegraphs = {
				{key = "forge_breath", label = "Forge Breath", kind = "cone", length = 6, spread = 3, share = 0.4,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "A cone of forge fire towards you: step to his side."},
				{key = "slag_rain", label = "Slag Rain", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3,
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Molten slag lands on you and around: step off."}
			},
			timed = {
				{key = "hellforge", label = "Hellforge", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					totemType = WARD, totemName = "Hellforge Anvil", totemHealth = 5500, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA",
					text = "%s fires the Hellforge! Destroy the Hellforge Anvil!",
					tip = "A Hellforge Anvil rises while he forges: kill it (about 4 s alone) before the cast ends."}
			},
			debuff = {key = "molten_brand", label = "Molten Brand", perStack = 0.04, max = 6, everyMs = 2500, decayMs = 6000,
				tip = "His hammer stacks Molten Brand (+4% damage taken each): step away now and then."},
			ref = {health = 161993, heal = 0, dps = 1271, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		-- the final boss: three phases (G.update `phases`): fire, from 66% holy, from 33% void (death); each mechanic names its phases
		["caelith"] = {
			label = "Caelith", size = 2, radius = 15, element = "fire", difficulty = 0.25, every = 9500,
			fair = {refLevel = 400},
			phases = {
				{at = 0.66, element = "holy", hit = "holy_hit", fallback = "CONST_ME_HOLYAREA",
					text = "%s burns white: the flame turns holy!"},
				{at = 0.33, element = "death", hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s loses its face: the flame turns to void!"}
			},
			telegraphs = {
				{key = "flame_cone", label = "Bearer's Flame", kind = "cone", length = 6, spread = 3, share = 0.4, phases = {1},
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "Phase 1: a cone of fire towards you: step to its side."},
				{key = "cinder_fall", label = "Cinder Fall", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3,
					phases = {1}, hit = "meteor_strike", fallback = "CONST_ME_FIREAREA",
					tip = "Phase 1: burning cinders on you and around: step off."},
				{key = "white_cross", label = "White Cross", kind = "cross", halfWidth = 1, share = 0.4, phases = {2},
					hit = "holy_hit", fallback = "CONST_ME_HOLYAREA", tip = "Phase 2: beams of light through it: stand on a diagonal."},
				{key = "faceless_gaze", label = "Faceless Gaze", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					phases = {2}, hit = "big_lightning_burst_7", fallback = "CONST_ME_HOLYAREA",
					tip = "Phase 2: it follows you, then stops: walk out."},
				{key = "void_ring", label = "Void Ring", kind = "ring", inner = 2, outer = 6, share = 0.4, phases = {3},
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA", tip = "Phase 3: a ring of void: hug it or run out past it."},
				{key = "void_rays", label = "Void Rays", kind = "lines", count = 3, share = 0.35,
					phases = {3}, hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA",
					tip = "Phase 3: rays of void along three lines: stand between them."}
			},
			timed = {
				{key = "faceless_rite", label = "Faceless Rite", kind = "channel", channelMs = 9000, every = 45000, phases = {3},
					totemType = WARD, totemName = "Faceless Idol", totemHealth = 6500, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.55,
					hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s begins the Faceless Rite! Destroy the Faceless Idol!",
					tip = "Phase 3: a Faceless Idol rises while it chants: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 181636, heal = 0, dps = 1425, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		-- the chapter bosses of the Reaches (O1083, the post-campaign): the act bosses' rules, 150 s alone at the level
		["orvhast the moonless"] = {
			label = "Orvhast", size = 2, radius = 15, element = "ice", difficulty = 0.25, every = 9500,
			fair = {refLevel = 1000},
			telegraphs = {
				{key = "moonless_ring", label = "Moonless Ring", kind = "ring", inner = 2, outer = 6, share = 0.4,
					hit = "frost_nova", fallback = "CONST_ME_ICEAREA", tip = "A ring of black frost: hug him or run out past it."},
				{key = "falling_night", label = "Falling Night", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3,
					hit = "ice_shatter", fallback = "CONST_ME_ICEAREA", tip = "Pieces of the night fall on you and around: step off."}
			},
			timed = {
				{key = "long_night", label = "Long Night", kind = "channel", channelMs = 9000, every = 60000, below = 0.7,
					totemType = WARD, totemName = "Snuffed Lantern", totemHealth = 24000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5,
					hit = "big_shock_frost_7", fallback = "CONST_ME_ICEAREA",
					text = "%s calls the Long Night! Destroy the Snuffed Lantern!",
					tip = "A Snuffed Lantern rises while he calls: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 669643, heal = 0, dps = 5252, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["serravine the shattered pane"] = {
			label = "Serravine", size = 2, radius = 15, element = "energy", difficulty = 0.25, every = 9500,
			fair = {refLevel = 1500},
			telegraphs = {
				{key = "shard_lines", label = "Shard Lines", kind = "shot", count = 3, onPlayers = 3, length = 20, bounce = 1,
					stepMs = 150, share = 0.35, hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA",
					tip = "Three shards fly out and turn back off the walls: stay off the marked tiles until they are gone."},
				{key = "broken_mirror", label = "Broken Mirror", kind = "cross", halfWidth = 1, share = 0.4,
					hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA", tip = "Light breaks through her in a cross: stand on a diagonal."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.6, type = WARD, name = "Mirror Shard", count = 2, health = 70000,
					healthPerExtra = 0, text = "%s steps behind the glass: break the 2 Mirror Shards!", doneText = "The glass bursts!",
					tip = "At 50% she takes 60% less damage until the 2 Mirror Shards die (about 10 s each alone)."}
			},
			ref = {health = 969184, heal = 0, dps = 7601, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		["threnmaw the endless"] = {
			label = "Threnmaw", size = 2, radius = 15, element = "death", difficulty = 0.25, every = 9500,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "hungry_dark", label = "Hungry Dark", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA", tip = "It follows you, then stops: walk out."},
				{key = "open_jaw", label = "Open Jaw", kind = "cone", length = 6, spread = 3, share = 0.4,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "The jaw opens towards you: step to its side."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.12, type = WARD, name = "Swallowed Idol", count = 3, health = 50000,
					healthPerExtra = 0, text = "%s coughs up 3 Swallowed Idols: break them!", doneText = "The idols crumble!",
					tip = "At 50% it hits 12% harder for each living Swallowed Idol (about 5 s each alone)."}
			},
			softEnrage = {at = 240, perMin = 0.08, maxMult = 1.5, text = "%s is still hungry: every minute it hits harder!"},
			ref = {health = 1390742, heal = 0, dps = 10908, uptime = 0.85, players = 1, limit = 900, solo = true}
		},
		-- the last boss of the Reaches: three phases, fire, from 66% energy, from 33% void (death)
		["noctivar the last horizon"] = {
			label = "Noctivar", size = 2, radius = 15, element = "fire", difficulty = 0.25, every = 9000,
			fair = {refLevel = 2500},
			phases = {
				{at = 0.66, element = "energy", hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA",
					text = "%s tears the sky open: the fire turns to storm!"},
				{at = 0.33, element = "death", hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s wipes the horizon away: the storm turns to void!"}
			},
			telegraphs = {
				{key = "burning_edge", label = "Burning Edge", kind = "line", halfWidth = 1, length = 10, share = 0.4, phases = {1},
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "Phase 1: a three-wide line of fire towards you: sidestep."},
				{key = "last_sunset", label = "Last Sunset", kind = "puddles", count = 4, onPlayers = 1, radius = 1, share = 0.3, phases = {1},
					hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Phase 1: pieces of the sun fall on you and around: step off."},
				{key = "sky_seams", label = "Sky Seams", kind = "lines", count = 3, share = 0.35, phases = {2},
					hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA", tip = "Phase 2: the sky splits along three lines: stand between them."},
				{key = "storm_eye", label = "Storm Eye", kind = "ring", inner = 2, outer = 6, share = 0.4, phases = {2},
					hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA", tip = "Phase 2: a ring of storm: hug it or run out past it."},
				{key = "blank_cross", label = "Blank Cross", kind = "cross", halfWidth = 1, share = 0.4, phases = {3},
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Phase 3: the map is wiped in a cross: stand on a diagonal."},
				{key = "erased_ground", label = "Erased Ground", kind = "follow", radius = 2, followMs = 1500, share = 0.35, phases = {3},
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA", tip = "Phase 3: it follows you, then stops: walk out."}
			},
			timed = {
				{key = "end_of_map", label = "End of the Map", kind = "channel", channelMs = 9000, every = 45000, phases = {3},
					totemType = WARD, totemName = "Horizon Stone", totemHealth = 62000, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.55,
					hit = "big_rift_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s draws the End of the Map! Destroy the Horizon Stone!",
					tip = "Phase 3: a Horizon Stone rises while it draws: kill it (about 5 s alone) before the cast ends."}
			},
			ref = {health = 1725817, heal = 0, dps = 13536, uptime = 0.85, players = 1, limit = 900, solo = true}
		},

		-- ================================================================ hunting monsters (open world, level 1900-2000)
		-- the two top monsters of the 1300-2000 set (server/README.md "Late game"): two light telegraphs each, rare
		-- (one every 16 s) and small (a fifth of max health), so a pack of three stays a hunt, not a boss fight. No `ref`: they
		-- keep their health (no compensation), and the wiki's boss page does not list them.
		["mirecoil wyrm"] = {
			label = "Mirecoil Wyrm", size = 2, element = "earth", difficulty = 0.1, every = 16000,
			fair = {refLevel = 1900},
			telegraphs = {
				{key = "mire_spit", label = "Mire Spit", kind = "line", halfWidth = 1, length = 8, share = 0.2,
					hit = "toxic_burst", fallback = "CONST_ME_GREEN_RINGS", tip = "A three-wide line of venom towards you: sidestep."},
				{key = "coil_crush", label = "Coil Crush", kind = "circle", radius = 2, share = 0.2,
					hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "Everything within 2 sqm of it: back off."}
			}
		},
		["pyrewing tyrant"] = {
			label = "Pyrewing Tyrant", size = 2, element = "fire", difficulty = 0.1, every = 16000,
			fair = {refLevel = 2000},
			telegraphs = {
				{key = "pyrefall", label = "Pyrefall", kind = "follow", radius = 2, followMs = 1500, share = 0.2,
					hit = "big_meteor_fire_7", fallback = "CONST_ME_FIREAREA", tip = "It follows you, then stops: walk out."},
				{key = "searing_breath", label = "Searing Breath", kind = "cone", length = 5, spread = 2, share = 0.2,
					hit = "fire_explosion", fallback = "CONST_ME_FIREAREA", tip = "A cone towards its target: step to its side."}
			}
		},

		-- ================================================================ the weekly guild boss (guildboss.lua, 2-20)
		["gorvath the banner-eater"] = {
			label = "Gorvath", size = 2, element = "death", difficulty = 0.3, ownTelegraphs = true,
			fair = {refLevel = 300},
			timed = {
				{key = "devour_standard", label = "Devour the Standard", kind = "channel", channelMs = 9000, every = 55000,
					below = 0.8, totemType = WARD, totemName = "Gnawed Standard", totemHealth = 15000, totemPerExtra = 0.5, totemMaxPlayers = 20,
					share = 0.5, hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA",
					text = "%s starts to devour the standard! Destroy it!", tip = "Kill the Gnawed Standard before the cast ends."},
				{key = "shared_oath", label = "Shared Oath", kind = "soak", radius = 2, total = 1.2, min = 2, missShare = 0.5,
					every = 45000, below = 0.6, hit = "holy_hit", fallback = "CONST_ME_HOLYAREA",
					text = "%s demands a Shared Oath! Stand in the circle together!",
					tip = "Two or more stand in the circle to split the hit."}
			},
			debuff = {key = "gnawed", label = "Gnawed", perStack = 0.03, max = 10, everyMs = 2000, decayMs = 6000,
				tip = "His bites stack Gnawed (+3% damage taken): swap tanks."},
			ref = {health = 2210000, dps = 7000, uptime = 0.75, players = 5, limit = 780}
		},

		-- ================================================================ lair boss (a party of five, level 800)
		-- O637: Malgrath, the Drowned Crown (bosslair_config.lua, README "Malgrath, the Drowned Crown (O637)"). `pose` names the
		-- effect of client pair 74 that plays the attack with the boss's body (data/lib/chaos_malgrath_fx_ids.lua): it ends with
		-- the warning and the boss is hidden while it plays. ref: 5 x the typical damage on one boss at level 800 (3,519 x 5, boss_length_model.py).
		["malgrath, the drowned crown"] = {
			label = "Malgrath", size = 2, element = "death", difficulty = 0.25, every = 10000, fair = {refLevel = 800},
			telegraphs = {
				{key = "tidebreak_slam", label = "Tidebreak Slam", kind = "circle", radius = 3, share = 0.4, pose = "mg_ground_slam",
					hit = "blunt_smash", fallback = "CONST_ME_GROUNDSHAKER", tip = "Back off 3 sqm: the slam is round."},
				{key = "stormcrown_rain", label = "Stormcrown Rain", kind = "puddles", count = 6, onPlayers = 5, radius = 1, share = 0.3,
					pose = "mg_lightning_rain", hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA",
					tip = "Bolts fall under five players and round the hall: step off the marks."},
				{key = "drowned_gaze", label = "Drowned Gaze", kind = "line", halfWidth = 1, length = 14, share = 0.45,
					pose = "mg_eye_laser", hit = "shadow_hit", fallback = "CONST_ME_MORTAREA", tip = "A three-wide beam from its eyes at its target: sidestep."},
				{key = "crown_inferno", label = "Crown Inferno", kind = "ring", inner = 3, outer = 8, share = 0.4,
					pose = "mg_crown_inferno", hit = "big_nova_fire_9", fallback = "CONST_ME_FIREAREA", tip = "A ring of fire round the crown: hug it or run out."},
				{key = "faultline_stomp", label = "Faultline Stomp", kind = "cross", halfWidth = 1, share = 0.4,
					pose = "mg_earthquake_stomp", hit = "shadow_eruption", fallback = "CONST_ME_GROUNDSHAKER",
					tip = "Cracks run through it wall to wall: stand on a diagonal."}
			},
			adds = {{at = 0.65, mode = "immune", type = WARD, name = "Drowned Acolyte", count = 3, health = 250000,
				healthPerExtra = 0.05, pose = "mg_summon", text = "%s calls the drowned: break the 3 Drowned Acolytes!",
				doneText = "The drowned fall silent.", tip = "At 65% immune until 3 Drowned Acolytes die."}},
			ref = {health = 5240000, heal = 400, dps = 17600, uptime = 0.85, players = 5, limit = 900}
		},

		-- ================================================================ donor bosses (dormant: no spawn yet)
		-- O791: Ormathulak has a spawn now, in its lair the Molten Altar (bosslair_config.lua)
		["ormathulak"] = {
			label = "Ormathulak", size = 2, element = "fire", difficulty = 0.25, every = 10000, fair = {refLevel = 650},
			telegraphs = {
				{key = "cataclysm", label = "Cataclysm", kind = "circle", radius = 4, share = 0.45, hit = "big_nova_fire_9",
					fallback = "CONST_ME_FIREAREA", tip = "Back off 4 sqm."},
				{key = "rain_of_fire", label = "Rain of Fire", kind = "puddles", count = 6, onPlayers = 6, radius = 1,
					share = 0.3, hit = "meteor_strike", fallback = "CONST_ME_FIREAREA", tip = "Step off the circles."}
			},
			adds = {{at = 0.5, mode = "immune", type = WARD, name = "Infernal Seal", count = 3, health = 400000,
				healthPerExtra = 0.05, text = "%s is sealed: break the 3 Infernal Seals!", doneText = "The seals break!",
				tip = "At 50% immune until 3 Infernal Seals die."}},
			ref = {health = 22000000, heal = 1200, dps = 52000, uptime = 1, players = 20}
		},
		["talath"] = {
			label = "Talath", size = 2, element = "ice", difficulty = 0.25, every = 10000, fair = {refLevel = 650},
			telegraphs = {
				{key = "frost_lance", label = "Frost Lance", kind = "line", halfWidth = 1, length = 12, share = 0.45,
					hit = "frost_nova", fallback = "CONST_ME_ICEAREA", tip = "Sidestep the beam."},
				{key = "winter_ring", label = "Winter Ring", kind = "ring", inner = 3, outer = 7, share = 0.4,
					hit = "ice_shatter", fallback = "CONST_ME_ICEAREA", tip = "Hug him or run out."}
			},
			timed = {{key = "deep_freeze", label = "Deep Freeze", kind = "los", hideMs = 3500, every = 55000, below = 0.8,
				share = 0.6, pillars = {{-4, -4}, {4, -4}, {-4, 4}, {4, 4}}, hit = "big_shock_frost_7",
				fallback = "CONST_ME_ICEAREA", text = "%s calls the Deep Freeze! Hide behind a pillar!", tip = "Hide behind a pillar."}},
			ref = {health = 21000000, heal = 1200, dps = 52000, uptime = 1, players = 20}
		},
		["gloomfire"] = {
			label = "Gloomfire", size = 2, element = "death", difficulty = 0.25, every = 10000, fair = {refLevel = 650},
			telegraphs = {
				{key = "gloom_cross", label = "Gloom Cross", kind = "cross", halfWidth = 1, share = 0.45,
					hit = "shadow_eruption", fallback = "CONST_ME_MORTAREA", tip = "Stand on a diagonal."},
				{key = "shadow_pursuit", label = "Shadow Pursuit", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
					hit = "shadow_hit", fallback = "CONST_ME_MORTAREA", tip = "Walk out once it stops."}
			},
			timed = {{key = "eclipse", label = "Eclipse", kind = "channel", channelMs = 9000, every = 55000, below = 0.7,
				totemType = WARD, totemName = "Gloom Totem", totemHealth = 150000, totemPerExtra = 0.05, totemMaxPlayers = 20, share = 0.6,
				hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA", text = "%s channels the Eclipse! Destroy the Gloom Totem!",
				tip = "Kill the Gloom Totem in time."}},
			ref = {health = 20000000, heal = 1200, dps = 52000, uptime = 1, players = 20}
		},
		["saga"] = {
			label = "Saga", size = 2, element = "energy", difficulty = 0.25, every = 10000, fair = {refLevel = 650},
			telegraphs = {
				{key = "storm_verse", label = "Storm Verse", kind = "puddles", count = 6, onPlayers = 6, radius = 1, share = 0.3,
					hit = "lightning_strike", fallback = "CONST_ME_ENERGYAREA", tip = "Step off the marks."},
				{key = "thunder_cone", label = "Thunder Cone", kind = "cone", length = 7, spread = 3, share = 0.45,
					hit = "lightning_hit", fallback = "CONST_ME_ENERGYAREA", tip = "Step to her side."}
			},
			timed = {{key = "chorus", label = "Chorus", kind = "soak", radius = 2, total = 1.6, min = 3, missShare = 0.6,
				every = 45000, below = 0.8, groupOnly = true, hit = "big_lightning_burst_7", fallback = "CONST_ME_ENERGYAREA",
				text = "%s begins the Chorus! Stand in the circle together!", tip = "Three or more stand in the circle."}},
			ref = {health = 18000000, heal = 1200, dps = 52000, uptime = 1, players = 20}
		},
		["legendary warrior"] = {
			label = "The Legendary Warrior", size = 1, element = "physical", difficulty = 0.15, every = 10000,
			fair = {refLevel = 650},
			telegraphs = {
				{key = "whirlwind", label = "Whirlwind", kind = "circle", radius = 2, share = 0.35, hit = "big_shock_blood_9",
					fallback = "CONST_ME_GROUNDSHAKER", tip = "Back off 2 sqm."},
				{key = "charge", label = "Charge", kind = "line", halfWidth = 0, length = 10, share = 0.35, hit = "blunt_smash",
					fallback = "CONST_ME_GROUNDSHAKER", tip = "Sidestep the line."}
			},
			debuff = {key = "sundered", label = "Sundered", perStack = 0.03, max = 8, everyMs = 2500, decayMs = 6000,
				tip = "His hits stack Sundered (+3% damage taken): step away now and then."},
			ref = {health = 1000000, heal = 450, dps = 2600, uptime = 1, players = 1, solo = true}
		},

		-- ================================================================ pinnacle bosses (O667, pinnacle_config.lua)
		-- The Ascended versions of four key bosses, a private fight alone or with a party of five (README "Pinnacle bosses (O667)").
		-- Each plays one or two mechanics the boss did not have: a spread mark under every player (`marks`), the half or the whole room
		-- bar a calm eye (`half`, `eye`), lines across the hall (`lines`). `ref` is the solo fight of tools/pinnacle_model.py: the
		-- median class at the planned level (damage on one boss) at 85% uptime, the health the XML holds, the boss's own heal. The health
		-- of the run is the profile's hpMult x that (the mechanics' downtime, boss_mechanics_core.lua G.balance), x the party curve.
		-- The soak asks for a group only (groupOnly): alone it never comes.
		["ascended malgrath"] = {
			label = "Malgrath", size = 2, element = "death", difficulty = 0.35, every = 9000, fair = {refLevel = 1900},
			telegraphs = {
				{key = "tidal_collapse", label = "Tidal Collapse", kind = "ring", inner = 3, outer = 8, share = 0.45,
					hit = "ice_shatter", fallback = "CONST_ME_ICEAREA", tip = "A ring of water round the crown: hug it or run far out."},
				{key = "drowning_marks", label = "Drowning Marks", kind = "marks", radius = 2, share = 0.4,
					hit = "frost_nova", fallback = "CONST_ME_ICEAREA",
					tip = "A mark settles under every player: spread out, the circles do not follow once they lock."}
			},
			timed = {
				{key = "undertow", label = "Undertow", kind = "soak", radius = 2, total = 1.8, min = 3, missShare = 0.55, every = 45000,
					below = 0.85, groupOnly = true, hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA",
					text = "%s drags the room into an Undertow! Stand in the circle together!",
					tip = "A circle opens: three or more stand in it to split the hit; nobody in it hurts everyone."}
			},
			adds = {
				{at = 0.5, mode = "shield", reduce = 0.7, type = WARD, name = "Drowned Anchor", count = 2, health = 150000,
					healthPerExtra = 0.05, text = "%s hangs on two Drowned Anchors! Break them!",
					doneText = "The anchors break: %s can be hurt again!", tip = "At 50% he takes 70% less until the 2 Drowned Anchors die."}
			},
			ref = {health = 4204000, heal = 250, dps = 12071, uptime = 0.85, players = 1, limit = 1200}
		},
		["ascended vhoss"] = {
			label = "Vhoss", size = 2, element = "death", difficulty = 0.4, every = 9000, fair = {refLevel = 2100},
			telegraphs = {
				{key = "hex_lines", label = "Hexlines", kind = "lines", count = 3, share = 0.4, hit = "shadow_eruption",
					fallback = "CONST_ME_MORTAREA", tip = "Rows and columns of hex cross the hall: stand between them."},
				{key = "maw_cone", label = "Hexmaw Cone", kind = "cone", length = 8, spread = 3, share = 0.45, hit = "shadow_hit",
					fallback = "CONST_ME_MORTAREA", tip = "A cone at his target: step to his side."}
			},
			timed = {
				{key = "hexbind", label = "Hexbind", kind = "channel", channelMs = 8000, every = 70000, below = 0.6,
					totemType = WARD, totemName = "Hex Idol", totemHealth = 50000, totemPerExtra = 0.05, totemMaxPlayers = 5, share = 0.6,
					hit = "big_nova_void_7", fallback = "CONST_ME_MORTAREA", text = "%s channels a Hexbind! Destroy the Hex Idol!",
					tip = "Kill the Hex Idol before the cast ends."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.12, type = WARD, name = "Whispering Idol", count = 3, health = 110000,
					healthPerExtra = 0.05, text = "Whispering Idols rise: they feed %s's hits!",
					doneText = "The idols fall silent.", tip = "At 50% each living Whispering Idol makes his hits 12% harder."}
			},
			ref = {health = 4749000, heal = 300, dps = 13657, uptime = 0.85, players = 1, limit = 1200}
		},
		["ascended talath"] = {
			label = "Talath", size = 2, element = "ice", difficulty = 0.4, every = 9000, fair = {refLevel = 2300},
			telegraphs = {
				{key = "whiteout", label = "Whiteout", kind = "eye", safe = 2, share = 0.5, hit = "big_shock_frost_7",
					fallback = "CONST_ME_ICEAREA", tip = "The whole hall freezes but one calm eye: run into it."},
				{key = "glacier_fall", label = "Glacier Fall", kind = "half", share = 0.45, hit = "ice_shatter",
					fallback = "CONST_ME_ICEAREA", tip = "One half of the hall falls away from him: cross to the other."}
			},
			debuff = {key = "frostbite", label = "Frostbite", perStack = 0.04, max = 8, everyMs = 2000, decayMs = 6000,
				tip = "His hits stack Frostbite (+4% damage taken): swap tanks or step away for a few seconds."},
			adds = {
				{at = 0.55, mode = "shield", reduce = 0.7, type = WARD, name = "Rime Pillar", count = 2, health = 150000,
					healthPerExtra = 0.05, text = "%s hides behind two Rime Pillars! Break them!",
					doneText = "The pillars shatter: %s can be hurt again!", tip = "At 55% he takes 70% less until the 2 Rime Pillars die."}
			},
			ref = {health = 4999000, heal = 330, dps = 14392, uptime = 0.85, players = 1, limit = 1200}
		},
		["ascended varkhul"] = {
			label = "Varkhul", size = 2, element = "fire", difficulty = 0.45, every = 9000, fair = {refLevel = 2500},
			telegraphs = {
				{key = "ashen_verdict", label = "Ashen Verdict", kind = "half", share = 0.5, hit = "fire_explosion",
					fallback = "CONST_ME_FIREAREA", tip = "One side of the hall burns: cross at once."},
				{key = "cinder_lines", label = "Cinder Lines", kind = "lines", count = 4, share = 0.35, hit = "big_nova_fire_9",
					fallback = "CONST_ME_FIREAREA", tip = "Four lines of cinder cross the hall: stand between them."}
			},
			adds = {
				{at = 0.5, mode = "empower", perAdd = 0.12, type = WARD, name = "Ash Idol", count = 3, health = 120000,
					healthPerExtra = 0.05, text = "Ash Idols rise: they feed %s's hits!",
					doneText = "The idols crumble.", tip = "At 50% each living Ash Idol makes his hits 12% harder."}
			},
			softEnrage = {at = 600, perMin = 0.08, maxMult = 1.8, text = "%s burns hotter with every minute!"},
			ref = {health = 5621000, heal = 360, dps = 16168, uptime = 0.85, players = 1, limit = 1200}
		}
	}
}

-- ======================================================================== pocket bosses (O704)
-- The five world bosses are also fought alone or in a party of up to five in a pocket (pocketboss.lua, server/README.md "Pocket bosses",
-- "Pocket boss profile (O704)"). The profiles above are for the event (10 players, 15-24 M health, 45 minutes); a pocket keeps their
-- telegraphs, adds, totems and debuffs but is a smaller fight (owner decision 2026-11-21 on O702: a pocket-sized profile, not the raid one):
-- the median class (class_dps_model.py) at the pocket's level kills it alone in `seconds.solo` and five of them in `seconds.party`,
-- tools/boss_length_model.py --check (O704) holds every number below to that. A pocket profile is the event profile of the same boss with
--   key         "pocket " .. the boss's lower case name (pocketboss.lua attaches it by that key; the monster's own name stays the event's)
--   ref         the pocket fight alone: health = `health`, dps = the median class's `dps`, heal = `heal` (after the scale below), players = 1
--   adds        the adds' and totems' health x (`health` / the event ref's health): the same share of the fight as in the event;
--               healthPerExtra / totemPerExtra = the party curve, so they grow with the boss
--   pocket      {level, xmlHeal, healScale = heal / xmlHeal, perExtra}: what pocketboss.lua hands attach (opts.healScale: the monster file's
--               own healing defense, which is above the median class's damage at the pocket's level, is scaled to `heal` a second)
-- health / perExtra here and `health` of pocketboss_config.lua overrides world_1 .. world_5 (fractions of the monster file) are one fact in
-- two units, held equal by --check.
local POCKET = {
	prefix = "pocket ",
	level = 300, -- Chaos.worldBoss.minLevel: the level the world pocket is tuned for (pocketboss_core.lua K.bossLevel)
	seconds = {solo = 300, party = 200}, -- the planned fight for the median class, alone and five of them
	players = 5,
	uptime = 0.85,
	dps = 994, -- the median class on one boss at the level (boss_length_model.py one_target(300))
	healShare = 0.10, -- the boss heals this share of the median class's damage alone (the Omen guardian 0.07, the pinnacle bosses 0.025)
	heal = 100, -- the heal a second of every pocket boss (dps x healShare)
	health = 223500, -- seconds.solo x (dps x uptime - heal)
	perExtra = 0.673, -- (seconds.party x (players x dps x uptime - heal) / health - 1) / (players - 1)
	bosses = { -- the event profile, the monster file's heal a second (data/monster/monsters/chaos/world_bosses/*.xml healing defense)
		["kaelgor the infernal warlord"] = {xmlHeal = 1200},
		["skaldra the rime queen"] = {xmlHeal = 1200},
		["the rotmother"] = {xmlHeal = 2500},
		["nyxareth the void archon"] = {xmlHeal = 1250},
		["vharok the blood colossus"] = {xmlHeal = 3200}
	}
}
CFG.pocket = POCKET

local function copy(v)
	if type(v) ~= "table" then
		return v
	end
	local out = {}
	for k, x in pairs(v) do
		out[k] = copy(x)
	end
	return out
end

local function round(v)
	return math.floor(v + 0.5)
end

for key, spec in pairs(POCKET.bosses) do
	local raid = CFG.profiles[key]
	local p = copy(raid)
	local k = POCKET.health / raid.ref.health
	for _, ph in ipairs(p.adds or {}) do
		ph.health = round(ph.health * k)
		ph.healthPerExtra = POCKET.perExtra
	end
	for _, m in ipairs(p.timed or {}) do
		if m.totemHealth then
			m.totemHealth = round(m.totemHealth * k)
			m.totemPerExtra = POCKET.perExtra
			m.totemMaxPlayers = POCKET.players
		end
	end
	p.ref = {health = POCKET.health, heal = POCKET.heal, dps = POCKET.dps, uptime = POCKET.uptime, players = 1, limit = 900}
	p.pocket = {level = POCKET.level, xmlHeal = spec.xmlHeal, healScale = POCKET.heal / spec.xmlHeal, perExtra = POCKET.perExtra,
		of = key}
	CFG.profiles[POCKET.prefix .. key] = p
end

return CFG
