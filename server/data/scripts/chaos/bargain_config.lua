-- bargain_config.lua: every number of the Ember Pacts (O921; pt-BR "Pactos de Brasa"). Rules: bargain_core.lua
-- (pure, tests/bargain_test.lua); engine glue: bargain.lua (hooks in rift.lua and monster_tiers.lua); client: game_bargain
-- (extended opcode ChaosOpcodes.bargain = 139). Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
-- No engine calls. server/README.md "Ember Pacts (O921)", docs/PACTOS_DE_BRASA.md (pt-BR design).
--
-- What it is: during a rift run the party is offered three bargains, at the start and at two checkpoints of the kill
-- count. A bargain pairs one buff of EVERY monster of the run (from the moment it is taken: the living ones and the ones
-- still to come, shown on their monster bars) with a reward that fits it, paid only when the bargain's condition is met
-- (kill N affixed monsters, reach the next checkpoint, kill the guardian). A stronger grade (I-III) of the same bargain
-- buffs more and pays more. Bargains stack up to `cap` (one more from key tier `capExtraFrom`). A run that fails loses
-- every bargain not paid yet; a chest reward rides the chest, so it is lost with a failed run too.
--
-- The core does not know rifts: any timed run content can hold a state of its own (B.newState) and call it. Rifts are the
-- first content wired (bargain.lua): a timed run, a known kill count to place checkpoints on, magic / rare / legendary
-- monsters, a guardian, a chest per finisher and run effects (fx) that the hits already read live.
--
-- Balance: the gold of the richest gold bargain is held by tools/gold_faucets_model.lua (--check, the rift rows with the
-- bargain on top); no bargain rolls a unique, a set piece or a pinnacle fragment (`chaseFree`, held by B.validate), and the
-- rarity bargain stays inside the rift's own summed rarity cap (rift_config.lua bonusCap.rarity), so the chase pity sources
-- (chase_pity_model.lua, lowest p) do not move; the hardest stack against the median class: tools/bargain_model.py --check.
return {
	-- OWNER: off until the owner sees it in the client. true turns it on for rifts: a party that skips every offer plays the
	-- rift exactly as before (owner 2026-12-08)
	enabled = false,

	-- extended opcode (chaos_constants.lua ChaosOpcodes.bargain; server/README.md "Opcode collision check"). No storage: the
	-- state lives in the run (a restart ends the run, and the rift's own refund marker gives the key back)
	opcode = 139,

	-- bargains in force at once, and one more from this key tier (a rift key's tier; a Greater Rift counts as 15)
	cap = 3,
	capExtraFrom = 10,

	-- the offers: at the start of the run and at each checkpoint but the last (the guardian's call). `checkpoints` are percent
	-- of the guardian threshold (rift run.bossAt); 100 is the guardian's call. An offer waits `seconds` for a pick (the clock
	-- of the run keeps running), then goes with nothing. `count` cards an offer.
	checkpoints = {34, 67, 100},
	offer = {count = 3, seconds = 30},

	-- the grade of a card by the key tier: {up to tier, {weight I, weight II, weight III}}; the last row covers every tier above
	grades = {
		{4, {70, 30, 0}},
		{9, {40, 45, 15}},
		{99, {20, 45, 35}}
	},
	gradeNames = {"I", "II", "III"},

	-- the rift's summed rarity bonus never passes this with a rarity bargain (rift_config.lua bonusCap.rarity, the cap a key
	-- alone reaches without tier IV / V modifiers): the chest's rarity stays inside what a key can already give
	rarityCap = 75,

	-- no bargain pays a chase drop (B.validate refuses these reward kinds)
	chaseFree = true,
	chaseKinds = {"unique", "set", "fragment"},

	-- ------------------------------------------------------------------ the bargains
	-- key: the client's name key (game_bargain bargainlogic.lua NAMES); group: at most one of a group in force (and a brand
	-- only of the element the key's own brand has, when it has one); weight: the draw weight.
	-- buff (every monster of the run, values by grade I-III):
	--   health     percent more maximum health (the living ones scaled at once, keeping their share of health)
	--   speed      speed points more (the rift's Haste unit)
	--   damage     percent more damage (rift fx.damage)
	--   brand      percent of their damage added as extra `element` (rift fx.brand)
	--   fester     percent chance a hit festers for 40% more as earth over 6 s (rift fx.fester)
	--   resist     percent less elemental damage taken (rift fx.resist)
	--   rares      that many living normal monsters become rare at once (their health and damage as a rare's)
	-- reward (values by grade; `per` = paid to every member inside at the condition, `chest` = added to each finisher's chest):
	--   rolls   (chest) item rolls more                  gold    (chest) percent more chest gold
	--   rarity  (chest) percent rarity more (rarityCap)  chaos   (chest) Orbs of Upheaval more
	--   essence (per)   essences of `family` (O870, the tier of the key's level band)
	--   xp      (per)   minutes of the leveling model's experience at the member's level (rift_config.lua exp.model)
	-- cond (values by grade where it has a count):
	--   affixed     kill that many magic, rare or legendary monsters after the bargain is taken
	--   rares       kill the monsters the bargain turned rare (or that many rare / legendary ones when fewer were there)
	--   checkpoint  reach the next checkpoint (the guardian's call counts as the last one)
	--   guardian    kill the guardian (the last of the twins)
	bargains = {
		{key = "vigor", weight = 100, buff = {kind = "health", values = {15, 25, 40}},
			reward = {kind = "rolls", values = {1, 2, 3}}, cond = {kind = "guardian"}},
		{key = "haste", weight = 100, buff = {kind = "speed", values = {30, 60, 90}},
			reward = {kind = "gold", values = {15, 25, 40}}, cond = {kind = "checkpoint"}},
		{key = "brutality", weight = 90, buff = {kind = "damage", values = {5, 8, 12}},
			reward = {kind = "xp", values = {3, 5, 8}}, cond = {kind = "affixed", values = {4, 6, 8}}},
		{key = "emberbrand", group = "brand", weight = 50, buff = {kind = "brand", element = "fire", values = {6, 10, 14}},
			reward = {kind = "essence", family = "flame", values = {1, 2, 3}}, cond = {kind = "affixed", values = {3, 5, 7}}},
		{key = "frostbrand", group = "brand", weight = 50, buff = {kind = "brand", element = "ice", values = {6, 10, 14}},
			reward = {kind = "essence", family = "frost", values = {1, 2, 3}}, cond = {kind = "affixed", values = {3, 5, 7}}},
		{key = "stormbrand", group = "brand", weight = 50, buff = {kind = "brand", element = "energy", values = {6, 10, 14}},
			reward = {kind = "essence", family = "storm", values = {1, 2, 3}}, cond = {kind = "affixed", values = {3, 5, 7}}},
		{key = "festering", weight = 60, buff = {kind = "fester", values = {10, 15, 20}},
			reward = {kind = "essence", family = "venom", values = {1, 2, 3}}, cond = {kind = "affixed", values = {3, 5, 7}}},
		{key = "gathering", weight = 80, buff = {kind = "rares", values = {3, 5, 8}},
			reward = {kind = "rarity", values = {15, 25, 40}}, cond = {kind = "rares"}},
		{key = "warding", weight = 80, buff = {kind = "resist", values = {10, 15, 20}},
			reward = {kind = "chaos", values = {1, 2, 3}}, cond = {kind = "guardian"}}
	},

	-- the bar line a bargain adds to every monster of the run (monster_tiers.lua info mods; the client's chip key is the
	-- name in lower case without spaces: game_monsterbar monsterbarstyle.lua S.MODS)
	barNames = {
		vigor = "Pact Vigor", haste = "Pact Haste", brutality = "Pact Brutality", emberbrand = "Pact Ember",
		frostbrand = "Pact Frost", stormbrand = "Pact Storm", festering = "Pact Fester", gathering = "Pact Gathering",
		warding = "Pact Warding"
	},

	-- messages (Chaos.t keys, pt-BR in i18n_strings.lua)
	messages = {
		offered = "An ember pact is offered: choose one, or let it pass.",
		taken = "%s took an ember pact. Every monster of the rift grows stronger.",
		paid = "An ember pact is fulfilled: its reward is yours.",
		chest = "An ember pact is fulfilled: its reward waits in the rift chest.",
		lost = "The rift collapsed: %d unpaid pact(s) lost.",
		full = "No more pacts can be taken in this rift.",
		gone = "That pact is no longer offered."
	}
}
