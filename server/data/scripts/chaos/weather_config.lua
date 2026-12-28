-- Weather (weather.lua, weather_core.lua; client game_chaosweather; server/README.md "Weather on the client (O208)"):
-- every number. Plain table, loaded with
--     ChaosWeatherConfig = dofile("data/scripts/chaos/weather_config.lua")
-- The rain numbers are the base weather's (customs/globalevents/rain.lua of the base server), so the rain comes and goes as
-- it did. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
return {
	enabled = true,

	-- how often the glue looks at the players (a GlobalEvent). The base rain ran every 100 ms for every player.
	tickMs = 3000,

	-- the base's dice: at startup it rains with startChance percent; every rollMs a dry world starts to rain with
	-- startChance percent and a rainy one stops with stopChance percent (the base: 15 / 10 every 5 minutes, one
	-- world-wide state)
	startChance = 15,
	stopChance = 10,
	rollMs = 300000,

	-- how strong a rain is, picked when it starts. 2 is the base's look (one drop every 100 ms for each player). The
	-- weights are percent parts; the client draws 1 light, 2 normal, 3 heavy.
	intensities = {
		{level = 1, weight = 20},
		{level = 2, weight = 60},
		{level = 3, weight = 20}
	},

	-- the client fades the rain in or out over this many ms when the message changes
	fadeMs = 2500,

	-- Where it rains. The base rained for every player on or above the surface: its effects land on the top tile of a
	-- column on floors 0 to 7 (Player.sendWeatherEffect), which nobody sees from a cave, so a player under floor 7 got
	-- none. An area is {name, kind, minZ, maxZ} and may carry a box {x1, y1, x2, y2} (inclusive) to limit it; the
	-- first area that holds the player's tile wins. A player in no area gets "none".
	areas = {
		{name = "surface", kind = "rain", minZ = 0, maxZ = 7}
	},

	-- Ambient particles (O226; client game_chaosweather, option `ambientParticles`): a standing mood of a place that the
	-- client draws as slow specks over the game window, whatever the weather. kind: "embers" (hot or burnt land), "motes"
	-- (fireflies in forest and swamp), "dust" (caves). Same shape as `areas`; the first area that holds the player's tile
	-- wins; a tile in none has no mood (the message carries no `a`, as before). The player's floor and tile are looked at on
	-- the same tick as the rain, so nothing extra runs.
	--  * The two generated hot places are exact (areagen_config.lua origins and sizes).
	--  * The surface places are SAMPLE SITES of docs/MAP_GUIDE.md (the swamp town, the jungle village, the forest by the
	--    river; the map is not in the repository, so the boxes are a guess around those points): widen or move them with
	--    the real extent of each swamp and forest (the map editor shows the tile), one line each.
	--  * Every other tile under the surface (floors 8-15) is a cave: dust.
	ambient = {
		enabled = true,
		areas = {
			{name = "emberdeep", kind = "embers", minZ = 9, maxZ = 10, box = {14400, 14400, 14495, 14475}},
			{name = "cinderfall", kind = "embers", minZ = 7, maxZ = 7, box = {14400, 14560, 14544, 14675}},
			{name = "swamp town", kind = "motes", minZ = 7, maxZ = 7, box = {32880, 32010, 33000, 32110}},
			{name = "jungle village", kind = "motes", minZ = 7, maxZ = 7, box = {32530, 32680, 32630, 32780}},
			{name = "river forest", kind = "motes", minZ = 7, maxZ = 7, box = {32550, 32180, 32660, 32270}},
			{name = "jungle cave", kind = "motes", minZ = 8, maxZ = 10, box = {32630, 32810, 32700, 32880}},
			{name = "caves", kind = "dust", minZ = 8, maxZ = 15}
		}
	},

	-- Colour moods (O234; client game_visualfx, option `screenGrade`): a gentle colour grade of the map picture by area.
	-- kind: "ice" (cold blue), "swamp" (sickly green), "desert" (warm amber), "fire" (warm amber-red), "crypt" (desaturated
	-- and dim). The client holds the numbers (grademood_logic.lua) and eases to the new kind over about 2 s when the
	-- player crosses a border, so a border needs no soft edge here. Same shape and lookup as `ambient.areas` (first area
	-- that holds the tile wins; a tile in none has no mood, the message carries no `m`, the grade is the plain one).
	--  * The generated areas are exact (areagen_config.lua origins and sizes).
	--  * The surface places are SAMPLE SITES of docs/MAP_GUIDE.md (swamp town, the two deserts, the two ice fields; the
	--    map is not in the repository, so these boxes are a guess around those points) and are MARKED FOR THE OWNER TO FIT:
	--    widen or move them with the real extent of each swamp, desert and ice land (the map editor shows the tile), one
	--    line each. Ice sits on floors 6-7 because the sample sites are at z 6 and 7.
	mood = {
		enabled = true,
		areas = {
			{name = "emberdeep", kind = "fire", minZ = 9, maxZ = 10, box = {14400, 14400, 14495, 14475}},
			{name = "cinderfall", kind = "fire", minZ = 7, maxZ = 7, box = {14400, 14560, 14544, 14675}},
			{name = "ossuary", kind = "crypt", minZ = 9, maxZ = 10, box = {14560, 14400, 14689, 14501}},
			{name = "hollow vault", kind = "crypt", minZ = 9, maxZ = 9, box = {14560, 14560, 14675, 14655}},
			{name = "dim cellars", kind = "crypt", minZ = 9, maxZ = 9, box = {25344, 24576, 25447, 24659}},
			{name = "sporebound cloister", kind = "swamp", minZ = 9, maxZ = 9, box = {25088, 24832, 25191, 24915}},
			{name = "unlit priory", kind = "crypt", minZ = 9, maxZ = 9, box = {25344, 24832, 25447, 24915}},
			{name = "crowfoot gaol", kind = "crypt", minZ = 9, maxZ = 9, box = {24576, 25088, 24679, 25171}},
			{name = "silkbound barrow", kind = "swamp", minZ = 9, maxZ = 9, box = {24832, 25088, 24935, 25171}},
			{name = "waxen masquerade", kind = "crypt", minZ = 9, maxZ = 9, box = {25088, 25088, 25191, 25171}},
			{name = "marrow crypts", kind = "crypt", minZ = 9, maxZ = 9, box = {24576, 24576, 24679, 24659}},
			{name = "iron crucible", kind = "fire", minZ = 9, maxZ = 9, box = {24832, 24576, 24935, 24659}},
			{name = "pyre throne", kind = "fire", minZ = 9, maxZ = 9, box = {24832, 24832, 24935, 24915}},
			{name = "swamp town", kind = "swamp", minZ = 7, maxZ = 7, box = {32880, 32010, 33000, 32110}},
			{name = "desert west", kind = "desert", minZ = 7, maxZ = 7, box = {33000, 31330, 33100, 31420}},
			{name = "desert east", kind = "desert", minZ = 7, maxZ = 7, box = {33200, 31310, 33300, 31410}},
			{name = "ice settlement", kind = "ice", minZ = 6, maxZ = 7, box = {31950, 31310, 32040, 31400}},
			{name = "ice field", kind = "ice", minZ = 6, maxZ = 7, box = {32000, 31060, 32100, 31150}}
		}
	},

	-- Biome sounds (O891; client game_chaosambience, System > Sound "Ambience"): a quiet loop of the place, sent as `s` on
	-- the same message. The first area of `areas` that holds the tile wins (same shape and lookup as `ambient.areas`);
	-- a tile in none takes the sound of its colour mood (fromMood), else of its ambient particles (fromAmbient); none of
	-- the three: no `s` (the client plays its town loop in a protection zone, else silence). kinds: crypt, cave, forest,
	-- swamp, desert, snow, lava, sky, town, shore.
	--  * The moods and particles above already name the crypts, caves, swamps, deserts, ice lands and hot places.
	--  * Sky and shore are found from the map itself (`detect`, biome_sound_core.lua; owner 2026-12-06 "faça o
	--    recomendado"): no box to fit. An area line still wins over them where one is wanted.
	soundscape = {
		enabled = true,
		areas = {
			{name = "swamp town", kind = "swamp", minZ = 7, maxZ = 7, box = {32880, 32010, 33000, 32110}},
			{name = "jungle village", kind = "forest", minZ = 7, maxZ = 7, box = {32530, 32680, 32630, 32780}},
			{name = "river forest", kind = "forest", minZ = 7, maxZ = 7, box = {32550, 32180, 32660, 32270}},
			{name = "jungle cave", kind = "cave", minZ = 8, maxZ = 10, box = {32630, 32810, 32700, 32880}}
		},
		fromMood = {crypt = "crypt", ice = "snow", fire = "lava", swamp = "swamp", desert = "desert"},
		fromAmbient = {dust = "cave", motes = "forest", embers = "lava"},
		-- sky and shore by the tiles round the player (biome_sound_core.lua; weather.lua reads them every tickMs)
		detect = {
			enabled = true,
			-- sky: the grounds and borders of the sky art, from the generated id files by family prefix (ruined heaven
			-- sky_*, library realms heaven_*, sky island kit kit_*); `ids` adds plain ids or {lo, hi} ranges
			sky = {
				libs = {"data/lib/chaos_ruined_heaven_ids.lua", "data/lib/chaos_library_realms_ids.lua",
					"data/lib/chaos_sky_kit_ids.lua"},
				families = {"sky_", "heaven_", "kit_"},
				groups = {"ground", "border"},
				ids = {},
				enter = 3, -- sky ground on at least 3 of the 9 tiles round the player
				leave = 1  -- once sky, it stays while one of the 9 is still sky ground
			},
			-- hell: the hell grounds and borders of the library realms (hell_*, O1036), the same rule as the sky; it wins
			-- over the sky. The kinds void and plains (O1036 loops) have no detection: name them in `areas`.
			hell = {
				libs = {"data/lib/chaos_library_realms_ids.lua"},
				families = {"hell_"},
				groups = {"ground", "border"},
				ids = {},
				enter = 3,
				leave = 1
			},
			-- shore: water within `enter` tiles of a land tile (stays while within `leave`), surface floors only. The water
			-- grounds of client game_visualfx visualfx_logic.lua L.LIQUID.water in server ids: the stock shallow water
			-- 4608-4625, the pack's lake and shallows 36456-36463, sewer water 38101, the nature kit's bog, black and
			-- green water 50090-50091 and 50119-50133 (lava is not water). `pieces`: the sand beach shore set
			-- 36483-36501 (art_items.csv shore_sand_beach_*, areagen_config.lua water.shore).
			shore = {
				water = {{4608, 4625}, {36456, 36463}, {38101, 38101}, {50090, 50091}, {50119, 50133}},
				pieces = {{36483, 36501}},
				enter = 3,
				leave = 5,
				minZ = 0,
				maxZ = 7
			},
			-- a new reading must hold this many checks in a row (tickMs each) before the sound changes
			confirmTicks = 2
		}
	},

	-- Not kept: the base's thunder (a 50% chance per drop to strike a player standing on the drop's tile, 1-5 energy
	-- damage, about once in 30 seconds out in the rain). The server no longer places drops.
}
