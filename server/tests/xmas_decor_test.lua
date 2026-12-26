-- Run from the server/ folder: luajit tests/xmas_decor_test.lua (and lua5.3; CI runs both)
-- Christmas decor of Cinderhold (O792, server/README.md "Christmas decor (O792)"): the ids file of pair 93
-- (data/lib/chaos_xmas_decor_ids.lua), the config (window 1 Dec - 6 Jan Brasilia time, the storage block in README
-- "Storage keys", every row names a known item, no two rows on one tile, the rows in Cinderhold), the pure rules of
-- xmas_decor_core.lua (the local date at UTC-3, the window over the new year and at its edges, the forced state, the
-- config switch, the pair gate, footprints, the parser's refusals, the tick step) and then xmas_decor.lua on a mocked
-- engine: nothing below pair 93, placing at startup inside the window, a house / creature / missing wall row skipped,
-- a reload that does not place twice, removing only the decor's own ids outside the window, the staff command and its
-- groups, the admin panel action.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local checks, failures = 0, 0
local function check(c, m)
	checks = checks + 1
	if not c then
		failures = failures + 1
		print("FAIL " .. m)
	end
end
local function eq(a, b, m)
	check(a == b, m .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(p)
	local f = assert(io.open(p, "r"))
	local s = f:read("*a")
	f:close()
	return s
end

local ids = dofile("data/lib/chaos_xmas_decor_ids.lua")
local cfg = dofile("data/scripts/chaos/xmas_decor_config.lua")
dofile("data/scripts/chaos/xmas_decor_core.lua")
local D = ChaosXmasDecorCore

-- ---------------------------------------------------------------- ids and config
eq(ids.PAIR, 93, "the items are pair 93's")
eq(ids.first, 48606, "server ids from 48606") eq(ids.last, 49263, "to 49263")
local n, kinds, lit = 0, {}, 0
for k, it in pairs(ids.items) do
	n = n + 1
	kinds[it.kind] = (kinds[it.kind] or 0) + 1
	if it.lit then lit = lit + 1 end
	check(it.id >= ids.first and it.id <= ids.last, k .. ": id in the range")
	check(it.kind ~= "wall" or it.side == "h" or it.side == "v", k .. ": a wall piece has a side")
end
eq(n, 658, "658 items")
check((kinds.solid or 0) > 0 and (kinds.arch or 0) > 0 and (kinds.wall or 0) > 0, "solid, arch and wall pieces")
check(lit > 100, "lit pieces twinkle: " .. lit)
eq(cfg.pair, 93, "the pair gate")
eq(cfg.mode, "auto", "the window decides by default")
eq(cfg.utcOffsetHours, nil, "no zone of its own: the game clock")
eq(ChaosTimezone.gameOffsetMinutes(), -180, "the game clock is Brasilia time")
check(cfg.window.fromMonth == 12 and cfg.window.fromDay == 1 and cfg.window.toMonth == 1 and cfg.window.toDay == 6,
	"window 1 Dec - 6 Jan")
eq(cfg.globalStorage.force, 7103180, "the forced state storage")
check(readFile("README.md"):find("| 7103180 - 7103189 |", 1, true) ~= nil, "the block is in README Storage keys")
local rows, problems = D.parseRows(cfg, ids)
eq(#problems, 0, "the committed rows parse: " .. tostring(problems[1]))
eq(#rows, #cfg.rows, "every row kept")
check(#rows >= 1000, "the city is dressed: " .. #rows .. " rows")
local zones, used = {}, {}
for _, r in ipairs(rows) do
	zones[r.zone] = true
	used[r.key] = true
	check(r.x >= 32290 and r.x <= 32450 and r.y >= 32170 and r.y <= 32320 and r.z == 7, r.key .. ": inside Cinderhold")
end
for _, z in ipairs({"temple", "depot", "hall", "market", "gates", "fountains"}) do
	check(zones[z], "a zone " .. z)
end
local distinct = 0
for _ in pairs(used) do distinct = distinct + 1 end
check(distinct >= 450, "many pieces of the pack: " .. distinct)
for _, b in ipairs(cfg.keepClear) do
	check(#b == 6 and b[1] <= b[3] and b[2] <= b[4], "a keepClear box")
end

-- ---------------------------------------------------------------- the core
local function utc(y, m, d, h)
	-- os.time of a UTC date (os.time reads local time; correct by the zone of the test machine)
	local t = ChaosTimezone.time({year = y, month = m, day = d, hour = h, min = 0, sec = 0})
	local u = os.date("!*t", t)
	local back = ChaosTimezone.time({year = u.year, month = u.month, day = u.day, hour = u.hour, min = u.min, sec = u.sec})
	return t + (t - back)
end
local dd = D.localDate(utc(2026, 12, 1, 2), -3)
check(dd.month == 11 and dd.day == 30 and dd.hour == 23, "02:00 UTC on 1 Dec is 23:00 of 30 Nov in Brasilia")
check(not D.inWindow(cfg, utc(2026, 12, 1, 2)), "so the window is not open yet")
check(D.inWindow(cfg, utc(2026, 12, 1, 3)), "03:00 UTC on 1 Dec opens it")
check(D.inWindow(cfg, utc(2026, 12, 25, 12)), "Christmas")
check(D.inWindow(cfg, utc(2027, 1, 1, 12)), "the new year (wraps)")
check(D.inWindow(cfg, utc(2027, 1, 7, 2)), "23:00 of 6 Jan in Brasilia still in")
check(not D.inWindow(cfg, utc(2027, 1, 7, 3)), "7 Jan out")
check(not D.inWindow(cfg, utc(2026, 7, 15, 12)), "July out")
local summer = {window = {fromMonth = 6, fromDay = 1, toMonth = 6, toDay = 30}, utcOffsetHours = 0}
check(D.inWindow(summer, utc(2026, 6, 15, 12)) and not D.inWindow(summer, utc(2026, 7, 1, 12)), "a window inside one year")
eq(D.forceOf("on"), 1, "on") eq(D.forceOf("OFF"), 2, "off") eq(D.forceOf("auto"), 0, "auto") eq(D.forceOf("x"), nil, "bad")
local xmas, july = utc(2026, 12, 20, 12), utc(2026, 7, 20, 12)
check(D.wanted(cfg, xmas, 0, true) and not D.wanted(cfg, july, 0, true), "the window decides")
check(not D.wanted(cfg, xmas, 0, false), "nothing below the pair")
check(D.wanted(cfg, july, 1, true) and not D.wanted(cfg, xmas, 2, true), "the forced state wins over the window")
check(D.wanted({mode = "on"}, july, 2, true) and not D.wanted({mode = "off"}, xmas, 1, true), "the config switch wins")
check(not D.wanted({mode = "on"}, xmas, 1, false), "the pair gate wins over everything")
local fp = D.footprint({x = 10, y = 20, z = 7}, {fw = 2, fh = 2, kind = "solid"})
eq(#fp, 4, "a 2x2 footprint")
check(fp[1].x == 10 and fp[1].y == 20 and fp[4].x == 9 and fp[4].y == 19, "up and left of the item's tile")
eq(#D.footprint({x = 10, y = 20, z = 7}, {fw = 2, fh = 1, kind = "wall"}), 1, "a wall piece takes its own tile")
local tid = {items = {a = {id = 1, fw = 2, fh = 2, kind = "solid"}, w = {id = 2, fw = 1, fh = 1, kind = "wall", side = "h"},
	b = {id = 3, fw = 1, fh = 1, kind = "solid"}}}
local r2, p2 = D.parseRows({rows = {{10, 20, 7, "a", "z"}, {9, 19, 7, "b", "z"}, {10, 20, 7, "w", "z"}, {1, 2, "x", "a"},
	{5, 5, 7, "nope", "z"}}}, tid)
eq(#r2, 2, "the big piece and the wall piece on its tile kept")
eq(#p2, 3, "three problems")
check(p2[1]:find("already taken", 1, true) and p2[2]:find("not {x, y, z", 1, true) and p2[3]:find("unknown key nope", 1, true),
	"each problem named")
eq(D.step(false, true), "place", "place") eq(D.step(true, false), "remove", "remove") eq(D.step(true, true), nil, "stay")
check(D.status(cfg, xmas, 0, true, true, 5, 1):find("montada", 1, true) ~= nil, "pt-BR status")
check(D.status(cfg, xmas, 0, false, false, 0, 0):find("par 93", 1, true) ~= nil, "the status names the pair gate")

-- ---------------------------------------------------------------- the engine on a mock
local tiles, log = {}, {}
local function tkey(x, y, z) return x .. "," .. y .. "," .. z end
local function tileAt(x, y, z)
	return tiles[tkey(x, y, z)]
end
local function newTile(x, y, z, o)
	o = o or {}
	tiles[tkey(x, y, z)] = {ground = o.ground ~= false, house = o.house, solid = o.solid, creatures = o.creatures or 0,
		tele = o.tele, items = {}}
end
TILESTATE_HOUSE, TILESTATE_TELEPORT, TILESTATE_FLOORCHANGE, TILESTATE_BLOCKSOLID = 1, 2, 4, 8
function Position(x, y, z)
	assert(type(x) == "number" and type(y) == "number" and type(z) == "number", "Position needs numbers")
	return {x = x, y = y, z = z}
end
function Tile(p)
	local t = tileAt(p.x, p.y, p.z)
	if not t then return nil end
	return {
		getGround = function() return t.ground and {} or nil end,
		getHouse = function() return t.house and {} or nil end,
		hasFlag = function(_, f)
			if f == TILESTATE_HOUSE then return t.house == true end
			if f == TILESTATE_TELEPORT then return t.tele == true end
			if f == TILESTATE_FLOORCHANGE then return false end
			if f == TILESTATE_BLOCKSOLID then
				if t.solid then return true end
				for _, it in ipairs(t.items) do
					if it.solid then return true end
				end
			end
			return false
		end,
		getCreatureCount = function() return t.creatures end,
		getItemById = function(_, id)
			for _, it in ipairs(t.items) do
				if it.id == id then return it end
			end
			return nil
		end}
end
local created = 0
local function solidId(id)
	for _, it in pairs(ids.items) do
		if it.id == id then return it.kind == "solid" end
	end
	return false
end
local storages = {}
Game = {
	getStorageValue = function(k) return storages[k] or -1 end,
	setStorageValue = function(k, v) storages[k] = v end,
	createItem = function(id, count, pos)
		local t = tileAt(pos.x, pos.y, pos.z)
		local it = {id = id, solid = solidId(id)}
		function it.remove()
			for i, x in ipairs(t.items) do
				if x == it then table.remove(t.items, i) return true end
			end
		end
		table.insert(t.items, it)
		created = created + 1
		return it
	end
}
local registered = {globals = {}, talks = {}}
local function reg(kind)
	return function(name)
		local o = {name = name}
		function o:interval(ms) self.ms = ms end
		function o:separator() end
		function o:register() table.insert(registered[kind], self) end
		return o
	end
end
GlobalEvent, TalkAction = reg("globals"), reg("talks")
MESSAGE_INFO_DESCR = 22

-- a small test table instead of the city: a floor piece, a 2x2 tree, a wall piece, an arch, a row on a house tile, a row
-- with a creature on it, a wall piece with no wall
local T = {}
local function pick(kind, fw, fh)
	for k, it in pairs(ids.items) do
		if it.kind == kind and it.fw == fw and it.fh == fh and not T[k] then
			T[k] = true
			return k
		end
	end
end
local gift, tree, wall, arch = pick("solid", 1, 1), pick("solid", 2, 2), pick("wall", 1, 1), pick("arch", 2, 1)
local houseRow, crowdRow, nowall = pick("solid", 1, 1), pick("solid", 1, 1), pick("wall", 1, 1)
for x = 100, 120 do
	for y = 100, 120 do
		newTile(x, y, 7)
	end
end
newTile(110, 100, 7, {solid = true})          -- a wall
newTile(115, 115, 7, {house = true})
newTile(117, 115, 7, {creatures = 1})
tiles[tkey(105, 105, 7)].items = {{id = 999, solid = false}}  -- something of the map that stays
local realCfg = dofile("data/scripts/chaos/xmas_decor_config.lua")
realCfg.rows = {{105, 105, 7, gift, "t"}, {108, 108, 7, tree, "t"}, {110, 100, 7, wall, "t"}, {112, 110, 7, arch, "t"},
	{115, 115, 7, houseRow, "t"}, {117, 115, 7, crowdRow, "t"}, {119, 119, 7, nowall, "t"}}
local realDofile = dofile
dofile = function(p)
	if p == "data/scripts/chaos/xmas_decor_config.lua" then return realCfg end
	return realDofile(p)
end
local realPrint = print
print = function(text) log[#log + 1] = tostring(text) end
local ok, err = pcall(realDofile, "data/scripts/chaos/xmas_decor.lua")
print = realPrint
dofile = realDofile
check(ok, "xmas_decor.lua loads: " .. tostring(err))
local X = ChaosXmasDecor
eq(#X.rows, 7, "the test rows parse")
eq(#registered.globals, 2, "startup and the ticker")
eq(registered.globals[2].ms, realCfg.tickSeconds * 1000, "the tick interval")
local startup, ticker = registered.globals[1], registered.globals[2]
local now = xmas
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return now end
local function quiet(f, ...)
	print = function(text) log[#log + 1] = tostring(text) end
	local r = {pcall(f, ...)}
	print = realPrint
	check(r[1], "no error: " .. tostring(r[2]))
	return (table.unpack or unpack)(r, 2)
end

-- below pair 93: nothing
X.pairOk = false
quiet(startup.onStartup)
eq(created, 0, "nothing placed below pair 93")
quiet(ticker.onThink, 1000)
eq(created, 0, "nor at a tick")

-- pair 93, inside the window: placed at startup, the bad rows skipped
X.pairOk = true
quiet(startup.onStartup)
eq(X.count, 4, "four rows placed (gift, tree, wall piece, arch)")
eq(X.skipped, 3, "the house tile, the creature and the missing wall skipped")
eq(#tiles[tkey(105, 105, 7)].items, 2, "the gift joins the map's item")
eq(tiles[tkey(115, 115, 7)].items[1], nil, "nothing on the house tile")
eq(tiles[tkey(110, 100, 7)].items[1].id, ids.items[wall].id, "the wall piece on the wall")
check(X.status():find("montada", 1, true) ~= nil, "status: up")
-- a reload / second placing does not place twice
local before = created
quiet(X.place)
eq(created - before, 0, "a row whose item stands there counts, nothing created twice")
eq(X.count, 4, "still four")
-- the creature walks away: the next placing takes the row
tiles[tkey(117, 115, 7)].creatures = 0
quiet(X.place)
eq(X.count, 5, "the freed row placed")

-- outside the window: the tick removes only the decor's ids
now = july
quiet(ticker.onThink, 1000)
check(not X.placed, "taken away outside the window")
eq(#tiles[tkey(105, 105, 7)].items, 1, "the map's own item stays")
eq(tiles[tkey(105, 105, 7)].items[1].id, 999, "and it is the map's item")
eq(#tiles[tkey(110, 100, 7)].items, 0, "the wall piece gone")

-- the staff command
local talk = registered.talks[1]
eq(talk.name, "/natal", "the command")
local said = {}
local function player(group)
	return {getGroup = function() return {getId = function() return group end} end,
		sendTextMessage = function(_, _, text) said[#said + 1] = text end}
end
check(quiet(talk.onSay, player(1), "/natal", "on") == true and #said == 0, "a player cannot use it")
quiet(talk.onSay, player(4), "/natal", "")
check(said[#said]:find("desmontada", 1, true) ~= nil, "a gamemaster reads the status")
quiet(talk.onSay, player(4), "/natal", "on")
check(said[#said]:find("grupo 5", 1, true) ~= nil and not X.placed, "on needs group 5")
quiet(talk.onSay, player(5), "/natal", "on")
check(X.placed and storages[7103180] == 1, "forced on in July: " .. tostring(said[#said]))
check(said[#said]:find("forçada ligada", 1, true) ~= nil, "the status says forced on")
quiet(talk.onSay, player(5), "/natal", "bogus")
check(said[#said]:find("/natal status", 1, true) ~= nil, "a bad word gets the usage")
quiet(talk.onSay, player(5), "/natal", "auto")
check(not X.placed and storages[7103180] == 0, "auto in July takes it away again")

-- the admin panel
local act = ChaosAdminPending["events.xmas"]
check(act ~= nil and act.minGroup == 5 and act.category == "events", "the admin panel action")
local okA, text = quiet(act.handler, {}, {mode = "off"})
check(okA and storages[7103180] == 2 and text:find("forçada desligada", 1, true), "the panel forces it off")
now = xmas
quiet(ticker.onThink, 1000)
check(not X.placed, "forced off holds in the window")
quiet(act.handler, {}, {mode = "auto"})
check(X.placed, "auto in the window places it")
local okS, st = quiet(act.handler, {}, {mode = "status"})
check(okS and st:find("dentro da janela", 1, true), "the panel's status")
-- a restart: the global storages are gone, the staff's choice is not
do
	if not (Chaos and Chaos.select) then dofile("data/scripts/chaos/chaos_constants.lua") end
	local restart = dofile("tests/lib/restart.lua")
	restart.disk()
	quiet(act.handler, {}, {mode = "off"})
	restart.forget(storages)
	quiet(startup.onStartup)
	check(not X.placed, "forced off holds after a restart")
	quiet(act.handler, {}, {mode = "auto"})
	restart.forget(storages)
	quiet(startup.onStartup)
	check(X.placed, "auto holds after a restart")
end
os.time = realTime

-- O1038: a campaign map: the rows round the campaign temples, not the old city's
do
	quiet(talk.onSay, player(5), "/natal", "off")
	X.campRows = nil
	-- the world names the middle of a free 3 x 3 spot: the item lies one tile south-east of it
	local realPlace = ChaosPlace
	ChaosPlace = {place = function(_, old) return {x = 112, y = 113, z = 7, key = old.key} end}
	eq(dofile("data/scripts/chaos/xmas_event_config.lua").tree.x, 113, "the south-east tile of the spot")
	ChaosCampaign = {active = function() return true end, idx = {cities = {{name = "A", temple = {x = 110, y = 110, z = 7}}}}}
	local rows = X.activeRows()
	eq(#rows, #realCfg.campaign + 1, "a row an offset round the one temple, and the event's tree (O1168)")
	local crowded = ChaosXmasDecorCore.campaignRows(realCfg, ids, {{x = 110, y = 110, z = 7}}, {x = 115, y = 113, z = 7, key = "tree_town_giant"})
	check(#crowded < #rows and crowded[1].key == "tree_town_giant", "a piece on the tree's tiles gives way")
	local eventTree = dofile("data/scripts/chaos/xmas_event_config.lua").tree
	local last = rows[1]
	check(last.x == eventTree.x and last.y == eventTree.y and last.z == eventTree.z and last.key == eventTree.key,
		"the tree stands where the event answers")
	eq(rows[2].x, 110 + realCfg.campaign[1][1], "the offset from the temple")
	local before = created
	quiet(talk.onSay, player(5), "/natal", "on")
	check(X.placed and created - before == #realCfg.campaign + 1, "every campaign row placed round the temple: " .. (created - before))
	quiet(talk.onSay, player(5), "/natal", "off")
	check(not X.placed, "and taken away")
	local r2, probs = ChaosXmasDecorCore.campaignRows(realCfg, ids, {})
	eq(#r2, 0, "no temple, no row")
	for _, o in ipairs(realCfg.campaign) do
		local it = ids.items[o[3]]
		check(it and it.fw == 1 and it.fh == 1 and it.kind == "solid", "a campaign piece is a 1x1 floor item: " .. o[3])
	end
	ChaosCampaign, ChaosPlace = nil, realPlace
	X.campRows = nil
	eq(X.activeRows(), X.rows, "off a campaign map: the city rows")
end

print(string.format("xmas_decor_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
