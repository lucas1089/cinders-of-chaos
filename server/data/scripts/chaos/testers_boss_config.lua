-- Tester copies of the key bosses (testers_boss.lua, O652, server/README.md "The rest of the closed audit (O589)" step 10). Plain data, Lua 5.1 / LuaJIT
-- and 5.3.
return {
	enabled = true,

	-- no player within this many tiles of the bot (one floor): a copy is made in secret, only while nobody can see it (the goblin's rule, O650)
	clearRadius = 40,
	-- no copy within this many tiles of a lair's boss spawn (the Boss Spawns tracker matches a kill by its place; the lair is the players')
	lairGuard = 45,
	-- the copy appears this many tiles from the bot (the first free tile of a ring, nearest to this)
	spotDistance = 7,
	-- tiles round the copy that make its fight arena (boss_mechanics.lua attach, a box of walkable tiles outside protection zones)
	arenaRadius = 10,
	-- tiles within which the guide says fight; the bot's own rotation does the rest
	reach = 6,
	-- O990: the wild monsters within this many tiles of the copy's spot are removed when it is made (TEST ONLY, no player near): the
	-- arena (10) and the bot's place 7 tiles off it, plus a monster's sight. Live run 48918307807: made at the hunt spot, the copy stood
	-- in a pack; the bot fought the pack, not the copy, and a Ranger died three times to it. 0: none removed
	quietRadius = 16,
	-- O992: seconds between two quiet passes while the copy lives (B.quietTick): the spawns of the hunt refill the arena out of the bot's view.
	-- Live run 48955050691: a level 500 Ranger died 49 s into the fight to a distorted phantom and two apparitions of the hunt, and in the
	-- next fight the pack drained its mana shield from 68% to 18% in 2 s. 0: only the pass at the creation
	quietEvery = 2,
	-- the copy's health as a share of the boss's: a copy is hurt by one tester, so it is made weak enough to fall in a few minutes; its
	-- telegraphs, adds and enrage are the boss's own (the mechanics read the health the copy has)
	healthShare = 0.02,
	-- seconds a copy stays when nobody kills it (then it is removed, nothing is paid)
	lifeSeconds = 480,

	-- the bosses a tester may ask for (the names of boss_mechanics_config.lua profiles with telegraphs): the highest `refLevel` the bot's level
	-- reaches is chosen. Weekly island bosses and the arena world bosses are the players' events (testers do not enter them); their mechanics are played here.
	bosses = {
		"Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus",
		"Talath", "Malgrath, the Drowned Crown"
	},
	-- O981 b: the act bosses of the campaign (campaign_bosses_config.lua, open world, solo), asked by name only (`!tester boss spawn caelith`,
	-- testers.py --boss): the default pick above stays the key bosses. A copy of one shows its effect layer (an outfit shader from client pair
	-- 120, campaign_bosses.lua) and, for Caelith, the swap of each fight phase; the probe names the shader set in each phase.
	actBosses = {"O Carniçal do Poço", "Grael", "Velkara", "Ithrael", "Malchior", "Thraxas", "Caelith"},
	-- an act boss copy keeps this share of its health (O981 c). The act bosses are 150 s solo fights for the median class at the boss's level
	-- (tools/boss_length_model.py CAMPAIGN_BOSSES); a bot asks for one by name at a higher level, so the copy is sized for the median class
	-- at level 500 (tools/class_dps_model.py: 3389 a second on one target, x 0.60 kept by a boss's armour and resistances = 2033 a second,
	-- uptime 0.85): Caelith's 196,000 in game x 0.55 = 108,000, about 62 s to the kill and 42 s to its third phase (33%); a bot under the
	-- median (the live run of 2026-12-10: about 900 a second with its walk and heals) takes about 120 s, inside the act budget of
	-- tester_checks.py BOSS_ACT_BUDGET (420 s of the copy's 480). At 0.15 (before) the copy fell in about 17 s and a phase lasted one or two looks.
	actHealthShare = 0.55,
	-- O981 c: the hits of an act boss copy on its own tester x this (its melee, spells and telegraph shares; nobody else is hit by it, the real
	-- boss is untouched). The check proves the phases and their layers, not the boss's balance (boss_length_model.py and campaign_boss_model.py hold
	-- that): the live run of 2026-12-10 saw a level 500 Mystic (4,120 health) die to Caelith in 20 s, 7 hits of up to 2,357 (57%), with
	-- the copy at 57% and its third phase never seen by the bot. At 0.25 its biggest hit is about 590 (14% of that health) and a telegraph
	-- share of 0.4 is 10%, so the bot's heal rule (a spell or a potion a second) keeps it up through all three phases.
	actDamageShare = 0.25
}
