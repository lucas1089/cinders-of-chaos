-- altar_config.lua: every number of the Altar of Embers (O874; pt-BR "Altar das Brasas"), the season mechanic of a
-- season whose season_config.lua entry says `mechanic = "altar"`. Rules: altar_core.lua (tests/altar_test.lua); engine
-- glue: altar.lua; client: game_altar (extended opcode ChaosOpcodes.altar = 161). Plain table, loaded with dofile.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls. server/README.md "Altar of Embers (O874)".
--
-- What it is: while a season with this mechanic runs, a kill of a season character in a hunt may light an Altar of
-- Embers next to the corpse (the ember ground pickup of pickups_config.lua, owner only). The character who steps on it
-- gets two choices drawn from `choices` (by weight, never the same twice). Each choice is a deal: the monsters near the
-- altar get stronger (`hp`: percent more health) and the character gets a reward (`reward`). The reward of a pack deal is
-- paid in the corpse of the last of the empowered monsters; the orb deal is a timed roll on the character's own kills.
--
-- Season cadence: a season runs 13 weeks (season_config.lua lengthDays = 91). The mechanic of a season is chosen for the
-- whole 13 weeks; at the end of the season it goes away with it (it is not part of the standard realm).
--
-- Balance: the gold of the gold deals is held by tools/gold_faucets_model.lua (--check: at most 1.5x the hunt curve with
-- the hunt's own kills, input `altar` of gold_faucets_balance_config.lua). No deal rolls a unique, a set piece or a
-- pinnacle fragment (`chaseFree`, held by altar_core.lua A.validate), so the chase pity sources of chase_pity_config.lua
-- and tools/chase_pity_model.lua do not move.
return {
	-- OFF until the owner switches it on: live is unaffected while this is false (owner decision, O874)
	enabled = false,
	-- the season_config.lua `mechanic` value that turns this system on for that season
	mechanic = "altar",
	-- the 13-week cadence the mechanic is sized for (season_config.lua lengthDays of the season); documentation and a test
	seasonWeeks = 13,

	-- extended opcode (chaos_constants.lua ChaosOpcodes.altar) and the player storage block 7103220 - 7103229
	-- (server/README.md "Storage keys"): +0 os.time of the last altar lit for the character, +1 os.time the orb roll ends,
	-- +2 the orb deal's chance per 10000 while it runs, +3 .. +9 free
	opcode = 161,
	storage = {base = 7103220, lastAltar = 0, orbUntil = 1, orbChance = 2, last = 7103229},

	-- ------------------------------------------------------------------ the spawn
	spawn = {
		oneIn = 500, -- one kill in this many lights an altar (a season character's kill in a hunt)
		cooldownSeconds = 1200, -- at most one altar per character every 20 minutes (3 an hour at most)
		minLevel = 20, -- the character's level
		minMonsterHealth = 40, -- critters never light one
		ttlSeconds = 60, -- the altar burns this long on the ground
		ownerWindowSeconds = 60 -- only the owner may touch it for this long (the whole life: it is the owner's)
	},

	-- ------------------------------------------------------------------ the offer
	offer = {
		count = 2, -- choices per altar
		seconds = 30, -- the window waits this long for a pick, then the altar goes out with nothing
		radius = 5, -- monsters within this many tiles of the altar (same floor) make the pack
		packMin = 2, -- fewer monsters than this near the altar: it stays cold (the ember stays on the ground)
		packMax = 8, -- at most this many monsters are empowered
		packSeconds = 300 -- a pack not cleared in this time pays nothing
	},

	-- no deal rolls a chase drop: a reward kind of this list is refused by A.validate
	chaseFree = true,
	chaseKinds = {"unique", "set", "fragment"},

	-- ------------------------------------------------------------------ the deals
	-- key: the client's name key (game_altar altarlogic.lua NAMES); weight: the draw weight; hp: percent more health for
	-- every monster of the pack. reward:
	--   {kind = "gold", minutes = M}   gold of M minutes of the hunt curve (hunt_gold_config.lua `hunting` at the
	--                                  character's level) in the corpse of the last monster of the pack
	--   {kind = "rare"}                one Rare item (the rarity `rarityKey`) of the last monster's own gear loot in its
	--                                  corpse, at the item level a normal drop of that monster gets (ChaosLoot.dropLevel)
	--   {kind = "orbs", minutes = M, chance = C}   for M minutes every kill of the character drops one cheap crafting orb
	--                                  (`orbKeys`) with chance C per 10000; no pack reward
	choices = {
		{key = "tithe", weight = 30, hp = 30, reward = {kind = "gold", minutes = 5}},
		{key = "hoard", weight = 15, hp = 60, reward = {kind = "gold", minutes = 8}},
		{key = "kindle", weight = 25, hp = 40, reward = {kind = "rare"}},
		{key = "orbfire", weight = 20, hp = 25, reward = {kind = "orbs", minutes = 10, chance = 250}},
		{key = "smolder", weight = 10, hp = 50, reward = {kind = "orbs", minutes = 15, chance = 300}}
	},
	-- the rarity of the kindle deal's item, by its key in data/lib/chaos_rarity.lua (R.byKey): the stored id is read from
	-- there (altar_core.lua A.rarityId), never written here (stored id 3 is Magic, Rare is 4)
	rarityKey = "rare",
	-- cheap crafting orbs only (data/lib/chaos_crafting.lua keys): Awakening, Gilding, Upheaval
	orbKeys = {"transmutation", "alchemy", "chaos"},

	-- messages (Chaos.t keys, pt-BR in i18n_strings.lua)
	messages = {
		lit = "An Altar of Embers flares up beside you. Step on it to make a deal.",
		cold = "The altar stays cold: it needs monsters near it.",
		picked = "The embers take your deal: %d monsters burn brighter.",
		gold = "The Altar of Embers pays %d gold.",
		rare = "The Altar of Embers gives you a Rare item.",
		orbs = "The Altar of Embers kindles your luck: an orb roll on your kills for %d minutes.",
		orbDrop = "The embers leave an orb: %s.",
		ended = "The embers of your altar went out.",
		lost = "The altar's pack is gone: the deal pays nothing."
	}
}
