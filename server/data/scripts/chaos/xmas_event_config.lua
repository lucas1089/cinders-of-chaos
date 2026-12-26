-- The Christmas event (O795): a daily gift at Cinderhold's town tree, three Christmas
-- monsters in the hunts and an exchange of christmas tokens for prizes, on top of the Christmas decor of O792
-- (xmas_event.lua, pure part xmas_event_core.lua; tests/xmas_event_test.lua; server/README.md "Christmas event (O795)").
-- Returned as a table. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- One source of truth for the dates: the event is open exactly while the decor stands, ChaosXmasDecorCore.wanted with
-- xmas_decor_config.lua (the window 1 Dec - 6 Jan Brasilia time, the config `mode`, the forced state of /natal and the
-- admin panel's Events > Christmas decor, the client pair 93 gate). This file has no window of its own.
-- world places (O969, data/lib/chaos_place.lua; server/README.md "World places (phase 3)"): place("name", old) is the
-- generated world's position of that place when one is installed, else the old value itself
local place = ChaosPlace and ChaosPlace.place
if not place then
	for _, f in ipairs({"data/lib/chaos_place.lua", "server/data/lib/chaos_place.lua"}) do
		local ok, P = pcall(dofile, f)
		if ok and type(P) == "table" and P.place then
			place = P.place
			break
		end
	end
	place = place or function(_, p) return p end
end
local C = {}

C.enabled = true -- false: no gift, no exchange, no Christmas monster, whatever the decor does

-- the tree: using this decor item of xmas_decor_config.lua (the town tree beside the temple, a 3 x 3 piece on its
-- south-east tile) opens the Christmas window (the daily gift and the exchange). The row must be in xmas_decor_config.lua
-- `rows` (tests/xmas_event_test.lua holds it); the item exists only while the decor stands.
local OLD_TREE = {x = 32380, y = 32253, z = 7, key = "tree_town_giant"}
C.tree = place("xmas.tree", OLD_TREE)
if C.tree.x ~= OLD_TREE.x or C.tree.y ~= OLD_TREE.y then
	-- a generated world names the middle of a free 3 x 3 spot; the piece's item lies on its south-east tile (O1168)
	C.tree.x, C.tree.y = C.tree.x + 1, C.tree.y + 1
end

-- the christmas token: the event's currency (a stock stackable item that pair 93 draws; no NPC buys it)
C.token = 6527

-- the Brasilia day (UTC-3) counts the gifts, like the window of the decor
-- (the game clock of timezone_config.lua, ChaosTimezone; utcOffsetHours = N pins another zone, tests only)

-- player storages 7103190 - 7103199 (server/README.md "Storage keys"): +0 the day (yyyymmdd) of the character's last
-- gift; +1..9 free
C.storage = {giftDay = 7103190}

-- one row per account and Brasilia day: the gifts its characters took (server/sql/chaos_xmas_gifts.sql; xmas_event.lua
-- also creates it). The account cap keeps alts from farming the tree.
C.table = "chaos_xmas_gifts"
C.accountPerDay = 2 -- each character one gift a day, at most this many characters of one account

-- the daily gift. gold = goldHours x the hunt gold an hour of the character's level (hunt_gold_config.lua `hunting`, the one
-- gold curve), into the bank; tools/gold_faucets_model.lua holds it under the faucet limit (a claim takes about
-- gold_faucets_balance_config.lua xmas.claimMinutes). orbs: {item, count, chance in percent}. decor: one house decoration
-- of `decor` at decorChance percent.
C.gift = {
	goldHours = 0.05,
	minLevel = 8,
	tokens = 5,
	orbs = {
		{item = 29851, count = 2, chance = 100}, -- Orb of Awakening
		{item = 29856, count = 1, chance = 25} -- Orb of Upheaval
	},
	decorChance = 4
}

-- house decorations (pickupable, 1 x 1, drawn by pair 93): the gift's rare extra and the exchange. None of the 658 decor
-- items of O792 qualifies (every one is notmoveable, client/tools/sprites/art_import/xmas_decor.csv), so these are the
-- stock Christmas items of the client.
C.decor = {
	{item = 6502, name = "christmas wreath"},
	{item = 6503, name = "christmas garland"},
	{item = 6504, name = "red christmas garland"},
	{item = 6505, name = "blue christmas garland"},
	{item = 6512, name = "santa doll"}
}

