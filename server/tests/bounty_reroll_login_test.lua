-- Run from the server/ folder: luajit tests/bounty_reroll_login_test.lua (and lua5.3; CI runs both)
-- O1168: the first login after a restart, before anybody rolled today's board, with a rerolled contract: its kills count.
-- Real bounty.lua on a mocked engine.

local checks = 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local ROWS, n = {}, 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1 rawset(t, k, n) return n end
end})
loadstring = loadstring or load
local events = {}
local function obj(name) local o = {} events[name or "?"] = o
	return setmetatable(o, {__index = function() return function() return true end end}) end
EventCallback = setmetatable({}, {__index = function(t, k) if k == "register" then return function() end end end})
CreatureEvent, GlobalEvent, TalkAction, MoveEvent, Action = obj, obj, obj, obj, obj
db = {query = function() return true end, asyncQuery = function() return true end, escapeString = function(v) return "'" .. tostring(v) .. "'" end,
	storeQuery = function(q) if q:find("`mc` FROM") and #ROWS > 0 then return {i = 1} end return false end}
result = {free = function() end, next = function(r) r.i = r.i + 1 return ROWS[r.i] ~= nil end,
	getNumber = function(r, c) return ROWS[r.i][c] or 0 end, getString = function(r, c) return ROWS[r.i][c] or "" end,
	getDataInt = function(r, c) return ROWS[r.i][c] or 0 end, getDataString = function(r, c) return ROWS[r.i][c] or "" end}
addEvent = function() return 1 end
MonsterType = function() return {} end
local online = {}
Game = {getMonsterTypes = function() return {} end, getPlayers = function() return online end}
Position = function(x, y, z) return {x = x, y = y, z = z} end
json = {encode = function() return "{}" end}
dofile("data/scripts/chaos/bounty.lua")
setmetatable(_G, nil)
local B = ChaosBounty
B.weekDone = nil
local cfg = dofile("data/scripts/chaos/bounty_config.lua")
-- today's board, worked out apart (the server itself has not rolled it yet): pick a hunt contract and another monster of the pool
local pool = dofile("data/scripts/chaos/bounty_pool.lua")
local day = B.day(os.time(), cfg)
local today = B.roll(day, B.cfg or cfg, pool)
local contract = today.byKey["1-1"]
local other
for _, e in ipairs(pool.hunt) do
	if e.level >= 8 and e.level <= 49 and not today.byName[e.name:lower()] then other = e.name break end
end
ROWS[1] = {contract = "1-1", monster = other, progress = 3, required = 50, status = 0, mc = 1}
local st = {}
local player = setmetatable({getStorageValue = function(_, k) return st[k] or -1 end, setStorageValue = function(_, k, v) st[k] = v end,
	getGuid = function() return 5 end, getId = function() return 500 end, getAccountId = function() return 9 end, getLevel = function() return 30 end,
	isPlayer = function() return true end, getParty = function() return nil end, getName = function() return "Ana" end,
	getPosition = function() return {x = 100, y = 100, z = 7} end}, {__index = function() return function() return nil end end})
online[1] = player
local function monster(name) return setmetatable({getName = function() return name end, getId = function() return 9000 end,
	getType = function() return {getName = function() return name end} end, isPlayer = function() return false end,
	getPosition = function() return {x = 101, y = 100, z = 7} end}, {__index = function() return function() return nil end end}) end
eq(B.current, nil, "nobody has rolled the board yet")
B.loadPlayer(player) -- what the login event calls
local e = B.players[5].entries["1-1"]
for _ = 1, 10 do B.onKill(monster(other), player, player) end
eq(e.progress, 13, "ten kills of a monster that is not on today's board count for the rerolled contract")
print("bounty_reroll_login_test: " .. checks .. " checks OK")
