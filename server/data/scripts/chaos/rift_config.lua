-- Rift settings (rift.lua, rift_core.lua). Loaded with
--     ChaosRiftConfig = dofile("data/scripts/chaos/rift_config.lua")
-- Every number of the rifts lives here. Lua 5.1 / LuaJIT compatible. Item ids are SERVER ids.
-- Overview: server/README.md "Rifts".

return {
	-- ------------------------------------------------------------------ the key item
	-- An existing non-stackable item no other script uses ("shadow orb"; one quest NPC lists it, Black Osric) with this
	-- action id. Tier and modifiers
	-- are custom attributes ("rift_tier", "rift_mods" = "key:value,key:value"); the name becomes "Rift Key (Tier N)" and
	-- the description lists the modifiers and the reward bonuses, so looking at a key shows them.
	-- maxMods: the most modifiers a key can carry (drops roll 1-3; the Orb of Grafting adds up to this). alchemyCount: how
	-- many modifiers an Orb of Gilding gives a key without any, {count, weight} (data/lib/chaos_crafting.lua)
	key = {itemId = 10155, actionId = 47401, nameFormat = "Rift Key (Tier %d)", maxMods = 3,
		alchemyCount = {{2, 60}, {3, 40}}},
	-- the reward chest that appears where the rift boss died: 32311 "reward chest", the one-tile look (client 38758, redrawn in
	-- pair 53 as a front-facing chest with coins; tools/install_reward_chest.py: a copy of the stock reward chest 21584, a
	-- container, not moveable). It also is the quest chest of the planned areas (tools/areaplan_build.lua), the Descent's
	-- (descent_config.lua objects.chest) and of the base map's quest chests and boxes; tools/patch_reward_chests.py swaps the
	-- placed ones on the map. fallbackId is the stock chest (gold on a stone plinth; the plain chest 1740 before 2026-10-20)
	-- used while 32311 is not installed. legacyItemIds: the 2 x 2 look of pair 45 (32310, client 38657) that earlier installs
	-- put on the map; it stays an item type, and the map step moves every chest of it to 32311 (read by
	-- tools/patch_reward_chests.py only). server/README.md "Reward chests"
	-- eventItemId (O1032): the rift chest itself is the event reward chest 32313 (tools/install_reward_chest.py; the one-tile look
	-- below client pair 122, the rune-bound event chest 48484 from it), so the quest chests (itemId) can look otherwise; while 32313
	-- is not installed the rift falls back to itemId, then fallbackId
	chest = {itemId = 32311, eventItemId = 32313, fallbackId = 21584, legacyItemIds = {32310}, actionId = 47402},
	maxTier = 15,

	-- ------------------------------------------------------------------ opening
	partyRange = 8, -- party members within this many sqm (same floor) of the player using the key come along
	maxPlayers = 5,
	needProtectionZone = true,
	useCooldown = 3, -- seconds between two key uses of one player (exhaust)

	-- ------------------------------------------------------------------ the run
	-- seconds; when it runs out the rift fails: everyone is sent out, the key is lost. With the generated layouts a run
	-- takes the limit of its size band (layout.sizes: 12 / 13 / 15 minutes); this one is the limit of a run without
	-- layouts and then the base of the atlas's Swift cells (atlas_config.lua swiftShare; with layouts the Swift time
	-- comes from the clear-time model, atlas_core.lua A.swiftSeconds)
	timeLimit = 600,
	bossAt = 75, -- percent of the rift's monsters that must die before the boss appears
	exitDelay = 60, -- seconds after the boss died: time to open the chest and loot; then everyone is sent out
	hudEvery = 5, -- seconds between HUD refreshes (the client counts down by itself in between)
	-- instance limits (instance_limits.lua, server/README.md "Instance limits"): warnings at these seconds left; a
	-- running rift whose players are all gone (fallen players who may come back keep it open) closes after idleSeconds
	-- as a failed rift (the key is spent, as when the time runs out); at most maxRuns rifts and Omen arenas at once (the
	-- grid has 16 slots of 256 x 256 on two floors, up to about 50,000 runtime tiles a layout, see "Instance limits" for
	-- the load); a player who finds them all busy (or none ready yet) waits in line and is told when one frees up
	limits = {warnAt = {300, 60, 10}, idleSeconds = 180, maxRuns = 16, waitlist = true},

	-- packs: count = packs.base + floor(tier / packs.perTiers) + packs.perExtraPlayer x (players - 1);
	-- size = a random number in packs.size, + the Swarm modifier. One monster type per pack.
	packs = {base = 6, perTiers = 3, perExtraPlayer = 2, size = {3, 4}, types = 3, spread = 2},
	-- the boss: the strongest of the rift's monster types, made legendary (monster_tiers.lua), its base health x this
	-- x (1 + perExtraPlayer x (players - 1))
	boss = {healthMult = 3, perExtraPlayer = 1.0, tier = "legendary"},

	-- the guardians' teeth (O427, owner 2026-11-06: "the rift bosses hit too little, you can solo them with the Necromancer").
	-- server/README.md "Rifts", Guardian damage; rules in guardian_core.lua, limits in guardian_balance_config.lua.
	--   damage   x on the guardian's own hits to players (not on its marked telegraphs, which are a share of the victim's
	--            health): a rift guardian base + perTier x (tier - 1), at least min; an Omen guardian omen. On top of the
	--            legendary tier x2, the tier's own damage (tiers above 10), Dread Guardian and the party's +10% per extra
	--            player. The curve FALLS with the tier: the low tiers' guardians are stock monsters of level 80-420 hitting
	--            a median class that heals its whole pool a second (tools/guardian_model.py: 0.20 x its healing at tier 1,
	--            0.30 at tier 5), while at tier 15 the window's own level-scaled hits and the tier's +15% a tier are already
	--            0.87 x. The curve puts every tier near 0.8 x the median healing (with the kit's marks).
	--   minion   (below) x 0.5 and half of it to the owner: the front minion lives 4-13 s, not 20-118 s as before.
	--   minion   what a guardian's hit does to a player's summon: x factor (the Necromancer's incoming factor 0.25 and the
	--            pace curve do not apply to a guardian; the summon takes the guardian's damage multiplier too) and splash = the share of that hit the summon's owner takes as well
	--            (so a summon is no wall, and the guardian does not have to pick the owner)
	--   kit      extra attacks a guardian gets when it appears, drawn from `abilities` by the run's seed (the theme's own
	--            abilities weigh `themeWeight` times): a rift guardian count = base + floor(tier / perTiers), an Omen guardian
	--            omenCount more on top of its own. Each is a marked telegraph of boss_mechanics (the share of the victim's max
	--            health it hits for x (1 + sharePerTier x (tier - 1)), at most shareCap; an Omen one x omenShareMult); every extra
	--            attack makes its marks come everyMult times as far apart (the engine keeps warning + gap). The marks
	--            hit players only: a summon in them takes nothing, a Necromancer in them takes the hit.
	guardian = {
		damage = {base = 3.6, perTier = -0.23, min = 1.0, omen = 4.5},
		minion = {factor = 0.5, splash = 0.5},
		-- O478 (2026-11-10), owner: option 1, "it can be option 1" (asked how to stop the one-hit deaths of O476: a ceiling of
		-- 60% of the victim's life per hit of the guardian). One hit of the run's guardian (the guardian, its Twin and Omen
		-- guardians: every monster of run.bossIds; marked attacks and damage over time ticks included) on a PLAYER takes at most
		-- `share` x the victim's pool, as a whole. Pool = the MAXIMUM health plus, while a mana shield is up, the maximum mana
		-- (the pool of guardian_model.py; the energy shield is not counted, so the sum of mana, shield and health lost is at
		-- most share x pool). Maximum values: the ceiling does not shrink as the player loses health. The cap is the LAST
		-- health and mana event of the player (rift.lua RF.capLast), so what it bounds is the final number; a hit a mana
		-- shield took in the mana event is capped there, and its rest in the health event keeps the sum: cap - what the
		-- mana paid. Needs engine patch 0090 to be exact: without it the engine adds the monster level bonus (1 + 0.0015 x
		-- level) once more after the events. server/README.md "Rifts", Guardian hit cap (O478). enabled = false: no cap.
		hitCap = {enabled = true, share = 0.60},
		kit = {base = 1, perTiers = 5, omenCount = 2, sharePerTier = 0.03, shareCap = 0.6, omenShareMult = 1.25,
			themeWeight = 3, everyMult = 0.85},
		abilities = {
			{key = "rift_nova", label = "Rift Nova", kind = "ring", inner = 2, outer = 7, share = 0.32, hit = "shadow_hit",
				fallback = "CONST_ME_MORTAREA", tip = "A ring round the guardian: hug it or run out past it.",
				themes = {"Abyssal Rift", "Ashen Crypt"}},
			{key = "rift_lance", label = "Rift Lance", kind = "line", halfWidth = 1, length = 12, share = 0.35,
				hit = "earth_spikes", fallback = "CONST_ME_STONES", tip = "A three-wide line towards you: sidestep.",
				themes = {"Obsidian Hall"}},
			{key = "rift_wave", label = "Rift Wave", kind = "cone", length = 8, spread = 3, share = 0.33,
				hit = "blunt_smash", fallback = "CONST_ME_GROUNDSHAKER", tip = "A wide cone towards you: step around it.",
				themes = {"Obsidian Hall", "Forsaken Sanctum"}},
			{key = "rift_cross", label = "Rift Cross", kind = "cross", halfWidth = 1, share = 0.32,
				hit = "shadow_hit", fallback = "CONST_ME_MORTAREA", tip = "Four arms from the guardian: stand in a corner.",
				themes = {"Abyssal Rift"}},
			{key = "rift_hunt", label = "Hunter's Mark", kind = "follow", radius = 2, followMs = 1500, share = 0.35,
				hit = "bleeding", fallback = "CONST_ME_DRAWBLOOD",
				tip = "A mark follows YOU, not your summons, then stops: walk out of it.",
				themes = {"Ashen Crypt", "Forsaken Sanctum"}}
		}
	},

	-- ------------------------------------------------------------------ density (server/README.md "Rifts", Density)
	-- enabled = false brings back the packs above exactly (packs.*, the type's own health, every monster drops loot).
	-- Enabled, a run plans many more, weaker monsters and feeds them in as the party advances:
	--   count     planned monsters solo at tier t: base + perTier x (t - 1), x (1 + perExtraPlayer x (players - 1)),
	--             in packs of `size` (+ Swarm), x Teeming / atlas density. Tier 1 100, tier 10 190, tier 15 240 solo (O427; was 80 / 152 / 192);
	--             a party of 5 twice that.
	--   live      monsters alive at once: base + perExtraPlayer x (players - 1), at most max. The rest wait in a queue;
	--             reinforce.perTick packs a second come in when there is room, in the open room farthest from the
	--             players (at least reinforce.minDistance sqm from each), until the guardian appears.
	--   model     the health budget. Every pack monster has the health a typical player needs: level L = the tier's
	--             level, area damage dps5 x (L / 1000)^dps5Exp (data/spells/README.md, the level 1000 median of the
	--             classes, 5 targets), x gear (the Ascended model's geared player) x uptime (walking, looting). The
	--             packs up to the guardian (bossAt %) take packSeconds of that, the guardian guardianSeconds of the
	--             single-target damage (dps1 x (L / 1000)^dps1Exp x gear x guardianUptime). tierHp: the health
	--             multipliers of monster_tiers.lua (magic, rare, legendary), for the average. Tiers 11-15 add their +15%
	--             health on top (`beyond`), so they run longer.
	--   damage    pack monsters (not the guardians) hit x this: a pack is about twice the size of before (a number or a tier
	--             curve, below).
	-- Spoils stay per run as before (orbs, gold, uniques, keys, fragments, bounty and bestiary credit): elite chances x
	-- the share (old monsters / new monsters), and only that share of the normal monsters carries loot (the others are
	-- husks: experience only, no corpse loot, no kill credit).
	-- Big generated layouts (2026-10-12, `layout` below): the plan and the live cap grow with the layout's walkable
	-- tiles, the run's walking is part of the clear time:
	--   area      count x (walkable / ref) ^ exp, 1 to maxMult (ref = the open floor of the old three-room slot);
	--             typical layouts (layout.typical): band 1 x1.67, band 2 x1.92, band 3 x2.10, but never fewer than
	--             walkable / tilesPerMonster ({tier 1, tier 15}, O309; {27, 22} since O427, was {33, 27}): tier 1 solo 216, tier 10 ~384, tier 15 612
	--             (a party of 5 twice that).
	--   live      + per100 per 100 walkable tiles: about 148 / 189 / 243 alive solo in the three bands (O427: base 75, 1.25 a 100 tiles; was 60 / 1.0 and 118 / 151 / 194), max 265 (16 slots x (max + extraSlack) stay under 4,500 monsters)
	--   reinforce packs come in the section farthest from the players among the unvisited ones up to `window`
	--             walking steps past the party's progress, at least minDistance sqm from each player (out of
	--             sight); `visit` = a section counts as reached when a player comes this close to its centre
	--   populate  the first packs are placed `perStep` monsters every stepMs (not all in the task that uses the key)
	--   model.walk the clear time adds the layout's walking distance arrival -> arena x sweep at the tier's level
	density = {
		enabled = true,
		count = {base = 100, perTier = 10, perExtraPlayer = 0.25},
		area = {ref = 1081, exp = 0.25, maxMult = 2.5, tilesPerMonster = {27, 22}},
		size = {5, 7},
		spread = 3,
		live = {base = 75, perExtraPlayer = 10, per100 = 1.25, max = 265},
		reinforce = {perTick = 2, minDistance = 16, window = 90, visit = 10},
		populate = {perStep = 20, stepMs = 100},
		-- O475 (2026-11-10): dps1 2600 -> 3892 and 1.1 -> 1.20, dps5 5240 -> 13096 (exponent 1.35 as before): the typical damage of the
		-- balance round on one boss and on a pack at the tiers' minimum levels, x gear = what a guardian (55 s) and a pack (225 s) take
		-- (tools/boss_length_model.py --derive; the design's fit for the guardian was 13,200 and 1.51 on its own typical damage)
		model = {dps5 = 13096, dps5Exp = 1.35, dps1 = 3834, dps1Exp = 1.2, gear = 1.15, uptime = 0.6, guardianUptime = 0.75,
			packSeconds = 225, guardianSeconds = 55, tierHp = {magic = 2.0, rare = 3.5, legendary = 6.0},
			walk = {sweep = 1.8}},
		-- O427: one number, or {base, perTier, min} (base + perTier x (tier - 1), at least min). Before: 0.6 flat. The pack of a
		-- low tier was a soft one (stock monsters against a class that heals its whole pool a second: it out-healed a lured
		-- pack 3.2 x at tier 1, 2.2 x at tier 5) and a high tier's was already hard (0.78 x at tier 15 with the tier's
		-- +15% a tier), so the curve falls: tier 1 1.3, tier 5 1.06, tier 10 0.76, tier 12 and up 0.6 (tools/guardian_model.py)
		damage = {base = 1.3, perTier = -0.06, min = 0.6},
		-- extra monsters (Veilbreach, the Wrathful Guardian's thralls) stop when this many more than `live` are up
		extraSlack = 12
	},

	-- ------------------------------------------------------------------ party scaling (rifts and Omen arenas)
	-- n = the players who entered. Bigger parties face harder content and get more per head, bounded
	-- (rift_core.lua R.party, server/README.md "Rifts", Party scaling):
	--   healthPerExtraPlayer  the rift's TOTAL monster health (packs x health) x (1 + this x (n - 1)). The packs already
	--                         grow (packs.perExtraPlayer), so each monster gets the rest: x total / pack growth, at least 1.
	--                         The guardians have their own: boss.perExtraPlayer, omen.healthPerExtraPlayer.
	--   damagePerExtraPlayer  every rift monster and guardian (Omens too) hits x (1 + this x (n - 1))
	--   rewardPerExtraPlayer  percent on every finisher's chest (gold, orbs, item rolls, Omen Fragments), at most rewardCap
	--   lootPerExtraPlayer    percent on the Chaos loot rate of the rift's kills and on the Sealed Coffer, at most lootCap
	party = {healthPerExtraPlayer = 1.0, damagePerExtraPlayer = 0.10, rewardPerExtraPlayer = 12.5, rewardCap = 50,
		lootPerExtraPlayer = 5, lootCap = 20},
	-- O476 (2026-11-10, owner: "a player takes a very large hit in the rift, maybe warn that it is not for the level or needs a
	-- party"): the level warning (server/README.md "Rifts", Level warning). `levels` = the recommended SOLO level of each tier
	-- (tier 11 and up: the 11th entry on). A key shows it in its look text; a player who enters below it, in a party of fewer
	-- than `partySize`, is warned once when the run starts; a player below it who dies to the guardian gets one tip. The
	-- numbers are DERIVED, not chosen: the rule is guardian_model.py warn_levels (the lowest level, in steps of 5 from the
	-- tier's entry level, at which the guardian that 9 draws in 10 do not exceed rolls at most 60% of the median class's pool
	-- in one hit after its armour and absorbs, and the model's pressure is at most its value in the middle of the tier's
	-- monster window; the top of the window when no level up to it works; never below the tier under it), `partySize` the
	-- smallest party that takes the guardian's pressure per head at the entry level down to a solo player's at the middle of
	-- the window. `python3 -I server/tools/guardian_model.py --check` fails when these drift from it; `--warn` prints them.
	-- O478: the rule reads the guardian's UNCAPPED biggest hit (guardian.hitCap does not enter it): below the level the
	-- guardian's hits reach the cap of 60% of the pool, so two hits kill; at or above it they do not. The levels stay.
	warn = {
		enabled = true,
		partySize = 2,
		-- the key modifiers that raise a monster's or the guardian's hit (Part A: x1.4 to x2.5 on one hit); a warning to a key
		-- with one adds a sentence about it (the model's worst case reads the same list)
		hot = {"brutality", "dread", "keen", "emberbrand", "frostbrand", "stormbrand", "searing", "flaying"},
		-- O899 (2026-12-06): the tree point bands give more points below level 860, so the median class holds more health at
		-- tiers 2, 3 and 7: 240 -> 225, 290 -> 260, 740 -> 735 (the rule, regenerated)
		-- O945 (2026-12-09): the playstyle clusters move the Auto builds; the median class at tier 2 holds less: 225 -> 230
		levels = {180, 230, 260, 420, 520, 640, 735, 760, 860, 990, 990, 990, 990, 1000, 1025}
	},
	-- monster tiers inside a rift (percent per monster, before the Elites modifier; x (1 + perTier x tier))
	elite ={magic = 10, rare = 3, legendary = 0.6, perTier = 0.05},

	-- rift tier -> monster level window of the bounty pool (bounty_pool.lua "level") and the level needed to enter.
	-- Tiers above #tiers reuse the last window and add `beyond` per tier (health, damage, rewards).
	tiers = {
		{minLevel = 100, pick = {80, 180}},
		{minLevel = 150, pick = {140, 240}},
		{minLevel = 200, pick = {200, 320}},
		{minLevel = 300, pick = {280, 420}},
		{minLevel = 400, pick = {380, 520}},
		{minLevel = 500, pick = {480, 640}},
		{minLevel = 600, pick = {580, 740}},
		{minLevel = 700, pick = {680, 840}},
		{minLevel = 800, pick = {780, 940}},
		{minLevel = 900, pick = {880, 1100}}
	},
	beyond = {minLevelStep = 25, health = 0.15, damage = 0.15, reward = 0.10},
	minPoolHealth = 100, -- pool entries with less health are left out (odd custom entries)
	widenStep = 60, -- a window with fewer than packs.types monsters is widened by this much per side, up to 5 times

	-- ------------------------------------------------------------------ modifiers
	-- Rolled when the key drops: 1-3 different ones (modCount weights), each with a value in `range` (multiple of
	-- `step`). They make the rift harder and add reward bonuses: `reward` = percent bonus per point of value
	-- (fixed = flat percent). quantity: Chaos loot rate of kills and chest items; rarity: chest gear rarity;
	-- experience: kill experience in the rift (on top of the cap, see `exp`).
	modCount = {{1, 50}, {2, 35}, {3, 15}}, -- {count, weight}
	modCountBetter = {{1, 25}, {2, 45}, {3, 30}}, -- weights for a next-tier key from a completed rift
	-- Modifier tiers I-V: `tiers` = the highest value of each tier (tier 1 starts at range[1], tier t at tiers[t - 1] +
	-- step). Tiers I-III are the value ranges the modifiers had before the tiers (old keys decode unchanged), IV and V
	-- extend them; `range` covers all of them. The tier of a modifier follows from its value (nothing new is stored on
	-- the key). A modifier without `tiers` has no tier (Withering, Fragile). See `modTiers` below for who rolls which.
	mods = {
		{key = "vitality", side = "prefix", name = "Vitality", text = "Monsters have +%d%% health", range = {20, 90}, step = 5,
			tiers = {30, 45, 60, 75, 90}, reward = {quantity = 0.5, experience = 0.25}},
		{key = "brutality", side = "prefix", name = "Brutality", text = "Monsters deal +%d%% damage", range = {15, 60}, step = 5,
			tiers = {20, 30, 40, 50, 60}, reward = {rarity = 0.75, experience = 0.25}},
		{key = "haste", side = "prefix", name = "Haste", text = "Monsters move +%d faster", range = {40, 180}, step = 10,
			tiers = {60, 90, 120, 150, 180}, reward = {quantity = 0.15}},
		{key = "elites", side = "prefix", name = "Elites", text = "+%d%% magic, rare and legendary monsters", range = {50, 300}, step = 25,
			tiers = {75, 125, 200, 250, 300}, reward = {rarity = 0.15, quantity = 0.1}},
		{key = "reflection", side = "prefix", group = "reflect", name = "Reflection", text = "Monsters reflect %d%% of the damage they take", range = {5, 22},
			step = 1, tiers = {8, 11, 15, 18, 22}, reward = {experience = 1.5, quantity = 1.0}},
		{key = "warding", side = "prefix", name = "Warding", text = "Monsters resist %d%% elemental damage", range = {10, 40}, step = 5,
			tiers = {15, 20, 30, 35, 40}, reward = {quantity = 0.75, rarity = 0.5}},
		{key = "withering", side = "suffix", group = "regen", name = "Withering", text = "Players do not regenerate health", range = {1, 1}, step = 1,
			reward = {fixed = {experience = 15, quantity = 15}}},
		{key = "swarm", side = "prefix", name = "Swarm", text = "+%d monsters in every pack", range = {1, 5}, step = 1,
			tiers = {1, 2, 3, 4, 5}, reward = {quantity = 8, experience = 5}},
		-- map modifiers (second set). weight: relative roll weight (the first eight have the default 100); minTier: the
		-- lowest key tier that rolls it (a key of a lower tier never gets it from a drop or an orb); boon = true: a pure
		-- reward without a bonus of its own (shown in gold on the HUD). Effects in rift.lua, numbers in the blocks below.
		{key = "teeming", side = "prefix", name = "Teeming", text = "+%d%% monster packs", range = {20, 70}, step = 10,
			tiers = {20, 30, 50, 60, 70}, weight = 80, reward = {quantity = 0.5, experience = 0.3}},
		{key = "gilded", name = "Gilded Trail", text = "%d%% chance of a fleeing Treasure Goblin",
			range = {30, 100}, step = 10, tiers = {40, 50, 70, 80, 100}, weight = 40, boon = true},
		{key = "warband", side = "prefix", name = "Warbands", text = "%d%% of packs are rare warbands",
			range = {10, 40}, step = 5, tiers = {15, 20, 30, 35, 40}, weight = 60, minTier = 2,
			reward = {rarity = 1.0, quantity = 0.3}},
		-- a chance cannot pass 100%: the coffer has three tiers
		{key = "coffer", name = "Sealed Coffer", text = "%d%% chance of a guarded coffer",
			range = {40, 100}, step = 20, tiers = {40, 60, 100}, weight = 50, boon = true},
		{key = "twin", side = "prefix", name = "Twin Guardians", text = "Twin guardians, %d%% health each", range = {55, 85},
			step = 5, tiers = {60, 65, 75, 80, 85}, weight = 50, minTier = 3, reward = {rarity = 0.25, quantity = 0.2}},
		{key = "echo", name = "Echoing Spoils", text = "%d%% chance of double loot",
			range = {5, 25}, step = 5, tiers = {5, 10, 15, 20, 25}, weight = 35, minTier = 2, boon = true},
		{key = "cinder", side = "prefix", name = "Cinderdeath", text = "Slain monsters burst for %d%% health",
			range = {5, 25}, step = 5, tiers = {5, 10, 15, 20, 25}, weight = 70, minTier = 3,
			reward = {quantity = 1.2, rarity = 0.8}},
		{key = "blight", side = "suffix", name = "Blighted Mending", text = "Players receive %d%% less healing", range = {20, 70}, step = 10,
			tiers = {20, 30, 50, 60, 70}, weight = 70, minTier = 2, reward = {rarity = 0.5, experience = 0.3, quantity = 0.2}},
		{key = "waning", side = "suffix", name = "Waning Veil", text = "The rift closes %d%% sooner", range = {15, 40}, step = 5,
			tiers = {15, 20, 30, 35, 40}, weight = 70, reward = {quantity = 1.0, experience = 0.5}},
		{key = "dread", side = "prefix", name = "Dread Guardian", text = "Guardian +%d%% health and damage", range = {50, 250},
			step = 25, tiers = {75, 100, 150, 200, 250}, weight = 60, minTier = 4, reward = {rarity = 0.2, quantity = 0.1}},
		-- lives (see `lives`): the run starts with fewer shared lives (never fewer than lives.min)
		{key = "fragile", side = "suffix", name = "Fragile", text = "%d fewer shared lives", range = {1, 2}, step = 1,
			weight = 50, minTier = 4, reward = {quantity = 7, rarity = 7, experience = 5}},
		-- third set (2026-10-12). Appended only: the crash refund marker stores a modifier by its index here.
		-- side: "prefix" = the monsters (or the guardian) get stronger, "suffix" = the players or the area get worse; a boon
		-- has no side. group: a key carries one modifier of a group at most (two reflections, two "no regeneration", two
		-- hexes, two kinds of ground, two brands never meet); excludes: modifiers this one never shares a key with. note:
		-- who feels it most (the Codex shows it). Numbers of the effects in the blocks below the list.
		{key = "emberbrand", side = "prefix", group = "brand", name = "Emberbrand",
			text = "Monsters deal +%d%% of their damage as extra fire", range = {10, 50}, step = 5,
			tiers = {15, 20, 30, 40, 50}, weight = 40, minTier = 2, reward = {quantity = 0.5, rarity = 0.3}},
		{key = "frostbrand", side = "prefix", group = "brand", name = "Frostbrand",
			text = "Monsters deal +%d%% of their damage as extra ice", range = {10, 50}, step = 5,
			tiers = {15, 20, 30, 40, 50}, weight = 40, minTier = 2, reward = {quantity = 0.5, rarity = 0.3}},
		{key = "stormbrand", side = "prefix", group = "brand", name = "Stormbrand",
			text = "Monsters deal +%d%% of their damage as extra energy", range = {10, 50}, step = 5,
			tiers = {15, 20, 30, 40, 50}, weight = 40, minTier = 2, reward = {quantity = 0.5, rarity = 0.3}},
		{key = "keen", side = "prefix", name = "Keen Fangs", text = "Monster hits have a %d%% chance to deal 50%% more",
			range = {5, 30}, step = 5, tiers = {5, 10, 15, 20, 30}, weight = 60, reward = {rarity = 0.8, quantity = 0.4}},
		{key = "ironhide", side = "prefix", name = "Ironhide", text = "Monsters take %d%% less physical damage",
			range = {10, 40}, step = 5, tiers = {15, 20, 30, 35, 40}, weight = 60, minTier = 2,
			reward = {quantity = 0.75, rarity = 0.5}, note = "Hardest on physical builds (melee, arrows and bolts)."},
		{key = "festering", side = "prefix", name = "Festering Wounds",
			text = "Monster hits have a %d%% chance to fester for 40%% more as earth over 6 s", range = {10, 50}, step = 10,
			tiers = {10, 20, 30, 40, 50}, weight = 50, minTier = 3, reward = {quantity = 0.4, rarity = 0.25}},
		{key = "spiteglass", side = "prefix", group = "reflect", name = "Spiteglass",
			text = "Monsters reflect %d%% of the elemental damage they take", range = {5, 22}, step = 1,
			tiers = {8, 11, 15, 18, 22}, weight = 50, minTier = 3, reward = {experience = 1.0, quantity = 0.7},
			note = "Hardest on casters and elemental builds. Never with Reflection."},
		{key = "brood", side = "prefix", name = "Single Brood", text = "Every pack is of the rift's strongest kind",
			range = {1, 1}, step = 1, weight = 40, minTier = 2, reward = {fixed = {quantity = 12, rarity = 8}}},
		{key = "wrath", side = "prefix", name = "Wrathful Guardian",
			text = "The guardian's nova hits for %d%% of max health every 8 s; it calls thralls", range = {10, 30}, step = 5,
			tiers = {10, 15, 20, 25, 30}, weight = 50, minTier = 4, excludes = {"twin"},
			reward = {rarity = 0.6, quantity = 0.4}, note = "The nova is marked first: step out of it."},
		{key = "breach", side = "prefix", name = "Veilbreach", text = "%d%% of slain monsters tear open a breach of two more",
			range = {5, 25}, step = 5, tiers = {5, 10, 15, 20, 25}, weight = 50, minTier = 3,
			reward = {quantity = 0.8, experience = 0.5}},
		{key = "searing", side = "suffix", group = "hex", name = "Searing Hex", text = "Players take %d%% more elemental damage",
			range = {10, 40}, step = 5, tiers = {15, 20, 30, 35, 40}, weight = 50, minTier = 2,
			reward = {quantity = 0.4, rarity = 0.4}},
		{key = "flaying", side = "suffix", group = "hex", name = "Flaying Hex", text = "Players take %d%% more physical damage",
			range = {10, 40}, step = 5, tiers = {15, 20, 30, 35, 40}, weight = 50, minTier = 2,
			reward = {quantity = 0.4, rarity = 0.4}},
		{key = "sapping", side = "suffix", group = "hex", name = "Sapping Hex", text = "Players deal %d%% less damage",
			range = {10, 30}, step = 5, tiers = {10, 15, 20, 25, 30}, weight = 50, minTier = 3,
			reward = {quantity = 0.7, rarity = 0.4, experience = 0.3}},
		{key = "parched", side = "suffix", group = "regen", name = "Parched Veins", text = "Players do not regenerate mana",
			range = {1, 1}, step = 1, weight = 50, minTier = 2, reward = {fixed = {experience = 10, quantity = 15, rarity = 5}},
			note = "Hardest on casters. Never with Withering."},
		{key = "scorched", side = "suffix", group = "ground", name = "Scorched Earth",
			text = "Burning ground under the players: %d%% of max health a second", range = {2, 6}, step = 1,
			tiers = {2, 3, 4, 5, 6}, weight = 50, minTier = 2, reward = {quantity = 4, rarity = 3}},
		{key = "rimefloor", side = "suffix", group = "ground", name = "Rimefloor",
			text = "Freezing ground under the players: %d%% of max health a second and slowed", range = {2, 6}, step = 1,
			tiers = {2, 3, 4, 5, 6}, weight = 50, minTier = 2, reward = {quantity = 4.5, rarity = 3}},
		{key = "veilstorm", side = "suffix", name = "Veilstorm", text = "Marked storm strikes near the players: %d%% of max health",
			range = {10, 30}, step = 5, tiers = {10, 15, 20, 25, 30}, weight = 50, minTier = 3,
			reward = {quantity = 0.8, rarity = 0.4}},
		-- O464 (appended: the crash refund marker stores a modifier by its index): the players' maximum resistances are lowered
		-- by this many points (the cap of 75 of the four resistances, player_defence.lua hooks.capDelta); tiers I-V: 5 .. 25
		{key = "frayed", side = "suffix", name = "Frayed Wards", text = "Players' maximum resistances are lowered by %d",
			range = {5, 25}, step = 5, tiers = {5, 10, 15, 20, 25}, weight = 50, minTier = 2,
			reward = {quantity = 0.4, rarity = 0.4}, note = "Hardest on characters that sit at the cap of every resistance."}
	},
	-- which modifier tiers a key rolls: {up to key tier, lowest, highest}. A value is drawn evenly from the bottom of the
	-- lowest to the top of the highest tier (a modifier with fewer tiers stops at its last). Keys of tier 1-5 (and orbs
	-- without a key tier) roll exactly the ranges of before the tiers.
	modTiers = {
		names = {"I", "II", "III", "IV", "V"},
		window = {{5, 1, 3}, {10, 1, 4}, {15, 2, 5}},
		-- every modifier of tier IV / V raises the caps of the summed bonuses (bonusCap) by this much
		capRaise = {[4] = {quantity = 8, rarity = 8, experience = 6}, [5] = {quantity = 16, rarity = 16, experience = 12}}
	},
	-- caps of the summed reward bonuses of a key (percent). The highest three-modifier sums of the first eight
	-- modifiers at tier III (quantity 77, rarity 75, experience 53) stay under them, so they only bound the new
	-- combinations; tier IV / V modifiers raise them (modTiers.capRaise).
	bonusCap = {quantity = 80, rarity = 75, experience = 60},
	-- Gilded Trail: the goblin (treasure_goblin.lua, ChaosTreasureGoblin.spawn) appears in a random open room once
	-- this percent range of the rift's kills is done (rolled per run), at the level of the rift's strongest type
	gilded = {atKills = {25, 60}},
	-- Sealed Coffer: a big gold chest (32312 "sealed coffer", client 38657: the 2 x 2 chest art of pair 45 that the reward chest
	-- left; a copy of the stock reward chest 21584, a container, not moveable; tools/install_reward_chest.py) in a random
	-- open side room. It is an item of its own on purpose: 32310 wears the same art but is the reward chest's legacy id (the
	-- map step moves it to 32311), and the coffer is told from the reward chest by its action id 47403 (the chest's is 47402).
	-- fallbackId 12664 (the blue and silver treasure chest, a container of 20, not moveable; was 1746, which could be picked
	-- up) is used while 32312 is not installed. The client draws a gold aura under client id 38657 (game_chestaura, O315).
	-- Using it wakes a wave of rift monsters around it
	-- (wave.base + wave.perExtraPlayer x (players - 1), at least `waveTier`); once they are dead it opens with: gold
	-- coins goldPerTier2 x tier^2, Orbs of Upheaval and Fate and item rolls (as the reward chest, base + perTier x tier), all x
	-- (1 + quantity bonus). Wave kills do not count towards the guardian. A coffer nobody woke crumbles when the rift is
	-- sealed; a woken one opens then. O754: goldPerTier2 2000 -> 16, the chest's 0.4 (the chest's gold was cut with it).
	coffer = {itemId = 32312, fallbackId = 12664, actionId = 47403, wave = {base = 5, perExtraPlayer = 1, spread = 2}, waveTier = "magic",
		goldPerTier2 = 16, chaos = {base = 0.25, perTier = 0.05}, divine = {base = 0, perTier = 0.03},
		rolls = {base = 2, perTier = 0.25}},
	-- Cinderdeath: delayMs after a (non-guardian) monster dies, every player within `radius` sqm of it takes fire damage:
	-- value % of the monster's max health, at most capBase + capPerTier x tier
	cinder = {delayMs = 1500, radius = 1, capBase = 300, capPerTier = 150},
	-- Twin Guardians: the second guardian appears this many sqm east of the first
	twin = {offset = 2},
	-- Withering keeps mana regeneration: the food regeneration condition is replaced by one without health gain.
	-- Parched Veins the other way round (health kept, no mana).
	-- brands: the element of the extra damage (rift.lua maps it to the combat type)
	brands = {emberbrand = "fire", frostbrand = "ice", stormbrand = "energy"},
	-- Keen Fangs: a critical hit deals x critMult
	keen = {critMult = 1.5},
	-- Festering Wounds: share of the hit dealt again as earth damage over `rounds` ticks of intervalMs
	festering = {share = 0.4, rounds = 6, intervalMs = 1000},
	-- Veilbreach: `count` monsters of the run's kinds appear delayMs after the kill, within `spread` sqm; they count
	-- as extra monsters (not towards the guardian) and cannot open a breach themselves
	breach = {count = 2, delayMs = 800, spread = 2},
	-- Wrathful Guardian: every novaEvery s a ring of radius `radius` is marked; warnMs later every player inside takes
	-- value % of max health (death damage). Every thrallEvery s it calls `thralls` husks of the weakest kind, at most
	-- maxThralls alive.
	wrath = {novaEvery = 8, radius = 3, warnMs = 1200, thrallEvery = 20, thralls = 2, maxThralls = 6},
	-- Scorched Earth / Rimefloor: every `every` s a patch (a plus of 5 tiles) burns within `near` sqm of each player for
	-- lastSeconds; standing in one costs value % of max health a second; Rimefloor also slows by slowPercent for slowMs
	ground = {every = 3, near = 2, lastSeconds = 6, slowPercent = 40, slowMs = 1500,
		element = {scorched = "fire", rimefloor = "ice"}},
	-- Veilstorm: every `every` s a mark within `near` sqm of each player; warnMs later the strike hits radius sqm around it
	veilstorm = {every = 6, near = 2, warnMs = 1200, radius = 1},

	-- ------------------------------------------------------------------ lives
	-- A run has shared lives: base + perExtraPlayer x (players who entered - 1), minus the Fragile modifier, at least
	-- min. A death inside costs one: the normal death of the engine (experience / skill / item loss, blessings and the
	-- amulet as anywhere else, the death window), and the next login of that character puts it back at the rift's
	-- entrance (the layout's arrival) with shieldSeconds in which rift monsters cannot hurt it. The death that takes
	-- the last life collapses the rift: everyone out, no chest, the key is spent (as when the time runs out).
	lives = {base = 3, perExtraPlayer = 1, min = 1, shieldSeconds = 5},

	-- ------------------------------------------------------------------ omens (the boss-key chain)
	-- Sealed rifts of tier minTier or more give every finisher Omen Fragments (chest.base + chest.perTier x (tier -
	-- minTier), x (1 + quantity bonus), fractions a chance of one more); rare / legendary rift monsters of those tiers
	-- carry one in the corpse eliteChance % of the time. Using keyCost fragments (anywhere in the backpack) binds an
	-- Omen Key of a random kind; the key opens that kind's guardian arena: the arena of a ready rift layout (the party
	-- arrives at its mouth), the guardian appears startDelay seconds after the party arrives, timeLimit seconds, the
	-- rift's lives.
	-- The guardian has the health of its XML (data/monster/monsters/chaos/omens/) x (1 + healthPerExtraPlayer x
	-- (players - 1)). Killed in time: a chest for every finisher (`reward`) x the party bonus (`party`). The two items
	-- are new items.otb nodes
	-- (tools/install_omens.py): copies of the stock nodes sourceId (red crystal fragment, stackable; eye of the storm)
	-- with new server ids, so the client needs no change.
	omen = {
		refLevel = 1000, -- O686 phase 3: the level the guardian is planned for (boss_length_model.py), where H of the spell ranks is read
		minTier = 6,
		chest = {base = 2, perTier = 1},
		eliteChance = {rare = 8, legendary = 25},
		keyCost = 60,
		fragment = {id = 32071, sourceId = 18420, article = "an", name = "omen fragment", plural = "omen fragments",
			weight = 10, description = "A splinter of a rift's dying breath. Use 60 of them to bind an Omen Key."},
		key = {id = 32072, sourceId = 21703, article = "an", name = "omen key", plural = "omen keys", weight = 50,
			description = "It hums with a guardian's name. Use it in a protection zone to open its arena."},
		minLevel = 800,
		-- tester bots (O599): an omen arena of a tester only while at least `reserve` of the `limits.maxRuns` slots stay free after it;
		-- a group of a tester and a player is never made
		tester = {reserve = 4},
		timeLimit = 720, -- 12 minutes, was 10 (server/README.md "Solo kill times")
		startDelay = 5,
		healthPerExtraPlayer = 1.0,
		-- theme: index of `themes` for the arena floor
		kinds = {
			{key = "bloodmoon", name = "Bloodmoon", boss = "Sangrith the Bloodmoon Herald", theme = 3},
			{key = "hollow", name = "Hollow", boss = "Morvane the Hollow Crown", theme = 2},
			{key = "storm", name = "Stormcall", boss = "Thalcyra the Stormbound Seer", theme = 1}
		},
		-- the guardian's chest, per finisher: gold to the bank goldPerLevel x the finisher's level (at least minLevel), orbs,
		-- item rolls from the guardian's loot table (gear at the "boss" loot tier, x rarityMult), the Chaos currency roll,
		-- gems and supports of a tier `asTier` rift, and uniqueRolls unique rolls at the boss tier over every unique (no
		-- monster list), x uniqueFind. O754: goldPerLevel 3000 -> 100 (100,000 gold at level 1000, about 4 minutes of the one
		-- gold curve); 3000 was sized on the old "Respec" table (9.5M an hour at 1000) and paid ~2 hours of the curve a kill.
		reward = {goldPerLevel = 100, chaos = 4, divine = 2, rolls = 8, rarityMult = 1.5, uniqueRolls = 2, uniqueFind = 2,
			asTier = 15}
	},

	-- ------------------------------------------------------------------ rewards (the chest, per player)
	-- gold (bank) = goldPerTier2 x tier^2; orbs = base + perTier x tier (fractions are a chance of one more);
	-- item rolls: each draws one entry of a random rift monster's loot table weighted by its chance (stack size x the
	-- quantity bonus); gear gets a rarity from the Chaos loot layer (ChaosLoot.upgradeRarity at the `lootTier` of the
	-- rift tier, x the rarity bonus); then one currency roll (ChaosLoot.rollCurrency) and one unique roll at that tier.
	-- Gold, orbs and the number of rolls are x (1 + quantity bonus). Tiers above 10: x (1 + beyond.reward x (t - 10)).
	-- Then the finisher's atlas (atlas_config.lua) and the party bonus (`party`).
	-- Orbs sized against hunting at level 1000 (2.5 Upheaval, 1.3 Fate an hour; server/README.md "Rifts", Income): four tier
	-- 15 chests an hour at +128% quantity pay ~24 Upheaval, ~12 Fate solo. Gold (O754, owner 2026-11-24 "Acertar o ouro"):
	-- goldPerTier2 5000 -> 40. 5000 was sized on the old "Respec" table (9.5M an hour at 1000): four tier 15 chests paid ~15M,
	-- ~10x the one gold curve (hunt_gold_config.lua, 1.55M). Now the chest is a small extra on the run's kill loot: every tier,
	-- the tier 15 loop with its Omen and Ascended kills and the Greater Rift stay under 1.5x the curve with the best key,
	-- the atlas maxed and a party of 5 (tools/gold_faucets_model.lua --check, server/README.md "Gold faucets against the curve (O754)"). Rifts pay orbs, keys, uniques.
	reward = {
		goldPerTier2 = 40,
		chaos = {base = 0.5, perTier = 0.085},
		divine = {base = 0, perTier = 0.06},
		rolls = {base = 2, perTier = 0.5},
		lootTier = {{3, "magic"}, {6, "rare"}, {10, "legendary"}, {999, "boss"}}, -- {up to tier, loot layer tier}
		items = {chaos = 29856, divine = 29857}
	},

	-- next key from a completed rift (one per run, to the player who used the key, else a random finisher):
	-- chance = base + perMod x modifiers (capped at max), and of those `nextTier` + perMod x modifiers are tier + 1
	-- pity (R.keyGuarantee): `runs` sealed rifts in a row that left no stronger key (counter on the receiver, storage
	-- riftRun + 5) make the next one leave tier + 1; a finisher at `outlevel` x the tier's entry level or more always
	-- gets a key of the tier his level fits, at least +1, at most +maxJump (so tier 1 for level 1000 is a fast step)
	keyDrop = {base = 45, perMod = 10, max = 75, nextTier = 60, nextPerMod = 10,
		pity = {runs = 2, outlevel = 1.5, maxJump = 3}},
	-- rare / legendary monsters killed inside a rift: percent chance of a key of the rift's tier in the corpse
	eliteKeyChance = {rare = 4, legendary = 10},

	-- tier-1 keys from normal monsters (any map hunt, not inside a rift): per 100000 per kill, x tierMult of the
	-- monster's tier, when the monster (one of the bounty pool) has a hunting level of at least max(minMonsterLevel,
	-- killer level x levelShare) and the killer is at least minKillerLevel (tier 1 minLevel). Hunting levels since
	-- 2026-10-28 (O284, O285: baseLevelMult 1, so hunting level = pool level).
	monsterKey = {chance = 250, minMonsterLevel = 60, levelShare = 0.4,
		tierMult = {normal = 1, magic = 3, rare = 8, legendary = 20, boss = 40}},
	-- completed bounty contracts give a tier-1 key with this percent chance (players at tier 1 minLevel or more)
	bountyKey = {hunt = 25, elite = 50, boss = 100},

	-- ------------------------------------------------------------------ experience cap
	-- Experience comes from the kills only. So that a dense rift cannot beat open hunting, the BASE experience of rift
	-- kills (monster experience x the monster-level bonus x the stage x the magic/rare/legendary multiplier, before
	-- stamina, potions and the Chaos bonuses) is capped per player at capFactor x the leveling model's rate at the
	-- player's level, per minute spent in the run (at least capMinMinutes). Above the cap a kill gives overCapMult of its
	-- experience. The modifiers' Experience bonus applies on top (to what the cap lets through).
	-- model: the sorcerer's base hours per level band from server/README.md "The leveling model and the hours"
	-- (the fastest vocation, so the cap never cuts below open hunting for anyone). Levels past the last band use the
	-- last band's rate (the hours per level grow with the experience per level).
	exp = {
		capFactor = 1.1,
		overCapMult = 0.02,
		capMinMinutes = 1,
		model = {{1, 100, 0.3}, {100, 300, 2.6}, {300, 500, 7.3}, {500, 700, 21.8}, {700, 800, 17.2}, {800, 900, 21.1},
			{900, 1000, 25.5}}
	},

	-- ------------------------------------------------------------------ the instance (built at runtime)
	-- A grid of slots far from the map: slot i is at origin + (i % cols, i // cols) x spacing, floors z and z + 1.
	-- The real map has no tiles there (checked in the OTBM of the full map, 18,185,071 tiles: x/y 15360-30719 hold
	-- only 26 tiles, at 16735,16438,15 and near 18944,18944,7; the main continent starts at 30720; other runtime
	-- areas use x/y 2000-15359). The grid covers x/y 20480-21503. Before 2026-10-12 it was 16 slots of 64 sqm at 8192.
	grid = {origin = {x = 20480, y = 20480, z = 7}, cols = 4, rows = 4, spacing = 256, floors = 2},
	-- Every run gets a generated map (rift_layout_core.lua, the area generator's rift themes in areagen_config.lua).
	-- Each slot holds one built layout at a time; a run that ends hands its slot to the builder, which clears it and
	-- builds the next layout in short steps (`build`), so a key normally finds a slot ready (server/README.md "Rifts",
	-- Layouts and the slot pool).
	layout = {
		enabled = true,
		-- side of the square layout by key tier and the run's time limit (seconds): {up to tier, side, limit}. A two
		-- floor layout has twoFloorScale x the side on each floor (about 1.3x the area of one floor).
		sizes = {{5, 144, 1000}, {10, 176, 1100}, {15, 208, 1260}},
		-- walkable tiles and walking distance arrival -> arena of a typical layout per band (the mean of 16 layouts
		-- per band over the four themes, tests/rift_layout_test.lua keeps them honest): the density's model
		typical = {{walkable = 5875, route = 159}, {walkable = 9133, route = 203}, {walkable = 13463, route = 263}},
		twoFloorScale = 0.72,
		-- the open waste fills more of its square than a cave: its side x this (tools/rift_layout_model.lua)
		kindScale = {waste = 0.85},
		links = 2, -- holes (with a ladder below) per floor change
		arrivalInset = 10, -- the arrival this many cells from its corner
		-- the guardian's arena in the opposite corner: a chamber of `radius` (nothing in it within `clear`), in a
		-- dungeon a room of `room` x `room`
		arena = {radius = 9, clear = 6, room = 21, inset = 15},
		safeRadius = 12, -- no pack within this many sqm of the arrival
		section = 16, -- packs and reinforcements come by sections of section x section cells ...
		minCells = 24, -- ... with at least this many walkable cells
		attempts = 4, -- a layout the validator rejects is made again with another seed
		-- areagen layout parameters per kind; *Per10k counts scale with the area (per 10,000 cells)
		kinds = {
			cave = {fill = 0.53, steps = 5, spread = 2, minRegion = 60, tunnelRadius = 1, scale = 2, smooth = 2},
			waste = {fill = 0.47, steps = 4, spread = 1, minRegion = 80, tunnelRadius = 2, scale = 3, smooth = 2},
			mixed = {fill = 0.54, steps = 5, spread = 2, minRegion = 60, tunnelRadius = 1, scale = 2, smooth = 2,
				roomsPer10k = {3, 4}, room = {9, 15}, gap = 4},
			dungeon = {roomsPer10k = {11, 14}, room = {10, 19}, gap = 3, corridor = 3, loopsPer10k = {2, 3}}
		},
		-- per rift theme: the areagen theme, the layout kinds {kind, weight} and the floors {count, weight}
		themes = {
			["Abyssal Rift"] = {areagen = "rift_abyss", kinds = {{"waste", 55}, {"cave", 45}}, floors = {{1, 100}}},
			["Obsidian Hall"] = {areagen = "rift_hall", kinds = {{"dungeon", 65}, {"mixed", 35}}, floors = {{1, 60}, {2, 40}}},
			["Ashen Crypt"] = {areagen = "rift_crypt", kinds = {{"mixed", 50}, {"dungeon", 50}}, floors = {{2, 100}}},
			["Forsaken Sanctum"] = {areagen = "rift_sanctum", kinds = {{"cave", 65}, {"mixed", 35}}, floors = {{1, 70}, {2, 30}}}
		}
	},
	-- the slot builder: one layout at a time, in steps of at most sliceMs of game loop every everyMs (the generator
	-- runs in a coroutine and yields; the clean-up and the tiles go in batches); poolReady = the idle slots kept built
	-- and ready (more are built only when the keys ask for them)
	build = {sliceMs = 10, everyMs = 40, poolReady = 6, startDelayMs = 10000},
	-- the Ember Descent (descent.lua) still builds its halls with these: wall, light, dark set and theme floors
	wallId = "darkstone", -- dark stone bricks, a piece per wall tile (arenalook_core.lua A.WALL_SETS; was 5648, a cave rock piece)
	basinId = 1481, -- coal basin (light)
	-- dark tile set (server/README.md "Dark tile set"): the Descent's walls and lights use these when installed, its
	-- floors the theme's darkStyle (data/lib/chaos_dark_paint.lua); the rifts take the dark palettes of their
	-- areagen themes instead
	dark = {enabled = true, wall = "obsidian_wall", basin = "brazier"},
	-- themes (names: the atlas, the looks, the Descent): grounds and darkStyle are the Descent's floors
	themes = {
		{name = "Abyssal Rift", grounds = {25549, 25704, 25705, 25706, 25707, 25708, 25709}, darkStyle = "abyss"}, -- "rift floor"
		{name = "Obsidian Hall", grounds = {407}, darkStyle = "hall"}, -- black marble floor
		{name = "Ashen Crypt", grounds = {13189, 12237}, darkStyle = "crypt"}, -- dark sandy floor, rutted stone floor
		{name = "Forsaken Sanctum", grounds = {415}, darkStyle = "sanctum"} -- gilded stone floor
	},

	-- ------------------------------------------------------------------ rift-exclusive looks
	-- Inside a rift every monster wears a look nothing outside the rifts uses (client outfits 2100-2115, donor creature
	-- art: client/tools/sprites/monster_looks/picks.csv; server/README.md "Rifts"). The theme picks the family; the run's
	-- monster types (sorted by level) get minion / brute / elite (one type: elite; two: brute and elite), the guardian
	-- (and both twins) the family's guardian look, and each look its name (`names`). Stats, spells, loot, corpse and
	-- credit stay the type's.
	-- Coffer waves and ambush copies wear the look too. Omen arenas keep their guardian's own look (its XML).
	-- enabled = false: every rift monster shows its world look and name again (a client pair without 2100+ shows nothing).
	looks = {
		enabled = true,
		families = {
			["Abyssal Rift"] = {minion = 2100, brute = 2101, elite = 2102, guardian = 2103}, -- eldritch
			["Obsidian Hall"] = {minion = 2104, brute = 2105, elite = 2106, guardian = 2107}, -- obsidian and magma
			["Ashen Crypt"] = {minion = 2108, brute = 2109, elite = 2110, guardian = 2111}, -- undead, ember-lit
			["Forsaken Sanctum"] = {minion = 2112, brute = 2113, elite = 2114, guardian = 2115} -- fungus blight
		},
		-- the name each look shows (creature packet, look text, damage, kill and loot lines, monster bar), per theme and
		-- rank. The family word comes first. Credit and drops stay with the pool type (bestiary, bounty, uniques, keys).
		-- A rank without a name keeps the type's name. Names must not be the name of a monster type (rift_test.lua).
		names = {
			["Abyssal Rift"] = {minion = "Abyssal Spawn", brute = "Abyssal Gazer", elite = "Abyssal Shade",
				guardian = "Abyssal Sovereign"},
			["Obsidian Hall"] = {minion = "Obsidian Hound", brute = "Obsidian Brute", elite = "Obsidian Ravager",
				guardian = "Obsidian Colossus"},
			["Ashen Crypt"] = {minion = "Crypt Thrall", brute = "Crypt Bonehulk", elite = "Crypt Reaper",
				guardian = "Crypt Dreadknight"},
			["Forsaken Sanctum"] = {minion = "Sanctum Sporeling", brute = "Sanctum Creeper", elite = "Sanctum Blightstone",
				guardian = "Sanctum Warden"}
		},
		-- looks the client pair does not draw: pair 51 retired the outfits 2101, 2102, 2105, 2106, 2109, 2110, 2112, 2113 and
		-- 2208-2212 as "unused" (the rift looks are set at runtime, so its scan of monster files did not see them), and pairs
		-- 52-56 keep them blank: a monster in such a look is invisible (tester report 2026-10-29, O309). Until a pair
		-- restores them (client/MANIFEST.md "Pair 57", prune_pair.py restore), the look plan wears the replacement listed
		-- here: our own rank variants, painted over the same base (2200 = base 2101, 2203 = 2102, 2204 = 2106, 2201 = 2112,
		-- 2206 = 2113), or the family's minion look where no variant exists. Delete the entries once the pair has the
		-- outfits again. tools/ci/check_content.py fails on any look of this block that the pair leaves blank.
		undrawn = {[2101] = 2200, [2102] = 2203, [2105] = 2104, [2106] = 2204, [2109] = 2108, [2110] = 2108,
			[2112] = 2201, [2113] = 2206},
		-- rank variants: our own looks painted over the rank's look (same size, frames and timing; client looks 2200-2207,
		-- client/tools/sprites/rift_variants.py, art_import/rift_variants.csv, monster_looks/rift_variant_picks.csv). A
		-- pack monster of a rank listed here wears one of its variants (evenly) with chance variantShare, else the rank's
		-- look; each variant shows its own name (family word first, never a monster type's name). Guardians have none.
		-- variantsOn: on since 2026-10-13 (pair 24 at 407ad9b6 has looks 2200-2207; an older pair draws nothing).
		variantsOn = true,
		variantShare = 0.4,
		variants = {
			["Abyssal Rift"] = {
				minion = {{look = 2202, name = "Abyssal Bloodeel"}}, -- crimson eel, bone fins, amber eye (base 2100)
				brute = {{look = 2200, name = "Abyssal Pallid Gazer"}}, -- bone-white, teal tentacles, cyan eyes (base 2101)
				elite = {{look = 2203, name = "Abyssal Runeshade"}} -- indigo shade, bone mask, cyan runes (base 2102)
			},
			["Obsidian Hall"] = {
				elite = {{look = 2204, name = "Obsidian Ashmane"}} -- ash-dusted obsidian, blue-white spirit-fire mane (base 2106)
			},
			["Ashen Crypt"] = {
				minion = {{look = 2205, name = "Crypt Ashwalker"}} -- pale ash skeleton, ember cracks, red hood (base 2108)
			},
			["Forsaken Sanctum"] = {
				minion = {{look = 2201, name = "Sanctum Gloomcap"}}, -- violet toadstool, pale green spots (base 2112)
				brute = {{look = 2206, name = "Sanctum Thornrot"}}, -- crimson-brown thorn vines, orange pustules (base 2113)
				elite = {{look = 2207, name = "Sanctum Mosstomb"}} -- grave-stone boulder, ash fungus, shelf mushrooms (base 2114)
			}
		},
		-- bigger guardians: 4x4 looks of our own painted over a guardian's frames with an 8-frame walk and a 4-frame idle
		-- (client/tools/sprites/big_bosses.py, spec monster_looks/big_bosses.json, art_import/big_bosses*; client looks
		-- 2208-2212). With bigGuardiansOn a rift guardian (and both Twin Guardians) and an Omen guardian whose own look is
		-- listed here wear the big look; name, stats, spells and loot stay. bigGuardiansOn: on since 2026-10-13 (pair
		-- 24 at 407ad9b6 has looks 2208-2212; an older pair draws nothing).
		-- OFF since 2026-10-29 (O309): 2208-2212 are blank in pairs 51-56 (see `undrawn`); the guardians wear the family look.
		bigGuardiansOn = false,
		bigGuardians = {
			[2103] = 2208, -- Abyssal Sovereign: void spectre, 8-frame walk (was 3 phases)
			[2107] = 2209, -- Obsidian Colossus: magma golem, 8-frame walk (was 2 phases)
			[2111] = 2210, -- Crypt Dreadknight: black plate knight, 3x3 -> 4x4 repaint, 8-frame walk (was 2 phases)
			[2115] = 2211, -- Sanctum Warden: moss golem, 8-frame walk (was 3 phases)
			[2118] = 2212 -- Thalcyra the Stormbound Seer (Omen): storm seer, 3x3 -> 4x4 repaint, 8-frame walk (was 4)
		}
	},

	-- ------------------------------------------------------------------ Greater Rift (O668, owner 2026-11-19)
	-- The rift past tier 15, endless. A Greater Rift Key opens "tier 16 and up": the tier shown is maxTier + g, g = 1, 2, 3...
	-- (rift_core.lua R.greaterInfo; a key stores rift_tier = maxTier and rift_greater = g, so every other tier lookup of a run
	-- (layout band, monster pool, loot, atlas, key chances) is the tier 15 one). Rules in rift_core.lua (R.greater*), glue in
	-- rift.lua (RF.greaterSettle), ladder and rewards in greater_ladder.lua, limits in greater_balance_config.lua, the model
	-- tools/greater_rift_model.py. server/README.md "Greater Rift (O668)".
	--   rule     per Greater tier g: every rift monster and guardian has health x (1 + health)^g and hits x (1 + damage)^g, the
	--            shown monster level is the tier 15 level + levelStep x g (the engine adds 0.15% damage a level, patch 0090),
	--            every finisher's chest gold and orbs x (1 + reward x g), at most rewardCap.
	--   clock    the run's time is the layout band's limit x mult (the tier 15 band). Sealed in at most `fraction` of it (the
	--            first row that fits) the key goes up `up` tiers (1-3); a failed rift (time up, no lives, nobody back) gives the
	--            opener a key `failDrop` tiers lower (g never under 0: a tier 15 key, mods kept).
	--   key      nameFormat (the shown tier); fragmentCost omen fragments bind a tier 16 key (`/greater key`, the Info menu
	--            entry "greater"), at most boughtPerDay a day (storage boughtStorage, +1 the day). drop: a sealed tier 15 rift
	--            (not an Omen arena) leaves one with `chance` percent, and always at the `pity`th sealed tier 15 rift in a row
	--            without one (the rift's own pity counter: a tier 15 key cannot drop a stronger one).
	--   ladder   best shown tier, then least seconds, per character, mode (solo / party of 2-5), season (windows of seasonDays
	--            from the launch, the tower's epoch) and class line (ChaosLeaderboard.lineGroups, O778). Tester bots never
	--            rank. The weekly boards greater_solo / greater_party of leaderboard_config.lua carry the tier too (the client's Leaderboards).
	--   rewards  personal best: every shown tier above the character's best of the season, at most `maxPerRun` tiers a run,
	--            pays `best` (orbs, gold to the bank, omen fragments) scaled base + perTier x (shown - firstTier). Season end:
	--            the place of the (mode, class line) board picks a bracket of `brackets` (first row with place <= upTo; a minTier
	--            row pays everybody who reached it), once per character and mode, into the inbox (the tower's delivery).
	--            pinnacle: a sealed Greater Rift gives every finisher `chance` percent x min(cap, (shown - maxTier) / perTiers)
	--            of a pinnacle fragment through ChaosPinnacle.onSource(player, source, {tier, players}) when that system is
	--            installed (O667), else nothing.
	greater = {
		enabled = true,
		-- O686 phase 3: the level the spell ranks' monster health factor H is read at for every Greater Rift monster (a tier serves levels
		-- 1500 to 2500, design 5.4: H flat at 2000, 1.31; greater_rift_model.py holds the reached tier)
		healthLevel = 2000,
		firstTier = 16,
		maxShownTier = 999, -- the crash refund marker holds the shown tier and Omen markers start at 1000
		rule = {levelStep = 25, health = 0.06, damage = 0.03, reward = 0.04, rewardCap = 3.0, goldCap = 1.25},
		-- goldCap (O754): the chest's gold rises with g at most to x1.25, the curve's gold at 2500 over that of tier 15's 1025
		-- (hunt_gold_config.lua); the orbs keep the full factor
		clock = {mult = 1.0, steps = {{fraction = 0.50, up = 3}, {fraction = 0.75, up = 2}, {fraction = 1.00, up = 1}}, failDrop = 1},
		key = {nameFormat = "Greater Rift Key (Tier %d)", fragmentCost = 150, boughtPerDay = 3, boughtStorage = 7103150,
			drop = {chance = 12, pity = 8}},
		ladder = {
			seasonDays = 30,
			checkSeconds = 60,
			rows = 10,
			staffGroup = 4,
			configKey = "chaos_greater_rift_season_done",
			boards = {solo = "greater_solo", party = "greater_party"}
		},
		rewards = {
			maxPerRun = 3,
			best = {orbFate = {id = 29857, base = 1, perTier = 0.25}, orbUpheaval = {id = 29856, base = 2, perTier = 0.5},
				gold = {base = 5000, perTier = 100}, fragments = {id = 32071, base = 10, perTier = 2}},
			brackets = {
				{upTo = 1, name = "Greater Champion", fate = 40, upheaval = 80, fragments = 150},
				{upTo = 3, name = "Greater Vanguard", fate = 25, upheaval = 50, fragments = 100},
				{upTo = 10, name = "Greater Delver", fate = 15, upheaval = 30, fragments = 60},
				{upTo = 50, name = "Greater Seeker", fate = 8, upheaval = 16, fragments = 30},
				{minTier = 20, name = "Greater Rifter", fate = 3, upheaval = 6, fragments = 10}
			},
			pinnacle = {chance = 2.0, perTiers = 5, cap = 3, source = "greater_rift"}
		}
	}

}
