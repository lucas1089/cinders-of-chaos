-- Ember Easter / Páscoa das Brasas (O924): the seasonal Easter event of the Brazilian players. Ember eggs from the hunts,
-- a daily egg hunt beside the temples, the Ancestral Egg boss at 18:00 Brasilia time and Ovidia the Egg Keeper's
-- exchange (easter_event.lua; pure part easter_event_core.lua; tests/easter_event_test.lua; client game_easter;
-- server/README.md "Ember Easter (O924)", docs/PASCOA.md). Returned as a table. No engine calls. Lua 5.1 / LuaJIT and 5.3.
local C = {}

C.enabled = true -- on, but it runs only inside its window (or while /pascoa on forces it open)

-- the window: Palm Sunday (Easter - 7 days) 00:00 to the Sunday after Easter (Easter + 7) 23:59, Brasilia time on the
-- game clock (timezone_core.lua ChaosTimezone, UTC-3, no daylight saving since 2019). Easter Sunday comes from data/lib/chaos_easter.lua (shared with
-- the Carnaval event). 2027: 21 March - 4 April; 2028: 9 - 23 April.
C.window = {daysBefore = 7, daysAfter = 7}
-- utcOffsetMinutes: unset, the game clock decides (timezone_config.lua offsetMinutes); a number here wins (tests)
C.tickSeconds = 30 -- the open / shut check, the egg hunt's daily spots and the boss clock
C.staffGroup = 4 -- /pascoa status; on / off / auto need the economy group (5) like the other world switches
C.switchGroup = 5

-- player storages 7103270 - 7103279 (server/README.md "Storage keys"): +0 the day (yyyymmdd) of +1, +1 ember eggs
-- dropped that day, +2 the day of +3, +3 hidden eggs found that day, +4 the day of the boss bonus, +5 the year whose
-- left-over eggs were turned into gold; +6..7 free. Global storages of the same block: +8 the day the boss came,
-- +9 the forced state (0 = the window decides, 1 = open, 2 = shut).
C.storage = {dropDay = 7103270, dropCount = 7103271, findDay = 7103272, findCount = 7103273, bossDay = 7103274,
	convertYear = 7103275}
C.globalStorage = {bossDay = 7103278, force = 7103279}
C.keptAs = {bossDay = "chaos_event_easter_boss", force = "chaos_event_easter"} -- their server_config rows (Chaos.keepValue)

-- action ids 47980 - 47989: 47980 a hidden egg on the ground (the spot is its custom attribute); +1..9 free
C.aid = {hidden = 47980}

-- the extended opcode of the client module game_easter (server/README.md "Opcode collision check")
C.opcode = 143 -- ChaosOpcodes.easter

-- the ember egg: the event's currency, a stock stackable egg the pair draws (the red coloured egg); the hidden egg on
-- the ground is the yellow one (it is never kept: finding it turns it into the gift)
C.egg = 6542
C.hiddenEgg = 6541

-- ember eggs from hunt kills: the chance of one egg (percent) by the pool level of the monster (ChaosLoot.poolLevelOf),
-- higher at the late levels where an hour has fewer kills (about 4 eggs an hour of hunting everywhere:
-- gold_faucets_balance_config.lua huntKills), and a cap a character a Brasilia day. Never a summon, a boss or a monster
-- of an instanced mode (the same rules as the Christmas monsters).
C.drop = {
	bands = {
		{to = 299, chance = 0.25},
		{to = 999, chance = 0.35},
		{to = 99999, chance = 0.45}
	},
	minLevel = 8, -- the killer's level
	dailyCap = 30
}

-- the egg hunt: each Brasilia day `perTown` spots of each town's list hide an egg (the list turns with the day). The
-- first character to use a spot's egg takes its gift; a character takes at most `perDay` a day. The offsets are from the
-- town's temple (Town(id):getTemplePosition()); they are not checked against the map: a spot whose tile is blocked
-- moves to the nearest free tile within 3 (ChaosSpawnTile), or hides no egg that day.
C.hunt = {
	perTown = 2,
	perDay = 3,
	minLevel = 8,
	towns = {
		{town = 2, spots = {{-6, -3}, {7, -2}, {-3, 6}, {5, 6}}}, -- Cinderhold
		{town = 1, spots = {{-5, 2}, {6, 1}, {0, -6}}}, -- Mirewake
		{town = 4, spots = {{-5, 3}, {4, 4}, {0, -5}}}, -- Thornmere
		{town = 5, spots = {{-4, 3}, {5, -1}, {2, 5}}} -- Gloamroot
	},
	-- the gift of a found egg: eggs, an orb now and then, and bank gold = goldHours x the hunt gold an hour of the
	-- character's level (hunt_gold_config.lua `hunting`)
	gift = {eggs = 6, goldHours = 0.02, orbs = {{item = 29851, count = 1, chance = 60}}} -- Orb of Awakening
}

