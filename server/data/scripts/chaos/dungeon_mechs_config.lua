-- dungeon_mechs_config.lua: what a generated dungeon asks for on the way to its boss (O1173, server/README.md "Dungeon mechanisms (O1173)";
-- rules dungeon_mechs_core.lua, glue dungeon_mechs.lua). Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- areas[area id of areagen_config.lua] = {kind, need, title, start, ...}. title: the line of the objectives panel; start: said at the entry.
--   levers   coloured levers, pulled in the order the start line names; a wrong one puts all of them up and stings
--   light    cold braziers; each one lit calls what sleeps round it
--   seals    stand within `radius` for `hold` seconds in all; two waves come. Away from it the seal slips back
--   valves   rooms where the floor burns (marked first, then the hit) until the valve in the middle is shut
--   bearers  a pack leader with more health carries each part of the key
--   totems   a totem heals the monsters round it until it is broken
--   carry    take the flame at the source and bring it to each hearth before it goes out
--   echo     four skulls in one room play a tune; use them in the same order. One more note each time
--   race     egg nests in rooms apart: all of them open within `lasts` seconds of the first, or they close again
--   feast    a basin drinks `feed` deaths within `radius`; using it calls `count` monsters, `calls` times at most
--   altars   optional: each one broken takes `boss` percent of the boss's health. Never holds the gate
-- seconds: what the mechanism adds to a run (dungeons_difficulty.lua D.runSeconds `mech`)
return {
	enabled = true,
	aid = 47142, -- the things a player uses
	still = 47143, -- the seals and the used pieces: nothing to use, but nobody moves them either; 47144 .. 47149 free
	tickMs = 1000,
	-- the gate never stays shut for good: this long after the kills were enough, or after the last real step of the mechanism, it gives way.
	-- Longer than any `seconds` below (waiting is never the quick way), short enough for a run at difficulty 6 (tests/areagen_test.lua)
	yieldSeconds = 120,
	roomGap = 12, -- tiles between two places of one mechanism, where the map allows it
	use = {limitMs = 500},
	sting = 0.10, -- of the full health: a wrong lever
	most = 0.4, -- of the health that is left: nothing here kills by itself
	wave = {health = 0.7}, -- a called monster against one of the dungeon's packs; no loot
	effects = {place = 11, done = 40, wrong = 12, wave = 11, bearer = 13, carry = 37, feast = 1},

	areas = {
		cellars = {kind = "light", need = 3, seconds = 30, id = 25531, gone = 25532, count = 3,
			title = "Light the cold braziers",
			start = "The cellar wakes in the dark. Use the three braziers to light them. Each one calls enemies."},
		cloister = {kind = "totems", need = 3, seconds = 45, monster = "Spore Totem", health = 1, every = 3, radius = 5, heal = 6, fx = 15,
			title = "Break the plague totems",
			start = "Three totems heal whatever stands near them. Break them."},
		priory = {kind = "carry", need = 3, seconds = 75, source = 9440, id = 25531, gone = 25532, lasts = 60, count = 2,
			title = "Carry the flame to the frozen hearths",
			start = "One flame still burns here. Carry it to the three frozen hearths before it goes out."},
		vault = {kind = "levers", need = 3, seconds = 45, gone = 10030,
			title = "Pull the levers in the right order",
			start = "The vault answers to one order only: %s.",
			colours = {{id = 23496, name = "red"}, {id = 23497, name = "yellow"}, {id = 23498, name = "green"}}},
		marrow = {kind = "seals", need = 3, seconds = 75, id = 17244, gone = 17246, hold = 18, radius = 3, slip = 0.5,
			waves = {{at = 0.05, count = 3}, {at = 0.55, count = 3}}, ring = 18,
			title = "Break the bone seals",
			start = "Three bone seals keep the crypt shut. Stand by each one until it breaks."},
		crucible = {kind = "valves", need = 3, seconds = 45, id = 23158, gone = 23159,
			hazard = {element = "fire", pct = 14, warn = 4, hit = 16, every = 4, warnMs = 1400},
			title = "Shut the furnace valves",
			start = "The floor burns where the furnace breathes. Shut the three valves."},
		sanctum = {kind = "bearers", need = 2, seconds = 40, health = 3,
			name = "Keybearer",
			title = "Take the halves of the key",
			start = "Two Keybearers carry the halves of the sanctum key. Find them."},
		gaol = {kind = "echo", need = 3, seconds = 45, id = 7058, gone = 7059, first = 2, radius = 7, noteMs = 700, every = 6, idle = 8,
			notes = {19, 20, 22, 24}, -- CONST_ME_SOUND_GREEN, _RED, _YELLOW, _BLUE
			title = "Answer the song of the skulls",
			start = "Four skulls in one room sing a short tune. Listen, then use them in the same order. Three tunes, each one longer."},
		barrow = {kind = "race", need = 3, seconds = 60, id = 14776, gone = 14782, lasts = 90, count = 2,
			title = "Break the nests before they close",
			start = "Three nests feed the brood. Break all of them within 90 seconds, or they close again."},
		masquerade = {kind = "feast", need = 3, seconds = 60, id = 9441, gone = 9440, feed = 6, radius = 5, count = 3, calls = 3,
			title = "Fill the blood basins",
			start = "Three basins drink whatever dies beside them. Fight next to each one. Use a basin to call guests to it."},
		throne = {kind = "altars", need = 3, optional = true, seconds = 0, id = 24165, gone = 24156, boss = 10, count = 4,
			title = "Break the altars that feed the wyrm",
			start = "Three altars feed the chained wyrm. Each one you break takes a tenth of its life."}
	},

	elements = { -- damage type of Creature:addHealth
		fire = "fire", earth = "earth", ice = "ice", energy = "energy", holy = "holy", death = "death", physical = "physical"
	},
	messages = {
		wrong = "Wrong lever. The order is %s.",
		lever = "The %s lever is in place. %d of %d.",
		lit = "The brazier burns. %d of %d.",
		seal = "A seal breaks. %d of %d.",
		valve = "The fire dies here. %d of %d.",
		bearer = "A piece of the key is yours. %d of %d.",
		totem = "A totem falls. %d of %d.",
		tune = "The skulls accept the tune. %d of %d.",
		sour = "Wrong skull. Listen to the tune again.",
		nest = "A nest breaks. %d of %d.",
		nestTime = "The nests close again in %d seconds.",
		knit = "The nests closed again. %d of %d.",
		basin = "The basin is full and burns. %d of %d.",
		thirst = "The basin wants %d more deaths beside it.",
		altar = "The altar breaks. The boss loses %d%% of its life.",
		altarGuard = "Something guards the altar. Kill it, then break the altar.",
		altarLate = "The boss is already awake. The altar is cold.",
		take = "You carry the flame. It lasts %d seconds.",
		out = "The flame went out. Take it again at its source.",
		cold = "Bring the flame here.",
		fed = "The hearth burns. %d of %d.",
		done = "What held the gate is broken.",
		doneEarly = "Mechanism complete. The gate opens when %d%% of the monsters are dead.",
		holds = "Enough of them are dead, but the gate still holds: %s.",
		yields = "The gate gives way by itself."
	}
}
