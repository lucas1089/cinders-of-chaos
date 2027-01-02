-- Caravans (O1353): numbers and texts. Rules: caravan_core.lua; state and the one travel check: data/lib/chaos_caravan.lua;
-- engine: caravan.lua; the talk: data/npc/scripts/material_broker.lua. server/README.md "Caravans (O1353)".
-- Plain table, loaded with dofile. Lua 5.1 / LuaJIT and 5.3.
return {
	enabled = true, -- off: no cargo is offered, a cargo on the road goes back to its caravan without a loss

	-- its own block (README "Storage keys"): base + the offset of the field
	storage = {base = 7101140, dest = 0, from = 1, size = 2, pay = 3, takenAt = 4, secs = 5, ambushes = 6, x = 7, y = 8, z = 9,
		seen = 10, day = 11, paid = 12, taken = 13, gold = 14, rep = 15, leg = 16, last = 7101159},

	-- the offers of a city and day: at most `offers` destinations whose road is at most maxTiles long
	offers = 3,
	maxTiles = 3000,
	paidPerDay = 3, -- paid deliveries of a character a day
	takenPerDay = 6, -- cargos taken a day, so that dropping and taking again is no way to call ambushes

	-- share: of an hour of hunting gold at the level of the pick-up, for the planned time. slow: percent of the base speed
	sizes = {
		{key = "small", share = 0.28, slow = 8},
		{key = "medium", share = 0.36, slow = 14},
		{key = "large", share = 0.44, slow = 20},
	},

	-- the planned time: the straight length of the road x wind tiles, at pace tiles a second
	wind = 1.5,
	pace = 8,
	-- an arrival in less than this share of the planned time is refused. The best rate of a caravan is share / minShare of the
	-- hunting curve (tools/gold_faucets_model.lua), so 0.5 keeps the largest cargo under one hunt. It asks for 10.7 tiles a second
	-- in a straight line; the fastest character makes about 10
	minShare = 0.5,

	-- the watch: a step longer than slack + speed x seconds, or over more floors than `floors`, was no walk
	watchMs = 1000,
	slack = 10,
	speed = 14,
	floors = 3,
	graceSec = 300, -- a logout or a crash longer than this loses the cargo; the time the server was down does not count
	cityRange = 100, -- tiles round a city temple that count as the city (its caravan stands at most 40 away)
	again = {3, 20}, -- a fast way asked for again after so many seconds (not sooner, not later) leaves the cargo behind
	legRange = 25, -- tiles from a passage between two acts at which the guide turns to the next one

	rep = {faction = "vigil", amount = 15}, -- a delivery pays this little reputation too

	ambush = {
		most = 3, -- a run
		every = {75, 150}, -- seconds between two
		retry = 10, -- seconds after a place without room
		monsters = {2, 3},
		level = {0.7, 1.0}, -- x the level of the character
		ring = {3, 5}, -- tiles from the character
		life = 90, -- seconds until what is left of it goes
		minSpawns = 20, -- only monsters of the hunts (bounty_pool.lua), none that is rare
	},

	messages = {
		closed = "No caravan leaves from here now.",
		offers = "Cargo for the road today, on foot only. Say its number to take one.",
		offer = "{%d}: a %s cargo to %s, %s gold, from level %d.",
		small = "small",
		medium = "medium",
		large = "large",
		number = "I have no cargo with that number today.",
		level = "That road asks for level %d.",
		sealed = "The road to %s is still closed to you: %s stands in the way.",
		have = "You already carry a %s cargo to %s. Bring it there, or say {drop} to give it up.",
		dayPaid = "You made your %d deliveries of today. Come back tomorrow.",
		dayTaken = "You took %d cargos today. Come back tomorrow.",
		taken = "The cargo is yours: a %s one to %s, %s gold. Walk: waypoints, portals and every other fast way refuse you. If you die or stay away for more than %d minutes, it is lost.",
		paid = "Well carried! %s gold is in your bank account.",
		early = "Nobody walks that road so fast. I send this cargo back, without pay.",
		none = "You carry no cargo.",
		status = "You carry a %s cargo to %s. The quest guide shows the way when it is on.",
		dropped = "You gave the cargo up.",
		died = "The caravan cargo was lost with your death.",
		away = "You were away for too long: the caravan cargo is lost.",
		moved = "You did not walk here, so the cargo went back to its caravan.",
		back = "The caravans rest: your cargo went back.",
		block = "You carry a caravan cargo: it goes on foot only. Do this again in a few seconds to leave the cargo behind.",
		ambush = "Ambush! They are after your cargo.",
		guide = "Caravan: %s",
	},
}