-- the Ancestral Egg: once a Brasilia day at hour:minute it hatches in a hunt of a random band (a hunt of the teleport
-- room whose level band overlaps it), announced `announceMinutes` before. It stays `stayMinutes`, then crumbles.
-- One monster file (data/monster/monsters/chaos/easter/ancestral_egg.xml, a stock look recoloured, no new art); the band
-- sets its health (x Chaos.scaleHealth at the band's level) and the factor on its damage (monster_damage.lua reads
-- ChaosEasterEvent.damageMultOf). Every character that hurt it gets `bonusEggs` once a day on top of the corpse loot.
C.boss = {
	name = "Ancestral Egg",
	hour = 18, minute = 0,
	announceMinutes = 10,
	stayMinutes = 30,
	bonusEggs = 15,
	bands = {
		{from = 50, to = 249, level = 150, health = 90000, damage = 0.45},
		{from = 250, to = 749, level = 500, health = 420000, damage = 1.0},
		{from = 750, to = 1499, level = 1100, health = 1100000, damage = 1.8},
		{from = 1500, to = 2500, level = 2000, health = 2400000, damage = 2.6}
	},
	spot = {ahead = 8, radius = 5, maxPath = 40} -- tiles from the hunt's arrival tile
}

-- Ovidia the Egg Keeper: beside Cinderhold's temple while the event is open (npc_place.lua); the exchange window opens
-- with "ovos" / "eggs" / "troca" to her (and stays open while she is in reach); a trade needs her within `range` tiles.
C.npc = {name = "Ovidia the Egg Keeper", town = 2, range = 4,
	offsets = {{-5, 2}, {5, 2}, {-5, -2}, {5, -2}, {-7, 0}, {7, 0}}}

-- the exchange: price in ember eggs. kind "cosmetic": a cosmetics key (ChaosCosmetics.grant, account wide, once; the
-- head and cape pieces of the pair 83 wear, data/lib/chaos_wst_wear_ids.lua, and a store footprint: looks the pair
-- already draws); kind "items": {{id, count}, ...}; kind "box": the Ember Basket, one roll of `box`.
C.shop = {
	{key = "ears", kind = "cosmetic", cosmetic = "head_swift_ears", price = 120, name = "Swift Ears (head piece)"},
	{key = "flowers", kind = "cosmetic", cosmetic = "head_flower_crown", price = 100, name = "Flower Crown (head piece)"},
	{key = "petals", kind = "cosmetic", cosmetic = "cape_petal_cape", price = 150, name = "Petal Cape"},
	{key = "dove", kind = "cosmetic", cosmetic = "cape_dove_wing_capelet", price = 150, name = "Dove Wing Capelet"},
	{key = "footpetal", kind = "cosmetic", cosmetic = "foot_petal", price = 90, name = "Petal Trail (footprints)"},
	{key = "basket", kind = "box", price = 20, name = "Ember Basket"},
	{key = "awakening", kind = "items", items = {{29851, 3}}, price = 8, name = "3 Orbs of Awakening"},
	{key = "upheaval", kind = "items", items = {{29856, 1}}, price = 15, name = "Orb of Upheaval"},
	{key = "whetstones", kind = "items", items = {{32256, 2}}, price = 10, name = "2 Whetstones"}
}

-- the Ember Basket: weights out of their sum. "eggs" gives eggs back; "cosmetic" one cosmetic of the shop the account
-- does not own yet (all owned: fallbackEggs)
C.box = {
	{kind = "items", items = {{29851, 4}}, weight = 40},
	{kind = "items", items = {{29856, 1}}, weight = 25},
	{kind = "items", items = {{32256, 3}}, weight = 20},
	{kind = "eggs", eggs = 30, weight = 12},
	{kind = "cosmetic", weight = 3}
}
C.boxFallbackEggs = 60

-- eggs left in the backpack after the window turn into bank gold, once a year a character, at the next login or tick:
-- goldHours an egg x the hunt gold an hour of the character's level (eggs in the depot stay eggs)
C.leftover = {goldHours = 0.0006}

-- the client calendar (ChaosEvents.dynamic) while open
C.calendar = {name = "Ember Easter", description = "Ember eggs in the hunts, an egg hunt beside the temples, the Ancestral Egg at 18:00."}

-- every message, in English; pt-BR in i18n_strings.lua (tests/i18n_test.lua checks)
C.messages = {
	opened = "Ember Easter has begun! Ember eggs in the hunts, hidden eggs beside the temples and Ovidia the Egg Keeper in Cinderhold.",
	closed = "Ember Easter is over. See you next year!",
	shut = "Ember Easter is not open now.",
	testers = "Ember Easter is the players' event: the testers stay out of it.",
	eggDrop = "An ember egg rolls out of the ashes!",
	found = "You found a hidden egg: %d ember eggs and %d gold in the bank.",
	foundOrb = "Inside the egg: %d %s.",
	taken = "Someone found this egg first. More hide tomorrow.",
	findCap = "You found %d hidden eggs today. Leave the rest to the others.",
	lowLevel = "Come back at level %d.",
	stale = "This egg went cold. Fresh eggs hide every day.",
	announce = "The Ancestral Egg stirs! It hatches in %d minutes at %s (levels %d-%d).",
	hatched = "The Ancestral Egg has hatched at %s (levels %d-%d)!",
	crumbled = "The Ancestral Egg crumbles back into ash.",
	slain = "The Ancestral Egg is broken! Its embers scatter.",
	bossBonus = "First Ancestral Egg of the day: %d ember eggs.",
	eggs = "You need %d ember eggs; you hold %d.",
	owned = "Your account owns %s already.",
	bought = "You trade %d ember eggs for %s.",
	basket = "The Ember Basket holds: %s.",
	basketEggs = "%d ember eggs",
	far = "Trade with Ovidia the Egg Keeper beside Cinderhold's temple.",
	failed = "That did not work. Your eggs are kept.",
	converted = "Ember Easter is over: your %d ember eggs turned into %d gold in the bank."
}

return C
