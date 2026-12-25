-- The Ember Carnival / Carnaval das Brasas (O923): a seasonal event for the Carnival days of Brazil (carnaval.lua, pure
-- part carnaval_core.lua; tests/carnaval_test.lua; server/README.md "Ember Carnival (O923)", docs/CARNAVAL.md).
-- Returned as a table, loaded as ChaosCarnavalConfig. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- The window moves with Easter (data/lib/chaos_easter.lua, shared with the Easter event): Carnival Tuesday is Easter
-- Sunday minus 47 days. The event opens on the Friday before it at 00:00 and shuts on Ash Wednesday at 14:00, Brasilia
-- time (a fixed UTC-3 clock: UTC minus 180 minutes; Brazil has had no summer time since 2019). 2027: 5 Feb 00:00 to
-- 10 Feb 14:00. 2028: 25 Feb 00:00 to 1 Mar 14:00 (a leap year).
local C = {}

C.enabled = true -- on, but it only runs inside its window (or while a gamemaster forces it open)

C.opcode = 134 -- ChaosOpcodes.carnaval; client game_carnaval (README "Opcode collision check")
-- the clock: the game clock of timezone_core.lua (Brasilia, UTC-3); C.utcOffsetMinutes would override it (tests only)
-- days from Carnival Tuesday and the Brasilia hour: the Friday before at 00:00, Ash Wednesday at 14:00
C.window = {startDays = -4, startHour = 0, endDays = 1, endHour = 14}
C.tickSeconds = 30 -- the open / shut check, the parade clock, the expiry of leftover confete of online characters
C.staffGroup = 4 -- /carnaval status; on / off / auto / parade need the economy group (5) like the other world switches
C.switchGroup = 5

-- player storages 7103260 - 7103269 (server/README.md "Storage keys"):
--   +0 the Brasilia day (yyyymmdd) of the character's last parade gift, +1 confete held, +2 the season (Brasilia year)
--   of that confete, +3 fireworks charges, +4..+8 free
-- GLOBAL storage 7103269 (Game.setStorageValue): the forced state (0 = the window decides, 1 = open, 2 = shut)
C.storage = {base = 7103260, last = 7103269, giftDay = 7103260, confete = 7103261, season = 7103262, fireworks = 7103263}
C.globalStorage = {force = 7103269}
C.keptAs = {force = "chaos_event_carnaval"} -- its server_config row: it survives a restart (Chaos.keepValue)

-- the masked revelers: a natural respawn of a hunt monster (the bounty pool's level, ChaosLoot.poolLevelOf) becomes a
-- reveler at 1 in spawn.oneIn: the same monster, recoloured in its band's carnival colours (an outfit look shows them;
-- every reveler bursts in confetti when it appears and falls). Like the Christmas monsters: no map write, at most
-- spawn.maxAlive on the server and spawn.perCell in one cell x cell square of a floor; they go away when the event shuts.
C.spawn = {oneIn = 40, maxAlive = 80, perCell = 2, cell = 64, delayMs = 50, minLevel = 8}
-- one colour set {head, body, legs, feet} per hunt band (pool level), so each band parades its own colours
C.bands = {
	{from = 8, to = 149, colours = {79, 94, 82, 79}}, -- gold and red
	{from = 150, to = 399, colours = {88, 79, 88, 82}}, -- blue and gold
	{from = 400, to = 799, colours = {94, 82, 94, 79}}, -- red and green
	{from = 800, to = 1299, colours = {113, 79, 113, 88}}, -- purple and gold
	{from = 1300, to = 1899, colours = {77, 113, 77, 94}}, -- orange and purple
	{from = 1900, to = 2500, colours = {79, 88, 94, 82}} -- every colour of the parade
}
-- confete of one reveler: every player with at least minShare of its damage gets a roll of `count`
C.confete = {count = {3, 6}, minShare = 0.10}

-- the daily parade: at hour:minute Brasilia time a column of revelers (the NPC `npc`, `size` of them, `gap` tiles apart)
-- leaves each temple and walks the waypoints (offsets from the temple, joined tile by tile; a tile a reveler cannot
-- stand on is skipped), one tile every stepMs. A player within followRadius of the head at followShare of the steps and
-- within endRadius of the last tile at the end gets the gift, once a Brasilia day per character (level minLevel+).
-- towns: nil = every town of the map; skipTowns: town ids without a parade (the temple yard too small)
C.parade = {hour = 20, minute = 0, warnMinutes = 5, slackSeconds = 600, npc = "Ember Reveler", size = 6, gap = 1,
	stepMs = 900, followRadius = 4, followShare = 0.6, endRadius = 5, minLevel = 8, towns = nil, skipTowns = {},
	waypoints = {{0, 3}, {6, 3}, {6, -3}, {-6, -3}, {-6, 3}, {0, 3}},
	-- head / body / legs / feet of each reveler in the column (looked up by its place, wrapping)
	colours = {{79, 94, 82, 79}, {88, 79, 88, 82}, {94, 82, 94, 79}, {113, 79, 113, 88}, {77, 113, 77, 94}, {82, 88, 79, 94}},
	effects = {"CONST_ME_FIREWORK_YELLOW", "CONST_ME_FIREWORK_RED", "CONST_ME_FIREWORK_BLUE"}}
