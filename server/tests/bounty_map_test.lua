-- Run from the server/ folder: luajit tests/bounty_map_test.lua (and lua5.3; CI runs both)
-- O1250: on a generated world the bounty board asks only for monsters of the world's own spawn file; the base map, and a world whose spawn
-- file cannot serve, keep the whole pool. Real bounty.lua, pool and config on a mocked engine; the campaign's monsters and their spawn
-- counts are tests/fixtures/campaign_spawns.lua (made from the world_gen.py build its first lines name).
local checks = 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function yes(v, what)
	eq(v and true or false, true, what)
end

local ROWS, n = {}, 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1 rawset(t, k, n) return n end
end})
loadstring = loadstring or load
local function obj() return setmetatable({}, {__index = function() return function() return true end end}) end
EventCallback = setmetatable({}, {__index = function(_, k) if k == "register" then return function() end end end})
CreatureEvent, GlobalEvent, TalkAction, MoveEvent, Action = obj, obj, obj, obj, obj
local queries = {}
db = {query = function(q) queries[#queries + 1] = q return true end, asyncQuery = function(q) queries[#queries + 1] = q return true end,
	escapeString = function(v) return "'" .. tostring(v) .. "'" end,
	storeQuery = function(q) if q:find("`mc` FROM") and #ROWS > 0 then return {i = 1} end return false end}
result = {free = function() end, next = function(r) r.i = r.i + 1 return ROWS[r.i] ~= nil end,
	getNumber = function(r, c) return ROWS[r.i][c] or 0 end, getString = function(r, c) return ROWS[r.i][c] or "" end,
	getDataInt = function(r, c) return ROWS[r.i][c] or 0 end, getDataString = function(r, c) return ROWS[r.i][c] or "" end}
addEvent = function() return 1 end
MonsterType = function() return {} end
Game = {getMonsterTypes = function() return {} end, getPlayers = function() return {} end}
Position = function(x, y, z) return {x = x, y = y, z = z} end
json = {encode = function() return "{}" end}
configKeys = {MAP_NAME = "mapName"}
configManager = {getString = function() return "campaign_world" end}

-- the console and the world's spawn file
local said, realPrint = {}, print
print = function(...) said[#said + 1] = table.concat({...}, " ") end
local function warned() return table.concat(said, "\n"):find("WARNING: data/world/campaign_world%-spawn%.xml") ~= nil end
local file, asked -- the spawn file: a text, false (missing), or a function called by read
local realOpen = io.open
io.open = function(path, mode)
	if path ~= "data/world/campaign_world-spawn.xml" then
		return realOpen(path, mode)
	end
	asked = true
	if file == false then
		return nil, "no such file"
	end
	return {read = function() if type(file) == "function" then return file() end return file end, close = function() end}
end

local campaign = dofile("tests/fixtures/campaign_spawns.lua")
local function xmlOf(counts)
	local out = {"<?xml version=\"1.0\"?>\n<spawns>\n"}
	for name, c in pairs(counts) do
		for i = 1, c do
			out[#out + 1] = string.format('<spawn centerx="%d" centery="100" centerz="7" radius="1"><monster name="%s" x="0" y="0" z="7" spawntime="90" /></spawn>\n',
				i, (name:gsub("&", "&amp;"):gsub("'", "&apos;")))
		end
	end
	out[#out + 1] = "</spawns>\n"
	return table.concat(out)
end
-- 20 entries a monster are enough here (the elites' floor): the counts themselves are checked apart
local small = {}
for name, c in pairs(campaign) do small[name] = math.min(c, 20) end
local CAMPAIGN = xmlOf(small)
local onMap = {}
for name in pairs(campaign) do onMap[name:lower()] = true end

local function load(world, text)
	said, asked, file, ROWS, queries = {}, false, text, {}, {}
	dofile("data/scripts/chaos/chaos_constants.lua")
	ChaosPlace.setData(world and {schema = ChaosPlace.SCHEMA, world = "campaign_world", places = {}} or nil, world and "campaign_world" or "map")
	ChaosBounty = nil
	dofile("data/scripts/chaos/bounty.lua")
	ChaosBounty.players = {}
	return ChaosBounty, Chaos.bountyConfig
end

local pool = dofile("data/scripts/chaos/bounty_pool.lua")
ChaosPaceConfig = dofile("data/scripts/chaos/pace_config.lua") -- as on the server; without it every contract reads the file again
local today = os.time()
local realTime = os.time
local function boards(B, visit)
	for d = 0, 59 do
		local now = today + d * 86400
		os.time = function(t) if t then return realTime(t) end return now end
		visit(B.board())
	end
	os.time = realTime
end
local function same(a, b, what)
	for i = 1, 6 do
		eq(#a.bands[i].contracts, #b.bands[i].contracts, what .. ": as many contracts in band " .. i)
		for j, c in ipairs(a.bands[i].contracts) do
			eq(c.name .. c.count, b.bands[i].contracts[j].name .. b.bands[i].contracts[j].count, what .. ": the same contract")
		end
	end
end

-- ---------------------------------------------------------------- the spawn file
local B, cfg = load(false, false)
local counts, entries = B.mapSpawns([[<spawn centerx="1"><monster name="Grael&apos;s Hound" x="1" spawntime="90"/><monster name="grael's hound" spawntime="60" />
	<monster spawntime="14401" name="Slow Boss"/><monster x="1"/></spawn>]])
eq(entries, 2, "entries with a name and a respawn within four hours")
eq(counts["grael's hound"], 2, "names in any case, XML signs read")
eq(counts["slow boss"], nil, "a respawn too slow for a day is left out")

-- ---------------------------------------------------------------- the base map: nothing changes
eq(asked, false, "the base map: its spawn file is not read")
eq(#said, 0, "and nothing is said")
boards(B, function(board) same(board, B.roll(board.day, cfg, pool), "base map") end)

-- ---------------------------------------------------------------- the campaign: every contract can be hunted, in the six bands
B, cfg = load(true, CAMPAIGN)
eq(warned(), false, "campaign: no warning")
yes(table.concat(said):find("pool monsters spawn on this map"), "campaign: the console says how many are left")
local impossible, all = 0, 0
local seen = {{}, {}, {}, {}, {}, {}}
boards(B, function(board)
	for i, band in ipairs(board.bands) do
		eq(#band.contracts, #cfg.slots, "campaign: a full board in band " .. i)
		for _, c in ipairs(band.contracts) do
			yes(onMap[c.name:lower()], "campaign: " .. c.name .. " lives on the map")
			seen[i][c.name] = true
			-- the reroll of this contract, with the board's names out
			local avoid = {}
			for _, bc in ipairs(band.contracts) do avoid[bc.name:lower()] = true end
			local nc = B.rerollContract(c, cfg, B.pool, avoid, B.rng(board.day * 7 + i))
			if c.type ~= "boss" then
				yes(nc, "campaign: a reroll finds a monster in band " .. i)
			end
			if nc then
				yes(onMap[nc.name:lower()], "campaign: a reroll gives a monster of the map, not " .. nc.name)
				eq(nc.type, c.type, "campaign: a reroll keeps the type")
			end
		end
	end
	for _, band in ipairs(B.roll(board.day, cfg, pool).bands) do
		for _, c in ipairs(band.contracts) do
			all, impossible = all + 1, impossible + (onMap[c.name:lower()] and 0 or 1)
		end
	end
end)
yes(impossible > all / 2, "the whole pool asks mostly for monsters the campaign does not have (the fault this file holds)")
for i = 1, 6 do
	local kinds = 0
	for _ in pairs(seen[i]) do kinds = kinds + 1 end
	yes(kinds >= 10, "campaign: at least ten monsters in 60 days in band " .. i)
end
local real = B.onMap(cfg, pool, (function() local o = {} for k, v in pairs(campaign) do o[k:lower()] = v end return o end)())
for _, e in ipairs(real.hunt) do yes(e.spawns == campaign[e.name] and e.spawns >= 6, "the spawn count is the map's: " .. e.name) end
eq(pool.hunt[1].name, "Penguin", "the pool file itself is not touched")

-- ---------------------------------------------------------------- a spawn file that cannot serve: the whole pool and a warning, never an error
for what, text in pairs({missing = false, empty = "", ["no monster"] = "<spawns></spawns>", ["cut short"] = '<spawns><monster name="Rat" spawntime="60"/><mons',
		["not text"] = function() return nil end, ["read fails"] = function() error("input/output error") end}) do
	B, cfg = load(true, text)
	yes(warned(), what .. ": the console warns")
	eq(B.mapCounts, nil, what .. ": no contract is replaced")
	boards(B, function(board) same(board, B.roll(board.day, cfg, pool), what) end)
end
local getString = configManager.getString
configManager.getString = function() error("no config") end
B, cfg = load(true, CAMPAIGN)
configManager.getString = getString
yes(table.concat(said):find("WARNING"), "no map name: a warning, no error")
eq(#B.board().bands[1].contracts, 4, "no map name: a full board")

-- ---------------------------------------------------------------- contracts accepted before the update
local store, messages = {}, {}
local saves, saveWorks = 0, true
local function playerOf(guid)
	store, messages = {}, {}
	return setmetatable({getStorageValue = function(_, k) return store[k] or -1 end, setStorageValue = function(_, k, v) store[k] = v end,
		getGuid = function() return guid end, getId = function() return guid end, getLevel = function() return 30 end,
		sendTextMessage = function(_, _, text) messages[#messages + 1] = text end,
		save = function() saves = saves + 1 return saveWorks end}, {__index = function() return function() return nil end end})
end
local loaded, whole
local function accepted(world, row)
	if loaded ~= world then -- the scripts once a map, not once a contract
		B, cfg = load(world, CAMPAIGN)
		loaded, whole = world, B.roll(B.day(os.time(), cfg), cfg, pool).byKey
	end
	B.players = {}
	ROWS[1] = row(B, whole)
	queries = {}
	B.loadPlayer(playerOf(5))
	local update
	for _, q in ipairs(queries) do if q:find("^UPDATE") then update = q end end
	return B.players[5].entries[ROWS[1].contract], update
end
local absent, absent2
for _, e in ipairs(pool.hunt) do
	if not onMap[e.name:lower()] and e.level <= 49 and e.level >= 5 then absent2 = absent absent = e.name end
end
local was
local function oldContract(progress, status, monster)
	return function(_, whole)
		was = whole["1-1"].name
		return {contract = "1-1", monster = monster or was, progress = progress, required = 100, status = status, mc = 0}
	end
end
-- whatever the board of the day had, a monster that is not on the map: the free swap
local e, update = accepted(true, oldContract(3, 0, absent))
local c = B.board().byKey["1-1"]
eq(e.monster, c.name, "an impossible contract becomes the board's own")
eq(e.required, c.count, "with its count")
eq(e.progress, 3, "the kills made stay")
eq(e.status, 0, "still active")
yes(update and update:find("`monster` = '" .. c.name, 1, true) and update:find("`progress` = 3", 1, true), "the row is saved")
eq(#messages, 1, "the player is told once")
eq(store[cfg.rerollStorage], was:lower() ~= absent:lower() and 1 or nil, "a monster from a bought reroll gives the reroll back")
B.loadPlayer(playerOf(5)) -- the mocked row is the old one still; a saved row is the board's monster:
ROWS[1] = {contract = "1-1", monster = c.name, progress = 3, required = c.count, status = 0, mc = 0}
B.loadPlayer(playerOf(5))
eq(#messages, 0, "the next login changes nothing")
eq(store[cfg.rerollStorage], nil, "and gives no second reroll")
if not onMap[was:lower()] then
	accepted(true, oldContract(0, 0))
	eq(store[cfg.rerollStorage], nil, "the board's own old contract was no reroll: nothing to give back")
end
e = accepted(true, oldContract(99999, 0, absent2))
eq(e.progress, e.required - 1, "at least one kill is left: no contract pays by the update itself")
e, update = accepted(true, oldContract(100, 1, absent))
eq(e.monster, absent, "a finished contract stays as it was")
eq(update, nil, "and its row is not touched")
eq(B.poolEntry(absent).name, absent, "its look is still known")
e, update = accepted(true, function() return {contract = "1-1", monster = "Rat", progress = 7, required = 100, status = 0, mc = 0} end)
eq(e.monster, onMap["rat"] and "Rat" or c.name, "a contract that can be hunted stays")
e, update = accepted(false, oldContract(3, 0, absent))
eq(e.monster, absent, "the base map: no contract is replaced")
eq(update, nil, "the base map: no row written")
-- the reroll that comes back: kept and given once, wherever the server falls (the character is saved first, the row changes after)
local bought
for _, h in ipairs(pool.hunt) do
	if not onMap[h.name:lower()] and h.name:lower() ~= was:lower() then bought = h.name end
end
saves = 0
e, update = accepted(true, oldContract(3, 0, bought))
eq(saves, 1, "the character is saved with the reroll")
eq(store[cfg.rerollStorage], 1, "one reroll back")
yes(update, "then the row changes")
local kept = store -- the server fell after the save and before the row changed: the old row, the saved character
local again = playerOf(5)
store = kept
B.players[5], queries = nil, {}
ROWS[1] = {contract = "1-1", monster = bought, progress = 3, required = 100, status = 0, mc = 0}
B.loadPlayer(again)
eq(store[cfg.rerollStorage], 1, "after a crash between the two: no second reroll")
eq(B.players[5].entries["1-1"].monster, B.board().byKey["1-1"].name, "and the contract is replaced")
ROWS[1] = {contract = "1-2", monster = bought, progress = 0, required = 100, status = 0, mc = 0}
B.loadPlayer(again)
eq(store[cfg.rerollStorage], 2, "another contract of the day gives its own reroll back")
saveWorks = false
e, update = accepted(true, oldContract(3, 0, bought))
eq(store[cfg.rerollStorage], 0, "a character that is not saved gets nothing yet")
eq(e.monster, bought, "and keeps the contract for the next login")
eq(update, nil, "its row is not touched")
eq(#messages, 0, "and nothing is said")
saveWorks = true
-- every contract of the whole pool's board, in the six bands, ends as one that can be hunted
for band = 1, 6 do
	for slot = 1, 4 do
		local key = band .. "-" .. slot
		e = accepted(true, function(_, whole) return {contract = key, monster = whole[key].name, progress = 0, required = 60, status = 0, mc = 0} end)
		yes(onMap[e.monster:lower()], "accepted " .. key .. ": " .. e.monster .. " lives on the map")
	end
end

print = realPrint
print("bounty_map_test: " .. checks .. " checks OK")
