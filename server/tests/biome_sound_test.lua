-- Run from the server/ folder: luajit tests/biome_sound_test.lua (CI runs it with luajit and lua5.3)
-- Sky and shore found from the map (O891 follow-up; data/scripts/chaos/biome_sound_core.lua, weather_config.lua
-- soundscape.detect, weather_core.lua W.soundAt, weather.lua W.biomeOf): the id sets from the real generated id files,
-- the readings on synthetic tile grids (sky, shore, a cave lake, open land), the hysteresis at the edges (leave numbers
-- and confirmTicks: no flicker), the order against areas and moods, and the engine glue on a mocked Tile.
dofile("data/scripts/chaos/biome_sound_core.lua")
dofile("data/scripts/chaos/weather_core.lua")
local B = ChaosBiomeSound
local W = ChaosWeather
local cfg = dofile("data/scripts/chaos/weather_config.lua")
local detect = cfg.soundscape.detect

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ------------------------------------------------------------------ config and id sets
eq(#B.validate(detect), 0, "the config is valid")
ok(#B.validate({sky = {enter = 1, leave = 3, families = {"x"}}, shore = {enter = 5, leave = 3}}) >= 2, "leave against enter checked")
local libs = {}
for _, path in ipairs(detect.sky.libs) do
	libs[#libs + 1] = dofile(path)
end
local sets = B.idSets(detect, libs)
local RH, LR, KIT = libs[1], libs[2], libs[3]
ok(sets.sky[RH.items.sky_marble_a.id], "ruined heaven marble is sky")
ok(sets.sky[RH.items.sky_marble_border_n.id], "its border too")
ok(sets.sky[RH.items.sky_void_a.id], "the void ground is sky ground too (never stood on)")
ok(sets.sky[LR.items.heaven_marble_a.id], "library heaven marble is sky")
ok(not sets.sky[LR.items.heaven_mwall_a.id], "a heaven wall (decor) is not a ground")
ok(sets.sky[KIT.items.kit_marble.id], "sky kit marble is sky")
local hell
for _, it in pairs(LR.items) do
	if it.group == "ground" and it.family:sub(1, 5) == "hell_" then hell = it.id end
end
ok(hell and not sets.sky[hell], "a hell floor is not sky")
for _, id in ipairs({4608, 4625, 36456, 36463, 38101, 50090, 50133, 36483, 36501}) do
	ok(sets.water[id], "water or shore piece " .. id)
end
ok(not sets.water[38059], "lava is not water")
ok(not sets.water[4607] and not sets.water[50134], "the ends of the ranges")
local nsky, nwater = B.sizes(sets)
ok(nsky > 100 and nwater == 18 + 8 + 1 + 2 + 15 + 19, "set sizes " .. nsky .. " / " .. nwater)
-- the water list is the client's L.LIQUID.water (pack rows: server id = client id + 3000, library rows + 4000)
do
	local f = io.open("../client/overlay/modules/game_visualfx/visualfx_logic.lua", "r")
	local text = f and f:read("*a") or ""
	if f then f:close() end
	for _, pair in ipairs({{33456, 36456}, {33463, 36463}, {35101, 38101}, {46090, 50090}, {46091, 50091}, {46119, 50119},
			{46133, 50133}}) do
		ok(text:find(tostring(pair[1]), 1, true) ~= nil, "client L.LIQUID names " .. pair[1])
		ok(sets.water[pair[2]], "server water " .. pair[2])
	end
end
-- missing libs: sky empty, nothing breaks
local bare = B.idSets(detect, {})
eq(next(bare.sky), nil, "no lib: no sky")

-- ------------------------------------------------------------------ synthetic grids
-- rows of characters: s sky ground, w water, b beach piece on grass, . grass, # rock, ' ' no tile
local SKY, WATER, GRASS, ROCK = RH.items.sky_marble_a.id, 36456, 106, 919
local function grid(rows, z, ox, oy)
	ox, oy = ox or 0, oy or 0
	local t = {}
	for y, row in ipairs(rows) do
		for x = 1, #row do
			local c = row:sub(x, x)
			local ids
			if c == "s" then ids = {SKY}
			elseif c == "w" then ids = {WATER}
			elseif c == "b" then ids = {GRASS, 36495}
			elseif c == "." then ids = {GRASS}
			elseif c == "#" then ids = {ROCK}
			end
			if ids then t[(ox + x) .. "," .. (oy + y) .. "," .. z] = ids end
		end
	end
	return function(x, y, zz) return t[x .. "," .. y .. "," .. zz] end
end
local function at(x, y, z) return {x = x, y = y, z = z or 7} end

-- sky: a marble island over nothing
local sky = grid({
	"............",
	"....ssssss..",
	"....ssssss..",
	"....ssssss..",
	"............",
}, 7)
eq(B.detect(sets, detect, at(7, 3), sky), "sky", "the middle of the island")
eq(B.detect(sets, detect, at(2, 3), sky), nil, "grass far from it")
eq(B.detect(sets, detect, at(4, 3), sky), "sky", "the edge column: 3 of 9 sky")
eq(B.detect(sets, detect, at(4, 1), sky), nil, "a corner outside: 1 of 9, not enough to enter")
eq(B.detect(sets, detect, at(4, 1), sky, "sky"), "sky", "but enough to stay")
eq(B.detect(sets, detect, at(2, 1), sky, "sky"), nil, "no sky tile round: leaves")
eq(B.detect(sets, detect, at(7, 3, 6), sky), nil, "another floor: nothing")

-- hell (O1036): the hell floors of the library realms, the same rule as the sky, before it
ok(sets.hell and sets.hell[hell], "a hell floor is in the hell set")
ok(not sets.hell[RH.items.sky_marble_a.id], "sky marble is no hell")
do
	local H = {}
	for y = 1, 5 do
		for x = 1, 10 do
			H[x .. "," .. y .. ",7"] = (x >= 4 and x <= 8 and y >= 2 and y <= 4) and {hell} or {GRASS}
		end
	end
	local function pit(x, y, z) return H[x .. "," .. y .. "," .. z] end
	eq(B.detect(sets, detect, at(6, 3), pit), "hell", "the middle of the pit")
	eq(B.detect(sets, detect, at(1, 3), pit), nil, "grass beside it")
	eq(B.detect(sets, detect, at(3, 1), pit, "hell"), "hell", "a corner keeps it while one tile is hell")
	eq(W.soundAt(cfg, at(6, 3), "hell"), "hell", "soundAt passes the hell reading on")
	local _, _, nhell = B.sizes(sets)
	ok(nhell > 20, "hell set size " .. nhell)
	ok(#B.validate({sky = detect.sky, shore = detect.shore, hell = {enter = 1, leave = 3, families = {"x"}}}) == 1,
		"hell leave against enter checked")
	ok(#B.validate({sky = detect.sky, shore = detect.shore}) == 0, "a config with no hell block is valid")
end

-- shore: a lake with grass round it, a beach piece
local lake = grid({
	"....................",
	"....................",
	".....wwww...........",
	".....wwww...........",
	".....wwww...........",
	"....................",
	"....................",
	"....................",
	"....................",
	"....................",
	"....................",
	"....................",
}, 7)
eq(B.detect(sets, detect, at(5, 4), lake), "shore", "next to the water")
eq(B.detect(sets, detect, at(3, 4), lake), "shore", "3 tiles off: still a shore")
eq(B.detect(sets, detect, at(2, 4), lake), nil, "4 tiles off: not to enter")
eq(B.detect(sets, detect, at(2, 4), lake, "shore"), "shore", "4 tiles off: stays")
eq(B.detect(sets, detect, at(1, 4), lake, "shore"), "shore", "5 tiles off: stays")
eq(B.detect(sets, detect, at(19, 12), lake, "shore"), nil, "far off: leaves")
eq(B.detect(sets, detect, at(7, 4), lake), nil, "standing in the water: no shore reading")
local beach = grid({"........", "...b....", "........"}, 7)
eq(B.detect(sets, detect, at(1, 2), beach), "shore", "a beach piece counts as water's edge")
-- a lake in a cave: the floor is under the surface
local cave = grid({"#####", "#.w.#", "#####"}, 9)
eq(B.detect(sets, detect, at(2, 2, 9), cave), nil, "a cave lake keeps the cave's sound")
-- sky wins over a pond on the island
local skypond = grid({"sssss", "sswss", "sssss"}, 7)
eq(B.detect(sets, detect, at(2, 2), skypond), "sky", "sky before shore")
-- no tile function, no position
eq(B.detect(sets, detect, nil, lake), nil, "no position")
eq(B.detect(sets, detect, at(1, 1), nil), nil, "no tile reader")

-- ------------------------------------------------------------------ hysteresis: walking along an edge does not flicker
local mems = {}
local id = 7
eq(B.step(mems, id, sets, detect, at(5, 4), lake), "shore", "the first check takes the reading at once")
-- one step out of the leave ring and back: nothing changes
eq(B.step(mems, id, sets, detect, at(19, 12), lake), "shore", "one check away: still shore")
eq(B.step(mems, id, sets, detect, at(5, 4), lake), "shore", "back: shore, the count starts over")
eq(B.step(mems, id, sets, detect, at(19, 12), lake), "shore", "away once")
eq(B.step(mems, id, sets, detect, at(19, 12), lake), nil, "away twice (confirmTicks 2): it changes")
-- walking 4 tiles off and back in: inside the leave ring there is no change at all
eq(B.step(mems, id, sets, detect, at(5, 4), lake), nil, "back in: one check")
eq(B.step(mems, id, sets, detect, at(2, 4), lake), nil, "out to 4 tiles before the confirm: not shore (enter is 3)")
eq(B.step(mems, id, sets, detect, at(3, 4), lake), nil, "3 tiles, the count starts")
eq(B.step(mems, id, sets, detect, at(3, 4), lake), "shore", "the second check: shore")
for i = 1, 6 do
	local x = (i % 2 == 0) and 2 or 3
	eq(B.step(mems, id, sets, detect, at(x, 4), lake), "shore", "pacing between 3 and 4 tiles off, step " .. i)
end
-- force takes the reading at once
eq(B.step(mems, id, sets, detect, at(19, 12), lake, true), nil, "forced: at once")
B.forget(mems, id)
eq(mems[id], nil, "forget")
-- settle on its own
local k, m = B.settle(nil, "sky", 3)
eq(k, "sky", "first reading taken")
k = B.settle(m, nil, 3); eq(k, "sky", "1 of 3")
k = B.settle(m, "shore", 3); eq(k, "sky", "another reading resets the count")
k = B.settle(m, "shore", 3); k = B.settle(m, "shore", 3); eq(k, "shore", "3 in a row")

-- ------------------------------------------------------------------ order in W.soundAt
eq(W.soundAt(cfg, {x = 100, y = 100, z = 7}, "sky"), "sky", "sky with no area")
eq(W.soundAt(cfg, {x = 100, y = 100, z = 7}, "shore"), "shore", "shore with no area")
eq(W.soundAt(cfg, {x = 32600, y = 32220, z = 7}, "shore"), "forest", "an area line wins over the shore")
eq(W.soundAt(cfg, {x = 14600, y = 14450, z = 7}, "sky"), "sky", "sky before a mood")
eq(W.soundAt(cfg, {x = 32000, y = 31350, z = 7}, "shore"), "snow", "a mood before the shore")
eq(W.soundAt(cfg, {x = 100, y = 100, z = 7}), nil, "no biome: as before")
eq(W.soundAt(cfg, {x = 100, y = 100, z = 7}, "jungle"), nil, "an odd biome never reaches a client")
local msg = W.message(W.newState(), cfg, {x = 100, y = 100, z = 7}, "shore")
eq(msg.s, "shore", "the message carries it")
local sent = {}
ok(W.decide(sent, 1, W.newState(), cfg, {x = 100, y = 100, z = 7}, false, "shore") ~= nil, "a new shore is sent")
eq(W.decide(sent, 1, W.newState(), cfg, {x = 100, y = 100, z = 7}, false, "shore"), nil, "the same again is not")

-- ------------------------------------------------------------------ the engine glue on a mocked Tile
do
	local tiles = grid({
		"..........",
		"..........",
		"....wwww..",
		"..........",
	}, 7, 999, 999)
	local function item(iid) return {getId = function() return iid end, isItem = function() return true end} end
	function Tile(x, y, z)
		local ids = tiles(x, y, z)
		if not ids then return nil end
		local t = {}
		function t:getGround() return item(ids[1]) end
		function t:getThingCount() return #ids end
		function t:getThing(i) return ids[i + 1] and item(ids[i + 1]) or nil end
		return t
	end
	Chaos = Chaos or {}
	local sentOps = {}
	Chaos.send = function(p, op, action, data) sentOps[#sentOps + 1] = {p = p, data = data} return true end
	GlobalEvent = function(name)
		return setmetatable({}, {__index = function() return function() end end})
	end
	CreatureEvent, TalkAction = GlobalEvent, GlobalEvent
	ChaosOpcodes = ChaosOpcodes or {weather = 114}
	local printed, realPrint = {}, print
	print = function(s) printed[#printed + 1] = s end
	dofile("data/scripts/chaos/weather.lua")
	print = realPrint
	eq(#printed, 0, "the glue loads quietly (all three id files read)")
	local pos = {x = 1004, y = 1001, z = 7}
	local pl = {getId = function() return 50 end, getPosition = function() return pos end}
	eq(ChaosWeather.biomeOf(pl), "shore", "a player beside the mocked water")
	ChaosWeather.sync(pl, true)
	eq(sentOps[#sentOps].data.s, "shore", "the message says shore")
	eq(ChaosWeather.tileIds(1005, 1002, 7)[1], WATER, "tile reader: the ground first")
	eq(ChaosWeather.tileIds(1, 1, 7), nil, "no tile")
	Tile = function() error("engine trouble") end
	printed = {}
	print = function(s) printed[#printed + 1] = s end
	eq(ChaosWeather.biomeOf(pl), nil, "an engine error: no reading")
	print = realPrint
	ok(printed[1] and printed[1]:find("engine trouble", 1, true), "and logged")
	Tile = nil
	eq(ChaosWeather.biomeOf(pl), nil, "no Tile: no reading")
end

if fails > 0 then
	print(string.format("biome_sound: %d of %d checks failed", fails, checks))
	os.exit(1)
end
print(string.format("biome_sound: all %d checks passed", checks))