-- the parade gift: confete, a little gold into the bank (goldHours x the hunt gold an hour of the level,
-- hunt_gold_config.lua `hunting`; tools/gold_faucets_model.lua holds it) and cheap orbs {item, count}
C.gift = {confete = 25, goldHours = 0.03, orbs = {{29851, 1}}}

-- King Momo, the confete exchange: placed beside the temple of town momoTown while the event is open (the first free
-- tile of `offsets`), gone when it shuts. "trade" / "trocar" opens the window; buying needs reach (tiles) of him.
C.momo = {name = "King Momo", town = 2, offsets = {{2, 1}, {-2, 1}, {2, -1}, {-2, -1}, {3, 0}, {-3, 0}}, reach = 4}

-- the shop, prices in confete. kind "cosmetic": cosmetics_config.lua key, ChaosCosmetics.grant (account wide, once; head
-- and cape pieces of the pair 83 wear, data/lib/chaos_wst_wear.lua, no new art: the masks of the carnival);
-- kind "fireworks": `charges` fireworks (the button of the window, the stock firework effects); kind "items": {{id, count}}
C.shop = {
	{key = "mask", kind = "cosmetic", cosmetic = "head_crow_skull_mask", price = 350, name = "Crow Skull Mask (head piece)"},
	{key = "crest", kind = "cosmetic", cosmetic = "head_feather_crest", price = 400, name = "Feather Crest (head piece)"},
	{key = "crown", kind = "cosmetic", cosmetic = "head_flower_crown", price = 350, name = "Flower Crown (head piece)"},
	{key = "cape", kind = "cosmetic", cosmetic = "cape_petal_cape", price = 450, name = "Petal Cape"},
	{key = "fireworks", kind = "fireworks", charges = 10, price = 15, name = "10 fireworks"},
	{key = "awakening", kind = "items", items = {{29851, 3}}, price = 20, name = "3 Orbs of Awakening"},
	{key = "upheaval", kind = "items", items = {{29856, 1}}, price = 40, name = "Orb of Upheaval"},
	{key = "whetstones", kind = "items", items = {{32256, 2}}, price = 30, name = "2 Whetstones"}
}

-- fireworks: one charge sends `effects` round the character (the ring of `ring` offsets), at most one every cooldownMs
C.fireworks = {cooldownMs = 3000, ring = {{0, 0}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {-1, -1}, {1, -1}, {-1, 1}},
	effects = {"CONST_ME_FIREWORK_YELLOW", "CONST_ME_FIREWORK_RED", "CONST_ME_FIREWORK_BLUE"}}

-- confete left when the season's window has ended turns into bank gold: goldPerConfeteHours x the hunt gold an hour of
-- the level, a confete (2000 confete = one hour of hunting gold), at the next login or tick of the character
C.expiry = {goldPerConfeteHours = 0.0005}

-- every message, in English; pt-BR in i18n_strings.lua (tests/carnaval_test.lua checks)
C.messages = {
	opened = "The Ember Carnival has begun! Masked revelers roam the hunts, and a parade leaves every temple at 20:00.",
	closed = "The Ember Carnival is over. The masks come off until next year.",
	shut = "The Ember Carnival is not open now.",
	testers = "The Ember Carnival is the players' event: the testers stay out of it.",
	warn = "The carnival parade leaves the temple in %d minutes! Follow it to the end for a gift.",
	paradeStart = "The carnival parade leaves the temple! Follow it to the end for a gift.",
	paradeEnd = "The parade is over. See you tomorrow at 20:00!",
	paradeGift = "You followed the parade to the end: %d confete and %d gold in the bank.",
	paradeTaken = "You took today's parade gift already.",
	paradeShort = "You did not follow the parade long enough for a gift.",
	confete = "The reveler bursts in confetti: %d confete (%d held).",
	expired = "The carnival is over: your %d confete turned into %d gold in the bank.",
	confeteLow = "You need %d confete; you hold %d.",
	owned = "Your account owns %s already.",
	bought = "You trade %d confete for %s.",
	far = "Come closer to King Momo to trade.",
	failed = "That did not work. Your confete is kept.",
	noFireworks = "You have no fireworks. King Momo sells them for confete.",
	fireworksWait = "Let the last rocket fade first."
}

-- the client calendar (ChaosEvents.dynamic) while open
C.calendar = {name = "Ember Carnival", description = "Masked revelers in the hunts, a parade at every temple at 20:00, King Momo trades confete."}

return C