-- the exchange at the tree: price in christmas tokens. kind "cosmetic": cosmetics_config.lua key, ChaosCosmetics.grant
-- (account wide, once; head and cape pieces of pair 83, data/lib/chaos_wst_wear.lua); kind "items": {{id, count}, ...}.
-- Prize (O795 point 3): Frost Antlers, the head piece with a winter name (antlers for Christmas), and the Snowflake Lace
-- Cape; both stay in the store for Chaos Coins too.
C.shop = {
	{key = "antlers", kind = "cosmetic", cosmetic = "head_frost_antlers", price = 250, name = "Frost Antlers (head piece)"},
	{key = "cape", kind = "cosmetic", cosmetic = "cape_snowflake_lace_cape", price = 300, name = "Snowflake Lace Cape"},
	{key = "wreath", kind = "items", items = {{6502, 1}}, price = 30, name = "christmas wreath"},
	{key = "garland", kind = "items", items = {{6503, 1}}, price = 20, name = "christmas garland"},
	{key = "redgarland", kind = "items", items = {{6504, 1}}, price = 20, name = "red christmas garland"},
	{key = "bluegarland", kind = "items", items = {{6505, 1}}, price = 20, name = "blue christmas garland"},
	{key = "doll", kind = "items", items = {{6512, 1}}, price = 30, name = "santa doll"},
	{key = "awakening", kind = "items", items = {{29851, 3}}, price = 10, name = "3 Orbs of Awakening"},
	{key = "upheaval", kind = "items", items = {{29856, 1}}, price = 20, name = "Orb of Upheaval"},
	{key = "whetstones", kind = "items", items = {{32256, 2}}, price = 15, name = "2 Whetstones"}
}

-- the window at the tree (a modal window; no other system uses this id, tests/xmas_event_test.lua)
C.modalId = 7950

-- the Christmas monsters (data/monster/monsters/chaos/xmas/): a natural respawn of a hunt monster (the bounty pool's
-- hunt list) whose pool level is inside a band is replaced by that band's monster at 1 in spawn.oneIn, like the treasure
-- goblin (no map write, the spawn block tries again after its interval). At most spawn.maxAlive on the server and
-- spawn.perCell in one cell x cell square of a floor. They go away when the event shuts.
C.monsters = {
	{name = "Tinsel Wraith", from = 30, to = 160},
	{name = "Peppermint Sprite", from = 300, to = 650},
	-- O996 (owner 2026-12-12 "Pode fazer o recomendado"): from 1300, its own level, not 1000. In hunts of about level 1020
	-- the level 1300-1340 Marauder took respawn slots and was the top killer of the tester runs (O992)
	{name = "Yuletide Marauder", from = 1300, to = 1700}
}
C.spawn = {oneIn = 50, maxAlive = 60, perCell = 2, cell = 64, delayMs = 50}

C.tickSeconds = 60 -- the open / shut check (the monsters leave when it shuts)

-- every message, in English; pt-BR in i18n_strings.lua (tests/i18n_test.lua checks)
C.messages = {
	title = "Christmas Tree",
	window = "Merry Christmas! You hold %d christmas tokens. Take today's gift once a day, or trade tokens for a prize.",
	giftChoice = "Take today's gift",
	giftTaken = "Today's gift: taken",
	choose = "Choose",
	close = "Close",
	shut = "The Christmas event is not open now.",
	testers = "The Christmas event is the players' event: the testers stay out of it.",
	lowLevel = "Come back at level %d for a gift.",
	already = "You took today's gift already. A new one waits tomorrow.",
	accountCap = "Your account took its %d gifts today. A new one waits tomorrow.",
	gift = "Your Christmas gift: %d christmas tokens and %d gold in the bank.",
	giftOrb = "The gift holds %d %s too.",
	giftDecor = "A house decoration in the gift: %s!",
	tokens = "You need %d christmas tokens; you hold %d.",
	owned = "Your account owns %s already.",
	bought = "You trade %d christmas tokens for %s.",
	full = "You cannot carry that now. Make room and try again.",
	failed = "That did not work. Your tokens are kept.",
	opened = "The Christmas event has begun! Use the great Christmas tree near the temple of %s for a daily gift.",
	closed = "The Christmas event is over. Merry Christmas, and see you next year!"
}

-- the client calendar (ChaosEvents.dynamic) while open
C.calendar = {name = "Christmas", description = "A daily gift at the great Christmas tree, Christmas monsters in the hunts."}

return C
